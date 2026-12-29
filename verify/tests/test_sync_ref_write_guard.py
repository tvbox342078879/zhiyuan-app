#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""RULEGUARD R-4 护栏：全文仓（iAn）禁裸调 sync_ref.py --write。

纪律（INSTR-iAn-20261230-RULEGUARD §段一 3）：
  本仓只许 `python3 protocol/bin/sync_ref.py --check`；
  要清零 drift 只许 `--from-git <真源仓目录>@<rev> --write`，禁裸 `--write`
  （裸写会拿本地正文重算指纹，正文一漂就把漂移值固化为「官方值」）。

扫描范围：本仓脚本与 git 钩子（protocol/bin、scripts、hooks、boot/judge/hooks、.git/hooks）。
排除注释、单行引号字符串、三引号 docstring/提示语。
自带正反自检：构造裸调用须检出，构造 --from-git ... --write 须放行。

用法：python3 verify/tests/test_sync_ref_write_guard.py  (PASS rc=0 / FAIL rc=1)
"""
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCAN_DIRS = ["protocol/bin", "scripts", "hooks", "boot/judge/hooks", ".git/hooks"]
CALL_RE = re.compile(r"(?:^|[\s;|&])(?:\S*/)?sync_ref\.py(?:\s|$)")
WRITE_RE = re.compile(r"(?<![\w-])--write\b")
INLINE_QUOTE_RE = re.compile(r'"[^"\n]*"|\'[^\'\n]*\'')
TRIPLE_RE = re.compile(r'"""|\'\'\'')
EXT_OK = (".sh", ".py", ".bash")


def strip_inline(s):
    s = INLINE_QUOTE_RE.sub("", s)
    if s.lstrip().startswith("#"):
        return ""
    return s


def strip_noncode(text):
    """剔除注释、引号字面量与三引号块，只留真实命令形态。"""
    out = []
    in_doc = None
    for line in text.splitlines():
        if in_doc:
            if in_doc in line:
                in_doc = None
            out.append("")
            continue
        m = TRIPLE_RE.search(line)
        if m:
            delim = m.group(0)
            before = line[:m.start()]
            rest = line[m.end():]
            end = rest.find(delim)
            if end < 0:
                in_doc = delim
                out.append(strip_inline(before))
            else:
                out.append(strip_inline(before + rest[end + len(delim):]))
            continue
        out.append(strip_inline(line))
    return out


def scan_text(text, label):
    hits = []
    for lineno, line in enumerate(strip_noncode(text), 1):
        if CALL_RE.search(line) and WRITE_RE.search(line) and "--from-git" not in line:
            hits.append("%s:%d: %s" % (label, lineno, line.strip()))
    return hits


def scan_repo(root):
    hits = []
    for d in SCAN_DIRS:
        base = os.path.join(root, d)
        if not os.path.isdir(base):
            continue
        for dirpath, _, names in os.walk(base):
            for name in sorted(names):
                if name.endswith(".sample") or not name.endswith(EXT_OK):
                    continue
                p = os.path.join(dirpath, name)
                try:
                    txt = open(p, encoding="utf-8").read()
                except Exception:
                    continue
                hits.extend(scan_text(txt, os.path.relpath(p, root)))
    return hits


def main():
    errs = []
    hits = scan_repo(ROOT)
    for h in hits:
        errs.append("裸写调用：" + h)

    # 自检：证明断言有检测力，不是恒绿
    with tempfile.TemporaryDirectory() as td:
        bad = os.path.join(td, "bad.sh")
        open(bad, "w", encoding="utf-8").write(
            "# python3 protocol/bin/sync_ref.py --write\n"
            "python3 protocol/bin/sync_ref.py --write\n")
        if not scan_text(open(bad, encoding="utf-8").read(), "bad.sh"):
            errs.append("自检失败：裸 --write 未被检出（断言失效）")
        ok = os.path.join(td, "ok.sh")
        open(ok, "w", encoding="utf-8").write(
            "python3 protocol/bin/sync_ref.py --from-git /workspace/520pro@d01d8d8 --write\n"
            "python3 protocol/bin/sync_ref.py --check\n")
        if scan_text(open(ok, encoding="utf-8").read(), "ok.sh"):
            errs.append("自检失败：--from-git ... --write 或 --check 被误报")

    if errs:
        for e in errs:
            print("  ✗ " + e)
        print("SYNC_REF_WRITE_GUARD_FAIL")
        return 1
    print("  ✓ 扫描 %s：裸 sync_ref.py --write 0 处" % ", ".join(SCAN_DIRS))
    print("  ✓ 正反自检通过（裸写检出 / --from-git 与 --check 放行）")
    print("SYNC_REF_WRITE_GUARD_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
