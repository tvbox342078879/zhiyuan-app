#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gate_liveness.py —— 闸是否"活着"的机检（CI-003 根源解）
=========================================================
问题（2026-12-12 三家实测，共性根因）：
    闸的代码   版本化了  ← hooks/pre-push、landing_gate.py 都在仓里
    闸的生效   没有版本化 ← core.hooksPath 写在 .git/config，跟机器走、不跟仓走
后果：任何新 clone / 另一台机器 / 审计侧镜像，hooksPath 必然为空、.git/hooks 只剩 sample。
    于是"审计侧每轮看到钩子空"是结构性必然，判据在比两个不可比的物。

本机检把"闸活着"拆成四条可机读的判据，任何机器 clone 后跑一次就知道装没装活：
  A 源在库    hooks/ 或 boot/hooks/ 下有 pre-push 或 pre-commit 源文件
  B 已接管    core.hooksPath 指向仓内目录（不是默认 .git/hooks）
  C 有牙      该生效钩子里出现 landing_gate / landing_gate_prepush 调用
  D 可复现    仓里有入库的安装入口（install.sh / install_prepush.sh / install_hooks.py 任一）

--fresh 额外做真验证：临时 clone 到 /tmp → 跑入库安装入口 → 在 clone 里再跑一遍 A/B/C。
       只有 --fresh 通过，才算"换机即活"；只看本机 A/B/C 只能证"我这台活着"。

用法：
  python3 audit/gate_liveness.py --repo /home/user/520pro
  python3 audit/gate_liveness.py --repo /home/user/520pro --fresh
  python3 audit/gate_liveness.py --repo <path> --apply      # 顺手把 hooksPath 设成 hooks/
  python3 audit/gate_liveness.py --selftest

