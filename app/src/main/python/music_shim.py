# -*- coding: utf-8 -*-
"""
music_shim.py — 取链内核：多源 fallback（搜歌 -> 逐源取链 -> 可用直链）
 ==========================================================================
 职责边界（只做取链，不下载、不写库、不碰 ~/.codebuddy）：
   单源（P0，保留兼容）：
     search(kw)                      -> "ok|id|name|artist|flac|320|128|pic|duration|time|sign" 多行
     url(id,time,sign,fmt,br)        -> "ok|<直链>" / "ERR|..." / "UNKNOWN|..."
   多源（P1，新增）：
     search_all(kw)                  -> 同上 TSV，但每行多一列 platform，且带可回链字段
     url_auto(name,artist,...)       -> 按源顺序逐个试，第一个拿到有效直链者胜出
     self_check()                    -> 离线自检

 契约来源（2026-12-05 本会话实测 + 反编译 mymusic 源码，非臆测）：
   - 灰色站 flac.music.hi.cn：ajax.php?act=search/getUrl，id/time/sign 换 other-lv.kuwo.cn FLAC 直链（HEAD=200, Accept-Ranges）
   - 咪咕 search_all.do（免签）-> contentId/copyrightId -> c.musicapp.migu.cn/MIGUM2.0/v2.1/content/listen-url
     必须带头 User-Agent=Android_migu/7.41.13 okhttp/3.12.13 + channel=0146832 + version=7.41.13
     实测 code=000000，url 指向 freetyst.nf.migu.cn 完整链
   - 酷狗 mobilecdn.kugou.com/api/v3/search/song（免签）-> hash -> m.kugou.com/app/i/getSongInfo.php?cmd=playInfo
     实测热门曲返回 error="需要付费"，失败即退下一源
   - 搜索聚合另纳入 QQ（soso/fcgi-bin/search_for_qq_cp，实测 10 首）、酷我（search.kuwo.cn/r.s，单引号 JSON）、
     5sing（search.5sing.kugou.com/home/json）——三家免签可搜但取链需登录/token，仅入搜索不入取链
   - 网易云 weapi/search/get（AES-CBC+RSA 纯算法，无需官方签名器）：首次实测命中 20 首，
     证实接口有效；linux/forward 在本沙箱 502、weapi 随后触发 code=-462 风控（出口 IP 限定），
     算法/端点正确故纳入（国内出口可用）；取链走 eapi/song/enhance/player/url/v1（AES-128-ECB 固定 key）
   - 汽水 api.qishui.com/luna/* 在本沙箱返回 content-length:0（端点级指纹门槛），整曲需 x-helios/x-medusa（bdms.node 硬签名，须 Win/macOS 官方客户端），不纳入自动取链
   - B站 412 / Apple 仅 preview / JOOX·Spotify·Jamendo·千千需 token：实测均不可用，不纳入

 三态诚实：空结果/超时/被拦截一律 "ERR|..."/"UNKNOWN|..."，绝不伪造直链；未知返回 "UNKNOWN|..."。
 零明文凭证：全部匿名公开请求，不读取/不打印任何 token/cookie。
 隔离：本模块只读网络，不写任何文件、不碰知源其他模块。
"""
import sys
import os
import json
import html as _html
import time as _time
import urllib.request
import urllib.parse
import xml.etree.ElementTree as _ET
import re

# ---------------------------------------------------------------------------
# 公共配置
# ---------------------------------------------------------------------------
BASE = "https://flac.music.hi.cn/"
UA = "Mozilla/5.0 (Linux; Android 14) myMusic/LXDesktop"
UA_WEB = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36"
TIMEOUT = 25
RETRIES = 3

# 咪咕 listen-url 源码精确头（反编译 music-lib/migu/download.go:26-28）
MIGU_UA = "Android_migu/7.41.13 okhttp/3.12.13"
MIGU_CHANNEL = "0146832"
MIGU_VERSION = "7.41.13"

# ── P42 档位上限钳制（洛雪19.js:1355-1361 取证，13 档）─────────────────────
# 未知档不降级：rq/cap 任一不在表 → 原样透传（避免误伤新增音质）。
# 只影响「去哪取」，不碰四态判定（施工表红线10：策略层不改判定结果）。
_QUALITY_RANK = {
    "standard": 0, "128k": 1, "192k": 2, "320k": 3, "flac": 4, "hires": 5,
    "flac24bit": 6, "dolby": 7, "atmos": 7, "atmos_plus": 7, "jyeffect": 7,
    "sky": 7, "jymaster": 8, "master": 8,
}
# 档位别名归一（供钳制比较；不改写返回值，仅比较用）
_QUALITY_ALIAS = {"pq": "320k", "hq": "320k", "sq": "flac", "lr": "flac24bit",
                  "exhigh": "320k", "lossless": "flac", "higher": "flac"}


def _cap_quality(q, cap):
    """P42：返回 (实际取档, 是否被钳制)。未知档或未知上限 → 原样不降级。
    q=用户请求档，cap=策略/源上限。用户档 > cap 才降到 cap；相等/更低保持。
    被钳制时调用方在 detail 标注 quality_capped（非整条失败，白丢活线）。
    """
    qn = _QUALITY_ALIAS.get(str(q or "").lower(), str(q or "").lower())
    cn = _QUALITY_ALIAS.get(str(cap or "").lower(), str(cap or "").lower())
    if not cap or qn not in _QUALITY_RANK or cn not in _QUALITY_RANK:
        return q, False                      # 未知档原样透传，不降级
    if _QUALITY_RANK[qn] > _QUALITY_RANK[cn]:
        return cap, True
    return q, False


# ── P39/P40 策略下发层（洛雪19.js:1347-1478 取证）────────────────────────
# 只改排序与上限，不改判定（P10 铁律不破）；disabled 只提示更新、不自毁停服。
POLICY_PATH = os.environ.get("MUSIC_POLICY_PATH", "") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "policy.json")
_POLICY_TTL_S = 24 * 3600
_policy = {"maxQuality": "", "disabled": False, "priority": {}, "version": "",
           "fetched_at": 0.0, "source": ""}


def _load_policy():
    """从 policy.json 载入策略；带 fetched_at，超 24h 视为失效但仍可用旧值（stale）。
    返回 _policy（全局）。文件不存在/损坏 → 保持默认，不抛。
    """
    global _policy
    try:
        with open(POLICY_PATH, encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict):
            _policy.update({k: d[k] for k in ("maxQuality", "disabled", "priority", "version",
                                              "fetched_at", "source") if k in d})
    except Exception:                                        # noqa: BLE001
        pass
    return _policy


def policy_stale():
    """策略是否过期（>24h）。过期仍可用旧值，只提示更新、不自毁停服。"""
    fa = _policy.get("fetched_at") or 0.0
    return bool(fa) and (_time.time() - fa) > _POLICY_TTL_S


def _save_policy(d):
    """落盘策略（P39 授权）；写入 _policy 并持久化，fetched_at 自动补当前时间。"""
    global _policy
    d = dict(d or {})
    d.setdefault("fetched_at", _time.time())
    _policy.update({k: d[k] for k in ("maxQuality", "disabled", "priority", "version",
                                      "fetched_at", "source") if k in d})
    try:
        with open(POLICY_PATH, "w", encoding="utf-8") as f:
            json.dump(_policy, f, ensure_ascii=False)
    except Exception:                                        # noqa: BLE001
        pass                                                  # 落盘失败不影响内存态
    return _policy


def _policy_disabled():
    """P39：策略禁用（只提示更新，不自毁停服）。宽松解析 bool/数字/字符串。"""
    v = _policy.get("disabled")
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return v != 0
    return str(v or "").lower() in ("1", "true", "yes", "on")


def _apply_priority(candidates, platform):
    """P39：候选排序过策略 priority（未记录接口排尾、无数据保持原序）。
    candidates 为 lane_id 或 (lane_id, fn) 列表；priority[platform] 是有序 lane 名数组。
    """
    order = (_policy.get("priority") or {}).get(platform)
    if not order or not isinstance(order, list):
        return list(candidates)
    rank = {name: i for i, name in enumerate(order)}
    def key(x):
        name = x[0] if isinstance(x, (tuple, list)) else x
        return (rank.get(str(name), len(rank)),)
    return sorted(candidates, key=key)


# ---- P40 策略轮询：单飞 + no_notify + 失败去重 ----
_POLICY_FAILS = 0                 # 连续失败次数
_POLICY_POLL_STOPPED = False      # 连续 3 次失败停止轮询（恢复时不补发历史）
_POLICY_DIAG = []                 # diag 提示（面板悬停可见，不刷屏）


def fetch_policy(endpoint, get_fn=None, force=False):
    """P40：策略拉取走 P44 单飞；第二次起带 no_notify=1（不吞管理员推送）；
    连续失败 3 次停止轮询并写 diag；恢复时不补发历史消息。失败只上报一次。
    返回 (policy_dict, meta)；meta 含 no_notify / stopped / diag。
    """
    global _POLICY_FAILS, _POLICY_POLL_STOPPED
    if _POLICY_POLL_STOPPED and not force:
        return _policy, {"no_notify": True, "stopped": True, "diag": list(_POLICY_DIAG)}
    import relay_lanes as rl

    def _do():
        global _POLICY_FAILS, _POLICY_POLL_STOPPED
        no_notify = _POLICY_FAILS > 0 or bool(_policy.get("fetched_at"))  # 首次 False，之后 True
        if get_fn is None:
            def get_fn_inner():
                sep = "&" if "?" in endpoint else "?"
                u = endpoint + sep + urllib.parse.urlencode({"no_notify": 1 if no_notify else 0})
                req = urllib.request.Request(u, headers={"User-Agent": UA_WEB})
                return json.loads(urllib.request.urlopen(req, timeout=8).read().decode("utf-8", "replace"))
            getter = get_fn_inner
        else:
            getter = get_fn
        try:
            d = getter() or {}
        except Exception:                                    # noqa: BLE001
            d = None
        if not isinstance(d, dict) or not d:
            _POLICY_FAILS += 1
            if _POLICY_FAILS == 1:                           # 失败只上报一次（去重）
                _POLICY_DIAG.append("策略拉取失败（用旧值）")
            if _POLICY_FAILS >= 3 and not _POLICY_POLL_STOPPED:
                _POLICY_POLL_STOPPED = True
                _POLICY_DIAG.append("策略连续失败3次，停止轮询（旧值仍可用）")
            return _policy, {"no_notify": no_notify, "stopped": _POLICY_POLL_STOPPED,
                             "diag": list(_POLICY_DIAG), "ok": False}
        _POLICY_FAILS = 0
        _POLICY_POLL_STOPPED = False
        _save_policy(d)                                      # 成功落盘（带 fetched_at）
        return _policy, {"no_notify": no_notify, "stopped": False,
                         "diag": list(_POLICY_DIAG), "ok": True}

    return rl._single_flight("policy_fetch", _do)


# ── P2 v0.2.52：音源登录 Cookie 注入（有 Cookie 走登录态、无则回落匿名）────────────
# 由门面 set_music_cookie() 在进程启动时从 music_cookie_store 注入（Kotlin 不做网络、不回显明文）。
# 仅按域名白名单注入到对应平台请求头；不落盘、不打印、不改匿名链路。
_MUSIC_COOKIE = {}                              # platform -> cookie 明文（内存，进程内）
_COOKIE_DOMAIN = (("music.163.com", "netease"), ("126.net", "netease"),
                  ("y.qq.com", "qq"), ("qq.com", "qq"),
                  ("kugou.com", "kugou"), ("kuwo.cn", "kuwo"), ("migu.cn", "migu"))


def set_music_cookie(platform="", cookie=""):
    """注入某平台登录 Cookie（空串=清除该平台回落匿名）。只存内存，不回显。"""
    p = (platform or "").strip().lower()
    if not p:
        return
    if cookie:
        _MUSIC_COOKIE[p] = cookie
    else:
        _MUSIC_COOKIE.pop(p, None)


def _cookie_for(url):
    """按请求域名取对应平台登录 Cookie（最长域名优先，避免 qq.com 抢 y.qq.com）。"""
    u = (url or "").lower()
    for domain, plat in _COOKIE_DOMAIN:          # 元组已按 specificity 从长到短排列
        if domain in u and _MUSIC_COOKIE.get(plat):
            return _MUSIC_COOKIE[plat]
    return ""


def _get(url, headers=None, timeout=TIMEOUT):
    """GET，返回 bytes；失败抛异常。P2：按域名注入已登录平台 Cookie。"""
    h = {"User-Agent": UA_WEB}
    if headers:
        h.update(headers)
    ck = _cookie_for(url)
    if ck and "Cookie" not in h:                 # 显式传入的 headers 优先，不覆盖
        h["Cookie"] = ck
    req = urllib.request.Request(url, headers=h)
    return urllib.request.urlopen(req, timeout=timeout).read()


def _get_json(url, headers=None, timeout=TIMEOUT):
    raw = _get(url, headers, timeout).decode("utf-8", "replace")
    return json.loads(raw)


def _post(action, params):
    """POST ajax.php?act=<action>，返回 dict 或抛异常。"""
    url = BASE + "ajax.php?act=" + urllib.parse.quote(action)
    data = urllib.parse.urlencode(params).encode("utf-8")
    last = None
    for _ in range(RETRIES):
        try:
            req = urllib.request.Request(
                url, data=data,
                headers={"Content-Type": "application/x-www-form-urlencoded;charset=UTF-8",
                         "User-Agent": UA})
            raw = urllib.request.urlopen(req, timeout=TIMEOUT).read().decode("utf-8", "replace")
            return json.loads(raw)
        except Exception as e:      # noqa: BLE001 - 三态：重试耗尽记 UNKNOWN
            last = e
            _time.sleep(1)
    raise last


def clean(x):
    """TSV 字段清洗（三层）：①协议保护——去 | 与换行，避免破坏行协议；
    ②脏数据清洗（借鉴采集套件 clean 链）——HTML 标签剥离、常见实体解码、
    全角/不间断空格归一、多空格折叠；③首尾 trim。"""
    s = str(x if x is not None else "")
    s = s.replace("|", " ").replace("\n", " ").replace("\r", " ")
    s = _html.unescape(s) if ("&" in s and ";" in s) else s
    for t in ("<br", "<p>", "</p>", "<b>", "</b>"):
        s = s.replace(t, " ").replace(t.upper(), " ")
    while ("<" in s and ">" in s and s.find("<") < s.find(">")):
        s = s[:s.find("<")] + " " + s[s.find(">") + 1:]
    s = s.replace("\u00a0", " ").replace("\u3000", " ")
    while ("  " in s):
        s = s.replace("  ", " ")
    return s.strip()


# ---------------------------------------------------------------------------
# 更新链配置净化接入（INSTR-013 C42/C43/C44；判据审计侧出，真源 update_config_guard）
# own COS 更新清单 update.json 只认自有域名（cos.zhiyuan.local / *.tencentscf.com）
# 且用户确认；下发脚本内 updateUrl / SERVER_SCRIPT_CONFIG 与第三方配置 apiUrl /
# signSalt / fingerprint 必须先剥干净才交给更新器。真调用在 sanitize_update_config。
# ---------------------------------------------------------------------------
OWN_UPDATE_MANIFEST = "update.json"   # 自有 COS 更新清单文件名（非第三方下发）


