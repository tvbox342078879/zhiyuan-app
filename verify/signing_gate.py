#!/usr/bin/env python3
"""签名门禁（S-02 机制根治落点，2026-12-06）

问题：debug 签名原本只存在于 ~/.android/debug.keystore（机器级），环境重置/换机后
Gradle 会重新随机生成 → 覆盖安装报「签名不一致」。

根治：签名密钥收进项目 signing/debug.keystore，build.gradle.kts 的 signingConfigs 显式指向它。
本脚本给出可复跑的确定性落点：
  1) 默认模式：比对「项目 keystore 指纹」与「APK 实际签名指纹」，一致才 PASS；
  2) --isolate 模式：临时移走 ~/.android/debug.keystore 后跑 assembleDebug 并验签，
     trap(finally) 保证恢复——若仍出一模一样签名的包，证明签名不再依赖机器级 keystore。

用法：
  python3 verify/signing_gate.py                      # 检查最新交付 APK
  python3 verify/signing_gate.py --apk /path/x.apk    # 指定 APK
  python3 verify/signing_gate.py --isolate            # 环境隔离硬验证（较慢，跑完整 assembleDebug）
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# 2026-12-08 换私有 release key：私钥出库、0600 落本机安全目录，不进版本库。
# 密码从本机 0600 文件读（B-05：零明文凭证），缺失即 fail-closed。
KEY_DIR = Path.home() / ".codebuddy" / "security" / "irelease-key"
KS = KEY_DIR / "irelease.jks"
KEYALIAS = "irelease"


def _storepass() -> str:
    p = KEY_DIR / "store.pass"
    if not p.is_file():
        raise RuntimeError(f"缺私有签名口令 {p}（0600，禁止入库）")
    return p.read_text(encoding="utf-8").strip()


HOME_KS = Path.home() / ".android" / "debug.keystore"
APKSIGNER = Path("/root/android-sdk/build-tools/35.0.0/apksigner")
GRADLE = Path("/opt/gradle813/gradle-8.13/bin/gradle")
DELIVERY = ROOT.parent / "交付"


def _java_env() -> dict:
    env = os.environ.copy()
    if not env.get("JAVA_HOME"):
        java = shutil.which("java")
        if java:
            env["JAVA_HOME"] = str(Path(java).resolve().parent.parent)
    return env


def _norm(hexish: str) -> str:
    return re.sub(r"[^0-9a-fA-F]", "", hexish).lower()


def keystore_fp() -> str:
    """项目内 keystore 的证书 SHA-256 指纹（keytool 真源）。"""
    if not KS.is_file():
        raise RuntimeError(f"缺项目签名密钥 {KS}")
    out = subprocess.check_output(
        ["keytool", "-list", "-v", "-keystore", str(KS), "-storepass", _storepass()],
        stderr=subprocess.STDOUT, text=True,
    )
    m = re.search(r"SHA256:\s*([0-9A-Fa-f:]{40,})", out)
    if not m:
        raise RuntimeError("keytool 未读出 SHA256 指纹")
    return _norm(m.group(1))


def expected_fp() -> str:
    """R-11c：local.properties 的 irelease.cert.fp（编译进 BuildConfig.EXPECTED_CERT_FP 的值）。"""
    p = ROOT / "local.properties"
    if not p.is_file():
        raise RuntimeError("缺 local.properties——无法核对 EXPECTED_CERT_FP（R-11c）")
    for line in p.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\s*irelease\.cert\.fp\s*=\s*(.+?)\s*$", line)
        if m:
            return _norm(m.group(1))
    raise RuntimeError("local.properties 缺 irelease.cert.fp（R-11c）")


def apk_fp(apk: Path) -> str:
    """APK 实际签名证书 SHA-256 指纹（apksigner 实测）。"""
    if not apk.is_file():
        raise RuntimeError(f"缺 APK {apk}")
    out = subprocess.check_output(
        [str(APKSIGNER), "verify", "--print-certs", str(apk)],
        stderr=subprocess.STDOUT, text=True, env=_java_env(),
    )
    m = re.search(r"certificate SHA-256 digest:\s*([0-9a-fA-F]{40,})", out)
    if not m:
        raise RuntimeError(f"apksigner 未读出签名指纹：{out[:200]}")
    return _norm(m.group(1))


def latest_apk() -> Path:
    if not DELIVERY.is_dir():
        raise RuntimeError(f"缺交付目录 {DELIVERY}")
    apks = sorted(DELIVERY.glob("i安-*.apk"), key=lambda p: p.stat().st_mtime)
    if not apks:
        raise RuntimeError("交付目录无 APK")
    return apks[-1]


def run(apk: Path) -> int:
    efp = expected_fp()          # R-11c：编译期 EXPECTED_CERT_FP 的真源
    kfp = keystore_fp()
    afp = apk_fp(apk)
    print(f"期望 EXPECTED_CERT_FP : {efp}")
    print(f"项目 keystore SHA-256 : {kfp}")
    print(f"APK    签名 SHA-256 : {afp}")
    # R-11c：三方必须一致——指纹字符串过期/换 key/改 fp 任一漂移即 BLOCK
    if efp != kfp:
        print(f"FAIL|BLOCK local.properties 的 EXPECTED_CERT_FP 与 keystore 不符（期望={efp[:12]} 实得={kfp[:12]}）——先跑 cert_fp.py 更新")
        return 1
    if kfp != afp:
        print(f"FAIL|BLOCK 签名不一致：{apk.name} 不是项目 keystore 签的")
        return 1
    print(f"OK|三方一致（fp==keystore==apk）| {apk.name}")
    return 0


def isolate() -> int:
    """移走系统级 debug keystore 后重出包并验签——证明签名不依赖机器状态。"""
    backup = HOME_KS.with_name("debug.keystore.sigbak")
    if backup.exists():
        print(f"FAIL|备份残留 {backup}，先手工确认后删除，避免覆盖真实 keystore")
        return 1
    project_fp = keystore_fp()
    moved = False
    try:
        if HOME_KS.is_file():
            shutil.move(str(HOME_KS), str(backup))
            moved = True
            print(f"已临时移走 {HOME_KS}（finally 保证恢复）")
        else:
            print("系统级 keystore 本就不存在，直接验隔离出包")
        proc = subprocess.run(
            [str(GRADLE), ":app:assembleDebug", "--no-daemon"],
            cwd=ROOT, env=_java_env(), text=True,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        if proc.returncode != 0:
            tail = "\n".join(proc.stdout.splitlines()[-20:])
            print(f"FAIL|隔离环境 assembleDebug 失败 rc={proc.returncode}\n{tail}")
            return 1
        built = ROOT / "app/build/outputs/apk/debug/app-debug.apk"
        if not built.is_file():
            print(f"FAIL|隔离出包未找到 {built}")
            return 1
        print(f"隔离出包 SHA-256 : {apk_fp(built)}")
        print(f"项目 keystore SHA-256 : {project_fp}")
        if apk_fp(built) != project_fp:
            print("FAIL|隔离出包签名仍漂移——仍在用机器级 keystore")
            return 1
        print("ISOLATE_OK|系统 keystore 消失后仍出同签名包，签名不再依赖环境")
        return 0
    finally:
        if moved and backup.exists():
            shutil.move(str(backup), str(HOME_KS))
            print(f"已恢复 {HOME_KS}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apk", type=Path, help="指定 APK；缺省取交付目录最新")
    ap.add_argument("--isolate", action="store_true", help="环境隔离硬验证（移走系统 keystore 后出包验签）")
    a = ap.parse_args()
    if a.isolate:
        return isolate()
    return run(a.apk or latest_apk())


if __name__ == "__main__":
    sys.exit(main())
