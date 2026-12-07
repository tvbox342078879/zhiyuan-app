#!/usr/bin/env bash
# check_remote.sh —— 本机能力 vs 520pro 真源 三态对账（只读，不 clone、不需凭据）
# 退出码：0 SYNCED / 1 BEHIND / 2 CANNOT（无法判定，不冒充通过）
set -uo pipefail
CB="${BOOT_HOME:-$HOME}/.codebuddy"
STATE="$CB/.520_state/STATE.json"
CACHE="$CB/.520_state/remote.cache.json"
REPO="${PRO520_REPO:-https://github.com/tvbox342078879/520pro.git}"
TTL=86400

[ -f "$STATE" ] || { echo "CANNOT|缺 STATE.json（未装或未 emit_state）"; exit 2; }
LCOMMIT=$(python3 -c "import json;print(json.load(open('$STATE')).get('commit') or '')" 2>/dev/null)
if [ -z "$LCOMMIT" ]; then
  # 本地无 commit → 尝试用同源戳里的 git_head（部署态也可能来自 COS 包）
  STAMP="$CB/judge/.SOURCE_STAMP"
  [ -f "$STAMP" ] && LCOMMIT=$(head -1 "$STAMP" | sed 's/^git_head=//')
fi
[ -n "$LCOMMIT" ] || { echo "CANNOT|STATE.json 与 SOURCE_STAMP 均无 commit"; exit 2; }

# 缓存命中（24h）→ 不联网，但标注来源
RHEAD=""; RSRC="network"
if [ -f "$CACHE" ]; then
  AGE=$(python3 -c "import json,time;print(int(time.time()-json.load(open('$CACHE')).get('checked_at',0)))" 2>/dev/null || echo 999999)
  if [ "${AGE}" -lt "${TTL}" ]; then
    RHEAD=$(python3 -c "import json;print(json.load(open('$CACHE')).get('remote_head',''))" 2>/dev/null)
    RSRC="cache(${AGE}s)"
  fi
fi
if [ -z "$RHEAD" ]; then
  OUT=$(timeout 20 git ls-remote "$REPO" refs/heads/main 2>/dev/null)
  RHEAD=$(printf '%s' "$OUT" | awk '{print $1}')
  if [ -n "$RHEAD" ]; then
    python3 - "$CACHE" "$RHEAD" <<'PY'
import json,sys,time
json.dump({"remote_head":sys.argv[2],"checked_at":int(time.time())}, open(sys.argv[1],"w"))
PY
  else
    echo "CANNOT|远端取不到（网络/仓库不可读），不冒充同步"; exit 2
  fi
fi

if [ "$LCOMMIT" = "$RHEAD" ]; then
  echo "SYNCED|local=remote=${LCOMMIT:0:12}（来源 $RSRC）"; exit 0
fi
echo "BEHIND|local=${LCOMMIT:0:12} remote=${RHEAD:0:12}（来源 $RSRC）"
echo "  处置：bash scripts/judge_sync.sh → boot_snapshot.sh → git commit/push → 再跑本命令复核"
exit 1
