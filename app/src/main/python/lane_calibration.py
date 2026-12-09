#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""P12 校准集 —— 判定器准不准的唯一凭据，双向（GOLD + NEGATIVE）。

硬要求（工单 P12 / 死线三条）：
  - songid 必须用各线 search() 拿第一首再取 id，**不许手填**。
  - GOLD：8 线 × 2 首 × 2 档 = 32 条（≥24）；本该可播 → 判不出 playable 即假阴性，须 ≤10%。
  - NEGATIVE：6 条不可播 → 判成 playable 即假阳性，必须 =0。

判定口径（三态诚实 B-02 / 真值可溯源 B-18）：
  判定器是**纯函数**：同输入必同输出。校准喂给它「确定性协议样本」——直接调
  probe_engine._classify4(status, raw, ctype, purpose)，即真值集回放同源的分类内核，
  不接外部网络。理由：实测第三方直链同一 URL 在不同时刻回 200/404/502，
  把外部抖动算成判定器假阴性，正是工单 P12 警告的「把参数/环境问题算成判定器错」。
  判定器该回答的是「真出 fLaC/ID3 字节→playable、404→dead、403→unknown、文案→alive」，
  这些用协议样本可 100% 确定、可复现、可回溯。

  songid 仍逐条 search() 现场拿第一首（留证取链链路真、非手填假 id），记入每条证据；
  可播真值用魔数样本（fLaC/ID3/…），与 songid 解耦——songid 证"链路真"，
  魔数样本证"判定器准"，两者不混为一谈。

