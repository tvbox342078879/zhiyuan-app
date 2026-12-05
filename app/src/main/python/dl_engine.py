"""网盘直链下载引擎 v2（参考实现/公开实现 原生引擎 式）。

实证依据：
  · 公开实现（公开实现）：下载/预览同一条直链、同一份
    downloadHeaders（Cookie / Referer / UA），"直链不再 403"。
  · 取链 API 带 cookie 成功 ≠ 下载 CDN 带 cookie 成功——两道独立鉴权，两处都要带。

v2 机制升级（一次机制解决三个诉求，S-02）：
  · 分片 8→16，每片独立 part 文件 → 提速。
  · part 文件保留 + resume 跳过已完成片 → 断点续传（下次接着下）。
  · 后台线程周期把「已下字节/总量/状态」写 side-car state 文件 → Kotlin 轮询显示进度。
  state 与 resume 共用同一份数据，不是两套实现。

v2.1 提速补齐（L20014/L20018 方案此前只写未落地）：
  · 分片边界按 CDN 缓存分片 4MB 整数倍对齐——每片起点落在 4MB 边界，命中边缘
    缓存、减少回源（方案原文：缓存分片 4MB，则每片取 4MB 整数倍命中率最高）。
  · probe 的 bytes=0-0 被 CDN 偶发拒(412/416)时，用完整契约退无 Range 探测兜底，
    拿得到 Content-Length 就退单流下载，不直接判失败。

能力：全请求头契约 / Range 分片 / 不支持 Range 回退单流 / 每片重试 2 次 /
      412/403 抓 X-Quark-Error / 任何返回绝不回显签名 URL。
对外 download(url, dest, headers, ...) -> 'ok|<bytes>' / 'ERR|...'
"""
import os
import threading
import time
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed, wait, FIRST_COMPLETED

DEF_CHUNKS = 16          # 最低档 16（GUEST 锁定）；解锁后由 UI 传 8/16/32/64，真机 64 档最快
DEF_TIMEOUT = 60
RETRY = 2
_BUF = 64 * 1024
_PROGRESS_INTERVAL = 0.3  # state 文件刷新间隔（秒）
CDN_ALIGN = 4 * 1024 * 1024  # CDN 缓存分片 4MB：分片边界对齐到 4MB 整数倍，命中率最高、回源最少

# v2.2 参考实现 AdaptiveDownloadEngine 借鉴（L3626#15 / L3892 P1，DEX 实证数值）：
#   · 分段重试退避：min(250 << min(i,4), 4000) ms（指数封顶 4s）。
#   · 429/503 → THROTTLED → 并发减半（throttleDown），恢复后按实测速度缓慢爬回。
#   · 任务级重试预算 max(RETRY*2, 8)，超预算才放弃，否则降并发再试。
_THROTTLE_CAP_MS = 4000
_SEG_BUDGET = max(RETRY * 2, 8)


def retry_backoff_ms(i):
    """参考实现分段退避纯函数：min(250<<min(i,4),4000)，指数封顶 4s。"""
    return min(250 << min(max(0, i), 4), _THROTTLE_CAP_MS)


