#!/usr/bin/env bash
# 统一交付中枢 · 唯一入口脚本（放在 delivery-hub/protocol/bin/dlv.sh）
# 用法：
#   dlv.sh board                              # 一屏进度：谁到哪、下一步、偏差几项
#   dlv.sh progress <工程> [仓路径]           # 单项目偏差明细
#   dlv.sh incident <工程> <一句话>           # 越界/违规事件记录
#   dlv.sh enter  <工程> [仓路径]         # 开工前入场自检：规则版本+现状+领先落后+未闭环单
#   dlv.sh new    <工程> <FT|HANDOFF|ONBOARD> <阶段> [仓路径]   # 生成交付单
#   dlv.sh check  <单文件>                # 校验交付单（push 前必跑）
#   dlv.sh push   <单文件>                # 校验→写进 hub inbox/<工程>→push
# 环境变量：DLV_HUB（hub 仓本地路径，push 用）
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROTO="$(cd "$HERE/.." && pwd)"
GATES="$PROTO/gates"
PY=python3

usage() { sed -n '2,12p' "${BASH_SOURCE[0]}"; exit 2; }

cmd="${1:-}"; shift || true

case "$cmd" in
board)
  PLAN_DIR="$PROTO/../plan"
  $PY "$PLAN_DIR/progress.py" --board --plan-dir "$PLAN_DIR" --projects "${DLV_PROJECTS:-{\"520\":\"$HOME/520pro\",\"iAn\":\"$HOME/zhiyuan-app\"}}"
  exit $?
  ;;
progress)
  PLAN_DIR="$PROTO/../plan"
  $PY "$PLAN_DIR/progress.py" --check "${1:?工程}" --repo "${2:-.}" --plan-dir "$PLAN_DIR"
  exit $?
  ;;
incident)
  # dlv.sh incident <工程> <一句话>  → 在自己仓 docs/交付/ 生成越界/违规事件记录（自己写不了 audit，由审计员转记台账）
  proj="${1:?工程}"; shift || true; msg="${*:?一句话说明：谁 何时 动了什么 有无票}"
  ts=$(date +%Y%m%dT%H%M%S); f="docs/交付/INCIDENT-${proj}-${ts}.md"
  mkdir -p "$(dirname "$f")"
  { echo "---"; echo "type: INCIDENT"; echo "actor: $proj"; echo "ts: $(date -Iseconds)"; echo "hub_branch: inbox/$proj"; echo "---"; echo; echo "# 事件"; echo; echo "$msg"; echo; echo "## 处置"; echo "- 已停手：是"; echo "- 有无 AUTHZ 票：见上"; echo "- 待审计员转记 audit/LEDGER.md"; } > "$f"
  echo "已生成 $f（随后走自己的 inbox 分支推送，审计员读后转记台账）"
  ;;
enter)
  proj="${1:?工程 e.g. iAn|520}"; repo="${2:-.}"
  echo "── 入场自检 · $proj ──"
  echo "[0] 身份认领（D-17）:"
  $PY "$HERE/dlv_whoami.py" --actor "${DL_ACTOR:-$proj}" --repo "$repo" --hub-branch "inbox/$proj" 2>&1 | sed 's/^/    /'
  rc0=${PIPESTATUS[0]}
  if [ "$rc0" != "0" ]; then echo "    ✗ 身份未认领或越界 → 禁开工（要动别人仓先出 AUTHZ 单）"; exit 3; fi
  echo "[1] 进度（清单×进度对账）:"
  $PY "$PROTO/../plan/progress.py" --check "$proj" --repo "$repo" --plan-dir "$PROTO/../plan" 2>&1 | sed 's/^/    /' | head -8
  echo "[2] 规则版本: $(grep -m1 'rules_version' "$PROTO/DELIVERY-RULES.md" | sed 's/.*: *//')"
  echo "[3] 现状（hub STATE.json）:"
  $PY - "$PROTO/../STATE.json" "$proj" <<'PY'
import json,sys
try: st=json.load(open(sys.argv[1]))
except Exception as e: print("    UNKNOWN 读不到 STATE.json:",e); raise SystemExit(3)
blk=st.get("projects",{}).get(sys.argv[2])
if not blk: print("    UNKNOWN STATE.json 无此工程：%s（新项目请走 ONBOARD 接入单）"%sys.argv[2]); raise SystemExit(3)
for k in ("branch","head","phase","rules_version","open_items","blocked_by","last_audit"):
    print("    %-14s %s"%(k,blk.get(k)))
