#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
我侧施工账本（WS = Work Sheet）—— 唯一真源 LEDGER.jsonl（append-only）。

定位（与 app 侧台账区分）：
  - app 侧台账：app 使用中产生、上私有仓、换机找回（LedgerBackup/DataRecoveryScreen）。
  - 我侧账本：修复过程中产生，记「症状→根因→修法→证据→对应 SOP」，收尾闸落点。

设计：
  - 一行一事件（work/bind/verify），按 id 折叠成当前态；历史事件不改写（append-only）。
  - 收尾闸：add/bind 时 sopId 必填且必须已在 apply_sop.py.SOP_PATCHES 登记，否则拒收（rc=1）。
  - 可溯源：evidence 必填，须指回文件+行号（B-18）；三态诚实：status/verified 不互相折叠（B-02）。
  - 时间口径：UTC+8（与云函数 day()/localEpochDay() 一致）。

用法（项目根执行）：
  python3 scripts/work_ledger.py add --module M --symptom S --cause C --fix F --evidence E --sop-id ID
  python3 scripts/work_ledger.py bind WS-001 --sop-id ID          # 补绑 SOP（历史工单）
  python3 scripts/work_ledger.py verify WS-001 --by 谁 --result yes|no|unknown --note 凭据
  python3 scripts/work_ledger.py list [--module M] [--status fixed|open|undetermined]
  python3 scripts/work_ledger.py show WS-001
  python3 scripts/work_ledger.py gap                              # 收尾闸：报缺口，有硬缺口 rc=1

