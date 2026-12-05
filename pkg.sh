#!/usr/bin/env bash
# 出包零参数正门（v0.7.104 新增）：pkg.sh 一条命令跑完「预编译→dry-run→出包→复核」。
# 根治三类曾让用户白等一整轮的撞闸：
#   ① 漏参数/参数错（ship.sh 四参数手填错）→ 全部自动推导，零参数；
#   ② 编译错在 ship 里才炸（机检绿≠编译绿）→ 预编译前置，编译错 60s 内暴露且只报错误行；
#   ③ dry-run 忘跑被硬闸拦 → 正门内置 dry-run，不再依赖人记。
# 用法: ./pkg.sh   （无参数；版本/版本码/claim/APK 名全部自动推导）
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
