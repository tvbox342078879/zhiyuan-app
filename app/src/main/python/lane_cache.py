#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""P19 取链结果缓存 —— 调度层，与熔断状态分表存储，不进 probe_lane 判定路径。

契约：
  - LRU 容量 200，key=platform+songid+fmt，value={url,state,bytes,container,ts}
  - TTL=30 分钟；只缓存 playable / alive（unknown/dead 不缓存，避免固化临时限流）
  - 命中仍按 TTL 走一次 Range 复验头部，bytes 变化即失效（删缓存返回 miss）
  - 缓存不与熔断状态混存（本模块 _CACHE 独立，lane_health._STATE 独立）
可注入 verify_fn 供 selftest mock。
"""
import time as _time
from collections import OrderedDict

CAP = 200
TTL_S = 1800

_CACHE = OrderedDict()   # key -> {url,state,bytes,container,ts}


def make_key(platform, songid, fmt="320k"):
    return "%s|%s|%s" % (platform, songid, fmt)


def put(platform, songid, fmt, url, state, byte_count=0, container=""):
    """只缓存 playable/alive；其余返回 False。"""
    if state not in ("playable", "alive"):
        return False
    key = make_key(platform, songid, fmt)
    if key in _CACHE:
        _CACHE.pop(key)
    _CACHE[key] = {"url": url, "state": state, "bytes": int(byte_count),
                   "container": container, "ts": _time.time()}
    while len(_CACHE) > CAP:
        _CACHE.popitem(last=False)
    return True


def get(platform, songid, fmt="320k", verify_fn=None):
    """命中返回 (value, cached=True) 或 (None, False)。
    命中后按 TTL 走一次 Range 复验（verify_fn(url)->bytes 或 None）；
    bytes 变化/复验失败/TTL 过期 → 删缓存并 miss。"""
    key = make_key(platform, songid, fmt)
    v = _CACHE.get(key)
    if not v:
        return None, False
    if _time.time() - v["ts"] > TTL_S:
        _CACHE.pop(key, None)
        return None, False
    if verify_fn is not None:
        try:
            now_bytes = verify_fn(v["url"])
        except Exception:                        # noqa: BLE001
            now_bytes = None
        if now_bytes is None or int(now_bytes) != int(v["bytes"]):
            _CACHE.pop(key, None)
            return None, False
    _CACHE.move_to_end(key)
    return dict(v), True


def reset():
    _CACHE.clear()


if __name__ == "__main__":
    reset()
    print(put("kuwo", "51685512", "320k", "http://x/a.mp3", "playable", 1024, "mp3/aac"))
    print(get("kuwo", "51685512", "320k", verify_fn=lambda u: 1024))
