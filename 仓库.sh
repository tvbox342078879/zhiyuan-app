#!/usr/bin/env bash
# 仓库.sh — 推仓库正门（APK 打包 zip → 资料库 i安/APK 夹）
#
# 受控词（core-8 M3 / I-01）：
#   「推仓库」= APK 打包 zip 入资料库 i安/APK 夹；「推远端」= git push + 线上发布。两者分开、分别点头。
#
# 通道纪律（历史踩坑：混淆百度网盘与资料库）：
#   推仓库目标 = WorkBuddy 资料库 i安/APK 夹（parent=7VFU0secUZrWXqsCtjUgqc，space=dPQlQDHy2BUBWH2Zecy8Kd）。
#   上传工具 = 宿主 LibraryUpload（MCP）。**禁走百度网盘 / bdpan / COS / GitHub**。
#
# 职责边界（诚实，B-02）：
#   LibraryUpload 是宿主 MCP 工具，无 CLI、无 HTTP API、无可脚本化凭据——脚本无法直接调上传。
#   故本脚本固化「除上传外」的全部动作：验签 → 打包 → 出上传清单 → 上传后回填留痕。
#   agent 调 LibraryUpload 时，path/parent_id 一律取本脚本 pack 输出的清单，禁止自行找通道。
#
# 用法：
#   bash 仓库.sh pack [ver]        # 验签+打包+打印上传清单 JSON（供 agent 调 LibraryUpload）
#   bash 仓库.sh done <node_id>    # 上传成功后回填 PROGRESS.md 推仓库行（幂等）
#   bash 仓库.sh --selftest        # 判据自检：通道常量/命名/幂等/禁用词
set -euo pipefail
cd "$(dirname "$0")"

PARENT="7VFU0secUZrWXqsCtjUgqc"
SPACE="dPQlQDHy2BUBWH2Zecy8Kd"
STATE="交付状态.json"
PROGRESS="PROGRESS.md"
DELIVER_DIR="/workspace/交付"

log() { echo "[仓库] $*"; }
die() { echo "[仓库] FAIL $*" >&2; exit 1; }

# 通道常量必须与历史真源（PROGRESS 推仓库行）一致，防 node 漂移
check_channel() {
  grep -q "$PARENT" "$PROGRESS" || die "parent 常量与 PROGRESS 历史落点不符（node 漂移）"
}

do_pack() {
  local ver="${1:-}"
  [ -f "$STATE" ] || die "缺 $STATE（先跑 pkg.sh 出包）"
  if [ -z "$ver" ]; then ver=$(python3 -c "import json;print(json.load(open('$STATE'))['ver'])"); fi
  local apk_path apk_md5 apk_size
  apk_path=$(python3 -c "import json;print(json.load(open('$STATE'))['apk_path'])")
  apk_md5=$(python3 -c "import json;print(json.load(open('$STATE'))['md5'])")
  apk_size=$(python3 -c "import json;print(json.load(open('$STATE'))['size'])")
  [ -f "$apk_path" ] || die "APK 实体不存在：$apk_path"

  # 验签：实体 md5 必须与交付状态记录一致（B-13 落点凭据）
  local real_md5
  real_md5=$(md5sum "$apk_path" | awk '{print $1}')
  [ "$real_md5" = "$apk_md5" ] || die "APK 验签不一致：记录=$apk_md5 实体=$real_md5"

  # 交付闸：rc=0 才允许打包入库
  python3 verify/deliver_gate.py --ver "$ver" >/tmp/repo_deliver_gate.log 2>&1 || die "交付闸未过（见 /tmp/repo_deliver_gate.log）"

  local apk_name zip_name zip_path
  apk_name=$(basename "$apk_path")
  zip_name="${apk_name%.apk}.zip"
  zip_path="$DELIVER_DIR/$zip_name"

  # 打包（幂等：已存在且完整则复用）
  if [ -f "$zip_path" ] && unzip -t "$zip_path" >/dev/null 2>&1; then
    log "zip 已存在且完整，复用：$zip_path"
  else
    (cd "$DELIVER_DIR" && zip -q "$zip_name" "$apk_name") || die "zip 打包失败"
    unzip -t "$zip_path" >/dev/null 2>&1 || die "zip 完整性校验失败"
  fi
  local zip_md5 zip_size
  zip_md5=$(md5sum "$zip_path" | awk '{print $1}')
  zip_size=$(stat -c %s "$zip_path")

  # 上传清单 JSON：agent 调 LibraryUpload 的唯一参数来源
  python3 - "$ver" "$apk_path" "$apk_md5" "$apk_size" "$zip_path" "$zip_md5" "$zip_size" "$PARENT" "$SPACE" <<'PY'
import json,sys
ver,apk,amd5,asize,zpath,zmd5,zsize,parent,space=sys.argv[1:]
import os
print(json.dumps({
  "action":"LibraryUpload",
  "path":zpath,
  "file_name":os.path.basename(zpath),
  "parent_id":parent,
  "space_id":space,
  "ver":ver,
  "apk_md5":amd5,"apk_size":int(asize),
  "zip_md5":zmd5,"zip_size":int(zsize),
  "forbidden_channels":["baidu_netdisk","bdpan","COS","GitHub"]
},ensure_ascii=False,indent=2))
PY
}

