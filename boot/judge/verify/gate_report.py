#!/usr/bin/env python3
"""G3 汇报闭环判据（v4 S4）：交付型会话必须有进展卡，status 四枚举。

三态：
  ① 交付型会话无 progress 卡 → 红（本地 ~/.codebuddy/progress_draft.json 或云函数 op=list）
  ② status 非枚举（已交付/进行中/待验收/已阻塞） → 红（线上"已交付"自由文本即红证据）
  ③ 卡 7 天无更新 → 黄（提醒级，不阻断）
  云函数读失败一律 CANNOT（记无法判定），不冒充"没有项目"。

用法: python3 verify/gate_report.py [--text "交付文本"] [--local PATH] [--cloud-json PATH]
退出码：0=绿（黄不阻断）；1=红；2=无法判定（输入不可读且无本地凭据）
"""
import json, os, sys, datetime, subprocess

CLOUD = "https://1540733190-ft53p2ehtn.ap-guangzhou.tencentscf.com"
STATUSES = ('进行中', '待验收', '已交付', '已阻塞')


def _load(path):
    try:
        return json.load(open(path, encoding='utf-8'))
    except Exception:
        return None


def check(text='', local=None, cloud_cards=None, today=None):
    today = today or datetime.date.today()
    reds, yellows, unknowns = [], [], []
    is_delivery = any(k in text for k in ('交付', '出包', 'commit', '推远端', '推仓库'))

    # 取本地草稿卡
    lp = local or os.path.join(os.path.expanduser('~'), '.codebuddy', 'progress_draft.json')
    local_card = _load(lp)
    # 取云端卡（传入或实拉）
    cards = cloud_cards
    if cards is None:
        try:
            out = subprocess.run(
                ['curl', '-sS', '--max-time', '10', '-G', CLOUD,
                 '--data-urlencode', 'action=progress', '--data-urlencode', 'op=list'],
                capture_output=True, text=True, timeout=14)
            d = json.loads(out.stdout)
            cards = d.get('data', {}).get('projects', [])
        except Exception:
            cards = None

    if is_delivery:
        # ① 缺卡判定：本地卡或云端卡任一存在即算有卡
        has_local = bool(local_card and isinstance(local_card, dict))
        has_cloud = bool(cards) if cards is not None else None
        if not has_local and has_cloud is False:
            reds.append('交付型会话无 progress 卡（本地草稿卡缺 + 云端 list 空）')
        elif not has_local and has_cloud is None:
            unknowns.append('云端 progress 无法判定（读失败），本地无草稿卡')

        # ② status 枚举：检查本地卡 + 云端所有卡
        for src, card in ([('本地', local_card)] if local_card else []):
            st = card.get('status')
            if st not in STATUSES:
                reds.append('%s progress status 非四枚举：%s' % (src, st))
        if cards:
            for c in cards:
                st = c.get('status')
                if st not in STATUSES:
                    reds.append('云端项目 %s status 非四枚举：%s' % (c.get('project'), st))

        # ③ 7 天黄（本地卡 + 云端卡都查）
        pairs = [('本地', local_card)] if local_card else []
        if cards:
            pairs += [(('云端/' + str(c.get('project'))), c) for c in cards]
        for src, card in pairs:
            upd = (card.get('updated_at') or card.get('updated') or '')[:10]
            try:
                days = (today - datetime.date.fromisoformat(upd)).days
                if days > 7:
                    yellows.append('%s 卡停更 %d 天' % (src, days))
            except Exception:
                pass

    for r in reds:
        print('  ✗ [gate-report] ' + r)
    for u in unknowns:
        print('  · [gate-report] ' + u)
    for y in yellows:
        print('  ⚠ [gate-report] ' + y)
    if not reds and not unknowns:
        print('  ✓ [gate-report] 交付会话有卡、status 四枚举%s'
              % (('（' + yellows[0] + '）') if yellows else ''))
    if reds:
        return 1
    if unknowns and not yellows and not cards:
        return 2
    return 0


if __name__ == '__main__':
    text = ''
    if '--text' in sys.argv:
        text = sys.argv[sys.argv.index('--text') + 1]
    local = None
    if '--local' in sys.argv:
        local = sys.argv[sys.argv.index('--local') + 1]
    sys.exit(check(text=text, local=local))
