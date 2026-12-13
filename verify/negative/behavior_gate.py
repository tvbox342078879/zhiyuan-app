#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B5a 行为级判据（INSTR-007 §1 / INSTR-008 §2 裁定）。

背景：AST/文本判据只咬"你想到的那一行"，审计方把源头 lim=getattr(...) 改成 999，
      末端 emit 仍是 str(lim) 变量，旧判据照样 PASS——判据没咬实现。
本脚本改为行为级：真调生产函数（cmd_pan_share_ls / emit_url_link / probe_source），
只 mock 网络 I/O 边界（_pan_req / _qq_search），对生产函数体做三向变异，断言**输出行为**变化。
变异用 Python 源码字符串替换后 exec（不回写磁盘，SNAP-1 零写回）；判据看结果，不看源码形状。

四条判据（每条都要 ①真调绿 ②变异必红，任一不成立 rc=1）：
  B5a-1 MUT-1'  cmd_pan_share_ls：limit=200 截断/999 变化/0 全量，三向成立
  B5a-2         dirErrors 非空时 emit clean_hint，删 emit_dir_hint 调用必红
  B5a-3         emit_url_link 三字段齐，删任一字段必红
  B5a-4         probe_source('qq') 5s 内返回，去掉 signal.alarm 必红（挂死）

