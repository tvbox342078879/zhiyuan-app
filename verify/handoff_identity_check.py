#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
交接摘要三判据（INSTR-iAn-20261212-107 §5.1④）——只改文档不改判据，下次照样漂。

① 身份一致：§1 必须出现本仓 ENV_ID.env_id；出现别仓身份（520pro-main / netdisk-app-dev）= 红
② 新鲜度：§1 日期距今 > 7 天 = 红
③ 数字机检：文中 fails=N 与 judge_all --summary-json 实时 fails 数不一致 = 红

RULEGUARD（INSTR-iAn-20261230-RULEGUARD）扩展：
  - 指针页（≤8 行且首行含「已迁移」/「指针页」）→ SKIP rc=0，不再走三段判
  - --file <path> 支持指定目标；D-41 八节结构（HANDOVER.md）走专属判据：
      identity 取「## ①」段；freshness 取「## ⑧ 交接时间」；fails 判不适用（无 fails=N 字段）
  - 旧格式摘要仍走原三段判，检测力不减

用法：
  python3 verify/handoff_identity_check.py [--file <path>] [handoff文件]
  python3 verify/handoff_identity_check.py --selftest
rc: 0 PASS / SKIP / 1 FAIL / 3 UNKNOWN（文件/ENV_ID 读不到）
"""
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_HANDOFF = os.path.join(ROOT, "docs", "handoff_latest.md")
ENV_ID = os.path.join(ROOT, "ENV_ID.json")
OTHERS = ["520pro-main", "netdisk-app-dev"]  # 别仓身份串：出现即串位（不扩大）
TZ = timezone(timedelta(hours=8))
POINTER_MARKS = ("已迁移", "指针页")


def load_env_id():
    try:
        return json.load(open(ENV_ID, encoding="utf-8"))["env_id"]
    except Exception:
        return None


def section1(text):
    m = re.search(r"(?s)^## 1\..*?(?=^## 2\.|\Z)", text, re.M)
    return m.group(0) if m else ""


def section(text, start, end):
    """按八节标题取段，start/end 为精确标题行前缀。"""
    m = re.search(r"(?s)^" + re.escape(start) + r".*?(?=^" + re.escape(end) + r"|\Z)", text, re.M)
    return m.group(0) if m else ""


def is_pointer_page(text):
    lines = text.splitlines()
    return 0 < len(lines) <= 8 and any(mark in lines[0] for mark in POINTER_MARKS)


def pointer_target(text):
    m = re.search(r"→\s*([^\s（(，,]+)", text.splitlines()[0])
    return m.group(1) if m else "(未指明目标)"


def is_d41(path, text):
    return os.path.basename(path) == "HANDOVER.md" or "## ①" in text


def check(text, env_id, today, live_fails):
    """旧格式三段判。today/live_fails 由调用方注入，便于 selftest 复算。"""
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


def check_d41(text, env_id, today):
    """D-41 八节交接单判据：identity 取「## ①」，freshness 取「## ⑧」，fails 不适用。"""
    s1 = section(text, "## ①", "## ②")
    s8 = section(text, "## ⑧", "## ⑨")
    results = []
    # ① 身份一致（只看 ## ① 段，白名单不扩大）
    has_self = bool(env_id and env_id in s1)
    bad = [o for o in OTHERS if o in s1]
    results.append({
        "id": "identity",
        "ok": bool(s1 and has_self and not bad),
        "detail": "D-41 §① env_id=%s 出现=%s 别仓串=%s" % (env_id, has_self, bad or "无"),
    })
    # ② 新鲜度：## ⑧ 交接时间（退化到全文「交接时间：」）
    dm = re.search(r"交接时间[：:]\s*(\d{4})-(\d{2})-(\d{2})", s8)
    if not dm:
        dm = re.search(r"交接时间[：:]\s*(\d{4})-(\d{2})-(\d{2})", text)
    if not dm:
        results.append({"id": "freshness", "ok": False, "detail": "## ⑧ 段无交接时间：YYYY-MM-DD"})
    else:
        upd = datetime(int(dm.group(1)), int(dm.group(2)), int(dm.group(3)), tzinfo=TZ)
        days = (today - upd).days
        results.append({
            "id": "freshness",
            "ok": days <= 7,
            "detail": "交接时间=%s 距今=%d天 阈值=7" % (upd.date(), days),
        })
    # ③ D-41 无 fails=N 字段：判「不适用」，不算 FAIL
    results.append({"id": "fails", "ok": True, "na": True, "detail": "不适用（D-41 无 fails=N 字段）"})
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


def print_results(ok, results):
    print("=== handoff 三判据 %s ===" % ("PASS" if ok else "FAIL"))
    for r in results:
        status = "N/A" if r.get("na") else ("PASS" if r["ok"] else "FAIL")
        print("  %-12s %-4s %s" % (r["id"], status, r["detail"]))


def parse_args(argv):
    path = None
    selftest = "--selftest" in argv
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--selftest":
            i += 1
        elif a == "--file" and i + 1 < len(argv):
            path = argv[i + 1]
            i += 2
        elif a == "--file":
            print("UNKNOWN --file 缺参数")
            return None, True, 3
        elif not a.startswith("-") and path is None:
            path = a
            i += 1
        else:
            i += 1
    return (path or DEFAULT_HANDOFF), selftest, 0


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
    d41_good = """# HANDOVER
## ① 当前状态
- `env_id=zhiyuan-app-main`
## ⑧ 交接时间
交接时间：2026-12-12
"""
    d41_cases = [
        ("D-41 正例", d41_good, True),
        ("D-41 反例 别仓", d41_good.replace("zhiyuan-app-main", "520pro-main"), False),
        ("D-41 反例 过期", d41_good.replace("2026-12-12", "2026-12-01"), False),
    ]
    for name, text, want in d41_cases:
        got, _ = check_d41(text, env_id, today)
        mark = "PASS" if got == want else "FAIL"
        if got != want:
            all_ok = False
        print("  %-16s %s (got=%s want=%s)" % (name, mark, got, want))
    pointer = "# 交接摘要已迁移 → HANDOVER.md（本页为指针页）\n\n> 更新：2026-12-29\n"
    if not is_pointer_page(pointer):
        all_ok = False
        print("  指针页识别      FAIL")
    else:
        print("  指针页识别      PASS")
    print("selftest %s" % ("PASS 8/8" if all_ok else "FAIL"))
    return 0 if all_ok else 1


def main():
    path, do_selftest, err = parse_args(sys.argv[1:])
    if err:
        return err
    if do_selftest:
        return selftest()
    if not os.path.isfile(path):
        print("UNKNOWN 文件不存在：%s" % path)
        return 3
    text = open(path, encoding="utf-8").read()
    # ① 指针页优先判：≤8 行且首行含「已迁移」/「指针页」→ SKIP rc=0
    if is_pointer_page(text):
        print("SKIP 已降指针页 → %s" % pointer_target(text))
        return 0
    env_id = load_env_id()
    if not env_id:
        print("UNKNOWN ENV_ID.env_id 读不到")
        return 3
    # ② D-41 八节结构：identity 取 ## ①、freshness 取 ## ⑧、fails 不适用
    if is_d41(path, text):
        ok, results = check_d41(text, env_id, datetime.now(TZ))
        print_results(ok, results)
        return 0 if ok else 1
    # ③ 旧格式摘要：原三段判
    live = live_summary()
    if live is None:
        print("UNKNOWN judge_all --summary-json 取不到实时 fails（不猜 0）")
        return 3
    ok, results = check(text, env_id, datetime.now(TZ), live)
    print_results(ok, results)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
