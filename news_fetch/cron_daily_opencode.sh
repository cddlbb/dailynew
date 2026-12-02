#!/bin/bash
# 日报采集 wrapper：OpenCode 版 system crontab 入口。
#   morning = 07:00 晨间；noon = 12:00 午间刷新。
#
# 当前机器适配：
#   - 项目目录由脚本位置自动推导，不再依赖 /home/newbbu
#   - 执行器：opencode（优先 PATH，其次 $HOME/.opencode/bin/opencode）
#   - 模型：mimo（opencode/mimo-v2.6-flash-free，可用 DAILY_MODEL 覆盖）
#   - 日报输出：<项目根>/dailyreport，即 /workspaces/dailynew/dailyreport
#     （可用 DAILYNEWS_DIR 覆盖）
#   - 日志：news_fetch/cron_daily_opencode.log
#
# 与 cron_daily_codebuddy.sh 完全同构（同样的三阶段短会话设计），仅把
# 执行器从 codebuddy 换成 opencode run：
#   codebuddy: -p -y --model X --add-dir D --allowedTools "A,B,C" -- "$PROMPT"
#   opencode : run --auto --archived --title T --model provider/model \
#              --agent build "$PROMPT"        （工作目录 = 本脚本所在项目；
#              build agent 工具白名单覆盖 Bash/Read/Edit/Write/Glob/Grep）
#
# 阶段（短会话 + 文件传机械数据，避免单长会话上下文爆炸，详见
# cron_daily_codebuddy.sh 头部注释）：
#   1) collect   : 机械步骤 fetch/build/missing 直接 shell 跑；主题识别一个极短会话
#   2) translate : 每批 40 条一个短会话，apply->导出下批（shell 循环+无进展重试）
#   3) finalize  : MISSING=0 守门 + verify + 一句话汇总

MODE="${1:-morning}"

# 以脚本所在目录为新闻库目录，cron 下无需关心调用路径。
NF=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd) || exit 1
ROOT_DIR=$(dirname "$NF")

# crontab 环境很精简：显式补齐 HOME/PATH，保证 opencode(node) 与 python3 可用。
# HOME 优先沿用环境变量；缺失时回退到当前用户的 passwd 家目录。
export HOME="${HOME:-$(getent passwd "$(id -u)" | cut -d: -f6)}"
if [ -z "$HOME" ] || [ ! -d "$HOME" ]; then
  echo "无法确定 HOME 目录" >&2
  exit 1
fi
export PATH="$HOME/.opencode/bin:$HOME/nvm/current/bin:$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin:/usr/local/sbin:/usr/sbin:$PATH"

LOG="$NF/cron_daily_opencode.log"
OP="${OPENCODE_BIN:-$(command -v opencode 2>/dev/null || true)}"
[ -x "$OP" ] || OP="$HOME/.opencode/bin/opencode"
PY="${PYTHON_BIN:-$(command -v python3 2>/dev/null || true)}"
[ -x "$PY" ] || PY="$HOME/.python/current/bin/python3"
[ -x "$PY" ] || PY=/usr/bin/python3
MODEL="${DAILY_MODEL:-opencode/mimo-v2.6-flash-free}"   # 默认 LLM：mimo（opencode/mimo-v2.6-flash-free，`opencode models` 可查）；可用 DAILY_MODEL 覆盖
AGENT="${DAILY_AGENT:-build}"                 # 非交互权限白名单来源
NEWS_OUT="${DAILYNEWS_DIR:-$ROOT_DIR/dailyreport}"   # 日报 HTML 输出目录
MAX_BATCH="${MAX_BATCH:-12}"                  # 防御性上限：188 条约需 5 批，留足余量

if [ ! -x "$OP" ]; then
  echo "找不到 opencode 可执行文件：$OP" >&2
  exit 1
fi
if [ ! -x "$PY" ]; then
  echo "找不到 python3 可执行文件：$PY" >&2
  exit 1
fi

case "$MODE" in
  morning)
    LABEL="晨间"
    THEME_HINT="识别 2-4 个当日主线主题（如 nvidia/黄仁勋、对华芯片管制、APEC 中美俄峰会、FAA 停飞、AI 泡沫等）"
    ;;
  noon)
    LABEL="午间刷新"
    THEME_HINT="识别 2-4 个当日主线主题（若与晨间相同则保持）；重点补入上午新出现的头条"
    ;;
  *)
    echo "用法：$0 morning|noon" >&2
    exit 2
    ;;
esac

mkdir -p "$NEWS_OUT" || exit 1
export DAILYNEWS_DIR="$NEWS_OUT"

