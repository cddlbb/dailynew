#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成经济新闻日报 HTML。从 news.json 读取数据。"""
import json
import sys
import html
import datetime

def esc(s):
    return html.escape(str(s), quote=True)

def main():
    data_path = sys.argv[1] if len(sys.argv) > 1 else "news.json"
    out_path = sys.argv[2] if len(sys.argv) > 2 else "daily_report.html"
    with open(data_path, encoding="utf-8") as f:
        data = json.load(f)

    today = data.get("date", datetime.date.today().isoformat())
    sections = data.get("sections", [])

    cards = []
    for sec in sections:
        items = sec.get("items", [])
        if not items:
            continue
        cards.append('<section class="media"><h2>%s</h2>' % esc(sec.get("name", "")))
        cards.append('<div class="headline-meta">%s</div>' % esc(sec.get("note", "")))
        for it in items:
            url = it.get("url", "")
            title = it.get("title_zh", it.get("title", ""))
            title_en = it.get("title", "")
            summary = it.get("summary_zh", it.get("summary", ""))
            summary_en = it.get("summary", "")
            link = '<a href="%s" target="_blank" rel="noopener">原文链接</a>' % esc(url) if url else ""
            cards.append('''
<article class="item">
  <h3>%s</h3>
  <p class="en">%s</p>
  <p class="summary">%s</p>
  <p class="en-summary">%s</p>
  <p class="link">%s</p>
</article>''' % (esc(title), esc(title_en), esc(summary), esc(summary_en), link))
        cards.append('</section>')

    body = "\n".join(cards)
    y, m, d = today.split("-")
    zh_date = "%d年%d月%d日" % (int(y), int(m), int(d))
    html_doc = '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>经济新闻日报 %s</title>
<style>
:root { --accent:#1a56db; --bg:#f7f8fa; --card:#ffffff; --text:#1f2933; --muted:#6b7280; }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--text); font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif; line-height:1.7; }
header { background:linear-gradient(135deg,#1a56db,#3b82f6); color:#fff; padding:28px 20px; text-align:center; }
header h1 { margin:0 0 6px; font-size:26px; }
header p { margin:0; opacity:.9; font-size:14px; }
main { max-width:860px; margin:0 auto; padding:20px 16px 60px; }
header .date { font-size:20px; font-weight:700; margin:6px 0 2px; letter-spacing:1px; }
.media { background:var(--card); border-radius:12px; padding:18px 20px; margin:18px 0; box-shadow:0 1px 4px rgba(0,0,0,.06); }
.media h2 { margin:0 0 4px; font-size:20px; color:var(--accent); border-bottom:2px solid #eef2f7; padding-bottom:8px; }
.headline-meta { font-size:12px; color:var(--muted); margin-bottom:12px; }
.item { padding:12px 0; border-bottom:1px solid #eef2f7; }
.item:last-child { border-bottom:none; }
.item h3 { margin:0 0 4px; font-size:16px; }
.item .en { font-size:12px; color:var(--muted); margin:0 0 6px; }
.item .summary { margin:0 0 4px; font-size:14px; }
.item .en-summary { margin:0 0 8px; font-size:12px; color:var(--muted); }
.item .link a { color:var(--accent); font-size:13px; text-decoration:none; }
.item .link a:hover { text-decoration:underline; }
footer { text-align:center; font-size:12px; color:var(--muted); padding:20px; }
</style>
</head>
<body>
<header><h1>经济新闻日报</h1><div class="date">%s</div><p>彭博社 / 南华早报 / 纽约时报 / CNN / NBC</p></header>
<main>
%s
</main>
<footer>生成时间：%s · 来源：各媒体公开页面</footer>
</body>
</html>''' % (zh_date, zh_date, body, datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html_doc)
    print("written:", out_path)

if __name__ == "__main__":
    main()
