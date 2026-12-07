#!/usr/bin/env bash
# ============================================================
#  判据根同步正门：从 520pro 真源同步 judge 根到 boot/judge
#  ------------------------------------------------------------
#  为什么需要：judge 根是全量判据的可移植镜像，必须保持"技能树完整"
#  才能跑通 mutants 类判据（它们改临时副本后要跟真仓基线一致）。
#  2026-12-06 实测踩坑：只拷 scripts/docs 时 39 个判据红；补齐技能
#  元数据 51、补 bootstrap/skill_contracts 52、完整技能树才 61/62。
#  真源（见 SRC，默认 $HOME/520pro）全程只读，本脚本只写 boot/judge 副本。
#  用法：bash scripts/judge_sync.sh   （零参数；随后跑 boot_snapshot.sh 刷新 COS）
# ============================================================
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# A4：真源路径不写死——PRO520_ROOT 优先，其次 $HOME/520pro，再退当前沙箱 /workspace/520pro。
# /workspace 是易失卷，仅作本机兜底；重建后该目录不存在会自然落到 FAIL，不静默用旧副本。
SRC="${PRO520_ROOT:-${HOME}/520pro}"
[ -d "$SRC" ] || SRC="$HOME/workspace/520pro"
[ -d "$SRC" ] || SRC="/workspace/520pro"
[ -d "$SRC" ] || { echo "FAIL|缺 520pro 真源（设 PRO520_ROOT 或放 \$HOME/520pro）"; exit 1; }
git -C "$SRC" rev-parse --git-dir >/dev/null 2>&1 \
  || { echo "FAIL|真源不在 git 仓内，无法给 git_head：$SRC"; exit 1; }
DST="$ROOT/boot/judge"
mkdir -p "$DST"

python3 - "$SRC" "$DST" <<'PY'
import os, shutil, sys
src, dst = sys.argv[1], sys.argv[2]

def fresh(s, d):
    """完整覆盖副本 s→d（d 是 judge 内副本，可删；s 是 520pro 真源，绝不删）"""
    if os.path.isdir(d): shutil.rmtree(d)
    shutil.copytree(s, d)

# 运行时现场数据（本机写、git 跟踪 0）：不随判据镜像进包，否则每次自检生成新快照
# 让包/工作区 perpetual 脏、戳随每次跑动漂移。与 install.sh 的 RUNTIME_DIRS 纪律同源。
RUNTIME_DIRS = ('__pycache__', 'snapshots', 'cache', 'logs', '.cache')

def nocache(base):
    for root, dirs, files in os.walk(base):
        for x in list(dirs):
            if x in RUNTIME_DIRS:
                shutil.rmtree(os.path.join(root, x)); dirs.remove(x)

# 1. 目录级全量：hooks / verify / docs
for name in ('hooks', 'verify', 'docs'):
    fresh(os.path.join(src, name), os.path.join(dst, name))

# 1b. 包内 hooks/ 同步（install.sh 从这里装钩子到 ~/.codebuddy/hooks，
#     与 judge/hooks 是两份用途不同的副本——漏同步会让首屏版本注入等改动只进 judge 不进安装）。
#     排除 __pycache__，保留包内特有脚本不覆盖（只覆盖真源同名的 .py）。
_hooks = os.path.join(os.path.dirname(dst), 'hooks')
os.makedirs(_hooks, exist_ok=True)
for f in os.listdir(os.path.join(src, 'hooks')):
    if f.endswith('.py'):
        shutil.copy2(os.path.join(src, 'hooks', f), os.path.join(_hooks, f))

# 2. 根级文件：判据/安装/配置依赖
for f in ('MANIFEST.json','secret_scan.py','experience_recurrence.json','install.sh',
          'verify.sh','bootstrap.sh','sync_phone_directive.py','pack_skills.py',
          'VERSION','README.md','手机指令.md','archive_ledger.json','ENV_ID.json'):
    p = os.path.join(src, f)
    if os.path.isfile(p): shutil.copy2(p, os.path.join(dst, f))

# 3. 规则层（通用层 + 能力层 tvbox）
# 2026-12-06 实测：漏拷能力层 CODEBUDDY.md/rules 会让 T3 引用断链 3 个，
# terminology_check rc=2 → test_rule_trace / test_terminology_mutants 红。必须一起拷。
os.makedirs(os.path.join(dst,'通用层','rules'), exist_ok=True)
for f in os.listdir(os.path.join(src,'通用层','rules')):
    shutil.copy2(os.path.join(src,'通用层','rules',f), os.path.join(dst,'通用层','rules',f))
os.makedirs(os.path.join(dst,'能力层','tvbox','rules'), exist_ok=True)
c = os.path.join(src,'能力层','tvbox','CODEBUDDY.md')
if os.path.isfile(c): shutil.copy2(c, os.path.join(dst,'能力层','tvbox','CODEBUDDY.md'))
for f in os.listdir(os.path.join(src,'能力层','tvbox','rules')):
    shutil.copy2(os.path.join(src,'能力层','tvbox','rules',f), os.path.join(dst,'能力层','tvbox','rules',f))

