#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""landing_guard.py —— 落点闸（INSTR-095 / 落点错位第 3 次防复发 / D-37 机制化）。

## 定性
087/090/091/094 四轮里，"合 main"是动作，"是否在 main"是事实。
此前靠单里写"已交"，没有东西替施工方查"这个 sha 现在在不在 origin/main 祖先链"。
本件把它做成机检：commit sha 是否在目标 ref 祖先链上 → 判 rc，不在就 BLOCK。
**不靠人记得跑一遍 git，靠 merge-base 判定。**

## 输入 / 返回码（令 §2 ①-⑤）
  python3 verify/landing_guard.py <sha> [<sha> ...] [--ref origin/main] [--repo ROOT]
  python3 verify/landing_guard.py --selftest

  --ref   目标 ref，默认 origin/main
  --repo  git 仓根，默认本文件上两级
  多 sha：逐个判，任一 BLOCK → 整体 rc=2；任一取不到 → 整体 rc=3（fail-closed 优先）；
          全 OK → rc=0。多 sha 场景让一张单可一次核多个落点声明。

  rc=0  [LANDING-OK]    <sha> 在 <ref>（<短 sha>）
  rc=2  [LANDING-BLOCK] <sha> 不在 <ref> 祖先链，实际在：<命中分支列表>   ← 令 §2③ 形状
  rc=3  [LANDING-ERROR] <sha> 取不到（不存在/未 fetch/<ref>无引用）         ← fail-closed，不许当通过

  判据：git merge-base --is-ancestor <sha> <ref>（rc=0 在链 / 1 不在 / 128 取不到）。

## selftest（令 §2⑥，三例真跑真判，自建临时仓，不碰真仓）
  python3 verify/landing_guard.py --selftest
  例1 在链上 → 0；例2 只在 feat → 2；例3 sha 不存在 → 3。
  每例真起一个临时 git 仓（git init + commit + branch），调真实判定函数，
  对拍期望 rc，输出 ok/fail 计数；全过 rc=0，任一挂 rc=1。
"""
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_REF = 'origin/main'


def _git(repo, *args):
    """在 repo 跑 git，返回 (rc, stdout.strip(), stderr.strip())。"""
    try:
        p = subprocess.run(['git', '-C', repo] + list(args),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           text=True, timeout=60)
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    except Exception as e:  # git 不存在 / 超时 → fail-closed
        return 128, '', str(e)


def check(shas, ref=DEFAULT_REF, repo=ROOT):
    """判一批 sha 是否在 ref 祖先链。返回 (rc, 行列表)。
    rc 优先级：3(取不到) > 2(不在) > 0(全在)。"""
    if isinstance(shas, str):
        shas = [shas]
    lines, has_block, has_error = [], False, False

    # 先确认 ref 可取（未 fetch / 无此 ref → fail-closed）
    rrc,Rout,_ = _git(repo, 'rev-parse', '--verify', '--quiet', ref)
    if rrc != 0:
        return 3, ['[LANDING-ERROR] ref %s 取不到（未 fetch 或无此引用）→ fail-closed' % ref]

    ref_short = Rout[:7] if Rout else ref
    for sha in shas:
        # 取不到 sha（不存在）→ 3
        erc,_,_ = _git(repo, 'cat-file', '-e', sha + '^{commit}')
        if erc != 0:
            lines.append('[LANDING-ERROR] %s 取不到（对象不存在/非 commit）→ fail-closed' % sha)
            has_error = True
            continue
        # 祖先链判定
        rc,_,_ = _git(repo, 'merge-base', '--is-ancestor', sha, ref)
        if rc == 0:
            lines.append('[LANDING-OK] %s 在 %s（%s）' % (sha, ref, ref_short))
        elif rc == 1:
            crc, branches, _ = _git(repo, 'branch', '-r', '--contains', sha)
            hit = branches.replace('\n', ', ').strip() if crc == 0 and branches else '(无远端分支命中)'
            lines.append('[LANDING-BLOCK] %s 不在 %s 祖先链，实际在：%s' % (sha, ref, hit))
            has_block = True
        else:
            lines.append('[LANDING-ERROR] %s 判据异常（merge-base rc=%d）→ fail-closed' % (sha, rc))
            has_error = True

    if has_error:
        return 3, lines
    if has_block:
        return 2, lines
    return 0, lines


def _selftest():
    """三例真跑：自建临时仓，调 check()，对拍 rc。不碰真仓、不联网。"""
    results = []

    with tempfile.TemporaryDirectory(prefix='landing_selftest_') as d:
        repo = d
        _git(repo, 'init', '-q')
        _git(repo, 'config', 'user.email', 'selftest@local')
        _git(repo, 'config', 'user.name', 'selftest')

        def commit(msg):
            with open(os.path.join(repo, 'f.txt'), 'a', encoding='utf-8') as f:
                f.write(msg + '\n')
            _git(repo, 'add', 'f.txt')
            _git(repo, 'commit', '-q', '-m', msg)
            rc, out, _ = _git(repo, 'rev-parse', 'HEAD')
            return out

        # 建 main 链：c1 -> c2；feat 链：c1 -> c3（c3 不在 main）
        c1 = commit('c1')
        _git(repo, 'branch', 'main')
        _git(repo, 'update-ref', 'refs/remotes/origin/main', c1)
        c2 = commit('c2')
        _git(repo, 'update-ref', 'refs/remotes/origin/main', c2)
        _git(repo, 'checkout', '-q', '-b', 'feat', c1)
        c3 = commit('c3')

        # 例1：c2 在 origin/main → rc=0
        rc1, lines1 = check([c2], 'origin/main', repo)
        results.append(('例1 在链上→0', rc1, 0, lines1))
        # 例2：c3 只在 feat → rc=2
        rc2, lines2 = check([c3], 'origin/main', repo)
        results.append(('例2 只在feat→2', rc2, 2, lines2))
        # 例3：不存在的 sha → rc=3
        rc3, lines3 = check(['0' * 40], 'origin/main', repo)
        results.append(('例3 sha不存在→3', rc3, 3, lines3))

    ok = fail = 0
    for name, got, want, lines in results:
        flag = '✓' if got == want else '✗'
        if got == want:
            ok += 1
        else:
            fail += 1
        print('  %s %s rc=%d（期望 %d）' % (flag, name, got, want))
        for ln in lines:
            print('      ' + ln)
    print('landing_guard selftest: %d ok / %d fail' % (ok, fail))
    return 0 if fail == 0 else 1


def _parse(argv):
    shas, ref, repo, selftest = [], DEFAULT_REF, ROOT, False
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == '--selftest':
            selftest = True
        elif a == '--ref' and i + 1 < len(argv):
            i += 1
            ref = argv[i]
        elif a == '--repo' and i + 1 < len(argv):
            i += 1
            repo = argv[i]
        elif a in ('-h', '--help'):
            print(__doc__)
            sys.exit(0)
        elif a.startswith('--'):
            print('[LANDING-ERROR] 未知参数 %s' % a, file=sys.stderr)
            sys.exit(3)
        else:
            shas.append(a)
        i += 1
    return shas, ref, repo, selftest


def main():
    shas, ref, repo, selftest = _parse(sys.argv[1:])
    if selftest:
        return _selftest()
    if not shas:
        print('[LANDING-ERROR] 未给 sha（用法见 --help）→ fail-closed', file=sys.stderr)
        return 3
    rc, lines = check(shas, ref, repo)
    for ln in lines:
        print(ln)
    return rc


if __name__ == '__main__':
    sys.exit(main())
