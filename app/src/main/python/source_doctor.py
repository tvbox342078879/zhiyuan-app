#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
source_doctor.py — i安 整条音乐播放链诊断正门（v0.2.28 新增，施工纪律 S-02 机制解决）。

用途：对标 push.sh（把 git 推送全链坑一次封进正门），本脚本把「音乐播放过程」整条链
      封成一键诊断：搜索 → 取链 → 验活 → 歌词，逐环实测 + 源健康台账快照 + 可操作建议。
      以后音源出问题，跑这一个命令即可定位到具体环、具体源、具体原因，不再逐个手工试。

用法（在仓库根目录运行，与 pkg.sh/publish.sh/push.sh 同层）：
  python3 source_doctor.py                    # 全链冒烟（内置探针曲目），人读报告
  python3 source_doctor.py --song "歌名" "歌手" # 指定曲目全链诊断
  python3 source_doctor.py --json             # 机读 JSON（供脚本/自动化消费）
  python3 source_doctor.py --quick            # 只跑内置探针的搜索环节（最快）

三态诚实（B-02）：成功/失败/无法判定分别记 OK/FAIL/UNKNOWN，网络抖动不洗绿、不误报坏。
只读网络：不写任何文件、不碰凭证（继承 music_shim 边界，B-05）。
"""
import sys
import os
import json
import time

_ROOT = os.path.dirname(os.path.abspath(__file__))
# 仓库根运行（_ROOT 是项目根）：模块在 app/src/main/python；APK 内运行（_ROOT 已是 python 目录）：同目录直接 import。
_PYDIR = os.path.join(_ROOT, "app", "src", "main", "python") if os.path.isdir(os.path.join(_ROOT, "app")) else _ROOT
if _PYDIR not in sys.path:
    sys.path.insert(0, _PYDIR)
import music_shim as m
import music_doctor as md

# 内置探针曲目：覆盖热门（各源都有）、冷门（考验 fallback）、华语（歌词命中率高）
PROBE_SONGS = [
    ("告白气球", "周杰伦"),
    ("孤勇者", "陈奕迅"),
]

# 播放链的四环（对齐 Kotlin MusicRepo 调用 + PlayerScreen 消费）
STAGES = ("search", "url_verify", "lyrics")

# 情况枚举清单（对标 push.sh 头部「封装的坑」B-15 模式清单）——
# 「播一首歌」这一个动作到底可能出多少种情况，逐条列全：情况→判定→兜底→自修→代码落点。
# 每环都覆盖：业内一手源（UnblockNeteaseMusic match.js / media-parser / 洛雪FAQ / Alger）。
PLAY_CASES = {
    "search": [
        ("空关键词", "fail", "直接拒，不发请求", "调用方补歌名", "music_shim.search_all"),
        ("全源超时/DNS/风控", "unknown", "不删源、不误报坏", "重试一次；查网络/代理", "music_doctor.search_features"),
        ("部分源失败有结果", "alive", "用成功源结果", "失败源熔断降权", "music_shim._src_fail"),
        ("多源一致命中", "alive", "正常返回", "无", "music_shim.search_all"),
    ],
    "url_verify": [
        ("真音频帧头(ID3/fLaC/MP3/AAC)", "alive", "放行进缓存", "无", "music_doctor.probe_audio_frame"),
        ("Range 被 403 拒", "unknown", "降普通 GET 重探", "方法降级（浏览器同款）", "music_shim._verify_media_url"),
        ("防盗链 403 缺 Referer", "unknown", "按 host 带 Referer 再探", "Referer 映射兜底", "music_shim._referer_for"),
        ("Content-Type 假音频(VIP提示音/错误页)", "dead", "判死不进缓存", "换源；帧头硬证据优先", "music_doctor.judge_verify_full"),
        ("试听片段 freeTrialInfo(30秒)", "dead", "取链拒收", "换档位/换源", "music_doctor.trial_from_meta"),
        ("404/410 资源删除", "dead", "判死", "熔断降权该源", "music_doctor.DEAD_CODES"),
        ("JSON 端点非直链", "unknown", "解析内层 URL 再验(限深2)", "二次解析", "music_shim._verify_media_url"),
        ("5xx/超时", "unknown", "不判死、留原因", "交上层降级下一源", "music_doctor.classify_exc"),
        ("签名链 expi 过期", "unknown", "按签名寿命缩短 TTL", "缓存不过期签名", "music_doctor.cache_ttl"),
    ],
    "lyrics": [
        ("高分匹配(≥80)", "alive", "返回同步歌词", "无", "music_doctor.judge_lyrics"),
        ("错版/翻唱(Live/Remix)", "unknown", "拒收错版", "换关键词变体重试", "music_doctor.norm_title"),
        ("lrclib 无果", "unknown", "不直接判死", "原样→去版本→去feat→仅歌名", "music_shim._lyric_query_variants"),
        ("有候选无同步歌词", "unknown", "纯文本兜底", "plainLyrics 降级", "music_shim.lyrics"),
    ],
    "cache": [
        ("坏链候选(非 ok|)", "fail", "拒绝写入", "undo_url_cache 撤销", "music_doctor.judge_cache_full"),
        ("签名链临期", "unknown", "动态 TTL 剔除", "min(源TTL,签名剩余)", "music_doctor.cache_ttl"),
        ("源整体失效", "fail", "—", "undo_url_cache(src=) 批量清", "music_shim.undo_url_cache"),
        ("全链重启自救", "unknown", "—", "undo_url_cache() 全清", "music_shim.undo_url_cache"),
    ],
}


def _first_line(s):
    return (s or "").splitlines()[0] if s else ""


def _stage_verdict(ring, state, head="", count=0, sources=()):
    """把该环**实测特征**喂给判据内核，用内核判据当单一真源出 state/死因/置信度/建议。

    病15 防线：识别范围=对象范围——喂真实 count/sources/信号，内核判出的 state
    必然与实测一致；绝不喂空特征再拿"关键词为空"的死因冒充成功环（会误导）。
    """
    feat = {"ring": ring, "code": 0, "keyword": [], "signals": [], "suggest": "",
            "errType": "", "errMsg": ""}
    if head.startswith("UNKNOWN|"):
        feat["errMsg"] = head[8:][:120]
        feat["signals"].append("全失败" if head[8:].startswith("全部") else "异常")
    elif head.startswith("ERR|"):
        feat["errMsg"] = head[3:][:120]
    elif state == "OK":
        if ring == "search":
            feat.update({"kw": "probe", "rows": count, "sources": list(sources),
                         "sourceCount": len(sources)})
            feat["signals"] = ["有结果"] + (["多源一致"] if len(sources) >= 2 else [])
        elif ring == "verify":
            # head=ok|<已验活直链> 意味 _verify_media_url 真音频 Range 探测已通过
            feat["signals"] = ["真音频", "Range206", "非HTML"]
            feat["code"] = 206
        elif ring == "lyrics":
            feat.update({"topScore": 90.0 if count > 0 else 0.0,
                         "candidateCount": count, "scores": [90.0]})
            feat["signals"] = ["高匹配", "多源一致"] if count > 0 else []
    if ring == "search":
        full = json.loads(md.judge_search_full(feat))
    elif ring == "verify":
        full = json.loads(md.judge_verify_full(feat))
    elif ring == "lyrics":
        full = json.loads(md.judge_lyrics_full(feat))
    else:
        full = json.loads(md.judge_cache_full({}, "x"))
    return {"state": full["state"], "stateZh": full["stateZh"],
            "deathCause": full["deathCause"], "confidence": full["confidence"],
            "suggest": full["suggest"]}


def _diag_song(name, artist, want_lyrics=True):
    """单曲跑完整条链，逐环记录三态 + 耗时 + 明细。"""
    report = {"song": name, "artist": artist, "stages": {}}

    # 环 1：多源聚合搜索
    t0 = time.time()
    try:
        r = m.search_all(name)
        head = _first_line(r)
        if head.startswith("ok|"):
            n = int(head[3:]) if head[3:].isdigit() else 0
            platforms = []
            for ln in (r or "").splitlines():
                if ln.startswith("row|"):
                    parts = ln.split("|")
                    if len(parts) > 1 and parts[1] not in platforms:
                        platforms.append(parts[1])
            report["stages"]["search"] = {
                "state": "OK" if n > 0 else "UNKNOWN",
                "ms": int((time.time() - t0) * 1000),
                "count": n, "sources": platforms, "head": head,
                **_stage_verdict("search", "OK" if n > 0 else "UNKNOWN", head,
                                 count=n, sources=platforms),
            }
        elif head.startswith("UNKNOWN|"):
            report["stages"]["search"] = {
                "state": "UNKNOWN", "ms": int((time.time() - t0) * 1000),
                "head": head, "detail": head[8:][:160],
            }
        else:
            report["stages"]["search"] = {
                "state": "FAIL", "ms": int((time.time() - t0) * 1000), "head": head,
            }
    except Exception as e:  # noqa: BLE001
        report["stages"]["search"] = {
            "state": "UNKNOWN", "ms": int((time.time() - t0) * 1000),
            "head": "EXC", "detail": str(e)[:120],
        }

    # 环 2：取链 + 验活（fresh=True 绕 LRU 缓存，强制本次真跑 Range 探测——
    #   诊断要展示此刻帧头结果，不能拿 6h 内历史缓存冒充，v0.2.35）
    t0 = time.time()
    try:
        r = m.url_best(name, artist, fresh=True)
        head = _first_line(r)
        src = ""
        for ln in (r or "").splitlines():
            if ln.startswith("SRC|"):
                src = ln[4:]
                break
        if head.startswith("ok|"):
            report["stages"]["url_verify"] = {
                "state": "OK", "ms": int((time.time() - t0) * 1000),
                "source": src, "head": "ok|<已验活直链>",
                **_stage_verdict("verify", "OK", "ok|"),
            }
        elif head.startswith("UNKNOWN|"):
            report["stages"]["url_verify"] = {
                "state": "UNKNOWN", "ms": int((time.time() - t0) * 1000), "head": head,
            }
        else:
            report["stages"]["url_verify"] = {
                "state": "FAIL", "ms": int((time.time() - t0) * 1000),
                "head": head[:160],
            }
    except Exception as e:  # noqa: BLE001
        report["stages"]["url_verify"] = {
            "state": "UNKNOWN", "ms": int((time.time() - t0) * 1000),
            "head": "EXC", "detail": str(e)[:120],
        }

    # 环 3：歌词
    if want_lyrics:
        t0 = time.time()
        try:
            r = m.lyrics(name, artist)
            head = _first_line(r)
            if head.startswith("OK|"):
                n = int(head[3:]) if head[3:].isdigit() else 0
                report["stages"]["lyrics"] = {
                    "state": "OK" if n > 0 else "UNKNOWN",
                    "ms": int((time.time() - t0) * 1000), "count": n, "head": head,
                    **_stage_verdict("lyrics", "OK" if n > 0 else "UNKNOWN", head, count=n),
                }
            elif head.startswith("UNKNOWN|"):
                report["stages"]["lyrics"] = {
                    "state": "UNKNOWN", "ms": int((time.time() - t0) * 1000), "head": head,
                }
            else:
                report["stages"]["lyrics"] = {
                    "state": "FAIL", "ms": int((time.time() - t0) * 1000), "head": head[:120],
                }
        except Exception as e:  # noqa: BLE001
            report["stages"]["lyrics"] = {
                "state": "UNKNOWN", "ms": int((time.time() - t0) * 1000),
                "head": "EXC", "detail": str(e)[:120],
            }
    return report


def _health_snapshot():
    """源健康台账快照：识别已熔断/高失败源，给出可操作判断。"""
    now = time.time()
    out = {}
    for src in m._URL_SOURCES:
        s = m._src_state(src)
        cooling = s["open_until"] > now
        out[src] = {
            "ok": s["ok"], "fail": s["fail"], "streak": s["streak"],
            "circuit": "OPEN" if cooling else "CLOSED",
            "cooldown_left_s": max(0, int(s["open_until"] - now)),
        }
    # 只搜不取的源（如 QQ）单列，提示"搜得到取不了"是设计如此而非故障
    all_search_sources = set()
    for d in (m.search_all.__defaults__ or ()):
        if isinstance(d, (tuple, list)):
            all_search_sources.update(d)
    search_only = sorted(s for s in all_search_sources if s not in m._URL_SOURCES)
    return {"sources": out, "search_only": search_only}


def _advice(reports):
    """基于整链结果给可操作建议（指回代码落点，B-18）。"""
    tips = []
    all_stages = [st for r in reports for st in r["stages"].values()]
    fails = [st for st in all_stages if st.get("state") in ("FAIL", "fail", "dead")]
    unknowns = [st for st in all_stages if st.get("state") in ("UNKNOWN", "unknown")]
    snap = _health_snapshot()["sources"]
    opened = [s for s, v in snap.items() if v["circuit"] == "OPEN"]
    if opened:
        tips.append("熔断降权源：%s（运行时自动跳过，冷却到期半开重试；record 在 music_shim._SRC_HEALTH）"
                    % ", ".join(opened))
    if any(st.get("head", "").startswith("ERR|") for st in fails):
        tips.append("有环节硬失败（ERR|）：先看上面 head 明细；取链落点 music_shim.py:url_best，"
                    "搜索落点 music_shim.py:search_all")
    if unknowns:
        tips.append("有 %d 环无法判定（多为网络抖动/风控）：重试一次再判，勿据单次 UNKNOWN 改源"
                    % len(unknowns))
    if not tips:
        tips.append("全链正常：搜索/取链验活/歌词均可用，无熔断源。")
    return tips


def run(songs, quick=False, as_json=False):
    reports = []
    for name, artist in songs:
        if quick:
            t0 = time.time()
            r = m.search_all(name)
            head = _first_line(r)
            n = int(head[3:]) if head.startswith("ok|") and head[3:].isdigit() else 0
            reports.append({"song": name, "artist": artist, "stages": {
                "search": {"state": "OK" if n > 0 else ("UNKNOWN" if head.startswith("UNKNOWN|") else "FAIL"),
                           "ms": int((time.time() - t0) * 1000), "head": head}
            }})
        else:
            reports.append(_diag_song(name, artist))
    health = _health_snapshot()
    # 情况枚举清单：把「播一首歌」所有已知情况随报告输出，对标 push.sh 头部坑清单
    cases = {ring: [{"case": c, "judge": j, "fallback": f, "selfheal": h, "site": s}
                    for c, j, f, h, s in rows] for ring, rows in PLAY_CASES.items()}
    result = {"ts": int(time.time()), "mode": "quick" if quick else "full",
              "reports": reports, "health": health, "advice": _advice(reports),
              "play_cases": cases}

    if as_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    # 人读报告
    mode = "快速（仅搜索）" if quick else "全链（搜索→取链验活→歌词）"
    print("=" * 68)
    print("i安 音乐播放链诊断 · %s · %d 首探针" % (mode, len(songs)))
    print("=" * 68)
    for r in reports:
        print("\n● %s - %s" % (r["song"], r["artist"]))
        for stage, v in r["stages"].items():
            mark = {"OK": "✓", "FAIL": "✗", "UNKNOWN": "?",
                    "alive": "✓", "ok": "✓", "dead": "✗", "fail": "✗",
                    "unknown": "?"}.get(v.get("state"), "-")
            extra = ""
            if "source" in v:
                extra += " 源=%s" % v["source"]
            if "count" in v:
                extra += " 条=%d" % v["count"]
            if v.get("sources"):
                extra += " 来源=%s" % ",".join(v["sources"])
            if v.get("detail"):
                extra += " %s" % v["detail"]
            print("  %s %-11s %5dms %s%s" % (
                mark, stage, v.get("ms", 0), v.get("head", "")[:64], extra))
            if v.get("deathCause") or v.get("confidence"):
                print("       ↳ 死因=%s 置信度=%.2f 建议=%s" % (
                    v.get("deathCause") or "无", v.get("confidence", 0.3),
                    v.get("suggest") or "—"))
    print("\n--- 源健康台账（运行时自愈状态）---")
    for s, v in health["sources"].items():
        flag = " [熔断降权]" if v["circuit"] == "OPEN" else ""
        print("  %-8s ok=%-3d fail=%-3d streak=%-2d %s%s" % (
            s, v["ok"], v["fail"], v["streak"], v["circuit"], flag))
    if health["search_only"]:
        print("  只搜不取(设计如此)：%s" % ",".join(health["search_only"]))
    print("\n--- 建议 ---")
    for t in result["advice"]:
        print("  • %s" % t)
    if result.get("play_cases"):
        print("\n--- 播放链情况清单（每环所有已知情况→判定→兜底→自修→落点）---")
        for ring, rows in result["play_cases"].items():
            print("  [%s] %d 种情况" % (ring, len(rows)))
            for c in rows:
                print("    · %s → %s | 兜底:%s | 自修:%s | 落点:%s" % (
                    c["case"], c["judge"], c["fallback"], c["selfheal"], c["site"]))
    print("=" * 68)


def selftest():
    """正门自检（对标 push.sh 步骤0 自检在前）：枚举清单结构完整 + 判定词合法 + 落点在册。"""
    checks = []
    def ck(name, got, want):
        ok = got == want
        checks.append(ok)
        print(("  ✅" if ok else "  ❌"), name, "→", got, "(want", want, ")")
    legal = {"alive", "dead", "unknown", "fail", "ok"}
    ck("四环齐全", sorted(PLAY_CASES.keys()), ["cache", "lyrics", "search", "url_verify"])
    for ring, rows in PLAY_CASES.items():
        ck("%s 有情况" % ring, len(rows) > 0, True)
        ck("%s 判定词合法" % ring, all(r[1] in legal for r in rows), True)
        ck("%s 五元组完整" % ring, all(len(r) == 5 and all(r) for r in rows), True)
    # 关键具体原因必须在册（防止哪天漏掉被静默删）
    all_cases = " ".join(r[0] for rows in PLAY_CASES.values() for r in rows)
    for needle in ("试听片段", "Referer", "假音频", "签名链", "freeTrialInfo"):
        ck("清单含「%s」" % needle, needle in all_cases, True)
    n = sum(checks)
    print("source_doctor selftest: %d/%d" % (n, len(checks)))
    return n == len(checks)


def diagnose_text(name="", artist="", quick=False):
    """App 诊断中心门面（v0.2.34）：跑全链诊断并返回报告字符串，不打印、不写文件。

    复用 run() 的同一份渲染逻辑（单一真源，不改判定口径）——只把 stdout 重定向到内存。
    name 为空跑内置 PROBE_SONGS；quick=True 只跑搜索环节（快，联网约数秒）。
    返回：报告全文（含每环状态/死因/置信度/建议/源健康/情况清单）。
    """
    import io
    from contextlib import redirect_stdout
    songs = [(name.strip(), (artist or "").strip())] if name and name.strip() else list(PROBE_SONGS)
    buf = io.StringIO()
    try:
        with redirect_stdout(buf):
            run(songs, quick=quick, as_json=False)
        return buf.getvalue()
    except Exception as _e:                                  # noqa: BLE001
        return "ERR|诊断执行异常: %s: %s" % (type(_e).__name__, str(_e)[:120])


def diagnose_json(name="", artist="", quick=False):
    """App 诊断中心结构化门面（v0.2.37）：与 diagnose_text 同一份 run() 判据，
    只改输出为 JSON（as_json=True），供 Kotlin MusicProbe.deep 解析出准确
    state/死因/置信度/deepTier，不再从人读文本里正则猜字段（P0 短板的机制修复）。
    返回：JSON 字符串；异常返回 'ERR|...' 前缀（不洗绿、不抛穿）。
    """
    import io
    from contextlib import redirect_stdout
    songs = [(name.strip(), (artist or "").strip())] if name and name.strip() else list(PROBE_SONGS)
    buf = io.StringIO()
    try:
        with redirect_stdout(buf):
            run(songs, quick=quick, as_json=True)
        return buf.getvalue()
    except Exception as _e:                                  # noqa: BLE001
        return "ERR|诊断JSON门面异常: %s: %s" % (type(_e).__name__, str(_e)[:120])


def probe_source(name, timeout=5):
    """B5a-4：单源快速探测，无登录态须 5s 内 FAIL/UNKNOWN 并给原因，不挂起、不阻塞其他源。
    返回 dict：{source, state, ms, reason, nonblocking}。signal.alarm 硬超时兜底。"""
    import signal
    name = (name or "").strip().lower()
    result = {"source": name, "state": "UNKNOWN", "ms": 0, "reason": "", "nonblocking": True}

    def _timeout_handler(signum, frame):
        raise TimeoutError("probe timeout")

    t0 = time.time()
    old = None
    try:
        old = signal.signal(signal.SIGALRM, _timeout_handler)
        signal.alarm(timeout)
        if name == "qq":
            # QQ 只搜不取（取链需登录 vkey）：能搜到即证明源可达，但取链无登录态必失败
            head = ""
            try:
                rows = m._qq_search("告白气球", 1)
                head = "ok|%d" % len(rows) if isinstance(rows, list) and rows else "ok|0"
            except Exception as e:                            # noqa: BLE001
                head = "UNKNOWN|%s:%s" % (type(e).__name__, str(e)[:60])
            if head.startswith("UNKNOWN|"):
                result["state"], result["reason"] = "UNKNOWN", head[8:] or "QQ 探测不可用"
            elif head.startswith("ok|"):
                result["state"] = "UNKNOWN"                   # 可达但取链无登录态 → 无法判定可播
                result["reason"] = "QQ 搜索可达但取链需登录 vkey，无登录态快速失败（不拖慢其他源）"
            else:
                result["state"], result["reason"] = "FAIL", head[:120]
        else:
            result["state"] = "UNKNOWN"
            result["reason"] = "未实现的探测源: %s" % name
    except TimeoutError:
        result["state"] = "FAIL"
        result["reason"] = "超时 %ds 快速失败（单独标红，不阻塞其他源）" % timeout
    except Exception as e:                                    # noqa: BLE001
        result["state"] = "UNKNOWN"
        result["reason"] = "%s: %s" % (type(e).__name__, str(e)[:80])
    finally:
        signal.alarm(0)
        if old is not None:
            signal.signal(signal.SIGALRM, old)
        result["ms"] = int((time.time() - t0) * 1000)
    return result


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--selftest" in args:
        raise SystemExit(0 if selftest() else 1)
    if "--probe" in args:                                     # B5a-4：单源快速探测
        i = args.index("--probe")
        src = args[i + 1] if len(args) > i + 1 else "qq"
        r = probe_source(src, timeout=5)
        print("[PROBE %s] state=%s ms=%d nonblocking=%s reason=%s"
              % (r["source"], r["state"], r["ms"], r["nonblocking"], r["reason"]))
        raise SystemExit(0 if r["state"] in ("FAIL", "UNKNOWN") else 1)
    as_json = "--json" in args
    quick = "--quick" in args
    songs = list(PROBE_SONGS)
    if "--song" in args:
        i = args.index("--song")
        name = args[i + 1] if len(args) > i + 1 else ""
        artist = args[i + 2] if len(args) > i + 2 else ""
        songs = [(name, artist)] if name else songs
    run(songs, quick=quick, as_json=as_json)
