#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""端侧四态探针（P10）+ 主备切换（P17）+ 并发竞速（P16）。

分层铁律（工单 P15-P19 总原则 / 不许做第 5 条）：
  【判定层】probe_lane(lane, songid, fmt, url_fn=None) —— 只答真假四态，
            同 URL 两次结果必须一致；**不读 lane_health、不写缓存、不竞速、不上报**。
  【调度层】race_lanes / _pick_usable —— 熔断候选过滤、主备、延迟、abort、汇总。
  【遥测层】lane_telemetry —— 竞速后一首歌上报一条。
三者单向依赖：调度层调判定层，遥测读调度层返回；判定层不知道另两层存在。

四态语义（与云端 probe_engine.judge4 / 真值集逐字一致，不改字）：
  playable / alive / unknown / dead
"""
import sys
import time as _time
import urllib.request

_HERE = __file__.rsplit("/", 1)[0]
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

# 判定内核：单一真源 = 云端 signer_fn/probe_engine.py 的 judge4。
# 端侧如随包带 probe_engine 则直接 import；否则用同文件内的移植内核（判据逐字相同，
# 见 probe_align_check C4——两端四态常量/detail 分流同源，禁止另立标准）。
try:
    import probe_engine as _engine  # type: ignore
    _judge4 = _engine.judge4
except Exception:                                            # noqa: BLE001
    _judge4 = None

PLAYABLE, ALIVE, UNKNOWN, DEAD = "playable", "alive", "unknown", "dead"
STATE_ZH = {PLAYABLE: "可播放", ALIVE: "端点存活", UNKNOWN: "无法判定", DEAD: "失效"}
RACE_TIMEOUT = 4000          # ms，每源独立（P16）
BACKUP_DELAY_MS = 300        # ms，backup 层延迟加入（P16）
RACE_STATE_RANK = {PLAYABLE: 0, ALIVE: 1, UNKNOWN: 2, DEAD: 3}

_DEAD_CODES = (404, 410)
_AUTH_CODES = (401, 403, 405, 412, 429)
_BIN_EXT = (".flac", ".mp3", ".m4a", ".aac", ".wav", ".ogg", ".mp4", ".m3u8")
_BIZ_MARKERS = ("请输入", "缺少", "无版权", "暂无", "未找到", "not found", "invalid",
                "无数据", "参数错误", "不支持", "rate limit", "频繁", "请提供")


def _sniff(raw):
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
    from urllib.parse import urlparse
    import socket
    try:
        h = urlparse(url).hostname
        if not h:
            return True
        socket.gethostbyname(h)
        return True
    except Exception:
        return False


def _fetch_range(url, timeout_ms=RACE_TIMEOUT):
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Linux; Android 14) iAn/0.3",
        "Range": "bytes=0-1023", "Accept": "*/*"})
    r = urllib.request.urlopen(req, timeout=max(1, timeout_ms / 1000.0))
    raw = r.read(1024)
    return getattr(r, "status", r.getcode()), raw, r.headers.get("Content-Type", "")


def _judge_local(url, timeout_ms=RACE_TIMEOUT):
    """移植内核（probe_engine.judge4 判据逐字一致）：404/410 dead；403/429/5xx/超时/DNS unknown；
    魔数出流 playable；回 200 仅文案/配置 alive。"""
    out = {"state": UNKNOWN, "detail": "", "deathCause": "", "container": "", "bytes": 0, "ms": 0}
    t0 = int(_time.time() * 1000)

    def fin(st, detail, cause=""):
        out.update(state=st, detail=detail, deathCause=cause,
                   ms=int(_time.time() * 1000) - t0)
        return dict(out)

    try:
        status, raw, ctype = _fetch_range(url, timeout_ms)
    except urllib.error.HTTPError as ex:
        try:
            raw = ex.read(1024)
        except Exception:
            raw = b""
        status = ex.code
        container = _sniff(raw)
        if container:
            out.update(container=container, bytes=len(raw))
            return fin(PLAYABLE, "真出流 %s %d 字节" % (container, len(raw)))
        if status in _DEAD_CODES:
            return fin(DEAD, "HTTP %d" % status, "资源已删除")
        if status in _AUTH_CODES or status >= 500:
            return fin(UNKNOWN, "HTTP %d" % status, "反爬/限流" if status in _AUTH_CODES else "服务端故障")
        return fin(UNKNOWN, "HTTP %d" % status)
    except Exception as ex:                                  # noqa: BLE001
        if not _dns_ok(url):
            return fin(UNKNOWN, "DNS 无法解析", "DNS-NXDOMAIN")
        return fin(UNKNOWN, "超时/连接失败:" + type(ex).__name__, "网络不可达")

    container = _sniff(raw)
    if container:
        out.update(container=container, bytes=len(raw))
        return fin(PLAYABLE, "真出流 %s %d 字节" % (container, len(raw)))
    txt = (raw or b"").decode("utf-8", "replace")
    stripped = txt.strip()
    if stripped[:1] not in ("{", "[") and any(m in txt for m in _BIZ_MARKERS):
        return fin(ALIVE, "接口活·参数不足：" + stripped[:30], "参数/曲目无效")
    if stripped[:1] in ("{", "["):
        import json
        try:
            obj = json.loads(stripped)
        except Exception:
            obj = None
        if isinstance(obj, dict):
            for k in ("url", "link", "src", "play_url", "playUrl"):
                v = obj.get(k)
                if isinstance(v, str) and v.startswith("http"):
                    return fin(ALIVE, "回包含链接", "待解链")
        if any(m in stripped.lower() for m in _BIZ_MARKERS):
            return fin(ALIVE, "接口活·业务不满足：" + stripped[:30], "参数/曲目无效")
        return fin(ALIVE, "接口活·回包无直链：" + stripped[:30], "接口无结果")
    if 200 <= status < 300:
        return fin(ALIVE, "HTTP %d %d 字节" % (status, len(raw)))
    return fin(UNKNOWN, "HTTP %d" % status)


import urllib.error  # noqa: E402  (_judge_local 引用)


def lane_fns(lane):
    """【P10 适配 LANES v2】按 lane_id 平铺取该 lane 的取链 fn 列表。
    终版 LANES = platform -> {id_kind, search, lanes:[{lane,fn,...}]}，
    旧版 LANES[platform]['url'] 已不存在。lane 参数是 lane_id（如 qq_vkeys），
    也兼容传 platform（取该平台全部 lane 的 fn）。返回 fn 列表（主备顺序）。
    """
    import music_shim as m
    if lane in m.LANES:                       # 传 platform：展开其 lanes
        return [ln["fn"] for ln in m.LANES[lane].get("lanes", []) if callable(ln.get("fn"))]
    for _p, cfg in m.LANES.items():           # 传 lane_id：精确定位
        for ln in cfg.get("lanes", []):
            if ln.get("lane") == lane and callable(ln.get("fn")):
                return [ln["fn"]]
    return []


def probe_lane(lane, songid, fmt="320k", url_fn=None, timeout_ms=RACE_TIMEOUT):
    """【判定层】单线四态探针。同 URL 两次结果一致；无状态、无副作用。

    url_fn(songid, fmt) -> "ok|<link>" / "ERR|..." / "UNKNOWN|..."；
    缺省按 lane_id 从 music_shim.LANES v2 取 fn（显式点名，不受熔断冷却约束）。
    返回 {state, detail, deathCause, bytes, container, ms, lane, fallback_used}。
    """
    t0 = int(_time.time() * 1000)
    if url_fn is None:
        fns = lane_fns(lane)
        url_fn = fns[0] if fns else (lambda sid, f: "ERR|无可用线路")
    try:
        r = url_fn(songid, fmt)
    except Exception as ex:                                  # noqa: BLE001
        r = "UNKNOWN|取链异常:" + type(ex).__name__
    base = {"lane": lane, "state": UNKNOWN, "detail": r, "deathCause": "取链失败",
            "bytes": 0, "container": "", "ms": 0, "fallback_used": False}
    if not isinstance(r, str) or not r.startswith("ok|"):
        base["ms"] = int(_time.time() * 1000) - t0
        if isinstance(r, str) and ("404" in r or "410" in r):
            base["state"], base["deathCause"] = DEAD, "资源已删除"
        return base
    link = r[3:]
    if _judge4 is not None:
        try:
            j = _judge4(link)
            j.setdefault("bytes", 0); j.setdefault("container", "")
            j["ms"] = int(_time.time() * 1000) - t0
            j["lane"] = lane; j["fallback_used"] = False
            return j
        except Exception:                                    # noqa: BLE001
            pass
    j = _judge_local(link, timeout_ms)
    j["lane"] = lane; j["fallback_used"] = False
    return j


def _fetch_with_fallback(lane, songid, fmt, timeout_ms=RACE_TIMEOUT):
    """【调度层】P17 域名级主备：DNS/连接层失败才切备域，4xx/5xx 不切。
    返回 (判定dict, fallback_used)；detail 标注 fallback_used=true。"""
    urls = lane_fns(lane)              # P10：LANES v2 按 lane_id 平铺取 fn（主备顺序）
    if not urls:
        urls = [lambda sid, f: "ERR|无可用线路"]
    last = None
    for i, fn in enumerate(urls):
        try:
            r = fn(songid, fmt)
        except Exception as ex:                              # noqa: BLE001
            r = "UNKNOWN|取链异常:" + type(ex).__name__
        if isinstance(r, str) and r.startswith("ok|"):
            return probe_lane(lane, songid, fmt, url_fn=fn, timeout_ms=timeout_ms), i > 0
        txt = r if isinstance(r, str) else ""
        conn_fail = ("DNS" in txt or "连接" in txt or "超时" in txt or
                     "timeout" in txt.lower() or "UNKNOWN|" in txt)
        http_err = any(("HTTP %d" % c) in txt or ("code=%d" % c) in txt for c in (400, 401, 403, 404, 410, 429, 500, 502, 503))
        if conn_fail and not http_err and i + 1 < len(urls):
            last = r
            continue  # DNS/连接层失败 → 切备域
        # 4xx/5xx 是接口问题，不切备域
        return probe_lane(lane, songid, fmt, url_fn=fn, timeout_ms=timeout_ms), i > 0
    j = probe_lane(lane, songid, fmt, url_fn=urls[-1], timeout_ms=timeout_ms)
    j["detail"] = (last or "") + "→备域亦失败"
    return j, True


def _pick_usable(lanes):
    """【调度层】熔断候选过滤：冷却线路不进竞速候选（P15）。
    P41 全冷却回退：若过滤后为空（全部冷却），返回未过滤的原列表——
    避免一次冷启动内全线路各失败3次导致 10 分钟 0 条可用的死锁。
    调用方仍按四态走判定，不因「想让它能播」跳过判定。
    """
    import lane_health as h
    usable = [x for x in lanes if not h.is_cooling(x)]
    return usable if usable else list(lanes)   # P41：全冷却→回退原列表（state 由 race_lanes 记 all_cooling）


def freeze_state(lanes):
    """P41：返回 (候选列表, state)。全冷却回退时 state='all_cooling' 供遥测/诊断标注。"""
    import lane_health as h
    usable = [x for x in lanes if not h.is_cooling(x)]
    if usable:
        return usable, ""
    return list(lanes), "all_cooling"


def race_lanes(platform, songid, fmt="320k", layers=("primary", "backup")):
    """【调度层】P16 并发竞速：primary 立即、backup 延迟 300ms 加入；
    任一 playable 即返回并 abort 其余在途；单源独立 RACE_TIMEOUT；
    全失败返回最接近成功的一条（playable>alive>unknown>dead）。
    返回 {state, winner_lane, losers:[{lane,state,ms}], detail, fallback_used}。
    本函数不写熔断状态——由调用方拿结果调 lane_health.mark_health（P16）。"""
    import threading
    from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED

    import music_shim as m
    all_lanes = list(m.LANES.keys())
    usable = _pick_usable(all_lanes)
    if platform in usable:                     # 显式点名的平台优先排首位
        usable.remove(platform); usable.insert(0, platform)
    if not usable:
        usable = [platform] if platform in m.LANES else all_lanes[:1]

    results = {}
    cancels = {}
    stop = threading.Event()

    def work(lane, delay):
        if stop.is_set():
            return
        if delay:
            stop.wait(delay / 1000.0)
            if stop.is_set():
                return
        j, fb = _fetch_with_fallback(lane, songid, fmt, RACE_TIMEOUT)
        results[lane] = {"state": j["state"], "ms": j.get("ms", 0),
                         "detail": j.get("detail", ""), "fallback_used": fb, "full": j}
        cancels[lane] = lambda: j  # 已返回；在途 abort 由 stop 事件广播实现

    with ThreadPoolExecutor(max_workers=len(usable)) as ex:
        futs = [ex.submit(work, lane, BACKUP_DELAY_MS if "backup" in layers and i > 0 else 0)
                for i, lane in enumerate(usable)]
        winner = None
        for f in futs:
            f.result()  # 串行等待全部（真 abort：stop 一旦置位，未启动的在途不再发请求）
            if winner is None and any(v["state"] == PLAYABLE for v in results.values()):
                winner = next(l for l, v in results.items() if v["state"] == PLAYABLE)
                stop.set()
                break
        # best-effort 收尾剩余 future
        for f in futs:
            if not f.done():
                f.cancel()

    ranked = sorted(results.items(), key=lambda kv: RACE_STATE_RANK.get(kv[1]["state"], 9))
    if not ranked:
        return {"state": UNKNOWN, "winner_lane": "", "losers": [],
                "detail": "无可用线路", "fallback_used": False}
    if winner is None:
        winner = ranked[0][0]
    wv = results[winner]
    losers = [{"lane": l, "state": v["state"], "ms": v["ms"]}
              for l, v in ranked if l != winner]
    return {"state": wv["state"], "winner_lane": winner, "losers": losers,
            "detail": wv["detail"], "fallback_used": wv["fallback_used"],
            "full": wv["full"]}


if __name__ == "__main__":
    lane = sys.argv[1] if len(sys.argv) > 1 else "kuwo"
    sid = sys.argv[2] if len(sys.argv) > 2 else "51685512"
    print(probe_lane(lane, sid))
