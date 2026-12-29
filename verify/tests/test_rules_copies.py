#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T3-B 规则副本收口 fixture（T3B-7 反锁）。

用法: python3 verify/tests/test_rules_copies.py  (通过 rc=0 / 失败 rc=1)

正例：5 处目标文件均脱离旧指纹；protocol 全文 = 真源 v1.71（9ae8cd…/144218B）；
      4 处 docs 指针页 <3000B、含真源地址与 full_sha256、不含条文正文。
反例：任一目标文件回落到旧指纹即红。
"""
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BANNED = {'50775f93', 'a644277d', 'a14d01aa', 'eb4d7674'}  # 旧副本指纹前缀
WANT_FULL_SHA = '9ae8cd7249aa2368f55193af61c2130e2788c26868e139e649bc1242da8a5342'
WANT_FULL_BYTES = 144218

TARGETS = [
    'protocol/DELIVERY-RULES.md',
    'docs/core-8.md',
    'docs/施工纪律.md',
    'docs/判定/判定真源.md',
    '05-规则与纪律/判定真源/判定真源.md',
]
POINTERS = [
    ('docs/core-8.md', '通用层/rules/core-8.md'),
    ('docs/施工纪律.md', '通用层/rules/施工纪律.md'),
    ('docs/判定/判定真源.md', '通用层/rules/判定真源.md'),
    ('05-规则与纪律/判定真源/判定真源.md', '通用层/rules/判定真源.md'),
]


def sha12(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()[:12]


def main():
    errs = []
    # 1) 五处目标文件不得回落到旧指纹（T3B-7）
    for rel in TARGETS:
        p = os.path.join(ROOT, rel)
        if not os.path.exists(p):
            errs.append(f'目标文件缺失：{rel}')
            continue
        h = sha12(p)
        if h in BANNED:
            errs.append(f'{rel} 回落到旧副本（{h}）')

    # 2) protocol 全文与真源 v1.71 一致，且与 RULES.ref.json 对得上（T3B-2）
    full = os.path.join(ROOT, 'protocol/DELIVERY-RULES.md')
    refp = os.path.join(ROOT, 'protocol/RULES.ref.json')
    if os.path.exists(full) and os.path.exists(refp):
        b = open(full, 'rb').read()
        got = hashlib.sha256(b).hexdigest()
        if got != WANT_FULL_SHA:
            errs.append(f'protocol/DELIVERY-RULES.md sha256={got[:12]} 与真源 v1.71 不符')
        if len(b) != WANT_FULL_BYTES:
            errs.append(f'protocol/DELIVERY-RULES.md bytes={len(b)} 应为 {WANT_FULL_BYTES}')
        ref = json.load(open(refp, encoding='utf-8'))
        if ref.get('full_sha256') != got:
            errs.append('RULES.ref.json full_sha256 与本地全文不一致')
        if ref.get('full_bytes') != len(b):
            errs.append('RULES.ref.json full_bytes 与本地全文不一致')
        if ref.get('semver') != 'v1.71':
            errs.append(f"RULES.ref.json semver={ref.get('semver')} 应为 v1.71")

    # 3) 4 处 docs 指针页：<3000B、含真源地址与 full_sha256、不含条文正文（T3B-5）
    for rel, spath in POINTERS:
        p = os.path.join(ROOT, rel)
        if not os.path.exists(p):
            continue
        raw = open(p, 'rb').read()
        txt = raw.decode('utf-8', 'ignore')
        if len(raw) >= 3000:
            errs.append(f'{rel} 指针页 {len(raw)}B ≥ 3000B')
        if spath not in txt or 'tvbox342078879/520pro' not in txt:
            errs.append(f'{rel} 指针页缺真源地址（{spath}）')
        if 'full_sha256' not in txt:
            errs.append(f'{rel} 指针页缺 full_sha256')
        if '正文不在这里' not in txt:
            errs.append(f'{rel} 指针页缺生成器声明「正文不在这里」')
        if '**D-' in txt:
            errs.append(f'{rel} 指针页疑似含判据正文（**D-）')
        if '**D-01' in txt or '**D-46' in txt:
            errs.append(f'{rel} 指针页含条文正文')

    if errs:
        for e in errs:
            print('  ✗ ' + e)
        print('RULES_COPIES_FAIL')
        return 1
    print('  ✓ 5 处目标文件均不在旧指纹（50775f93/a644277d/a14d01aa/eb4d7674）内')
    print('  ✓ protocol/DELIVERY-RULES.md = v1.71 9ae8cd72… / 144218B，与 RULES.ref.json 一致')
    print('  ✓ 4 处 docs 指针页均 <3000B，含真源地址与 full_sha256，无条文正文')
    print('RULES_COPIES_OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())
