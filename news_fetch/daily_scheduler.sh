#!/bin/bash
# 每日日报调度器：每天北京时间 06:00 / 12:00 执行 cron_daily_opencode.sh。
#
# 当前机器没有 crontab 命令，因此用常驻进程 + nohup 代替 cron。
#
# 用法：
#   ./daily_scheduler.sh start     # 通过 nohup 后台启动（推荐）
#   ./daily_scheduler.sh status    # 查看运行状态和下次执行时间
#   ./daily_scheduler.sh stop      # 停止调度器（正在跑的任务会继续跑完）
#   ./daily_scheduler.sh restart   # 重启
#   ./daily_scheduler.sh run       # 前台运行（调试用；默认动作）
#   ./daily_scheduler.sh commit    # 手动提交并推送当前日报
#
# 自动发布：
#   - 日报任务成功结束后，自动 git add/commit/push dailyreport/ 下的日报 HTML
#     以及项目根目录的 index.html（日报索引）；
#   - 只提交这两处产物，不会提交 headlines.json、zh_*.py 等采集数据；
#   - 推送失败会重试 3 次，失败信息写入 daily_scheduler.log。
#
# 也支持手动 nohup 启动：
#   nohup ./daily_scheduler.sh run >> daily_scheduler.log 2>&1 &
#
# 时间说明：
#   - 固定使用 Asia/Shanghai（北京时间），不受系统 UTC 时区影响；
#   - 06:00 执行 morning，12:00 执行 noon；
#   - 启动时若距某个时间点不超过 12 小时且该时段尚未执行，会补跑一次
#     （Codespace 重启常错过 06:00，窗口太小会直接跳过整天）；
#   - 单实例运行（flock + PID 文件），不会重复启动；
#   - 任务串行执行，上一轮没结束不会开始下一轮。
#
# 相关文件（均在本脚本所在目录）：
#   daily_scheduler.log    调度器日志
#   daily_scheduler.pid    PID 文件
#   daily_scheduler.lock   单实例锁
#   daily_scheduler.state  最近一次已执行的时段

set -u

# 默认 LLM（mimo）：传给任务 cron_daily_opencode.sh 使用的模型；
# 仍可用环境变量 DAILY_MODEL 覆盖。
export DAILY_MODEL="${DAILY_MODEL:-opencode/mimo-v2.6-flash-free}"

BASE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd) || exit 1
ROOT=$(dirname "$BASE")
SELF="$BASE/$(basename "${BASH_SOURCE[0]}")"
JOB="$BASE/cron_daily_opencode.sh"
LOG="$BASE/daily_scheduler.log"
PIDFILE="$BASE/daily_scheduler.pid"
LOCKFILE="$BASE/daily_scheduler.lock"
STATE="$BASE/daily_scheduler.state"
CATCHUP="${CATCHUP:-43200}"  # 启动补跑窗口（秒），默认 12 小时；可用环境变量覆盖
RETRY_DELAY="${RETRY_DELAY:-300}"  # 任务失败后的重试退避（秒），避免忙等死循环；可用环境变量覆盖
GIT_REMOTE="${GIT_REMOTE:-origin}"

export TZ=Asia/Shanghai

log() {
  printf '[%s] %s\n' "$(date '+%F %T')" "$*" >> "$LOG"
}

# 下一个调度时间点（epoch 秒）：今天 06:00 或 12:00，否则明天 06:00。
next_slot_epoch() {
  local now="${1:-$(date +%s)}" today tomorrow ts hm
  today=$(date -d "@$now" +%F)
  for hm in "06:00:00" "12:00:00"; do
    ts=$(date -d "$today $hm" +%s)
    if [ "$ts" -gt "$now" ]; then
      printf '%s\n' "$ts"
      return 0
    fi
  done
  tomorrow=$(date -d "@$((now + 86400))" +%F)
  ts=$(date -d "$tomorrow 06:00:00" +%s)
  printf '%s\n' "$ts"
}

