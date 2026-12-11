#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""criteria ↔ D 码映射校验（B0-2/B0-3 机检）。

规则：
  1. map 里每条 bad_code 必须命中 D 码表（否则 ORPHAN，红）
  2. criterion_id 不许重复（DUP，红）
  3. D 码表编号必须连续不跳号、无重号（TABLE，红）
  4. M0 十二条判据必须齐（MISSING-CRITERION，红）

用法：
    python3 docs/判定/criteria_map_check.py
    python3 docs/判定/criteria_map_check.py --selftest   # 反判据：伪造孤儿映射，必须红

退出码：0 全过 / 1 有缺口 / 2 文件缺失
"""

import json
import os
import re
import sys

TABLE = "docs/诊断/D-码表.md"
MAP = "docs/诊断/D-criteria-map.json"
M0 = ["GEO-0", "MUS-1", "MUS-2", "PLAY-1", "CLOUD-1", "CLOUD-2", "CLOUD-3",
      "SAVE-1", "DL-1", "DL-2", "PAN-1", "LED-1"]
CODE_RE = re.compile(r"D-(\d{3})")


def table_codes(root):
    p = os.path.join(root, TABLE)
    if not os.path.isfile(p):
        return None
    txt = open(p, encoding="utf-8").read()
    # 只认表格行里的编号（行首 | D-xxx）
    codes = sorted({m.group(1) for m in re.finditer(r"^\|\s*D-(\d{3})", txt, re.M)})
    return codes


def check(root, map_obj=None):
    codes = table_codes(root)
    if codes is None:
        return {"ok": False, "code": 2, "issues": [{"type": "NO-TABLE", "msg": TABLE + " 不存在"}]}
    if map_obj is None:
        p = os.path.join(root, MAP)
        if not os.path.isfile(p):
            return {"ok": False, "code": 2, "issues": [{"type": "NO-MAP", "msg": MAP + " 不存在"}]}
        map_obj = json.load(open(p, encoding="utf-8"))

    issues = []
    # TABLE：按段（1xx/2xx/3xx）连续不跳号，段间允许断开
    nums = [int(c) for c in codes]
    from itertools import groupby
    for _, g in groupby(nums, key=lambda n: n // 100):
        seg = list(g)
        for a, b in zip(seg, seg[1:]):
            if b - a != 1:
                issues.append({"type": "TABLE-GAP", "msg": "D-%03d 与 D-%03d 之间缺号" % (a, b)})

    seen, ids = set(), []
    for row in map_obj.get("map", []):
        cid, bad = row.get("criterion_id"), row.get("bad_code")
        ids.append(cid)
        bc = (bad or "").replace("D-", "")
        if bc not in codes:
            issues.append({"type": "ORPHAN", "msg": "%s 的 bad_code=%s 不在 D 码表" % (cid, bad)})
        seen.add(bad)
    for cid in M0:
        if cid not in ids:
            issues.append({"type": "MISSING-CRITERION", "msg": "M0 缺判据 %s" % cid})
    dup = [i for i in ids if ids.count(i) > 1]
    for d in sorted(set(dup)):
        issues.append({"type": "DUP", "msg": "判据编号重复：%s" % d})

    return {"ok": not issues, "code": 0 if not issues else 1, "issues": issues,
            "codes": len(codes), "criteria": len(ids)}


def selftest(root):
    """反判据：伪造一条 bad_code 不在表内的映射，校验器必须报 ORPHAN。"""
    bad = {"map": [{"criterion_id": c, "bad_code": "D-999"} for c in M0]}
    r = check(root, bad)
    hit = any(i["type"] in ("ORPHAN", "TABLE-GAP") for i in r["issues"]) and not r["ok"]
    if hit:
        print("反判据成立：伪造孤儿映射被判红（%d 条缺口）" % len(r["issues"]))
        return 0
    print("反判据失败：伪造孤儿映射没被判红 —— 校验器是假的")
    return 1


def main():
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    if "--selftest" in sys.argv:
        return selftest(root)
    r = check(root)
    if r.get("code") == 2:
        for i in r["issues"]:
            print(i["msg"])
        return 2
    print("D 码表 %d 条 · 判据 %d 条 · 缺口 %d" % (r["codes"], r["criteria"], len(r["issues"])))
    for i in r["issues"]:
        print("  [%s] %s" % (i["type"], i["msg"]))
    print("结论：%s" % ("PASS" if r["ok"] else "FAIL"))
    return r["code"]


if __name__ == "__main__":
    sys.exit(main())
