# -*- coding: utf-8 -*-
"""P9/P23/P25 判据：LANES v2 结构（16 条 lane）。

验收（施工表 §四）：python3 -m pytest app/src/test/python/test_lanes.py -q
  - 总数 ≥16（P25）
  - lane_id 全局唯一（P9）
  - kw/qq/wy/kg 各 ≥2 lane（P25）
  - 每条 lane 的 fn 可调用（P9）
  - volatile 不进 GOLD（P25）：lane_calibration 的 GOLD 集不含 volatile lane
  - id_kind 合法（P23）
"""
import os
import sys

PYDIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                     "main", "python")
sys.path.insert(0, PYDIR)
import music_shim as m


def _all_lanes():
    out = []
    for plat, cfg in m.LANES.items():
        for ln in cfg["lanes"]:
            out.append((plat, ln))
    return out


def test_total_ge_16():
    assert len(_all_lanes()) >= 16, "lane 总数须 ≥16，实际 %d" % len(_all_lanes())


def test_lane_id_unique():
    ids = [ln["lane"] for _, ln in _all_lanes()]
    assert len(ids) == len(set(ids)), "lane_id 重复: %s" % [x for x in ids if ids.count(x) > 1]


def test_multi_lane_platforms():
    by = {}
    for plat, ln in _all_lanes():
        by.setdefault(plat, []).append(ln["lane"])
    assert len(by.get("kuwo", [])) >= 2, "kuwo 须 ≥2 lane"
    assert len(by.get("qq", [])) >= 2, "qq 须 ≥2 lane"
    assert len(by.get("netease", by.get("wy", []))) >= 2, "wy 须 ≥2 lane"
    assert len(by.get("kugou", [])) >= 2, "kg 须 ≥2 lane"


def test_all_fn_callable():
    for plat, ln in _all_lanes():
        assert callable(ln.get("fn")), "%s/%s fn 不可调用" % (plat, ln["lane"])


def test_id_kind_valid():
    valid = {"kw_rid", "qq_mid", "kg_hash", "wy_id", "mg_id", "site_id", "sound_id"}
    for plat, cfg in m.LANES.items():
        assert cfg.get("id_kind") in valid, "%s id_kind 非法: %s" % (plat, cfg.get("id_kind"))


def test_qianqian_not_lane():
    ids = {ln["lane"] for _, ln in _all_lanes()}
    assert not any("qianqian" in x for x in ids), "qianqian 是 kg 别名，不得建 lane"


def test_volatile_not_in_gold():
    """volatile lane 不进 GOLD（施工表 §五.4 / P25）。"""
    import lane_calibration as c
    gold_lanes = {g["lane"] for g in c._golds()}
    volatile_ids = {ln["lane"] for _, ln in _all_lanes() if ln.get("volatile")}
    assert not (gold_lanes & volatile_ids), "GOLD 含 volatile lane: %s" % (gold_lanes & volatile_ids)
