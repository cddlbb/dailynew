#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""采集 11 家媒体的综合头条与财经头条。通过 Parallel 免密钥 MCP 搜索。
每家每类最多 8 条，过滤栏目页/行情页，不足用第二轮查询补足，
跨媒体按标题相似度合并。输出 headlines_raw.json。"""
import json
import re
import difflib
import datetime
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor

ENDPOINT = "https://search.parallel.ai/mcp"
LIMIT = 8
MAX_AGE_DAYS = 21

MEDIA = [
    ("wsj", "华尔街日报 WSJ", "wsj.com", "en"),
    ("ft", "金融时报 FT", "ft.com", "en"),
    ("reuters", "路透社 Reuters", "reuters.com", "en"),
    ("bloomberg", "彭博社 Bloomberg", "bloomberg.com", "en"),
    ("nikkei", "日本经济新闻 Nikkei", "nikkei.com", "ja"),
    ("asahi", "朝日新闻 Asahi", "asahi.com", "ja"),
    ("yomiuri", "读卖新闻 Yomiuri", "yomiuri.co.jp", "ja"),
    ("scmp", "南华早报 SCMP", "scmp.com", "en"),
    ("nyt", "纽约时报 NYT", "nytimes.com", "en"),
    ("cnn", "CNN", "cnn.com", "en"),
    ("nbc", "NBC", "nbcnews.com", "en"),
]

QUERIES = {
    ("general", "en"): [
        ["site:{d} top news today", "site:{d} latest headlines"],
        ["site:{d} politics world", "site:{d} breaking news"],
    ],
    ("general", "ja"): [
        ["site:{d} ニュース 速報", "site:{d} 最新 ニュース"],
        ["site:{d} 政治 社会", "site:{d} 国際 ニュース"],
    ],
    ("business", "en"): [
        ["site:{d} economy markets", "site:{d} business finance"],
        ["site:{d} stocks finance", "site:{d} companies deals"],
    ],
    ("business", "ja"): [
        ["site:{d} 経済 企業", "site:{d} 金融 市場"],
        ["site:{d} 株式 投資", "site:{d} 企業 業績"],
    ],
}

JUNK = re.compile(
    r"latest headlines|homepage|news archive|summary\s*-\s*ft|markets? data|"
    r"sectors and industries|stocks and investing|market headlines|sign up|"
    r"newsletter|crossword|horoscope|podcast|terms of|privacy|cookie|"
    r"about us|contact us|rss|フォーラム|一覧|サイトマップ|ニュース：|"
    r"トップページ|有料会員記事$", re.I)


def _post(session, body):
    req = urllib.request.Request(ENDPOINT, data=json.dumps(body).encode(), method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json, text/event-stream")
    req.add_header("User-Agent", "dailynew-agent/1.0")
    if session:
        req.add_header("Mcp-Session-Id", session)
    try:
        resp = urllib.request.urlopen(req, timeout=45)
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


def search_once(queries, objective):
    _, headers, _ = _post(None, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-06-18", "capabilities": {},
        "clientInfo": {"name": "dailynew-agent", "version": "1.0"}}})
    sid = headers.get("Mcp-Session-Id") or headers.get("mcp-session-id")
    _post(sid, {"jsonrpc": "2.0", "method": "notifications/initialized"})
    _, _, text = _post(sid, {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
        "name": "web_search", "arguments": {"objective": objective, "search_queries": queries}}})
    body = _parse_body(text)
    if "error" in body:
        return []
    result = body.get("result", {})
    texts = [c.get("text", "") for c in result.get("content", []) if c.get("type") == "text"]
    try:
        data = json.loads("\n".join(texts))
    except Exception:
        return []
    results = data.get("results", data if isinstance(data, list) else [])
    return results if isinstance(results, list) else []


def _excerpt(it):
    ex = it.get("excerpts") or []
    text = "\n".join(ex) if isinstance(ex, list) else str(ex)
    if not text.strip():
        text = it.get("excerpt", "")
    return text[:500]


def _fresh(date_s):
    if not date_s:
        return True
    try:
        d = datetime.date.fromisoformat(date_s[:10])
    except ValueError:
        return True
    return (datetime.date.today() - d).days <= MAX_AGE_DAYS


def _ok(it):
    title = (it.get("title") or "").strip()
    url = it.get("url") or ""
    if not title or not url or len(title) < 12:
        return False
    if JUNK.search(title) or JUNK.search(url):
        return False
    if not _fresh(it.get("publish_date")):
        return False
    return True


def fetch_one(key, dom, lang, cat):
    objective = "Find today's top %s headlines from this news outlet: article title and summary" % (
        "business and economy" if cat == "business" else "news")
    items, seen = [], set()
    for tpl in QUERIES[(cat, lang)]:
        queries = [q.format(d=dom) for q in tpl]
        for it in search_once(queries, objective):
            url = (it.get("url") or "").split("?")[0]
            if url in seen or not _ok({**it, "url": url}):
                continue
            seen.add(url)
            items.append({"media": key, "category": cat, "title": it["title"].strip(),
                          "url": url, "excerpt": _excerpt(it),
                          "publish_date": it.get("publish_date")})
            if len(items) >= LIMIT:
                return items
    return items


def _norm(t):
    return re.sub(r"[^0-9a-z぀-ヿ一-鿿]+", " ", t.lower()).strip()


def merge(items):
    out = []
    for it in items:
        nt = _norm(it["title"])
        dup = None
        for old in out:
            if difflib.SequenceMatcher(None, nt, _norm(old["title"])).ratio() >= 0.75:
                dup = old
                break
        if dup is None:
            it["also"] = []
            out.append(it)
        else:
            dup["also"].append({"media": it["media"], "url": it["url"], "title": it["title"]})
            if len(it["excerpt"]) > len(dup["excerpt"]):
                dup["excerpt"] = it["excerpt"]
    return out


def main():
    tasks = [(m[0], m[2], m[3], cat) for m in MEDIA for cat in ("general", "business")]
    raw = {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = {pool.submit(fetch_one, k, d, l, c): (k, c) for k, d, l, c in tasks}
        for f in futs:
            key, cat = futs[f]
            try:
                items = f.result()
            except Exception as e:
                print("ERR", key, cat, e, flush=True)
                items = []
            raw.setdefault(cat, {})[key] = items
            print("done", key, cat, len(items), flush=True)
    sections = {}
    for cat in ("general", "business"):
        merged = merge([it for m in MEDIA for it in raw.get(cat, {}).get(m[0], [])])
        sections[cat] = merged
        print("merged", cat, sum(len(raw.get(cat, {}).get(m[0], [])) for m in MEDIA), "->", len(merged), flush=True)
    out = {"date": datetime.date.today().isoformat(),
           "media": [{"key": m[0], "name": m[1]} for m in MEDIA],
           "categories": {"general": "综合头条", "business": "财经头条"},
           "sections": sections}
    json.dump(out, open("headlines_raw.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("total", sum(len(v) for v in sections.values()))


if __name__ == "__main__":
    main()
