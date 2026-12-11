#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""R-13 / B1-1 独立收工闸入口（083 要求 zy4 仓内可 cat-file 的锚点）。

三支行为闸（preflight / handoff / rollback）只认 deliver_gate.py 的
GATE_SCRIPTS 与 run_ticket_gate()——本文件不复制逻辑、不改判据编号，
仅做独立可执行薄壳，让 --ticket-gate 有仓内独立落点。

判据（B1-1）：
  正：三支闸全绿 → rc=0
  反：缺闸单 / 闸单缺支 / 闸单无 gates → rc≠0（fail-closed）
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from deliver_gate import GATE_SCRIPTS, run_ticket_gate  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_PLAN = os.path.join(ROOT, 'docs', '交付', 'gate-plan.json')


def _selftest():
    ok = 0
    fail = 0

    def chk(cond, label):
        nonlocal ok, fail
        if cond:
            ok += 1
            print('  ✓ %s' % label)
        else:
            fail += 1
            print('  ✗ %s' % label)

    # 正判据 1：三支闸名齐备且指向真实脚本
    chk(set(GATE_SCRIPTS) == {'preflight', 'handoff', 'rollback'},
        'GATE_SCRIPTS 三支齐备')
    for name, rel in sorted(GATE_SCRIPTS.items()):
        chk(os.path.isfile(os.path.join(ROOT, rel)),
            '%s 脚本存在 %s' % (name, rel))

    # 正判据 2：真实闸单三支全绿 rc=0
    rc = run_ticket_gate(DEFAULT_PLAN)
    chk(rc == 0, '真实闸单三支全绿 rc=0（实得 %d）' % rc)

    # 反判据 1：缺闸单 rc≠0
    rc = run_ticket_gate(os.path.join(ROOT, 'docs', '交付', '__no_such_plan__.json'))
    chk(rc != 0, '缺闸单 rc≠0（实得 %d）' % rc)

    # 反判据 2：闸单无 gates rc≠0（/tmp 造，不落仓）
    empty = '/tmp/ian_ticket_gate_empty.json'
    with open(empty, 'w', encoding='utf-8') as f:
        f.write('{"ticket":"T","gates":[]}')
    rc = run_ticket_gate(empty)
    chk(rc != 0, '闸单无 gates rc≠0（实得 %d）' % rc)
    os.remove(empty)

    print('ticket-gate selftest: %d ok / %d fail' % (ok, fail))
    return 0 if fail == 0 else 1


def main():
    args = sys.argv[1:]
    if '--selftest' in args:
        sys.exit(_selftest())
    plan = DEFAULT_PLAN
    if '--plan' in args:
        i = args.index('--plan')
        if i + 1 < len(args):
            plan = args[i + 1]
    sys.exit(run_ticket_gate(plan))


if __name__ == '__main__':
    main()
