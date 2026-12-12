#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
装载自证（INSTR-iAn-20261212-107 §1③）——一条命令说清"装在哪、缺哪些"。

三条判据（令 §1③）：
  ① 每个技能落点存在（真源 21 = 通用 18 + tvbox 3）
  ② 入口文件与仓内一致（sha256 相同；软链解引用后比）
     —— 有 SKILL.md 比 SKILL.md；无 SKILL.md 的工程库（foundry-core/pan-registry/tvbox-core）比 manifest.json
  ③ 规则 4 件齐（core-8 / 施工纪律 / 判定真源 / zh-style）

三态（M-R60 不折叠）：PASS=全齐 / FAIL=缺项或分叉 / UNKNOWN=根读不到（rc=2）。

用法：
  python3 verify/loadout_selfcheck.py
  python3 verify/loadout_selfcheck.py --summary-json
  python3 verify/loadout_selfcheck.py --skills-root P --rules-root P --source-root P
"""
import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone, timedelta

GENERIC = ["ad-audit", "artifact-store", "cred-vault", "diag-ops", "download-probe",
           "foundry", "foundry-core", "inspect-hub", "learn-hub", "machine-bootstrap",
           "market-verify", "pan-registry", "push-safe", "seagull-pentest", "share-parser",
           "skill-sync-check", "space-hub", "transfer-poll"]
TVBOX = ["probe-hub", "tvbox-core", "tvbox-pipeline"]
RULES = ["core-8", "施工纪律", "判定真源", "zh-style"]


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def entry(d):
    """技能入口文件：优先 SKILL.md，工程库用 manifest.json。"""
    for name in ("SKILL.md", "manifest.json"):
        p = os.path.join(d, name)
        if os.path.isfile(p):
            return p
    return None


def compare(local, source):
    """返回 (状态, 详情)。软链指向真源视为 EQ。"""
    if not os.path.isdir(local):
        return "MISS", "本地落点不存在"
    if not os.path.isdir(source):
        return "NO_SOURCE", "真源不存在（无法判定）"
    if os.path.realpath(local) == os.path.realpath(source):
        return "EQ", "软链指向真源"
    le, se = entry(local), entry(source)
    if le is None or se is None:
        return "UNKNOWN", "入口文件缺失（local=%s source=%s）" % (bool(le), bool(se))
    hl, hs = sha(le), sha(se)
    if hl == hs:
        return "EQ", os.path.basename(le)
    return "FORK", "%s local=%s src=%s" % (os.path.basename(le), hl[:8], hs[:8])


def run(skills_root, rules_root, source_root):
    rows = []
    for name in GENERIC:
        st, det = compare(os.path.join(skills_root, name),
                          os.path.join(source_root, "通用层", "skills", name))
        rows.append(("技能", name, st, det))
    for name in TVBOX:
        st, det = compare(os.path.join(skills_root, name),
                          os.path.join(source_root, "能力层", "tvbox", "skills", name))
        rows.append(("技能", name, st, det))
    for name in RULES:
        lp = os.path.join(rules_root, name + ".md")
        sp = os.path.join(source_root, "通用层", "rules", name + ".md")
        if not os.path.isfile(lp):
            st, det = "MISS", "本地规则缺"
        elif not os.path.isfile(sp):
            st, det = "NO_SOURCE", "真源规则缺（无法判定）"
        elif os.path.realpath(lp) == os.path.realpath(sp):
            st, det = "EQ", "软链指向真源"
        else:
            hl, hs = sha(lp), sha(sp)
            st, det = ("EQ" if hl == hs else "FORK"), "%s/%s" % (hl[:8], hs[:8])
        rows.append(("规则", name, st, det))

    miss = [r for r in rows if r[2] == "MISS"]
    fork = [r for r in rows if r[2] == "FORK"]
    unk = [r for r in rows if r[2] in ("NO_SOURCE", "UNKNOWN")]
    ok = [r for r in rows if r[2] == "EQ"]
    verdict = "UNKNOWN" if (not os.path.isdir(skills_root) or not os.path.isdir(rules_root)) \
        else ("FAIL" if (miss or fork) else "PASS")
    return {
        "verdict": verdict,
        "summary": {"应装": len(rows), "一致": len(ok), "缺": len(miss),
                    "分叉": len(fork), "无法判定": len(unk)},
        "missing": ["%s:%s" % (r[0], r[1]) for r in miss],
        "forked": ["%s:%s" % (r[0], r[1]) for r in fork],
        "unknown": ["%s:%s" % (r[0], r[1]) for r in unk],
        "rows": [{"kind": r[0], "name": r[1], "status": r[2], "detail": r[3]} for r in rows],
        "roots": {"skills": skills_root, "rules": rules_root, "source": source_root},
        "ts": datetime.now(timezone(timedelta(hours=8))).isoformat(),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skills-root", default=os.path.expanduser("~/.codebuddy/skills"))
    ap.add_argument("--rules-root", default=os.path.expanduser("~/.codebuddy/rules"))
    ap.add_argument("--source-root", default="/workspace/520-full")
    ap.add_argument("--summary-json", action="store_true")
    a = ap.parse_args()
    r = run(a.skills_root, a.rules_root, a.source_root)
    if a.summary_json:
        print(json.dumps(r, ensure_ascii=False))
    else:
        print("=== 装载自证 %s ===" % r["verdict"])
        print("根: skills=%s rules=%s source=%s" %
              (r["roots"]["skills"], r["roots"]["rules"], r["roots"]["source"]))
        for row in r["rows"]:
            print("  %-4s %-20s %-10s %s" %
                  (row["kind"], row["name"], row["status"], row["detail"]))
        s = r["summary"]
        print("汇总: 应装%d 一致%d 缺%d 分叉%d 无法判定%d" %
              (s["应装"], s["一致"], s["缺"], s["分叉"], s["无法判定"]))
        print("缺: %s ｜ 分叉: %s ｜ 无法判定: %s" %
              (",".join(r["missing"]) or "无", ",".join(r["forked"]) or "无",
               ",".join(r["unknown"]) or "无"))
    return {"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[r["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
