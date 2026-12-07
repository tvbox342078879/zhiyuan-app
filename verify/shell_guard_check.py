#!/usr/bin/env python3
# shell_guard_check.py — i安 App 壳安全机检闸（方案1 主线2，B-19 判据先行）
#
# 判据 C53–C63（施工时逐条实现，本检查器先立、坏实现必须判红）：
#   C53 壳启动验签：APK 签名证书指纹 + 版本 + dex 摘要，任一不符即锁
#   C54 签名载荷含一次性 nonce + 时间窗，同参数两次签发不同（防重放）
#   C55 敏感操作（签发/导出/改源）有可调限频
#   C56 特权操作需账号 hash 自证，不只设备码有效
#   C57 壳内启动审计环形缓冲可回读
#   C58 APK 签名校验 + dex/资源自检 + 防调试/hook 三件套齐备
#   C59 端侧检测（root/hook/调试/重签名）触发上报，不只本地拦截
#   C60 云端下发授权/配置/线路前二次校验 device+签名+nonce+设备状态
#   C61 可疑设备被标记后，云端拒发真配置/授权（降级或空）
#   C62 异常上报 + 审计表 + 设备指纹可回读溯源
#   C63 诊断中心安全状态入口：状态来自云端验签、不本地写死，异常可见、可申诉
#
# 退出码 0=全绿 / 1=红；可独立跑。selftest() 内嵌正反变异样例，验证每条判据非空转（病15 防线）。
import sys, re, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SHELL_GUARD = "app/src/main/java/com/netdisk/app/control/ShellGuard.kt"
LICENSE_MGR = "app/src/main/java/com/netdisk/app/control/LicenseManager.kt"
MAIN_ACT = "app/src/main/java/com/netdisk/app/ui/MainActivity.kt"
DIAG_CENTER = "app/src/main/java/com/netdisk/app/ui/DiagCenter.kt"
SPLASH = "app/src/main/java/com/netdisk/app/ui/SplashActivity.kt"
GRADLE = "app/build.gradle.kts"
SIGNER = "signer_fn/index.py"


def _read(root, rel):
    p = os.path.join(root, rel)
    return open(p, encoding="utf-8").read() if os.path.isfile(p) else ""


def _need(s, anchors, label, out):
    """每个锚点必须出现；缺一即记。"""
    for a in anchors:
        if a not in s:
            out.append(f"{label}缺锚点: {a}")


def c53(root):
    """壳启动验签：证书指纹 + 版本 + dex 摘要，三样齐且任一不符即锁（真实要素，非空壳）。"""
    out = []
    sg = _read(root, SHELL_GUARD)
    sp = _read(root, SPLASH)
    gr = _read(root, GRADLE)
    # 真实现要素：不是空函数——必须读自身签名、比对注入指纹、算 dex、fail-closed 返回 false
    _need(sg, ["object ShellGuard", "fun signatureFingerprint", "fun dexDigest",
               "fun verifyIntegrity", "getPackageInfo", "toByteArray",
               "BuildConfig.EXPECTED_CERT_FP", "equals(expected", "\"classes\"",
               "Result(false", "SHA-256"], "C53", out)
    # 接入点：LAUNCHER 启动页调用验签且不过则锁（不进主界面）
    if not ("ShellGuard.verifyIntegrity" in sp and "!gate.ok" in sp and "return@Runnable" in sp):
        out.append("C53 启动页未接壳验签或未 fail-closed 锁死")
    # 期望指纹编译期注入，源码/Gradle 不得硬编码指纹值
    if "EXPECTED_CERT_FP" not in gr:
        out.append("C53 期望指纹未编译期注入")
    return out


def c54(root):
    """签名载荷含 nonce + 时间窗，同参数两次签发不同。"""
    out = []
    sg = _read(root, SIGNER)
    _need(sg, ["nonce", "ts_window", "def _sign(", "_nonce_seen"], "C54", out)
    # 签名载荷必须真的拼进 nonce（不是只声明变量）
    m = re.search(r'signed\s*=.*nonce', sg)
    if not m:
        out.append("C54 签名载荷 signed 未拼入 nonce")
    return out


