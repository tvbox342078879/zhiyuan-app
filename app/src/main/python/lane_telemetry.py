#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""P18 线路遥测与云端停用对接 —— 调度层，一首歌一条，不进判定路径。

契约（工单 P18）：
  - 每次竞速后上报一条 POST {platform, lane, success, ms, quality, state}
  - 上报体不含 IP / deviceId（不做 IP 采集与伪身份）
  - 收到 403/429 立即 mark_health(lane, False) + blocked=true，不重试
  - 上报失败最多重试 1 次后丢弃，不阻塞播放
  - 拉取 {order, disabled}：order 定 primary 层首试序、disabled 把 lane 直接置冷却；
    拉取失败用本地默认序（LANES key 顺序）
可注入 transport/post_fn 供 selftest mock，无网络也能验。
"""
import json
import urllib.request

_ORDER = {}       # platform -> [lane...] 近 N 次平均 ms 排序（云端下发）
_DISABLED = set()  # 云端停用名单


def build_report(platform, lane, success, ms, quality="320k", state=""):
    """上报体：只含约定 6 字段，绝无 IP / deviceId。"""
    return {"platform": str(platform), "lane": str(lane),
            "success": 1 if success else 0, "ms": int(ms),
            "quality": str(quality), "state": str(state)}


def post_report(report, post_fn=None, endpoint=""):
    """上报一条；失败最多重试 1 次后丢弃；403/429 → 熔断+blocked=true 不重试。
    返回 {"ok": bool, "blocked": bool, "retries": int}。"""
    import lane_health as h
    if post_fn is None:
        def post_fn(body):
            if not endpoint:
                return 200, {}
            req = urllib.request.Request(endpoint, data=json.dumps(body).encode("utf-8"),
                                         headers={"Content-Type": "application/json"})
            r = urllib.request.urlopen(req, timeout=4)
            return getattr(r, "status", r.getcode()), json.loads(r.read().decode("utf-8", "replace") or "{}")
    for attempt in range(2):                     # 首次 + 最多 1 次重试
        try:
            status, _ = post_fn(report)
            if status in (403, 429):
                h.mark_health(report["lane"], False)
                return {"ok": False, "blocked": True, "retries": attempt}
            if 200 <= status < 300:
                return {"ok": True, "blocked": False, "retries": attempt}
        except Exception:                        # noqa: BLE001
            pass
        if attempt == 0:
            continue  # 重试一次
    return {"ok": False, "blocked": False, "retries": 1}


def fetch_schedule(platform, get_fn=None, endpoint=""):
    """拉 {order, disabled}。失败用本地默认序（LANES key 顺序）、disabled 空。
    成功：order 存排序、disabled 逐条置冷却（等同 P15 手动熔断）。"""
    import lane_health as h
    import music_shim as m
    default_order = list(m.LANES.keys())
    if get_fn is None:
        def get_fn():
            if not endpoint:
                raise RuntimeError("无 endpoint")
            r = urllib.request.urlopen(endpoint, timeout=4)
            return json.loads(r.read().decode("utf-8", "replace"))
    try:
        data = get_fn() or {}
    except Exception:                            # noqa: BLE001
        return {"order": default_order, "disabled": [], "degraded": True}
    order = [x for x in (data.get("order") or []) if x in m.LANES]
    disabled = [x for x in (data.get("disabled") or []) if x in m.LANES]
    _ORDER[platform] = order or default_order
    _DISABLED.update(disabled)
    for lane in disabled:
        # 等同 P15 手动熔断：连续打到阈值
        for _ in range(h.FAIL_LIMIT):
            h.mark_health(lane, False)
    return {"order": _ORDER[platform], "disabled": disabled, "degraded": False}


def primary_order(platform):
    """primary 层首试序：云端 order 优先，否则 LANES 默认序。"""
    import music_shim as m
    return list(_ORDER.get(platform) or m.LANES.keys())


def reset():
    _ORDER.clear(); _DISABLED.clear()


if __name__ == "__main__":
    print(build_report("kuwo", "kuwo", True, 123, "320k", "playable"))
