#!/usr/bin/env python3
# R7 锚点：私钥备份恢复演练——从备份 jks 恢复到临时目录、算 sha 与在用比对、改一个字节反判据必 BLOCK。
# 禁 UNKNOWN 兜底：读不到/缺什么就点名。口令只在运行时从 0600 文件读，绝不打印或入库。
# 用法: key_backup_drill.py --vault <在用key目录> --backup <备份jks路径>
# 三态: Drill PASS / Drill BLOCK(点名缺项) / UNKNOWN(参数不足)；rc 0/1/3。
import argparse
import hashlib
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile


def sha256(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def keytool_fp(jks, storepass):
    """keytool 读 jks 指纹；失败返回 (False, 错误首行)。口令不回显。"""
    p = subprocess.run(
        ["keytool", "-list", "-v", "-keystore", str(jks), "-storepass", storepass],
        capture_output=True, text=True,
    )
    if p.returncode != 0:
        return False, (p.stdout + p.stderr).strip().splitlines()[0] if (p.stdout + p.stderr).strip() else "keytool rc=%d" % p.returncode
    for line in p.stdout.splitlines():
        if "SHA256:" in line:
            return True, line.split("SHA256:", 1)[1].strip()
    return False, "keytool 未输出 SHA256 指纹"


def brief(h):
    return "%s…%s" % (h[:8], h[-4:]) if h and h != "MISSING" else h


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault")
    ap.add_argument("--backup")
    a = ap.parse_args()
    if not (a.vault and a.backup):
        print("UNKNOWN 参数不足｜需要条件：--vault --backup")
        return 3

    vault = pathlib.Path(a.vault).resolve()
    backup = pathlib.Path(a.backup).resolve()
    fails = []
    tmp = None
    try:
        # 1) 落点可读取不到就点名
        for label, p in (("在用 jks", vault / "irelease.jks"), ("备份 jks", backup),
                         ("口令 store.pass", vault / "store.pass")):
            if not p.is_file():
                print("Drill BLOCK %s 读不到: %s" % (label, p))
                return 1
        storepass = (vault / "store.pass").read_text(encoding="utf-8").strip()
        if not storepass:
            print("Drill BLOCK 口令文件为空（不猜口令）")
            return 1

        # 2) 从备份恢复到临时目录；口令分离：临时目录只放 jks，口令从 vault 运行时读
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="r7-keydrill-"))
        restored = tmp / "irelease.jks"
        shutil.copy2(str(backup), str(restored))
        os.chmod(str(restored), 0o600)
        want = sha256(vault / "irelease.jks")
        got = sha256(restored)
        print("IN_USE    sha256=%s" % brief(want))
        print("RESTORED  sha256=%s" % brief(got))
        if got != want:
            fails.append("恢复 jks 与在用 sha 不等（%s != %s）" % (brief(got), brief(want)))

        ok, fp = keytool_fp(restored, storepass)
        print("KEYTOOL 恢复 jks 可读=%s 指纹=%s" % (ok, brief(fp.replace(":", "")) if ok else fp))
        if not ok:
            fails.append("恢复 jks keytool 读不出: %s" % fp)

        # 3) 反判据：恢复出的 jks 改一个字节 → keytool 必须失败（验签/完整性失败）
        broken = tmp / "irelease-broken.jks"
        shutil.copy2(str(restored), str(broken))
        data = bytearray(broken.read_bytes())
        mid = len(data) // 2
        data[mid] = data[mid] ^ 0x01
        broken.write_bytes(bytes(data))
        ok2, fp2 = keytool_fp(broken, storepass)
        print("ANTI 改一字节后 keytool 可读=%s 输出=%s" % (ok2, brief(fp2.replace(":", "")) if ok2 else fp2))
        if ok2:
            fails.append("反判据失效：改一字节后 keytool 仍读出指纹（验签未失败）")
        else:
            print("ANTI OK 改一字节后 keytool 拒绝（验签失败，符合预期）")

        if fails:
            print("Drill BLOCK 演练未过：")
            for f in fails:
                print("  - " + f)
            return 1
        print("Drill PASS 恢复演练三态齐备（落点可读 / sha 一致 / 反判据真拦）")
        return 0
    finally:
        if tmp and tmp.is_dir():
            shutil.rmtree(str(tmp), ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