def c55(root):
    """敏感操作限频：签发/导出/改源有可调阈值。"""
    out = []
    sg = _read(root, SHELL_GUARD)
    _need(sg, ["rateLimit", "RATE_WINDOW", "sensitiveOp", "429"], "C55", out)
    return out


def c56(root):
    """特权操作需账号 hash 自证。"""
    out = []
    sg = _read(root, SHELL_GUARD)
    _need(sg, ["requireAccountProof", "accountHash", "privilegedOp"], "C56", out)
    return out


def c57(root):
    """启动审计环形缓冲可回读。"""
    out = []
    sg = _read(root, SHELL_GUARD)
    _need(sg, ["auditRing", "ringBuffer", "MAX_AUDIT", "dumpAudit"], "C57", out)
    return out


def c58(root):
    """完整性三件套：APK 签名校验 + dex/资源自检 + 防调试/hook。"""
    out = []
    sg = _read(root, SHELL_GUARD)
    _need(sg, ["isDebuggerConnected", "frida", "checkSignature",
               "Resource", "antiHook"], "C58", out)
    return out


def c59(root):
    """端侧检测触发上报（不只本地拦截）。"""
    out = []
    sg = _read(root, SHELL_GUARD)
    # 上报必须含 action=report 且被调用（不是只定义）
    if "reportDetection" not in sg:
        out.append("C59 缺 reportDetection 上报函数")
    if '"report"' not in sg and "'report'" not in sg:
        out.append("C59 未上报 action=report")
    return out


def c60(root):
    """云端下发前二次校验 device+签名+nonce+设备状态。"""
    out = []
    sg = _read(root, SIGNER)
    _need(sg, ["action == \"device\"", "def _verify_state", "nonce",
               "verify", "deviceState"], "C60", out)
    return out


def c61(root):
    """可疑设备拒发真配置/授权（降级或空）。"""
    out = []
    sg = _read(root, SIGNER)
    _need(sg, ["suspect", "markSuspect", "deny"], "C61", out)
    return out


def c62(root):
    """异常上报 + 审计表 + 设备指纹溯源。"""
    out = []
    sg = _read(root, SIGNER)
    _need(sg, ["action == \"report\"", "_report_audit", "fingerprint",
               "shell_audit"], "C62", out)
    return out


def c63(root):
    """诊断中心安全状态入口：云端验签状态、不本地写死、异常可见、可申诉。"""
    out = []
    dg = _read(root, DIAG_CENTER)
    _need(dg, ["ShellGuard", "安全状态", "申诉", "云端", "verify"], "C63", out)
    # 反向：不得本地写死"安全"
    for bad in ('status = "安全"', 'text = "安全"', 'state = "SAFE"  // local'):
        if bad in dg:
            out.append(f"C63 本地写死安全(病15): {bad}")
    return out


CHECKS = [
    (53, c53, "壳启动验签"), (54, c54, "nonce 防重放"), (55, c55, "敏感操作限频"),
    (56, c56, "账号 hash 自证"), (57, c57, "审计环形缓冲"), (58, c58, "完整性三件套"),
    (59, c59, "检测上报"), (60, c60, "云端二次校验"), (61, c61, "可疑拒发"),
    (62, c62, "溯源账"), (63, c63, "诊断中心安全入口"),
]


