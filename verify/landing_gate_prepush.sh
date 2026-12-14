#!/bin/sh
# 交单四件闸调用层（INSTR-097）
#   问题：审计版 ①INBOX 查 origin/inbox/<proj>，而 pre-push 触发时单尚未入远端 → 直接调会自锁。
#   解法：建临时投影仓，把 hub 本地 HEAD 投影为 refs/remotes/origin/inbox/<proj>，
#         让审计版看到"即将 push 的真实状态"；审计版内容一字不改、不伪造、rc!=0 仍拒。
#   rc 语义透传审计版：0 全过 / 2 有不过 / 3 用法或环境错（fail-closed）。
# 用法：landing_gate_prepush.sh <hub仓绝对路径> <proj> <dlv文件名> [闸脚本仓] [被检业务仓]
HUB="${1:?用法: landing_gate_prepush.sh <hub仓> <proj> <dlv> [脚本仓] [被检仓]}"
PROJ="${2:?缺 proj}"
DLV="${3:?缺 dlv}"
ZY="${4:-/workspace/zhiyuan-app}"
BIZ="${5:-$ZY}"
GATE="$ZY/verify/landing_gate_full.py"
[ -f "$GATE" ] || { echo "BLOCK 四件闸本体缺失：$GATE（fail-closed）" >&2; exit 1; }

# hook 内运行时 git 会注入 GIT_DIR 等，清掉以免 git -C 误指向 hook 仓
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES 2>/dev/null || true

TMP=$(mktemp -d /tmp/lg_proj_XXXX) || { echo "BLOCK 建投影仓失败（fail-closed）" >&2; exit 1; }
trap 'rm -rf "$TMP"' EXIT HUP INT TERM
git init -q --bare "$TMP" || { echo "BLOCK 初始化投影仓失败（fail-closed）" >&2; exit 1; }
# 关键：必须由投影仓发起 fetch，不能从 HUB 发起 push——
# 从 HUB push 会再次触发 HUB 的 pre-push hook → 重入本脚本 → 无限递归（实测卡死 2min+）
# INSTR-114 §五 / RPT-065 候选2：按令文明确 ref 投影 inbox 分支，不再用 HEAD 单点
# （HEAD 只带当前 checkout 的一个提交，instr_sha 指向历史令时投影仓里不可达 → 假 BLOCK）
git -C "$TMP" fetch -q "$HUB" \
  "+refs/heads/inbox/$PROJ:refs/remotes/origin/inbox/$PROJ" \
  "+refs/heads/main:refs/remotes/origin/main" 2>/dev/null || {
  echo "BLOCK 投影 inbox/$PROJ 分支到 origin/inbox/$PROJ 失败（fail-closed）" >&2; exit 1; }

python3 "$GATE" --proj "$PROJ" --dlv "$DLV" --hub "$TMP" \
  --landing-repo "$BIZ" --check-repo "$BIZ" --check-repo "$HUB" --against origin/main
rc=$?
[ "$rc" -eq 0 ] || echo "BLOCK 四件闸未过：$DLV rc=$rc" >&2
exit "$rc"
