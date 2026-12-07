#!/usr/bin/env python3
# R4 锚点：rollback drill 真演练——临时 worktree reset 到 ref，逐项验 sha + 回读版本；禁 UNKNOWN 兜底，读不到/缺什么就点名。
# 用法: rollback_drill.py --repo <dir> --ref <ref> --manifest <sha256清单> [--expect-version "versionName=x versionCode=y"]
# 三态: Drill PASS / Drill BLOCK(点名缺项) / UNKNOWN(参数不足)，给 deliver_gate 收工闸直接吃。
# rc:   0 PASS / 1 BLOCK / 3 UNKNOWN
import argparse
import hashlib
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile


def git(repo, *args):
    p = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)
    return p.returncode, p.stdout.strip(), p.stderr.strip()


def parse_version(text):
    d = {}
    for line in text.splitlines():
        m = re.match(r"^\s*(versionName|versionCode)\s*=\s*(\S+)\s*$", line)
        if m:
            d[m.group(1)] = m.group(2)
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo")
    ap.add_argument("--ref")
    ap.add_argument("--manifest")
    ap.add_argument("--expect-version")
    ap.add_argument("--version-file", default="version.properties")
    a = ap.parse_args()

    if not (a.repo and a.ref and a.manifest):
        print("UNKNOWN 参数不足｜需要条件：--repo --ref --manifest")
        return 3

    repo = str(pathlib.Path(a.repo).resolve())
    fails = []
    base = tmp = None
    try:
        # 1) 引用可寻址 —— 读不到就说读不到（BLOCK，不 UNKNOWN 兜底）
        rc, _, err = git(repo, "cat-file", "-e", a.ref)
        if rc != 0:
            print("Drill BLOCK 引用不可寻址: git cat-file -e %s rc=%d %s" % (a.ref, rc, err))
            return 1
        rc, sha, _ = git(repo, "rev-parse", a.ref)
        if rc != 0 or not sha:
            print("Drill BLOCK ref 解不出 sha: %s" % a.ref)
            return 1
        print("REF OK %s -> %s" % (a.ref, sha))

        mp = pathlib.Path(a.manifest)
        if not mp.is_file():
            print("Drill BLOCK 清单不存在: %s" % mp)
            return 1

        # 1.5) 期望版本号：显式参数优先，否则读真源 version.properties 作基准
        expect = {}
        if a.expect_version:
            expect = dict(re.findall(r"(versionName|versionCode)=(\S+)", a.expect_version))
        else:
            ev = pathlib.Path(repo) / a.version_file
            if ev.is_file():
                expect = parse_version(ev.read_text(encoding="utf-8"))
        if not expect.get("versionName"):
            print("Drill BLOCK 无法确定期望版本（--expect-version 或真源 %s 读不到）" % a.version_file)
            return 1

        # 2) 临时 worktree + reset --hard 到 ref（真恢复演练）
        base = tempfile.mkdtemp(prefix="rollback-drill-")
        tmp = os.path.join(base, "wt")
        rc, _, err = git(repo, "worktree", "add", "--detach", tmp, a.ref)
        if rc != 0:
            print("Drill BLOCK worktree 建立失败: %s" % err.strip())
            return 1
        rc, _, err = git(tmp, "reset", "--hard", sha)
        if rc != 0:
            print("Drill BLOCK reset --hard 失败: %s" % err.strip())
            return 1
        _, head, _ = git(tmp, "rev-parse", "HEAD")
        if head != sha:
            print("Drill BLOCK 恢复后 HEAD 不等于 ref: %s != %s" % (head, sha))
            return 1
        print("DRILL RESTORE OK worktree reset --hard %s -> HEAD=%s" % (sha[:12], head[:12]))

        # 3) manifest 逐项算 sha256（在恢复出的 worktree 上算）并比对
        n = bad = 0
        for line in mp.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) < 2:
                continue
            want, rel = parts[0].lower(), parts[1]
            fp = pathlib.Path(tmp) / rel
            n += 1
            if not fp.is_file():
                bad += 1
                fails.append("恢复后文件缺失: %s" % rel)
                print("SHA MISS 恢复后文件缺失: %s" % rel)
                continue
            got = hashlib.sha256(fp.read_bytes()).hexdigest()
            if got != want:
                bad += 1
                fails.append("SHA BAD %s 期望%s 实得%s" % (rel, want[:12], got[:12]))
                print("SHA BAD  %s 期望%s 实得%s" % (rel, want[:12], got[:12]))
        print("SHA256 校验 %d 项，失败 %d 项" % (n, bad))
        if n == 0:
            fails.append("清单无有效条目")
            print("Drill BLOCK 清单无有效条目")

        # 4) 回读 version.properties 确认版本落在预期
        vf = pathlib.Path(tmp) / a.version_file
        if not vf.is_file():
            fails.append("恢复后 %s 读不到" % a.version_file)
            print("VERSION MISS 恢复后 %s 读不到" % a.version_file)
        else:
            got = parse_version(vf.read_text(encoding="utf-8"))
            print("VERSION 恢复后 versionName=%s versionCode=%s" % (got.get("versionName"), got.get("versionCode")))
            for k, v in expect.items():
                if got.get(k) != v:
                    fails.append("版本回读不符 %s 期望%s 实得%s" % (k, v, got.get(k)))
            if all(got.get(k) == v for k, v in expect.items()):
                print("VERSION OK 版本回读与期望一致（%s）" % ", ".join("%s=%s" % (k, v) for k, v in expect.items()))

        if fails:
            print("Drill BLOCK 演练未过：")
            for f in fails:
                print("  - " + f)
            return 1
        print("Drill PASS 恢复演练三态齐备（ref 可寻址 / sha 全等 / 版本一致）")
        return 0
    finally:
        # 5) 清理临时目录，不污染真源仓
        if tmp and os.path.exists(tmp):
            git(repo, "worktree", "remove", "--force", tmp)
        git(repo, "worktree", "prune")
        if base and os.path.isdir(base):
            shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
