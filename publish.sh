#!/usr/bin/env bash
# publish.sh — i安 App 发布正门（v0.2.21 新增，施工纪律 I-01）
# 用途：把已出包的 APK 发布到线上（COS 主链 + GitHub Release 兜底 + 切更新清单 + 端到端验证）。
# 前置：① 已跑 pkg.sh 出包（门 1）；② 每轮交付已按 I-01 分两问（「推远端？」／「推仓库？」，
#       受控词见 core-8 M3）问过用户，且用户在「推远端」这一问上明确点头才允许跑本脚本。
#       禁把 push/git 与线上发布合并成笼统「推一下」——两个动作分别问、分别点头。
# 不做：不编译、不改源码、不出包——这些是 pkg.sh（门 1）的职责。本脚本只管「发布」（门 2）。
# 用法：
#   ./publish.sh              # 真发布
#   ./publish.sh --dry-run    # 只跑前置校验（步骤 0-1），不上传/不推送
# 设计：零参数自读版本；幂等（COS 覆盖写、Release 已存在则跳过、清单已目标版则跳过 commit）；
#       失败即停并报阶段名；三态诚实（超时/网络错记「无法判定」，不误判发布失败 B-02）；
#       凭证零明文（B-05，全部运行时从文件读取，不进版本库、不打印）；顺序固定「先传文件后切清单」。
set -euo pipefail
cd "$(dirname "$0")"

# ── T3（INSTR-028）：--preflight 只 exec 总闸；默认模式开跑前先跑总闸 ──
_PUB_DIR="$(pwd)"
PFA=""
for _pf in "$_PUB_DIR/../delivery-hub/protocol/bin/preflight-all.sh" "$_PUB_DIR/protocol/bin/preflight-all.sh" /workspace/delivery-hub/protocol/bin/preflight-all.sh; do
  [ -f "$_pf" ] && { PFA="$(cd "$(dirname "$_pf")" && pwd)/$(basename "$_pf")"; break; }
done
if [ "${1:-}" = "--preflight" ]; then
  if [ -z "$PFA" ]; then echo "[publish] 无法定位 preflight-all.sh（总闸缺失）"; exit 5; fi
  exec bash "$PFA" iAn "$_PUB_DIR"
fi
if [ -n "$PFA" ]; then
  bash "$PFA" iAn "$_PUB_DIR" || { _rc=$?; echo "[publish] preflight 退出码 $_rc，停手不往下"; exit "$_rc"; }
fi

# 自测入口（不碰网络、不碰真私钥）：./publish.sh --self-test
if [ "${1:-}" = "--self-test" ]; then
  exec python3 tools/sign_release.py self-test
fi

DRY=0
[ "${1:-}" = "--dry-run" ] && DRY=1
if [ "$DRY" = 1 ]; then echo "publish.sh | DRY-RUN（只校验，不上传/不推送）"; fi

VER=$(grep '^versionName' version.properties | cut -d= -f2)
CODE=$(grep '^versionCode' version.properties | cut -d= -f2)
CLAIM="claims/v${VER}.json"

# ---------- 步骤 0：前置校验（缺一即停，报缺项）----------
echo "=== [0/7] 前置校验 v$VER/$CODE ==="
[ -f "$CLAIM" ] || { echo "FAIL|0|缺 claim $CLAIM"; exit 1; }
python3 verify/release_check.py >/tmp/pub_release_check.log 2>&1 || { echo "FAIL|0|release_check 未过，见 /tmp/pub_release_check.log"; tail -5 /tmp/pub_release_check.log; exit 1; }
python3 verify/claim_gate.py "$CLAIM" >/tmp/pub_claim.log 2>&1 || { echo "FAIL|0|claim_gate 未过，见 /tmp/pub_claim.log"; tail -5 /tmp/pub_claim.log; exit 1; }
# 从 RELEASES 版本行取 APK 名与占位 md5（APK 在 /workspace/交付/）
read -r APKNAME CLAIM_MD5 < <(python3 - "$VER" "$CODE" <<'PY'
import sys
ver, code = sys.argv[1], sys.argv[2]
for line in open('RELEASES.md', encoding='utf-8'):
    if not line.lstrip().startswith('|'): continue
    cols=[c.strip() for c in line.strip().strip('|').split('|')]
    if len(cols)>=7 and cols[0]==ver and cols[1]==code:
        print(cols[-3], cols[-2]); break
else:
    raise SystemExit('ERR|RELEASES 缺版本行 %s/%s' % (ver,code))
PY
)
APK="/workspace/交付/$APKNAME"
[ -f "$APK" ] || { echo "FAIL|0|缺 APK $APK（先跑 pkg.sh 出包）"; exit 1; }
[ -f /root/tc_cred.json ] || { echo "FAIL|0|缺 COS 凭证 /root/tc_cred.json"; exit 1; }
echo "前置 OK | APK=$APKNAME | claim_md5=$CLAIM_MD5"

