#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""出包交付顺序闸 v1（机制真源：protocol/出包交付顺序-机制v1.md）。

把「交付」定义成五址同时可寻址，缺一即未交付（D-01）。
用法: python3 verify/ship_order_gate.py --ver 0.2.58 --code 51 --repo .
rc:   0 五址全绿且顺序成立 / 1 BLOCK(缺址·值不符·违序) / 3 UNKNOWN(通道不可判，不算通过)

三态诚实（B-02）：gh/git 通道 404 = 真阴性(BLOCK)；超时/DNS/鉴权失败 = 无法判定(UNKNOWN)。
"""
import argparse
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

GH_REPO = "tvbox342078879/zhiyuan-app"


def run(cmd, cwd, timeout=30):
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    except subprocess.TimeoutExpired:
        return 124, "", "TIMEOUT"
    except FileNotFoundError:
        return 127, "", "CMD_NOT_FOUND: " + cmd[0]


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ver", required=True)
    ap.add_argument("--code", required=True)
    ap.add_argument("--repo", default=".")
    ap.add_argument("--delivery", default="/workspace/交付")
    ap.add_argument("--gh-repo", default=GH_REPO)
    a = ap.parse_args()
    repo = str(Path(a.repo).resolve())
    ver, code = a.ver, a.code
    block, unknown, ok = [], [], []

    # S2 包实算 md5（基准）
    s2 = None
    apks = sorted(glob.glob(os.path.join(a.delivery, "i安-v%s-*.apk" % ver)))
    if not apks:
        block.append("S2 缺交付包 %s/i安-v%s-*.apk" % (a.delivery, ver))
    else:
        s2 = md5(apks[0])
        ok.append("S2 包实算 %s → md5=%s" % (os.path.basename(apks[0]), s2))

    # S3b tag 指向 commit 的 version.properties 必须是本版
    rc, out, _ = run(["git", "show", "v%s:version.properties" % ver], repo)
    if rc != 0:
        block.append("S3b tag v%s 不存在或不可读" % ver)
    else:
        m = re.search(r"(?m)^versionName=([^\s]+)$", out)
        if m and m.group(1) == ver:
            rc2, sha, _ = run(["git", "rev-parse", "v%s^{commit}" % ver], repo)
            ok.append("S3b v%s→%s version.properties=%s 合格" % (ver, sha[:8], ver))
        else:
            block.append("S3b v%s 指向 commit 的 versionName=%s != %s" % (ver, m.group(1) if m else "?", ver))

    # S3 GitHub Release + 两个 asset
    rc, out, err = run(["gh", "api", "repos/%s/releases/tags/v%s" % (a.gh_repo, ver),
                        "--jq", "[.assets[].name]"], repo)
    if rc == 0:
        try:
            assets = json.loads(out) if out.startswith("[") else []
        except Exception:
            assets = []
        need = ["zhiyuan-v%s.apk" % ver, "zhiyuan-v%s.sha256.txt" % ver]
        miss = [n for n in need if n not in assets]
        if miss:
            block.append("S3 Release v%s 缺 asset: %s" % (ver, ",".join(miss)))
        else:
            ok.append("S3 Release v%s + 双 asset 齐" % ver)
    elif "404" in err or "Not Found" in err or "not found" in err:
        block.append("S3 缺 GitHub Release v%s（404）" % ver)
    else:
        unknown.append("S3 GitHub 通道不可判：%s｜需要条件：网络/凭证恢复后重跑" % (err[:60] or "rc=%d" % rc))

    # S4 资料库回执
    receipt_path = os.path.join(repo, "docs", "交付", "LIB-RECEIPT.json")
    rc, _, _ = run(["test", "-f", receipt_path], repo)
    if rc != 0:
        block.append("S4 缺 docs/交付/LIB-RECEIPT.json")
    else:
        try:
            data = json.load(open(receipt_path, encoding="utf-8"))
            entry = next((e for e in data.get("entries", []) if str(e.get("ver")) == ver), None)
            if not entry:
                block.append("S4 LIB-RECEIPT 无 ver=%s 条目" % ver)
            else:
                for k in ("node_id", "parent_id"):
                    if not str(entry.get(k, "")).strip():
                        block.append("S4 ver=%s 缺 %s" % (ver, k))
                if s2 and str(entry.get("md5", "")).lower() != s2:
                    block.append("S4 ver=%s md5=%s != S2 %s" % (ver, entry.get("md5"), s2))
                order = entry.get("order", {})
                stamps = [order.get(k) for k in ("s3_at", "s4_at", "s5_at")]
                if not all(isinstance(x, (int, float)) for x in stamps):
                    block.append("S4/S5 顺序时间戳缺失或非数字（got %s）" % stamps)
                elif entry.get("mode") == "backfill":
                    # 历史版本补交付：S5 台账 md5 在该版发布当日已存在（早于本次补的 S3/S4），
                    # 不可能挪到后面。如实记真实时间戳供审计，不判时序，只判四址齐+md5一致。
                    ok.append("S4 回执 node_id/parent_id/md5 齐 + mode=backfill（历史补交付，免时序判）")
                elif not (stamps[0] <= stamps[1] <= stamps[2]):
                    block.append("S4/S5 顺序不成立：s3_at<=s4_at<=s5_at 未满足（got %s）" % stamps)
                else:
                    ok.append("S4 回执 node_id/parent_id/md5 齐 + 顺序 s3<=s4<=s5 成立")
        except Exception as e:
            block.append("S4 LIB-RECEIPT.json 解析失败：%s" % e)

    # S5 台账 md5 == S2
    rel = os.path.join(repo, "RELEASES.md")
    txt = open(rel, encoding="utf-8").read()
    row = None
    for line in txt.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cols = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cols) >= 7 and cols[0] == ver and cols[1] == str(code):
            row = cols
            break
    if not row:
        block.append("S5 RELEASES.md 缺 %s/%s 行" % (ver, code))
    elif not s2:
        pass  # S2 已判缺，不重复
    elif row[5] == s2:
        ok.append("S5 RELEASES.md %s/%s md5=%s == S2" % (ver, code, s2))
    else:
        block.append("S5 RELEASES.md %s/%s md5=%s != S2 %s（S5 须最后按实算回填）" % (ver, code, row[5], s2))

    # 输出
    print("ship_order_gate v1 | ver=%s code=%s | repo=%s" % (ver, code, repo))
    for line in ok:
        print("  [OK ] " + line)
    for line in block:
        print("  [BLOCK] " + line)
    for line in unknown:
        print("  [UNKNOWN] " + line)
    if unknown:
        print("UNKNOWN 通道不可判（不算通过）：%d 项｜rc=3" % len(unknown))
        return 3
    if block:
        print("BLOCK 五址未全绿：%d 项缺口｜rc=1" % len(block))
        return 1
    print("PASS 五址全绿 + 顺序成立 | ver=%s code=%s | rc=0" % (ver, code))
    return 0


if __name__ == "__main__":
    sys.exit(main())
