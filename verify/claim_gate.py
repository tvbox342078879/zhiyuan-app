#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
施工承诺清单机检闸（根治「挑着做 / 做一部分就说做好」· B-13/S-02 机制级）。

背景：现有四闸（work_ledger.py / release_check.py / apply_sop.py / check_scroll.py）
只校验单点断言、账本字段、版本号、滚动白名单——没有任何一闸读「本轮方案承诺的 N 项」，
故承诺 5 项落 2 项仍全绿出包，完成态靠 Agent 口头宣布。历史同类投诉 4 次
（会话 L6825/L51505/L60804/L61206）。本闸把「承诺」变成出包前置的硬门禁：

  1. 立项当场写 claims/<version>.json，每项写死可机检落点（文件+锚点串）。
  2. 收尾逐项核，N/N 全绿才 rc=0；缺一项 rc=1，出包命令前置拦下。
  3. --selftest 正反变异：真清单须绿、篡改的假清单须红，验证闸真能拦、不是摆设。

用法：
  python3 verify/claim_gate.py                       # 核最新清单，N/N rc=0
  python3 verify/claim_gate.py claims/v0.4.0.json    # 指定清单
  python3 verify/claim_gate.py --selftest            # 正反变异自检
"""
import json
import os
import re
import sys
import tempfile
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLAIMS_DIR = os.path.join(ROOT, "claims")


def _abs(rel):
    return rel if os.path.isabs(rel) else os.path.join(ROOT, rel)


def check_one(c):
    """返回 (ok, 说明)。未知 type 一律 fail-closed。"""
    typ = c.get("type")
    rel = c.get("file", "")
    path = _abs(rel)
    if typ == "exists":
        return (os.path.isfile(path), f"存在 {rel}")
    if typ == "absent_file":
        return (not os.path.exists(path), f"文件不存在 {rel}")
    if not os.path.isfile(path):
        return (False, f"缺文件 {rel}")
    with open(path, encoding="utf-8", errors="replace") as f:
        txt = f.read()
    if typ == "contains":
        needle = c.get("needle", "")
        return (needle in txt, f"{rel} 含「{needle[:40]}」")
    if typ == "contains_any":
        # v0.7.101 幂等重跑：同一证据存在前后两态（占位行⏳待构建 ↔ 回填后md5实值），任一命中即过
        needles = c.get("needles", [])
        hit = next((n for n in needles if n in txt), None)
        return (hit is not None, f"{rel} 任一命中 {len(needles)} 候选，命中「{(hit or '?')[:40]}」")
    if typ == "order":
        # 前向引用闸：def 必须出现在 call 之前（根治局部函数写到调用点之后、编译才炸的返工）
        def_kw = c.get("def", "")
        call_kw = c.get("call", "")
        di = txt.find(def_kw)
        ci = txt.find(call_kw)
        ok = di >= 0 and ci >= 0 and di < ci
        return (ok, f"{rel} 定义「{def_kw[:30]}」@{di} < 调用「{call_kw[:30]}」@{ci}")
    if typ == "absent":
        needle = c.get("needle", "")
        return (needle not in txt, f"{rel} 不含「{needle[:40]}」")
    if typ == "count":
        needle = c.get("needle", "")
        n = int(c.get("min", 1))
        got = txt.count(needle)
        return (got >= n, f"{rel} 「{needle[:30]}」出现 {got} >= {n}")
    return (False, f"未知检查类型 {typ!r}")


def run(claim_path):
    """返回 (passed, total, rc)。"""
    claim_path = _abs(claim_path)
    if not os.path.isfile(claim_path):
        print(f"claim_gate：FAIL 清单不存在 {claim_path}")
        return 0, 0, 1
    with open(claim_path, encoding="utf-8") as f:
        data = json.load(f)
    claims = data.get("claims", [])
    passed = 0
    print(f"claim_gate：{data.get('version', '?')} 共 {len(claims)} 项")
    for cl in claims:
        results = [check_one(c) for c in cl.get("checks", [])]
        ok = bool(results) and all(r[0] for r in results)
        flag = "OK " if ok else "MISS"
        print(f"  [{flag}] {cl.get('id', '?')} {cl.get('desc', '')}")
        if not ok:
            for (o, why), chk in zip(results, cl.get("checks", [])):
                print(f"          {'✓' if o else '✗'} {why}  (type={chk.get('type')})")
        else:
            passed += 1
    rc = 0 if (claims and passed == len(claims)) else 1
    print(f"claim_gate：{'PASS' if rc == 0 else 'FAIL'}  {passed}/{len(claims)} 项落地")
    return passed, len(claims), rc


def latest_claim():
    if not os.path.isdir(CLAIMS_DIR):
        return None
    names = [n for n in os.listdir(CLAIMS_DIR) if n.endswith(".json")]

    def vkey(n):
        # 语义版本排序：v0.7.10 > v0.7.9（字典序会把 9 当最大，验错版本）
        import re
        nums = re.findall(r"\d+", n)
        return tuple(int(x) for x in nums) if nums else ()

    names.sort(key=vkey)
    return os.path.join("claims", names[-1]) if names else None


def selftest():
    """自造全绿/篡改两份清单验证闸能分辨，与真清单施工进度解耦（施工途中真清单本就是红的）。"""
    print("=== claim_gate 正反变异自检 ===")
    good = {
        "version": "selftest",
        "claims": [
            {"id": "S1", "desc": "正向：锚点在位",
             "checks": [{"type": "contains", "file": "verify/claim_gate.py", "needle": "def selftest"}]},
            {"id": "S2", "desc": "正向：文件存在",
             "checks": [{"type": "exists", "file": "verify/claim_gate.py"}]},
        ],
    }
    fd, tmp = tempfile.mkstemp(suffix=".json", prefix="claim_selftest_")
    os.close(fd)
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(good, f, ensure_ascii=False)
    _, _, rc_good = run(tmp)
    print(f"[正向] 自造全绿清单 rc={rc_good} → 期望 0：{'OK' if rc_good == 0 else 'FAIL'}")
    # 哨兵必须是运行时随机串、且不出现在源码字面量中，否则篡改后仍会被 contains 命中
    good["claims"][0]["checks"][0]["needle"] = "__sentinel_" + uuid.uuid4().hex + "__"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(good, f, ensure_ascii=False)
    _, _, rc_mut = run(tmp)
    os.unlink(tmp)
    print(f"[反向] 篡改清单 rc={rc_mut} → 期望非 0：{'OK' if rc_mut != 0 else 'FAIL'}")
    if rc_good != 0 or rc_mut == 0:
        return 1
    print("SELFTEST PASS：闸能分辨全绿与漏项，非摆设")
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--selftest" in args:
        sys.exit(selftest())
    target = next((a for a in args if not a.startswith("--")), None)
    if target is None:
        target = latest_claim()
    if target is None:
        print("claim_gate：FAIL 无清单（claims/ 下无 json）")
        sys.exit(1)
    _, _, rc = run(target)
    sys.exit(rc)