# ---------- 步骤 1：算校验和（与 claim 逐字比对）----------
echo "=== [1/7] 校验和比对 ==="
MD5=$(md5sum "$APK" | awk '{print $1}')
SIZE=$(stat -c%s "$APK")
if [ -n "$CLAIM_MD5" ] && [[ "$CLAIM_MD5" =~ ^[0-9a-f]{32}$ ]] && [ "$CLAIM_MD5" != "$MD5" ]; then
  echo "FAIL|1|APK md5 与 RELEASES 不一致：实=$MD5 台账=$CLAIM_MD5（不发布坏包）"; exit 1
fi
echo "校验 OK | md5=$MD5 | size=$SIZE"
SHA256=$(sha256sum "$APK" | awk '{print $1}')
echo "sha256=$SHA256"
[ "$DRY" = 1 ] && { echo "DRY_OK | 前置校验全过，未上传未推送"; exit 0; }

# ---------- 门 1.5：清单签名（stage → 离线签 → finish）----------
# 规矩：清单是"用户会装哪个包"的唯一指认，必须先签名再发布。
# 私钥在离线设备，永不进这台机器；本脚本只验签（公钥 release/manifest_pub.pem 入仓）。
# 三态：rc=9 待签（中间态，不是失败）/ rc=2 签名缺失或不匹配（拒绝发布）/ rc=0 通过
PENDING="release/update.json.next"
SIGF="$PENDING.sig"
PUB="release/manifest_pub.pem"
if [ ! -f "$PENDING" ]; then
  python3 - "$VER" "$CODE" "$MD5" "$SHA256" "$SIZE" <<'PY'
import sys, json, time
ver, code, md5, sha, size = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4], int(sys.argv[5])
d = json.load(open('release/update.json', encoding='utf-8'))   # 继承策略字段：force/autoDownload/updateEnabled/panLinks/channel/note
d['schema'] = 'zy-release/1'
d['versionName'] = ver; d['versionCode'] = code
d['md5'] = md5; d['apkSha256'] = sha; d['size'] = size
d['apkUrl'] = 'https://b32f-static-odd-junglefowl-d5gy72abpfc22682f-1540733190.cos.ap-shanghai.myqcloud.com/update/zhiyuan-v%s.bin' % ver
d['apkFallback'] = 'https://ghfast.top/https://github.com/tvbox342078879/zhiyuan-app/releases/download/v%s/zhiyuan-v%s.apk' % (ver, ver)
for line in open('RELEASES.md', encoding='utf-8'):
    if not line.lstrip().startswith('|'): continue
    cols = [c.strip() for c in line.strip().strip('|').split('|')]
    if len(cols) >= 7 and cols[0] == ver and str(code) == cols[1]:
        d['notes'] = 'v%s：%s' % (ver, cols[3][:180]); break
