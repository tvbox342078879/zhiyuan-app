"""测活三态判据内核（端侧本地）。

判据思想移植自内部 probe-hub livecheck + 云端 probe_engine，全部落在设备本地：
- judge_full() 出全判据 JSON：state/stateZh/provider/deathCause/confidence/...
- judge() 复用 judge_full()，仍只返回三态字符串——旧调用链返回类型不变，判据自动升级，
  彻底消除「四步面板裸 HEAD」与「一键测活云端五字段」两套判据不同源。
- probe_features() 原样保留（云盘监测 sig diff 依赖其字段形状）。
- 判据真源内联（DEAD/UNKNOWN 码表 + 网盘域名 + 反爬词），不依赖外部规则文件。
- 纯标准库，Chaquopy 可跑；异常一律 unknown，不伪造、不静默删。

三态不折叠（B-02）：404/410=dead，2xx/3xx=alive，其余（登录/反爬/5xx/超时）=unknown。
v0.7.77 全量判据升级。
v0.7.87 判不了要说清「为什么判不了」：异常分类（超时/SSL/DNS/连接重置/拒绝/其它）
        + HEAD 失败自动降级 GET 重试（浏览器同款方法，救「能打开却判不了」）。
"""
import json
import re
import socket
import ssl
import http.client
import urllib.request
import urllib.error

_UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36"

# v0.7.87：8s 对移动网络偏紧，HEAD + 握手常在 8s 边缘假超时，误归「网络不可达」。
_TIMEOUT = 12

# 码表真源（对齐 probe_engine.py:34-35）
DEAD_CODES = (404, 410)          # 确证失效
UNKNOWN_CODES = (401, 403, 405, 412, 429, 500, 502, 503, 504)  # 不可硬判死

# 网盘 provider 识别（对齐 probe_engine.py PAN_DOMAINS/TAIL）
_PAN = [
    ("quark", ("pan.quark.cn",)),
    ("baidu", ("pan.baidu.com",)),
    ("aliyun", ("aliyundrive.com", "alipan.com")),
    ("115", ("115.com", "115cdn.com", "115cdn.cn")),
    ("xunlei", ("pan.xunlei.com",)),
    ("lanzou", ("lanzou",)),
    ("tianyi", ("cloud.189.cn",)),
    ("mobile", ("caiyun.139.com",)),
    ("123", ("123pan.com", "123684.com", "123912.com")),
]
_DIRECT_EXT = (".mp4", ".zip", ".apk", ".pdf", ".rar", ".7z", ".mkv", ".mov", ".txt", ".exe")

# 反爬/登录墙关键词（先特殊后一般：验证码 > 登录 > 反爬 > 限流）
_KW = [
    ("captcha", "验证码"), ("verify", "验证码"), ("验证码", "验证码"),
    ("login", "登录"), ("signin", "登录"), ("登录", "登录"), ("passport", "登录"),
    ("412", "反爬"), ("forbidden", "反爬"), ("禁止访问", "反爬"),
    ("rate limit", "限流"), ("too many", "限流"), ("频繁", "限流"),
]
_STATE_ZH = {"alive": "能用", "dead": "已失效", "unknown": "无法判定"}

# v0.7.88：URL 清洗 + InvalidURL 单独归因。
# 用户从 App 复制分享文本时，链接常带空格/中文「提取码」/换行/全角/零宽字符，
# urllib 连 URL 都解析不了就抛 InvalidURL，旧版被归成「网络异常」——判不了还没说清。
_URL_RE = re.compile(r"https?://[A-Za-z0-9\-._~:/?#\[\]@!$&'()*+,;=%]+", re.I)


def normalize_url(raw):
    """从粘贴文本里抠出干净 URL：中文/空格/换行/全角/零宽不在合法字符集，天然截断。
    找不到 http(s) 链接时退回首个非空 token（可能是裸域名/短链）；都空返回空串。"""
    s = (raw or "").strip()
    m = _URL_RE.search(s)
    if m:
        return m.group(0).rstrip(".,;)]}")
    parts = s.split()
    return parts[0] if parts else ""


# v0.7.87：网络层异常 → 人话原因（让「判不了」说清是哪一类）。
_ERR_ZH = {
    "timeout": "连接超时（服务器无响应）",
    "ssl": "TLS/证书握手失败",
    "dns": "域名解析失败（DNS）",
    "reset": "连接被重置（服务端主动断开）",
    "refused": "连接被拒绝",
    "unreachable": "网络不可达（无路由/无网络）",
    "invalid": "链接格式不合法（含空格/中文/隐藏字符）",
}


def _classify_exc(e):
    """把网络异常归类成 (errType, 人话原因)，不笼统折叠成「网络不可达」。
    urllib 会把底层 socket 异常包成 URLError，先解 reason 再判型。"""
    reason = getattr(e, "reason", e)
    s = (str(e) + " " + str(reason)).lower()
    # v0.7.88：URL 本身非法（脏字符/编码失败/无协议头）——不是网络问题，单独归因。
    if isinstance(e, (http.client.InvalidURL, UnicodeEncodeError)) \
            or isinstance(reason, (http.client.InvalidURL, UnicodeEncodeError)) \
            or "control characters" in s or "invalidurl" in s \
            or "unknown url type" in s:
        return "invalid", _ERR_ZH["invalid"]
    if isinstance(reason, (socket.timeout, TimeoutError)) or "timed out" in s:
        return "timeout", _ERR_ZH["timeout"]
    if isinstance(reason, ssl.SSLError) or "ssl" in s or "certificate" in s:
        return "ssl", _ERR_ZH["ssl"]
    if isinstance(reason, socket.gaierror) or "name or service not known" in s \
            or "nodename" in s or "getaddrinfo" in s:
        return "dns", _ERR_ZH["dns"]
    if isinstance(reason, ConnectionResetError) or "reset by peer" in s \
            or "connection reset" in s or "broken pipe" in s:
        return "reset", _ERR_ZH["reset"]
    if isinstance(reason, ConnectionRefusedError) or "refused" in s:
        return "refused", _ERR_ZH["refused"]
    if isinstance(reason, OSError) and getattr(reason, "errno", None) in (101, 113):
        return "unreachable", _ERR_ZH["unreachable"]
    return "other", "网络异常（%s）" % type(reason).__name__


