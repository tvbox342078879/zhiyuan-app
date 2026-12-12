#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
装载自证（INSTR-iAn-20261212-107 §1③ + 回单 6.1 整改）——一条命令说清"装在哪、缺哪些"。

三条判据（令 §1③）：
  ① 每个技能落点存在（真源 21 = 通用 18 + tvbox 3）
  ② 入口与仓内一致（sha256 相同；软链解引用后比）
     —— 有 SKILL.md 比 SKILL.md；工程库（foundry-core/pan-registry/tvbox-core）比 manifest.json
  ③ 规则 4 件齐（core-8 / 施工纪律 / 判定真源 / zh-style）

三态（M-R60 不折叠）：PASS=全齐 / FAIL=缺项或分叉 / UNKNOWN=根或真源读不到（rc=2）。

★ 回单 6.1 整改：真源路径**不写死绝对路径**——优先级
  --source-root > 环境变量 LOADOUT_SOURCE_ROOT > 脚本相对定位（<本仓>/../520-full）。
  真源不可达 → verdict UNKNOWN + 可执行提示（缺什么/怎么补），不退化成 25 个"无法判定"装成跑过。

用法：
  python3 verify/loadout_selfcheck.py
  python3 verify/loadout_selfcheck.py --source-root /path/to/520-full
  LOADOUT_SOURCE_ROOT=/path/to/520-full python3 verify/loadout_selfcheck.py
  python3 verify/loadout_selfcheck.py --summary-json
  python3 verify/loadout_selfcheck.py --selftest     # 含"真源指向不存在目录必须 UNKNOWN"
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

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)  # 业务仓根


def default_source_root():
    """真源定位：环境变量 > 仓旁 520-full > 同级 520pro 导出。不写死 /workspace。"""
    env = os.environ.get("LOADOUT_SOURCE_ROOT", "").strip()
    if env:
        return env
    for cand in (os.path.join(os.path.dirname(REPO), "520-full"),
                 os.path.join(REPO, "520-full"),
                 os.path.join(REPO, "boot", "judge")):
        if os.path.isdir(os.path.join(cand, "通用层", "skills")):
            return cand
    # 没找到也返回一个相对候选，让 run() 走 UNKNOWN 并给提示
    return os.path.join(os.path.dirname(REPO), "520-full")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def entry(d):
    for name in ("SKILL.md", "manifest.json"):
        p = os.path.join(d, name)
        if os.path.isfile(p):
            return p
    return None


def compare(local, source):
    if not os.path.isdir(local):
        return "MISS", "本地落点不存在"
    if not os.path.isdir(source):
        return "NO_SOURCE", "真源目录不存在"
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
    src_ok = (os.path.isdir(os.path.join(source_root, "通用层", "skills")) and
              os.path.isdir(os.path.join(source_root, "能力层", "tvbox", "skills")))
    rows = []
    if not src_ok:
        # 真源不可达：整批 UNKNOWN，不逐条 NO_SOURCE 装成"跑过但都判不了"
        for name in GENERIC + TVBOX + RULES:
            rows.append(("真源", name, "NO_SOURCE", "真源根不可达"))
        verdict = "UNKNOWN"
    else:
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
                st, det = "NO_SOURCE", "真源规则缺"
            elif os.path.realpath(lp) == os.path.realpath(sp):
                st, det = "EQ", "软链指向真源"
            else:
                hl, hs = sha(lp), sha(sp)
                st, det = ("EQ" if hl == hs else "FORK"), "%s/%s" % (hl[:8], hs[:8])
            rows.append(("规则", name, st, det))
        if not os.path.isdir(skills_root) or not os.path.isdir(rules_root):
            verdict = "UNKNOWN"
        else:
            verdict = "FAIL" if any(r[2] in ("MISS", "FORK") for r in rows) else "PASS"

    miss = [r for r in rows if r[2] == "MISS"]
    fork = [r for r in rows if r[2] == "FORK"]
    unk = [r for r in rows if r[2] in ("NO_SOURCE", "UNKNOWN")]
    hints = []
    if verdict == "UNKNOWN":
        hints.append("真源不可达：设 LOADOUT_SOURCE_ROOT=<520-full路径> 或 --source-root 指到含『通用层/skills』『能力层/tvbox/skills』的目录")
        hints.append("取真源：git clone https://github.com/tvbox342078879/520pro 后用其导出的 520-full；或 bash bootstrap.sh")
        hints.append("此时结论=无法判定（正确行为），不许当成 PASS，也不逐条判死")
    return {
        "verdict": verdict,
        "summary": {"应装": len(rows), "一致": sum(1 for r in rows if r[2] == "EQ"),
                    "缺": len(miss), "分叉": len(fork), "无法判定": len(unk)},
        "missing": ["%s:%s" % (r[0], r[1]) for r in miss],
        "forked": ["%s:%s" % (r[0], r[1]) for r in fork],
        "unknown": ["%s:%s" % (r[0], r[1]) for r in unk],
        "hints": hints,
        "rows": [{"kind": r[0], "name": r[1], "status": r[2], "detail": r[3]} for r in rows],
        "roots": {"skills": skills_root, "rules": rules_root, "source": source_root},
        "ts": datetime.now(timezone(timedelta(hours=8))).isoformat(),
    }


def selftest():
    """回单 6.1③④：真源指向不存在目录必须 UNKNOWN；有真源时按真实对账。"""
    cases = []
    bogus = run(os.path.expanduser("~/.codebuddy/skills"),
                os.path.expanduser("~/.codebuddy/rules"),
                "/nonexistent-520-full-⟨selftest⟩")
    cases.append(("真源指向不存在目录 → UNKNOWN", bogus["verdict"] == "UNKNOWN",
                  "verdict=%s" % bogus["verdict"]))
    cases.append(("UNKNOWN 给可执行提示", bool(bogus["hints"]),
                  "hints=%d" % len(bogus["hints"])))
    cases.append(("UNKNOWN 不伪装 PASS", bogus["verdict"] not in ("PASS", "FAIL"),
                  "verdict=%s" % bogus["verdict"]))
    good = default_source_root()
    if os.path.isdir(os.path.join(good, "通用层", "skills")):
        real = run(os.path.expanduser("~/.codebuddy/skills"),
                   os.path.expanduser("~/.codebuddy/rules"), good)
        cases.append(("真源可达 → 非 UNKNOWN", real["verdict"] != "UNKNOWN",
                      "verdict=%s" % real["verdict"]))
    else:
        cases.append(("本机无真源 → 仍 UNKNOWN（干净环境正确行为）",
                      bogus["verdict"] == "UNKNOWN", "no source"))
    all_ok = True
    for name, ok, det in cases:
        print("  %-40s %s (%s)" % (name, "PASS" if ok else "FAIL", det))
        all_ok = all_ok and ok
    print("selftest %s" % ("PASS %d/%d" % (len(cases), len(cases)) if all_ok else "FAIL"))
    return 0 if all_ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skills-root", default=os.path.expanduser("~/.codebuddy/skills"))
    ap.add_argument("--rules-root", default=os.path.expanduser("~/.codebuddy/rules"))
    ap.add_argument("--source-root", default=None,
                    help="真源根（含 通用层/skills 与 能力层/tvbox/skills）；"
                         "默认取环境变量 LOADOUT_SOURCE_ROOT，否则相对本仓定位（不写死绝对路径）")
    ap.add_argument("--summary-json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    source = a.source_root or default_source_root()
    r = run(a.skills_root, a.rules_root, source)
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
        for h in r["hints"]:
            print("提示: " + h)
    return {"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[r["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
