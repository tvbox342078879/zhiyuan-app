#!/usr/bin/env python3
# R1 锚点：B-03 双向对账。开工首屏必须报「领先 A / 落后 B」两个数。
# 用法: preflight_ledger.py [repo] [--remote origin] [--branch main] [--no-fetch] [--allow-shallow]
# 输出: PREFLIGHT 领先=<A> 落后=<B> (<remote>/<branch>)
# rc:   0 通过 / 2 BLOCK(落后>0，禁开工) / 3 UNKNOWN(拉不到远端或浅克隆)
import subprocess
import os
import sys
import argparse


def run(cmd, cwd):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return p.returncode, p.stdout.strip(), p.stderr.strip()


# B3 selftest 在 main 之前拦截
if "--selftest" in sys.argv:
    import os as _os, subprocess as _sp, pathlib as _pl
    _os.sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
    from _selftest_lib import dual
    def _pre(d):
        _sp.run(["git","init","-q"],cwd=d)
        open(d+"/README.md","w").write("x")
        _sp.run(["git","add","."],cwd=d)
        _sp.run(["git","-c","user.email=t@t","-c","user.name=t","commit","-qm","init"],cwd=d)
        _sp.run(["git","remote","add","origin",d],cwd=d)
        ref=d+"/.git/refs/remotes/origin/main"
        _pl.Path(ref).parent.mkdir(parents=True,exist_ok=True)
        sha=_sp.run(["git","rev-parse","HEAD"],cwd=d,capture_output=True,text=True).stdout.strip()
        _pl.Path(ref).write_text(sha+"\n")
    def _bad(d):
        _pl.Path(d+"/.git/refs/remotes/origin/main").unlink(missing_ok=True)
    sys.exit(dual(__file__, [], _bad, expect_good=0, pre_fn=_pre,
                  args=[".","--no-fetch"]))

def main():

    ap = argparse.ArgumentParser()
    ap.add_argument("repo", nargs="?", default=".")
    ap.add_argument("--remote", default="origin")
    ap.add_argument("--branch", default="main")
    ap.add_argument("--no-fetch", action="store_true")
    ap.add_argument("--allow-shallow", action="store_true")
    a = ap.parse_args()

    rc, out, _ = run(["git", "rev-parse", "--show-toplevel"], a.repo)
    if rc != 0:
        print("UNKNOWN 不是 git 仓：%s｜需要条件：给出仓路径" % a.repo)
        return 3

    out = run(["git", "rev-parse", "--is-shallow-repository"], a.repo)[1]
    if out == "true" and not a.allow_shallow:
        print("UNKNOWN 浅克隆(shallow)：领先/落后计数不可信｜需要条件：git fetch --unshallow 成功后重跑")
        return 3

    if not a.no_fetch:
        rc, _, err = run(["git", "fetch", "--quiet", a.remote, a.branch], a.repo)
        if rc != 0:
            rc2, out2, _ = run(["git", "ls-remote", a.remote, "refs/heads/%s" % a.branch], a.repo)
            if rc2 != 0 or not out2:
                tail = err.splitlines()[-1] if err else "no output"
                print("UNKNOWN 拉不到远端(%s/%s)：%s｜落后量未知｜需要条件：网络/DNS/凭证恢复后重跑"
                      % (a.remote, a.branch, tail))
                return 3

    ref = "%s/%s" % (a.remote, a.branch)
    rc, _, _ = run(["git", "rev-parse", "--verify", "--quiet", ref], a.repo)
    if rc != 0:
        print("UNKNOWN 无本地跟踪引用 %s｜需要条件：先 fetch 该分支" % ref)
        return 3

    A = int(run(["git", "rev-list", "--count", "%s..HEAD" % ref], a.repo)[1] or 0)
    B = int(run(["git", "rev-list", "--count", "HEAD..%s" % ref], a.repo)[1] or 0)
    print("PREFLIGHT 领先=%d 落后=%d (%s)" % (A, B, ref))
    if B > 0:
        print("BLOCK 落后 %d 个提交：先判是否需要 merge，禁开工" % B)
        return 2
    print("PASS 双向对账完成")
    return 0


if __name__ == "__main__":
    sys.exit(main())
