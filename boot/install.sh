#!/usr/bin/env bash
# ============================================================
#  520-boot · 一条命令让新会话具备完整 520 能力
#  ------------------------------------------------------------
#  装五件：规则(core-8/施工纪律) + 钩子(11 py) + 接线(settings.json) + 双核三技能 + 全景导览(PANORAMA.md)
#  幂等：技能已存在不覆盖；规则/钩子/接线/全景覆盖为包内版本。装完自动跑 selfcheck.sh（落点 + 钩子检测 + 有效性判据）。
#  用法：bash install.sh              （COS 引导包解包后零参数运行）
#        BOOT_HOME=/tmp/newmachine bash install.sh   （模拟新机/测试，装到指定 HOME）
#  凭证：无。纯文件落地，不联网、不写 token。
# ============================================================
set -uo pipefail
PKG="$(cd "$(dirname "$0")" && pwd)"
CB="${BOOT_HOME:-$HOME}/.codebuddy"

echo "════════════════════════════════════════════"
echo " 520-boot 安装 → $CB"
echo " 源包: $PKG"
echo "════════════════════════════════════════════"

missing=0
need() { [ -e "$1" ] || { echo " ✗ 包内缺件：$1"; missing=1; }; }
need "$PKG/rules/core-8.md"
need "$PKG/rules/施工纪律.md"
need "$PKG/hooks/next_anchor.py"
need "$PKG/skills/probe-hub/SKILL.md"
need "$PKG/skills/tvbox-core/scripts/core.py"
need "$PKG/skills/learn-hub/SKILL.md"
need "$PKG/settings.hooks.json"
need "$PKG/PANORAMA.md"
[ "$missing" -eq 1 ] && { echo "包不完整，拒绝安装（避免半套能力）"; exit 1; }

mkdir -p "$CB/rules" "$CB/hooks" "$CB/skills"

echo
echo "[1/5] 规则 → $CB/rules"
cp "$PKG/rules/core-8.md" "$CB/rules/core-8.md"
cp "$PKG/rules/施工纪律.md" "$CB/rules/施工纪律.md"
echo "  ✓ core-8.md / 施工纪律.md（覆盖为包内版本）"

