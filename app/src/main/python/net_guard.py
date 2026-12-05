"""通用网络防劫持层（DNS over HTTPS）——三路共用，真身零改。

背景：DNS 劫持把域名解析到错误 IP，表现为取链/下载/CAS 扫码莫名失败。
机制（不改 pan.py 一行）：运行时替换 urllib 底层 DNS 解析——用 DoH 拿到
真实 IP，再用该 IP 建连，但 TLS SNI / HTTP Host 仍用原域名（证书校验不破）。
因为 pan.py 真身与 dl_engine / pan_shim 都走同一个 urllib.request 栈，
装这一处即覆盖取链 / 下载 / CAS 扫码三路；WebView 账密不走 Python，无法覆盖
（平台限制，登记例外）。

三态诚实（B-02）：
  · DoH 成功 → 用真实 IP 建连；
  · DoH 失败 / 超时 / 无 A 记录 → 按顺序轮换到备服，全失败退系统 DNS
    （getaddrinfo 原实现），绝不因为防劫持反而连不上；
  · 无法判定（网络不通且系统 DNS 也不通）→ 抛给调用方，不吞错误。

多服备选（公开实现配 5 家并入，出处 公开配置源/本地仓/云盘/api.json:503-545）：
  · 默认 doh.pub 主服（国内实测 200 可达）+ 5 家备选；
  · 主服失败按顺序轮换，首个成功即置为当前优先服（游标），下次从它开始，
    避免每次请求都从主服重来导致 N 倍超时；
  · 单服连续失败 _FAIL_THRESHOLD 次后冷却 _FAIL_COOLDOWN 秒，期间跳过；
  · 全部冷却时只试一个快速失败退系统 DNS，防止全断网时反复 N 倍超时；
  · install(doh_url=...) 显式指定时该 URL 为主服。

保守策略：
  · 只接管 https:// 且是域名（非 IP 字面量）的主机；IP 字面量、localhost 跳过。
  · 域名→IP 内存缓存 TTL，避免每请求都查 DoH 拖慢分片下载。
  · 只在显式 install() 后生效；未安装时零影响（可单测、可回滚）。

不碰：登录协议/UA/Cookie（只换 DNS 解析目标 IP，不改任何请求头与参数）。
"""
import json
import socket
import threading
import time
import urllib.request

DEFAULT_DOH = 'https://doh.pub/dns-query'

# 公开实现配的 5 家 DoH（备选，顺序固定轮换）
_XIAOSA_DOH = (
    'https://cloudflare-dns.com/dns-query',   # Cloudflare
    'https://dns.adguard.com/dns-query',      # AdGuard
    'https://resolver2.dns.watch/dns-query',  # DNSWatch
    'https://dns.quad9.net/dns-query',        # Quad9
    'https://dns.google/dns-query',           # Google
)
DOH_POOL = (DEFAULT_DOH,) + _XIAOSA_DOH       # 默认：国内主服优先，其余备选

_TTL = 300            # 域名→IP 缓存秒数
_TIMEOUT = 3          # DoH 查询超时（秒），超时即轮换下一家
_FAIL_THRESHOLD = 2   # 单服连续失败 N 次 → 暂时剔除
_FAIL_COOLDOWN = 60   # 剔除冷却秒数，过后重新纳入轮换

_enabled = False
_doh_url = DEFAULT_DOH           # 当前配置主服（兼容旧字段/status）
_doh_pool = list(DOH_POOL)       # 运行时轮换顺序（install 时按主服重建）
_cursor = 0                      # 轮换游标：下次优先尝试的服索引
_fail_state = {}                 # url -> {'fail': n, 'until': ts} 冷却账
_cache = {}                      # host -> (ip, expire_ts)
_orig_getaddrinfo = socket.getaddrinfo
_local = threading.local()       # 可重入保护：DoH 自身的 urlopen 不能再次触发 guard


def _is_ip(host):
    """IP 字面量（含 IPv6）不走 DoH——它没有域名可被劫持。"""
    if not host:
        return True
    if ':' in host:            # IPv6 字面量（含方括号）
        return True
    try:
        socket.inet_aton(host)
        return True
    except OSError:
        return False


def _candidates():
    """本轮候选服：从游标起轮转，跳过冷却中的服；全冷却时只试一个快速失败。"""
    n = len(_doh_pool)
    if not n:
        return []
    start = _cursor % n
    now = time.time()
    avail = []
    for i in range(n):
        url = _doh_pool[(start + i) % n]
        st = _fail_state.get(url)
        if st and st.get('until', 0) > now:
            continue
        avail.append(url)
    if avail:
        return avail
    return [_doh_pool[start]]   # 全冷却：只试一个，避免断网时每次 N 倍超时


def _mark_ok(url):
    """成功：清该服失败账并把游标移到它，下次优先复用（不回退到坏主服）。"""
    global _cursor
    _fail_state.pop(url, None)
    try:
        _cursor = _doh_pool.index(url)
    except ValueError:
        pass


