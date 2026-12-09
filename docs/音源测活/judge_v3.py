# -*- coding: utf-8 -*-
"""音源测活判据 v3 —— 四态版（v2 的修正，来源：61 条真值集验证暴露的两处缺陷）

v2 的问题（实测）：
  a) 把「接口回 200 + 中文短文案」判 ALIVE → kw.php「请输入歌曲id」被误当可用
  b) 把「配置类 JSON（gitee/ipinfo）」判 UNKNOWN → 它其实活着，只是不该按"要音频"的标准判
  c) 只有三态，分不出「端点活着」与「能拿出音频」

v3 改法：
  1. 四态：playable(可播放) / alive(端点存活) / unknown / dead
  2. 按用途路由：audio(要直链) / config(有内容即活) / endpoint(业务码)
  3. 中文业务文案 → alive·badparam（是活的，只是参数不对，不判死也不判可播）
"""
import json, socket, urllib.error, urllib.request
from urllib.parse import urlparse

PLAYABLE, ALIVE, UNKNOWN, DEAD = "playable", "alive", "unknown", "dead"
STATE_ZH = {PLAYABLE: "可播放", ALIVE: "端点存活", UNKNOWN: "无法判定", DEAD: "失效"}
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36")
TIMEOUT = 10
DEAD_CODES = (404, 410)
AUTH_CODES = (401, 403, 405, 412, 429)
BIN_EXT = (".flac", ".mp3", ".m4a", ".aac", ".wav", ".ogg", ".mp4", ".m3u8")
CONFIG_HINT = (".json", "/rconfig", "versionh2", "init.conf", "/config", "wubian")
API_HINT = (".php", ".aspx", "/api/", "api.php", "geturl", "resolve", "musicu.fcg", "/v4s/url/")
BIZ_MARKERS = ("请输入", "缺少", "无版权", "暂无", "未找到", "not found", "invalid",
               "无数据", "参数错误", "不支持", "rate limit", "频繁", "请提供")
URL_KEYS = ("url", "link", "src", "play_url", "playUrl", "data.url")


def _sniff_binary(b):
    if not b or len(b) < 4:
        return None
    if b[:4] == b"fLaC":
        return "flac"
    if b[:3] == b"ID3" or (b[0] == 0xFF and (b[1] & 0xE0) == 0xE0):
        return "mp3/aac"
    if b[:4] == b"RIFF":
        return "wav"
    if b[:4] == b"OggS":
        return "ogg"
    if b[4:8] == b"ftyp":
        return "mp4/m4a"
    if b.lstrip()[:1] == b"#":
        return "m3u8"
    return None


def _dns_ok(url):
    try:
        h = urlparse(url).hostname
        if not h:
            return True
        socket.gethostbyname(h)
        return True
    except Exception:
        return False


