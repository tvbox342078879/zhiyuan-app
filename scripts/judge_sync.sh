#!/usr/bin/env bash
# RETIRED-T3B0 (deprecated)：judge_sync.sh 的写入目标就是 boot/judge + boot/rules + boot/hooks，
#   boot/ 已退役（INSTR-iAn-20261229-T3B0）；继续运行会在删后复活 boot/，故整脚本退役。
# 原用途：从 520pro 真源同步判据根到 boot/judge（供 520-boot 冷启动包使用）。
echo "RETIRED-T3B0|judge_sync.sh 已退役：boot/ 已删除，勿再同步判据根到 boot；正门规则见 520pro"
exit 0
