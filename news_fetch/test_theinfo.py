#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The Information 源接入的单元测试。运行：python3 -I test_theinfo.py"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch_horizon import parse, FEEDS, HORIZON_MEDIA
from build_headlines import MW
from gen_headlines import MEDIA_NAME

SAMPLE = """<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>The Information</title>
  <updated>2026-12-01T06:56:41Z</updated>
  <entry>
    <id>Briefing/18489</id>
    <published>2026-12-01T06:56:41Z</published>
    <updated>2026-12-01T06:56:41Z</updated>
    <link href="https://www.theinformation.com/briefings/18489"/>
    <title>China Imposes Export Controls on Advanced Robots</title>
    <content type="html">&lt;p&gt;China's Ministry of Commerce announced restrictions on exporting high-performance robots.&lt;/p&gt;</content>
    <author><name>Juro Osawa</name></author>
  </entry>
</feed>"""


def main():
    # Review Focus 1/2/3: 条目来自 <content type="html">（无 summary/category/image），日期取 published
    items = parse("https://www.theinformation.com/feed", SAMPLE)
    assert len(items) == 1, "应解析出 1 个条目，got %d" % len(items)
    it = items[0]
    assert it["title"] == "China Imposes Export Controls on Advanced Robots", it["title"]
    assert it["url"] == "https://www.theinformation.com/briefings/18489", it["url"]
    assert it["excerpt"] == ("China's Ministry of Commerce announced restrictions "
                             "on exporting high-performance robots."), it["excerpt"]
    assert it["date"] == "2026-12-01T06:56:41Z", it["date"]
    # 源注册：FEEDS 含 theinfo 且归 tech；HORIZON_MEDIA 含 theinfo
    entry = ("theinfo", "The Information", "https://www.theinformation.com/feed", "tech")
    assert entry in FEEDS, "FEEDS 缺 theinfo：%r" % (entry,)
    assert "theinfo" in HORIZON_MEDIA, "HORIZON_MEDIA 缺 theinfo"
    # Review Focus 4: 媒体显示名可解析，不 KeyError
    assert MW.get("theinfo") == 4, "MW['theinfo'] 应为 4"
    assert MEDIA_NAME.get("theinfo") == "The Information", "MEDIA_NAME['theinfo'] 应为 The Information"
    print("test_theinfo OK")


if __name__ == "__main__":
    main()
