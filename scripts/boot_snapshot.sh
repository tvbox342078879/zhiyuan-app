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

echo "=== [1/6] 包完整性预检 ==="
for f in install.sh selfcheck.sh settings.hooks.json rules/core-8.md rules/施工纪律.md \
         PANORAMA.md hooks/next_anchor.py hooks/guard_cmd.py skills/probe-hub/SKILL.md \
         skills/tvbox-core/scripts/core.py skills/learn-hub/SKILL.md \
         judge/verify/tests/test_guard_cmd.py judge/hooks/guard_cmd.py; do
  [ -f "$SRC/$f" ] || { echo "FAIL|包内缺 $f"; exit 1; }
done
echo "  ✓ 关键件齐全"

# A3+D2：规则副本同源硬断言——boot/rules/* 必须与 judge/通用层/rules/* 逐字相同。
# 手改 boot/rules 一个空格即 FAIL 拒绝上传，从源头堵"改副本不改真源"的假闭环。
python3 - "$SRC" <<'PY'
import hashlib, os, sys
root = sys.argv[1]
for f in ('core-8.md', '施工纪律.md'):
    a = os.path.join(root, 'rules', f)
    b = os.path.join(root, 'judge', '通用层', 'rules', f)
    ha = hashlib.sha256(open(a,'rb').read()).hexdigest()
    hb = hashlib.sha256(open(b,'rb').read()).hexdigest()
    if ha != hb:
        print('FAIL|规则副本分叉：%s (%s != %s)——先跑 judge_sync.sh 从真源覆盖' % (f, ha[:12], hb[:12]))
        sys.exit(1)
print('  ✓ 规则副本同源（boot/rules == judge/通用层/rules）')
PY

echo "=== [2/6] 包内 SHA256SUMS + BOOT_MANIFEST.json（身份可追溯）==="
python3 - "$SRC" <<'PY'
import hashlib, json, os, subprocess, sys, datetime
root = sys.argv[1]
# SHA256SUMS：覆盖包内全部文件，排除自身/manifest/整包摘要/易变缓存
skip = {'SHA256SUMS', 'BOOT_MANIFEST.json'}
lines = []
for dp, dns, fns in os.walk(root):
    dns[:] = [d for d in dns if d not in ('.git', '__pycache__')]
    for fn in fns:
        if fn in skip or fn.endswith('.pyc'): continue
        p = os.path.join(dp, fn); rel = os.path.relpath(p, root)
        lines.append('%s  %s' % (hashlib.sha256(open(p,'rb').read()).hexdigest(), rel))
lines.sort()
open(os.path.join(root,'SHA256SUMS'),'w').write('\n'.join(lines)+'\n')
# manifest：版本/commit/built_at/payload摘要/计数（commit 取戳，与真源 HEAD 同源）
stamp = os.path.join(root,'judge','.SOURCE_STAMP')
head = ''
if os.path.isfile(stamp):
    head = open(stamp).readline().strip().split('=',1)[-1]
def cnt(pred): return sum(1 for l in lines if pred(l.split('  ',1)[-1].replace(os.sep,'/')))
skills_dir = os.path.join(root,'skills')
skills = sorted(n for n in os.listdir(skills_dir)
                if os.path.isdir(os.path.join(skills_dir,n))) if os.path.isdir(skills_dir) else []
