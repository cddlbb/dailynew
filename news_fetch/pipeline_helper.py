#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""日报流水线辅助工具：把「采集建库 / 翻译 / 生成」拆成独立短会话时的粘合层。

设计目的：让 LLM 会话之间用文件传递机械数据，而不是把上百条英文明细
反复塞进同一个会话上下文（上下文膨胀 -> 超大请求 -> 网关 502 断连）。

子命令：
  clean                       把 headlines_clean.json 规范化并生成 stem。
  theme-scan                  输出标题清单+词频，供短会话快速识别当日主题。
  set-theme <file>            从文件读取 THEME 列表写回 build_headlines.py。
  missing                     统计当前 MISSING 条数并导出本批待译明细到
                              missing_batch.json（默认每批 BATCH=40 条）。
  missing-count               只打印 MISSING 总数，不写文件。
  apply <translations.json>   把 {"url": [标题, 摘要]} 合并进 zh_rss.py 的 T 字典。
  verify                      运行 build + gen，确认 missing 0 并生成日报。

所有输出都带明确的 KEY=VALUE 行，便于 shell/LMM 解析。
"""
import json
import os
import re
import sys
import collections

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
os.chdir(BASE)

CLEAN = "headlines_clean.json"
BATCH_FILE = "missing_batch.json"
BATCH_SIZE = 40
CATS = ("general", "business", "tech")


def nkey(url):
    p = url.rstrip("/").lower()
    for s in ("https://", "http://"):
        if p.startswith(s):
            return p[len(s):]
    return p


def load_translations():
    """合并 zh_a..zh_p + zh_rss 的 T 字典（与 build_headlines.py 一致）。"""
    T = {}
    for name in "abcdefghijklmnop":
        mod = "zh_" + name
        try:
            m = __import__(mod)
            for k, v in m.T.items():
                T[k] = v
        except ImportError:
            pass
    try:
        import zh_rss
        for k, v in zh_rss.T.items():
            T[k] = v
    except ImportError:
        pass
    return T


def load_drop_move():
    """复用 build_headlines.py 的 DROP / MOVE，保证 MISSING 判定一致。"""
    try:
        import build_headlines as bh
        drop = {(nkey(u), c) for u, c in bh.DROP}
        move = {nkey(u): c for u, c in bh.MOVE.items()}
        return drop, move
    except Exception:
        return set(), {}


def collect_missing():
    """返回当前所有 MISSING 条目（含 media/cat/url/title/excerpt）。"""
    d = json.load(open(CLEAN, encoding="utf-8"))
    tk = {nkey(k): v for k, v in load_translations().items()}
    drop, _ = load_drop_move()
    miss = []
    for cat in CATS:
        for it in d.get("sections", {}).get(cat, []):
            k = nkey(it["url"])
            if (k, cat) in drop:
                continue
            if k not in tk:
                miss.append({
                    "media": it.get("media", ""),
                    "cat": cat,
                    "url": it["url"],
                    "title": it.get("title", ""),
                    "excerpt": it.get("excerpt", ""),
                })
    return miss


def cmd_clean():
    d = json.load(open(CLEAN, encoding="utf-8"))
    print("CLEAN_DATE=%s" % d.get("date", ""))
    for cat in CATS:
        n = len(d.get("sections", {}).get(cat, []))
        print("CLEAN_%s=%d" % (cat.upper(), n))


def cmd_theme_scan():
    d = json.load(open(CLEAN, encoding="utf-8"))
    titles = []
    words = collections.Counter()
    stop = set("the a an of to in on for and or with is are as at by from "
               "its his her their this that it be new says say after over "
               "amid into than not but will we you they he she".split())
    for cat in CATS:
        for it in d.get("sections", {}).get(cat, []):
            t = it.get("title", "")
            if t:
                titles.append("[%s/%s] %s" % (it.get("media", ""), cat, t))
                for w in re.findall(r"[a-zA-Z][a-zA-Z'-]+", t.lower()):
                    if len(w) > 3 and w not in stop:
                        words[w] += 1
    print("=== TITLES (%d) ===" % len(titles))
    for line in titles:
        print(line)
    print("=== TOP_WORDS ===")
    print(" ".join("%s:%d" % (w, c) for w, c in words.most_common(60)))


def cmd_set_theme(path):
    lines = open(path, encoding="utf-8").read().splitlines()
    words = []
    for ln in lines:
        ln = ln.strip().lstrip("-").strip()
        if not ln or ln.startswith("#"):
            continue
        words.extend([w.strip() for w in ln.replace(",", " ").split() if w.strip()])
    if not words:
        print("SET_THEME=0 ERROR=no words")
        return
    # 去重保序
    seen = set()
    words = [w for w in words if not (w in seen or seen.add(w))]
    src = open("build_headlines.py", encoding="utf-8").read()
    new_block = "THEME = [\n" + "\n".join('    "%s",' % w for w in words) + "\n]"
    new_src, n = re.subn(r"THEME = \[.*?\n\]", new_block, src,
                         count=1, flags=re.S)
    if n != 1:
        print("SET_THEME=0 ERROR=regex failed")
        return
    open("build_headlines.py", "w", encoding="utf-8").write(new_src)
    print("SET_THEME=%d" % len(words))


def cmd_missing():
    miss = collect_missing()
    batch = miss[:BATCH_SIZE]
    json.dump(batch, open(BATCH_FILE, "w"), ensure_ascii=False, indent=1)
    print("MISSING_TOTAL=%d" % len(miss))
    print("BATCH_SIZE=%d" % len(batch))
    print("BATCH_FILE=%s" % BATCH_FILE)


def cmd_missing_count():
    print("MISSING_TOTAL=%d" % len(collect_missing()))


def cmd_apply(path):
    data = json.load(open(path, encoding="utf-8"))
    if not isinstance(data, dict):
        print("APPLIED=0 ERROR=expect json object")
        return
    lines = open("zh_rss.py", encoding="utf-8").read().splitlines()
    # 定位 T 字典闭合括号（最后一个单独成行的 }）
    close = None
    for i in range(len(lines) - 1, -1, -1):
        if lines[i].strip() == "}":
            close = i
            break
    if close is None:
        print("APPLIED=0 ERROR=no closing brace")
        return
    existing = {nkey(k) for k in load_translations()}
    added = 0
    skipped = 0
    new_lines = []
    for url, pair in data.items():
        if nkey(url) in existing:
            skipped += 1
            continue
        if isinstance(pair, (list, tuple)) and len(pair) >= 2:
            title, summary = pair[0], pair[1]
        else:
            skipped += 1
            continue
        new_lines.append("%s: (%r, %r)," % (json.dumps(url, ensure_ascii=False),
                                            title, summary))
        existing.add(nkey(url))
        added += 1
    lines[close:close] = new_lines
    # 原子写
    tmp = "zh_rss.py.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    os.replace(tmp, "zh_rss.py")
    print("APPLIED=%d SKIPPED=%d" % (added, skipped))


def cmd_verify():
    import subprocess
    r1 = subprocess.run([sys.executable, "-I", "build_headlines.py"])
    if r1.returncode != 0:
        print("VERIFY=FAILED stage=build")
        sys.exit(1)
    r2 = subprocess.run([sys.executable, "-I", "gen_headlines.py"])
    if r2.returncode != 0:
        print("VERIFY=FAILED stage=gen")
        sys.exit(1)
    print("VERIFY=OK")


def main():
    if len(sys.argv) < 2:
        print("USAGE pipeline_helper.py <cmd> [arg]")
        sys.exit(1)
    cmd = sys.argv[1]
    if cmd == "clean":
        cmd_clean()
    elif cmd == "theme-scan":
        cmd_theme_scan()
    elif cmd == "set-theme":
        cmd_set_theme(sys.argv[2])
    elif cmd == "missing":
        cmd_missing()
    elif cmd == "missing-count":
        cmd_missing_count()
    elif cmd == "apply":
        cmd_apply(sys.argv[2])
    elif cmd == "verify":
        cmd_verify()
    else:
        print("UNKNOWN_CMD=%s" % cmd)
        sys.exit(1)


if __name__ == "__main__":
    main()