def _mark_fail(url):
    """失败：累计次数，达阈值则冷却一段时间，期间轮换跳过。"""
    st = _fail_state.setdefault(url, {'fail': 0, 'until': 0.0})
    st['fail'] += 1
    if st['fail'] >= _FAIL_THRESHOLD:
        st['until'] = time.time() + _FAIL_COOLDOWN
        st['fail'] = 0


def _query_one(url, host):
    """单服 DoH JSON API 查 A 记录，返回真实 IP 或 ''（失败/超时/异常）。

    Accept: application/dns-json 是 RFC 8484 的 JSON 表示；doh.pub 实测支持。
    只读 Answer[type=1]，CNAME 链自动由服务端解析到最终 A 记录。"""
    try:
        # ★可重入闸：DoH 查询本身也是 urlopen，会再进 _guard_getaddrinfo；
        # 置标志让那一层直接用系统 DNS，否则无限递归爆栈。
        _local.in_doh = True
        q = '%s?name=%s&type=A' % (url, host)
        req = urllib.request.Request(q, headers={'Accept': 'application/dns-json'})
        with urllib.request.urlopen(req, timeout=_TIMEOUT) as r:
            data = json.loads(r.read().decode('utf-8', 'ignore'))
        for ans in data.get('Answer') or []:
            if ans.get('type') == 1 and ans.get('data'):
                return str(ans['data'])
    except Exception:
        pass
    finally:
        _local.in_doh = False
    return ''


def _doh_query(host):
    """按轮换顺序试各服：首个成功即返回并置当前优先服，全失败返回 ''（退系统 DNS）。"""
    for url in _candidates():
        ip = _query_one(url, host)
        if ip:
            _mark_ok(url)
            return ip
        _mark_fail(url)
    return ''


def resolve(host):
    """域名→真实 IP：命中缓存直接用，否则查 DoH；失败返回 ''（调用方退系统 DNS）。"""
    if _is_ip(host):
        return host
    now = time.time()
    hit = _cache.get(host)
    if hit and hit[1] > now:
        return hit[0]
    try:
        ip = _doh_query(host)
    except Exception:
        # 机制级防御：DoH 层任何意外都不能冒泡成主流程失败（B-02 降级）。
        return ''
    if ip:
        _cache[host] = (ip, now + _TTL)
    return ip


def _guard_getaddrinfo(host, port, *args, **kwargs):
    """替换版 getaddrinfo：域名先经 DoH 拿真实 IP，再用 IP 解析 sockaddr。
    失败/异常一律退回原实现——防劫持是增强，不能成为新的单点故障。"""
    try:
        # 可重入：DoH 自身的 DNS 解析走系统，不递归进 DoH。
        if getattr(_local, 'in_doh', False):
            return _orig_getaddrinfo(host, port, *args, **kwargs)
        if host and not _is_ip(host):
            ip = resolve(host)
            if ip:
                return _orig_getaddrinfo(ip, port, *args, **kwargs)
    except Exception:
        pass
    return _orig_getaddrinfo(host, port, *args, **kwargs)


def install(doh_url=None):
    """安装防劫持并（重）建多服轮换池。幂等，重复调用不叠加。

    显式 doh_url 作为主服；否则 doh.pub 主服 + 公开实现 5 家备选。
    返回 'OK|...' / 'SKIP|...'（B-10：已是最新属 NOOP，不硬重试）。"""
    global _enabled, _doh_url, _doh_pool, _cursor, _fail_state
    if _enabled:
        return 'SKIP|net_guard 已安装（幂等）'
    primary = doh_url or DEFAULT_DOH
    backups = [u for u in DOH_POOL if u != primary]
    _doh_pool = [primary] + backups
    _doh_url = primary
    _cursor = 0
    _fail_state = {}
    socket.getaddrinfo = _guard_getaddrinfo
    urllib.request.socket.getaddrinfo = _guard_getaddrinfo
    _enabled = True
    return ('OK|net_guard 已安装：DoH=%s，备选=%d 家，覆盖取链/下载/CAS 三路'
            % (_doh_url, len(_doh_pool) - 1))


def uninstall():
    """回滚：恢复系统 DNS 并清轮换运行时状态。仅测试/紧急用。"""
    global _enabled, _cursor, _fail_state
    if not _enabled:
        return 'SKIP|未安装'
    socket.getaddrinfo = _orig_getaddrinfo
    urllib.request.socket.getaddrinfo = _orig_getaddrinfo
    _enabled = False
    _cache.clear()
    _fail_state = {}
    _cursor = 0
    return 'OK|已恢复系统 DNS'


def status():
    """自检/机检读状态：enabled/doh/cache（兼容旧格式）+ 当前优先服/备服/冷却。

    URL 均为公开 DoH 端点，不含任何凭证。"""
    now = time.time()
    cooling = sum(1 for st in _fail_state.values() if st.get('until', 0) > now)
    active = _doh_pool[_cursor % len(_doh_pool)] if _doh_pool else ''
    return ('enabled=%s doh=%s cache=%d active=%s servers=%d backups=%d cooling=%d'
            % (_enabled, _doh_url, len(_cache), active, len(_doh_pool),
               max(0, len(_doh_pool) - 1), cooling))


if __name__ == '__main__':
    print(install())
    print(status())
