#!/usr/bin/env bash
# push.sh — i安 Git 推送正门（v0.2.26 新增，施工纪律 S-02 机制解决 / B-15 模式闭环）
# 用途：把本地 commit 安全推到 GitHub 远端——封装本轮踩过的 3 类坑，一次固化，不再逐个打补丁。
# 用法：
#   ./push.sh                 # 推当前分支到 origin（零参数）
#   ./push.sh --status        # 只读最近一次 push-safe 结果（不推送）
#   ./push.sh <remote> <branch>  # 显式指定（默认 origin / 当前分支）
# 封装的坑（B-15 模式清单）：
#   ① 502/5xx 瞬时网关错误——转调 push-safe 正门（指数退避+jitter+HTTP/1.1+SSH443 兜底）；
#   ② fetch-first 分叉——推前 fetch + 自动 rebase（stash 未提交产物→rebase→pop），不裸强推；
#   ③ push-safe 薄壳 unbound 变量——已回真源修（judge/通用层 + skills 副本）。
# 设计：自检在前、推送在后；终验以 rev-parse 远端 SHA 比对为准（退出码不可信，B-02/S228）；
#       幂等（无 ahead commit 直接跳过）；三态诚实（网络不可判定记 UNKNOWN，不洗绿）；
#       凭证零明文（B-05）；后台跑+日志落盘（B-11）。
set -uo pipefail
cd "$(dirname "$0")"

LOG="${HOME}/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d8c-b19d00888000/push_sh.log"
SHIM="${HOME}/.codebuddy/skills/push-safe/scripts/push_safe.sh"
log() { echo "[push.sh] $*" | tee -a "$LOG" >&2; }
: > "$LOG"

# --status：只读最近推送结果（不推送）
if [ "${1:-}" = "--status" ]; then
  exec bash "$SHIM" --status
fi

REMOTE="${1:-origin}"
BRANCH="${2:-$(git rev-parse --abbrev-ref HEAD)}"

# ---------- 步骤 0：自检（缺一即停）----------
echo "=== [0/5] 自检 $REMOTE/$BRANCH ==="
git rev-parse --is-inside-work-tree >/dev/null 2>&1 || { log "FAIL|0|非 git 工作区"; exit 1; }
[ -f "$SHIM" ] || { log "FAIL|0|缺 push-safe 薄壳 $SHIM"; exit 1; }
for f in /root/.git-credentials /root/.gitconfig; do
  [ -f "$f" ] || { log "FAIL|0|缺凭证 $f（先从资料库备份 0600 恢复，B-05）"; exit 1; }
done
log "自检 OK | shim=$SHIM"

# ---------- 步骤 1：fetch（HTTP/1.1，本仓实测比 HTTP/2 耐抖动）----------
echo "=== [1/5] fetch $REMOTE/$BRANCH（HTTP/1.1）==="
FETCH_OK=0
for i in 1 2 3 4 5; do
  if timeout 40 git -c http.version=HTTP/1.1 fetch "$REMOTE" "$BRANCH" 2>&1 | tail -2; then
    FETCH_OK=1; break
  fi
  log "fetch 第 $i/5 次失败（502/网络抖动），退避重试..."
  sleep $(( 2 ** (i - 1) ))
done
[ "$FETCH_OK" -eq 1 ] || { log "UNKNOWN|1|fetch 5 次均未成功（网络无法判定，B-02；不强行推送）"; exit 2; }

# ---------- 步骤 2：分叉检测 + 自动 rebase ----------
echo "=== [2/5] 分叉检测 ==="
read -r AHEAD BEHIND < <(git rev-list --left-right --count "HEAD...${REMOTE}/${BRANCH}")
log "分叉 ahead=$AHEAD behind=$BEHIND"
if [ "$AHEAD" -eq 0 ] && [ "$BEHIND" -eq 0 ]; then
  log "SKIP|本地与远端一致，无 ahead commit（幂等跳过）"; exit 0
fi
if [ "$BEHIND" -gt 0 ]; then
  # 远端有新提交：stash 未提交产物 → rebase → pop（不裸强推，保双方改动）
  STASHED=0
  if [ -n "$(git status --porcelain)" ]; then
    git stash push -u -m "push.sh-auto-stash-$(date +%s)" >/dev/null 2>&1 && STASHED=1
    log "已 stash 未提交产物（$STASHED）"
  fi
  if ! git -c http.version=HTTP/1.1 rebase "${REMOTE}/${BRANCH}" >/dev/null 2>&1; then
    log "FAIL|2|rebase 冲突，已停；stash 保留（STASHED=$STASHED），请人工解决后重跑"
    exit 1
  fi
  [ "$STASHED" -eq 1 ] && { git stash pop >/dev/null 2>&1 && log "stash 已 pop 恢复"; }
  read -r AHEAD BEHIND < <(git rev-list --left-right --count "HEAD...${REMOTE}/${BRANCH}")
  log "rebase 后 ahead=$AHEAD behind=$BEHIND"
fi

# ---------- 步骤 3：push-safe 正门 ----------
echo "=== [3/5] push-safe 正门推送 ==="
bash "$SHIM" "$REMOTE" "$BRANCH" 2>&1 | tail -12
PRC=${PIPESTATUS[0]}
[ "$PRC" -eq 0 ] || { log "FAIL|3|push-safe 退出码=$PRC（真因见 ~/.codebuddy/push-safe-last.log）"; exit "$PRC"; }

# ---------- 步骤 4：rev-parse 终验（退出码不可信，以远端 SHA 为准）----------
echo "=== [4/5] 终验远端 SHA ==="
LOCAL=$(git rev-parse HEAD)
REMOTE_SHA=$(timeout 30 git ls-remote "$REMOTE" "refs/heads/${BRANCH}" 2>/dev/null | awk '{print $1}')
if [ -z "$REMOTE_SHA" ]; then
  log "UNKNOWN|4|ls-remote 无法取远端 SHA（网络不可判定，不宣布成功）"; exit 2
fi
if [ "$REMOTE_SHA" = "$LOCAL" ]; then
  log "PUSH_OK|远端 ${BRANCH}=${LOCAL:0:7} 已确认（本地=远端）"
else
  log "FAIL|4|远端 SHA=$REMOTE_SHA 与本地 $LOCAL 不一致"; exit 1
fi

echo "PUBLISH_PUSH_DONE|$(git rev-parse --short HEAD)"
