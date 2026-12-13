#!/usr/bin/env python3
"""core-8 三份一致性机检（INSTR-iAn-20261213-121）。

真源（主本）：boot/rules/core-8.md
只读副本：docs/core-8.md、boot/judge/通用层/rules/core-8.md
副本须从主本派生、头部带自动生成声明（含主本 sha256 前16位）；正文（剥离声明行后）
与主本逐字节一致。三份正文 sha 不一致即红，报文写清哪份偏离、偏在哪个条目号。

判据：Z1 三份正文 sha 相同 / Z3 副本声明在位 / Z4 篡改副本即红、改回即绿 / Z5 主本不动。
用法：python3 verify/core8_sync_check.py [--repo <仓根>]
rc：0 全一致；1 有偏离；2 用法/环境错（fail-closed）。
"""
import sys
import os
import re
import hashlib
import argparse

MASTER = os.path.join('boot', 'rules', 'core-8.md')
COPIES = [
    os.path.join('docs', 'core-8.md'),
    os.path.join('boot', 'judge', '通用层', 'rules', 'core-8.md'),
]
DECL = re.compile(r'^> \[自动生成\] .*$'.encode('utf-8'))


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def body(raw: bytes) -> bytes:
    """剥离副本头部的自动生成声明行（只剥紧邻顶部的连续声明），得规则正文。"""
    out = []
    skip_blank = False  # 仅剥声明行后紧跟的那一个分隔空行
    lines = raw.splitlines(keepends=True)
    for line in lines:
        if DECL.match(line.rstrip(b'\r\n')):
            skip_blank = True
            continue
        if skip_blank and line.strip() == b'':
            skip_blank = False
            continue
        skip_blank = False
        out.append(line)
    return b''.join(out)


def items(text: str):
    """抽 B-xx / Mx 条目号集合，用于定位偏离在哪个条目。"""
    s = set(re.findall(r'\bB-\d{2}\b', text))
    s |= set(re.findall(r'\bM[1-7]\b', text))
    # 「条目已扩到 B-20」里的条数声明单独抓，用于报版本差
    m = re.search(r'条目已扩到\s*(B-\d+)', text)
    return s, (m.group(1) if m else None)


def check(repo: str):
    res = []
    mp = os.path.join(repo, MASTER)
    if not os.path.isfile(mp):
        print('[CORE8-SYNC] BLOCK 主本缺失：%s（fail-closed）' % MASTER)
        return 2
    mb = open(mp, 'rb').read()
    mh = sha(mb)
    mtxt = mb.decode('utf-8', 'replace')
    mitems, mcount = items(mtxt)
    print('[CORE8-SYNC] 主本 %s 正文sha=%s 条数声明=%s' % (MASTER, mh[:16], mcount or '未识别'))
    bad = 0
    for rel in COPIES:
        p = os.path.join(repo, rel)
        if not os.path.isfile(p):
            print('[CORE8-SYNC] %s ✗ 副本缺失' % rel)
            bad += 1
            continue
        raw = open(p, 'rb').read()
        first = raw.splitlines()
        decl_b = next((l for l in first if DECL.match(l)), None)
        decl = decl_b.decode('utf-8', 'replace') if decl_b else None
        cb = body(raw)
        ch = sha(cb)
        ok = (ch == mh)
        # 声明里须含主本 sha 前16位
        decl_ok = bool(decl and mh[:16] in decl)
        print('[CORE8-SYNC] %s 正文sha=%s %s 声明=%s' % (
            rel, ch[:16], '✓' if ok else '✗偏离', '✓含主本sha' if decl_ok else '✗缺失/不符'))
        if not ok:
            bad += 1
            ctxt = cb.decode('utf-8', 'replace')
            citems, ccount = items(ctxt)
            diff = sorted((mitems | citems) - (mitems & citems))
            detail = []
            if mcount != ccount:
                detail.append('条数声明 主本=%s 副本=%s' % (mcount, ccount))
            if diff:
                detail.append('条目号差异=%s' % ','.join(diff))
            print('[CORE8-SYNC]   → 偏离点：%s' % ('；'.join(detail) if detail else '条目号一致，正文其它字节偏离（见 diff）'))
        if not decl_ok:
            bad += 1
    rc = 1 if bad else 0
    print('[CORE8-SYNC] 汇总：%s rc=%d 主本sha16=%s' % ('PASS' if rc == 0 else 'BLOCK', rc, mh[:16]))
    return rc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default=os.getcwd())
    a = ap.parse_args()
    if not os.path.isdir(a.repo):
        print('BLOCK 仓根不存在：%s' % a.repo)
        return 2
    return check(os.path.abspath(a.repo))


if __name__ == '__main__':
    sys.exit(main())
