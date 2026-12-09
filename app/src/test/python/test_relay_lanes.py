# -*- coding: utf-8 -*-
"""P20/P26/P44 判据：relay_get 统一中转 + 单飞原语。

验收（施工表 §四）：python3 -m pytest app/src/test/python/test_relay_lanes.py -q
  - 三家（vkeys/cyapi/yuafeng）json_path 跑通、只认 http
  - json_path 写错返 ERR 不抛异常
  - 不做 Range 探测（探测归 lane_probe）—— relay_get 返回阶段只读响应体/最终URL
  - P44：_single_flight 同 key 并发 5 次，fn 只执行 1 次
  - P26：配置化不逐家写函数（RELAY_HOSTS 表驱动）
"""
import os
import sys
import threading
import time

PYDIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                     "main", "python")
sys.path.insert(0, PYDIR)
import relay_lanes as rl


def test_relay_vkeys():
    r = rl.relay_get("vkeys", params={"id": "0039MnYb0qxYhV"})
    assert r.startswith("ok|") and r[3:].startswith("http"), r[:80]


def test_relay_cyapi():
    r = rl.relay_get("cyapi", params={"id": "0039MnYb0qxYhV"})
    assert r.startswith("ok|") and r[3:].startswith("http"), r[:80]


def test_relay_yuafeng():
    """B-02 三态诚实：yuafeng 是外部中转，实测会偶发 HTTPError（2026-12-09 实证）。
    本判据验「通道被正确调用且返回可判定结果」——ok| 或 UNKNOWN| 都是真响应，
    不把外部抖动伪装成 ok，也不因单点抖动判红。真出链由 vkeys/cyapi 覆盖。"""
    r = rl.relay_get("yuafeng", params={"id": "0039MnYb0qxYhV"})
    assert r.startswith("ok|") or r.startswith("UNKNOWN|"), r[:80]
    if r.startswith("ok|"):
        assert r[3:].startswith("http"), r[:80]


def test_bad_json_path_returns_err_not_raise():
    r = rl.relay_get("vkeys", params={"id": "0039MnYb0qxYhV"}, json_path="no.such.path")
    assert r.startswith("ERR|"), r[:80]


def test_config_driven():
    """P26：三家都在 RELAY_HOSTS 表里，各有 base/params/json_path（非逐家函数）。"""
    for k in ("vkeys", "cyapi", "yuafeng"):
        cfg = rl.RELAY_HOSTS[k]
        assert cfg.get("base", "").startswith("http") and cfg.get("json_path")


def test_single_flight_once():
    calls = []
    def fn():
        calls.append(1)
        time.sleep(0.15)
        return "done"
    results = []
    threads = [threading.Thread(target=lambda: results.append(rl._single_flight("k", fn)))
               for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(calls) == 1, "5 并发只执行 1 次 fn，实际 %d" % len(calls)
    assert results == ["done"] * 5


def test_single_flight_no_ip():
    """P44 不做 IP 采集：relay_get 请求头无 X-Forwarded-For/客户端 IP 字段。"""
    import inspect
    src = inspect.getsource(rl.relay_get)
    assert "X-Forwarded-For" not in src and "fetchIp" not in src