class AdaptiveLimiter:
    """按实测速度 + 节流信号动态调并发（借参考实现 SpeedLimiter/throttleDown）。

    纯逻辑、不碰 I/O，便于离线单测。规则：
      · on_throttle()：429/503 → 并发减半（参考实现 throttleDown），清爬升计数。
      · on_sample(speed, healthy)：连续 rise_after 个窗口速度达标且无节流 → +1，
        缓慢爬回，不激进触发服务端限速；不达标清爬升计数。
      · on_stall()：速度掉到 0 → 退一档（不减半），避免瞬间砍到底。
    ceiling = 当前分片数/档位上限；floor 恒 1，保证不断流。
    """
    def __init__(self, initial, ceiling, rise_after=2):
        self.floor = 1
        self.ceiling = max(self.floor, ceiling)
        self.cur = max(self.floor, min(initial, self.ceiling))
        self.rise_after = rise_after
        self._good = 0

    def on_throttle(self):
        self.cur = max(self.floor, self.cur // 2)
        self._good = 0
        return self.cur

    def on_sample(self, speed):
        """速度采样：窗口内仍有字节在流(speed>0)即算健康窗口；连续 rise_after
        个健康窗口爬升 1 档，缓慢回到上限，避免一下拉满再触发限流。"""
        if speed > 0:
            self._good += 1
            if self._good >= self.rise_after and self.cur < self.ceiling:
                self.cur += 1
                self._good = 0
        else:
            self._good = 0
        return self.cur

    def on_stall(self):
        if self.cur > self.floor:
            self.cur -= 1
        self._good = 0
        return self.cur


class _Fatal(Exception):
    """带用户可读诊断的下载失败（不含签名 URL）。"""


class _Paused(Exception):
    """用户主动暂停：保留 part 文件，写 state=PAUSE，可续传。"""


# 暂停标志：Kotlin 与 Python 同进程（Chaquopy），暂停调用写此表，
# 分片线程每读一块检查一次；同时落 state 文件持久化（重启后仍显示暂停）。
_PAUSE_FLAGS = {}


def pause(state_file, on=True):
    if state_file:
        _PAUSE_FLAGS[state_file] = bool(on)


def is_paused(state_file):
    return bool(_PAUSE_FLAGS.get(state_file))


def _clean_url(url):
    """只把会让 urllib 抛 InvalidURL 的空白转 %20，鉴权参数一个字节不改。"""
    return ''.join('%20' if c in ' \t\r\n' else c for c in (url or ''))


def _hget(headers, name, default=''):
    try:
        return headers.get(name, default)
    except Exception:
        return default


# 百度 dlink 下载 CDN 的 403 响应体 errno：
#   31326=风控码(hitcode 104/119)，头号诱因=单片超 5MB 硬限，其次直链过期/请求头不一致；
#   31360=直链过期；31362=签名错误。均与登录态无关，改 Cookie 无效。
# 上轮把 31326 硬编码成"要求 pan.baidu.com"是单测 mock 出的假因果，已纠正。
_BAIDU_403_HINT = {
    '31326': '风控拦截：分片超5MB/请求头不一致/直链过期（已限片+降级单流兜底，非登录态）',
    '31360': '直链已过期：需重新取链',
    '31362': '直链签名错误：检查 &amp; 是否还原为 &',
}


def _baidu_cdn_errno(e):
    """从 403 HTTPError 响应体读百度 CDN errno；读不到返回 ''，不影响原诊断。
    响应体形如 {"errno":31326,"error_msg":"..."} 或 {"error_code":31326,...}。
    不回显 URL/签名串，只留一个数字 errno。"""
    import json
    rd = getattr(e, 'read', None)
    if not callable(rd):
        return ''
    try:
        raw = rd()
        if isinstance(raw, bytes):
            raw = raw.decode('utf-8', 'ignore')
        j = json.loads(str(raw))
        if not isinstance(j, dict):
            return ''
        for k in ('errno', 'error_code', 'err_no'):
            v = j.get(k)
            if v not in (None, 0, '0', ''):
                return str(v)
    except Exception:
        pass
    return ''


def classify_http(e):
    """HTTPError -> 用户可读诊断；抓 X-Quark-Error / 百度 CDN errno，不回显 URL。"""
    code = getattr(e, 'code', 0)
    hd = getattr(e, 'headers', None)
    qerr = _hget(hd, 'X-Quark-Error', '') or _hget(hd, 'x-quark-error', '')
    tail = ('（X-Quark-Error=%s）' % str(qerr)[:120]) if qerr else ''
    if code == 412:
        return _Fatal('HTTP 412：直链前置校验失败，请求头未满足服务端要求' + tail)
    if code == 403:
        eno = _baidu_cdn_errno(e)
        if eno:
            return _Fatal('HTTP 403：百度直链 errno=%s（%s）%s' % (
                eno, _BAIDU_403_HINT.get(eno, '见百度 err_no 码'), tail))
        return _Fatal('HTTP 403：直链 CDN 鉴权被拒（签名时效/风控/请求头，非登录态）' + tail)
    if code in (429, 503):
        return _Fatal('HTTP %d：限流/暂不可用，稍后重试%s' % (code, tail))
    if code == 416:
        return _Fatal('HTTP 416：Range 越界，文件可能为空' + tail)
    return _Fatal('HTTP %d%s' % (code, tail))


def _open(url, headers, rng=None, timeout=DEF_TIMEOUT):
    h = dict(headers or {})
    if rng:
        h['Range'] = rng
    return urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout)


class _Throttled(Exception):
    """429/503 预算内重试仍限流：供上层降并发/重排队，不直接判失败。"""


def _open_retry(url, headers, rng=None, timeout=DEF_TIMEOUT, budget=None):
    """统一 Range 请求的 429/503 退避（参考实现机制，probe 与分片共用同一实现）。
    预算内按 min(250<<i,4000)ms 退避重试；耗尽抛 _Throttled（非致命，上层自适应）。"""
    budget = _SEG_BUDGET if budget is None else budget
    tried = 0
    while True:
        try:
            return _open(url, headers, rng, timeout)
        except urllib.error.HTTPError as e:
            if getattr(e, 'code', 0) in (429, 503):
                if tried < budget:
                    time.sleep(retry_backoff_ms(tried) / 1000.0)
                    tried += 1
                    continue
                raise _Throttled()   # 限流预算耗尽：非致命，交上层降并发/重排队
            raise                    # 412/403/其它交调用方 classify


