#!/usr/bin/env bash
# pack_boot.sh — 刷 boot 包前四条硬断言（方案 S3，唯一一次刷包的正门）
# 用法: bash scripts/pack_boot.sh <boot包根目录> <干净clone目录>
#   boot 包根 = boot/（含 BOOT_MANIFEST.json、skills/、rules/、judge/）
#   干净 clone = 已 fetch 到远端的 520pro 或 zhiyuan-app 完整仓（用于 cat-file 验戳）
# 退出码: 0=四断言全过可上传；3=commit 不可追溯；4=counts 假数；5=probe-hub 版本不符；6=core-8 两本分叉
# 纪律：任一断言红 → 不许 curl -T 上传（本脚本不上传，只放行/拒绝）
set -uo pipefail

PKG="${1:-}"
CLEAN_CLONE="${2:-}"
[ -d "$PKG" ] || { echo "✗ 缺 boot 包根目录"; exit 2; }
[ -d "$CLEAN_CLONE/.git" ] || { echo "✗ 缺干净 clone 目录（需含 .git）"; exit 2; }
MAN="$PKG/BOOT_MANIFEST.json"
[ -f "$MAN" ] || { echo "✗ 缺 BOOT_MANIFEST.json"; exit 2; }

# ① 印记可追溯：包内 commit 必须在干净 clone 里能解析（推上远端才作数）
c=$(python3 -c "import json;print(json.load(open('$MAN'))['commit'])" 2>/dev/null)
[ -n "$c" ] || { echo "✗ 包 commit 读不出"; exit 3; }
git -C "$CLEAN_CLONE" cat-file -e "$c^{commit}" 2>/dev/null \
  || { echo "✗ 包 commit $c 不可追溯（干净 clone 解析不到），拒绝上传"; exit 3; }
echo "  ✓ ① commit $c 在干净 clone 可解析"

# ② counts 必须等于实际件数（防 3 vs 21 假数）
# C2 拆口径后键名 pack_skills（installed_after_install=21 含 judge 树，非包内件数）——
# 判据须读新键，兼容旧键 skills 仅为历史包回退（病15：判据对象≠实现字段）。
real=$(ls -1 "$PKG/skills" 2>/dev/null | wc -l)
man=$(python3 -c "import json;c=json.load(open('$MAN'))['counts'];print(c.get('pack_skills',c.get('skills','')))" 2>/dev/null)
[ "$real" = "$man" ] || { echo "✗ counts.pack_skills=$man 实际=$real"; exit 4; }
echo "  ✓ ② counts.pack_skills=$man == 实际 $real"

# ③ 关键件版本必须等于真源（probe-hub 1.28.13）
PH="$PKG/skills/probe-hub/SKILL.md"
[ -f "$PH" ] || { echo "✗ 包内缺 probe-hub/SKILL.md"; exit 5; }
grep -q 'version: "1.28.13"\|version: 1.28.13' "$PH" \
  || { echo "✗ probe-hub 非 1.28.13（包内版本）"; exit 5; }
echo "  ✓ ③ probe-hub SKILL.md=1.28.13"

# ④ 规则条数一致（两本不许分叉；core-8 用 **B-\d+ 计数，兼容真源格式）
a=$(grep -cE '^\*\*B-[0-9]+|^[0-9]+\. \*\*B-' "$PKG/rules/core-8.md" 2>/dev/null || echo 0)
b=$(grep -cE '^\*\*B-[0-9]+|^[0-9]+\. \*\*B-' "$PKG/judge/通用层/rules/core-8.md" 2>/dev/null || echo 0)
[ "$a" = "$b" ] || { echo "✗ core-8 两本分叉：rules=$a judge=$b"; exit 6; }
echo "  ✓ ④ core-8 两本一致（各 $a 条）"

echo "PACK_BOOT_OK 四断言全过，允许上传"
