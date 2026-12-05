#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
收尾闸：三处交叉比对（我侧账本 × SOP 脚本 × app 内 SOP 数据）。

三处（真源关系）：
  L = LEDGER.jsonl 折叠后的 sopId（修复记录 → 应绑定哪条 SOP）
  S = apply_sop.py.SOP_PATCHES（SOP 声明真源）
  K = TreasureScreen.kt 的 SopEntry id（app 内展示真源）

三态（B-02，不折叠）：
  PASS      —— 两处一致 / 闭环
  HARD      —— 确定性缺口：S 与 K 不一致、账本 sopId 断链/未绑
  UNKNOWN   —— 无法判定：S/L 历史条目无账本、已修未真机验

用法：python3 scripts/check_close.py
退出码：0=无 HARD / 1=存在 HARD（不许宣布收尾）。
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, 'scripts')
KT = os.path.join(ROOT, 'app', 'src', 'main', 'java', 'com', 'netdisk', 'app', 'ui', 'TreasureScreen.kt')
sys.path.insert(0, SCRIPTS)
import apply_sop  # noqa: E402
import work_ledger  # noqa: E402


def kotlin_ids():
    text = open(KT, encoding='utf-8').read()
    # 兼容双连字符 ID（SPEC-CLOUD-01）；只看 SopEntry 首字段 "ID", "platform",
    return set(re.findall(r'"([A-Z][A-Z0-9-]*-\d+)",\s*"', text))


def main():
    recs, malformed = work_ledger.load()
    sop = set(apply_sop.SOP_PATCHES)
    kt = kotlin_ids()
    bound = {r.get('sopId') for r in recs.values() if r.get('sopId')}

    hard, unknown = [], []
    for sid in sorted(sop - kt):
        hard.append('SOP 脚本有 / app 无：%s' % sid)
    for sid in sorted(kt - sop):
        hard.append('app 有 / SOP 脚本无：%s' % sid)
    for wid, r in recs.items():
        sid = r.get('sopId', '')
        if not sid:
            hard.append('%s 未绑 sopId' % wid)
        elif sid not in sop:
            hard.append('%s 的 sopId=%s 断链' % (wid, sid))
        elif r.get('status') == 'fixed' and r.get('verified') != 'yes':
            unknown.append('%s 已修未真机验（verified=%s）' % (wid, r.get('verified', 'unknown')))
    for sid in sorted(sop - bound):
        unknown.append('SOP %s 无账本工单（历史，无法判定是否需补）' % sid)
    if malformed:
        unknown.append('%d 行账本无法解析' % malformed)

    print('== 收尾闸 · 三处交叉比对 ==')
    print('账本工单 %d / SOP 脚本 %d / app SOP %d / 已绑 %d'
          % (len(recs), len(sop), len(kt), len(bound)))
    for x in hard:
        print('[HARD] ' + x)
    for x in unknown:
        print('[UNKNOWN] ' + x)
    if not hard:
        print('[PASS] SOP 脚本 ↔ app 零差集，账本 sopId 无断链')
    print('---')
    print('闭环 %d / HARD %d / UNKNOWN %d'
          % (len(sop & kt & bound), len(hard), len(unknown)))
    return 1 if hard else 0


if __name__ == '__main__':
    sys.exit(main())