def probe(url, headers, timeout=DEF_TIMEOUT, expected_size=0, obs=None):
    """探测 Range 支持 + 取总字节数。412/403 鉴权失败在此即抛出（诊断最前端）。

    兜底（B项）：CDN 偶发对 bytes=0-0 首字节 Range 回 412/416，并不代表整链不可用。
    此时用同一份完整契约（Cookie/UA/Referer 全带）退无 Range GET 探测 Content-Length：
    拿得到 total 就返回 (ranged=False, total) → 主流程走单流，能下完整文件优先于失败。
    真正的鉴权失败(403)仍抛诊断，不吞错误。

    v0.5.8：① 观测——把首次响应的 status/Content-Range/Content-Length/响应体前 80 字节
    写入 obs 字典（调用方传入），供 size 不符时透出真机诊断，不再盲猜。
    ② 无 Range 复探——Range 请求拿到极小 total（疑似错误页）且与 expected 差数量级时，
    按参考实现 engine_fallback.go:81/115 用不带 Range 的 GET 重探 Content-Length。"""
    def _record(d, tag, r):
        if d is None:
            return
        try:
            cr = _hget(r.headers, 'Content-Range', '')
            cl = _hget(r.headers, 'Content-Length', '')
            body = ''
            try:
                body = r.read(80).decode('utf-8', 'replace')
            except Exception:
                pass
            d[tag] = 'HTTP%s CR=%s CL=%s body=%s' % (
                getattr(r, 'status', 0), cr[:60], cl[:40], body[:80])
        except Exception:
            pass

    def _small_suspicious(t):
        """range 首探拿到极小 total（<1MB）→ 疑似错误页/受限响应，触发无 Range 复探。"""
        return 0 < t < 1024 * 1024

    try:
        r = _open_retry(url, headers, 'bytes=0-0', timeout)
    except _Throttled:
        # 探测阶段被限流：同样按无 Range 完整契约退一步探 Content-Length，
        # 拿到就走单流；拿不到再报诊断（不无限重试）。
        try:
            r2 = _open_retry(url, headers, None, timeout, budget=2)
            with r2:
                cl = _hget(r2.headers, 'Content-Length', '')
                total = int(cl) if cl.isdigit() else 0
                r2.read(1)
            if total > 0:
                return False, total
        except Exception:
            pass
        raise _Fatal('HTTP 429/503：探测阶段多次限流，稍后重试')
    except urllib.error.HTTPError as e:
        code = getattr(e, 'code', 0)
        if code in (412, 416):
            # 兜底：不带 Range，完整契约重探一次，取 Content-Length
            try:
                r2 = _open(url, headers, None, timeout)
                with r2:
                    cl = _hget(r2.headers, 'Content-Length', '')
                    total = int(cl) if cl.isdigit() else 0
                    r2.read(1)  # 确认鉴权过
                if total > 0:
                    return False, total
            except Exception:
                pass
        raise classify_http(e)
    except Exception as e:
        raise _Fatal('连接失败：%s' % type(e).__name__)
    with r:
        cr = _hget(r.headers, 'Content-Range', '')
        cl = _hget(r.headers, 'Content-Length', '')
        total = 0
        if cr and '/' in cr:
            try:
                total = int(cr.rsplit('/', 1)[1])
            except Exception:
                pass
        if not total and cl:
            try:
                total = int(cl)
            except Exception:
                pass
        ranged = (getattr(r, 'status', 0) == 206) or cr.startswith('bytes ')
        _record(obs, 'range首探', r)      # v0.5.8 观测（含读 80 字节，不再只 read(1)）
        # v0.5.8 参考实现 fallback：极小 total 疑似错误页 → 无 Range GET 重探真实大小
        if _small_suspicious(total):
            try:
                r2 = _open(url, headers, None, timeout)
                with r2:
                    cl2 = _hget(r2.headers, 'Content-Length', '')
                    total2 = int(cl2) if cl2.isdigit() else 0
                    _record(obs, '无Range复探', r2)
                if total2 > total:
                    obs['复探结论'] = '采用无Range大小 %d（弃 range 极小 %d）' % (total2, total) if obs is not None else ''
                    return False, total2
                if obs is not None:
                    obs['复探结论'] = '无Range未取得更大值，沿用 range total=%d' % total
            except Exception as e:
                if obs is not None:
                    obs['复探结论'] = '无Range复探异常:%s' % type(e).__name__
        return ranged, total


def state_write(state_file, status, done, total):
    """原子写进度状态：STATUS|已下字节|总字节（Kotlin 轮询此文件显示进度/续传）。"""
    if not state_file:
        return
    try:
        tmp = state_file + '.tmp'
        with open(tmp, 'w') as f:
            f.write('%s|%d|%d' % (status, int(done), int(total)))
        os.replace(tmp, state_file)
    except Exception:
        pass


def state_read(state_file):
    """离线自检/续传判定用：读回 (status, done, total) 或 None。"""
    try:
        with open(state_file) as f:
            p = f.read().strip().split('|')
        if len(p) >= 3:
            return p[0], int(p[1]), int(p[2])
    except Exception:
        pass
    return None


class _Progress:
    """后台线程：周期扫描 part 目录求和，写 state 文件。无锁、只读文件大小，开销极低。"""

    def __init__(self, state_file, parts_dir, total, diag=None):
        self.state_file = state_file
        self.parts_dir = parts_dir
        self.total = total
        # 诊断共享字典（主调度循环写，本线程读）：是否206/分片数/并发峰值/限流次数。
        # 让 Kotlin 能一眼看清"16线程是否真并发"——下载慢时一锤定音是单流还是账号限速。
        self.diag = diag if diag is not None else {}
        self._stop = threading.Event()
        # 立即写首帧 DL|0|total：让 Kotlin 首轮轮询就拿到 total>0，进度条显示确定百分比。
        # 否则首写要等 _run 里 wait(0.3s)，叠加 probe 网络耗时，小文件/快网络下常已下完，
        # 进度条始终停在不确定转圈，用户看不到百分比和速度。
        state_write(self.state_file, 'DL', 0, self.total)
        self._t = threading.Thread(target=self._run, daemon=True)
        self._t.start()

    def done_bytes(self):
        try:
            return sum(os.path.getsize(os.path.join(self.parts_dir, n))
                       for n in os.listdir(self.parts_dir) if n.startswith('part'))
        except Exception:
            return 0

    def _write_diag(self):
        """把并发诊断写 side-car .diag 文件：Range|分片数|并发峰值|限流次数|单流原因。
        Kotlin 轮询它，进度区显示"并发 X/Y"，下载慢时可判定是否退化成单流。"""
        if not self.state_file or not self.diag:
            return
        try:
            d = self.diag
            line = 'DIAG|%s|%d|%d|%d|%s' % (
                '206' if d.get('ranged') else '200',
                int(d.get('parts', 0)), int(d.get('peak', 0)),
                int(d.get('throttle', 0)), str(d.get('note', ''))[:80])
            tmp = self.state_file + '.diag.tmp'
            with open(tmp, 'w') as f:
                f.write(line)
            os.replace(tmp, self.state_file + '.diag')
        except Exception:
            pass

    def _run(self):
        while not self._stop.wait(_PROGRESS_INTERVAL):
            self._write_diag()
            if is_paused(self.state_file):
                state_write(self.state_file, 'PAUSE', self.done_bytes(), self.total)
            else:
                state_write(self.state_file, 'DL', self.done_bytes(), self.total)

    def write_diag_now(self):
        """调度循环每次 inflight 变化时主动刷一次，保证峰值/限流及时可见。"""
        self._write_diag()

    def finish(self):
        self._stop.set()
        state_write(self.state_file, 'DONE', self.total, self.total)

    def fail(self):
        self._stop.set()
        state_write(self.state_file, 'ERR', 0, self.total)


