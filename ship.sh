#!/usr/bin/env bash
# 出包正门（唯一入口）：源码机检前置 → 编译一次（缓存+并行，daemon 崩了自动回退冷编译）
#                    → 出包 → 即刻发 DELIVER_READY + 写「可交付(待验证)」状态（交付前置 v0.7.85）
#                    → md5 回填 → 实体包机检 → trap 按真实退出码写凭据并收口交付状态
# 交付诚实底线：包一产出即可交付实物，但机器凭据始终由 EXIT trap 按真实 rc 写，绝不提前宣告 COMPLETE。
# 用法: ./ship.sh <版本名> <版本码> <APK文件名> <claim文件>
#       ./ship.sh --dry-run <版本名> <版本码> <APK文件名> <claim文件>  # 只跑机检，不编译
set -euo pipefail

# ── T3（INSTR-028）：--preflight 只 exec 总闸；默认模式开跑前先跑总闸 ──
_SHIP_DIR="$(cd "$(dirname "$0")" && pwd)"
PFA=""
for _pf in "$_SHIP_DIR/../delivery-hub/protocol/bin/preflight-all.sh" "$_SHIP_DIR/protocol/bin/preflight-all.sh" /workspace/delivery-hub/protocol/bin/preflight-all.sh; do
  [ -f "$_pf" ] && { PFA="$(cd "$(dirname "$_pf")" && pwd)/$(basename "$_pf")"; break; }
done
if [ "${1:-}" = "--preflight" ]; then
  if [ -z "$PFA" ]; then echo "[ship] 无法定位 preflight-all.sh（总闸缺失）"; exit 5; fi
  exec bash "$PFA" iAn "$_SHIP_DIR"
fi
if [ -n "$PFA" ]; then
  bash "$PFA" iAn "$_SHIP_DIR" || { _rc=$?; echo "[ship] preflight 退出码 $_rc，停手不往下"; exit "$_rc"; }
fi

DRY=0
if [ "${1:-}" = "--dry-run" ]; then DRY=1; shift; fi

VER="${1:?用法: ship.sh <版本名> <版本码> <APK文件名> <claim文件>}"
CODE="${2:?缺版本码}"
APKNAME="${3:?缺 APK 文件名}"
CLAIM="${4:?缺 claim 文件}"

cd "$(dirname "$0")"

# v0.7.76 防呆：APK 文件名不再信手填的第 3 参数，改为从 RELEASES.md 按「版本名+版本码」自动定位占位行读取。
# 根因：出包曾两次因手填文件名与占位行不一致被前置校验拦下（B-03/B-08）。此处把「人填」从链路中移除。
# 第 3 参数保留只为兼容旧调用签名；若与自动推导值不一致，警告但不阻断（自动值始终为准）。
AUTO_APK="$(python3 - "$VER" "$CODE" <<'PY'
import sys
ver, code = sys.argv[1], sys.argv[2]
for line in open('RELEASES.md', encoding='utf-8'):
    if not line.lstrip().startswith('|'):
        continue
    cols = [c.strip() for c in line.strip().strip('|').split('|')]
    if len(cols) >= 7 and cols[0] == ver and cols[1] == code:
        print(cols[-3])   # APK 文件列（从右数第 3 列：日期/版本码前的描述列可能含 |，故从右取）
        break
else:
    raise SystemExit('RELEASES 未找到版本行: %s / %s' % (ver, code))
PY
)"
if [ -n "$AUTO_APK" ]; then
  if [ "$APKNAME" != "$AUTO_APK" ]; then
    echo "[防呆] 手填 APK 名 '$APKNAME' 与占位行不一致，已自动改用 '$AUTO_APK'（占位行为准）"
  fi
  APKNAME="$AUTO_APK"
fi
GRADLE=/opt/gradle813/gradle-8.13/bin/gradle
LOGDIR="${LOGDIR:-/tmp}"
LOG="$LOGDIR/build_v${VER//./}.log"
OUT="/workspace/交付/$APKNAME"
# v0.7.77 完成判定机制：结束点写机器凭据（含退出码），供 verify/ship_delivery.py 三态复核。
# 取代"收到后台通知→肉眼读日志"的人肉判定。dry-run 分支在 trap 注册前 exit，不写凭据。
SHIP_RESULT="$LOGDIR/ship_result_v${VER//./}.json"

