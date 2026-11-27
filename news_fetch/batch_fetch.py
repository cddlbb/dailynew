#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用 Parallel MCP web_fetch 批量抓取文章摘要（服务端抓取）。
分批调用，保存 title+摘要 到 fetched.json。"""
import json
import urllib.request
import urllib.error

ENDPOINT = "https://search.parallel.ai/mcp"

URLS = [
    # SCMP
    "https://www.scmp.com/business/companies/article/3373556/tiger-brokers-targets-hong-kong-growth-beijing-curbs-overseas-stock-trading",
    "https://www.scmp.com/economy/article/3373348/china-squeeze-narrative-trade-surplus-belies-reality-top-official-says",
    "https://www.scmp.com/economy/policy/article/3373263/chinese-exporters-see-respite-beijing-curbs-yuan-rise-amid-looming-record-surplus",
    "https://www.scmp.com/economy/china-economy/article/3373265/guangdong-pins-consumption-revival-hopes-tourism-health-care-children-and-elderly",
    "https://www.scmp.com/economy/article/3372989/roll-sleeves-action-chinas-laggard-regions-scramble-beijings-gdp-targets",
    "https://www.scmp.com/business/money/markets-investing/article/3373078/wait-and-see-hong-kongs-private-home-sales-drop-interest-rates-are-tipped-rise",
    "https://www.scmp.com/business/markets/article/3372736/has-hong-kongs-ipo-boom-hit-wall-or-year-end-rush-still-come",
    "https://www.scmp.com/business/markets/article/3373015/hkex-extends-overnight-derivatives-trading-hong-kong-chases-global-market-flow",
    # NYT
    "https://www.nytimes.com/2026/11/06/opinion/nasdaq-tech-stocks-ai-bubble-dot-com-bust.html",
    "https://www.nytimes.com/2026/11/05/business/stocks-midterms-artificial-intelligence.html",
    "https://www.nytimes.com/2026/11/04/business/dealbook/business-fallout-blue-wave.html",
    "https://www.nytimes.com/2026/11/02/us/politics/midterm-election-polls-trump-economy-immigration.html",
    # CNN
    "https://www.cnn.com/2026/11/06/economy/us-jobs-report-october",
    "https://edition.cnn.com/2026/11/05/economy/data-center-texas-election",
    "https://www.cnn.com/2026/11/04/economy/economy-inflation-midterms-trump-democrats-republicans",
    "https://edition.cnn.com/2026/11/02/economy/housing-market-midterm-elections",
    "https://edition.cnn.com/2026/11/02/economy/trump-economic-scorecard-so-far-vis",
    "https://www.cnn.com/2026/10/29/economy/us-economy-pce-inflation-gdp",
    # NBC
    "https://www.nbcnews.com/business/economy/us-added-jobs-october-risks-stagnation-rcna607812",
    "https://www.nbcnews.com/politics/2026-election/democrats-affordability-promise-midterms-trump-rcna607409",
    "https://www.nbcnews.com/nightly-news/video/goldman-sachs-ceo-u-s-economy-is-doing-well-272144453775",
    "https://www.nbcnews.com/world/asia/china-economy-q3-gdp-robust-exports-domestic-weakness-rcna604285",
]

def post(session, body, timeout=45):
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
            p = line[5:].strip()
            if p and p != "[DONE]":
                try:
                    return json.loads(p)
                except Exception:
                    pass
    return {}

def rpc(session, rid, method, params):
    s, h, t = post(session, {"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
    return s, (h.get("Mcp-Session-Id") or h.get("mcp-session-id")), parse(t)

def main():
    sid = None
    s, sid, b = rpc(sid, 1, "initialize", {"protocolVersion": "2025-06-18",
        "capabilities": {}, "clientInfo": {"name": "dailynew-agent", "version": "1.0"}})
    post(sid, {"jsonrpc": "2.0", "method": "notifications/initialized"})
    results = []
    BATCH = 4
    for i in range(0, len(URLS), BATCH):
        chunk = URLS[i:i+BATCH]
        s, sid2, b = rpc(sid, 2, "tools/call", {"name": "web_fetch",
            "arguments": {"urls": chunk, "full_content": True}})
        if "error" in b:
            print("ERR batch", i, b.get("error"), flush=True)
            continue
        texts = [c.get("text", "") for c in b.get("result", {}).get("content", []) if c.get("type") == "text"]
        joined = "\n".join(texts)
        try:
            data = json.loads(joined)
        except Exception:
            data = {}
        items = data.get("results", data if isinstance(data, list) else [])
        for it in (items if isinstance(items, list) else []):
            ex = it.get("excerpts") or []
            fc = it.get("full_content") or ""
            summary = "\n".join(ex)[:700] if ex else fc[:700]
            results.append({"url": it.get("url"), "title": it.get("title"),
                            "summary": summary})
        print("batch", i//BATCH, "ok", len(items), flush=True)
    with open("fetched.json", "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=1)
    print("total:", len(results))

if __name__ == "__main__":
    main()