echo
echo "[2/5] 钩子脚本 → $CB/hooks"
for f in "$PKG"/hooks/*.py; do
  [ -f "$f" ] || continue
  cp "$f" "$CB/hooks/$(basename "$f")"
  chmod +x "$CB/hooks/$(basename "$f")"
done
_n=$(ls -1 "$CB"/hooks/*.py 2>/dev/null | wc -l | tr -d ' ')
echo "  ✓ 钩子脚本 $_n 个（覆盖为包内版本，均 chmod +x）"

echo
echo "[3/5] 双核三技能 → $CB/skills（B-16：缺一即崩，幂等补装）"
for s in probe-hub tvbox-core learn-hub; do
  if [ -d "$CB/skills/$s" ]; then
    echo "  · $s 已存在，跳过（保护现场运行时数据）"
  else
    cp -r "$PKG/skills/$s" "$CB/skills/$s"
    echo "  ✓ $s 已装"
  fi
done

echo
echo "[4/5] 全景导览 → $CB/PANORAMA.md（新会话必读：520 全生态 + 三类活入口）"
cp "$PKG/PANORAMA.md" "$CB/PANORAMA.md"
echo "  ✓ PANORAMA.md（规则/技能/钩子/判据/项目/资产/接着做 X 七节）"

echo
echo "[4.5/5] 判据根 judge → $CB/judge（全量 62 判据 + 依赖，可移植有效性验证）"
if [ -d "$CB/judge" ]; then
  echo "  · judge 已存在，覆盖为包内版本（判据须与规则/钩子同版）"
fi
mkdir -p "$CB/judge"
cp -r "$PKG/judge/." "$CB/judge/"
python3 - <<'PY' 2>/dev/null
import os, shutil
base = os.path.join(os.environ.get('BOOT_HOME', os.path.expanduser('~')), '.codebuddy', 'judge')
for root, dirs, files in os.walk(base):
    for d in list(dirs):
        if d == '__pycache__':
            shutil.rmtree(os.path.join(root, d)); dirs.remove(d)
PY
# 判据 G5/G6（B-05 入库凭据）依赖"目标在 git 仓内"才拦，judge 必须自成一个空仓，
# 否则 check_write 放行 → test_guard_cmd 8 例假红（2026-12-06 实测：git init 后 121/0 全绿）。
if [ ! -d "$CB/judge/.git" ]; then
  ( cd "$CB/judge" && git init -q ) 2>/dev/null && echo "  · judge 已 git init（G5/G6 判据需要仓上下文）"
fi
echo "  ✓ judge 根已装（hooks/verify/docs/规则/技能执行体）"

# 同源硬闸执行体：自检/上传靠它判包是否等于 520pro 真源 commit（改了没同步就现形）
mkdir -p "$CB/scripts"
cp "$PKG/scripts/check_boot_fresh.sh" "$CB/scripts/check_boot_fresh.sh"
chmod +x "$CB/scripts/check_boot_fresh.sh"
echo "  ✓ 同源校验脚本已装 → scripts/check_boot_fresh.sh"

# probe-hub 的 probe.py 硬编码从 ~/.codebuddy/skills/{space-hub,inspect-hub}/scripts import
# （生态联动门面 file_to_janitor/register_monitor）。judge 判据要跑通、探源司联动要生效，
# 这两个共享库必须在安装根就位——从 judge 内已带的完整技能树拷，零联网。
for lib in space-hub inspect-hub; do
  if [ -d "$CB/judge/通用层/skills/$lib/scripts" ] && [ ! -d "$CB/skills/$lib" ]; then
    mkdir -p "$CB/skills/$lib"
    cp -r "$CB/judge/通用层/skills/$lib/." "$CB/skills/$lib/"
    echo "  ✓ 联动库 $lib 已装（probe.py import 依赖）"
  fi
done

echo
echo "[5/5] 钩子接线 → $CB/settings.json（幂等，按 事件+matcher+command 去重）"
python3 - "$PKG/settings.hooks.json" "$CB/settings.json" "$CB" <<'PY' 2>/dev/null
import json, sys
tpl_path, cfg_path, cb = sys.argv[1], sys.argv[2], sys.argv[3]
try:
    tpl = json.load(open(tpl_path, encoding='utf-8'))
except Exception as e:
    print("  ✗ 接线模板不可读：%s" % e); sys.exit(1)
try:
    cfg = json.load(open(cfg_path, encoding='utf-8'))
except Exception:
    cfg = {}
cfg.setdefault('hooks', {})
added = 0
# 模板里的 __CB__ 占位符替换为实际安装根（避免写死 /root，跨 HOME 可用、死链检测不失真）
def fill(o):
    if isinstance(o, str): return o.replace('__CB__', cb)
    if isinstance(o, dict): return {k: fill(v) for k, v in o.items()}
    if isinstance(o, list): return [fill(x) for x in o]
    return o
# 幂等键 = (事件, matcher, command 集合)：
#   matcher 必须进键——B-05 明确 next_anchor 在 Bash 与 Write|Edit 是两条独立注册，
#   只按 command 去重会把 Write|Edit 那条合并掉，静默丢一条接线。
def key(evt, e):
    return (evt, e.get('matcher', ''), tuple(sorted(h.get('command', '') for h in e.get('hooks', []))))
existing = set()
for evt, entries in cfg['hooks'].items():
    for e in entries:
        existing.add(key(evt, e))
for evt, entries in tpl.items():
    cfg['hooks'].setdefault(evt, [])
    for e in entries:
        e = fill(e)
        k = key(evt, e)
        if k not in existing:
            cfg['hooks'][evt].append(e)
            existing.add(k)
            added += 1
json.dump(cfg, open(cfg_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
print("  ✓ 接线完成：新增 %d 条（已存在的自动跳过）" % added)
PY

echo
echo "════════════════════════════════════════════"
echo " 安装落盘完毕，跑自检（落点 + 钩子检测 + 有效性判据）…"
echo "════════════════════════════════════════════"
bash "$PKG/selfcheck.sh"
exit $?
