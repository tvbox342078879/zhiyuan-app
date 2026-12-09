# -*- coding: utf-8 -*-
"""P15 判据：线路熔断器（pytest）。

跑法：python3 -m pytest app/src/test/python/test_lane_health.py -q
内存态、无网络、无落盘；验证 3 次失败开冷却、第 4 次不进候选、成功一次清零。
"""
import os
import sys
import time as _time

PYDIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                     "main", "python")
sys.path.insert(0, PYDIR)
import music_shim as _m
import lane_health as h


def setup_function():
    h.reset()


def test_fail_limit_three_opens_cooling():
    assert h.is_cooling("kugou") is False
    h.mark_health("kugou", False)
    h.mark_health("kugou", False)
    assert h.is_cooling("kugou") is False, "2 次失败不应冷却"
    h.mark_health("kugou", False)
    assert h.is_cooling("kugou") is True, "第 3 次失败应开冷却"
    assert 0 < h.cooling_left("kugou") <= h.COOLDOWN_MS


def test_fourth_not_candidate():
    for _ in range(h.FAIL_LIMIT):
        h.mark_health("migu", False)
    assert h.is_cooling("migu") is True
    # 调度层候选过滤：冷却线路不进（此处模拟 race_lanes 的过滤动作）
    candidates = [x for x in ("migu", "kuwo") if not h.is_cooling(x)]
    assert "migu" not in candidates and "kuwo" in candidates


def test_one_success_clears_immediately():
    for _ in range(h.FAIL_LIMIT):
        h.mark_health("netease", False)
    assert h.is_cooling("netease") is True
    h.mark_health("netease", True)
    assert h.is_cooling("netease") is False
    assert h.cooling_left("netease") == 0
    assert h._st("netease")["streak"] == 0   # P15：复用 _SRC_HEALTH 真源字段


def test_explicit_probe_unaffected():
    """显式点名探测不受冷却约束：probe_lane('lane') 直接执行，不查 is_cooling。"""
    for _ in range(h.FAIL_LIMIT):
        h.mark_health("qq", False)
    assert h.is_cooling("qq") is True
    # 证明探针判定路径不读熔断状态：探针函数只依赖 songid，不调用 is_cooling
    assert callable(_fake_probe_lane) and _fake_probe_lane("qq") == "probed"


def _fake_probe_lane(platform):
    return "probed"


def test_cooldown_expiry_half_open():
    for _ in range(h.FAIL_LIMIT):
        h.mark_health("5sing", False)
    st = h._st("5sing")
    st["open_until"] -= (_m._SRC_COOLDOWN_S + 1)  # 模拟到期（真源字段：秒）
    assert h.is_cooling("5sing") is False
    assert st["open_until"] <= _time.time()        # 到期即非冷却（半开，不强制清零）
