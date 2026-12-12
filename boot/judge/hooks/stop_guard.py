#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""stop_guard.py — 回合末拽回（Stop 事件 · B-13 完成态凭落点）

为什么要有它（520 的高频毛病）:
  「完成 / 已修复 / 全部通过」是本项目最常被滥用的一句话。规则文件里写了
  B-13「说完成必须同时给落点」，但那是**软约束**——模型想省就省，用户只能事后发现。
  Stop 是唯一能在「这条消息即将成为最终答复」这个时刻介入的地方。

协议（实测确认，2026-11-14 · 两次对照实验）:
  Stop payload 含 `last_assistant_message`（本轮最后一条回复全文）+ `transcript_path`
  + `stop_hook_active`。两种「拦住不让停」的写法，实测结果不同：

    ① exit 2 + stderr 有内容  → **未观察到当场续写**。回合照常结束，用户得自己再发
       一条消息才被拉回来。降级为「事后可见」，不是拽回。
    ② stdout 输出 JSON {"decision":"block","reason":"..."} + exit 0 → **确实拽回**。
       平台把 reason 作为 `Stop hook feedback`（CLI 侧呈现为用户消息）注入回模型，
       模型当场看到并必须继续这一轮。探针日志佐证：脚本仅被调用 1 次
       （stop_hook_active=false，计数 1），说明是平台注入而非钩子二次执行。

  结论：本脚本走 ② 。**这不是硬阻断，是拽回**——话说出口了才被拽回来重说，
  用户仍会看到那次失败的收尾，只是紧接着就能看到补充。

  注意 stop_hook_active 的重入语义：走 ② 时平台注入反馈、模型续写、再次 Stop 时
  该字段是否置真未观测到（探针只跑了 1 次）。因此本机计数 MAX_RETRY 是**主**防线，
  不能只依赖 stop_hook_active。

判据（保守优先，误报会让人关掉钩子 = 全域失防）:
  同时满足三条才拽回：
    ① 最后一条消息里出现「任务完成」类断言词
    ② 该断言词不在否定语境里（「未完成 / 没通过 / 无法验证」不算）
    ③ 全文找不到任何一个落点证据（rc= / 退出码 / commit sha / 文件:行号 / 0 ✗ / ✓ N）
  任一证据存在即放行——宁可放过，不可误伤。

防死循环:
  `stop_hook_active` 为真时一律放行（平台已因上一次拽回重入）。
  另加本机计数：同一 session 连续拽回上限 MAX_RETRY 次，超过即放行并留痕，
  避免判据写坏导致会话卡死。
