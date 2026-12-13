#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""M0 判据判定器：静态断言 + AST 咬实现断言 + 运行时事件流断言。
用法：
  python3 verify/judge.py --repo .                              # 判当前工作树（应全绿）
  python3 verify/judge.py --repo . --base <ref>                  # 判基线源码（应红 >= 4，先红证据）
  python3 verify/judge.py --repo . --events <EventLog.jsonl>     # 追加 P-001 命门事件流判定
断言类型（criteria/*.json 的 assert）：
  all_of / any_of : 静态文本包含（历史判据，保留）
  ast           : AST 解析生产源码，检查 emit 调用的字段表达式是否来自入参/含指定键
                    ——咬实现：改坏生产源码必红，不依赖能否真调函数（无 SDK 可用）
退出码：全 PASS -> 0；有 FAIL（含 P-001） -> 1。
"""
import argparse
import ast
import glob
import json
import os
import subprocess
import sys

ROOT = None
BASE = None
EVENTS = None

# 命门目标事件名：审计方裁定写 pan_ls，代码内实际 emit 为 share_ls，两者都认。
P001_ACTIONS = ('pan_ls', 'share_ls')


def read_file(rel):
    """base 模式读 git show <base>:<rel>；否则读工作树文件。"""
    if BASE:
        try:
            return subprocess.run(['git', 'show', '%s:%s' % (BASE, rel)], cwd=ROOT,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  text=True, encoding='utf-8').stdout
        except Exception:
            return ''
    p = os.path.join(ROOT, rel)
    if not os.path.exists(p):
        return ''
    with open(p, encoding='utf-8', errors='replace') as f:
        return f.read()


def _emit_calls(tree, call_name):
    """遍历 AST，产出所有 call_name(...) 调用节点。"""
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            f = node.func
            nm = f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else None)
            if nm == call_name:
                yield node


def _call_action(call):
    """取 emit_event 的第 2 个位置参数（action 字面量）。"""
    if len(call.args) >= 2 and isinstance(call.args[1], ast.Constant):
        return str(call.args[1].value)
    return None


def _extra_dict(call):
    """取 emit_event 的 extra 字典参数：优先关键字 extra，否则第 5 位置参数(dict)。"""
    for kw in call.keywords:
        if kw.arg == 'extra' and isinstance(kw.value, ast.Dict):
            return kw.value
    if len(call.args) >= 6 and isinstance(call.args[5], ast.Dict):
        return call.args[5]
    return None


def _dict_value(d, key):
    for k, v in zip(d.keys, d.values):
        if isinstance(k, ast.Constant) and str(k.value) == key:
            return v
    return None


def _is_from_args(node):
    """值表达式是否来自入参（非常量写死）：
    接受 Attribute(a.limit) / Name(limit) / Call(getattr(...)) / BinOp/IfExp 含这些；
    拒绝纯 Constant（写死字面量）。
    """
    if isinstance(node, ast.Constant):
        return False
    if isinstance(node, (ast.Attribute, ast.Name, ast.Subscript, ast.Call)):
        return True
    for child in ast.iter_child_nodes(node):
        if _is_from_args(child):
            return True
    return False


def _lit_value(node):
    """若节点是字面量常量，返回其字符串值；否则 None。"""
    if isinstance(node, ast.Constant):
        return str(node.value)
    return None


def _func_extra(tree, func_name, action):
    """定位 def func_name 函数体内、构造 action 事件的 rec 字典里的 extra 子字典。"""
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == func_name:
            for sub in ast.walk(node):
                if isinstance(sub, ast.Dict):
                    kv = {}
                    for k, v in zip(sub.keys, sub.values):
                        if isinstance(k, ast.Constant):
                            kv[str(k.value)] = v
                    # rec 字典：含 action 常量 与 extra 子字典
                    act = _lit_value(kv.get('action')) if 'action' in kv else None
                    if act == action and isinstance(kv.get('extra'), ast.Dict):
                        return kv['extra']
            return None
    return None


def eval_ast(a):
    """AST 咬实现断言：检查生产源码 emit 调用的字段表达式。
    两种定位：emit_call+action（emit_event 门面） / func+action（自定义 emit 函数体内 rec）。"""
    rel = a.get('file', '')
    src = read_file(rel)
    if not src:
        return False, '源码不存在:%s' % rel
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        return False, 'AST 解析失败:%s' % e
    call_name = a.get('emit_call', 'emit_event')
    action = a.get('action')
    need = a.get('extra', {}) or {}
    hit = None
    if a.get('func_emit'):
        # 在指定函数体内找 emit_event(action) 调用的 extra 字典（门面函数转发场景）
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == a['func_emit']:
                for call in _emit_calls(node, call_name):
                    if action is not None and _call_action(call) != action:
                        continue
                    d = _extra_dict(call)
                    if d is not None:
                        hit = d
                        break
    elif a.get('func'):
        hit = _func_extra(tree, a['func'], action)
    else:
        for call in _emit_calls(tree, call_name):
            if action is not None and _call_action(call) != action:
                continue
            d = _extra_dict(call)
            if d is None:
                continue
            hit = d
            break
    if hit is None:
        return False, '未找到 emit(action=%s) 的 extra 字典' % action
    miss = []
    for key, rule in need.items():
        v = _dict_value(hit, key)
        if v is None:
            miss.append('%s:缺键' % key)
            continue
        if rule.get('from_args') and not _is_from_args(v):
            miss.append('%s:写死常量(非入参)' % key)
        if 'literal' in rule and _lit_value(v) != str(rule['literal']):
            miss.append('%s:非字面量%s' % (key, rule['literal']))
        if rule.get('nonempty') and _lit_value(v) == '':
            miss.append('%s:空字面量' % key)
    if miss:
        return False, ';'.join(miss)
    return True, 'AST 咬实现:%s extra 键与表达式合规' % action


def eval_assert(a):
    if 'all_of' in a:
        txt = read_file(a['file'])
        miss = [s for s in a['all_of'] if s not in txt]
        return (not miss), ('缺失:' + ','.join(miss)) if miss else ''
    if 'any_of' in a:
        for sub in a['any_of']:
            ok, _ = eval_assert(sub)
            if ok:
                return True, ''
        return False, 'any_of 全不满足'
    if 'ast' in a:
        return eval_ast(a['ast'])
    return False, '未知断言类型'


def _limit_of(ev):
    """从事件取 limit：顶层优先，其次 extra.limit。统一按字符串比较。"""
    if 'limit' in ev:
        return ev.get('limit')
    extra = ev.get('extra')
    if isinstance(extra, dict) and 'limit' in extra:
        return extra.get('limit')
    return None


def eval_events(path):
    """事件流判定（命门）：目标 ls 事件 limit==500 -> P-001 FAIL。
    返回 (ok, reason)。不靠静态 contains，断的是运行时事件里的字段值。"""
    if not path or not os.path.isfile(path):
        return False, '事件流文件不存在或未给(%s)' % path
    hit, seen, missing = 0, 0, 0
    with open(path, encoding='utf-8', errors='replace') as f:
        for raw in f:
            raw = raw.strip()
            if not raw:
                continue
            try:
                ev = json.loads(raw)
            except Exception:
                continue
            if not isinstance(ev, dict):
                continue
            if str(ev.get('action', '')) not in P001_ACTIONS:
                continue
            seen += 1
            lim = _limit_of(ev)
            if lim is None:
                missing += 1
            elif str(lim).strip() == '500':
                hit += 1
    if seen == 0:
        return False, ('seen=0：一条 %s 事件都没跑到（不测≠通过，拒绝判 PASS）'
                       % '/'.join(P001_ACTIONS))
    if missing:
        return False, ('seen=%d，其中 %d 条缺 limit 字段（生产 emit 未带真实 limit/字段被删'
                       '——字段真被读才会红，拒绝判 PASS）' % (seen, missing))
    if hit:
        return False, ('seen=%d，命中 %d 条 %s limit==500（坏包：limit 回退到 500）'
                       % (seen, hit, '/'.join(P001_ACTIONS)))
    return True, ('seen=%d，%s limit 均 != 500' % (seen, '/'.join(P001_ACTIONS)))


def main():
    global ROOT, BASE, EVENTS
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default='.')
    ap.add_argument('--base', default=None)
    ap.add_argument('--events', default=None,
                    help='运行时事件流 JSONL；pan_ls/share_ls 的 limit==500 判 P-001 红')
    args = ap.parse_args()
    ROOT = os.path.abspath(args.repo)
    BASE = args.base
    EVENTS = args.events

    files = sorted(glob.glob(os.path.join(ROOT, 'verify', 'criteria', '*.json')))
    if not files:
        print('PASS 0 / FAIL 1  (判据文件缺失)')
        return 1

    passed = 0
    failed = 0
    print('=' * 62)
    print('M0 判据判定   repo=%s  base=%s  events=%s'
          % (ROOT, BASE or '(工作树)', EVENTS or '(未启用)'))
    print('=' * 62)
    for fp in files:
        with open(fp, encoding='utf-8') as f:
            c = json.load(f)
        ok, why = eval_assert(c['assert'])
        issue = c.get('issue') or '—'
        if ok:
            passed += 1
            verdict = 'PASS'
        else:
            failed += 1
            verdict = 'FAIL'
        line = '%-8s %-6s 挂:%-6s' % (c['id'], verdict, issue)
        if why:
            line += '  ' + why
        print(line)

    if EVENTS is not None:
        ok, why = eval_events(EVENTS)
        print('-' * 62)
        print('事件流判定（命门 P-001 机检，非静态 contains）  file=%s' % EVENTS)
        if ok:
            passed += 1
            print('%-8s %-6s 挂:%-6s  %s' % ('P-001', 'PASS', 'P-001', why))
        else:
            failed += 1
            print('%-8s %-6s 挂:%-6s  %s' % ('P-001', 'FAIL', 'P-001', why))

    print('-' * 62)
    print('绿 %d / 红 %d' % (passed, failed))
    print('rc=%d' % (1 if failed else 0))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
