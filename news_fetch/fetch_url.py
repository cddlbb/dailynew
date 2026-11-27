#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用 Parallel MCP 的 web_fetch 工具抓取 URL（服务端抓取，绕过本机网络限制）。
用法: python3 fetch_url.py <url> [full_content:0|1]"""
import json
import sys
import urllib.request
import urllib.error

ENDPOINT = "https://search.parallel.ai/mcp"
SID = {"v": None}

def _post(session, body):
    req = urllib.request.Request(ENDPOINT, data=json.dumps(body).encode(), method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json, text/event-stream")
    req.add_header("User-Agent", "dailynew-agent/1.0")
    if session:
        req.add_header("Mcp-Session-Id", session)
    try:
        resp = urllib.request.urlopen(req, timeout=40)
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read().decode("utf-8", "ignore")
    return resp.status, dict(resp.headers), resp.read().decode("utf-8", "ignore")

def _parse(text):
    if text.lstrip().startswith("{"):
        try:
            return json.loads(text)
        except Exception:
            return {}
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("data:"):
            p = line[5:].strip()
            if p and p != "[DONE]":
                try:
                    return json.loads(p)
                except Exception:
                    pass
    return {}

def _rpc(session, rid, method, params):
    s, h, t = _post(session, {"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
    return s, (h.get("Mcp-Session-Id") or h.get("mcp-session-id")), _parse(t)

def main():
    url = sys.argv[1]
    full = sys.argv[2] != "0" if len(sys.argv) > 2 else True
    s, sid, b = _rpc(SID["v"], 1, "initialize", {"protocolVersion": "2025-06-18",
        "capabilities": {}, "clientInfo": {"name": "dailynew-agent", "version": "1.0"}})
    if sid:
        SID["v"] = sid
    _post(SID["v"], {"jsonrpc": "2.0", "method": "notifications/initialized"})
    s, sid2, b = _rpc(SID["v"], 2, "tools/call", {"name": "web_fetch",
        "arguments": {"urls": [url], "full_content": full}})
    if "error" in b:
        print(json.dumps({"error": b["error"]}, ensure_ascii=False)); sys.exit(1)
    texts = [c.get("text", "") for c in b.get("result", {}).get("content", []) if c.get("type") == "text"]
    joined = "\n".join(texts)
    try:
        data = json.loads(joined)
    except Exception:
        data = {"raw": joined[:5000]}
    results = data.get("results", data if isinstance(data, list) else [])
    out = []
    for it in (results if isinstance(results, list) else []):
        out.append({"title": it.get("title"), "url": it.get("url"),
                    "excerpts": it.get("excerpts", []), "full_content": it.get("full_content")})
    print(json.dumps({"count": len(out), "items": out}, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    main()