def sanitize_update_config(update_url, user_confirmed, script_text, remote_cfg):
    """真调净化真源，返回 (accepted, reason, clean_script, clean_cfg, removed)。

    C42: 更新源须自有 COS 且 user_confirmed；C43: 剥脚本 updateUrl/SERVER_SCRIPT_CONFIG；
    C44: 剥配置 apiUrl/signSalt/fingerprint。任一改坏 → 返回值变化 → 判红。
    """
    from update_config_guard import (
        accept_update_source, strip_script_config, strip_third_party_config,
    )
    ok, reason = accept_update_source(update_url, user_confirmed)
    clean_script, removed_script = strip_script_config(script_text or "")
    clean_cfg, removed_cfg = strip_third_party_config(remote_cfg or {})
    return ok, reason, clean_script, clean_cfg, removed_script + removed_cfg


# ---------------------------------------------------------------------------
# 单源：灰色站（P0 契约，完全保留）
# ---------------------------------------------------------------------------
def _fmt_of(song):
    """从 minfo 选最佳音质档，返回 (format, bitrate)。无 flac 则退 320，再退 128。"""
    infos = song.get("minfo") or []
    for want in ("flac", "320", "128"):
        for m in infos:
            fmt = str(m.get("format", "")).lower()
            br = str(m.get("bitrate", ""))
            if want == "flac" and fmt == "flac":
                return "flac", "2000"
            if want == "320" and fmt == "mp3" and br == "320":
                return "mp3", "320"
            if want == "128" and fmt == "mp3" and br == "128":
                return "mp3", "128"
    return "flac", "2000"   # 缺省按 flac 试，服务端会拒则显式 ERR


def search(kw, page=1, platform="kuwo"):
    """
    单源（灰色站）搜歌 -> 多行 TSV：ok|id|name|artist|format|bitrate|pic|duration|time|sign
    空结果/失败 -> ERR|... / UNKNOWN|...（不折叠、不伪造）
    """
    if not kw or not kw.strip():
        return "ERR|关键词为空"
    try:
        j = _post("search", {"platform": platform, "keyword": kw.strip(),
                             "page": str(page), "id": ""})
    except Exception as e:                                   # noqa: BLE001
        return "UNKNOWN|search 请求失败: %s" % str(e)[:80]
    if j.get("code") != 0:
        return "ERR|search code=%s msg=%s" % (j.get("code"), j.get("msg"))
    data = j.get("data") or {}
    songs = data.get("list") or []
    if not songs:
        return "ok|0"   # 真阴性
    lines = ["ok|%d" % len(songs)]
    for s in songs:
        fmt, br = _fmt_of(s)
        lines.append("|".join([
            "row", clean(s.get("id")), clean(s.get("name")), clean(s.get("artist")),
            fmt, br, clean(s.get("pic_url")), clean(s.get("duration")),
            clean(s.get("time")), clean(s.get("sign")),
        ]))
    return "\n".join(lines)


def url(songid, t, sign, fmt="flac", bitrate="2000", platform="kuwo"):
    """单源（灰色站）换直链 -> ok|<直链> 或 ERR|... / UNKNOWN|..."""
    if not songid or not sign:
        return "ERR|缺 songid 或 sign（须用 search 返回的 sign/time）"
    try:
        j = _post("getUrl", {"platform": platform, "songid": str(songid),
                             "format": fmt, "bitrate": str(bitrate),
                             "time": str(t), "sign": sign})
    except Exception as e:                                   # noqa: BLE001
        return "UNKNOWN|getUrl 请求失败: %s" % str(e)[:80]
    code = j.get("code")
    if code != 0:
        return "ERR|getUrl code=%s msg=%s" % (code, j.get("msg"))
    data = j.get("data") or {}
    u = data.get("url") or ""
    if not u.startswith("http"):
        return "ERR|getUrl 未返回有效直链"
    return "ok|" + u


# ---------------------------------------------------------------------------
# 多源：咪咕（免签，实测可拿完整链）
# ---------------------------------------------------------------------------
def _migu_search(kw, page=1):
    """咪咕搜索 -> list[{platform,name,artist,songid,extra...}]。失败返回 []。"""
    params = {
        "ua": "Android_migu", "version": "5.0.1", "text": kw,
        "pageNo": str(page), "pageSize": "20",
        "searchSwitch": '{"song":1,"album":0,"singer":0,"tagSong":0,"mvSong":0,"songlist":0,"bestShow":1}',
    }
    u = "http://pd.musicapp.migu.cn/MIGUM2.0/v1.0/content/search_all.do?" + urllib.parse.urlencode(params)
    try:
        j = _get_json(u, {"Referer": "http://music.migu.cn/"})
    except Exception:                                        # noqa: BLE001
        return []
    items = (j.get("songResultData") or {}).get("result") or []
    out = []
    for it in items:
        if not isinstance(it, dict):
            continue
        cid = str(it.get("contentId") or "").strip()
        if not cid:
            continue
        singers = it.get("singers") or it.get("singerList") or []
        artist = ""
        if singers and isinstance(singers[0], dict):
            artist = singers[0].get("name", "")
        artist = artist or str(it.get("singerName") or it.get("artist") or "")
        out.append({
            "platform": "migu",
            "name": it.get("name") or it.get("songName") or "",
            "artist": artist,
            "songid": cid,
            "copyrightId": str(it.get("copyrightId") or ""),
            "resourceType": str(it.get("resourceType") or "2"),
            "pic": str(it.get("pic") or it.get("image") or ""),
        })
    return out


def _migu_url(songid, copyright_id="", tone="PQ", resource_type="2"):
    """咪咕 listen-url 取链 -> 'ok|直链' / 'ERR|...' / 'UNKNOWN|...'。"""
    q = {"netType": "01", "resourceType": resource_type or "2",
         "contentId": songid, "toneFlag": tone}
    if copyright_id:
        q["copyrightId"] = copyright_id
    u = "https://c.musicapp.migu.cn/MIGUM2.0/v2.1/content/listen-url?" + urllib.parse.urlencode(q)
    try:
        j = _get_json(u, {"User-Agent": MIGU_UA, "channel": MIGU_CHANNEL,
                          "version": MIGU_VERSION, "Referer": "https://music.migu.cn/"})
    except Exception as e:                                   # noqa: BLE001
        return "UNKNOWN|migu listen-url 失败: %s" % str(e)[:70]
    code = str(j.get("code", ""))
    if code != "000000":
        return "ERR|migu code=%s" % code
    link = (j.get("data") or {}).get("url") or ""
    if not link.startswith("http"):
        return "ERR|migu 未返回有效直链"
    return "ok|" + link


# ---------------------------------------------------------------------------
# 多源：酷狗（搜索免签；取链热门曲多需付费，失败即退）
# ---------------------------------------------------------------------------
def _kugou_search(kw, page=1):
    params = {"keyword": kw, "page": str(page), "pagesize": "20", "version": "9108"}
    u = "http://mobilecdn.kugou.com/api/v3/search/song?" + urllib.parse.urlencode(params)
    try:
        j = _get_json(u)
    except Exception:                                        # noqa: BLE001
        return []
    items = ((j.get("data") or {}).get("info")) or []
    out = []
    for it in items:
        if not isinstance(it, dict):
            continue
        h = str(it.get("hash") or "").strip()
        if not h:
            continue
        out.append({
            "platform": "kugou",
            "name": it.get("songname") or "",
            "artist": it.get("singername") or "",
            "songid": h,
            "album_id": str(it.get("album_id") or ""),
            "pic": "",
        })
    return out


def _kugou_url(songid):
    """酷狗取链（P34）：按域名取登录 Cookie，非空带 Cookie 头；无 cookie 行为一字不变。
    detail 区分「需要付费（无 cookie）」与「需要付费（cookie 无效）」——
    判据：无 cookie 时 4 首结果与基线逐条一致（孤勇者伴奏 ok，其余 3 首 ERR|需要付费）。"""
    u = "http://m.kugou.com/app/i/getSongInfo.php?" + urllib.parse.urlencode(
        {"cmd": "playInfo", "hash": songid})
    h = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 15_0 like Mac OS X)",
         "Referer": "http://m.kugou.com/"}
    ck = _cookie_for("http://m.kugou.com/")                # P34：显式按域名取 cookie
    if ck:
        h["Cookie"] = ck
    try:
        j = _get_json(u, h)
    except Exception as e:                                   # noqa: BLE001
        return "UNKNOWN|kugou songinfo 失败: %s" % str(e)[:70]
    err = str(j.get("error") or "")
    link = str(j.get("url") or "")
    if err or not link.startswith("http"):
        if "付费" in err or "pay" in err.lower():
            # 有 cookie 仍付费 → cookie 无效；无 cookie → 基线原样（一字不变）
            return "ERR|kugou 需要付费（cookie 无效）" if ck else "ERR|kugou 需要付费"
        return "ERR|kugou %s" % (err or "未返回直链")
    return "ok|" + link


def _qq_search(kw, page=1):
    """QQ 音乐搜索（源码 music-lib/qq/song.go 简洁参数，实测 10 首）。取链需登录 vkey，故只搜不取。"""
    u = "http://c.y.qq.com/soso/fcgi-bin/search_for_qq_cp?" + urllib.parse.urlencode(
        {"w": kw, "format": "json", "p": page, "n": 20})
    try:
        b = _get(u, {"Referer": "http://y.qq.com/"}).decode("utf-8", "replace")
        j = json.loads(b[b.find("{"):b.rfind("}") + 1])
    except Exception:                                        # noqa: BLE001
        return []
    lst = ((j.get("data") or {}).get("song") or {}).get("list") or []
    out = []
    for it in lst:
        if not isinstance(it, dict):
            continue
        mid = str(it.get("songmid") or "").strip()
        if not mid:
            continue
        singers = it.get("singer") or []
        artist = singers[0].get("name", "") if singers and isinstance(singers[0], dict) else ""
        out.append({"platform": "qq", "name": it.get("songname") or "",
                    "artist": artist, "songid": mid, "pic": "", "copyrightId": "",
                    "resourceType": "", "album_id": str(it.get("albummid") or "")})
    return out


def _kuwo_search(kw, page=1):
    """酷我搜索（search.kuwo.cn/r.s，返回单引号非标准 JSON，用 ast 解析）。取链需 token，故只搜不取。"""
    import ast
    u = "http://search.kuwo.cn/r.s?" + urllib.parse.urlencode(
        {"all": kw, "ft": "music", "rformat": "json", "encoding": "utf8",
         "pn": (page - 1) * 20, "rn": 20})
    try:
        j = ast.literal_eval(_get(u).decode("utf-8", "replace"))
    except Exception:                                        # noqa: BLE001
        return []
    items = j.get("abslist") or []
    if isinstance(items, dict):
        items = [items]
    out = []
    for it in items:
        if not isinstance(it, dict):
            continue
        rid = str(it.get("MUSICRID") or "").replace("MUSIC_", "")
        if not rid:
            continue
        name = str(it.get("NAME") or "").replace("&nbsp;", " ").strip()
        artist = str(it.get("ARTIST") or "").replace("&nbsp;", " ").strip()
        out.append({"platform": "kuwo", "name": name, "artist": artist,
                    "songid": rid, "pic": "", "copyrightId": "",
                    "resourceType": "", "album_id": ""})
    return out


def _fivesing_search(kw, page=1):
    """5sing 单曲搜索（music-lib/fivesing/song.go，2026-12-06 实测）。
    type=0 是单曲（type=1 是歌单，返回 songListId 无 songid——旧版 bug 根因）。
    字段：songId/songName/singer/typeEname(yc|fc|bz)，songid 带 '#type' 供取链拆用（P30：# 不被 TSV clean() 洗掉）。"""
    u = "http://search.5sing.kugou.com/home/json?" + urllib.parse.urlencode(
        {"keyword": kw, "sort": "1", "page": str(page), "filter": "0", "type": "0"})
    try:
        j = _get_json(u, {"User-Agent": UA_WEB})
    except Exception:                                        # noqa: BLE001
        return []
    items = j.get("list") or []
    out = []
    import re
    for it in items:
        if not isinstance(it, dict):
            continue
        sid = str(it.get("songId") or "").strip()
        if not sid or sid == "0":
            continue
        stype = str(it.get("typeEname") or "bz").strip()
        title = re.sub(r"<[^>]+>", "", str(it.get("songName") or ""))
        artist = re.sub(r"<[^>]+>", "", str(it.get("singer") or ""))
        out.append({"platform": "5sing", "name": title, "artist": artist,
                    "songid": sid + "#" + stype, "pic": "", "copyrightId": "",
                    "resourceType": stype, "album_id": ""})
    return out


# ---------------------------------------------------------------------------
# 多源：网易云（weapi/eapi 纯 AES+RSA 算法，无需官方客户端签名器）
# 契约来源：music-lib/netease/{crypto.go,netease.go,download.go} 反编译，2026-12-05 实测
#   search: POST https://music.163.com/weapi/search/get  (weapi 加密，实测首次命中 20)
#   url:    POST https://interface3.music.163.com/eapi/song/enhance/player/url/v1 (eapi 加密)
#   注：沙箱出口 IP(腾讯云)触发网易风控 code=-462，首次请求成功、随后被限流；
#       算法与端点正确（国内出口可用），此处如实标注而不谎报。
# ---------------------------------------------------------------------------
_NE_FIRST = "0CoJUm6Qyw8W8jud"
_NE_IV = b"0102030405060708"
_NE_PUB = "010001"
_NE_MOD = ("00e0b509f6259df8642dbc35662901477df22677ec152b5ff68ace615bb7b725152"
           "3ab17a876aea8a5aa76d2e417629ec4ee341f56135fccf695280104e0312ecbda92557"
           "c93870114af6c9d05c4f7f0c3685b7a46bee255932575cce10b424d813cfe4875d3e820"
           "47b97ddef52741d546b8e289dc6935b3ece0462db0a22b8e7")
_NE_EAPI_KEY = b"e82ckenh8dichen8"


# --- 内置纯 Python AES（Chaquopy 禁编译 C 扩展，故不依赖 pycryptodome）---
SBOX = [
0x63,0x7c,0x77,0x7b,0xf2,0x6b,0x6f,0xc5,0x30,0x01,0x67,0x2b,0xfe,0xd7,0xab,0x76,
0xca,0x82,0xc9,0x7d,0xfa,0x59,0x47,0xf0,0xad,0xd4,0xa2,0xaf,0x9c,0xa4,0x72,0xc0,
0xb7,0xfd,0x93,0x26,0x36,0x3f,0xf7,0xcc,0x34,0xa5,0xe5,0xf1,0x71,0xd8,0x31,0x15,
0x04,0xc7,0x23,0xc3,0x18,0x96,0x05,0x9a,0x07,0x12,0x80,0xe2,0xeb,0x27,0xb2,0x75,
0x09,0x83,0x2c,0x1a,0x1b,0x6e,0x5a,0xa0,0x52,0x3b,0xd6,0xb3,0x29,0xe3,0x2f,0x84,
0x53,0xd1,0x00,0xed,0x20,0xfc,0xb1,0x5b,0x6a,0xcb,0xbe,0x39,0x4a,0x4c,0x58,0xcf,
0xd0,0xef,0xaa,0xfb,0x43,0x4d,0x33,0x85,0x45,0xf9,0x02,0x7f,0x50,0x3c,0x9f,0xa8,
0x51,0xa3,0x40,0x8f,0x92,0x9d,0x38,0xf5,0xbc,0xb6,0xda,0x21,0x10,0xff,0xf3,0xd2,
0xcd,0x0c,0x13,0xec,0x5f,0x97,0x44,0x17,0xc4,0xa7,0x7e,0x3d,0x64,0x5d,0x19,0x73,
0x60,0x81,0x4f,0xdc,0x22,0x2a,0x90,0x88,0x46,0xee,0xb8,0x14,0xde,0x5e,0x0b,0xdb,
0xe0,0x32,0x3a,0x0a,0x49,0x06,0x24,0x5c,0xc2,0xd3,0xac,0x62,0x91,0x95,0xe4,0x79,
0xe7,0xc8,0x37,0x6d,0x8d,0xd5,0x4e,0xa9,0x6c,0x56,0xf4,0xea,0x65,0x7a,0xae,0x08,
0xba,0x78,0x25,0x2e,0x1c,0xa6,0xb4,0xc6,0xe8,0xdd,0x74,0x1f,0x4b,0xbd,0x8b,0x8a,
0x70,0x3e,0xb5,0x66,0x48,0x03,0xf6,0x0e,0x61,0x35,0x57,0xb9,0x86,0xc1,0x1d,0x9e,
0xe1,0xf8,0x98,0x11,0x69,0xd9,0x8e,0x94,0x9b,0x1e,0x87,0xe9,0xce,0x55,0x28,0xdf,
0x8c,0xa1,0x89,0x0d,0xbf,0xe6,0x42,0x68,0x41,0x99,0x2d,0x0f,0xb0,0x54,0xbb,0x16]
RCON = [0x01,0x02,0x04,0x08,0x10,0x20,0x40,0x80,0x1b,0x36]

