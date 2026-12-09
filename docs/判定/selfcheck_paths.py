#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""判定真源落仓自检：文中引用的路径必须指得回真实文件（J-00 悬空即红）。

用法：
    python3 docs/判定/selfcheck_paths.py            # 在仓根执行
    python3 docs/判定/selfcheck_paths.py <目录>     # 指定目录

规则：
  · 扫描 .md / .txt 中出现的文件名式路径（含中文路径）
  · 存在 → OK
  · 不存在但该行含"不在本仓 / 副本 / 520 通用层 / 项目文件" → N/A（已标归属，非落点）
  · 不存在且未标归属 → MISS，进程返回 1

退出码：0 无 MISS；1 有 MISS（不许提交）。
"""
import os
import re
import sys

EXEMPT = ("不在本仓", "副本", "520 通用层", "520 侧", "520 真源", "项目文件", "临时路径")
PAT = re.compile(r"`([^`]+)`|([\u4e00-\u9fa5A-Za-z0-9_./-]+\.(?:md|txt|json|py))")
SUFFIX = (".md", ".txt", ".json", ".py")


def main(root="."):
    root = os.path.abspath(root)
    miss = 0
    checked = 0
    for dirpath, _, files in os.walk(root):
        if "/.git" in dirpath or "/.tmp" in dirpath:
            continue
        for fn in sorted(files):
            if not fn.endswith((".md", ".txt")):
                continue
            path = os.path.join(dirpath, fn)
            rel = os.path.relpath(path, root)
            with open(path, encoding="utf-8", errors="replace") as f:
                for i, line in enumerate(f, 1):
                    for m in PAT.finditer(line):
                        cand = (m.group(1) or m.group(2) or "").strip()
                        if not cand or not cand.endswith(SUFFIX):
                            continue
                        if any(c in cand for c in " \t，。：；（）()"):
                            continue
                        checked += 1
                        abs_c = os.path.join(root, cand)
                        if os.path.exists(abs_c):
                            print(f"OK   {rel}:{i}  {cand}")
                        elif os.path.exists(cand):
                            print(f"OK   {rel}:{i}  {cand}")
                        elif cand.startswith(("/tmp/", "tmp/")):
                            print(f"N/A  {rel}:{i}  {cand}  (临时路径，非落点)")
                        elif any(k in line for k in EXEMPT):
                            print(f"N/A  {rel}:{i}  {cand}  (该行已标归属)")
                        else:
                            miss += 1
                            print(f"MISS {rel}:{i}  {cand}")
    print(f"\n合计引用 {checked} 处，MISS {miss} 处")
    if miss:
        print("判红：存在未标归属且指不回的引用 —— 按 J-00 悬空即红，不许提交。")
        return 1
    print("判绿：无悬空引用。")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "."))
