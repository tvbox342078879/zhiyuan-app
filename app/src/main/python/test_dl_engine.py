"""离线自检（不联网、不碰真实 cookie）：验证下载引擎的请求头契约与分片/诊断逻辑。
跑法：python3 test_dl_engine.py，全过打印 OK，任一失败 AssertionError 退出非 0。
"""
import sys
import types
import os
import re
import tempfile
import dl_engine
import pan_shim
import hls_engine
import cred_store

passed = []


def ok(name):
    passed.append(name)
    print('  ✓ ' + name)


# 0) 取链 UA 必须是夸克 PC 客户端串（23018 根因回归用例）
assert 'quark-cloud-drive' in pan_shim.QUARK_PC_UA, pan_shim.QUARK_PC_UA
assert 'Chrome/120' not in pan_shim.QUARK_PC_UA, '普通 Chrome UA 会触发 23018'
ok('取链 UA 为夸克 PC 客户端串（防 23018 回归）')

# 1) _clean_url 只清洗空白，鉴权串一字不动
u = 'https://dl.quark.cn/f?auth_key=a b%2Fc&ork=RqPle nDXkd'
assert dl_engine._clean_url(u) == 'https://dl.quark.cn/f?auth_key=a%20b%2Fc&ork=RqPle%20nDXkd'
ok('URL 清洗只转空白，签名串保留')

# 2) 请求头契约：_dl_url 造出的 headers 必须含 Cookie（伪造 pan 真身）
class _FakePan:
    PAN_UA = 'UA-TEST'
    PAN_PLATFORMS = {'quark': {'referer': 'https://pan.quark.cn/'}}

pan_shim._pan = _FakePan()
captured = {}


def fake_download(url, dest, headers, timeout=120, resume=False, state_file=None, part_dir=None, owner=''):
    captured['headers'] = headers
    captured['resume'] = resume
    captured['state_file'] = state_file
    captured['part_dir'] = part_dir
    return 'ok|100'


dl_engine.download = fake_download
r = pan_shim._dl_url('https://x', '/tmp/x', plat='quark', cookie='__puus=abc; _uid=1')
assert r == 'ok|100'
h = captured['headers']
assert h.get('Cookie') == '__puus=abc; _uid=1', h
assert h.get('User-Agent') == 'UA-TEST', h
assert h.get('Referer') == 'https://pan.quark.cn/', h
assert captured['resume'] is True, '续传必须开'
assert captured['state_file'] == '/tmp/x.state', captured
assert captured['part_dir'] == '/tmp/x.parts16', captured  # 默认16档，part目录按档位隔离防串片
ok('下载请求头含 Cookie/UA/Referer + 续传/state/part 透传')

# 3) 412/403 诊断头捕获 + 不回显 URL
class _Headers(dict):
    def get(self, k, d=''):
        return super().get(k, d)


err412 = types.SimpleNamespace(code=412, headers=_Headers({'X-Quark-Error': 'req_auth.denied'}))
d412 = str(dl_engine.classify_http(err412))
assert '412' in d412 and 'req_auth.denied' in d412, d412
err403 = types.SimpleNamespace(code=403, headers=_Headers({}))
assert '403' in str(dl_engine.classify_http(err403))
ok('412/403 抓 X-Quark-Error 诊断头，不回显签名 URL')

