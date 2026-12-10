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
echo "[3/5] 全量技能 → $CB/skills（B-16：双核三技能硬依赖；其余从 judge 树补装，零联网）"
# 3a 三件套（硬依赖，包内 skills/ 直接带）
for s in probe-hub tvbox-core learn-hub; do
  if [ -d "$CB/skills/$s" ]; then
    echo "  · $s 已存在，跳过（保护现场运行时数据）"
  else
    cp -r "$PKG/skills/$s" "$CB/skills/$s"
    echo "  ✓ $s 已装"
  fi
done
echo "  · 技能总数：$(find "$CB/skills" -maxdepth 1 -type d | wc -l | tr -d ' ')（judge 补装见 [4.6/5]）"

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

# [4.6/5] judge 树补装全量技能（必须在 judge 落盘之后——首跑曾把补装放在 [3/5] 致 judge 尚不存在、全跳过）
# 通用层 18 + 能力层 3，已存在一律跳过，绝不覆盖现场运行时数据（幂等）。
SKIPPED=""
_installed=0
for d in "$CB"/judge/通用层/skills/* "$CB"/judge/能力层/tvbox/skills/*; do
  [ -d "$d" ] || continue
  s="$(basename "$d")"
  case "$s" in probe-hub|tvbox-core|learn-hub) continue ;; esac
  if [ -d "$CB/skills/$s" ]; then SKIPPED="$SKIPPED $s"; continue; fi
  mkdir -p "$CB/skills/$s"
  cp -r "$d/." "$CB/skills/$s/"
  _installed=$((_installed+1))
  echo "  ✓ $s（judge 树补装）"
done
[ -n "$SKIPPED" ] && echo "  · 已存在跳过：$SKIPPED"
echo "  · 补装 $_installed 个，技能总数：$(find "$CB/skills" -maxdepth 1 -type d | wc -l | tr -d ' ')"

# agents/commands/tvbox 正门注册（有则装、无则明示跳过——真源无 tvbox/ 目录）
for spec in "agents:能力层/tvbox/agents" "commands:能力层/tvbox/commands"; do
  dst="${spec%%:*}"; rel="${spec#*:}"
  if [ -d "$CB/judge/$rel" ]; then
    mkdir -p "$CB/$dst"
    cp -f "$CB/judge/$rel"/* "$CB/$dst"/ 2>/dev/null
    echo "  ✓ $dst 已装（$(ls -1 "$CB/$dst" | wc -l | tr -d ' ') 项）"
  else
    echo "  · $dst 无源（judge/$rel 不存在），跳过"
  fi
done
if [ -d "$CB/judge/能力层/tvbox/tvbox" ]; then
  mkdir -p "$CB/tvbox" && cp -rf "$CB/judge/能力层/tvbox/tvbox/." "$CB/tvbox/" && echo "  ✓ tvbox 已装"
else
  echo "  · tvbox 无源（真源未带该目录），跳过"
fi

# 联动库 space-hub/inspect-hub（probe.py import 依赖，原位置在 judge 之后）
for lib in space-hub inspect-hub; do
  if [ -d "$CB/judge/通用层/skills/$lib/scripts" ] && [ ! -d "$CB/skills/$lib" ]; then
    mkdir -p "$CB/skills/$lib"
    cp -r "$CB/judge/通用层/skills/$lib/." "$CB/skills/$lib/"
    echo "  ✓ 联动库 $lib 已装（probe.py import 依赖）"
  fi
done

# 同步工具链执行体：同源校验 + 四值对账 + 前置检查 + 部署态写入（让下个模型开机即知版本）
mkdir -p "$CB/scripts"
for tool in check_boot_fresh.sh check_remote.sh delivery_preflight.sh deploy.sh emit_state.py; do
  if [ -f "$PKG/scripts/$tool" ]; then
    cp "$PKG/scripts/$tool" "$CB/scripts/$tool"
    chmod +x "$CB/scripts/$tool"
    echo "  ✓ 工具已装 → scripts/$tool"
  fi
done
# 包身份 manifest 落到安装根，供 emit_state/check_remote 读取（commit 即包对应真源）
[ -f "$PKG/BOOT_MANIFEST.json" ] && cp "$PKG/BOOT_MANIFEST.json" "$CB/BOOT_MANIFEST.json"
# 部署态 STATE.json：版本/commit/包sha/刷包时间/skills 摘要（四值机器可读，W1）
python3 "$CB/scripts/emit_state.py" "$CB" "" 2>/dev/null \
  && echo "  ✓ 部署态 STATE.json 已写" \
  || echo "  · 部署态写入 CANNOT（不阻断能力安装）"

# ★ v4 S4-B3（2026-12-07）：安装期印记 ENV_ID.json + cat-file 验戳 + ls-remote 落后黄。
#   反判据：把包内 commit 改成 deadbeef → 有仓可验时必须非 0 退出（exit 3）。
#   无 git 仓（纯引导包单独解压）→ 记「无法判定」黄，不阻断，不假装可追溯。
python3 - "$PKG" "$CB" <<'PY' 2>/dev/null
import json, os, sys, datetime, subprocess
pkg, cb = sys.argv[1:3]
man_p = os.path.join(pkg, 'BOOT_MANIFEST.json')
try:
    man = json.load(open(man_p, encoding='utf-8'))
except Exception:
    man = {}
commit = man.get('commit') or ''
version = man.get('version') or ''
env = {'boot_commit': commit, 'boot_version': version,
       'pkg_sha256': (man.get('payload') or {}).get('sha256') or '',
       'installed_at': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}
json.dump(env, open(os.path.join(cb, 'ENV_ID.json'), 'w'), ensure_ascii=False, indent=1)
print('  ✓ ENV_ID.json 已写（boot_commit=%s）' % (commit[:12] or '空'))
# 验戳仓候选：显式 REPO_FOR_STAMP > 包同级解压仓 > cwd
cands = [os.environ.get('REPO_FOR_STAMP'), os.path.dirname(pkg), os.getcwd()]
repo = next((c for c in cands if c and os.path.isdir(os.path.join(c, '.git'))), None)
if not repo:
    print('  ⚠ 印记可追溯性无法判定（无 git 仓可验），不阻断')
elif not commit:
    print('  ⚠ 包内无 commit 印记，无法判定，不阻断')
else:
    r = subprocess.run(['git', '-C', repo, 'cat-file', '-e', commit + '^{commit}'],
                       capture_output=True)
    if r.returncode != 0:
        print('  ✗ 包不可追溯：commit %s 在 %s 解析不到' % (commit[:12], repo))
        sys.exit(3)
    print('  ✓ 印记 commit %s 可在仓内解析' % commit[:12])
    # ls-remote 落后黄（超时/不可达不阻断）
    try:
        rr = subprocess.run(['git', '-C', repo, 'ls-remote', 'origin', 'refs/heads/main'],
                            capture_output=True, text=True, timeout=12)
        remote = (rr.stdout.split() or [''])[0]
        if remote and remote != commit:
            cnt = subprocess.run(['git', '-C', repo, 'rev-list', '--count',
                                  commit + '..' + remote], capture_output=True, text=True)
            n = cnt.stdout.strip()
            print('  ⚠ 包印记落后远端 %s 个 commit（黄，不阻断）' % (n or '?'))
    except Exception:
        print('  · 远端比对无法判定（超时/不可达），不阻断')
PY
_stamp_rc=$?
[ "$_stamp_rc" -eq 3 ] && { echo "✗ 安装中止：包不可追溯（B3 验戳 exit 3）"; exit 3; }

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