# 当前是否处于某个时段的补跑窗口内。输出 "YYYY-MM-DD morning|noon"。
# 从最新的时段往前找：CATCHUP 调到 12 小时后两个窗口会重叠，
# 必须优先补跑最近错过的时段，否则重启后总是卡在早上的 morning。
current_slot() {
  local now="${1:-$(date +%s)}" today ts pair hm mode
  today=$(date -d "@$now" +%F)
  for pair in "12:00:00 noon" "06:00:00 morning"; do
    hm=${pair% *}
    mode=${pair#* }
    ts=$(date -d "$today $hm" +%s)
    if [ "$now" -ge "$ts" ] && [ "$now" -lt $((ts + CATCHUP)) ]; then
      printf '%s %s\n' "$today" "$mode"
      return 0
    fi
  done
  return 1
}

# 分片 sleep：最多 60 秒醒一次，机器休眠/改时间后能及时重新对时。
wait_until() {
  local target="$1" now rem
  while :; do
    now=$(date +%s)
    rem=$((target - now))
    [ "$rem" -le 0 ] && return 0
    [ "$rem" -gt 60 ] && rem=60
    sleep "$rem" 9>&- &
    wait $!
  done
}

run_job() {
  local mode="$1" started rc
  started=$(date +%s)
  log "===== 任务开始 mode=$mode ====="
  # 9>&- 防止任务进程继承调度器的 flock 锁 fd
  "$JOB" "$mode" >> "$LOG" 2>&1 9>&- &
  wait $!
  rc=$?
  log "===== 任务结束 mode=$mode rc=$rc 耗时=$(( $(date +%s) - started ))s ====="
  return $rc
}

# 只提交日报 HTML（dailyreport/）与根目录索引 index.html，并推送到远端。
commit_report() {
  local mode="${1:-manual}" msg branch i
  # 要求：日报目录 dailyreport/ 与项目根目录 index.html（日报索引）
  # 都已更新后，必须一起 commit 并 push；只提交这两处产物。
  local -a paths=("dailyreport" "index.html")
  if [ ! -d "$ROOT/dailyreport" ]; then
    log "自动提交跳过：日报目录不存在"
    return 0
  fi
  if [ ! -f "$ROOT/index.html" ]; then
    log "自动提交跳过：项目根目录 index.html 不存在"
    return 1
  fi
  if ! git -C "$ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    log "自动提交跳过：$ROOT 不是 git 仓库"
    return 1
  fi

  if ! git -C "$ROOT" add -A -- "${paths[@]}" >> "$LOG" 2>&1; then
    log "自动提交失败：git add ${paths[*]}"
    return 1
  fi
  if git -C "$ROOT" diff --cached --quiet -- "${paths[@]}"; then
    log "自动提交跳过：日报无变化"
    return 0
  fi

  msg="日报: $(date '+%F') ${mode} 自动更新"
  if ! git -C "$ROOT" commit -m "$msg" -- "${paths[@]}" >> "$LOG" 2>&1; then
    log "自动提交失败：git commit（可能有其他 git 操作占用索引）"
    return 1
  fi
  log "已提交：$msg"

  branch=$(git -C "$ROOT" symbolic-ref --quiet --short HEAD 2>/dev/null) || branch=""
  if [ -z "$branch" ]; then
    log "自动推送跳过：当前不是正常分支（detached HEAD）"
    return 1
  fi

  for i in 1 2 3; do
    if GIT_TERMINAL_PROMPT=0 timeout 120 git -C "$ROOT" push "$GIT_REMOTE" "$branch" >> "$LOG" 2>&1; then
      log "已推送：$msg -> $GIT_REMOTE/$branch"
      return 0
    fi
    log "自动推送失败（第 $i/3 次）：$GIT_REMOTE/$branch"
    [ "$i" -lt 3 ] && sleep 10
  done
  log "自动推送最终失败，提交保留在本地：$msg"
  return 1
}

cleanup() {
  rm -f "$PIDFILE"
}

is_running() {
  local pid
  [ -f "$PIDFILE" ] || return 1
  pid=$(cat "$PIDFILE" 2>/dev/null) || return 1
  [ -n "$pid" ] || return 1
  kill -0 "$pid" 2>/dev/null || return 1
  ps -p "$pid" -o args= 2>/dev/null | grep -Fq "daily_scheduler.sh"
}

run_loop() {
  if [ ! -x "$JOB" ]; then
    log "任务脚本不可执行：$JOB"
    exit 1
  fi

  # 单实例：fd 9 上的锁随进程生命周期保持。
  exec 9>"$LOCKFILE"
  if ! flock -n 9; then
    log "已有调度器实例在运行，本次退出"
    exit 1
  fi

  echo $$ > "$PIDFILE"
  trap cleanup EXIT
  trap 'log "收到停止信号，调度器退出（正在执行的任务会继续跑完）"; exit 0' TERM INT

  log "调度器启动 pid=$$ 时区=$(date +%Z) 任务=$JOB"
  log "调度时间：每天 06:00 morning / 12:00 noon（Asia/Shanghai），补跑窗口=${CATCHUP}s"

  local slot last next rc
  while :; do
    # 先处理补跑窗口（例如刚启动/休眠唤醒）
    if slot=$(current_slot "$(date +%s)"); then
      last=$(cat "$STATE" 2>/dev/null || true)
      if [ "$last" != "$slot" ]; then
        log "进入补跑窗口：$slot"
        run_job "${slot#* }"
        rc=$?
        if [ "$rc" -eq 0 ]; then
          # 只有任务成功才把该时段记为已执行
          printf '%s\n' "$slot" > "$STATE"
          commit_report "${slot#* }"
        else
          # 失败不写状态，保留原值以便补跑窗口内重试；
          # 但要退避 RETRY_DELAY 再重试，避免 continue 造成忙等死循环
          log "任务失败 rc=$rc，跳过自动提交，保留原状态 ${RETRY_DELAY}s 后重试"
          wait_until $(( $(date +%s) + RETRY_DELAY ))
        fi
        continue
      fi
    fi

    next=$(next_slot_epoch "$(date +%s)")
    log "下次执行：$(date -d "@$next" '+%F %T %Z')"
    wait_until "$next"
  done
}

start() {
  if is_running; then
    echo "调度器已在运行（PID $(cat "$PIDFILE")）"
    echo "日志：$LOG"
    return 0
  fi

  rm -f "$PIDFILE"
  # setsid 脱离当前终端会话/进程组，关闭终端后更稳。
  if command -v setsid >/dev/null 2>&1; then
    nohup setsid "$SELF" run >> "$LOG" 2>&1 < /dev/null &
  else
    nohup "$SELF" run >> "$LOG" 2>&1 < /dev/null &
  fi
  local i
  for i in 1 2 3 4 5; do
    is_running && break
    sleep 1
  done

  if is_running; then
    echo "调度器已启动（PID $(cat "$PIDFILE")）"
    echo "日志：$LOG"
    echo "状态：$SELF status"
    echo "停止：$SELF stop"
    return 0
  fi

  echo "调度器启动失败，最近日志："
  tail -n 20 "$LOG" 2>/dev/null
  return 1
}

stop() {
  if ! is_running; then
    echo "调度器未运行"
    rm -f "$PIDFILE"
    return 0
  fi

  local pid i
  pid=$(cat "$PIDFILE")
  echo "正在停止调度器（PID $pid）..."
  kill "$pid" 2>/dev/null
  for i in 1 2 3 4 5 6 7 8 9 10; do
    kill -0 "$pid" 2>/dev/null || break
    sleep 1
  done
  if kill -0 "$pid" 2>/dev/null; then
    echo "进程未退出，强制结束"
    kill -9 "$pid" 2>/dev/null
  fi
  rm -f "$PIDFILE"
  echo "已停止（如果日报任务正在执行，它会继续跑完）"
}

status() {
  if is_running; then
    echo "状态：运行中（PID $(cat "$PIDFILE")）"
  else
    echo "状态：未运行"
  fi

  echo "时区：$(date +%Z)，当前：$(date '+%F %T')"
  if [ -f "$STATE" ]; then
    echo "最近执行：$(cat "$STATE")"
  fi

  local pending
  if pending=$(current_slot "$(date +%s)") &&
     [ "$(cat "$STATE" 2>/dev/null || true)" != "$pending" ]; then
    echo "启动后将补跑：$pending"
  fi

  local next
  next=$(next_slot_epoch "$(date +%s)")
  if is_running; then
    echo "下次执行：$(date -d "@$next" '+%F %T %Z')"
  else
    echo "启动后下次执行：$(date -d "@$next" '+%F %T %Z')"
  fi
  echo "日志：$LOG"
}

case "${1:-run}" in
  start) start ;;
  stop) stop ;;
  status) status ;;
  restart) stop; start ;;
  commit) commit_report "manual" ;;
  run) run_loop ;;
  *)
    echo "用法：$0 {start|stop|status|restart|commit|run}" >&2
    exit 2
    ;;
esac
