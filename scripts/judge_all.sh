#!/usr/bin/env bash
# ============================================================
#  judge_all.sh —— 判定侧一键收尾（J-00 + T9 + T9b + T1-T8 + claim 闸 + handoff 三判据）
#  ------------------------------------------------------------
#  为什么要有：收尾分散在多处、多条 rc，靠人记。任何一项红都该拦住收尾。
#  规则：逐项跑、逐项打印 rc，**任一红则整体 rc=1**（fail-closed）；
#        每项跑完只打印末 2 行，全文落 /tmp/judge_all_<项>.log。
#  三态：绿=PASS；红=FAIL(阻断)；脚本缺失/取不到=UNKNOWN(不阻断但整体记 rc=2)。
#  ------------------------------------------------ 用法 ----------
#   bash scripts/judge_all.sh              # 全跑（含 handoff 三判据）
#   bash scripts/judge_all.sh --quiet      # 只打印汇总表
#   bash scripts/judge_all.sh --summary-json  # 末行吐 JSON{fails,unknown,rc}；跳过 handoff 判据以免递归
# ============================================================
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
QUIET=0; [ "${1:-}" = "--quiet" ] && QUIET=1
SUMMARY=0; [ "${1:-}" = "--summary-json" ] && SUMMARY=1
RC=0; UNK=0; FAIL_N=0

run() {
  local name="$1"; shift
  local log="/tmp/judge_all_$(echo "$name" | tr ' /' '__' ).log"
  "$@" >"$log" 2>&1
  local r=$?
  if [ "$SUMMARY" -eq 0 ]; then
    if [ $r -eq 0 ]; then
      printf "  %-24s PASS rc=%s\n" "$name" "$r"
    elif [ $r -eq 2 ] || [ $r -eq 3 ]; then
      printf "  %-24s UNKN rc=%s  (无法判定，不算通过)\n" "$name" "$r"; UNK=$((UNK+1)); RC=$(( RC>1 ? RC : (RC==0 ? 2 : RC) ))
    else
      printf "  %-24s FAIL rc=%s\n" "$name" "$r"; RC=1; FAIL_N=$((FAIL_N+1))
    fi
    [ $QUIET -eq 0 ] && tail -2 "$log" | sed 's/^/      /'
  else
    # summary 模式：静默跑，只计数（UNKN 含 rc=2/3）
    if [ $r -eq 0 ]; then
      :
    elif [ $r -eq 2 ] || [ $r -eq 3 ]; then
      UNK=$((UNK+1)); RC=$(( RC>1 ? RC : (RC==0 ? 2 : RC) ))
    else
      RC=1; FAIL_N=$((FAIL_N+1))
    fi
  fi
}

if [ "$SUMMARY" -eq 0 ]; then
  echo "================================================"
  echo " judge_all  $(date '+%Y-%m-%d %H:%M')  ROOT=$ROOT"
  echo "================================================"
fi

# INSTR-112 T4：同步闸前置——SYNC=STALE 时不许出任何「缺陷/造假/未交付」结论
run "同步闸 --fetch"  python3 "$ROOT/verify/sync_guard.py" --repo "$ROOT" --fetch
run "J-00 悬空引用"  python3 "$ROOT/docs/判定/selfcheck_paths.py" "$ROOT/05-规则与纪律/判定真源"
run "T9 副本一致"    python3 "$ROOT/docs/判定/copy_consistency_check.py" "$ROOT"
run "T9b 条数声明"   python3 "$ROOT/docs/判定/claim_count_check.py" "$ROOT"
run "T1-T8 口径"     bash -c "cd '$ROOT/boot/judge' && python3 verify/terminology_check.py"
run "claim 闸"       python3 "$ROOT/verify/claim_gate.py"
run "claim 闸自检"   python3 "$ROOT/verify/claim_gate.py" --selftest

# INSTR-107 §5.1④ 交接摘要三判据；summary 模式跳过以免与 handoff 数字机检递归
if [ "$SUMMARY" -eq 0 ] && [ -f "$ROOT/verify/handoff_identity_check.py" ]; then
  run "handoff 三判据" python3 "$ROOT/verify/handoff_identity_check.py"
fi

if [ "$SUMMARY" -eq 1 ]; then
  printf '{"fails":%d,"unknown":%d,"rc":%d}\n' "$FAIL_N" "$UNK" "$RC"
  exit $RC
fi

echo "================================================"
if [ $RC -eq 0 ]; then
  echo " 汇总：全绿（$UNK 项 UNKNOWN）。"
elif [ $RC -eq 2 ]; then
  echo " 汇总：无红，但 $UNK 项无法判定 —— 不许当全绿宣布。"
else
  echo " 汇总：存在红 —— 不许收尾、不许出包。"
fi
echo "================================================"
exit $RC
