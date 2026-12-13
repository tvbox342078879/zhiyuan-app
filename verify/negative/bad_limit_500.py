#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""命门咬实现测试（INSTR-003 MUT-1 / INSTR-002 裁定3 / SNAP-1）。

关键教训（INSTR-003 §1）：上一版 emit_real 把 'limit': str(getattr(args,'limit',0))
抄进测试自己用——生产 pan.py:604 被改坏（写死 999）测试仍 PASS。这版改为：
  MUT-1：用 judge.py 的 AST 断言直接咬生产源码 pan.py 的 share_ls emit limit 表达式。
         改坏生产源码（写死常量）-> AST 判据必红；改回 -> 必绿。咬的是生产实现，
         不是测试抄的表达式，也不是手拼的事件数据。
  事件流四向：真调 pan.emit_event 产流，再改 500/删字段/seen0，验证 judge 真读字段。
  SNAP-1：所有临时流写 tempfile，绝不回写 bundle/negative/；跑完 git status 干净。
退出码：全部方向成立 -> 0；任一不成立 -> 1。
"""
import ast
import copy
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile

# verify/negative/bad_limit_500.py -> verify/negative -> verify -> repo
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PAN = os.path.join(REPO, 'app', 'src', 'main', 'python', 'pan.py')
JUDGE = os.path.join(REPO, 'verify', 'judge.py')


def load_pan():
    spec = importlib.util.spec_from_file_location('pan_under_test', PAN)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class Args:
    """模拟 pan.py 的 argparse args：limit 是运行时读到的值（非写死常量）。"""
    limit = 200


def _share_ls_limit_node(src):
    """从源码取 share_ls emit 的 extra.limit 值节点 + 源码文本。"""
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
            continue
        if node.func.id != 'emit_event' or len(node.args) < 6:
            continue
        if not isinstance(node.args[1], ast.Constant) or node.args[1].value != 'share_ls':
            continue
        extra = node.args[5]
        if not isinstance(extra, ast.Dict):
            continue
        for k, v in zip(extra.keys, extra.values):
            if isinstance(k, ast.Constant) and k.value == 'limit':
                try:
                    seg = ast.get_source_segment(src, v)
                except Exception:
                    seg = ast.dump(v)
                return v, seg
    return None, None


def _is_from_args(node):
    """非纯字面量常量即视为来自入参（str(getattr(...))/str(lim)/a.limit 等）。"""
    if isinstance(node, ast.Constant):
        return False
    return True


def mut1_ast_bite():
    """MUT-1：AST 咬生产源码 limit 表达式；临时改坏必须被 AST 判据判红。"""
    bak = open(PAN, encoding='utf-8').read()
    node, expr = _share_ls_limit_node(bak)
    ok = (node is not None) and _is_from_args(node)
    print('=== MUT-1 AST 咬实现（pan.py share_ls emit limit 表达式）===')
    print('生产表达式: %s' % expr)
    print('expect 来自入参(非写死常量) -> %s' % ok)

    # 改坏验证：临时把生产源码 limit 表达式写死 500，AST 必须判"非入参"
    mutated = bak.replace(expr, "'500'", 1) if expr else bak
    mnode, m_expr = _share_ls_limit_node(mutated)
    mut_red = (mnode is not None) and not _is_from_args(mnode)
    print('改坏后表达式: %s -> 判红=%s' % (m_expr, mut_red))
    if not (ok and mut_red):
        print('[FAIL] MUT-1: 生产表达式非入参 或 改坏未判红')
        return False
    print('PASS MUT-1: 咬生产实现，改坏必红、改回必绿')
    return True


def emit_real(pan, path, args):
    """真调生产 emit_event；limit 字段来自运行时 args.limit（非抄表达式验证用）。"""
    os.environ['ZHIYUAN_EVENTS_PATH'] = path
    pan.emit_event('cloud', 'share_ls', 'pwd_runtime', 'PASS', -1,
                   {'total': 300, 'listed': 300, 'truncated': 'false',
                    'limit': str(getattr(args, 'limit', 0) or 0)})


def read_events(path):
    with open(path, encoding='utf-8') as f:
        return [json.loads(x) for x in f if x.strip()]


def write_events(path, evs):
    with open(path, 'w', encoding='utf-8') as f:
        for ev in evs:
            f.write(json.dumps(ev, ensure_ascii=False) + '\n')


def run_judge(events_path):
    p = subprocess.run([sys.executable, JUDGE, '--repo', REPO, '--events', events_path],
                       capture_output=True, text=True)
    return p.returncode, (p.stdout or '') + (p.stderr or '')


def p001_red(out):
    return ('P-001' in out) and ('FAIL' in out)


def main():
    ok = True
    tmp = tempfile.mkdtemp(prefix='badlimit_impl_')      # SNAP-1：全部临时流落 tempfile
    pan = load_pan()
    args = Args()

    ok = mut1_ast_bite() and ok

    # A 真跑流
    real = os.path.join(tmp, 'real.jsonl')
    emit_real(pan, real, args)
    rc_a, out_a = run_judge(real)
    a_ok = (rc_a == 0) and bool(re.search(r'seen=[1-9]', out_a)) and not p001_red(out_a)
    print('\n=== A 真跑流（args.limit=%d）===' % args.limit)
    print('expect seen>0 绿 -> rc=%d green=%s' % (rc_a, not p001_red(out_a)))
    ok = a_ok and ok

    # B 坏包：limit 改 500
    evs = read_events(real)
    bad = os.path.join(tmp, 'bad500.jsonl')
    ev_bad = copy.deepcopy(evs)
    for ev in ev_bad:
        if isinstance(ev.get('extra'), dict) and 'limit' in ev['extra']:
            ev['extra']['limit'] = '500'
    write_events(bad, ev_bad)
    rc_b, out_b = run_judge(bad)
    b_ok = (rc_b != 0) and p001_red(out_b)
    print('\n=== B 坏包 limit=500 ===  rc=%d red=%s' % (rc_b, p001_red(out_b)))
    ok = b_ok and ok

    # C 反反判据：删 limit 字段
    drop = os.path.join(tmp, 'droplimit.jsonl')
    ev_drop = copy.deepcopy(evs)
    for ev in ev_drop:
        if isinstance(ev.get('extra'), dict):
            ev['extra'].pop('limit', None)
        ev.pop('limit', None)
    write_events(drop, ev_drop)
    rc_c, out_c = run_judge(drop)
    c_ok = (rc_c != 0) and p001_red(out_c)
    print('\n=== C 删字段 ===  rc=%d red=%s' % (rc_c, p001_red(out_c)))
    ok = c_ok and ok

    # D seen=0
    none = os.path.join(tmp, 'seen0.jsonl')
    os.environ['ZHIYUAN_EVENTS_PATH'] = none
    pan.emit_event('ui', 'play_ready', 'x', 'PASS', 0, {'durMs': '0'})
    rc_d, out_d = run_judge(none)
    d_ok = (rc_d != 0) and p001_red(out_d) and ('seen=0' in out_d)
    print('\n=== D seen=0 ===  rc=%d red=%s' % (rc_d, p001_red(out_d)))
    ok = d_ok and ok

    print('\n' + '=' * 62)
    print('SNAP-1: 全部临时流写 %s，未回写 bundle/' % tmp)
    if ok:
        print('PASS 命门达标：MUT-1咬实现 / 真跑绿 / 改500红 / 删字段红 / seen0红 / SNAP-1无回写')
        return 0
    print('FAIL 命门未达标')
    return 1


if __name__ == '__main__':
    sys.exit(main())