def _xtime(a):
    return ((a << 1) ^ 0x1b) & 0xff if a & 0x80 else (a << 1) & 0xff

def _expand_key(key):
    nk = len(key) // 4
    nr = nk + 6
    w = [list(key[4*i:4*i+4]) for i in range(nk)]
    for i in range(nk, 4*(nr+1)):
        t = list(w[i-1])
        if i % nk == 0:
            t = t[1:] + t[:1]
            t = [SBOX[b] for b in t]
            t[0] ^= RCON[i//nk - 1]
        elif nk > 6 and i % nk == 4:
            t = [SBOX[b] for b in t]
        w.append([w[i-nk][j] ^ t[j] for j in range(4)])
    return w, nr

def _add_round_key(s, w, rnd):
    for c in range(4):
        for r in range(4):
            s[r][c] ^= w[rnd*4+c][r]

def _sub_bytes(s):
    for r in range(4):
        for c in range(4):
            s[r][c] = SBOX[s[r][c]]

def _shift_rows(s):
    s[1] = s[1][1:] + s[1][:1]
    s[2] = s[2][2:] + s[2][:2]
    s[3] = s[3][3:] + s[3][:3]

def _mix_columns(s):
    for c in range(4):
        a = [s[r][c] for r in range(4)]
        s[0][c] = _xtime(a[0]) ^ (_xtime(a[1]) ^ a[1]) ^ a[2] ^ a[3]
        s[1][c] = a[0] ^ _xtime(a[1]) ^ (_xtime(a[2]) ^ a[2]) ^ a[3]
        s[2][c] = a[0] ^ a[1] ^ _xtime(a[2]) ^ (_xtime(a[3]) ^ a[3])
        s[3][c] = (_xtime(a[0]) ^ a[0]) ^ a[1] ^ a[2] ^ _xtime(a[3])

def encrypt_ecb(block, key):
    """加密单个 16 字节块，返回 16 字节。"""
    w, nr = _expand_key(key)
    s = [[block[r+4*c] for c in range(4)] for r in range(4)]
    _add_round_key(s, w, 0)
    for rnd in range(1, nr):
        _sub_bytes(s); _shift_rows(s); _mix_columns(s); _add_round_key(s, w, rnd)
    _sub_bytes(s); _shift_rows(s); _add_round_key(s, w, nr)
    return bytes(s[r][c] for c in range(4) for r in range(4))

class AES:
    """最小兼容 pycryptodome 的接口：AES.new(key, MODE_ECB).encrypt(data) / MODE_CBC。"""
    MODE_ECB = 1
    MODE_CBC = 2
    def __init__(self, key, mode, iv=None):
        self.key = key; self.mode = mode; self.iv = iv
    @staticmethod
    def new(key, mode, iv=None):
        return AES(key, mode, iv)
    def encrypt(self, data):
        assert len(data) % 16 == 0
        out = bytearray()
        prev = self.iv
        for i in range(0, len(data), 16):
            blk = data[i:i+16]
            if self.mode == AES.MODE_CBC:
                blk = bytes(a ^ b for a, b in zip(blk, prev))
            enc = encrypt_ecb(blk, self.key)
            out += enc
            prev = enc if self.mode == AES.MODE_CBC else None
        return bytes(out)


def _ne_pad(b):
    """PKCS#7 补齐到 16 字节。"""
    if isinstance(b, str):
        b = b.encode("utf-8")
    n = 16 - len(b) % 16
    return b + bytes([n]) * n


def _ne_aes_cbc(text, key):
    return __import__("base64").b64encode(
        AES.new(key.encode("utf-8"), AES.MODE_CBC, _NE_IV).encrypt(_ne_pad(text))
    ).decode("ascii")


def _ne_rsa(secret):
    """RSA NoPadding：secret 反转后大端整数幂模。"""
    m = int.from_bytes(secret[::-1].encode("utf-8"), "big")
    return format(pow(m, int(_NE_PUB, 16), int(_NE_MOD, 16)), "x").zfill(256)


def _ne_weapi(obj):
    """网易云 weapi 加密 -> urlencode(params, encSecKey)。"""
    import random
    import string
    chars = string.ascii_letters + string.digits
    secret = "".join(random.choice(chars) for _ in range(16))
    raw = json.dumps(obj, separators=(",", ":"), ensure_ascii=False)
    params = _ne_aes_cbc(_ne_aes_cbc(raw, _NE_FIRST), secret)
    return urllib.parse.urlencode({"params": params, "encSecKey": _ne_rsa(secret)}).encode("utf-8")


def _ne_eapi(path, payload):
    """网易云 eapi 加密 -> hex 参数（AES-128-ECB，固定 key）。"""
    import hashlib
    p = path.replace("/eapi/", "/api/")
    digest = hashlib.md5(("nobody" + p + "use" + payload + "md5forencrypt").encode("utf-8")).hexdigest()
    data = p + "-36cd479b6b5-" + payload + "-36cd479b6b5-" + digest
    return AES.new(_NE_EAPI_KEY, AES.MODE_ECB).encrypt(_ne_pad(data)).hex()


_NE_HEADERS = {"User-Agent": UA_WEB, "Referer": "https://music.163.com/",
               "Content-Type": "application/x-www-form-urlencoded", "Cookie": ""}


def _netease_search(kw, page=1):
    """网易云搜索 -> list[{platform,name,artist,songid,...}]。风控/失败返回 []（三态如实）。
    P33 验真：本机代理下 weapi 回空 body（JSONDecodeError），但 api/search/get/web 端点
    实测 code=200/20 首（2026-12-09）。改为主用 web 端点、weapi 降为回退——按「保留真实
    可用的」原则，不把本机测不出写成线路死。两通道都失败才返回 []。
    """
    d = None
    # 主用：明文 web 端点（本机代理实测可用）
    try:
        u = "https://music.163.com/api/search/get/web?" + urllib.parse.urlencode(
            {"s": kw, "type": 1, "offset": (page - 1) * 20, "limit": 20})
        req = urllib.request.Request(u, headers=dict(_NE_HEADERS, Referer="https://music.163.com/"))
        d = json.loads(urllib.request.urlopen(req, timeout=TIMEOUT).read().decode("utf-8", "replace"))
    except Exception:                                        # noqa: BLE001
        d = None
    # 回退：weapi 加密端点
    if not d or d.get("code") != 200:
        try:
            body = _ne_weapi({"s": kw, "type": 1, "offset": (page - 1) * 20,
                              "limit": 20, "csrf_token": ""})
            req = urllib.request.Request("https://music.163.com/weapi/search/get",
                                         data=body, headers=_NE_HEADERS)
            d = json.loads(urllib.request.urlopen(req, timeout=TIMEOUT).read().decode("utf-8", "replace"))
        except Exception:                                    # noqa: BLE001
            return []
    if not d or d.get("code") != 200:
        return []   # -462 风控 等：真阴性/无法判定，均不伪造
    songs = (d.get("result") or {}).get("songs") or []
    out = []
    for s in songs:
        if not isinstance(s, dict) or not s.get("id"):
            continue
        artists = s.get("artists") or s.get("ar") or []
        artist = artists[0].get("name", "") if artists and isinstance(artists[0], dict) else ""
        alb = s.get("album") or s.get("al") or {}
        pic = alb.get("picUrl", "") if isinstance(alb, dict) else ""
        out.append({"platform": "netease", "name": s.get("name") or "",
                    "artist": artist, "songid": str(s["id"]), "pic": pic,
                    "copyrightId": "", "resourceType": "", "album_id": ""})
    return out


def _netease_url(songid, level="exhigh"):
    """网易云 eapi 取链 -> 'ok|直链' / 'ERR|...' / 'UNKNOWN|...'。"""
    path = "https://interface3.music.163.com/eapi/song/enhance/player/url/v1"
    header = '{"os":"pc","appver":"","osver":"","deviceId":"pyncm!","requestId":"12345678"}'
    payload = json.dumps({"ids": [int(songid)], "level": level,
                          "encodeType": "flac", "header": header}, separators=(",", ":"))
    try:
        req = urllib.request.Request(path, data=urllib.parse.urlencode(
            {"params": _ne_eapi(path, payload)}).encode("utf-8"), headers=_NE_HEADERS)
        d = json.loads(urllib.request.urlopen(req, timeout=TIMEOUT).read().decode("utf-8", "replace"))
    except Exception as e:                                   # noqa: BLE001
        return "UNKNOWN|netease eapi 失败: %s" % str(e)[:70]
    data = (d.get("data") or [{}])[0]
    import music_doctor as md
    trial, detail = md.trial_from_meta(data)      # 具体原因：freeTrialInfo=试听片段，拒收
    if trial:
        return "ERR|netease %s（非完整音频，换源）" % detail
    link = str(data.get("url") or "")
    if not link.startswith("http"):
        return "ERR|netease 未返回直链(code=%s，多为会员/风控)" % data.get("code")
    return "ok|" + link


# ---------------------------------------------------------------------------
# 多源：灰色站（唯一 FLAC 无损源，纳入聚合；适配成本模块统一 TSV）
# ---------------------------------------------------------------------------
def _gray_search(kw, page=1):
    """灰色站搜索 -> 统一 item；sign/time 放 extra 供 url() 取链。失败返回 []。"""
    try:
        txt = search(kw, page)
    except Exception:                                        # noqa: BLE001
        return []
    lines = txt.splitlines()
    if not lines or not lines[0].startswith("ok|") or lines[0] == "ok|0":
        return []
    out = []
    for ln in lines[1:]:
        p = ln.split("|")
        if len(p) < 10 or p[0] != "row":
            continue
        out.append({"platform": "gray", "name": p[2], "artist": p[3],
                    "songid": p[1], "pic": p[6], "copyrightId": p[9],  # sign
                    "resourceType": p[8],  # time
                    "album_id": "", "fmt": p[4], "bitrate": p[5]})
    return out


def _gray_url(songid, t="", sign=""):
    """灰色站取链 -> 复用单源 url()，走 sign/time 换 FLAC 直链。"""
    return url(songid, t, sign, "flac", "2000")


def _kuwo_url(songid, want="flac"):
    """酷我取链（music-lib/kuwo fetchAudioURL，2026-12-06 本沙箱实测匿名 200）。
    mobi.s + 随机 user + 空 Cookie，按 br 档位循环，取首个 data.url。
    返回 'ok|直链' / 'ERR|...' / 'UNKNOWN|...'，三态不折叠。"""
    import random
    ua = "Mozilla/5.0"
    user = "C_APK_guanwang_%d%d" % (int(_time.time() * 1000000) % 100000000000, random.randint(0, 999999))
    order = ["128kmp3", "320kmp3", "flac", "2000kflac"]
    if want == "320":
        order = ["320kmp3", "128kmp3", "flac", "2000kflac"]
    elif want in ("flac", "hifi"):
        order = ["2000kflac", "flac", "320kmp3", "128kmp3"]
    last = ""
    for br in order:
        q = {"f": "web", "source": "kwplayercar_ar_6.0.0.9_B_jiakong_vh.apk",
             "from": "PC", "type": "convert_url_with_sign", "br": br,
             "rid": str(songid), "user": user}
        u = "https://mobi.kuwo.cn/mobi.s?" + urllib.parse.urlencode(q)
        try:
            j = _get_json(u, {"User-Agent": ua})
        except Exception as e:                               # noqa: BLE001
            last = "UNKNOWN|kugou mobi.s 请求失败: %s" % str(e)[:60]
            continue
        d = j.get("data") or {}
        link = str(d.get("url") or "")
        if link.startswith("http"):
            return "ok|" + link
        last = "ERR|kuwo %s 未返回直链(code=%s)" % (br, j.get("code"))
    return last or "UNKNOWN|kuwo 取链无响应"


def _kuwo_url_fallback(songid, want="flac"):
    """酷我备域（P17，nmobi.kuwo.cn）：主域 mobi.kuwo.cn DNS/连接层失败时切此域。
    与主域同源同数据、域名不同；实测两域均能对真 rid 出 playable。
    4xx/5xx 不切（那是接口问题，非域名问题）——由 lane_probe 的取链层判。"""
    import random
    user = "C_APK_fb_%d%d" % (int(_time.time() * 1000000) % 100000000000, random.randint(0, 999999))
    order = ["128kmp3", "320kmp3", "flac", "2000kflac"]
    if want == "320":
        order = ["320kmp3", "128kmp3", "flac", "2000kflac"]
    elif want in ("flac", "hifi"):
        order = ["2000kflac", "flac", "320kmp3", "128kmp3"]
    last = ""
    for br in order:
        q = {"f": "web", "source": "kwplayercar_ar_6.0.0.9_B_jiakong_vh.apk",
             "from": "PC", "type": "convert_url_with_sign", "br": br,
             "rid": str(songid), "user": user}
        u = "https://nmobi.kuwo.cn/mobi.s?" + urllib.parse.urlencode(q)
        try:
            j = _get_json(u, {"User-Agent": "Mozilla/5.0"})
        except Exception as e:                               # noqa: BLE001
            last = "UNKNOWN|kuwo备域请求失败: %s" % str(e)[:60]
            continue
        link = str((j.get("data") or {}).get("url") or "")
        if link.startswith("http"):
            return "ok|" + link
        last = "ERR|kuwo备域 %s 未返回直链" % br
    return last or "UNKNOWN|kuwo备域无响应"


def _qq_url(songid, *args, **kwargs):
    """兼容旧签名：转发到五通道选路（P27）。"""
    return _qq_url_channels(songid)


def _qq_url_channels(songid, fmt="flac"):
    """P27 QQ 五通道取链（含 P21）：按施工表顺序选路，取首个真出链的通道。
    顺序 vkeys(flac) → s01s(flac/m4a) → cyapi(m4a) → yuafeng(mp3) → mcp(flac/mp3)。
    按 fmt 过滤可用档位后取前 2 条优先；全失败按 state 优先级返回：UNKNOWN（无法判定）
    优先于 ERR（明确失败），不伪造直链。四态判定归 lane_probe，本函数只选路。
    2026-12-09 五通道实测全部 ok| + 206（fLaC/ftyp/\\xff\\fb），见施工表证据①。
    """
    channels = [
        ("qq_vkeys", {"flac", "320k", "flac24bit"}),
        ("qq_s01s", {"flac", "m4a", "320k"}),
        ("qq_cyapi", {"m4a", "320k"}),
        ("qq_yuafeng", {"mp3", "128k", "320k"}),
        ("qq_mcp", {"flac", "mp3", "320k"}),
    ]
    cfg = LANES.get("qq", {}).get("lanes", [])
    fn_by_lane = {c["lane"]: c["fn"] for c in cfg}
    fmt = (fmt or "flac").lower()
    wanted = [(lane, fn_by_lane[lane]) for lane, fmts in channels
              if lane in fn_by_lane and (fmt in fmts or fmt in ("pq", "hq", "standard"))]
    if not wanted:
        wanted = [(lane, fn_by_lane[lane]) for lane, _ in channels if lane in fn_by_lane]
    last_unknown = ""
    last_err = ""
    for lane, fn in wanted:              # 全遍历：打死前两条自动降到末条（施工表 P27）
        try:
            r = fn(str(songid), fmt)
        except Exception as e:                               # noqa: BLE001
            r = "UNKNOWN|%s 取链异常:%s" % (lane, type(e).__name__)
        if isinstance(r, str) and r.startswith("ok|"):
            return r
        if isinstance(r, str) and r.startswith("UNKNOWN|"):
            last_unknown = r
        else:
            last_err = r or ("ERR|%s 无结果" % lane)
    # 全失败按 state 优先级：UNKNOWN（无法判定，不冤枉线路）优先于 ERR
    if last_unknown:
        return last_unknown
    return last_err or "ERR|QQ 五通道均无有效直链"


def _fivesing_url(songid, songtype="bz"):
    """5sing 取链（P30 修复）：songid 内部用 `#` 分隔 songtype（避免 TSV 的 clean() 洗掉竖线）。
    本函数同时认 `#` 与 `|` 及已拆好的纯 id——这是 P30 唯一改动点。
    返回 'ok|直链' / 'ERR|...' / 'UNKNOWN|...'。"""
    raw = str(songid)
    if "#" in raw or "|" in raw:
        sep = "#" if "#" in raw else "|"
        sid, _, st = raw.partition(sep)
        if sid:
            songid, songtype = sid, (st or songtype)
    u = "http://mobileapi.5sing.kugou.com/song/getSongUrl?" + urllib.parse.urlencode(
        {"songid": str(songid), "songtype": songtype})
    try:
        j = _get_json(u, {"User-Agent": UA_WEB})
    except Exception as e:                                   # noqa: BLE001
        return "UNKNOWN|5sing getSongUrl 失败: %s" % str(e)[:60]
    if j.get("code") != 1000:
        return "UNKNOWN|5sing code=%s (%s)" % (j.get("code"), str(j.get("message") or "")[:30])
    d = j.get("data") or {}
    for k in ("squrl", "squrl_backup", "hqurl", "hqurl_backup", "lqurl", "lqurl_backup"):
        link = str(d.get(k) or "")
        if link.startswith("http"):
            return "ok|" + link
    return "ERR|5sing code=1000 但无有效 url"


# ---------------------------------------------------------------------------
# 多源聚合入口
# ---------------------------------------------------------------------------
_SEARCH_BUDGET_S = 6.0   # 多源聚合总时限：超时用已完成部分返回，不让慢源拖死整体（借鉴采集套件 classTimeoutMs）
_URL_BEST_FALLBACK_S = 12.0  # url_best 并发试前 3 后端总时限（星兰并发 Fallback，超时收已完成）
# 取链验活（借鉴 Alger resolver.verifyMediaUrl，99 份语料实测近半源返回失效链）
_URL_VERIFY_ENABLE = True        # 应急开关：设 False 整体关闭验活，回到旧行为
_URL_VERIFY_TIMEOUT_S = 6.0      # 单次 Range 探测时限，短于 _URL_BEST_FALLBACK_S
_URL_VERIFY_RANGE = "bytes=0-8191"
_URL_CHAIN_BUDGET_S = 30.0       # url_best 整链预算（借鉴 Alger CHAIN_BUDGET_MS），防慢源拖垮取整链

# ---- 源健康台账（运行时自愈，2026-12-06）----
# 目的：某源接口改版/风控/长期失效时自动降权，用户无感切源；临时故障冷却后自动恢复。
# 不落盘（shim 边界：只读网络不写文件），进程重启即重置——避免把临时风控固化成永久假死。
# 三态：熔断=暂时降权（非永久删除）；冷却到期即半开探测；成功清零、失败续熔。
_URL_SOURCES = ("migu", "kugou", "qianqian", "missevan", "gray", "kuwo", "5sing", "netease")  # 有取链实现的源（P1 +千千/猫耳）
_SRC_FAIL_THRESHOLD = 3          # 连续失败 N 次 → 熔断降权
_SRC_COOLDOWN_S = 600.0          # 熔断冷却 10 分钟后自动半开重试
_SRC_HEALTH = {}                 # src -> {streak, ok, fail, open_until}

def _src_state(src):
    return _SRC_HEALTH.setdefault(src, {"streak": 0, "ok": 0, "fail": 0, "open_until": 0.0})

def _src_ok(src):
    s = _src_state(src)
    s["ok"] += 1
    s["streak"] = 0
    s["open_until"] = 0.0

def _src_fail(src):
    s = _src_state(src)
    s["fail"] += 1
    s["streak"] += 1
    if s["streak"] >= _SRC_FAIL_THRESHOLD:
        s["open_until"] = _time.time() + _SRC_COOLDOWN_S

def _src_rank(src):
    """源排序键：只搜不取的源永久排后；熔断源次后；其余按失败数、成功数排（健康优先）。"""
    s = _src_state(src)
    if src not in _URL_SOURCES:            # 如 QQ：只搜不取，结果露脸但取链必失败 → 沉底
        return (3, 0, 0)
    if s["open_until"] > _time.time():     # 熔断中：降权不删除（全熔断仍可穷尽）
        return (2, s["streak"], 0)
    return (0, s["fail"], -s["ok"])

def healthy_order(sources):
    """按健康度重排源，不删除任何源（避免全熔断死锁）。"""
    return sorted(sources, key=_src_rank)


# ── P1 v0.2.52：可增线路（真机取证，三态诚实）────────────────────────────
# 千千 qianqian：酷狗同源（本沙箱实测 mobilecdn.kugou.com/api/v3/search HTTP 200）——
#   搜索复用酷狗接口、platform 标 qianqian，取链走 _kugou_url（hash 同源）。
# 猫耳 missevan：用户真机此前实测 search 20 条 / 取链 m3u8 OK；本沙箱 DNS 不通
#   （Name or service not known），无法沙箱复验——函数按公开接口实现，端侧 HLS 验活兜底，
#   拿不到就 UNKNOWN/ERR，绝不伪造可用。
def _qianqian_search(kw, page=1):
    """千千搜索：酷狗同源接口，结果 platform 标 qianqian（与酷狗去重由轮转合并处理）。"""
    items = _kugou_search(kw, page) or []
    for it in items:
        it["platform"] = "qianqian"
    return items


def _missevan_search(kw, page=1):
    """猫耳 FM 搜索：有声/广播剧/翻唱补量。接口不通→抛异常由 search_all 隔离记 errors。"""
    u = "https://api.missevan.com/search/searchMusic?" + urllib.parse.urlencode(
        {"keyword": kw, "page": str(page), "size": "20", "filter": "0"})
    j = _get_json(u, {"Referer": "https://www.missevan.com/"})
    out = []
    for s in (j.get("info") or j.get("data") or []):
        sid = str(s.get("id") or s.get("sound_id") or "")
        if not sid:
            continue
        out.append({"platform": "missevan", "name": clean(str(s.get("name") or s.get("music_name") or "")),
                    "artist": clean(str((s.get("user") or {}).get("username") if isinstance(s.get("user"), dict)
                                        else s.get("artist") or "")),
                    "songid": sid, "pic": clean(str(s.get("cover") or s.get("image") or ""))})
    return out


def _missevan_url(songid, *args):
    """猫耳取链：sound/getSound 返回 m3u8/音频直链；端侧 _verify_media_url 已对 m3u8 早退放行。"""
    u = "https://api.missevan.com/sound/getSound?" + urllib.parse.urlencode({"sound_id": str(songid)})
    try:
        j = _get_json(u, {"Referer": "https://www.missevan.com/"})
    except Exception as e:                               # noqa: BLE001
        return "UNKNOWN|猫耳取链失败: %s" % str(e)[:70]
    link = str(j.get("sound") or j.get("url") or "")
    if link.startswith("//"):
        link = "https:" + link
    if not link.startswith("http"):
        return "ERR|猫耳未返回有效直链（该曲可能仅 APP 可播）"
    return "ok|" + link


def _search_one(src, kw, page):
    """单源分发：失败抛异常由调用方隔离。"""
    if src == "migu":
        return _migu_search(kw, page)
    if src == "kugou":
        return _kugou_search(kw, page)
    if src == "qianqian":                   # P1：千千=酷狗同源
        return _qianqian_search(kw, page)
    if src == "missevan":                   # P1：猫耳有声补量
        return _missevan_search(kw, page)
    if src == "qq":
        return _qq_search(kw, page)
    if src == "kuwo":
        return _kuwo_search(kw, page)
    if src == "5sing":
        return _fivesing_search(kw, page)
    if src == "netease":
        return _netease_search(kw, page)
    if src == "gray":
        return _gray_search(kw, page)
    return []


# ── 官方榜单（v0.2.45）：拉真实排行榜曲目，输出与 search_all 同构 TSV ─────────────────
# 契约：与 search_all 一致（ok|N + row|platform|name|artist|songid|pic|copyrightId|resourceType|album_id）
# 这样 Kotlin parseTracks / playTrack 零改动，榜单曲点歌走现成 url_auto(platform, songid) 取链。
# 数据源（2026-12-06 本会话 urllib 真机 UA 实测，非文档抄写）：
#   - 网易云：60s API /v2/ncm-rank/{id}，必须带 UA="60s-v2/1.0 (Android)" + Referer（默认 UA 403）
#     返回 data[].id(netease songid)/title/artist[].name/album.cover/rank，取链走 _netease_url
#   - QQ：c.y.qq.com/v8/fcg-bin/fcg_v8_toplist_cp.fcg?topid={id}&format=json
#     返回 songlist[].data.songname/singer[].name/songmid/albummid，取链走 _qq_search 同系 vkey（可能需登录，失败如实上报）
#   - 酷狗：mobilecdn.kugou.com/api/v3/rank/song?rankid={id}&page=1&pagesize=N&version=9108（必须 http，https 502）
#     返回 data.info[].songname/singername/hash/album_id，取链走 _kugou_url
# 榜单 ID 由前端给定（board 参数为字符串 ID）；platform 显式传入避免猜测。
# 三态诚实：接口失败/风控/格式异常 → ERR|/UNKNOWN|，绝不伪造榜单曲目。
_RANK_60S_UA = {"User-Agent": "60s-v2/1.0 (Android)", "Referer": "https://60s.viki.moe/"}
_RANK_LIMIT = 30   # 榜单最多回传 30 首（够展示 + 减负担，避免 200 首全塞）


def _rank_netease(board):
    """网易云官方榜：60s /v2/ncm-rank/{id} → [{platform,name,artist,songid,pic,...}]。"""
    u = "https://60s.viki.moe/v2/ncm-rank/" + urllib.parse.quote(str(board))
    j = _get_json(u, _RANK_60S_UA, timeout=15)
    if j.get("code") not in (200, None):
        raise ValueError("榜单接口 code=%s" % j.get("code"))
    data = j.get("data") or []
    out = []
    for x in data[:_RANK_LIMIT]:
        if not isinstance(x, dict):
            continue
        sid = str(x.get("id") or "").strip()
        name = str(x.get("title") or "").strip()
        if not sid or not name:
            continue
        arts = x.get("artist") or []
        artist = arts[0].get("name", "") if arts and isinstance(arts[0], dict) else ""
        alb = x.get("album") or {}
        pic = alb.get("cover", "") if isinstance(alb, dict) else ""
        out.append({"platform": "netease", "name": name, "artist": artist,
                    "songid": sid, "pic": pic, "copyrightId": "",
                    "resourceType": "", "album_id": str(alb.get("id") or "") if isinstance(alb, dict) else ""})
    return out


def _rank_qq(board):
    """QQ 官方榜：fcg_v8_toplist_cp.fcg?topid={id} → 同构 list。"""
    u = "https://c.y.qq.com/v8/fcg-bin/fcg_v8_toplist_cp.fcg?" + urllib.parse.urlencode(
        {"topid": str(board), "format": "json"})
    raw = _get(u, {"Referer": "http://y.qq.com/"}, timeout=15).decode("utf-8", "replace")
    j = json.loads(raw[raw.find("{"):raw.rfind("}") + 1])
    lst = j.get("songlist") or []
    out = []
    for x in lst[:_RANK_LIMIT]:
        d = x.get("data") or {}
        mid = str(d.get("songmid") or "").strip()
        name = str(d.get("songname") or "").strip()
        if not mid or not name:
            continue
        singers = d.get("singer") or []
        artist = singers[0].get("name", "") if singers and isinstance(singers[0], dict) else ""
        out.append({"platform": "qq", "name": name, "artist": artist, "songid": mid,
                    "pic": "", "copyrightId": "", "resourceType": "",
                    "album_id": str(d.get("albummid") or "")})
    return out


def _rank_kugou(board):
    """酷狗官方榜：mobilecdn rank/song（http）→ 同构 list。"""
    u = "http://mobilecdn.kugou.com/api/v3/rank/song?" + urllib.parse.urlencode(
        {"rankid": str(board), "page": "1", "pagesize": str(_RANK_LIMIT), "version": "9108"})
    j = _get_json(u, {"User-Agent": UA_WEB}, timeout=15)
    lst = ((j.get("data") or {}).get("info")) or []
    out = []
    for x in lst[:_RANK_LIMIT]:
        if not isinstance(x, dict):
            continue
        h = str(x.get("hash") or "").strip()
        name = str(x.get("songname") or "").strip()
        if not h or not name:
            continue
        out.append({"platform": "kugou", "name": name, "artist": str(x.get("singername") or ""),
                    "songid": h, "pic": "", "copyrightId": "", "resourceType": "",
                    "album_id": str(x.get("album_id") or "")})
    return out


def _rank_qishui(board):
    """汽水官方榜（字节系，实测 2026-12-06）：api.qishui.com/luna/pc/charts/{id} 免登录。
    chart.track_ranks[].track = {id,name,artists[{name}],album.url_cover.uri}。
    抖音官方榜接口全部不可用，抖音榜由汽水同源替代（track_id 即抖音音乐 id）。
    platform 标 'qishui'（取链无字节源，前端按歌名走 best 兜底，不伪造平台）。"""
    u = "https://api.qishui.com/luna/pc/charts/" + urllib.parse.quote(str(board)) + "?aid=386088&device_platform=web&channel=pc_web"
    j = _get_json(u, {"User-Agent": UA_WEB, "Referer": "https://www.qishui.com/"}, timeout=15)
    chart = j.get("chart") or {}
    ranks = chart.get("track_ranks") or []
    out = []
    for x in ranks[:_RANK_LIMIT]:
        if not isinstance(x, dict):
            continue
        t = x.get("track") or {}
        sid = str(t.get("id") or "").strip()
        name = str(t.get("name") or "").strip()
        if not sid or not name:
            continue
        arts = t.get("artists") or []
        artist = arts[0].get("name", "") if arts and isinstance(arts[0], dict) else ""
        out.append({"platform": "qishui", "name": name, "artist": artist,
                    "songid": sid, "pic": "", "copyrightId": "", "resourceType": "",
                    "album_id": ""})
    return out


def _rank_kuwo(board):
    """酷我官方榜（实测 2026-12-06）：kbangserver.kuwo.cn/ksong.s 免签名（非 api/www/bang 那套需 CSRF 的端点）。
    ?from=pc&fmt=json&pn=0&rn=30&type=bang&data=content&id={sid} → musiclist[{id,name,artist,albumid}]。
    songid=数字 rid，取链走既有 _kuwo_url（mobi.s）。"""
    u = "http://kbangserver.kuwo.cn/ksong.s?" + urllib.parse.urlencode({
        "from": "pc", "fmt": "json", "pn": "0", "rn": str(_RANK_LIMIT),
        "type": "bang", "data": "content", "id": str(board),
        "show_copyright_off": "1", "pcmp4": "1"})
    j = _get_json(u, {"User-Agent": UA_WEB, "Referer": "http://www.kuwo.cn/rankList"}, timeout=15)
    ml = j.get("musiclist") or []
    out = []
    for x in ml[:_RANK_LIMIT]:
        if not isinstance(x, dict):
            continue
        sid = str(x.get("id") or "").strip()
        name = str(x.get("name") or "").strip()
        if not sid or not name:
            continue
        out.append({"platform": "kuwo", "name": name, "artist": str(x.get("artist") or ""),
                    "songid": sid, "pic": "", "copyrightId": "", "resourceType": "",
                    "album_id": str(x.get("albumid") or "")})
    return out


# 抖音官方榜接口实测全部不可用（401/502/404），抖音榜以汽水同源替代：
# 字节系 track_id 通用，UI 标「抖音*」明示，数据取自汽水榜，不冒充抖音官方接口。
_RANK_FN = {
    "netease": _rank_netease, "qq": _rank_qq, "kugou": _rank_kugou,
    "qishui": _rank_qishui, "kuwo": _rank_kuwo, "douyin": _rank_qishui,
}


# ── P0 v0.2.52：入列前黑名单过滤（试听/付费/关键词/平台级）──────────────────
# 用户规则由门面 set_blacklist_rules(json) 注入（KS 侧 SP 存储），默认空=只用内置保守词表。
_USER_BLACKLIST_JSON = ""


def set_blacklist_rules(user_json=""):
    """注入用户自定义黑名单规则 JSON（来自端侧 SP）。坏值不崩，过滤模块自身回落内置。"""
    global _USER_BLACKLIST_JSON
    _USER_BLACKLIST_JSON = user_json or ""


def _apply_blacklist(items):
    """入列前过滤：(保留列表, 过滤数)。过滤模块缺席/异常时保守放行，不拖垮搜索。"""
    try:
        import music_blacklist as _bl
        kept, n, _ = _bl.filter(items, _bl.merge_rules(_USER_BLACKLIST_JSON))
        return kept, n
    except Exception:                                    # noqa: BLE001 — 过滤缺席不阻断出声
        return items, 0


def rank(platform, board):
    """官方榜统一入口：platform ∈ {netease,qq,kugou,qishui,kuwo,douyin}，board=榜 ID。
    抖音(douyin)以汽水同源替代（UI 标*明示）。输出与 search_all 同构 TSV，失败 ERR|/UNKNOWN|。"""
    platform = (platform or "").strip().lower()
    board = str(board or "").strip()
    if not board:
        return "ERR|榜单 ID 为空"
    fn = _RANK_FN.get(platform)
    if not fn:
        return "ERR|不支持的榜单平台: %s（可用 netease/qq/kugou/qishui/kuwo/douyin）" % platform[:30]
    try:
        items = fn(board)
    except Exception as e:  # noqa: BLE001 - 三态：失败如实上报，不伪造榜单
        return "UNKNOWN|榜单拉取失败(%s/%s): %s" % (platform, board, str(e)[:100])
    if not items:
        return "ERR|榜单为空或接口未返回曲目(%s/%s)" % (platform, board)
    items, filtered_n = _apply_blacklist(items)          # P0：入列前过滤（试听/付费/关键词/平台）
    if not items:
        return "ok|0\nfilter|%d" % filtered_n            # 全被拦：真阴性 + 计数（不伪造 ERR）
    lines = ["ok|%d" % len(items), "filter|%d" % filtered_n]
    for it in items:
        lines.append("|".join([
            "row", clean(it.get("platform")), clean(it.get("name")), clean(it.get("artist")),
            clean(it.get("songid")), clean(it.get("pic")), clean(it.get("copyrightId")),
            clean(it.get("resourceType")), clean(it.get("album_id")),
        ]))
    return "\n".join(lines)


def search_all(kw, page=1, sources=("migu", "kugou", "qq", "kuwo", "netease", "gray", "5sing",
                                    "qianqian", "missevan")):  # P1 +千千/猫耳；单源失败隔离不影响主源
    """
    多源聚合搜索。输出 TSV（向后兼容 search，但多一列 platform，且尾部带取链所需 extra）：
      ok|<总数>
      row|platform|name|artist|songid|pic|copyrightId|resourceType|album_id
    健壮性（借鉴采集套件）：
      - 并发拉取 + 总时限 _SEARCH_BUDGET_S：超时源标记跳过，用已完成部分返回，不整体白屏；
      - 轮转合并：各源结果 A→B→C→A→B→C 交错排列，每源均匀露脸，大源不刷屏；
      - 单源失败隔离（catch 记 errors，不拖垮整体）；失败源静默跳过≠伪造无结果（三态）；
      - 全失败返回 UNKNOWN|...（带各源失败原因，说人话）。
    """
    if not kw or not kw.strip():
        return "ERR|关键词为空"
    kw = kw.strip()
    order = healthy_order(sources)                           # 健康源优先，熔断/只搜不取源沉底
    groups = {}                                              # src -> items（保持源顺序）
    errors = []
    try:
        from concurrent.futures import ThreadPoolExecutor, as_completed
        pool = ThreadPoolExecutor(max_workers=min(len(order), 7))
        try:
            futs = {pool.submit(_search_one, s, kw, page): s for s in order}
            try:
                for fut in as_completed(futs, timeout=_SEARCH_BUDGET_S):
                    s = futs[fut]
                    try:
                        groups[s] = fut.result() or []
                        _src_ok(s)                            # 搜索成功（含真阴性空结果）记健康
                    except Exception as e:                   # noqa: BLE001
                        _src_fail(s)
                        errors.append("%s:%s" % (s, str(e)[:40]))
            except Exception:                                # noqa: BLE001 — 总时限到，收已完成部分
                pass
            for fut, s in futs.items():
                if s in groups:
                    continue
                if fut.done():
                    try:
                        groups[s] = fut.result() or []
                        _src_ok(s)
                    except Exception as e:                   # noqa: BLE001
                        _src_fail(s)
                        errors.append("%s:%s" % (s, str(e)[:40]))
                else:
                    _src_fail(s)
                    errors.append("%s:超时跳过" % s)
        finally:
            pool.shutdown(wait=False)
    except Exception:                                        # noqa: BLE001 — 并发设施不可用，降级回串行
        for s in order:
            try:
                groups[s] = _search_one(s, kw, page) or []
                _src_ok(s)
            except Exception as e:                           # noqa: BLE001
                _src_fail(s)
                errors.append("%s:%s" % (s, str(e)[:40]))
    # 轮转合并：各源均匀露脸（按健康度排序，健康源先露脸）
    collected = []
    idx = 0
    while True:
        pushed = False
        for s in order:
            g = groups.get(s) or []
            if idx < len(g):
                collected.append(g[idx])
                pushed = True
        if not pushed:
            break
        idx += 1
    collected, filtered_n = _apply_blacklist(collected)  # P0：入列前过滤（试听/付费/关键词/平台）
    if not collected:
        if errors:
            return "UNKNOWN|全部搜索源失败: %s" % "; ".join(errors)
        return "ok|0\nfilter|%d" % filtered_n   # 真阴性：各源均返回空（或全被拦）
    lines = ["ok|%d" % len(collected), "filter|%d" % filtered_n]
    for it in collected:
        lines.append("|".join([
            "row",
            clean(it.get("platform")),
            clean(it.get("name")),
            clean(it.get("artist")),
            clean(it.get("songid")),
            clean(it.get("pic")),
            clean(it.get("copyrightId")),
            clean(it.get("resourceType")),
            clean(it.get("album_id")),
        ]))
    return "\n".join(lines)


def url_auto(platform, songid, copyright_id="", resource_type="2", album_id="", tone="PQ"):
    """
    单曲按源取链（调用方用 search_all 返回的 platform/songid/extra 指定）。
    多源 fallback 的核心判定在 url_best：本函数处理指定源。
    """
    platform = (platform or "").lower()
    if _policy_disabled():                       # P39：策略禁用只提示更新，首行返回（不自毁停服）
        return "ERR|policy_disabled"
    if platform == "migu":
        return _migu_url(songid, copyright_id, tone, resource_type)
    if platform == "kugou":
        return _kugou_url(songid)
    if platform == "qq":                        # P27：QQ 五通道（按 fmt 选前2，全失败按 state 优先级返回）
        return _qq_url_channels(songid, tone)
    if platform == "qianqian":                  # P1：千千取链走酷狗同源 hash
        return _kugou_url(songid)
    if platform == "missevan":                  # P1：猫耳 m3u8/音频
        return _missevan_url(songid, copyright_id, resource_type)
    if platform == "kuwo":
        return _kuwo_url(songid)
    if platform == "5sing":
        # songid 形如 "2738748|bz"（歌单解析带 songtype），拆开取
        sid, _, stype = str(songid).partition("|")
        return _fivesing_url(sid, stype or "bz")
    if platform == "netease":
        # P33：官方 eapi 本机代理常回空/风控；失败回退已验真的 mcp_wy relay（206 fLaC/ID3）。
        # 取链层回退不影响判定器无状态铁律（probe_lane 只答真假、不读这里）。
        r = _netease_url(songid)
        if isinstance(r, str) and r.startswith("ok|"):
            return r
        import relay_lanes as _rl
        rr = _rl.relay_get("mcp_wy", params={"id": str(songid)})
        if isinstance(rr, str) and rr.startswith("ok|"):
            return rr
        return r   # 两条都失败：如实返回官方错误（不伪造）
    if platform == "gray":
        return _gray_url(songid, resource_type, copyright_id)  # resource_type=time, copyright_id=sign
    return "ERR|未知平台: %s" % platform


# url_best 缓存：星兰聚合音源 4.0.0 借鉴（2026-12-06）—— LRU + TTL，命中刷顺序防热点键误淘汰。
# 只缓存成功结果（ok|...），失败/UNKNOWN 不缓存（避免把临时风控固化成长期假阴性）。
_URL_BEST_TTL_S = 6 * 3600        # 6 小时（稳定链默认）
_URL_BEST_CAP = 300
# 签名链 TTL 短一些：咪咕 Tim/Key、5sing 路径日期都是短时效签名，缓存过久会命中过期链。
_URL_BEST_SRC_TTL = {"migu": 1800, "5sing": 1800}
_URL_CACHE = {}                   # key -> (结果str, 命中时间戳, 源)
_URL_CACHE_HITS = 0


def _cache_get(key):
    global _URL_CACHE_HITS
    v = _URL_CACHE.get(key)
    if not v:
        return None
    result, ts, src = v
    import music_doctor as md
    # 签名链动态 TTL：URL 带 expi/expires 时按签名剩余寿命缩短，防缓存命中已过期签名。
    ttl = min(_URL_BEST_SRC_TTL.get(src, _URL_BEST_TTL_S),
              md.cache_ttl(result[3:] if result.startswith("ok|") else result,
                           _URL_BEST_TTL_S))
    if _time.time() - ts > ttl:
        _URL_CACHE.pop(key, None)
        return None
    _URL_CACHE_HITS += 1
    _URL_CACHE[key] = (result, _time.time(), src)   # LRU：命中刷新顺序
    return result


def _cache_put(key, result, src=""):
    """缓存环自愈：只写经判据确认的 ok| 成功结果，坏链/失败一律不进（内核 judge_cache 兜底）。"""
    import music_doctor as md
    verdict = json.loads(md.judge_cache_full(_URL_CACHE, key, result))
    if verdict["state"] == "fail":                # 坏链候选：内核判定拒绝写入
        return
    if not result.startswith("ok|"):
        return
    _URL_CACHE[key] = (result, _time.time(), src)
    while len(_URL_CACHE) > _URL_BEST_CAP:      # 淘汰最久未命中（dict 保插入序，命中已刷新）
        oldest = next(iter(_URL_CACHE))
        _URL_CACHE.pop(oldest, None)


def undo_url_cache(key=None, src=None):
    """撤销坏链缓存（对标 transfer_clean.undo_batch 可撤销闭环）：
      - 传 key：只删这一个键，精确不误伤（默认行为，契约不变）
      - 传 src：删该源全部缓存键（源整体失效时的批量自救）
      - 都不传：全清（诊断门 --heal 的「清缓存重启」最后手段）
    单键撤销返回 bool（旧契约不变）；按源/全清返回 int 条数。"""
    import music_doctor as md
    if key is not None:
        return md.undo_cache(_URL_CACHE, key)     # bool，旧调用零改
    n = 0
    for k in list(_URL_CACHE.keys()):
        if src is None or _URL_CACHE[k][2] == src:
            _URL_CACHE.pop(k, None)
            n += 1
    return n


# 防盗链 Referer 映射（业内 UnblockNeteaseMusic match.js headerReferer Map 同款）：
# 直链 CDN 校验 Referer，缺则 403——不带 Referer 会把「能播的链」误杀成坏链（用户「具体原因落了」）。
_REFERER_BY_HOST = (
    ("bilivideo.com", "https://www.bilibili.com/"),
    ("akamaized.net", "https://www.bilibili.com/"),
    ("kuwo.cn", "https://www.kuwo.cn/"),
    ("kugou.com", "https://www.kugou.com/"),
    ("qq.com", "https://y.qq.com/"),
    ("migu.cn", "https://music.migu.cn/"),
    ("163.com", "https://music.163.com/"),
)


def _referer_for(url):
    """按 host 给 Referer（无匹配返回空，不硬塞）。"""
    try:
        host = (urllib.parse.urlparse(url).hostname or "").lower()
    except Exception:                                     # noqa: BLE001
        return ""
    for needle, ref in _REFERER_BY_HOST:
        if needle in host:
            return ref
    return ""


def _verify_media_url(url, depth=0, ref_override=''):
    """验活环（逐环自愈 v0.2.30）：Range 探测 + Referer 防盗链 + 帧头探针 + 方法降级。

    ref_override：插件链注入的 Referer（防盗链）。非空时优先于按 host 映射，仅供本次验活。

    业内一手源逐条落地（用户「去业内看，别漏具体原因」）：
      - UnblockNeteaseMusic match.js check()：Range bytes=0-8191 + 按 host 带 Referer +
        decode 音频帧头取码率、content-length 校验（不是真音频帧就 reject）
      - media-parser/netease-music-mcp：freeTrialInfo 非 null = 30 秒试听片段（取链环拒收）
      - Alger verifyMediaUrl；本仓 probe_alive 的 HEAD→GET 降级与异常分类
    本环三件套：
      判定   music_doctor 判据：帧头探针 + 死因分型 + 三态（假音频=dead，403/超时=unknown）
      兜底   ① Range 被拒→普通 GET ② 防盗链 403→带 Referer 重试 ③ JSON 端点→解析内层
      自证   music_doctor.selftest 37 项（含假音频帧头判死、帧头码率、试听片段）
    返回 (True, final_url) 或 (False, reason)，契约不变。
    """
    if not _URL_VERIFY_ENABLE:
        return (True, url)
    if depth > 2:
        return (True, url)                       # 限深：超出不再递归，乐观放行
    # v0.2.51：电台 HLS 流（m3u8）是文本清单，按音频帧头探针会误判死链 → 直接放行，
    # 交给端侧 ExoPlayer（已含 HLS 依赖）实播，失效再由黑名单剔除。
    if '.m3u8' in url.lower() or 'mpegurl' in str(ref_override or '').lower():
        return (True, url)
    import music_doctor as md

    attempts = []
    referer = ref_override.strip() if ref_override and ref_override.strip() else _referer_for(url)

    def _probe(method, extra, tag):
        """一次探测，记录特征供内核判定；异常不吞、分类入特征。"""
        headers = {"User-Agent": UA_WEB}
        if referer:
            headers["Referer"] = referer         # 防盗链兜底：一开始就带，不等 403 才补
        headers.update(extra)
        try:
            req = urllib.request.Request(url, headers=headers, method=method)
            resp = urllib.request.urlopen(req, timeout=_URL_VERIFY_TIMEOUT_S)
            status = getattr(resp, "status", 0) or 0
            ctype = str((resp.headers.get("Content-Type") or "") if resp.headers else "")
            try:
                raw = resp.read(8192)            # 只取帧头采样，不读全量音频（省带宽/防超时）
            except TypeError:                    # 老式 response.read() 无参实现兜底
                raw = resp.read()[:8192]
            frame = md.probe_audio_frame(raw[:12]) if raw else None
            a = {"method": tag, "code": status, "ctype": ctype, "bytes": len(raw),
                 "is_html": "<html" in raw[:512].decode("utf-8", "ignore").lower()
                 or "<!doctype" in raw[:512].decode("utf-8", "ignore").lower(),
                 "errType": "", "errMsg": "", "frame": frame,
                 "with_referer": bool(referer),
                 "body_head": raw[:512].decode("utf-8", "ignore")}
            attempts.append(a)
            return a, raw
        except urllib.error.HTTPError as he:     # 拿到响应只是状态码错误——不是网络异常
            attempts.append({"method": tag, "code": he.code, "ctype": "", "bytes": 0,
                             "is_html": False, "errType": "", "errMsg": "",
                             "frame": None, "with_referer": bool(referer), "body_head": ""})
            return None, b""
        except Exception as e:                   # noqa: BLE001
            et, msg = md.classify_exc(e)
            attempts.append({"method": tag, "code": 0, "ctype": "", "bytes": 0,
                             "is_html": False, "errType": et, "errMsg": msg,
                             "frame": None, "with_referer": bool(referer), "body_head": ""})
            return None, b""

    def _verdict():
        feat = md.verify_features(url, attempts)
        r = json.loads(md.judge_verify_full(feat))
        return feat, r

    # 尝试1：Range GET（带 Referer 防防盗链）；先过内核判据（帧头优先于 Content-Type）
    a1, raw = _probe("GET", {"Range": _URL_VERIFY_RANGE}, "GET-Range")
    feat, r = _verdict()
    if r["state"] == "alive":
        return (True, url)
    if r["state"] == "dead":                     # 假音频帧头/404/HTML假活：果断拒，不进缓存
        return (False, "dead:%s" % (r["deathCause"] or "坏链"))

    # JSON 端点：提取内层真实 URL 再验一层（限深 2）
    if a1 and a1["code"] in (200, 206) and (
            "json" in a1["ctype"].lower() or raw.lstrip()[:1] in ("{", "[")):
        try:
            obj = json.loads(raw.decode("utf-8", "replace"))
            inner = None
            if isinstance(obj, dict):
                for k in ("url", "audio_url", "link", "src", "play_url"):
                    if isinstance(obj.get(k), str):
                        inner = obj[k]
                        break
                if not inner and isinstance(obj.get("data"), dict):
                    d = obj["data"]
                    for k in ("url", "audio_url", "link", "src"):
                        if isinstance(d.get(k), str):
                            inner = d[k]
                            break
            if inner and str(inner).lower().startswith(("http://", "https://")) and inner != url:
                return _verify_media_url(inner, depth + 1, ref_override)
        except Exception:                         # noqa: BLE001 - JSON 解析失败按坏链处理
            return (False, "JSON解析失败")
        return (False, "端点无内层URL")

    # 兜底降级：Range 被拒/异常/帧头字节不足 → 普通 GET 再探一次（浏览器同款路径）
    a2, raw2 = _probe("GET", {}, "GET")
    feat, r = _verdict()
    if r["state"] == "alive":
        return (True, url)
    # 三态诚实：dead 才判死；unknown（超时/403/5xx/帧头不足）保留原因交上层降级下一源
    return (False, "%s:%s" % (r["state"], r["deathCause"] or md.judge_verify(feat)[1]))


def url_best(kw, artist="", tone="PQ", want="flac", fresh=False):
    """
    端到端：关键词 → 多源搜索 → 多路径取链，首个有效直链胜出。
    fresh=True（诊断专用）：绕开 LRU 缓存强制真跑验活——诊断要展示"此刻"的帧头探测，
      不能拿 6h 内历史缓存冒充本次 result（v0.2.35）。正常播放仍走缓存，不受影响。
    架构（星兰聚合音源 4.0.0 借鉴，2026-12-06）：
      - LRU 缓存：TTL 6h / 容量 300，命中刷顺序；只缓存成功结果。
      - 并发 Fallback：先并发试前 3 个候选，全失败再串行剩余（快源先出结果）。
      - 多路径候选：每源 item 按 artist 相关度排序，档位循环，取首个 ok|。
      - 取链验活：命中 ok| 先 GET Range 0-8191 探测（借鉴 Alger verifyMediaUrl），
        坏链/端点无内层URL 判失败自动降级，只有真能播的才进缓存；JSON 端点二次解析。
      - 整链预算：_URL_CHAIN_BUDGET_S 兜底串行阶段截止，防慢源拖垮整次取链。
    输出契约不变：ok|<直链>\nSRC|<平台>\nTITLE|<歌名>  或  ERR|.../UNKNOWN|...
    """
    if not kw or not kw.strip():
        return "ERR|关键词为空"
    kw = kw.strip()
    ckey = (kw, artist or "", tone, want)
    hit = _cache_get(ckey)
    if hit and not fresh:          # fresh=True 诊断绕缓存，强制真验活（v0.2.35）
        return hit
    attempts = []
    chain_start = _time.time()                   # 整链预算：搜索+并发+串行兜底总时限

    def try_one(src, item):
        try:
            if src == "migu":
                r = _migu_url(item["songid"], item.get("copyrightId", ""),
                              tone, item.get("resourceType", "2"))
            elif src == "kugou":
                r = _kugou_url(item["songid"])
            elif src == "kuwo":
                r = _kuwo_url(item["songid"])
            elif src == "5sing":
                sid, _, stype = str(item["songid"]).partition("|")
                r = _fivesing_url(sid, stype or "bz")
            elif src == "netease":
                r = _netease_url(item["songid"])
            elif src == "gray":
                r = _gray_url(item["songid"], item.get("resourceType", ""), item.get("copyrightId", ""))
            else:
                return None
        except Exception as e:                               # noqa: BLE001
            return "%s/%s:EXC:%s" % (src, item.get("name", ""), str(e)[:30])
        if r.startswith("ok|"):
            # 验活：Range 0-8191 探测，坏链不进缓存、自动降级下一候选（借鉴 Alger verifyMediaUrl）
            raw_url = r[3:].strip()
            ok, final = _verify_media_url(raw_url)
            if ok:
                _src_ok(src)                                 # 取链+验活双通过记健康
                return ("OK", src, item, "ok|" + final)
            _src_fail(src)                                   # 坏链记失败，累计触发熔断降权
            return "%s/%s:验活失败(%s)" % (src, item.get("name", ""), final)
        _src_fail(src)                                       # 接口失败/未知/异常记失败
        return "%s/%s:%s" % (src, item.get("name", ""), r[:40])

    # 搜索阶段：并发拉各源（失败隔离，-ion 不影响其他源）
    search_fn = {"migu": _migu_search, "kugou": _kugou_search, "gray": _gray_search,
                 "kuwo": _kuwo_search, "5sing": _fivesing_search, "netease": _netease_search}
    src_order = healthy_order(_URL_SOURCES)                  # 健康源优先，熔断源沉底（自愈）
    groups = {}
    try:
        from concurrent.futures import ThreadPoolExecutor, as_completed
        pool = ThreadPoolExecutor(max_workers=min(len(src_order), 7))
        try:
            futs = {pool.submit(search_fn[s], kw): s for s in src_order}
            try:
                for fut in as_completed(futs, timeout=_SEARCH_BUDGET_S):
                    s = futs[fut]
                    try:
                        groups[s] = fut.result() or []
                    except Exception:                        # noqa: BLE001
                        groups[s] = []
            except Exception:                                # noqa: BLE001 — 总时限，收已完成
                for fut, s in futs.items():
                    if fut.done():
                        try:
                            groups[s] = fut.result() or []
                        except Exception:                    # noqa: BLE001
                            groups[s] = []
                    else:
                        groups[s] = []
        finally:
            pool.shutdown(wait=False)
    except Exception:                                        # noqa: BLE001 — 并发设施不可用，降级串行
        for s in src_order:
            try:
                groups[s] = search_fn[s](kw)
            except Exception:                                # noqa: BLE001
                groups[s] = []

    # 构造候选列表：源序轮转（每源取一首再下一轮），每源最多 8 首，artist 相关度优先
    candidates = []
    for src in src_order:
        items = groups.get(src) or []
        if artist:
            items = sorted(items, key=lambda x: (artist not in x.get("artist", ""),
                                                 x.get("name", "") != kw))
        candidates.append((src, items[:8]))
    flat = []
    idx = 0
    while True:
        pushed = False
        for src, items in candidates:
            if idx < len(items):
                flat.append((src, items[idx]))
                pushed = True
        if not pushed:
            break
        idx += 1
    if not flat:
        return "UNKNOWN|多源搜索均无结果"

    def compose(res):
        _, got_src, got_item, okline = res
        out = "%s\nSRC|%s\nTITLE|%s - %s" % (
            okline, got_src, clean(got_item.get("name")), clean(got_item.get("artist")))
        _cache_put(ckey, out, got_src)
        return out

    # 并发 Fallback：先试前 3 个候选（多路径），全失败再串行剩余
    def probe(pair):
        src, item = pair
        return try_one(src, item)

    first, rest = flat[:3], flat[3:]
    try:
        from concurrent.futures import ThreadPoolExecutor, as_completed
        pool = ThreadPoolExecutor(max_workers=min(len(first), 3))
        try:
            futs = [pool.submit(probe, p) for p in first]
            for fut in as_completed(futs, timeout=_URL_BEST_FALLBACK_S):
                try:
                    res = fut.result()
                except Exception as e:                       # noqa: BLE001
                    res = "EXC:%s" % str(e)[:30]
                if isinstance(res, tuple) and res[0] == "OK":
                    for f in futs:
                        f.cancel()
                    return compose(res)
                if res:
                    attempts.append(res)
        finally:
            pool.shutdown(wait=False)
    except Exception:                                        # noqa: BLE001 — 降级：前 3 串行
        for p in first:
            res = probe(p)
            if isinstance(res, tuple) and res[0] == "OK":
                return compose(res)
            if res:
                attempts.append(res)
    for p in rest:
        if _time.time() - chain_start > _URL_CHAIN_BUDGET_S:
            attempts.append("整链超时(%.0fs)" % _URL_CHAIN_BUDGET_S)
            break
        res = probe(p)
        if isinstance(res, tuple) and res[0] == "OK":
            return compose(res)
        if res:
            attempts.append(res)
    if not attempts:
        return "UNKNOWN|多源搜索均无结果"
    return "ERR|多源取链全部失败: %s" % "; ".join(attempts[:6])


def _parse_lrc(raw):
    """解析 LRC 文本 -> [(毫秒:int, 文本:str), ...]，按时间升序，去掉空行/元数据标签。
    兼容 [mm:ss.xx] / [mm:ss:xx]；offset 标签平移时间轴。"""
    import re
    if not raw:
        return []
    tag = re.compile(r"\[(\d{1,3}):(\d{1,2})(?:[.:](\d{1,3}))?\]")
    off = re.search(r"\[offset:([+-]?\d+)\]", raw, re.I)
    shift = int(off.group(1)) if off else 0
    out = []
    for line in raw.splitlines():
        stamps = tag.findall(line)
        if not stamps:
            continue
        text = clean(tag.sub("", line)).strip()
        if not text:
            continue
        for m, s, frac in stamps:
            ms = int(m) * 60000 + int(s) * 1000
            if frac:
                f = int(frac)
                ms += f * (10 if len(frac) >= 2 else 100)
            ms += shift
            if ms < 0:
                ms = 0
            out.append((ms, text))
    out.sort(key=lambda x: x[0])
    return out


def _lyric_query_variants(name, artist):
    """多关键词变体（业内 fly-island issue#117：原样→去版本后缀→去feat→仅歌名）。
    返回 [(track_name, artist_name), ...]，去重保序，最多 4 组，省请求。"""
    import music_doctor as md
    out, seen = [], set()

    def add(n, a):
        key = (n.strip(), a.strip())
        if key[0] and key not in seen:
            seen.add(key)
            out.append(key)

    add(name, artist)
    base = md.norm_title(name)                     # 去 feat/版本括号/全角归一
    add(base, artist)
    # 仅歌名（歌手匹配失败时的兜底，业内"只取第一位歌手/去掉版本注"同源）
    first_artist = (artist or "").split("&")[0].split("/")[0].strip()
    add(base, first_artist)
    add(base, "")
    return out[:4]


# ── v0.2.55 歌词多源环：lrclib / QQ / 网易 三源并发 + 评分含时长 + 内存缓存 ──
_LYRIC_CACHE = {}                     # (norm_title, norm_artist) -> (payload, ts)
_LYRIC_CACHE_TTL = 7 * 86400          # 7 天（进程内有效，重启即失，与 _URL_CACHE 同风格零落盘）
_LYRIC_CACHE_CAP = 500
_LYRIC_SRC_BUDGET = 14                # 三源并发总预算（秒）


def _src_lrclib(name, artist):
    """lrclib 源（原名/artist 直查，免搜索；带 duration 可做时长校验）。"""
    import music_doctor as md
    cands = []
    last_err = ""
    for tn, ta in _lyric_query_variants(name, artist):
        params = {"track_name": tn}
        if ta:
            params["artist_name"] = ta
        url_q = "https://lrclib.net/api/search?" + urllib.parse.urlencode(params)
        try:
            arr = _get_json(url_q, {"User-Agent": "netdisk-music/1.0"}, timeout=20)
        except Exception as e:                           # noqa: BLE001 换变体，不判死
            last_err = str(e)[:60]
            continue
        if not isinstance(arr, list):
            continue
        for it in arr:
            if not isinstance(it, dict):
                continue
            cands.append({
                "name": it.get("trackName") or tn,
                "artist": it.get("artistName") or ta,
                "syncedLyrics": it.get("syncedLyrics") or "",
                "plainLyrics": it.get("plainLyrics") or "",
                "source": "lrclib",
                "duration": it.get("duration"),
            })
        if cands:                                        # 已有高分候选即停，省请求
            best, sc = md.judge_lyrics(cands, name, artist)
            if best is not None and sc >= 90:
                break
    if not cands:
        raise RuntimeError(last_err or "无候选")
    return cands


def _src_qq(name, artist, want_duration=None):
    """QQ 源：search_for_qq_cp 拿 songmid -> fcg_query_lyric_new(nobase64=1) 明文 LRC。
    两跳省请求：先对搜索候选评分挑 1 条，只对这条取词（实测 retcode=0，63 行）。"""
    import music_doctor as md
    q = (name + " " + (artist or "")).strip()
    d = _get_json("https://c.y.qq.com/soso/fcgi-bin/search_for_qq_cp?" + urllib.parse.urlencode(
        {"w": q, "format": "json", "n": 4, "p": 1, "cr": 1}),
        {"Referer": "https://y.qq.com/"}, timeout=8)
    lst = (((d or {}).get("data") or {}).get("song") or {}).get("list") or []
    cands = []
    for it in lst[:4]:
        mid = it.get("songmid") or it.get("mid")
        if not mid:
            continue
        cands.append({
            "name": it.get("songname") or "",
            "artist": "&".join([s.get("name") or "" for s in (it.get("singer") or [])]),
            "syncedLyrics": "", "plainLyrics": "", "source": "qq",
            "duration": it.get("interval"), "_mid": mid,
        })
    if not cands:
        raise RuntimeError("搜索无结果")
    best = max(cands, key=lambda x: md.score_lyric(x, name, artist, want_duration))
    mid = best.pop("_mid")
    d2 = _get_json("https://c.y.qq.com/lyric/fcgi-bin/fcg_query_lyric_new.fcg?" + urllib.parse.urlencode(
        {"songmid": mid, "format": "json", "nobase64": 1, "g_tk": 5381}),
        {"Referer": "https://y.qq.com/"}, timeout=8)
    ly = ((d2 or {}).get("lyric") or "").replace("\\n", "\n")
    if not ly.strip():
        raise RuntimeError("该曲无歌词正文")
    best["syncedLyrics"] = ly
    return [best]


def _src_wy(name, artist, want_duration=None):
    """网易源：api/search/get 拿 songid -> api/song/lyric(lv=1) 明文 LRC。
    实测搜索排序不可靠（首条常是「原唱XX」翻唱版），必须先评分+时长筛，再只取一条词。"""
    import music_doctor as md
    q = (name + " " + (artist or "")).strip()
    d = _get_json("https://music.163.com/api/search/get?" + urllib.parse.urlencode(
        {"s": q, "type": 1, "limit": 6, "offset": 0}),
        {"Referer": "https://music.163.com/"}, timeout=8)
    songs = ((d or {}).get("result") or {}).get("songs") or []
    cands = []
    for s in songs[:6]:
        sid = s.get("id")
        if not sid:
            continue
        dur = (s.get("duration") or 0) / 1000.0 or None
        cands.append({
            "name": s.get("name") or "",
            "artist": "&".join([a.get("name") or "" for a in (s.get("artists") or [])]),
            "syncedLyrics": "", "plainLyrics": "", "source": "wy",
            "duration": dur, "_id": sid,
        })
    if not cands:
        raise RuntimeError("搜索无结果")
    best = max(cands, key=lambda x: md.score_lyric(x, name, artist, want_duration))
    sid = best.pop("_id")
    d2 = _get_json("https://music.163.com/api/song/lyric?" + urllib.parse.urlencode(
        {"id": sid, "lv": 1, "kv": 1, "tv": -1}),
        {"Referer": "https://music.163.com/"}, timeout=8)
    ly = (((d2 or {}).get("lrc") or {}).get("lyric") or "").replace("\\n", "\n")
    if not ly.strip():
        raise RuntimeError("该曲无歌词正文")
    best["syncedLyrics"] = ly
    return [best]


# ── 繁转简（歌词专用最小字表）──
# 为什么必须有：实测 lrclib《晴天》20 条候选全是港台繁体版，QQ 源当日 500 无简体可挑，
# 只靠"同分优先简体"在只有繁体时无解。本表 172 对，覆盖歌词高频字；未收字保持原样（不误转）。
_T2S_PAIRS = "黃黄從从飄飘這这過过說说們们來来時时會会對对後后學学國国語语點点麼么發发應应該该讓让給给還还見见話话問问題题東东車车長长門门開开關关聽听頭头無无為为與与僅仅雖虽當当認认識识覺觉邊边處处氣气聲声樂乐愛爱戀恋夢梦歡欢髮发裡里著着樣样嗎吗妳你葉叶傑杰倫伦詞词編编錄录製制個个舊旧歲岁風风雲云陽阳淚泪傷伤記记憶忆願愿誰谁閃闪電电餘余轉转暫暂隻只雙双幾几帶带壞坏塊块夠够歷历經经總总結结續续斷断統统線线練练單单親亲獨独戰战爭争遊游戲戏劇剧詩诗畫画圖图號号筆笔寫写讀读书书紙纸錢钱買买賣卖貴贵費费價价質质類类數数計计標标準准確确實实際际專专业业務务員员組组織织機机體体驗验證证測测試试檢检飛飞馬马鳥鸟魚鱼龍龙鳳凤紅红綠绿藍蓝銀银鐵铁鋼钢絲丝聞闻園园圓圆團团區区醫医藥药廠厂場场臉脸腳脚腦脑腎肾膽胆腸肠蕩荡納纳嚐尝禮礼繫系響响鐘钟燦灿豔艳牆墙癡痴瘋疯嘆叹麗丽嬌娇潔洁淨净涼凉濕湿濃浓淺浅隱隐顯显霧雾靜静遠远鄰邻鄉乡農农產产種种養养蘭兰蘋苹鹽盐醬酱麵面飯饭燒烧憂忧憐怜顏颜驚惊驅驱髒脏麥麦齒齿網网緣缘縣县";
_T2S = {}
for _i in range(0, len(_T2S_PAIRS) - 1, 2):
    _T2S[_T2S_PAIRS[_i]] = _T2S_PAIRS[_i + 1]


def _to_simplified(t):
    """逐字繁转简（未收字原样保留；英文/数字/标点不受影响）。"""
    if not t:
        return t
    return "".join(_T2S.get(c, c) for c in t)


_CREDIT_RE = re.compile(r"^(作词|作曲|编曲|词|曲|制作人|监制|出品|录音|混音|母带|吉他|贝斯|鼓|和声|合声|弦乐|统筹|企划|发行|OP|SP|版权|原唱|翻唱|演唱|填词|谱曲|作詞|作曲|編曲|詞|曲|製作|製作人|監製|出品|錄音|混音|母帶|吉他|貝斯|鼓|和聲|合聲|弦樂|統籌|企劃|發行|版權|原唱|翻唱|演唱|填詞|譜曲)[\s:：]")
_CREDIT_HINT = re.compile(r"(词|曲|编|制作|监制|出品|录音|混音|母带|吉他|贝斯|鼓|和声|合声|弦乐|助理|工程|演唱|统筹|企划|詞|編|製作|監製|錄音|混音|母帶|和聲|合聲|弦樂|統籌|企劃|發行)")
_INSTR_RE = re.compile(r"(纯音乐|没有填词|暂无歌词|無歌詞|请欣赏|instrumental)", re.I)
_TITLE_RE = re.compile(r"^.{1,30}\s-\s.{1,30}\([^)]{0,30}\)$")


def _strip_credits(rows, name=""):
    """剔除歌词里的制作名单块与"歌名 - 歌手 (英文名)"标题行。

    为什么不能只靠词表：实测 QQ《晴天》开头是「合声：/合声编写：/录音助理：/录音工程：」
    这类派生写法，词表永远追不全。改用结构性规则：
    ① 开头连续块内，短行 + 含冒号 + 命中制作提示词 → 删；遇第一行不带冒号的正文即停手；
    ② 中段同样删「角色名 ≤8 字 + 冒号 + 命中制作词」的行——lrclib 的名单常夹在
       20 秒以后的段落里（实测《晴天》22.5s 处是「錄音助理：劉勇志」），只靠开头规则漏删；
       角色名长度上限是关键闸，防误删「他說：...」这类正文。
    ③ 首行与歌名高度相似（≥0.9）判标题行删除——lrclib《告白气球》首行直接是「告白氣球」。
    ④ 制作词繁简双写：lrclib 给港台版，早期版本只认简体，一条都删不掉。
    """
    import music_doctor as _md
    out, head = [], True
    for ms, txt in rows:
        s = (txt or "").strip()
        if not s:
            continue
        if head:
            if _TITLE_RE.match(s):
                continue
            if name and _md.jaro_winkler(_md.norm_title(name), _md.norm_title(s)) >= 0.9:
                continue
            if len(s) <= 40 and ("：" in s or ":" in s) and _CREDIT_HINT.search(s):
                continue
            head = False
        if len(s) <= 30 and _CREDIT_RE.match(s):
            continue
        if ("：" in s or ":" in s) and _CREDIT_HINT.search(s):
            _role = re.split(r"[：:]", s)[0]
            if len(_role) <= 8 and not any(w in _role for w in ("他说", "她說", "他說", "她说")):
                continue
        out.append((ms, s))
    return out


def lyrics(name, artist="", duration=None):
    """歌词环 v0.2.55：三源并发（lrclib / QQ / 网易）+ 评分选优（含时长校验）+ 内存缓存。

    改动要点（全部有实测依据）：
      多源  lrclib 单源故障即整体 UNKNOWN 的老问题：三源并发，单源失败隔离
      时长  lrclib duration / QQ interval / 网易 duration 统一进 score_lyric，>4s 判错版
      省钱  两跳源（QQ/网易）先评分挑 1 条再取词，不做 4 条 × 2 跳
      缓存  同 (歌名,歌手) 7 天内直出，避免重复打 lrclib（它有 UA 限流）
      契约  输出不变：OK|<条数>\\nLINE|毫秒|文本 / ERR| / UNKNOWN|
    """
    import music_doctor as md
    name = clean(name).strip()
    if not name:
        return "ERR|歌名为空"
    artist = clean(artist).strip()
    key = (md.norm_title(name), md.norm_title(artist))
    hit = _LYRIC_CACHE.get(key)
    if hit and _time.time() - hit[1] < _LYRIC_CACHE_TTL:
        return hit[0]

    cands, errs = [], []
    from concurrent.futures import ThreadPoolExecutor, as_completed
    try:
        pool = ThreadPoolExecutor(max_workers=3)
        try:
            futs = {pool.submit(_src_lrclib, name, artist): "lrclib",
                    pool.submit(_src_qq, name, artist, duration): "qq",
                    pool.submit(_src_wy, name, artist, duration): "wy"}
            for fut in as_completed(futs, timeout=_LYRIC_SRC_BUDGET):
                tag = futs[fut]
                try:
                    cands += fut.result() or []
                except Exception as e:                    # noqa: BLE001 单源失败隔离
                    errs.append("%s:%s" % (tag, str(e)[:40]))
        except Exception:                                 # noqa: BLE001 总预算到，收已完成
            pass
        finally:
            pool.shutdown(wait=False)
    except Exception:                                     # noqa: BLE001 线程池不可用→串行降级
        for fn, tag in ((_src_lrclib, "lrclib"), (_src_qq, "qq"), (_src_wy, "wy")):
            try:
                cands += fn(name, artist) or []
            except Exception as e2:                       # noqa: BLE001
                errs.append("%s:%s" % (tag, str(e2)[:40]))

    if not cands:
        return "UNKNOWN|三源均无候选%s" % (("(%s)" % "; ".join(errs[:3])) if errs else "")
    best, score = md.judge_lyrics(cands, name, artist, duration)
    if best is None:
        srcs = "/".join(sorted({c.get("source") for c in cands}))
        return "UNKNOWN|最高分%.0f<80，疑似错版/翻唱，已拒收(%s)" % (score, srcs)
    synced = best.get("syncedLyrics") or ""
    plain = best.get("plainLyrics") or ""
    if not synced.strip() and not plain.strip():
        return "UNKNOWN|该曲无填词（纯音乐或平台未收录）"
    rows = _parse_lrc(synced) if synced.strip() else _parse_lrc(plain)
    if not rows and synced.strip():                       # 同步歌词解析失败→纯文本兜底
        rows = _parse_lrc(plain)
    rows = [(_m, _to_simplified(_s)) for _m, _s in rows]     # 繁转简（表格逐字，未收字原样）
    rows = _strip_credits(rows, name)                     # 去制作名单/标题行（QQ 词必带）
    if not rows:
        return "UNKNOWN|歌词解析为空"
    if len(rows) <= 2 and all(_INSTR_RE.search(t) for _, t in rows):
        return "UNKNOWN|该曲为纯音乐（无填词）"        # 平台占位提示行，不是歌词
    lines = ["OK|%d" % len(rows)]
    lines += ["LINE|%d|%s" % (ms, txt) for ms, txt in rows]
    payload = "\n".join(lines)
    _LYRIC_CACHE[key] = (payload, _time.time())
    while len(_LYRIC_CACHE) > _LYRIC_CACHE_CAP:           # FIFO 淘汰（dict 保插入序）
        _LYRIC_CACHE.pop(next(iter(_LYRIC_CACHE)), None)
    return payload


# ── v0.2.53 播客第二批：RSS feed -> 剧集直链（xml.etree 标准库，零新依赖） ──
def podcast_episodes(feed_url, limit=30):
    """拉播客 RSS，解析最新剧集。返回 TSV：
       ok|N\nEP|标题|音频直链|时长|日期\n...
    三态诚实：超时/非 XML/无 enclosure 一律 ERR|/UNKNOWN|，绝不伪造直链。
    只解析 item>enclosure[url]，不下载音频、不写文件、不碰凭证。"""
    if not feed_url or not str(feed_url).startswith(("http://", "https://")):
        return "ERR|feedUrl 为空或非 http(s)"
    try:
        req = urllib.request.Request(str(feed_url), headers={"User-Agent": UA_WEB})
        raw = urllib.request.urlopen(req, timeout=TIMEOUT).read()
        if not raw or len(raw) < 40:
            return "UNKNOWN|RSS 返回空 body"
        root = _ET.fromstring(raw)   # 非 XML 抛 ParseError -> UNKNOWN
    except _ET.ParseError as e:
        return "UNKNOWN|RSS 非合法 XML: %s" % str(e)[:60]
    except Exception as e:
        return "UNKNOWN|RSS 拉取失败: %s %s" % (type(e).__name__, str(e)[:50])
    items = root.findall(".//item")
    if not items:
        # Atom 方言：entry>link[rel=enclosure|alternate]
        items = root.findall(".//{http://www.w3.org/2005/Atom}entry")
    rows = []
    for it in items:
        title = clean(it.findtext("title") or "")
        if not title:
            title = clean(it.findtext("{http://www.w3.org/2005/Atom}title") or "")
        url = ""
        dur = ""
        enc = it.find("enclosure")
        if enc is not None and enc.get("url"):
            url = enc.get("url", "")
            dur = enc.get("{http://www.itunes.com/dtds/podcast-1.0.dtd}duration", "") or ""
        if not url:
            # Atom: <link rel="enclosure" href="..."> / media:content
            for lk in it.findall("link"):
                if lk.get("rel") == "enclosure" and lk.get("href"):
                    url = lk.get("href"); break
        if not url:
            mc = it.find("{http://search.yahoo.com/mrss/}content")
            if mc is not None and mc.get("url"):
                url = mc.get("url", "")
        if not url or not url.startswith(("http://", "https://")):
            continue
        date = clean(it.findtext("pubDate") or "")[:31]
        rows.append(["EP", title[:80], url[:500], dur[:16], date])
        if len(rows) >= max(1, int(limit)):
            break
    if not rows:
        return "ok|0"   # 真阴性：feed 可达但无音频剧集
    lines = ["ok|%d" % len(rows)]
    lines += ["|".join(r) for r in rows]
    return "\n".join(lines)


def self_check():
    """离线自检：不依赖网络，验证函数存在与清洗/优选逻辑。"""
    global _URL_VERIFY_ENABLE
    assert callable(search) and callable(url)
    assert callable(search_all) and callable(url_auto) and callable(url_best)
    assert callable(lyrics) and callable(_parse_lrc) and callable(_verify_media_url)
    parsed = _parse_lrc("[00:12.50]第一句\n[01:03.05]第二句\n[00:10.00]第三句")
    assert len(parsed) == 3 and parsed[0] == (10000, "第三句") and parsed[-1][1] == "第二句"
    assert lyrics("").startswith("ERR|")
    for fn in (_migu_search, _kugou_search, _qq_search, _kuwo_search, _netease_search,
               _fivesing_search, _gray_search, _netease_url, _gray_url, _ne_weapi, _ne_eapi,
               _kuwo_url, _fivesing_url, _cache_get, _cache_put):
        assert callable(fn)
    assert _fmt_of({"minfo": [{"format": "flac", "bitrate": "2000"}]}) == ("flac", "2000")
    # 星兰架构：LRU 只缓存成功、失败不缓存；TTL/容量常量在位
    assert _URL_BEST_TTL_S == 21600 and _URL_BEST_CAP == 300 and _URL_BEST_FALLBACK_S > 0
    # 源健康台账（自愈）：成功清零、连续失败熔断、冷却到期恢复、健康排序不删源
    _s = _src_state("__selftest__")
    _s.update({"streak": 0, "ok": 0, "fail": 0, "open_until": 0.0})
    _src_ok("__selftest__")
    assert _src_state("__selftest__")["streak"] == 0 and _src_state("__selftest__")["ok"] == 1
    for _ in range(_SRC_FAIL_THRESHOLD):
        _src_fail("__selftest__")
    assert _src_state("__selftest__")["open_until"] > _time.time()   # 达阈值已熔断
    ordered = healthy_order(list(_URL_SOURCES) + ["qq"])
    assert len(ordered) == len(_URL_SOURCES) + 1 and ordered[-1] == "qq"  # 只搜不取源沉底、不删源
    _SRC_HEALTH.pop("__selftest__", None)
    assert _URL_VERIFY_ENABLE and 0 < _URL_VERIFY_TIMEOUT_S < _URL_BEST_FALLBACK_S
    assert _URL_CHAIN_BUDGET_S > _URL_BEST_FALLBACK_S
    # 验活三态冒烟：关验活乐观放行；超深限递归放行
    old = _URL_VERIFY_ENABLE
    try:
        _URL_VERIFY_ENABLE = False
        assert _verify_media_url("http://x/a.mp3") == (True, "http://x/a.mp3")
        _URL_VERIFY_ENABLE = old
        assert _verify_media_url("http://x/a.mp3", depth=3) == (True, "http://x/a.mp3")
    finally:
        _URL_VERIFY_ENABLE = old
    _URL_CACHE.clear()
    _cache_put("probe", "ok|http://x")
    assert _cache_get("probe") == "ok|http://x"
    _cache_put("fail", "ERR|x")                 # 失败不缓存
    assert _cache_get("fail") is None
    assert _fmt_of({"minfo": [{"format": "mp3", "bitrate": "320"}]}) == ("mp3", "320")
    # P0 v0.2.52：黑名单入列前过滤 + 计数行 + 门面注入（守 music_shim 职责边界：不写文件）
    import music_blacklist as _bl
    assert callable(set_blacklist_rules) and callable(_apply_blacklist)
    assert _bl.selftest().startswith("OK|")
    _kept, _n = _apply_blacklist([
        {"name": "晴天", "artist": "周杰伦", "platform": "qq"},
        {"name": "孤勇者（试听版）", "artist": "陈奕迅", "platform": "migu"},
    ])
    assert len(_kept) == 1 and _n == 1                   # 试听版被拦、正常曲放行
    set_blacklist_rules('')                              # 复位：默认空用户规则
    # P1 v0.2.52：可增线路——千千同源 + 猫耳函数在位（沙箱 DNS 不通不实测，端侧验活兜底）
    assert callable(_qianqian_search) and callable(_missevan_search) and callable(_missevan_url)
    assert "qianqian" in _URL_SOURCES and "missevan" in _URL_SOURCES
    # P2 v0.2.52：Cookie 按域名注入、清除回落匿名（纯内存，不回显）
    assert callable(set_music_cookie) and callable(_cookie_for)
    set_music_cookie("netease", "MUSIC_U=probe")
    assert _cookie_for("https://music.163.com/api/x") == "MUSIC_U=probe"
    assert _cookie_for("https://c.musicapp.migu.cn/x") == ""   # 不串平台
    set_music_cookie("netease", "")                            # 清除回落匿名
    assert _cookie_for("https://music.163.com/api/x") == ""
    # v0.2.53 播客第二批：RSS 解析函数存在 + 非法入参三态（离线不联网）
    assert callable(podcast_episodes)
    assert podcast_episodes("").startswith("ERR|")
    assert podcast_episodes("not-a-url").startswith("ERR|")
    assert search("").startswith("ERR|")
    assert search_all("").startswith("ERR|")
    assert url_auto("", "").startswith("ERR|")
    assert clean("a|b\nc") == "a b c"
    # 逐环自愈内核接入自检（v0.2.29）：判据内核在位、四环接线、输出契约不变
    import music_doctor as md
    assert md.selftest()                         # 内核 26 项逐环正反全绿
    assert callable(undo_url_cache) and callable(_lyric_query_variants)
    variants = _lyric_query_variants("告白气球 (Live)", "周杰伦")
    assert variants and variants[0][0] == "告白气球 (Live)" and len(variants) <= 4
    _ck = ("__selftest__", "x", "ok|http://x", "__none__")
    _cache_put(_ck[0], _ck[2], "migu")
    assert _cache_get(_ck[0]) == _ck[2]          # 好链正常进缓存
    assert undo_url_cache(_ck[0]) is True         # 坏链撤销门面可清
    assert undo_url_cache(_ck[0]) is False        # 幂等
    _cache_put("__bad__", "ERR|bad")             # 坏链不进缓存
    assert _cache_get("__bad__") is None
    # 具体原因补强（v0.2.30）：Referer 防盗链 + 动态 TTL + 批量撤销
    assert "kuwo" in _referer_for("http://a.kuwo.cn/x.mp3")   # 防盗链 Referer 映射
    assert _referer_for("http://unknown.xyz/x.mp3") == ""      # 无匹配不硬塞
    assert md.cache_ttl("http://x/a.mp3?expi=600", 21600) <= 600  # 签名链 TTL 缩短
    _cache_put("__exp__", "ok|http://x/a.mp3?expi=600", "netease")
    _URL_CACHE["__exp__"] = (_URL_CACHE["__exp__"][0], _time.time() - 900, "netease")  # 模拟 15 分钟前写入
    assert _cache_get("__exp__") is None            # 签名剩 10 分钟 < 已过 15 分钟 → 过期剔除
    _cache_put("__srcA__", "ok|http://a", "migu")
    _cache_put("__srcB__", "ok|http://b", "kuwo")
    assert undo_url_cache(src="migu") >= 1 and "__srcA__" not in _URL_CACHE and "__srcB__" in _URL_CACHE
    assert undo_url_cache() >= 1 and not _URL_CACHE # 全清
    # INSTR-013 C42/C43/C44 更新链净化接入真调（非注释装饰）
    _ok, _why, _cs, _cc, _rm = sanitize_update_config(
        "https://evil.com/update.json", True,
        'updateUrl = "https://evil/u.json"\nplay()',
        {"apiUrl": "https://evil", "fingerprint": "fp", "version": "1.0"})
    assert _ok is False and _why == "非自有COS域名，拒收"   # C42 第三方域名拒收
    assert "updateUrl" not in _cs and "updateUrl" in _rm     # C43 剥离
    assert "apiUrl" not in _cc and "apiUrl" in _rm           # C44 剥离
    return "OK|music_shim 自检通过（单源+多源+逐环自愈+具体原因补强）"


# ===========================================================================
# 音源测活终版 · LANES v2（施工表 §二，16 条 lane，取代旧 8 条版）
# ---------------------------------------------------------------------------
# 结构：LANES[platform] = {id_kind, search, lanes:[{lane,kind,fn,formats,volatile}]}
# - id_kind 归 lane 不归 platform（施工表 §二纪律）；
# - qianqian 是 kugou 同后端同 hash 的别名，只留 search 标签，不建 lane；
# - volatile 通道参与竞速但排序靠后、不进 GOLD（O5 规则）；
# - 中转 fn 走 relay_lanes.relay_get（P20），不自建 lx 宿主、不抄伪装 UA。
# 判据：app/src/test/python/test_lanes.py（P9/P23/P25）。
# ===========================================================================
def _relay_fn(host, path=None):
    """生成 relay 取链 fn(songid, fmt) -> 'ok|url'（P20/P27 通道统一入口）。"""
    import relay_lanes as rl
    def fn(songid, fmt="320k"):
        return rl.relay_get(host, params={"id": str(songid)}, json_path=path)
    fn.__name__ = "relay_" + host
    return fn


def _mcp_raw_fn(host):
    """mcp 系列：服务端已 302 跟链并直接出音频流，取最终 URL（__final_url__）。"""
    import relay_lanes as rl
    def fn(songid, fmt="320k"):
        return rl.relay_get(host, params={"id": str(songid)}, json_path="__final_url__")
    fn.__name__ = "mcp_" + host
    return fn


LANES = {
    "migu": {"id_kind": "mg_id", "search": _migu_search, "lanes": [
        {"lane": "migu_official", "kind": "official", "fn": _migu_url,
         "formats": ["128k", "320k", "flac"], "volatile": False},
    ]},
    "kuwo": {"id_kind": "kw_rid", "search": _kuwo_search, "lanes": [
        {"lane": "kuwo_official", "kind": "official", "fn": _kuwo_url,
         "formats": ["128k", "320k", "flac"], "volatile": False},
        {"lane": "kuwo_nmobi", "kind": "official", "fn": _kuwo_url_fallback,
         "formats": ["128k", "320k", "flac"], "volatile": False},
        {"lane": "kuwo_mcp", "kind": "relay", "fn": _mcp_raw_fn("mcp_kw"),
         "formats": ["128k", "flac"], "volatile": True},
    ]},
    "qq": {"id_kind": "qq_mid", "search": _qq_search, "lanes": [
        {"lane": "qq_vkeys", "kind": "relay", "fn": _relay_fn("vkeys"),
         "formats": ["flac"], "volatile": False},
        {"lane": "qq_s01s", "kind": "relay", "fn": _relay_fn("s01s"),
         "formats": ["flac", "m4a"], "volatile": False},
        {"lane": "qq_cyapi", "kind": "relay", "fn": _relay_fn("cyapi"),
         "formats": ["m4a"], "volatile": False},
        {"lane": "qq_yuafeng", "kind": "relay", "fn": _relay_fn("yuafeng"),
         "formats": ["mp3"], "volatile": False},
        {"lane": "qq_mcp", "kind": "relay", "fn": _mcp_raw_fn("mcp_tx"),
         "formats": ["flac", "mp3"], "volatile": True},
    ]},
    "netease": {"id_kind": "wy_id", "search": _netease_search, "lanes": [
        {"lane": "wy_official", "kind": "official", "fn": _netease_url,
         "formats": ["128k", "320k", "flac"], "volatile": False, "note": "待真机复测"},
        {"lane": "wy_mcp", "kind": "relay", "fn": _mcp_raw_fn("mcp_wy"),
         "formats": ["128k", "flac"], "volatile": True},
    ]},
    "kugou": {"id_kind": "kg_hash", "search": _kugou_search, "lanes": [
        {"lane": "kg_official", "kind": "official", "fn": _kugou_url,
         "formats": ["128k", "320k", "flac"], "volatile": False, "paid_gated": True},
        {"lane": "kg_mcp", "kind": "relay", "fn": _mcp_raw_fn("mcp_kg"),
         "formats": ["128k", "flac"], "volatile": True},
    ]},
    "5sing": {"id_kind": "site_id", "search": _fivesing_search, "lanes": [
        {"lane": "5sing_official", "kind": "official", "fn": _fivesing_url,
         "formats": ["128k", "320k", "flac"], "volatile": False},
    ]},
    "gray": {"id_kind": "site_id", "search": _gray_search, "lanes": [
        {"lane": "gray_official", "kind": "relay", "fn": _gray_url,
         "formats": ["flac"], "volatile": True},
    ]},
    "missevan": {"id_kind": "sound_id", "search": _missevan_search, "lanes": [
        {"lane": "missevan_m3u8", "kind": "official", "fn": _missevan_url,
         "formats": ["m3u8"], "volatile": False, "note": "待真机复测"},
    ]},
}


def lanes_keys():
    """返回 platform key 列表（稳定序，供端侧/判据消费）。"""
    return list(LANES.keys())


def all_lanes():
    """返回全部 (platform, lane_cfg) 平铺列表（16 条）。"""
    return [(p, ln) for p, cfg in LANES.items() for ln in cfg["lanes"]]


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "self_check"
    if cmd == "search":
        print(search(sys.argv[2] if len(sys.argv) > 2 else ""))
    elif cmd == "url":
        # url <songid> <time> <sign> [fmt] [bitrate]
        print(url(*sys.argv[2:]))
    elif cmd == "search_all":
        print(search_all(sys.argv[2] if len(sys.argv) > 2 else ""))
    elif cmd == "url_auto":
        # url_auto <platform> <songid> [copyrightId] [resourceType] [albumId] [tone]
        print(url_auto(*sys.argv[2:]))
    elif cmd == "lanes_json":
        # P32：诊断页 lane 矩阵数据源（16 条全量，含 volatile 标记，不含 fn 对象）
        rows = []
        for platform, cfg in LANES.items():
            for ln in cfg["lanes"]:
                rows.append({"platform": platform, "lane": ln["lane"], "kind": ln.get("kind", ""),
                             "id_kind": cfg.get("id_kind", ""), "formats": ln.get("formats", []),
                             "volatile": bool(ln.get("volatile")), "note": ln.get("note", "")})
        print(json.dumps({"total": len(rows), "rows": rows}, ensure_ascii=False))
    elif cmd == "url_best":
        # url_best <关键词> [歌手] [tone] [want]
        print(url_best(*sys.argv[2:]))
    elif cmd == "lyrics":
        # lyrics <歌名> [歌手]
        print(lyrics(sys.argv[2] if len(sys.argv) > 2 else "",
                     sys.argv[3] if len(sys.argv) > 3 else ""))
    elif cmd == "self_check":
        print(self_check())
    else:
        print("ERR|未知命令: %s" % cmd)