cd "$NF" || exit 1
echo "===== 流水线开始 $(date '+%F %T') mode=$MODE =====" >> "$LOG"
echo "  配置: NF=$NF OP=$OP PY=$PY MODEL=$MODEL OUT=$NEWS_OUT" >> "$LOG"

# 单个短会话执行器：--archived 让脚本会话不污染 TUI 会话列表。
run_session() {
  local tag="$1" prompt="$2" rc
  echo "----- [阶段:$tag] 会话启动 $(date '+%F %T') -----" >> "$LOG"
  timeout 1800 "$OP" run --auto --archived \
    --model "$MODEL" \
    --agent "$AGENT" \
    --title "cron-daily-$tag" \
    "$prompt" >> "$LOG" 2>&1
  rc=$?
  echo "----- [阶段:$tag] 会话结束 $(date '+%F %T') rc=$rc -----" >> "$LOG"
  return $rc
}

# 从 helper 输出里取 MISSING_TOTAL 的数字；失败/异常时回退 -1。
missing_count() {
  local out n
  out=$("$PY" -I pipeline_helper.py missing-count 2>/dev/null)
  n=$(echo "$out" | sed -n 's/^MISSING_TOTAL=//p')
  case "$n" in
    ''|*[!0-9]*) echo -1 ;;
    *) echo "$n" ;;
  esac
}

# 机械步骤直接 shell 跑，只看退出码。
run_py() {
  local label="$1"; shift
  echo "  [机械] $label 开始 $(date '+%T')" >> "$LOG"
  "$PY" -I "$@" >> "$LOG" 2>&1
  local rc=$?
  echo "  [机械] $label 结束 rc=$rc $(date '+%T')" >> "$LOG"
  return $rc
}

# ---------- 阶段 1：采集建库 ----------
echo "----- [阶段:collect] 机械采集开始 $(date '+%F %T') -----" >> "$LOG"
run_py "fetch_rss" fetch_rss.py --merge
if [ $? -ne 0 ]; then echo "fetch_rss 失败，停止 $(date '+%F %T')" >> "$LOG"; exit 1; fi
run_py "fetch_horizon" fetch_horizon.py
if [ $? -ne 0 ]; then echo "fetch_horizon 失败，停止 $(date '+%F %T')" >> "$LOG"; exit 1; fi
# 导出标题清单到文件，供主题识别会话读取（会话只做读清单+写关键词两步）
"$PY" -I pipeline_helper.py theme-scan > theme_scan.txt 2>>"$LOG"
if [ ! -s theme_scan.txt ]; then echo "theme-scan 无输出，停止 $(date '+%F %T')" >> "$LOG"; exit 1; fi

THEME_PROMPT="【每日头条日报·${LABEL}·主题识别·极短会话】你只做两件事：读一个文件、写一个文件，不要运行任何 python3 命令、不要采集、不要翻译、不要生成日报。步骤：1. 用 Read 读取 ${NF}/theme_scan.txt（当日标题清单+词频）；2. ${THEME_HINT}，把选定的关键词写入 ${NF}/theme_words.txt，每行一组主题、逗号分隔（theme-scan 里的通用核心词也要保留一组）。完成后一句话报告选定主题。"

run_session "theme" "$THEME_PROMPT"
if [ ! -s theme_words.txt ]; then
  echo "主题识别会话未产出 theme_words.txt，沿用当前 THEME 继续 $(date '+%F %T')" >> "$LOG"
else
  run_py "set-theme" pipeline_helper.py set-theme theme_words.txt
  [ $? -ne 0 ] && echo "set-theme 失败，沿用当前 THEME 继续 $(date '+%F %T')" >> "$LOG"
fi

run_py "build_headlines" build_headlines.py
if [ $? -ne 0 ]; then echo "build_headlines 失败，停止 $(date '+%F %T')" >> "$LOG"; exit 1; fi
run_py "missing(export)" pipeline_helper.py missing
if [ $? -ne 0 ]; then echo "missing 导出失败，停止 $(date '+%F %T')" >> "$LOG"; exit 1; fi
echo "----- [阶段:collect] 机械采集结束 $(date '+%F %T') -----" >> "$LOG"

