#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""清洗 headlines_raw.json：剔除栏目页、行情页、视频页等，每家每类保留 8 条。
输出 headlines_clean.json。"""
import json
import re
from collections import defaultdict

LIMIT = 8

JUNK = re.compile(
    r"latest (news|headlines|stories|updates)|breaking news|news archive|"
    r"homepage|markets? data|sectors and industries|company announcements|"
    r"directors and dealings|summary\s*-\s*ft|\b[A-Z0-9-]{3,6}:[A-Z]{3}\b.*summary|"
    r"subscribe to read|\bauthor\b|feeds\.|permalink|\brss\b|newsletter|"
    r"podcast|^watch |investing \| cnn|finance and markets|business - wsj|"
    r"news & analysis|stocks and investing|world news \|"
    r"株価|四本値|投資信託|会社情報DIGITAL|ニュース・最新情報|最新ニュース|"
    r"業界\s*:\s*ニュース|チャート|九州発のニュース|health news:", re.I)


def main():
    d = json.load(open("headlines_raw.json", encoding="utf-8"))
    out_sections = {}
    for cat, items in d["sections"].items():
        per_media = defaultdict(int)
        kept = []
        for it in items:
            if JUNK.search(it["title"]) or JUNK.search(it["url"]):
                continue
            if len(it.get("excerpt", "")) < 40:
                continue
            if per_media[it["media"]] >= LIMIT:
                continue
            per_media[it["media"]] += 1
            kept.append(it)
        out_sections[cat] = kept
        print(cat, len(items), "->", len(kept), dict(per_media))
    d["sections"] = out_sections
    json.dump(d, open("headlines_clean.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