# C2：包内实装数与装完后可达数分字段，不再用 skills 一个词同时表达两件事
jg = os.path.join(root,'judge','通用层','skills')
jc = os.path.join(root,'judge','能力层','tvbox','skills')
judge_generic = sorted(n for n in os.listdir(jg) if os.path.isdir(os.path.join(jg,n))) if os.path.isdir(jg) else []
judge_cap = sorted(n for n in os.listdir(jc) if os.path.isdir(os.path.join(jc,n))) if os.path.isdir(jc) else []
installed_after = sorted(set(skills) | set(judge_generic) | set(judge_cap))
man = {
  'schema': '520-boot-manifest/1',
  'version': open(os.path.join(root,'judge','VERSION'), encoding='utf-8').read().strip()
             if os.path.isfile(os.path.join(root,'judge','VERSION')) else '',
  'commit': head,
  'built_at': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
  'payload': {'files': len(lines),
              'sha256': hashlib.sha256('\n'.join(lines).encode()).hexdigest()},
  'counts': {
    'pack_skills': len(skills),
    'judge_generic_skills': len(judge_generic),
    'judge_capability_skills': len(judge_cap),
    'installed_after_install': len(installed_after),
    'hooks': cnt(lambda r: r.startswith('hooks/') and r.endswith('.py')),
    'rules': cnt(lambda r: r.startswith('rules/')),
    'judge_tests': cnt(lambda r: '/verify/tests/test_' in r and r.endswith('.py')),
  },
  'skills': skills,
  'skills_after_install': installed_after,
}
json.dump(man, open(os.path.join(root,'BOOT_MANIFEST.json'),'w'), ensure_ascii=False, indent=2)
print('MANIFEST_OK commit=%s files=%d hooks=%d judge_tests=%d pack_skills=%d installed=%d' %
      (head[:12], len(lines), man['counts']['hooks'], man['counts']['judge_tests'],
       man['counts']['pack_skills'], man['counts']['installed_after_install']))
PY

echo "=== [3/6] 打包（boot/ 为顶层目录）==="
tar czf "$TMP" -C "$(dirname "$SRC")" boot
ls -lh "$TMP"
SHA=$(sha256sum "$TMP" | cut -d' ' -f1)
printf '%s  %s\n' "$SHA" "$(basename "$KEY")" > "$TMP.sha256"
cat "$TMP.sha256"

echo "=== [4/6] 上传 tar.gz + 旁挂 .sha256（均公共读）==="
python3 - "$TMP" "$KEY" "$TMP.sha256" "$KEY.sha256" <<'PY'
import json, sys
from qcloud_cos import CosConfig, CosS3Client
local, key, sh_local, sh_key = sys.argv[1:5]
d = json.load(open('/root/tc_cred.json'))
c = CosS3Client(CosConfig(Region='ap-shanghai', SecretId=d['SecretId'], SecretKey=d['SecretKey']))
b = 'b32f-static-odd-junglefowl-d5gy72abpfc22682f-1540733190'
for lp, kp in ((local,key),(sh_local,sh_key)):
    c.put_object_from_local_file(Bucket=b, Key=kp, LocalFilePath=lp)
    c.put_object_acl(Bucket=b, Key=kp, ACL='public-read')
    print('COS_UPLOAD_OK', kp)
PY

echo "=== [5/6] 公网验证 + sha256 自证 ==="
CODE=$(curl -s -o /dev/null -w '%{http_code}' --max-time 20 "$URL_BASE/$KEY")
[ "$CODE" = "200" ] || { echo "FAIL|包公网验证 HTTP $CODE"; exit 1; }
CODE2=$(curl -s -o /dev/null -w '%{http_code}' --max-time 20 "$URL_BASE/$KEY.sha256")
[ "$CODE2" = "200" ] || { echo "FAIL|旁挂 sha256 公网验证 HTTP $CODE2"; exit 1; }
curl -fsL --max-time 30 -o "$TMP.verify" "$URL_BASE/$KEY"
( cd "$(dirname "$TMP")" && sed "s#$(basename "$KEY")#$(basename "$TMP.verify")#" "$TMP.sha256" | sha256sum -c - ) \
  || { echo "FAIL|下载后 sha256 校验不符（包损坏或中间人）"; exit 1; }
echo "  ✓ 公网 200 + sha256 自证 OK"

echo "=== [6/6] 回写 deployments 台账 + 版本 tag ==="
bash "$ROOT/scripts/log_deployment.sh" "$SRC/BOOT_MANIFEST.json" "$SHA" || echo "  · 台账回写 CANNOT，不阻断上传"
MD5=$(md5sum "$TMP" | cut -d' ' -f1)
echo "BOOT_SNAPSHOT_OK $URL_BASE/$KEY  md5=$MD5 sha256=$SHA"
rm -f "$TMP" "$TMP.sha256" "$TMP.verify"