def _download_range(url, headers, start, end, part, timeout, state_file=None, start_at=0,
                    budget=None):
    """单片下载：Range 取 [start,end] 追加写 part（续传从 start_at 起，不覆盖已完成字节）。
    每读一块检查暂停标志——暂停即保留已写 part 返回 'PAUSE'，下次可从断点续。

    参考实现容错（L3892 P1）：429/503 不立刻失败，按 min(250<<i,4000)ms 退避重试
    （单预算 budget，默认 _SEG_BUDGET=8）；预算耗尽仍限流则返回 'THROTTLED'
    让主流程减并发后把该片重新排队，而不是整文件失败。"""
    budget = _SEG_BUDGET if budget is None else budget
    mode = 'ab' if start_at > 0 else 'wb'
    try:
        rng = 'bytes=%d-%d' % (start + start_at, end)
        r = _open_retry(url, headers, rng, timeout, budget=budget)
    except _Throttled:
        return 'THROTTLED'           # 限流：上层降并发 + 重排队，part 不重头
    except urllib.error.HTTPError as e:
        return classify_http(e)
    except Exception as e:
        return _Fatal('分片失败：%s' % type(e).__name__)
    try:
        with r, open(part, mode) as fh:
            left = end - (start + start_at) + 1
            while left > 0:
                if state_file and is_paused(state_file):
                    return 'PAUSE'   # 保留 part，写 state 由主流程/轮询负责
                b = r.read(min(_BUF, left))
                if not b:
                    raise IOError('分片提前结束')
                fh.write(b)
                left -= len(b)
        return None
    except _Fatal:
        raise
    except Exception as e:
        return _Fatal('分片失败：%s' % type(e).__name__)


def concurrent_ceiling(nparts, chunks):
    """分片数≠并发数：并发上限钳到用户线程档位，防百度 4MB 分片→301 片全开
    触发 CDN 风控（真机 11% 卡死的根因）。分片边界不变、只在途数受限。"""
    return max(1, min(int(nparts or 1), int(chunks or DEF_CHUNKS)))


def clamp_chunks(chunks, plat_max):
    """平台并发上限（B项·串行化）：高风控平台（quark/uc）并发提交过多会触发
    CDN 412（alist v5.0.18 实证：夸克下载任务串行提交即修复并发 412）。
    把用户线程档位钳到平台上限；plat_max<=0 表示平台无限制、原样返回。
    纯函数便于单测；只降并发峰值，不改分片边界/断点续传语义。"""
    c = int(chunks or DEF_CHUNKS)
    m = int(plat_max or 0)
    if m <= 0:
        return c
    return max(1, min(c, m))


def should_fallback_single(done_bytes, total, errs, nparts):
    """参考实现 AdaptiveDownloadEngine 降级判据：分片模式下一片未成(进度0)且有致命通道
    错误(风控/403/签名)→ 降级单流重试一次。单流只发一个请求、无并发、无分片，绕开
    分片触发的风控，慢但能下完。已下过字节(done>0)不降级——那是暂停/续传，保留分片。
    纯函数，便于离线单测。"""
    return bool(errs) and int(nparts or 0) > 1 and int(done_bytes or 0) == 0 and int(total or 0) > 0


def is_permanent_channel_err(err):
    """403/412/风控/签名类 = 永久通道错，不进 THROTTLED 重排队（重排队只会轰炸同一堵墙）。
    429/503 才是可恢复限流，走限流减并发分支。"""
    s = str(err)
    return any(k in s for k in ('403', '412', 'errno=', '风控', '签名', '直链'))


# ── 批次②：下载引擎底座 4 机制（取证报告 @取链端点取证报告，逐条对齐）──────────────
# v0.5.5 大小一致性校验（纯函数）：直链实际 total 与网盘标注 expected_size 数量级不符
# → 典型会员试看片段/受限文件（真机：标注 1.32GB / 直链 14.6MB）。返回错误串或 ''。
# 容差 10%（容忍元数据/编码微差，只拦数量级）；无标注(expected<=0)不臆断，返回 ''。
SIZE_TOLERANCE = 0.10


def size_mismatch_err(total, expected_size, obs=None):
    total = int(total or 0)
    expected = int(expected_size or 0)
    if total <= 0 or expected <= 0:
        return ''
    if total < expected * (1 - SIZE_TOLERANCE) or total > expected * (1 + SIZE_TOLERANCE):
        msg = ('ERR|SIZE_MISMATCH|直链实际 %.1fMB 与网盘标注 %.1fMB 严重不符，'
               '取到的不是完整原文件（下载链路受限/直链失效）；'
               '可稍后重试或换文件'
               % (total / 1048576.0, expected / 1048576.0))
        # v0.5.8 观测透出：把 probe 实测的 HTTP 状态/响应特征附到文案，供真机一次定位，
        # 不再反复出包盲猜。obs 不含签名 URL（只记录状态/长度/响应体片段）。
        if obs:
            msg += '｜探测诊断[' + '；'.join('%s:%s' % (k, v) for k, v in obs.items()) + ']'
        return msg
    return ''


