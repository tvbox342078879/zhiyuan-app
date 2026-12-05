#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""net_guard 离线单测：不联网、不改真身，验证三态降级/可重入闸/多服轮换。"""
# DoH JSON API 可达性实测（2026-11-26，本环境 curl -H 'accept: application/dns-json'
#   '?name=pan.baidu.com&type=A' --max-time 3）：
#   doh.pub                              → 200 可达（国内主服，故设为默认主服）
#   cloudflare / adguard / dnswatch / quad9 / google → 000 连接超时/不通（仅备服兜底）
# 备选国内不通属预期：轮换只在主服失败时才试备服，全失败退系统 DNS，不拖慢主流程。
import net_guard as ng

_ok = 0


def ok(name):
    global _ok
    _ok += 1
    print('ok %d) %s' % (_ok, name))


# 1) IP 字面量识别（IPv4/IPv6/localhost）
assert ng._is_ip('1.2.3.4') is True
assert ng._is_ip('::1') is True
assert ng._is_ip('[::1]') is True
assert ng._is_ip('localhost') is False
assert ng._is_ip('pan.baidu.com') is False
ok('_is_ip：IP 字面量/域名区分正确')

# 2) 可重入闸：DoH 解析中再调用 resolve 不再递归（用桩替换 _doh_query 计数）
_orig_q = ng._doh_query
_calls = []


def _fake_q(host):
    _calls.append(host)
    ng._local.in_doh = True
    # 模拟 guard 重入：此时 _guard_getaddrinfo 应直接用系统 DNS，不查 DoH
    r = ng._guard_getaddrinfo(host, 443)
    ng._local.in_doh = False
    return '1.1.1.1'


ng._doh_query = _fake_q
ng._cache.clear()
ip = ng.resolve('example.com')
assert ip == '1.1.1.1', ip
assert _calls == ['example.com'], _calls   # 重入未触发第二次 DoH 查询
ng._doh_query = _orig_q
ok('可重入闸：DoH 自身解析不递归，系统 DNS 兜底')

# 3) 缓存命中：TTL 内不重复查 DoH
_orig_q = ng._doh_query
_counter = {'n': 0}


def _count_q(host):
    _counter['n'] += 1
    return '2.2.2.2'


ng._doh_query = _count_q
ng._cache.clear()
assert ng.resolve('cached.example') == '2.2.2.2'
assert ng.resolve('cached.example') == '2.2.2.2'
assert _counter['n'] == 1, _counter   # 第二次命中缓存，未再查
ng._doh_query = _orig_q
ok('缓存：TTL 内域名只查一次 DoH')

# 4) 降级：DoH 返回空 → resolve 返回 ''（调用方退系统 DNS），非异常
_orig_q = ng._doh_query
ng._doh_query = lambda h: ''
ng._cache.clear()
assert ng.resolve('fail.example') == ''
ng._doh_query = _orig_q
ok('降级：DoH 失败返回空串，交系统 DNS，不抛错')

# 5) 降级：DoH 抛异常 → 不冒泡
_orig_q = ng._doh_query


def _boom(h):
    raise RuntimeError('doh down')


ng._doh_query = _boom
ng._cache.clear()
assert ng.resolve('boom.example') == ''
ng._doh_query = _orig_q
ok('降级：DoH 异常被吞，不影响主流程')

# 6) 安装幂等 + SNI 保留（guard 返回的 sockaddr 是解析后 IP，但 host 参数不变）
ng.uninstall()
assert ng.install().startswith('OK|')
assert ng.install().startswith('SKIP|')   # 第二次幂等
ng._cache.clear()
# 桩 DoH，验证 _guard_getaddrinfo 用 IP 解析、且不改 port
_orig_q = ng._doh_query
ng._doh_query = lambda h: '203.0.113.9'
r = ng._guard_getaddrinfo('sni.example.com', 443)
ng._doh_query = _orig_q
# 返回结构里 IP 是解析后的，port 保持 443
assert any(x[4][0] == '203.0.113.9' and x[4][1] == 443 for x in r), r
ok('安装幂等 + SNI 保留：IP 替换但端口/域名入参不变')

# 7) 回滚恢复系统 DNS
assert ng.uninstall().startswith('OK|')
assert ng.socket.getaddrinfo is ng._orig_getaddrinfo
ok('回滚：uninstall 恢复系统 getaddrinfo')

# ── 多服备选新增用例（桩掉 _query_one，不联网）──────────────────────────────

# 8) 主服失败 → 按顺序轮换到备选，首个成功即停并置为当前优先服（游标）
ng.uninstall()
assert ng.install().startswith('OK|')
assert len(ng.DOH_POOL) == 6, ng.DOH_POOL   # doh.pub + 公开实现 5 家
assert ng._doh_pool[0] == ng.DEFAULT_DOH
_orig_one = ng._query_one
_attempt = []


