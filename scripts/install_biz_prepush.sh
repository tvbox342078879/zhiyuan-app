#!/usr/bin/env bash
# install_biz_prepush.sh —— 幂等安装业务仓出口 pre-push（INSTR-104/105，换机可复现）
#   源   = <业务仓>/hooks/pre-push（版本化真源，随仓分发，clone 即有）
#   目标 = <业务仓>/.git/hooks/pre-push（走 git rev-parse --git-path hooks，普通仓/worktree 均可）
#   行为：hash 相同 → ALREADY rc=0 不重写；不同 → 打印双方 sha + 差异 exit 2 不静默覆盖；
#         --check 只验不装：rc=0 已装一致 / rc=2 未装或不一致
# 用法：bash scripts/install_biz_prepush.sh [--check] [业务仓路径]
set -uo pipefail
CHECK=0; TARGET=""
for arg in "$@"; do
  case "$arg" in
    --check) CHECK=1 ;;
    -*) echo "ERR 未知参数：$arg" >&2; exit 3 ;;
    *) [ -z "$TARGET" ] && TARGET="$arg" ;;
  esac
done
REPO="${TARGET:-$(cd "$(dirname "$0")/.." && pwd)}"
# 源可被 PREPUSH_SRC 覆盖：换机时源在 clone 出的业务仓 hooks/；自测用临时仓时指回真源。
SRC="${PREPUSH_SRC:-$REPO/hooks/pre-push}"
# 路径走 git 正门（AppV2 018/020 worktree 标准）：worktree 下 .git 是文件，硬编码会装错
hooks_dir=$(git -C "$REPO" rev-parse --git-path hooks 2>/dev/null) || { echo "ERR 目标仓非 git：$REPO" >&2; exit 3; }
case "$hooks_dir" in
  /*) HOOKS_DIR="$hooks_dir" ;;
  *)  HOOKS_DIR="$REPO/$hooks_dir" ;;
esac
DST="$HOOKS_DIR/pre-push"
[ -f "$SRC" ] || { echo "ERR 源缺失：$SRC（版本化真源应随仓分发）" >&2; exit 3; }
src_hash=$(sha256sum "$SRC" | cut -d' ' -f1)
if [ -f "$DST" ]; then dst_hash=$(sha256sum "$DST" | cut -d' ' -f1); else dst_hash="(absent)"; fi
if [ "$src_hash" = "$dst_hash" ]; then
  echo "ALREADY 已装且一致 rc=0  src=$src_hash  dst=$DST"; exit 0
fi
if [ "$CHECK" -eq 1 ]; then
  echo "CHECK 未装或不一致 rc=2  src=$src_hash  dst=$dst_hash  target=$DST" >&2
  [ -f "$DST" ] && diff "$SRC" "$DST" | head -20 >&2
  exit 2
fi
if [ -f "$DST" ]; then
  echo "REFUSE 目标已存在且不一致 exit=2（不静默覆盖）  src=$src_hash  dst=$dst_hash" >&2
  diff "$SRC" "$DST" | head -20 >&2
  exit 2
fi
cp "$SRC" "$DST" && chmod 755 "$DST"
echo "INSTALLED 已装 chmod755  src=$src_hash  dst=$DST"; exit 0