def _fetch(url, method="HEAD", extra_headers=None, read_body=0):
    """统一发一次请求，异常分类不吞。返回 dict：
    {code, headers, body, errType, errMsg}；errType 空 = 拿到了 HTTP 响应（含 4xx/5xx）。"""
    h = {"User-Agent": _UA}
    if extra_headers:
        h.update(extra_headers)
    try:
        req = urllib.request.Request(url, method=method, headers=h)
        with urllib.request.urlopen(req, timeout=_TIMEOUT) as r:
            body = r.read(read_body) if read_body else b""
            return {"code": r.status, "headers": r.headers, "body": body,
                    "errType": "", "errMsg": ""}
    except urllib.error.HTTPError as e:
        # 拿到了响应，只是状态码是错误码——不是网络异常，errType 留空。
        return {"code": e.code, "headers": e.headers, "body": b"",
                "errType": "", "errMsg": ""}
    except Exception as e:
        et, msg = _classify_exc(e)
        return {"code": 0, "headers": None, "body": b"", "errType": et, "errMsg": msg}


def _provider(url):
    low = (url or "").lower()
    for name, domains in _PAN:
        if any(d in low for d in domains):
            return name
    if low.split("?")[0].endswith(_DIRECT_EXT):
        return "direct"
    return "other"


def _keywords(text):
    """从文本抽关键词集合（去重、有序），只记命中项，不猜测。"""
    low = (text or "").lower()
    got = []
    for needle, tag in _KW:
        if needle.lower() in low and tag not in got:
            got.append(tag)
    return got


def _apply_response(f, res):
    """把一次响应写进特征字典（location/contentType/isHtml）。"""
    hd = res["headers"]
    if hd is not None:
        f["code"] = res["code"]
        f["location"] = hd.get("Location", "") or ""
        ct = hd.get("Content-Type", "") or ""
        f["contentType"] = ct
        f["isHtml"] = "text/html" in ct.lower()
    else:
        f["code"] = res["code"]


def probe_features(url, with_range=False):
    """采判据特征，返回 JSON 字符串（Kotlin 侧 JSONObject 解析）。
    字段形状保持不变：state/code/location/contentType/isHtml/keyword/
    range206/bytes/downloadState；v0.7.87 新增 errType/errMsg/viaMethod（只增不删）。
    异常 → state=unknown + errType 具体原因，不伪造。"""
    if isinstance(with_range, str):
        with_range = with_range == "1"
    raw_url = url or ""
    url = normalize_url(raw_url)
    f = {
        "state": "unknown", "code": 0, "location": "", "contentType": "",
        "isHtml": False, "keyword": [],
        "range206": False, "bytes": 0, "downloadState": "unknown",
        "errType": "", "errMsg": "", "viaMethod": "HEAD",
        "cleanUrl": url, "urlFixed": bool(url) and url != raw_url.strip(),
    }
    if not url:
        f["errType"], f["errMsg"] = "invalid", "链接为空或不含可识别的 http(s) 地址"
        return json.dumps(f, ensure_ascii=False)

    # 1) 先 HEAD（快）：拿到 HTTP 响应就够判 404/403/200。
    res = _fetch(url, "HEAD")
    # 2) HEAD 网络层失败（code=0 且有 errType）→ 降级 GET 重试一次。
    #    浏览器就是 GET，能打开却判不了，多半是 HEAD 被拒/被断，GET 能救回来。
    if res["code"] == 0 and res["errType"]:
        g = _fetch(url, "GET", {"Range": "bytes=0-1023"}, read_body=1024)
        if g["code"] != 0:
            f["viaMethod"] = "GET"
            f["range206"] = (g["code"] == 206)
            f["bytes"] = len(g["body"])
            if g["body"]:
                head = g["body"][:512].decode("utf-8", "ignore")
                if "<html" in head.lower() or "<!doctype" in head.lower():
                    f["isHtml"] = True
                for kw in _keywords(head):
                    if kw not in f["keyword"]:
                        f["keyword"].append(kw)
            _apply_response(f, g)
            res = g
        else:
            # GET 也挂：保留 GET 的异常原因（GET 更代表浏览器真实路径）。
            f["errType"], f["errMsg"] = g["errType"], g["errMsg"]
            _apply_response(f, res)
    else:
        _apply_response(f, res)

    f["keyword"] = list(dict.fromkeys(f["keyword"] + _keywords(
        (f["location"] or "") + " " + (f["contentType"] or ""))))

    # 3) HEAD 成功（2xx/3xx）且要求真出流时，补一次 Range GET 验字节。
    if with_range and f["viaMethod"] == "HEAD" and 200 <= f["code"] < 400:
        g = _fetch(url, "GET", {"Range": "bytes=0-1023"}, read_body=1024)
        if g["code"] != 0:
            f["range206"] = (g["code"] == 206)
            f["bytes"] = len(g["body"])
            head = g["body"][:512].decode("utf-8", "ignore")
            if "<html" in head.lower() or "<!doctype" in head.lower():
                f["isHtml"] = True
            for kw in _keywords(head):
                if kw not in f["keyword"]:
                    f["keyword"].append(kw)

    if f["range206"] and f["bytes"] > 0 and not f["isHtml"]:
        f["downloadState"] = "stream"
    elif "验证码" in f["keyword"]:
        f["downloadState"] = "captcha"
    elif "登录" in f["keyword"]:
        f["downloadState"] = "login"
    elif "限流" in f["keyword"] or f["code"] in (429, 412):
        f["downloadState"] = "limited"
    elif f["isHtml"]:
        f["downloadState"] = "render"

    if f["code"] in DEAD_CODES:
        f["state"] = "dead"
    elif 200 <= f["code"] < 400:
        f["state"] = "alive"
    return json.dumps(f, ensure_ascii=False)


def _refine_state(feat):
    """在 probe_features 三态上做判据精修：假活（200 但登录/反爬 HTML）不报活。
    只降级不升级——HTTP 层拿不到正证据时，不替网盘宣称能用。"""
    state = feat["state"]
    kw = feat["keyword"]
    if state == "alive" and feat["isHtml"] and ("登录" in kw or "验证码" in kw or "反爬" in kw):
        return "unknown"
    if state == "alive" and feat["code"] in UNKNOWN_CODES:
        return "unknown"
    return state