环境变量：ZHIYUAN_EVENTS_PATH 指向 tempfile，绝不回写 bundle/。
"""
import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
PYDIR = os.path.join(REPO, 'app', 'src', 'main', 'python')
if PYDIR not in sys.path:
    sys.path.insert(0, PYDIR)


def load(name, src=None):
    """从 PYDIR 加载模块；src 非空则用给定源码 exec（变异版，不落盘）。
    返回真正的 ModuleType，其 __dict__ 即函数 __globals__，改属性可影响函数内查找。"""
    if src is None:
        spec = importlib.util.spec_from_file_location(name, os.path.join(PYDIR, name + '.py'))
        m = importlib.util.module_from_spec(spec)
        sys.modules[name] = m
        spec.loader.exec_module(m)
        return m
    m = types.ModuleType(name)
    m.__file__ = os.path.join(PYDIR, name + '.py')
    sys.modules[name] = m
    exec(compile(src, name + '.py', 'exec'), m.__dict__)
    return m


def read(name):
    with open(os.path.join(PYDIR, name + '.py'), encoding='utf-8') as f:
        return f.read()


class Args:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def fake_pan_req_factory(n_files=1000):
    """mock _pan_req：token 请求返回 stoken；detail 每次返回 1 文件 + 1 子目录。
    _walk_share 的 limit 在 while 顶部按 seen 判断，每批 seen+=2，故 limit=N 约得 N/2 个文件。
    n_files 控制总批数上限，超过返回空 list 终止 BFS。"""
    calls = {'detail': 0}

    def fake(path, data=None, timeout=30, platform='quark', cookie=None, ua=None, origin=None):
        if 'sharepage/token' in path:
            return True, {'status': 200, 'data': {'stoken': 'ST', 'title': 'T'}}
        calls['detail'] += 1
        i = calls['detail']
        if i > n_files:
            return True, {'status': 200, 'data': {'list': []}}
        return True, {'status': 200, 'data': {'list': [
            {'file_name': 'f%04d.mp3' % i, 'fid': 'f%d' % i},
            {'file_name': 'd%04d' % i, 'fid': 'd%d' % i, 'dir': True},
        ]}}
    return fake, calls


def run_share_ls(pan, limit, n_files=1000, dir_fail=False):
    """真调 cmd_pan_share_ls，捕获 stdout JSON 与事件流。"""
    out = []
    fake, calls = fake_pan_req_factory(n_files)
    if dir_fail:
        def fake_df(path, data=None, timeout=30, platform='quark', **k):
            if 'sharepage/token' in path:
                return True, {'status': 200, 'data': {'stoken': 'ST', 'title': 'T'}}
            # 第一个 detail 成功返回一个子目录；子目录 detail 失败 -> dirErrors
            if calls['detail'] == 0:
                calls['detail'] += 1
                return True, {'status': 200, 'data': {'list': [
                    {'file_name': 'sub', 'fid': 'd1', 'dir': True},
                    {'file_name': 'f0000.mp3', 'fid': 'f0'}]}}
            return False, '模拟目录读取失败'
        fake = fake_df
    pan._pan_req = fake
    pan.share_clean = None  # 判据模块缺省 -> doubt 分支，items 数 == rows 中 file 数
    pan._blacklist_filter = lambda items: (items, 0)
    td = tempfile.mkdtemp()
    ev = os.path.join(td, 'ev.jsonl')
    os.environ['ZHIYUAN_EVENTS_PATH'] = ev
    args = Args(url='https://pan.quark.cn/s/abcdef123', limit=limit, passcode='')
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = pan.cmd_pan_share_ls(args)
    out = [x for x in buf.getvalue().splitlines() if x.strip()]
    events = []
    if os.path.exists(ev):
        with open(ev, encoding='utf-8') as f:
            events = [json.loads(x) for x in f if x.strip()]
    res = json.loads(out[0]) if out else {}
    return rc, res, events, calls


# ─────────────────────────────────────────────────────────────────────────────
# B5a-1 MUT-1'：limit 行为三向
# ─────────────────────────────────────────────────────────────────────────────
def b5a1_mut1_behavior():
    print('=== B5a-1 MUT-1\' 行为级：真调 cmd_pan_share_ls，三向变异 ===')
    src = read('pan')
    # 前置：生产源码必须保留 lim 源头行。若已被改坏（如写死 999），直接判红——这正是要咬的攻击。
    if "lim = getattr(a, 'limit', 0) or 0" not in src:
        print('  ① 生产 lim 源头行缺失/已被改坏 -> FAIL（判据咬住了源头篡改）')
        print('  B5a-1 判定: FAIL（源头非 getattr(a,limit)，行为不可信）')
        return False
    # ① 生产原版：limit=200 -> 截断到 200（不 0、不全量）
    pan = load('pan_green', src)
    rc0, r0, _, c0 = run_share_ls(pan, 200, n_files=1000)
    n0 = len(r0.get('items', []))
    ok1 = (rc0 == 0 and 0 < n0 <= 200 and n0 < 1000 and r0.get('ok'))
    print('  ① 原版 limit=200: items=%d, rc=%d, ok=%s -> %s' % (n0, rc0, r0.get('ok'), 'PASS' if ok1 else 'FAIL'))

    # ② 变异 lim=999：同一 limit=200 调用，输出应受 999 约束（>200，与①不同）
    mut999 = src.replace("lim = getattr(a, 'limit', 0) or 0", "lim = 999", 1)
    assert mut999 != src, '变异注入失败：找不到 lim 源头行'
    p999 = load('pan_mut999', mut999)
    rc1, r1, _, _ = run_share_ls(p999, 200, n_files=1000)
    n1 = len(r1.get('items', []))
    ok2 = (n1 > n0 and n1 > 200)  # 999 约束下取到更多，证明源头被咬
    print('  ② 变异 lim=999:  items=%d (原=%d) -> %s' % (n1, n0, 'PASS' if ok2 else 'FAIL'))

    # ③ 变异 lim=0：不截断，取全量 1000
    mut0 = src.replace("lim = getattr(a, 'limit', 0) or 0", "lim = 0", 1)
    p0 = load('pan_mut0', mut0)
    rc2, r2, _, _ = run_share_ls(p0, 200, n_files=1000)
    n2 = len(r2.get('items', []))
    ok3 = (n2 > n1 and n2 >= 1000)
    print('  ③ 变异 lim=0:    items=%d -> %s' % (n2, 'PASS' if ok3 else 'FAIL'))

    ok = ok1 and ok2 and ok3
    print('  B5a-1 判定:', 'PASS 行为三向成立' if ok else 'FAIL')
    return ok


# ─────────────────────────────────────────────────────────────────────────────
# B5a-2 dirErrors 上屏：删 emit_dir_hint 调用必红
# ─────────────────────────────────────────────────────────────────────────────
def b5a2_dir_errors():
    print('=== B5a-2 行为级：dirErrors 非空 -> clean_hint 事件，删调用必红 ===')
    src = read('pan')
    pan = load('pan_dg', src)
    rc, r, ev, _ = run_share_ls(pan, 0, n_files=10, dir_fail=True)
    hints = [e for e in ev if e.get('action') == 'clean_hint']
    n_err = len(r.get('dirErrors', []))
    has = any(e.get('extra', {}).get('user_visible') == 'true' and
              e.get('extra', {}).get('dirErrors', '0') != '0' for e in hints)
    ok1 = n_err > 0 and has
    print('  ① 绿: dirErrors=%d, clean_hint=%d, user_visible=true -> %s' %
          (n_err, len(hints), 'PASS' if ok1 else 'FAIL'))

    mut = src.replace("emit_dir_hint(pwd_id, errs, True)", "pass  # emit_dir_hint removed", 1)
    assert mut != src, '变异注入失败：找不到 emit_dir_hint 调用'
    p_mut = load('pan_dg_mut', mut)
    rc2, r2, ev2, _ = run_share_ls(p_mut, 0, n_files=10, dir_fail=True)
    hints2 = [e for e in ev2 if e.get('action') == 'clean_hint']
    ok2 = len(hints2) == 0  # 删调用后事件消失 -> 红
    print('  ② 变异删调用: clean_hint=%d -> %s' % (len(hints2), 'PASS(判据红)' if ok2 else 'FAIL(没红)'))
    ok = ok1 and ok2
    print('  B5a-2 判定:', 'PASS' if ok else 'FAIL')
    return ok


# ─────────────────────────────────────────────────────────────────────────────
# B5a-3 url_link 三字段：删任一字段必红
# ─────────────────────────────────────────────────────────────────────────────
def b5a3_url_link():
    print('=== B5a-3 行为级：emit_url_link 三字段，删字段必红 ===')
    src = read('music_shim')
    FIELDS = ('url', 'headers', 'expire')

    def call_and_get(mod):
        td = tempfile.mkdtemp()
        ev = os.path.join(td, 'ev.jsonl')
        os.environ['ZHIYUAN_EVENTS_PATH'] = ev
        mod.emit_url_link('t', 'qq', 'qq', 'https://x/song', 'Referer: x', 'expi=100')
        with open(ev, encoding='utf-8') as f:
            recs = [json.loads(x) for x in f if x.strip()]
        return recs[-1]['extra'] if recs else {}

    extra = call_and_get(load('music_green', src))
    ok1 = all(extra.get(k) not in (None, '', 'None') for k in FIELDS)
    print('  ① 绿: 三字段=%s -> %s' % ({k: extra.get(k) for k in FIELDS}, 'PASS' if ok1 else 'FAIL'))

    all_red = True
    for k in FIELDS:
        # 删 extra dict 里对应字段行（三种写法容错）
        mut = src.replace("'%s': %s" % (k, k), "'%s_REMOVED': %s" % (k, k), 1)
        if mut == src:
            mut = src.replace("'%s': %s," % (k, k), "", 1)
        p_mut = load('music_mut_' + k, mut)
        ex = call_and_get(p_mut)
        red = ex.get(k) in (None, '', 'None')
        all_red &= red
        print('  ② 变异删 %s: 字段值=%r -> %s' % (k, ex.get(k), '红PASS' if red else '没红FAIL'))
    ok = ok1 and all_red
    print('  B5a-3 判定:', 'PASS' if ok else 'FAIL')
    return ok


# ─────────────────────────────────────────────────────────────────────────────
# B5a-4 QQ 探测 5s：去 alarm 必红（挂死）
# ─────────────────────────────────────────────────────────────────────────────
def b5a4_qq_probe():
    print('=== B5a-4 行为级：probe_source(qq) 5s 内返回，去 alarm 挂死必红 ===')
    # ① 绿：真调生产 probe_source，mock _qq_search 睡 20s，靠 alarm 在 5s 内掐断
    import music_shim
    _orig = music_shim._qq_search
    music_shim._qq_search = lambda *a, **k: (time.sleep(20), [])[1]
    sd = load('source_doctor')
    t0 = time.time()
    r = sd.probe_source('qq', timeout=5)
    ms = int((time.time() - t0) * 1000)
    ok1 = ms < 6000 and r.get('nonblocking') and r.get('state') in ('FAIL', 'UNKNOWN') and r.get('reason')
    print('  ① 绿: ms=%d state=%s reason=%s -> %s' %
          (ms, r.get('state'), str(r.get('reason'))[:30], 'PASS' if ok1 else 'FAIL'))

    # ② 变异：去掉 signal.alarm(timeout) -> alarm 不再掐断，_qq_search 睡 20s 会真的挂住。
    #    为不真等 20s，把 mock 调整为睡 7s（>5s 即可证明没被 5s 掐断）
    music_shim._qq_search = lambda *a, **k: (time.sleep(7), [])[1]
    src = read('source_doctor').replace('signal.alarm(timeout)', 'pass  # alarm removed', 1)
    assert src != read('source_doctor'), '变异注入失败：找不到 signal.alarm(timeout)'
    sd_mut = load('source_doctor_mut', src)
    t1 = time.time()
    r2 = sd_mut.probe_source('qq', timeout=5)
    ms2 = int((time.time() - t1) * 1000)
    ok2 = ms2 >= 6000  # 没被 5s 掐断 -> 判据红
    print('  ② 变异去 alarm: ms=%d -> %s' % (ms2, '红PASS' if ok2 else '没红FAIL'))
    music_shim._qq_search = _orig
    ok = ok1 and ok2
    print('  B5a-4 判定:', 'PASS' if ok else 'FAIL')
    return ok


def main():
    results = {}
    for name, fn in [('B5a-1', b5a1_mut1_behavior), ('B5a-2', b5a2_dir_errors),
                     ('B5a-3', b5a3_url_link), ('B5a-4', b5a4_qq_probe)]:
        try:
            results[name] = fn()
        except Exception as e:
            results[name] = False
            print('  %s 异常: %s: %s' % (name, type(e).__name__, e))
        print()
    print('======== 汇总 ========')
    for k, v in results.items():
        print('  %s: %s' % (k, 'PASS' if v else 'FAIL'))
    allok = all(results.values())
    print('BEHAVIOR_GATE:', 'PASS 四条行为判据全绿（且变异全红）' if allok else 'FAIL')
    return 0 if allok else 1


if __name__ == '__main__':
    sys.exit(main())
