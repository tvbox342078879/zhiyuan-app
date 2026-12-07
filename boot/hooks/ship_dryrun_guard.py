#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ship_dryrun_guard.py — 出包前先 dry-run 核参数（PreToolUse·Bash 硬闸）。

防的违规（本会话实证，B-03/B-08/B-13）：出包连错三次——漏参数、
APK 文件名与 RELEASES.md 占位行不一致，全靠 ship.sh 前置校验事后拦。
本闸把「出包前先跑 dry-run」从口头承诺变成硬要求。

判据对象（病15）：只认「正式出包命令」——命令含 ship.sh 且不含 --dry-run
且带版本名参数。读操作、dry-run 本身、其他脚本一律放行。

记账：dry-run 的真成功由 ship.sh 自己在 DRY_RUN_OK 处写一笔 {版本: ts} 到
状态文件（set -e 保证机检全过才写，dry-run 失败不写）；本闸 PreToolUse 阶段
**只读不写**，正式出包时查该版本是否有当天成功 dry-run 记录，无则 deny。
v0.7.76 修复：旧版本闸在 PreToolUse 就记账，导致 dry-run 实际执行失败（rc≠0）
也记了账、后续裸出包被假放行——记账时机移到 ship.sh 成功点消除此漏洞。
ship.sh 自带文件名自动读防呆是第二道闸：本闸管「先核过」，ship.sh 管「核得对」。

