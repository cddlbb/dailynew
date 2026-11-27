#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""批量抓取 headlines_clean.json 全部条目的文章摘要，输出 h_excerpts.json。"""
import json
import sys
sys.path.insert(0, "/home/newbbu/dailynew/news_fetch")
from fetch_articles import post, parse

OBJECTIVE = ("Summarize this news article in 2-4 sentences: the main event, "
             "key figures and dates, background, and why it matters")


def main():
    d = json.load(open("headlines_clean.json", encoding="utf-8"))
    urls = []
    for cat in ("general", "business"):
        for it in d["sections"][cat]:
            urls.append(it["url"])
    urls = list(dict.fromkeys(urls))
    print("urls", len(urls), flush=True)
    session, _ = post(None, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-06-18", "capabilities": {},
        "clientInfo": {"name": "dailynew-agent", "version": "1.0"}}})
    post(session, {"jsonrpc": "2.0", "method": "notifications/initialized"})
    out = {}
    for i in range(0, len(urls), 10):
        chunk = urls[i:i + 10]
        try:
            _, body = post(session, {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
                "name": "web_fetch", "arguments": {
                    "urls": chunk,
                    "objective": OBJECTIVE,
                    "search_queries": ["main facts and figures", "what happened and why it matters"],
                    "full_content": False}}})
        except Exception as e:
            print("ERR batch", i, e, flush=True)
            session, _ = post(None, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
                "protocolVersion": "2025-06-18", "capabilities": {},
                "clientInfo": {"name": "dailynew-agent", "version": "1.0"}}})
            post(session, {"jsonrpc": "2.0", "method": "notifications/initialized"})
            continue
        data = parse(body)
        for c in data.get("result", {}).get("content", []):
            if c.get("type") != "text":
                continue
            try:
                payload = json.loads(c["text"])
            except Exception:
                continue
            for it in payload.get("results", []):
                ex = it.get("excerpts") or []
                out[it.get("url")] = "\n".join(ex)[:800]
        print("batch", i // 10, "total", len(out), flush=True)
    json.dump(out, open("h_excerpts.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("done", len(out), "of", len(urls))


if __name__ == "__main__":
    main()
