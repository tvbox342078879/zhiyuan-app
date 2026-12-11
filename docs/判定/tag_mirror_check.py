#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""双仓锁 · tag 镜像机检。

问题：交付仓（只读）与施工仓（可写）会漂。实测 `m0-d1` 打在施工仓（74b7cfb），
交付仓至今没有 —— 等于"证了但没进档"，判定记录随时可能被事后改写。
以前这一步全靠人记得，没人查。本脚本把"镜像"变成可机检。

三态判定（任一非 PASS 即 rc=1）：
  PASS     两仓同名 tag 指向同一 commit          （镜像完成）
  MISSING  交付仓没有该 tag                      （没进档 / 镜像漏了）
  DRIFT    两仓同名 tag sha 不同                 （两个"同一版"，最危险）
  UNBORN   施工仓也没有该 tag                     （还没交付，另算）

用法：
    python3 docs/判定/tag_mirror_check.py --tag m0-d1
    python3 docs/判定/tag_mirror_check.py --tag v0.2.64 --delivery <url|路径> --work <url|路径>
    python3 docs/判定/tag_mirror_check.py --selftest        # 本地两仓模拟，不联网

凭证：URL 里的 token 一律打码输出；也可设环境变量 GIT_TOKEN，脚本自动拼进 https 地址。
退出码：0 全部 PASS / selftest 成立；1 有缺口；2 参数或环境错误。
"""

import os
import re
import subprocess
import sys

DELIVERY = "https://github.com/tvbox342078879/zhiyuan-app-v2.git"
WORK = "https://github.com/tvbox342078879/zhiyuan-app-v2-work.git"


def mask(s):
    return re.sub(r"//[^/@]+@", "//***@", s or "")


def with_token(url):
    tok = os.environ.get("GIT_TOKEN") or os.environ.get("GH_TOKEN")
    if not tok:
        return url
    if url.startswith("https://") and "@" not in url.split("/")[2]:
        return "https://" + tok + "@" + url[len("https://"):]
    return url


def ls_tag(repo, tag):
    """返回 tag 指向的 commit sha（annotated 取 peeled），无 tag 返回 None。"""
    try:
        r = subprocess.run(
            ["git", "ls-remote", "--tags", with_token(repo),
             "refs/tags/%s" % tag, "refs/tags/%s^{}" % tag],
            capture_output=True, text=True, timeout=40,
            env=dict(os.environ, GIT_TERMINAL_PROMPT="0"),
        )
    except Exception as e:
        return "ERR:" + str(e)
    if r.returncode != 0:
        return "ERR:" + (r.stderr.strip().splitlines()[-1] if r.stderr.strip() else "ls-remote failed")
    peeled = plain = None
    for line in r.stdout.splitlines():
        parts = line.split()
        if len(parts) != 2:
            continue
        sha, ref = parts
        if ref.endswith("^{}"):
            peeled = sha
        elif ref == "refs/tags/" + tag:
            plain = sha
    return peeled or plain


def judge(delivery, work, tag):
    w = ls_tag(work, tag)
    d = ls_tag(delivery, tag)
    if isinstance(w, str) and w.startswith("ERR:"):
        return "ERROR", {"work": w, "delivery": d}
    if isinstance(d, str) and d.startswith("ERR:"):
        return "ERROR", {"work": w, "delivery": d}
    if w is None:
        return "UNBORN", {"work": None, "delivery": d}
    if d is None:
        return "MISSING", {"work": w, "delivery": None}
    if d != w:
        return "DRIFT", {"work": w, "delivery": d}
    return "PASS", {"work": w, "delivery": d}


def selftest():
    """反判据：本地造两仓，验证 MISSING / PASS / DRIFT 三态都能判出来。"""
    import tempfile
    ok = bad = 0

    def note(cond, label, detail=""):
        nonlocal ok, bad
        if cond:
            ok += 1
            print("  OK   %s %s" % (label, detail))
        else:
            bad += 1
            print("  MISS %s %s" % (label, detail))

    with tempfile.TemporaryDirectory() as td:
        def init(path):
            subprocess.run(["git", "init", "--bare", "-q", path], check=True)
            return path

        def make_commit(repo, msg):
            wt = os.path.join(td, "_wt_" + os.path.basename(repo))
            if not os.path.isdir(wt):
                subprocess.run(["git", "init", "-q", wt], check=True)
                subprocess.run(["git", "-C", wt, "-c", "user.name=t", "-c", "user.email=t@l",
                                "checkout", "-q", "-b", "main"], check=True)
                open(os.path.join(wt, "a.txt"), "w").write("x\n")
                subprocess.run(["git", "-C", wt, "add", "a.txt"], check=True)
            subprocess.run(["git", "-C", wt, "-c", "user.name=t", "-c", "user.email=t@l",
                            "commit", "-q", "--allow-empty", "-m", msg], check=True)
            subprocess.run(["git", "-C", wt, "push", "-q", repo, "main"], check=True)
            sha = subprocess.run(["git", "-C", wt, "rev-parse", "HEAD"],
                                 capture_output=True, text=True).stdout.strip()
            subprocess.run(["git", "-C", wt, "tag", "-f", msg, sha], check=True)
            subprocess.run(["git", "-C", wt, "push", "-q", "-f", repo, "refs/tags/" + msg], check=True)
            return sha

        delivery, work = init(os.path.join(td, "d.git")), init(os.path.join(td, "w.git"))
        sha1 = make_commit(work, "t1")
        st, det = judge(delivery, work, "t1")
        note(st == "MISSING", "交付仓缺 tag → MISSING", "(%s)" % st)

        make_commit(delivery, "t1")
        st, det = judge(delivery, work, "t1")
        note(st == "PASS", "两仓同 sha → PASS", "(%s)" % st)

        make_commit(delivery, "t2")
        st, det = judge(delivery, work, "t2" if False else "t1")
        note(st == "PASS", "交付仓多一个提交但 tag 未动 → 仍 PASS", "(%s)" % st)

        # 造漂移：交付仓把 t1 打到另一个提交
        wt = os.path.join(td, "dwt")
        subprocess.run(["git", "clone", "-q", delivery, wt], check=True)
        open(os.path.join(wt, "b.txt"), "w").write("y\n")
        subprocess.run(["git", "-C", wt, "-c", "user.name=t", "-c", "user.email=t@l", "add", "b.txt"], check=True)
        subprocess.run(["git", "-C", wt, "-c", "user.name=t", "-c", "user.email=t@l",
                        "commit", "-q", "-m", "drift"], check=True)
        subprocess.run(["git", "-C", wt, "tag", "-f", "t1"], check=True)
        subprocess.run(["git", "-C", wt, "push", "-q", "-f", "origin", "refs/tags/t1"], check=True)
        st, det = judge(delivery, work, "t1")
        note(st == "DRIFT", "两仓同 tag 不同 sha → DRIFT", "(%s)" % st)

        st, det = judge(delivery, work, "nope")
        note(st == "UNBORN", "施工仓也没有 → UNBORN", "(%s)" % st)

    print("SELFTEST 通过=%d 不符=%d" % (ok, bad))
    return 0 if bad == 0 else 1


def arg(name, default=None):
    a = sys.argv
    return a[a.index(name) + 1] if name in a else default


def main():
    if "--selftest" in sys.argv:
        return selftest()
    tag = arg("--tag")
    if not tag:
        print("用法：--tag <tag名> [--delivery URL] [--work URL]  |  --selftest")
        return 2
    delivery = arg("--delivery", DELIVERY)
    work = arg("--work", WORK)
    st, det = judge(delivery, work, tag)
    print("tag=%s" % tag)
    print("  施工仓 %s  %s" % (mask(work), det["work"]))
    print("  交付仓 %s  %s" % (mask(delivery), det["delivery"]))
    msg = {
        "PASS": "镜像完成，两仓同 sha",
        "MISSING": "交付仓没有该 tag —— 没进档，48 小时内补镜像",
        "DRIFT": "两仓同 tag 不同 sha —— 判定记录可能被改写，立即停并排查",
        "UNBORN": "施工仓也没有该 tag —— 尚未交付，不是镜像问题",
        "ERROR": "取不到远端（凭证/网络），无法判定",
    }[st]
    print("结论：%s —— %s" % (st, msg))
    return 0 if st == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
