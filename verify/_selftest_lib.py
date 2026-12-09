#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""selftest 公共夹具（B3·2026-12-09）：给 verify/*.py 的正反变异自检提供统一原语。

闸多是顶层脚本（import 即跑，无 main），不能靠 import 调用——本库把脚本连同输入
一起复制到影子目录运行，使脚本内 ROOT=影子根：真输入跑一次断 rc，按 mutator 篡改
副本后再跑一次断 rc。两个 rc 都断言：真须 == expect_good，篡改须 != expect_good。

闸自身若以 __file__ 计算 ROOT，复制到影子 verify/<name>.py 后自动指向影子根。
用法（闸文件末尾加 --selftest 分支）：
    from _selftest_lib import dual
    sys.exit(dual(script=__file__, files=[...], mutator=lambda d: ..., expect_good=0))
"""
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def dual(script, files, mutator, expect_good=0, timeout=120, label="", dirs=None, pre_fn=None, args=None):
    """影子目录跑真/假两份输入，断言两个 rc。
    script: 闸脚本绝对路径（通常 __file__）
    files:  [(仓内相对路径, 影子内相对路径)]；影子内路径决定脚本读取位置。
             脚本自身自动复制到 影子/verify/<basename>。
    mutator: fn(shadow_root) -> None，篡改影子副本使其应判红
    expect_good: 真输入期望 rc（多数闸=0）
    返回 0=自检通过（真绿且篡改红）/ 1=自检失败
    """
    name = label or os.path.basename(script)
    print(f"=== {name} 正反变异自检 ===")
    tmp = tempfile.mkdtemp(prefix="st_")
    try:
        script_dst = os.path.join(tmp, "verify", os.path.basename(script))
        os.makedirs(os.path.dirname(script_dst), exist_ok=True)
        shutil.copy2(script, script_dst)
        shutil.copy2(os.path.join(ROOT, "verify", "_selftest_lib.py"),
                     os.path.join(tmp, "verify", "_selftest_lib.py"))
        for src_rel, dst_rel in files:
            src = os.path.join(ROOT, src_rel)
            dst = os.path.join(tmp, dst_rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if os.path.isfile(src):
                shutil.copy2(src, dst)
            else:
                open(dst, "w").write("")
        for src_rel, dst_rel in (dirs or []):
            src = os.path.join(ROOT, src_rel)
            dst = os.path.join(tmp, dst_rel)
            if os.path.isdir(src):
                if os.path.exists(dst):
                    shutil.rmtree(dst)
                shutil.copytree(src, dst)

        def run():
            # 子进程必须去掉 --selftest，否则递归触发自检分支而非闸的正常路径
            child_args = [a for a in (args or []) if a != "--selftest"]
            p = subprocess.run([sys.executable, script_dst] + child_args, cwd=tmp,
                               capture_output=True, text=True, timeout=timeout)
            return p.returncode, (p.stdout or "") + (p.stderr or "")

        if pre_fn:
            pre_fn(tmp)
        rc_good, out_good = run()
        ok_good = (rc_good == expect_good)
        print(f"[正向] 真输入 rc={rc_good} 期望{expect_good}：{'OK' if ok_good else 'FAIL'}")
        if not ok_good:
            print("  正向输出:", out_good.strip()[:300])

        mutator(tmp)
        rc_bad, out_bad = run()
        ok_bad = (rc_bad != expect_good)
        print(f"[反向] 篡改输入 rc={rc_bad} 期望≠{expect_good}：{'OK' if ok_bad else 'FAIL'}")
        if not ok_bad:
            print("  反向输出:", out_bad.strip()[:300])

        if ok_good and ok_bad:
            print("SELFTEST PASS：真绿篡改红，闸非摆设")
            return 0
        print("SELFTEST FAIL")
        return 1
    except Exception as e:
        print(f"SELFTEST FAIL 异常：{e}")
        return 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
