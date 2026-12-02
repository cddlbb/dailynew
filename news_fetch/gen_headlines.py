#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成头条摘要 HTML。读取 headlines.json，输出到 $DAILYNEWS_DIR（默认 ../dailyreport）；
索引 index.html 固定输出到项目根目录（日报 HTML 目录不变）。"""
import json
import sys
import os
import html
import datetime

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

MEDIA_NAME = {
    "wsj": "华尔街日报 WSJ", "ft": "金融时报 FT", "reuters": "路透社 Reuters",
    "bloomberg": "彭博社 Bloomberg", "nikkei": "日本经济新闻 Nikkei",
    "asahi": "朝日新闻 Asahi", "yomiuri": "读卖新闻 Yomiuri",
    "scmp": "南华早报 SCMP", "nyt": "纽约时报 NYT", "cnn": "CNN", "nbc": "NBC",
    "cnbc": "CNBC", "simonw": "Simon Willison", "vllm": "vLLM 博客",
    "ghtrend": "GitHub Trending", "semia": "SemiAnalysis", "theinfo": "The Information",
}


def esc(s):
    return html.escape(str(s), quote=True)


def report_dir():
    """日报输出目录：优先 DAILYNEWS_DIR，默认项目根下的 dailyreport。"""
    d = os.environ.get("DAILYNEWS_DIR") or os.path.join("..", "dailyreport")
    d = os.path.abspath(os.path.expanduser(d))
    os.makedirs(d, exist_ok=True)
    return d


def gen_portal():
    import re
    ddir = report_dir()
    files = []
    try:
        for fn in os.listdir(ddir):
            m = re.fullmatch(r"dailynews_(\d{8})\.html", fn)
            if m:
                files.append(m.group(1))
    except OSError:
        pass
    files.sort(reverse=True)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    def render(link_base):
        cards = []
        for i, ymd in enumerate(files):
            zh = "%d年%d月%d日" % (int(ymd[:4]), int(ymd[4:6]), int(ymd[6:]))
            href = "dailynews_%s.html" % ymd
            # 链接按索引所在目录换算相对路径（根索引→dailyreport/...，内层索引→dailynews_...）。
            link = os.path.relpath(os.path.join(ddir, href), link_base).replace(os.sep, "/")
            cnt = 0
            try:
                cnt = open(os.path.join(ddir, href), encoding="utf-8").read().count("<article")
            except OSError:
                pass
            latest = '<span class="new">最新</span>' if i == 0 else ""
            cls = ' class="latest"' if i == 0 else ""
            cards.append('<li><a%s href="%s"><span class="date">%s</span>%s<span class="n">%d 条</span></a></li>'
                         % (cls, link, zh, latest, cnt))
        body = '<ul class="list">\n%s\n</ul>' % "\n".join(cards) if cards else '<p class="empty">暂无日报</p>'
        return _portal_doc(body, now)
    out = os.path.join(ROOT, "index.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(render(ROOT))
    print("written:", out)
    inner = os.path.join(ddir, "index.html")
    if os.path.abspath(inner) != os.path.abspath(out):
        with open(inner, "w", encoding="utf-8") as f:
            f.write(render(ddir))
        print("written:", inner)


def _portal_doc(body, now):
    return '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>头条摘要日报 · 索引</title>
<style>
:root { --accent:#1a56db; --bg:#f7f8fa; --card:#ffffff; --text:#1f2933; --muted:#6b7280; }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--text); font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif; line-height:1.7; }
header { background:linear-gradient(135deg,#1a56db,#3b82f6); color:#fff; padding:28px 20px; text-align:center; }
header h1 { margin:0 0 6px; font-size:26px; }
header p { margin:0; opacity:.9; font-size:14px; }
main { max-width:760px; margin:0 auto; padding:20px 16px 60px; }
.list { list-style:none; margin:0; padding:0; background:var(--card); border-radius:12px; box-shadow:0 1px 4px rgba(0,0,0,.06); overflow:hidden; }
.list li + li { border-top:1px solid #eef2f7; }
.list a { display:flex; align-items:center; gap:12px; padding:14px 20px; text-decoration:none; color:var(--text); }
.list a:hover { background:#f0f4ff; }
.list a.latest { background:#f5f8ff; }
.list .date { font-size:16px; font-weight:700; color:var(--accent); }
.list .new { font-size:11px; color:#fff; background:var(--accent); border-radius:4px; padding:1px 6px; }
.list .n { margin-left:auto; font-size:13px; color:var(--muted); }
.empty { text-align:center; color:var(--muted); }
footer { text-align:center; font-size:12px; color:var(--muted); padding:20px; }
</style>
</head>
<body>
<header><h1>头条摘要日报</h1><p>华尔街日报 / 金融时报 / 路透社 / 彭博社 / 日经 / 朝日 / 读卖 / 南华早报 / 纽约时报 / CNN / NBC / CNBC / 科技博客源</p></header>
<main>
%s
</main>
<footer>索引生成时间：%s</footer>
</body>
</html>''' % (body, now)


def main():
    data_path = sys.argv[1] if len(sys.argv) > 1 else "headlines.json"
    data = json.load(open(data_path, encoding="utf-8"))
    today = data.get("date", datetime.date.today().isoformat())
    if len(sys.argv) > 2:
        out_path = sys.argv[2]
    else:
        ymd = today.replace("-", "")
        out_path = os.path.join(report_dir(), "dailynews_%s.html" % ymd)
    cats = data.get("categories", {"general": "综合头条", "business": "财经头条"})

    blocks = []
    for cat in ("general", "business", "tech"):
        items = data.get("sections", {}).get(cat, [])
        if not items:
            continue
        nnew = sum(1 for it in items if it.get("is_new"))
        h2 = esc(cats.get(cat, cat))
        if nnew:
            h2 += ' <span class="upd">本次更新 %d 条</span>' % nnew
        blocks.append('<section class="media"><h2>%s</h2>' % h2)
        for it in items:
            media = esc(MEDIA_NAME.get(it.get("media", ""), it.get("media", "")))
            title = it.get("title_zh") or it.get("title", "")
            title_raw = it.get("title", "")
            summary = it.get("summary_zh") or it.get("excerpt", "")
            url = it.get("url", "")
            also = it.get("also", [])
            also_txt = ""
            if also:
                names = "、".join(MEDIA_NAME.get(k, k) for k, _ in also)
                links = " ".join('<a href="%s" target="_blank" rel="noopener">%s</a>'
                                 % (esc(u), esc(MEDIA_NAME.get(k, k))) for k, u in also)
                also_txt = '<p class="also">同见：%s</p>' % links
            link = '<a href="%s" target="_blank" rel="noopener">原文链接</a>' % esc(url) if url else ""
            new_badge = '<span class="badge up">更新</span>' if it.get("is_new") else ""
            blocks.append('''
<article class="item">
  <h3><span class="badge">%s</span>%s%s</h3>
  <p class="en">%s</p>
  <p class="summary">%s</p>
  <p class="link">%s</p>
  %s
</article>''' % (media, new_badge, esc(title), esc(title_raw), esc(summary), link, also_txt))
        blocks.append('</section>')

    y, m, d = today.split("-")
    zh_date = "%d年%d月%d日" % (int(y), int(m), int(d))
    html_doc = '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>头条摘要 %s</title>
<style>
:root { --accent:#1a56db; --bg:#f7f8fa; --card:#ffffff; --text:#1f2933; --muted:#6b7280; }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--text); font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif; line-height:1.7; }
header { background:linear-gradient(135deg,#1a56db,#3b82f6); color:#fff; padding:28px 20px; text-align:center; }
header h1 { margin:0 0 6px; font-size:26px; }
header p { margin:0; opacity:.9; font-size:14px; }
header .date { font-size:20px; font-weight:700; margin:6px 0 2px; letter-spacing:1px; }
main { max-width:860px; margin:0 auto; padding:20px 16px 60px; }
.media { background:var(--card); border-radius:12px; padding:18px 20px; margin:18px 0; box-shadow:0 1px 4px rgba(0,0,0,.06); }
.media h2 { margin:0 0 4px; font-size:20px; color:var(--accent); border-bottom:2px solid #eef2f7; padding-bottom:8px; }
.item { padding:12px 0; border-bottom:1px solid #eef2f7; }
.item:last-child { border-bottom:none; }
.item h3 { margin:0 0 4px; font-size:16px; }
.badge { display:inline-block; font-size:11px; color:#fff; background:#9ca3af; border-radius:4px; padding:1px 6px; margin-right:6px; vertical-align:2px; }
.badge.up { background:#e05a00; }
.media h2 .upd { font-size:13px; color:#e05a00; font-weight:400; margin-left:8px; }
.item .en { font-size:12px; color:var(--muted); margin:0 0 6px; }
.item .summary { margin:0 0 4px; font-size:14px; }
.item .also { margin:0 0 4px; font-size:12px; color:var(--muted); }
.item .also a, .item .link a { color:var(--accent); font-size:13px; text-decoration:none; }
.item .also a:hover, .item .link a:hover { text-decoration:underline; }
footer { text-align:center; font-size:12px; color:var(--muted); padding:20px; }
</style>
</head>
<body>
<header><h1>头条摘要</h1><div class="date">%s</div><p>华尔街日报 / 金融时报 / 路透社 / 彭博社 / 日经 / 朝日 / 读卖 / 南华早报 / 纽约时报 / CNN / NBC / CNBC / 科技博客源</p></header>
<main>
%s
</main>
<footer>生成时间：%s · 来源：各媒体公开页面</footer>
</body>
</html>''' % (zh_date, zh_date, "\n".join(blocks), datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html_doc)
    print("written:", out_path)
    gen_portal()


if __name__ == "__main__":
    main()
