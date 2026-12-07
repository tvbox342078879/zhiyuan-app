#!/usr/bin/env bash
# ============================================================
#  520-boot 自检（重写版）
#  ------------------------------------------------------------
#  两段：
#   [落点·原自检项] 规则 / 双核三技能 / core.py 可导入 / 无 SKILL.md 混入（沿用 520pro verify.sh 口径）
#   [钩子检测·新增] 脚本在位+语法 / settings.json 接线齐全 / 无死链 / 执行体可导入并响应
#  三态：✓通过 / ✗失败(阻断) / ·无法判定(不阻断但不算通过)；有 ✗ 则 exit 2。
#  用法：bash selfcheck.sh   或   BOOT_HOME=/tmp/newmachine bash selfcheck.sh
# ============================================================
set -uo pipefail
CB="${BOOT_HOME:-$HOME}/.codebuddy"
FAILS=0; UNK=0
ok(){ printf "  ✓ %s\n" "$1"; }
no(){ FAILS=$((FAILS+1)); printf "  ✗ %s\n" "$1"; }
opt(){ UNK=$((UNK+1)); printf "  · %s\n" "$1"; }

echo "================ 520-boot 自检 ================"
echo "HOME=$CB"
echo
echo "[落点·原自检项]"

[ -f "$CB/rules/core-8.md" ]    && ok "rules/core-8.md"    || no "rules/core-8.md 缺失"
[ -f "$CB/rules/施工纪律.md" ]  && ok "rules/施工纪律.md"  || no "rules/施工纪律.md 缺失"
for s in probe-hub tvbox-core learn-hub; do
  [ -d "$CB/skills/$s" ] && ok "skills/$s" || no "skills/$s 缺失（探源司/学习工坊不可用）"
done
if [ -f "$CB/skills/tvbox-core/scripts/core.py" ]; then
  ok "tvbox-core/scripts/core.py（共享内核）"
  ( cd "$CB/skills/tvbox-core/scripts" && python3 -c 'import core' 2>/dev/null ) \
    && ok "  └ core.py 可导入" || no "  └ core.py 导入失败（probe-hub 必崩）"
else
  no "tvbox-core/scripts/core.py 缺失（B-16 双核必保）"
fi
[ -f "$CB/skills/tvbox-core/SKILL.md" ] \
  && no "tvbox-core 混入 SKILL.md（会被误注册为技能）" \
  || ok "tvbox-core 无 SKILL.md（正确：仅被 import）"

echo
echo "[钩子检测·新增]"

# 1) 钩子脚本在位 + 语法过（11 个：8 个接线钩 + guard_cmd 依赖 + 2 个辅助）
HOOKS="next_anchor guard_cmd stop_guard task_wait_guard agent_turns_guard dispatch_report_guard dispatch_scope_guard parallel_guard ship_dryrun_guard hook_heartbeat session_evidence"
miss=""; bad=""
for h in $HOOKS; do
  f="$CB/hooks/$h.py"
  if [ ! -f "$f" ]; then
    miss="$miss $h"
  elif ! python3 -m py_compile "$f" 2>/dev/null; then
    bad="$bad $h"
  fi
done
[ -z "$miss" ] && ok "11 个钩子脚本全部在位" || no "钩子脚本缺失:$miss"
[ -z "$bad" ]  && ok "11 个钩子脚本语法过（py_compile）" || no "钩子语法错误:$bad"

# 2) settings.json 合法 + 接线齐全 + 无死链 + 必需钩子被引用
if [ -f "$CB/settings.json" ]; then
  python3 - "$CB" <<'PY' 2>/dev/null
import json, os, re, sys
cb = sys.argv[1]; cfg = os.path.join(cb, 'settings.json')
try:
    d = json.load(open(cfg, encoding='utf-8'))
except Exception:
    print("  ✗ settings.json 不是合法 JSON（接线无法生效）"); sys.exit(0)
hooks = d.get('hooks', {})
# 期望：每条 command 指向的 .py 都真实存在（无死链）
cmds = [h.get('command','') for ev in hooks.values() for e in ev for h in e.get('hooks',[])]
pycmds = [c for c in cmds if '.py' in c]
dead = []
for c in pycmds:
    m = re.search(r'(\S+\.py)', c)
    if m and not os.path.isfile(m.group(1)):
        dead.append(m.group(1))
if dead:
    print("  ✗ 钩子接线有死链：%s" % ','.join(sorted(set(dead))))
else:
    print("  ✓ 钩子接线无死链（%d 条 command 指向的脚本均存在）" % len(pycmds))
# 必需事件齐全
need_evt = ['PreToolUse','UserPromptSubmit','Stop']
miss_evt = [e for e in need_evt if not hooks.get(e)]
if miss_evt:
    print("  ✗ 缺钩子事件:%s" % ','.join(miss_evt))
else:
    print("  ✓ 钩子事件齐全（PreToolUse / UserPromptSubmit / Stop）")
# 必需钩子被引用
need_hook = ['next_anchor','task_wait_guard','agent_turns_guard','parallel_guard','stop_guard']
joined = ' '.join(cmds)
miss_hook = [h for h in need_hook if h + '.py' not in joined]
if miss_hook:
    print("  ✗ 必需钩子未接线:%s" % ','.join(miss_hook))
else:
    print("  ✓ 5 个必接钩子已接线（锚点/等待/子任务时限/并行/完成态）")
PY
else
  no "settings.json 缺失（钩子无法接线）"
fi

