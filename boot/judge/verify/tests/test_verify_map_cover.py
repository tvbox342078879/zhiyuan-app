#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""INSTR-108 D 一致性哨兵：verify-map.json 覆盖率双向对账。

防的假绿：新增 test_*.py 忘挂 map → --changed 永远抓不到它 = 漏跑没名。
双向：① 每个 test 文件必须在某条 rule.tests 里有归属；② map 引用的测试名必须真实存在（防拼写/幽灵）。
源真：boot/judge/manifest/verify-map.json（唯一表）；测试目录 verify/tests/。
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MAP = os.path.join(ROOT, "manifest", "verify-map.json")
TDIR = os.path.join(ROOT, "verify", "tests")

PASS, FAIL = [], []


def ck(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print("  %s %s%s" % ("✓" if cond else "✗", name, (" — " + detail) if (detail and not cond) else ""))


if not os.path.isfile(MAP):
    print("✗ 缺 verify-map.json：%s" % MAP)
    sys.exit(1)
data = json.load(open(MAP, encoding="utf-8"))
rules = data.get("rules", [])
ck("map 有 rules 数组", isinstance(rules, list) and len(rules) > 0)
ck("末条兜底 '*' 存在", any(r.get("glob") == "*" for r in rules))
ck("兜底 tests 为空（回落全量，不静默跳过）",
   all(len(r.get("tests", [])) == 0 for r in rules if r.get("glob") == "*"))

tests = sorted(
    os.path.splitext(f)[0] for f in os.listdir(TDIR)
    if f.startswith("test_") and f.endswith(".py")
)
declared = set()
for r in rules:
    declared.update(r.get("tests", []))

# ① 每个真实测试必须有归属
orphan = [t for t in tests if t not in declared]
ck("全部测试均有 map 归属（无孤儿）", not orphan, "无归属=" + ",".join(orphan))
# ② map 引用的测试名必须真实存在（幽灵名=map 有洞/拼错）
ghost = sorted(d for d in declared if d not in tests and d != "*")
ck("map 引用的测试名全部真实存在（无幽灵）", not ghost, "幽灵=" + ",".join(ghost))

print("\n%d passed, %d failed（测试 %d / 声明 %d）" %
      (len(PASS), len(FAIL), len(tests), len(declared)))
sys.exit(1 if FAIL else 0)