def _fake_one_rotate(url, host):
    _attempt.append(url)
    return '9.9.9.9' if url.endswith('dns.adguard.com/dns-query') else ''


ng._query_one = _fake_one_rotate
ng._fail_state.clear()
ng._cache.clear()
ip = ng.resolve('rotate.example')
assert ip == '9.9.9.9', ip
# 顺序：doh.pub(失败) → cloudflare(失败) → adguard(成功)，到成功即停，不试后续
assert _attempt == [ng.DEFAULT_DOH,
                    'https://cloudflare-dns.com/dns-query',
                    'https://dns.adguard.com/dns-query'], _attempt
assert ng._doh_pool[ng._cursor].endswith('dns.adguard.com/dns-query')  # 成功服置为当前优先
ng._query_one = _orig_one
ok('多服轮换：主服失败按顺序试备服，成功即停并置当前优先服')

# 9) 游标不回退：第二次解析从上次成功服开始，不再从坏主服重来（防 N 倍超时）
_orig_one = ng._query_one
_attempt2 = []


def _fake_one_cursor(url, host):
    _attempt2.append(url)
    return '8.8.8.8' if url.endswith('dns.adguard.com/dns-query') else ''


ng._query_one = _fake_one_cursor
ng._cache.clear()   # 换 host 也不需要，但保险
ip = ng.resolve('cursor.example')
assert ip == '8.8.8.8', ip
assert _attempt2 and _attempt2[0].endswith('dns.adguard.com/dns-query'), _attempt2
assert ng.DEFAULT_DOH not in _attempt2, _attempt2   # 坏主服未被再次 probing
ng._query_one = _orig_one
ok('游标不回退：下次从上次成功服开始，坏主服不再重来')

# 10) 全服失败 → 退系统 DNS（''）；连续失败达阈值进入冷却，全冷却时只试1个快速失败
_orig_one = ng._query_one
ng.uninstall(); ng.install()       # 重建默认 6 家池，清冷却账
ng._cursor = 0
attempts = []


def _fake_all_fail(url, host):
    attempts.append(url)
    return ''


ng._query_one = _fake_all_fail
# 第 1 轮：6 家全试，各失败 1 次（未达阈值 _FAIL_THRESHOLD=2）
assert ng.resolve('allfail-a.example') == ''
assert len(attempts) == 6, attempts
attempts.clear()
# 第 2 轮：再全失败，各累计 2 次 → 全部进入冷却
assert ng.resolve('allfail-b.example') == ''
assert len(attempts) == 6, attempts
assert ng._fail_state and all(st['until'] > ng.time.time()
                              for st in ng._fail_state.values()), ng._fail_state
attempts.clear()
# 第 3 轮：全冷却 → 快速失败，只试 1 个，避免断网时每次 N 倍超时
assert ng.resolve('allfail-c.example') == ''
assert len(attempts) == 1, attempts
ng._query_one = _orig_one
ok('全失败降级：退系统DNS+失败冷却，全冷却时只试1家快速失败')

# 11) status 反映 enabled/主服/备服/当前优先服/冷却，且不回显凭证
ng.uninstall()
assert ng.install().startswith('OK|')
s = ng.status()
assert 'enabled=True' in s, s
assert ng.DEFAULT_DOH in s, s
assert 'servers=6' in s and 'backups=5' in s, s
assert 'active=' in s and 'cooling=' in s, s
for secret in ('cookie', 'token', 'password', 'secret'):
    assert secret not in s.lower(), s
# 显式指定主服：成为轮换起点，doh.pub 降为备选仍在池中
ng.uninstall()
assert ng.install(doh_url='https://custom.example/dns-query').startswith('OK|')
s2 = ng.status()
assert s2.split('doh=')[1].split()[0] == 'https://custom.example/dns-query', s2
assert ng._doh_pool[0] == 'https://custom.example/dns-query'
assert ng.DEFAULT_DOH in ng._doh_pool
ok('status：反映主服/备服/优先服/冷却，显式主服生效，不回显凭证')

# 12) 显式主服为轮换起点：首个即成功则不试备服
_orig_one = ng._query_one
_attempt3 = []


def _fake_one_custom(url, host):
    _attempt3.append(url)
    return '4.4.4.4' if url == 'https://custom.example/dns-query' else ''


ng._query_one = _fake_one_custom
ng._fail_state.clear()
ng._cache.clear()
assert ng.resolve('custom-primary.example') == '4.4.4.4'
assert _attempt3 == ['https://custom.example/dns-query'], _attempt3
ng._query_one = _orig_one
ng.uninstall()   # 收尾清理，恢复系统 DNS
ok('显式主服：install(doh_url) 指定的服为轮换起点')

print('ALL PASS: %d 项' % _ok)