echo "=== [1/4] 源码机检前置（编译前一次性跑完，杜绝后置返工）==="
python3 verify/claim_gate.py "$CLAIM"
python3 verify/panel_align_check.py
python3 verify/capability_check.py
python3 verify/history_align_check.py
python3 verify/account_gate.py
# v0.7.49 提速：占位行前置校验——纯文本能查的绝不留到出包后回填才炸（消灭 24s 返工）
# v0.7.101 幂等重跑：出包中断后重跑同一版本，占位行已被上轮回填成实值，旧校验必炸（本轮实测撞闸 2 次）。
# 改为：占位行「⏳待构建」或同 APK 名行已带 32 位 md5 实值，任一存在即放行；另校验新版本行必须登记在表顶。
python3 - "$APKNAME" "$VER" <<'PY'
import sys, re
s = open('RELEASES.md', encoding='utf-8').read()
apk, ver = sys.argv[1], sys.argv[2]
placed = '| ' + apk + ' | ⏳待构建 |'
filled = re.search(r'\| ' + re.escape(apk) + r' \| [0-9a-f]{32} \|', s)
if placed not in s and not filled:
    raise SystemExit('RELEASES 缺待构建占位行或已回填行: ' + placed)
# 表顶校验：版本机检 T3/T4 取首数据行当最新版，行序错要到出包后 [4/4] 才炸（本轮实测撞闸 1 次）——提前到前置。
first_row = next((l for l in s.splitlines() if l.lstrip().startswith('| 0.')), '')
if ver not in first_row:
    raise SystemExit('RELEASES 新版本行必须登记在表顶（首数据行）: 首行是「' + first_row[:60] + '…」，不含 ' + ver)
print('占位行前置校验：OK（' + ('已回填·幂等重跑' if filled else '待构建') + '）')
PY

if [ "$DRY" = "1" ]; then
  echo "DRY_RUN_OK | 源码机检全过 | 跳过编译出包"
  # v0.7.76 闭环：dry-run 真成功（机检全过、set -e 未提前退出）才记账，
  # 供 PreToolUse·ship_dryrun_guard 只读判定。dry-run 失败不记账 → 裸出包被拦。
  python3 - "$VER" <<'PY'
import sys, os, json, time
ver = sys.argv[1]
state = os.environ.get('SHIP_GUARD_STATE') or os.path.join(
    os.path.expanduser('~'), '.codebuddy', 'hooks', '.ship_dryrun_state.json')
try:
    d = json.load(open(state, encoding='utf-8'))
    if not isinstance(d, dict):
        d = {}
except Exception:
    d = {}
d[ver] = int(time.time())
try:
    os.makedirs(os.path.dirname(state), exist_ok=True)
    tmp = state + '.tmp'
    json.dump(d, open(tmp, 'w', encoding='utf-8'))
    os.replace(tmp, state)
except Exception:
    pass  # 账本写失败不阻断出包（fail-open，ship.sh 前置校验仍是闸）
PY
  exit 0
fi

