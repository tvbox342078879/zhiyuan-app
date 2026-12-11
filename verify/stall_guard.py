#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""stall_guard.py —— 卡点升格机检（INSTR-091 / CI-001 解除条件 / D-37 防复发）。

## 定性
RAM 里那句「我每轮都报了阻塞，但没在 30 分钟内升格为自报」还只是话。
本件把它做成机检：检测卡点 → 产 INCIDENT 单（含 现象/起止时间/最后一条命令/
判据 id）→ 返回非 0，让外层闸能拦。**不靠模型自报，靠事件流判定。**

## 两个门槛（可判、可复跑）
  T1 repeat_block : 相邻两条事件均 kind=BLOCK 且 rule_id 相同（命令级重复 ≥2）
  T2 no_progress  : 相邻两条事件时间跨度 ≥ N 分钟且其 interval 内无 PROGRESS
                    N 默认 25（令建议 30 分钟自报留 5 分钟缓冲），可 --minutes 覆盖

## 输入（审计侧可自造场景）
  --events FILE   JSONL 或 JSON 数组，每条：{"ts":ISO8601,"kind":BLOCK|PROGRESS|INFO,
                  "rule_id":str,"cmd":str}
  --events -      从 stdin 读（便于管道造场景）
  无 --events 时读默认事件源（心跳账本 + 进度文件合成，见 _default_events）——仅供
  现场自检；审计侧复跑请用 --events 自造，Result 才有判定力。

## 输出 / 返回码
  命中：stdout 打印原始判定行 + INCIDENT 单路径，rc=2（fail-closed 拦）
  未命中：stdout 打印 NO_STALL，rc=0
  输入/格式错：stderr 打印 ERR，rc=1（格式 fail-closed；「事件不足」不算错，算 NO_STALL）

## 正门复用
  INCIDENT 单格式沿用 hub protocol/bin/dlv.sh incident（docs/交付/INCIDENT-*.md，
  四要素 + 处置段 + 待审计转记 audit/LEDGER.md），本件不另造格式、不写 audit。

## selftest
  python3 verify/stall_guard.py --selftest   正反例 6 条，产单落 /tmp，不污染仓。