def _death_cause(feat, state):
    """死因分型（先特殊后一般），只归类原因不推翻三态判定。
    v0.7.87：网络层异常优先用 errType 给具体原因，不再笼统「网络不可达或服务异常」。"""
    if state == "alive":
        return ""
    if state == "dead":
        return "资源已删除" if feat["code"] in DEAD_CODES else "链接已失效"
    kw = feat["keyword"]
    code = feat["code"]
    if "验证码" in kw:
        return "验证码拦截"
    if "反爬" in kw or code in (412, 403):
        return "反爬拦截"
    if "限流" in kw or code == 429:
        return "访问被限流"
    if "登录" in kw:
        return "需登录（可能未失效）"
    # 网络层异常：用分类后的具体原因，说清「为什么判不了」。
    err = feat.get("errType") or ""
    if err:
        return feat.get("errMsg") or _ERR_ZH.get(err, "网络异常")
    if code >= 500 or code == 0:
        return "服务端异常（HTTP %s）" % (code or "无响应")
    return "无法判定（不删链接）"


def _confidence(feat, state):
    """置信度：真出流正证据最高，死链码表次之，HTML 假活/无法判定最低。"""
    if state == "alive":
        if feat["range206"] and feat["bytes"] > 0 and not feat["isHtml"]:
            return 0.95
        if feat["isHtml"] or feat["downloadState"] == "render":
            return 0.55          # 只看到页面、没真出流，降置信
        return 0.75
    if state == "dead" and feat["code"] in DEAD_CODES:
        return 0.9
    return 0.3                    # unknown 一律低置信，绝不鼓励据此删链接


def _human(feat, state, provider, cause, conf):
    p = {
        "quark": "夸克网盘", "baidu": "百度网盘", "aliyun": "阿里云盘", "115": "115 网盘",
        "xunlei": "迅雷网盘", "lanzou": "蓝奏云", "tianyi": "天翼云盘", "mobile": "移动云盘",
        "123": "123 网盘", "direct": "直链", "other": "链接",
    }.get(provider, "链接")
    if state == "alive":
        if feat["range206"] and feat["bytes"] > 0 and not feat["isHtml"]:
            return "%s能用：已真下载验证（拿到 %d 字节）" % (p, feat["bytes"])
        return "%s页面能打开，但没验证能否真下载" % p
    if state == "dead":
        return "%s已失效：%s" % (p, cause)
    return "%s无法判定：%s（不删链接）" % (p, cause)


def judge_full(url, with_range=True):
    """全判据 JSON：state/stateZh/provider/deathCause/confidence/detail/detailFull
    + probe_features 全部特征。异常一律 unknown，不伪造。"""
    if isinstance(with_range, str):
        with_range = with_range != "0"
    feat = json.loads(probe_features(url, with_range=with_range))
    provider = _provider(url)
    state = _refine_state(feat)
    cause = _death_cause(feat, state)
    conf = _confidence(feat, state)
    detail = _human(feat, state, provider, cause, conf)
    detail_full = "\n".join([
        "链接：%s" % url,
        "清洗后：%s" % (feat.get("cleanUrl") or url),
        "判定：%s / %s（置信度 %.2f）" % (state, _STATE_ZH[state], conf),
        "死因：%s" % (cause or "无"),
        "厂商：%s" % provider,
        "请求：%s · HTTP：%s · Range206=%s · 字节=%s · HTML=%s" % (
            feat.get("viaMethod", "HEAD"), feat["code"] or "无响应",
            feat["range206"], feat["bytes"], feat["isHtml"]),
        "网络异常：%s" % (feat.get("errMsg") or "无"),
        "关键词：%s" % ("、".join(feat["keyword"]) or "无"),
        "下载态：%s" % feat["downloadState"],
    ])
    out = dict(feat)
    out.update({
        "state": state, "stateZh": _STATE_ZH[state], "provider": provider,
        "deathCause": cause, "confidence": conf, "detail": detail,
        "detailFull": detail_full,
    })
    return json.dumps(out, ensure_ascii=False)


def judge(url):
    """三态判活：复用 judge_full 增强判据，仍只返回字符串——旧调用链零改。"""
    try:
        return json.loads(judge_full(url, with_range=True))["state"]
    except Exception:
        return "unknown"


# ── v0.7.90 全网盘真下载校验：分享页永远是 HTML 壳，HTTP 200 只证明「页面能打开」，
#    证明不了「能下载」。按各平台真实能力分三档验，能验到哪一步就说哪一步，不假装：
#      A 档（真取链验下载）quark/uc：游客取链，有登录态走登录取链，拿到直链才算能下。
#      B 档（验分享有效性）baidu/xunlei：列分享内文件/验提取码，能列出即分享有效（未验下载）。
#      C 档（仅页面）其余平台：明确「该平台暂不支持自动验下载」，不拿页面 200 冒充能下。
_SHARE_RE = [
    (re.compile(r"pan\.quark\.cn/s/([0-9A-Za-z]+)", re.I), "quark"),
    (re.compile(r"drive\.uc\.cn/s/([0-9A-Za-z]+)", re.I), "uc"),
    (re.compile(r"pan\.baidu\.com/s/([0-9A-Za-z_-]+)", re.I), "baidu"),
    (re.compile(r"pan\.xunlei\.com/s/([0-9A-Za-z_-]+)", re.I), "xunlei"),
    (re.compile(r"aliyundrive\.com/s/([0-9A-Za-z]+)", re.I), "ali"),
    (re.compile(r"alipan\.com/s/([0-9A-Za-z]+)", re.I), "ali"),
    (re.compile(r"115\.com/s/([0-9A-Za-z]+)", re.I), "115"),
    (re.compile(r"123pan\.com/s/([0-9A-Za-z_-]+)", re.I), "123"),
    (re.compile(r"123684\.com/s/([0-9A-Za-z_-]+)", re.I), "123"),
    (re.compile(r"123912\.com/s/([0-9A-Za-z_-]+)", re.I), "123"),
    (re.compile(r"cloud\.189\.cn/[st]/([0-9A-Za-z]+)", re.I), "tianyi"),
    (re.compile(r"caiyun\.139\.com/(?:w|share)/i?/?([0-9A-Za-z_-]+)", re.I), "139"),
    (re.compile(r"lanzou[a-z]*\.com/([0-9A-Za-z]+)", re.I), "lanzou"),
    (re.compile(r"ilanzou\.com/s/([0-9A-Za-z]+)", re.I), "ilanzou"),
    (re.compile(r"guangyapan\.com/s/([0-9A-Za-z]+)", re.I), "guangya"),
]
_CODE_RE = re.compile(r"[?&](?:pwd|password|code|passcode)=([0-9A-Za-z]+)", re.I)
_PLAT_ZH = {
    "quark": "夸克网盘", "uc": "UC网盘", "baidu": "百度网盘", "xunlei": "迅雷网盘",
    "ali": "阿里云盘", "115": "115网盘", "123": "123网盘", "tianyi": "天翼云盘",
    "139": "移动云盘", "lanzou": "蓝奏云", "ilanzou": "蓝奏优享", "guangya": "光雅",
}


