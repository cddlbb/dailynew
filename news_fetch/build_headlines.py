#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""合并 zh_*.py 翻译与 DROP/MOVE 规则，生成 headlines.json。"""
import json
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from zh_a import T as A
from zh_b import T as B
from zh_c import T as C
from zh_d import T as D
from zh_e import T as E
from zh_f import T as F
from zh_g import T as G
from zh_h import T as H
from zh_i import T as I
from zh_j import T as J
from zh_k import T as K
from zh_l import T as L
from zh_m import T as M
from zh_n import T as N
from zh_o import T as O
from zh_p import T as P
from zh_rss import T as R

T = {}
for part in (A, B, C, D, E, F, G, H, I, J, K, L, M, N, O, P, R):
    for k, v in part.items():
        T[k] = v

DROP = {
("https://www.reuters.com/world", "general"),
("https://www.asahi.com/pickup-news-summary/20261109/", "general"),
("https://www.asahi.com/pickup-news-summary/20261109/", "business"),
("https://www.nytimes.com/live/2026/11/04/us/midterm-election-results-democrats", "general"),
("https://www.cnn.com/2026/11/07/world/video/polish-shooting-krakow-market-main-hancocks-latam-intl", "general"),
("https://www.nbcnews.com/now/video/stephen-miller-named-as-new-white-house-chief-of-staff-273017925568", "general"),
("https://www.nbcnews.com/video/both-parties-gear-up-for-legal-battle-as-mississippi-vote-count-continues-272969285644", "general"),
("https://www.ft.com/", "general"),
("https://www.ft.com/content/efaa2962-1acb-45cf-afb4-d0088f0a1046", "general"),
("https://www.cnn.com/2026/11/07/us/video/video-captures-gunshots-from-site-of-deadly-shooting-in-krakow-poland-vrtc", "general"),
("https://www.asahi.com/articles/ASVC64RZDVC6TIPE00NM.html", "general"),
("http://www.yomiuri.co.jp/local/chubu/news/20261108-GYTNT00010", "general"),
("https://www.ft.com/content/d72099c5-22ca-4c62-8dd0-afa721818d9a", "general"),
("https://www.scmp.com/opinion/comment/article/3373680/european-pressure-wont-make-yuan-appreciate-faster", "general"),
("https://www.nytimes.com/2026/11/07/business/economy/nvidia-chips-chinese-firms.html", "business"),
("https://markets.ft.com/data/announce/full", "business"),
("https://markets.ft.com/data/announce/detail", "business"),
("https://www.ft.com/markets", "business"),
("https://www.yomiuri.co.jp/local/kyushu/news/20261108-GYS1T00105", "business"),
("https://www.asahi.com/articles/DA3S16583853.html", "business"),
("https://www.cnn.com/2026/11/06/business/video/u-s-jobs-report-federal-reserve-long-live-110604pseg1-cnni-business-fast", "business"),
("https://www.nbcnews.com/meet-the-press/video/post-game-treacherous-territory-for-the-administration-273096261841", "business"),
("https://www.nbcnews.com/meet-the-press/video/josh-shapiro-sec-hegseth-behaving-like-eight-year-old-playing-with-toy-soldiers-273095749838", "business"),
("https://www.nbcnews.com/business/markets/wall-street-braces-tumultuous-trading-day-after-chinese-stocks-plunge-n491906", "business"),
("https://www.bloomberg.com/news/articles/2026-11-08/stock-market-today-dow-s-p-live-updates", "business"),
("https://www.nikkei.com/markets/ir/irftp/data/tdnr/tdnetg3/20261105/g7sx2b/140120261105565347.pdf", "business"),
("https://www.nikkei.com/markets/ir/irftp/data/tdnr/tdnetg3/20261105/g7qr1e/140120261104564226.pdf", "business"),
("https://www.nikkei.com/markets/ir/irftp/data/tdnr/tdnetg3/20261105/g7sxi6/140120261105565918.pdf", "business"),
("https://transcripts.cnn.com/show/ctw/date/2026-11-06/segment/02", "business"),
("https://www.nbcnews.com/politics/2026-election/live-blog/trump-congress-midterm-elections-mississippi-alaska-live-updates-rcna607738/rcrd123518", "business"),
("https://www.nbcnews.com/business/markets/stocks-drop-sharply-earnings-spain-spark-worry-flna1C6626704", "business"),
("https://www.reuters.com/press-releases/ez-newswire-top-customer-satisfaction-g2-scores-2026-11-09/", "business"),
("https://www.asahi.com/and/pressrelease/17036096", "business"),
("https://www.scmp.com/presented/business/topics/agentic-ai/article/3373204/building-world-class-software-asia-omnichats-ceo-his-us10m-raise-and-global-ambitions", "business"),
("https://www.asahi.com/and/pressrelease/17036054", "business"),
("https://www.reuters.com/press-releases/loot-rethinking-small-business-credit-balance-sheet-2026-11-09/", "business"),
("https://www.scmp.com/native/business/topics/hong-kong-global-hub-talent/article/3373483/uk-talent-connect-hong-kong-and-mainland-china-employers-london-career-showcase", "business"),
("https://www.asahi.com/articles/ASVC83FNKVC8DIFI01RM.html", "business"),
("https://www.asahi.com/articles/ASVC941V6VC9TOLB002M.html", "business"),
("https://www.nytimes.com/athletic/live-blogs/bills-vs-vikings-live-score-updates-nfl-mnf-result/767KvxdN2tcF/", "general"),
("https://www.reuters.com/video/watch/idRW709710112026RP1/", "general"),
("https://markets.ft.com/data/funds/tearsheet/summary?s=GB0006781396:EUR", "business"),
("https://markets.ft.com/data/funds/tearsheet/summary?s=LU2584622976:USD", "business"),
("https://japannews.yomiuri.co.jp/features/japan-focus/", "general"),
("https://asia.nikkei.com/spotlight/global-management-dialogue/global-management-dialogue-2026/nikkei-s-global-management-dialogue-to-explore-ai-s-new-paths-to-growth", "general"),
}

