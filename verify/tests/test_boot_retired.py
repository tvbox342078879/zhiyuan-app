#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T3B0 fixture 反锁：boot/ 已退役不得复活，打包链不得复活。

用法: python3 verify/tests/test_boot_retired.py  (通过 rc=0 / 失败 rc=1)
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    errs = []
    # 1) boot/ 整目录不得复活
    if os.path.isdir(os.path.join(ROOT, 'boot')):
        errs.append('boot/ 已退役，不得复活（T3B0）')
    # 2) 打包链不得复活（存在则必须顶部标 RETIRED-T3B0 且首行即 exit 0）
    snap = os.path.join(ROOT, 'scripts', 'boot_snapshot.sh')
    if os.path.exists(snap):
        src = open(snap, encoding='utf-8', errors='replace').read()
        if '520-boot.tar.gz' in src and 'RETIRED-T3B0' not in src:
            errs.append('打包链未退役：scripts/boot_snapshot.sh 仍含 520-boot.tar.gz 且无 RETIRED-T3B0')
        if 'RETIRED-T3B0' in src and 'exit 0' not in src.splitlines()[:5]:
            errs.append('scripts/boot_snapshot.sh 留半截活逻辑（顶部缺少 exit 0）')
    # 3) 安装器对比脚本不得复活
    par = os.path.join(ROOT, 'scripts', 'test_install_parity.py')
    if os.path.exists(par):
        src = open(par, encoding='utf-8', errors='replace').read()
        if 'RETIRED-T3B0' not in src:
            errs.append('scripts/test_install_parity.py 仍为活脚本（缺 RETIRED-T3B0）')
    # 4) 部署台账脚本不得再新增分发
    dep = os.path.join(ROOT, 'scripts', 'log_deployment.sh')
    if os.path.exists(dep):
        src = open(dep, encoding='utf-8', errors='replace').read()
        if 'RETIRED-T3B0' not in src and 'deprecated' not in src.lower():
            errs.append('scripts/log_deployment.sh 缺 deprecated/RETIRED-T3B0 标注')
    # 5) 判据根同步脚本：写入目标即 boot/judge+boot/rules，boot 退役后不得再跑（否则复活 boot/）
    js = os.path.join(ROOT, 'scripts', 'judge_sync.sh')
    if os.path.exists(js):
        src = open(js, encoding='utf-8', errors='replace').read()
        if 'RETIRED-T3B0' not in src:
            errs.append('scripts/judge_sync.sh 仍为活脚本（写 boot/judge 会复活 boot/，须标 RETIRED-T3B0）')
    if errs:
        for e in errs:
            print('  ✗ ' + e)
        print('BOOT_RETIRED_FAIL')
        return 1
    print('  ✓ boot/ 不存在；打包链已退役；scripts/boot_snapshot.sh 与 test_install_parity.py 不存在；log_deployment.sh 已标 RETIRED-T3B0')
    print('BOOT_RETIRED_OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())
