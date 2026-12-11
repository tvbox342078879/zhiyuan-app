#!/usr/bin/env python3
# sign_release.py — 发布清单签名/验签（zy-release/1）
# 用途：给 release/update.json.next（待签清单）签名，产 .sig；发布脚本 finish 前必须先验签通过。
# 密钥规矩：私钥只存在仓外离线设备，永不入仓、永不进 SCF 环境变量、永不与 publish.sh 同机同库。
# 只用 stdlib + openssl（不引第三方依赖），算法 RSA-3072 / SHA-256（Android 客户端标准可验）。
#
# 用法：
#   python3 tools/sign_release.py keygen --out ~/zy-sign-keys        # 生成密钥对（只做一次，私钥自己收好）
#   python3 tools/sign_release.py sign   release/update.json.next --key ~/zy-sign-keys/manifest_priv.pem
#   python3 tools/sign_release.py verify release/update.json.next --sig release/update.json.next.sig --pub release/manifest_pub.pem
#   python3 tools/sign_release.py self-test                          # 三态自测（临时密钥，不碰真私钥）
#
# 退出码：0 通过 / 1 用法错误 / 2 验签不匹配或缺失 / 3 环境缺 openssl
import os
import subprocess
import sys
import tempfile

BITS = "3072"


def die(code, msg):
    print(msg)
    raise SystemExit(code)


def have_openssl():
    try:
        subprocess.run(["openssl", "version"], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except Exception:
        return False


def keygen(outdir):
    os.makedirs(outdir, exist_ok=True)
    priv = os.path.join(outdir, "manifest_priv.pem")
    pub = os.path.join(outdir, "manifest_pub.pem")
    if os.path.exists(priv):
        die(1, "FAIL|私钥已存在，拒绝覆盖（要换密钥请先手工移走）: %s" % priv)
    subprocess.run(["openssl", "genpkey", "-algorithm", "RSA",
                    "-pkeyopt", "rsa_keygen_bits:%s" % BITS, "-out", priv], check=True)
    os.chmod(priv, 0o600)
    subprocess.run(["openssl", "rsa", "-in", priv, "-pubout", "-out", pub], check=True)
    print("KEYGEN_OK|priv=%s|pub=%s" % (priv, pub))
    print("提醒|私钥必须离仓：拷到离线设备后，从这台机器上删掉；公钥 %s 入仓" % os.path.basename(pub))


def sign(manifest, key, pass_=None):
    if not os.path.isfile(manifest):
        die(1, "FAIL|待签清单不存在: %s" % manifest)
    if not os.path.isfile(key):
        die(1, "FAIL|私钥不存在: %s" % key)
    pass_ = pass_ or os.environ.get("MANIFEST_KEY_PASS", "")
    if not pass_:
        for p in ("/home/user/secure/pass.txt", os.path.expanduser("~/secure/pass.txt")):
            if os.path.isfile(p):
                pass_ = open(p, encoding="utf-8").read().strip()
                break
    sig = manifest + ".sig"
    cmd = ["openssl", "dgst", "-sha256", "-sign", key]
    if pass_:
        cmd += ["-passin", "pass:" + pass_]
    cmd += ["-out", sig, manifest]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        die(1, "FAIL|签名失败（私钥口令可能不对）|%s" % (r.stdout + r.stderr).strip()[:160])
    print("SIGN_OK|%s|sha256=%s" % (sig, _sha256(sig)))


def verify(manifest, sig, pub):
    if not os.path.isfile(manifest):
        die(2, "FAIL|待签清单不存在: %s" % manifest)
    if not os.path.isfile(sig):
        die(2, "FAIL|签名缺失: %s（先跑 sign）" % sig)
    if not os.path.isfile(pub):
        die(2, "FAIL|公钥缺失: %s（公钥应入仓）" % pub)
    r = subprocess.run(["openssl", "dgst", "-sha256", "-verify", pub,
                        "-signature", sig, manifest],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die(2, "FAIL|验签不匹配|%s" % (r.stdout + r.stderr).strip()[:200])
    print("VERIFY_OK|%s" % os.path.basename(manifest))


def _sha256(p):
    import hashlib
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def self_test():
    """三态自测：未签拒 / 篡改拒 / 正确通过。临时目录里造密钥与清单，不碰真实私钥。"""
    if not have_openssl():
        die(3, "FAIL|缺 openssl，无法自测")
    with tempfile.TemporaryDirectory() as td:
        keydir = os.path.join(td, "keys")
        keygen(keydir)
        man = os.path.join(td, "update.json.next")
        with open(man, "w", encoding="utf-8") as f:
            f.write('{"schema":"zy-release/1","versionName":"0.0.1-test","versionCode":1}\n')
        sig = man + ".sig"
        pub = os.path.join(keydir, "manifest_pub.pem")

        # 态 1：未签
        rc1 = _verify_rc(man, sig, pub)
        print("[1 未签] rc=%s 期望 2 → %s" % (rc1, "OK" if rc1 == 2 else "BAD"))

        # 态 2：正确签
        sign(man, os.path.join(keydir, "manifest_priv.pem"))
        rc2 = _verify_rc(man, sig, pub)
        print("[2 已签] rc=%s 期望 0 → %s" % (rc2, "OK" if rc2 == 0 else "BAD"))

        # 态 3：清单被改一个字节（模拟篡改）
        with open(man, "a", encoding="utf-8") as f:
            f.write(" ")
        rc3 = _verify_rc(man, sig, pub)
        print("[3 篡改] rc=%s 期望 2 → %s" % (rc3, "OK" if rc3 == 2 else "BAD"))

        ok = (rc1 == 2 and rc2 == 0 and rc3 == 2)
        print("SELFTEST|%s" % ("OK 3/3" if ok else "FAIL"))
        raise SystemExit(0 if ok else 1)


def _verify_rc(man, sig, pub):
    r = subprocess.run([sys.executable, __file__, "verify", man, "--sig", sig, "--pub", pub],
                       capture_output=True, text=True)
    return r.returncode


def main(argv):
    if not argv:
        die(1, "用法: keygen --out DIR | sign MANIFEST --key PATH | verify MANIFEST --sig PATH --pub PATH | self-test")
    cmd = argv[0]
    if cmd == "self-test":
        self_test()
    if not have_openssl():
        die(3, "FAIL|缺 openssl")
    args = argv[1:]
    if cmd == "keygen":
        if "--out" not in args:
            die(1, "用法: keygen --out DIR")
        keygen(args[args.index("--out") + 1])
    elif cmd == "sign":
        if "--key" not in args or not args[0:1]:
            die(1, "用法: sign MANIFEST --key PATH")
        sign(args[0], args[args.index("--key") + 1])
    elif cmd == "verify":
        if "--sig" not in args or "--pub" not in args:
            die(1, "用法: verify MANIFEST --sig PATH --pub PATH")
        verify(args[0], args[args.index("--sig") + 1], args[args.index("--pub") + 1])
    else:
        die(1, "未知子命令: %s" % cmd)


if __name__ == "__main__":
    main(sys.argv[1:])
