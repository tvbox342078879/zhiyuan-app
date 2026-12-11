#!/usr/bin/env bash
# stall_check.sh —— 卡点升格机检调用点（INSTR-091 / CI-001）
# 用法:
#   bash scripts/stall_check.sh                    现场自检（读默认事件源）
#   bash scripts/stall_check.sh --events FILE      对指定事件流判定（审计侧自造场景复跑）
#   bash scripts/stall_check.sh --events -         从 stdin 读事件流
#   bash scripts/stall_check.sh --selftest         正反例自检
# 返回码: 0=无卡点 / 2=命中卡点(已产 INCIDENT 单,外层闸可拦) / 1=格式错
# 调用点: 开工入场自检、每轮收尾自检时显式调用；命中即停手并把 INCIDENT 单随 inbox 推审计。
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
exec python3 "$ROOT/verify/stall_guard.py" "$@"
