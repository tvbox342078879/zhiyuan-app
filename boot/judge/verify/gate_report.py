#!/usr/bin/env python3
"""G3 汇报闭环判据（v5 · INSTR-116 D4）：交付型会话必须有进展卡，status 四枚举。

四态唯一真源: verify/progress_contract.py → 进行中|待验收|已交付|已阻塞。
英文 IN_PROGRESS|COMPLETE|BLOCKED|STALE 作废，不留别名。

三态（rc）：
  0 绿：交付会话有卡 + status 全在四枚举（7 天停更=黄，提醒不阻断）
  1 红：交付会话无卡（本地+云端均无）
  2 UNKNOWN：status 非四枚举 / 未提供 --text / 云端无法判定 —— 一律不许 PASS
云函数读失败记 UNKNOWN（无法判定），不冒充「没有项目」。

用法: python3 verify/gate_report.py --text "交付文本" [--local PATH] [--cloud-json PATH]
      --text 必填：缺则不判绿（消除空默认假绿，§1.2）
"""
import json, os, sys, datetime, subprocess, importlib.util

# 从唯一真源加载四态常量与状态文件路径（写入侧/判据侧共用，不再各写一处）
_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, "..", "..", ".."))
_spec = importlib.util.spec_from_file_location(
    "_progress_contract", os.path.join(_ROOT, "verify", "progress_contract.py"))
_ct = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_ct)
STATUSES = _ct.STATUSES
STATE_PATH = _ct.state_path()
F_STATUS = _ct.FIELD_STATUS

CLOUD = "https://1540733190-ft53p2ehtn.ap-guangzhou.tencentscf.com"


def _load(path):
    try:
        return json.load(open(path, encoding='utf-8'))
    except Exception:
        return None


def check(text='', local=None, cloud_cards=None, today=None):
    """返回 (rc, reds, unknowns, yellows)。rc: 0绿 / 1红 / 2UNKNOWN。"""
    today = today or datetime.date.today()
    reds, yellows, unknowns = [], [], []
    is_delivery = any(k in text for k in ('交付', '出包', 'commit', '推远端', '推仓库'))

    # §1.2 空默认反例：缺 --text 不判绿。调用方必须显式说明会话类型。
    if not text:
        unknowns.append('未提供 --text：无法判定会话类型，不判绿（空默认假绿已堵）')

    # 本地卡路径 —— 与写入侧共用契约常量（旧判据读 progress_draft.json，已收敛）
    lp = local or STATE_PATH
    local_card = _load(lp)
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

        # ② status 枚举：本地卡 + 云端所有卡，非四态一律 UNKNOWN（不 PASS）
        for src, card in ([('本地', local_card)] if local_card else []):
            st = card.get(F_STATUS)
            if st not in STATUSES:
                unknowns.append('%s progress status 非四枚举：%s → UNKNOWN' % (src, st))
        if cards:
            for c in cards:
                st = c.get(F_STATUS)
                if st not in STATUSES:
                    unknowns.append('云端项目 %s status 非四枚举：%s → UNKNOWN'
                                    % (c.get('project'), st))

        # ③ 7 天黄（本地卡 + 云端卡都查）
        pairs = [('本地', local_card)] if local_card else []
        if cards:
            pairs += [(('云端/' + str(c.get('project'))), c) for c in cards]
        for src, card in pairs:
            upd = (card.get('updated_at') or card.get('updated') or card.get('at') or '')[:10]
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
    # D4 核心：unknowns 一律 rc=2，不许 PASS（旧逻辑 cards 存在时 unknown 会漏成绿）
    if reds and not unknowns:
        return 1, reds, unknowns, yellows
    if unknowns:
        return 2, reds, unknowns, yellows
    if not reds and not unknowns:
        print('  ✓ [gate-report] 交付会话有卡、status 四枚举%s'
              % (('（' + yellows[0] + '）') if yellows else ''))
    return 0, reds, unknowns, yellows


def run(text='', local=None, cloud_cards=None, today=None):
    """兼容旧调用的薄封装：只返回 rc。"""
    return check(text, local, cloud_cards, today)[0]


if __name__ == '__main__':
    text = ''
    if '--text' in sys.argv:
        i = sys.argv.index('--text')
        text = sys.argv[i + 1] if i + 1 < len(sys.argv) else ''
    local = None
    if '--local' in sys.argv:
        i = sys.argv.index('--local')
        local = sys.argv[i + 1] if i + 1 < len(sys.argv) else None
    cloud = None
    if '--cloud-json' in sys.argv:
        i = sys.argv.index('--cloud-json')
        cloud = _load(sys.argv[i + 1]) if i + 1 < len(sys.argv) else None
        if isinstance(cloud, dict):
            cloud = cloud.get('projects', cloud.get('cards'))
    sys.exit(check(text=text, local=local, cloud_cards=cloud)[0])