def _extract_share(clean_url):
    for rx, plat in _SHARE_RE:
        m = rx.search(clean_url or "")
        if m:
            return m.group(1), plat
    return "", ""


def _deep_quark_uc(plat, sid, code, pref):
    """A 档：真取链。先游客，31001/超限且有登录态时改走登录取链。"""
    import pan_shim
    ck = ""
    try:
        ck = pan_shim._load_ck(plat) or ""
    except Exception:
        ck = ""
    r = pan_shim._guest_share_dlink(sid, plat, code)
    u = r[0] if r else ""
    # 游客被拒（需登录）且有登录态 → 用登录链再试一次，这才是「贴了 cookie 就能验」的关键
    if isinstance(u, str) and u.startswith("ERR|") and ck and (
            "31001" in u or "需登录" in u or "login" in u.lower()):
        r2 = pan_shim._login_share_dlink(sid, plat, ck, code)
        if r2 and isinstance(r2[0], str) and not r2[0].startswith("ERR|"):
            r = r2
            u = r2[0]
    return r, u


def _attach_meta(base):
    """v0.7.94：把取链时旁路记下的分享元信息挂到判据结果上（名称/文件数/大小/分享者）。
    pan_shim 拿不到（未打包/非夸克 UC）就留空，UI 显示「未取到名称」，不编造。"""
    try:
        import pan_shim
        m = pan_shim.share_meta()
    except Exception:
        m = {}
    if m:
        base["shareName"] = m.get("name") or m.get("title") or ""
        base["shareOwner"] = m.get("owner") or ""
        base["fileCount"] = int(m.get("files") or 0)
        base["totalSize"] = int(m.get("size") or 0)
    return base


def _baidu_fast(sid):
    """v0.7.98 免登录快检：百度 shorturlinfo 接口（游客可用，一次 HTTP 搞定）。
    实测校准（2026-12-04，2108 条全检 + 1035 条复检）：-9=分享存在（活），
    -21=分享已被取消（死），140=链接无效（死）。返回 (state, detail, owner)，
    state ∈ {'alive','dead',None}，None=无法判定（errno 未知/接口异常由调用方兜底）。"""
    req = urllib.request.Request(
        "https://pan.baidu.com/api/shorturlinfo?appid=250528&shorturl=%s&root=1" % sid,
        headers={"User-Agent": _UA, "Referer": "https://pan.baidu.com/s/" + sid})
    with urllib.request.urlopen(req, timeout=8) as resp:
        d = json.loads(resp.read(65536).decode("utf-8", "replace"))
    e = d.get("errno")
    owner = d.get("share_username") or ""
    if e == -9:
        return "alive", "分享存在（免登录确认，未验提取码）", owner
    if e == -21:
        return "dead", "分享已被取消（来晚啦）", owner
    if e == 140:
        return "dead", "链接无效/不存在", owner
    return None, "shorturlinfo errno=%s %s" % (e, d.get("show_msg") or ""), owner


def _deep_baidu(sid, code, pref):
    """B 档：验分享有效性。v0.7.98 双轨：
    ① 免登录快检（默认）：shorturlinfo 定性，-9→alive(0.75)、-21/140→dead(0.9)；
    ② 贴了百度 cookie：快检 alive 后再走 shareinfo+verify 验提取码，升档 0.85。
    快检接口异常时回落旧路径。返回 (ok, detail, owner)：True/False/None。"""
    import pan_shim
    try:
        st, detail, owner = _baidu_fast(sid)
    except Exception:
        st, detail, owner = None, "", ""
    if st == "dead":
        return False, detail, owner
    ck = ""
    try:
        ck = pan_shim._load_ck("baidu") or ""
    except Exception:
        ck = ""
    if st == "alive" and not ck:
        return True, detail, owner          # 游客：分享存在即 alive（未验提取码）
    if st == "alive" and ck:
        # 有登录态：升级为验码判据
        try:
            ok, shareid, share_uk, _bt, err = pan_shim._pan._baidu_shareinfo(sid, code, ck)
        except Exception as e:
            return True, detail + "；验码异常（%s）" % type(e).__name__, owner
        if not ok:
            return True, detail + "；登录校验未通过（%s）" % (err or "")[:30], owner
        try:
            vok, _stoken, verr = pan_shim._pan._baidu_verify(sid, code, ck, shareid, share_uk)
        except Exception as e:
            return True, detail + "；验码异常（%s）" % type(e).__name__, owner
        if not vok:
            return True, detail + "；提取码校验未通过", owner
        return True, "分享有效、提取码正确（已登录验证）", owner
    # 快检拿不准（None）：回落旧路径
    try:
        ok, shareid, share_uk, _bt, err = pan_shim._pan._baidu_shareinfo(sid, code, ck)
    except Exception as e:
        return None, "百度分享页校验异常（%s）" % type(e).__name__, owner
    if not ok:
        return False, err or "分享页无法定位（链接无效/需登录查看）", owner
    try:
        vok, _stoken, verr = pan_shim._pan._baidu_verify(sid, code, ck, shareid, share_uk)
    except Exception as e:
        return None, "百度提取码校验异常（%s）" % type(e).__name__, owner
    if not vok:
        return None, verr or "提取码校验未通过", owner
    return True, "分享有效、提取码正确（未验下载）", owner