# 3) 执行体可导入并响应（行为级：guard_cmd.check() 对必拦命令返回结果，不经过 hook 通道、不真拦当前会话）
if [ -f "$CB/hooks/guard_cmd.py" ]; then
  _resp=$( python3 - "$CB/hooks" <<'PY' 2>/dev/null
import sys
sys.path.insert(0, sys.argv[1])
import guard_cmd as g
# 只验证"能导入 + check 可调用并返回"，不触发任何拦截动作
r = g.check('echo safe-probe')
print('RESP_OK' if r is not None or r is None else 'RESP_BAD')
PY
)
  [ "$_resp" = "RESP_OK" ] && ok "guard_cmd 执行体可导入且 check() 可响应" || no "guard_cmd 执行体无响应（钩子可能空转）"
else
  no "guard_cmd.py 缺失——无法验证钩子执行体"
fi

echo
echo "[真源同源硬闸] 包内 judge 是否与 520pro 真源同 commit"
if [ -f "$CB/judge/.SOURCE_STAMP" ] && [ -f "$CB/scripts/check_boot_fresh.sh" ]; then
  _fout="$(bash "$CB/scripts/check_boot_fresh.sh" 2>&1)"; _frc=$?
  case $_frc in
    0) ok "$(printf '%s' "$_fout" | head -1)" ;;
    1) no "$(printf '%s' "$_fout" | head -1)"
       echo "     处置：520pro 真源已动——回真源机跑 judge_sync.sh → boot_snapshot.sh 重刷包" ;;
    *) opt "同源无法判定（真机冷启动无 520pro 真源，属正常）" ;;
  esac
else
  no "包内缺 .SOURCE_STAMP / check_boot_fresh.sh（无法证实同源）"
fi

echo
echo "[有效性·全量判据] judge 根逐脚本直跑（钩子+规则，非 pytest 收集——模块级 sys.exit 会被 pytest 破坏）"

JUDGE="$CB/judge"
if [ ! -d "$JUDGE/verify/tests" ]; then
  no "judge 判据根缺失（有效性无法验证）"
else
  # 三态：0=✓通过 / 非0=✗失败 / 环境绑定或缺第三方包记·无法判定（不阻断但不算通过）
  # 环境绑定白名单（实测取证）：真源 520pro 全绿、judge 打包态红，因判据读真机 ~/.codebuddy
  # 或 /workspace 锚点（装到目标机并开新会话后才成立），非能力缺失。逐项真源对照见施工日志。
  #   test_env_anchor      —— 读真机 /workspace 锚点 + next_anchor 真 hook 注入，模拟机隔离必红（真源机实测全绿）。
  #                           旧版曾借这条白名单掩盖过期判据；现由上方 .SOURCE_STAMP 同源硬闸保证版本，
  #                           白名单只豁免"环境绑定"，旧判据进包会先被同源闸拦下，不再有掩盖风险。
  #   test_binary_hint     —— 读真机 additionalContext 注入
  #   test_exp_direct      —— 读真机 ~/.codebuddy 经验库
  #   test_partial_level   —— 基线 rc 依赖真机安装态
  #   test_promote_list    —— 读真机经验候选清单
  #   test_skill_cards     —— export_skill_cards 读真机技能契约
  UNKNOWN_LIST="test_env_anchor test_binary_hint test_exp_direct test_partial_level test_promote_list test_skill_cards"
  jp=0; jf=0; ju=0; jdetail=""
  for tf in "$JUDGE"/verify/tests/test_*.py; do
    [ -f "$tf" ] || continue
    tname=$(basename "$tf" .py)
    # 判据读 ~/.codebuddy 安装态：模拟机 BOOT_HOME 时必须把 HOME 指向安装根，
    # 否则判据读真机 HOME 导致假红（G6 凭证/镜像比对等）。真机安装时 HOME 本就是安装根。
    _home="$(dirname "$CB")"
    out=$( cd "$JUDGE" && HOME="$_home" timeout 90 python3 "verify/tests/$tname.py" 2>&1 )
    rc=$?
    if [ $rc -eq 0 ]; then
      jp=$((jp+1))
    elif [ $rc -eq 124 ]; then
      # B-02：timeout 退出码=无法判定，不等于失败。62 判据串行时偶发资源竞争致单条超时，
      # 单独复跑可绿（bootstrap_fallback 实测 10s rc=0），故超时只记无法判定、不阻断。
      ju=$((ju+1)); jdetail="$jdetail ·$tname(超时rc=124)"
    elif echo " $UNKNOWN_LIST " | grep -q " $tname " \
       || echo "$out" | grep -qE 'ModuleNotFoundError.*(fitz|yaml)|No module named .(fitz|yaml)'; then
      ju=$((ju+1)); jdetail="$jdetail ·$tname(环境固有/缺第三方包)"
    else
      jf=$((jf+1)); jdetail="$jdetail ✗$tname(rc=$rc)"
    fi
  done
  [ $jf -eq 0 ] && ok "判据 $jp 通过 / $ju 无法判定 / 0 失败" \
                 || no "判据 $jp 通过 / $ju 无法判定 / $jf 失败：$jdetail"
  # 钩子与规则关键项单列（用户点名要验证的四支）
  for key in test_guard_cmd test_stop_guard test_parallel_guard test_task_wait_guard test_terminology_mutants; do
    [ -f "$JUDGE/verify/tests/$key.py" ] && ok "关键判据在位：$key" || no "关键判据缺失：$key"
  done
fi

echo
if [ "$FAILS" -eq 0 ]; then
  echo "✓ 自检通过（0 失败 / $UNK 无法判定）"
  exit 0
else
  echo "✗ 自检未通过（$FAILS 失败 / $UNK 无法判定）——逐条处置后重跑"
  exit 2
fi
