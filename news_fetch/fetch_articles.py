#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按 news.json 的 URL 抓取文章正文摘录，输出 article_excerpts.json。"""
import json
import urllib.request

ENDPOINT = "https://search.parallel.ai/mcp"


def post(session, body, timeout=120):
    req = urllib.request.Request(ENDPOINT, data=json.dumps(body).encode(), method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json, text/event-stream")
    req.add_header("User-Agent", "dailynew-agent/1.0")
    if session:
        req.add_header("Mcp-Session-Id", session)
    resp = urllib.request.urlopen(req, timeout=timeout)
    return resp.headers.get("Mcp-Session-Id") or resp.headers.get("mcp-session-id"), resp.read().decode()


def parse(text):
    if text.lstrip().startswith("{"):
        return json.loads(text)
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
    news = json.load(open("news.json", encoding="utf-8"))
    urls = [it["url"] for sec in news["sections"] for it in sec["items"]]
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
                    "objective": "Extract a full news summary: the main event, key figures and dates, background, and why it matters",
                    "search_queries": ["main facts and figures", "what happened and why it matters", "key details"],
                    "full_content": False}}})
        except Exception as e:
            print("ERR batch", i, e, flush=True)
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
                out[it.get("url")] = {
                    "title": it.get("title"),
                    "excerpts": it.get("excerpts") or [],
                }
        print("batch", i // 10, "got", len(out), flush=True)
    json.dump(out, open("article_excerpts.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("total", len(out), "of", len(urls))


if __name__ == "__main__":
    main()
