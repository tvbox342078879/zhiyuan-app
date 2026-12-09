# -*- coding: utf-8 -*-
"""统一判活引擎（provider 注册表 + 三态铁律）。

统一入口：judge(url) -> {"state":alive|dead|unknown, "detail":中文原因, "provider":判据名, "stateZh":中文, "deathCause":死因分型}
可扩展：
  - 新增网盘 = 在 PAN_DOMAINS 加一行 (域名片段, 品牌名)
  - 新增判据 = 注册一个 judge 函数到 JUDGES + 在 _route 加匹配
  - 新增分类 = 只改 _route，主流程零改动
三态铁律：看不懂一律 UNKNOWN，永不凭一次探测判 DEAD（NIST 实测工具准确率仅 87.6%~93.4%）。
v0.7.74 移植 probe-hub 判据思想（非搬库脚本）：直链走 Range 真出流探测 + death_cause 死因分型；
分型只归类原因不改判定，端侧零发版（端侧只读 state/detail/provider/stateZh，新增 deathCause 为可选字段）。
"""
import json
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

ALIVE, DEAD, UNKNOWN = "alive", "dead", "unknown"
STATE_ZH = {ALIVE: "存活", DEAD: "失效", UNKNOWN: "无法判定"}

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36")
TIMEOUT = 12
RETRY_TIMEOUT = 30
MAX_WORKERS = 8

# 页面正文明确说失效才算 DEAD（保守：宁可 UNKNOWN 也不误杀）
DEAD_MARKERS = (
    "分享已失效", "链接已失效", "文件已删除", "资源不存在", "页面不存在",
    "分享不存在", "该分享已", "已过期", "链接不存在", "文件不存在",
    "404 not found", "page not found", "this file is no longer",
)
# 需登录/权限 → UNKNOWN，不算死
LOGIN_MARKERS = ("请先登录", "登录后查看", "需要登录", "sign in", "log in", "passport")
UNKNOWN_CODES = (401, 403, 405, 412, 429)
DEAD_CODES = (404, 410)

# ── 网盘域名注册表：覆盖在册 12 家中可客观判的 9 家（新增一家只加一行）──
PAN_DOMAINS = (
    ("pan.baidu.com", "百度网盘"),
    ("pan.quark.cn", "夸克网盘"),
    ("drive.uc.cn", "UC网盘"),
    ("123pan.com", "123云盘"),
    ("123pan.cn", "123云盘"),
    ("123684.com", "123云盘"),
    ("cloud.189.cn", "天翼云盘"),
    ("115.com", "115网盘"),
    ("alipan.com", "阿里云盘"),
    ("aliyundrive.com", "阿里云盘"),
    ("pan.xunlei.com", "迅雷云盘"),
    ("yun.139.com", "移动云盘"),
)
# 尾巴：一律 UNKNOWN，不自动判死（新增小众盘只加一行）
TAIL_DOMAINS = (
    "lanzou", "ilanzou", "guangyapan", "magnet:", "thunder://",
)
# v0.7.74 真出流：带这些扩展名的直链走 Range 探测（bytes=0-1023 真出字节才算活）。
# 网盘分享页（pan.baidu.com/xxx.mp4 这类）由 _route 先匹配网盘域名，不落这里。
DIRECT_EXT = (
    ".mp4", ".mkv", ".mov", ".avi", ".flv", ".webm", ".ts",
    ".zip", ".rar", ".7z", ".tar", ".gz",
    ".apk", ".pdf", ".exe", ".dmg", ".iso",
    ".mp3", ".m4a", ".flac", ".wav",
)


def _fetch(url, timeout=TIMEOUT):
    """GET 探测（urllib 自动跟随 3xx），返回 (final_url, status, body_head)。"""
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
    })
    resp = urllib.request.urlopen(req, timeout=timeout)
    raw = resp.read(65536)
    return resp.geturl(), getattr(resp, "status", resp.getcode()), raw.decode("utf-8", "replace")


