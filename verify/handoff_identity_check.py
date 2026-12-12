#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
交接摘要三判据（INSTR-iAn-20261212-107 §5.1④）——只改文档不改判据，下次照样漂。

① 身份一致：§1 必须出现本仓 ENV_ID.env_id；出现别仓身份（520pro-main / netdisk-app-dev）= 红
② 新鲜度：§1 日期距今 > 7 天 = 红
③ 数字机检：文中 fails=N 与 judge_all --summary-json 实时 fails 数不一致 = 红

用法：
  python3 verify/handoff_identity_check.py [handoff文件]
  python3 verify/handoff_identity_check.py --selftest
rc: 0 PASS / 1 FAIL / 3 UNKNOWN（文件/ENV_ID 读不到）
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_HANDOFF = os.path.join(ROOT, "docs", "handoff_latest.md")
ENV_ID = os.path.join(ROOT, "ENV_ID.json")
OTHERS = ["520pro-main", "netdisk-app-dev"]  # 别仓身份串：出现即串位
TZ = timezone(timedelta(hours=8))


def load_env_id():
    try:
        return json.load(open(ENV_ID, encoding="utf-8"))["env_id"]
    except Exception:
        return None


def section1(text):
    m = re.search(r"(?s)^## 1\..*?(?=^## 2\.|\Z)", text, re.M)
    return m.group(0) if m else ""


def check(text, env_id, today, live_fails):
    """返回 (passed, results)。today/live_fails 由调用方注入，便于 selftest 复算。"""
    s1 = section1(text)
    results = []
    # ① 身份一致
    has_self = env_id in s1 if env_id else False
    bad = [o for o in OTHERS if o in s1]
    results.append({
        "id": "identity",
        "ok": bool(has_self and not bad and env_id),
        "detail": "env_id=%s 出现=%s 别仓串=%s" % (env_id, has_self, bad or "无"),
    })
    # ② 新鲜度：§1 或文首「更新：」日期
    dm = re.search(r"更新[：:]\s*(\d{4})-(\d{2})-(\d{2})", text)
    if not dm:
        results.append({"id": "freshness", "ok": False, "detail": "无更新日期"})
    else:
        upd = datetime(int(dm.group(1)), int(dm.group(2)), int(dm.group(3)), tzinfo=TZ)
        days = (today - upd).days
        results.append({
            "id": "freshness",
            "ok": days <= 7,
            "detail": "更新=%s 距今=%d天 阈值=7" % (upd.date(), days),
        })
    # ③ 数字机检
    fm = re.search(r"fails\s*[=：:]\s*(\d+)", text)
    if not fm:
        results.append({"id": "fails", "ok": False, "detail": "文中无 fails=N"})
    else:
        written = int(fm.group(1))
        results.append({
            "id": "fails",
            "ok": written == live_fails,
            "detail": "文中=%d 实时=%d" % (written, live_fails),
        })
    return all(r["ok"] for r in results), results


def live_summary():
    """实时跑 judge_all 取 fails；拿不到返回 None（判无法判定，不猜 0）。"""
    try:
        p = subprocess.run(
            ["bash", os.path.join(ROOT, "scripts", "judge_all.sh"), "--summary-json"],
            capture_output=True, text=True, timeout=120)
        for line in p.stdout.splitlines():
            line = line.strip()
            if line.startswith("{"):
                return json.loads(line).get("fails")
        return None
    except Exception:
        return None


def selftest():
    env_id = "zhiyuan-app-main"
    today = datetime(2026, 12, 12, 12, 0, tzinfo=TZ)
    good = """# handoff
> 更新：2026-12-12 09:00
## 1. 身份
- 本仓身份：`zhiyuan-app-main` ｜ v0.2.64
- fails=3
## 2. 规则
"""
    cases = [
        ("正例 全对", good, 3, True),
        ("反例 别仓身份", good.replace("zhiyuan-app-main", "520pro-main", 1), 3, False),
        ("反例 过期", good.replace("2026-12-12", "2026-12-01"), 3, False),
        ("反例 数字不符", good, 2, False),
    ]
    all_ok = True
    for name, text, live, want in cases:
        got, _ = check(text, env_id, today, live)
        mark = "PASS" if got == want else "FAIL"
        if got != want:
            all_ok = False
        print("  %-16s %s (got=%s want=%s)" % (name, mark, got, want))
    print("selftest %s" % ("PASS 4/4" if all_ok else "FAIL"))
    return 0 if all_ok else 1


def main():
    if "--selftest" in sys.argv:
        return selftest()
    path = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else DEFAULT_HANDOFF
    if not os.path.isfile(path):
        print("UNKNOWN 文件不存在：%s" % path)
        return 3
    env_id = load_env_id()
    if not env_id:
        print("UNKNOWN ENV_ID.env_id 读不到")
        return 3
    live = live_summary()
    if live is None:
        print("UNKNOWN judge_all --summary-json 取不到实时 fails（不猜 0）")
        return 3
    text = open(path, encoding="utf-8").read()
    ok, results = check(text, env_id, datetime.now(TZ), live)
    print("=== handoff 三判据 %s ===" % ("PASS" if ok else "FAIL"))
    for r in results:
        print("  %-12s %-4s %s" % (r["id"], "PASS" if r["ok"] else "FAIL", r["detail"]))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
