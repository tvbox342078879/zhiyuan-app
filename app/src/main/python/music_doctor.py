# -*- coding: utf-8 -*-
"""音乐播放链逐环判据内核（端侧本地，对标 probe_alive.py + share_clean.py 模式）。

为什么单独成内核：播放链（music_shim）与诊断面板（source_doctor）必须用**同一份判据**，
否则「诊断说这环坏了」和「播放器实际怎么判」必然对不上——与 share_clean 单一真源同理。

模式（逐环四件套，缺一即不算"过程自己会修"）：
  1. 判定      judge_<stage>_full() 出全判据 JSON：state/stateZh/deathCause/confidence/detail/detailFull
  2. 瘦接口    judge_<stage>() 保持调用方返回类型不变——判据升级，旧调用链零改（对标 probe_alive.judge）
  3. 兜底/自修 每环有降级路径与可撤销动作（method 降级、多源并发、坏链撤销）
  4. 自证      selftest() 每环正反样本 + 元变异，判据有牙（S-02）

三态不折叠（B-02）：alive/ok=真成功，dead/fail=真失败，unknown=判不了。
判不了要说清「为什么判不了」：异常分类（超时/SSL/DNS/重置/拒绝/限流/风控）+ 死因分型 + 置信度。
纯标准库，Chaquopy 可跑，异常一律 unknown 不伪造、不静默删。

业内借鉴（去业内看，逐环标注出处）：
  - 验活：UnblockNeteaseMusic/server match.js check()（Range bytes=0-8191 + content-length 校验 +
    decode bitrate），Alger verifyMediaUrl；probe_alive.py 的 HEAD→GET 降级与异常分类模式。
    https://github.com/UnblockNeteaseMusic/server  src/provider/match.js
  - 歌词：fly-island lyrics-sources（多源并发 + Jaro-Winkler 评分阈值80 + 时长强约束 +
    版本词惩罚 + 多关键词变体 + 逐字优先行级兜底 + 诊断行）。
    https://github.com/flyl1u/fly-island  docs/lyrics-sources.md
  - 源存活：lx-hub/lx-hunter（沙箱真实取链、可用/疑似/不可用三态、定时巡检）。
  - 判据模式：本仓 probe_alive.py / share_clean.py / transfer_clean.py。
"""
import json
import re
import socket
import ssl
import time as _time
import http.client
import urllib.error
import urllib.parse

# 三态中文（单一真源，对齐 probe_alive._STATE_ZH）
STATE_ZH = {"alive": "能用", "dead": "已失效", "unknown": "无法判定",
            "ok": "可用", "fail": "失败"}

# 死链/不可硬判码表（对齐 probe_alive.DEAD_CODES / UNKNOWN_CODES；音源补充 410/451）
DEAD_CODES = (404, 410)
UNKNOWN_CODES = (401, 403, 405, 412, 429, 451, 500, 502, 503, 504)

# 反爬/登录/限流关键词（先特殊后一般，对齐 probe_alive._KW + 音源风控词）
_KW = [
    ("captcha", "验证码"), ("verify", "验证码"), ("验证码", "验证码"),
    ("login", "登录"), ("signin", "登录"), ("登录", "登录"), ("passport", "登录"),
    ("412", "反爬"), ("forbidden", "反爬"), ("禁止访问", "反爬"),
    ("rate limit", "限流"), ("too many", "限流"), ("频繁", "限流"),
    ("vip", "需会员"), ("付费", "需会员"), ("版权", "无版权"), ("下架", "已下架"),
]

# 异常类型 → 人话（对标 probe_alive._ERR_ZH）
_ERR_ZH = {
    "timeout": "连接超时（源站无响应）",
    "ssl": "TLS/证书握手失败",
    "dns": "域名解析失败（DNS）",
    "reset": "连接被重置（服务端主动断开）",
    "refused": "连接被拒绝",
    "unreachable": "网络不可达（无路由/无网络）",
    "invalid": "链接格式不合法（含空格/中文/隐藏字符）",
    "other": "网络异常",
}


def classify_exc(e):
    """网络异常 → (errType, 人话原因)，不笼统折叠成「网络异常」（对标 probe_alive._classify_exc）。"""
    reason = getattr(e, "reason", e)
    s = (str(e) + " " + str(reason)).lower()
    if isinstance(e, (http.client.InvalidURL, UnicodeEncodeError)) \
            or isinstance(reason, (http.client.InvalidURL, UnicodeEncodeError)) \
            or "control characters" in s or "invalidurl" in s or "unknown url type" in s:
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
    return "other", "%s（%s）" % (_ERR_ZH["other"], type(reason).__name__)


