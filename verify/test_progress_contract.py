#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""INSTR-iAn-20261213-116R §4 验收：写入侧三条 + 映射材料一条（不碰判据侧）。

1 写 进行中   → report_progress.sh rc=0，本地卡落盘且 status=进行中
2 写 IN_PROGRESS → rc≠0 拒，不落盘（英文作废，不留别名）
3 写任意乱值   → rc≠0 拒，不落盘
4 映射材料 progress_mapping.json 的状态文件路径与写入侧 state_path() 同一处

网络隔离：PATH 前置假 curl 返回 HTTP 200，真跑写入侧脚本（不 mock 脚本本身）。
判据侧（boot/judge/）本令不碰：其差异只写进映射材料，不在本测试断言。
"""
import os, sys, json, tempfile, subprocess, stat

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CONTRACT = os.path.join(ROOT, "verify", "progress_contract.py")
REPORT = os.path.join(ROOT, "boot", "scripts", "report_progress.sh")
MAPPING = os.path.join(ROOT, "verify", "progress_mapping.json")

passed = failed = 0
def case(name, ok, detail=''):
    global passed, failed
    if ok:
        passed += 1; print('  ✓ %s' % name)
    else:
        failed += 1; print('  ✗ %s %s' % (name, detail))

# 契约真源
spec = __import__('importlib.util', fromlist=['x']).spec_from_file_location('pc', CONTRACT)
pc = __import__('importlib.util', fromlist=['x']).module_from_spec(spec); spec.loader.exec_module(pc)

with tempfile.TemporaryDirectory() as td:
    base = os.path.join(td, 'home'); os.makedirs(base, exist_ok=True)
    fakebin = os.path.join(td, 'bin'); os.makedirs(fakebin, exist_ok=True)
    fake_curl = os.path.join(fakebin, 'curl')
    with open(fake_curl, 'w', encoding='utf-8') as f:
        f.write('#!/bin/sh\nprintf "OK\\n200\\n"\n')
    os.chmod(fake_curl, os.stat(fake_curl).st_mode | stat.S_IXUSR)
    env = dict(os.environ, BOOT_HOME=base, PATH=fakebin + os.pathsep + os.environ.get('PATH', ''))
    state = pc.state_path(base)

    def run_write(status):
        if os.path.exists(state):
            os.remove(state)
        r = subprocess.run(['bash', REPORT, '验收', 'v0', status, 'next', 'test:1', 'iAn'],
                           capture_output=True, text=True, env=env)
        return r

    # ---- 1 正例：进行中 rc=0 且落盘 ----
    r = run_write('进行中')
    card = json.load(open(state, encoding='utf-8')) if os.path.exists(state) else {}
    case('1 写 进行中 rc=0 且落盘',
         r.returncode == 0 and card.get('status') == '进行中',
         'rc=%d status=%s out=%s' % (r.returncode, card.get('status'), (r.stdout+r.stderr).strip()[:100]))

    # ---- 2 反例：英文 IN_PROGRESS rc≠0 且不落盘 ----
    r = run_write('IN_PROGRESS')
    case('2 写 IN_PROGRESS rc≠0 拒且不落盘',
         r.returncode != 0 and not os.path.exists(state),
         'rc=%d state存在=%s out=%s' % (r.returncode, os.path.exists(state), (r.stdout+r.stderr).strip()[:100]))

    # ---- 3 反例：乱值 rc≠0 且不落盘 ----
    r = run_write('随便乱写XYZ')
    case('3 写乱值 rc≠0 拒且不落盘',
         r.returncode != 0 and not os.path.exists(state),
         'rc=%d state存在=%s out=%s' % (r.returncode, os.path.exists(state), (r.stdout+r.stderr).strip()[:100]))

    # ---- 4 映射材料路径与写入侧同一处 ----
    mp = json.load(open(MAPPING, encoding='utf-8'))
    tpl = mp['state_file_template'].replace('$HOME', base).replace('${HOME}', base)
    case('4 映射状态路径与写入侧同一处',
         os.path.normpath(tpl) == os.path.normpath(state) and pc.STATE_REL == mp['contract_state_rel'],
         '映射=%s 写入=%s' % (tpl, state))

print('\nRESULT passed=%d failed=%d' % (passed, failed))
sys.exit(0 if failed == 0 else 1)
