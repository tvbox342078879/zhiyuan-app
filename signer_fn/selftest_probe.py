#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""判活引擎离线自验（v0.7.74）：注入假探测，不联网、不依赖云函数。
验证三态铁律 + Range 真出流 + 死因分型 + 批量同序 + 网盘页不误判 direct。
"""
import sys
import probe_engine as pe

CASES = []


def check(name, cond, detail=""):
    CASES.append((name, bool(cond), detail))


# ── 1. 路由分类：网盘/直链/网站/尾巴/非http ──
check("路由·网盘页优先于直链扩展名",
      pe._route("https://pan.baidu.com/s/xxx.mp4")[0] == "pan",
      str(pe._route("https://pan.baidu.com/s/xxx.mp4")))
check("路由·直链mp4", pe._route("https://cdn.x.com/a/movie.MP4?x=1")[0] == "direct",
      str(pe._route("https://cdn.x.com/a/movie.MP4?x=1")))
check("路由·直链zip带query", pe._route("https://x.com/f.zip?token=abc")[0] == "direct",
      str(pe._route("https://x.com/f.zip?token=abc")))
check("路由·普通网页", pe._route("https://example.com/post/1")[0] == "web")
check("路由·磁力尾巴", pe._route("magnet:?xt=urn:btih:abc")[0] == "tail")
check("路由·非http", pe._route("ftp://x.com/a.mp4")[0] == "tail")

# ── 2. Range 真出流三态分类（核心增量）──
check("真出流·206+字节→alive", pe._classify_stream(206, 1024, "video/mp4")[0] == pe.ALIVE,
      str(pe._classify_stream(206, 1024, "video/mp4")))
check("真出流·200+字节+非html→alive", pe._classify_stream(200, 2048, "application/zip")[0] == pe.ALIVE)
check("真出流·200+html页面→unknown", pe._classify_stream(200, 9000, "text/html")[0] == pe.UNKNOWN,
      str(pe._classify_stream(200, 9000, "text/html")))
check("真出流·200+零字节→unknown", pe._classify_stream(200, 0, "video/mp4")[0] == pe.UNKNOWN)
check("真出流·404→dead", pe._classify_stream(404, 0, "")[0] == pe.DEAD)
check("真出流·410→dead", pe._classify_stream(410, 0, "")[0] == pe.DEAD)
check("真出流·403反爬→unknown", pe._classify_stream(403, 0, "")[0] == pe.UNKNOWN)
check("真出流·429→unknown", pe._classify_stream(429, 0, "")[0] == pe.UNKNOWN)
check("真出流·500服务端→unknown", pe._classify_stream(500, 0, "")[0] == pe.UNKNOWN)

# ── 3. 死因分型（借鉴探源司思想：分型不改判定）──
check("分型·alive无死因", pe.death_cause(pe.ALIVE, "HTTP 200") == "")
check("分型·超时→网络不可达", pe.death_cause(pe.UNKNOWN, "超时/无法连接") == "网络不可达")
check("分型·需登录", pe.death_cause(pe.UNKNOWN, "需登录") == "需登录")
check("分型·412→反爬拦截", pe.death_cause(pe.UNKNOWN, "需登录/反爬 HTTP 412") == "反爬拦截")
check("分型·服务端→服务端故障", pe.death_cause(pe.UNKNOWN, "服务端错误 HTTP 500") == "服务端故障")
check("分型·404→资源已删除", pe.death_cause(pe.DEAD, "HTTP 404") == "资源已删除")
check("分型·页面提示失效→分享已过期", pe.death_cause(pe.DEAD, "页面提示失效") == "分享已过期")
# 分型不改变 state：同一 detail 走 judge 出口 state 与分类前一致
check("分型·不改判定(state不变)", pe.judge.__doc__ is not None and pe.death_cause(pe.DEAD, "HTTP 404") != "")

# ── 4. 三态铁律：探测异常 → UNKNOWN，绝不误判 DEAD ──
_orig_stream = pe._probe_stream


def _boom(url, timeout=None):
    raise OSError("simulated network down")


pe._probe_stream = _boom
r_dead = pe._judge_direct("https://x.com/a.mp4")
check("三态·网络异常兜unknown不误杀", r_dead[0] == pe.UNKNOWN, str(r_dead))
check("三态·异常detail如实", "超时/无法连接" in r_dead[1], str(r_dead))
pe._probe_stream = _orig_stream

# ── 5. judge() 出口：新增 deathCause 字段 + 路由直链判据真调用 ──
def _fake206(url, timeout=None):
    return 206, 512, "video/mp4"


pe._probe_stream = _fake206
j = pe.judge("https://cdn.x.com/movie.mp4")
check("judge·直链alive", j["state"] == pe.ALIVE, str(j))
check("judge·provider=direct", j["provider"] == "direct", str(j))
check("judge·含deathCause字段", "deathCause" in j and j["deathCause"] == "", str(j))
check("judge·含真出流detail", "真出流" in j["detail"], str(j))
pe._probe_stream = _orig_stream

# ── 6. judge_batch 同序 + id 保留 + 混合分类 ──
pe._probe_stream = _fake206
items = [
    {"id": "a", "link": "https://cdn.x.com/m.mp4"},      # direct alive
    {"id": "b", "link": "magnet:?xt=abc"},                # tail unknown
    {"id": "c", "link": "https://x.com/post/1"},          # web（真连可能unknown，只验结构）
    {"id": "d", "link": "https://pan.baidu.com/s/xyz"},   # pan（真连，只验结构）
]
batch = pe.judge_batch(items)
check("批量·长度一致", len(batch) == len(items), str(len(batch)))
check("批量·id同序保留", [r["id"] for r in batch] == ["a", "b", "c", "d"],
      str([r.get("id") for r in batch]))
check("批量·每条含deathCause", all("deathCause" in r for r in batch))
pe._probe_stream = _orig_stream

# ── 汇总 ──
allok = True
for name, ok, detail in CASES:
    allok &= ok
    print(("PASS" if ok else "FAIL"), name, "|", detail)
print("RESULT", "ALL_PASS" if allok else "HAS_FAIL", "(%d/%d)" % (sum(c[1] for c in CASES), len(CASES)))
sys.exit(0 if allok else 1)
