#!/usr/bin/env bash
# report_progress.sh —— B-20/S-12 正门：报进度 + 写本地凭据（供 stop_guard/next_anchor 读）
# 用法: bash scripts/report_progress.sh <项目> <版本> <四态> <下一步> <evidence> <reporter>
# 四态: IN_PROGRESS|COMPLETE|BLOCKED|STALE；evidence 必填；网络失败记 CANNOT 不冒充已报。
set -euo pipefail
CB="${BOOT_HOME:-$HOME}/.codebuddy"
URL="https://1540733190-ft53p2ehtn.ap-guangzhou.tencentscf.com"
PROJECT="${1:?project}"; VERSION="${2:-}"; STATUS="${3:-IN_PROGRESS}"
NEXT="${4:-}"; EV="${5:-}"; REPORTER="${6:-model}"

case "$STATUS" in IN_PROGRESS|COMPLETE|BLOCKED|STALE) ;; *) echo "FAIL|status 非法（四枚举）"; exit 2 ;; esac
[ -n "$EV" ] || { echo "FAIL|evidence 必填（文件:行号 或 commit）"; exit 2; }

RESP=$(curl -sS --max-time 15 -G "$URL" \
  --data-urlencode action=progress --data-urlencode op=report \
  --data-urlencode "project=$PROJECT" --data-urlencode "version=$VERSION" \
  --data-urlencode "status=$STATUS" --data-urlencode "next=$NEXT" \
  --data-urlencode "evidence=$EV" --data-urlencode "reporter=$REPORTER" \
  -w '\n%{http_code}') || { echo "CANNOT|网络失败，未报（不冒充已报）"; exit 2; }

CODE=$(printf '%s' "$RESP" | tail -1)
[ "$CODE" = "200" ] || { echo "FAIL|HTTP $CODE（400=参数非法，503=云端读失败记无法判定）"; exit 2; }
mkdir -p "$CB/.520_state"
printf '{"at":"%s","project":"%s","status":"%s","evidence":"%s"}\n' \
  "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$PROJECT" "$STATUS" "$EV" \
  > "$CB/.520_state/last_report.json"
echo "REPORT_OK $PROJECT $STATUS"