def _probe_stream(url, timeout=TIMEOUT):
    """v0.7.74 真出流探测：发 Range: bytes=0-1023，验证能否拿到实际字节。

    借鉴 probe-hub livecheck「真出流才算活」——不凭一次 HTTP 200 页面就判活。
    返回 (status, bytes_len, content_type)；异常由调用方按三态铁律兜 UNKNOWN。
    """
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Range": "bytes=0-1023",
        "Accept": "*/*",
    })
    resp = urllib.request.urlopen(req, timeout=timeout)
    raw = resp.read(1024)
    ctype = resp.headers.get("Content-Type", "")
    return getattr(resp, "status", resp.getcode()), len(raw), ctype


def _classify_stream(status, nbytes, ctype):
    """真出流三态分类：206/200 且真拿到字节→ALIVE；404/410→DEAD；其余→UNKNOWN。"""
    if status in DEAD_CODES:
        return DEAD, "直链 HTTP %d" % status
    if status in UNKNOWN_CODES:
        return UNKNOWN, "直链需登录/反爬 HTTP %d" % status
    if status >= 500:
        return UNKNOWN, "直链服务端错误 HTTP %d" % status
    # 206 Partial：Range 被接受且真出字节 → 最强"活"证据
    if status == 206 and nbytes > 0:
        return ALIVE, "真出流 %d 字节" % nbytes
    # 200：部分服务器忽略 Range 头，仍返回全文；要求真拿到字节且非 HTML 页面
    if status == 200 and nbytes > 0 and "html" not in ctype.lower():
        return ALIVE, "真出流 %d 字节" % nbytes
    if 200 <= status < 400 and ("html" in ctype.lower() or nbytes == 0):
        return UNKNOWN, "直链返回页面/空内容"
    return UNKNOWN, "直链 HTTP %d" % status


def _classify(url, status, body, final_url):
    """统一三态分类：死哨兵→DEAD，需登录/反爬/异常→UNKNOWN，正常→ALIVE。"""
    low = (body or "").lower()
    head = (final_url or url).lower()
    if status in DEAD_CODES:
        return DEAD, "HTTP %d" % status
    if status in UNKNOWN_CODES:
        return UNKNOWN, "需登录/反爬 HTTP %d" % status
    if status >= 500:
        return UNKNOWN, "服务端错误 HTTP %d" % status
    if any(m in low for m in DEAD_MARKERS):
        return DEAD, "页面提示失效"
    if any(m in low for m in LOGIN_MARKERS) or any(m in head for m in ("login", "passport", "signin")):
        return UNKNOWN, "需登录"
    if 200 <= status < 400:
        if len((body or "").strip()) < 32:
            return UNKNOWN, "空内容/需JS"
        return ALIVE, "HTTP %d" % status
    return UNKNOWN, "HTTP %d" % status


# ── 判据函数注册表：新增判据 = 注册一个 judge 函数 ──
def _judge_pan(url, brand):
    """网盘：保守判据，只认页面明确失效提示；需登录/反爬一律 UNKNOWN。"""
    try:
        final, status, body = _fetch(url)
    except urllib.error.HTTPError as ex:
        final, status, body = url, ex.code, ""
    except Exception:
        try:
            final, status, body = _fetch(url, RETRY_TIMEOUT)
        except Exception:
            return UNKNOWN, "超时/无法连接"
    state, detail = _classify(url, status, body, final)
    return state, ("%s·%s" % (brand, detail)) if state != ALIVE else detail


def _judge_web(url):
    """网站/书签/官池：GET 跟随 3xx；空内容/需登录 UNKNOWN。"""
    try:
        final, status, body = _fetch(url)
    except urllib.error.HTTPError as ex:
        final, status, body = url, ex.code, ""
    except Exception:
        try:
            final, status, body = _fetch(url, RETRY_TIMEOUT)
        except Exception:
            return UNKNOWN, "超时/无法连接"
    return _classify(url, status, body, final)