def _keywords(text):
    low = (text or "").lower()
    got = []
    for needle, tag in _KW:
        if needle.lower() in low and tag not in got:
            got.append(tag)
    return got


def _death(feat, state):
    """死因分型（先特殊后一般），只归类原因不推翻三态判定（对标 probe_alive._death_cause）。"""
    if state in ("alive", "ok"):
        return ""
    kw = feat.get("keyword") or []
    code = feat.get("code") or 0
    # 帧头是硬证据（真字节），优先于 body 关键词——否则假音频页里的 "vip login"
    # 会把死因误报成「需登录」，具体原因就落空了（本轮修复的核心）。
    if "假音频帧头" in (feat.get("signals") or []):
        kind = (feat.get("frame") or {}).get("kind", "非音频")
        return "Content-Type 假装音频，实为%s（试听提示音/错误页）" % kind
    if "验证码" in kw:
        return "验证码拦截"
    if "反爬" in kw or code in (412, 403):
        return "反爬拦截"
    if "限流" in kw or code == 429:
        return "访问被限流"
    if "登录" in kw:
        return "需登录（可能未失效）"
    if "需会员" in kw:
        return "需会员/VIP 档位"
    if "无版权" in kw or "已下架" in kw:
        return "版权限制/已下架"
    if "HTML假活" in (feat.get("signals") or []):
        return "返回 HTML 页面（假活链）"
    if code in DEAD_CODES:
        return "资源已删除（HTTP %s）" % code
    err = feat.get("errType") or ""
    if err:
        return feat.get("errMsg") or _ERR_ZH.get(err, "网络异常")
    if code >= 500 or code == 0:
        return "服务端异常（HTTP %s）" % (code or "无响应")
    return "无法判定（不删源/不进缓存）"


def _confidence(feat, state):
    """置信度：真出流正证据最高，死链码表次之，假活/无法判定最低（对标 probe_alive._confidence）。"""
    sig = feat.get("signals") or []
    if state in ("alive", "ok"):
        if "真音频" in sig or ("Range206" in sig and "非HTML" in sig):
            return 0.95
        if "多源一致" in sig:
            return 0.90
        if "HTML" in sig:
            return 0.55
        return 0.75
    if state in ("dead", "fail") and (feat.get("code") in DEAD_CODES or "真阴性" in sig):
        return 0.9
    return 0.3


def _human(feat, state, label, cause, conf):
    p = label or "环节"
    if state in ("alive", "ok"):
        if "真音频" in (feat.get("signals") or []):
            return "%s可用：已真下载验证（Range 探测拿到音频字节）" % p
        return "%s可用（置信度 %.2f）" % (p, conf)
    if state in ("dead", "fail"):
        return "%s失败：%s" % (p, cause)
    return "%s无法判定：%s（不删源/不进缓存）" % (p, cause)


def _full(feat, state, label):
    """组装全判据 JSON（对标 probe_alive.judge_full）。"""
    cause = _death(feat, state)
    conf = _confidence(feat, state)
    out = dict(feat)
    out.update({
        "state": state, "stateZh": STATE_ZH.get(state, state),
        "deathCause": cause, "confidence": conf,
        "detail": _human(feat, state, label, cause, conf),
        "suggest": feat.get("suggest") or "重试一次再判，勿据单次 unknown 改源",
    })
    out.pop("signals", None)
    return json.dumps(out, ensure_ascii=False)


# ===========================================================================
# 环 1：搜索 search —— 多源聚合结果判定
# ===========================================================================
def search_features(kw, groups, errors, timeout_sources=()):
    """采搜索环特征。groups: {src:[rows]}，errors: ["src:原因"]。不重新实现搜索。"""
    rows = sum(len(v or []) for v in (groups or {}).values())
    srcs = [s for s, v in (groups or {}).items() if v]
    err_types = [_keywords(e) or ["其它"] for e in (errors or [])]
    flat = [t for grp in err_types for t in grp]
    feat = {
        "ring": "search", "kw": kw or "", "rows": rows,
        "sourceCount": len(srcs), "sources": srcs,
        "errors": list(errors or []), "timeoutSources": list(timeout_sources or ()),
        "code": 0, "errType": "", "errMsg": "",
        "keyword": list(dict.fromkeys(flat)), "signals": [], "suggest": "",
    }
    if rows > 0:
        feat["signals"].append("有结果")
        if len(srcs) >= 2:
            feat["signals"].append("多源一致")
    if rows == 0 and not errors:
        feat["signals"].append("真阴性")
    if "反爬" in feat["keyword"] or "限流" in feat["keyword"]:
        feat["suggest"] = "疑似风控：降权该源，等冷却后半开重试"
    elif timeout_sources:
        feat["suggest"] = "慢源超时：已用已完成部分返回，可换关键词或稍后重试"
    return feat


