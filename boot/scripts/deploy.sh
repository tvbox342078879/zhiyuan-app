#!/usr/bin/env bash
# deploy.sh —— 520 冷启动部署正门（幂等 / 三态 / 有日志 / 不覆盖未提交）
# 落点：$HOME/520pro-deploy/deploy.sh（$HOME 持久；/workspace 易失，重建即清空）
# 用法：bash deploy.sh          # WORK 默认 /workspace；换机持久化设 WORK=$HOME/workspace
#       WORK=$HOME/workspace bash deploy.sh
# 顺序即判据：preflight → 下载校 sha256 → 装能力 → 落源码 → 写部署态 → 同源 → 对账
set -Eeuo pipefail
LOG="${HOME}/deploy-$(date +%Y%m%d-%H%M%S).log"
exec > >(tee -a "$LOG") 2>&1
TMP=""
trap 'rc=$?; echo "[deploy] 退出 rc=$rc（日志 $LOG）"; [ $rc -ne 0 ] && [ -n "$TMP" ] && rm -rf "$TMP" || true' EXIT

CB="${BOOT_HOME:-$HOME}/.codebuddy"
WORK="${WORK:-/workspace}"
COS="https://b32f-static-odd-junglefowl-d5gy72abpfc22682f-1540733190.cos.ap-shanghai.myqcloud.com"
TMP="$(mktemp -d)"
mkdir -p "$WORK"

echo "[0/6] 前置检查（只报告，FAIL 不阻断——由用户补环境）"
[ -f "$CB/scripts/delivery_preflight.sh" ] && bash "$CB/scripts/delivery_preflight.sh" || echo "  · CANNOT：delivery_preflight.sh 未装"

echo "[1/6] 下载 + 校 sha256（curl 200 ≠ 包完整）"
curl -fL --retry 2 -o "$TMP/boot.tar.gz" "$COS/boot/520-boot.tar.gz"
if ! curl -fL --retry 2 -o "$TMP/boot.tar.gz.sha256" "$COS/boot/520-boot.tar.gz.sha256"; then
  echo "[1/6] CANNOT：缺旁挂 sha256（包未按 W2 发布），拒绝安装"; exit 2
fi
sed "s#520-boot.tar.gz#$(basename "$TMP/boot.tar.gz")#" "$TMP/boot.tar.gz.sha256" > "$TMP/_check.sha256"
( cd "$TMP" && sha256sum -c _check.sha256 ) || { echo "[1/6] 拒收：包 sha256 不符"; exit 1; }

echo "[2/6] 装能力（先能力后源码——boot 失败不留半套源码）"
tar xzf "$TMP/boot.tar.gz" -C "$TMP"
bash "$TMP/boot/install.sh"

echo "[3/6] 落源码（判空 + 覆盖前备份，绝不抹未提交改动）"
curl -fL --retry 2 -o "$TMP/app.tar.gz" "$COS/repo/zhiyuan-app.tar.gz"
if [ -d "$WORK/zhiyuan-app" ]; then
  git -C "$WORK/zhiyuan-app" diff --quiet 2>/dev/null || {
    echo "[3/6] 拒收：$WORK/zhiyuan-app 有未提交改动，先 commit 或确认丢弃"; exit 1; }
  tar czf "$WORK/zhiyuan-app.bak.$(date +%s).tgz" -C "$WORK" zhiyuan-app
fi
tar xzf "$TMP/app.tar.gz" -C "$WORK"

echo "[4/6] 部署态四值"
[ -f "$CB/scripts/emit_state.py" ] && python3 "$CB/scripts/emit_state.py" "$CB" "" \
  || python3 "$TMP/boot/scripts/emit_state.py" "$CB" "" 2>/dev/null || echo "  · CANNOT：STATE.json 未写"

echo "[5/6] 同源校验（STALE 明示，不静默吞）"
bash "$CB/scripts/check_boot_fresh.sh" || echo "  · STALE/CANNOT 已记录，按 COLD_START 同步链处置"

echo "[6/6] 真源对账"
bash "$CB/scripts/check_remote.sh" || echo "  · BEHIND/CANNOT 已记录——按输出处置"
echo "[deploy] 完成，四值见 $CB/.520_state/STATE.json"
