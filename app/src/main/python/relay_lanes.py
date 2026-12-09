#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""P20 统一中转取链（波1地基）—— relay_get + P44 单飞原语。

取证依据：施工表 §二 16 条 lane、§6.1 P20/P44。
三通道实测（2026-12-09，json_path 已验证）：
  vkeys   data.url       → http://ws.stream.qqmusic.qq.com/...flac
  cyapi   url            → https://isure6.stream.qqmusic.qq.com/...m4a
  yuafeng data.music     → http://aqqmusic.tc.qq.com/...mp3
纪律（施工表 §五）：
  ② 不抄 lx-music-request/2.9.0 伪装 UA —— 用常规浏览器串
  P20：json_path 可配、只认 http(s)、写错返 ERR 不抛异常、返回前不做 Range（探测归 lane_probe）
  P44：_single_flight 同 key 复用 in-flight，settle 后清除；不采集用户 IP。

本模块只读网络、只存内存，不写文件、不碰 ~/.codebuddy。
"""
import json
import threading
import time as _time
import urllib.parse
import urllib.request

UA_BROWSER = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36")

# 每家一条配置项（P20：不许为每家写一个函数）
RELAY_HOSTS = {
    "vkeys": {"base": "https://api.vkeys.cn/music/tencent/song/link",
              "params": {"mid": "{id}"}, "json_path": "data.url"},
    "s01s": {"base": "https://tang.api.s01s.cn/music_open_api.php",
             "params": {"mid": "{id}"}, "json_path": "song_play_url_flac", "volatile_fallback": ["song_play_url_sq", "song_play_url_hq", "song_play_url_standard"]},
    "cyapi": {"base": "https://cyapi.top/API/qq_music.php",
              "params": {"apikey": "1ffdf5733f5d538760e63d7e46ba17438d9f7b9dfc18c51be1109386fd74c3a1",
                         "type": "json", "mid": "{id}"}, "json_path": "url"},
    "yuafeng": {"base": "https://api-v2.yuafeng.cn/API/qqmusic.php",
                "params": {"type": "HQ高品质", "mid": "{id}",
                           "apikey": "3ff23523e47465224a3f48579acf41f241540ce04b6cc0b94164f37a5b6299d5"},
                "json_path": "data.music"},
    "mcp_tx": {"base": "https://mcp.nianxinxz.com/share/ceshi/tx.php",
               "params": {"id": "{id}", "level": "lossless", "type": "mp3"}, "json_path": "__final_url__", "volatile": True},
    # P33 验真修正：wy.php 不 302 跟链，返回 JSON {"code":200,"url":"...flac"}（实测 206 fLaC）。
    # 原配 __final_url__ 取到的是 JSON 文本页（200 非音频），改走 json_path=url 保留真实可用通道。
    "mcp_wy": {"base": "https://mcp.nianxinxz.com/share/ceshi/wy.php",
               "params": {"id": "{id}", "level": "lossless"}, "json_path": "url", "volatile": True},
    "mcp_kw": {"base": "https://mcp.nianxinxz.com/share/ceshi/kw.php",
               "params": {"id": "{id}", "level": "exhigh", "type": "mp3"}, "json_path": "__final_url__", "volatile": True},
    "mcp_kg": {"base": "https://mcp.nianxinxz.com/share/ceshi/kg.php",
               "params": {"id": "{id}", "level": "exhigh", "type": "mp3"}, "json_path": "__final_url__", "volatile": True},
}


def _dig(obj, path):
    """按 a.b.c 取嵌套字段；任一层非 dict 或缺失 → None（写错返 None 不抛）。"""
    cur = obj
    for k in (path or "").split("."):
        if not k:
            continue
        if not isinstance(cur, dict) or k not in cur:
            return None
        cur = cur[k]
    return cur


def relay_get(host_key, params=None, json_path=None, timeout=8, method="GET",
              headers=None, body=None, follow_redirect=True):
    """P20 统一中转取链。
    host_key 为 RELAY_HOSTS 内键（或传自定义 base 的 dict）；params 里 {id} 由调用方替换好。
    返回 'ok|<直链>' / 'ERR|...' / 'UNKNOWN|...'；只认 http(s) 值；
    json_path 写错返 ERR 不抛异常；返回前不 Range 探测。
    __raw__ 表示响应体本身即直链；__final_url__ 表示服务端已 302 跟链并直接出音频流，
    取跟随后的最终 URL（mcp 系列实测：tx.php → car-er.kuwo.cn 出 fLaC）。"""
    cfg = RELAY_HOSTS.get(host_key) if isinstance(host_key, str) else host_key
    if not cfg:
        return "ERR|未知 relay host: %s" % str(host_key)[:40]
    base = cfg.get("base", "")
    path = json_path if json_path is not None else cfg.get("json_path", "")
    merged = dict(cfg.get("params") or {})
    explicit = dict(params or {})
    # {id} 占位符统一替换：调用方传 params={"id": real} 或 {"mid": real} 均可。
    # 配置里形如 {"mid": "{id}"} 的占位，优先用显式同名值，否则用显式 id 值。
    real_id = explicit.pop("id", None)
    for k, v in list(merged.items()):
        if v == "{id}":
            merged[k] = explicit.get(k, real_id if real_id is not None else v)
    merged.update(explicit)
    merged = {k: v for k, v in merged.items() if v is not None and v != "{id}"}
    url = base + ("?" + urllib.parse.urlencode(merged) if merged else "")
    h = {"User-Agent": UA_BROWSER, "Accept": "application/json, */*"}
    h.update(headers or {})
    data = urllib.parse.urlencode(body).encode("utf-8") if (body and method == "POST") else None
    if data:
        h["Content-Type"] = "application/x-www-form-urlencoded"
    try:
        req = urllib.request.Request(url, data=data, headers=h, method=method)
        r = urllib.request.urlopen(req, timeout=timeout)
        if path == "__final_url__":
            final = r.geturl()
            if final.startswith("http"):
                return "ok|" + final
            return "ERR|relay %s 最终 URL 无效: %s" % (host_key, final[:60])
        raw = r.read().decode("utf-8", "replace")
    except Exception as ex:                                  # noqa: BLE001
        return "UNKNOWN|relay %s 请求失败: %s" % (host_key, type(ex).__name__)
    if path == "__raw__":
        candidate = raw.strip()
    else:
        try:
            obj = json.loads(raw)
        except Exception:                                    # noqa: BLE001
            return "ERR|relay %s 非 JSON" % host_key
        candidate = _dig(obj, path)
        if candidate is None and cfg.get("volatile_fallback"):
            for alt in cfg["volatile_fallback"]:             # s01s 档位回退
                candidate = _dig(obj, alt)
                if candidate:
                    break
    if not isinstance(candidate, str) or not candidate.startswith("http"):
        return "ERR|relay %s json_path=%s 无有效直链" % (host_key, path)
    return "ok|" + candidate


# ---- P44 单飞原语（同 key 并发只执行一次，settle 后清除）----
_FLIGHT = {}                 # key -> {"ev": Event, "val": result}
_FLIGHT_LOCK = threading.Lock()


def _single_flight(key, fn):
    """同 key 并发调用复用同一个 in-flight 结果；settle 后清除，下次重新执行。
    fn 无参。不采集用户 IP（施工表 P44 明确不做）。
    第一个调用者为 owner 执行 fn；其余等待同一 Event 取相同 val。"""
    with _FLIGHT_LOCK:
        rec = _FLIGHT.get(key)
        if rec is None:
            rec = {"ev": threading.Event(), "val": None}
            _FLIGHT[key] = rec
            owner = True
        else:
            owner = False
    if owner:
        try:
            rec["val"] = fn()
        except Exception as ex:                              # noqa: BLE001
            rec["val"] = "UNKNOWN|single_flight:" + type(ex).__name__
        finally:
            rec["ev"].set()
            with _FLIGHT_LOCK:
                _FLIGHT.pop(key, None)
        return rec["val"]
    rec["ev"].wait()
    return rec["val"]


if __name__ == "__main__":
    for key in ("vkeys", "cyapi", "yuafeng"):
        print(key, relay_get(key, params={"id": "0039MnYb0qxYhV"})[:90])
    print("single_flight", _single_flight("k", lambda: 42))
