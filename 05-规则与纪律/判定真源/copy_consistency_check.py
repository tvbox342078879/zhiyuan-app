#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""副本一致性检查（T9 原型）：仓内同一条文的多个副本必须一致。

背景：仓内同时存在三份 core-8.md，条数 19 / 20 / 20，拿旧副本判会得出错误结论
（2026-12-09 实际发生过一次：用 docs/core-8.md 判出"B-20 不存在"）。

规则：
  · 同名真源文件（core-8.md / 施工纪律.md）在仓内出现多份时，
    条数、末号、每条尾注 V-xxx 集合必须完全一致
  · 不一致 → 判红，并指名哪份漂移、差哪几条
  · 判定时以"被口径机检扫描的那份"为基准，其余副本必须对齐它

用法：
    python3 docs/判定/copy_consistency_check.py
    python3 docs/判定/copy_consistency_check.py <仓根>

退出码：0 一致；1 有漂移；2 找不到任何副本
"""
import os
import re
import sys

TARGETS = {
    "core-8.md": r"^\s*(\d+)\.\s+\*\*(B-\d+)",
    "施工纪律.md": r"^\s*(\d+)\.\s+\*\*(S-\d+)",
}
VRE = re.compile(r"V-[A-Z0-9-]+")


def scan(path, pat):
    ids, vs = [], []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            m = re.match(pat, line)
            if m:
                ids.append(m.group(2))
            vs += VRE.findall(line)
    return ids, sorted(set(vs))


def main(root="."):
    root = os.path.abspath(root)
    found_any = False
    red = 0
    for fname, pat in TARGETS.items():
        copies = []
        for dp, dn, fs in os.walk(root):
            if "/.git" in dp:
                continue
            if fname in fs:
                copies.append(os.path.join(dp, fname))
        copies.sort()
        if not copies:
            print(f"[跳过] 仓内无 {fname}")
            continue
        found_any = True
        print(f"\n【{fname}】找到 {len(copies)} 份")
        data = {}
        for c in copies:
            ids, vs = scan(c, pat)
            data[c] = (ids, vs)
            rel = os.path.relpath(c, root)
            print(f"  {rel:<48} 条数={len(ids):<3} 末条={ids[-1] if ids else '-':<6} V数={len(vs)}")
        # 以"条数最多"者为基准（通常是被机检扫描的最新真源）
        base = max(data, key=lambda k: len(data[k][0]))
        bids, bvs = data[base]
        print(f"  基准 = {os.path.relpath(base, root)}（条数最多）")
        for c, (ids, vs) in data.items():
            if c == base:
                continue
            rel = os.path.relpath(c, root)
            miss = [i for i in bids if i not in ids]
            extra = [i for i in ids if i not in bids]
            vmiss = [v for v in bvs if v not in vs]
            if miss or extra or vmiss:
                red += 1
                print(f"  ✗ DRIFT {rel}")
                if miss:
                    print(f"      缺条：{', '.join(miss)}")
                if extra:
                    print(f"      多出：{', '.join(extra)}")
                if vmiss:
                    print(f"      缺判据号：{', '.join(vmiss)}")
            else:
                print(f"  ✓ {rel} 与基准一致")

    print()
    if not found_any:
        print("判 UNKNOWN：仓内找不到待比对的真源副本。")
        return 2
    if red:
        print(f"判红：{red} 份副本漂移。按 M1/M5，副本必须对齐真源，不许拿旧副本判规则。")
        return 1
    print("判绿：所有副本一致。")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "."))