def _deep_xunlei(sid, code, pref):
    """B 档：列分享内文件，能列出即有效 → (ok, detail, n)。不验下载。"""
    import pan_shim
    ck = ""
    try:
        ck = pan_shim._load_ck("xunlei") or ""
    except Exception:
        ck = ""
    try:
        ok, rows, _pct, _root = pan_shim._pan._xunlei_share_files(sid, code, cookie=ck or None)
    except Exception as e:
        return None, "迅雷分享校验异常（%s）" % type(e).__name__, 0
    if not ok:
        return False, str(rows)[:80] or "无法列出分享内容", 0
    n = len(rows or [])
    if n <= 0:
        return False, "分享里没有文件（可能已删除/为空）", 0
    return True, "分享有效：可列出 %d 个文件（未验下载）" % n, n


def judge_deep(url):
    """全平台测活：HTTP 三态 → 按平台能力验到能验的那一步。
    返回结构与 judge_full 一致，新增 deepProbe / deepTier 说明验到哪一档。"""
    base = json.loads(judge_full(url))
    clean = base.get("cleanUrl") or url
    sid, plat = _extract_share(clean)
    if not sid:
        base["deepProbe"] = "跳过：未识别为支持的网盘分享页（无 /s/ 短码）"
        base["deepTier"] = "none"
        return json.dumps(base, ensure_ascii=False)
    code = ""
    m = _CODE_RE.search(clean or "")
    if m:
        code = m.group(1)
    pref = _PLAT_ZH.get(plat, plat)

    # A 档：quark/uc 真取链
    if plat in ("quark", "uc"):
        try:
            r, u = _deep_quark_uc(plat, sid, code, pref)
        except Exception as e:
            _attach_meta(base)
            base["deepProbe"] = "跳过：取链模块不可用（%s）" % type(e).__name__
            base["deepTier"] = "A"
            return json.dumps(base, ensure_ascii=False)
        _attach_meta(base)   # v0.7.94：名字在取链时已拿到，这里挂上（失败分支也带名字）
        base["deepTier"] = "A"
        size = int(r[2] or 0) if len(r) > 2 else 0
        name = r[3] if len(r) > 3 else ""
        if isinstance(u, str) and u.startswith("ERR|"):
            reason = u[4:]
            base["deepProbe"] = "真取链失败：" + reason[:120]
            if "31001" in reason or "需登录" in reason or "login" in reason.lower():
                base["state"], base["stateZh"] = "unknown", "无法判定"
                base["deathCause"] = "下载需登录（游客无权限，页面能打开）"
                base["confidence"] = 0.6
                base["detail"] = "%s页面能打开，但下载要登录账号；贴 cookie 后可复验" % pref
            elif "23018" in reason or "50MB" in reason or "上限" in reason:
                base["state"], base["stateZh"] = "unknown", "无法判定"
                base["deathCause"] = "文件超游客上限（约 50MB），需登录下载"
                base["confidence"] = 0.6
                base["detail"] = "%s文件超过游客可下载上限，登录后才能取" % pref
            elif "分享含文件夹" in reason:
                # v0.7.93 目录型分享：能列到文件夹但没钻到文件（空目录/层数过深）。
                # 分享本身没死，也没验到能下载——归 unknown，不误删。
                base["state"], base["stateZh"] = "unknown", "无法判定"
                base["deathCause"] = "分享是文件夹结构，未取到可下载文件（目录可能为空/过深）"
                base["confidence"] = 0.5
                base["detail"] = "%s分享能打开，但文件夹里没取到可下载文件" % pref
            elif "未找到可下载文件" in reason:
                base["state"], base["stateZh"] = "dead", "已失效"
                base["deathCause"] = "分享里没有可下载文件（可能已删除/为空）"
                base["confidence"] = 0.8
                base["detail"] = "%s分享里没有可下载文件" % pref
            else:
                base["deathCause"] = base.get("deathCause") or ("真取链未通过：" + reason[:40])
                base["detail"] = (base.get("detail") or "") + "（真取链未通过）"
        elif isinstance(u, str) and u.startswith("http"):
            base["state"], base["stateZh"] = "alive", "能用"
            base["deathCause"], base["confidence"] = "", 0.95
            base["deepProbe"] = "真取链成功：%s%s" % (
                name or "(无名)", (" %.1fMB" % (size / 1048576.0)) if size else "")
            base["detail"] = "%s能用：已验证可下载%s%s" % (
                pref, ("（%s）" % name) if name else "",
                (" · %.1fMB" % (size / 1048576.0)) if size else "")
        else:
            base["deepProbe"] = "真取链返回空"
            base["deathCause"] = base.get("deathCause") or "真取链未返回地址"
        base["detailFull"] = (base.get("detailFull") or "") + "\n真取链：" + base.get("deepProbe", "")
        return json.dumps(base, ensure_ascii=False)

    # B 档：baidu/xunlei 验分享有效性
    if plat in ("baidu", "xunlei"):
        _owner = ""
        try:
            if plat == "baidu":
                ok, detail, _owner = _deep_baidu(sid, code, pref)
                _n = 0
            else:
                ok, detail, _n = _deep_xunlei(sid, code, pref)
            if _n:
                base["fileCount"] = int(_n)   # v0.7.94：迅雷能数到文件数就带上
        except Exception as e:
            base["deepProbe"] = "跳过：分享校验模块不可用（%s）" % type(e).__name__
            base["deepTier"] = "B"
            return json.dumps(base, ensure_ascii=False)
        if _owner:
            base["shareOwner"] = _owner       # v0.7.98：百度快检顺带拿到分享者
        base["deepTier"] = "B"
        base["deepProbe"] = detail
        if ok is True:
            base["state"], base["stateZh"] = "alive", "能用"
            # 游客快检只证明分享存在，置信 0.75；登录验码通过升 0.85
            base["confidence"] = 0.75 if "未验提取码" in detail else 0.85
            base["detail"] = "%s：%s" % (pref, detail)
        elif ok is False:
            # 分享已取消/无效/无文件才判 dead；提取码/登录类归 unknown（不误删）
            if "已被取消" in detail or "链接无效" in detail or "没有文件" in detail or "无法定位" in detail:
                base["state"], base["stateZh"] = "dead", "已失效"
                base["confidence"] = 0.9
            else:
                base["state"], base["stateZh"] = "unknown", "无法判定"
                base["confidence"] = 0.6
            base["deathCause"] = detail[:60]
            base["detail"] = "%s：%s" % (pref, detail)
        base["detailFull"] = (base.get("detailFull") or "") + "\n分享校验：" + base["deepProbe"]
        return json.dumps(base, ensure_ascii=False)

    # C 档：其余平台——诚实说明只能验页面，不冒充验下载
    base["deepTier"] = "C"
    base["deepProbe"] = "该平台（%s）暂不支持自动验下载，仅验页面可达" % pref
    if base.get("state") == "alive":
        base["detail"] = "%s页面能打开；该平台暂不支持自动验下载，请登录后到网盘页取链" % pref
    base["detailFull"] = (base.get("detailFull") or "") + "\n真取链：" + base["deepProbe"]
    return json.dumps(base, ensure_ascii=False)


