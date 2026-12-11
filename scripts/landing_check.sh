#!/usr/bin/env bash
# landing_check.sh —— 落点闸调用点（INSTR-095 / 落点错位第 3 次防复发）
# 用法:
#   bash scripts/landing_check.sh <sha> [<sha> ...]              查 sha 是否在 origin/main 祖先链
#   bash scripts/landing_check.sh <sha> --ref origin/main        指定目标 ref
#   bash scripts/landing_check.sh --selftest                     正反例自检（三例真跑）
# 返回码: 0=在链 / 2=不在链(BLOCK,实际在别的分支) / 3=取不到(fail-closed,不许当通过)
# 调用点: pre-push 钩子(push inbox 前核单头 landing_ref)、交单前核【一 取证】落点；
#         命中非 0 即拒，不设 SKIP 逃生口、不走 --no-verify。
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
exec python3 "$ROOT/verify/landing_guard.py" "$@"
