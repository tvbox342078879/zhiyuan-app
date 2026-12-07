#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""dispatch_scope_guard.py — 施工动作不得派子代理（PreToolUse·Agent，v0.7.85）。

防的违规（本会话实证）：把「改真实项目 / 出包 / 推私有仓」这类不可逆施工派给子代理，
结果：① 过程黑盒，用户看不到怎么施工；② 子代理自述与实测不符（自述 ship COMPLETE
实测 UNKNOWN）；③ 返工重出包拖后交付。用户明确纪律：子代理只做探查取证任务。

判据对象（病15：识别范围=对象范围）：只认 tool_name∈(Agent,Task)，且 prompt 命中
「施工动词」且未声明「只读/不改文件」→ deny。记账工具（TaskCreate 等）不误伤。

逃生口（会话侧可达）：
  - 真只读探查：prompt 写明「不改文件 / 只读 / 仅探查取证」→ 放行；
  - 确需子代理施工（用户显式授权）：prompt 写明「用户授权子代理施工」→ 放行并留痕。

fail-open：坏输入/异常/非派活 → exit 0，绝不锁死派活通道。
与 agent_turns_guard（守 max_turns）、dispatch_report_guard（守阶段回报）分工不同，三者并存。
"""
import json
import sys

SPAWN_TOOLS = ('Agent', 'Task')

# 施工动词：命中即视为不可逆施工意图（词面判定，宁可要求声明也不静默放行）
CONSTRUCT_MARKS = (
    '改真实项目', '改真实工程', '改源码', '修改真实项目', '写入真实项目',
    '出包', '编译出包', '跑 ship.sh', '执行 ship.sh', 'ship.sh 出包',
    'git push', '推私有仓', '推远端', '提交并推送', '部署云函数',
    '交付 APK', '交付apk', 'present_files', '写 RELEASES', '回填 md5 并出包',
)
# 只读声明：命中任一即认定是探查取证，放行
READONLY_MARKS = (
    '不改文件', '不改代码', '不改任何文件', '只读取证', '只读探查',
    '仅探查', '仅取证', '零代码改动', '不动代码', '不修改任何文件',
    '不修改文件', '只读分析', '不落盘源码',
)
# 显式授权：用户点名允许子代理施工
AUTH_MARKS = ('用户授权子代理施工', '授权子代理施工', '用户明确要求子代理施工')


def deny_payload(reason):
    print(json.dumps({
        'hookSpecificOutput': {
            'permissionDecision': 'deny',
            'permissionDecisionReason': reason,
        }
    }, ensure_ascii=False))
    sys.exit(2)


def classify(prompt):
    s = str(prompt or '')
    if not s:
        return 'empty'
    if any(m in s for m in AUTH_MARKS):
        return 'authorized'
    if any(m in s for m in READONLY_MARKS):
        return 'readonly'
    if any(m in s for m in CONSTRUCT_MARKS):
        return 'construct'
    return 'neutral'


def main():
    if '--probe' in sys.argv:
        print(json.dumps({'probe': True, 'via': 'tool_input.prompt:施工动词',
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
    if inp.get('tool_name') not in SPAWN_TOOLS:
        return 0
    kind = classify(ti.get('prompt'))
    if kind != 'construct':
        return 0
    try:
        import os as _os
        _p = _os.path.dirname(_os.path.abspath(__file__))
        if _p not in sys.path:
            sys.path.insert(0, _p)
        import hook_heartbeat
        hook_heartbeat.beat_from_payload(inp, 'dispatch_scope_guard.py', blocked=True)
    except Exception:
        pass
    deny_payload(
        '施工动作不得派子代理（用户纪律：子代理只做探查取证）。'
        '本派单含施工动词（改真实项目/出包/git push/部署/交付APK 等）——'
        '此类不可逆动作须主会话亲自执行，过程可见、逐项可核。'
        '若确为只读探查，请在 prompt 写明「不改文件/只读取证」；'
        '若用户已显式授权子代理施工，写明「用户授权子代理施工」放行。')
    return 0


def selftest():
    import subprocess
    results = []
    with tempfile_env() as env:
        def run(payload, raw=None):
            p = subprocess.run([sys.executable, __file__],
                               input=raw if raw is not None else json.dumps(payload),
                               capture_output=True, text=True, env=env)
            return p.returncode, p.stdout

        # 施工动词 → deny
        rc, out = run({'tool_name': 'Agent', 'tool_input': {
            'prompt': '全程简体中文。改真实项目并出包，git push 推私有仓。'}})
        results.append(('施工动词 deny', rc == 2 and 'deny' in out))
        # 只读声明 → 放行（探查取证）
        rc, _ = run({'tool_name': 'Agent', 'tool_input': {
            'prompt': '全程简体中文。只读取证，全量取证不改任何文件，报告结论。'}})
        results.append(('只读探查放行', rc == 0))
        # 显式授权 → 放行
        rc, _ = run({'tool_name': 'Agent', 'tool_input': {
            'prompt': '全程简体中文。用户授权子代理施工，改真实项目出包。'}})
        results.append(('显式授权放行', rc == 0))
        # 中性 prompt → 放行
        rc, _ = run({'tool_name': 'Agent', 'tool_input': {'prompt': '写一段文档说明'}})
        results.append(('中性放行', rc == 0))
        # 记账工具带施工词 → 不误伤
        rc, _ = run({'tool_name': 'TaskCreate', 'tool_input': {
            'subject': 'x', 'description': '出包并 git push 的任务'}})
        results.append(('TaskCreate 不误伤', rc == 0))
        # 非派活 Bash → 放行
        rc, _ = run({'tool_name': 'Bash', 'tool_input': {'command': 'ship.sh 出包'}})
        results.append(('Bash 放行', rc == 0))
        # 坏输入 fail-open
        rc, _ = run(None, raw='bad{{')
        results.append(('坏输入 fail-open', rc == 0))
        # tool_name 缺失 → 放行
        rc, _ = run({'tool_input': {'prompt': '改真实项目出包'}})
        results.append(('无 tool_name 放行', rc == 0))

    npass = sum(1 for _, ok in results if ok)
    for name, ok in results:
        print(('  ✓ ' if ok else '  ✗ ') + name)
    print('selftest: %d/%d' % (npass, len(results)))
    sys.exit(0 if npass == len(results) else 1)


class tempfile_env:
    """上下文管理器：隔离 HOME/心跳状态，避免 selftest 污染真实 hook 状态。"""
    import tempfile as _tf
    def __enter__(self):
        import os, tempfile
        self._td = tempfile.TemporaryDirectory()
        return dict(os.environ, HOME=self._td.name,
                    HOOK_HEARTBEAT_STATE=self._td.name + '/.hb.json')
    def __exit__(self, *a):
        self._td.cleanup()


if __name__ == '__main__':
    if '--selftest' in sys.argv:
        selftest()
    else:
        try:
            sys.exit(main())
        except Exception:
            sys.exit(0)  # fail-open