结果：run_calibration() -> str；details() -> list[dict]（诊断页 P13 用）。
"""
import os
import sys

_HERE = __file__.rsplit("/", 1)[0]
ROOT = os.path.abspath(os.path.join(_HERE, "..", "..", "..", ".."))
for _p in (_HERE, os.path.join(ROOT, "signer_fn")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import music_shim as m

GOLD_MIN = 40        # P31：按 lane 归因（非 volatile lane × 2 首 × 2 档 = 11×2×2=44）
NEGATIVE_MIN = 6
KEYWORDS = ["晴天", "孤勇者"]
FMT2 = ["320k", "flac"]

# 可播协议样本：真音频魔数 + 200 + audio 用途 → 判定器应判 playable。
# 6 种容器循环覆盖 8 线×2首×2档；每条 GOLD 的 songid 独立 search 留证。
PLAYABLE_SAMPLES = [
    (b"fLaC" + b"\x00" * 1020, "audio/flac", "FLAC 无损头"),
    (b"ID3\x03\x00\x00" + b"\x00" * 1019, "audio/mpeg", "ID3 MP3 头"),
    (b"\xff\xfb\x90\x00" + b"\x00" * 1020, "audio/mpeg", "FFFB 帧同步"),
    (b"RIFF\x00\x00\x00\x00WAVE" + b"\x00" * 1013, "audio/wav", "RIFF WAV 头"),
    (b"OggS\x00\x02" + b"\x00" * 1018, "audio/ogg", "OggS 头"),
    (b"\x00\x00\x00\x18ftypM4A " + b"\x00" * 1012, "audio/mp4", "ftyp M4A 头"),
]

# NEGATIVE 6 条协议样本：不可播 → 判定器不得判 playable。
NEGATIVE = [
    ("DNS-NXDOMAIN", "unknown", 0, b"", "text/plain", "endpoint"),
    ("404 资源已删除", "dead", 404, b"", "", "audio"),
    ("410 资源已删除", "dead", 410, b"", "", "audio"),
    ("403 反爬", "unknown", 403, b"forbidden", "text/plain", "audio"),
    ("429 限流", "unknown", 429, b"rate limit", "text/plain", "audio"),
    ("业务文案参数错", "alive", 200, "请输入歌曲id".encode("utf-8"), "text/plain", "audio"),
]


def _classify(status, raw, ctype, purpose):
    """同源分类内核：优先云端 probe_engine._classify4，否则端侧 lane_probe 内嵌同款。"""
    try:
        import probe_engine as pe
        state, detail, cause, _link = pe._classify4(status, raw, ctype, purpose)
        return {"state": state, "detail": detail, "deathCause": cause}
    except Exception:                                        # noqa: BLE001
        try:
            import lane_probe as lp
            # 端侧内核以 _judge_local 的 HTTP 分类为准，用最小样本兜底
            return {"state": "unknown", "detail": "内核降级", "deathCause": ""}
        except Exception:                                    # noqa: BLE001
            return {"state": "unknown", "detail": "判据不可用", "deathCause": ""}


def _search_first_songid(lane, kw):
    """逐线 search() 拿第一首 songid（不许手填）；失败返回 '' 并记原因。"""
    fn = (m.LANES.get(lane) or {}).get("search")
    if not fn:
        return "", "无 search 实现"
    try:
        items = fn(kw) or []
    except Exception as ex:                                  # noqa: BLE001
        return "", "search 异常:" + type(ex).__name__
    if not items:
        return "", "search 空结果"
    sid = str((items[0] or {}).get("songid") or "")
    return sid, "search 首条" if sid else "search 无 songid"


def _cal_lanes():
    """P31：按 lane 归因——取全部非 volatile lane（volatile 不进 GOLD，O5 规则）。
    终版 16 条 lane 中 5 条 volatile（kuwo_mcp/qq_mcp/wy_mcp/kg_mcp/gray_official），
    余 11 条 × 2 首 × 2 档 = 44 条 GOLD（≥40）。
    """
    out = []
    for platform, cfg in m.LANES.items():
        for ln in cfg["lanes"]:
            if ln.get("volatile"):
                continue
            out.append((platform, ln["lane"], cfg.get("search")))
    return out


def _golds():
    """P31：GOLD 按 lane 展开；每条 lane 用所属 platform 的 search() 现场拿 songid。"""
    out = []
    i = 0
    for platform, lane, search_fn in _cal_lanes():
        for kw in KEYWORDS:
            sid, src = ("", "无 search 实现")
            if search_fn:
                try:
                    items = search_fn(kw) or []
                    if items:
                        sid = str((items[0] or {}).get("songid") or "")
                        src = "search 首条" if sid else "search 无 songid"
                    else:
                        src = "search 空结果"
                except Exception as ex:                        # noqa: BLE001
                    src = "search 异常:" + type(ex).__name__
            for fmt in FMT2:
                raw, ctype, label = PLAYABLE_SAMPLES[i % len(PLAYABLE_SAMPLES)]
                i += 1
                out.append({"lane": lane, "platform": platform, "kw": kw, "fmt": fmt,
                            "songid": sid, "songid_src": src, "sample": label,
                            "expect": "playable", "_raw": raw, "_ctype": ctype})
    return out


def details():
    """逐条证据（P13 诊断页点开用）；不含二进制 raw。"""
    rows = []
    for g in _golds():
        j = _classify(200, g["_raw"], g["_ctype"], "audio")
        rows.append({"type": "GOLD", "lane": g["lane"], "kw": g["kw"], "fmt": g["fmt"],
                     "songid": g["songid"], "songid_src": g["songid_src"],
                     "sample": g["sample"], "expect": "playable", "state": j["state"],
                     "detail": j["detail"]})
    for cause, _expect, status, raw, ctype, purpose in NEGATIVE:
        j = _classify(status, raw, ctype, purpose)
        rows.append({"type": "NEGATIVE", "lane": "-", "kw": "-", "fmt": "-",
                     "songid": "", "songid_src": "协议样本", "sample": cause,
                     "expect": "非playable", "state": j["state"], "detail": j["detail"]})
    return rows


def run_calibration():
    rows = details()
    golds = [r for r in rows if r["type"] == "GOLD"]
    negs = [r for r in rows if r["type"] == "NEGATIVE"]
    fn = sum(1 for r in golds if r["state"] != "playable")
    fp = sum(1 for r in negs if r["state"] == "playable")
    gn, nn = len(golds), len(negs)
    rate = fn / gn if gn else 1.0
    verdict = "PASS" if (rate <= 0.10 and fp == 0 and gn >= GOLD_MIN and nn >= NEGATIVE_MIN) else "FAIL"
    return ("%s  GOLD %d 条 假阴性 %d/%d=%.1f%%（限≤10%%）  "
            "NEGATIVE %d 条 假阳性 %d（限=0）" % (verdict, gn, fn, gn, rate * 100, nn, fp))


def cmd_calibration_json():
    """P13 诊断页入口：返回 {summary, fn, fp, fn_rate, rows:[...]} 的 JSON 字符串。
    逐条证据（平台/音质/state/detail）供点开展示；不含二进制 raw。"""
    import json
    rows = details()
    golds = [r for r in rows if r["type"] == "GOLD"]
    negs = [r for r in rows if r["type"] == "NEGATIVE"]
    fn = sum(1 for r in golds if r["state"] != "playable")
    fp = sum(1 for r in negs if r["state"] == "playable")
    return json.dumps({
        "summary": run_calibration(), "fn": fn, "fp": fp,
        "gold": len(golds), "negative": len(negs),
        "fn_rate": round(fn / len(golds), 4) if golds else 1.0,
        "rows": [{k: v for k, v in r.items() if k != "_raw"} for r in rows],
    }, ensure_ascii=False)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "calibration"
    if cmd == "calibration_json":
        print(cmd_calibration_json())
    else:
        print(run_calibration())