PY
  echo "[4] 双向对账:"
  $PY "$GATES/preflight_ledger.py" "$repo" 2>&1 | sed 's/^/    /'
  rc=${PIPESTATUS[0]}
  echo "[5] 未闭环单（verdict 非 PASS 的最新 3 张）:"
  ls -1 "$repo"/docs/交付/DLV-*.md 2>/dev/null | tail -3 | while read -r f; do
      printf '    %s %s\n' "$(grep -m1 '^verdict:' "$f" | sed 's/verdict: *//')" "$(basename "$f")"
  done
  echo
  [ "$rc" -eq 0 ] && echo "ENTRY OK 可开工（须以本屏 领先/落后 两数为开工依据）" && exit 0
  echo "ENTRY BLOCK rc=$rc —— 按上面 UNKNOWN/BLOCK 处置后方可开工"; exit "$rc"
  ;;
new)
  proj="${1:?}"; type="${2:?FT|HANDOFF|ONBOARD}"; phase="${3:?}"; repo="${4:-.}"
  d="$repo/docs/交付"; mkdir -p "$d"
  seq=$(ls -1 "$d"/DLV-"$proj"-* 2>/dev/null | sed 's/.*-\([0-9]\{3\}\)\.md/\1/' | sort -n | tail -1)
  seq=$(printf '%03d' $(( ${seq:-0} + 1 )))
  id="DLV-$proj-$(date +%Y%m%d)-$seq"; f="$d/$id.md"
  sed -e "s/DLV-PROJ-DATE-SEQ/$id/" -e "s/^project: .*/project: $proj/" \
      -e "s/^type: .*/type: $type/" -e "s/^phase: .*/phase: $phase/" \
      -e "s/^ts: .*/ts: $(date +%Y-%m-%dT%H:%M%z)/" "$PROTO/templates/DLV.md" > "$f"
  echo "已生成 $f"; echo "填完跑: dlv.sh check $f"
  ;;
check)
  f="${1:?单文件}"; $PY "$HERE/dlv_check.py" "$f"
  ;;
push)
  f="${1:?单文件}"; proj=$(grep -m1 '^project:' "$f" | sed 's/project: *//')
  $PY "$HERE/dlv_check.py" "$f" || { echo "校验未过，拒绝 push"; exit 1; }
  hub="${DLV_HUB:-$PROTO/..}"
  mkdir -p "$hub/inbox/$proj"
  cp "$f" "$hub/inbox/$proj/"
  id=$(grep -m1 '^dlv_id:' "$f" | sed 's/dlv_id: *//')
  vd=$(grep -m1 '^verdict:' "$f" | sed 's/verdict: *//')
  ( cd "$hub" && git add "inbox/$proj" && \
    git commit -q -m "DLV: $id $vd" && \
    git push -q origin "HEAD:inbox/$proj" ) && echo "PUSHED $id -> inbox/$proj ($(git -C "$hub" rev-parse --short HEAD))"
  # D-15 审计可读性：同步到公开只读镜像
  if git -C "$hub" remote get-url mirror >/dev/null 2>&1; then
    ( cd "$hub" && git push -q mirror HEAD:mirror ) && echo "MIRROR 已同步 (D-15)"
  else
    echo "MIRROR 未配置 —— git remote add mirror <公开镜像仓URL>（D-15 要求，否则审计员看不见 = 未交付）"
  fi
  ;;
sync)
  hub="${DLV_HUB:-$PROTO/..}"
  git -C "$hub" remote get-url mirror >/dev/null 2>&1 || { echo "BLOCK 无 mirror remote（D-15）"; exit 1; }
  git -C "$hub" add -A && { git -C "$hub" commit -q -m "sync: hub 快照 $(date +%FT%T)" || true; }
  git -C "$hub" push -q origin HEAD:main && echo "main 已推"
  git -C "$hub" push -q mirror HEAD:mirror && echo "mirror 已同步 $(git -C "$hub" rev-parse --short HEAD)"
  ;;
*) usage ;;
esac
