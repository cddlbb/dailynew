#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""采集四家媒体（SCMP/NYT/CNN/NBC）经济新闻，通过 Parallel 免密钥 MCP 搜索。
对每家媒体搜索多个查询词，解析搜索结果（含 section 页摘要内嵌的多条新闻），
去重后输出 news_raw.json。"""
import json
import re
import sys
import urllib.request
import urllib.error

ENDPOINT = "https://search.parallel.ai/mcp"
SESSION = {"sid": None}

def _post(session, body):
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(ENDPOINT, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json, text/event-stream")
    req.add_header("User-Agent", "dailynew-agent/1.0")
    if session:
        req.add_header("Mcp-Session-Id", session)
    try:
        resp = urllib.request.urlopen(req, timeout=25)
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read().decode("utf-8", "ignore")
    return resp.status, dict(resp.headers), resp.read().decode("utf-8", "ignore")

def _parse_body(text):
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

def _rpc(session, req_id, method, params):
    status, headers, text = _post(session, {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params})
    sid = headers.get("Mcp-Session-Id") or headers.get("mcp-session-id")
    return status, sid, _parse_body(text)

def search_once(query, n=8):
    """调用 web_search，返回 items 列表。"""
    # initialize
    status, sid, body = _rpc(SESSION["sid"], 1, "initialize", {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "dailynew-agent", "version": "1.0"},
    })
    if sid:
        SESSION["sid"] = sid
    _post(SESSION["sid"], {"jsonrpc": "2.0", "method": "notifications/initialized"})
    status, sid2, body = _rpc(SESSION["sid"], 2, "tools/call", {
        "name": "web_search",
        "arguments": {"objective": query, "search_queries": [query]},
    })
    if "error" in body:
        return []
    result = body.get("result", {})
    texts = [c.get("text", "") for c in result.get("content", []) if c.get("type") == "text"]
    joined = "\n".join(texts)
    try:
        data = json.loads(joined)
    except Exception:
        return []
    results = data.get("results", data if isinstance(data, list) else [])
    return results if isinstance(results, list) else []

def parse_excerpt_news(url, title, excerpt):
    """把 excerpt 按 '## ' 分割，提取多条新闻标题和摘要。"""
    lines = [l.rstrip() for l in excerpt.splitlines()]
    news = []
    current = None
    for line in lines:
        if line.startswith("## "):
            if current and current.get("title"):
                news.append(current)
            current = {"title": line[3:].strip(), "summary": "", "url": url}
        elif current is not None and line.strip() and not current["summary"]:
            current["summary"] = line.strip()[:500]
    if current and current.get("title"):
        news.append(current)
    # 若没有 ## 标题，整段作为一条
    if not news and title:
        news.append({"title": title, "summary": excerpt[:400], "url": url})
    return news

def is_article_url(u):
    """判断是否为单篇文章 URL（含日期路径或文章 id）。"""
    if not u:
        return False
    return bool(re.search(r"/\d{4}/\d{2}/\d{2}/", u) or re.search(r"/article/", u) or re.search(r"/\d{7}/", u))

def main():
    queries = {
        "scmp": [
            "site:scmp.com economy China",
            "site:scmp.com business markets Hong Kong",
        ],
        "nyt": [
            "site:nytimes.com economy",
            "site:nytimes.com business markets",
        ],
        "cnn": [
            "site:cnn.com economy",
            "site:cnn.com business markets",
        ],
        "nbc": [
            "site:nbcnews.com economy",
            "site:nbcnews.com business markets",
        ],
    }
    collected = {}  # key: (media, title) -> news item
    for media, qs in queries.items():
        for q in qs:
            try:
                items = search_once(q, 8)
            except Exception as e:
                items = []
                print("ERR", media, q, e, file=sys.stderr)
            for it in items:
                url = it.get("url", "")
                title = (it.get("title") or "").strip()
                excerpt = (it.get("excerpts") or [])
                excerpt = "\n".join(excerpt) if isinstance(excerpt, list) else str(excerpt)
                publish_date = it.get("publish_date")
                if is_article_url(url) and title:
                    # 单篇文章：直接作为一条
                    summary = excerpt.strip().split("\n\n")[0][:400] if excerpt else ""
                    key = (media, title)
                    if key not in collected:
                        collected[key] = {"media": media, "title": title, "url": url,
                                          "summary": summary, "date": publish_date}
                else:
                    # section 页：解析内嵌新闻
                    for nw in parse_excerpt_news(url, title, excerpt):
                        if not nw["title"]:
                            continue
                        key = (media, nw["title"])
                        if key not in collected:
                            collected[key] = {"media": media, "title": nw["title"],
                                              "url": url, "summary": nw["summary"],
                                              "date": publish_date}
            print("done", media, q, file=sys.stderr)

    out = {"date": "2026-11-09", "items": []}
    for (media, title), v in collected.items():
        out["items"].append({"media": media, "title": title, "url": v["url"],
                             "summary": v["summary"], "date": v.get("date")})
    with open("news_raw.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("total:", len(out["items"]))
    for m in ["scmp", "nyt", "cnn", "nbc"]:
        cnt = sum(1 for i in out["items"] if i["media"] == m)
        print(f"  {m}: {cnt}")

if __name__ == "__main__":
    main()