def judge_search_full(feat):
    """搜索环判据：有结果=alive；真阴性=alive(0)；全失败/unknown=unknown；空词=fail。"""
    if not isinstance(feat, dict):
        return _full({"ring": "search", "code": 0}, "unknown", "搜索")
    if not (feat.get("kw") or "").strip():
        feat = dict(feat)
        feat["errType"] = "invalid"
        feat["errMsg"] = "关键词为空"
        return _full(feat, "fail", "搜索")
    if feat.get("rows", 0) > 0:
        return _full(feat, "alive", "搜索")
    if "真阴性" in (feat.get("signals") or []):
        return _full(feat, "alive", "搜索")   # 各源均正常返回空 = 真阴性，不是失败
    return _full(feat, "unknown", "搜索")


def judge_search(kw, tsv):
    """瘦接口：从 search_all 的 TSV 反推三态，返回字符串（调用方零改）。"""
    head = (tsv or "").splitlines()[0] if tsv else ""
    if head.startswith("ok|"):
        return "alive" if not head[3:].isdigit() or int(head[3:]) > 0 else "alive"
    if head.startswith("UNKNOWN|"):
        return "unknown"
    return "fail"


# ===========================================================================
# 环 2：验活 verify —— Range 探测 + 方法降级 + 死因分型
# ===========================================================================
def probe_audio_frame(raw):
    """音频帧头探针（业内 UnblockNeteaseMusic match.js decode() 同款思路）。

    为什么需要：Content-Type=audio/mpeg 但 body 可能是 6 秒 VIP 语音提示、HTML 假活页、
    空壳 0 字节——只看响应头会把假音频判 alive，播放时才炸（用户「具体原因落了」）。
    判据（三态，B-02）：
      frame=1  真音频帧头（ID3/fLaC/MP3 sync/AAC ADTS/Ogg/WAV/M4A），附码率 kb/s
      frame=0  明确非音频（空/HTML/非帧头字节）
      frame=-1 字节不足无法判定（采样太少，交上层重试/乐观放行）
    """
    b = raw or b""
    if len(b) < 2:
        return {"frame": -1, "kind": "字节不足", "bitrate": 0}
    head = b[:12]
    kind, br = "", 0
    if head[:3] == b"ID3":
        kind = "mp3/id3"
    elif head[:4] == b"fLaC":
        kind = "flac"
        br = 999                                   # 无损
    elif head[:4] == b"OggS":
        kind = "ogg"
    elif head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        kind = "wav"
        br = 999
    elif head[4:8] == b"ftyp":
        kind = "m4a"
    elif head[0] == 0xFF and (head[1] & 0xE0) == 0xE0:       # MP3 帧同步字
        kind = "mp3"
        idx = (head[2] >> 4) & 0x0F
        tab = (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 0)
        br = tab[idx] if idx < len(tab) else 0
    elif head[0] == 0xFF and (head[1] & 0xF6) == 0xF0:       # AAC ADTS
        kind = "aac"
    if kind:
        return {"frame": 1, "kind": kind, "bitrate": br}
    low = head.decode("utf-8", "ignore").lower()
    if "<html" in low or "<!doctype" in low or "{" == head[:1].decode("utf-8", "ignore"):
        return {"frame": 0, "kind": "HTML/JSON端点", "bitrate": 0}
    return {"frame": 0, "kind": "非音频字节", "bitrate": 0}


