#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""install 全量技能同源判据（W6）。

两安装器用途不同（520pro/install.sh 全量用户级；boot/install.sh 冷启动包），
不做"整段文本一致"的假判据——改判**行为锚点**：两者都具备全量技能覆盖能力，
且包内 install.sh 从 judge 树补装（零联网）、三件套 B-16 硬依赖在位。
判据不联网、只读取文件，缺失/失配 → ✗（真阳性失败），不静默。
"""
import os
import sys

ROOT_520 = '/workspace/520pro'
ROOT_BOOT = '/workspace/zhiyuan-app/boot'
ok = True


def chk(label, cond, detail=''):
    global ok
    print(('  ✓ ' if cond else '  ✗ ') + label + ((' —— ' + detail) if detail and not cond else ''))
    if not cond:
        ok = False


src = os.path.join(ROOT_520, 'install.sh')
boot = os.path.join(ROOT_BOOT, 'install.sh')
chk('真源 install.sh 存在', os.path.isfile(src))
chk('包内 install.sh 存在', os.path.isfile(boot))

if os.path.isfile(src):
    t = open(src, encoding='utf-8').read()
    chk('真源全量通用层技能', '"$ROOT"/通用层/skills/*/' in t)
    chk('真源能力层技能', '"$ROOT"/能力层/tvbox/skills/*/' in t)
    chk('真源 agents/commands', '能力层/tvbox/agents' in t and '能力层/tvbox/commands' in t)

if os.path.isfile(boot):
    t = open(boot, encoding='utf-8').read()
    chk('包内双核三技能硬依赖', all(s in t for s in ('probe-hub', 'tvbox-core', 'learn-hub')))
    chk('包内 judge 树补装（零联网）', 'judge/通用层/skills/*' in t and 'judge/能力层/tvbox/skills/*' in t)
    chk('包内 agents/commands 有则装', '能力层/tvbox/agents' in t and '能力层/tvbox/commands' in t)
    chk('包内写部署态 STATE.json', 'emit_state.py' in t)

# 包内 judge 树技能数应覆盖通用+能力两层
skills = set()
for rel in ('通用层/skills', '能力层/tvbox/skills'):
    d = os.path.join(ROOT_BOOT, 'judge', rel)
    if os.path.isdir(d):
        skills |= {x for x in os.listdir(d) if os.path.isdir(os.path.join(d, x))}
chk('judge 树技能数 ≥ 18（通用+能力）', len(skills) >= 18, f'实际 {len(skills)}')
chk('judge 树含双核三技能', {'probe-hub', 'tvbox-core', 'learn-hub'} <= skills)

print('INSTALL_PARITY_OK' if ok else 'INSTALL_PARITY_FAIL')
sys.exit(0 if ok else 1)
