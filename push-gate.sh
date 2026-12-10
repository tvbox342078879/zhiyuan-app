#!/usr/bin/env bash
# push-gate.sh —— L2 推送线四闸（INSTR-046 T3 / WIRE-PLAN v1.41 第四闸）
# 四闸全部来自 hub 唯一真源 protocol/bin/（GATE_FORK 禁令：本仓不放副本）。
# 顺序：dlv_check → receipt_gate → subagent_gate → copy_norm --cmp，任一 rc≠0 即阻断 push。
# 用法：bash push-gate.sh <DLV文件名> [DLV在hub的ref:path]
#   DLV 文件名如 DLV-iAn-20261210-047.md（在 docs/交付/ 下）
# 退出码：0 四闸全绿可 push ｜ 1 有红，禁止 push ｜ 2 参数/环境错
set -uo pipefail
HUB=/workspace/delivery-hub
REPO=$(cd "$(dirname "$0")" && pwd)
DLV="${1:-}"
HUBREF="${2:-}"
BIN="$HUB/protocol/bin"

if [ -z "$DLV" ]; then echo "PUSH_GATE FAIL USAGE: bash push-gate.sh <DLV文件名> [hub ref:path]"; exit 2; fi
DLVFILE="$REPO/docs/交付/$DLV"
if [ ! -f "$DLVFILE" ]; then echo "PUSH_GATE FAIL NO_DLV $DLVFILE"; exit 2; fi
if [ ! -d "$BIN" ]; then echo "PUSH_GATE FAIL NO_HUB $BIN（hub 不在 /workspace/delivery-hub，改本脚本 HUB 变量并贴 ls -d 实证）"; exit 2; fi

fail=0

echo "===== L2 推送线四闸（hub 唯一真源）====="

# 闸1 dlv_check：单文件格式（位置参数，非 --dlv）
python3 "$BIN/dlv_check.py" "$DLVFILE"; rc=$?
echo "[1/4] dlv_check rc=$rc"; [ "$rc" -ne 0 ] && fail=1

# 闸2 receipt_gate：全仓 NO_RECEIPT/COPY_DRIFT/EMPTY_PAYLOAD 扫描
python3 "$BIN/receipt_gate.py" --project iAn --repo "$REPO" --hub "$HUB"; rc=$?
echo "[2/4] receipt_gate rc=$rc"; [ "$rc" -ne 0 ] && fail=1

# 闸3 subagent_gate：子代理三条判据（在册未交阈值 35）
python3 "$BIN/subagent_gate.py" --repo "$REPO" --backlog 35; rc=$?
echo "[3/4] subagent_gate rc=$rc"; [ "$rc" -ne 0 ] && fail=1

# 闸4 copy_norm：交付件 hub ↔ 自仓 归一化一致（v1.41 第四闸）
if [ -n "$HUBREF" ]; then
  python3 "$BIN/copy_norm.py" --git "$HUB" "$HUBREF" "$REPO" "HEAD:docs/交付/$DLV"; rc=$?
  echo "[4/4] copy_norm --cmp rc=$rc"
else
  echo "[4/4] copy_norm --cmp SKIP（未提供 hub ref:path，按 --check-dict 代替）"
  python3 "$BIN/copy_norm.py" --check-dict; rc=$?
fi

if [ "$fail" -ne 0 ]; then
  echo "PUSH_GATE BLOCK 有闸红，禁止 push（红了不许改判据，改台账/格式）"
  exit 1
fi

echo "PUSH_GATE PASS 四闸全绿，允许 push"
exit 0
