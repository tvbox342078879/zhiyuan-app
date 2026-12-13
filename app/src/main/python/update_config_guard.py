# -*- coding: utf-8 -*-
"""更新链配置净化真源（INSTR-011 本轮实现 C42/C43/C44；判据由审计侧出，不自写）。

为什么是 Python 真源：审计侧行为级 harness（audit/b5b_gate.py）用 Python 真调生产函数 +
三向变异取退出码。Kotlin 侧 UpdateClient.kt 的更新链规则（自有端点 ENDPOINT / 用户确认 /
apkUrl 白名单）在本模块有可真调的同一份实现，两侧规则一致——避免「Kotlin 说安全、Python 测
另一套」的对不上（与 music_doctor 单一真源同理）。纯标准库，Chaquopy 可跑。

三条纪律（docs/方案1-iMusic音源完善与安全借鉴规划.md 第19-40行）：
  C42 更新链路只认自有 COS + 用户确认（ZL init.conf / 聆澜/星海/长青 updateUrl）
  C43 脚本内 updateUrl / SERVER_SCRIPT_CONFIG 必须剥离干净（独家服务端下发配置实锤）
  C44 第三方下发配置 apiUrl/signSalt/fingerprint 必须剥离（独家三版配置）

审计侧注入点（改坏任一处 → 真调行为变化 → 判红）：
  C42: OWN_COS_HOSTS（放宽白名单）、accept_update_source（去掉确认判断/接受第三方域名）
  C43: strip_script_config（漏剥 updateUrl 或 SERVER_SCRIPT_CONFIG）
  C44: strip_third_party_config（漏剥 apiUrl/signSalt/fingerprint）
"""
import re

# C42 自有 COS / 云函数域名（与 Kotlin UpdateClient.ENDPOINT 对齐；只认这些 + 用户确认）
OWN_COS_HOSTS = (
    "1540733190-ft53p2ehtn.ap-guangzhou.tencentscf.com",
    "cdn.zhiyuan.local",
    "cos.zhiyuan.local",
)


def _host_of(url):
    """从 URL 取 host（小写、去端口），无 URL 解析库依赖。"""
    m = re.match(r"^https?://([^/:?#]+)", str(url or ""), re.I)
    return m.group(1).lower() if m else ""


def is_own_cos(url):
    """C42：URL host 是否自有 COS/云函数域名。"""
    host = _host_of(url)
    return any(host == h or host.endswith("." + h) for h in OWN_COS_HOSTS)


def accept_update_source(url, user_confirmed):
    """C42：更新源是否被接受——必须「自有 COS」且「用户已确认」，两条同时满足。
    返回 (accepted:bool, reason:str)。去掉任一条件 → 行为变化必红。"""
    if not is_own_cos(url):
        return (False, "非自有COS域名，拒收")
    if not user_confirmed:
        return (False, "未获用户确认，拒收")
    return (True, "自有COS且用户已确认")


# C43 脚本内必须剥离的服务端下发配置键（大小写不敏感）
_SCRIPT_CONFIG_KEYS = ("updateUrl", "SERVER_SCRIPT_CONFIG")
# C44 第三方下发配置键（独家三版配置）
_THIRD_PARTY_KEYS = ("apiUrl", "signSalt", "fingerprint")


def strip_script_config(script):
    """C43：从脚本文本剥离 updateUrl / SERVER_SCRIPT_CONFIG 的赋值行（含 = 与 : 两种写法）。
    返回 (clean_script:str, removed:list[str])。漏剥任一键 → removed 缺项、clean 仍含该键 → 必红。"""
    if not isinstance(script, str):
        return ("", [])
    removed = []
    keep = []
    pats = [(k, re.compile(r"(?im)^[ \t]*(?:var|let|const)?[ \t]*%s[ \t]*[:=][^\n]*$" % re.escape(k)))
            for k in _SCRIPT_CONFIG_KEYS]
    for line in script.splitlines():
        dropped = False
        for key, pat in pats:
            if pat.match(line):
                removed.append(key)
                dropped = True
        if not dropped:
            keep.append(line)
    return ("\n".join(keep), removed)


def strip_third_party_config(obj):
    """C44：从配置 dict 剥离 apiUrl/signSalt/fingerprint 三个第三方下发键。
    返回 (clean:dict, removed:list[str])。不改入参。漏剥任一 → 必红。"""
    removed = []
    clean = {}
    for k, v in (obj or {}).items():
        if any(str(k).lower() == t.lower() for t in _THIRD_PARTY_KEYS):
            removed.append(k)
            continue
        clean[k] = v
    return (clean, removed)


def selftest():
    """最小自测（不作验收依据，供复跑）：三条正向 + 三条变异反向。"""
    out = []
    # C42
    out.append(("C42 自有COS+确认", accept_update_source(
        "https://1540733190-ft53p2ehtn.ap-guangzhou.tencentscf.com/?action=version", True)[0], True))
    out.append(("C42 第三方域名拒收", accept_update_source("https://evil.com/u.json", True)[0], False))
    out.append(("C42 未确认拒收", accept_update_source(
        "https://1540733190-ft53p2ehtn.ap-guangzhou.tencentscf.com/u.json", False)[0], False))
    # C43
    sc = 'const apiBase="https://x"\nupdateUrl = "https://evil/u.json"\nSERVER_SCRIPT_CONFIG={a:1}\nplay()'
    clean, removed = strip_script_config(sc)
    out.append(("C43 剥updateUrl", "updateUrl" in removed and "updateUrl" not in clean, True))
    out.append(("C43 剥SERVER_SCRIPT_CONFIG", "SERVER_SCRIPT_CONFIG" in removed, True))
    # C44
    cfg = {"apiUrl": "https://evil", "signSalt": "abc", "fingerprint": "fp", "version": "1.0"}
    ccfg, rm = strip_third_party_config(cfg)
    out.append(("C44 剥三键", set(rm) == {"apiUrl", "signSalt", "fingerprint"} and "version" in ccfg, True))
    return out


if __name__ == "__main__":
    for name, got, want in selftest():
        print("%-28s %s" % (name, "OK" if got == want else "FAIL(got=%s want=%s)" % (got, want)))
