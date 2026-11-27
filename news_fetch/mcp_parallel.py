#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Parallel 免密钥 MCP 客户端：调用 search.parallel.ai/mcp 的 web_search 工具。
MCP Streamable HTTP 协议最小实现，仅用 stdlib。用法:
  python3 mcp_parallel.py "查询词" [结果数]
输出 JSON 结果。"""
import json
import sys
import urllib.request
import urllib.error

ENDPOINT = "https://search.parallel.ai/mcp"

def post(session, body):
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(ENDPOINT, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json, text/event-stream")
    req.add_header("User-Agent", "dailynew-agent/1.0")
    if session:
        req.add_header("Mcp-Session-Id", session)
    try:
        resp = urllib.request.urlopen(req, timeout=30)
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read().decode("utf-8", "ignore")
    return resp.status, dict(resp.headers), resp.read().decode("utf-8", "ignore")

def parse_body(text):
    # MCP 可能返回 JSON 或 SSE（text/event-stream）。提取 data: 行。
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

def rpc(session, req_id, method, params):
    status, headers, text = post(session, {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params})
    sid = headers.get("Mcp-Session-Id") or headers.get("mcp-session-id")
    body = parse_body(text)
    return status, sid, body

def main():
    query = sys.argv[1] if len(sys.argv) > 1 else "test"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 8
    session = None
    # initialize
    status, sid, body = rpc(session, 1, "initialize", {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "dailynew-agent", "version": "1.0"},
    })
    if sid:
        session = sid
    # initialized notification
    post(session, {"jsonrpc": "2.0", "method": "notifications/initialized"})
    # tools/call web_search
    status, sid2, body = rpc(session, 2, "tools/call", {
        "name": "web_search",
        "arguments": {"objective": query, "search_queries": [query]},
    })
    if "error" in body:
        print(json.dumps({"error": body["error"]}, ensure_ascii=False))
        sys.exit(1)
    result = body.get("result", {})
    content = result.get("content", [])
    texts = [c.get("text", "") for c in content if c.get("type") == "text"]
    joined = "\n".join(texts)
    try:
        data = json.loads(joined)
    except Exception:
        data = {"raw": joined[:2000]}
    results = data.get("results", data if isinstance(data, list) else [])
    out = []
    for it in (results if isinstance(results, list) else [])[:n]:
        out.append({
            "title": it.get("title"),
            "url": it.get("url"),
            "publish_date": it.get("publish_date"),
            "excerpt": "\n".join(it.get("excerpts", []))[:400],
        })
    print(json.dumps({"count": len(out), "items": out}, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    main()
