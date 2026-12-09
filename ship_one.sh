#!/usr/bin/env bash
# ship_one.sh — 落仓唯一入口。取代 pkg.sh / ship.sh / publish.sh / push.sh 四选一的心智负担。
#
# 病根（2026-12-08 取证）：
#   ① pkg.sh 与 ship.sh 都自称「出包正门（唯一入口）」——两个唯一，等于没有唯一；
#   ② push.sh 步骤 0 硬依赖 $HOME/.codebuddy/skills/push-safe/scripts/push_safe.sh
#      与 /root/.git-credentials——都在容器外，容器一重建就 FAIL|0，人看到的是"卡住/找不到"；
#      而仓内 boot/judge/通用层/skills/push-safe/ 下明明有一份副本，push.sh 从不看它；
#   ③ publish.sh 步骤 0 要 claims/v<ver>.json，而 claim 一直靠手抄上一版（pkg.sh 排错清单③承认）
#      → 造 claim 的成本，就是 Release 从 v0.2.56 断档的成本。
#
# 本脚本只做三件事：选对 shim（仓内优先）、自报家门（plan）、串完再判。
#
# 用法:
#   ./ship_one.sh plan                  # 只打印：这次会跑哪几步、用哪个脚本、缺什么（不改任何东西）
#   ./ship_one.sh code [commit-msg]     # 只落仓：commit → push-safe → ls-remote 终验
#   ./ship_one.sh pkg                   # 只出包：pkg.sh 一条，完后跑交付顺序闸
#   ./ship_one.sh publish               # 发布：缺 claim 自动派生 → publish.sh → 交付顺序闸
#   ./ship_one.sh lib                   # 封 zip + 提示上传 + 核回执（S4）
#   ./ship_one.sh all  [commit-msg]     # code → pkg → publish → lib，全程一条
LIB_OUT="${LIB_OUT:-/workspace/交付}"
set -uo pipefail
ROOT=$(cd "$(dirname "$0")" && pwd)
cd "$ROOT"
MODE="${1:-plan}"
MSG="${2:-wip: 落仓 $(date +%m%d-%H%M)}"

# ---------- shim 选择：仓内副本优先，宿主路径降为最后兜底 ----------
SHIM=""
for c in "$ROOT/boot/judge/通用层/skills/push-safe/scripts/push_safe.sh" \
         "$ROOT/boot/judge/hooks/git_push_safe.sh" \
         "$HOME/.codebuddy/skills/push-safe/scripts/push_safe.sh"; do
  [ -f "$c" ] && { SHIM="$c"; break; }
done

VER=$(grep '^versionName' version.properties 2>/dev/null | cut -d= -f2)
CODE=$(grep '^versionCode' version.properties 2>/dev/null | cut -d= -f2)
CLAIM="claims/v${VER}.json"

# ---------- 体检 ----------
probe() {
  local miss=0
  git rev-parse --is-inside-work-tree >/dev/null 2>&1 \
    && echo "  ✓ git 工作区：$ROOT" || { echo "  ✗ 非 git 工作区"; miss=1; }
  echo "  · 分支：$(git rev-parse --abbrev-ref HEAD 2>/dev/null)"
  [ -n "$SHIM" ] && echo "  ✓ push shim：${SHIM#$ROOT/}" || { echo "  ✗ 三个候选位置都没有 push_safe（仓内副本应存在）"; miss=1; }
  if [ -f /root/.git-credentials ] || [ -f "$HOME/.git-credentials" ]; then
    echo "  ✓ 凭证文件在"
  else
    echo "  ✗ 缺 /root/.git-credentials（从资料库 0600 恢复后 0600 放回，B-05）"; miss=1
  fi
  [ -f pkg.sh ] && echo "  ✓ pkg.sh" || { echo "  ✗ 缺 pkg.sh"; miss=1; }
  [ -f publish.sh ] && echo "  ✓ publish.sh" || { echo "  ✗ 缺 publish.sh"; miss=1; }
  if [ -f verify/ship_order_gate.py ]; then
    echo "  ✓ verify/ship_order_gate.py"
  else
    echo "  · 缺 verify/ship_order_gate.py（交付顺序闸，先落仓再谈闭环）"
  fi
  [ -f "$CLAIM" ] && echo "  ✓ claim：$CLAIM" || echo "  · 缺 claim：$CLAIM（publish 模式会自动派生最小可用版）"
  local dirty; dirty=$(git status --porcelain | wc -l | tr -d ' ')
  echo "  · 未提交改动：${dirty} 个文件"
  return $miss
}

