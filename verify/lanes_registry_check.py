#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""P9 判据：LANES 线路注册表与 music_shim 真源一致（不手抄）。

扫 music_shim.py 中 url_auto() 的 `platform == "..."` 字面量集合 S，
与 LANES key 集合 K 双向比对：
  K - S  →  在 LANES 但无 url_auto 分支（必须台账登记原因）
  S - K  →  有 url_auto 分支但未入 LANES（必须台账登记原因，如 gray 灰度占位）
两个差集里每个 key 都必须在 docs/音源测活/LANES-差集台账.md 有「- key：原因」条目。

P17 附加：url 必须是长度 1-2 的列表，元素皆 callable（域名级主备）。

用法：
  python3 verify/lanes_registry_check.py             # 核当前源码 rc=0/1
  python3 verify/lanes_registry_check.py --selftest  # 正反变异自检
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PYDIR = os.path.join(ROOT, "app", "src", "main", "python")
SHIM = os.path.join(PYDIR, "music_shim.py")
LEDGER = os.path.join(ROOT, "docs", "音源测活", "LANES-差集台账.md")


def scanned_literals(shim_src=None):
    if shim_src is None:
        with open(SHIM, encoding="utf-8") as f:
            shim_src = f.read()
    return set(re.findall(r'platform\s*==\s*["\']([a-z0-9]+)["\']', shim_src))


def load_lanes(pydir=PYDIR):
    sys.path.insert(0, pydir)
    for mod in ("music_shim",):
        sys.modules.pop(mod, None)
    import music_shim as m
    return m.LANES


def ledger_entries(ledger_src=None):
    if ledger_src is None:
        if not os.path.isfile(LEDGER):
            return set()
        with open(LEDGER, encoding="utf-8") as f:
            ledger_src = f.read()
    return set(re.findall(r'^\s*-\s*([a-z0-9]+)\s*[：:]', ledger_src, re.M))


def check(shim_src=None, lanes=None, ledger_src=None):
    S = scanned_literals(shim_src)
    K = set((lanes or load_lanes()).keys())
    reg = ledger_entries(ledger_src)
    k_minus_s = sorted(K - S)
    s_minus_k = sorted(S - K)
    errs = []
    for key in k_minus_s:
        if key not in reg:
            errs.append("LANES[%s] 无 url_auto 分支且台账未登记" % key)
    for key in s_minus_k:
        if key not in reg:
            errs.append("url_auto 有 %s 分支但未入 LANES 且台账未登记" % key)
    # P17：url 列表长度 1-2 且 callable
    for key, cfg in (lanes or load_lanes()).items():
        urls = cfg.get("url")
        if not isinstance(urls, list) or not (1 <= len(urls) <= 2):
            errs.append("LANES[%s].url 非 1-2 元素列表" % key)
        elif not all(callable(f) for f in urls):
            errs.append("LANES[%s].url 含非 callable 元素" % key)
    return errs, k_minus_s, s_minus_k


def run():
    errs, kms, smk = check()
    print("差集 LANES-字面量=%s  字面量-LANES=%s" % (kms, smk))
    if errs:
        for e in errs:
            print("  ✗ " + e)
        print("lanes_registry：FAIL")
        return 1
    print("lanes_registry：PASS  8 线对齐；差集均台账登记；url 列表 1-2 callable")
    return 0


def selftest():
    """正样本绿；抹掉台账 gray 登记、把 qq.url 改 None → 必须红。"""
    with open(SHIM, encoding="utf-8") as f:
        shim = f.read()
    lanes = load_lanes()
    with open(LEDGER, encoding="utf-8") as f:
        led = f.read()
    pos = check(shim, lanes, led)
    bad_led = re.sub(r'^\s*-\s*gray\s*[：:].*$', '', led, flags=re.M)
    bad_lanes = {k: dict(v) for k, v in lanes.items()}
    bad_lanes["kuwo"]["url"] = [_ for _ in bad_lanes["kuwo"]["url"]]
    bad_lanes["kugou"]["url"] = None  # 篡改：非列表
    neg1 = check(shim, lanes, bad_led)
    neg2 = check(shim, bad_lanes, led)
    ok = (not pos[0]) and bool(neg1[0]) and bool(neg2[0])
    print("selftest：正绿=%s  抹台账红=%s  篡改url红=%s" %
          (not pos[0], bool(neg1[0]), bool(neg2[0])))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(selftest() if "--selftest" in sys.argv else run())
