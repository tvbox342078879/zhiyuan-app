#!/usr/bin/env python3
# pre-push 轻量闸：版本 / ENV_ID / tag 三值互指，不互指 BLOCK（fail-closed）。
# 三值来源：version.properties(versionName) ↔ ENV_ID.json(version) ↔ git tag vX.Y.Z 存在。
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


# B3 selftest 在 main 之前拦截
if "--selftest" in sys.argv:
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    from _selftest_lib import dual
    import subprocess as _sp
    def _pre(d):
        _sp.run(["git","init","-q"],cwd=d)
        open(d+"/version.properties","w").write("versionName=9.9.9\nversionCode=1\n")
        open(d+"/ENV_ID.json","w").write('{"version":"v9.9.9","env_id":"zhiyuan-app-main"}')
        _sp.run(["git","add","."],cwd=d)
        _sp.run(["git","-c","user.email=t@t","-c","user.name=t","commit","-qm","init"],cwd=d)
        _sp.run(["git","tag","v9.9.9"],cwd=d)
    def _bad(d): _sp.run(["git","tag","-d","v9.9.9"],cwd=d,capture_output=True)
    sys.exit(dual(__file__, [], _bad, expect_good=0, pre_fn=_pre, args=["--repo","."]))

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

    fails = []
    if env_ver != ver:
        fails.append("版本与 ENV_ID 不互指：version.properties=v%s ENV_ID.version=%s" % (ver, env.get("version")))
    rc, tags, _ = git(repo, "tag", "-l", "v" + ver)
    if rc != 0 or "v" + ver not in tags.splitlines():
        fails.append("tag 不互指：缺 tag v%s（版本 %s）" % (ver, ver))
    # 指向断言（审计侧 COND-PASS②）：打印 tag 实际指向 sha + HEAD sha，让"tag 建完又继续动"当场可见。
    # 不因 tag≠HEAD 自动 BLOCK：已发布 tag 故意不迁、交付 tag 另打；差格由交付单/审计侧判读。
    trc, tag_sha, terr = git(repo, "rev-parse", "v%s^{commit}" % ver)
    hrc, head_sha, _ = git(repo, "rev-parse", "HEAD")
    print("tag v%s → sha  = %s" % (ver, tag_sha if trc == 0 else "(取不到:%s)" % terr[:40]))
    print("HEAD → sha     = %s" % (head_sha if hrc == 0 else "(取不到)"))
    if trc == 0 and hrc == 0:
        print("tag_at_head    = %s（版本 tag v%s 是否指向当前 HEAD；NO 不自动 BLOCK，见交付单）"
              % ("YES" if tag_sha == head_sha else "NO", ver))
    if "zhiyuan-app" not in str(env.get("env_id", "")):
        fails.append("env_id 不含 zhiyuan-app（身份错位）")

    if fails:
        print("BLOCK 版本/ENV_ID/tag 三值不互指：")
        for f in fails:
            print("  - " + f)
        return 1
    print("PASS 三值互指（version.properties=v%s = ENV_ID.version = tag v%s）" % (ver, ver))
    return 0


if __name__ == "__main__":
    sys.exit(main())
