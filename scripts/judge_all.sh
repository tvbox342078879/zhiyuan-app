#!/usr/bin/env bash
# ============================================================
#  judge_all.sh —— 判定侧一键收尾（J-00 + T9 + T9b + T1-T8 + claim 闸）
#  ------------------------------------------------------------
#  为什么要有：收尾分散在 5 条命令、5 个 rc，靠人记。任何一项红都该拦住收尾。
#  规则：逐项跑、逐项打印 rc，**任一红则整体 rc=1**（fail-closed）；
#        每项跑完只打印末 2 行，全文落 /tmp/judge_all_<项>.log。
#  三态：绿=PASS；红=FAIL(阻断)；脚本缺失=UNKNOWN(不阻断但整体记 rc=2)。
#  ------------------------------------------------ 用法 ----------
#   bash scripts/judge_all.sh            # 在仓根或任意位置执行
#   bash scripts/judge_all.sh --quiet    # 只打印汇总表
# ============================================================
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
QUIET=0; [ "${1:-}" = "--quiet" ] && QUIET=1
RC=0; UNK=0

run() {
  local name="$1"; shift
  local log="/tmp/judge_all_$(echo "$name" | tr ' /' '__' ).log"
  "$@" >"$log" 2>&1
  local r=$?
  if [ $r -eq 0 ]; then
    printf "  %-24s PASS rc=%s\n" "$name" "$r"
  elif [ $r -eq 2 ]; then
    printf "  %-24s UNKN rc=%s  (无法判定，不算通过)\n" "$name" "$r"; UNK=$((UNK+1)); RC=$(( RC>1 ? RC : (RC==0 ? 2 : RC) ))
  else
    printf "  %-24s FAIL rc=%s\n" "$name" "$r"; RC=1
  fi
  [ $QUIET -eq 0 ] && tail -2 "$log" | sed 's/^/      /'
}

echo "================================================"
echo " judge_all  $(date '+%Y-%m-%d %H:%M')  ROOT=$ROOT"
echo "================================================"

run "J-00 悬空引用"  python3 "$ROOT/docs/判定/selfcheck_paths.py" "$ROOT/05-规则与纪律/判定真源"
run "T9 副本一致"    python3 "$ROOT/docs/判定/copy_consistency_check.py" "$ROOT"
run "T9b 条数声明"   python3 "$ROOT/docs/判定/claim_count_check.py" "$ROOT"
run "T1-T8 口径"     bash -c "cd '$ROOT/boot/judge' && python3 verify/terminology_check.py"
run "claim 闸"       python3 "$ROOT/verify/claim_gate.py"
run "claim 闸自检"   python3 "$ROOT/verify/claim_gate.py" --selftest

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