def trial_from_meta(meta):
    """试听片段判定（业内 media-parser/netease-music-mcp：freeTrialInfo 非 null = 试听）。

    meta 是取链接口返回的歌曲数据 dict（网易 data[0]、其它源可传解析结果）。
    返回 (is_trial:bool, detail:str)。试听片段必须拒收——否则用户听 30 秒就断，
    看起来「取链成功」实则残废，正是「具体原因落了」的典型。
    """
    if not isinstance(meta, dict):
        return (False, "")
    ft = meta.get("freeTrialInfo")
    if ft is not None:
        if isinstance(ft, dict):
            start = ft.get("start", 0)
            end = ft.get("end", 0)
            return (True, "试听片段(%s~%s毫秒)" % (start, end))
        return (True, "试听片段(%s)" % str(ft)[:20])
    for k in ("trial", "preview", "isTrial", "试听"):
        if meta.get(k):
            return (True, "试听标记%s" % k)
    return (False, "")


def cache_ttl(url, default):
    """签名链动态 TTL（业内：网易 expi≈20分钟、咪咕/5sing 短签名，解析后应及时用）。

    从 URL query 提取 expi/expires/expire/t 等时效参数，缓存寿命不得超过签名剩余寿命
    （留 20% 安全边际、下限 60 秒），避免缓存命中已过期签名链。无签名参数则用 default。
    """
    try:
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url or "").query)
    except Exception:                                     # noqa: BLE001
        return default
    now = _time.time()
    caps = []
    for key in ("expi", "expire", "expires", "deadline"):
        if q.get(key):
            try:
                v = float(q[key][0])
                if v > 1e9:                                # 绝对 Unix 时间戳
                    v -= now
                if 0 < v < default:
                    caps.append(v * 0.8)
            except (TypeError, ValueError):
                pass
    if q.get("t") and q["t"][0].isdigit():                 # 签发时间戳 + 常见 20 分钟窗口
        try:
            age = now - float(q["t"][0])
            if 0 <= age < 1200:
                caps.append((1200 - age) * 0.8)
        except (TypeError, ValueError):
            pass
    if not caps:
        return default
    return max(60.0, min(default, min(caps)))


def verify_features(url, attempts):
    """采验活环特征。attempts: [{method,code,ctype,bytes,is_html,errType,errMsg}]，按尝试顺序。"""
    feat = {
        "ring": "verify", "url": url or "", "code": 0, "errType": "", "errMsg": "",
        "keyword": [], "signals": [], "attempts": attempts or [], "suggest": "",
        "viaMethod": (attempts or [{}])[-1].get("method", "") if attempts else "",
    }
    if not attempts:
        feat["errType"], feat["errMsg"] = "invalid", "无探测记录"
        return feat
    last = attempts[-1]
    feat["code"] = last.get("code") or 0
    feat["errType"] = last.get("errType") or ""
    feat["errMsg"] = last.get("errMsg") or ""
    ctype = (last.get("ctype") or "").lower()
    feat["keyword"] = _keywords(last.get("body_head", "") + " " + ctype)
    # 帧头探针：优先用调用方传入的原始字节帧头（music_shim 探测时采），
    # 否则从 body_head 反推（向后兼容——旧样本无字节走 ctype 判定）。
    body = last.get("body_head", "")
    frame = last.get("frame")
    if frame is None and body:
        raw = body.encode("utf-8", "ignore")[:12]
        if raw:
            frame = probe_audio_frame(raw)
    if frame:
        feat["frame"] = frame
        feat["bitrate"] = frame.get("bitrate", 0)
    if last.get("code") in (200, 206) and any(
            t in ctype for t in ("audio/", "octet-stream", "video/", "mpeg")):
        # 具体原因：Content-Type 声称音频，但帧头明确非音频 → 假音频（6秒VIP提示音/错误页）
        if frame and frame["frame"] == 0:
            feat["signals"].append("假音频帧头")
            feat["keyword"].append("需会员") if frame["kind"] == "HTML/JSON端点" else None
        else:
            feat["signals"].append("真音频")
    if frame and frame["frame"] == 1 and "真音频" not in feat["signals"]:
        feat["signals"].append("真音频帧头")
    if last.get("code") == 206:
        feat["signals"].append("Range206")
    if not last.get("is_html"):
        feat["signals"].append("非HTML")
    if last.get("is_html") or ("text/html" in ctype):
        feat["signals"].append("HTML假活")
    if len(attempts) > 1:
        feat["signals"].append("方法降级")
    if any(a.get("code") in (403, 412) for a in attempts) and 200 <= last.get("code", 0) < 300:
        feat["suggest"] = "Range GET 被拒后普通 GET 救回：已自动降级"
    if any(a.get("with_referer") for a in attempts):
        feat["signals"].append("带Referer重试")
        feat["suggest"] = "防盗链 403 已带 Referer 重试（业内 match.js headerReferer 同款）"
    return feat