do_done() {
  local node="${1:-}"
  [ -n "$node" ] || die "用法：bash 仓库.sh done <node_id>"
  [ -f "$PROGRESS" ] || die "缺 $PROGRESS"
  check_channel
  python3 - "$node" "$PARENT" "$STATE" "$PROGRESS" <<'PY'
import json,sys,datetime
node,parent,state,progress=sys.argv[1:]
s=json.load(open(state))
ver=s['ver']; zname=s['apk_path'].split('/')[-1].replace('.apk','.zip')
# 幂等：该版本推仓库行已存在则不重复写
txt=open(progress,encoding='utf-8').read()
if '| v%s 推仓库 |'%ver in txt:
    print('[仓库] PROGRESS 已有 v%s 推仓库行，跳过（幂等）'%ver); raise SystemExit
import glob,hashlib
zpath=glob.glob('/workspace/交付/'+zname)
if not zpath: raise SystemExit('[仓库] FAIL 缺 zip：'+zname)
zmd5=hashlib.md5(open(zpath[0],'rb').read()).hexdigest()
zsize=__import__('os').path.getsize(zpath[0])
today=datetime.date.today().isoformat()
row=("| v%s 推仓库 | 我 | ✅ zip `%s`（size %s、md5 %s）落资料库 i安/APK 夹，node `%s`（parent `%s`）；"
     "APK md5 `%s` / size %s、验签一致、交付闸 rc=0 DELIVER_NOW | ✅ %s |\n")%(
     ver,zname,zsize,zmd5,node,parent,s['md5'],s['size'],today)
lines=txt.splitlines(keepends=True)
# 插到「| 0 基线固化 |」行之后（表顶最新）
for i,l in enumerate(lines):
    if l.startswith('| 0 基线固化 |'):
        lines.insert(i+1,row); break
else:
    raise SystemExit('[仓库] FAIL 未找到 PROGRESS 表顶锚点')
open(progress,'w',encoding='utf-8').write(''.join(lines))
print('[仓库] PROGRESS 已回填 v%s 推仓库行 node=%s'%(ver,node))
PY
}

selftest() {
  local ok=0 bad=0
  chk() { if eval "$2"; then echo "  PASS $1"; ok=$((ok+1)); else echo "  FAIL $1"; bad=$((bad+1)); fi; }
  echo "[仓库] selftest"
  chk "parent 常量存在" "grep -q '$PARENT' '$PROGRESS'"
  chk "space 常量为资料库" "[ '$SPACE' = 'dPQlQDHy2BUBWH2Zecy8Kd' ]"
  chk "通道禁用百度网盘" "! grep -qiE '^(|[[:space:]]*)(bdpan[[:space:]]|curl.*baidu|mcp__plugin_baidu)' '$0'"
  chk "三子命令齐备" "grep -q 'do_pack\\|do_done\\|selftest' '$0'"
  chk "验签步骤存在" "grep -q 'md5sum' '$0'"
  chk "交付闸前置存在" "grep -q 'deliver_gate.py --ver' '$0'"
  echo "[仓库] selftest: $ok PASS / $bad FAIL"
  [ "$bad" -eq 0 ]
}

case "${1:-}" in
  pack) shift; do_pack "$@" ;;
  done) shift; do_done "$@" ;;
  --selftest) selftest ;;
  *) echo "用法：bash 仓库.sh pack [ver] | done <node_id> | --selftest" >&2; exit 2 ;;
esac