d['ts'] = time.strftime('%Y-%m-%dT%H:%M:%S%z')
json.dump(d, open('release/update.json.next', 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
print('MANIFEST_OK|ver=%s|code=%s|sha256=%s|size=%s' % (ver, code, sha[:12], size))
PY
  echo "STAGE_OK|1.5|待签清单已生成 $PENDING"
  echo "下一步（在离线设备上、用不在本机的私钥）："
  echo "  python3 tools/sign_release.py sign $PENDING --key <私钥路径>"
  echo "签名产出 $SIGF 回到仓里后，重新执行 ./publish.sh 即完成发布"
  exit 9
fi

# 待签清单必须与当前版本一致，否则是过期草稿（防"签完改版本号"绕过）
PEND_CODE=$(python3 -c "import json;print(json.load(open('$PENDING'))['versionCode'])")
if [ "$PEND_CODE" != "$CODE" ]; then
  echo "FAIL|1.5|待签清单版本($PEND_CODE)≠当前版本($CODE)：草稿已过期，删除 $PENDING 后重跑"
  exit 2
fi
python3 tools/sign_release.py verify "$PENDING" --sig "$SIGF" --pub "$PUB" >/tmp/pub_sig.log 2>&1 \
  || { echo "FAIL|1.5|清单验签未通过（缺签或不匹配）—— 拒绝发布，此时包未上传、清单未切"; tail -3 /tmp/pub_sig.log; exit 2; }
echo "验签 OK | 清单与签名绑定一致"

# ASCII 名副本（COS .bin / Release .apk 都要 ASCII 名，中文名 gh 会乱码）
ASCII="/tmp/zhiyuan-v${VER}.apk"
cp "$APK" "$ASCII"

# ---------- 步骤 2：传 COS 主链 ----------
echo "=== [2/7] 传 COS update/zhiyuan-v${VER}.bin ==="
python3 - "$ASCII" "$VER" <<'PY'
import sys, json
from qcloud_cos import CosConfig, CosS3Client
local, ver = sys.argv[1], sys.argv[2]
d=json.load(open('/root/tc_cred.json'))
c=CosS3Client(CosConfig(Region='ap-shanghai', SecretId=d['SecretId'], SecretKey=d['SecretKey']))
b='b32f-static-odd-junglefowl-d5gy72abpfc22682f-1540733190'
key='update/zhiyuan-v%s.bin' % ver
try:
    c.put_object_from_local_file(Bucket=b, Key=key, LocalFilePath=local)
    print('COS_UPLOAD_OK', key)
except Exception as e:
    print('FAIL|2|COS 上传异常 %s %s' % (type(e).__name__, str(e)[:200])); raise SystemExit(1)
PY

# ---------- 步骤 3：补公共读（否则匿名 403，HANDOFF 坑）----------
echo "=== [3/7] 补公共读 ACL + 匿名 HEAD 验证 ==="
python3 - "$VER" <<'PY'
import sys, json, urllib.request
ver=sys.argv[1]
d=json.load(open('/root/tc_cred.json'))
from qcloud_cos import CosConfig, CosS3Client
c=CosS3Client(CosConfig(Region='ap-shanghai', SecretId=d['SecretId'], SecretKey=d['SecretKey']))
b='b32f-static-odd-junglefowl-d5gy72abpfc22682f-1540733190'
key='update/zhiyuan-v%s.bin' % ver
try:
    c.put_object_acl(Bucket=b, Key=key, ACL='public-read'); print('ACL_OK')
except Exception as e:
    print('FAIL|3|ACL 异常 %s %s' % (type(e).__name__, str(e)[:200])); raise SystemExit(1)
u='https://%s.cos.ap-shanghai.myqcloud.com/%s' % (b,key)
try:
    rsp=urllib.request.urlopen(urllib.request.Request(u, method='HEAD'), timeout=25)
    print('ANON_READ', rsp.status, 'len=', rsp.headers.get('Content-Length'))
except urllib.error.HTTPError as e:
    print('FAIL|3|匿名读 HTTP %s' % e.code); raise SystemExit(1)
except Exception as e:
    print('UNKNOWN|3|匿名读无法判定 %s %s（B-02，不宣布成功）' % (type(e).__name__, str(e)[:200])); raise SystemExit(2)
PY

# ---------- 步骤 4：传 GitHub Release 兜底 ----------
echo "=== [4/7] GitHub Release v$VER asset zhiyuan-v${VER}.apk ==="
if gh release view "v$VER" --repo tvbox342078879/zhiyuan-app >/dev/null 2>&1; then
  echo "Release v$VER 已存在，跳过 create（幂等）"
else
  gh release create "v$VER" "$ASCII" --title "v$VER" \
    --notes "见 RELEASES.md · $VER 行；APK md5=$MD5 size=$SIZE" \
    --repo tvbox342078879/zhiyuan-app >/tmp/pub_gh.log 2>&1 || { echo "FAIL|4|建 Release 失败，见 /tmp/pub_gh.log"; tail -8 /tmp/pub_gh.log; exit 1; }
  echo "Release v$VER 已建"
fi
# 幂等补传（2026-12-07 修）：release 已存在但 asset 缺失（上次 502 中断留 draft）时，
# 旧版直接 FAIL 卡死；改为补传 asset 再确认，脚本可自愈、可重复跑。
if ! gh release view "v$VER" --repo tvbox342078879/zhiyuan-app --json assets -q '.assets[].name' 2>/dev/null | grep -q "zhiyuan-v${VER}.apk"; then
  echo "Release v$VER 缺 asset，补传（幂等自愈）"
  gh release upload "v$VER" "$ASCII" --repo tvbox342078879/zhiyuan-app --clobber >/tmp/pub_gh_asset.log 2>&1 \
    || { echo "FAIL|4|补传 asset 失败，见 /tmp/pub_gh_asset.log"; tail -8 /tmp/pub_gh_asset.log; exit 1; }
fi
gh release view "v$VER" --repo tvbox342078879/zhiyuan-app --json assets -q '.assets[].name' 2>/dev/null | grep -q "zhiyuan-v${VER}.apk" \
  || { echo "FAIL|4|Release 仍缺 asset zhiyuan-v${VER}.apk"; exit 1; }
echo "Release asset 确认 OK"

# ---------- 步骤 5：落清单（内容已在门 1.5 验签，这里只逐字落地，不再重算）----------
echo "=== [5/7] 落更新清单（已验签内容）==="
cp "$PENDING" release/update.json
cp "$SIGF" release/update.json.sig
python3 - "$VER" "$CODE" "$SHA256" <<'PY'
import sys, json
ver, code, sha = sys.argv[1], int(sys.argv[2]), sys.argv[3]
d = json.load(open('release/update.json', encoding='utf-8'))
need = ['force', 'autoDownload', 'updateEnabled', 'panLinks', 'channel', 'note']
lost = [k for k in need if k not in d]
assert not lost, '策略字段丢失: %s' % lost
assert len(d.get('panLinks', [])) == 3, 'panLinks 数量异常'
assert d.get('versionName') == ver and d.get('versionCode') == code, '落地清单版本与当前不符'
assert d.get('apkSha256') == sha, '落地清单 sha256 与实包不符'
assert d.get('schema') == 'zy-release/1', '缺 schema 标记'
print('清单字段校验 OK（6 策略字段在，3 网盘链接在，sha256 绑定实包）')
PY
echo "清单落地 + 签名副本 release/update.json.sig"

# ---------- 步骤 6：推清单（云函数读的就是这个文件）----------
echo "=== [6/7] commit + push 清单与签名 ==="
if git diff --quiet release/update.json release/update.json.sig 2>/dev/null && [ -f release/update.json.sig ]; then
  echo "清单已是目标版，跳过 commit（幂等）"
else
  [ -f release/update.json.sig ] || { echo "FAIL|6|缺 release/update.json.sig，清单未签名不许推"; exit 2; }
  git add release/update.json release/update.json.sig
  git commit -m "release(v$VER): 更新线上清单 $VER/code$CODE + 清单签名 + COS主链 + GitHub兜底" >/dev/null
  git push origin main >/tmp/pub_push.log 2>&1 || { echo "FAIL|6|push 失败，见 /tmp/pub_push.log"; tail -8 /tmp/pub_push.log; exit 1; }
  echo "清单与签名已推送"
fi
rm -f "$PENDING"   # 草稿不留在工作区（签名副本已在 release/update.json.sig）

# ---------- 步骤 7：端到端验证 ----------
echo "=== [7/7] 云函数端到端 ==="
curl -sS --max-time 30 'https://1540733190-ft53p2ehtn.ap-guangzhou.tencentscf.com?action=version' \
  | python3 - "$VER" "$CODE" "$MD5" <<'PY'
import sys, json
ver, code, md5 = sys.argv[1], int(sys.argv[2]), sys.argv[3]
try:
    d=json.load(sys.stdin); x=d.get('data',{})
except Exception as e:
    print('UNKNOWN|7|云函数返回无法解析 %s（B-02）' % e); raise SystemExit(2)
ok = x.get('versionName')==ver and x.get('versionCode')==code and x.get('md5')==md5
print('云端:', x.get('versionName'), x.get('versionCode'), x.get('md5'))
if ok: print('PUBLISH_OK | v%s 全链路上线' % ver)
else: print('FAIL|7|云端版本/校验和不一致'); raise SystemExit(1)
PY

echo "PUBLISH_DONE | v$VER/$CODE"
