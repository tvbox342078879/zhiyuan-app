#!/usr/bin/env bash
# ============================================================
#  冷启动包新鲜度硬闸：判定 boot/judge 是否与 520pro 真源同版
#  ------------------------------------------------------------
#  三态：FRESH(0) / STALE(1) / CANNOT(2 无法判定，不阻断)
#  FRESH 条件：judge/.SOURCE_STAMP.git_head == 520pro HEAD
#           且 stamp 记录的文件 sha256 逐个与 boot/judge 实际内容一致
#           且真源 HEAD 能取到（取不到=无法判定，不冒充通过）
#  用法：bash scripts/check_boot_fresh.sh     （零参数，只读，不联网）
#  源头纪律：judge_sync.sh 盖戳 → 本脚本验戳 → boot_snapshot.sh 上传前必过此闸
# ============================================================
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
JUDGE="$ROOT/judge"
STAMP="$JUDGE/.SOURCE_STAMP"
SRC="${PRO520_ROOT:-/workspace/520pro}"

if [ ! -f "$STAMP" ]; then
  echo "STALE|缺 .SOURCE_STAMP（boot/judge 未由 judge_sync.sh 同步盖戳）"
  exit 1
fi
if [ ! -d "$SRC/.git" ]; then
  echo "CANNOT|520pro 真源 $SRC 不可读（真机冷启动属正常，不阻断）"
  exit 2
fi
SRC_HEAD="$(git -C "$SRC" rev-parse HEAD 2>/dev/null)"
[ -n "$SRC_HEAD" ] || { echo "CANNOT|520pro HEAD 取不到"; exit 2; }

python3 - "$STAMP" "$SRC_HEAD" "$JUDGE" <<'PY'
import hashlib, os, sys
stamp, src_head, judge = sys.argv[1:4]
kv = {}
for line in open(stamp, encoding='utf-8'):
    if '=' in line:
        k, v = line.rstrip('\n').split('=', 1)
        kv[k] = v
if kv.get('git_head', '') != src_head:
    print('STALE|包戳 git_head=%s ≠ 520pro HEAD=%s（真源已动，先跑 judge_sync.sh）'
          % (kv.get('git_head', '<空>')[:12], src_head[:12]))
    sys.exit(1)
if not kv.get('files'):
    print('STALE|包戳缺 files 清单'); sys.exit(1)
bad = []
missing = []
for rel, want in (x.split(' ', 1) for x in kv['files'].split(',') if x):
    p = os.path.join(judge, rel)
    if not os.path.isfile(p):
        missing.append(rel); continue
    got = hashlib.sha256(open(p, 'rb').read()).hexdigest()
    if got != want:
        bad.append(rel)
if missing:
    print('STALE|包内文件缺失 %d 个：%s' % (len(missing), ','.join(missing[:5]))); sys.exit(1)
if bad:
    print('STALE|包内文件与戳不符 %d 个：%s' % (len(bad), ','.join(bad[:5]))); sys.exit(1)
print('FRESH|git_head=%s / %d 个文件 sha256 全一致' % (src_head[:12], len(kv['files'].split(','))))
PY
exit $?
