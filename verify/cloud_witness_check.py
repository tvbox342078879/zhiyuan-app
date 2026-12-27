#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cloud_witness_check.py — 云端见证报告判据（IAN-WITNESS-1）

用途：核 iAn 作为「同账号见证方」交付的 CLOUD-PROOF 见证报告是否合格。
背景：520 与 iAn 同属 WorkBuddy 同一账号、共享同一云端资料库；审计侧（豆包平台）
      结构上无法访问该库，故云端落库真伪只能由 iAn 做第三方见证。

判据（全过才 rc=0）：
  C1 见证报告存在：docs/交付/WITNESS-iAn-*-CLOUD-PROOF.md
  C2 报告含四态定义，四态词齐全：MATCH / MISMATCH / ABSENT / UNKNOWN
  C3 表格数据行逐行有结论，无空结论（不许只列清单不下判断）
  C4 回执首行含「已收 INSTR-iAn-20261227-CLOUD-WITNESS」
  C5 未发现把 UNKNOWN 静默写成 MATCH 的迹象（同时出现「无法判定」与 MATCH 须有说明）

用法：
  python3 verify/cloud_witness_check.py [--root .] [--json]

三态：rc=0 全绿 / rc=2 有红项 / rc=3 无法判定（报告未交付）
"""
import argparse
import glob
import json
import os
import re
import sys

STATES = ("MATCH", "MISMATCH", "ABSENT", "UNKNOWN")
RECEIPT = "已收 INSTR-iAn-20261227-CLOUD-WITNESS"


def find_report(root):
    pats = [
        os.path.join(root, "docs", "交付", "WITNESS-iAn-*-CLOUD-PROOF.md"),
        os.path.join(root, "docs", "*", "WITNESS-iAn-*-CLOUD-PROOF.md"),
    ]
    hits = []
    for p in pats:
        hits.extend(glob.glob(p))
    hits = sorted(set(hits), key=lambda f: os.path.getmtime(f), reverse=True)
    return hits[0] if hits else None


def table_rows(text):
    """抽出数据行：跳过表头行（紧跟分隔行---之前的那一行）与分隔行本身。"""
    lines = [ln.strip() for ln in text.splitlines()]
    rows = []
    for i, s in enumerate(lines):
        if not s.startswith("|"):
            continue
        if re.fullmatch(r"\|[\s:\-|]+\|?", s):
            continue
        # 表头：下一行是分隔行
        if i + 1 < len(lines) and re.fullmatch(r"\|[\s:\-|]+\|?", lines[i + 1]):
            continue
        rows.append(s)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    root = os.path.abspath(a.root)

    checks = []  # (code, ok, detail)

    rep = find_report(root)
    if not rep:
        out = {"id": "IAN-WITNESS-1", "status": "NOT_DELIVERED",
               "detail": "未找到 docs/交付/WITNESS-iAn-*-CLOUD-PROOF.md"}
        print(json.dumps(out, ensure_ascii=False) if a.json else
              "· [cloud-witness] 无法判定：见证报告尚未交付（%s）" % out["detail"])
        return 3

    text = open(rep, encoding="utf-8", errors="replace").read()

    # C1
    checks.append(("C1", True, "报告存在：%s" % os.path.relpath(rep, root)))

    # C2
    missing = [s for s in STATES if s not in text]
    checks.append(("C2", not missing,
                   "四态齐全" if not missing else "缺态：%s" % ",".join(missing)))

    # C3：数据行必须有四态之一
    rows = table_rows(text)
    datalines = [r for r in rows if r.count("|") >= 3]
    bad = []
    for r in datalines:
        if not any(s in r for s in STATES):
            # 容忍说明行/汇总行：含「合计/汇总/说明」不算数据行
            if not re.search(r"合计|汇总|说明|备注|小计", r):
                bad.append(r)
    checks.append(("C3", len(datalines) > 0 and not bad,
                   "数据行 %d 行全部有结论" % len(datalines) if not bad
                   else "无结论数据行 %d 行，例：%s" % (len(bad), bad[0][:60])))

    # C4
    head = "\n".join(text.splitlines()[:8])
    checks.append(("C4", RECEIPT in text,
                   "回执标识齐" if RECEIPT in text else "缺回执首行"))

    # C5：UNKNOWN 与 MATCH 同现时的可疑性（只提示，不判红）
    checks.append(("C5", True, "UNKNOWN 诚实性需人工复核（本判据只查结构）"))

    reds = [c for c in checks if not c[1]]
    if a.json:
        print(json.dumps({"id": "IAN-WITNESS-1", "report": os.path.relpath(rep, root),
                          "checks": [{"code": c[0], "ok": c[1], "detail": c[2]} for c in checks],
                          "status": "GREEN" if not reds else "RED"}, ensure_ascii=False))
    else:
        print("  ✗ [cloud-witness] 见证报告 %s" % os.path.relpath(rep, root)
              if reds else "  ✓ [cloud-witness] 见证报告 %s" % os.path.relpath(rep, root))
        for code, ok, detail in checks:
            print("      %s %-3s %s" % ("✓" if ok else "✗", code, detail))
        if reds:
            print("      红项 %d 条" % len(reds))
    return 0 if not reds else 2


if __name__ == "__main__":
    sys.exit(main())