# 结束点凭据：trap EXIT 统一写，rc 取自脚本真实退出码；set -e 下任何中途失败也记 FAILED。
# 只在非 dry-run 注册（dry-run 分支已 exit 0）。写凭据失败不阻断出包本身（fail-open，凭据缺失时判定脚本报 UNKNOWN）。
_ship_write_result() {
  local rc="$1"
  python3 - "$SHIP_RESULT" "$rc" "$VER" "$CODE" "${MD5:-}" "${SIZE:-}" "$OUT" <<'PY' || true
import sys, os, json, time
p, rc, ver, code, md5, size, apk = sys.argv[1:8]
d = {"status": "COMPLETE" if rc == "0" else "FAILED", "rc": int(rc),
     "ver": ver, "code": int(code), "md5": md5,
     "size": int(size) if size.lstrip('-').isdigit() else 0,
     "apk": apk, "ts": int(time.time())}
try:
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + '.tmp'
    json.dump(d, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False)
    os.replace(tmp, p)
except Exception:
    pass
# v0.7.85 交付状态按真实退出码收口：凭据写完同步把「可交付」升级为已验证(COMPLETE)或翻回不可交付(FAILED)。
# 两处读同一个 rc 变量，绝不与凭据脱节——交付状态不是第二套真源，是凭据的镜像。
try:
    import time as _t
    sp = '交付状态.json'
    if os.path.isfile(sp):
        sd = json.load(open(sp, encoding='utf-8'))
        sd['ship_state'] = d['status']
        # rc 是 shell 传入的字符串（"$1"），必须 int 化后比较，否则 "0" == 0 为 False 误判 FAILED（v0.7.85 实测踩坑）。
        sd['可交付'] = (int(rc) == 0)
        sd['note'] = ('机检通过，机器凭据 COMPLETE，可交付已验证' if int(rc) == 0
                      else '脚本退出码非0，机器凭据 FAILED，禁止交付')
        sd['updated_at'] = int(_t.time())
        stmp = sp + '.tmp'
        json.dump(sd, open(stmp, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
        os.replace(stmp, sp)
except Exception:
    pass
PY
}
trap '_ship_write_result "$?"' EXIT

echo "=== [2/4] 编译（缓存+并行，daemon 崩了自动回退 --no-daemon）==="
if ! "$GRADLE" assembleDebug --console=plain --max-workers=2 > "$LOG" 2>&1; then
  if grep -qE "daemon disappeared|mergeProjectDexDebug.*FAILED" "$LOG"; then
    echo "daemon 崩溃，回退 --no-daemon 重编"
    "$GRADLE" assembleDebug --console=plain --no-daemon --max-workers=2 >> "$LOG" 2>&1
  else
    tail -40 "$LOG"; exit 1
  fi
fi
grep -q "BUILD SUCCESSFUL" "$LOG" || { tail -40 "$LOG"; exit 1; }

echo "=== [3/4] 出包 + md5 回填 ==="
cp app/build/outputs/apk/debug/app-debug.apk "$OUT"
MD5="$(md5sum "$OUT" | awk '{print $1}')"
SIZE="$(stat -c%s "$OUT")"
python3 - "$APKNAME" "$MD5" <<'PY'
import sys, re, os
p = 'RELEASES.md'
s = open(p, encoding='utf-8').read()
name, md5 = sys.argv[1], sys.argv[2]
needle = '| ' + name + ' | ⏳待构建 |'
# v0.7.101 幂等重跑：md5 列已是目标实值则跳过回填（重跑场景），与真值不一致才报错。
same = re.search(r'\| ' + re.escape(name) + r' \| (' + md5 + r') \|', s)
if same:
    print('RELEASES md5 回填 OK（幂等：已与实测一致，跳过）')
    raise SystemExit(0)
if needle not in s:
    stale = re.search(r'\| ' + re.escape(name) + r' \| ([0-9a-f]{32}) \|', s)
    if stale:
        raise SystemExit('RELEASES 该行 md5 与本次实测不一致: 登记=%s 实测=%s' % (stale.group(1), md5))
    raise SystemExit('RELEASES 未找到待构建行: ' + needle)
# v0.7.100 按标准列序回填：md5 列替换「⏳待构建」；描述列保留登记时写好的说明（旧版硬编码覆盖是 bug，根治）。
lines = s.splitlines(keepends=True)
for i, line in enumerate(lines):
    if needle in line:
        cols = line.rstrip('\n').split('|')
        cols[6] = ' ' + md5 + ' '
        lines[i] = '|'.join(cols) + ('\n' if line.endswith('\n') else '')
        break
# v0.2.43 根治破坏性 bug：旧版 open(p,'w') 先清空再写，任何写盘异常都留 0 字节台账（本轮实测撞闸）。
# 改为原子写：先落 .tmp 再 os.replace，异常时原台账完好无损。
tmp = p + '.tmp'
with open(tmp, 'w', encoding='utf-8') as f:
    f.write(''.join(lines))
os.replace(tmp, p)
print('RELEASES md5 回填 OK（原子写）')
PY

# v0.7.85 交付前置：APK 产出即写「可交付(待验证)」状态并发信号，主会话收到即可交付实物。
# 诚实底线：此时机器凭据尚未写（trap 在脚本结束时按真实 rc 写），故 ship_state=待验证、可交付=真但标注未验。
# 机检后置——不因机检/留痕环节卡住而扣住已产出的包；机检失败由 trap 记 FAILED，状态随后翻回不可交付。
python3 - "$VER" "$CODE" "$OUT" "$MD5" "$SIZE" <<'PY'
import sys, os, json, time
ver, code, apk, md5, size = sys.argv[1:6]
p = '交付状态.json'
try:
    d = json.load(open(p, encoding='utf-8')) if os.path.isfile(p) else {}
except Exception:
    d = {}
d.update({"ver": ver, "code": int(code), "apk_path": apk, "md5": md5,
          "size": int(size), "ship_state": "待验证", "可交付": True,
          "note": "APK 已产出，机检进行中；机器凭据待脚本结束按真实退出码写入",
          "updated_at": int(time.time())})
tmp = p + '.tmp'
json.dump(d, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
os.replace(tmp, p)
PY
echo "DELIVER_READY | ver=$VER code=$CODE | md5=$MD5 | size=$SIZE | apk=$OUT | ship_state=待验证（可交付实物，凭据稍后）"

echo "=== [4/4] 实体包机检（依赖新 APK，出包后才能跑）==="
python3 verify/release_check.py
echo "SHIP_OK | ver=$VER code=$CODE | md5=$MD5 | size=$SIZE | apk=$OUT"
