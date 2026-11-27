#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""解析 pages/ 下的页面全文，按版面顺序提取每家媒体头条链接。
每家每类最多 8 条，跨媒体按标题相似度合并。输出 headlines_raw.json。"""
import json
import re
import datetime
import difflib

LIMIT = 8

MEDIA = [
    ("wsj", "华尔街日报 WSJ"), ("ft", "金融时报 FT"), ("reuters", "路透社 Reuters"),
    ("bloomberg", "彭博社 Bloomberg"), ("nikkei", "日本经济新闻 Nikkei"),
    ("asahi", "朝日新闻 Asahi"), ("yomiuri", "读卖新闻 Yomiuri"),
    ("scmp", "南华早报 SCMP"), ("nyt", "纽约时报 NYT"), ("cnn", "CNN"), ("nbc", "NBC"),
]

ARTICLE = [
    (r"wsj\.com", r"wsj\.com/([a-z-]+/[a-z-]+/[a-z0-9-]{8,}|livecoverage/[a-z0-9-]+|articles/)"),
    (r"ft\.com", r"ft\.com/content/[0-9a-f-]{20,}"),
    (r"reuters\.com", r"reuters\.com/[a-z-]+/[a-z0-9-]+/[a-z0-9-]+-20\d\d-\d\d-\d\d"),
    (r"bloomberg\.com", r"bloomberg\.com/(news|graphics|opinion)/[a-z0-9-]+/20\d\d-\d\d-\d\d/"),
    (r"nikkei\.com", r"nikkei\.com/article/DGX"),
    (r"asahi\.com", r"asahi\.com/articles/[A-Z0-9]{8,}"),
    (r"yomiuri\.co\.jp", r"yomiuri\.co\.jp/[a-z-]+/20\d{6}-[A-Z0-9]+"),
    (r"scmp\.com", r"scmp\.com/[a-z-]+/[a-z0-9/-]*/article/\d{6,}/"),
    (r"nytimes\.com", r"nytimes\.com/(20\d\d/\d\d/\d\d|live/20\d\d)/"),
    (r"cnn\.com", r"cnn\.com/20\d\d/\d\d/\d\d/"),
    (r"nbcnews\.com", r"nbcnews\.com/[a-z-]+/[a-z0-9/-]*rcna\d+"),
]

SKIP = re.compile(r"/(topics?|tags?|author|authors|search|newsletters?|podcasts?|crossword|games|video|videos|photo|photos|gallery|sitemap|archive|about|help|contact|subscribe|account|settings|terminal|quote|module=)[/?#=]|#", re.I)

LINK = re.compile(r"\[([^\]\n]{6,})\]\((https?://[^)\s]+)\)")


def norm(t):
    return re.sub(r"[^0-9a-z぀-ヿ一-鿿]+", " ", t.lower()).strip()


def is_article(key, url):
    for dom, pat in ARTICLE:
        if re.search(dom, url):
            return bool(re.search(pat, url)) and not SKIP.search(url)
    return False


def extract(key, path):
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return []
    items, seen = [], set()
    for title, url in LINK.findall(text):
        title = title.strip().strip("*# ")
        if len(title) < 12 or not is_article(key, url):
            continue
        nt = norm(title)
        if nt in seen:
            continue
        seen.add(nt)
        items.append({"media": key, "title": title, "url": url.split("?")[0]})
        if len(items) >= LIMIT:
            break
    return items


def merge(items):
    out = []
    for it in items:
        nt = norm(it["title"])
        dup = None
        for old in out:
            if difflib.SequenceMatcher(None, nt, norm(old["title"])).ratio() >= 0.75:
                dup = old
                break
        if dup is None:
            it["also"] = []
            out.append(it)
        else:
            dup["also"].append({"media": it["media"], "url": it["url"], "title": it["title"]})
    return out


def main():
    sections = {}
    for cat in ("general", "business"):
        items = []
        for key, _ in MEDIA:
            got = extract(key, "pages/%s_%s.txt" % (key, cat))
            print(key, cat, len(got))
            items.extend(got)
        merged = merge(items)
        print("merged", cat, len(items), "->", len(merged))
        sections[cat] = merged
    out = {"date": datetime.date.today().isoformat(),
           "categories": {"general": "综合头条", "business": "财经头条"},
           "sections": sections}
    json.dump(out, open("headlines_raw.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("total", sum(len(v) for v in sections.values()))


if __name__ == "__main__":
    main()