def _judge_direct(url):
    """v0.7.74 直链：Range 真出流探测；网络异常按三态铁律兜 UNKNOWN（不误判死）。"""
    try:
        status, nbytes, ctype = _probe_stream(url)
    except urllib.error.HTTPError as ex:
        status, nbytes, ctype = ex.code, 0, ""
    except Exception:
        try:
            status, nbytes, ctype = _probe_stream(url, RETRY_TIMEOUT)
        except Exception:
            return UNKNOWN, "超时/无法连接"
    return _classify_stream(status, nbytes, ctype)


def _judge_tail(url):
    return UNKNOWN, "小众/杂链，人工复核"


JUDGES = {"pan": _judge_pan, "web": _judge_web, "tail": _judge_tail, "direct": _judge_direct}


def death_cause(state, detail):
    """死因分型（借鉴 probe-hub death_cause 思想，网盘语境重分类）。

    铁律：只归类原因、不改判定、不产生新结论（对齐 livecheck.py:606 三态契约）。
    返回中文死因标签；ALIVE 无死因返回空串。分型给端侧「为什么」用，判活仍看 state。
    """
    if state == ALIVE:
        return ""
    d = (detail or "").lower()
    if state == UNKNOWN:
        if "超时" in d or "无法连接" in d:
            return "网络不可达"
        if "5" in d and "服务端" in d:
            return "服务端故障"
        # 先特殊后一般：412/429/反爬比泛化"需登录"更具体（对齐探源司 death_cause 判据顺序）
        if "反爬" in d or "412" in d or "429" in d:
            return "反爬拦截"
        if "需登录" in d:
            return "需登录"
        if "空内容" in d or "js" in d:
            return "需渲染/空内容"
        if "小众" in d or "杂链" in d:
            return "人工复核"
        return "未定·网络"
    # DEAD
    if "404" in d or "410" in d:
        return "资源已删除"
    if "提示失效" in d or "过期" in d:
        return "分享已过期"
    return "已失效"


def _route(url):
    """统一路由：尾巴→网盘→网站。新增分类只改这里。"""
    u = str(url or "").strip().lower()
    if not u.startswith(("http://", "https://")):
        return "tail", None
    for d in TAIL_DOMAINS:
        if d in u:
            return "tail", None
    for d, brand in PAN_DOMAINS:
        if d in u:
            return "pan", brand
    # v0.7.74 直链：路径以文件扩展名结尾 → 真出流探测（在 web 之前）
    path = u.split("?", 1)[0].split("#", 1)[0]
    if any(path.endswith(ext) for ext in DIRECT_EXT):
        return "direct", None
    return "web", None


def judge(url):
    """统一入口：三态 + 中文原因 + 判据名。看不懂一律 unknown。"""
    kind, brand = _route(url)
    try:
        if kind == "pan":
            state, detail = _judge_pan(url, brand)
        elif kind == "direct":
            state, detail = _judge_direct(url)
        elif kind == "tail":
            state, detail = _judge_tail(url)
        else:
            state, detail = _judge_web(url)
    except Exception as ex:
        state, detail = UNKNOWN, "探测异常:" + type(ex).__name__
    return {"state": state, "detail": detail, "provider": kind,
            "stateZh": STATE_ZH.get(state, "无法判定"),
            "deathCause": death_cause(state, detail)}


def judge_batch(items, max_workers=MAX_WORKERS):
    """批量判活：items=[{"id":..,"link":..}]，并发限流，返回同序 results。"""
    items = items or []
    results = [None] * len(items)

    def work(i, it):
        r = judge(it.get("link", ""))
        r["id"] = it.get("id", "")
        return i, r

    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        futures = [ex.submit(work, i, it) for i, it in enumerate(items)]
        for fu in as_completed(futures):
            try:
                i, r = fu.result()
                results[i] = r
            except Exception:
                pass
    return [r for r in results if r]


# ══════════════════════════════════════════════════════════════════
# 四态引擎 v3（2026-12-09 新增，服务音源/直链场景；v1 三态全部保留）
# 为什么加：三态分不出「端点活着」与「能拿出音频」；61 条真值集回放证实
#   19 条 alive 里只有 5 条真能出字节，其余只是回了 200。
# 铁律不变：看不懂一律 unknown；dead 仍只认 404/410。
# ══════════════════════════════════════════════════════════════════
PLAYABLE = "playable"
STATE_ZH4 = {PLAYABLE: "可播放", ALIVE: "端点存活",
             UNKNOWN: "无法判定", DEAD: "失效"}