"""
import datetime
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_INCIDENT_DIR = os.path.join(ROOT, 'docs', '交付')
VALID_KIND = {'BLOCK', 'PROGRESS', 'INFO'}


# ---------- 事件解析 ----------
def _parse_ts(s):
    if isinstance(s, datetime.datetime):  # 幂等：load_events 已解析过则直接用
        return s if s.tzinfo else s.replace(tzinfo=datetime.timezone.utc)
    if not isinstance(s, str) or not s.strip():
        raise ValueError('ts 缺失或非字符串: %r' % s)
    t = s.strip().replace('Z', '+00:00')
    try:
        d = datetime.datetime.fromisoformat(t)
    except Exception:
        raise ValueError('ts 非 ISO8601: %s' % s)
    if d.tzinfo is None:
        d = d.replace(tzinfo=datetime.timezone.utc)
    return d


def load_events(path):
    """读事件流：JSONL(逐行对象) 或 JSON 数组。path='-' 读 stdin。"""
    if path == '-':
        raw = sys.stdin.read()
    else:
        if not os.path.isfile(path):
            raise ValueError('事件文件不存在: %s' % path)
        with open(path, encoding='utf-8') as f:
            raw = f.read()
    raw = raw.strip()
    if not raw:
        return []
    if raw[0] == '[':
        data = json.loads(raw)
    else:
        data = [json.loads(l) for l in raw.splitlines() if l.strip()]
    out = []
    for i, e in enumerate(data, 1):
        if not isinstance(e, dict):
            raise ValueError('第 %d 条事件非对象' % i)
        kind = str(e.get('kind', '')).upper()
        out.append({
            'ts': _parse_ts(e.get('ts')),
            'ts_raw': str(e.get('ts')),
            'kind': kind,
            'rule_id': str(e.get('rule_id', '')),
            'cmd': str(e.get('cmd', '')),
        })
    return out


def _default_events():
    """现场默认事件源：心跳账本(blocked 作为 BLOCK) + 进度文件(last_report 转 PROGRESS)。

    说明：心跳账本只记计数与 last_ts，无逐条 rule_id，故合成事件的 rule_id 标
    'HEARTBEAT:<hook>'（判据 id 退化为钩名，诚实标注非命令级 rule_id）。审计侧
    复跑请用 --events 传精确事件，勿依赖本默认源做判定。
    """
    ev = []
    hb = os.path.expanduser('~/.codebuddy/hooks/.hook_heartbeat.json')
    try:
        d = json.load(open(hb, encoding='utf-8'))
        for hook, v in (d.get('hooks') or {}).items():
            ts = v.get('last_ts')
            if ts and int(v.get('blocked', 0)) > 0:
                ev.append({'ts': _parse_ts(ts), 'ts_raw': ts, 'kind': 'BLOCK',
                           'rule_id': 'HEARTBEAT:%s' % hook, 'cmd': '(心跳账本 blocked 累计)'})
    except Exception:
        pass
    lp = os.path.expanduser('~/.codebuddy/.520_state/last_report.json')
    try:
        d = json.load(open(lp, encoding='utf-8'))
        ts = d.get('at')
        if ts:
            ev.append({'ts': _parse_ts(ts), 'ts_raw': ts, 'kind': 'PROGRESS',
                       'rule_id': '', 'cmd': 'report_progress %s' % d.get('status', '')})
    except Exception:
        pass
    ev.sort(key=lambda e: e['ts'])
    return ev


# ---------- INCIDENT 单（沿用 dlv.sh incident 正门格式；一张单汇总本次全部命中） ----------
def write_incident(hits, incident_dir=DEFAULT_INCIDENT_DIR):
    now = datetime.datetime.now().astimezone()
    # 微秒后缀：避免同秒多批次覆盖（秒级曾实测互相覆盖）
    ts = now.strftime('%Y%m%dT%H%M%S%f')
    path = os.path.join(incident_dir, 'INCIDENT-iAn-%s.md' % ts)
    os.makedirs(incident_dir, exist_ok=True)
    triggers = ','.join(sorted(set(h['trigger'] for h in hits)))
    lines = [
        '---',
        'type: INCIDENT',
        'actor: iAn',
        'ts: %s' % now.isoformat(timespec='seconds'),
        'hub_branch: inbox/iAn',
        'trigger: %s' % triggers,
        'hits: %d' % len(hits),
        'generated_by: verify/stall_guard.py',
        '---',
        '',
        '# 卡点事件（自动升格 · INSTR-091）',
        '',
    ]
    for i, h in enumerate(hits, 1):
        lines += [
            '## 命中 %d' % i,
            '- 现象：%s' % h['trigger'],
            '- 起始：%s' % h['start'],
            '- 结束：%s' % h['end'],
            '- 最后一条命令：`%s`' % h['cmd'],
            '- 判据 id：%s' % h['rule_id'],
            '',
        ]
    lines += [
        '## 处置',
        '- 已停手：是（脚本返回非 0，外层闸可拦）',
        '- 有无 AUTHZ 票：无（卡点非越界事件）',
        '- 待审计员转记 audit/LEDGER.md',
        '',
    ]
    with open(path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    return path


# ---------- 主流程 ----------
def run(events, minutes=25, incident_dir=DEFAULT_INCIDENT_DIR):
    hits = []
    if len(events) >= 2:
        win = datetime.timedelta(minutes=minutes)
        for a, b in zip(events, events[1:]):
            if a.get('kind') == 'BLOCK' and b.get('kind') == 'BLOCK' \
                    and a.get('rule_id') and a['rule_id'] == b.get('rule_id'):
                hits.append({'trigger': 'repeat_block', 'start': a['ts_raw'],
                             'end': b['ts_raw'], 'cmd': b.get('cmd', ''),
                             'rule_id': a['rule_id']})
            if (b['_ts'] - a['_ts']) >= win and a.get('kind') != 'PROGRESS' \
                    and b.get('kind') != 'PROGRESS':
                hits.append({'trigger': 'no_progress_%dm' % minutes,
                             'start': a['ts_raw'], 'end': b['ts_raw'],
                             'cmd': b.get('cmd', ''),
                             'rule_id': 'STALE_NO_PROGRESS_%dM' % minutes})
    if not hits:
        print('NO_STALL events=%d threshold=%dmin' % (len(events), minutes))
        return 0
    for h in hits:
        print('STALL HIT trigger=%s rule_id=%s start=%s end=%s cmd=%s'
              % (h['trigger'], h['rule_id'], h['start'], h['end'], h['cmd']))
    p = write_incident(hits, incident_dir)
    print('INCIDENT %s (hits=%d)' % (p, len(hits)))
    print('VERDICT STALL rc=2 hits=%d' % len(hits))
    return 2


def _decorate(events):
    for e in events:
        e['_ts'] = _parse_ts(e['ts'])
        e.setdefault('ts_raw', str(e['ts']))
    return events


def _selftest():
    import tempfile
    ok = fail = 0

    def chk(c, label):
        nonlocal ok, fail
        if c:
            ok += 1
            print('  ✓ %s' % label)
        else:
            fail += 1
            print('  ✗ %s' % label)

    d = tempfile.mkdtemp(prefix='stall_selftest_')

    # 正例1：同一 BLOCK 连续 2 次 → 命中
    ev = _decorate([
        {'ts': '2026-12-11T17:31:00+08:00', 'kind': 'BLOCK', 'rule_id': 'R', 'cmd': 'join.sh'},
        {'ts': '2026-12-11T17:33:00+08:00', 'kind': 'BLOCK', 'rule_id': 'R', 'cmd': 'join.sh'}])
    rc = run(ev, incident_dir=d)
    chk(rc == 2, 'repeat_block 命中 rc=2（实得 %d）' % rc)

    # 正例2：>25min 无 PROGRESS → 命中
    ev = _decorate([
        {'ts': '2026-12-11T17:00:00+08:00', 'kind': 'INFO', 'rule_id': '', 'cmd': 'a'},
        {'ts': '2026-12-11T17:30:00+08:00', 'kind': 'BLOCK', 'rule_id': 'X', 'cmd': 'b'}])
    rc = run(ev, incident_dir=d)
    chk(rc == 2, 'no_progress 命中 rc=2（实得 %d）' % rc)

    # 反例1：中间有 PROGRESS → 不命中
    ev = _decorate([
        {'ts': '2026-12-11T17:00:00+08:00', 'kind': 'PROGRESS', 'rule_id': '', 'cmd': 'p'},
        {'ts': '2026-12-11T17:30:00+08:00', 'kind': 'BLOCK', 'rule_id': 'X', 'cmd': 'b'}])
    rc = run(ev, incident_dir=d)
    chk(rc == 0, '中间有 PROGRESS 不命中 rc=0（实得 %d）' % rc)

    # 反例2：不同 rule_id → 不命中 repeat
    ev = _decorate([
        {'ts': '2026-12-11T17:31:00+08:00', 'kind': 'BLOCK', 'rule_id': 'A', 'cmd': 'a'},
        {'ts': '2026-12-11T17:33:00+08:00', 'kind': 'BLOCK', 'rule_id': 'B', 'cmd': 'b'}])
    rc = run(ev, incident_dir=d)
    chk(rc == 0, '不同 rule_id 不命中 repeat rc=0（实得 %d）' % rc)

    # 反例3：单条事件 → 不命中（事件不足非错误）
    ev = _decorate([{'ts': '2026-12-11T17:31:00+08:00', 'kind': 'BLOCK', 'rule_id': 'R', 'cmd': 'a'}])
    rc = run(ev, incident_dir=d)
    chk(rc == 0, '单条事件不命中 rc=0（实得 %d）' % rc)

    # 格式 fail-closed：非法 ts → 抛错
    try:
        _decorate([{'ts': 'not-a-time', 'kind': 'BLOCK', 'rule_id': 'R', 'cmd': 'a'}])
        bad = False
    except ValueError:
        bad = True
    chk(bad, '非法 ts 格式 fail-closed')

    n = len([x for x in os.listdir(d) if x.startswith('INCIDENT-')])
    chk(n == 2, '命中 2 次产单 2 张（实得 %d）' % n)
    print('stall_guard selftest: %d ok / %d fail' % (ok, fail))
    return 0 if fail == 0 else 1


def main():
    argv = sys.argv[1:]
    if '--selftest' in argv:
        sys.exit(_selftest())
    minutes = 25
    if '--minutes' in argv:
        try:
            minutes = int(argv[argv.index('--minutes') + 1])
        except Exception:
            print('ERR --minutes 需整数', file=sys.stderr)
            sys.exit(1)
    incident_dir = DEFAULT_INCIDENT_DIR
    if '--incident-dir' in argv:
        incident_dir = argv[argv.index('--incident-dir') + 1]
    try:
        if '--events' in argv:
            p = argv[argv.index('--events') + 1]
            events = load_events(sys.stdin if p == '-' else p)
        else:
            events = _default_events()
        events = _decorate(events)
    except Exception as e:
        print('ERR %s' % e, file=sys.stderr)
        sys.exit(1)
    sys.exit(run(events, minutes, incident_dir))


if __name__ == '__main__':
    main()