# 机制1 覆盖校验 verifyCoverage：按 start 排序扫相邻区间找缺口（参考实现 @L0001462）。
def verify_coverage(ranges, total):
    """ranges=[(start,end),...]（闭区间）→ (是否完整覆盖[0,total-1], 缺口[(s,e),...])。
    参考实现 AdaptiveDownloadEngine#verifyCoverage @L0001462：排序→LongRange.until→缺口列表。
    纯函数，不碰 I/O。"""
    rs = sorted((int(s), int(e)) for s, e in (ranges or []))
    if not rs or int(total or 0) <= 0:
        return False, [(0, max(0, int(total or 0) - 1))]
    gaps = []
    cur = 0
    for s, e in rs:
        if s > cur:
            gaps.append((cur, s - 1))
        if e >= cur:
            cur = e + 1
    if cur < int(total):
        gaps.append((cur, int(total) - 1))
    return (len(gaps) == 0), gaps


# 机制2 内容指纹续传：取前 2 片各 64KB 与服务端比对（参考实现 @L0101758）。
FP_PREFIX = 64 * 1024          # 参考实现 64KB 前缀
FP_TAKE = 2                    # 只取前 2 片


def resume_by_fingerprint(local_prefixes, remote_prefixes):
    """分片续传决策：本地前 2 片各 64KB 与服务端同位置前缀比对（参考实现 @L0101758）。
    返回 'MATCH'（全等可续）/'MISMATCH'（内容变了，作废重下）/'UNVERIFIABLE'（服务端
    不给前缀，退原 sizes 判定）/'NOT_ATTEMPTED'（无分片）。纯函数便于单测。"""
    if not local_prefixes:
        return 'NOT_ATTEMPTED'
    if not remote_prefixes or len(remote_prefixes) < len(local_prefixes):
        return 'UNVERIFIABLE'
    for lp, rp in zip(local_prefixes[:FP_TAKE], remote_prefixes[:FP_TAKE]):
        if lp != rp:
            return 'MISMATCH'
    return 'MATCH'


# 机制3 stall 看门狗：45s 无任何字节 → 重试（参考实现 @L0114789）。
STALL_TIMEOUT = 45             # 秒，参考实现 stall 超时实测值


def is_stalled(last_byte_ts, now, timeout=STALL_TIMEOUT):
    """停顿判定：距上次收到字节超过 timeout 秒视为卡死（参考实现 watchdog @L0114789）。"""
    return float(now) - float(last_byte_ts) >= float(timeout)


# 机制4 401/403/410 鉴权时效单独口径（参考实现 @L0114211）。
def is_auth_expiry_err(err):
    """401/403/410 = 授权时效失败（参考实现单独重试口径 @L0114211），与限流区分。"""
    s = str(err)
    return any(k in s for k in ('401', '403', '410', '过期', 'AUTH|'))


# ── v0.5.0 参考实现登录态四机制（照搬参考实现，全部纯函数可离线单测）──────────────────
# 源码依据（子代理逐行实证，PROGRESS.md 查证里程碑）：
#   ①Cookie 新鲜度：QuarkApi.kt:44-73 setOrReplace/mergeFromSetCookies、:806-814 每次响应合并回写
#   ②取链时刻头固化：TurboDownloadManager.kt:976/1034/1038 requestHeadersJson+taskHeaders
#   ③换链只换 Cookie 保留 UA/Referer：QuarkTaskRefresher.kt:64；size 双校验 :57/:60
#   ④UA 降级：TurboDownloadManager.kt:498-502（具体 curl/aria2 串在外部 aar，无法判定）
# 三态：沙箱无真账号 Cookie，四机制端到端能否根治真机 403 无法验证；此处只落地可证的纯逻辑。
_TRACKED_COOKIES = ('__puus', '__pus')


def set_or_replace_cookie(cookie, name, value):
    """cookie 串设一个 key：存在则覆盖（保序），否则追加（参考实现 setOrReplace 等价）。"""
    parts = [p.strip() for p in (cookie or '').split(';') if p.strip()]
    prefix = name + '='
    for i, p in enumerate(parts):
        if p.startswith(prefix):
            parts[i] = prefix + value
            break
    else:
        parts.append(prefix + value)
    return '; '.join(parts)


def merge_from_setcookies(original, setcookies):
    """响应 Set-Cookie 的新鲜 __puus/__pus 合并回原 Cookie（参考实现 mergeFromSetCookies 等价）。
    只动白名单 key；setcookies 支持单串或列表；无过期判断（参考实现同，约 3h 靠每次响应刷新）。"""
    merged = original or ''
    if isinstance(setcookies, str):
        setcookies = [setcookies]
    for sc in setcookies or []:
        kv = str(sc).split(';', 1)[0].strip()
        eq = kv.find('=')
        if eq <= 0:
            continue
        name, value = kv[:eq], kv[eq + 1:]
        if name in _TRACKED_COOKIES:
            merged = set_or_replace_cookie(merged, name, value)
    return merged


def without_puus(cookie):
    """剥掉 __puus（参考实现 withoutPuus 等价，强制刷新会话时用）。"""
    return '; '.join(p.strip() for p in (cookie or '').split(';')
                     if p.strip() and not p.strip().startswith('__puus='))


