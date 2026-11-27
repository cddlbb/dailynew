#!/bin/bash
# 日报采集 wrapper：system crontab 入口。morning=07:00 晨间，noon=12:00 午间刷新。
# 完整流水线 prompt 在此，避免 crontab 单行长度限制。
MODE="$1"
cd /home/newbbu/dailynew || exit 1
export ANTHROPIC_BASE_URL=https://token.sensenova.cn
export ANTHROPIC_AUTH_TOKEN=sk-rtCCr5SD7veOUdNPJABm3WZhmD5kpUCV
export ANTHROPIC_MODEL=sensenova-6.8-flash-lite

if [ "$MODE" = "morning" ]; then
  PROMPT='【每日头条日报·晨间】生成今日头条摘要报告。步骤：1. 进入 /home/newbbu/dailynew/news_fetch；2. 运行 python3 -I fetch_rss.py --merge 采集前一日新闻（--merge 保留同日已采条目，避免遗漏）；3. 运行 python3 -I fetch_horizon.py 直连 CNBC 财经与科技博客 RSS，合并进 headlines_clean.json（必须在 build 之前）；4. 扫描 headlines_clean.json 的标题，识别 2-4 个当日主线主题（如 nvidia/黄仁勋、中期选举、伊朗、油价），把关键词写进 build_headlines.py 的 THEME 列表（保留通用核心词，替换或加入当日主线词）；5. 运行 python3 -I build_headlines.py，从输出读取 MISSING 中文条目列表（每项为 (媒体, 分类, url)）；6. 对每个 MISSING 条目：把英文 title 和 excerpt 翻译成简体中文，将 (url, (title_zh, summary_zh)) 追加到 zh_rss.py 的 T 字典（T 的 key 为 url，value 为 (title_zh, summary_zh) 二元组）；7. 重跑 python3 -I build_headlines.py，若仍有 MISSING 则继续翻译，直到无 MISSING；8. 运行 python3 -I gen_headlines.py 生成 ../dailynews/dailynews_YYYYMMDD.html，打印输出路径；9. 汇总报告：本次采集日、综合/财经/科技各条数、本次新增翻译条数、本次 THEME 主题词。若 fetch 或 build 报错，说明错误并停止。'
else
  PROMPT='【每日头条日报·午间刷新】刷新今日头条摘要报告。步骤：1. 进入 /home/newbbu/dailynew/news_fetch；2. 运行 python3 -I fetch_rss.py --merge 重新采集前一日新闻（--merge 保留同日已采条目，补入上午新出现条目）；3. 运行 python3 -I fetch_horizon.py 直连 CNBC 财经与科技博客 RSS，合并进 headlines_clean.json（必须在 build 之前）；4. 扫描 headlines_clean.json 的标题，识别 2-4 个当日主线主题，把关键词写进 build_headlines.py 的 THEME 列表（保留通用核心词，替换或加入当日主线词；若与晨间相同则保持）；5. 运行 python3 -I build_headlines.py，从输出读取 MISSING 中文条目列表（每项为 (媒体, 分类, url)）；6. 对每个 MISSING 条目：把英文 title 和 excerpt 翻译成简体中文，将 (url, (title_zh, summary_zh)) 追加到 zh_rss.py 的 T 字典（T 的 key 为 url，value 为 (title_zh, summary_zh) 二元组）；7. 重跑 python3 -I build_headlines.py，若仍有 MISSING 则继续翻译，直到无 MISSING；8. 运行 python3 -I gen_headlines.py 生成 ../dailynews/dailynews_YYYYMMDD.html，打印输出路径；9. 汇总报告：本次采集日、综合/财经/科技各条数、本次新增翻译条数、本次 THEME 主题词。若 fetch 或 build 报错，说明错误并停止。'
fi

exec /home/newbbu/.local/bin/claude -p --allowedTools "Bash(python3*) Bash(cd:*) Bash(echo:*) Read Edit Write Glob Grep" --permission-prompts none "$PROMPT" >> /home/newbbu/dailynew/news_fetch/cron_daily.log 2>&1
