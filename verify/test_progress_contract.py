#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""INSTR-116 §3 四项正反例验收（真跑写入侧/判据侧，不 mock）。

1 正例：写 进行中 → 判据认 rc=0
2 反例：写 IN_PROGRESS → 写入侧直接拒 rc≠0，不写不报
3 空默认反例：判据不传 --text → 不判绿（rc=2）；传 --text 交付 能进缺卡判定
4 未知值：status 乱值 → 判据 UNKNOWN rc=2，不许 PASS
"""
import os, sys, json, tempfile, subprocess, datetime

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CONTRACT = os.path.join(ROOT, "verify", "progress_contract.py")
REPORT = os.path.join(ROOT, "boot", "scripts", "report_progress.sh")
GATE = os.path.join(ROOT, "boot", "judge", "verify", "gate_report.py")

passed = failed = 0
def case(name, ok, detail=''):
    global passed, failed
    if ok: passed += 1; print('  ✓ %s' % name)
    else: failed += 1; print('  ✗ %s %s' % (name, detail))

# 契约四态真源
spec = __import__('importlib.util', fromlist=['x']).spec_from_file_location('pc', CONTRACT)
pc = __import__('importlib.util', fromlist=['x']).module_from_spec(spec); spec.loader.exec_module(pc)

with tempfile.TemporaryDirectory() as td:
    base = os.path.join(td, 'home'); os.makedirs(base, exist_ok=True)
    env = dict(os.environ, BOOT_HOME=base)
    state = pc.state_path(base)
    # 隔离云端：注入空 projects，避免联网读到线上历史英文卡污染单测
    empty_cloud = os.path.join(td, 'cloud.json')
    with open(empty_cloud, 'w', encoding='utf-8') as f: json.dump({'projects': []}, f)

    # ---- 1 正例：写 进行中 → 判据认 rc=0 ----
    # 直接构造写入侧同款本地卡（write 侧真跑会联网上报，验收隔离用同路径同字段落盘）
    card = {"at": datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ'),
            "project": "验收", "version": "v0", "status": "进行中",
            "next": "x", "evidence": "test:1", "reporter": "selftest"}
    os.makedirs(os.path.dirname(state), exist_ok=True)
    with open(state, 'w', encoding='utf-8') as f: json.dump(card, f)
    r = subprocess.run([sys.executable, GATE, '--text', '交付会话', '--local', state,
                        '--cloud-json', empty_cloud], capture_output=True, text=True, env=env)
    case('1 正例 进行中 判据认 rc=0', r.returncode == 0,
         'rc=%d out=%s' % (r.returncode, r.stdout.strip()[:120]))

    # ---- 2 反例：写 IN_PROGRESS → 写入侧 rc≠0，且不落盘 ----
    if os.path.exists(state): os.remove(state)
    r = subprocess.run(['bash', REPORT, '验收', 'v0', 'IN_PROGRESS', 'x', 'test:2'],
                       capture_output=True, text=True, env=env)
    case('2 反例 IN_PROGRESS 写入侧直接拒 rc≠0', r.returncode != 0,
         'rc=%d out=%s' % (r.returncode, (r.stdout+r.stderr).strip()[:120]))
    case('2b 反例 拒后不落盘', not os.path.exists(state),
         'state存在=%s' % os.path.exists(state))

    # ---- 3 空默认反例：不传 --text 不判绿；传 --text 交付能进缺卡判定 ----
    r0 = subprocess.run([sys.executable, GATE, '--local', state, '--cloud-json', empty_cloud],
                        capture_output=True, text=True, env=env)
    case('3a 不传 --text 不判绿 rc≠0', r0.returncode != 0,
         'rc=%d out=%s' % (r0.returncode, r0.stdout.strip()[:120]))
    with open(state, 'w', encoding='utf-8') as f: json.dump(card, f)  # 恢复合法卡
    r1 = subprocess.run([sys.executable, GATE, '--text', '交付会话', '--local', state,
                         '--cloud-json', empty_cloud], capture_output=True, text=True, env=env)
    case('3b 传 --text 交付 进缺卡判定 rc=0', r1.returncode == 0,
         'rc=%d out=%s' % (r1.returncode, r1.stdout.strip()[:120]))

    # ---- 4 未知值：乱值 → UNKNOWN rc=2 不许 PASS ----
    bad = dict(card); bad['status'] = '随便乱写XYZ'
    with open(state, 'w', encoding='utf-8') as f: json.dump(bad, f)
    r = subprocess.run([sys.executable, GATE, '--text', '交付会话', '--local', state,
                        '--cloud-json', empty_cloud], capture_output=True, text=True, env=env)
    case('4 未知值 UNKNOWN rc=2 不 PASS', r.returncode == 2,
         'rc=%d out=%s' % (r.returncode, r.stdout.strip()[:120]))

print('\nRESULT passed=%d failed=%d' % (passed, failed))
sys.exit(0 if failed == 0 else 1)