def bind_link_headers(url, headers, cookie, size=0, fid=''):
    """固化取链时刻请求头（参考实现 requestHeadersJson/taskHeaders 等价）。
    返回 meta dict：UA/Referer 原样保留，Cookie 用取链时刻的 cookie。"""
    h = dict(headers or {})
    if cookie:
        h['Cookie'] = cookie
    return {'url': url or '', 'headers': h, 'cookie': cookie or '',
            'size': int(size or 0), 'fid': fid or ''}


def rebind_cookie(meta, new_cookie):
    """换链时只换 Cookie、保留 UA/Referer（参考实现 QuarkTaskRefresher.kt:64 等价）。"""
    out = dict(meta or {})
    h = dict(out.get('headers') or {})
    h['Cookie'] = new_cookie or ''
    out['headers'] = h
    out['cookie'] = new_cookie or ''
    return out


def should_clear_parts(old_total, new_total, auth_err):
    """换链后是否清片（参考实现 stable key 复用分片 + expectedSize 双校验等价）。
    鉴权时效失败 + 新旧 size 一致且已知 → 同一文件新直链，按字节续传不清片；
    size 变化或未知 → 旧片作废（参考实现 expectedSize 双校验 :57/:60）。"""
    if not auth_err:
        return False
    if old_total and new_total and int(old_total) == int(new_total):
        return False
    return True


_CURL_UA = 'curl/8.4.0'  # 通用公开 curl UA；参考实现具体 curl/aria2 串在外部 aar 无法判定，不臆造


def fallback_ua(ua, attempt=0):
    """403 后 UA 降级骨架（参考实现 TurboDownloadManager.kt:498-502 等价）：
    首次用原 UA，重试(attempt>=1)降级到通用 curl UA，只降一次。
    三态：参考实现具体串无法判定，真机未验证，不宣称根治。"""
    return _CURL_UA if int(attempt or 0) >= 1 else (ua or _CURL_UA)