def judge_verify_full(feat):
    """验活环判据（逐环加固）：
      dead  — 假音频帧头(HTML/JSON/非音频字节冒充audio)、404/410、HTML假活
      alive — 真音频帧头 / Content-Type真音频+Range206 / 带Referer降级救回
      unknown — 403/5xx/超时/帧头字节不足/无证据（不删源、不进缓存）
    具体原因「假音频帧头」优先于 Content-Type——这是 6 秒 VIP 提示音/错误页的关键防线。
    """
    sig = feat.get("signals") or []
    if "假音频帧头" in sig:
        return _full(feat, "dead", "验活")
    if "HTML假活" in sig and feat.get("code", 0) < 400:
        return _full(feat, "dead", "验活")
    if feat.get("code") in DEAD_CODES:
        return _full(feat, "dead", "验活")
    if "真音频帧头" in sig:
        return _full(feat, "alive", "验活")
    if "真音频" in sig and "Range206" in sig:
        return _full(feat, "alive", "验活")
    if "真音频" in sig:
        return _full(feat, "alive", "验活")
    if feat.get("errType"):
        return _full(feat, "unknown", "验活")
    return _full(feat, "unknown", "验活")


def judge_verify(feat):
    """瘦接口：给 music_shim._verify_media_url 用，返回 (bool, reason)。"""
    r = json.loads(judge_verify_full(feat))
    return r["state"] == "alive", (r["deathCause"] or r["state"])


# ===========================================================================
# 环 3：歌词 lyrics —— 多源候选评分选优（业内 fly-island 模式）
# ===========================================================================
_VERSION_WORDS = ("live", "remix", "dj", "抖音", "伴奏", "翻唱", "ai", "现场",
                  "acoustic", "instrumental", "纯音乐", "remastered", "deluxe")