case "$MODE" in
  plan)
    echo "=== 将要做什么（v${VER}/${CODE}）==="
    echo "code     → git commit(「$MSG」) → $(basename "$SHIM" 2>/dev/null || echo '<无 shim>') → ls-remote 终验 SHA"
    echo "pkg      → ./pkg.sh（预编译→dry-run→出包→复核）→ verify/ship_order_gate.py"
    echo "publish  → [claim 缺则 claim_bootstrap.py 派生] → ./publish.sh（COS+GH Release+清单）→ ship_order_gate.py"
    echo "lib      → pack_zip.py 封 zip → 宿主上传 → lib_upload_check.py 按正文核回执 → 写 LIB-RECEIPT.json"
    echo "all      → code → pkg → publish → lib"
    echo
    echo "=== 体检 ==="
    probe; exit $?
    ;;

  code)
    echo "=== [1/4] 自检 ==="
    probe || { echo "自检未过，停。"; exit 1; }
    if [ -z "$(git status --porcelain)" ]; then
      echo "无未提交改动，跳过 commit（幂等）"
    else
      echo "=== [2/4] 将要提交的文件 ==="
      git status --porcelain
      git add -A
      git commit -q -m "$MSG" || { echo "FAIL|2|commit 失败"; exit 1; }
      echo "已提交 $(git rev-parse --short HEAD)"
    fi
    echo "=== [3/4] push-safe 正门（shim=${SHIM#$ROOT/}）==="
    bash "$SHIM" 2>&1 | tail -15
    echo "=== [4/4] 终验远端 SHA ==="
    BR=$(git rev-parse --abbrev-ref HEAD)
    LOCAL=$(git rev-parse HEAD)
    REMOTE_SHA=$(timeout 30 git ls-remote origin "refs/heads/${BR}" 2>/dev/null | awk '{print $1}')
    if [ -z "$REMOTE_SHA" ]; then echo "UNKNOWN|4|取不到远端 SHA，不宣布成功（B-02）"; exit 2; fi
    [ "$REMOTE_SHA" = "$LOCAL" ] && echo "PUSH_OK|${BR}=${LOCAL:0:7}" \
      || { echo "FAIL|4|远端 $REMOTE_SHA ≠ 本地 $LOCAL"; exit 1; }
    ;;

  pkg)
    echo "=== 出包（pkg.sh 一条）v${VER}/${CODE} ==="
    ./pkg.sh; RC=$?
    [ "$RC" -eq 0 ] || { echo "FAIL|pkg|rc=$RC"; exit "$RC"; }
    if [ -f verify/ship_order_gate.py ]; then
      echo "=== 交付顺序闸 ==="
      python3 verify/ship_order_gate.py --ver "$VER" --code "$CODE" --repo . || true
    fi
    ;;

  publish)
    if [ ! -f "$CLAIM" ]; then
      echo "=== claim 缺失，自动派生最小可用版 ==="
      python3 claim_bootstrap.py --repo . || { echo "FAIL|claim|派生失败，人工补"; exit 1; }
    fi
    ./publish.sh; RC=$?
    [ "$RC" -eq 0 ] || { echo "FAIL|publish|rc=$RC"; exit "$RC"; }
    if [ -f verify/ship_order_gate.py ]; then
      python3 verify/ship_order_gate.py --ver "$VER" --code "$CODE" --repo .
    fi
    echo "下一步：./ship_one.sh lib（封 zip 并核资料库回执，S4 还缺）"
    ;;

  lib)
    echo "=== [1/3] 封 zip（.apk 不传裸包）v${VER}/${CODE} ==="
    python3 pack_zip.py --repo . --out "${LIB_OUT:-/workspace/交付}" || { echo "FAIL|pack|pc=$?"; exit 1; }
    echo
    echo "=== [2/3] 上传（宿主侧 LibraryUpload，本脚本不代传）==="
    echo "  夹子 parent=7VFU0secUZrWXqsCtjUgqc  space=dPQlQDHy2BUBWH2Zecy8Kd"
    echo "  传上面那个 zip，然后把工具返回的正文整段贴回来："
    echo "    python3 lib_upload_check.py --stdin --payload ${LIB_OUT:-/workspace/交付}/lib_upload_payload.json --repo . --write-receipt"
    echo
    echo "=== [3/3] 核回执（UPLOAD_RC 不算数，按正文判）==="
    if [ -f "${LIB_OUT:-/workspace/交付}/lib_upload_payload.json" ]; then
      echo "  payload 已就绪；收到正文后跑上面那条，PASS 才会写 docs/交付/LIB-RECEIPT.json"
    fi
    ;;

  all)
    ./ship_one.sh code "$MSG" || exit $?
    ./ship_one.sh pkg || exit $?
    ./ship_one.sh publish || exit $?
    ./ship_one.sh lib
    ;;

  *)
    echo "未知模式：$MODE（用 plan / code / pkg / publish / lib / all）"; exit 1
    ;;
esac