# 音频/视频容器魔数（不看 Content-Type，服务端会说谎）
_BIN_EXT4 = (".flac", ".mp3", ".m4a", ".aac", ".wav", ".ogg", ".mp4", ".m3u8")
_CONFIG_HINT = (".json", "/rconfig", "versionh2", "init.conf", "/config")
_API_HINT = (".php", ".aspx", "/api/", "api.php", "geturl", "resolve",
             "musicu.fcg", "/v4s/url/")
_BIZ_MARKERS = ("请输入", "缺少", "无版权", "暂无", "未找到", "not found", "invalid",
                "无数据", "参数错误", "不支持", "rate limit", "频繁", "请提供")
_URL_KEYS = ("url", "link", "src", "play_url", "playUrl")


def _sniff_binary(raw):
    """按首字节判容器，绕开 content-type 与扩展名。"""
    if not raw or len(raw) < 4:
        return None
    if raw[:4] == b"fLaC":
        return "flac"
    if raw[:3] == b"ID3" or (raw[0] == 0xFF and (raw[1] & 0xE0) == 0xE0):
        return "mp3/aac"
    if raw[:4] == b"RIFF":
        return "wav"
    if raw[:4] == b"OggS":
        return "ogg"
    if raw[4:8] == b"ftyp":
        return "mp4/m4a"
    if raw.lstrip()[:1] == b"#":
        return "m3u8"
    return None


def _dns_ok(url):
    """域名能否解析：区分「域名废了」与「我这台机器断网」。"""
    import socket
    try:
        from urllib.parse import urlparse
        host = urlparse(url).hostname
        if not host:
            return True
        socket.gethostbyname(host)
        return True
    except Exception:
        return False