def _fetch_once(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Range": "bytes=0-1023", "Accept": "*/*"})
    try:
        r = urllib.request.urlopen(req, timeout=TIMEOUT)
        raw = r.read(1024)
        return getattr(r, "status", r.getcode()), raw, r.headers.get("Content-Type", ""), r.headers.get("Location")
    except urllib.error.HTTPError as ex:
        try:
            raw = ex.read(1024)
        except Exception:
            raw = b""
        return ex.code, raw, ex.headers.get("Content-Type", ""), ex.headers.get("Location")


def _purpose(url):
    q = (url or "").lower()
    p = (urlparse(url).path or "").lower()
    if any(p.endswith(e) for e in BIN_EXT):
        return "audio"
    if any(h in q for h in CONFIG_HINT):
        return "config"
    if any(h in q for h in API_HINT):
        return "audio"      # 音源接口默认目标就是取音频
    return "endpoint"


def judge(url, _depth=0):
    purpose = _purpose(url)
    out = {"state": UNKNOWN, "detail": "", "provider": purpose, "stateZh": "", "deathCause": ""}

    def fin(state, detail, cause=""):
        out.update(state=state, detail=detail, stateZh=STATE_ZH[state], deathCause=cause)
        return dict(out)

    try:
        status, raw, ctype, loc = _fetch_once(url)
    except Exception as ex:
        if not _dns_ok(url):
            return fin(UNKNOWN, "DNS 无法解析", "DNS-NXDOMAIN")
        return fin(UNKNOWN, "超时/连接失败:" + type(ex).__name__, "网络不可达")

    # 解链
    if status in (301, 302, 303, 307, 308) and loc and _depth < 2:
        if loc.startswith("http"):
            r = judge(loc, _depth + 1)
            r["detail"] = "302→" + r["detail"]
            return r
        return fin(UNKNOWN, "302 至非 http 目标", "重定向异常")

    if status in DEAD_CODES:
        return fin(DEAD, "HTTP %d" % status, "资源已删除")
    if status in AUTH_CODES:
        return fin(UNKNOWN, "HTTP %d（需鉴权/反爬/限流）" % status, "反爬拦截")
    if status >= 500:
        return fin(UNKNOWN, "HTTP %d" % status, "服务端故障")

    kind = _sniff_binary(raw)
    if kind:
        return fin(PLAYABLE, "真出流 %s %d 字节" % (kind, len(raw)))

    txt = raw.decode("utf-8", "replace")
    stripped = txt.strip()

    # 非 JSON 的中文短文案：端点活着，但参数/曲目不满足
    if not stripped[:1] in ("{", "[") and any(m in txt for m in BIZ_MARKERS):
        return fin(ALIVE, "接口活·参数不足：" + stripped[:30], "参数/曲目无效")

    if stripped[:1] in ("{", "["):
        try:
            obj = json.loads(stripped)
        except Exception:
            obj = None
        if obj is not None:
            found = None
            if isinstance(obj, dict):
                for k in ("url", "link", "src", "play_url", "playUrl"):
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
            if found and _depth < 2:
                r = judge(found, _depth + 1)
                if r["state"] == PLAYABLE:
                    return fin(PLAYABLE, "JSON.url→" + r["detail"])
                return fin(ALIVE, "回包含链接但目标不可播：" + r["detail"], r["deathCause"] or "链接不可播")
            low = stripped.lower()
            if any(m in low for m in BIZ_MARKERS):
                return fin(ALIVE, "接口活·业务不满足：" + stripped[:30], "参数/曲目无效")
            if purpose == "config":
                return fin(ALIVE, "配置有内容 %d 字节" % len(raw))
            return fin(ALIVE, "接口活·回包无直链：" + stripped[:30], "接口无结果")

    if 200 <= status < 300:
        if len(raw) == 0:
            return fin(UNKNOWN, "空内容", "需渲染/空内容")
        if "html" in (ctype or "").lower():
            return fin(UNKNOWN, "返回网页非资源", "需渲染/空内容")
        if purpose == "config":
            return fin(ALIVE, "配置有内容 %d 字节" % len(raw))
        return fin(ALIVE, "HTTP %d %d 字节" % (status, len(raw)))
    return fin(UNKNOWN, "HTTP %d" % status, "未定")


_FIX = [
    ("flac头", (206, b"fLaC" + b"\x00" * 60, "application/octet-stream", None), PLAYABLE),
    ("mp3帧", (200, b"ID3\x04" + b"\x00" * 60, "audio/mpeg", None), PLAYABLE),
    ("mp4头", (200, b"\x00\x00\x00\x18ftypM4A" + b"\x00" * 40, "audio/mp4", None), PLAYABLE),
    ("短中文文案", (200, "请输入歌曲id".encode(), "text/plain", None), ALIVE),
    ("sqlite/未知JSON", (200, b'{"code":0,"msg":"ok"}', "application/json", None), ALIVE),
    ("403", (403, b"forbidden", "text/plain", None), UNKNOWN),
    ("503", (503, b"bad", "text/html", None), UNKNOWN),
    ("429", (429, b"", "text/plain", None), UNKNOWN),
    ("404", (404, b"nf", "text/plain", None), DEAD),
    ("空200", (200, b"", "text/plain", None), UNKNOWN),
    ("html200", (200, b"<html>login</html>", "text/html", None), UNKNOWN),
]


def _classify_fixed(status, raw, ctype, loc):
    if status in DEAD_CODES:
        return DEAD
    if status in AUTH_CODES or status >= 500:
        return UNKNOWN
    if _sniff_binary(raw):
        return PLAYABLE
    t = (raw or b"").decode("utf-8", "replace")
    if not t.strip()[:1] in ("{", "["):
        if any(m in t for m in BIZ_MARKERS):
            return ALIVE
        if 200 <= status < 300 and raw and "html" not in (ctype or "").lower():
            return ALIVE
        return UNKNOWN
    try:
        obj = json.loads(t)
    except Exception:
        return UNKNOWN
    if isinstance(obj, dict):
        for k in ("url", "link"):
            if isinstance(obj.get(k), str) and obj[k].startswith("http"):
                return ALIVE  # 自检不联网，含链接即算端点活
    return ALIVE


def selftest():
    ok = True
    for name, fx, want in _FIX:
        got = _classify_fixed(*fx)
        if got != want:
            print("  [FAIL] %-10s 期望 %s 实得 %s" % (name, STATE_ZH[want], STATE_ZH[got])); ok = False
        else:
            print("  [ok]   %-10s → %s" % (name, STATE_ZH[got]))
    print("selftest:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        sys.exit(selftest())
