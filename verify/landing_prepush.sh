#!/usr/bin/env bash
# landing_prepush.sh —— pre-push 落点层本体（INSTR-095 §3，落点错位第 3 次防复发）
# 触发：hub 的 .git/hooks/pre-push 在对 DLV:* 提交 push 到 inbox 分支前调用本脚本。
# 输入：$1=交付单文件路径；$2=脚本仓根（含 verify/landing_guard.py，默认本仓）；$3=被检查仓根（默认同 $2）
# 判据：读单头 landing_ref → 调 landing_guard.py --ref origin/main；guard rc!=0 → 拒单出仓（exit 1）。
# 铁律：
#   · 拒的是"声称落 main 却没落"的单出仓；不是拒业务仓 push 到 feat（feat 随便推）。
#   · 无 SKIP 环境变量分支、无 --no-verify 通道——令 §3 明禁绕过。
#   · 本脚本只校验、不发起任何 git push（防递归，比照 hooks/pre-push 铁律）。
# selftest：bash verify/landing_prepush.sh --selftest   三例真跑真判（拒feat/放行main/缺字段拒）
set -uo pipefail

SELFDIR="$(cd "$(dirname "$0")" && pwd)"
ZY_DEFAULT="$(cd "$SELFDIR/.." && pwd)"

if [ "${1:-}" = "--selftest" ]; then
  GUARD="$SELFDIR/landing_guard.py"
  D=$(mktemp -d /tmp/landing_prepush_selftest_XXXX)
  git -C "$D" init -q
  git -C "$D" config user.email s@local
  git -C "$D" config user.name s
  echo a >"$D/f"; git -C "$D" add f; git -C "$D" commit -qm a
  C1=$(git -C "$D" rev-parse HEAD)
  git -C "$D" update-ref refs/remotes/origin/main "$C1"
  git -C "$D" update-ref refs/remotes/origin/feat "$C1"
  echo b >>"$D/f"; git -C "$D" commit -qam b
  C2=$(git -C "$D" rev-parse HEAD)          # 只在 feat
  git -C "$D" update-ref refs/remotes/origin/feat "$C2"
  # 临时单：landing_ref=<sha>
  mk_ticket() { printf -- '---\ndlv_id: DLV-iAn-20261211-999\nlanding_ref: %s\n---\n' "$1" >"$D/t.md"; }
  ok=0; fail=0
  chk() { if [ "$1" -eq "$2" ]; then echo "  ✓ $3 rc=$1"; ok=$((ok+1)); else echo "  ✗ $3 rc=$1（期望 $2）"; fail=$((fail+1)); fi; }

  # 第2参=脚本仓(含 landing_guard.py)=真仓；第3参=被检查仓=临时仓
  mk_ticket "$C2"; bash "$SELFDIR/landing_prepush.sh" "$D/t.md" "$ZY_DEFAULT" "$D" >/dev/null 2>&1; chk "$?" 1 "只在feat的落点→拒(rc=1)"
  mk_ticket "$C1"; bash "$SELFDIR/landing_prepush.sh" "$D/t.md" "$ZY_DEFAULT" "$D" >/dev/null 2>&1; chk "$?" 0 "在main的落点→放行(rc=0)"
  printf -- '---\ndlv_id: DLV-iAn-20261211-999\n---\n' >"$D/t.md"
  bash "$SELFDIR/landing_prepush.sh" "$D/t.md" "$ZY_DEFAULT" "$D" >/dev/null 2>&1; chk "$?" 1 "缺landing_ref字段→拒(rc=1)"
  rm -rf "$D"
  echo "landing_prepush selftest: $ok ok / $fail fail"
  [ "$fail" -eq 0 ] && exit 0 || exit 1
fi

TICKET="${1:?用法: landing_prepush.sh <单文件> [脚本仓根] [被检查仓根]}"
ZY="${2:-$ZY_DEFAULT}"       # 脚本仓：含 verify/landing_guard.py
CHECKREPO="${3:-$ZY}"        # 被检查仓：landing_ref 要在它的 origin/main 链上
GUARD="$ZY/verify/landing_guard.py"
[ -f "$TICKET" ] || { echo "BLOCK 落点层：单文件不存在 $TICKET"; exit 1; }
[ -f "$GUARD" ] || { echo "BLOCK 落点层：landing_guard.py 不在 $GUARD（fail-closed）"; exit 1; }

LREF="$(sed -n 's/^landing_ref:[[:space:]]*//p' "$TICKET" | head -1 | tr -d '\r' | xargs)"
if [ -z "$LREF" ]; then
  echo "BLOCK 落点层：单头缺 landing_ref 字段（INSTR-095 每张单必填，fail-closed）"
  exit 1
fi

python3 "$GUARD" "$LREF" --ref origin/main --repo "$CHECKREPO"
lrc=$?
if [ "$lrc" -ne 0 ]; then
  echo "BLOCK 落点层：单声明 landing_ref=$LREF 未落 origin/main（guard rc=$lrc）——拒单出仓"
  echo "   处置：先把 $LREF 合进 origin/main 再交单；不许 SKIP、不许 --no-verify"
  exit 1
fi
echo "✓ 落点层：$LREF 在 origin/main，放行单出仓"
exit 0