def _fetch_range(url, timeout=TIMEOUT):
    """单发 Range 探测，返回 (status, bytes1024, ctype, location)。

    与 _probe_stream 的区别：不抛 HTTPError，把状态码交回调用方分类；
    并取 Location，供解链用。
    """
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Range": "bytes=0-1023", "Accept": "*/*",
    })
    try:
        r = urllib.request.urlopen(req, timeout=timeout)
        raw = r.read(1024)
        return (getattr(r, "status", r.getcode()), raw,
                r.headers.get("Content-Type", ""), r.headers.get("Location"))
    except urllib.error.HTTPError as ex:
        try:
            raw = ex.read(1024)
        except Exception:
            raw = b""
        return (ex.code, raw, ex.headers.get("Content-Type", ""),
                ex.headers.get("Location"))


def _purpose4(url):
    """按用途分流：要直链 / 要配置 / 只看端点。"""
    from urllib.parse import urlparse
    q = (url or "").lower()
    p = (urlparse(url).path or "").lower()
    if any(p.endswith(e) for e in _BIN_EXT4):
        return "audio"
    if any(h in q for h in _CONFIG_HINT):
        return "config"
    if any(h in q for h in _API_HINT):
        return "audio"
    return "endpoint"


def _classify4(status, raw, ctype, purpose):
    """纯分类内核（不联网），供 judge4 与 selftest 共用。

    返回 (state, detail, cause, link)。link 为 JSON 里的直链（未截断），
    由 judge4 决定是否解链 —— 不从 detail 字符串反解，避免截断。
    """
    if status in DEAD_CODES:
        return DEAD, "HTTP %d" % status, "资源已删除", None
    if status in UNKNOWN_CODES:
        return UNKNOWN, "HTTP %d（需鉴权/反爬/限流）" % status, "反爬拦截", None
    if status >= 500:
        return UNKNOWN, "HTTP %d" % status, "服务端故障", None

    kind = _sniff_binary(raw)
    if kind:
        return PLAYABLE, "真出流 %s %d 字节" % (kind, len(raw)), "", None

    txt = (raw or b"").decode("utf-8", "replace")
    stripped = txt.strip()

    # 非 JSON 的中文业务提示：端点活着，参数/曲目不满足 —— 不判死
    if stripped[:1] not in ("{", "[") and any(m in txt for m in _BIZ_MARKERS):
        return ALIVE, "接口活·参数不足：" + stripped[:30], "参数/曲目无效", None

    if stripped[:1] in ("{", "["):
        try:
            obj = json.loads(stripped)
        except Exception:
            obj = None
        if obj is not None:
            found = None
            if isinstance(obj, dict):
                for k in _URL_KEYS:
                    v = obj.get(k)
                    if isinstance(v, str) and v.startswith("http"):
                        found = v
                        break
                d = obj.get("data")
                if not found and isinstance(d, dict):
                    for k in ("url", "link"):
                        if isinstance(d.get(k), str) and d[k].startswith("http"):
                            found = d[k]
                            break
            if found:
                return ALIVE, "回包含链接", "待解链", found
            low = stripped.lower()
            if any(m in low for m in _BIZ_MARKERS):
                return ALIVE, "接口活·业务不满足：" + stripped[:30], "参数/曲目无效", None
            if purpose == "config":
                return ALIVE, "配置有内容 %d 字节" % len(raw), "", None
            return ALIVE, "接口活·回包无直链：" + stripped[:30], "接口无结果", None

    if 200 <= status < 300:
        if len(raw) == 0:
            return UNKNOWN, "空内容", "需渲染/空内容", None
        if "html" in (ctype or "").lower():
            return UNKNOWN, "返回网页非资源", "需渲染/空内容", None
        if purpose == "config":
            return ALIVE, "配置有内容 %d 字节" % len(raw), "", None
        return ALIVE, "HTTP %d %d 字节" % (status, len(raw)), "", None
    return UNKNOWN, "HTTP %d" % status, "未定", None


def judge4(url, _depth=0, _fetch=None):
    """四态入口：解链 + 魔数 + 用途分流 + DNS 分档。_fetch 可注入（自检用）。"""
    _fetch = _fetch or _fetch_range
    purpose = _purpose4(url)
    out = {"state": UNKNOWN, "detail": "", "provider": purpose,
           "stateZh": "", "deathCause": "", "engine": "v3"}

    def fin(state, detail, cause=""):
        out["state"] = state
        out["detail"] = detail
        out["deathCause"] = cause
        out["stateZh"] = STATE_ZH4.get(state, "无法判定")
        return dict(out)

    try:
        status, raw, ctype, loc = _fetch(url)
    except Exception as ex:
        if not _dns_ok(url):
            return fin(UNKNOWN, "DNS 无法解析", "DNS-NXDOMAIN")
        return fin(UNKNOWN, "超时/连接失败:" + type(ex).__name__, "网络不可达")

    # 解链：3xx + Location → 判目标（iAn 旧引擎缺这条，把真 FLAC 判成死）
    if status in (301, 302, 303, 307, 308) and loc and _depth < 2:
        if str(loc).startswith("http"):
            r = judge4(loc, _depth + 1, _fetch)
            r["detail"] = "302→" + r["detail"]
            r["provider"] = purpose + "→" + r["provider"]
            return r
        return fin(UNKNOWN, "302 至非 http 目标", "重定向异常")

    state, detail, cause, link = _classify4(status, raw, ctype, purpose)

    # JSON 里带链接且可播 → 升为 playable（link 未截断）
    if link and _depth < 2:
        r = judge4(link, _depth + 1, _fetch)
        if r["state"] == PLAYABLE:
            return fin(PLAYABLE, "JSON.url→" + r["detail"], "")
        return fin(ALIVE, "回包含链接但目标不可播：" + r["detail"],
                   r["deathCause"] or "链接不可播")
    return fin(state, detail, cause)


def judge4_batch(items, max_workers=1):
    """四态批量：默认串行（并发会打出 429/400 假码，实测 8 处）。"""
    items = items or []
    out = []
    for it in items:
        r = judge4(it.get("link", ""))
        r["id"] = it.get("id", "")
        out.append(r)
    return out
