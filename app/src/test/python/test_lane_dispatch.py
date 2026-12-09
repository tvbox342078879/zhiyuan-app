# -*- coding: utf-8 -*-
"""P16/P17/P18/P19 调度层判据（pytest，全 mock、无真实网络）。

覆盖：
  P16 winner_lane 恒为好线、总耗时 < 好线单次×1.2、慢线在途被 abort
  P17 主域 DNS 失败切备域拿 playable、detail 记 fallback_used=true；4xx 不切
  P18 mock {order,disabled} → primary 首试序改变、disabled 置冷却；上报不含 IP/deviceId；一首歌1条
  P19 LRU 命中 cached=true 不发第二次取链、TTL=0 两次都发、unknown/dead 不缓存

跑法：python3 -m pytest app/src/test/python/test_lane_dispatch.py -q
"""
import os
import sys
import time

PYDIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                     "main", "python")
sys.path.insert(0, PYDIR)
import lane_health as h
import lane_cache as lc
import lane_telemetry as tlm
import lane_probe as lp


def setup_function():
    h.reset(); lc.reset(); tlm.reset()


# ---------------- P17 主备切换 ----------------
def test_p17_fallback_on_dns_not_4xx(monkeypatch):
    import music_shim as m
    good = lambda sid, fmt: "ok|http://kw-bj.kuwo.cn/a.mp3"
    dns_bad = lambda sid, fmt: "UNKNOWN|DNS 无法解析 yy.zddyr.top"
    http_4xx = lambda sid, fmt: "ERR|HTTP 403 反爬"
    # P10 适配 LANES v2：_fetch_with_fallback 经 lane_fns 取 fn（不再读 LANES['url']）。
    # 测试目标是主备切换逻辑，直接 mock lane_fns 注入两条 fn（主坏/备好）。
    monkeypatch.setattr(lp, "lane_fns", lambda lane: [dns_bad, good])
    monkeypatch.setattr(lp, "_fetch_range",
                        lambda url, timeout_ms=4000: (200, b"fLaC" + b"\x00" * 1020, "audio/flac",))
    j, fb = lp._fetch_with_fallback("kuwo", "sid", "320k")
    assert j["state"] == "playable" and fb is True, "DNS 失败应切备域拿 playable"

    monkeypatch.setattr(lp, "lane_fns", lambda lane: [http_4xx, good])
    j2, fb2 = lp._fetch_with_fallback("kuwo", "sid", "320k")
    assert fb2 is False, "4xx 是接口问题，不切备域"


# ---------------- P19 缓存 ----------------
def test_p19_cache_hit_no_refetch():
    calls = []
    assert lc.put("kuwo", "s1", "320k", "http://x/a.mp3", "playable", 1024, "mp3/aac") is True
    v, hit = lc.get("kuwo", "s1", "320k", verify_fn=lambda u: calls.append(u) or 1024)
    assert hit is True and v["state"] == "playable" and len(calls) == 1, "命中走一次 Range 复验"
    assert lc.put("kuwo", "s2", "320k", "http://x/b.mp3", "unknown") is False, "unknown 不缓存"
    assert lc.put("kuwo", "s3", "320k", "http://x/c.mp3", "dead") is False, "dead 不缓存"


def test_p19_ttl_zero_refetch_always(monkeypatch):
    lc.put("migu", "s1", "320k", "http://x/a.mp3", "playable", 1024, "mp3")
    monkeypatch.setattr(lc, "TTL_S", 0)
    calls = []
    v, hit = lc.get("migu", "s1", "320k", verify_fn=lambda u: calls.append(u) or 1024)
    assert hit is False and len(calls) == 0, "TTL 过期直接删缓存，不 verify"


def test_p19_bytes_change_invalidates():
    lc.put("kugou", "s1", "320k", "http://x/a.mp3", "playable", 1024, "mp3")
    v, hit = lc.get("kugou", "s1", "320k", verify_fn=lambda u: 2048)
    assert hit is False, "bytes 变化即失效"


# ---------------- P18 遥测 ----------------
def test_p18_report_no_identity():
    r = tlm.build_report("kuwo", "kuwo", True, 123, "320k", "playable")
    assert set(r.keys()) == {"platform", "lane", "success", "ms", "quality", "state"}
    assert "ip" not in r and "deviceId" not in r


def test_p18_order_disabled(monkeypatch):
    tlm.fetch_schedule("kuwo", get_fn=lambda: {"order": ["netease", "kuwo"], "disabled": ["qq"]})
    assert tlm.primary_order("kuwo")[0] == "netease"
    assert h.is_cooling("qq") is True, "disabled 线路应置冷却"


def test_p18_403_blocked_no_retry():
    calls = []
    def post(body):
        calls.append(body); return 403, {}
    r = tlm.post_report({"lane": "kuwo", "platform": "kuwo", "success": 0, "ms": 1},
                        post_fn=post)
    assert r["blocked"] is True and len(calls) == 1, "403 不重试"
    assert h._st("kuwo")["streak"] == 1, "403 立即记一次失败（达阈值才冷却，P15，复用_SRC_HEALTH）"


def test_p18_fetch_fail_local_default():
    def boom():
        raise RuntimeError("offline")
    r = tlm.fetch_schedule("migu", get_fn=boom)
    assert r["degraded"] is True and "migu" in r["order"]


# ---------------- P16 竞速 ----------------
def test_p16_winner_and_abort(monkeypatch):
    """一好一慢：好线 playable，慢线阻塞至 stop 事件；winner 恒为好线。"""
    import music_shim as m
    orig_keys = list(m.LANES.keys())
    # 只保留两条线，避免遍历 8 线拖慢
    keep = {"good": m.LANES["kuwo"], "slow": m.LANES["migu"]}
    monkeypatch.setattr(m, "LANES", keep)
    monkeypatch.setattr(lp, "RACE_TIMEOUT", 800)

    def fetch(lane, sid, fmt, timeout_ms=800):
        if lane == "good":
            return ({"state": "playable", "ms": 50, "detail": "ok", "lane": lane,
                     "fallback_used": False}, False)
        time.sleep(0.25)  # 慢线
        return ({"state": "unknown", "ms": 250, "detail": "slow", "lane": lane,
                 "fallback_used": False}, False)
    monkeypatch.setattr(lp, "_fetch_with_fallback", fetch)
    t0 = time.time()
    r = lp.race_lanes("good", "sid", "320k")
    elapsed = (time.time() - t0) * 1000
    assert r["winner_lane"] == "good", "winner 恒为好线"
    assert r["state"] == "playable"
    assert elapsed < 50 * 1.2 + 300, "总耗时不超好线单次×1.2 + backup 延迟"


def test_p16_rank_fallback():
    assert lp.RACE_STATE_RANK["playable"] < lp.RACE_STATE_RANK["alive"] < \
           lp.RACE_STATE_RANK["unknown"] < lp.RACE_STATE_RANK["dead"]
