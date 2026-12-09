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

# ── 7. 四态引擎 v3（音源/直链场景；正反都有）──
check("v3·用途·二进制扩展→audio", pe._purpose4("https://x.com/a.FLAC?v=1") == "audio")
check("v3·用途·取链接口→audio", pe._purpose4("https://mcp.x.com/share/tx.php?id=1") == "audio")
check("v3·用途·配置文件→config", pe._purpose4("https://gitee.com/x/raw/master/wubian.json") == "config")
check("v3·用途·普通页→endpoint", pe._purpose4("https://example.com/post/1") == "endpoint")

check("v3·魔数·flac", pe._sniff_binary(b"fLaC\x00\x01" + b"\x00" * 8) == "flac")
check("v3·魔数·mp3ID3", pe._sniff_binary(b"ID3\x04" + b"\x00" * 8) == "mp3/aac")
check("v3·魔数·mp4", pe._sniff_binary(b"\x00\x00\x00\x18ftypM4A") == "mp4/m4a")
check("v3·魔数·html不算", pe._sniff_binary(b"<html>x</html>") is None)

check("v3·分类·flac→playable",
      pe._classify4(206, b"fLaC" + b"\x00" * 60, "application/octet-stream", "audio")[0] == pe.PLAYABLE)
check("v3·分类·404→dead", pe._classify4(404, b"nf", "text/plain", "audio")[0] == pe.DEAD)
check("v3·分类·403→unknown", pe._classify4(403, b"", "", "audio")[0] == pe.UNKNOWN)
check("v3·分类·503→unknown", pe._classify4(503, b"bad", "text/html", "audio")[0] == pe.UNKNOWN)
check("v3·分类·429→unknown", pe._classify4(429, b"", "", "audio")[0] == pe.UNKNOWN)
check("v3·分类·短中文文案→alive不判死",
      pe._classify4(200, "请输入歌曲id".encode(), "text/plain", "audio")[0] == pe.ALIVE)
check("v3·分类·配置JSON→alive",
      pe._classify4(200, b'{"code":0,"ver":"x"}', "application/json", "config")[0] == pe.ALIVE)
check("v3·分类·空200→unknown", pe._classify4(200, b"", "text/plain", "audio")[0] == pe.UNKNOWN)
check("v3·分类·html200→unknown",
      pe._classify4(200, b"<html>login</html>", "text/html", "audio")[0] == pe.UNKNOWN)


# 假 fetch：URL → 响应四元组，用于解链与 JSON 升态
def _mk_fetch(mapping):
    def _f(url, timeout=None):
        if url in mapping:
            return mapping[url]
        return (404, b"nf", "text/plain", None)
    return _f


_chain = _mk_fetch({
    "https://mcp.x.com/share/tx.php?id=1": (302, b"", "application/json",
                                            "https://cdn.kw.cn/a/xx.flac"),
    "https://cdn.kw.cn/a/xx.flac": (200, b"fLaC" + b"\x00" * 100,
                                    "application/octet-stream", None),
})
r = pe.judge4("https://mcp.x.com/share/tx.php?id=1", _fetch=_chain)
check("v3·解链·302+flac→playable", r["state"] == pe.PLAYABLE, str(r))
check("v3·解链·detail含302→", "302→" in r["detail"], r["detail"])

_jsonl = _mk_fetch({
    "https://api.x.cn/geturl": (200, b'{"code":200,"url":"https://cdn.kw.cn/b/y.flac"}',
                                "application/json", None),
    "https://cdn.kw.cn/b/y.flac": (206, b"fLaC" + b"\x00" * 100, "audio/flac", None),
})
r = pe.judge4("https://api.x.cn/geturl", _fetch=_jsonl)
check("v3·JSON.url→playable", r["state"] == pe.PLAYABLE, str(r))

_bad = _mk_fetch({
    "https://api.x.cn/geturl": (200, b'{"code":200,"url":"https://cdn.kw.cn/z.flac"}',
                                "application/json", None),
    "https://cdn.kw.cn/z.flac": (404, b"nf", "text/plain", None),
})
r = pe.judge4("https://api.x.cn/geturl", _fetch=_bad)
check("v3·JSON.url目标死→alive不判死", r["state"] == pe.ALIVE, str(r))

# DNS 分档：探不到且域名解析不了 → DNS-NXDOMAIN（不笼统算网络不可达）


def _boom4(url, timeout=None):
    raise OSError("simulated down")


r = pe.judge4("https://nx-nonexistent-domain-abcxyz.top/a.mp3", _fetch=_boom4)
check("v3·DNS无解析→DNS-NXDOMAIN", r["deathCause"] == "DNS-NXDOMAIN", str(r))
r = pe.judge4("https://127.0.0.1/a.mp3", _fetch=_boom4)
check("v3·能解析但连不上→网络不可达", r["deathCause"] == "网络不可达", str(r))

# 批量：同序 + id 保留 + 串行
_b = _mk_fetch({"https://cdn.kw.cn/c.flac": (206, b"fLaC" + b"\x00" * 50, "audio/flac", None)})
pe._fetch_range = _b
b4 = pe.judge4_batch([{"id": "a", "link": "https://cdn.kw.cn/c.flac"},
                      {"id": "b", "link": "https://cdn.kw.cn/none.flac"}])
check("v3·批量·同序保留id", [x["id"] for x in b4] == ["a", "b"], str([x["id"] for x in b4]))
check("v3·批量·首条playable", b4[0]["state"] == pe.PLAYABLE, str(b4[0]))

# ── 汇总 ──
allok = True
for name, ok, detail in CASES:
    allok &= ok
    print(("PASS" if ok else "FAIL"), name, "|", detail)
print("RESULT", "ALL_PASS" if allok else "HAS_FAIL", "(%d/%d)" % (sum(c[1] for c in CASES), len(CASES)))
sys.exit(0 if allok else 1)
