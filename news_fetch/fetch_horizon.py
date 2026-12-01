#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""直连 Horizon RSS/Atom 源，按财经/科技分类，合并进 headlines_clean.json。

运行顺序：fetch_rss.py --merge 之后、build_headlines.py 之前。
财经源（cnbc）并入 business 板块；科技源（simonw/vllm/ghtrend/semia）进 tech 板块。
"""
import os
import re
import sys
import html
import json
import datetime
import time
import urllib.request
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch_rss import pub_date

RETRY = 3          # 单个源 fetch 失败时的重试次数
RETRY_SLEEP = 2    # 每次重试间隔（秒）

FEEDS = [
    ("cnbc", "CNBC Finance", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10000664", "business"),
    ("simonw", "Simon Willison", "https://simonwillison.net/atom/everything/", "tech"),
    ("vllm", "vLLM Blog", "https://vllm.ai/blog/rss.xml", "tech"),
    ("ghtrend", "GitHub Trending", "https://mshibanami.github.io/GitHubTrendingRSS/daily/all.xml", "tech"),
    ("semia", "SemiAnalysis", "https://newsletter.semianalysis.com/feed", "tech"),
    ("theinfo", "The Information", "https://www.theinformation.com/feed", "tech"),
]
HORIZON_MEDIA = {m for m, _, _, _ in FEEDS}


def clean(s):
    s = html.unescape(s or "")
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def fetch_feed(url):
    """抓取单个源，失败重试 RETRY 次；全部失败抛最后一次异常，交给调用方跳过该源。"""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (dailynew)"})
    last = None
    for attempt in range(1, RETRY + 1):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.read()
        except Exception as e:
            last = e
            if attempt < RETRY:
                time.sleep(RETRY_SLEEP)
    raise last


def parse(url, text):
    root = ET.fromstring(text)
    for el in root.iter():
        if isinstance(el.tag, str) and el.tag.startswith("{"):
            el.tag = el.tag.split("}", 1)[1]
    channel_date = root.findtext("channel/pubDate")
    items = []
    for item in root.iter("item"):
        link = (item.findtext("link") or "").strip()
        title = clean(item.findtext("title"))
        if not link or not title:
            continue
        items.append({"title": title, "url": link,
                      "excerpt": clean(item.findtext("description")),
                      "date": item.findtext("pubDate") or channel_date})
    for entry in root.iter("entry"):
        title = clean(entry.findtext("title"))
        link = ""
        for l in entry.iter("link"):
            href = (l.get("href") or "").strip()
            if href and href.startswith("http"):
                link = href
                break
        if not link or not title:
            continue
        items.append({"title": title, "url": link,
                      "excerpt": clean(entry.findtext("summary") or entry.findtext("content")),
                      "date": entry.findtext("published") or entry.findtext("updated")})
    return items


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    coll = args[0] if args else datetime.date.today().isoformat()
    coll_d = datetime.date.fromisoformat(coll)
    target = coll_d - datetime.timedelta(days=1)

    path = "headlines_clean.json"
    d = json.load(open(path, encoding="utf-8"))
    if d.get("date") != coll:
        print("date mismatch, abort:", d.get("date"), "!=", coll)
        return
    d.setdefault("categories", {})["tech"] = "科技头条"
    d.setdefault("sections", {})
    for c in ("general", "business", "tech"):
        d["sections"].setdefault(c, [])
    refresh = any(it.get("media") in HORIZON_MEDIA
                  for c in d["sections"] for it in d["sections"][c])
    seen = {(it["url"], it.get("category")) for c in d["sections"] for it in d["sections"][c]}

    added = 0
    ok_sources = []
    failed_sources = []
    for media, name, url, cat in FEEDS:
        try:
            items = parse(url, fetch_feed(url))
        except Exception as e:
            # 单源重试 RETRY 次仍失败：记录并跳过，继续下一个源（非致命）。
            failed_sources.append(media)
            print(media, "FETCH ERROR (skipped after %d retries)" % RETRY, e)
            continue
        ok_sources.append(media)
        n = 0
        for it in items:
            if not it["date"]:
                continue
            pd = pub_date(it["date"])
            if pd != target:
                continue
            u = it["url"]
            if (u, cat) in seen:
                continue
            seen.add((u, cat))
            d["sections"][cat].append({
                "media": media, "category": cat, "title": it["title"],
                "url": u, "excerpt": it["excerpt"][:200],
                "publish_date": pd.isoformat(), "also": [],
                "is_new": refresh,
            })
            n += 1
        added += n
        print(media, "added", n)
    json.dump(d, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("horizon total added", added, "refresh", refresh)
    # 成功判定：只要有一个源 fetch 成功即认为本次 fetch 成功；全部失败才算失败。
    if ok_sources:
        print("horizon fetch OK: %d/%d sources ok%s" % (
            len(ok_sources), len(FEEDS),
            ", skipped: " + ",".join(failed_sources) if failed_sources else ""))
    else:
        print("horizon fetch FAILED: 0/%d sources ok (all failed)" % len(FEEDS))
    return 0 if ok_sources else 1


if __name__ == "__main__":
    sys.exit(main())
