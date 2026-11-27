#!/bin/bash
# 日报采集 wrapper：CodeBuddy 版 system crontab 入口。
#   morning = 07:00 晨间；noon = 12:00 午间刷新。
#
# 设计（2026-11-17 重构）：把原来「单个超长 headless 会话跑完整流水线」拆成
#   多个短会话，会话之间用文件传递机械数据（pipeline_helper.py）。
#   原因：单会话翻译上百条时上下文膨胀到 6 万+ token，网关在请求头阶段
#   断连（ERR_SOCKET_CLOSED -> HTTP 502），重试耗尽即崩。短会话每轮只处理
#   40 条，上下文始终很小，且坏了只损失一批、可重试。
#
#   阶段：
#     1) collect   : 机械步骤(fetch/build/missing)下沉到 shell 直接跑、查退出码；
#                    仅「主题识别」用一个极短会话（只读标题清单、只写关键词）
#     2) translate : 每批 40 条一个短会话，翻译->apply->导出下批（shell 循环）
#     3) finalize  : verify(build+gen)+汇总，机械步骤下沉 shell（1 个短会话）

MODE="$1"
cd /home/newbbu/dailynew || exit 1

# crontab 环境很精简：显式补齐 HOME/PATH，保证 codebuddy 与 python3 可用。
export HOME=/home/newbbu
export PATH=/home/newbbu/.local/bin:/usr/local/bin:/usr/bin:/bin:$PATH

NF=/home/newbbu/dailynew/news_fetch
LOG="$NF/cron_daily_codebuddy.log"
CB=/home/newbbu/.local/bin/codebuddy
MAX_BATCH=12   # 防御性上限：188 条约需 5 批，留足余量

cd "$NF" || exit 1
echo "===== 流水线开始 $(date '+%F %T') mode=$MODE =====" >> "$LOG"

# 单个短会话执行器：所有会话共用同一套工具白名单与日志。
run_session() {
  local tag="$1" prompt="$2" rc
  echo "----- [阶段:$tag] 会话启动 $(date '+%F %T') -----" >> "$LOG"
  "$CB" -p -y \
    --model hy4flash-free \
    --add-dir /home/newbbu/dailynew \
    --allowedTools "Bash(python3*),Bash(cd:*),Bash(echo:*),Read,Edit,Write,Glob,Grep" \
    -- "$prompt" >> "$LOG" 2>&1
  rc=$?
  echo "----- [阶段:$tag] 会话结束 $(date '+%F %T') rc=$rc -----" >> "$LOG"
  return $rc
}

# 从 helper 输出里取 MISSING_TOTAL 的数字；失败/异常时回退 -1。
missing_count() {
  local out n
  out=$(python3 -I pipeline_helper.py missing-count 2>/dev/null)
  n=$(echo "$out" | sed -n 's/^MISSING_TOTAL=//p')
  case "$n" in
    ''|*[!0-9]*) echo -1 ;;
    *) echo "$n" ;;
  esac
}

if [ "$MODE" = "morning" ]; then
  LABEL="晨间"
  THEME_HINT="识别 2-4 个当日主线主题（如 nvidia/黄仁勋、对华芯片管制、APEC 中美俄峰会、FAA 停飞、AI 泡沫等）"
else
  LABEL="午间刷新"
  THEME_HINT="识别 2-4 个当日主线主题（若与晨间相同则保持）；重点补入上午新出现的头条"
fi

# ---------- 阶段 1：采集建库（机械步骤下沉 shell） ----------
# 背景：collect 原为一个长会话，要读各脚本输出、15+ step、上下文涨到 34k，
#   hy4flash-free 在 step15 连撞 HTTP_500 把 900s 拖超时。改为机械步骤直接在
#   shell 跑、只用退出码判断；唯一需要 LLM 的「主题识别」放进极短会话，上下文极小。
run_py() {
  local label="$1"; shift
  echo "  [机械] $label 开始 $(date '+%T')" >> "$LOG"
  python3 -I "$@" >> "$LOG" 2>&1
  local rc=$?
  echo "  [机械] $label 结束 rc=$rc $(date '+%T')" >> "$LOG"
  return $rc
}