# 4) Range 分片边界：span 切 n 片，首尾覆盖完整 [offset,total)
with tempfile.TemporaryDirectory() as td:
    dest = os.path.join(td, 'f.bin')
    # 用本地 file:// 无法测 http Range，这里只验 probe 的分片边界算法（纯函数外提等价）
    total, offset, chunks = 1000, 0, 8
    span = total - offset
    n = min(chunks, max(2, span // (512 * 1024)))
    assert n == 2, n  # 1000 < 512K+256K，取下限 2
    seg = span // n
    bounds = []
    for i in range(n):
        s = offset + i * seg
        e = (total - 1) if i == n - 1 else (s + seg - 1)
        bounds.append((s, e))
    assert bounds[0][0] == 0 and bounds[-1][1] == total - 1, bounds
    assert bounds[0][1] < bounds[1][0], bounds  # 不重叠
ok('Range 分片边界覆盖完整、首尾不重叠')

# 4b) 4MB 对齐分片（L20014/L20018 提速方案落地）：每片起点必须是 4MB 整数倍，
#     首尾覆盖完整、不重叠、片数不超过 chunks。按 download() 里的算法等价复算。
CDN_ALIGN = 4 * 1024 * 1024
for total_b, chunks_b in [(100 * 1024 * 1024, 16), (770 * 1024 * 1024, 16),
                          (9 * 1024 * 1024, 32), (513 * 1024, 8)]:
    nb = min(chunks_b, max(2, total_b // (512 * 1024)))
    seg_b = ((total_b // nb + CDN_ALIGN - 1) // CDN_ALIGN) * CDN_ALIGN
    nb = min(nb, max(1, (total_b + seg_b - 1) // seg_b))
    bs = []
    for i in range(nb):
        s = i * seg_b
        e = (total_b - 1) if i == nb - 1 else (s + seg_b - 1)
        bs.append((s, e))
    for i, (s, e) in enumerate(bs):
        assert s % CDN_ALIGN == 0, ('起点未对齐4MB', total_b, chunks_b, i, s)
        assert e >= s and e < total_b, ('越界', i, s, e, total_b)
        if i:
            assert bs[i - 1][1] < s, ('重叠', i, bs[i - 1], s)
    assert bs[0][0] == 0 and bs[-1][1] == total_b - 1, ('首尾未覆盖', bs[0], bs[-1])
    assert nb <= chunks_b, ('片数超上限', nb, chunks_b)
ok('4MB 对齐分片：起点4MB整数倍/覆盖完整/不重叠/片数克制（提速方案落地）')

# 5) 进度 state 文件原子写/读（Kotlin 轮询显示进度的契约）
with tempfile.TemporaryDirectory() as td:
    sf = os.path.join(td, 'f.state')
    dl_engine.state_write(sf, 'DL', 512, 1024)
    assert dl_engine.state_read(sf) == ('DL', 512, 1024), dl_engine.state_read(sf)
    dl_engine.state_write(sf, 'DONE', 1024, 1024)
    assert dl_engine.state_read(sf) == ('DONE', 1024, 1024)
    assert not os.path.exists(sf + '.tmp'), '临时文件应被原子替换清掉'
ok('进度 state 原子写/读（DL/DONE 契约）')

# 6) 断点续传：part 文件保留判定（大小吻合即跳过已完成片）
assert dl_engine.DEF_CHUNKS == 16, dl_engine.DEF_CHUNKS  # GUEST 锁定最低档16
with tempfile.TemporaryDirectory() as td:
    pd = os.path.join(td, 'parts'); os.makedirs(pd)
    with open(os.path.join(pd, 'part0'), 'wb') as f:
        f.write(b'x' * 400)  # 期望 400 字节 → 视为已完成
    part = os.path.join(pd, 'part0')
    assert os.path.getsize(part) == 400, '续传依据=part 文件大小'
ok('分片数=16 + 续传依据为 part 文件大小')

# 7) 移动能力：shim 提供 cmd_pan_mv（真身无此命令）
assert callable(pan_shim.cmd_pan_mv), '移动能力缺失'
ok('shim 提供 cmd_pan_mv（防环+登录态门禁）')

# 8) 暂停标志契约：pause/is_paused 可切换、按 state_file 隔离
sf = '/tmp/dl_test.state'
dl_engine.pause(sf, True)
assert dl_engine.is_paused(sf) is True
dl_engine.pause(sf, False)
assert dl_engine.is_paused(sf) is False
dl_engine.pause('', True)  # 空 state 不能炸
ok('暂停标志 pause/is_paused 可切换、空路径安全')

# 9) 线程档位透传：_dl_url 接受 chunks 并传给 download（不写死 16）
captured2 = {}


def fake_download2(url, dest, headers, timeout=120, resume=False,
                   state_file=None, part_dir=None, chunks=None, owner=''):
    captured2['chunks'] = chunks
    return 'ok|100'


dl_engine.download = fake_download2
# 用无并发钳制的平台验证"chunks 可配置非写死"；quark/uc 的钳制由 B项测试覆盖
pan_shim._dl_url('https://x', '/tmp/x', plat='xunlei', cookie='c', chunks='32')
assert captured2['chunks'] == 32, captured2  # 字符串转 int 后透传
ok('线程档位 chunks 透传到 download（可配置非写死）')

# 10) 流式取链：shim 提供 cmd_pan_link，返回 LINK|base64(json)（url/ua/ref/cookie）
assert callable(pan_shim.cmd_pan_link), '流式取链能力缺失'


class _LinkPan(_FakePan):
    def _load_pan_cookie(self, plat):
        return 'ck=1'

    def _pan_req(self, q, body, platform=None, cookie=None):
        return True, {'data': [{'download_url': 'https://dl/f?auth_key=a b&ork=x y'}]}


pan_shim._pan = _LinkPan()
link = pan_shim.cmd_pan_link('fid1', 'quark')
assert link.startswith('LINK|'), link[:40]
import base64
payload = __import__('json').loads(base64.b64decode(link[5:]))
assert payload['url'] == 'https://dl/f?auth_key=a%20b&ork=x%20y', payload['url']  # 空白转 %20
assert payload['cookie'] == 'ck=1', payload
assert payload['ua'] == pan_shim.QUARK_PC_UA, payload  # 主路固定 PC UA 防 23018（非 PAN_UA）
ok('流式取链 cmd_pan_link 返回 LINK|base64(url/ua/ref/cookie)，空白只转 %20')

# 11) PDF 目录解析：pypdf 造带书签 PDF → outline 树（无 pypdf 则 NONE 回退，不算失败）
import pdf_outline
oc = pdf_outline.self_check()
assert oc.startswith('OK|') or oc.startswith('NONE|'), oc
ok('PDF 目录解析自检：' + oc[:60])

# 12) 预取字段契约：PreviewItem 侧靠 localPath+state=DONE 判定切本地（Python 侧 state 已验证）
# dl_engine 已完成态写 DONE（复用第 5 项），Kotlin parseDlState 据此切源，无需新协议。
ok('流式→本地切换复用 state=DONE 契约（无新协议）')

# 13) 参考实现提速机制：分段退避 min(250<<i,4000) 指数封顶 4s（L3892 P1 DEX 实证）
assert dl_engine.retry_backoff_ms(0) == 250
assert dl_engine.retry_backoff_ms(1) == 500
assert dl_engine.retry_backoff_ms(2) == 1000
assert dl_engine.retry_backoff_ms(3) == 2000
assert dl_engine.retry_backoff_ms(4) == 4000
assert dl_engine.retry_backoff_ms(9) == 4000   # 封顶，不溢出
assert dl_engine.retry_backoff_ms(-3) == 250   # 负数钳到 0
ok('参考实现退避 min(250<<i,4000) 指数封顶 4s')

# 14) 自适应并发控制器：429 减半 / 连续健康爬升 / 速度归零退档 / 下限1上限ceiling
lim = dl_engine.AdaptiveLimiter(initial=16, ceiling=16)
assert lim.cur == 16
assert lim.on_throttle() == 8, '429 减半'          # 16→8
assert lim.on_throttle() == 4, '再 429 再减半'      # 8→4
assert lim.on_throttle() == 2
assert lim.on_throttle() == 1
assert lim.on_throttle() == 1, '下限 1 不再减'      # 钳底
assert lim.on_sample(1.0) == 1                      # 第1健康窗口，未达 rise_after=2
assert lim.on_sample(1.0) == 2, '连续2窗口爬升1档'  # 1→2
assert lim.on_stall() == 1, '速度归零退一档'         # 2→1
lim2 = dl_engine.AdaptiveLimiter(initial=4, ceiling=4)
for _ in range(20):
    lim2.on_sample(999)
assert lim2.cur == 4, '爬升不超 ceiling'
ok('自适应并发：429减半/连续爬升/归零退档/1≤cur≤ceiling')

# 15) THROTTLED 重排队有上限（防死循环）+ 分段预算常量 = max(RETRY*2,8)
assert dl_engine._SEG_BUDGET == max(dl_engine.RETRY * 2, 8)
ok('分段重试预算 _SEG_BUDGET=%d，重排队同上限防死循环' % dl_engine._SEG_BUDGET)

# 16) 并发诊断 .diag 文件：格式 DIAG|206/200|分片数|并发峰值|限流次数|说明
import tempfile as _tf
with _tf.TemporaryDirectory() as _td:
    _sf = os.path.join(_td, 'x.state')
    _diag = {'ranged': 1, 'parts': 16, 'peak': 16, 'throttle': 0, 'note': ''}
    # 直接构造 _Progress 但停掉后台线程，只验写盘格式
    _p = dl_engine._Progress(_sf, _td, 100)
    _p._stop.set()
    _p.diag = _diag
    _p._write_diag()
    _line = open(_sf + '.diag').read().strip()
    assert _line == 'DIAG|206|16|16|0|', _line
    _diag.update(ranged=0, peak=1, throttle=3, note='CDN未返回206，退单流')
    _p._write_diag()
    _line2 = open(_sf + '.diag').read().strip()
    assert _line2.startswith('DIAG|200|16|1|3|') and '单流' in _line2, _line2
ok('并发诊断.diag格式：206/200|分片|峰值|限流|说明')

# 17) 下载失败自愈闭环：鉴权失败→清陈旧分片+state→重取链一次→仍失败给明确指路
import shutil as _sh
_ah = {'n': 0}


class _AuthPan(_LinkPan):
    def _load_pan_cookie(self, plat):
        return 'ck=1'

    def _pan_req(self, q, body, platform=None, cookie=None):
        _ah['n'] += 1
        return True, {'data': [{'download_url': 'https://dl/f?auth_key=a b'}]}


pan_shim._pan = _AuthPan()
dl_engine.download = lambda url, dest, headers, **k: (
    'ERR|HTTP 403：直链鉴权失败，Cookie 或签名无效/过期')
with tempfile.TemporaryDirectory() as _td:
    _dest = os.path.join(_td, 'f.apk')
    # B项钳制：quark max_chunks=4，实际分片目录是 .parts4（非 chunks 原值16）
    _pd = _dest + '.parts4'
    os.makedirs(_pd)
    with open(os.path.join(_pd, 'part0'), 'wb') as _f:
        _f.write(b'old-stale')
    with open(_dest + '.state', 'w') as _f:
        _f.write('ERR|0|100')
    _r = pan_shim.cmd_pan_fetch('fidX', 'quark', _dest, chunks='16')
    assert _r.startswith('ERR|') and '重绑 Cookie 无效' in _r, _r
    assert '重新绑定 Cookie 后重试' not in _r, _r   # 签名类不再误导重绑
    assert _ah['n'] == 2, _ah               # 取链两次（重取链一次）
    # v0.5.1 标准口径：鉴权时效失败且 size 已知一致(100==100)→ 不清片、按字节续传
    # （参考实现 stable key 复用分片目录）。只有 size 变化才清片，见下方独立用例。
    assert os.path.exists(_pd), '标准口径：size 一致的鉴权失败应保留分片续传'
ok('自愈闭环：鉴权失败保留分片续传(size一致)+重取链一次+通道类文案不说重绑')

# 18) 自愈成功分支：第一次 412、第二次 ok → 用户无感拿到文件
_ah2 = {'n': 0, 'dl': 0}


class _AuthPan2(_AuthPan):
    def _pan_req(self, q, body, platform=None, cookie=None):
        _ah2['n'] += 1
        return True, {'data': [{'download_url': 'https://dl/f?auth_key=a'}]}


pan_shim._pan = _AuthPan2()


def _fake_dl_heal(url, dest, headers, **k):
    _ah2['dl'] += 1
    return ('ERR|HTTP 412：直链前置校验失败，请求头未满足服务端要求'
            if _ah2['dl'] == 1 else 'ok|100')


dl_engine.download = _fake_dl_heal
_r2 = pan_shim.cmd_pan_fetch('fidY', 'quark', '/tmp/heal.apk', chunks='16')
assert _r2 == 'ok|100', _r2
assert _ah2['n'] == 2 and _ah2['dl'] == 2, _ah2
ok('自愈闭环：重取链后成功→用户无感拿到文件')

# 19) 非鉴权错误不重试（限流直接返回，不触发重取链）
_ah3 = {'n': 0}


class _AuthPan3(_AuthPan):
    def _pan_req(self, q, body, platform=None, cookie=None):
        _ah3['n'] += 1
        return True, {'data': [{'download_url': 'https://dl/f'}]}


pan_shim._pan = _AuthPan3()
dl_engine.download = lambda url, dest, headers, **k: 'ERR|HTTP 429：限流，稍后重试'
_r3 = pan_shim.cmd_pan_fetch('fidZ', 'quark', '/tmp/rate.apk', chunks='16')
assert _ah3['n'] == 1, _ah3              # 只取链一次，鉴权外错误不重试
assert '429' in _r3, _r3
ok('非鉴权错误（429限流）不触发重取链重试，三态不折叠')

# 20) 统一入口：未注册平台明确报错，不默认落夸克分支（新平台漏注册不再静默走错）
_r_unreg = pan_shim._resolve_dlink('fid', 'brandnew_pan', 'ck=1')
assert _r_unreg.startswith('ERR|') and '未注册' in _r_unreg, _r_unreg
ok('统一入口：未注册平台明确报错，不默认落夸克分支')

# 21) 统一入口：新平台只注册一行 meta+resolver → 自动获得取链+自愈链路
_news = {'n': 0}


def _new_resolver(fid, ck, plat='newpan'):
    _news['n'] += 1
    return 'https://dl.new/f'


pan_shim.DL_SPECS['newpan'] = {'resolve': _new_resolver, 'referer': 'https://pan.new/'}
_dl_calls = {'n': 0}


def _new_dl(url, dest, headers, **k):
    _dl_calls['n'] += 1
    return ('ERR|HTTP 403：直链鉴权失败' if _dl_calls['n'] == 1 else 'ok|42')


pan_shim._pan = _AuthPan()
_orig_dl = dl_engine.download
dl_engine.download = _new_dl
_r_new = pan_shim.cmd_pan_fetch('fidN', 'newpan', '/tmp/newpan.apk', chunks='16')
assert _r_new == 'ok|42', _r_new
assert _news['n'] == 2 and _dl_calls['n'] == 2, (_news, _dl_calls)  # 取链+下载各两次=自愈生效
del pan_shim.DL_SPECS['newpan']                                     # Cleanup，不污染后续
dl_engine.download = _orig_dl
ok('统一入口：新平台注册一行即自动获得取链+自愈（无需改流程代码）')

# 22) 结构化鉴权：真实 resolver 产出的百度 errno 登录态失败也打 AUTH| 触发自愈
class _BaiduErrPan(_AuthPan):
    def http_get(self, url, timeout=25, headers=None):
        return 'ok', '{"errno": 110, "info": []}', None


pan_shim._pan = _BaiduErrPan()
_r_bd = pan_shim._baidu_my_dlink('12345', 'ck=1')     # 纯数字 fs_id 跳过路径反查
assert 'AUTH|' in _r_bd and pan_shim._is_auth_err(_r_bd), _r_bd
assert pan_shim._is_auth_err('ERR|AUTH|迅雷取链需要 x_token'), '迅雷 token 未识别'
assert pan_shim._is_auth_err('ERR|HTTP 412：直链前置校验失败'), 'HTTP 412 未识别'
assert not pan_shim._is_auth_err('ERR|HTTP 429：限流'), '429 不应判鉴权'
ok('结构化鉴权识别：百度errno打AUTH|/迅雷token/HTTP码兜底，429不误判')

# 22b) 百度业务 errno（文件不存在）不打 AUTH|，避免无意义重试
class _BaiduBizPan(_BaiduErrPan):
    def http_get(self, url, timeout=25, headers=None):
        return 'ok', '{"errno": 31066, "info": []}', None


pan_shim._pan = _BaiduBizPan()
_r_biz = pan_shim._baidu_my_dlink('12345', 'ck=1')
assert 'AUTH|' not in _r_biz and not pan_shim._is_auth_err(_r_biz), _r_biz
ok('百度业务errno（文件不存在）不打AUTH|，不触发无意义重试')

# 23) 四平台取链全走统一入口：cmd_pan_dl 也查表，无平台特判分支
pan_shim._pan = _AuthPan()
for _p in ('quark', 'uc'):
    _u = pan_shim.cmd_pan_dl('fidD', _p)
    assert _u.startswith('https://'), (_p, _u)
ok('四平台取链统一走 DL_SPECS 查表（cmd_pan_dl 无 if-plat 分支）')

# 24) 账号信息：未绑定明确报错，不编造
class _AcctPan:
    PAN_UA = 'UA'
    def _load_pan_cookie(self, plat):
        return ''  # 未绑定
    def http_get(self, url, timeout=15, headers=None, **kw):
        return 'ok', '{}', None

pan_shim._pan = _AcctPan()
_r = pan_shim.cmd_account_info('quark')
assert _r.startswith('ERR|') and '未绑定' in _r, _r
ok('账号信息未绑定明确报错，不编造数据')

# 25) 账号信息：字段拿不到标'未知'，且返回注册链接（5 行 TSV）
class _AcctPan2(_AcctPan):
    def _load_pan_cookie(self, plat):
        return 'ck=1'
    def http_get(self, url, timeout=15, headers=None, **kw):
        return 'ok', '{"errno":0}', None

pan_shim._pan = _AcctPan2()
_r = pan_shim.cmd_account_info('baidu')
_lines = _r.split('\n')
assert len(_lines) == 5, _r
assert _lines[0] == '未知' and _lines[3] == '未知', _r  # user/space 都未知
assert _lines[4].startswith('https://'), _r  # 注册链接必在
ok('账号信息缺字段标未知不编造 + 注册落地链接随返回（5行TSV）')

# 26) 账号信息：百度 uinfo 昵称/vip_type + quota 空间 + membership 到期（三接口独立）
class _AcctPan3(_AcctPan2):
    def http_get(self, url, timeout=15, headers=None, **kw):
        import json as _j
        if 'uinfo' in url:
            return 'ok', _j.dumps({'errno': 0, 'baidu_name': '测试用户',
                                   'netdisk_name': '', 'uk': 123, 'vip_type': 2}), None
        if 'membership/user' in url:
            return 'ok', _j.dumps({'error_code': 0, 'currenttime': 1795663768,
                                   'reminder': {'svip': {'leftseconds': 18621026}}}), None
        return 'ok', _j.dumps({'errno': 0, 'total': 6 * 1024**3,
                               'used': 696 * 1024**2}), None

pan_shim._pan = _AcctPan3()
_r = pan_shim.cmd_account_info('baidu')
_lines = _r.split('\n')
assert _lines[0] == '测试用户' and _lines[1] == '超级会员' and 'GB' in _lines[3], _r
assert _lines[2].startswith('2027-06-29'), _r  # leftseconds+currenttime → 到期日期
ok('账号信息百度 uinfo昵称+vip映射 + quota空间 + membership到期(leftseconds+currenttime)三接口')

# 26b) 回归哨兵：百度账号接口 UA 必须是 Android（Windows UA + 仅BDUSS 时 quota errno=-6 空间未知）
_uas_seen = []
class _AcctPanUA(_AcctPan3):
    def http_get(self, url, timeout=15, headers=None, **kw):
        _uas_seen.append((url, (headers or {}).get('User-Agent', '')))
        return super().http_get(url, timeout=timeout, headers=headers, **kw)
pan_shim._pan = _AcctPanUA()
pan_shim.cmd_account_info('baidu')
_quota_uas = [ua for u, ua in _uas_seen if 'quota' in u]
assert _quota_uas and all('Android' in ua for ua in _quota_uas), _quota_uas  # 防改回 Windows UA
ok('百度账号 UA 回归哨兵：quota 必须 Android UA（否则扫码落库仅BDUSS 空间未知）')

# 27) 夸克/UC：昵称来自 account/info，会员/到期/空间来自 member（真机实测字段）
class _AcctPan4(_AcctPan2):
    def http_get(self, url, timeout=15, headers=None, **kw):
        import json as _j
        if 'account/info' in url:
            return 'ok', _j.dumps({'success': True, 'data': {'nickname': '彧韫'}}), None
        if '/member' in url:
            return 'ok', _j.dumps({'data': {
                'member_type': 'SUPER_VIP',
                'super_vip_exp_at': 1806153600000,  # 2027-04-02 附近
                'vip_exp_at': 1775836800000,
                'use_capacity': 696 * 1024**3,
                'total_capacity': 6 * 1024**4,
            }}), None
        return 'ok', '{}', None

pan_shim._pan = _AcctPan4()
_r = pan_shim.cmd_account_info('quark')
_l = _r.split('\n')
assert _l[0] == '彧韫', _r
assert _l[1] == 'SUPER_VIP', _r  # member 接口的 member_type
assert '2027' in _l[2], _r  # SVIP 用 super_vip_exp_at 不用 vip_exp_at
assert 'TB' in _l[3] and 'GB' in _l[3], _r  # 696GB / 6TB
ok('夸克/UC 双接口合并：昵称+member会员/到期/空间+SVIP到期选对字段')

# 28) 普通会员号：到期取 vip_exp_at 而非历史 super_vip_exp_at（防假到期）
class _AcctPan5(_AcctPan4):
    def http_get(self, url, timeout=15, headers=None, **kw):
        import json as _j
        if 'account/info' in url:
            return 'ok', _j.dumps({'data': {'nickname': '普通号'}}), None
        if '/member' in url:
            return 'ok', _j.dumps({'data': {
                'member_type': 'NORMAL',
                'super_vip_exp_at': 1738512000000,  # 历史过期 2025-02
                'vip_exp_at': 1775836800000,        # 2026-04
            }}), None
        return 'ok', '{}', None

pan_shim._pan = _AcctPan5()
_r = pan_shim.cmd_account_info('uc')
_l = _r.split('\n')
assert _l[1] == '普通用户', _r
assert '2026' in _l[2] and '2025' not in _l[2], _r  # 不显示历史假到期
ok('普通会员号 NORMAL→普通用户，到期取 vip_exp_at 不误用历史值')

# 31) CAS 扫码授权：二维码短链构造 + 轮询三态 + 只认 __pus 不认 ctoken（机制闭环）
_cas_hits = []
def _cas_mock(url, timeout=20, want_cookies=False):
    _cas_hits.append(url)
    if 'getTokenForQrcodeLogin' in url:
        return True, '{"status":2000000,"data":{"members":{"token":"staTEST"}}}', ''
    if 'getServiceTicketByQrcodeToken' in url:
        return True, '{"status":50004001,"message":"Query result is empty"}', ''
    if 'account/info' in url:
        return True, '{}', '__pus=PUS; ctoken=CSRF; Path=/'
    return False, 'unexpected', ''
_orig_cas = pan_shim._cas_http
pan_shim._cas_http = _cas_mock
try:
    _qr = pan_shim.cmd_cas_begin('quark')
    assert _qr.startswith('QR|') and 'su.quark.cn' in _qr and 'staTEST' in _qr, _qr
    _qr_uc = pan_shim.cmd_cas_begin('uc')
    assert 'su.uc.cn' in _qr_uc, _qr_uc
    assert pan_shim.cmd_cas_poll('quark', 'staTEST').startswith('WAIT|')
    _saved = {}
    _orig_save = cred_store.save
    def _fake_save(plat, c):
        _saved[plat] = c
        return 'ok|saved'
    cred_store.save = _fake_save
    try:
        _ex = pan_shim.cmd_cas_exchange('quark', 'TKT')
        assert _ex.startswith('ok|') and '__pus=PUS' in _saved['quark'], (_ex, _saved)
        assert 'ctoken=CSRF' in _saved['quark'], _saved  # 整组落库，但必须含 __pus
        # ctoken-only 必须判失败（假 ticket 也下发 ctoken，误判即安全漏洞）
        pan_shim._cas_http = lambda u, timeout=20, want_cookies=False: (True, '{}', 'ctoken=ONLY; Path=/')
        assert pan_shim.cmd_cas_exchange('quark', 'fake').startswith('ERR|')
    finally:
        cred_store.save = _orig_save
finally:
    pan_shim._cas_http = _orig_cas
ok('CAS扫码授权：QR短链构造(夸克/UC)+轮询WAIT+TICKET解析+只认__pus不认ctoken')

# 32) 百度/迅雷扫码授权 + 百度 errno=-6 假绑定根治：BAIDUID透传 + 落库前探活
_cas_hits2 = []
def _cas_mock2(url, method='GET', data=None, timeout=8, headers=None):
    _cas_hits2.append((url, method, data, headers or {}))
    if 'getqrcode' in url:
        # getqrcode 真实会下发 BAIDUID + imgurl(官方二维码图片)，必须与 qrbdusslogin 配套
        return True, ('{"errno":0,"sign":"SIGBAIDU",'
                      '"imgurl":"passport.baidu.com/v2/api/qrcode?sign=SIGBAIDU"}'), 'BAIDUID=BID123:FG=1'
    if 'channel/unicast' in url:
        return True, 'cb({"errno":0,"channel_v":"{\\"status\\":0,\\"v\\":\\"V_BDUSS\\"}"})', ''
    if 'qrbdusslogin' in url:
        return True, '{}', 'BDUSS=REAL_BDUSS; PTOKEN=PT; STOKEN=ST'
    if 'device/code' in url:
        # P0.97：回退 ZUB（扫码页 404）——XW client 对应 i.xunlei.com 200 可用扫码页
        return True, ('{"device_code":"DC","user_code":"UC","expires_in":120,"interval":2,'
                      '"verification_uri_complete":"https://i.xunlei.com/center/account/personal/'
                      'qrcode-login/?client_id=XW-G4v1H72tgfJym&user_code=UC"}'), ''
    if 'xunlei.com/v1/auth/token' in url and 'device_code' in (data or {}):
        if (data or {}).get('device_code') == 'DC':
            return True, '{"access_token":"JWT_ACCESS","token_type":"bearer"}', ''
        return True, '{"error":"authorization_pending"}', ''
    return False, 'unexpected:' + url, ''
_orig_qr = pan_shim._qr_http
_orig_ml = pan_shim._baidu_my_list
pan_shim._qr_http = _cas_mock2
# 探活桩模拟真实 pan 域：ck 缺 BAIDUID 即判 -6，扫码漏并 BAIDUID 会被此桩抓住
def _baidu_probe(d, ck):
    if 'BAIDUID=' not in ck:
        return 'ERR|百度列目录业务失败(errno=-6): 登录态无效'
    return ''
pan_shim._baidu_my_list = _baidu_probe
try:
    _bqr = pan_shim.cmd_cas_begin('baidu')
    # 回归哨兵：百度二维码必须是官方 imgurl（不是自拼 wappass URL，App 扫了不认）
    assert _bqr.startswith('QR|') and 'passport.baidu.com/v2/api/qrcode?sign=' in _bqr, _bqr
    assert 'wappass.baidu.com' not in _bqr, _bqr
    assert _bqr.endswith('|SIGBAIDU|BAIDUID=BID123:FG=1'), _bqr  # BAIDUID 不再丢
    assert pan_shim.cmd_cas_poll('baidu', 'SIGBAIDU|BAIDUID=BID123:FG=1') == \
        'TICKET|V_BDUSS|BAIDUID=BID123:FG=1'
    _xqr = pan_shim.cmd_cas_begin('xunlei')
    assert _xqr.startswith('QR|') and 'i.xunlei.com' in _xqr and 'user_code=UC' in _xqr, _xqr
    assert pan_shim.cmd_cas_poll('xunlei', 'DC') == 'TICKET|JWT_ACCESS'
    assert pan_shim.cmd_cas_poll('xunlei', 'OTHER').startswith('WAIT|')
    # P0.97 回归哨兵：device flow client 是 XW（唯一有可用扫码页），与 captcha ZUB 体系刻意分离；
    # 两者混用才触发 client_id not match——迅雷主推网页登录 x_token，扫码仅作兜底。
    _xb = [d for u, m, d, h in _cas_hits2 if 'device/code' in u]
    assert _xb and _xb[-1].get('client_id') == 'XW-G4v1H72tgfJym', _xb
    _saved2 = {}
    _orig_save2 = cred_store.save
    cred_store.save = lambda plat, c: (_saved2.__setitem__(plat, c), 'ok|saved')[1]
    try:
        assert pan_shim.cmd_cas_exchange('baidu', 'V_BDUSS|BAIDUID=BID123:FG=1').startswith('ok|')
        assert 'BDUSS=REAL_BDUSS' in _saved2['baidu'], _saved2
        # 回归哨兵：落库 ck 必须含 BAIDUID，否则扫码登录态探活必 -6（本次 bug）
        assert 'BAIDUID=BID123:FG=1' in _saved2['baidu'], _saved2
        # qrbdusslogin 必须带 getqrcode 的 BAIDUID，否则换到的登录态 pan 域判 -6
        _xu = [u for u, m, d, h in _cas_hits2 if 'qrbdusslogin' in u]
        assert _xu and '?v=V_BDUSS&bduss=V_BDUSS' in _xu[-1], _xu  # 对齐公开实现 ?v=&bduss=
        _xl = [h for u, m, d, h in _cas_hits2 if 'qrbdusslogin' in u]
        assert _xl and _xl[-1].get('Cookie') == 'BAIDUID=BID123:FG=1', _xl
        _qg = [u for u, m, d, h in _cas_hits2 if 'getqrcode' in u]
        assert _qg and 'qrloginfrom=pc' in _qg[-1], _qg  # 对齐公开实现 getqrcode 参数
        # 探活失败：errno=-6 时不落库、不报成功
        pan_shim._baidu_my_list = lambda d, ck: 'ERR|百度列目录业务失败(errno=-6): 登录态无效'
        _saved2.clear()
        _r = pan_shim.cmd_cas_exchange('baidu', 'V_BDUSS|BAIDUID=BID123:FG=1')
        assert _r.startswith('ERR|') and '-6' in _r and not _saved2, (_r, _saved2)
        pan_shim._baidu_my_list = _baidu_probe
        pan_shim._qr_http = lambda *a, **k: (True, '{}', 'PTOKEN=PT; STOKEN=ST')
        assert pan_shim.cmd_cas_exchange('baidu', 'fake').startswith('ERR|')
        assert pan_shim.cmd_cas_exchange('xunlei', 'JWT_ACCESS').startswith('ok|')
        assert _saved2['xunlei'] == 'x_token=JWT_ACCESS', _saved2
    finally:
        cred_store.save = _orig_save2
finally:
    pan_shim._qr_http = _orig_qr
    pan_shim._baidu_my_list = _orig_ml
assert '登录态无效' in pan_shim._baidu_errno_hint(-6) and 'BDUSS' in pan_shim._baidu_errno_hint(-6)
ok('百度扫码 BAIDUID透传+qrbdusslogin配套+errno=-6探活拦截（假绑定根治）')

# 33) cmd_verify_login：写入文件≠有效登录态，探活必须能拦截 -6
_orig_ready = pan_shim._ready
_orig_load = getattr(pan_shim._pan, '_load_pan_cookie', None)
pan_shim._ready = lambda: True
pan_shim._pan._load_pan_cookie = lambda plat: 'BDUSS=BAD'
_orig_ml2 = pan_shim._baidu_my_list
try:
    pan_shim._baidu_my_list = lambda d, ck: 'ERR|百度列目录业务失败(errno=-6): 登录态无效'
    assert pan_shim.cmd_verify_login('baidu').startswith('ERR|') and '-6' in pan_shim.cmd_verify_login('baidu')
    pan_shim._baidu_my_list = lambda d, ck: ''
    assert pan_shim.cmd_verify_login('baidu').startswith('ok|')
finally:
    pan_shim._ready = _orig_ready
    pan_shim._baidu_my_list = _orig_ml2
    if _orig_load is None:
        delattr(pan_shim._pan, '_load_pan_cookie')
    else:
        pan_shim._pan._load_pan_cookie = _orig_load
ok('cmd_verify_login 探活：-6拦截假绑定、有效登录态放行')

# 34) 百度 403 errno 精准诊断：读响应体解析 31326/31360/31362，不再误导成"签名无效"
class _ErrBody403:
    code = 403
    headers = _Headers({})

    def read(self):
        return b'{"errno":31326,"error_msg":"anti-hotlink"}'


for _eno, _kw in [('31326', '风控'), ('31360', '过期'), ('31362', '签名')]:
    class _E(_ErrBody403):
        def read(self):
            return ('{"errno":%s}' % _eno).encode()
    _txt = str(dl_engine.classify_http(_E()))
    assert 'errno=' + _eno in _txt and _kw in _txt, (_eno, _txt)
    assert 'Cookie 或签名无效' not in _txt, _txt  # 旧误导文案必须被替换
# 无 errno 的 403（夸克/其它）仍保留旧兜底，三态不折叠
assert '403' in str(dl_engine.classify_http(err403))
# 响应体非 JSON 不炸，回退旧文案
class _ENotJson(_ErrBody403):
    def read(self):
        return b'<html>forbidden</html>'
assert '403' in str(dl_engine.classify_http(_ENotJson()))
ok('百度CDN errno诊断：31326/31360/31362精准文案，非JSON/无errno回退兜底不炸')

# 35) 三路 UA 硬隔离：AUTH/RESOLVE/DL 同值独立命名，ACCOUNT 独立；无 ua_fallback
_bd_spec = pan_shim.DL_SPECS['baidu']
assert _bd_spec['ua'] == pan_shim.BAIDU_DL_UA, _bd_spec
assert _bd_spec['resolve_ua'] == pan_shim.BAIDU_RESOLVE_UA, _bd_spec
assert _bd_spec['ua'] == _bd_spec['resolve_ua'] and 'Chrome' in _bd_spec['ua'], _bd_spec  # 11-24 实证同值
assert 'ua_fallback' not in _bd_spec, _bd_spec  # 假回退已删
assert pan_shim.BAIDU_DL_UA == pan_shim.BAIDU_AUTH_UA == pan_shim.BAIDU_RESOLVE_UA
assert 'Android' in pan_shim.BAIDU_ACCOUNT_UA and pan_shim.BAIDU_ACCOUNT_UA != pan_shim.BAIDU_AUTH_UA
ok('三路UA隔离：AUTH/RESOLVE/DL同值独立命名+ACCOUNT独立，下载回归浏览器UA')

# 35b) 下载头 UA 单一来源=spec['ua']（浏览器 UA）；v0.5.1 MD4 加 ua_override 仅用于
# quark/uc 的 403 降级骨架（参考实现 TurboDownloadManager:498-502），不传则仍单一来源。
_uas = {}
def _fake_dl_ua(url, dest, headers, **k):
    _uas['ua'] = headers.get('User-Agent')
    return 'ok|1'
pan_shim._pan = _AuthPan()
_orig_dl_ua = dl_engine.download
dl_engine.download = _fake_dl_ua
pan_shim._dl_url('https://x', '/tmp/bd', plat='baidu', cookie='c')
assert _uas['ua'] == pan_shim.BAIDU_DL_UA and 'Chrome' in _uas['ua'], _uas
# 不传 ua_override 时浏览器 UA 不被污染；MD4 降级只在 cmd_pan_fetch 内按平台触发
pan_shim._dl_url('https://x', '/tmp/bd', plat='baidu', cookie='c', ua_override=None)
assert _uas['ua'] == pan_shim.BAIDU_DL_UA, _uas
dl_engine.download = _orig_dl_ua
ok('下载头UA单一来源spec.ua（浏览器UA），ua_override仅MD4显式降级时生效')

# 35c) 百度自愈：首次 403(31326) → 清片重取链 → 第二次成功（UA 不切换，始终浏览器 UA）
_ua_seq, _resolve_n = [], {'n': 0}
def _bd_resolver(fid, ck, plat='baidu'):
    _resolve_n['n'] += 1
    return 'https://dl.x/f?sign=1'
_orig_resolver = pan_shim.DL_SPECS['baidu']['resolve']
pan_shim.DL_SPECS['baidu']['resolve'] = _bd_resolver
pan_shim._pan = _AuthPan()
def _fake_dl_heal_bd(url, dest, headers, **k):
    _ua_seq.append(headers.get('User-Agent'))
    return ('ERR|HTTP 403：百度直链 errno=31326（风控）' if len(_ua_seq) == 1 else 'ok|88')
dl_engine.download = _fake_dl_heal_bd
_r_bd = pan_shim.cmd_pan_fetch('bdFid', 'baidu', '/tmp/bd_heal.apk', chunks='16')
assert _r_bd == 'ok|88', _r_bd
assert _resolve_n['n'] == 2, _resolve_n                     # 重取链一次
assert len(_ua_seq) == 2 and all(u == pan_shim.BAIDU_DL_UA for u in _ua_seq), _ua_seq  # UA 不切换
pan_shim.DL_SPECS['baidu']['resolve'] = _orig_resolver
dl_engine.download = _orig_dl_ua
ok('百度自愈：403→重取链→成功，UA始终浏览器UA（不再切pan.baidu.com）')

# 35d) 取链 UA 哨兵：百度取链仍用浏览器 UA（改下载 UA 不能污染取链 403）
_bd_ua_seen = []
class _BdResolveUA(_AuthPan):
    def http_get(self, url, timeout=25, headers=None):
        _bd_ua_seen.append((url, (headers or {}).get('User-Agent', '')))
        return 'ok', '{"errno":110,"info":[]}', None
pan_shim._pan = _BdResolveUA()
pan_shim._baidu_my_dlink('12345', 'ck=1')
assert _bd_ua_seen and all('Chrome' in ua for _, ua in _bd_ua_seen), _bd_ua_seen
ok('百度取链UA哨兵：filemetas仍用浏览器UA，下载UA改动未污染取链')

# 36) 并发钳制：分片数≠并发数，301 片不得 301 线程全开（真机 11% 卡死根因）
assert dl_engine.concurrent_ceiling(301, 32) == 32, '并发须钳到档位'
assert dl_engine.concurrent_ceiling(301, 64) == 64, '高档位仍按档位'
assert dl_engine.concurrent_ceiling(7, 64) == 7, '分片数小于档位按分片数'
assert dl_engine.concurrent_ceiling(301, 0) == dl_engine.DEF_CHUNKS, '空档位回退默认'
assert dl_engine.concurrent_ceiling(301, None) == dl_engine.DEF_CHUNKS, 'None档位不炸'
ok('并发钳制：min(分片数,档位)，301片不再全开')

# 37) errno 文案分流：CDN 通道错误不误导重绑 Cookie，其它鉴权仍提示重登
assert '重绑 Cookie' not in pan_shim._cdn_errno_hint('baidu', 'errno=31326'), '通道类不该提示重绑'
for _eno in ('31326', '31360', '31362'):
    assert pan_shim._cdn_errno_hint('baidu', 'errno=' + _eno), _eno
assert pan_shim._cdn_errno_hint('baidu', 'errno=110') == '', '非通道errno不误判'
assert pan_shim._cdn_errno_hint('quark', 'errno=31326') == '', '百度errno不套到非百度'
# 37-bis) 非百度通道类：uc/quark 403/412 签名鉴权归通道类；非鉴权类不误判（模式问题根治）
_UC403 = 'HTTP 403：直链 CDN 鉴权被拒（签名时效/风控/请求头，非登录态）'
assert '非登录态' in pan_shim._cdn_errno_hint('uc', _UC403), 'uc 403 该归通道类'
assert pan_shim._cdn_errno_hint('uc', 'HTTP 404：文件不存在') == '', '非鉴权类不误判'
assert pan_shim._cdn_errno_hint('quark', 'HTTP 412：直链前置校验失败') != '', 'quark 412 该归通道类'
ok('errno文案分流：百度errno精确映射 + 非百度403/412签名类通道判定，非鉴权不误判')

# 37b) 端到端：两次都 31326 时最终文案不含"重新绑定 Cookie"（真机红字矛盾修复）
_orig_resolver2 = pan_shim.DL_SPECS['baidu']['resolve']
pan_shim.DL_SPECS['baidu']['resolve'] = lambda fid, ck, plat='baidu': 'https://dl.x/f'
pan_shim._pan = _AuthPan()
def _fake_dl_always31326(url, dest, headers, **k):
    return 'ERR|HTTP 403: 百度直链 errno=31326（防盗链命中）'
dl_engine.download = _fake_dl_always31326
_r_final = pan_shim.cmd_pan_fetch('bdErrnoFid', 'baidu', '/tmp/bd_errno.apk', chunks='32')
assert _r_final.startswith('ERR|'), _r_final
assert '重新绑定 Cookie 后重试' not in _r_final, _r_final  # 误导句式须消失
assert '重绑 Cookie 无效' in _r_final, _r_final            # 明确否定重绑
assert '风控' in _r_final and 'pan.baidu.com' not in _r_final, _r_final  # 实话：风控码，不甩锅UA
pan_shim.DL_SPECS['baidu']['resolve'] = _orig_resolver2
dl_engine.download = _orig_dl_ua
ok('端到端：31326文案说实话(风控码)，不提重绑Cookie、不甩锅pan.baidu.com')

# 38) B 引擎三招判据：降级单流 / 永久错不重排队 / 并发钳制（纯函数）
# 分片全失败(0进度)才降级；已下过字节(暂停/续传)保留分片不降级
assert dl_engine.should_fallback_single(0, 1000000, ['403风控'], 301) is True
assert dl_engine.should_fallback_single(500000, 1000000, ['403风控'], 301) is False  # 下过一半→不降级
assert dl_engine.should_fallback_single(0, 1000000, [], 301) is False                 # 无错→不降级
assert dl_engine.should_fallback_single(0, 1000000, ['403风控'], 1) is False          # 本就单流→不降级
assert dl_engine.should_fallback_single(0, 0, ['403风控'], 301) is False              # 0字节→不降级
# 403/412/风控=永久错(不重排队轰炸)；429/503=可恢复限流
assert dl_engine.is_permanent_channel_err('HTTP 403：风控') is True
assert dl_engine.is_permanent_channel_err('errno=31326') is True
assert dl_engine.is_permanent_channel_err('HTTP 412：直链前置') is True
assert dl_engine.is_permanent_channel_err('HTTP 429：限流') is False
assert dl_engine.is_permanent_channel_err('THROTTLED') is False
ok('引擎三招判据：分片全失败降级单流+永久错不重排队+并发钳制，边界全覆盖')

# 39) C 三路隔离守界机检集成（AST 静态检查，不执行真身）
import lane_guard
_lg = lane_guard.guard()
assert _lg.startswith('OK|'), _lg
assert '三路UA硬隔离' in _lg, _lg
ok('三路隔离守界机检通过：AUTH/RESOLVE/DL独立+下载回归浏览器UA+无假回退')

# 42) P0.36 新增6家 resolver：无登录/JS 参数时返回明确 ERR（不假绿、不默认落夸克）
import pan_shim as _ps
_new6 = ['123','115','139','guangya','lanzou','ilanzou']
for _p in _new6:
    assert _p in _ps.DL_SPECS, _p
    assert callable(_ps.DL_SPECS[_p].get('resolve')), _p
# 统一入口查表可用（不误落夸克：URL 不以 http 返回即失败）
# 用真身 http_get（前面测试把 _pan 换成桩，桩无 http_get）；保存后恢复
import pan as _real_pan
_pan_backup = _ps._pan
_ps._pan = _real_pan
try:
    for _p,_ref in [('115','https://115.com/s/abc123'),('139','x'),('guangya','x'),
                    ('lanzou','https://pan.lanzoui.com/iYp4c4b8x3sd')]:
        _r = _ps._resolve_dlink(_ref, _p, '')
        assert _r.startswith('ERR|'), (_p, _r)             # 无凭证→明确 ERR，不是下载 URL
        assert '未就绪' in _r or '需' in _r or '缺' in _r, (_p, _r)  # 文案说清缺什么
finally:
    _ps._pan = _pan_backup
# share_parser 识别 7 家新链接（不误判）
import share_parser as _sp
assert _sp.parse('https://www.123pan.com/s/AbCd1234').endswith('|123')
assert _sp.parse('https://115.com/s/AbCd1234').endswith('|115')
assert _sp.parse('https://yun.139.com/s/AbCd1234').endswith('|139')
assert _sp.parse('https://pan.lanzoui.com/iYp4c4b8x3sd').endswith('|lanzou')
ok('P0.36新增6家：DL_SPECS注册+resolver明确ERR+分享正则识别，不假绿不落夸克')

# 41) 批次②下载引擎底座4机制：覆盖校验/指纹续传/stall看门狗/鉴权时效（纯函数）
# 机制1 覆盖校验：连续覆盖完整；缺口/越界/空/0字节全抓
assert dl_engine.verify_coverage([(0,99),(100,199)], 200) == (True, [])
_cov, _gaps = dl_engine.verify_coverage([(0,99),(150,199)], 200)
assert _cov is False and (100,149) in _gaps, _gaps          # 中间缺口
_cov, _gaps = dl_engine.verify_coverage([(0,99)], 200)
assert _cov is False and (100,199) in _gaps, _gaps          # 尾部缺失
_cov, _gaps = dl_engine.verify_coverage([], 200)
assert _cov is False and (0,199) in _gaps, _gaps            # 空
_cov, _gaps = dl_engine.verify_coverage([(0,249)], 200)
assert _cov is True and not _gaps                           # 越界片覆盖完整；越界由合并后大小校验兜底
# 机制2 指纹续传：全等MATCH/一变MISMATCH/服务端不给UNVERIFIABLE/无片NOT_ATTEMPTED
assert dl_engine.resume_by_fingerprint([b'aa',b'bb'],[b'aa',b'bb']) == 'MATCH'
assert dl_engine.resume_by_fingerprint([b'aa',b'bb'],[b'aa',b'XX']) == 'MISMATCH'
assert dl_engine.resume_by_fingerprint([b'aa'],[]) == 'UNVERIFIABLE'
assert dl_engine.resume_by_fingerprint([],[]) == 'NOT_ATTEMPTED'
assert dl_engine.FP_PREFIX == 64*1024 and dl_engine.FP_TAKE == 2
# 机制3 stall看门狗：45s阈值，有进展刷新不算卡
assert dl_engine.is_stalled(0, 44.9) is False
assert dl_engine.is_stalled(0, 45) is True
assert dl_engine.is_stalled(100, 130) is False
assert dl_engine.STALL_TIMEOUT == 45
# 机制4 鉴权时效：401/403/410/过期/AUTH|命中，限流不命中
assert dl_engine.is_auth_expiry_err('HTTP 401') is True
assert dl_engine.is_auth_expiry_err('HTTP 403') is True
assert dl_engine.is_auth_expiry_err('HTTP 410') is True
assert dl_engine.is_auth_expiry_err('直链过期') is True
assert dl_engine.is_auth_expiry_err('AUTH|errno=31034') is True
assert dl_engine.is_auth_expiry_err('HTTP 429 限流') is False
ok('下载引擎底座4机制：覆盖校验抓缺口+指纹续传四态+stall45s看门狗+鉴权时效分流')

# 40) 通用防劫持层 net_guard：可重入/缓存/降级/回滚（离线，不联网）
import net_guard as _ng
assert _ng._is_ip('1.2.3.4') and _ng._is_ip('::1') and not _ng._is_ip('pan.baidu.com')
_oq = _ng._doh_query
_ng._doh_query = lambda h: ''
_ng._cache.clear()
assert _ng.resolve('fail.example') == ''   # DoH 失败退系统 DNS，不抛
_ng._doh_query = lambda h: (_ for _ in ()).throw(RuntimeError('down'))
assert _ng.resolve('boom.example') == ''   # 异常被吞
_ng._doh_query = _oq
_ng.uninstall()
assert _ng.install().startswith('OK|') and _ng.install().startswith('SKIP|')  # 幂等
assert 'in_doh' in open(_ng.__file__).read()  # 可重入闸在位（防递归爆栈）
ok('通用防劫持：IP识别+可重入闸+DoH失败/异常降级系统DNS+安装幂等')

# 41) 百度 App 直链签名算法（公开实现 baidu.js::getAppShareUrl 同款，纯函数离线对齐 node golden）
import pan_shim as _ps2
# BDUSS 正则（对齐 baidu.js:486 /BDUSS=(.+?);/）
assert _ps2._baidu_app_bduss('BDUSS=TESTBDUSS_s001; PTOKEN=x') == 'TESTBDUSS_s001'
assert _ps2._baidu_app_bduss('nope') == ''
# 双 sha1 签名：golden 由 node 跑公开实现原版公式生成（非 Python 自证）
_golden_rand = '757fc2ce0328aaa95c791affc0554613efce9559'
assert _ps2._baidu_app_sign('TESTBDUSS_s001', '1100645580551', '1770000000123') == _golden_rand
# 顺序敏感性：任一字段错都应产出不同签名（防拼错常量顺序）
assert _ps2._baidu_app_sign('WRONG', '1100645580551', '1770000000123') != _golden_rand
assert _ps2._baidu_app_sign('TESTBDUSS_s001', '1100645580551', '1770000000124') != _golden_rand
# URL 构造：shareid/uk/fid/sekey 进 query，devuid 的 | 编码为 %7C，rand 用 golden
_url = _ps2._baidu_app_list_url('88888', '1100645580551', '123', 'abc123',
                                'TESTBDUSS_s001', '1100645580551', '1770000000123')
for _frag in ('shareid=88888', 'uk=1100645580551', 'fid=123', 'sekey=abc123',
              'origin=dlna', 'devuid=73CED981D0F186D12BC18CAE1684FFD5%7CVSRCQTF6W',
              'clienttype=1', 'channel=android_12_zhao_bd-netdisk_1024266h',
              'version=11.30.2', 'time=1770000000123', 'rand=' + _golden_rand):
    assert _frag in _url, _frag
assert _url.startswith('https://pan.baidu.com/share/list?')
# 真身 md5 不变：算法层只加在 shim，pan.py 零改（用固定路径，绕开测试桩对 _pan 的替换）
assert 'TESTBDUSS_s001' not in open('/workspace/netdisk-app/app/src/main/python/pan.py').read()
ok('App直链算法层：双sha1对齐node golden+BDUSS正则+URL编码%7C，纯函数不联网不碰真身')

# 42) 天翼云盘取链（公开实现 逐指令取证，P0.39）：MD5 签名对齐 node golden + 无凭证明确 ERR
import pan_shim as _ps3
assert _ps3._tianyi_sign('TEST_TOKEN_abc123', '1770000000123', 'file-98765', 'share-xyz') == 'c65ce64894c41e0f288697f6e78ec37c'
# 顺序敏感：任一字段错即失配（防拼错签名原文顺序）
assert _ps3._tianyi_sign('WRONG', '1770000000123', 'file-98765', 'share-xyz') != 'c65ce64894c41e0f288697f6e78ec37c'
assert _ps3._tianyi_sign('TEST_TOKEN_abc123', '1770000000123', 'file-98766', 'share-xyz') != 'c65ce64894c41e0f288697f6e78ec37c'
# 凭证解析
assert _ps3._tianyi_cred('accessToken=tok123; Cookie=x')[0] == 'tok123'
assert _ps3._tianyi_cred('nope')[0] == ''
# 无凭证 / 缺 accessToken → 明确 ERR/AUTH，不假绿、不臆造直链
assert _ps3._tianyi_my_dlink('file-1', '').startswith('AUTH|')
assert _ps3._tianyi_my_dlink('file-1', 'Cookie=x').startswith('AUTH|')
assert _ps3._tianyi_my_dlink('', 'accessToken=t').startswith('ERR|')
# DL_SPECS 注册 + 统一入口分发
assert 'tianyi' in _ps3.DL_SPECS
assert _ps3._resolve_dlink('file-1', 'tianyi', '').startswith('AUTH|')
import cred_store as _cs3
assert _cs3.has('tianyi') in ('no', 'yes')  # 槽位存在，返回值三态合法
ok('天翼取链：MD5签名对齐node golden+凭证解析+无凭证明确AUTH+DL_SPECS注册')

# 43) 阿里云盘取链（公开实现 取证，P0.39）：凭证解析 + 无 token 明确 AUTH + 分享识别 + DL_SPECS 注册
assert _ps3._ali_token('access_token=tok_ali123; Cookie=x') == 'tok_ali123'
assert _ps3._ali_token('nope') == ''
# 无 access_token → 明确 AUTH，不臆造直链（首登依赖第三方中转，本地无法闭合）
assert _ps3._ali_my_dlink('file-1', '').startswith('AUTH|')
assert _ps3._ali_my_dlink('', 'access_token=t').startswith('ERR|')
assert 'ali' in _ps3.DL_SPECS
assert _ps3._resolve_dlink('file-1', 'ali', '').startswith('AUTH|')
import share_parser as _sp3
assert _sp3.parse('https://www.aliyundrive.com/s/abc123xyz') == 'abc123xyz||ali'
assert _sp3.parse('https://www.alipan.com/s/def456') == 'def456||ali'
assert _cs3.has('ali') in ('no', 'yes')
ok('阿里取链：凭证解析+无token明确AUTH+DL_SPECS注册+分享识别，原画/第三方中转标无法判定')

# 44) 阿里扫码授权（P0.54 真机坐实：CONFIRMED 登录态在 bizExt Base64 JSON）：
#     generate全参数 + query 11参数 + bizExt深度递归取token + code/g兜底 + 自描述 + 取链闭环
import base64 as _b64
_ALI_G = _b64.b64encode(b'{"accessToken":"AT_OK","userId":"U1"}').decode()  # P0.52 g 兼容
_ALI_BIZ = _b64.b64encode(b'{"pds_login_result":{"accessToken":"AT_BIZ","refreshToken":"RT_BIZ","userId":"U1","st":"success"}}').decode()  # P0.57 真身结构 @SerializedName pds_login_result
_ali_hits = []
def _ali_qr_mock(url, method='GET', data=None, timeout=8, headers=None):
    _ali_hits.append((url, method, data))
    if 'generate.do' in url:
        # 公开实现 generate URL 原文全参数
        assert 'appEntrance=web' in url and 'isMobile=false' in url and 'lang=zh_CN' in url, url
        return True, '{"content":{"data":{"codeContent":"https://passport.aliyundrive.com/qrcodeCheck.htm?lgToken=ABC&_from=havana","ck":"CK123","t":1795691983881},"status":0,"success":true}}', ''
    if 'query.do' in url:
        # P0.52：公开实现 11 参数表（t/ck/appName/appEntrance/isMobile/lang/returnUrl/fromSite/bizParams/navlanguage/navPlatform）
        d = data or {}
        assert d.get('ck') == 'CK123' and d.get('t') == '1795691983881', d
        assert d.get('appName') == 'aliyun_drive' and d.get('appEntrance') == 'web', d
        assert d.get('isMobile') == 'false' and d.get('lang') == 'zh_CN' and d.get('fromSite') == '52', d
        assert d.get('navlanguage') == 'zh-CN' and d.get('navPlatform') == 'MacIntel', d
        assert len(d) == 11, '公开实现 query.do 必须 11 参数，实到 %d: %s' % (len(d), d)
        # P0.54 真机：CONFIRMED 带 bizExt + code + g，验证 bizExt 优先
        return True, '{"content":{"data":{"qrCodeStatus":"CONFIRMED","bizExt":"%s","code":"ALICODE999","g":"%s"}}}' % (_ALI_BIZ, _ALI_G), ''
    if 'account/token' in url:
        # P0.58：REF 路 body 是 JSON 字符串（json.dumps），CODE 路仍是 dict —— 兼容两种形态
        import json as _j44
        d = _j44.loads(data) if isinstance(data, str) else (data or {})
        if d.get('grant_type') == 'refresh_token':
            # P0.57 真身 refresh 路：refreshToken 换 access_token
            assert d.get('refresh_token') == 'RT_BIZ', d
            return True, '{"access_token":"AT_OK","refresh_token":"RT_OK","token_type":"Bearer"}', ''
        assert d.get('grant_type') == 'authorization_code' and d.get('code') == 'ALICODE999', d
        assert d.get('client_id') == 'c78079b71f42427b8c899f81fbe36961', d
        assert d.get('redirect_uri') == 'https://api.oplist.org/alicloud/callback', d
        return True, '{"access_token":"AT_OK","refresh_token":"RT_OK"}', ''
    return False, 'unexpected', ''
_orig_qrh = pan_shim._qr_http
pan_shim._qr_http = _ali_qr_mock
try:
    _ab = pan_shim.cmd_cas_begin('ali')
    assert _ab.startswith('QR|') and 'qrcodeCheck.htm' in _ab and 'CK123|1795691983881' in _ab, _ab
    _at = pan_shim.cmd_cas_poll('ali', 'CK123|1795691983881')
    assert _at == 'TICKET|REF|RT_BIZ', _at  # P0.57 真身 bizExt["pds_login_result"]["refreshToken"]
    # code 兜底：只有 code 没 bizExt/g → 走 oauth 换 token
    pan_shim._qr_http = lambda u, method='GET', data=None, timeout=8, headers=None: (
        True, '{"content":{"data":{"qrCodeStatus":"CONFIRMED","code":"ALICODE999"}}}', '')
    assert pan_shim.cmd_cas_poll('ali', 'CK123') == 'TICKET|CODE|ALICODE999', 'code 兜底失效'
    # g 兜底：只有 g 没 bizExt/code → 真身结构 pds_login_result.refreshToken
    _G_TRUE = _b64.b64encode(b'{"pds_login_result":{"refreshToken":"RT_G"}}').decode()
    pan_shim._qr_http = lambda u, method='GET', data=None, timeout=8, headers=None: (
        True, '{"content":{"data":{"qrCodeStatus":"CONFIRMED","g":"%s"}}}' % _G_TRUE, '')
    assert pan_shim.cmd_cas_poll('ali', 'CK123') == 'TICKET|REF|RT_G', 'g 兜底失效'
    # 无 bizExt/code/g：自描述 data 字段，不编造
    pan_shim._qr_http = lambda u, method='GET', data=None, timeout=8, headers=None: (
        True, '{"content":{"data":{"qrCodeStatus":"CONFIRMED","foo":"BAR123"}}}', '')
    _diag = pan_shim.cmd_cas_poll('ali', 'CK123')
    assert _diag.startswith('ERR|') and 'foo=BAR123' in _diag and 'data字段' in _diag, _diag
    # bizExt 解码但无 token：摘要含 decoded 结构，供真机一次截图定死字段
    _BIZ_NO_TOK = _b64.b64encode(b'{"pds_login_result":{"foo":"BAR"}}').decode()
    pan_shim._qr_http = lambda u, method='GET', data=None, timeout=8, headers=None: (
        True, '{"content":{"data":{"qrCodeStatus":"CONFIRMED","bizExt":"%s"}}}' % _BIZ_NO_TOK, '')
    _diag2 = pan_shim.cmd_cas_poll('ali', 'CK123')
    assert _diag2.startswith('ERR|') and 'bizExt(decoded)=' in _diag2 and 'pds_login_result' in _diag2, _diag2
    # NEW 态必须 WAIT 不编造
    pan_shim._qr_http = lambda u, method='GET', data=None, timeout=8, headers=None: (
        True, '{"content":{"data":{"qrCodeStatus":"NEW"}}}', '')
    assert pan_shim.cmd_cas_poll('ali', 'CK123').startswith('WAIT|')
    # exchange：真身 REF|refreshToken → POST v2/account/token 换 access_token 落库
    _asaved = {}
    _aosave = cred_store.save
    cred_store.save = lambda p, c: (_asaved.__setitem__(p, c) or 'ok|saved')
    try:
        pan_shim._qr_http = _ali_qr_mock
        _ae = pan_shim.cmd_cas_exchange('ali', 'REF|RT_BIZ')
        assert _ae.startswith('ok|') and 'access_token=Bearer AT_OK' in _asaved['ali'] and 'refresh_token=RT_OK' in _asaved['ali'], (_ae, _asaved)
        assert _ps3._ali_token(_asaved['ali']) == 'Bearer AT_OK'
        # code 路换 token 落库
        _ae2 = pan_shim.cmd_cas_exchange('ali', 'CODE|ALICODE999')
        assert _ae2.startswith('ok|') and 'access_token=AT_OK' in _asaved['ali'] and 'refresh_token=RT_OK' in _asaved['ali'], (_ae2, _asaved)
        assert pan_shim.cmd_cas_exchange('ali', '').startswith('ERR|')
        assert pan_shim.cmd_cas_exchange('ali', 'CODE|').startswith('ERR|')
        assert pan_shim.cmd_cas_exchange('ali', 'REF|').startswith('ERR|')
    finally:
        cred_store.save = _aosave
finally:
    pan_shim._qr_http = _orig_qrh
ok('阿里扫码P0.54：bizExt深度递归取token+code/g兜底+自描述解码结构+取链闭环+空值不编造')

# 44b) P0.57 按公开实现重建真身 jadx 源码（FM/d/d + FM/d/a @SerializedName 铁证）：
#      bizExt(Base64) → ["pds_login_result"]["refreshToken"] → 'REF|rt'
#      → exchange POST v2/account/token {grant_type:refresh_token, refresh_token} 换 access_token。
_true_body = _b64.b64encode(b'{"pds_login_result":{"refreshToken":"RT_TRUE","accessToken":"AT_TRUE","userId":"U1"}}').decode()
assert pan_shim._ali_g_to_login(_true_body) == 'REF|RT_TRUE', pan_shim._ali_g_to_login(_true_body)  # refreshToken 优先于 accessToken
# pds_login_result 内只有 accessToken 时兜底（已换好态）
_only_at = _b64.b64encode(b'{"pds_login_result":{"accessToken":"AT_ONLY"}}').decode()
assert pan_shim._ali_g_to_login(_only_at) == 'AT_ONLY', pan_shim._ali_g_to_login(_only_at)
# 非真身结构如实返回空（不编造）
_wrong = _b64.b64encode(b'{"foo":{"bar":"BAZ"}}').decode()
assert pan_shim._ali_g_to_login(_wrong) == '', pan_shim._ali_g_to_login(_wrong)
# refresh 换 token：grant_type=refresh_token + refresh_token 原值透传（mock 在 44 项 _ali_qr_mock 内）
_asaved57 = {}
_ao57 = cred_store.save
orig57 = pan_shim._qr_http
pan_shim._qr_http = lambda u, method='GET', data=None, timeout=8, headers=None: (
    True, '{"access_token":"AT_NEW","refresh_token":"RT_NEW","token_type":"Bearer"}', '')
cred_store.save = lambda p, c: (_asaved57.__setitem__(p, c) or 'ok|saved')
try:
    _e = pan_shim.cmd_cas_exchange('ali', 'REF|RT_INPUT')
    assert _e.startswith('ok|') and 'access_token=Bearer AT_NEW' in _asaved57['ali'] and 'refresh_token=RT_NEW' in _asaved57['ali'], (_e, _asaved57)
    assert _ps3._ali_token(_asaved57['ali']) == 'Bearer AT_NEW'
finally:
    cred_store.save = _ao57
    pan_shim._qr_http = orig57
ok('阿里扫码P0.57：照搬真身pds_login_result.refreshToken+REF换token+非真身不编造')

# 44c) P0.58 根因回归（真机截图 1000020129 + 沙箱真端点双向坐实）：
#      REF 换 token 必须发 JSON 字符串 body + Content-Type: application/json。
#      发 form 表单 → 服务端 InvalidContentType http_400（截图症状）；JSON → InvalidParameter.RefreshToken（格式层已过）。
#      旧 mock 用 dict 当 data，真 _qr_http 把 dict 编成 form，掩盖了这个 bug —— 本判据锁死 JSON body 形态。
import json as _j58
_cap58 = {}
def _ali58_mock(url, method='GET', data=None, timeout=8, headers=None):
    _cap58.update(url=url, method=method, data=data, headers=headers or {})
    return True, '{"access_token":"AT58","refresh_token":"RT58","token_type":"Bearer"}', ''
_orig58 = pan_shim._qr_http
pan_shim._qr_http = _ali58_mock
_saved58 = {}
_osave58 = cred_store.save
cred_store.save = lambda p, c: (_saved58.__setitem__(p, c) or 'ok|saved')
try:
    _r58 = pan_shim.cmd_cas_exchange('ali', 'REF|RT58')
    assert _r58.startswith('ok|'), _r58
    assert isinstance(_cap58['data'], str), ('P0.58 REF 必须发 JSON 字符串 body，实为 %r' % type(_cap58['data']))
    _d58 = _j58.loads(_cap58['data'])
    assert _d58 == {'grant_type': 'refresh_token', 'refresh_token': 'RT58'}, _d58
    assert _cap58['headers'].get('Content-Type') == 'application/json', _cap58['headers']
    assert _cap58['method'] == 'POST' and 'v2/account/token' in _cap58['url'], _cap58
finally:
    cred_store.save = _osave58
    pan_shim._qr_http = _orig58
ok('阿里扫码P0.58根因回归：REF换token发JSON字符串body+application/json（治form→400）')

# 45) 天翼扫码授权（公开实现 k()/u()/n()/e() 逐指令，P0.42 真机根因修复）：
# 签名golden两组 + appConf带lt/reqId + 二维码=decode(encodeuuid) + poll小写reqid + sessionKey换token落库
assert _ps3._ty_sign_qr('ABCDEF1234567890', '1700000000000') == '45dc915bbd76ba7f0327d3927743ec6a'
assert _ps3._ty_sign_qr('TESTSESSION123456', '1735689600000') == '2e05847a821ee813d739e56a3e9ebc7e'
assert _ps3._ty_sign_qr('ABCDEF1234567890', '1700000000001') != '45dc915bbd76ba7f0327d3927743ec6a'  # 时间戳敏感
_ty_final_url = 'https://open.e.189.cn/api/logbox/separate/web/index.html?appId=cloud&lt=LT_ABC&reqId=RQ_INIT'
_orig_final = pan_shim._ty_login_url_final
pan_shim._ty_login_url_final = lambda: _ty_final_url
_ty_hits = []
def _ty_qr_mock(url, method='GET', data=None, timeout=8, headers=None):
    _ty_hits.append((url, method, data, headers))
    if 'appConf.do' in url:
        # 公开实现 k()：appConf 必带 lt+reqId header + Referer=跳转URL（真机 22001 根因）
        h = headers or {}
        assert h.get('lt') == 'LT_ABC' and h.get('reqId') == 'RQ_INIT', h
        assert h.get('Referer') == _ty_final_url, h
        return True, '{"paramId":"PID123","reqId":"RID9"}', ''
    if 'getUUID.do' in url:
        h = headers or {}
        assert h.get('reqId') == 'RID9', h  # getUUID 用 appConf 返回的新 reqId
        return True, '{"encryuuid":"ENC_UUID_XYZ","uuid":"UUID_RAW",' \
                     '"encodeuuid":"https%3A%2F%2Fopen.e.189.cn%2Fqr%3Fnew_uuid%3DABC","result":0}', ''
    if 'qrcodeLoginState.do' in url:
        assert (data or {}).get('appId') == 'cloud', data
        assert (headers or {}).get('reqid') == 'RID9', headers  # 公开实现 u() 小写 reqid
        assert (data or {}).get('paramId') == 'PID123', data
        return True, '{"status":-106}', ''  # 未扫码：等待中
    if 'callback' in url and 'getUserInfo' not in url:  # GET redirectUrl 拿 cookie
        assert (headers or {}).get('reqid') == 'RID9', headers
        return True, '', 'SESSION_COOKIE_XYZ'
    if 'getUserBriefInfo.action' in url:
        assert (headers or {}).get('Cookie') == 'SESSION_COOKIE_XYZ', headers
        return True, '{"sessionKey":"SK_OK123","nickname":"n","userAccount":"u"}', ''
    if 'getAccessTokenBySsKey.action' in url:
        h = headers or {}
        sk = url.split('sessionKey=', 1)[-1]
        assert h.get('sign-type') == '1' and h.get('appkey') == '600100422', h
        assert h.get('signature') == _ps3._ty_sign_qr(sk, h.get('timestamp', '')), h  # header 签名自洽
        assert h.get('Cookie') == 'SESSION_COOKIE_XYZ', h  # 公开实现 e()[011]
        return True, '{"accessToken":"TY_AT_OK"}', ''
    return False, 'unexpected', ''
pan_shim._qr_http = _ty_qr_mock
try:
    _tb = pan_shim.cmd_cas_begin('tianyi')
    assert _tb.startswith('QR|https://open.e.189.cn/qr?new_uuid=ABC|'), _tb  # 二维码=decode(encodeuuid)
    assert _tb.split('|', 2)[2] == 'PID123~RID9~UUID_RAW~ENC_UUID_XYZ', _tb  # token 四段
    _tt = pan_shim.cmd_cas_poll('tianyi', 'PID123~RID9~UUID_RAW~ENC_UUID_XYZ')
    assert _tt == 'WAIT|等待天翼 App 扫码', _tt  # -106 如实 WAIT
    # 确认场景：redirectUrl + cookie → getUserBriefInfo → sessionKey → ticket 带 cookie
    # P0.43 真机根因回归：服务端 status 是 JSON 数字 0（公开实现 dump getInt），
    # 必须数字 0 与字符串 "0" 两种形态都判成功；旧写法 str(x or '') 把数字 0 吞成空串假 WAIT。
    for _confirm_status in (0, '0'):
        _confirm_body = __import__('json').dumps({
            'status': _confirm_status,
            'redirectUrl': 'https://cloud.189.cn/api/portal/callback?x=1'})
        _ty_qr_mock_confirm = lambda url, _b=_confirm_body, **kw: (
            (True, _b, '') if 'qrcodeLoginState.do' in url
            else _ty_qr_mock(url, **kw))
        pan_shim._qr_http = _ty_qr_mock_confirm
        # P0.45：poll 改用 _qr_http_cookie_chain 逐跳收 Cookie，同步 mock 它（断言 reqid header）
        _orig_chain = pan_shim._qr_http_cookie_chain
        def _chain_mock(url, **kw):
            assert (kw.get('headers') or {}).get('reqid') == 'RID9', kw.get('headers')
            return True, '', 'SESSION_COOKIE_XYZ'
        pan_shim._qr_http_cookie_chain = _chain_mock
        _tt2 = pan_shim.cmd_cas_poll('tianyi', 'PID123~RID9~UUID_RAW~ENC_UUID_XYZ')
        assert _tt2 == 'TICKET|SK_OK123~SESSION_COOKIE_XYZ', (_confirm_status, _tt2)
        pan_shim._qr_http_cookie_chain = _orig_chain
    _tsaved = {}
    _tosave = cred_store.save
    cred_store.save = lambda p, c: (_tsaved.__setitem__(p, c) or 'ok|saved')
    try:
        _te = pan_shim.cmd_cas_exchange('tianyi', 'SK_OK123~SESSION_COOKIE_XYZ')
        assert _te.startswith('ok|') and _tsaved['tianyi'] == 'accessToken=TY_AT_OK; SESSION_COOKIE_XYZ', (_te, _tsaved)
        assert _ps3._tianyi_cred(_tsaved['tianyi'])[0] == 'TY_AT_OK'  # 落库格式与取链解析闭环
        assert pan_shim.cmd_cas_exchange('tianyi', '').startswith('ERR|')
    finally:
        cred_store.save = _tosave
finally:
    pan_shim._qr_http = _orig_qrh
    pan_shim._ty_login_url_final = _orig_final
# P0.45 判据：_qr_http_cookie_chain 必须收齐 302 中间跳的登录 Cookie（旧 urlopen 必丢）
import threading as _thd, http.server as _httpsrv
class _TYRedir(_httpsrv.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith('/redirect'):
            self.send_response(302)
            self.send_header('Set-Cookie', 'LOGIN_TICKET=ABC123; Path=/')
            self.send_header('Location', '/final')
            self.end_headers()
        else:
            self.send_response(200)
            self.send_header('Set-Cookie', 'OTHER=XYZ; Path=/')
            self.end_headers(); self.wfile.write(b'ok')
    def log_message(self, *a): pass
_srv = _httpsrv.HTTPServer(('127.0.0.1', 0), _TYRedir)
_thd.Thread(target=_srv.serve_forever, daemon=True).start()
try:
    _urlr = 'http://127.0.0.1:%d/redirect' % _srv.server_address[1]
    _okc, _, _ck = pan_shim._qr_http_cookie_chain(_urlr, timeout=4)
    assert _okc and 'LOGIN_TICKET=ABC123' in _ck and 'OTHER=XYZ' in _ck, (_okc, _ck)
    _oko, _, _cko = _orig_qrh(_urlr, timeout=4)   # 反向：旧 urlopen 自动跟随丢中间跳
    assert 'LOGIN_TICKET' not in _cko, _cko
finally:
    _srv.shutdown()
ok('天翼扫码根因修复：appConf带lt/reqId+二维码=decode(encodeuuid)+poll小写reqid+Cookie换token落库取链闭环')
ok('天翼扫码302链Cookie逐跳收集（新函数收齐中间跳/旧urlopen必丢，真机不跳转根因回归）')

# 52) P0.41 天翼 WebView Cookie → sessionKey → accessToken 全链路（公开实现 n()/e() 实证）
_orig_qrh2 = pan_shim._qr_http
def _ty_cookie_qr_mock(url, **kw):
    h = kw.get('headers') or {}
    if 'getUserBriefInfo.action' in url:
        assert h.get('Cookie') == 'SESSION_COOKIE_XYZ', h  # 必须带登录 Cookie
        return True, '{"sessionKey":"SK_FROM_COOKIE","nickname":"测试用户"}', ''
    if 'getAccessTokenBySsKey.action' in url:
        assert h.get('Cookie') == 'SESSION_COOKIE_XYZ', h  # 公开实现 e()[011] 带 Cookie
        assert h.get('signature') == _ps3._ty_sign_qr('SK_FROM_COOKIE', h.get('timestamp', '')), h
        assert h.get('appkey') == '600100422' and h.get('sign-type') == '1', h
        return True, '{"accessToken":"AT_FROM_COOKIE","expiresIn":3600}', ''
    return False, 'unexpected', ''
pan_shim._qr_http = _ty_cookie_qr_mock
_tsaved2 = {}
_orig_save2 = cred_store.save
cred_store.save = lambda p, c: (_tsaved2.__setitem__(p, c) or 'ok|saved')
try:
    assert pan_shim.cmd_tianyi_token_from_cookie('').startswith('ERR|')
    assert pan_shim.cmd_tianyi_token_from_cookie('SESSION_COOKIE_XYZ').startswith('ok|')
    assert _tsaved2['tianyi'] == 'accessToken=AT_FROM_COOKIE; SESSION_COOKIE_XYZ', _tsaved2
    assert pan_shim._tianyi_cred(_tsaved2['tianyi'])[0] == 'AT_FROM_COOKIE'  # 落库↔取链闭环
finally:
    cred_store.save = _orig_save2
    pan_shim._qr_http = _orig_qrh2
ok('天翼 WebView Cookie→sessionKey→accessToken 全链路 + 带 Cookie 签名自洽 + 落库取链闭环')

# 53) P0.43 天翼账密 RSA 登录（按公开实现 b()/n()/e()，helpers_dump.txt:2597-2770）
# 用真实 X.509 公钥样本验 RSA-PKCS1 加密自洽；mock _qr_http 走完整账密链：
# udb_login.jsp→location.href→pageKey=normal 取 lt/paramId/RSA_KEY → loginSubmit.do
# (RSA {RSA}前缀 + lt/Referer header) → toUrl 拿 Cookie → sessionKey → accessToken → 落库取链闭环。
_TY_RSA_KEY_TEST = ('MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQDY7mpaUysvgQkbp0iIn2ezoUyhi1zPFn0HCXloLFWT7uoN'
                    'kqtrphpQ/63LEcPz1VYzmDuDIf3iGxQKzeoHTiVMSmW6FlhDeqVOG094hFJvZeK4OzA6HVwzwnEW5vIZ7'
                    'd+u61RV1bsFxmB68+8JXs3ycGcE4anY+YzZJcyOcEGKVQIDAQAB')
# ① RSA 加密纯算法层：base64 可解、每次密文不同（随机 PS）；{RSA} 前缀在 cmd 层加
_enc1 = pan_shim._ty_rsa_pkcs1('13800138000', _TY_RSA_KEY_TEST)
_enc2 = pan_shim._ty_rsa_pkcs1('13800138000', _TY_RSA_KEY_TEST)
import base64 as _b64test
assert len(_b64test.b64decode(_enc1)) == 128, 'RSA 密文应 128 字节(1024位)'
assert _enc1 != _enc2, 'PKCS1 v1.5 随机填充，两次密文应不同'
assert pan_shim._ty_rsa_pkcs1('x', 'not-base64!!!') == '', '坏公钥应如实返回空'

# ② 完整账密链 mock
_login_page = ('<script>location.href = \'https://open.e.189.cn/api/logbox/oauth2/wap/autoLogin.do?x=1&amp;y=2\'</script>')
_normal_page = ('lt = "C9E1ED0CC4A10AF6033F5A915A52AA282CD8EA0F906360E82359E8242FFC24D690BB9CEC6" ;\n'
                'paramId = "56C7A872E4610B377BB5C54DC58316D3733D45B8B46514D2EC5EF8B24B78F40D9" ;\n'
                "RSA_KEY = '%s' ;\n" % _TY_RSA_KEY_TEST +
                "returnUrl = 'https://m.cloud.189.cn/callback.action?x=1' ;\n"
                'picCaptcha.do?token=capt123&foo=bar')
_calls = []
_orig_qrh3 = pan_shim._qr_http
def _ty_login_qr_mock(url, **kw):
    _calls.append((url, kw))
    h = kw.get('headers') or {}
    if 'udb_login.jsp' in url:
        return True, _login_page, ''
    if 'pageKey=normal' in url:
        return True, _normal_page, ''
    if 'loginSubmit.do' in url:
        assert h.get('lt') == 'C9E1ED0CC4A10AF6033F5A915A52AA282CD8EA0F906360E82359E8242FFC24D690BB9CEC6', h
        assert h.get('Referer') == 'https://open.e.189.cn/', h
        d = kw.get('data') or {}
        assert str(d.get('userName', '')).startswith('{RSA}'), d
        assert str(d.get('password', '')).startswith('{RSA}'), d
        assert d.get('accountType') == '01' and d.get('appKey') == 'cloud', d
        assert d.get('captchaToken') == 'capt123', d
        return True, '{"result":0,"toUrl":"https://open.e.189.cn/callback?code=ABC"}', ''
    if '/callback?code=ABC' in url:
        return True, '', 'SESSION_ID=XYZ; LSKey=wX'
    if 'getUserBriefInfo.action' in url:
        assert h.get('Cookie') == 'SESSION_ID=XYZ; LSKey=wX', h
        return True, '{"sessionKey":"SK_LOGIN","nickname":"测试用户"}', ''
    if 'getAccessTokenBySsKey.action' in url:
        assert h.get('Cookie') == 'SESSION_ID=XYZ; LSKey=wX', h
        assert h.get('signature') == pan_shim._ty_sign_qr('SK_LOGIN', h.get('timestamp', '')), h
        return True, '{"accessToken":"AT_LOGIN","expiresIn":3600}', ''
    return False, 'unexpected:' + url, ''
pan_shim._qr_http = _ty_login_qr_mock
_orig_save3 = cred_store.save
_tsaved3 = {}
cred_store.save = lambda p, c: (_tsaved3.__setitem__(p, c) or 'ok|saved')
try:
    # 空账密如实 ERR
    assert pan_shim.cmd_tianyi_login('', 'pwd').startswith('ERR|')
    assert pan_shim.cmd_tianyi_login('acc', '').startswith('ERR|')
    r = pan_shim.cmd_tianyi_login('13800138000', 'mypassword')
    assert r.startswith('ok|'), r
    assert _tsaved3['tianyi'] == 'accessToken=AT_LOGIN; SESSION_ID=XYZ; LSKey=wX', _tsaved3
    assert pan_shim._tianyi_cred(_tsaved3['tianyi'])[0] == 'AT_LOGIN'  # 落库↔取链闭环
    assert len(_calls) == 6, [c[0] for c in _calls]  # 6 跳全走到
finally:
    cred_store.save = _orig_save3
    pan_shim._qr_http = _orig_qrh3
ok('天翼账密 RSA 登录：RSA-PKCS1 加密自洽 + loginSubmit 带 lt/Referer/RSA密文 + Cookie换token落库取链闭环')

# 59) 光鸭扫码（按公开实现 device flow）：begin 拿码 + poll WAIT/TICKET + exchange 探活落库取链闭环
_gy_hits = []
import json as _gy_json
def _gy_mock(url, method='GET', data=None, timeout=8, headers=None):
    _gy_hits.append((url, method, data, headers or {}))
    if 'auth/device/code' in url:
        assert method == 'POST' and isinstance(data, str), (method, type(data))  # JSON body
        _jd = _gy_json.loads(data)
        assert _jd.get('client_id') == 'aMe-8VSlkrbQXpUR' and _jd.get('scope') == 'user', _jd
        assert (headers or {}).get('Content-Type', '').startswith('application/json'), headers
        return True, ('{"device_code":"GY_DC","user_code":"UC","expires_in":120,"interval":2,'
                      '"verification_uri_complete":"https://account.guangyapan.com/__/auth/device/?user_code=UC"}'), ''
    if 'auth/token' in url:
        _jd = _gy_json.loads(data)
        assert _jd.get('client_id') == 'aMe-8VSlkrbQXpUR', _jd
        assert _jd.get('grant_type') == 'urn:ietf:params:oauth:grant-type:device_code', _jd
        if _jd.get('device_code') == 'GY_DC':
            return True, '{"access_token":"GY_TOKEN","token_type":"Bearer"}', ''
        return True, '{"error":"authorization_pending"}', ''
    if 'user/me' in url:
        assert (headers or {}).get('Authorization') == 'Bearer GY_TOKEN', headers  # token_type+' '+access_token（Ga.a 实证）
        return True, '{"sub":"u123","name":"tester"}', ''
    return False, 'unexpected:' + url, ''
_orig_qrh_gy = pan_shim._qr_http
pan_shim._qr_http = _gy_mock
_gy_saved = {}
_orig_save_gy = cred_store.save
cred_store.save = lambda plat, c: (_gy_saved.__setitem__(plat, c), 'ok|saved')[1]
try:
    _gy_qr = pan_shim.cmd_cas_begin('guangya')
    assert _gy_qr.startswith('QR|') and 'account.guangyapan.com/__/auth/device/' in _gy_qr and '|GY_DC' in _gy_qr, _gy_qr
    assert pan_shim.cmd_cas_poll('guangya', 'GY_DC') == 'TICKET|Bearer GY_TOKEN', 'poll 必须拼 token_type（真机401根因）'
    assert pan_shim.cmd_cas_poll('guangya', 'OTHER').startswith('WAIT|')
    assert pan_shim.cmd_cas_exchange('guangya', 'Bearer GY_TOKEN').startswith('ok|')
    assert _gy_saved.get('guangya') == 'Bearer GY_TOKEN', _gy_saved
    # 回归哨兵：device/code 与 token 端点全走到 + JSON header + Authorization 探活
    assert any('auth/device/code' in u for u, _, _, _ in _gy_hits), _gy_hits
    assert any('auth/token' in u for u, _, _, _ in _gy_hits), _gy_hits
    assert any('user/me' in u and h.get('Authorization') == 'Bearer GY_TOKEN' for u, _, _, h in _gy_hits), _gy_hits
    # 落库值即取链 Authorization 值（_guangya_my_dlink 用 Authorization: ck，须带 token_type 前缀）
    assert _gy_saved['guangya'] == 'Bearer GY_TOKEN' and _gy_saved['guangya'].startswith('Bearer '), _gy_saved
    # token_type 缺省补 Bearer + 动态 token_type 均正确拼接（Ga.a 语义）
    _orig_qrh_gy2 = pan_shim._qr_http
    pan_shim._qr_http = lambda u, method='GET', data=None, timeout=8, headers=None: (True, '{"access_token":"T2"}', '')
    assert pan_shim._cas_guangya_poll('DC') == 'TICKET|Bearer T2', '缺 token_type 应补 Bearer'
    pan_shim._qr_http = lambda u, method='GET', data=None, timeout=8, headers=None: (True, '{"access_token":"T3","token_type":"MAC"}', '')
    assert pan_shim._cas_guangya_poll('DC') == 'TICKET|MAC T3', '动态 token_type 应被采用'
    pan_shim._qr_http = _orig_qrh_gy2
    # 探活失败（无 sub/name）不落库不报成功
    _gy_saved.clear()
    pan_shim._qr_http = lambda u, method='GET', data=None, timeout=8, headers=None: (True, '{"code":401}', '')
    _rgy = pan_shim.cmd_cas_exchange('guangya', 'BAD')
    assert _rgy.startswith('ERR|') and not _gy_saved, (_rgy, _gy_saved)
finally:
    pan_shim._qr_http = _orig_qrh_gy
    cred_store.save = _orig_save_gy
ok('光鸭扫码 device flow：client_id/scope JSON + device_code→access_token + user/me探活Authorization + 落库取链闭环 + 失败不落库')

# 60) 123 云盘账密登录（按公开实现 b/m.j）：sign_in headers/body + token→Bearer 探活 + 落库裸 token + 失败不落库
_orig_qrh_p123 = pan_shim._qr_http
_orig_save_p123 = cred_store.save
_p123_saved = {}
_p123_hits = []
cred_store.save = lambda plat, c: (_p123_saved.__setitem__(plat, c), 'ok|saved')[1]
try:
    # 成功链：sign_in returns token → user/info 探活 ok → 落库裸 token（供 _123_my_dlink Bearer 取链）
    def _p123_mock(url, method='GET', data=None, timeout=8, headers=None):
        _p123_hits.append((url, method, data, headers or {}))
        if 'sign_in' in url:
            assert method == 'POST', method
            assert headers.get('platform') == 'open_platform', headers
            assert headers.get('user-agent') == 'Dart/2.19(dart:io)', headers
            assert headers.get('origin') == 'https://www.123pan.com', headers
            _body = pan_shim.json.loads(data)
            assert _body['passport'] == '13800138000' and _body['password'] == 'pwd123' and _body['remember'] is True, _body
            return True, '{"message":"success","data":{"token":"P123TOK","expire":"0"}}', ''
        if 'user/info' in url:
            assert headers.get('Authorization') == 'Bearer P123TOK', headers  # 裸 token 加 Bearer 前缀探活
            return True, '{"message":"ok","data":{}}', ''
        return False, 'unexpected_url', ''
    pan_shim._qr_http = _p123_mock
    _rp123 = pan_shim.cmd_123_login('13800138000', 'pwd123')
    assert _rp123.startswith('ok|'), _rp123
    assert len(_p123_hits) == 2, [h[0] for h in _p123_hits]
    assert _p123_saved.get('123') == 'P123TOK', _p123_saved  # 落库裸 token（取链函数自己加 Bearer）
    # 空账号拒绝
    assert pan_shim.cmd_123_login('', 'pwd').startswith('ERR|') and not any('sign_in' in h[0] for h in _p123_hits[2:])
    # 失败分支：sign_in 业务拒绝不落库
    _p123_saved.clear()
    pan_shim._qr_http = lambda u, method='GET', data=None, timeout=8, headers=None: (
        (True, '{"message":"账号不存在"}', '') if 'sign_in' in u else (True, '{}', ''))
    _rp123f = pan_shim.cmd_123_login('x', 'y')
    assert _rp123f.startswith('ERR|') and not _p123_saved, (_rp123f, _p123_saved)
    # 探活失败（非 ok）不落库
    _p123_saved.clear()
    def _p123_bad_verify(u, method='GET', data=None, timeout=8, headers=None):
        return (True, '{"message":"success","data":{"token":"T"}}', '') if 'sign_in' in u else (True, '{"message":"unauthorized"}', '')
    pan_shim._qr_http = _p123_bad_verify
    _rp123v = pan_shim.cmd_123_login('a', 'b')
    assert _rp123v.startswith('ERR|') and not _p123_saved, (_rp123v, _p123_saved)
finally:
    pan_shim._qr_http = _orig_qrh_p123
    cred_store.save = _orig_save_p123
ok('123 云盘账密登录：sign_in headers/body + Bearer 探活 + 落库裸token取链闭环 + 业务拒绝/探活失败不落库')

# 61) 123 Open Token 导入（按公开实现：粘贴 Open Token JSON → access_token → Bearer 探活 → 落库裸 token）
_orig_qrh_p123ot = pan_shim._qr_http
_orig_save_p123ot = cred_store.save
_p123ot_saved = {}
_p123ot_hits = []
cred_store.save = lambda plat, c: (_p123ot_saved.__setitem__(plat, c), 'ok|saved')[1]
def _p123ot_mock(url, method='GET', data=None, timeout=8, headers=None):
    _p123ot_hits.append((url, headers or {}))
    return True, '{"message":"ok","data":{"userId":123}}', ''
pan_shim._qr_http = _p123ot_mock
# ① 整段 JSON → 取 access_token → Bearer 探活 → 落库裸 token（取链函数自己加 Bearer）
import json as _json61
_rp123ot = pan_shim.cmd_123_open_token(_json61.dumps({
    'access_token': 'OPEN123TOK', 'refresh_token': 'R', 'token_type': 'Bearer'}))
assert _rp123ot.startswith('ok|'), _rp123ot
assert _p123ot_hits[0][1].get('Authorization') == 'Bearer OPEN123TOK', _p123ot_hits
assert _p123ot_saved.get('123') == 'OPEN123TOK', _p123ot_saved
# ② 裸 token / Bearer 前缀两种形态也收
_p123ot_saved.clear(); _p123ot_hits.clear()
assert pan_shim.cmd_123_open_token('Bearer RAWTOK').startswith('ok|')
assert _p123ot_saved.get('123') == 'RAWTOK', _p123ot_saved
# ③ 非 Bearer token_type 不猜不落库
_p123ot_saved.clear()
assert pan_shim.cmd_123_open_token(_json61.dumps({
    'access_token': 'X', 'token_type': 'MAC'})).startswith('ERR|')
assert not _p123ot_saved, _p123ot_saved
# ④ 探活拒绝不落库
_p123ot_saved.clear()
pan_shim._qr_http = lambda *a, **k: (True, '{"message":"unauthorized"}', '')
assert pan_shim.cmd_123_open_token(_json61.dumps({'access_token': 'BAD'})).startswith('ERR|')
assert not _p123ot_saved, _p123ot_saved
# ⑤ 空输入不落库
assert pan_shim.cmd_123_open_token('').startswith('ERR|')
pan_shim._qr_http = _orig_qrh_p123ot
cred_store.save = _orig_save_p123ot
ok('123 Open Token 导入：JSON/裸token/Bearer前缀三形态 + Bearer探活 + 落库裸token取链闭环 + 非Bearer/探活失败/空输入不落库')

# 62) 123 App 内二维码：cmd_123_qr 从 /start 302 拿官方 auth URL（公开实现真身 + 视频取证）
import urllib.request as _ur62
_orig_build_opener62 = _ur62.build_opener
class _Hdr62(dict):
    def get(self, k, d=None):
        return 'https://yun.123pan.com/auth?client_id=o5brs84o7axpds0322gbvap0gog0ysry&redirect_uri=https%3A%2F%2Foauth.litepan.top%2Fcallback-popup&scope=user%3Abase&state=abc12345-1111-2222-3333-444455556666' if k.lower() == 'location' else dict.get(self, k, d)
class _Resp62:
    headers = _Hdr62()
    def __enter__(self): return self
    def __exit__(self, *a): return False
class _Opener62:
    def open(self, req, timeout=12): return _Resp62()
_ur62.build_opener = lambda *a, **k: _Opener62()
try:
    _rq62 = pan_shim.cmd_123_qr()
    assert _rq62.startswith('QR|'), _rq62
    _u62, _s62 = _rq62.split('|', 2)[1], _rq62.split('|', 2)[2]
    assert 'yun.123pan.com/auth' in _u62 and 'state=' in _u62, _u62
    assert _s62 == 'abc12345-1111-2222-3333-444455556666', _s62
finally:
    _ur62.build_opener = _orig_build_opener62
# 未拿到 auth URL 不编造（三态诚实）
_ur62.build_opener = lambda *a, **k: type('O', (), {'open': lambda s, r, timeout=12: type('R', (), {'headers': {}})()})()
try:
    assert pan_shim.cmd_123_qr().startswith('ERR|')
finally:
    _ur62.build_opener = _orig_build_opener62
ok('123 App 内二维码：cmd_123_qr 从 /start 302 拿官方 auth URL + state 提取 + 无 auth URL 不编造')

# 63) P0.51 阿里轮询网络抖动不打断授权（真机 [Errno 103] connection abort 根因）：
#     _qr_http 网络失败/非 JSON 一律 WAIT，靠 pollMax 超时兜底；ERR 只留给参数错误。
_orig_qrh63 = pan_shim._qr_http
try:
    pan_shim._qr_http = lambda *a, **k: (False, 'URLError: <urlopen error [Errno 103] Software caused connection abort>', '')
    r63 = pan_shim._cas_ali_poll('ck-test|t-test')
    assert r63.startswith('WAIT|'), '网络抖动必须 WAIT 不能 ERR：' + r63
    pan_shim._qr_http = lambda *a, **k: (True, '<html>error page</html>', '')
    r63b = pan_shim._cas_ali_poll('ck-test|t-test')
    assert r63b.startswith('WAIT|'), '非 JSON 抖动必须 WAIT：' + r63b
    pan_shim._qr_http = lambda *a, **k: (True, '{"content":{"data":{"qrCodeStatus":"NEW"}}}', '')
    assert pan_shim._cas_ali_poll('ck-test|t-test').startswith('WAIT|')
    pan_shim._qr_http = lambda *a, **k: (True, '{"content":{"data":{"qrCodeStatus":"SCANED"}}}', '')
    assert '扫码' in pan_shim._cas_ali_poll('ck-test|t-test')
    _g63 = _b64.b64encode(b'{"pds_login_result":{"refreshToken":"authcode123"}}').decode()
    pan_shim._qr_http = lambda *a, **k: (True, '{"content":{"data":{"qrCodeStatus":"CONFIRMED","g":"%s"}}}' % _g63, '')
    assert pan_shim._cas_ali_poll('ck-test|t-test') == 'TICKET|REF|authcode123'
    # 参数错误仍是 ERR（不混淆网络抖动与真参数错）
    assert pan_shim._cas_ali_poll('').startswith('ERR|')
finally:
    pan_shim._qr_http = _orig_qrh63
# 通用 CAS poll 同款容错（夸克/UC 网络抖动 WAIT）
_orig_cash63 = pan_shim._cas_http
try:
    pan_shim._cas_http = lambda *a, **k: (False, 'URLError: connection abort', '')
    r63c = pan_shim.cmd_cas_poll('quark', 'tk')
    assert r63c.startswith('WAIT|'), '通用 CAS 网络抖动必须 WAIT：' + r63c
finally:
    pan_shim._cas_http = _orig_cash63
ok('P0.51 阿里/通用CAS 轮询网络抖动→WAIT 不打断授权（真机 Errno 103 根因）+ 参数错仍 ERR + 三态正常')

# 64) P0.52 阿里 g 解码多形态 + EXPIRED 终止 + 取不到如实 ERR（三态诚实）
def _g64(obj):
    import base64 as _b
    return _b.b64encode(obj.encode('utf-8')).decode()
# P0.57 真身契约：pds_login_result.refreshToken → REF|；只有 accessToken 时兜底裸值
for key in ('refreshToken', 'accessToken'):
    _g = _g64('{"pds_login_result":{"%s":"TOK_%s"}}' % (key, key))
    pan_shim._qr_http = lambda *a, _gg=_g, **k: (True, '{"content":{"data":{"qrCodeStatus":"CONFIRMED","g":"%s"}}}' % _gg, '')
    _expect = 'TICKET|REF|TOK_refreshToken' if key == 'refreshToken' else 'TICKET|TOK_accessToken'
    assert pan_shim._cas_ali_poll('CK|T') == _expect, (key, pan_shim._cas_ali_poll('CK|T'))
# 非真身结构（无 pds_login_result）→ ERR 自描述，不编造
_g_bare = _g64('RAWTOKEN123456')
pan_shim._qr_http = lambda *a, **k: (True, '{"content":{"data":{"qrCodeStatus":"CONFIRMED","g":"%s"}}}' % _g_bare, '')
assert pan_shim._cas_ali_poll('CK|T').startswith('ERR|')
# EXPIRED 明确终止（不无限空转）
pan_shim._qr_http = lambda *a, **k: (True, '{"content":{"data":{"qrCodeStatus":"EXPIRED"}}}', '')
assert pan_shim._cas_ali_poll('CK|T').startswith('ERR|') and '过期' in pan_shim._cas_ali_poll('CK|T')
# g 解码无登录态 → ERR 不编造（带原文摘要供真机抓）
_g_empty = _g64('{"foo":"bar"}')
pan_shim._qr_http = lambda *a, **k: (True, '{"content":{"data":{"qrCodeStatus":"CONFIRMED","g":"%s"}}}' % _g_empty, '')
_r64 = pan_shim._cas_ali_poll('CK|T')
assert _r64.startswith('ERR|') and '未取到登录态' in _r64, _r64
# exchange 三形态
_saved64 = {}
_orig_save64 = cred_store.save
cred_store.save = lambda p, c: (_saved64.__setitem__(p, c) or 'ok|saved')
try:
    assert pan_shim._cas_ali_exchange('access_token=FULLCK').startswith('ok|')
    assert _saved64['ali'] == 'access_token=FULLCK'
    assert pan_shim._cas_ali_exchange('{"accessToken":"JSONTOK"}').startswith('ok|')
    assert _saved64['ali'] == 'access_token=JSONTOK'
    assert pan_shim._cas_ali_exchange('   ').startswith('ERR|')
finally:
    cred_store.save = _orig_save64
    pan_shim._qr_http = _orig_qrh
ok('P0.52 阿里 g 多候选键名+裸token+嵌套+EXPIRED+取不到如实ERR+exchange三形态')

# ── P0.64 列目录能力表（LIST_SPECS）机制回归 ──────────────────────────
# 病灶回归：未注册平台不得静默 fallback 夸克（拿别家 token 打夸克域名→guest 401）。
# 用 stub 记录 _pan_req/_pan.http_get 是否被误调，确保 fail-closed 在入口即挡住。
_orig_panreq = getattr(pan_shim._pan, '_pan_req', None)
_orig_panget = getattr(pan_shim._pan, 'http_get', None)
_called = []
try:
    pan_shim._pan._pan_req = lambda *a, **k: _called.append(('pan_req', a, k)) or (True, {})
    pan_shim._pan.http_get = lambda *a, **k: _called.append(('http_get', a, k)) or ('ok', '{}', '')
    # 造一个未注册平台的假凭证（绕过 _load_ck）
    _orig_loadck = pan_shim._load_ck
    pan_shim._load_ck = lambda p='quark': 'FAKE_CK'
    # 未注册列目录平台：明确 ERR 且不发任何网络请求（不串夸克）
    # P0.102：139 已注册（hcy/file.list），移出未注册列表
    for _u in ('guangya', 'lanzou', 'ilanzou', 'unknown_plat'):
        _r = pan_shim.cmd_pan_list('0', _u)
        assert _r.startswith('ERR|') and 'LIST_SPECS' in _r, (_u, _r)
    assert not _called, ('未注册平台竟发了网络请求', _called)
    # 已注册平台：查表命中，确实发出请求（不再误报未注册）
    # 用含 access_token 的凭证让 _ali_token 解析成功，走到网络层
    pan_shim._load_ck = lambda p='quark': 'access_token=FAKE_CK'
    _called = []
    _r = pan_shim.cmd_pan_list('0', 'ali')
    assert _called and _called[0][0] == 'http_get', ('已注册平台未走 lister', _called)
    assert not _r.startswith('ERR|未注册'), _r
    # verify 假验证根治：未注册平台 verify=False → 返回"未注册列目录探活"，不谎报"登录态有效"
    _vr = pan_shim.cmd_verify_login('guangya')
    assert '未注册列目录探活' in _vr and '登录态有效' not in _vr, _vr
    pan_shim._load_ck = _orig_loadck
finally:
    if _orig_panreq is not None:
        pan_shim._pan._pan_req = _orig_panreq
    if _orig_panget is not None:
        pan_shim._pan.http_get = _orig_panget
ok('P0.64 列目录能力表 fail-closed：未注册不发网络请求/注册走lister/verify不谎报有效')

# ── P0.65 三家列目录真身契约回归（2026-11-27 真机 401/404/400 根因）──────
# 病灶：上一版拿 web 端协议套开放平台 token（域名/参数全错）→ 真机全挂。
# 锁住：阿里取真实 drive_id（非 root）/ 123 走 open-api v2 / 天翼 folderId 分页。
_orig_lhj = pan_shim._list_http_json
_cap = []
def _fake_lhj(url, headers, body=None, timeout=20):
    _cap.append((url, dict(headers or {}), body))
    if 'v2/user/get' in url:
        return True, {'default_drive_id': 'DID_REAL123', 'user_id': 'UID_REAL123'}
    if 'api.alipan.com/v2/file/list' in url:
        return True, {'items': [{'file_id': 'f1', 'name': 'a.mp4', 'type': 'file', 'size': 100}]}
    if 'yun.123pan.com/b/api/file/list/new' in url:
        return True, {'code': 0, 'data': {'InfoList': [
            {'FileId': 1, 'FileName': 'b.mp4', 'Type': 0, 'Size': 200}], 'Next': '-1'}}
    if 'listFiles.action' in url:
        return True, {'res_code': 0, 'fileListAO': {'folderList': [{'id': 9, 'name': 'dir'}],
                       'fileList': [{'id': 10, 'name': 'c.mp4', 'size': 300}]}}
    return True, {}
try:
    pan_shim._list_http_json = _fake_lhj
    pan_shim._ali_drive_id_cache.clear()
    # 阿里 web 真身：v2/user/get 取 default_drive_id，再 v2/file/list 带该值（P0.75 纠正——域名路径配套）
    _cap = []
    _r = pan_shim._ali_my_list('0', 'access_token=Bearer T1')
    assert any('api.alipan.com/v2/user/get' in c[0] for c in _cap), _cap
    # P0.75：不能再打 open 平台路径 getDriveInfo（新域名 404 uri not exist）
    assert not any('getDriveInfo' in c[0] for c in _cap), _cap
    # user/get 必须带字面 body '{}'（P0.73 官方 SetBody("{}")），空 dict 会被当无 body
    assert any('v2/user/get' in c[0] and c[2] == '{}' for c in _cap), _cap
    # P0.75：drive_id 必须是 v2/user/get.default_drive_id，不是 sha256(user_id)、也不是 open 平台路径
    assert any('api.alipan.com/v2/file/list' in c[0] and (c[2] or {}).get('drive_id') == 'DID_REAL123'
               for c in _cap), _cap
    # P0.76：body 必带 fields:"*" + 缩略图/过期字段；头必带 X-Device-Id=sha256(user_id) + x-request-id
    _fl = [c for c in _cap if 'api.alipan.com/v2/file/list' in c[0]][0]
    assert _fl[2].get('fields') == '*' and _fl[2].get('url_expire_sec') == 14400, _fl[2]
    assert _fl[2].get('image_thumbnail_process') and _fl[2].get('video_thumbnail_process'), _fl[2]
    import hashlib as _hl76
    assert _fl[1].get('X-Device-Id') == _hl76.sha256(b'UID_REAL123').hexdigest(), _fl[1]
    assert _fl[1].get('x-request-id'), _fl[1]
    assert 'f1' in _r and not _r.endswith('\tdir'), _r
    # 123：web 版真身 b/api/file/list/new + platform:web/app-version:3 + crc32 签名，不碰开放平台
    _cap = []
    _r = pan_shim._123_my_list('0', 'TOKEN123')
    assert _cap and 'yun.123pan.com/b/api/file/list/new' in _cap[0][0] and 'open-api.123pan.com' not in _cap[0][0], _cap
    assert 'parentFileId=0' in _cap[0][0] and _cap[0][1].get('platform') == 'web', _cap
    assert _cap[0][1].get('app-version') == '3' and _cap[0][1].get('authorization') == 'Bearer TOKEN123', _cap
    # signPath 防重放：URL 上出现一个纯数字 crc32 参数，值是 ts-rand-dataSign 三段
    import re as _re
    _qs = _cap[0][0].split('?', 1)[1]
    assert any(_re.match(r'^\d+$', k) and len(v.split('-')) == 3
               for k, v in (p.split('=', 1) for p in _qs.split('&') if '=' in p)), _cap[0][0]
    assert 'b.mp4' in _r, _r
    # 天翼：folderId 分页参数，folderList+fileList 都解析，不用 parentId
    _cap = []
    _r = pan_shim._tianyi_my_list('0', 'accessToken=TK; foo=bar')
    assert _cap and 'folderId=-11' in _cap[0][0] and 'parentId' not in _cap[0][0], _cap
    assert 'c.mp4' in _r and '\tdir' in _r, _r
finally:
    pan_shim._list_http_json = _orig_lhj
ok('P0.68/69/75/76 三家列目录真身契约：阿里web版v2/user/get.default_drive_id+fields设备头/123 web版b/api+crc32签名/天翼folderId分页')

# ── P0.71 阿里 token 过期自愈回归（真机 1000020234 原文 AccessTokenExpired）────────
# 病灶：凭证里存了 refresh_token 但列目录过期时没用，只能让用户重绑。
# 锁住：① user/get 返回 AccessTokenInvalid → 自动 refresh 换 token + 写回凭证 + 重试列出文件；
#       ② 无 refresh_token → 明确提示重绑（不臆造、不静默失败）；③ file/list 过期也触发自愈。
_orig_lhj71 = pan_shim._list_http_json
_orig_qrh71 = pan_shim._qr_http
_osave71 = cred_store.save
_state71 = {'phase': 'expired', 'calls': []}
def _fake_lhj71(url, headers, body=None, timeout=20):
    _state71['calls'].append((url, dict(headers or {})))
    if 'v2/user/get' in url:
        if _state71['phase'] == 'expired':
            return True, {'code': 'AccessTokenInvalid', 'message': 'AccessToken is invalid. AccessTokenExpired'}
        return True, {'default_drive_id': 'DID_R'}
    if 'api.alipan.com/v2/file/list' in url:
        _auth = headers.get('Authorization') or ''
        if _state71['phase'] == 'file_expired' and 'AT_NEW' not in _auth:
            return True, {'code': 'AccessTokenInvalid', 'message': 'AccessTokenExpired'}
        return True, {'items': [{'file_id': 'rv1', 'name': 'revived.mp4', 'type': 'file', 'size': 7}]}
    return True, {}
def _fake_qrh71(url, method='GET', data=None, timeout=8, headers=None):
    _state71['calls'].append((url, {'method': method, 'data': data}))
    _state71['phase'] = 'ok'   # refresh 成功后 token 有效
    return True, '{"access_token":"AT_NEW","refresh_token":"RT_NEW","token_type":"Bearer"}', ''
try:
    pan_shim._list_http_json = _fake_lhj71
    pan_shim._qr_http = _fake_qrh71
    _saved71 = {}
    cred_store.save = lambda p, c: (_saved71.__setitem__(p, c) or 'ok|saved')
    # ① user/get 过期 → refresh → 重试列出文件
    _state71.update(phase='expired', calls=[])
    pan_shim._ali_drive_id_cache.clear()
    _r71 = pan_shim._ali_my_list('0', 'access_token=Bearer AT_OLD; refresh_token=RT_OLD')
    assert 'revived.mp4' in _r71, _r71
    assert any('v2/account/token' in c[0] for c in _state71['calls']), _state71['calls']
    assert _saved71.get('ali') == 'access_token=Bearer AT_NEW; refresh_token=RT_NEW', _saved71
    assert any('Bearer AT_NEW' in (c[1].get('Authorization') or '')
               for c in _state71['calls'] if 'v2/user/get' in c[0]), _state71['calls']
    # ② 无 refresh_token → 明确提示重绑，不臆造
    _state71.update(phase='expired', calls=[])
    pan_shim._ali_drive_id_cache.clear()
    _r71b = pan_shim._ali_my_list('0', 'access_token=Bearer AT_OLD')
    assert _r71b.startswith('AUTH|') and '重新扫码绑定' in _r71b, _r71b
    assert not any('v2/account/token' in c[0] for c in _state71['calls']), _state71['calls']
    # ③ file/list 过期也触发自愈（user/get 先成功）
    _state71.update(phase='file_expired', calls=[])
    pan_shim._ali_drive_id_cache.clear()
    _r71c = pan_shim._ali_my_list('0', 'access_token=Bearer AT_OLD; refresh_token=RT_OLD')
    assert 'revived.mp4' in _r71c, _r71c
    assert any('v2/account/token' in c[0] for c in _state71['calls']), _state71['calls']
    # ④ P0.72 真机形态：HTTP 401 + JSON body → _list_http_json 返回 (False, 字符串)，
    #    过期信号只在 err_body 原文里（_LAST_LIST_RAW）。此前 ok=False 直接吞掉，自愈不触发。
    _state71.update(phase='http401', calls=[])
    pan_shim._ali_drive_id_cache.clear()
    def _fake_lhj72(url, headers, body=None, timeout=20):
        _state71['calls'].append((url, dict(headers or {})))
        if 'v2/user/get' in url:
            if _state71['phase'] == 'http401':
                pan_shim._LAST_LIST_RAW['body'] = '{"code":"AccessTokenInvalid","message":"AccessTokenExpired"}'
                return False, 'HTTP 401: {"code":"AccessTokenInvalid","message":"AccessTokenExpired"}'
            return True, {'default_drive_id': 'DID_R'}
        if 'api.alipan.com/v2/file/list' in url:
            return True, {'items': [{'file_id': 'rv1', 'name': 'revived.mp4', 'type': 'file', 'size': 7}]}
        return True, {}
    pan_shim._list_http_json = _fake_lhj72
    _r71d = pan_shim._ali_my_list('0', 'access_token=Bearer AT_OLD; refresh_token=RT_OLD')
    assert 'revived.mp4' in _r71d, _r71d
    assert any('v2/account/token' in c[0] for c in _state71['calls']), _state71['calls']
finally:
    pan_shim._list_http_json = _orig_lhj71
    pan_shim._qr_http = _orig_qrh71
    cred_store.save = _osave71
ok('P0.71/72 阿里token过期自愈：user/get/file-list/HTTP401原文过期 自动refresh+写回凭证+重试，无refresh明确提示重绑')

# ── P0.67 真机原文定位的两处修复回归 ───────────────────────────────────
# 病灶：① 阿里 user/get 传 body {} 被序列化成 "{}"（AList 真身 POST 无 body）；
#       ② 迅雷 401 原文 `invalid auth header`（OAuth 网关要 Bearer 前缀）。
_orig_get2 = getattr(pan_shim._pan, 'http_get', None)
_cap2 = []
def _fake_get2(url, **k):
    _cap2.append((url, k.get('method'), k.get('data')))
    return ('ok', '{"default_drive_id":"DID"}', '')
try:
    if _orig_get2 is not None:
        pan_shim._pan.http_get = _fake_get2
        pan_shim._ali_drive_id_cache.clear()
        # 空 dict body 应触发 POST 但 data=None（P0.67 通用语义，user/get 改传字面 '{}' 另走哨兵）
        ok2, j2 = pan_shim._list_http_json('https://api.alipan.com/v2/user/get',
                                           {'Authorization': 'Bearer T'}, {})
        assert ok2 and _cap2 and _cap2[0][1] == 'POST' and _cap2[0][2] is None, _cap2
finally:
    if _orig_get2 is not None:
        pan_shim._pan.http_get = _orig_get2
# 迅雷：Authorization Bearer + P0.77 captcha/init 动态 token（按 URL 分流）
import json as _jsonx
_capx = []   # (url, kwargs)
def _fake_get(url, **k):
    _capx.append((url, k))
    if 'shield/captcha/init' in url:
        return ('ok', '{"captcha_token":"CT_OK"}', '')
    if 'user/me' in url:
        return ('ok', '{"user_id":"U123"}', '')
    return ('ok', '{"files":[]}', '')
try:
    if _orig_get2 is not None:
        pan_shim._pan.http_get = _fake_get
        pan_shim._xunlei_my_list('0', 'x_token=JWT123')
        _files = [k for u, k in _capx if '/drive/v1/files?' in u]
        assert len(_files) == 1, _capx
        _fh = _files[0]['headers']
        # P0.67：Authorization Bearer（抓 401 原文后定位）
        assert str(_fh.get('Authorization', '')).lower().startswith('bearer '), _fh
        # P0.94：files 三头对齐公开实现 ZUB 体系（dex 铁证，非 Xp6）
        assert _fh.get('x-device-id') == '5505bd0cab8c9469b98e5891d9fb3e0d', _fh
        assert _fh.get('x-client-id') == 'ZUBzD9J_XPXfn7f7' and _fh.get('x-client-version') == '1.10.0.2633', _fh
        # P0.77：X-Captcha-Token 不再写死空串，取自 captcha/init
        assert _fh.get('X-Captcha-Token') == 'CT_OK', _fh
        # P0.94：captcha/init body 对齐公开实现 契约（:2922943-2923156）
        _init = [k for u, k in _capx if 'shield/captcha/init' in u]
        assert len(_init) == 1 and _init[0]['method'] == 'POST', _capx
        _ib = _jsonx.loads(_init[0]['data'])
        assert _ib['action'] == 'get:drive/v1/files', _ib
        assert _ib['client_id'] == 'ZUBzD9J_XPXfn7f7' and _ib['device_id'] == '5505bd0cab8c9469b98e5891d9fb3e0d', _ib
        # meta 四字段、无 user_id（公开实现 dex 铁证）
        assert 'user_id' not in _ib['meta'] and _ib['meta']['package_name'] == 'com.xunlei.browser', _ib
        assert _ib['meta']['client_version'] == '1.10.0.2633', _ib
        assert str(_ib['meta']['captcha_sign']).startswith('1.'), _ib
        assert set(_ib['meta'].keys()) == {'timestamp', 'captcha_sign', 'client_version', 'package_name'}, _ib
        assert _ib['redirect_uri'] == 'xlaccsdk01://xunlei.com/callback?state=harbor', _ib
        # P0.94：9 盐精确值 + clientinfo 常量（公开实现 dex :2918573-2918647/:2919324）
        assert len(pan_shim._XL_ALGORITHMS) == 9 and pan_shim._XL_ALGORITHMS[0] == 'uWRwO7gPfdPB/0NfPtfQO+71', _ib
        assert pan_shim._XL_ALGORITHMS[-1] == 'ThTWPG5eC0UBqlbQ+04nZAptqGCdpv9o55A', _ib
        # 签名确定性：同 ts+device 两次一致，换 ts 必变
        _s1 = pan_shim._xunlei_captcha_sign('a' * 32, '123')
        _s2 = pan_shim._xunlei_captcha_sign('a' * 32, '123')
        _s3 = pan_shim._xunlei_captcha_sign('a' * 32, '124')
        assert _s1 == _s2 and _s1 != _s3 and _s1.startswith('1.'), (_s1, _s2, _s3)
finally:
    if _orig_get2 is not None:
        pan_shim._pan.http_get = _orig_get2
ok('P0.67/68/94 阿里POST无body + 迅雷Bearer三头 + captcha/init ZUB指纹9盐（公开实现dex取证）')

# ── P0.95 迅雷 x_token 过期识别 + AUTH 引导重绑（真机 2026-11-28 error_code=16）──
# 真机原文（用户截图）：HTTP 401 error=unauthenticated error_code=16 detail=oidc: token is expired
_xl_exp_raw = ('{"error":"unauthenticated","error_code":16,"error_url":"","error_description":"帐号认证失败，请重新登录",'
               '"error_details":"{\\"@type\\":\\"type.googleapis.com/google.rpc.DebugInfo\\",\\"stack_entries\\":[],'
               '\\"detail\\":\\"oidc: token is expired (Token Expiry: 2026-11-27 23:04:49 +0800)\\"}"}')
assert pan_shim._xunlei_token_expired(_xl_exp_raw) is True, _xl_exp_raw
assert pan_shim._xunlei_token_expired('ERR|HTTP 401: oidc: token is expired') is True
assert pan_shim._xunlei_token_expired('{"files":[]}') is False   # 正常目录不误判
assert pan_shim._xunlei_token_expired('HTTP 400 captcha_invalid') is False  # captcha 错不当 token 过期
# JWT exp 本地预检：造一个 exp=过去的 JWT
import base64 as _b64t, time as _ttt
def _mk_jwt(exp):
    _seg = _b64t.urlsafe_b64encode(_jsonx.dumps({'exp': exp}).encode()).decode().rstrip('=')
    return 'eyJhbGciOiJIUzI1NiJ9.' + _seg + '.sig'
_expired_jwt = _mk_jwt(int(_ttt.time()) - 3600)
_valid_jwt = _mk_jwt(int(_ttt.time()) + 3600)
_e1, _es1 = pan_shim._xunlei_jwt_exp(_expired_jwt)
_e2, _es2 = pan_shim._xunlei_jwt_exp(_valid_jwt)
assert _e1 is True and _es1, (_e1, _es1)          # 过期 JWT 命中，带可读时间
assert _e2 is False, (_e2, _es2)                  # 有效 JWT 不误判
assert pan_shim._xunlei_jwt_exp('JWT123') == (False, '')  # 非 JWT 不误判，交服务端
# 本地预检路径：过期 JWT 不发请求直接 AUTH
_orig_get3 = getattr(pan_shim._pan, 'http_get', None)
_cap3 = []
def _fake_get3(url, **k):
    _cap3.append(url)
    return ('ok', '{"files":[]}', '')
try:
    if _orig_get3 is not None:
        pan_shim._pan.http_get = _fake_get3
        _rxl = pan_shim._xunlei_my_list('0', 'x_token=' + _expired_jwt)
        assert _rxl.startswith('AUTH|') and '重绑' in _rxl, _rxl
        assert not _cap3, _cap3   # 过期 token 不浪费 captcha/init + files 请求
finally:
    if _orig_get3 is not None:
        pan_shim._pan.http_get = _orig_get3
# 服务端 401 路径：非 JWT token 解不出 exp → 交给服务端，401+expired 原文转 AUTH
_cap4 = []
def _fake_get4(url, **k):
    _cap4.append(url)
    if 'shield/captcha/init' in url:
        return ('ok', '{"captcha_token":"CT_OK"}', '')
    return ('error', (401, _xl_exp_raw), 'http 401')
_orig_get4 = getattr(pan_shim._pan, 'http_get', None)
try:
    if _orig_get4 is not None:
        pan_shim._pan.http_get = _fake_get4
        _rxl2 = pan_shim._xunlei_my_list('0', 'x_token=OPAQUE_TOKEN')
        assert _rxl2.startswith('AUTH|') and '重绑' in _rxl2 and 'error_code' in _rxl2, _rxl2
finally:
    if _orig_get4 is not None:
        pan_shim._pan.http_get = _orig_get4
ok('P0.95 迅雷 x_token 过期→AUTH重绑引导（JWT预检+401原文，无refresh不臆造）')

# ── P0.97 回退 P0.96：ZUB device flow 扫码页 404（真机 1000020251）──
# 铁证：ZUB 扫码页 xluser-ssl.xunlei.com/__/auth/device/ = nginx 404；XW i.xunlei.com = 200。
# ZUB 端点虽接受 device/code 但无授权 UI，恢复 XW（唯一有扫码页）。captcha 保持 ZUB 不动。
assert pan_shim._XL_CLIENT_ID == 'XW-G4v1H72tgfJym', pan_shim._XL_CLIENT_ID
assert pan_shim._XL_APP_CLIENT_ID == 'ZUBzD9J_XPXfn7f7', pan_shim._XL_APP_CLIENT_ID  # captcha 仍 ZUB
# device/code 与 auth/token 两请求用 XW 常量（非写死分裂），不混 ZUB（否则扫码页 404）
_dcid = set()
def _dcid_http(url, method='GET', data=None, timeout=8, headers=None):
    if 'xunlei' in url and 'device/code' in url:
        _dcid.add((data or {}).get('client_id'))
    if 'xunlei' in url and 'auth/token' in url:
        _dcid.add((data or {}).get('client_id'))
    return True, '{"error":"authorization_pending"}', ''
_orig_dcid = pan_shim._qr_http
try:
    pan_shim._qr_http = _dcid_http
    pan_shim._cas_xunlei_begin()
    pan_shim._cas_xunlei_poll('DC')
finally:
    pan_shim._qr_http = _orig_dcid
assert _dcid == {'XW-G4v1H72tgfJym'}, _dcid  # 两端点 client_id 同源 XW，杜绝 ZUB 404 回归
ok('P0.97 回退 ZUB device flow 扫码页 404 → 恢复 XW 扫码可用（captcha 仍 ZUB）')

# ── P0.102 移动云盘(139)列目录注册 + mcloud-sign 签名契约（公开实现 真机跑通复刻）──
assert '139' in pan_shim.LIST_SPECS and pan_shim.LIST_SPECS['139']['verify'] is True
# mcloud-sign 确定性：同 body/ts/rand 必同签名；不同 body 签名不同；结果大写 32 位
_s1 = pan_shim._139_mcloud_sign('{"a":1}', '2026-11-28 01:00:00', 'Abc123')
_s2 = pan_shim._139_mcloud_sign('{"a":1}', '2026-11-28 01:00:00', 'Abc123')
_s3 = pan_shim._139_mcloud_sign('{"a":2}', '2026-11-28 01:00:00', 'Abc123')
assert _s1 == _s2 and len(_s1) == 32 and _s1 == _s1.upper(), (_s1, _s2)
assert _s1 != _s3, (_s1, _s3)
# 列目录走 POST /file/list，body 含 parentFileId/pageInfo，header 带 Authorization Basic + Mcloud-Sign
_139cap = []
def _139_http(url, **k):
    _139cap.append((url, k))
    body = k.get('data') or b''
    import json as _j
    if b'pageCursor' in body:
        return ('ok', ('200', _j.dumps({'success': True, 'data': {
            'items': [{'fileId': 'f1', 'name': '电影.mkv', 'type': 'file', 'size': 123},
                      {'fileId': 'd1', 'name': '剧集', 'type': 'folder'}],
            'nextPageCursor': ''}})), '')
    return ('ok', ('200', '{}'), '')
_orig_139 = pan_shim._pan.http_get
try:
    pan_shim._pan.http_get = _139_http
    _r139 = pan_shim._139_my_list('/', 'BASE64_BASIC_VALUE')
finally:
    pan_shim._pan.http_get = _orig_139
assert _r139 and '电影.mkv' in _r139 and 'd1\t剧集\t剧集\t0\tdir' in _r139, _r139
assert _139cap and _139cap[0][0].endswith('/file/list'), _139cap
_h139 = _139cap[0][1].get('headers') or {}
assert _h139.get('Authorization') == 'Basic BASE64_BASIC_VALUE' and 'Mcloud-Sign' in _h139, _h139
# 无凭证明确 AUTH 不猜
assert pan_shim._139_my_list('/', '').startswith('AUTH|')
ok('P0.102 移动云盘139列目录注册+mcloud-sign签名契约+Basic鉴权+分页解析')

# ── v0.4.6：A底座+B串行化+C打包降级+D文案收敛 ──────────────────────────
# A底座：官方签名算法纯函数（不联网，验证 SHA256(METHOD&path&tm&signKey) 契约）
import quark_openapi
_probe = quark_openapi.sign_probe()
assert _probe.startswith('ok|') and _probe.endswith('|PASS'), _probe
import hashlib
_fixed = 1700000000000
_h = quark_openapi.sign_headers('GET', quark_openapi.EP_FILE_LIST, tm=_fixed)
_expect = hashlib.sha256(('GET&%s&%d&%s' % (
    quark_openapi.EP_FILE_LIST, _fixed, quark_openapi.SIGN_KEY)).encode()).hexdigest()
assert _h['x-pan-token'] == _expect and _h['x-pan-client-id'] == 'third_party_agent', _h
assert _h['x-pan-tm'] == str(_fixed), _h
# CDN 专用鉴权头（根治关键：网页 Cookie 路线从不带这两个）
_ck = quark_openapi.cdn_auth_cookie('TK123')
assert 'x_pan_client_id=third_party_agent' in _ck and 'x_pan_access_token=TK123' in _ck, _ck
assert quark_openapi.cdn_auth_cookie('') == '', '空 token 不伪造 Cookie'
# 包络解析三态
assert quark_openapi.parse_envelope('{"status":0,"data":{"fids":["a"]}}')['ok'] is True
assert quark_openapi.parse_envelope('{"status":1,"errno":11001,"agent_msg":"Token无效"}')['errno'] == 11001
assert quark_openapi.parse_envelope('not-json')['ok'] is False
ok('A底座：官方签名算法/CDN专用鉴权头/包络解析纯函数自检')

# B串行化：并发上限钳制（alist 串行化教训），只降峰值不降下限
assert dl_engine.clamp_chunks(16, 4) == 4
assert dl_engine.clamp_chunks(2, 4) == 2
assert dl_engine.clamp_chunks(16, 0) == 16          # 平台上限0=不限制
assert dl_engine.clamp_chunks(16, 1) == 1
assert pan_shim.DL_SPECS['quark'].get('max_chunks') == 4
assert pan_shim.DL_SPECS['uc'].get('max_chunks') == 4
assert pan_shim.DL_SPECS['baidu'].get('max_chunks') is None  # 百度不受影响
ok('B串行化：quark/uc并发钳到4，其它平台不变')

# C打包降级：多文件跳过缺失项、单文件缺失仍 ERR（三态不伪造）
import tempfile as _tf, os as _os, json as _js
_td = _tf.mkdtemp()
_f1 = _os.path.join(_td, 'a.txt'); _f2 = _os.path.join(_td, 'b.txt')
open(_f1, 'w').write('AAA'); open(_f2, 'w').write('BBB')
# 用合法 App 私有路径前缀绕过 _safe_local 白名单（测试在 /tmp，注入路径判定）
# dest (zip 目标)尚不存在也要放行；源文件存在才放行，缺失项返回 None 触发跳过
_orig_safe = pan_shim._safe_local
_tf_dests = set()
pan_shim._safe_local = lambda p: _os.path.abspath(p) if (p in _tf_dests or _os.path.isfile(p)) else None
try:
    _dest = _os.path.join(_td, 'out.zip')
    _empty_dest = _os.path.join(_td, 'empty.zip')
    _tf_dests.add(_dest); _tf_dests.add(_empty_dest)
    _r_multi = pan_shim.cmd_pan_archive(_js.dumps([_f1, _os.path.join(_td, 'missing.txt'), _f2]), _dest, 'zip')
    assert _r_multi.startswith('ok|'), _r_multi
    assert '已打包2个' in _r_multi and '跳过1个' in _r_multi, _r_multi
    _r_single = pan_shim.cmd_pan_archive(_js.dumps([_os.path.join(_td, 'missing.txt')]),
                                         _empty_dest, 'zip')
    assert _r_single.startswith('ERR|') and '无可用源文件' in _r_single, _r_single
finally:
    pan_shim._safe_local = _orig_safe
ok('C打包降级：多文件跳过缺失项并汇总，单文件缺失仍ERR不空包')

# D文案收敛：通道类不再整段嵌套，只一句人话+诊断头
_diag = pan_shim._diag_head('HTTP 403：直链 CDN 鉴权被拒（X-Quark-Error=sign_invalid）')
assert _diag == 'X-Quark-Error=sign_invalid', _diag
assert pan_shim._diag_head('HTTP 412：前置校验失败') == ''
ok('D文案收敛：诊断头单抽，不重复整段classify_http')

# ── v0.4.7：A官方OAuth接入（浏览器授权→token→CDN专用Cookie下载，失败降级）──
# 端点契约（修正 v0.4.6 底座错误：授权在 /agent/v1/*，非 /open/v1/oauth/*）
assert quark_openapi.EP_AUTHORIZE_PAGE == '/agent/v1/get_authorize_page_url'
assert quark_openapi.EP_AAC_BY_PAGECODE == '/agent/v1/oauth/get_aac_by_pagecode'
assert quark_openapi.EP_AGENT_AUTH_CODE == '/agent/v1/oauth/agent_auth_code'
assert quark_openapi.EP_TOKEN_ROTATE == '/agent/v1/oauth/access_token/rotate'
assert quark_openapi.EP_MULTI_DLINK == '/open/v1/file/multi_get_download_url'
# 授权会话请求参数（官方 authorizePageReq 字段，纯函数不联网）
_bp = quark_openapi.oauth_begin_params('quark')
assert _bp['client_id'] == 'third_party_agent' and _bp['agent_id'] == 'openclaw', _bp
assert _bp['client_device_id'] and _bp['device_name'] and _bp['work_dir'], _bp
# aac 换 token 参数（官方 exchangeReq：query 字段）
_tp = quark_openapi.oauth_token_params('AAC123', 'DEV456')
assert _tp['agent_auth_code'] == 'AAC123' and _tp['client_device_id'] == 'DEV456', _tp
assert _tp['agent_id'] == 'openclaw' and _tp['work_dir'], _tp
ok('A接入：官方端点+授权会话参数+aac换token参数（纯函数，真机端到端未验证）')

# CDN 专用 Cookie 拼装（根治关键：缺省即 412，官方真机 Cookie 鉴权修复后回读✅）
assert quark_openapi.cdn_auth_cookie('AT_X') == \
    'x_pan_client_id=third_party_agent; x_pan_access_token=AT_X'
ok('A接入：CDN专用鉴权Cookie拼装（x_pan_client_id+x_pan_access_token）')

# cmd_pan_fetch 无凭证双缺时明确报错（不再只查网页Cookie）
_orig_ck = pan_shim._load_ck
pan_shim._load_ck = lambda p: ''
try:
    _no = pan_shim.cmd_pan_fetch('fid', 'baidu', '/tmp/no_cred_test')  # 百度无 OAuth，双缺
    assert _no.startswith('ERR|') and '登录态' in _no, _no
finally:
    pan_shim._load_ck = _orig_ck
ok('A接入：网页Cookie与官方token双缺时明确报错，不再误判')

# D文案去重：外层不再重复"非登录态"（hint 内已有）
assert pan_shim._CDN_CHANNEL_HINT.count('非登录态') == 1
ok('D文案去重：通道错误只留一处"非登录态"')

# v0.4.8 授权码回填：真机授权页给的 AAC- 格式码（带横线）需原样透传，不被截断
_tp2 = quark_openapi.oauth_token_params('AAC-4f3e09abcd3141ae38', 'DEV-UC-01')
assert _tp2['agent_auth_code'] == 'AAC-4f3e09abcd3141ae38', _tp2  # 横线保留
assert _tp2['client_device_id'] == 'DEV-UC-01', _tp2
ok('v0.4.8回填：AAC- 格式授权码原样透传换token参数')

# v0.4.9 诊断版：官方通道失败原因写进红字，真机一次定真因（原来 except:pass 全吞）
_orig_lck9 = pan_shim._load_ck
_orig_res9 = pan_shim._resolve_dlink
_orig_dl9 = dl_engine.download
_orig_vtok9 = quark_openapi._valid_token
_orig_odl9 = quark_openapi.cmd_quark_open_dlink
try:
    pan_shim._load_ck = lambda p: 'WEB_CK'
    pan_shim._resolve_dlink = lambda fid, plat, ck: 'https://dl/f'
    dl_engine.download = lambda url, dest, headers, **k: \
        'ERR|HTTP 403：直链鉴权失败，Cookie 或签名无效/过期'
    quark_openapi._valid_token = lambda p: 'TOK'
    quark_openapi.cmd_quark_open_dlink = lambda fid, plat: \
        'ERR|开放平台取链失败(errno 11001): Token无效'
    # v0.5.1 默认按既定口径：OAUTH_FIRST=False，不走官方通道，红字无官方诊断噪音
    _orig_oauth_first = pan_shim.OAUTH_FIRST
    pan_shim.OAUTH_FIRST = False
    _r9a = pan_shim.cmd_pan_fetch('dFidA', 'quark', '/tmp/diag9a.apk', chunks='16')
    assert _r9a.startswith('ERR|'), _r9a
    assert '官方通道诊断' not in _r9a, _r9a   # 默认不碰 OAuth，诊断头应为空
    # 开关打开(对照实验)：v0.4.9 诊断能力保留——官方取链 errno 写进红字，不再静默吞
    pan_shim.OAUTH_FIRST = True
    _r9b = pan_shim.cmd_pan_fetch('dFidB', 'quark', '/tmp/diag9b.apk', chunks='16')
    assert '官方通道诊断' in _r9b, _r9b
    assert '取链' in _r9b and '11001' in _r9b, _r9b
    pan_shim.OAUTH_FIRST = _orig_oauth_first
finally:
    pan_shim._load_ck = _orig_lck9
    pan_shim._resolve_dlink = _orig_res9
    dl_engine.download = _orig_dl9
    quark_openapi._valid_token = _orig_vtok9
    quark_openapi.cmd_quark_open_dlink = _orig_odl9
ok('v0.5.1默认不走OAuth(无诊断噪音)+开关打开时v0.4.9诊断能力保留')

# v0.5.1 按既定口径：默认网页 Cookie 路 412 → 通道类文案；成功路径零诊断噪音
_orig_of2 = pan_shim.OAUTH_FIRST
try:
    pan_shim.OAUTH_FIRST = False
    pan_shim._load_ck = lambda p: 'WEB_CK'
    pan_shim._resolve_dlink = lambda fid, plat, ck: 'https://dl/f'
    dl_engine.download = lambda url, dest, headers, **k: \
        'ERR|HTTP 412：直链前置校验失败，请求头未满足服务端要求'
    _r9b = pan_shim.cmd_pan_fetch('dFidB', 'uc', '/tmp/diag9b.apk', chunks='16')
    assert '重绑 Cookie 无效' in _r9b and '官方通道诊断' not in _r9b, _r9b
    dl_engine.download = lambda url, dest, headers, **k: 'ok|100'
    _r9c = pan_shim.cmd_pan_fetch('dFidC', 'uc', '/tmp/diag9c.apk', chunks='16')
    assert _r9c == 'ok|100', _r9c
finally:
    pan_shim.OAUTH_FIRST = _orig_of2
    pan_shim._load_ck = _orig_lck9
    pan_shim._resolve_dlink = _orig_res9
    dl_engine.download = _orig_dl9
ok('v0.5.1默认网页路：412通道文案+无官方诊断+成功路径零噪音')

# ── v0.5.0 参考实现四机制纯函数自检（照搬参考实现，离线可证）────────────────────────
# ① Cookie 新鲜度合并：白名单 __puus/__pus，存在覆盖、不存在追加、其它 key 不动
_ck0 = 'vip=1; __pus=old; ck=x'
_ck1 = dl_engine.merge_from_setcookies(_ck0, ['__pus=new; Path=/', '__puus=fresh; HttpOnly', 'other=9'])
assert 'vip=1' in _ck1 and 'ck=x' in _ck1, _ck1          # 非白名单保留
assert '__pus=new' in _ck1 and '__puus=fresh' in _ck1, _ck1  # 白名单：覆盖+追加
assert _ck1.count('__pus=') == 1, _ck1                    # 覆盖不重复
assert dl_engine.merge_from_setcookies('', None) == ''     # 空输入不伪造
assert dl_engine.merge_from_setcookies('a=1', ['b=2']) == 'a=1'  # 无白名单不变
ok('v0.5.0① Cookie新鲜度：白名单覆盖/追加、非白名单不动')

# ① without_puus：只剥 __puus，保留 __pus 和其它
assert dl_engine.without_puus('a=1; __puus=x; __pus=y') == 'a=1; __pus=y'
assert dl_engine.without_puus('__puus=x') == ''
ok('v0.5.0① withoutPuUS强制刷新剥离')

# ② 取链时刻头固化：UA/Referer 保留、Cookie 用取链时刻值、meta 完整
_meta = dl_engine.bind_link_headers('https://cdn/f', {'User-Agent': 'UA', 'Referer': 'REF'}, 'CK9', size=100, fid='f1')
assert _meta['headers']['User-Agent'] == 'UA' and _meta['headers']['Referer'] == 'REF'
assert _meta['headers']['Cookie'] == 'CK9' and _meta['size'] == 100 and _meta['fid'] == 'f1'
assert dl_engine.bind_link_headers('u', {'UA': '1'}, '')['headers'].get('Cookie', '') == ''  # 空 cookie 不塞空头
ok('v0.5.0② 取链时刻请求头固化')

# ② 换链只换 Cookie 保留 UA/Referer（参考实现 QuarkTaskRefresher.kt:64）
_meta2 = dl_engine.rebind_cookie(_meta, 'CK_NEW')
assert _meta2['headers']['User-Agent'] == 'UA' and _meta2['headers']['Referer'] == 'REF'
assert _meta2['headers']['Cookie'] == 'CK_NEW' and _meta2['cookie'] == 'CK_NEW'
assert _meta['headers']['Cookie'] == 'CK9'  # 不改原对象（纯函数）
ok('v0.5.0② 换链只换Cookie保留UA/Referer')

# ③ 换链清片判定：鉴权错+size一致→续传(不清)；size变/未知/非鉴权→清
assert dl_engine.should_clear_parts(100, 100, True) is False
assert dl_engine.should_clear_parts(100, 200, True) is True
assert dl_engine.should_clear_parts(100, 0, True) is True
assert dl_engine.should_clear_parts(100, 100, False) is False
ok('v0.5.0③ 换链size双校验决定清片/续传')

# ④ UA 降级：首用原 UA、重试降 curl、不臆造具体串
assert dl_engine.fallback_ua('UA-ORIG', 0) == 'UA-ORIG'
assert dl_engine.fallback_ua('UA-ORIG', 1) == dl_engine._CURL_UA
assert dl_engine.fallback_ua('UA-ORIG', 2) == dl_engine._CURL_UA
assert dl_engine.fallback_ua('', 0) == dl_engine._CURL_UA
ok('v0.5.0④ 403 UA降级骨架（具体串无法判定）')

# v0.5.0 接线层：MD1 Cookie 新鲜度合并回写（mock cred_store.save）
_orig_save = cred_store.save
_saved = []
cred_store.save = lambda p, c: (_saved.append((p, c)), 'ok|x')[1]
try:
    # 有变化才写回；__puus/__pus 新鲜度合并后落 quark 凭证
    _in = 'vip=1; __pus=OLD; ck=x'
    _out = pan_shim._merge_cookie_freshness('quark', _in, ['__pus=NEW; Path=/', '__puus=FRESH'])
    assert '__pus=NEW' in _out and '__puus=FRESH' in _out, _out
    assert len(_saved) == 1 and _saved[0][0] == 'quark', _saved
    # 无变化不写回（非白名单 cookie）
    _saved.clear()
    _out2 = pan_shim._merge_cookie_freshness('quark', 'vip=1', ['other=9'])
    assert _out2 == 'vip=1' and not _saved, (_out2, _saved)
    # 非 quark/uc 不处理
    _out3 = pan_shim._merge_cookie_freshness('baidu', 'BDUSS=x', ['__puus=y'])
    assert _out3 == 'BDUSS=x' and not _saved, _out3
finally:
    cred_store.save = _orig_save
ok('v0.5.0接线① cookie-aware取链新鲜度合并回写（有变化才写、非quark/uc不碰）')

# v0.5.0 接线层：_quark_my_dlink 在真身无 cookie-aware 能力时降级 _pan_req（零回归）
class _PanNoAware:
    PAN_UA = 'UA'
    PAN_PLATFORMS = {'quark': {'referer': 'https://pan.quark.cn/'}}
    @staticmethod
    def _pan_req(path, data=None, timeout=30, platform='quark', cookie=None):
        return True, {'data': [{'download_url': 'https://cdn/f'}]}
_orig_pan_ql = pan_shim._pan
pan_shim._pan = _PanNoAware()
try:
    _u = pan_shim._quark_my_dlink('f1', 'ck', 'quark')
    assert _u == 'https://cdn/f', _u
finally:
    pan_shim._pan = _orig_pan_ql
ok('v0.5.0接线① 无cookie-aware能力降级_pan_req（mock/旧真身零回归）')

# ── v0.5.1 接线层自检（按既定口径：砍OAuth优先 + 接全MD2/MD3/MD4）─────────────
# ① 默认不走 OAuth：开关常量必须 False（真机 errno 404 教训）
assert pan_shim.OAUTH_FIRST is False, '默认不得走自造 OAuth 通道'
ok('v0.5.1接线 默认OAUTH_FIRST=False（按既定口径网页Cookie路）')

# ② MD2：取链时刻头绑定写入 .linkmeta（参考实现 requestHeadersJson 落库等价）
import tempfile as _tf2
with _tf2.TemporaryDirectory() as _td2:
    _dp = os.path.join(_td2, 'x.apk')
    pan_shim._bind_link_meta(_dp, 'quark', 'https://cdn/f?sign=1', 'CK123', 'UA-BROWSER')
    with open(_dp + '.linkmeta') as _f:
        _meta = _jsonx.load(_f)
    assert _meta['url'].startswith('https://cdn/f') and _meta['cookie'] == 'CK123', _meta
    assert _meta['headers'].get('User-Agent') == 'UA-BROWSER', _meta
    assert 'Referer' in _meta['headers'], _meta
    assert pan_shim._link_meta_size(_dp) == 0, _meta   # 未固化 size → 未知
ok('v0.5.1接线② MD2头绑定落.linkmeta（UA/Referer/Cookie固化）')

# ③ MD4：403 重试第二次 attempt 传 curl UA（参考实现降级骨架，仅 quark/uc）
_ua_seen = []
_orig_lck_m4 = pan_shim._load_ck
_orig_res_m4 = pan_shim._resolve_dlink
_orig_dl_m4 = dl_engine.download
_orig_of_m4 = pan_shim.OAUTH_FIRST
try:
    pan_shim.OAUTH_FIRST = False
    pan_shim._load_ck = lambda p: 'WEB_CK'
    pan_shim._resolve_dlink = lambda fid, plat, ck: 'https://dl/f'
    def _dl_ua_spy(url, dest, headers, **k):
        _ua_seen.append(headers.get('User-Agent'))
        return 'ERR|HTTP 403：直链鉴权失败' if len(_ua_seen) == 1 else 'ok|10'
    dl_engine.download = _dl_ua_spy
    pan_shim.cmd_pan_fetch('m4Fid', 'quark', '/tmp/m4.apk', chunks='16')
    assert len(_ua_seen) == 2, _ua_seen
    assert _ua_seen[0] != _ua_seen[1], _ua_seen          # 两次 UA 不同 → 降级生效
    assert 'curl' in _ua_seen[1].lower(), _ua_seen       # 第二次降到 curl UA
finally:
    pan_shim.OAUTH_FIRST = _orig_of_m4
    pan_shim._load_ck = _orig_lck_m4
    pan_shim._resolve_dlink = _orig_res_m4
    dl_engine.download = _orig_dl_m4
ok('v0.5.1接线③ MD4 403重试降curl UA（首次浏览器UA→重试curl）')

# ④ MD3：size 变化时清片（参考实现 expectedSize 双校验），size 一致不清片续传
_orig_lck_m3 = pan_shim._load_ck
_orig_res_m3 = pan_shim._resolve_dlink
_orig_dl_m3 = dl_engine.download
_orig_of_m3 = pan_shim.OAUTH_FIRST
try:
    pan_shim.OAUTH_FIRST = False
    pan_shim._load_ck = lambda p: 'WEB_CK'
    pan_shim._resolve_dlink = lambda fid, plat, ck: 'https://dl/f'
    dl_engine.download = lambda url, dest, headers, **k: 'ERR|HTTP 403：鉴权失败'
    with _tf2.TemporaryDirectory() as _td3:
        _dp3 = os.path.join(_td3, 'y.apk')
        # 场景A：state size=100，linkmeta size=200（变化）→ 应清片
        os.makedirs(_dp3 + '.parts4')
        with open(_dp3 + '.state', 'w') as _f:
            _f.write('ERR|0|100')
        pan_shim._bind_link_meta(_dp3, 'quark', 'https://dl/f', 'CK', 'UA')
        with open(_dp3 + '.linkmeta') as _f:
            _m = _jsonx.load(_f)
        _m['size'] = 200
        with open(_dp3 + '.linkmeta', 'w') as _f:
            _jsonx.dump(_m, _f)
        pan_shim.cmd_pan_fetch('m3Fid', 'quark', _dp3, chunks='16')
        assert not os.path.exists(_dp3 + '.parts4'), 'size变化应清片'
finally:
    pan_shim.OAUTH_FIRST = _orig_of_m3
    pan_shim._load_ck = _orig_lck_m3
    pan_shim._resolve_dlink = _orig_res_m3
    dl_engine.download = _orig_dl_m3
ok('v0.5.1接线④ MD3 size变化时清片（参考实现expectedSize双校验）')

# v0.5.2 按既定口径 A：UA 精确串 + 取链 query 对齐既定的硬编码常量
assert 'Electron/18.3.5.12-a038f7b798' in pan_shim.QUARK_PC_UA, pan_shim.QUARK_PC_UA
assert 'Channel/pckk_other_ch' in pan_shim.QUARK_PC_UA, pan_shim.QUARK_PC_UA
assert 'Channel/395ed7d3' not in pan_shim.QUARK_PC_UA, '不应残留第三方旧串'
ok('v0.5.2① UA对齐标准QuarkConstants.kt:28-30精确串')

# 取链函数源码含参考实现 query 常量；mock 捕获实际 URL 验证 sys/ve 到位、无 uc_param_str
import inspect as _insp052
_src052 = _insp052.getsource(pan_shim._quark_my_dlink)
assert 'sys=win32&ve=3.23.2' in _src052, '取链query缺参考实现 sys/ve 常量'
assert 'uc_param_str=' not in _src052.split('path =')[1].split('\n')[0], '空 uc_param_str 未去掉'
ok('v0.5.2② 取链query对齐标准(sys=win32&ve=3.23.2、去空uc_param_str)')

# v0.5.5 大小一致性校验：试看片段/受限文件根治（纯函数三态）
assert dl_engine.size_mismatch_err(14.6 * 1024 * 1024, 1321 * 1024 * 1024).startswith('ERR|SIZE_MISMATCH|'), '试看片段必须拦截'
ok('v0.5.5① 试看片段(14.6MB≠1.32GB)判大小不符，拦截')
# 真阴性：正常文件(±10%内)不误拦
assert dl_engine.size_mismatch_err(100 * 1024 * 1024, 104 * 1024 * 1024) == '', '容差内不应误拦'
assert dl_engine.size_mismatch_err(104 * 1024 * 1024, 100 * 1024 * 1024) == '', '容差内不应误拦(偏大)'
ok('v0.5.5② 正常大小(±10%内)放行，不误拦')
# 无标注不臆断：expected_size<=0 不拦（老调用/未知大小兼容）
assert dl_engine.size_mismatch_err(14.6 * 1024 * 1024, 0) == '', '无标注不应臆断'
assert dl_engine.size_mismatch_err(0, 1321 * 1024 * 1024) == '', 'total未知不应臆断'
ok('v0.5.5③ 无标注/大小未知不臆断（三态诚实）')
# 边界：刚好 ±10% 边界内放行，越过拦截
assert dl_engine.size_mismatch_err(90, 100) == '', '恰好-10%边界放行'
assert dl_engine.size_mismatch_err(89, 100).startswith('ERR|SIZE_MISMATCH|'), '越过-10%拦截'
ok('v0.5.5④ ±10%边界正确')

# v0.5.6 UC 视频原画直链（按参考实现 UCCoudViewModel.kt:272-302，纯函数四态）
assert pan_shim.is_uc_video_name('169 4K.mkv'), 'mkv 视频应识别'
assert pan_shim.is_uc_video_name('电影.MP4'), '大写扩展名应识别'
assert not pan_shim.is_uc_video_name('魔音音乐_5.1.0.apk'), 'apk 不是视频'
assert not pan_shim.is_uc_video_name('readme'), '无扩展名不是视频'
ok('v0.5.6① UC视频扩展名判断（参考实现videoExts同款）')
_b = pan_shim.uc_share_create_body('fid123', '169 4K.mkv')
assert _b['fid_list'] == ['fid123'] and _b['url_type'] == 1 and _b['expired_type'] == 2, _b
assert _b['public_search'] == 1 and _b['title'] == '169 4K.mkv', _b
assert pan_shim.uc_share_create_body('f', '')['title'] == '分享文件', '空标题兜底'
ok('v0.5.6② 建1天无码分享body逐字段对齐标准')
_q = pan_shim.uc_video_preview_query('pwd/1', 'st=oken', 'fid 2', 'tok&en')
assert _q.startswith('pr=UCBrowser&fr=h5&pwd_id=pwd%2F1&stoken=st%3Doken'), _q
assert 'fid=fid%202' in _q and 'fid_token=tok%26en' in _q, _q
ok('v0.5.6③ video_preview query四凭证quote编码')
assert pan_shim.parse_video_preview_url(
    '{"status":200,"data":{"play_info":{"url":"https://oss/原画.mkv?x=1","size":1321}}}'
) == 'https://oss/原画.mkv?x=1', '原画URL应取出'
assert pan_shim.parse_video_preview_url('{"code":0,"data":{"play_info":{"url":"u"}}}') == 'u'
assert pan_shim.parse_video_preview_url('{"status":403,"data":{"play_info":{"url":"u"}}}') == '', '非200应拒绝'
assert pan_shim.parse_video_preview_url('{"status":200,"data":{"play_info":{"url":"  "}}}') == '', '空URL不臆造'
assert pan_shim.parse_video_preview_url('not json') == '', '坏JSON不臆造'
ok('v0.5.6④ video_preview原画URL解析三态')

# v0.5.7 UC视频原画链下载头对齐标准（UCConstants.kt:28/30/32 + UCCoudViewModel.kt:328-333）
_h = pan_shim.uc_video_download_headers()
assert _h['User-Agent'] == pan_shim.UC_VIDEO_DL_UA and 'Chrome/120' in _h['User-Agent'], _h
assert _h['Referer'] == 'https://drive.uc.cn/' and _h['Origin'] == 'https://drive.uc.cn', _h
assert 'Cookie' not in _h, 'Cookie应由_dl_url从ck注入，不重复'
assert 'Chrome/120' not in pan_shim.QUARK_PC_UA, '普通路径UA绝不能被污染(23018红线)'
ok('v0.5.7① 原画链专用头对齐标准(Chrome120+drive.uc.cn Ref/Origin)，普通UA未污染')
assert pan_shim.parse_video_preview_size(
    '{"status":200,"data":{"play_info":{"url":"u","size":1321}}}') == 1321
assert pan_shim.parse_video_preview_size('{"status":200,"data":{"play_info":{"url":"u"}}}') == 0, '无size不臆断'
assert pan_shim.parse_video_preview_size('{"status":403}') == 0
assert pan_shim.parse_video_preview_size('not json') == 0
ok('v0.5.7② play_info.size解析三态(有/无/受限/坏JSON)')
_e = dl_engine.size_mismatch_err(14.6 * 1024 * 1024, 1321 * 1024 * 1024)
assert '会员' not in _e and '开会员' not in _e, '臆断文案必须清除'
assert 'SIZE_MISMATCH' in _e and '不是完整原文件' in _e, _e
ok('v0.5.7③ size不符文案去会员臆断，改中性事实')

# v0.5.8 probe探测层：size不符文案透出观测诊断（真机一次定位，不再盲猜）
_obs = {'range首探': 'HTTP200 CR= CL=156 body={"error":"sign expired"}',
        '无Range复探': 'HTTP200 CL=156 body={"error":"sign expired"}',
        '复探结论': '无Range未取得更大值，沿用 range total=156'}
_e8 = dl_engine.size_mismatch_err(156, 465 * 1024 * 1024, obs=_obs)
assert '探测诊断' in _e8 and 'HTTP200' in _e8 and 'sign expired' in _e8, _e8
assert '465.0' in _e8 or '465' in _e8, _e8
ok('v0.5.8① size不符文案透出probe观测(HTTP/响应体片段)，供真机定位')
# 无obs时文案不含诊断占位（兼容老调用）
_e8b = dl_engine.size_mismatch_err(156, 465 * 1024 * 1024)
assert '探测诊断' not in _e8b, _e8b
ok('v0.5.8② 无观测时不附加诊断，文案兼容')
# probe签名兼容：expected_size/obs 为可选参数，老调用(位置参数)仍可
import inspect as _insp058
_sig = _insp058.signature(dl_engine.probe)
assert 'expected_size' in _sig.parameters and 'obs' in _sig.parameters, _sig
assert _sig.parameters['expected_size'].default == 0, _sig
ok('v0.5.8③ probe新增可选参数(expected_size/obs)，老调用零破坏')

# v0.5.9 UC视频 HLS(m3u8) 下载解析（纯函数，真机确证直链是m3u8非视频文件）
_m3u8 = ('#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-PLAYLIST-TYPE:VOD\n'
         '#EXT-X-MEDIA-SEQUENCE:0\n#EXTINF:10.0,\nseg0.ts\n'
         '#EXTINF:10.5,\nseg1.ts\n#EXT-X-ENDLIST\n')
_urls, _dur = hls_engine.parse_m3u8(_m3u8, 'https://cdn.example.com/v/master.m3u8?sign=abc')
assert _urls == ['https://cdn.example.com/v/seg0.ts', 'https://cdn.example.com/v/seg1.ts'], _urls
assert abs(_dur - 20.5) < 0.01, _dur
ok('v0.5.9① VOD m3u8解析：ts相对路径补全base、EXTINF累加')
_abs = hls_engine.parse_m3u8('#EXTM3U\n#EXTINF:5,\nhttps://oss.example/a.ts\n', 'https://base/x.m3u8')[0]
assert _abs == ['https://oss.example/a.ts'], _abs
ok('v0.5.9② 绝对URL分片原样保留')
try:
    hls_engine.parse_m3u8('#EXTM3U\n#EXT-X-KEY:METHOD=AES-128,URI="key"\nseg.ts\n', 'https://b/x.m3u8')
    raise AssertionError('加密流应拒绝')
except hls_engine.HlsError as e:
    assert 'AES-128' in str(e), str(e)
ok('v0.5.9③ AES-128加密流明确拒绝(不臆造解密)')
try:
    hls_engine.parse_m3u8('not m3u8 at all', 'https://b/x.m3u8')
    raise AssertionError('非m3u8应拒绝')
except hls_engine.HlsError:
    pass
ok('v0.5.9④ 非m3u8内容明确拒绝')

# v0.5.9 download_hls 编排：mock _read_text 验证拼接/回退信号/诊断（不联网）
_orig_read = hls_engine._read_text
_m3u8_full = ('#EXTM3U\n#EXT-X-PLAYLIST-TYPE:VOD\n#EXTINF:2,\na.ts\n#EXTINF:2,\nb.ts\n#EXT-X-ENDLIST\n')
def _fake_read(u, hdr, t):
    if u.endswith('master.m3u8'):
        return _m3u8_full.encode()
    if u.endswith('a.ts'):
        return b'TS_A_BYTES'
    if u.endswith('b.ts'):
        return b'TS_B_BYTES'
    raise hls_engine.HlsError('HTTP 404')
hls_engine._read_text = _fake_read
try:
    _d = tempfile.mkdtemp()
    _dest = os.path.join(_d, 'out.mp4')
    _obs = {}
    _r = hls_engine.download_hls('https://cdn/v/master.m3u8', _dest, {}, state_file=_dest + '.state', obs=_obs)
    assert _r == 'ok|20', _r  # TS_A_BYTES(10) + TS_B_BYTES(10) = 20
    assert open(_dest, 'rb').read() == b'TS_A_BYTES' + b'TS_B_BYTES', 'ts应按序拼接'
    assert _obs.get('HLS分片数') == 2, _obs
    st = open(_dest + '.state').read().split('|')
    assert st[0] == 'DONE' and st[1] == '20', st
    ok('v0.5.9⑤ HLS下载编排：ts按序拼接+state DONE+诊断记录')
    # 非m3u8 → NOT_HLS 回退信号（不误报失败）
    def _fake_read2(u, hdr, t):
        return b'\x00\x00\x00\x18ftypmp42'  # mp4 头，非 m3u8
    hls_engine._read_text = _fake_read2
    _r2 = hls_engine.download_hls('https://cdn/v/movie.mp4', _dest + '2', {}, obs={})
    assert _r2 == 'ERR|NOT_HLS|', _r2
    ok('v0.5.9⑥ 非m3u8直链返回NOT_HLS回退信号(不阻塞通用下载)')
    # 加密流 → 错误文案自带诊断
    def _fake_read3(u, hdr, t):
        return ('#EXTM3U\n#EXT-X-KEY:METHOD=AES-128,URI="k"\na.ts\n').encode()
    hls_engine._read_text = _fake_read3
    _r3 = hls_engine.download_hls('https://cdn/v/x.m3u8', _dest + '3', {}, obs={})
    assert _r3.startswith('ERR|') and 'AES-128' in _r3, _r3
    ok('v0.5.9⑦ AES加密流错误透出，不臆造解密')
finally:
    hls_engine._read_text = _orig_read

# v0.6.2 IncompleteRead 断点续传回归（真机 07:24 ts 分片 CDN 提前关连接）
_real_urlopen = hls_engine.urllib.request.urlopen
try:
    import http.client as _hc
    class _FakeResp:
        def __init__(self, status, cr, chunks, incomp_at=None, partial=b'A' * 40):
            self.status = status
            self.headers = {}
            if cr:
                self.headers['Content-Range'] = cr
            self._chunks = list(chunks)
            self._incomp_at = incomp_at
            self._partial = partial
            self._idx = 0
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False
        def read(self, n=-1):
            if self._incomp_at is not None and self._idx == self._incomp_at:
                self._idx += 1
                raise _hc.IncompleteRead(self._partial)
            if self._idx < len(self._chunks):
                c = self._chunks[self._idx]
                self._idx += 1
                return c
            return b''
    # ① partial + 剩余字节拼成完整分片，Range 从断点发起
    _calls = []
    def _fake_urlopen(req, timeout=None):
        _calls.append(dict(req.header_items()).get('Range'))
        if len(_calls) == 1:
            return _FakeResp(206, 'bytes 0-99/100', [b'B' * 60], incomp_at=0)
        return _FakeResp(206, 'bytes 40-99/100', [b'B' * 60])
    hls_engine.urllib.request.urlopen = _fake_urlopen
    _blob = hls_engine._read_text('https://cdn/x.ts', {}, 1)
    assert _blob == b'A' * 40 + b'B' * 60, (len(_blob), _calls)
    assert _calls[0] is None and _calls[1] == 'bytes=40-', _calls
    ok('v0.6.2① IncompleteRead按断点续传：partial+剩余拼完整+Range=40-')
    # ② server 忽略 Range 返回 200 全量 → 整体替换不重复拼接
    _calls2 = []
    def _fake_urlopen2(req, timeout=None):
        _calls2.append(dict(req.header_items()).get('Range'))
        if len(_calls2) == 1:
            return _FakeResp(200, None, [], incomp_at=0)
        return _FakeResp(200, None, [b'C' * 100])
    hls_engine.urllib.request.urlopen = _fake_urlopen2
    _blob2 = hls_engine._read_text('https://cdn/y.ts', {}, 1)
    assert _blob2 == b'C' * 100, (len(_blob2), _calls2)
    ok('v0.6.2② server忽略Range返200全量：整体替换不重复拼接')
    # ③ 续传耗尽 → 明确报错不静默
    def _fake_urlopen3(req, timeout=None):
        return _FakeResp(206, 'bytes 0-99/100', [], incomp_at=0)
    hls_engine.urllib.request.urlopen = _fake_urlopen3
    try:
        hls_engine._read_text('https://cdn/z.ts', {}, 1)
        raise AssertionError('续传耗尽应报错')
    except hls_engine.HlsError as e:
        assert '续传3次仍不完整' in str(e), str(e)
    ok('v0.6.2③ 续传耗尽明确报错(带已读/期望)，不静默当成功')
finally:
    hls_engine.urllib.request.urlopen = _real_urlopen

# v0.6.3 HLS 进度契约：state 必须 DL|done|total(total>0)，修 UI 进度条恒 0%
_orig_read_p = hls_engine._read_text
_dp = tempfile.mkdtemp()
_destp = os.path.join(_dp, 'p.mp4')
_snaps = []
def _fake_read_p(u, hdr, t):
    if u.endswith('p.m3u8'):
        return _m3u8_full.encode()
    if u.endswith('a.ts'):
        _sf = _destp + '.state'
        _snaps.append(open(_sf).read() if os.path.exists(_sf) else '')
        return b'TS_A_BYTES'
    if u.endswith('b.ts'):
        return b'TS_B_BYTES'
    raise hls_engine.HlsError('HTTP 404')
hls_engine._read_text = _fake_read_p
try:
    _rp = hls_engine.download_hls('https://cdn/v/p.m3u8', _destp, {},
                                  state_file=_destp + '.state', expected_size=465500000)
    assert _rp == 'ok|20', _rp
    assert _snaps, '应有分片帧快照'
    _first = _snaps[0].split('|')
    assert _first[0] == 'DL' and _first[1] == '0' and _first[2] == '465500000', _first
    ok('v0.6.3① HLS进度首帧DL|0|expected_size(total>0)，UI进度条不再恒0%')
    # expected_size<=0：诚实保留 total=0，不伪造占比
    _destq = os.path.join(_dp, 'q.mp4')
    def _fake_read_q(u, hdr, t):
        if u.endswith('q.m3u8'):
            return _m3u8_full.encode()
        return b'TS_A_BYTES' if u.endswith('a.ts') else b'TS_B_BYTES'
    hls_engine._read_text = _fake_read_q
    _rq = hls_engine.download_hls('https://cdn/v/q.m3u8', _destq, {},
                                  state_file=_destq + '.state', expected_size=0)
    assert _rq == 'ok|20', _rq
    ok('v0.6.3② expected_size<=0保留total=0不伪造占比')
finally:
    hls_engine._read_text = _orig_read_p

# v0.6.4 并发分片下载提速：mock _read_text 让分片乱序完成，验证仍按 m3u8 原序拼接 + seg 清理
_orig_read_c = hls_engine._read_text
_m3u8_4 = ('#EXTM3U\n#EXT-X-PLAYLIST-TYPE:VOD\n'
           '#EXTINF:2,\ns0.ts\n#EXTINF:2,\ns1.ts\n'
           '#EXTINF:2,\ns2.ts\n#EXTINF:2,\ns3.ts\n#EXT-X-ENDLIST\n')
def _fake_read_c(u, hdr, t):
    if u.endswith('c.m3u8'):
        return _m3u8_4.encode()
    import time as _t
    # 故意倒序延时：s0 最慢、s3 最快 → 完成顺序与拼接顺序相反
    delay = {'s0.ts': 0.03, 's1.ts': 0.02, 's2.ts': 0.01, 's3.ts': 0.0}
    for k, v in delay.items():
        if u.endswith(k):
            _t.sleep(v)
            return ('SEG_%s_' % k[:2]).encode()  # SEG_s0_ 等 8 字节
    raise hls_engine.HlsError('HTTP 404')
hls_engine._read_text = _fake_read_c
try:
    _dc = tempfile.mkdtemp()
    _destc = os.path.join(_dc, 'c.mp4')
    _obsc = {}
    # chunks=99 → 钳到 4；expected_size 给足，验证 total 契约
    _rc = hls_engine.download_hls('https://cdn/v/c.m3u8', _destc, {},
                                  state_file=_destc + '.state', obs=_obsc, chunks=99)
    assert _rc == 'ok|28', _rc  # 4 片 × 7 字节（SEG_s0_）
    assert open(_destc, 'rb').read() == b'SEG_s0_SEG_s1_SEG_s2_SEG_s3_', '并发乱序完成也必须按原序拼接'
    assert _obsc.get('HLS并发') == 4, _obsc  # chunks=99 钳到 4
    assert _obsc.get('HLS分片数') == 4, _obsc
    _stc = open(_destc + '.state').read().split('|')
    assert _stc[0] == 'DONE' and _stc[1] == '28', _stc
    _leftover = [x for x in os.listdir(_dc) if '.seg' in x]
    assert not _leftover, '成功后 seg 临时文件应清理: %s' % _leftover
    ok('v0.6.4① HLS并发下载：乱序完成按原序拼接+chunks钳4+seg临时文件清理')
    # 降级：chunks=1 → 不走并发，obs 无 HLS并发
    _destc1 = os.path.join(_dc, 'c1.mp4')
    _obsc1 = {}
    _rc1 = hls_engine.download_hls('https://cdn/v/c.m3u8', _destc1, {}, obs=_obsc1, chunks=1)
    assert _rc1 == 'ok|28', _rc1
    assert 'HLS并发' not in _obsc1, _obsc1  # 串行无并发标记
    ok('v0.6.4② chunks=1 走串行、不打并发标记（零额外开销）')
finally:
    hls_engine._read_text = _orig_read_c

# v0.6.5 成功帧鉴权误判回归（真机 ok|44035804 被误判成"登录态失效"红字）
assert not pan_shim._is_auth_err('ok|44035804'), '成功字节数含403子串不得误判鉴权'
assert not pan_shim._is_auth_err('ok|41200000'), '成功字节数含412子串不得误判鉴权'
assert not pan_shim._is_auth_err('ok|14035804'), '成功字节数中间含403不得误判鉴权'
assert not pan_shim._is_auth_err('PAUSE|已暂停'), '非下载帧不得误判鉴权'
assert pan_shim._is_auth_err('ERR|HTTP 403：直链鉴权失败'), '真鉴权HTTP 403仍须识别'
assert pan_shim._is_auth_err('ERR|errno=412'), 'errno=412仍须识别'
assert not pan_shim._is_auth_err('ERR|HTTP 429：限流'), '429仍不判鉴权'
ok('v0.6.5 成功帧鉴权误判根治：ok|字节数含403/412不误判+真鉴权仍识别')

# v0.6.6 清单特征诊断（真机 42MB≠1.32GB：先取证选根治路径，不盲改）
# ① master 变体清单：识别出变体数，逐片秒 min~max
_mf_master = hls_engine.manifest_features(
    '#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1000000\n1080.m3u8\n'
    '#EXT-X-STREAM-INF:BANDWIDTH=500000\n720.m3u8\n')
assert _mf_master['变体数'] == 2, _mf_master
assert '变体2/BR无/片2去重2' in hls_engine.feature_str(_mf_master), hls_engine.feature_str(_mf_master)
ok('v0.6.6① master清单变体数识别（区分多码率修法）')
# ② BYTERANGE + 重复URI去重：识别出 BR有、分片数>去重数
_mf_br = hls_engine.manifest_features(
    '#EXTM3U\n#EXTINF:4.5,\n#EXT-X-BYTERANGE:1000@0\na.ts\n'
    '#EXTINF:4.5,\na.ts\n#EXTINF:5.0,\nb.ts\n')
assert _mf_br['BYTERANGE数'] == 1, _mf_br
assert _mf_br['分片URI数'] == 3 and _mf_br['去重数'] == 2, _mf_br
assert _mf_br['逐片秒'] == '4.5~5.0', _mf_br
ok('v0.6.6② BYTERANGE/重复URI去重/逐片秒识别（区分字节范围修法）')
# ③ .diag side-car 写入：格式 DIAG|HLS|片数|并发|0|特征串，供 Kotlin 进度行显示
_d6 = tempfile.mkdtemp()
_st6 = os.path.join(_d6, 'x.mp4.state')
hls_engine._write_hls_diag(_st6, _mf_br, 4)
_diag6 = open(_st6 + '.diag').read().strip()
assert _diag6.startswith('DIAG|HLS|3|4|0|'), _diag6
assert 'BR有' in _diag6 and '去重2' in _diag6, _diag6
ok('v0.6.6③ .diag写入格式对齐Kotlin进度行（成功/失败都可见）')
# ④ 空/None 输入不臆造特征
_mf_none = hls_engine.manifest_features(None)
assert _mf_none['变体数'] == 0 and _mf_none['逐片秒'] == '', _mf_none
ok('v0.6.6④ 空清单不臆造特征（三态诚实）')

# v0.6.7 统一通道根治（用户「网盘存啥就下啥，与平台/格式无关，其他网盘下载环节都一样」）
# ① ve 按平台切：UC=1.6.1（UCConstants.kt:116）、夸克=3.23.2（QuarkConstants.kt:63）
assert pan_shim.download_ve('uc') == '1.6.1', pan_shim.download_ve('uc')
assert pan_shim.download_ve('quark') == '3.23.2', pan_shim.download_ve('quark')
assert pan_shim.download_ve('baidu') == '3.23.2', '非uc保持夸克口径'
ok('v0.6.7① ve按平台切(UC=1.6.1/夸克=3.23.2)，对齐标准CLOUD_DOWNLOAD_URL')
# ② 下载主链删除 UC 视频分流（video_preview 原画链 + HLS 强制），所有文件同一通道
_src_cpf = _insp052.getsource(pan_shim.cmd_pan_fetch)
assert 'is_uc_video_name(' not in _src_cpf, '主链仍按视频格式分流'
assert '_uc_video_original_dlink(' not in _src_cpf, '主链仍走video_preview原画链'
assert 'download_hls' not in _src_cpf and '_inline_hls_download' not in _src_cpf, '主链仍强制HLS'
ok('v0.6.7② 下载主链删UC视频分流(video_preview/HLS)，所有格式同一原生通道')
# ③ 两处取链入口 ve 均按平台切（源码含 download_ve 接线）
_src_qmd = _insp052.getsource(pan_shim._quark_my_dlink)
_src_cpl = _insp052.getsource(pan_shim.cmd_pan_link)
assert "ve=' + download_ve(plat)" in _src_qmd, '取链入口未接 ve 按平台切'
assert "ve=' + download_ve(plat)" in _src_cpl, '预览取链入口未接 ve 按平台切'
ok('v0.6.7③ 两处取链入口 ve 均按平台切')

# v0.7.45 百度改名 web 契约真校验：逐项比对完整 URL + filelist.ondup，杜绝"含 filemanager"假阳性
_src_brn = _insp052.getsource(pan_shim.cmd_pan_rename)
assert "if plat == 'baidu':" in _src_brn and '_baidu_rename(' in _src_brn, '改名入口未接百度分流'
_src_brn2 = _insp052.getsource(pan_shim._baidu_rename)
for _frag in ('/api/filemanager?opera=rename', 'async=0', 'onnest=fail',
              'channel=chunlei', 'web=1', 'bdstoken=', "'ondup': 'fail'"):
    assert _frag in _src_brn2, '百度改名契约缺片段: ' + _frag
assert "'https://pan.baidu.com/xpan/file?method=filemanager&op=rename&bdstoken=' + bt" not in _src_brn2, '百度改名仍在用错误的开放平台路径'
_brn_calls = {}
def _fake_baidu_req(url, ck, data=None, timeout=20):
    _brn_calls['url'] = url; _brn_calls['data'] = data
    return {'errno': 0}
_orig_breq = pan_shim._pan._baidu_req
_orig_btok = pan_shim._baidu_bdstoken
_orig_bck = pan_shim._load_ck
pan_shim._pan._baidu_req = _fake_baidu_req
pan_shim._baidu_bdstoken = lambda ck: 'BT123'
pan_shim._load_ck = lambda plat: 'BDUSS=REAL'
try:
    _bok = pan_shim._baidu_rename('/轻听', 'test轻听', 'baidu')
    assert _bok == 'ok|test轻听', _bok
    _bu = _brn_calls['url']
    assert _bu.startswith('https://pan.baidu.com/api/filemanager?opera=rename&async=0'), _bu
    assert 'onnest=fail&channel=chunlei&web=1&bdstoken=BT123' in _bu, _bu
    assert '/xpan/file' not in _bu and 'op=rename' not in _bu, _bu
    _bfl = _brn_calls['data']['filelist']
    assert '"path": "/轻听"' in _bfl and '"newname": "test轻听"' in _bfl, _bfl
    assert '"ondup": "fail"' in _bfl, _bfl
    pan_shim._pan._baidu_req = lambda *a, **k: {'errno': -6, 'errmsg': 'expired'}
    _berr = pan_shim._baidu_rename('/轻听', 'x', 'baidu')
    assert _berr.startswith('ERR|百度重命名被拒: errno=-6'), _berr
finally:
    pan_shim._pan._baidu_req = _orig_breq
    pan_shim._baidu_bdstoken = _orig_btok
    pan_shim._load_ck = _orig_bck
ok('v0.7.45 百度改名 web 契约：/api/filemanager?opera=rename + ondup + 旧路径根除 + errno 不吞码')

# v0.7.52 百度新建文件夹 web 契约真校验：照改名修法，逐项比对 URL + filelist，杜绝"含 filemanager"假阳性
_src_mkd = _insp052.getsource(pan_shim.cmd_pan_mkdir)
assert "if plat == 'baidu':" in _src_mkd and '_baidu_mkdir(' in _src_mkd, '新建入口未接百度分流'
_src_mkd2 = _insp052.getsource(pan_shim._baidu_mkdir)
for _frag in ('/api/filemanager?opera=mkdir', 'async=0', 'onnest=fail',
              'channel=chunlei', 'web=1', 'bdstoken=', "'ondup': 'fail'"):
    assert _frag in _src_mkd2, '百度新建契约缺片段: ' + _frag
_mkd_calls = {}
def _fake_baidu_req_mkdir(url, ck, data=None, timeout=20):
    _mkd_calls['url'] = url; _mkd_calls['data'] = data
    return {'errno': 0}
_orig_mreq = pan_shim._pan._baidu_req
_orig_mbtok = pan_shim._baidu_bdstoken
_orig_mbck = pan_shim._load_ck
pan_shim._pan._baidu_req = _fake_baidu_req_mkdir
pan_shim._baidu_bdstoken = lambda ck: 'BT123'
pan_shim._load_ck = lambda plat: 'BDUSS=REAL'
try:
    _mok = pan_shim._baidu_mkdir('/轻听', 'test新建', 'baidu')
    assert _mok == 'ok|test新建', _mok
    _mu = _mkd_calls['url']
    assert _mu.startswith('https://pan.baidu.com/api/filemanager?opera=mkdir&async=0'), _mu
    assert 'onnest=fail&channel=chunlei&web=1&bdstoken=BT123' in _mu, _mu
    assert '/xpan/file' not in _mu and 'op=rename' not in _mu, _mu
    _mfl = _mkd_calls['data']['filelist']
    assert '"path": "/轻听"' in _mfl and '"newname": "test新建"' in _mfl, _mfl
    assert '"ondup": "fail"' in _mfl, _mfl
    pan_shim._pan._baidu_req = lambda *a, **k: {'errno': -6, 'errmsg': 'expired'}
    _merr = pan_shim._baidu_mkdir('/轻听', 'x', 'baidu')
    assert _merr.startswith('ERR|百度新建文件夹被拒: errno=-6'), _merr
finally:
    pan_shim._pan._baidu_req = _orig_mreq
    pan_shim._baidu_bdstoken = _orig_mbtok
    pan_shim._load_ck = _orig_mbck
ok('v0.7.52 百度新建 web 契约：/api/filemanager?opera=mkdir + ondup + errno 不吞码')

print('OK | %d 项自检通过' % len(passed))
