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
import json, sys, datetime, os, urllib.request
man_p, sha, log_p = sys.argv[1:4]
d = json.load(open(man_p, encoding='utf-8'))
# D2：台账只允许脚本追加——新增行的包 sha256 前12必须能在 COS 旁挂 .sha256 读到并一致，
# 否则该行标 ⚠未验证（不删、但不可信）。杜绝"表里说发了、实际没发"。
URL = ('https://b32f-static-odd-junglefowl-d5gy72abpfc22682f-1540733190'
       '.cos.ap-shanghai.myqcloud.com/boot/520-boot.tar.gz.sha256')
verified = 'CANNOT'
try:
    with urllib.request.urlopen(URL, timeout=15) as r:
        remote = r.read().decode('utf-8', 'replace').split()
    if remote and remote[0][:12] == sha[:12]:
        verified = 'OK'
except Exception as e:
    verified = 'CANNOT(%s)' % type(e).__name__
head = log_p
if not os.path.isfile(head):
    open(head,'w',encoding='utf-8').write(
      '# 520 部署台账（只由 boot_snapshot.sh 追加，禁手写）\n\n'
      '| 时间(UTC) | 版本 | commit | 包 sha256(前12) | COS校验 | 刷包机器 | 变更摘要 |\n'
      '|---|---|---|---|---|---|---|\n')
ver = d.get('version') or '?'
commit = (d.get('commit') or '?')[:12]
mark = '' if verified == 'OK' else ' ⚠未验证'
row = '| %s | %s | %s | %s | %s | %s | COS boot 刷新%s |\n' % (
    d.get('built_at') or datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
    ver, commit, sha[:12], verified, os.uname().nodename, mark)
open(head,'a',encoding='utf-8').write(row)
print('DEPLOY_LOG_OK', row.strip())
PY

# tag：版本 tag 打在 520pro 真源仓（那里是规则真源），沿用 520/vX 命名
# A4 连带：路径不写死，与 judge_sync.sh 同口径
SRC="${PRO520_ROOT:-${HOME}/520pro}"
[ -d "$SRC/.git" ] || SRC="/workspace/520pro"
if [ -d "$SRC/.git" ]; then
  VER=$(python3 -c "import json;print((json.load(open('$MAN')).get('version') or '').strip())" 2>/dev/null)
  if [ -n "$VER" ] && [ "$VER" != '?' ]; then
    git -C "$SRC" tag -f "520/v$VER" HEAD 2>/dev/null && echo "TAG_OK 520/v$VER" \
      || echo "CANNOT|tag 520/v$VER 未建成（不影响包）"
  fi
fi
exit 0
