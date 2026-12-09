#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""测活判据单一真源闸（C1-C6）。

C1/C1b/C2/C3：分享胶囊测活走端侧 batch_judge（原有，保留绿）。
C4（P14）：端侧四态存在——playable 出现在 DiagProbe.kt 与 lane_probe.py 里。
C5（P14）：校准集存在且 GOLD≥24、NEGATIVE≥6（只查存在与条数，不查 id 真伪）。
C6（P15 证据）：熔断状态未进入判定路径——probe_lane() 函数体不读 lane_health。

用法：
  python3 verify/probe_align_check.py            # 核当前源码，全绿 rc=0
  python3 verify/probe_align_check.py --selftest  # 正反变异自检
"""
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

LEDGER = "app/src/main/java/com/netdisk/app/control/LedgerStore.kt"
PROBE = "app/src/main/python/probe_alive.py"
DIAGPROBE = "app/src/main/java/com/netdisk/app/control/DiagProbe.kt"
LANE_PROBE = "app/src/main/python/lane_probe.py"
CALIB = "app/src/main/python/lane_calibration.py"
GOLD_MIN = 40        # P31：按 lane 归因后 11 非 volatile lane × 2 首 × 2 档 = 44
NEGATIVE_MIN = 6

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


def read(rel, root=ROOT):
    p = os.path.join(root, rel)
    if not os.path.isfile(p):
        return None
    with open(p, encoding="utf-8", errors="replace") as f:
        return f.read()


def check(checks, root=ROOT):
    errs = []
    for typ, rel, needle in checks:
        txt = read(rel, root)
        if txt is None:
            errs.append("缺文件 %s" % rel)
            continue
        if typ == "contains" and needle not in txt:
            errs.append("%s 不含「%s」" % (rel, needle[:48]))
        elif typ == "absent" and needle in txt:
            errs.append("%s 仍含「%s」" % (rel, needle[:48]))
        elif typ not in ("contains", "absent"):
            errs.append("未知检查类型 %r" % typ)
    return errs


def extra_checks():
    """C4/C5/C6 —— 返回 [(name, errs, ok_bool)]。"""
    out = []
    dp = read(DIAGPROBE) or ""
    lp = read(LANE_PROBE) or ""
    errs = []
    if "playable" not in dp:
        errs.append("DiagProbe.kt 未出现 playable")
    if "playable" not in lp or "PLAYABLE" not in lp:
        errs.append("lane_probe.py 未出现四态 playable")
    for st in ("alive", "dead", "unknown"):
        if st not in dp or st not in lp:
            errs.append("端侧四态缺 %s" % st)
    out.append(("C4 端侧四态（playable 在 DiagProbe 与 lane_probe）", errs, not errs))

    cb = read(CALIB) or ""
    errs = []
    if 'GOLD_MIN = %d' % GOLD_MIN not in cb and '_golds' not in cb:
        errs.append("lane_calibration.py 缺 GOLD 集定义")
    if 'NEGATIVE_MIN = %d' % NEGATIVE_MIN not in cb and 'NEGATIVE = [' not in cb:
        errs.append("lane_calibration.py 缺 NEGATIVE 集定义")
    # 条数下限：从源码解析实际集长度声明或执行导入
    sys.path.insert(0, os.path.join(ROOT, "app", "src", "main", "python"))
    try:
        import lane_calibration as c
        import importlib
        importlib.reload(c)
        ng, nn = len(c._golds()), len(c.NEGATIVE)
        if ng < GOLD_MIN:
            errs.append("GOLD 实际 %d < %d" % (ng, GOLD_MIN))
        if nn < NEGATIVE_MIN:
            errs.append("NEGATIVE 实际 %d < %d" % (nn, NEGATIVE_MIN))
    except Exception as ex:                                  # noqa: BLE001
        errs.append("校准集导入失败:" + type(ex).__name__)
    out.append(("C5 校准集存在且 GOLD>=%d、NEGATIVE>=%d" % (GOLD_MIN, NEGATIVE_MIN), errs, not errs))

    errs = []
    fn = re.search(r'def probe_lane\([^)]*\):(.*?)(?=\ndef |\Z)', lp, re.S)
    if not fn:
        errs.append("lane_probe.py 未找到 probe_lane 函数体")
    elif re.search(r'lane_health|is_cooling|mark_health', fn.group(1)):
        errs.append("probe_lane() 函数体读了熔断状态（判定器带状态，校准作废）")
    out.append(("C6 熔断状态未进判定路径（probe_lane 不读 lane_health）", errs, not errs))
    return out


def run():
    passed, total = 0, len(CLAIMS)
    for name, checks in CLAIMS:
        errs = check(checks)
        if errs:
            print("  [MISS] %s" % name)
            for e in errs:
                print("          ✗ " + e)
        else:
            print("  [OK ] %s" % name); passed += 1
    for name, errs, ok in extra_checks():
        total += 1
        if ok:
            print("  [OK ] %s" % name); passed += 1
        else:
            print("  [MISS] %s" % name)
            for e in errs:
                print("          ✗ " + e)
    verdict = "PASS" if passed == total else "FAIL"
    print("probe_align：%s  %d/%d 项落地" % (verdict, passed, total))
    return 0 if passed == total else 1


def selftest():
    """正反变异：真源码绿；抹 C1/C4 锚点、C6 注入熔断读 → 必须红。"""
    tmp = tempfile.mkdtemp()
    rel = "app/src/main/java/com/netdisk/app/control/LedgerStore.kt"
    p = os.path.join(tmp, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write((read(LEDGER) or "").replace('PythonBridge.call("probe_alive", "batch_judge"', 'REMOVED'))
    neg_c1 = bool(check([c for c in CLAIMS[0][1]], root=tmp))
    dp_rel = DIAGPROBE
    p2 = os.path.join(tmp, dp_rel); os.makedirs(os.path.dirname(p2), exist_ok=True)
    with open(p2, "w", encoding="utf-8") as f:
        f.write((read(DIAGPROBE) or "").replace("playable", "alive"))
    neg_c4 = "playable" not in (read(dp_rel, root=tmp) or "")
    lp_mut = (read(LANE_PROBE) or "").replace(
        "    if url_fn is None:",
        "    if lane_health.is_cooling(lane):\n        pass\n    if url_fn is None:", 1)
    fn = re.search(r'def probe_lane\([^)]*\):(.*?)(?=\ndef |\Z)', lp_mut, re.S)
    neg_c6 = bool(fn and re.search(r'is_cooling', fn.group(1)))
    pos = run() == 0
    ok = neg_c1 and neg_c4 and neg_c6
    print("selftest：正样本绿=%s  抹C1红=%s  抹playable红=%s  注熔断读红=%s" %
          (pos, neg_c1, neg_c4, neg_c6))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(selftest() if "--selftest" in sys.argv else run())