# 3b. 能力层 agents/commands（tvbox 正门注册，W6 补装依赖）
# 真源位置：能力层/tvbox/{agents,commands}，装到 judge 同名路径供 boot/install.sh 取用。
for sub in ('agents','commands'):
    s = os.path.join(src,'能力层','tvbox',sub)
    if os.path.isdir(s):
        fresh(s, os.path.join(dst,'能力层','tvbox',sub))

# 4. 技能树完整（唯一排除：foundry-core/assets 232M 大材料，判据不用）
for srcroot, dstroot in ((os.path.join(src,'通用层','skills'), os.path.join(dst,'通用层','skills')),
                         (os.path.join(src,'能力层','tvbox','skills'), os.path.join(dst,'能力层','tvbox','skills'))):
    for name in os.listdir(srcroot):
        s = os.path.join(srcroot, name)
        if not os.path.isdir(s): continue
        d = os.path.join(dstroot, name)
        if name == 'foundry-core':
            if os.path.isdir(d): shutil.rmtree(d)
            os.makedirs(d, exist_ok=True)
            for x in os.listdir(s):
                if x == 'assets': continue
                p = os.path.join(s, x)
                if os.path.isdir(p): shutil.copytree(p, os.path.join(d, x))
                else: shutil.copy2(p, os.path.join(d, x))
        else:
            fresh(s, d)

# 5. 可移植适配：test_guard_cmd 的死代码 sys.path 写死路径（pytest 模式才触发）
#    A4：匹配源由 src 动态构造，不写死 /workspace——真源用别的根也能适配。
p = os.path.join(dst,'verify','tests','test_guard_cmd.py')
t = open(p, encoding='utf-8').read()
_old = "    import sys\n    sys.path.insert(0, '%s/hooks')\n    import guard_cmd as gc" % src
t = t.replace(_old,
              "    import sys, os\n    _root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))\n    sys.path.insert(0, os.path.join(_root, 'hooks'))\n    import guard_cmd as gc")
open(p,'w',encoding='utf-8').write(t)

nocache(dst)
n = len([x for x in os.listdir(os.path.join(dst,'verify','tests')) if x.startswith('test_') and x.endswith('.py')])

# 盖戳：把「这份判据根对应 520pro 哪个 commit + 每个文件 sha256」写进包内。
# 上传正门 boot_snapshot.sh / 自检 selfcheck.sh 靠它判定同源——真源动过却没重跑本脚本，
# 戳里的 git_head 就会落后于真源 HEAD，物理上传不出去（从源头杜绝"改了没同步"）。
import subprocess, hashlib
head = subprocess.check_output(['git','-C',src,'rev-parse','HEAD'], text=True).strip()
entries = []
for root, dirs, fs in os.walk(dst):
    dirs[:] = [d for d in dirs if d not in ('.git',) + RUNTIME_DIRS]
    for f in fs:
        p = os.path.join(root, f)
        rel = os.path.relpath(p, dst)
        if rel == '.SOURCE_STAMP': continue
        entries.append('%s %s' % (rel, hashlib.sha256(open(p,'rb').read()).hexdigest()))
with open(os.path.join(dst, '.SOURCE_STAMP'), 'w') as fh:
    fh.write('git_head=%s\nfiles=%s\n' % (head, ','.join(entries)))

# 6. A3+C2：规则副本同源——boot/rules/* 由真源单向覆盖（禁止手改），并与 judge 副本 sha 断言一致。
#    两本 core-8 若不同源，boot_snapshot.sh 的 [1/6] 闸会 FAIL 拒绝上传（见该脚本同源断言）。
_boot = os.path.dirname(dst)                       # zhiyuan-app/boot
_boot_rules = os.path.join(_boot, 'rules')
os.makedirs(_boot_rules, exist_ok=True)
for f in ('core-8.md', '施工纪律.md'):
    _s = os.path.join(src, '通用层', 'rules', f)
    if not os.path.isfile(_s):
        print('FAIL|真源缺规则 %s' % _s); sys.exit(1)
    shutil.copy2(_s, os.path.join(_boot_rules, f))   # 单向覆盖：副本只读，改真源
    _a = os.path.join(_boot_rules, f)
    _b = os.path.join(dst, '通用层', 'rules', f)
    ha = hashlib.sha256(open(_a, 'rb').read()).hexdigest()
    hb = hashlib.sha256(open(_b, 'rb').read()).hexdigest()
    if ha != hb:
        print('FAIL|规则副本分叉：%s (%s != %s)' % (f, ha[:12], hb[:12])); sys.exit(1)
print(f'JUDGE_SYNC_OK tests={n} git_head={head[:12]} stamped_files={len(entries)} rules_synced=2')
PY

echo "=== judge 体积 ==="
du -sh "$DST"
echo "=== 下一步：bash scripts/boot_snapshot.sh 刷新 COS ==="