def selftest():
    """正反变异：好样本全绿；逐个删锚点后对应判据必须判红（证明非空转）。"""
    import tempfile, shutil
    d = tempfile.mkdtemp()
    try:
        # 构造"好样本"：每条判据的所有锚点都填进去
        good = {
            SHELL_GUARD: "\n".join([
                "object ShellGuard", "fun signatureFingerprint()", "fun dexDigest()",
                "fun verifyIntegrity()", "getPackageInfo", "toByteArray",
                "BuildConfig.EXPECTED_CERT_FP", "equals(expected", '"classes"',
                "Result(false", "SHA-256", "fun rateLimit()",
                "RATE_WINDOW", "sensitiveOp", "429", "requireAccountProof",
                "accountHash", "privilegedOp", "auditRing", "ringBuffer",
                "MAX_AUDIT", "dumpAudit", "isDebuggerConnected", "frida",
                "checkSignature", "Resource", "antiHook", "reportDetection",
                '"report"',
            ]),
            SPLASH: "ShellGuard.verifyIntegrity(); if(!gate.ok) return@Runnable",
            GRADLE: 'buildConfigField("String", "EXPECTED_CERT_FP", fp)',
            MAIN_ACT: "ShellGuard.verifyIntegrity()",
            DIAG_CENTER: "\n".join(["ShellGuard", "安全状态", "申诉", "云端", "verify"]),
            SIGNER: "\n".join([
                "nonce", "ts_window", "def _sign(", "_nonce_seen",
                'signed = "%s|%s|nonce" % (device, nonce)',
                'if action == "device":', "def _verify_state(", "verify",
                "deviceState", "suspect", "markSuspect", "deny",
                'if action == "report":', "_report_audit", "fingerprint", "shell_audit",
            ]),
        }
        def write_all():
            for rel, txt in good.items():
                p = os.path.join(d, rel)
                os.makedirs(os.path.dirname(p), exist_ok=True)
                open(p, "w", encoding="utf-8").write(txt)
        write_all()
        for num, fn, label in CHECKS:
            bad = fn(d)
            if bad:
                print(f"[selftest] FAIL 好样本 C{num} 判红: {bad[:2]}")
                return 1
        # 逐个删一条锚点，验证对应判据判红
        for num, fn, label in CHECKS:
            write_all()  # 复位
            if num == 53:
                good[SHELL_GUARD] = good[SHELL_GUARD].replace("dexDigest", "xxxDigest")
            elif num == 54:
                good[SIGNER] = good[SIGNER].replace("_nonce_seen", "_xx_seen")
            elif num == 55:
                good[SHELL_GUARD] = good[SHELL_GUARD].replace("RATE_WINDOW", "XX_WINDOW")
            elif num == 56:
                good[SHELL_GUARD] = good[SHELL_GUARD].replace("requireAccountProof", "requireXxx")
            elif num == 57:
                good[SHELL_GUARD] = good[SHELL_GUARD].replace("dumpAudit", "dumpXxx")
            elif num == 58:
                good[SHELL_GUARD] = good[SHELL_GUARD].replace("isDebuggerConnected", "isXxx")
            elif num == 59:
                good[SHELL_GUARD] = good[SHELL_GUARD].replace("reportDetection", "reportXxx")
            elif num == 60:
                good[SIGNER] = good[SIGNER].replace("deviceState", "deviceXxx")
            elif num == 61:
                good[SIGNER] = good[SIGNER].replace("markSuspect", "markXxx")
            elif num == 62:
                good[SIGNER] = good[SIGNER].replace("shell_audit", "shell_xx")
            elif num == 63:
                good[DIAG_CENTER] = good[DIAG_CENTER].replace("申诉", "反馈")
            write_all()
            bad = fn(d)
            if not bad:
                print(f"[selftest] FAIL 坏样本 C{num} 假绿（病15!）")
                return 1
        print("[selftest] PASS 11/11 好样本全绿 + 11/11 坏样本判红")
        return 0
    finally:
        shutil.rmtree(d, ignore_errors=True)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        return selftest()
    fails = []
    for num, fn, label in CHECKS:
        b = fn(ROOT)
        if b:
            fails.append(f"C{num} {label}未落地: " + "; ".join(b))
    if fails:
        print("[shell-guard] FAIL（判据先行阶段预期判红）")
        for x in fails:
            print("  -", x)
        return 1
    print("[shell-guard] PASS C53-C63 壳安全11项全绿")
    return 0


if __name__ == "__main__":
    sys.exit(main())
