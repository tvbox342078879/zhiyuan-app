#!/usr/bin/env bash
# 冷启动加速正门：打包 520-boot 引导包（规则+钩子+接线+双核三技能）→ 传 COS 公共读 → 公网 200 验证。
# 用法: bash scripts/boot_snapshot.sh   （零参数；凭证只从 /root/tc_cred.json 运行时读，零明文）
# 何时跑：任一钩子/规则/技能接线变更后跑一次，刷新新会话冷启动包。
# 新会话一条命令：见 COLD_START.md 第 1 步。
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$ROOT/boot"
[ -d "$SRC" ] || { echo "FAIL|缺引导包源目录 $SRC"; exit 1; }
TMP="$(mktemp /tmp/520-boot.XXXXXX.tar.gz)"
URL_BASE="https://b32f-static-odd-junglefowl-d5gy72abpfc22682f-1540733190.cos.ap-shanghai.myqcloud.com"
KEY="boot/520-boot.tar.gz"

[ -f /root/tc_cred.json ] || { echo "FAIL|缺 COS 凭证 /root/tc_cred.json"; exit 1; }

echo "=== [0/4] 真源同源硬闸（动了 520 必须同步，从源头杜绝旧包上传）==="
FRESH_OUT="$(bash "$ROOT/boot/scripts/check_boot_fresh.sh" 2>&1)"
FRESH_RC=$?
printf '%s\n' "$FRESH_OUT" | sed 's/^/   /'
case "$FRESH_RC" in
  0) echo "  ✓ 包与 520pro 真源同源" ;;
  1) echo "FAIL|包已过期——先跑 bash scripts/judge_sync.sh 盖戳再上传"; exit 1 ;;
  *) echo "FAIL|无法判定同源（$FRESH_OUT）——上传正门必须在真源机跑，拒绝盲传"; exit 1 ;;
esac

echo "=== [1/4] 包完整性预检 ==="
for f in install.sh selfcheck.sh settings.hooks.json rules/core-8.md rules/施工纪律.md \
         PANORAMA.md hooks/next_anchor.py hooks/guard_cmd.py skills/probe-hub/SKILL.md \
         skills/tvbox-core/scripts/core.py skills/learn-hub/SKILL.md \
         judge/verify/tests/test_guard_cmd.py judge/hooks/guard_cmd.py; do
  [ -f "$SRC/$f" ] || { echo "FAIL|包内缺 $f"; exit 1; }
done
echo "  ✓ 关键件齐全"

echo "=== [2/4] 打包（boot/ 为顶层目录）==="
tar czf "$TMP" -C "$(dirname "$SRC")" boot
ls -lh "$TMP"

echo "=== [3/4] 传 COS + 公共读 ==="
python3 - "$TMP" "$KEY" <<'PY'
import json, sys
from qcloud_cos import CosConfig, CosS3Client
local, key = sys.argv[1], sys.argv[2]
d = json.load(open('/root/tc_cred.json'))
c = CosS3Client(CosConfig(Region='ap-shanghai', SecretId=d['SecretId'], SecretKey=d['SecretKey']))
b = 'b32f-static-odd-junglefowl-d5gy72abpfc22682f-1540733190'
c.put_object_from_local_file(Bucket=b, Key=key, LocalFilePath=local)
c.put_object_acl(Bucket=b, Key=key, ACL='public-read')
print('COS_UPLOAD_OK', key)
PY

echo "=== [4/4] 公网验证 ==="
CODE=$(curl -s -o /dev/null -w '%{http_code}' --max-time 20 "$URL_BASE/$KEY")
[ "$CODE" = "200" ] || { echo "FAIL|公网验证 HTTP $CODE"; exit 1; }
MD5=$(md5sum "$TMP" | cut -d' ' -f1)
echo "BOOT_SNAPSHOT_OK $URL_BASE/$KEY  md5=$MD5"
rm -f "$TMP"
