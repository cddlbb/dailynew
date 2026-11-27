#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""对不足 8 条的媒体/类别补充搜索，合并进 headlines_clean.json。"""
import json
import sys
sys.path.insert(0, "/home/newbbu/dailynew/news_fetch")
from fetch_headlines import MEDIA, search_once, _excerpt, _ok, merge
from clean_headlines import JUNK, LIMIT
from concurrent.futures import ThreadPoolExecutor

TOPUP = {
    ("general", "en"): [
        ["site:{d} news this week", "site:{d} today"],
        ["site:{d} election Iran", "site:{d} world"],
    ],
    ("general", "ja"): [
        ["site:{d} 今週 ニュース", "site:{d} 今日"],
        ["site:{d} 事件 事故", "site:{d} 裁判"],
    ],
    ("business", "en"): [
        ["site:{d} markets today", "site:{d} earnings"],
        ["site:{d} oil gold", "site:{d} banks"],
    ],
    ("business", "ja"): [
        ["site:{d} 決算 業績", "site:{d} 株価 市場"],
        ["site:{d} 経済政策", "site:{d} 貿易"],
    ],
}


def topup(key, dom, lang, cat, have_urls, n_need):
    objective = "Find recent top %s stories from this news outlet: article title and summary" % (
        "business and economy" if cat == "business" else "news")
    out = []
    for tpl in TOPUP[(cat, lang)]:
        if len(out) >= n_need:
            break
        queries = [q.format(d=dom) for q in tpl]
        try:
            results = search_once(queries, objective)
        except Exception as e:
            print("ERR", key, cat, e, flush=True)
            continue
        for it in results:
            url = (it.get("url") or "").split("?")[0]
            title = (it.get("title") or "").strip()
            if not url or url in have_urls:
                continue
            if not _ok({**it, "url": url}):
                continue
            if JUNK.search(title) or JUNK.search(url):
                continue
            if len(_excerpt(it)) < 40:
                continue
            have_urls.add(url)
            out.append({"media": key, "category": cat, "title": title, "url": url,
                        "excerpt": _excerpt(it), "publish_date": it.get("publish_date")})
            if len(out) >= n_need:
                break
    return out


def main():
    d = json.load(open("headlines_clean.json", encoding="utf-8"))
    domains = {m[0]: m[2] for m in MEDIA}
    langs = {m[0]: m[3] for m in MEDIA}
    tasks = []
    for cat in ("general", "business"):
        counts = {}
        urls = {it["url"] for it in d["sections"][cat]}
        for m in MEDIA:
            n = sum(1 for it in d["sections"][cat] if it["media"] == m[0])
            if n < LIMIT:
                counts[(m[0], cat)] = urls
                tasks.append((m[0], domains[m[0]], langs[m[0]], cat, urls, LIMIT - n))
    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = {pool.submit(topup, *t): t for t in tasks}
        for f in futs:
            key, dom, lang, cat, _, need = futs[f]
            try:
                got = f.result()
            except Exception as e:
                print("ERR", key, cat, e, flush=True)
                got = []
            print("topup", key, cat, "need", need, "got", len(got), flush=True)
            d["sections"][cat] = merge(d["sections"][cat] + got)
    for cat in ("general", "business"):
        per = {}
        for it in d["sections"][cat]:
            per[it["media"]] = per.get(it["media"], 0) + 1
        print(cat, len(d["sections"][cat]), per, flush=True)
    json.dump(d, open("headlines_clean.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
