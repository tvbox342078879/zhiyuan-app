#!/usr/bin/env python3
"""sync_guard.py —— 取证前必须先跑的同步闸。

背景（2026-12-12）：
  施工方连续两份取证报告，把"本机镜像没 fetch"写成"生态缺陷""纸面 PASS 铁证造假"。
  根因是取证前没量 ahead/behind，旧快照被当成真值。另有 grep 中文路径踩 git quotepath
  （目录名被转 \\344\\272\\244… 八进制），命中 0 却不报错，三态塌成"没问题"。

用法：
  python3 protocol/bin/sync_guard.py --repo <path> [--fetch]
  python3 protocol/bin/sync_guard.py --all [--fetch]

输出：
  SYNC  <proj>  CLEAN/STALE  ahead=N behind=M  HEAD=xxxx  origin/main=yyyy
  CLEAN → rc=0    STALE → rc=3（不许出缺陷结论）    UNKNOWN → rc=4

纪律：
  1. SYNC=STALE 时，任何"缺陷 / 造假 / 未交付"结论一律不成立，只能写"本机未同步，结论待复"。
  2. 任何按路径的 git 匹配都要带 -c core.quotepath=false。
"""
import argparse, os, subprocess, sys

QP = ["-c", "core.quotepath=false"]  # 全局纪律：路径匹配一律关转义


def git(args, cwd):
    try:
        return subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True, timeout=90)
    except Exception as e:  # noqa
        class R:
            returncode, stdout, stderr = 9, "", str(e)
        return R()


def probe(path, do_fetch=False):
    d = {"path": path or "-", "state": "UNKNOWN", "ahead": None, "behind": None,
         "head": "-", "om": "-", "rc": 4, "note": ""}
    if not path:
        d["note"] = "路径为空（解析空靶）"
        return d
    if not os.path.isdir(os.path.join(path, ".git")):
        d["note"] = "不是 git 仓"
        return d
    if do_fetch:
        git(QP + ["fetch", "origin", "--quiet"], path)
    h = git(["rev-parse", "--short", "HEAD"], path)
    # 远端真值用 ls-remote 直取：本地 origin/main 可能是过期的 remote-tracking ref，
    # push 成功后立刻量会误报"ahead 1"（实测 2026-12-12 AppV2 ad426a7→38686c4 已推成却报 STALE）
    lr = git(["ls-remote", "origin", "refs/heads/main"], path)
    o = None
    if lr.returncode == 0 and lr.stdout.strip():
        d["om"] = lr.stdout.split()[0][:7]
    else:
        o = git(QP + ["rev-parse", "--short", "origin/main"], path)
        if o.returncode == 0:
            d["om"] = o.stdout.strip()
    if not d["om"] or d["om"] == "-":
        d["note"] = "取不到远端 main（未 add remote 或无凭据）"
        return d
    d["head"] = h.stdout.strip()
    if d["head"] == d["om"]:
        d["ahead"], d["behind"], d["state"], d["rc"] = "0", "0", "CLEAN", 0
        return d
    c = git(["rev-list", "--left-right", "--count", "HEAD...%s" % d["om"]], path)
    if c.returncode != 0:
        d["note"] = "本地无远端该提交对象（需 fetch）"
        d["state"] = "STALE"
        return d
    parts = c.stdout.split()
    d["ahead"], d["behind"] = parts[0], parts[1]
    if d["ahead"] == "0" and d["behind"] == "0":
        d["state"], d["rc"] = "CLEAN", 0
    else:
        d["state"], d["rc"] = "STALE", 3
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--fetch", action="store_true")
    a = ap.parse_args()

    targets = {}
    if a.repo:
        targets[os.path.basename(a.repo.rstrip("/"))] = a.repo
    if a.all or not a.repo:
        proto = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # protocol/bin -> protocol
        if proto not in sys.path:
            sys.path.insert(0, proto)
        try:
            import repo_resolve as rr
            for p in rr.projects():
                targets[p] = rr.resolve(p)[0] or ""
        except Exception as e:  # noqa
            print("SYNC  无法加载 repo_resolve: %s" % e)
            return 4

    worst, rows = 0, []
    for name, path in targets.items():
        d = probe(path, a.fetch)
        worst = max(worst, d["rc"])
        rows.append((name, d))

    print("%-8s %-7s %-13s %-8s %-9s %s" % ("SYNC", "proj", "state", "HEAD", "origin", "ahead/behind"))
    for name, d in rows:
        ab = "%s/%s" % (d["ahead"], d["behind"]) if d["ahead"] is not None else (d["note"] or "-")
        print("%-8s %-7s %-13s %-8s %-9s %s" % ("SYNC", name, d["state"], d["head"], d["om"], ab))

    if worst == 0:
        print("SYNC=ALL-CLEAN —— 全部 0/0，可以出结论")
    elif worst == 3:
        print("SYNC=STALE —— 有仓未同步。此时任何「缺陷/造假/未交付」结论不成立，只能写「本机未同步，结论待复」")
    else:
        print("SYNC=UNKNOWN —— 有仓读不到，先修路径再谈判据")
    return worst


if __name__ == "__main__":
    sys.exit(main())
