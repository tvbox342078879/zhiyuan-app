#!/usr/bin/env python3
"""G1 库覆盖判据（v4 S4）：验经验库真能被 gate 命中，不只看卡数。

四条：
  ① 每张 active 卡：gate(卡内 symptoms) 必须命中（verified_only），否则红。
     —— 症状为空/死库存/退役卡报具体 id，不许折叠成"卡数达标即绿"。
  ② counters 每个键：病号表必须有同 id 卡，否则红（当前 G4-双核 就是红的）。
  ③ updated 超 30 天：黄，显式打印"库停更 N 天"，不折叠为绿。
  ④ active 卡中"有 guard 且判据可跑"比例 < 100%：红。

反判据：删一张 active 卡的 symptoms → ①红；updated 改 60 天前 → ③黄。
退出码：0=全绿（黄不阻断但打印）；1=有红；2=无法判定（输入不可读）。
"""
import json, os, sys, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MP = os.path.join(ROOT, 'verify', '病号映射表.json')
sys.path.insert(0, os.path.join(ROOT, 'verify'))


def _load():
    try:
        return json.load(open(MP, encoding='utf-8'))
    except Exception:
        return None


def check(mp=None, today=None):
    d = mp if mp is not None else _load()
    if not d or 'diseases' not in d:
        print('  · [exp-cover] 无法判定：病号映射表不可读'); return 2
    today = today or datetime.date.today()
    reds, yellows = [], []
    diseases = d.get('diseases') or []
    active = [x for x in diseases if x.get('status') == 'active']

    # ① active 卡 symptoms 必须非空且 gate 命中
    try:
        import exp_probe
        gate_ok = True
        for x in active:
            syms = x.get('symptoms') or []
            if not syms:
                reds.append('%s 无 symptoms（卡空转，gate 不可能命中）' % x.get('id'))
                continue
            hit = any(exp_probe.gate(s, commit=False) is not None for s in syms)
            if not hit:
                reds.append('%s symptoms=%s gate 未命中' % (x.get('id'), syms))
    except Exception as ex:
        print('  · [exp-cover] gate 判定无法判定：%s' % type(ex).__name__); return 2

    # ② counters 键必须有同 id 卡
    counters = d.get('counters') or {}
    ids = {x.get('id') for x in diseases}
    for k in counters:
        if k not in ids:
            reds.append('counters[%s] 无对应病号卡' % k)

    # ③ 停更黄
    upd = d.get('updated') or ''
    try:
        days = (today - datetime.date.fromisoformat(upd[:10])).days
        if days > 30:
            yellows.append('库停更 %d 天（updated=%s）' % (days, upd[:10]))
    except Exception:
        pass

    # ④ active 卡 guard 判据可跑比例
    runnable = 0
    for x in active:
        g = x.get('guard') or ''
        if not g or '待补' in g:
            continue
        # guard 描述里带文件名且文件存在 → 判可跑
        toks = [t for t in g.replace('，', ' ').replace('、', ' ').split() if t.endswith('.py')]
        def _exists(t):
            # guard 里的路径可能是 verify/xxx.py 或裸 xxx.py，两种都认
            return (os.path.isfile(os.path.join(ROOT, t))
                    or os.path.isfile(os.path.join(ROOT, 'verify', t)))
        if any(_exists(t) for t in toks):
            runnable += 1
    ratio = (runnable / len(active)) if active else 1.0
    if ratio < 1.0:
        reds.append('active 卡 guard 可跑比例 %d/%d < 100%%' % (runnable, len(active)))

    for r in reds:
        print('  ✗ [exp-cover] ' + r)
    for y in yellows:
        print('  ⚠ [exp-cover] ' + y)
    if not reds:
        print('  ✓ [exp-cover] active %d 张全覆盖 / counters 对齐 / guard 全可跑%s'
              % (len(active), ('（' + yellows[0] + '）') if yellows else ''))
    return 1 if reds else 0


if __name__ == '__main__':
    sys.exit(check())