"""
import argparse
import json
import os
import re
import sys

STATE = os.environ.get('STOP_GUARD_STATE') or os.path.join(os.path.expanduser('~'), '.codebuddy', 'hooks', '.stop_guard_state')
MAX_RETRY = 2

# 断言词：只收「宣称一件事已经办完」的说法，不收「完成了 X 功能」这类过程描述
ASSERT_PATS = [
    r'已完成', r'已修复', r'已落地', r'已通过', r'全部通过', r'验证通过',
    r'已上线', r'已部署', r'已提交并推送', r'修复完成', r'改完了', r'做完了',
    r'已闭环', r'搞定了',
]

# 否定语境：断言词前 4 字内出现这些，视为「没做完」的正常表述，不拽回
NEG_RE = re.compile(r'(?:未|没|没有|无法|不能|不算|尚未|并不|不会|还没|未完全)'
                    r'[\u4e00-\u9fa5]{0,4}$')

# 落点证据：任一条命中即认为给了凭据（宽松，宁放过不误伤）
EVIDENCE_PATS = [
    r'\brc\s*=\s*\d+',                      # rc=0
    r'退出码\s*[:：]?\s*\d*',                # 退出码 0
    r'(?:commit|提交|sha)\s*[:：=]?\s*`?[0-9a-f]{7,40}',   # commit 6ed5df1
    r'(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}',     # 裸 sha（必含 a-f，避免把纯数字当 sha）
    r'[\w./-]+\.(?:py|md|sh|json|js|ts|tsx|yml|yaml|html|css|toml):\s*\d+',  # 文件:行号
    r'0\s*✗',                                # 0 ✗
    r'✓\s*\d+',                              # ✓ 66
    r'\d+\s*例.{0,6}(?:通过|0\s*失败)',        # 39 例 0 失败
    r'第\s*\d+\s*行',                         # 第 120 行
]


def _read_state():
    try:
        return json.load(open(STATE, encoding='utf-8'))
    except Exception:
        return {}


def _write_state(d):
    try:
        os.makedirs(os.path.dirname(STATE), exist_ok=True)
        json.dump(d, open(STATE, 'w', encoding='utf-8'))
    except Exception:
        pass


def has_assert(text):
    """有没有「宣称完成」，且不在否定语境。"""
    for p in ASSERT_PATS:
        for m in re.finditer(p, text):
            if NEG_RE.search(text[max(0, m.start() - 6):m.start()]):
                continue
            return True
    return False


def has_evidence(text):
    for p in EVIDENCE_PATS:
        if re.search(p, text):
            return True
    return False


# impl: B-13 S2   ← 断言词命中且零落点证据 → JSON decision:block 拽回
# impl: B-03 S5   ← L3 环境定位留痕缺失且未消解 → Stop 拽回
# impl: B-07 S5   ← L3 开机读 handoff 留痕缺失且未消解 → Stop 拽回
# impl: B-18 S2   ← L4 交付段缺「N 条有出处 / M 条无出处」计数对 → Stop 拽回
# impl: B-06 S2   ← L5 状态断言（规则/文件在某处/已退役）无文件:行号引证 → Stop 拽回
# impl: S-09      ← 施工纪律：跨源查证完成态缺会话范围取证标记 → Stop 拽回（统一入口）
# impl: DISPATCH  ← 派子代理但 prompt 首句缺"全程简体中文"约束 → Stop 拽回
def judge(text):
    """返回 (是否拽回, 原因)。"""
    if not text or not text.strip():
        return False, '空消息'
    if not has_assert(text):
        return False, '无完成断言'
    if has_evidence(text):
        return False, '有落点证据'
    return True, '宣称完成但全文无任何落点证据'


def load_rule_trace():
    """加载 verify/rule_trace.py（不依赖 sys.path，钩子独立运行）。"""
    import importlib.util
    vp = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      'verify', 'rule_trace.py')
    try:
        spec = importlib.util.spec_from_file_location('_rule_trace', vp)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m
    except Exception:
        return None                      # fail-open：判据坏了不卡死会话


# impl: B-18 S2   ← 交付正文缺「N 条有出处 / M 条无出处」计数对 → Stop 拽回
def judge_delivery(text):
    """L4 溯源拽回：交付段缺计数对 → (True, 'B-18')；真阳/unknown 放行。

    判据坏（delivery_trace 加载失败）fail-open。
    """
    import importlib.util
    vp = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      'verify', 'delivery_trace.py')
    try:
        spec = importlib.util.spec_from_file_location('_delivery_trace', vp)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return (True, 'B-18') if m.unresolved(text) else (False, '')
    except Exception:
        return False, ''                     # fail-open


def judge_premise(text):
    """L5 事实源拽回：状态断言无文件:行号引证 → (True, 'B-06')；真阳/unknown 放行。

    判据坏（premise_trace 加载失败）fail-open。对象=断言句式形态，非引证真伪（病15）。
    """
    import importlib.util
    vp = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      'verify', 'premise_trace.py')
    try:
        spec = importlib.util.spec_from_file_location('_premise_trace', vp)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return (True, 'B-06') if m.unresolved(text) else (False, '')
    except Exception:
        return False, ''                     # fail-open


def judge_trace(state_path=None):
    """L3 留痕拽回：B-03/B-07 真阴性且未消解 → (True, 规则列表)。

    真阳性/unknown 不拦（B-02 不折叠）；已 confirm 的不误伤（病15 识别范围≠对象范围）。
    判据坏（rule_trace 加载失败）fail-open。
    """
    rt = load_rule_trace()
    if rt is None:
        return False, []
    st = rt.load_state(state_path)
    bad = [r for r in ('B-07', 'B-03') if rt.unresolved(st, r)]
    return bool(bad), bad


def load_discipline_trace():
    """加载 verify/discipline_trace.py（不依赖 sys.path，钩子独立运行）。"""
    import importlib.util
    vp = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      'verify', 'discipline_trace.py')
    try:
        spec = importlib.util.spec_from_file_location('_discipline_trace', vp)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m
    except Exception:
        return None                      # fail-open：判据坏了不卡死会话


# impl: S-09 / DISPATCH  统一入口（复现 judge_delivery/premise 的 fail-open 模式）
def judge_s_discipline(text):
    """施工纪律拽回：跨源查证缺会话标记 / 派单缺中文约束 → (True, 子原因)。

    只判确定性形态（标记在不在），不判实质（病15）。判据坏 fail-open。
    """
    dt = load_discipline_trace()
    if dt is None:
        return False, ''
    if dt.verify(text, 's09') == 'true':
        return True, 'S-09'
    if dt.verify(text, 'dispatch') == 'true':
        return True, 'DISPATCH'
    return False, ''


# impl: B-20 S2   ← 施工节点必报：交付动作出现而 30 分钟内无 report 凭据 → Stop 拽回
def judge_s_report(text):
    """本轮出现交付动作但本地无有效 report 凭据 → 拽回一次。

    判据只看本地凭据（零联网）：网络失败由 report_progress.sh 记 CANNOT，不在此拦。
    凭据损坏/时间解析失败 → 拽回但文案写「无法判定」，不冒充「未报」（B-02 三态不折叠）。
    """
    ACTIONS = ('boot_snapshot.sh', 'pkg.sh', 'publish.sh', 'git push', 'git commit',
               '刷COS', '刷 COS', '出包', '推远端', '推仓库')
    if not any(a in (text or '') for a in ACTIONS):
        return None
    p = os.path.join(os.environ.get('BOOT_HOME', os.path.expanduser('~')),
                     '.codebuddy', '.520_state', 'last_report.json')
    if not os.path.isfile(p):
        return 'S-12|本轮有交付动作但无任何 report 凭据 → 先跑 scripts/report_progress.sh'
    try:
        import json as _j, time as _t
        at = _j.load(open(p, encoding='utf-8')).get('at', '')
        stamp = _t.mktime(_t.strptime(at, '%Y-%m-%dT%H:%M:%SZ')) + 8 * 3600
    except Exception:
        return 'S-12|report 凭据损坏 → 无法判定，重报一次（不冒充未报）'
    if _t.time() - stamp > 1800:
        return 'S-12|最近一次 report 已超 30 分钟 → 重报后再收工'
    return None


# impl: B-19 X1   ← 声称复用经验但账本无 hit 记录（脚本执行事实缺失）→ Stop 拽回
def judge_exp(text, rec_path=None):
    """B-19 经验前置闸：判「声称用了经验」有无脚本执行事实佐证。

    只在**明确声称复用 + 点名经验 id**时核验账本（保守，误伤会关闸）：
      ① 文本含复用宣称词（复用经验/走了闸/按经验/经验命中）
      ② 且点名了一个经验 id（形如 E-\\d+ / exp-xxx / 经验E?\\d+）
      ③ 且该 id 在经验库账本 reuse_count=0（没真走 exp_probe.gate 记账）
    三者齐 → (True,'B-19')；判据坏/读不到/无 id/无宣称 → 放行（fail-open + 无法判定不折叠）。
    判的是「声称 vs 机器记账」的确定性形态，不判经验内容真伪（病15）。
    """
    claim = re.search(r'复用经验|走了经验闸|按经验|经验命中|已复用经验|走闸复用', text or '')
    if not claim:
        return False, ''
    # 点名经验 id：只认形如 E-001 / exp-003 / 经验E3 的强形态，避免「复用经验」泛指误伤
    # 不用 \b——中文紧邻时词边界不成立（实测「经验E-001」\b 匹配失败），改用前缀锚定。
    ids = set(re.findall(r'(?:E-|exp-)(\d+)', text or ''))
    ids |= set(re.findall(r'经验E?(\d+)', text or ''))
    if not ids:
        return False, ''                 # 声称但没点名 id → 无法判定 → 放行
    import importlib.util as _iu
    vp = rec_path or os.path.join(os.path.expanduser('~'), '.codebuddy',
                                  'experience', 'experience_recurrence.json')
    try:
        d = json.load(open(vp, encoding='utf-8'))
        es = d.get('exp_entries') or []
    except Exception:
        return False, ''                 # 账本读不到 → fail-open
    by_id = {}
    for e in es:
        eid = str(e.get('id') or '')
        tail = re.findall(r'(\d+)', eid)
        if tail:
            by_id[tail[-1]] = e
    for n in ids:
        e = by_id.get(n)
        if e and (e.get('reuse_count') or 0) > 0:
            return False, ''             # 有一条真走过闸 → 放行（不误伤）
    return True, 'B-19'


# 单行：注入回模型后不占多行、不被当成排版块（踩过「多行字段被闸截断」的坑）
MSG = ('⛔ B-13 完成态凭落点：上一条回复宣称「完成 / 通过」，但全文找不到任何落点证据。'
       '落点证据指：改动的文件与行号、跑过的命令与退出码（rc=0）、commit sha，或判据输出原文。'
       '请二选一：①补上上述证据后重发结论；②把结论改写成「未验证 / 无法判定」。'
       '这条拦的是「我看了一下，应该没问题」——它不算完成。')

# L3 留痕拽回文案（单行——踩过「多行字段被注入截断」的坑）
MSG_TRACE = ('⛔ 行为留痕缺失：本轮 B-03（动手前核环境）/ B-07（换模型读交接）的执行留痕'
             '判为真阴性（回退猜仓/开机没读到交接）且未补证据。'
             '请二选一：①真补做后运行 python3 verify/rule_trace.py confirm <规则> --proof "证据" 消解，'
             '再重发；②若本轮确实无法判定，把结论改写成「本会话未对齐 / 无法判定」。'
             '这条拦的是「规则写了但没发生」——软约束必须有牙。')

# L4 溯源拽回文案（单行）
MSG_DELIVERY = ('⛔ B-18 产出可溯源：上一条有交付段（交付物/交付报告/交付：），'
                '但没给出「N 条有出处 / M 条无出处」两个计数。'
                '请补上这两个数（无出处项单列「⚠️ 无出处」，不要删掉或混进正文）后重发；'
                '若本条并非交付正文，把交付段标记去掉或改写成过程描述。'
                '这条拦的是「交付了却不报溯源账」——计数模板是确定性形态，机器可判。')

# L5 事实源拽回文案（单行）
MSG_PREMISE = ('⛔ B-06 事实源：上一条声称某事实状态（规则/文件/技能「已退役 / 已删除 / '
               '在某处 / 不存在」），但没给出「文件 + 行号」引证。'
               '请补上引证（如 docs/退役登记.md:42）后重发；'
               '若本条只是过程描述或在讨论规则本身，去掉断言口吻。'
               '这条拦的是「拿记忆当事实」——判的是引证在不在，不是引证指向真不真。')

# B-19 经验闸拽回文案（单行）
MSG_EXP = ('⛔ B-19 经验前置闸：上一条声称「复用经验/按经验X走了闸」，但经验库账本里该经验 '
           'reuse_count=0——没有真走 exp_probe.gate() 的机器记账。'
           '请二选一：①动作前真走闸 python3 verify/exp_probe.py（或 exp_probe.gate(症状)）取 '
           'reason/target/method 再重发；②把措辞改成「据经验推断/待验证」，不要用「复用/走了闸」。'
           '这条拦的是「口头声称用了经验却没留执行痕迹」——判的是账本计数，不是经验真伪。')

# S 段施工纪律拽回文案（单行——踩过多行字段被注入截断的坑）
MSG_DISCIPLINE = ('⛔ 施工纪律：上一条声称做了跨源/全量查证，但正文找不到会话范围取证标记'
                  '（会话.jsonl:行号 / transcript / payloads/ / 会话记录 任一），'
                  '或派了子代理但 prompt 首句缺「全程简体中文」约束（S-09 / 派单语言）。'
                  '请补上会话取证标记或中文约束后重发；'
                  '若本条并非查证结论或派单正文，去掉相应断言口吻。'
                  '这条拦的是「规则写了但没进执行信号」——判的是标记在不在，不判取证真不真。')

# S-12/B-20 收工闸拽回文案（单行）
MSG_S_REPORT = ('⛔ S-12 施工节点必报：本轮有交付动作（出包/推码/刷COS/跨模型交接），'
                '但 30 分钟内无进度上报凭据。先跑 '
                'bash scripts/report_progress.sh <项目> <版本> <四态> <下一步> <evidence> <reporter> '
                '再收工（status 四枚举、evidence 必填；网络失败记 CANNOT 不冒充已报）。'
                '这条拦的是「要求别人报进度、自己却忘了报」——判的是本地凭据，零联网。')

# S4-B2 经验落地拽回文案
MSG_EXP_LANDING = ('⛔ B2 经验落地：本轮有拦截/复发计数（count≥2 且 active），却没升格——'
                   '三选一收口：①写会红的判据（tests 文件:行）；②退役并写 closed_by；'
                   '③写豁免进 docs/通病台账.md。判的是账本计数阈值，不是关键词。')


def judge_exp_landing(text, rec_path=None, draft_path=None, session_ts=None,
                      threshold=2):
    """S4-B2 收工即登记：三条落地判据。纯函数、读本地账本、零联网。

    a) 本轮出现拦截事件（counters[*].events 含本会话 ts）→ 对应卡 fix 不得停在"待补"
    b) count>=threshold 且 status=active 且无 escalated 且无 closed_by → 三选一未做，拽回
    c) 交付型会话（text 含交付段）→ 必须有进展草稿卡，status ∈ 四枚举（自由文本即红）

    返回 (deny: bool|None, why: str)。None=无法判定（账本不可读），fail-open。
    text 用 judge_delivery 的交付信号近似（避免循环 import）。
    """
    import json as _j, os as _o, datetime as _dt
    home = _o.environ.get('CODEBUDDY_EXP_HOME') or _o.path.join(
        _o.path.expanduser('~'), '.codebuddy', 'experience')
    rp = rec_path or _o.path.join(home, 'experience_recurrence.json')
    try:
        rec = _j.load(open(rp, encoding='utf-8'))
    except Exception:
        return None, ''
    counters = rec.get('counters') or {}
    # b) 复发计数超阈值未升格
    for k, c in counters.items():
        if not isinstance(c, dict):
            continue
        if (c.get('status') == 'active' and (c.get('count') or 0) >= threshold
                and not c.get('escalated') and not c.get('closed_by')):
            return True, '复发未升格 %s count=%s' % (k, c.get('count'))
    # a) 本轮拦截事件对应卡 fix 待补
    if session_ts:
        mp = _o.path.join(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))),
                          'verify', '病号映射表.json')
        try:
            mp_d = _j.load(open(mp, encoding='utf-8'))
            cards = {x.get('id'): x for x in mp_d.get('diseases', [])}
        except Exception:
            cards = {}
        for k, c in counters.items():
            if not isinstance(c, dict):
                continue
            if any(str(e.get('ts', '')).startswith(session_ts) for e in (c.get('events') or [])):
                card = cards.get(k)
                if card and '待补' in (card.get('fix') or ''):
                    return True, '本轮拦截 %s 对应卡 fix 待补' % k
    # c) 交付型需进展草稿卡（四枚举 —— INSTR-116 §1.3 收敛到契约唯一真源）
    if '交付' in text or 'commit' in text.lower() or '出包' in text:
        # 四态与状态文件路径从 verify/progress_contract.py 取，不再两处写死
        _root = _o.path.dirname(_o.path.dirname(_o.path.abspath(__file__)))
        _cp = _o.path.join(_root, 'verify', 'progress_contract.py')
        try:
            import importlib.util as _iu
            _sp = _iu.spec_from_file_location('_pc', _cp)
            _pc = _iu.module_from_spec(_sp); _sp.loader.exec_module(_pc)
            _statuses = _pc.STATUSES
            _default_dp = _pc.state_path(_o.environ.get('BOOT_HOME'))
        except Exception:
            _statuses = ('进行中', '待验收', '已交付', '已阻塞')  # 契约缺失降级，口径不漂移
            _default_dp = _o.path.join(_o.path.expanduser('~'),
                                       '.codebuddy', '.520_state', 'last_report.json')
        dp = draft_path or _default_dp
        try:
            draft = _j.load(open(dp, encoding='utf-8'))
            st = draft.get('status')
            if st not in _statuses:
                return True, '交付型会话进展卡 status 非四枚举：%s' % st
        except Exception:
            return True, '交付型会话缺进展草稿卡'
    return False, ''


def main():
    ap = argparse.ArgumentParser(description='回合末拽回（Stop · B-13）')
    ap.add_argument('--check', metavar='TEXT', help='只判定一段文本，打印结论（调试/测试用）')
    ap.add_argument('--list', action='store_true', help='列出判据')
    ap.add_argument('--probe', action='store_true', help='查看拽回观测（hit/via：判定走过哪条分支）')
    a = ap.parse_args()

    if a.probe:
        st = _read_state()
        if not st:
            print('（无拽回记录：判据从未命中，或钩子未被调用——病13 三态要分清）')
            return 0
        out = {'event': 'Stop', 'hit': False, 'via': 'pass', 'sessions': {},
               'trace': {}}
        for sid, v in st.items():
            n = int(v.get('n', 0))
            out['sessions'][sid] = {
                'retries': n,
                'gave_up': bool(v.get('gave_up')),
                'last_why': v.get('last_why', ''),
            }
            if n > 0:
                out['hit'] = True
                out['via'] = 'deny'
        # L3：留痕侧观测（读真实 next_anchor state）
        rt = load_rule_trace()
        if rt:
            rstate = rt.load_state()
            out['trace'] = {'rules': {r: {'verdict': rt.verdict(rstate, r),
                                          'unresolved': rt.unresolved(rstate, r)}
                                      for r in ('B-07', 'B-03')}}
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0

    if a.list:
        print('断言词：', ' / '.join(ASSERT_PATS))
        print('否定豁免：', NEG_RE.pattern)
        print('落点证据（任一即放行）：')
        for p in EVIDENCE_PATS:
            print('  ', p)
        return 0

    if a.check is not None:
        d, why = judge(a.check)
        print(json.dumps({'deny': d, 'why': why}, ensure_ascii=False))
        return 2 if d else 0

    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0

    # 平台已因上次拽回重入 → 必须放行，否则死循环
    if data.get('stop_hook_active'):
        return 0

    sid = str(data.get('session_id') or '')
    st = _read_state()
    n = int((st.get(sid) or {}).get('n', 0))
    if n >= MAX_RETRY:
        st.setdefault(sid, {})['n'] = n
        st[sid]['gave_up'] = True
        _write_state(st)
        return 0

    text = str(data.get('last_assistant_message') or '')
    deny, why = judge(text)
    deny_t, bad_rules = judge_trace() if not deny else (False, [])
    deny_d, _ = judge_delivery(text) if (not deny and not deny_t) else (False, '')
    deny_p, _ = judge_premise(text) if (not deny and not deny_t and not deny_d) else (False, '')
    deny_s, why_s = judge_s_discipline(text) if (not deny and not deny_t
                                                and not deny_d and not deny_p) else (False, '')
    deny_r, why_r = judge_s_report(text) if (not deny and not deny_t and not deny_d
                                            and not deny_p and not deny_s) else (None, '')
    deny_e, why_e = judge_exp(text) if (not deny and not deny_t
                                       and not deny_d and not deny_p and not deny_s
                                       and not deny_r) else (False, '')
    deny_x, why_x = judge_exp_landing(text) if (not deny and not deny_t
                                               and not deny_d and not deny_p and not deny_s
                                               and not deny_r and not deny_e) else (None, '')
    if not (deny or deny_t or deny_d or deny_p or deny_s or deny_r or deny_e or deny_x):
        return 0

    if deny:
        reason, why_log = MSG, why
    elif deny_t:
        reason, why_log = MSG_TRACE + '（规则：%s）' % ','.join(bad_rules), \
                         '留痕缺失:' + ','.join(bad_rules)
    elif deny_d:
        reason, why_log = MSG_DELIVERY, '交付缺溯源计数:B-18'
    elif deny_p:
        reason, why_log = MSG_PREMISE, '状态断言缺文件行号引证:B-06'
    elif deny_s:
        reason, why_log = MSG_DISCIPLINE, '施工纪律缺执行标记:' + why_s
    elif deny_r:
        reason, why_log = MSG_S_REPORT, '收工未报进度:' + why_r
    elif deny_x:
        reason, why_log = MSG_EXP_LANDING, '经验未落地:' + why_x
    else:
        reason, why_log = MSG_EXP, '经验声称无机器记账:B-19'
    st.setdefault(sid, {})['n'] = n + 1
    st[sid]['last_why'] = why_log
    _write_state(st)
    # 心跳账：Stop 拽回也是一次真拦截（v0.8.89）。账本失败静默。
    try:
        import os as _os
        import sys as _sys
        _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
        import hook_heartbeat
        hook_heartbeat.beat_from_payload(data, 'stop_guard.py', blocked=True)
    except Exception:
        pass
    # JSON decision:block（实测能拽回；exit 2 + stderr 不能，见文件头「协议」）
    print(json.dumps({'decision': 'block', 'reason': reason}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)          # fail-open：判据坏了不该卡死会话
