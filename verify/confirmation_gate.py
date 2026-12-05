#!/usr/bin/env python3
"""真机确认即收尾一致闸（机制化，替代靠人记）。

单一事实：版本是否真机确认，须在【RELEASES 真机列 / PROGRESS 收尾标记 / LEDGER verify=yes】
三处口径一致。任一处脱节即报红，逼迫当场收敛，不许靠记忆触发。

判据（只 gate 当前版本，历史版本兼容放过）：
  E1 RELEASES 标 ✅ 但账本无 verify=yes（含 v<版本>）→ 真机确认未入账
  E2 RELEASES 标 ✅ 但 PROGRESS 无「真机已确认」标记，或仍留「待用户真机装 v<版本>」→ 进度未收尾
  E3 账本有 verify=yes（含 v<版本>）但 RELEASES 仍 ⏳ → 确认未回真

退出码：0=一致 / 1=不一致。可独立跑；--selftest 跑正反变异用例。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _top_row_flag(releases_text):
    """取版本表首行的 (版本, 真机列标记)。"""
    for line in releases_text.splitlines():
        m = re.match(r"^\|\s*(\d+\.\d+\.\d+)\s*\|\s*\d+\s*\|", line)
        if m:
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            return m.group(1), (cells[-1] if cells else "")
    return None, None


def check(version, releases_text, progress_text, ledger_records):
    """纯函数：返回不一致错误列表。ledger_records 为 dict 列表（账本事件）。"""
    errs = []
    top_ver, flag = _top_row_flag(releases_text)
    if top_ver is None or flag is None:
        return ["G0 版本表无版本行（无法判定真机状态）"]
    if top_ver != version:
        return []  # 非当前版本，交给 release_check T3 核版本联动，本闸不重复

    vtag = "v" + version
    verified = any(
        r.get("type") == "verify" and r.get("verified") == "yes"
        and vtag in str(r.get("verifyNote", ""))
        for r in ledger_records
    )

    if flag == "✅":
        if not verified:
            errs.append(
                "E1 RELEASES %s 已标 ✅ 但账本无 verify=yes（含 %s）——真机确认未入账"
                % (version, vtag))
        # 根修：^##[^\n]*版本 强制标题行内匹配，禁止 re.S 下 .* 跨行贪婪吞掉标记行。
        seg = re.search(
            r"(?m)^##[^\n]*" + re.escape(version) + r"[^\n]*$\n(.*?)(?=^##|\Z)",
            progress_text, re.S | re.M)
        seg_text = seg.group(1) if seg else ""
        if "真机已确认" not in seg_text and "✅ 真机" not in seg_text:
            errs.append(
                "E2 RELEASES %s 已标 ✅ 但 PROGRESS 该版本段无「真机已确认」收尾标记"
                % version)
        if "待用户真机装 " + vtag in progress_text:
            errs.append(
                "E2 PROGRESS 仍留「待用户真机装 %s」未清（旧 next 未收尾）" % vtag)
    elif flag == "⏳":
        if verified:
            errs.append(
                "E3 账本已有 %s verify=yes（真机已确认）但 RELEASES 仍 ⏳——确认未回真"
                % vtag)
    return errs


def _selftest():
    """正反变异：一致绿 + E1/E2/E3 三种脱节各回红。"""
    good_rel = "| 0.5.2 | 35 | 2026-11-30 | 说明 | app.apk | md5 | ✅ |\n"
    good_pro = "## ✅ 已交付 v0.5.2\n- **✅ 真机已确认**：下载 100%。\n"
    good_led = [{"type": "verify", "verified": "yes",
                 "verifyNote": "用户真机确认 v0.5.2 下载成功"}]
    cases = [
        ("一致绿", "0.5.2", good_rel, good_pro, good_led, 0),
        ("E1 标✅无账本", "0.5.2", good_rel, good_pro, [], 1),
        ("E2 标✅进度未收尾", "0.5.2", good_rel,
         "## ✅ 已交付 v0.5.2\n- next=待用户真机装 v0.5.2 复测\n", good_led, 1),
        ("E3 账本确认却⏳", "0.5.2", good_rel.replace("✅", "⏳"),
         good_pro, good_led, 1),
    ]
    n_ok = 0
    for name, ver, rel, pro, led, expect in cases:
        got = len(check(ver, rel, pro, led))
        ok = (got > 0) if expect else (got == 0)
        if not ok:
            print("[FAIL] %s 期望 errs%s 实际 %d" % (name, expect, got))
            return 1
        n_ok += 1
        print("[OK] %s" % name)
    print("真机确认闸自检：%d/%d 通过" % (n_ok, len(cases)))
    return 0


def main():
    if "--selftest" in sys.argv:
        return _selftest()
    props = ROOT / "version.properties"
    txt = props.read_text(encoding="utf-8") if props.exists() else ""
    m = re.search(r"(?m)^versionName=([^\s#]+)", txt)
    version = m.group(1) if m else ""
    rel = (ROOT / "RELEASES.md").read_text(encoding="utf-8")
    pro = (ROOT / "PROGRESS.md").read_text(encoding="utf-8")
    sys.path.insert(0, str(ROOT / "scripts"))
    import work_ledger
    recs, _ = work_ledger.load()
    errs = check(version, rel, pro, list(recs.values()))
    if errs:
        print("真机确认闸：FAIL")
        for e in errs:
            print("  ✗", e)
        return 1
    print("真机确认闸：PASS  %s 三处口径一致" % version)
    return 0


if __name__ == "__main__":
    sys.exit(main())
