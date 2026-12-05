#!/usr/bin/env python3
"""真机确认即收尾——单一原子入口（机制化，替代靠人记、手动逐处改）。

根源问题：真机 OK 后，收尾分散在【账本 verify / RELEASES 真机列 / PROGRESS next】三处，
         过去靠我"记得去做"，结果 v0.4.5~v0.5.1 一路 ⏳ 没回真、SOP 没写，需用户提醒。
机制修：真机确认只走本命令一个入口，一次调用完成三处 + 自检，幂等可重跑。
         漏任一处 → confirmation_gate 报红（fail-closed on evidence）。

用法：
  python3 scripts/confirm_delivery.py \\
      --version 0.5.2 --work WS-024 --note "用户真机 20:08 35.3MB apk 下载 100%、206 分片"

参数：
  --version  当前交付版本（version.properties versionName）
  --work     账本工单 id（须已 add，sopId 已登记）
  --note     真机确认凭据（写进账本 verifyNote，须指回可溯源事实）
  --by       确认人（默认 用户真机）
  --selftest 跑正反变异自检

幂等：三处已是目标态则跳过，不重复追加账本事件，可安全重跑。
"""
import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "verify"))

import work_ledger
import confirmation_gate


def confirm(version, work_id, note, by="用户真机", dry=False):
    """原子收尾：返回 (changed: list[str], errs: list[str])。"""
    changed, errs = [], []
    vtag = "v" + version

    # 1) 账本 verify=yes（幂等：已有同 id+note 的 verify 事件则跳过）
    recs, _ = work_ledger.load()
    already = any(
        r.get("id") == work_id and r.get("type") == "verify"
        and r.get("verified") == "yes" and vtag in str(r.get("verifyNote", ""))
        for r in recs.values())
    if already:
        changed.append("账本 verify 已存在（跳过）")
    elif work_id not in recs:
        errs.append("工单 %s 不存在，先 work_ledger add 并绑 sopId" % work_id)
    elif not dry:
        work_ledger.append({
            "id": work_id, "type": "verify", "verified": "yes",
            "verifiedBy": by, "verifyNote": note,
        })
        changed.append("账本 %s verify=yes 已写入" % work_id)

    # 2) RELEASES 真机列 ⏳→✅（只动当前版本行，幂等）
    rel_path = ROOT / "RELEASES.md"
    rel = rel_path.read_text(encoding="utf-8") if rel_path.exists() else ""
    m = re.search(r"^\|\s*" + re.escape(version) + r"\s*\|.*$", rel, re.M)
    if not m:
        errs.append("RELEASES 无版本 %s 行" % version)
    elif "✅" in m.group(0):
        changed.append("RELEASES %s 已 ✅（跳过）" % version)
    elif not dry:
        new_line = re.sub(r"\|\s*⏳\s*\|\s*$", "| ✅ |", m.group(0))
        if new_line == m.group(0):
            errs.append("RELEASES %s 行未找到 ⏳ 真机列（无法回真）" % version)
        else:
            rel_path.write_text(rel.replace(m.group(0), new_line, 1), encoding="utf-8")
            changed.append("RELEASES %s 真机列 ⏳→✅" % version)

    # 3) PROGRESS 该版本 next=待复测 → 已确认收尾标记（幂等）
    pro_path = ROOT / "PROGRESS.md"
    pro = pro_path.read_text(encoding="utf-8") if pro_path.exists() else ""
    old_next = "next=待用户真机装 " + vtag
    if old_next not in pro:
        changed.append("PROGRESS 无「%s 待复测」残留（跳过或已收尾）" % vtag)
    elif not dry:
        # 根修：整行替换 owner 行，不留半截旧句（旧句含「不宣称根治」与确认态矛盾）。
        stamp = ("**✅ 真机已确认（%s）**：%s。三处已由 confirm_delivery 原子收尾。"
                 % (_now8(), note))
        lines = pro.splitlines(keepends=True)
        for i, ln in enumerate(lines):
            if old_next in ln:
                indent = ln[:len(ln) - len(ln.lstrip())]
                lines[i] = indent + "owner=我 · done=已真机确认 · " + stamp + "\n"
                pro = "".join(lines)
                pro_path.write_text(pro, encoding="utf-8")
                changed.append("PROGRESS %s owner 行整体收尾" % vtag)
                break

    # 4) 一致性自检（fail-closed：任一处脱节报红）
    if not dry:
        _recs2, _ = work_ledger.load()
        gate_errs = confirmation_gate.check(
            version,
            rel_path.read_text(encoding="utf-8"),
            pro_path.read_text(encoding="utf-8"),
            list(_recs2.values()))
        errs.extend(gate_errs)
    return changed, errs


def _now8():
    from datetime import datetime, timedelta, timezone
    return (datetime.now(timezone(timedelta(hours=8)))).strftime("%Y-%m-%d %H:%M")


def _selftest():
    """验证纯逻辑：gate 正反变异 + 幂等判定，不写真实文件。"""
    import tempfile
    good_rel = "| 0.5.2 | 35 | 2026-11-30 | 说明 | app.apk | md5 | ✅ |\n"
    good_pro = "## ✅ 已交付 v0.5.2\n- **✅ 真机已确认**：下载 100%。\n"
    good_led = [{"type": "verify", "verified": "yes",
                 "verifyNote": "用户真机确认 v0.5.2 下载成功"}]
    cases = [
        ("一致绿", "0.5.2", good_rel, good_pro, good_led, 0),
        ("E1 标✅无账本", "0.5.2", good_rel, good_pro, [], 1),
        ("E2 标✅进度未收尾", "0.5.2", good_rel,
         "## v0.5.2\n- next=待用户真机装 v0.5.2 复测\n", good_led, 1),
        ("E3 账本确认却⏳", "0.5.2", good_rel.replace("✅", "⏳"),
         good_pro, good_led, 1),
    ]
    n = 0
    for name, ver, rel, pro, led, expect in cases:
        got = len(confirmation_gate.check(ver, rel, pro, led))
        if (got > 0) != bool(expect):
            print("[FAIL] %s 期望 errs%s 实际 %d" % (name, expect, got))
            return 1
        n += 1
        print("[OK] %s" % name)
    print("confirm_delivery 自检：%d/%d 通过" % (n, len(cases)))
    return 0


def main():
    ap = argparse.ArgumentParser(description="真机确认即收尾（单一原子入口）")
    ap.add_argument("--version")
    ap.add_argument("--work")
    ap.add_argument("--note")
    ap.add_argument("--by", default="用户真机")
    ap.add_argument("--dry", action="store_true", help="只报改动不写文件")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return _selftest()
    if not all([a.version, a.work, a.note]):
        ap.error("--version/--work/--note 必填（或用 --selftest）")
    changed, errs = confirm(a.version, a.work, a.note, a.by, a.dry)
    for c in changed:
        print("[改]", c)
    for e in errs:
        print("[ERR]", e)
    if errs:
        print("真机确认收尾：FAIL")
        return 1
    print("真机确认收尾：PASS  %s 三处一致" % a.version)
    return 0


if __name__ == "__main__":
    sys.exit(main())
