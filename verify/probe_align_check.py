#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测活判据单一真源闸（B-19 先补用例 / M1-M2 真源不复制）。

背景：分享胶囊「测活」原走云端 probe_engine.py 老判据——百度分享页是 HTML 壳，
含登录 marker 即 UNKNOWN「需登录」；而工坊云盘净化已用端侧 probe_alive.py
v0.7.98 shorturlinfo 免登录快检（-9 存在 / -21 取消 / 140 无效）。
两套判据不同源 → 同一条百度链接，工坊能判活、分享胶囊却报"需登录"。

本闸把「分享胶囊测活判据 = 工坊云盘净化判据」固化成机检：
  C1 分享探针调用端侧 probe_alive.batch_judge（与工坊同源）
  C2 分享探针不再调用云端 BoardClient.probe（停用老判据）
  C3 端侧判据真源保留百度免登录快检 + 批量入口

出包/升版本不属本闸范围（用户点名才做，B-09）。

用法：
  python3 verify/probe_align_check.py            # 核当前源码，全绿 rc=0
  python3 verify/probe_align_check.py --selftest  # 正反变异自检
"""
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

LEDGER = "app/src/main/java/com/netdisk/app/control/LedgerStore.kt"
PROBE = "app/src/main/python/probe_alive.py"
CLAIMS = [
    ("C1 分享胶囊测活走端侧 batch_judge（与工坊同源）", [
        ("contains", LEDGER, 'PythonBridge.call("probe_alive", "batch_judge"'),
    ]),
    ("C1b 破 30 条上限：超过端侧 batch 上限时分批跑，不留 unknown 空洞", [
        ("contains", LEDGER, "chunked(30)"),
    ]),
    ("C2 停用云端老判据 BoardClient.probe", [
        ("absent", LEDGER, "BoardClient.probe("),
    ]),
    ("C3 端侧判据真源保留百度免登录快检 + 批量入口", [
        ("contains", PROBE, "def _baidu_fast(sid):"),
        ("contains", PROBE, "shorturlinfo?appid=250528&shorturl="),
        ("contains", PROBE, "def batch_judge(urls_json, workers=3):"),
        ("contains", PROBE, "分享存在（免登录确认，未验提取码）"),
    ]),
]


def read(rel):
    p = os.path.join(ROOT, rel)
    if not os.path.isfile(p):
        return None
    with open(p, encoding="utf-8", errors="replace") as f:
        return f.read()


def check(checks, root=ROOT):
    errs = []
    for typ, rel, needle in checks:
        p = os.path.join(root, rel)
        if not os.path.isfile(p):
            errs.append("缺文件 %s" % rel)
            continue
        with open(p, encoding="utf-8", errors="replace") as f:
            txt = f.read()
        if typ == "contains" and needle not in txt:
            errs.append("%s 不含「%s」" % (rel, needle[:48]))
        elif typ == "absent" and needle in txt:
            errs.append("%s 仍含「%s」" % (rel, needle[:48]))
        elif typ not in ("contains", "absent"):
            errs.append("未知检查类型 %r" % typ)
    return errs


def run():
    passed = 0
    for name, checks in CLAIMS:
        errs = check(checks)
        if errs:
            print("  [MISS] %s" % name)
            for e in errs:
                print("          ✗ %s" % e)
        else:
            print("  [OK ] %s" % name)
            passed += 1
    total = len(CLAIMS)
    print("probe_align：%s  %d/%d 项落地" % ("PASS" if passed == total else "FAIL", passed, total))
    return 0 if passed == total else 1


def selftest():
    """正反变异：真源码须绿；把 C1 锚点抹掉的假源码须红。"""
    results = []
    # 正样本：当前源码（若本轮尚未改码，正样本会红——这是预期的"先红"证据）
    live_ok = run() == 0
    # 负样本：复制一份 LedgerStore，抹掉 batch_judge 调用、放回 BoardClient.probe
    tmp = tempfile.mkdtemp()
    rel = os.path.join("app/src/main/java/com/netdisk/app/control", "LedgerStore.kt")
    p = os.path.join(tmp, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    src = read(LEDGER) or ""
    src = src.replace('PythonBridge.call("probe_alive", "batch_judge"', 'PROBE_CALL_REMOVED')
    src = src.replace("// v0.2.42", "// mutated")
    with open(p, "w", encoding="utf-8") as f:
        f.write(src)
    neg_checks = [c for c in CLAIMS[0][1]]  # C1 只看 LedgerStore
    neg_errs = check(neg_checks, root=tmp)
    neg_ok = len(neg_errs) > 0  # 变异后必须报错才证明闸有效
    print("selftest：正样本绿=%s  负样本红=%s" % (live_ok, neg_ok))
    # 自检只验"闸能拦"——负样本红即可；正样本蓝本轮可能先红（改码前），不影响闸有效性判定
    return 0 if neg_ok else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    sys.exit(run())