echo "----- [阶段:collect] 机械采集开始 $(date '+%F %T') -----" >> "$LOG"
run_py "fetch_rss" fetch_rss.py --merge
if [ $? -ne 0 ]; then echo "fetch_rss 失败，停止 $(date '+%F %T')" >> "$LOG"; exit 1; fi
run_py "fetch_horizon" fetch_horizon.py
if [ $? -ne 0 ]; then echo "fetch_horizon 失败，停止 $(date '+%F %T')" >> "$LOG"; exit 1; fi
# 导出标题清单到文件，供主题识别会话读取（会话只做读清单+写关键词两步）
python3 -I pipeline_helper.py theme-scan > theme_scan.txt 2>>"$LOG"
if [ ! -s theme_scan.txt ]; then echo "theme-scan 无输出，停止 $(date '+%F %T')" >> "$LOG"; exit 1; fi

THEME_PROMPT="【每日头条日报·${LABEL}·主题识别·极短会话】你只做两件事：读一个文件、写一个文件，不要运行任何 python3 命令、不要采集、不要翻译、不要生成日报。步骤：1. 用 Read 读取 /home/newbbu/dailynew/news_fetch/theme_scan.txt（当日标题清单+词频）；2. ${THEME_HINT}，把选定的关键词写入 /home/newbbu/dailynew/news_fetch/theme_words.txt，每行一组主题、逗号分隔（theme-scan 里的通用核心词也要保留一组）。完成后一句话报告选定主题。"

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
TRANSLATE_PROMPT='【每日头条日报·阶段2/3 翻译一批】本会话只翻译当前这一批，不要采集、不要生成日报。步骤：1. cd /home/newbbu/dailynew/news_fetch；2. 用 Read 读取 missing_batch.json（JSON 数组，每项含 url/title/excerpt）；3. 把每一项的英文 title 与 excerpt 忠实译成简体中文（新闻标题风格、简洁、专有名词前后一致；title 译为中文标题，excerpt 译为中文摘要）；4. 把所有译文写入 translations.json，格式为 JSON 对象：key 是 url 原样字符串，value 是 [中文标题, 中文摘要] 两个字符串；必须覆盖 missing_batch.json 里的每一条，一条不能漏；5. 运行 python3 -I pipeline_helper.py apply translations.json 合并进 zh_rss.py，检查退出码为 0；6. 运行 python3 -I pipeline_helper.py missing 导出下一批（若已无 MISSING，该命令输出 MISSING_TOTAL=0），记下输出。每运行一个 python3 命令后用 $? 检查退出码：仅非 0 才判失败、说明并停止。最后报告：本批翻译条数、剩余 MISSING_TOTAL。'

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
  after=$(missing_count)
  echo "===== 翻译第 $batch 批结束，剩余 $after 条 $(date '+%F %T') =====" >> "$LOG"
  # 若本批没有减少 MISSING（会话失败/没写译文），再重试一次，仍无进展则退出
  if [ "$after" -ge "$n" ] 2>/dev/null; then
    echo "第 $batch 批无进展，重试一次 $(date '+%F %T')" >> "$LOG"
    run_session "translate#${batch}R" "$TRANSLATE_PROMPT"
    after2=$(missing_count)
    if [ "$after2" -ge "$n" ] 2>/dev/null; then
      echo "第 $batch 批重试仍无进展，停止 $(date '+%F %T')" >> "$LOG"
      break
    fi
  fi
done

# ---------- 阶段 3：生成汇总（机械步骤下沉 shell） ----------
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
echo "----- [阶段:finalize] 机械校验+生成结束 $(date '+%F %T') -----" >> "$LOG"

# 汇总报告：极短会话，只读 headlines.json 做一句话汇总，不运行 python3、不改数据
FINALIZE_PROMPT='【每日头条日报·汇总】只读取、只报告，不要运行任何 python3 命令、不要改任何文件。用 Read 读取 /home/newbbu/dailynew/news_fetch/headlines.json，一句话报告：采集日期、综合/财经/科技各多少条、日报输出路径 ../dailynews/dailynews_YYYYMMDD.html。'
run_session "summary" "$FINALIZE_PROMPT"

echo "===== 流水线结束 $(date '+%F %T') mode=$MODE =====" >> "$LOG"
exit 0
