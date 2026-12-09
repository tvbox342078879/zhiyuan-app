#!/usr/bin/env python3
# R3 锚点：B-21 改动必可回退。三件必须同时成立：引用可寻址 / 指纹可校验 / 恢复命令存在。
# 用法: rollback_gate.py --repo <dir> --ref <refs/tags/wip/x 或 sha> [--manifest <sha256清单>] [--evidence <交付单>]
# rc:   0 PASS / 1 BLOCK(三件缺一) / 3 UNKNOWN(参数不足)
import subprocess
import re
import pathlib
import argparse
import hashlib
import sys


def git(repo, *args):
    p = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True)
    return p.returncode, p.stdout.strip(), p.stderr.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--ref", required=True)
    ap.add_argument("--manifest")
    ap.add_argument("--evidence")
    a = ap.parse_args()

    fails = []
    # 1) 引用可寻址
    rc, _, _ = git(a.repo, "cat-file", "-e", a.ref)
    if rc != 0:
        fails.append("引用不可寻址: git cat-file -e %s rc=%d" % (a.ref, rc))
    else:
        sha = git(a.repo, "rev-parse", a.ref)[1]
        print("REF OK  %s -> %s" % (a.ref, sha))

    # 2) 指纹可校验
    if a.manifest:
        mp = pathlib.Path(a.manifest)
        if not mp.is_file():
            fails.append("清单不存在: %s" % mp)
        else:
            n = bad = 0
            for line in mp.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                parts = line.split()
                if len(parts) < 2:
                    continue
                want, rel = parts[0].lower(), parts[1]
                n += 1
                # 指纹是「回滚目标 ref 的快照」的指纹，不是工作区当前态。
                # 早期实现读工作区文件：版本一升（v0.2.58→v0.2.59）指纹即漂移，
                # 回滚演练永远假红。改为先从 ref 快照取，取不到再回退工作区。
                pblob = subprocess.run(
                    ["git", "show", "%s:%s" % (a.ref, rel)],
                    cwd=a.repo, capture_output=True,
                )
                if pblob.returncode == 0:
                    h = hashlib.sha256(pblob.stdout).hexdigest()
                    src = "ref"
                else:
                    fp = pathlib.Path(a.repo) / rel
                    if not fp.is_file():
                        bad += 1
                        print("SHA MISS  文件缺失: %s（工作区与 ref 快照均无）" % rel)
                        continue
                    h = hashlib.sha256(fp.read_bytes()).hexdigest()
                    src = "worktree"
                if h != want:
                    bad += 1
                    print("SHA BAD  %s[%s] 期望%s 实得%s" % (rel, src, want[:12], h[:12]))
            print("SHA256 校验 %d 项，失败 %d 项" % (n, bad))
            if n == 0:
                fails.append("清单无有效条目: %s" % mp)
            if bad:
                fails.append("指纹不符 %d 项" % bad)
    else:
        fails.append("未提供指纹清单(--manifest)")

    # 3) 恢复命令存在
    if a.evidence:
        ep = pathlib.Path(a.evidence)
        if not ep.is_file():
            fails.append("证据文件不存在: %s" % ep)
        else:
            text = ep.read_text(encoding="utf-8")
            # 必须是「恢复命令：git xxx」这种真命令；只出现“恢复命令”四个字不算（防假绿）
            cmd = None
            for line in text.splitlines():
                m = re.match(r"^\s*(?:恢复命令|restore)\s*[:：]\s*(.+?)\s*$", line, re.I)
                if m:
                    v = m.group(1).strip()
                    if v and not v.startswith(("（", "(", "无")) and re.search(r"(git|cp|tar|unzip|rsync)\s", v):
                        cmd = v
                        break
            if cmd is None:
                fails.append("证据里无真恢复命令（需一行「恢复命令：git …」）")
            else:
                print("RESTORE OK  恢复命令: %s" % cmd)
    else:
        fails.append("未提供证据文件(--evidence)")

    if fails:
        print("BLOCK 回滚三件不齐：")
        for f in fails:
            print("  - " + f)
        return 1
    print("PASS 回滚三件齐备")
    return 0


if __name__ == "__main__":
    sys.exit(main())
