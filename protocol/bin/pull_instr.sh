#!/usr/bin/env bash
# pull_instr.sh —— 施工方收令口（从 hub inbox 拉单到本地 docs/入单/）
#
# 为什么改从 hub 拉（2026-12-12 根因）：
#   审计侧推不进 520 仓（无 token），520 那台也读不到 hub（无 token），
#   唯一双向通的是「审计侧 → hub」。所以派单落 hub inbox/<proj>/，
#   你在这台配一次 hub 只读凭据，之后一条命令拉。
#
# 一次性配凭据（只做一次）：
#   git remote add hub https://<你的hub读账号>:<token>@github.com/tvbox342078879/delivery-hub.git
#   （或 git remote set-url hub 同上）
#
# 用法：
#   bash protocol/bin/pull_instr.sh 520 <你的仓根>
#   bash protocol/bin/pull_instr.sh 520 <你的仓根> --dry
#
# 行为：
#   1) 先量同步：hub 读不到就直接停（不静默降级）
#   2) 拉 hub inbox/<proj>/ → 本地 docs/入单/（只加文件，不碰你工作区其他东西）
#   3) 打印本次新收到的令清单 + 当前未回执的令数
#   4) 不替你 commit：令进仓要走你自己的闸

set -u
PROJ="${1:-}"; REPO="${2:-}"; DRY="${3:-}"
if [ -z "$PROJ" ] || [ -z "$REPO" ]; then
  echo "用法: bash protocol/bin/pull_instr.sh <520|iAn|AppV2> <你的仓根> [--dry]"; exit 2
fi
cd "$REPO" || { echo "仓根不可达: $REPO"; exit 2; }

echo "[0/4] hub remote 自愈"
if ! git remote get-url hub >/dev/null 2>&1; then
  if [ -n "${HUB_TOKEN:-}" ]; then
    git remote add hub "https://${HUB_USER:-x-access-token}:${HUB_TOKEN}@github.com/tvbox342078879/delivery-hub.git"
    echo "  + 已按 HUB_TOKEN 自动建 hub remote（只做这一次，之后一直可用）"
  else
    echo "  ⚠ 未配 hub remote。一条命令搞定（不用记 git 语法）："
    echo "      HUB_TOKEN=<你的只读token> bash protocol/bin/pull_instr.sh $PROJ $REPO"
    echo "    （脚本会自己建 remote；token 只存在本地 .git/config，不进仓、不进日志）"
  fi
fi

echo "[1/4] 量 hub 可达性"
if ! git ls-remote hub refs/heads/main >/dev/null 2>&1; then
  echo "  ✗ hub 读不到（could not read Username）。先配一次凭据："
  echo "    git remote add hub https://<账号>:<token>@github.com/tvbox342078879/delivery-hub.git"
  echo "  PULL_INSTR=FAIL rc=2"
  exit 2
fi
echo "  ✓ hub 可达"

echo "[2/4] 拉 hub inbox/$PROJ"
if ! git fetch hub main --quiet 2>/dev/null; then
  echo "  ✗ fetch 失败（凭据无效或超时）"; echo "PULL_INSTR=FAIL rc=2"; exit 2
fi
echo "  ✓ fetched"

echo "[3/4] 取令清单"
LS=$(git -c core.quotepath=false ls-tree -r --name-only FETCH_HEAD "inbox/$PROJ" 2>/dev/null | sed "s#^inbox/$PROJ/##" | grep -E '^(INSTR|NOTICE|RK)-' || true)
N=$(printf "%s\n" "$LS" | grep -c . || true)
echo "  hub 上共有 $N 份（INSTR/NOTICE/RK）"
NEW=""
mkdir -p "docs/入单"
while IFS= read -r f; do
  [ -z "$f" ] && continue
  if [ ! -f "docs/入单/$f" ]; then NEW="$NEW$f\n"; fi
  if [ "$DRY" != "--dry" ]; then
    git -c core.quotepath=false show "FETCH_HEAD:inbox/$PROJ/$f" > "docs/入单/$f" 2>/dev/null || true
  fi
done <<EOF
$LS
EOF

echo "[4/4] 结果"
if [ -n "$NEW" ]; then
  echo "  新收到："; printf "%b" "$NEW" | sed 's/^/    + /'
else
  echo "  无新令（本地 docs/入单 已齐）"
fi
echo "  docs/入单 现有 $(ls docs/入单 2>/dev/null | wc -l | tr -d ' ') 份"
echo "  未提交改动：$(git status --porcelain docs/入单 2>/dev/null | wc -l | tr -d ' ') 个（令进仓走你自己的闸，本脚本不替你 commit）"
echo "PULL_INSTR=OK"
exit 0
