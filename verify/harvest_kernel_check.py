#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
源头采料内核离线自检（v0.3.1）：复刻 SourceHarvestEngine 的三层去重 + 查询重写 +
SourceHealthStore 的能力探测 TTL / 降权算法，用固定样例验证行为。
不联网、不碰真凭证；只验算法逻辑，真机行为另测（B-02 三态）。
用法：python3 verify/harvest_kernel_check.py
"""
import sys, json, re, time, unicodedata

PASS = 0
if "--selftest" in sys.argv:
    import os as _os
    _os.sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
    from _selftest_lib import dual
    def _bad(d):
        p = d + "/verify/harvest_kernel_check.py"
        s = open(p, encoding="utf-8").read()
        s = s.replace("sys.exit(1 if FAIL else 0)", "FAIL += 1\nsys.exit(1 if FAIL else 0)", 1)
        open(p, "w", encoding="utf-8").write(s)
    sys.exit(dual(__file__, [], _bad, expect_good=0))

FAIL = 0

def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ✓ {name}")
    else:
        FAIL += 1
        print(f"  ✗ {name}  {detail}")

# ── 复刻 Kotlin 算法 ──────────────────────────────────────────
def khash(s: str) -> int:
    h = 7
    for c in s:
        h = (31 * h + ord(c)) & 0xFFFFFFFF
    return h

def edit_distance(a, b, limit=1):
    if a == b: return 0
    if abs(len(a) - len(b)) > limit: return limit + 1
    prev = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * len(b)
        row_min = cur[0]
        for j in range(1, len(b) + 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1,
                         prev[j - 1] + (0 if a[i - 1] == b[j - 1] else 1))
            row_min = min(row_min, cur[j])
        if row_min > limit: return limit + 1
        prev = cur
    return prev[len(b)]

def normalize_title(raw):
    s = raw.lower()
    s = re.sub(r"[《》【】\[\]（）()\"'’‘:：·\-—_.]", " ", s)
    s = re.sub(r"(完整版|高清版|迅雷下载|免费下载|种子|磁力链接|全集|最新|mp4|mkv|epub|pdf|txt)", " ", s)
    s = re.sub(r"提取码\s*\w+", " ", s)
    return re.sub(r"\s+", " ", s).strip()

def simhash(text):
    if len(text) < 2: return khash(text)
    bits = [0] * 64
    for i in range(len(text) - 1):
        t = khash(text[i:i + 2])
        for b in range(64):
            bits[b] += 1 if (t >> b) & 1 else -1
    fp = 0
    for b in range(64):
        if bits[b] > 0: fp |= 1 << b
    return fp

def hamming(a, b): return bin(a ^ b).count("1")

def grams(s): return set(s[i:i + 2] for i in range(len(s) - 1))

def jaccard(a, b):
    if not a or not b: return 0.0
    if a == b: return 1.0
    ga, gb = grams(a), grams(b)
    inter = len(ga & gb)
    union = len(ga | gb)
    return inter / union if union else 0.0

def rewrite_query(query, syn):
    raw = query.strip()
    if not raw: return raw
    expanded = []
    def add(x):
        if x and x not in expanded: expanded.append(x)
    kept = []
    def expand_token(tok):
        if not tok or tok in syn["stop"]: return
        kept.append(tok); add(tok)
        if syn["aliases"].get(tok.lower()): add(syn["aliases"][tok.lower()])
        if syn["aliases"].get(tok): add(syn["aliases"][tok])
        for canon in syn["typos"].values():
            if len(canon) >= 2 and edit_distance(tok, canon) <= 1: add(canon)
        for typo, canon in syn["typos"].items():
            if len(typo) >= 2 and edit_distance(tok, typo) <= 1: add(canon)
    for tok in re.split(r"\s+", raw):
        expand_token(tok)
    for tok in kept:
        for w in syn["synonyms"].get(tok, [])[:3]: add(w)
    out = [w for w in expanded if w and w not in syn["stop"]][:8]
    return " ".join(out) if out else raw

def latency_factor(ms):
    return 1.0 if ms <= 0 else max(0.5, 1.0 - ms / 30000.0)

def fail_factor(ok, fail, last_ok_ts, now):
    streak = max(0, fail - ok)
    if streak == 0 or (now - last_ok_ts) < 24 * 3600 * 1000: return 1.0
    return max(0.2, 0.85 ** streak)

# ── 样例 ─────────────────────────────────────────────────────
print("\n[1] SimHash 内容指纹")
a = "三体全集 刘慈欣 科幻小说 完整版"
b = "三体全集 刘慈欣 科幻小说 高清版"
c = "机器学习 深度学习 人工智能 教程"
check("近似标题汉明≤3", hamming(simhash(normalize_title(a)), simhash(normalize_title(b))) <= 3,
      f"ham={hamming(simhash(normalize_title(a)), simhash(normalize_title(b)))}")
check("无关标题汉明>3", hamming(simhash(normalize_title(a)), simhash(normalize_title(c))) > 3,
      f"ham={hamming(simhash(normalize_title(a)), simhash(normalize_title(c)))}")

print("\n[2] Jaccard 语义验证")
check("去噪后同物≥0.8", jaccard(normalize_title(a), normalize_title(b)) >= 0.8,
      f"j={jaccard(normalize_title(a), normalize_title(b)):.2f}")
check("异物<0.8", jaccard(normalize_title(a), normalize_title(c)) < 0.8,
      f"j={jaccard(normalize_title(a), normalize_title(c)):.2f}")

print("\n[3] 查询重写")
syn = {
    "aliases": {"百度云": "百度网盘", "bd": "百度网盘", "epub": "电子书"},
    "synonyms": {"三体": ["刘慈欣", "三体三部曲"], "机器学习": ["深度学习", "人工智能"]},
    "stop": ["完整版", "全集", "高清"],
    "typos": {"机气学习": "机器学习", "周杰轮": "周杰伦"},
}
r1 = rewrite_query("三体 完整版", syn)
check("停用词去除", "完整版" not in r1 and "三体" in r1, r1)
r2 = rewrite_query("bd", syn)
check("别名归一追加", "百度网盘" in r2 and "bd" in r2, r2)
r3 = rewrite_query("机气学习", syn)
check("纠错命中", "机器学习" in r3, r3)
r4 = rewrite_query("三体", syn)
check("同义扩展≤3", "刘慈欣" in r4 and "三体三部曲" in r4, r4)
r5 = rewrite_query("xyz不存在", syn)
check("无命中保留原词", r5 == "xyz不存在", r5)

print("\n[4] 能力探测 TTL + 降权")
factor = latency_factor(30000)
check("30s 耗时降到 0.5", abs(factor - 0.5) < 1e-6, str(factor))
check("0ms 耗时不降权", latency_factor(0) == 1.0)
now = int(time.time() * 1000)
check("24h 内成功不降权", fail_factor(0, 5, now - 1000, now) == 1.0)
check("陈旧连续失败降权", fail_factor(0, 4, now - 25 * 3600 * 1000, now) < 0.6)

print(f"\n结果：{PASS} PASS / {FAIL} FAIL")
sys.exit(1 if FAIL else 0)
