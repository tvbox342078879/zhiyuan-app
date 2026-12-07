#!/usr/bin/env bash
# log_deployment.sh —— 刷包成功后回写部署台账 + 打版本 tag（只允许刷包脚本调用，禁手写）
# 用法: bash scripts/log_deployment.sh <BOOT_MANIFEST.json> <整包sha256>
set -uo pipefail
MAN="${1:-}"; SHA="${2:-}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LOG="$ROOT/docs/deployments.md"
[ -f "$MAN" ] || { echo "CANNOT|缺 manifest $MAN"; exit 2; }
[ -n "$SHA" ] || { echo "CANNOT|缺整包 sha256"; exit 2; }

python3 - "$MAN" "$SHA" "$LOG" <<'PY'
import json, sys, datetime, os
man_p, sha, log_p = sys.argv[1:4]
d = json.load(open(man_p, encoding='utf-8'))
head = log_p
if not os.path.isfile(head):
    open(head,'w',encoding='utf-8').write(
      '# 520 部署台账（只由 boot_snapshot.sh 追加，禁手写）\n\n'
      '| 时间(UTC) | 版本 | commit | 包 sha256(前12) | 刷包机器 | 变更摘要 |\n'
      '|---|---|---|---|---|---|\n')
ver = d.get('version') or '?'
commit = (d.get('commit') or '?')[:12]
row = '| %s | %s | %s | %s | %s | COS boot 刷新 |\n' % (
    d.get('built_at') or datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
    ver, commit, sha[:12], os.uname().nodename)
open(head,'a',encoding='utf-8').write(row)
print('DEPLOY_LOG_OK', row.strip())
PY

# tag：版本 tag 打在 520pro 真源仓（那里是规则真源），沿用 520/vX 命名
SRC=/workspace/520pro
if [ -d "$SRC/.git" ]; then
  VER=$(python3 -c "import json;print((json.load(open('$MAN')).get('version') or '').strip())" 2>/dev/null)
  if [ -n "$VER" ] && [ "$VER" != '?' ]; then
    git -C "$SRC" tag -f "520/v$VER" HEAD 2>/dev/null && echo "TAG_OK 520/v$VER" \
      || echo "CANNOT|tag 520/v$VER 未建成（不影响包）"
  fi
fi
exit 0
