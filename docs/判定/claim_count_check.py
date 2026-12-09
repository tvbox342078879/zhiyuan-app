#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""条数声明一致性检查（T9b）：文中写的"B-01…B-0n"必须等于真源实际条数。

背景：T9 只比"条文文件的条数与末号"，扫不到散落在文档里的**条数声明**。
2026-12-09 实测：条文已对齐 20 条 / 12 条，但 COLD_START、handoff_latest、
PANORAMA、registry、core-8 头部仍写着 B-01…B-19 / S-01…S-11。
新人第一眼看到的是这些旧数，等于 T9 白做。

规则：
  · 真源条数**现算**（数 boot/rules/ 里 "N. **B-xx" 这类条目行），不写死
  · 只认区间写法（… / ... / — / – / ~），终点须为两位数字；枚举 "S-01/S-03" 与占位 "B-0n" 都不误报
  · 声明终点 ≠ 真源末号 → 红
  · 分区判定：本仓责任区（docs/、boot/rules/、boot/PANORAMA.md、05-规则与纪律/、scripts/）
    红即 rc=1；520 镜像区（boot/judge/、boot/skills/ 等）只报 WARN 不计 rc
    —— 镜像不许手改，必须回 520 真源改后 judge_sync 同步
  · 历史归档 archive/、判定真源自身目录 判 N/A

用法：
    python3 docs/判定/claim_count_check.py
    python3 docs/判定/claim_count_check.py <仓根>

退出码：0 责任区全一致；1 责任区有漂移；2 找不到真源（无法判定）
"""
import os
import re
import sys

SRC = {
    "B": ("boot/rules/core-8.md", r"^\s*\d+\.\s+\*\*(B-\d+)"),
    "S": ("boot/rules/施工纪律.md", r"^\s*\d+\.\s+\*\*(S-\d+)"),
}
DECL = re.compile(r"(B|S)-01(?:…|\.{3}|—|–|~)([BS])-(\d{2})")
NA_DIRS = ("archive", ".git", "release/baseline")
BLOCK_DIRS = ("docs", "boot/rules", "05-规则与纪律", "scripts")
BLOCK_FILES = ("boot/PANORAMA.md",)


def truth(root):
    out = {}
    for pre, (rel, pat) in SRC.items():
        p = os.path.join(root, rel)
        if not os.path.isfile(p):
            return None
        ids = []
        with open(p, encoding="utf-8", errors="replace") as f:
            for line in f:
                m = re.match(pat, line)
                if m:
                    ids.append(m.group(1))
        if not ids:
            return None
        out[pre] = ids[-1]
    return out


def zone(rel_path):
    for f in BLOCK_FILES:
        if rel_path == f:
            return "block"
    for d in BLOCK_DIRS:
        if rel_path == d or rel_path.startswith(d + "/"):
            return "block"
    return "mirror"


def main(root="."):
    root = os.path.abspath(root)
    t = truth(root)
    if not t:
        print("判 UNKNOWN：找不到 boot/rules/ 真源，无法判定。")
        return 2
    print(f"真源末条：core-8={t['B']}  施工纪律={t['S']}（现算）\n")

    red, warn, na = 0, 0, 0
    for dp, dn, fs in os.walk(root):
        rel_dp = os.path.relpath(dp, root).replace(os.sep, "/")
        if rel_dp == ".":
            rel_dp = ""
        if any(rel_dp and (rel_dp == n or rel_dp.startswith(n + "/")) for n in NA_DIRS):
            continue
        for fn in sorted(fs):
            if not fn.endswith((".md", ".txt")):
                continue
            p = os.path.join(dp, fn)
            rel = (rel_dp + "/" + fn).lstrip("/")
            try:
                with open(p, encoding="utf-8", errors="replace") as f:
                    lines = f.readlines()
            except OSError:
                continue
            for no, line in enumerate(lines, 1):
                for m in DECL.finditer(line):
                    p1, p2, end = m.group(1), m.group(2), m.group(3)
                    if p1 != p2 or f"{p2}-{end}" == t[p1]:
                        continue
                    decl = f"{p1}-01…{p2}-{end}"
                    z = zone(rel)
                    if z == "block":
                        red += 1
                        print(f"✗ DRIFT {rel}:{no}  声明 {decl} ≠ 真源 {t[p1]}")
                    else:
                        warn += 1
                        print(f"· WARN  {rel}:{no}  声明 {decl} ≠ 真源 {t[p1]}（520 镜像区，回真源改）")

    print()
    if red:
        print(f"判红：责任区 {red} 处声明漂移（另 {warn} 处 520 镜像 WARN、{na} 处存档 N/A）。"
              "写了终点就有责任，声明必须等真源。")
        return 1
    print(f"判绿：责任区声明一致；{warn} 处 520 镜像 WARN 待 520 回真源改（不计入本闸）。")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "."))
