#!/usr/bin/env bash
# report_progress.sh —— B-20/S-12 正门：报进度 + 写本地凭据（供 stop_guard/next_anchor 读）
# 用法: bash scripts/report_progress.sh <项目> <版本> <四态> <下一步> <evidence> <reporter>
# 四态唯一真源: verify/progress_contract.py → 进行中|待验收|已交付|已阻塞（INSTR-116）
# 英文 IN_PROGRESS|COMPLETE|BLOCKED|STALE 作废;非四值一律 rc≠0 拒,不写不报。
# evidence 必填;网络失败记 CANNOT 不冒充已报。
set -euo pipefail
CB="${BOOT_HOME:-$HOME}/.codebuddy"
URL="https://1540733190-ft53p2ehtn.ap-guangzhou.tencentscf.com"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
CONTRACT="$ROOT/verify/progress_contract.py"

[ -f "$CONTRACT" ] || { echo "FAIL|四态契约缺失:$CONTRACT"; exit 2; }
# 白名单与状态文件路径均从唯一真源取，写入侧/判据侧不再各写一处
ALLOWED="$(python3 "$CONTRACT" --statuses)"
STATE_REL="$(python3 "$CONTRACT" --state-rel)"

PROJECT="${1:?project}"; VERSION="${2:-}"; STATUS="${3:-进行中}"
NEXT="${4:-}"; EV="${5:-}"; REPORTER="${6:-model}"

# §1.1 写入侧只产出四个中文值，其它字符串一律拒绝（写不进去，不是报警后照写）
ok=0
for s in $ALLOWED; do [ "$STATUS" = "$s" ] && ok=1 && break; done
[ "$ok" -eq 1 ] || { echo "FAIL|status 非法（四态: $ALLOWED，英文作废不留别名）"; exit 2; }
[ -n "$EV" ] || { echo "FAIL|evidence 必填（文件:行号 或 commit）"; exit 2; }

RESP=$(curl -sS --max-time 15 -G "$URL" \
  --data-urlencode action=progress --data-urlencode op=report \
  --data-urlencode "project=$PROJECT" --data-urlencode "version=$VERSION" \
  --data-urlencode "status=$STATUS" --data-urlencode "next=$NEXT" \
  --data-urlencode "evidence=$EV" --data-urlencode "reporter=$REPORTER" \
  -w '\n%{http_code}') || { echo "CANNOT|网络失败，未报（不冒充已报）"; exit 2; }

CODE=$(printf '%s' "$RESP" | tail -1)
[ "$CODE" = "200" ] || { echo "FAIL|HTTP $CODE（400=参数非法，503=云端读失败记无法判定）"; exit 2; }
mkdir -p "$(dirname "$CB/$STATE_REL")"
printf '{"at":"%s","project":"%s","version":"%s","status":"%s","next":"%s","evidence":"%s","reporter":"%s"}\n' \
  "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$PROJECT" "$VERSION" "$STATUS" "$NEXT" "$EV" "$REPORTER" \
  > "$CB/$STATE_REL"
echo "REPORT_OK $PROJECT $STATUS"
