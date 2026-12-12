#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""进度四态 / 状态文件 / 卡片字段唯一真源（INSTR-iAn-20261213-116 §0 / §1.3）。

写入侧 boot/scripts/report_progress.sh 与判据侧 boot/judge/verify/gate_report.py
共用本模块。全生态只认这一套中文四值；英文 IN_PROGRESS|COMPLETE|BLOCKED|STALE
一律作废，不留等价别名（留别名＝留两套，§4 不做）。

命令行出口（供 shell 写入侧取白名单/路径，避免两处写死）：
  --statuses   空格分隔四态，供 case 循环
  --state-rel  状态文件相对 BOOT_HOME/~ 的路径
  --state-path 状态文件绝对路径（尊重 BOOT_HOME，写入侧落盘用，与判据侧同一处）
  --field <k>  取字段常量 status/project/at
"""
import os
import sys

# §0 定稿四值：进行中 / 待验收 / 已交付 / 已阻塞（顺序稳定，测试按此断言）
STATUSES = ("进行中", "待验收", "已交付", "已阻塞")

# 中文语义：进行中=在做未交；待验收=交了待核；已交付=核过；已阻塞=卡住
# 英文 STALE（久未动）并入「已阻塞」，不单独占档 —— 不留别名。

# §1.3 写入侧与判据侧共用同一状态文件，收敛两处写死路径：
#   旧写入侧 = ~/.codebuddy/.520_state/last_report.json
#   旧判据侧 = ~/.codebuddy/progress_draft.json
# 统一为写入侧实际落盘、且被 stop_guard/next_anchor/stall_guard 消费的 last_report.json。
STATE_REL = os.path.join(".codebuddy", ".520_state", "last_report.json")

# 卡片字段常量（两侧共用同一套键名）
FIELD_PROJECT = "project"
FIELD_STATUS = "status"
FIELD_TIME = "at"          # 本地凭据时间键；云端卡用 updated_at，判据侧两者兼容
CARD_FIELDS = (FIELD_PROJECT, "version", FIELD_STATUS, "next", "evidence", "reporter", FIELD_TIME)


def state_path(base=None):
    """返回本地状态文件绝对路径。base 取 BOOT_HOME，缺省 ~。"""
    root = base or os.environ.get("BOOT_HOME") or os.path.expanduser("~")
    return os.path.join(root, STATE_REL)


def _cli(argv):
    if "--statuses" in argv:
        print(" ".join(STATUSES)); return 0
    if "--state-rel" in argv:
        print(STATE_REL); return 0
    if "--state-path" in argv:
        print(state_path()); return 0
    if "--field" in argv:
        i = argv.index("--field")
        key = argv[i + 1] if i + 1 < len(argv) else ""
        table = {"project": FIELD_PROJECT, "status": FIELD_STATUS,
                 "at": FIELD_TIME, "time": FIELD_TIME}
        if key not in table:
            print("unknown field: %s" % key, file=sys.stderr); return 2
        print(table[key]); return 0
    print(__doc__); return 0


if __name__ == "__main__":
    sys.exit(_cli(sys.argv[1:]))
