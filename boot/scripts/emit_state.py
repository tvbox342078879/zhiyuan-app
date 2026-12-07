#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""emit_state.py —— 写部署态 STATE.json（schema 520-deploy-state/1）。

供 check_remote.sh 三态对账、next_anchor.py 首屏注入读取。
真源优先：真源仓 .git → commit；否则读包内 BOOT_MANIFEST.json。
缺件一律留空（不编造），下游据此标「无法判定」（B-02）。
零联网、零凭据、只写自己一个文件。
"""
import datetime
import hashlib
import json
import os
import subprocess
import sys

cb = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser('~/.codebuddy')
src = sys.argv[2] if len(sys.argv) > 2 else ''
st = {'schema': '520-deploy-state/1'}

# commit：真源仓 > 包内 manifest（空=无法判定，绝不瞎填）
commit = ''
if src and os.path.isdir(os.path.join(src, '.git')):
    try:
        commit = subprocess.check_output(['git', '-C', src, 'rev-parse', 'HEAD'],
                                         text=True, timeout=5).strip()
    except Exception:
        pass
man_paths = [os.path.join(cb, 'BOOT_MANIFEST.json'),
             os.path.join(cb, 'judge', 'BOOT_MANIFEST.json')]
man = next((p for p in man_paths if os.path.isfile(p)), '')
md = {}
if man:
    try:
        md = json.load(open(man, encoding='utf-8'))
    except Exception:
        md = {}
if not commit:
    commit = md.get('commit') or ''

# 技能清单摘要：目录名排序后 sha256 前16（区分多装/少装/改名）
skills = sorted(d for d in os.listdir(os.path.join(cb, 'skills'))
                if os.path.isdir(os.path.join(cb, 'skills', d))) \
         if os.path.isdir(os.path.join(cb, 'skills')) else []

version = ''
if src and os.path.isfile(os.path.join(src, 'VERSION')):
    version = open(os.path.join(src, 'VERSION'), encoding='utf-8').read().strip()
if not version:
    version = md.get('version') or ''

st.update({
    'version': version,
    'commit': commit,
    'built_at': md.get('built_at', ''),
    'installed_at': datetime.datetime.now(datetime.timezone.utc)
                            .strftime('%Y-%m-%dT%H:%M:%SZ'),
    'source': {'kind': 'cos' if not src else 'git', 'manifest': os.path.basename(man) if man else ''},
    'skills': {
        'count': len(skills),
        'list': skills,
        'list_sha256': hashlib.sha256('\n'.join(skills).encode()).hexdigest()[:16],
    },
    'rules': {n: hashlib.sha256(open(os.path.join(cb, 'rules', n), 'rb').read()).hexdigest()
              for n in ('core-8.md', '施工纪律.md')
              if os.path.isfile(os.path.join(cb, 'rules', n))},
})
out = os.path.join(cb, '.520_state', 'STATE.json')
os.makedirs(os.path.dirname(out), exist_ok=True)
json.dump(st, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
print('✓ STATE.json:', out)
print('  version=%s commit=%s skills=%d' %
      (st['version'] or '?', commit[:12] or '无法判定', len(skills)))