退出码：0=无硬缺口 / 1=存在硬缺口或参数/闸违规。
"""
import os
import sys
import json
import argparse
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, 'scripts')
LEDGER = os.path.join(ROOT, 'LEDGER.jsonl')
sys.path.insert(0, SCRIPTS)
import apply_sop  # noqa: E402  —— 复用 SOP_PATCHES 作 sopId 白名单（收尾闸）


def now8():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')


def load():
    """按文件顺序折叠事件，返回 {wid: 当前态 dict}；无法解析的行跳过并计入 malformed。"""
    recs, malformed = {}, 0
    if not os.path.exists(LEDGER):
        return recs, malformed
    with open(LEDGER, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except ValueError:
                malformed += 1
                continue
            wid = o.get('id')
            if not wid:
                malformed += 1
                continue
            cur = recs.setdefault(wid, {})
            cur.update(o)                       # 后写覆盖前写（bind/verify 只带增量字段）
            cur.setdefault('_events', []).append(o.get('type', 'work'))
    return recs, malformed


def append(event):
    event.setdefault('ts', now8())
    with open(LEDGER, 'a', encoding='utf-8') as f:
        f.write(json.dumps(event, ensure_ascii=False) + '\n')


def next_id(recs):
    nums = [int(w.split('-')[1]) for w in recs if w.startswith('WS-') and w[3:].isdigit()]
    return 'WS-%03d' % (max(nums) + 1 if nums else 1)


def check_sop(sid):
    """收尾闸：sopId 必须已在脚本 SOP_PATCHES 登记。"""
    if not sid:
        return 'sopId 为空：修复必须绑定 SOP（先给 apply_sop.py 加条目）'
    if sid not in apply_sop.SOP_PATCHES:
        return 'sopId=%s 未在 apply_sop.py.SOP_PATCHES 登记（先建 SOP 再收尾）' % sid
    return None


def cmd_add(a):
    recs, _ = load()
    err = check_sop(a.sop_id)
    if err:
        print('[REJECT] ' + err)
        return 1
    if not a.evidence or '.kt:' not in a.evidence and '.py:' not in a.evidence:
        print('[REJECT] evidence 必须指回文件+行号（如 MainActivity.kt:3527）')
        return 1
    wid = next_id(recs)
    append({
        'id': wid, 'type': 'work', 'date': now8(), 'module': a.module,
        'symptom': a.symptom, 'rootCause': a.cause, 'fix': a.fix,
        'evidence': a.evidence, 'sopId': a.sop_id, 'status': a.status,
        'verified': 'unknown',
    })
    print('[OK] %s 已登记（sopId=%s，收尾闸通过）' % (wid, a.sop_id))
    return 0


def cmd_bind(a):
    recs, _ = load()
    if a.id not in recs:
        print('[REJECT] %s 不存在' % a.id)
        return 1
    err = check_sop(a.sop_id)
    if err:
        print('[REJECT] ' + err)
        return 1
    append({'id': a.id, 'type': 'bind', 'sopId': a.sop_id})
    print('[OK] %s 已补绑 sopId=%s' % (a.id, a.sop_id))
    return 0


def cmd_verify(a):
    recs, _ = load()
    if a.id not in recs:
        print('[REJECT] %s 不存在' % a.id)
        return 1
    append({'id': a.id, 'type': 'verify', 'verified': a.result,
            'verifiedBy': a.by, 'verifyNote': a.note})
    print('[OK] %s 验证态=%s（by=%s）' % (a.id, a.result, a.by))
    return 0


def cmd_list(a):
    recs, bad = load()
    print('%-7s %-10s %-14s %-13s %-9s %s' % ('ID', '模块', '状态', 'sopId', '验证', '症状'))
    print('-' * 92)
    for wid, r in recs.items():
        if a.module and r.get('module') != a.module:
            continue
        if a.status and r.get('status') != a.status:
            continue
        print('%-7s %-10s %-14s %-13s %-9s %s' % (
            wid, r.get('module', '')[:10], r.get('status', ''), r.get('sopId', '') or '(无)',
            r.get('verified', ''), r.get('symptom', '')[:34]))
    if bad:
        print('[WARN] 跳过 %d 行无法解析记录' % bad)
    return 0


def cmd_show(a):
    recs, _ = load()
    r = recs.get(a.id)
    if not r:
        print('[FAILED] %s 不存在' % a.id)
        return 1
    for k in ('id', 'date', 'module', 'status', 'verified', 'sopId',
              'symptom', 'rootCause', 'fix', 'evidence', 'verifiedBy', 'verifyNote', '_events'):
        if k in r:
            print('%-12s %s' % (k + ':', r[k]))
    return 0


def cmd_gap(a):
    """收尾闸：硬缺口 rc=1；无法判定只报不算失败（B-02）。"""
    recs, bad = load()
    sop = set(apply_sop.SOP_PATCHES)
    hard, unknown = [], []
    for wid, r in recs.items():
        sid = r.get('sopId', '')
        if not sid:
            hard.append('%s 未绑 sopId（症状：%s）' % (wid, r.get('symptom', '')[:24]))
        elif sid not in sop:
            hard.append('%s 的 sopId=%s 断链（SOP 表里没有）' % (wid, sid))
        if r.get('status') == 'fixed' and r.get('verified') != 'yes':
            unknown.append('%s 已修但未验真机（verified=%s，三态=无法判定）'
                           % (wid, r.get('verified', 'unknown')))
    bound = {r.get('sopId') for r in recs.values() if r.get('sopId')}
    for sid in sorted(sop - bound):
        unknown.append('SOP %s 无账本条目（历史条目，无法判定是否需补）' % sid)
    if bad:
        unknown.append('%d 行账本无法解析（无法判定）' % bad)
    for x in hard:
        print('[HARD] ' + x)
    for x in unknown:
        print('[UNKNOWN] ' + x)
    print('---')
    print('硬缺口 %d / 无法判定 %d / 账本工单 %d / SOP %d'
          % (len(hard), len(unknown), len(recs), len(sop)))
    return 1 if hard else 0


def main():
    p = argparse.ArgumentParser(description='我侧施工账本（LEDGER.jsonl 唯一真源）')
    sub = p.add_subparsers(dest='cmd')
    a = sub.add_parser('add', help='登记新工单（sopId 必填且已登记）')
    a.add_argument('--module', required=True)
    a.add_argument('--symptom', required=True)
    a.add_argument('--cause', required=True)
    a.add_argument('--fix', required=True)
    a.add_argument('--evidence', required=True)
    a.add_argument('--sop-id', required=True, dest='sop_id')
    a.add_argument('--status', default='fixed', choices=['fixed', 'open', 'undetermined'])
    b = sub.add_parser('bind', help='给历史工单补绑 sopId')
    b.add_argument('id')
    b.add_argument('--sop-id', required=True, dest='sop_id')
    v = sub.add_parser('verify', help='登记验证态与凭据')
    v.add_argument('id')
    v.add_argument('--by', required=True)
    v.add_argument('--result', required=True, choices=['yes', 'no', 'unknown'])
    v.add_argument('--note', required=True)
    l = sub.add_parser('list', help='列出工单')
    l.add_argument('--module')
    l.add_argument('--status')
    s = sub.add_parser('show', help='看单条详情')
    s.add_argument('id')
    sub.add_parser('gap', help='收尾闸：交叉检查账本缺口')
    args = p.parse_args()
    fn = {'add': cmd_add, 'bind': cmd_bind, 'verify': cmd_verify,
          'list': cmd_list, 'show': cmd_show, 'gap': cmd_gap}.get(args.cmd)
    if not fn:
        p.print_help()
        return 0
    return fn(args)


if __name__ == '__main__':
    sys.exit(main())
