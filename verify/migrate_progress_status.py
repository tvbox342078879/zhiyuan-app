#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""INSTR-116 §4 迁移期一次性脚本：把本地/JSON 卡里的英文 status 转中文四态。

不做常驻别名（留别名＝留两套，§0/§4）。本脚本是一次性迁移工具，不进写入侧/
判据侧运行时链路；迁移完各模型的下一次 report 即由写入侧强制中文（英文 rc=2）。

映射（仅本脚本内，一次性）：
  IN_PROGRESS→进行中  COMPLETE→待验收  BLOCKED→已阻塞  STALE→已阻塞

用法:
  python3 verify/migrate_progress_status.py --dry-run          # 只列会改的卡，不写
  python3 verify/migrate_progress_status.py --apply            # 落盘（带 .bak）
  python3 verify/migrate_progress_status.py --apply --file F   # 指定单个 JSON 卡
目标（无 --file 时）：~/.codebuddy/.520_state/last_report.json（契约路径）
"""
import os, sys, json, shutil, datetime

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "verify"))
import progress_contract as pc

MAP = {"IN_PROGRESS": "进行中", "COMPLETE": "待验收",
       "BLOCKED": "已阻塞", "STALE": "已阻塞"}


def targets(explicit):
    if explicit:
        return [explicit]
    return [pc.state_path()]


def main(argv):
    apply = "--apply" in argv
    explicit = None
    if "--file" in argv:
        i = argv.index("--file"); explicit = argv[i + 1] if i + 1 < len(argv) else None
    mode = "APPLY" if apply else "DRY-RUN"
    print("[migrate] mode=%s  targets=%s" % (mode, targets(explicit)))
    changed = skipped = 0
    for path in targets(explicit):
        if not os.path.isfile(path):
            print("  · 跳过（不存在）: %s" % path); skipped += 1; continue
        try:
            d = json.load(open(path, encoding='utf-8'))
        except Exception as e:
            print("  · 跳过（不可读）: %s %s" % (path, e)); skipped += 1; continue
        old = d.get(pc.FIELD_STATUS)
        if old not in MAP:
            print("  · 无需迁移（status=%s）: %s" % (old, path)); skipped += 1; continue
        new = MAP[old]
        print("  + %s: %s → %s" % (path, old, new))
        changed += 1
        if apply:
            shutil.copy2(path, path + ".bak")
            d[pc.FIELD_STATUS] = new
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(d, f, ensure_ascii=False); f.write('\n')
            print("     已写回，备份 %s.bak" % path)
    print("[migrate] done changed=%d skipped=%d" % (changed, skipped))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
