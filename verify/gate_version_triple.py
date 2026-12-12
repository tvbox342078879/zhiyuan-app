#!/usr/bin/env python3
# pre-push 轻量闸：版本字段互指 + head 定义统一（INSTR-iAn-20261213-115 D6）。
# 判据口径（D6 收口）：
#   · 版本闸只比【版本字段】：version.properties(versionName) ↔ ENV_ID.json(version) ↔ 版本 tag vX.Y.Z 存在。
#   · head 一律 = 当前 HEAD（commit sha），全仓唯一语义；本闸输出 `head = <sha>` 供同步闸对账。
#   · tag 锚定单独命名 release_tag，与 head 分开：本闸只断言「版本 tag 存在」，不比 tag 指向 HEAD，
#     也不再打印 tag_at_head——避免同一 tag 在版本闸与同步闸给出一红一绿（D6 根因）。
# 读写：只读仓内文件与 git 引用；不联网、不推、不改文件。rc 0 PASS / 1 BLOCK / 3 UNKNOWN(读不到)。
import argparse
import json
import pathlib
import re
import subprocess
import sys


def git(repo, *args):
    p = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True)
    return p.returncode, p.stdout.strip(), p.stderr.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    a = ap.parse_args()
    repo = str(pathlib.Path(a.repo).resolve())

    vp = pathlib.Path(repo) / "version.properties"
    ep = pathlib.Path(repo) / "ENV_ID.json"
    for label, p in (("version.properties", vp), ("ENV_ID.json", ep)):
        if not p.is_file():
            print("UNKNOWN 缺 %s｜需要条件：可读文件" % label)
            return 3

    text = vp.read_text(encoding="utf-8")
    m = re.search(r"(?m)^versionName\s*=\s*v?(\d+\.\d+\.\d+)", text)
    if not m:
        print("UNKNOWN version.properties 无 versionName=vX.Y.Z｜需要条件：修正版本号格式")
        return 3
    ver = m.group(1)
    try:
        env = json.loads(ep.read_text(encoding="utf-8"))
    except Exception as e:
        print("UNKNOWN ENV_ID.json 解析失败：%s" % e)
        return 3
    env_ver = str(env.get("version", "")).lstrip("v")

    print("version.properties = v%s" % ver)
    print("ENV_ID.version     = %s" % env.get("version"))
    print("ENV_ID.env_id      = %s" % env.get("env_id"))

    # head 一律 = 当前 HEAD（D6：全仓唯一 head 语义；同步闸 judge_sync 也取 HEAD，两闸同源）。
    hrc, head_sha, herr = git(repo, "rev-parse", "HEAD")
    if hrc != 0:
        print("UNKNOWN 取不到 HEAD（%s）" % herr[:60])
        return 3
    print("head           = %s（当前 HEAD，唯一语义）" % head_sha)

    fails = []
    if env_ver != ver:
        fails.append("版本字段不互指：version.properties=v%s ENV_ID.version=%s" % (ver, env.get("version")))
    # release_tag：版本 tag 只断言存在（属版本字段），不比指向 HEAD、不与 head 混用。
    rc, tags, _ = git(repo, "tag", "-l", "v" + ver)
    if rc != 0 or "v" + ver not in tags.splitlines():
        fails.append("release_tag 缺失：版本 tag v%s 不存在（版本 %s）" % (ver, ver))
    if "zhiyuan-app" not in str(env.get("env_id", "")):
        fails.append("env_id 不含 zhiyuan-app（身份错位）")

    if fails:
        print("BLOCK 版本字段/身份不互指：")
        for f in fails:
            print("  - " + f)
        return 1
    print("PASS 版本字段互指（version.properties=v%s = ENV_ID.version；release_tag v%s 存在；head=%s）"
          % (ver, ver, head_sha[:12]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
