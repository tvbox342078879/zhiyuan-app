#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""未定义名字闸（v0.6.1 根治 NameError 溜进包 · S-02 机制级）。

背景：v0.5.9 引入 HLS 分支时写了 timeout=timeout（cmd_pan_fetch 作用域无此变量），
py_compile 不报（Python 动态名字运行期才解析）、test_dl_engine 单测没覆盖 HLS 调用处
的实参求值 → NameError 一路打进 v0.5.9/v0.6.0 两个包，真机 HLS 从未跑通却全绿出包。
本闸用 pyflakes 静态扫，只拦 "undefined name"（真正的运行期 NameError 来源），
忽略 unused import / 占位符数量等历史债（非阻断）。出包前置，rc=1 拦下。

用法：python3 verify/undefined_check.py   # 全绿 rc=0
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if "--selftest" in sys.argv:
    sys.path.insert(0, os.path.join(ROOT, "verify"))
    from _selftest_lib import dual
    def _bad(d):
        p = d + "/app/src/main/python/hls_engine.py"
        with open(p, "a", encoding="utf-8") as f:
            f.write('\n__selftest_undefined_name__\n')
    sys.exit(dual(__file__, [
        ("app/src/main/python/pan_shim.py", "app/src/main/python/pan_shim.py"),
        ("app/src/main/python/hls_engine.py", "app/src/main/python/hls_engine.py"),
        ("app/src/main/python/dl_engine.py", "app/src/main/python/dl_engine.py"),
    ], _bad, expect_good=0))

FILES = [
    "app/src/main/python/pan_shim.py",
    "app/src/main/python/hls_engine.py",
    "app/src/main/python/dl_engine.py",
]


def main():
    bad = []
    for rel in FILES:
        path = os.path.join(ROOT, rel)
        if not os.path.isfile(path):
            bad.append(f"{rel}: 文件缺失")
            continue
        try:
            p = subprocess.run(
                [sys.executable, "-m", "pyflakes", path],
                cwd=ROOT, capture_output=True, text=True, timeout=120,
            )
        except FileNotFoundError:
            print("undefined_check：SKIP 环境无 pyflakes（软降级，非真绿）")
            return 0
        out = (p.stdout or "") + (p.stderr or "")
        for line in out.splitlines():
            if "undefined name" in line:
                bad.append(f"{rel}: {line.strip()}")
    if bad:
        print("undefined_check：FAIL 未定义名字（运行期 NameError 风险）：")
        for b in bad:
            print("  " + b)
        return 1
    print(f"undefined_check：PASS {len(FILES)} 个 Python 文件无 undefined name")
    return 0


if __name__ == "__main__":
    sys.exit(main())
