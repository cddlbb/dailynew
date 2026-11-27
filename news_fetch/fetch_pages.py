#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""抓取 11 家媒体首页与财经栏目页全文（markdown），存 pages/ 目录。"""
import json
import os
import re
import urllib.request
import urllib.error

ENDPOINT = "https://search.parallel.ai/mcp"

PAGES = [
    ("wsj", "general", "https://www.wsj.com/"),
    ("wsj", "business", "https://www.wsj.com/business"),
    ("ft", "general", "https://www.ft.com/"),
    ("ft", "business", "https://www.ft.com/companies"),
    ("reuters", "general", "https://www.reuters.com/"),
    ("reuters", "business", "https://www.reuters.com/business/"),
    ("bloomberg", "general", "https://www.bloomberg.com/"),
    ("bloomberg", "business", "https://www.bloomberg.com/economics"),
    ("nikkei", "general", "https://www.nikkei.com/"),
    ("nikkei", "business", "https://www.nikkei.com/business"),
    ("asahi", "general", "https://www.asahi.com/"),
    ("asahi", "business", "https://www.asahi.com/business"),
    ("yomiuri", "general", "https://www.yomiuri.co.jp/"),
    ("yomiuri", "business", "https://www.yomiuri.co.jp/economy/"),
    ("scmp", "general", "https://www.scmp.com/"),
    ("scmp", "business", "https://www.scmp.com/economy"),
    ("nyt", "general", "https://www.nytimes.com/"),
    ("nyt", "business", "https://www.nytimes.com/section/business"),
    ("cnn", "general", "https://www.cnn.com/"),
    ("cnn", "business", "https://www.cnn.com/business"),
    ("nbc", "general", "https://www.nbcnews.com/"),
    ("nbc", "business", "https://www.nbcnews.com/business"),
]


def post(session, body, timeout=180):
    req = urllib.request.Request(ENDPOINT, data=json.dumps(body).encode(), method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json, text/event-stream")
    req.add_header("User-Agent", "dailynew-agent/1.0")
    if session:
        req.add_header("Mcp-Session-Id", session)
    try:
        resp = urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read().decode("utf-8", "ignore")
    return resp.status, dict(resp.headers), resp.read().decode("utf-8", "ignore")


def parse(text):
    if text.lstrip().startswith("{"):
        try:
            return json.loads(text)
        except Exception:
            return {}
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("data:"):
            payload = line[5:].strip()
            if payload and payload != "[DONE]":
                try:
                    return json.loads(payload)
                except Exception:
                    pass
    return {}


def main():
    os.makedirs("pages", exist_ok=True)
    status, headers, _ = post(None, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-06-18", "capabilities": {},
        "clientInfo": {"name": "dailynew-agent", "version": "1.0"}}})
    sid = headers.get("Mcp-Session-Id") or headers.get("mcp-session-id")
    post(sid, {"jsonrpc": "2.0", "method": "notifications/initialized"})
    for i in range(0, len(PAGES), 4):
        chunk = PAGES[i:i + 4]
        urls = [u for _, _, u in chunk]
        try:
            status, headers, text = post(sid, {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
                "name": "web_fetch", "arguments": {
                    "urls": urls,
                    "objective": "Full page content",
                    "full_content": True}}})
        except Exception as e:
            print("ERR batch", i, e, flush=True)
            continue
        data = parse(text)
        got = {}
        for c in data.get("result", {}).get("content", []):
            if c.get("type") != "text":
                continue
            try:
                payload = json.loads(c["text"])
            except Exception:
                continue
            for it in payload.get("results", []):
                got[it.get("url", "")] = it.get("full_content") or ""
        for key, cat, url in chunk:
            content = got.get(url, "")
            if not content and len(got) == len(chunk):
                content = list(got.values())[chunk.index((key, cat, url))]
            fn = "pages/%s_%s.txt" % (key, cat)
            open(fn, "w", encoding="utf-8").write(content)
            print(fn, len(content), flush=True)


if __name__ == "__main__":
    main()
