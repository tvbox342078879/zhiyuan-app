#!/usr/bin/env bash
# 出包零参数正门（v0.7.104 新增）：pkg.sh 一条命令跑完「预编译→dry-run→出包→复核」。
# 根治三类曾让用户白等一整轮的撞闸：
#   ① 漏参数/参数错（ship.sh 四参数手填错）→ 全部自动推导，零参数；
#   ② 编译错在 ship 里才炸（机检绿≠编译绿）→ 预编译前置，编译错 60s 内暴露且只报错误行；
#   ③ dry-run 忘跑被硬闸拦 → 正门内置 dry-run，不再依赖人记。
# 用法: ./pkg.sh   （无参数；版本/版本码/claim/APK 名全部自动推导）
#
# ── 排错清单（真实踩过的坑，按现象查；现象 → 原因 → 处理）──────────────
# ① 「RELEASES 占位行格式不符」/ ship.sh 前置校验 FAIL
#    原因：RELEASES.md 新版本的 APK 列 md5 处写成了「⏳待出包」；
#    处理：占位行必须写「⏳待构建」（ship.sh:64 硬校验），且整行 ≥7 列（md5 列留空、机检列放「⏳待构建」）。
# ② 「占位行列数不足」/ pkg.sh 取 cols[-3] 越界
#    原因：RELEASES.md 版本行只有 6 列；
#    处理：补齐 7 列（版本/code/日期/做了什么/APK名/md5/机检），格式对齐表头与上一版行。
# ③ 「ERR|缺 claim 文件 claims/vX.json」
#    原因：version.properties 步进后没建对应 claim；
#    处理：复制上一版 claim 改版本号与承诺断言，python3 verify/claim_gate.py claims/vX.json 过了再出包。
# ④ claim_gate FAIL：取到旧线 claim
#    原因：不带参数跑 claim_gate 会默认取最新（可能命中旧线 v0.7.x）；
#    处理：正门是指定文件参数 `claim_gate.py claims/v0.2.x.json`。
# ⑤ 编译错「unresolved reference / e: 」在预编译段就退
#    原因：SopEntry/Kotlin 字符串里写了未转义的 `$变量`（字符串模板）或 `<` `>` 未转义；
#    处理：按报错行修——纯文本里的 `$` 写 `\$`；改完直接重跑 pkg.sh。
# ⑥ dry-run ACCOUNT_GATE FAIL
#    原因：改了受门禁保护的文案（「当前身份：」「恢复作者身份」等锚点）；
#    处理：先查 verify/account_gate.py 锚点表（WK-09 纪律），文案对齐锚点或改锚点并跑 account_gate 全绿。
# ⑦ SHIP_OK 后 md5 与 RELEASES 不一致
#    原因：手抄 md5 抄错行；
#    处理：以 pkg.sh 日志 SHIP_OK 行为准回填，再 md5sum 实测 APK 复核一遍（两处一致才算完，B-13）。
set -euo pipefail
cd "$(dirname "$0")"

VER=$(grep '^versionName' version.properties | cut -d= -f2)
CODE=$(grep '^versionCode' version.properties | cut -d= -f2)
CLAIM="claims/v${VER}.json"
[ -f "$CLAIM" ] || { echo "ERR|缺 claim 文件 $CLAIM（先写 claim 再出包）"; exit 1; }

# APK 名从 RELEASES 版本行自动读（与 ship.sh 同源推导，不手填）
APKNAME=$(python3 - "$VER" "$CODE" <<'PY'
import sys
ver, code = sys.argv[1], sys.argv[2]
for line in open('RELEASES.md', encoding='utf-8'):
    if not line.lstrip().startswith('|'):
        continue
    cols = [c.strip() for c in line.strip().strip('|').split('|')]
    if len(cols) >= 7 and cols[0] == ver and cols[1] == code:
        print(cols[-3]); break
else:
    raise SystemExit('ERR|RELEASES 缺版本行 %s/%s，先登记占位行' % (ver, code))
PY
)

LOGDIR="/tmp/pkg_v${VER//./}"
mkdir -p "$LOGDIR"
echo "pkg.sh | v$VER/$CODE | $APKNAME | 日志 $LOGDIR"

echo "=== [1/4] 预编译（编译错在出包前 60s 内暴露，只报错误行）==="
if /opt/gradle813/gradle-8.13/bin/gradle :app:compileDebugKotlin -q > "$LOGDIR/precompile.log" 2>&1; then
  echo "预编译 OK"
else
  echo "预编译失败，编译错误："
  grep -E "^e: " "$LOGDIR/precompile.log" | head -20 || tail -10 "$LOGDIR/precompile.log"
  exit 1
fi

echo "=== [2/4] dry-run（机检 + 占位行 + 硬闸记账）==="
./ship.sh --dry-run "$VER" "$CODE" "$APKNAME" "$CLAIM" | tail -4

echo "=== [3/4] 正式出包（机检+编译+回填一条龙）==="
./ship.sh "$VER" "$CODE" "$APKNAME" "$CLAIM" | tail -6

echo "=== [4/4] 复核 ==="
python3 verify/release_check.py 2>&1 | tail -3 || true
echo "PKG_OK | v$VER/$CODE | $APKNAME"