fail-open：读不到命令/状态/异常 → 放行（不阻塞出包），但出包动作仍受
ship.sh 前置校验约束，不会因放行而漏过错误参数。
可由 SHIP_GUARD_OFF=1 显式关闭（紧急出包）。
"""
import json
import os
import re
import sys
import time

STATE = os.environ.get('SHIP_GUARD_STATE') or os.path.expanduser(
    '~/.codebuddy/hooks/.ship_dryrun_state.json')
SHIP_RE = re.compile(r'\bship\.sh\b')
DRY_RUN = '--dry-run'
VER_RE = re.compile(r'\bship\.sh\b\s+(?:--dry-run\s+)?(\d+\.\d+\.\d+)')
STATE_TTL = 86400  # dry-run 记录当天有效（24h）


def _load():
    try:
        d = json.load(open(STATE, encoding='utf-8'))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _save(d):
    try:
        os.makedirs(os.path.dirname(STATE), exist_ok=True)
        tmp = STATE + '.tmp'
        json.dump(d, open(tmp, 'w', encoding='utf-8'))
        os.replace(tmp, STATE)
    except Exception:
        pass


def classify(cmd):
    """返回 (kind, ver)：kind ∈ dryrun / ship / none。"""
    s = str(cmd or '')
    if not SHIP_RE.search(s):
        return 'none', ''
    m = VER_RE.search(s)
    ver = m.group(1) if m else ''
    if DRY_RUN in s:
        return 'dryrun', ver
    return 'ship', ver


def deny_payload(reason):
    print(json.dumps({
        'hookSpecificOutput': {
            'permissionDecision': 'deny',
            'permissionDecisionReason': reason,
        }
    }, ensure_ascii=False))
    sys.exit(2)


def main():
    if os.environ.get('SHIP_GUARD_OFF') == '1':
        return 0
    if '--probe' in sys.argv:
        print(json.dumps({'probe': True, 'via': 'command:ship.sh+dry-run状态',
                          'state': STATE}, ensure_ascii=False))
        return 0
    raw = sys.stdin.read() if not sys.stdin.isatty() else ''
    try:
        inp = json.loads(raw) if raw.strip() else {}
    except Exception:
        return 0
    ti = inp.get('tool_input') if isinstance(inp.get('tool_input'), dict) else {}
    cmd = str(inp.get('command') or ti.get('command') or '')
    kind, ver = classify(cmd)
    if kind == 'none':
        return 0
    if kind == 'dryrun':
        return 0                       # 记账已移交 ship.sh 成功点；本闸只读不写
    # kind == ship：正式出包，读 dry-run 账（由 ship.sh 在 DRY_RUN_OK 处写）
    if not ver:
        return 0                       # 解析不到版本 → 无法判定 → 放行
    d = _load()
    ts = int(d.get(ver) or 0)
    if ts and (time.time() - ts) <= STATE_TTL:
        return 0                       # 当天跑过 dry-run → 放行
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import hook_heartbeat
        hook_heartbeat.beat_from_payload(inp, 'ship_dryrun_guard.py', blocked=True)
    except Exception:
        pass
    deny_payload(
        '出包硬闸：版本 %s 未见当天 dry-run 记录。出包连错三次（漏参数/文件名错）的'
        '防呆要求——先跑 ./ship.sh --dry-run <版本> <版本码> ... 核四参数对齐 '
        'RELEASES.md 占位行，再正式出包。紧急出包可设 SHIP_GUARD_OFF=1 跳过本闸，'
        '但 ship.sh 前置校验仍在。' % ver)
    return 0


def selftest():
    import subprocess
    import tempfile
    results = []

    def case(name, cond):
        results.append((name, bool(cond)))

    with tempfile.TemporaryDirectory() as td:
        env = dict(os.environ, HOME=td, SHIP_GUARD_STATE=td + '/.ship.json',
                   HOOK_HEARTBEAT_STATE=td + '/.hb.json')

        def run(cmd):
            p = subprocess.run([sys.executable, __file__],
                               input=json.dumps({'tool_name': 'Bash',
                                                 'tool_input': {'command': cmd}}),
                               capture_output=True, text=True, env=env)
            return p.returncode, p.stdout

        # classify 正确性
        case('普通命令 none', classify('ls -l')[0] == 'none')
        case('dry-run 分类', classify('./ship.sh --dry-run 0.7.75 127 x.apk c.json')[0] == 'dryrun')
        case('正式出包分类', classify('./ship.sh 0.7.75 127 x.apk c.json')[0] == 'ship')
        case('版本解析', classify('./ship.sh 0.7.75 127 x.apk c.json')[1] == '0.7.75')
        import time as _t
        sp = td + '/.ship.json'

        def book(ver):
            """模拟 ship.sh 在 DRY_RUN_OK 成功点写账（本闸自己不写）。"""
            d = {}
            try:
                d = json.load(open(sp, encoding='utf-8'))
            except Exception:
                pass
            d[ver] = int(_t.time())
            json.dump(d, open(sp, 'w', encoding='utf-8'))

        # 违规：裸出包（无 dry-run 记录）→ deny
        rc, out = run('./ship.sh 0.7.75 127 x.apk c.json')
        case('裸出包 deny', rc == 2 and 'deny' in out and '0.7.75' in out)
        # 关键回归：dry-run 经本闸不记账（记账在 ship.sh 成功点）
        run('./ship.sh --dry-run 0.7.75 127 x.apk c.json')
        case('dry-run本闸不记账', not os.path.exists(sp))
        rc, _ = run('./ship.sh 0.7.75 127 x.apk c.json')
        case('dry-run未记账→出包仍deny（堵时序漏洞）', rc == 2)
        # 合规：模拟 ship.sh 成功写账后，正式出包 → 放行
        book('0.7.75')
        rc, _ = run('./ship.sh 0.7.75 127 x.apk c.json')
        case('ship.sh成功记账后出包放行', rc == 0)
        # 另一版本未记账 → deny（账本按版本隔离）
        rc, _ = run('./ship.sh 0.9.99 999 y.apk c.json')
        case('另一版本裸出包deny', rc == 2)
        # dry-run 本身不拦
        rc, _ = run('./ship.sh --dry-run 0.8.00 200 z.apk c.json')
        case('dry-run本身放行', rc == 0)
        # 紧急开关
        env_off = dict(env, SHIP_GUARD_OFF='1')
        p = subprocess.run([sys.executable, __file__],
                           input=json.dumps({'tool_name': 'Bash',
                                             'tool_input': {'command': './ship.sh 1.0.0 1 x.apk c.json'}}),
                           capture_output=True, text=True, env=env_off)
        case('SHIP_GUARD_OFF放行', p.returncode == 0)
        # 坏输入 fail-open
        p = subprocess.run([sys.executable, __file__], input='bad{{',
                           capture_output=True, text=True, env=env)
        case('坏输入fail-open', p.returncode == 0)

    npass = sum(1 for _, ok in results if ok)
    for name, ok in results:
        print(('  ✓ ' if ok else '  ✗ ') + name)
    print('selftest: %d/%d' % (npass, len(results)))
    sys.exit(0 if npass == len(results) else 1)


if __name__ == '__main__':
    if '--selftest' in sys.argv:
        selftest()
    else:
        try:
            sys.exit(main())
        except Exception:
            sys.exit(0)  # fail-open
