#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""真源登记闸（core-8 M1/M5 的执行面）。

背景：M1 要求"每类事实只在一个文件权威定义，项目应维护一份唯一真源登记表"。
此前仓内只有条文、没有表，也没有任何机检回答"某个规划类文档到底在不在真源位"。
后果是「缺席即通过」——文档躺在聊天目录里，所有检查脚本都扫不到它，全绿。

本闸只回答一个问题：**该登记的规划类文档，登记了没有。**

判定四类（任一成立即 rc=1）：
  UNREGISTERED   仓内规划类文档没出现在登记表里
  DANGLING       表里登记的 TRUTH 路径不存在（改名/移动没先改表）
  DUAL-TRUTH     同一主题出现两条 TRUTH（等于两个真源）
  MISSING-TRUTH  「应有真源」清单里的主题还没有 TRUTH

用法：
    python3 docs/判定/registry_check.py           # 判定（rc=0 落地 / 1 有缺口 / 2 表缺失）
    python3 docs/判定/registry_check.py <仓根>
    python3 docs/判定/registry_check.py --selftest  # 反判据：造一份未登记文档，本闸必须自己红

反判据说明：--selftest 会临时在 docs/ 放一个未登记文件，验证本闸能抓到；
抓不到即判"闸是假的"，rc=1。跑完自动删除临时文件。
"""

import os
import re
import sys

REGISTRY = "docs/真源登记表.md"
# 文件名命中即视为"规划/施工类文档"，必须登记
CANDIDATE_RE = re.compile(r"(规划|方案|总纲|施工|MASTER|细则|架构)")
# 这些目录下的东西不进候选（归档稿、登记表自身、判定规则本体）
SKIP_DIRS = ("ARCHIVE", "archive", "判定")
SKIP_FILES = ("真源登记表.md",)

PATH_RE = re.compile(r"`([^`\n]+\.md)`")
ROW_RE = re.compile(r"^\s*\|")


def read_text(p):
    with open(p, "r", encoding="utf-8") as f:
        return f.read()


def split_cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def parse_registry(root):
    """解析登记表，返回 (entries, expect, conflicts).

    entries: [{theme,path,kind,owner}]  kind ∈ TRUTH/DERIVED/HISTORICAL
    expect:  [{theme,path}]  来自「应有真源」小节
    """
    p = os.path.join(root, REGISTRY)
    if not os.path.isfile(p):
        return None, None, None
    lines = read_text(p).splitlines()
    entries, expect = [], []
    section = None
    for ln in lines:
        if ln.startswith("## "):
            if "应有真源" in ln:
                section = "expect"
            elif "真源清单" in ln:
                section = "list"
            elif "变更规则" in ln:
                section = None
            continue
        if not ROW_RE.match(ln):
            continue
        cells = split_cells(ln)
        if len(cells) < 3:
            continue
        if set(cells[0]) <= set("-: "):        # 表头分隔行
            continue
        m = PATH_RE.search(ln)
        if not m:
            continue
        path = m.group(1)
        if section == "expect":
            expect.append({"theme": cells[0], "path": path})
        elif section == "list":
            kind = cells[2].upper()
            if kind not in ("TRUTH", "DERIVED", "HISTORICAL"):
                kind = "UNKNOWN"
            entries.append({"theme": cells[0], "path": path, "kind": kind,
                            "owner": cells[3] if len(cells) > 3 else ""})
    return entries, expect, None


def scan_candidates(root):
    """扫仓内 docs/ 下所有规划类 md，返回相对仓根的路径列表。"""
    out = []
    base = os.path.join(root, "docs")
    for dirpath, dirnames, filenames in os.walk(base):
        rel = os.path.relpath(dirpath, root)
        parts = rel.split(os.sep)
        if any(d in parts for d in SKIP_DIRS):
            continue
        for fn in filenames:
            if not fn.endswith(".md") or fn in SKIP_FILES:
                continue
            if CANDIDATE_RE.search(fn):
                out.append(os.path.relpath(os.path.join(dirpath, fn), root).replace(os.sep, "/"))
    return sorted(out)


def check(root):
    entries, expect, err = parse_registry(root)
    if err is None and entries is None:
        return {"ok": False, "code": 2, "reason": "登记表不存在：%s" % REGISTRY, "issues": []}

    issues = []
    registered = {e["path"] for e in entries}

    # 1 UNREGISTERED
    for c in scan_candidates(root):
        if c not in registered and not any(e["path"].endswith(c) for e in entries):
            issues.append({"type": "UNREGISTERED", "path": c,
                           "hint": "规划类文档未登记真源；先登记再落仓"})

    # 2 DANGLING
    for e in entries:
        if e["kind"] == "TRUTH" and not os.path.exists(os.path.join(root, e["path"])):
            issues.append({"type": "DANGLING", "path": e["path"],
                           "hint": "登记的 TRUTH 路径不存在（改名/移动须先改表）"})

    # 3 DUAL-TRUTH
    truth_by_theme = {}
    for e in entries:
        if e["kind"] == "TRUTH":
            truth_by_theme.setdefault(e["theme"], []).append(e["path"])
    for theme, paths in truth_by_theme.items():
        if len(paths) > 1:
            issues.append({"type": "DUAL-TRUTH", "path": " | ".join(paths),
                           "hint": "主题「%s」有 %d 条 TRUTH，必须裁到一条" % (theme, len(paths))})

    # 4 MISSING-TRUTH
    for x in (expect or []):
        if x["theme"] not in truth_by_theme:
            issues.append({"type": "MISSING-TRUTH", "path": x["path"],
                           "hint": "应有真源「%s」未立（期望路径 %s）" % (x["theme"], x["path"])})

    return {"ok": not issues, "code": 0 if not issues else 1,
            "issues": issues, "entries": len(entries), "candidates": len(scan_candidates(root))}


def selftest(root):
    """反判据：造一份未登记文档，本闸必须抓得到；抓不到说明闸是假的。"""
    probe = "docs/_selftest-未登记方案.md"
    abs_probe = os.path.join(root, probe)
    try:
        with open(abs_probe, "w", encoding="utf-8") as f:
            f.write("# 反判据探针\n\n本文件由 registry_check.py --selftest 临时创建。\n")
        res = check(root)
        hit = any(i["type"] == "UNREGISTERED" and i["path"].endswith("_selftest-未登记方案.md")
                  for i in res["issues"])
    finally:
        if os.path.exists(abs_probe):
            os.remove(abs_probe)
    if hit:
        print("反判据成立：未登记文档被抓到 UNREGISTERED（rc 应为 1）")
        return 0
    print("反判据失败：造了未登记文档却抓不到 —— 闸是假的")
    return 1


def main(argv):
    selftest_mode = "--selftest" in argv
    args = [a for a in argv[1:] if not a.startswith("-")]
    root = args[0] if args else os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    if not os.path.isdir(os.path.join(root, "docs")):
        print("仓根不对，未找到 docs/: %s" % root)
        return 2
    if selftest_mode:
        return selftest(root)

    r = check(root)
    if r.get("code") == 2:
        print(r["reason"])
        return 2
    print("登记条目=%d 候选文档=%d 缺口=%d" % (r["entries"], r["candidates"], len(r["issues"])))
    for i in r["issues"]:
        print("  [%s] %s  —— %s" % (i["type"], i["path"], i["hint"]))
    print("结论：%s" % ("PASS（全部规划类文档均已登记，无悬空/双真源/缺真源）" if r["ok"] else "FAIL（见上）"))
    return r["code"]


if __name__ == "__main__":
    sys.exit(main(sys.argv))