# ---------- 阶段 2：分批翻译（每批一个短会话） ----------
TRANSLATE_PROMPT="【每日头条日报·阶段2/3 翻译一批】本会话只翻译当前这一批，不要采集、不要生成日报。步骤：1. cd ${NF}；2. 用 Read 读取 missing_batch.json（JSON 数组，每项含 url/title/excerpt）；3. 把每一项的英文 title 与 excerpt 忠实译成简体中文（新闻标题风格、简洁、专有名词前后一致；title 译为中文标题，excerpt 译为中文摘要）；4. 把所有译文写入 translations.json，格式为 JSON 对象：key 是 url 原样字符串，value 是 [中文标题, 中文摘要] 两个字符串；必须覆盖 missing_batch.json 里的每一条，一条不能漏；5. 运行 python3 -I pipeline_helper.py apply translations.json 合并进 zh_rss.py，检查退出码为 0（不要运行 missing，导出下一批由外部脚本负责）。每运行一个 python3 命令后用 \$? 检查退出码：仅非 0 才判失败、说明并停止。最后报告：本批翻译条数。"

batch=0
while [ "$batch" -lt "$MAX_BATCH" ]; do
  n=$(missing_count)
  if [ "$n" = "0" ]; then
    echo "翻译完成：无剩余 MISSING $(date '+%F %T')" >> "$LOG"
    break
  fi
  if [ "$n" -lt 0 ] 2>/dev/null; then
    echo "MISSING 统计异常，停止翻译循环 $(date '+%F %T')" >> "$LOG"
    break
  fi
  batch=$((batch + 1))
  echo "===== 翻译第 $batch 批开始，剩余 $n 条 $(date '+%F %T') =====" >> "$LOG"
  run_session "translate#$batch" "$TRANSLATE_PROMPT"
  # 导出下一批放在 shell 侧：会话无论超时/崩溃在哪一步，批次都能正确推进
  run_py "missing(export)" pipeline_helper.py missing
  after=$(missing_count)
  echo "===== 翻译第 $batch 批结束，剩余 $after 条 $(date '+%F %T') =====" >> "$LOG"
  # 若本批没有减少 MISSING（会话失败/没写译文），再重试一次，仍无进展则退出
  if [ "$after" -ge "$n" ] 2>/dev/null; then
    echo "第 $batch 批无进展，重试一次 $(date '+%F %T')" >> "$LOG"
    run_session "translate#${batch}R" "$TRANSLATE_PROMPT"
    run_py "missing(export)" pipeline_helper.py missing
    after2=$(missing_count)
    if [ "$after2" -ge "$n" ] 2>/dev/null; then
      echo "第 $batch 批重试仍无进展，停止 $(date '+%F %T')" >> "$LOG"
      break
    fi
  fi
done

# ---------- 阶段 3：生成汇总 ----------
echo "----- [阶段:finalize] 机械校验+生成开始 $(date '+%F %T') -----" >> "$LOG"
# 守门：MISSING 非 0 绝不生成残缺日报
n_final=$(missing_count)
if [ "$n_final" != "0" ]; then
  echo "finalize 守门：仍有 $n_final 条 MISSING，停止、不生成残缺日报 $(date '+%F %T')" >> "$LOG"
  echo "===== 流水线结束(未生成日报) $(date '+%F %T') mode=$MODE =====" >> "$LOG"
  exit 2
fi
run_py "verify(build+gen)" pipeline_helper.py verify
if [ $? -ne 0 ]; then
  echo "verify 失败，停止 $(date '+%F %T')" >> "$LOG"
  exit 1
fi
# 明确要求：日报 HTML 已生成，且项目根目录 index.html（日报索引）已生成/更新，
# 二者都齐备后才允许进入自动 commit + push。
if ! ls "$NEWS_OUT"/dailynews_*.html >/dev/null 2>&1; then
  echo "未生成任何 dailynews_*.html 日报，停止 $(date '+%F %T')" >> "$LOG"
  exit 1
fi
if [ ! -s "$ROOT_DIR/index.html" ]; then
  echo "项目根目录 index.html 未生成或为空，停止 $(date '+%F %T')" >> "$LOG"
  exit 1
fi
echo "----- [阶段:finalize] 机械校验+生成结束 $(date '+%F %T') -----" >> "$LOG"

# 汇总报告：极短会话，只读 headlines.json 做一句话汇总，不运行 python3、不改数据
FINALIZE_PROMPT="【每日头条日报·汇总】只读取、只报告，不要运行任何 python3 命令、不要改任何文件。用 Read 读取 ${NF}/headlines.json，一句话报告：采集日期、综合/财经/科技各多少条、日报输出路径 ${NEWS_OUT}/dailynews_YYYYMMDD.html。"
run_session "summary" "$FINALIZE_PROMPT"

echo "===== 流水线结束 $(date '+%F %T') mode=$MODE =====" >> "$LOG"
exit 0
