#!/usr/bin/env python3
# R-6：独立生成签名证书 SHA-256 指纹，写入 local.properties 的 irelease.cert.fp。
# 构建脚本只读该值，configure 阶段不再调 keytool（任何 clone 者可移植构建）。
# 用法: python3 verify/cert_fp.py [--keystore PATH] [--storepass PASS] [--write]
import argparse
import re
import subprocess
import pathlib

ap = argparse.ArgumentParser()
ap.add_argument("--keystore", help="jks 路径；缺省从 local.properties 的 irelease.key.dir 拼")
ap.add_argument("--storepass", help="keystore 口令；缺省读 keyDir/store.pass")
ap.add_argument("--write", action="store_true", help="写回 local.properties 的 irelease.cert.fp")
a = ap.parse_args()

root = pathlib.Path(__file__).resolve().parent.parent
lp = root / "local.properties"


def read_props():
    d = {}
    if lp.is_file():
        for line in lp.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                d[k.strip()] = v.strip()
    return d


props = read_props()
ks = a.keystore or (
    str(pathlib.Path(props["irelease.key.dir"]) / "irelease.jks")
    if "irelease.key.dir" in props else None
)
if not ks or not pathlib.Path(ks).is_file():
    raise SystemExit("BLOCK 找不到 keystore：%s｜需要条件：--keystore 或 local.properties 的 irelease.key.dir" % ks)

pw = a.storepass
if not pw:
    sp = pathlib.Path(ks).parent / "store.pass"
    pw = sp.read_text(encoding="utf-8").strip() if sp.is_file() else None
if not pw:
    raise SystemExit("BLOCK 缺 storepass｜需要条件：--storepass 或 keyDir/store.pass")

out = subprocess.run(
    ["keytool", "-list", "-v", "-keystore", ks, "-storepass", pw],
    capture_output=True, text=True,
)
if out.returncode != 0:
    raise SystemExit("BLOCK keytool rc=%d：%s" % (out.returncode, out.stderr.strip()[:200]))
m = re.search(r"SHA256:\s*([0-9A-Fa-f:]{40,})", out.stdout)
if not m:
    raise SystemExit("BLOCK keytool 输出无 SHA256 指纹")
fp = m.group(1).replace(":", "").lower()
print("CERT_FP %s" % fp)

if a.write:
    lines = lp.read_text(encoding="utf-8").splitlines() if lp.is_file() else []
    kept = [x for x in lines if not x.strip().startswith("irelease.cert.fp")]
    kept.append("irelease.cert.fp=%s" % fp)
    lp.write_text("\n".join(kept) + "\n", encoding="utf-8")
    print("WROTE %s" % lp)
