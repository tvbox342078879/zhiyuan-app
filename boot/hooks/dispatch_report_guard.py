#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""dispatch_report_guard.py — S-11「派子代理闭环」执行层硬闸（PreToolUse·Agent）。

防的违规（本会话实证）：派子代理只管派、不写阶段回报要求与落盘要求——
S-11 要求派单 prompt 写死「每完成一个分项回报一次进度」，否则主会话
「回来不知道」，结果没落盘、过程不可见。

判据对象（病15：识别范围=对象范围）：只认 tool_name 为派活工具（Agent/Task），
且 prompt 里缺「阶段回报」信号 → deny。记账工具（TaskCreate 等）带
description 也带「进度」字样，但 tool_name 白名单挡住，不误伤。

fail-open：坏输入/异常/非派活 → exit 0，绝不锁死派活通道。
逃生口：prompt 补一句「每完成一个分项回报一次进度」即可过，会话侧可达。

与 agent_turns_guard.py 分工：那个守 max_turns（防跑飞），这个守阶段回报
（防黑盒）；两者都挂 PreToolUse·Agent，互不冲突。
"""
import json
import sys

SPAWN_TOOLS = ('Agent', 'Task')
# 阶段回报信号：命中任一即认为派单写明了回报要求（宽松，宁放过不误伤）
REPORT_MARKS = (
    '每完成一个分项回报',
    '每完成一项回报',
    '阶段回报',
    '回报一次进度',
    '回报进度',
    '分项回报',
    '阶段性的回报',
)


def deny_payload(reason):
    print(json.dumps({
        'hookSpecificOutput': {
            'permissionDecision': 'deny',
            'permissionDecisionReason': reason,
        }
    }, ensure_ascii=False))
    sys.exit(2)


def has_report(text):
    s = str(text or '')
    return any(m in s for m in REPORT_MARKS)


def main():
    if '--probe' in sys.argv:
        print(json.dumps({'probe': True, 'via': 'tool_input.prompt:阶段回报标记',
                          'hit': 'stateless'}, ensure_ascii=False))
        return 0
    raw = sys.stdin.read() if not sys.stdin.isatty() else ''
    try:
        inp = json.loads(raw) if raw.strip() else {}
    except Exception:
        return 0
    ti = inp.get('tool_input') or {}
    if not isinstance(ti, dict):
        return 0
    tool_name = inp.get('tool_name')
    if tool_name not in SPAWN_TOOLS:
        return 0
    prompt = str(ti.get('prompt') or '')
    if not prompt:
        return 0                      # 无 prompt 无法判定 → 放行
    if has_report(prompt):
        return 0                      # 已写明阶段回报 → 放行
    try:
        import os as _os
        _sys_path = _os.path.dirname(_os.path.abspath(__file__))
        if _sys_path not in sys.path:
            sys.path.insert(0, _sys_path)
        import hook_heartbeat
        hook_heartbeat.beat_from_payload(inp, 'dispatch_report_guard.py', blocked=True)
    except Exception:
        pass
    deny_payload(
        'S-11 子代理闭环：派单 prompt 未写「每完成一个分项回报一次进度」。'
        '无阶段回报 → 过程不可见、完成不知落点（本会话实测踩过）。'
        '补一句「每完成一个分项回报一次进度，结果写可回读落点」后重发；'
        '短探查前台派也要写。记账工具（TaskCreate 等）不受此闸。')
    return 0


def selftest():
    import subprocess
    import tempfile
    results = []

    def case(name, cond):
        results.append((name, bool(cond)))

    with tempfile.TemporaryDirectory() as td:
        env = dict(__import__('os').environ, HOME=td,
                   HOOK_HEARTBEAT_STATE=td + '/.hb.json')

        def run(payload):
            p = subprocess.run([sys.executable, __file__], input=json.dumps(payload),
                               capture_output=True, text=True, env=env)
            return p.returncode, p.stdout

        # 合规：带阶段回报标记 → 放行
        for mark in REPORT_MARKS:
            rc, _ = run({'tool_name': 'Agent', 'tool_input': {
                'prompt': '全程简体中文。任务。' + mark + '。'}})
            case('标记[%s]放行' % mark, rc == 0)
        # 违规：派活无阶段回报 → deny
        rc, out = run({'tool_name': 'Agent', 'tool_input': {
            'prompt': '全程简体中文。只做只读探查，报告结果。'}})
        case('派活缺阶段回报 deny(rc=2+deny)', rc == 2 and 'deny' in out and 'S-11' in out)
        # 误伤回归：记账工具带 description 不拦
        rc, _ = run({'tool_name': 'TaskCreate', 'tool_input': {
            'description': '回报进度：任务', 'subject': 'x'}})
        case('TaskCreate 带「回报进度」放行（对象范围）', rc == 0)
        # 非派活 Bash → 放行
        rc, _ = run({'tool_name': 'Bash', 'tool_input': {'command': 'ls'}})
        case('Bash 放行', rc == 0)
        # 坏输入 fail-open
        p = subprocess.run([sys.executable, __file__], input='bad{{',
                           capture_output=True, text=True, env=env)
        case('坏输入 fail-open', p.returncode == 0)
        # tool_name 缺失 → 放行
        rc, _ = run({'tool_input': {'prompt': 'x'}})
        case('tool_name 缺失放行', rc == 0)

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
