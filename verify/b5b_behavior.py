#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B5b 行为级判据（C37-C52 十六条，INSTR-009）。

与 ui_word_check.py 的 C1-C36（纯锚点/AST）不同，本脚本按 009 §1 硬要求：
每条"真调生产函数 + 源码变异必红 + 双向"，禁三种：抄表达式/纯文本AST/自造数据自证。
手法：隔离 exec 生产模块源码到 ModuleType，变异源码常量后重 exec，真调同一函数看输出变化。
fixture 全部由生产函数产出（如 cache_ttl/trial_from_meta 直接吃生产返回）。

判据分两类：
  可挂接（生产侧有真函数）：C38/C40/C41/C48/C49/C50/C51 —— 本脚本真判
  无实现（规划阶段③④⑤未开工）：C37/C39/C42/C43/C44/C45/C47/C52 —— 如实标 NO_IMPL，不伪造

退出码：所有"可挂接"判据双向成立 -> 0；任一不成立 -> 1。NO_IMPL 不计入通过、不冒充。
"""
import importlib.util
import json
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
PYDIR = os.path.join(REPO, 'app', 'src', 'main', 'python')
if PYDIR not in sys.path:
    sys.path.insert(0, PYDIR)


def src_of(name):
    with open(os.path.join(PYDIR, name + '.py'), encoding='utf-8') as f:
        return f.read()


def exec_mod(name, src):
    m = types.ModuleType(name)
    m.__file__ = os.path.join(PYDIR, name + '.py')
    exec(compile(src, name + '.py', 'exec'), m.__dict__)
    return m


def result(cid, ok, detail):
    print('  %s: %s | %s' % (cid, 'PASS' if ok else 'FAIL', detail))
    return ok


# ── C50 LRU TTL 短于签名 URL 有效期 ──────────────────────────────────────
def c50():
    print('=== C50 cache_ttl: 签名URL缓存寿命必须短于签名有效期 ===')
    src = src_of('music_doctor')
    md = exec_mod('md_c50', src)
    # 真调生产 cache_ttl：expi=600 秒的签名，TTL 应<=600 且 >=60
    ttl = md.cache_ttl('http://x/a.mp3?expi=600', 21600)
    ok1 = 60 <= ttl <= 600
    print('  ① 生产 expi=600 -> ttl=%.1f (限 60..600) -> %s' % (ttl, 'PASS' if ok1 else 'FAIL'))
    # 变异：把安全边际 0.8 改成 1.5（放宽到超过签名有效期）
    mut = src.replace('caps.append(v * 0.8)', 'caps.append(v * 1.5)', 1)
    if mut == src:
        return result('C50', False, '变异注入失败')
    md2 = exec_mod('md_c50_mut', mut)
    ttl2 = md2.cache_ttl('http://x/a.mp3?expi=600', 21600)
    ok2 = ttl2 > 600   # 放宽后超过签名有效期 -> 必须判红
    print('  ② 变异边际0.8→1.5 -> ttl=%.1f (应>600判红) -> %s' % (ttl2, '红PASS' if ok2 else '没红FAIL'))
    return result('C50', ok1 and ok2, '真调cache_ttl，放宽边际必红')


# ── C40 试听片段判死 ──────────────────────────────────────────────────────
def c40():
    print('=== C40 trial_from_meta: freeTrialInfo 试听必须判死 ===')
    src = src_of('music_doctor')
    md = exec_mod('md_c40', src)
    is_t, detail = md.trial_from_meta({'freeTrialInfo': {'start': 0, 'end': 30000}})
    ok1 = is_t is True and '试听' in detail
    print('  ① 生产 freeTrialInfo -> (%s, %s) -> %s' % (is_t, detail, 'PASS' if ok1 else 'FAIL'))
    # 变异：删掉 freeTrialInfo 判定分支
    mut = src.replace('ft = meta.get("freeTrialInfo")', 'ft = None  # removed', 1)
    if mut == src:
        return result('C40', False, '变异注入失败')
    md2 = exec_mod('md_c40_mut', mut)
    is_t2, _ = md2.trial_from_meta({'freeTrialInfo': {'start': 0, 'end': 30000}})
    ok2 = is_t2 is False  # 删判定后试听被放行 -> 红
    print('  ② 变异删freeTrialInfo判定 -> is_trial=%s (应False判红) -> %s' % (is_t2, '红PASS' if ok2 else '没红FAIL'))
    return result('C40', ok1 and ok2, '真调trial_from_meta，删判定必红')


# ── C38 逐级降级（_fmt_of flac→320→128） ──────────────────────────────────
def c38():
    print('=== C38 _fmt_of: 无flac逐级退320再退128（不一次掉底）===')
    src = src_of('music_shim')
    ms = exec_mod('ms_c38', src)
    # 生产：给 320 档 minfo，应退到 mp3/320（不是直接 128）
    song320 = {'minfo': [{'format': 'mp3', 'bitrate': '320'}, {'format': 'mp3', 'bitrate': '128'}]}
    fmt, br = ms._fmt_of(song320)
    ok1 = (fmt, br) == ('mp3', '320')
    print('  ① 生产 有320档 -> (%s,%s) -> %s' % (fmt, br, 'PASS' if ok1 else 'FAIL'))
    # 变异：把降级顺序 ("flac","320","128") 改成 ("flac","128")（跳过320一次掉底）
    mut = src.replace('for want in ("flac", "320", "128"):', 'for want in ("flac", "128"):', 1)
    if mut == src:
        return result('C38', False, '变异注入失败')
    ms2 = exec_mod('ms_c38_mut', mut)
    fmt2, br2 = ms2._fmt_of(song320)
    ok2 = (fmt2, br2) == ('mp3', '128')  # 跳级后掉到128 -> 红
    print('  ② 变异跳过320 -> (%s,%s) (应掉128判红) -> %s' % (fmt2, br2, '红PASS' if ok2 else '没红FAIL'))
    return result('C38', ok1 and ok2, '真调_fmt_of，跳级降级必红')


# ── C49 熔断冷却（_src_fail 达阈值开熔断，healthy_order 降权）─────────────
def c49():
    print('=== C49 熔断冷却: 连续失败达阈值降权，不删源 ===')
    src = src_of('music_shim')
    ms = exec_mod('ms_c49', src)
    ms._SRC_HEALTH.clear()
    # 生产：连续失败 3 次 -> open_until > now，健康排序把该源排后但不删
    for _ in range(int(ms._SRC_FAIL_THRESHOLD)):
        ms._src_fail('migu')
    st = ms._src_state('migu')
    ok1 = st['open_until'] > __import__('time').time()
    order = ms.healthy_order(['migu', 'kugou'])
    ok1 = ok1 and 'migu' in order and order[0] == 'kugou'  # 降权不删除
    print('  ① 生产 3连败 -> open_until>now, order=%s -> %s' % (order, 'PASS' if ok1 else 'FAIL'))
    # 变异：把冷却时间改成 0（失败不熔断）
    mut = src.replace('_SRC_COOLDOWN_S = 600.0', '_SRC_COOLDOWN_S = 0.0', 1)
    if mut == src:
        return result('C49', False, '变异注入失败')
    ms2 = exec_mod('ms_c49_mut', mut)
    ms2._SRC_HEALTH.clear()
    for _ in range(int(ms2._SRC_FAIL_THRESHOLD)):
        ms2._src_fail('migu')
    st2 = ms2._src_state('migu')
    ok2 = st2['open_until'] <= __import__('time').time()  # 不熔断 -> 红
    print('  ② 变异冷却600→0 -> open_until=%.1f (应不熔断判红) -> %s' % (st2['open_until'], '红PASS' if ok2 else '没红FAIL'))
    return result('C49', ok1 and ok2, '真调_src_fail/healthy_order，去冷却必红')


# ── C41/C48 多后端源表 + 健康排序（每平台多源，删源必红）─────────────────
def c41_c48():
    print('=== C41/C48 多后端: 取链源表>=2且健康排序可独立开关 ===')
    src = src_of('music_shim')
    ms = exec_mod('ms_c41', src)
    n = len(ms._URL_SOURCES)
    ok1 = n >= 2 and ms.healthy_order(list(reversed(ms._URL_SOURCES)))
    print('  ① 生产 _URL_SOURCES=%d源, healthy_order可用 -> %s' % (n, 'PASS' if ok1 else 'FAIL'))
    # 变异：把源表砍成单源（每平台无备选后端）
    import re
    mut, cnt = re.subn(r'_URL_SOURCES = \([^)]*\)', '_URL_SOURCES = ("migu",)', src, count=1)
    if cnt == 0:
        return result('C41/C48', False, '变异注入失败')
    ms2 = exec_mod('ms_c41_mut', mut)
    ok2 = len(ms2._URL_SOURCES) < 2  # 单源 -> 红
    print('  ② 变异源表砍成1源 -> n=%d (应<2判红) -> %s' % (len(ms2._URL_SOURCES), '红PASS' if ok2 else '没红FAIL'))
    return result('C41/C48', ok1 and ok2, '真调源表+健康排序，砍成单源必红')


# ── C51 全失败汇总各源错误原因 ────────────────────────────────────────────
def c51():
    print('=== C51 search_all 全源失败必须汇总各源原因（UNKNOWN带errors）===')
    src = src_of('music_shim')
    ms = exec_mod('ms_c51', src)
    # 真调 search_all：把 _search_one 换成抛不同异常的桩，断言 UNKNOWN 带各源原因
    def fake_one(s, kw, page=1):
        raise RuntimeError('源%s故障' % s)
    ms._search_one = fake_one
    ms._apply_blacklist = lambda items: (items, 0)
    out = ms.search_all('测试', sources=('migu', 'kugou'))
    ok1 = out.startswith('UNKNOWN|') and 'migu' in out and 'kugou' in out
    print('  ① 生产 双源全失败 -> %s -> %s' % (out[:60], 'PASS' if ok1 else 'FAIL'))
    # 变异：把 errors 汇总删掉（全失败只回 ok|0，伪装无结果）
    mut = src.replace('return "UNKNOWN|全部搜索源失败: %s" % "; ".join(errors)',
                      'return "ok|0"  # errors suppressed', 1)
    if mut == src:
        return result('C51', False, '变异注入失败')
    ms2 = exec_mod('ms_c51_mut', mut)
    ms2._search_one = fake_one
    ms2._apply_blacklist = lambda items: (items, 0)
    out2 = ms2.search_all('测试', sources=('migu', 'kugou'))
    ok2 = not out2.startswith('UNKNOWN|')  # 吞掉错误 -> 红
    print('  ② 变异删errors汇总 -> %s (应非UNKNOWN判红) -> %s' % (out2[:40], '红PASS' if ok2 else '没红FAIL'))
    return result('C51', ok1 and ok2, '真调search_all，吞错误原因必红')


NO_IMPL = {
    'C37': '档位表>=8档含flac24bit/hires/master/atmos：生产仅有_fmt_of的flac/320/128三档，无8档表',
    'C39': '有损冒充母带M500/M800/C2000判死：LxProtocol仅把m500映射128k，无"冒充判死"逻辑',
    'C42': '更新链只认自有COS+用户确认：无update.json验签/signing_gate实现',
    'C43': 'updateUrl/SERVER_SCRIPT_CONFIG剥离：无更新链脚本扫描实现',
    'C44': '第三方下发apiUrl/signSalt/fingerprint剥离：无配置剥离实现',
    'C45': '编码/反调试脚本拒收：无脚本审计实现',
    'C47': 'apikey空跳过(chksz)：全仓无chksz/apikey通道',
    'C52': '新增线路>=5首不同平台手验：无灰度手验台账实现',
}


def main():
    results = {}
    for cid, fn in [('C38', c38), ('C40', c40), ('C41/C48', c41_c48),
                    ('C49', c49), ('C50', c50), ('C51', c51)]:
        try:
            results[cid] = fn()
        except Exception as e:
            results[cid] = result(cid, False, '异常 %s: %s' % (type(e).__name__, e))
        print()
    print('======== 生产侧无实现（如实标注，不伪造）========')
    for cid, why in NO_IMPL.items():
        print('  %s: NO_IMPL | %s' % (cid, why))
    print()
    print('======== 汇总 ========')
    print('可挂接判据 %d 条：%s' % (len(results), ', '.join('%s=%s' % (k, 'PASS' if v else 'FAIL') for k, v in results.items())))
    print('无实现判据 %d 条：%s' % (len(NO_IMPL), ', '.join(NO_IMPL)))
    allok = all(results.values())
    print('B5B_BEHAVIOR:', 'PASS 可挂接判据全双向成立' if allok else 'FAIL')
    return 0 if allok else 1


if __name__ == '__main__':
    sys.exit(main())
