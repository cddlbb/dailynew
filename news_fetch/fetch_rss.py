#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""采集 11 家媒体前一日的新闻（Bing News RSS 经 pipeworx 网关），输出 headlines_clean.json。"""
import json
import sys
import time
import datetime
import urllib.request

GATEWAY = "https://gateway.pipeworx.io/v1/tools/bing_news_search"
RETRY = 3
RETRY_SLEEP = 2

MEDIA = [
    ("wsj", "wsj.com"), ("ft", "ft.com"), ("reuters", "reuters.com"),
    ("bloomberg", "bloomberg.com"), ("nikkei", "nikkei.com"),
    ("asahi", "asahi.com"), ("yomiuri", "yomiuri.co.jp"), ("scmp", "scmp.com"),
    ("nyt", "nytimes.com"), ("cnn", "cnn.com"), ("nbc", "nbcnews.com"),
]

BIZ_KW = {
    "wsj": "markets", "ft": "business", "reuters": "business",
    "bloomberg": "markets", "nikkei": "経済", "asahi": "経済", "yomiuri": "経済",
    "scmp": "business", "nyt": "business", "cnn": "business", "nbc": "business",
}

BIZ_URL = ("/business/", "/markets/", "/economy/", "/finance/", "/investing/",
           "/companies/", "/financial", "/market", "/stock", "/money", "/industry")
BIZ_WORD = ("market", "markets", "economy", "economic", "stock", "stocks", "share",
            "shares", "earnings", "inflation", "trade", "oil", "bank", "banks",
            "finance", "financial", "gdp", "fed", "dollar", "yen", "yuan", "ipo",
            "merger", "investment", "bitcoin", "crypto",
            "経済", "市場", "株", "企業", "金融", "為替", "円", "物価", "景気", "決算", "株価")


def fetch(query, limit=12):
    body = json.dumps({"query": query, "limit": limit}).encode()
    last = None
    for attempt in range(1, RETRY + 1):
        req = urllib.request.Request(GATEWAY, data=body, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.load(r)
        except Exception as e:
            last = e
            print(query, "retry", attempt, e, flush=True)
            if attempt < RETRY:
                time.sleep(RETRY_SLEEP * attempt)
    raise last


def pub_date(p):
    for fmt in ("%a, %d %b %Y %H:%M:%S %Z", "%a, %d %b %Y %H:%M:%S %z",
                "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d %H:%M"):
        try:
            return datetime.datetime.strptime(p, fmt).date()
        except ValueError:
            pass
    return None


def is_biz(url, title):
    u = url.lower()
    t = title.lower()
    return any(k in u for k in BIZ_URL) or any(w in t for w in BIZ_WORD)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    merge = "--merge" in sys.argv
    coll = args[0] if args else datetime.date.today().isoformat()
    coll_d = datetime.date.fromisoformat(coll)
    target = coll_d - datetime.timedelta(days=1)
    out = {"date": coll, "media": [m for m, _ in MEDIA],
           "categories": {"general": "综合头条", "business": "财经头条", "tech": "科技头条"},
           "sections": {"general": [], "business": [], "tech": []}}
    old = None
    old_urls = set()
    refresh = False
    if merge:
        try:
            old = json.load(open("headlines_clean.json", encoding="utf-8"))
            refresh = old.get("date") == coll
            if refresh:
                for c in ("general", "business"):
                    for it in old.get("sections", {}).get(c, []):
                        old_urls.add(it["url"])
        except Exception as e:
            print("merge skip", e)
    for media, domain in MEDIA:
        urls = {}
        for bizq in (False, True):
            if bizq:
                q = "site:%s %s" % (domain, BIZ_KW[media])
            else:
                q = "site:%s" % domain
            try:
                d = fetch(q, 12)
            except Exception as e:
                print(media, "FETCH ERROR", e)
                continue
            for it in d.get("items", []):
                pd = pub_date(it.get("published") or "")
                if pd != target:
                    continue
                u = it.get("link", "")
                if not u:
                    continue
                if u in urls and not bizq:
                    continue
                urls[u] = (it, pd, bizq)
        ng = nb = 0
        for u, (it, pd, bizq) in urls.items():
            cat = "business" if bizq or is_biz(it.get("link", ""), it.get("title", "")) else "general"
            out["sections"][cat].append({
                "media": media, "category": cat, "title": it.get("title", ""),
                "url": u, "excerpt": it.get("description", ""),
                "publish_date": pd.isoformat(), "also": [],
                "is_new": refresh and (u not in old_urls),
            })
            if cat == "business":
                nb += 1
            else:
                ng += 1
        print(media, "prev-day", ng + nb, "general", ng, "business", nb)
    if merge and old is not None and refresh:
        seen = {(it["url"], it["category"]) for c in out["sections"] for it in out["sections"][c]}
        for c in ("general", "business", "tech"):
            for it in old.get("sections", {}).get(c, []):
                if (it["url"], it["category"]) not in seen:
                    it2 = dict(it)
                    it2["is_new"] = False
                    out["sections"][c].append(it2)
                    seen.add((it["url"], it["category"]))
    json.dump(out, open("headlines_clean.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    total = sum(len(v) for v in out["sections"].values())
    print("total", total)


if __name__ == "__main__":
    main()
