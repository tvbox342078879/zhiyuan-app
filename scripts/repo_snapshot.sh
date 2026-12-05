#!/usr/bin/env bash
# 冷启动加速正门：打包真源仓（保留 .git、排除编译产物）→ 传 COS 公共读 → 公网 200 验证。
# 用法: bash scripts/repo_snapshot.sh   （零参数；凭证只从 /root/tc_cred.json 运行时读，零明文）
# 何时跑：每次主线有实质提交后刷新一次；新会话冷启动直接下载本包，绕开 GitHub 慢链。
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp /tmp/zhiyuan-repo.XXXXXX.tar.gz)"
URL_BASE="https://b32f-static-odd-junglefowl-d5gy72abpfc22682f-1540733190.cos.ap-shanghai.myqcloud.com"
KEY="repo/zhiyuan-app.tar.gz"

[ -f /root/tc_cred.json ] || { echo "FAIL|缺 COS 凭证 /root/tc_cred.json"; exit 1; }

echo "=== [1/3] 打包（保留 .git、排除 app/build 与 .gradle）==="
tar czf "$TMP" -C "$(dirname "$ROOT")" \
  --exclude='zhiyuan-app/app/build' --exclude='zhiyuan-app/.gradle' --exclude='zhiyuan-app/build' \
  zhiyuan-app
ls -lh "$TMP"

echo "=== [2/3] 传 COS + 公共读 ==="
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

echo "=== [3/3] 公网验证 ==="
CODE=$(curl -s -o /dev/null -w '%{http_code}' --max-time 20 "$URL_BASE/$KEY")
[ "$CODE" = "200" ] || { echo "FAIL|公网验证 HTTP $CODE"; exit 1; }
echo "REPO_SNAPSHOT_OK $URL_BASE/$KEY"
rm -f "$TMP"