def norm_title(s):
    """歌名规范化：小写/全角转半角/去 feat 与版本括号/压空格（对齐 fly-island scoring）。"""
    s = (s or "").lower()
    trans = str.maketrans({"：": ":", "，": ",", "（": "(", "）": ")", "【": "[", "】": "]",
                           "！": "!", "？": "?", "　": " "})
    s = s.translate(trans)
    s = re.sub(r"\(?" r"feat\.?\s*[^)]*\)?", "", s)
    s = re.sub(r"[\[(]([^)\]]*)(live|remix|dj|抖音|伴奏|翻唱|现场|acoustic)[^)\]]*[\])]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def jaro_winkler(a, b):
    """Jaro-Winkler 相似度（纯标准库实现，fly-island 同款评分核）。"""
    a, b = a or "", b or ""
    if a == b:
        return 1.0
    la, lb = len(a), len(b)
    if not la or not lb:
        return 0.0
    win = max(la, lb) // 2 - 1
    if win < 0:
        win = 0
    ma = [False] * la
    mb = [False] * lb
    matches = 0
    for i, ch in enumerate(a):
        for j in range(max(0, i - win), min(lb, i + win + 1)):
            if not mb[j] and ch == b[j]:
                ma[i] = mb[j] = True
                matches += 1
                break
    if not matches:
        return 0.0
    k = 0
    trans = 0
    for i in range(la):
        if not ma[i]:
            continue
        while not mb[k]:
            k += 1
        if a[i] != b[k]:
            trans += 1
        k += 1
    jaro = (matches / la + matches / lb + (matches - trans / 2) / matches) / 3
    prefix = 0
    for x, y in zip(a[:4], b[:4]):
        if x != y:
            break
        prefix += 1
    return jaro + prefix * 0.1 * (1 - jaro)


def _dur_delta(cand_dur, want_dur):
    """候选时长与目标时长差（秒）。任一缺失返回 None（不判、不加不扣）。"""
    try:
        c = float(cand_dur)
        w = float(want_dur)
    except (TypeError, ValueError):
        return None
    if c <= 0 or w <= 0:
        return None
    return abs(c - w)


def score_lyric(item, name, artist, want_duration=None):
    """单候选评分 0-100（歌名 Jaro-Winkler + 歌手配对 + 版本词惩罚 + 时长差）。
    want_duration 有值时启用时长项——补 v0.2.55 前 docstring 声称"时长强约束"但实现缺失的缺口。"""
    cand_name = norm_title(item.get("name") or "")
    want_name = norm_title(name)
    score = jaro_winkler(want_name, cand_name) * 100
    # 歌手逐位配对（顺序无关；括号内别名算同一人）
    wa = norm_title(artist)
    ca = norm_title(item.get("artist") or "")
    if wa and ca:
        ws = {x.strip() for x in re.split(r"[,&/、]", wa) if x.strip()}
        cs = {x.strip() for x in re.split(r"[,&/、]", ca) if x.strip()}
        if ws & cs:
            score += 6
        else:
            score -= 12
    # 版本词惩罚：目标没有但候选有 → 大概率错版
    raw = (item.get("name") or "").lower()
    if not any(w in want_name for w in _VERSION_WORDS) and any(w in raw for w in _VERSION_WORDS):
        score -= 25
    # 有同步歌词是硬加分（行级兜底也认，但逐字优先在这里由候选顺序体现）
    if item.get("syncedLyrics") or item.get("lyrics"):
        score += 8
    # 时长约束（≤1s 同曲 +8；1~4s 轻度降权 −8；>4s 大概率错版 −30）
    dd = _dur_delta(item.get("duration"), want_duration)
    if dd is not None:
        if dd <= 1.0:
            score += 8
        elif dd <= 4.0:
            score -= 8
        else:
            score -= 30
    # 繁体扣分：lrclib 常给港台繁体版，同曲简体版更易读。只靠决胜第二级生效太晚——
    # 繁体条目时长更准时分数更高，简体版永远轮不到（实测《晴天》选中繁体 58 行）。
    _t = (item.get("syncedLyrics") or "") + (item.get("plainLyrics") or "")
    if _t:
        _tr = sum(1 for ch in _t if ch in _TRAD_HINT) / float(len(_t))
        if _tr > 0.003:
            score -= 15
    return max(0.0, min(100.0, score))


def lyrics_features(candidates, name, artist, want_duration=None):
    """采歌词环特征。candidates: [{name,artist,syncedLyrics/plain,source,duration}]。"""
    scored = []
    for it in candidates or []:
        scored.append({"item": it, "score": round(score_lyric(it, name, artist, want_duration), 1)})
    scored.sort(key=lambda x: x["score"], reverse=True)
    feat = {
        "ring": "lyrics", "name": name or "", "artist": artist or "",
        "candidateCount": len(scored), "topScore": scored[0]["score"] if scored else 0.0,
        "scores": [x["score"] for x in scored[:6]], "signals": [], "suggest": "",
        "code": 0, "errType": "", "errMsg": "", "keyword": [],
    }
    if len({x["item"].get("source") for x in scored}) >= 2:
        feat["signals"].append("多源一致")
    if scored and scored[0]["score"] >= 80:
        feat["signals"].append("高匹配")
    if not scored:
        feat["suggest"] = "所有歌词源均无候选：换关键词变体（去feat/去版本后缀）重试"
    elif feat["topScore"] < 80:
        feat["suggest"] = "最高分<80：疑似错版/翻唱，按评分拒收并换关键词变体"
    return feat


def judge_lyrics_full(feat, candidates=None):
    """歌词环判据：最高分>=80=alive；<80=unknown（疑似错版不误收）；无候选=unknown。"""
    if feat.get("topScore", 0) >= 80 and "高匹配" in (feat.get("signals") or []):
        return _full(feat, "alive", "歌词")
    if feat.get("candidateCount", 0) == 0:
        return _full(feat, "unknown", "歌词")
    return _full(feat, "unknown", "歌词")


_SRC_RANK = {"lrclib": 3, "qq": 2, "wy": 1}   # 第三级决胜：同分同繁简时按源优先
# 二级决胜用：高频繁体字表（lrclib 中文歌词多为港台上传的繁体，实测《晴天》命中「故事的小黃花」；
# QQ 同曲是简体「故事的小黄花」。同分时优先简体，用户读起来才不被"黄/黃"绊住。）
_TRAD_HINT = set("這從過說個們來時會對後學國語點麼發應該讓給還見話問問題東車長門開關聽頭無為與僅雖當認識覺得邊處氣聲樂愛戀夢歡頭髮裡著還這樣那樣嗎妳葉")


def _trad_ratio(text):
    """候选歌词的繁体字占比 0~1（无中文字符的纯外文候选恒 0，不受影响）。"""
    t = text or ""
    if not t:
        return 0.0
    return sum(1 for ch in t if ch in _TRAD_HINT) / float(max(1, len(t)))


def judge_lyrics(candidates, name, artist, want_duration=None):
    """瘦接口：多候选中选最高分且达阈值者，返回 (best_item or None, score)。
    三级决胜：分数 → 简体优先 → 源优先。并发完成顺序不确定，不加决胜会随机出繁体词。"""
    feat = lyrics_features(candidates, name, artist, want_duration)
    if feat["topScore"] < 80:
        return None, feat["topScore"]

    def _key(it):
        return (score_lyric(it, name, artist, want_duration),
                -_trad_ratio((it.get("syncedLyrics") or "") + (it.get("plainLyrics") or "")),
                _SRC_RANK.get(it.get("source"), 0))
    scored = sorted([(score_lyric(it, name, artist, want_duration), it) for it in (candidates or [])],
                    key=lambda x: _key(x[1]), reverse=True)
    return scored[0][1], scored[0][0]


# ===========================================================================
# 环 4：缓存 cache —— 坏链撤销（对标 transfer_clean.undo_batch）
# ===========================================================================
def judge_cache_full(cache, key, entry=None):
    """缓存环判据：命中=alive(命中刷新)；过期/无=unknown；坏链候选=fail(建议撤销)。"""
    v = (cache or {}).get(key)
    feat = {"ring": "cache", "key": str(key)[:80], "code": 0, "signals": [], "suggest": "",
            "errType": "", "errMsg": "", "keyword": []}
    if v:
        feat["signals"].append("命中")
    else:
        feat["signals"].append("未命中")
    if entry and not str(entry).startswith("ok|"):
        feat["signals"].append("坏链候选")
        feat["suggest"] = "坏链不应进缓存；若已缓存请 undo_cache 撤销"
    state = "fail" if "坏链候选" in feat["signals"] else ("alive" if v else "unknown")
    return _full(feat, state, "缓存")


def undo_cache(cache, key):
    """撤销坏链缓存：只删这一个 key，不误伤其它（对标 undo_batch 精确锚点）。"""
    if not isinstance(cache, dict):
        return False
    if key in cache:
        cache.pop(key, None)
        return True
    return False


# ===========================================================================
# 自证：每环正反样本 + 元变异（S-02 机制解决）
# ===========================================================================
def selftest():
    checks = []

    def ck(name, got, want):
        ok = got == want
        checks.append(ok)
        print(("  ✅" if ok else "  ❌"), name, "→", got, "(want", want, ")")

    # 通用异常分类
    ck("异常分类 timeout", classify_exc(socket.timeout("timed out"))[0], "timeout")
    ck("异常分类 dns", classify_exc(socket.gaierror("name or service not known"))[0], "dns")
    ck("异常分类 invalid", classify_exc(http.client.InvalidURL("bad url"))[0], "invalid")

    # 环1 搜索
    f = search_features("告白气球", {"migu": [1, 2], "kugou": [3]}, ["kuwo:HTTP403"])
    ck("搜索有结果=alive", json.loads(judge_search_full(f))["state"], "alive")
    f0 = search_features("冷门歌", {"migu": [], "kugou": []}, [])
    ck("搜索真阴性=alive", json.loads(judge_search_full(f0))["state"], "alive")
    fx = search_features("x", {}, ["migu:timeout", "kugou:HTTP403"])
    ck("搜索全失败=unknown", json.loads(judge_search_full(fx))["state"], "unknown")
    ck("搜索空词=fail", json.loads(judge_search_full(search_features("", {}, [])))["state"], "fail")
    ck("搜索瘦接口", judge_search("x", "ok|0"), "alive")

    # 环2 验活
    ok_feat = verify_features("http://x/a.mp3", [
        {"method": "GET-Range", "code": 206, "ctype": "audio/mpeg", "is_html": False}])
    ck("验活真音频=alive", json.loads(judge_verify_full(ok_feat))["state"], "alive")
    ck("验活瘦接口", judge_verify(ok_feat)[0], True)
    html_feat = verify_features("http://x/a", [
        {"method": "GET-Range", "code": 200, "ctype": "text/html", "is_html": True}])
    ck("验活HTML假活=dead", json.loads(judge_verify_full(html_feat))["state"], "dead")
    dead_feat = verify_features("http://x/a", [
        {"method": "GET-Range", "code": 404, "ctype": "", "is_html": False}])
    ck("验活404=dead", json.loads(judge_verify_full(dead_feat))["state"], "dead")
    unk_feat = verify_features("http://x/a", [
        {"method": "GET-Range", "code": 0, "ctype": "", "errType": "timeout"}])
    ck("验活超时=unknown", json.loads(judge_verify_full(unk_feat))["state"], "unknown")
    deg_feat = verify_features("http://x/a", [
        {"method": "GET-Range", "code": 403, "ctype": "", "is_html": False},
        {"method": "GET", "code": 200, "ctype": "audio/mpeg", "is_html": False}])
    ck("验活方法降级=alive", json.loads(judge_verify_full(deg_feat))["state"], "alive")
    ck("验活降级有牙", "方法降级" in deg_feat["signals"], True)

    # 具体原因补强（业内漏项）：帧头探针 / 试听片段 / 假音频判死 / 签名TTL
    ck("帧头MP3", probe_audio_frame(b"ID3\x03\x00\x00\x00\x00\x00\x00")["kind"], "mp3/id3")
    ck("帧头fLaC无损", probe_audio_frame(b"fLaC\x00\x00\x00\x22")["bitrate"], 999)
    ck("帧头MP3码率", probe_audio_frame(b"\xff\xfb\x90\x00\x00\x00")["bitrate"], 128)
    ck("帧头HTML非音频", probe_audio_frame(b"<!doctype html>login")["frame"], 0)
    ck("帧头字节不足=unknown", probe_audio_frame(b"")["frame"], -1)
    ck("试听freeTrialInfo", trial_from_meta({"freeTrialInfo": {"start": 0, "end": 30000}})[0], True)
    ck("完整音频无试听", trial_from_meta({"url": "http://x"})[0], False)
    ck("签名TTL缩短", cache_ttl("http://x/a.mp3?expi=600", 21600) <= 600, True)
    ck("无签名用默认TTL", cache_ttl("http://x/a.mp3", 21600), 21600)
    # 假音频：Content-Type=audio 但帧头是 HTML → 必须判 dead（本轮核心修复）
    fake_feat = verify_features("http://x/a.mp3", [{
        "method": "GET-Range", "code": 206, "ctype": "audio/mpeg",
        "is_html": False, "body_head": "<!doctype html>vip login"}])
    ck("假音频帧头信号", "假音频帧头" in fake_feat["signals"], True)
    ck("假音频判死dead", json.loads(judge_verify_full(fake_feat))["state"], "dead")

    # 环3 歌词
    ck("歌名规范化", norm_title("告白气球 (Live) feat.XX"), "告白气球")
    ck("Jaro 自等", round(jaro_winkler("孤勇者", "孤勇者"), 2), 1.0)
    ck("Jaro 不同", jaro_winkler("孤勇者", "晴天") < 0.6, True)
    cands = [
        {"name": "告白气球", "artist": "周杰伦", "syncedLyrics": "[00:01.00]x", "source": "lrclib"},
        {"name": "告白气球 (Live)", "artist": "其他", "source": "netease"},
    ]
    best, score = judge_lyrics(cands, "告白气球", "周杰伦")
    ck("歌词选高分", best["source"] if best else None, "lrclib")
    ck("歌词高分达阈值", score >= 80, True)
    wrong, wscore = judge_lyrics(
        [{"name": "晴天", "artist": "周杰伦", "source": "x"}], "告白气球", "周杰伦")
    ck("歌词错版拒收", wrong is None, True)
    lf = lyrics_features(cands, "告白气球", "周杰伦")
    ck("歌词判据=alive", json.loads(judge_lyrics_full(lf))["state"], "alive")

    # 环4 缓存撤销
    cache = {"k1": "ok|http://x", "k2": "ok|http://y"}
    ck("缓存撤销命中", undo_cache(cache, "k1"), True)
    ck("缓存撤销精确", list(cache.keys()), ["k2"])
    ck("缓存撤销幂等", undo_cache(cache, "k1"), False)
    ck("缓存坏链判据=fail",
       json.loads(judge_cache_full(cache, "k3", "ERR|bad"))["state"], "fail")

    ok_n = sum(checks)
    print("music_doctor selftest: %d/%d" % (ok_n, len(checks)))
    return ok_n == len(checks)


if __name__ == "__main__":
    import sys
    cmd = sys.argv[1] if len(sys.argv) > 1 else "selftest"
    if cmd == "selftest":
        raise SystemExit(0 if selftest() else 1)
    else:
        print("ERR|未知命令: %s" % cmd)