# ── v0.7.92 批量检测：一次粘贴多链接 → 抠净 + 去重 → 并发判活（只验活，不转存）──
_BATCH_MAX = 30      # 单批上限：再多必被对方限流，宁可让用户分两批


def extract_urls(text):
    """从任意粘贴文本抠出全部 http(s) 链接：保序去重、上限 30。返回 JSON。
    与单条 normalize_url 同一正则，不另造口径（中文/空格/全角/零宽天然截断）。"""
    seen = []
    for m in _URL_RE.finditer(text or ""):
        u = m.group(0).rstrip(".,;)]}\"'>")
        if u and u not in seen:
            seen.append(u)
    return json.dumps({"count": len(seen), "urls": seen[:_BATCH_MAX],
                       "dropped": max(0, len(seen) - _BATCH_MAX)}, ensure_ascii=False)


def _baidu_fast_row(u):
    """v0.7.98 批量百度快检行：跳过页面探测，直接 shorturlinfo 一次定性。
    接口拿不准或非百度分享 → 回落 judge_deep 完整判据（三态不折叠）。"""
    try:
        c = normalize_url(u) or u
        sid, plat = _extract_share(c)
        if plat != "baidu" or not sid:
            return None
        st, detail, owner = _baidu_fast(sid)
        row = {"url": u, "platform": "baidu", "cause": "", "name": "",
               "files": 0, "size": 0, "owner": owner}
        if st == "alive":
            row.update(state="alive", detail="百度：%s" % detail, conf=0.75)
            return row
        if st == "dead":
            row.update(state="dead", cause=detail, detail="百度：%s" % detail, conf=0.9)
            return row
    except Exception:
        pass
    raw = judge_deep(u)   # 回落：完整判据（页面探测 + 快检/验码）
    d = json.loads(raw) if isinstance(raw, str) and raw.lstrip().startswith("{") else {}
    return {"url": u, "state": d.get("state", "unknown"), "platform": d.get("provider", ""),
            "cause": d.get("deathCause", ""), "detail": d.get("detail", ""),
            "conf": d.get("confidence", 0.3), "name": d.get("shareName") or "",
            "files": int(d.get("fileCount") or 0), "size": int(d.get("totalSize") or 0),
            "owner": d.get("shareOwner") or ""}


def batch_judge(urls_json, workers=3):
    """批量判活：ThreadPool 并发跑 judge_deep，返回汇总 + 逐条。
    单条异常只把该条记 unknown（如实标注、不据此删链接），不打断整批；结果保序。
    转存/引流不在批量里做——批量转存会把用户网盘填满，且极易被限流。"""
    import concurrent.futures as _cf
    try:
        urls = json.loads(urls_json) if isinstance(urls_json, str) else list(urls_json)
    except Exception:
        return json.dumps({"error": "urls 不是合法 JSON"}, ensure_ascii=False)
    if isinstance(urls, str):
        urls = [urls]
    urls = [u for u in (urls or []) if isinstance(u, str) and u.strip()][:_BATCH_MAX]

    def one(u):
        try:
            raw = judge_deep(u)
            d = json.loads(raw) if isinstance(raw, str) and raw.lstrip().startswith("{") else {}
            return {"url": u, "state": d.get("state", "unknown"),
                    "platform": d.get("provider", ""), "cause": d.get("deathCause", ""),
                    "detail": d.get("detail", ""), "conf": d.get("confidence", 0.3),
                    # v0.7.94：名称/文件数/大小/分享者，让每条结果认得出是哪条分享
                    "name": d.get("shareName") or "", "files": int(d.get("fileCount") or 0),
                    "size": int(d.get("totalSize") or 0), "owner": d.get("shareOwner") or ""}
        except Exception as e:
            return {"url": u, "state": "unknown", "platform": "", "cause": "判据异常：%s" % e,
                    "detail": "该条没跑成，不据此删链接", "conf": 0.3,
                    "name": "", "files": 0, "size": 0, "owner": ""}

    try:
        n = max(1, min(int(workers or 3), 4))
    except Exception:
        n = 3

    # v0.7.98：百度链接走独立快检池（免登录接口轻、可更高并发，防拖慢其他平台）
    def _is_bd(u):
        try:
            _sid, p = _extract_share(normalize_url(u) or u)
            return p == "baidu"
        except Exception:
            return False

    baidu_idx = [i for i, u in enumerate(urls) if _is_bd(u)]
    other_idx = [i for i in range(len(urls)) if i not in set(baidu_idx)]
    rows = [None] * len(urls)

    def _fill(i, fn):
        try:
            rows[i] = fn(urls[i])
        except Exception as e:
            rows[i] = {"url": urls[i], "state": "unknown", "platform": "",
                       "cause": "判据异常：%s" % e, "detail": "该条没跑成，不据此删链接",
                       "conf": 0.3, "name": "", "files": 0, "size": 0, "owner": ""}

    with _cf.ThreadPoolExecutor(max_workers=10) as ex:
        futs = {ex.submit(_fill, i, _baidu_fast_row): i for i in baidu_idx}
        with _cf.ThreadPoolExecutor(max_workers=n) as ex2:
            futs2 = {ex2.submit(_fill, i, one): i for i in other_idx}
            for f in list(futs) + list(futs2):
                f.result()
    alive = sum(1 for r in rows if r["state"] == "alive")
    dead = sum(1 for r in rows if r["state"] == "dead")
    return json.dumps({"count": len(rows), "alive": alive, "dead": dead,
                       "unknown": len(rows) - alive - dead, "rows": rows}, ensure_ascii=False)