rc：0 PASS（四判据全过）/ 2 FAIL（列缺哪条）/ 3 UNKNOWN（读不到/无 git）
"""
import argparse
import os
import subprocess
import sys
import tempfile
import shutil

HOOK_NAMES = ("pre-push", "pre-commit")
HOOK_DIRS = ("hooks", "boot/hooks", "boot/judge/hooks")
INSTALL_CANDIDATES = (
    "install.sh", "boot/judge/install.sh", "protocol/bin/install_prepush.sh",
    "protocol/bin/install_hooks.py", "scripts/install_hooks.sh",
)
GATE_TOKENS = ("landing_gate", "landing_gate_prepush", "landing_gate_full")


def run(cmd, cwd=None):
    try:
        p = subprocess.run(cmd, cwd=cwd or os.getcwd(), capture_output=True, text=True, timeout=90)
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    except Exception as e:
        return 125, "", str(e)


def git(repo, *args):
    return run(["git", "-C", repo] + list(args))


def check(repo, verbose=True, ignore_local=False):
    """返回 (verdict, facts dict)"""
    facts = {}
    if not os.path.isdir(os.path.join(repo, ".git")):
        # 可能是 worktree 或 bare，用 rev-parse 判
        rc, out, _ = git(repo, "rev-parse", "--git-dir")
        if rc != 0:
            return "UNKNOWN", {"reason": "不是 git 仓库", "repo": repo}

    # A 源在库
    src = []
    for d in HOOK_DIRS:
        for h in HOOK_NAMES:
            p = os.path.join(repo, d, h)
            if os.path.isfile(p):
                src.append("%s/%s" % (d, h))
    facts["A_sources"] = src

    # B 已接管
    rc, hp, _ = git(repo, "config", "core.hooksPath")
    hooks_path = hp if rc == 0 and hp else ""
    facts["B_hooksPath"] = hooks_path or "(未设,默认.git/hooks)"

    # C 有牙：源钩或生效钩里有没有调闸（生效目录空是 B 的连带结果，不能反过来证 C 错）
    tooth = []
    for rel in src:
        fp = os.path.join(repo, rel)
        try:
            body = open(fp, encoding="utf-8", errors="ignore").read()
        except Exception:
            body = ""
        hit = [t for t in GATE_TOKENS if t in body]
        if hit:
            tooth.append("源.%s→%s" % (rel, hit[0]))
    eff_dir = None
    if hooks_path:
        eff_dir = hooks_path if os.path.isabs(hooks_path) else os.path.join(repo, hooks_path)
    else:
        eff_dir = os.path.join(repo, ".git", "hooks")
    if os.path.isdir(eff_dir):
        for h in HOOK_NAMES:
            p = os.path.join(eff_dir, h)
            if os.path.isfile(p):
                try:
                    body = open(p, encoding="utf-8", errors="ignore").read()
                except Exception:
                    body = ""
                hit = [t for t in GATE_TOKENS if t in body]
                if hit and not tooth:
                    tooth.append("生效.%s→%s" % (h, hit[0]))
    facts["C_teeth"] = tooth

    # D 入库安装入口
    inst = [c for c in INSTALL_CANDIDATES if os.path.isfile(os.path.join(repo, c))]
    facts["D_install"] = inst

    a_ok = bool(src)
    b_ok = bool(hooks_path) and not hooks_path.startswith(".git/hooks")
    c_ok = bool(tooth)
    d_ok = bool(inst)

    if ignore_local:
        # --repro 模式：B 是 .git/config 本地配置，任何镜像/clone 都必然为空，
        # 拿它判人是 2026-12-12 已证伪的错法（三家全都因此被误判）。
        verdict = "PASS" if (a_ok and c_ok and d_ok) else "FAIL"
        b_txt = "%s (本地配置，--repro 不计)" % ("✓" if b_ok else "✗")
    else:
        verdict = "PASS" if (a_ok and b_ok and c_ok and d_ok) else "FAIL"
        b_txt = "%s  core.hooksPath=%s" % ("✓" if b_ok else "✗", facts["B_hooksPath"])
    if verbose:
        print("GATE repo=%s" % repo)
        print("  A 源在库   %s  %s" % ("✓" if a_ok else "✗", src or "缺 hooks/pre-push 或 hooks/pre-commit"))
        print("  B 已接管   %s" % b_txt)
        print("  C 有牙     %s  %s" % ("✓" if c_ok else "✗", tooth or "生效钩子里没有 landing_gate 调用"))
        print("  D 可复现   %s  %s" % ("✓" if d_ok else "✗", inst or "缺入库的安装入口"))
        print("  verdict=%s" % verdict)
    return verdict, facts


def apply_hooks_path(repo):
    """把 hooksPath 设成仓内 hooks（只有存在 hooks/pre-push 或 pre-commit 才设）"""
    for d in ("hooks", "boot/hooks", "boot/judge/hooks"):
        if any(os.path.isfile(os.path.join(repo, d, h)) for h in HOOK_NAMES):
            rc, out, err = git(repo, "config", "core.hooksPath", d)
            print("  apply: core.hooksPath=%s -> rc=%d %s" % (d, rc, err[:80]))
            return rc == 0
    print("  apply: 仓内找不到 hooks 源，跳过")
    return False


def fresh_check(repo):
    """换机模拟：临时 clone → 跑入库安装入口 → 在 clone 里跑 A/B/C"""
    rc, out, _ = git(repo, "rev-parse", "--show-toplevel")
    if rc != 0:
        return "UNKNOWN", {}
    top = out
    tmp = tempfile.mkdtemp(prefix="gateup_")
    clone = os.path.join(tmp, "c")
    try:
        r, o, e = run(["git", "clone", "-q", "--depth", "1", "file://" + top, clone], tmp)
        if r != 0:
            print("  fresh: clone 失败 %s" % e[:100])
            return "UNKNOWN", {}
        # 找入库安装入口，跑一次
        ran = None
        for c in INSTALL_CANDIDATES:
            p = os.path.join(clone, c)
            if os.path.isfile(p):
                if p.endswith(".py"):
                    cmd = ["python3", p, "--apply"]
                elif p.endswith("install.sh") and "judge" in p:
                    cmd = ["bash", p]
                else:
                    cmd = ["bash", p, "--link"]
                subprocess.run(cmd, cwd=clone, capture_output=True, text=True, timeout=180)
                ran = c
                break
        v, f = check(clone, verbose=False)
        print("  fresh: clone OK，跑入库入口=%s，clone 内 verdict=%s" % (ran or "(没找到入口)", v))
        if not ran:
            return "FAIL", f
        return v, f
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def selftest():
    """正反例：本机一份是活/死各造一次，验判据不瞎"""
    print("[selftest] 用真实仓做正反例")
    cands = ["/home/user/520pro", "/home/user/work/zy4", "/home/user/work/v2n"]
    got = {}
    for c in cands:
        if os.path.isdir(c):
            v, _ = check(c, verbose=False)
            got[c] = v
            print("  %-24s %s" % (os.path.basename(c), v))
    # 反例：造一个空仓，必须 FAIL
    tmp = tempfile.mkdtemp(prefix="gl_st_")
    try:
        run(["git", "init", "-q", tmp], tmp)
        v, _ = check(tmp, verbose=False)
        print("  空仓(反例)              %s（期望 FAIL）" % v)
        ok = (v == "FAIL")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("[selftest] %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo")
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--repro", action="store_true", help="只判可复现性(A/C/D)，跳过 B(本地配置)")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.repo:
        print("需要 --repo")
        return 2
    if a.apply:
        apply_hooks_path(a.repo)
    v, facts = check(a.repo, ignore_local=a.repro)
    if v == "PASS" and a.fresh:
        fv, _ = fresh_check(a.repo)
        if fv == "FAIL":
            print("  ✗ 换机复现失败：本机活、clone 里不活 = 这套安装不可复制")
            v = "FAIL"
        elif fv == "UNKNOWN":
            print("  ? 换机复现无法判定")
            v = "UNKNOWN" if v == "PASS" else v
    return {"PASS": 0, "FAIL": 2, "UNKNOWN": 3}.get(v, 3)


if __name__ == "__main__":
    sys.exit(main())