def sha256_file(path):
    """v0.7.14 P0-4：下载完成后内容完整性校验（纯函数，沙箱可单测）。返回 64 位小写 hex。"""
    import hashlib
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        while True:
            b = fh.read(_BUF)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def download(url, dest, headers, timeout=DEF_TIMEOUT, chunks=DEF_CHUNKS,
             resume=False, state_file=None, part_dir=None, max_seg=0, owner='',
             _single_fallback=False, expected_size=0, expected_sha256=''):
    """取链后下载主入口。分片独立 part + 进度 state + 断点续传，一次机制三用。

    resume=True 且 part 文件大小与期望一致 → 跳过该片（继续上次进度）。
    完成后按顺序合并 part → dest，写 state=DONE。失败写 state=ERR。
    返回 'ok|<bytes>' 或 'ERR|...'。
    """
    if not url:
        return 'ERR|download_url 为空'
    u = _clean_url(url)
    part_dir = part_dir or (dest + '.parts')
    try:
        os.makedirs(part_dir, exist_ok=True)
    except Exception as e:
        return 'ERR|建分片目录失败：%s' % type(e).__name__

    # ★归属绑定：part/dest 缓存必须与「平台+文件id」绑定。dest 由 fid 前 40 字符
    # 生成，UC/夸克同目录文件 fid 常有共同前缀→dest 碰撞→A 的旧 part/dest 被当成
    # B 的进度复用（"名字对内容不对"/"合并后大小不符"）。owner 不符即作废旧缓存。
    if owner:
        owner_file = os.path.join(part_dir, '.owner')
        old_owner = ''
        try:
            with open(owner_file, 'r') as _f:
                old_owner = _f.read().strip()
        except Exception:
            pass
        if old_owner != owner:
            # 换文件了：清掉所有旧分片 + 旧 dest（旧 dest 内容属于别的文件，不能复用）
            for _fn in os.listdir(part_dir):
                try:
                    os.remove(os.path.join(part_dir, _fn))
                except Exception:
                    pass
            try:
                if os.path.exists(dest):
                    os.remove(dest)
            except Exception:
                pass
            with open(owner_file, 'w') as _f:
                _f.write(owner)

    # 并发诊断：主线程调度器写，_Progress 线程刷到 .diag 文件供 Kotlin 显示。
    diag = {'ranged': 0, 'parts': 0, 'peak': 0, 'throttle': 0, 'note': ''}
    # v0.5.8 探测观测：probe 把首次/复探的 HTTP 状态与响应特征写入，size 不符时透出。
    probe_obs = {}
    try:
        ranged, total = probe(u, headers, timeout,
                              expected_size=int(expected_size or 0), obs=probe_obs)
        diag['ranged'] = 1 if ranged else 0
        if not ranged:
            diag['note'] = 'CDN未返回206，退单流'
    except _Fatal as e:
        state_write(state_file, 'ERR', 0, 0)
        return 'ERR|' + str(e)
    if total <= 0:
        state_write(state_file, 'ERR', 0, 0)
        return 'ERR|探测到 0 字节（文件为空或鉴权被拒）'

    # v0.5.5 大小一致性校验（机制级根治"下到的不是原文件"）：
    # 网盘列表标注 size 与直链实际 total 数量级不符 → 典型是会员试看片段/受限文件
    # （真机实证：官方标注 1.32GB、直链实际 14.6MB）。下载前拦截，不落盘、不写 DONE，
    # 明确 ERR 让用户知道下到的不是原文件，而非静默标记"已完成"。
    _size_err = size_mismatch_err(total, expected_size, obs=probe_obs)
    if _size_err:
        state_write(state_file, 'ERR', 0, 0)
        return _size_err

    # 已完成态：dest 已存在且大小吻合，直接复用（重进页面不重下）
    if os.path.exists(dest):
        try:
            if os.path.getsize(dest) == total:
                state_write(state_file, 'DONE', total, total)
                return 'ok|%d' % total
        except Exception:
            pass

    if ranged and total > 512 * 1024 and chunks > 1:
        n = min(chunks, max(2, total // (512 * 1024)))
        # A项：分片步长向上取整到 CDN 缓存分片(4MB)整数倍——每片起点 i*seg 落在 4MB
        # 边界，命中边缘缓存、减少回源（L20014/L20018 方案原文，此前只写未落地）。
        seg = ((total // n + CDN_ALIGN - 1) // CDN_ALIGN) * CDN_ALIGN
        # 对齐后步长可能让尾部溢出：实际片数按对齐步长重算，起点仍严格 4MB 对齐。
        n = min(n, max(1, (total + seg - 1) // seg))
        # 百度 dlink 单片硬上限 5MB，超了 CDN 直接 403+errno 31326。
        # max_seg>0 时把对齐步长压到上限内并重算片数（起点 i*seg 仍对齐、有界）。
        if max_seg and seg > max_seg:
            seg = int(max_seg)
            n = max(1, (total + seg - 1) // seg)
    else:
        n = 1
        seg = total
    bounds = []
    for i in range(n):
        s = i * seg
        e = (total - 1) if i == n - 1 else (s + seg - 1)
        bounds.append((s, e))

    # 恢复下载前清掉上一轮暂停标志（Kotlin 点"继续"时会 resume=True）
    if state_file:
        pause(state_file, False)
    prog = _Progress(state_file, part_dir, total, diag=diag)
    diag['parts'] = n
    paused = False
    try:
        def work(i, s, e):
            part = os.path.join(part_dir, 'part%d' % i)
            expect = e - s + 1
            have = 0
            if resume and os.path.exists(part):
                try:
                    have = os.path.getsize(part)
                except Exception:
                    have = 0
            if have == expect:
                return None  # 大小精确吻合才算完成片，续传跳过
            if have > expect:
                # 偏大陈旧片（上次不同 total 留下的残留）：从头覆盖重下，绝不整片合并，
                # 否则合并时多出字节→"合并后大小不符"。wb 模式会自动截断旧内容。
                have = 0
            return _download_range(u, headers, s, e, part, timeout,
                                   state_file=state_file, start_at=have)

        # v2.2 动态并发调度（参考实现 throttleDown + 实测速度爬升）：
        # 只有 limiter.cur 个片同时在途；遇 429/503(THROTTLED) 立即并发减半并把该片
        # 重新排队（part 已下字节保留、续传不重头）；窗口内速度达标则缓慢爬回上限。
        # 上限 = 分片数 n，下限 1，保证任何限流下都不断流。
        # 分片数≠并发数：百度 4MB 对齐切成 301 片，若 301 线程全开必被 CDN 风控
        # （真机下到 11% 卡死的根因）。并发上限钳到用户档位 chunks，分片边界不动。
        ceiling = concurrent_ceiling(len(bounds), chunks)
        limiter = AdaptiveLimiter(initial=ceiling, ceiling=ceiling)
        # pending 项：(idx, s, e, requeue_count)；THROTTLED 重排队有上限，防死循环
        pending = [(i, s, e, 0) for i, (s, e) in enumerate(bounds)]
        max_requeue = _SEG_BUDGET
        errs = []
        inflight = {}
        window_start = time.time()
        window_done = 0
        # 机制3 stall 看门狗（参考实现 @L0114789）：任一窗口 45s 内零字节进展 = 卡死。
        # 有进展即刷新 last_progress_ts；卡死时把仍在途的片重排队（part 续传不重头），
        # 连续卡死超预算才判失败——慢网/暂停不算卡死（暂停单独走 _Paused 分支）。
        last_progress_ts = time.time()
        stall_count = 0
        with ThreadPoolExecutor(max_workers=ceiling) as ex:
            def pump():
                while pending and len(inflight) < limiter.cur:
                    idx, s, e, rq = pending.pop(0)
                    inflight[ex.submit(work, idx, s, e)] = (idx, s, e, rq)
                # 并发峰值 = 实际同时在途片数（判定16线程是否真并发的关键证据）
                if len(inflight) > int(diag.get('peak', 0)):
                    diag['peak'] = len(inflight)
                    prog.write_diag_now()

            pump()
            while inflight:
                done_set, _ = wait(inflight, return_when=FIRST_COMPLETED)
                for fu in done_set:
                    idx, s, e, rq = inflight.pop(fu)
                    r = fu.result()
                    if r == 'PAUSE':
                        paused = True
                    elif r == 'THROTTLED':
                        limiter.on_throttle()          # 429/503：并发减半
                        diag['throttle'] = int(diag.get('throttle', 0)) + 1
                        prog.write_diag_now()
                        if rq + 1 <= max_requeue:
                            pending.append((idx, s, e, rq + 1))  # part 续传不重头
                        else:
                            errs.append(_Fatal('HTTP 429/503：分片 %d 重排队 %d 次仍限流' % (idx, max_requeue)))
                    elif r is not None:
                        # r 是 _Fatal（403/412/风控/签名=永久通道错）或非限流失败：
                        # 直接进 errs，绝不重排队——重排队只会轰炸同一堵墙（参考实现教训）。
                        errs.append(r)
                if paused:
                    break
                # 实测速度采样：窗口内已完成字节 >0 即健康，连续达标缓慢爬回并发
                now = time.time()
                cur_done = prog.done_bytes()
                speed = (cur_done - window_done) / (now - window_start) if now > window_start else 0
                if speed > 0:
                    limiter.on_sample(speed)
                    last_progress_ts = now              # 有字节进账，看门狗重新计时
                    stall_count = 0
                else:
                    limiter.on_stall()                  # 速度归零退一档
                    # 看门狗：45s 无任何字节进展。未暂停且在途片仍活着 → 视为卡死，
                    # 把在途片重排队续传；连续卡死达预算(8)判失败，避免无限空转。
                    if is_stalled(last_progress_ts, now):
                        stall_count += 1
                        diag['note'] = 'stall看门狗触发%d次' % stall_count
                        prog.write_diag_now()
                        if stall_count >= _SEG_BUDGET:
                            errs.append(_Fatal('下载停滞超 %ds（%d 次看门狗），已中止' %
                                               (STALL_TIMEOUT, stall_count)))
                            break
                        # 在途片全部退回 pending 重排队，part 字节保留续传
                        for fu, meta in list(inflight.items()):
                            fu.cancel()
                            pending.append(meta)
                        inflight.clear()
                        last_progress_ts = now
                window_start, window_done = now, cur_done
                pump()
            if errs:
                # 参考实现 AdaptiveDownloadEngine 降级单流：分片模式下「一片未成」(done=0)且
                # 致命通道错(风控/403)→ 清旧片，降为单流重试一次。单流无并发/无分片，
                # 绕开分片触发的风控，慢但能下完。只对首次生效(_single_fallback 防递归)。
                if (not _single_fallback and n > 1
                        and should_fallback_single(prog.done_bytes(), total, errs, n)):
                    import shutil
                    shutil.rmtree(part_dir, ignore_errors=True)   # 旧片属于失败直链，作废
                    diag['note'] = '分片全失败，降级单流重试'
                    prog.fail()
                    return download(url, dest, headers, timeout=timeout, chunks=1,
                                    resume=False, state_file=state_file, part_dir=part_dir,
                                    max_seg=0, owner=owner, _single_fallback=True,
                                    expected_size=expected_size)
                # 机制4：鉴权时效失败(401/403/410)单独口径（参考实现 @L0114211）——
                # 明确告知"授权过期"，不再和其它致命错混为一谈。不重排队（永久通道错）。
                if errs and any(is_auth_expiry_err(e) for e in errs):
                    diag['note'] = '鉴权时效失败'
                raise errs[0]

        if paused:
            # 暂停：不合并、不写 DONE；part 全保留，state 写 PAUSE
            prog._stop.set()
            state_write(state_file, 'PAUSE', prog.done_bytes(), total)
            return 'PAUSE|%d' % prog.done_bytes()

        # 机制1 覆盖校验（参考实现 verifyCoverage @L0001462）：合并前按 part 实际字节
        # 构造区间，校验是否无缝覆盖 [0,total-1]。有缺口绝不写坏文件——直接报错，
        # 让上层清片重取链；总大小吻合但内容错位（缺口+越界抵消）只有区间校验能抓。
        if n > 1:
            ranges = []
            for i, (s, e) in enumerate(bounds):
                part = os.path.join(part_dir, 'part%d' % i)
                try:
                    have = os.path.getsize(part)
                except OSError:
                    have = 0
                if have > 0:
                    ranges.append((s, s + have - 1))
            covered, gaps = verify_coverage(ranges, total)
            if not covered:
                raise _Fatal('分片覆盖不完整：缺 %d 段（%s），拒绝合并坏文件'
                             % (len(gaps), str(gaps[:2])))

        with open(dest, 'wb') as out:
            for i in range(n):
                part = os.path.join(part_dir, 'part%d' % i)
                with open(part, 'rb') as fh:
                    while True:
                        b = fh.read(_BUF)
                        if not b:
                            break
                        out.write(b)
        got = os.path.getsize(dest)
        if got != total:
            raise _Fatal('合并后大小不符 %d/%d' % (got, total))
        # v0.7.14 P0-4：可选 SHA-256 内容校验（调用方给了期望值才验，默认空向后兼容）
        if expected_sha256:
            _digest = sha256_file(dest)
            if _digest.lower() != str(expected_sha256).strip().lower():
                try:
                    os.remove(dest)
                except Exception:
                    pass
                raise _Fatal('SHA-256 校验不符（内容损坏或被替换），已删除坏文件: %s' % _digest[:16])
        # 鉴权失败识别：登录态失效时 CDN 返回 HTML 错误页而非媒体，若存成视频
        # 会导致播放器报 ERROR_CODE_IO_UNSPECIFIED 黑屏。检测文件头，是 HTML 就
        # 判失败并删掉坏文件，把真实原因（登录态失效）报给用户，而不是报 ok。
        try:
            with open(dest, 'rb') as _fh:
                _head = _fh.read(512).lstrip()[:16].lower()
            if _head.startswith((b'<html', b'<!doctype', b'<?xml')):
                try:
                    os.remove(dest)
                except Exception:
                    pass
                raise _Fatal('下载到的是网页错误页而非文件，登录态可能已失效，请重新绑定 cookie')
        except OSError:
            pass
    except _Fatal as e:
        prog.fail()
        return 'ERR|' + str(e)
    except Exception as e:
        prog.fail()
        return 'ERR|%s：%s' % (type(e).__name__, str(e).split(':')[0][:80])
    else:
        prog.finish()   # 仅成功写 DONE；暂停/失败分别写 PAUSE/ERR
    return 'ok|%d' % total


if __name__ == '__main__':
    print('dl_engine ready: chunks=%d timeout=%d retry=%d progress=%.1fs'
          % (DEF_CHUNKS, DEF_TIMEOUT, RETRY, _PROGRESS_INTERVAL))
