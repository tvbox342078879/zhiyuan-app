#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""P15 线路熔断器 —— 【终版适配】复用 music_shim._SRC_HEALTH，不再新建第二套状态。

终版施工表 P15 明确：复用既有 _SRC_HEALTH（阈值 3 / 冷却 600s / 半开 / 不落盘）
扩 lane 粒度，不得新建第二套熔断状态。本模块退化为薄适配层：
对外保留 mark_health / is_cooling / cooling_left / reset 四个函数（调度层
lane_probe._pick_usable、lane_telemetry 及旧测试仍按此 API 调用），
内部全部委托 music_shim._SRC_HEALTH 的 _src_fail/_src_ok/open_until，
不持有任何自己的 _STATE。

铁律不变：
  - 判定器 probe_lane() 零感知（不 import 本模块，见 probe_align_check C6）。
  - 状态只在内存、重启清零；不落盘、不上报。
"""
import time as _time

import music_shim as _m

FAIL_LIMIT = _m._SRC_FAIL_THRESHOLD      # 3（真源，不另定义）
COOLDOWN_MS = int(_m._SRC_COOLDOWN_S * 1000)   # 600000（真源）


def _st(lane):
    return _m._src_state(str(lane))


def mark_health(lane, ok):
    """记录一次探测结果：成功清零，失败累计达阈值开冷却。委托 _SRC_HEALTH。"""
    if ok:
        _m._src_ok(str(lane))
    else:
        _m._src_fail(str(lane))


def is_cooling(lane):
    """线路是否冷却（竞速候选过滤用）。读 _SRC_HEALTH.open_until。"""
    return _st(lane)["open_until"] > _time.time()


def cooling_left(lane):
    """剩余冷却毫秒；非冷却返回 0。"""
    left = _st(lane)["open_until"] - _time.time()
    return int(left * 1000) if left > 0 else 0


def reset():
    """清空内存态（测试用；App 重启等价效果）。委托 _SRC_HEALTH 清空。"""
    _m._SRC_HEALTH.clear()


if __name__ == "__main__":
    reset()
    for _ in range(FAIL_LIMIT):
        mark_health("demo", False)
    print("cooling=%s left_ms=%d" % (is_cooling("demo"), cooling_left("demo")))
    mark_health("demo", True)
    print("after success cooling=%s" % is_cooling("demo"))