# ── 自测：四类样本 + 网络异常分类 + HEAD 降级 GET，monkeypatch urlopen 不真打网盘 ──
def selftest():
    import urllib.request as _urllib

    class _H:
        def __init__(self, d):
            self._d = d
        def get(self, k, default=""):
            return self._d.get(k, default)

    class _R:
        def __init__(self, status, headers=None, body=b""):
            self.status = status
            self.headers = _H(headers or {})
            self._body = body
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False
        def read(self, n=-1):
            return self._body[:n] if n > 0 else self._body

    real = _urllib.urlopen
    results = []

    def run(name, head, ranged, expect_state, expect_cause):
        def fake(req, timeout=None):
            return ranged if req.headers.get("Range") else head
        _urllib.urlopen = fake
        try:
            j = json.loads(judge_full("https://pan.quark.cn/s/" + name))
            ok = j["state"] == expect_state and (expect_cause is None or expect_cause in j["deathCause"])
            results.append((name, ok, j["state"], j["deathCause"], j["confidence"]))
        finally:
            _urllib.urlopen = real

    # 原四类样本
    run("stream", _R(200, {"Content-Type": "application/octet-stream"}),
        _R(206, {"Content-Type": "application/octet-stream"}, b"REALDATA"), "alive", "")
    run("dead", _R(404, {"Content-Type": "text/html"}), _R(404), "dead", "资源已删除")
    run("login", _R(200, {"Content-Type": "text/html"}),
        _R(200, {"Content-Type": "text/html"}, b"<html>please login passport</html>"), "unknown", "登录")
    run("limited", _R(412, {"Content-Type": "text/html"}), _R(412), "unknown", "反爬")

    # v0.7.87 新增：网络异常必须报出具体原因（不再笼统「网络不可达」）
    def run_exc(name, exc, expect_cause):
        def fake(req, timeout=None):
            raise exc
        _urllib.urlopen = fake
        try:
            j = json.loads(judge_full("https://pan.quark.cn/s/" + name))
            ok = j["state"] == "unknown" and expect_cause in j["deathCause"] and j.get("errType")
            results.append((name, ok, j["state"], j["deathCause"], j["errType"]))
        finally:
            _urllib.urlopen = real

    run_exc("t_timeout", socket.timeout("timed out"), "连接超时")
    run_exc("t_ssl", ssl.SSLError("certificate verify failed"), "TLS/证书")
    run_exc("t_dns", socket.gaierror(-2, "Name or service not known"), "域名解析失败")
    run_exc("t_reset", ConnectionResetError(104, "Connection reset by peer"), "连接被重置")
    run_exc("t_refused", ConnectionRefusedError(111, "Connection refused"), "连接被拒绝")

    # HEAD 挂、GET 通：降级 GET 必须救回来（判 alive，viaMethod=GET）
    def fake_head_die(req, timeout=None):
        if req.get_method() == "HEAD" and not req.headers.get("Range"):
            raise ConnectionResetError(104, "Connection reset by peer")
        return _R(200, {"Content-Type": "text/html"}, b"<html>ok page</html>")
    _urllib.urlopen = fake_head_die
    try:
        j = json.loads(judge_full("https://pan.quark.cn/s/headfail"))
        ok = j["state"] == "alive" and j.get("viaMethod") == "GET"
        results.append(("headfail_getrescue", ok, j["state"], j.get("viaMethod"), j["confidence"]))
    finally:
        _urllib.urlopen = real

    # v0.7.88 新增：脏字符粘贴文本必须清洗成真链接后判活（不再 InvalidURL）
    def fake_ok(req, timeout=None):
        return _R(200, {"Content-Type": "text/html"}, b"<html>page</html>")
    _urllib.urlopen = fake_ok
    try:
        dirty = "复制这段内容打开夸克 https://pan.quark.cn/s/3dc913aa4390?pwd=fDVU 提取码：fDVU  "
        j = json.loads(judge_full(dirty))
        ok = j["state"] == "alive" and j.get("urlFixed") is True \
            and j.get("cleanUrl") == "https://pan.quark.cn/s/3dc913aa4390?pwd=fDVU"
        results.append(("dirty_url_clean", ok, j["state"], j.get("cleanUrl"), j.get("urlFixed")))
        # 真实 InvalidURL：清洗后仍非法（无 http 前缀 + 空格），必须归 invalid 而非「网络异常」
        j2 = json.loads(judge_full("not a url at all \u200b"))
        ok2 = j2["state"] == "unknown" and j2.get("errType") == "invalid"
        results.append(("invalid_url_class", ok2, j2["state"], j2.get("errType"), j2["deathCause"]))
    finally:
        _urllib.urlopen = real

    # v0.7.89/90 新增：真取链校验（monkeypatch pan_shim，不真打网盘）
    import sys, types
    fake_shim = types.ModuleType("pan_shim")
    fake_shim._load_ck = lambda plat='quark': ''
    fake_shim._pan = types.SimpleNamespace(
        _baidu_shareinfo=lambda sid, code, ck: (True, '1', '2', 'bt', ''),
        _baidu_verify=lambda sid, code, ck, sid2, uk: (True, 'st', ''),
        _xunlei_share_files=lambda sid, code, cookie=None: (True, [{'id': 'f1'}, {'id': 'f2'}], 'pct', ['f1']),
    )
    _urllib.urlopen = lambda req, timeout=None: _R(200, {"Content-Type": "text/html"}, b"<html>page</html>")

    def run_deep(name, ret, expect_state, expect_cause_kw):
        fake_shim._guest_share_dlink = lambda sid, plat, code='', file_ref='': ret
        fake_shim._login_share_dlink = lambda sid, plat, ck, code='', file_ref='': ret
        sys.modules["pan_shim"] = fake_shim
        try:
            j = json.loads(judge_deep("https://pan.quark.cn/s/abc123?pwd=x1"))
            ok = j["state"] == expect_state and (expect_cause_kw is None or expect_cause_kw in j.get("deathCause", ""))
            results.append((name, ok, j["state"], j.get("deathCause"), j.get("deepProbe", "")[:40]))
        finally:
            sys.modules.pop("pan_shim", None)

    try:
        run_deep("deep_ok", ("https://cdn.example/x?sign=1", {"Referer": "r"}, 1048576, "课件.pdf"), "alive", None)
        run_deep("deep_login", ("ERR|该分享需登录夸克网盘后才能下载（31001）", {}, 0, ""), "unknown", "登录")
        run_deep("deep_limit", ("ERR|该文件超出游客可获取大小上限（约 50MB，23018）", {}, 0, ""), "unknown", "上限")
        run_deep("deep_empty", ("ERR|游客取链未找到可下载文件（分享为空/需指定 file_ref）", {}, 0, ""), "dead", "没有可下载文件")

        # B 档：百度/迅雷验分享有效性
        sys.modules["pan_shim"] = fake_shim
        jb = json.loads(judge_deep("https://pan.baidu.com/s/1abc?pwd=1234"))
        results.append(("deep_baidu_ok", jb["state"] == "alive" and jb.get("deepTier") == "B",
                        jb["state"], jb.get("deepTier"), jb.get("deepProbe", "")[:30]))
        jx = json.loads(judge_deep("https://pan.xunlei.com/s/abc?pwd=12"))
        results.append(("deep_xunlei_ok", jx["state"] == "alive" and "2 个文件" in jx.get("deepProbe", ""),
                        jx["state"], jx.get("deepProbe", "")[:30], jx.get("deepTier")))
        sys.modules.pop("pan_shim", None)

        # v0.7.98 新增：百度免登录快检三态（monkeypatch urlopen 返回 shorturlinfo JSON）
        def run_bd_fast(name, errno, expect_state, kw):
            body = json.dumps({"errno": errno, "show_msg": "m", "share_username": "竹*童影"}).encode()
            _urllib.urlopen = lambda req, timeout=None: _R(200, {"Content-Type": "application/json"}, body)
            sys.modules["pan_shim"] = fake_shim   # 强制 guest（沙箱本机可能存真 cookie，须隔离）
            try:
                j = json.loads(judge_deep("https://pan.baidu.com/s/1bd%s?pwd=zqts" % errno))
                ok = j["state"] == expect_state and (kw is None or kw in j.get("deathCause", "") + j.get("deepProbe", "")) \
                    and j.get("shareOwner") == "竹*童影"
                results.append((name, ok, j["state"], j.get("deathCause") or j.get("deepProbe", "")[:24], j.get("confidence")))
            finally:
                sys.modules.pop("pan_shim", None)
                _urllib.urlopen = real

        run_bd_fast("bd_fast_alive", -9, "alive", "分享存在")
        run_bd_fast("bd_fast_cancel", -21, "dead", "已被取消")
        run_bd_fast("bd_fast_invalid", 140, "dead", "链接无效")

        # v0.7.98：有 cookie 时快检 alive 再验码升档
        fake_shim_ck = types.ModuleType("pan_shim")
        fake_shim_ck._load_ck = lambda plat='baidu': 'CK'
        fake_shim_ck._pan = types.SimpleNamespace(
            _baidu_shareinfo=lambda sid, code, ck: (True, '1', '2', 'bt', ''),
            _baidu_verify=lambda sid, code, ck, sid2, uk: (True, 'st', ''),
        )
        body9 = json.dumps({"errno": -9, "show_msg": "m", "share_username": "竹*童影"}).encode()
        sys.modules["pan_shim"] = fake_shim_ck
        _urllib.urlopen = lambda req, timeout=None: _R(200, {"Content-Type": "application/json"}, body9)
        try:
            j = json.loads(judge_deep("https://pan.baidu.com/s/1bdck?pwd=zqts"))
            ok = j["state"] == "alive" and j.get("confidence") == 0.85 and "提取码正确" in j.get("deepProbe", "")
            results.append(("bd_fast_cookie_verify", ok, j["state"], j.get("deepProbe", "")[:30], j.get("confidence")))
        finally:
            _urllib.urlopen = real
            sys.modules.pop("pan_shim", None)

        # v0.7.98：批量百度快检行（跳过页面探测，直接接口定性）
        body21 = json.dumps({"errno": -21, "show_msg": "m", "share_username": "x"}).encode()
        _urllib.urlopen = lambda req, timeout=None: _R(200, {"Content-Type": "application/json"}, body21)
        try:
            rb = json.loads(batch_judge(json.dumps([
                "https://pan.baidu.com/s/1bddead?pwd=zqts",
                "https://pan.quark.cn/s/qk123?pwd=ab"])))
            row0 = rb["rows"][0]
            ok = row0["state"] == "dead" and "已被取消" in row0["cause"] and row0["owner"] == "x"
            results.append(("batch_baidu_fast_row", ok, row0["state"], row0["cause"][:24], rb["dead"]))
        finally:
            _urllib.urlopen = real

        # C 档：未支持平台诚实标注
        jc = json.loads(judge_deep("https://115.com/s/abc123"))
        results.append(("deep_other_platform_C", jc.get("deepTier") == "C" and "暂不支持自动验下载" in jc.get("deepProbe", ""),
                        jc["state"], jc.get("deepTier"), jc.get("deepProbe", "")[:30]))
        # 非分享页 → 跳过
        j = json.loads(judge_deep("https://example.com/file.txt"))
        results.append(("deep_skip_nonshare", "跳过" in j.get("deepProbe", ""), j["state"], j.get("deepProbe", "")[:20], ""))
    finally:
        _urllib.urlopen = real

    return results


if __name__ == "__main__":
    rs = selftest()
    for name, ok, state, cause, conf in rs:
        print(("PASS" if ok else "FAIL"), name, state, cause, conf)
    print("SELFTEST %d/%d" % (sum(1 for r in rs if r[1]), len(rs)))