MOVE = {
"https://www.asahi.com/articles/ASVC921PRVC9TIPE00GM.html": "general",
"https://www.asahi.com/articles/ASVC90QSXVC9UTIL003M.html": "general",
"https://www.yomiuri.co.jp/politics/20261108-GYT1T00119": "general",
"https://www.ft.com/content/9d49deb8-33f6-4375-9216-a95dbb915576": "general",
}


# 头条筛选：媒体权重 + 主题加分，每类上限 CAP
# 主题词 THEME 可维护，命中任一词的条目加 2 分（匹配标题+URL，不区分大小写）
MW = {"bloomberg": 5, "ft": 5, "reuters": 5, "wsj": 5,
      "nyt": 4, "scmp": 4, "nikkei": 4, "asahi": 4, "yomiuri": 4,
      "cnn": 3, "nbc": 3, "cnbc": 3,
      "simonw": 2, "vllm": 2, "ghtrend": 2, "semia": 2, "theinfo": 4}
CATS = ("general", "business", "tech")
# 当日主线（2026-11-17 采集 / 新闻日 2026-11-16）：
#  ① 英伟达芯片丑闻与黄仁勋帅位之争、对华AI芯片出口管制（Bessent / Lutnick / 间谍 / loophole）
#  ② 特朗普亚洲行与中美俄 APEC 三边峰会（Xi / Putin / 共同声明 / Kim）
#  ③ FAA 停飞与联合航空/微软/大通连锁科技故障（United / outage / glitch）
#  ④ AI 泡沫与股市抛售、Anthropic IPO（selloff / bubble / Nasdaq）
THEME = [
    "china",
    "trump",
    "tariffs",
    "trade",
    "chips",
    "us",
    "nvidia",
    "ai",
    "data",
    "semiconductor",
    "robots",
    "russia",
    "putin",
    "iran",
    "attack",
    "ukraine",
    "ceasefire",
    "more",
    "back",
    "letter",
    "first",
    "high",
    "return",
    "years",
    "crisis",
    "minister",
    "fire",
    "deal",
    "election",
    "markets",
    "bank",
]
CAP = 50


def score(it):
    t = (it.get("title", "") + " " + it.get("url", "")).lower()
    return MW.get(it.get("media", ""), 3) + (2 if any(k in t for k in THEME) else 0)


def nkey(url):
    p = url.rstrip("/").lower()
    for s in ("https://", "http://"):
        if p.startswith(s):
            return p[len(s):]
    return p


def main():
    d = json.load(open("headlines_clean.json", encoding="utf-8"))
    tk = {nkey(k): v for k, v in T.items()}
    drop = {(nkey(u), c) for u, c in DROP}
    move = {nkey(u): c for u, c in MOVE.items()}
    out = {"date": d["date"], "categories": d["categories"],
           "sections": {c: [] for c in CATS}}
    miss = []
    for cat in CATS:
        for it in d["sections"][cat]:
            k = nkey(it["url"])
            if (k, cat) in drop:
                continue
            target = move.get(k, cat)
            tr = tk.get(k)
            if tr is None:
                miss.append((it["media"], cat, it["url"]))
                continue
            item = dict(it)
            item["category"] = target
            item["title_zh"] = tr[0]
            item["summary_zh"] = tr[1]
            out["sections"][target].append(item)
    for cat in CATS:
        ranked = sorted(out["sections"][cat],
                        key=lambda it: (-score(it), -MW.get(it.get("media", ""), 3)))
        picked = []
        seen = set()
        for it in ranked:
            m = it.get("media", "")
            if m not in seen:
                picked.append(it)
                seen.add(m)
        for it in ranked:
            if len(picked) >= CAP:
                break
            if it not in picked:
                picked.append(it)
        out["sections"][cat] = sorted(picked,
                                      key=lambda it: (not it.get("is_new", False),
                                                      -score(it), -MW.get(it.get("media", ""), 3)))
    for c in CATS:
        per = {}
        for it in out["sections"][c]:
            per[it["media"]] = per.get(it["media"], 0) + 1
        print(c, len(out["sections"][c]), per)
    if miss:
        print("MISSING zh:")
        for m in miss:
            print("  ", m)
    json.dump(out, open("headlines.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("total", sum(len(v) for v in out["sections"].values()), "missing", len(miss))


if __name__ == "__main__":
    main()
