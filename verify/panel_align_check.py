#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
面板动作统一入口对齐闸（v0.4.2）：
  注册表 PanelActions.kt 是动作唯一真源。新功能进来只加一行注册表还不够——
  必须同时在 MainActivity 的 when(a.id) 补执行分派、PLATFORM 类在 capabilities.json 补能力键，
  漏任一处本闸报红，拦出包（从机制根治「挑着做/新增一个就重头做」）。

  数据驱动：不写死期望集合，从源码实时抽取三端，任何一端漂移即检出。

校验项：
  T1 注册表 id 唯一 / order 唯一 / label、icon 非空
  T2 注册表每个 id 在 when(a.id) 都有执行分支（防「显示了点了没反应」）
  T3 when(a.id) 每个分支都在注册表（防孤儿死代码）
  T4 PLATFORM 动作的 capAction 都在 capabilities.json.actions（防能力表查不到→恒隐藏）
  T5 pause 假动作不得复活（注册表 + 分派都不许出现）
  T6 DIR 禁用的四个动作(read/download/link/info)在 visible() 都带 !isDir 门
  T7 INTRINSIC 集合恰为五个文件夹自带动作（详情/重命名/移动/新建/删除）
  T8 fetch 结果必须经 parseFetchFrame 二次判帧（防 ERR 被 PythonBridge 包 Ok 吞成成功→误入压缩）
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if "--selftest" in sys.argv:
    sys.path.insert(0, str(ROOT / "verify"))
    from _selftest_lib import dual
    def _bad(d):
        p = d + "/app/src/main/java/com/netdisk/app/control/PanelActions.kt"
        s = open(p, encoding="utf-8").read()
        s = s.replace('PanelAction("detail",', 'PanelAction("detailX",', 1)
        open(p, "w", encoding="utf-8").write(s)
    sys.exit(dual(__file__, [
        ("app/src/main/java/com/netdisk/app/control/PanelActions.kt", "app/src/main/java/com/netdisk/app/control/PanelActions.kt"),
        ("app/src/main/java/com/netdisk/app/ui/MainActivity.kt", "app/src/main/java/com/netdisk/app/ui/MainActivity.kt"),
        ("app/src/main/assets/rules/harvest/capabilities.json", "app/src/main/assets/rules/harvest/capabilities.json"),
    ], _bad, expect_good=0))

ACTIONS = ROOT / "app/src/main/java/com/netdisk/app/control/PanelActions.kt"
MAIN = ROOT / "app/src/main/java/com/netdisk/app/ui/MainActivity.kt"
CAPS = ROOT / "app/src/main/assets/rules/harvest/capabilities.json"

fails = []
def ck(cond, label):
    if not cond:
        fails.append(label)

try:
    act_src = ACTIONS.read_text(encoding="utf-8")
    main_src = MAIN.read_text(encoding="utf-8")
    caps = json.loads(CAPS.read_text(encoding="utf-8"))
except Exception as e:
    print("panel_align_check：FAIL 读文件失败", e)
    sys.exit(1)

# 从注册表抽 PanelAction("id","label","icon","cap",Role.X,N[,ActionTarget.Y[,bool]][,ActionScope.Z])
# v0.6.8 统一入口：第7参变 ActionTarget、第8参 bool batchable、第9参才是 ActionScope。
# 逐行匹配（注册表每行一条），避免跨行误吞；scope/target 各自正则独立抽取，兼容参数顺序与缺省。
pat = re.compile(
    r'PanelAction\(\s*"([^"]+)"\s*,\s*"([^"]+)"\s*,\s*"([^"]+)"\s*,\s*"([^"]+)"\s*,\s*'
    r'Role\.(\w+)\s*,\s*(\d+)\s*([^)]*)\)'
)
rows = pat.findall(act_src)
def scope_of(s):
    mm = re.search(r'ActionScope\.(\w+)', s)
    return mm.group(1) if mm else "PLATFORM"  # 缺省=PLATFORM（data class 默认值）
def target_of(s):
    mm = re.search(r'ActionTarget\.(\w+)', s)
    return mm.group(1) if mm else "ANY"
reg = {r[0]: {"label": r[1], "icon": r[2], "cap": r[3], "role": r[4], "order": int(r[5]),
              "scope": scope_of(r[6]), "target": target_of(r[6])} for r in rows}

# T1 唯一性 + 非空
ck(len(rows) == len(reg), "T1 注册表 id 重复")
orders = [r["order"] for r in reg.values()]
ck(len(orders) == len(set(orders)), "T1 order 重复")
for i, d in reg.items():
    ck(bool(d["label"]) and bool(d["icon"]), f"T1 {i} label/icon 空")

# 从 MainActivity 抽 when (a.id) { ... } 内的 "xxx" -> 分支（花括号配对，抗内部嵌套 when）
key = 'when (a.id) {'
pos = main_src.find(key)
branch_src = ""
if pos >= 0:
    i = main_src.find('{', pos)
    start = i
    depth = 0
    while i < len(main_src):
        c = main_src[i]
        if c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0:
                branch_src = main_src[start:i + 1]
                break
        i += 1
branches = set(re.findall(r'"([^"]+)"\s*->', branch_src))
ck(bool(branches), "T2 未找到 when(a.id) 执行分派块")

# T2/T3 双向对齐
for i in reg:
    ck(i in branches, f"T2 注册表动作 {i} 缺执行分派分支")
for b in branches:
    ck(b in reg, f"T3 执行分支 {b} 在注册表不存在（孤儿死代码）")

# T4 PLATFORM 能力键覆盖
cap_actions = set(caps.get("actions", []))
for i, d in reg.items():
    if d["scope"] == "PLATFORM":
        ck(d["cap"] in cap_actions, f"T4 PLATFORM 动作 {i} 能力键 {d['cap']} 不在 capabilities.actions")

# T5 pause 假动作不得复活
ck("pause" not in reg, "T5 pause 假动作复活（注册表）")
ck("pause" not in branches, "T5 pause 假动作复活（执行分派）")

# T6 DIR 禁用改为数据驱动（v0.6.8 统一入口）：仅文件类动作必须声明 ActionTarget.FILE_ONLY，
#    执行层由 dispatchAction 的 targetHint 统一拦截文件夹。link/info 按用户要求去 hasLink 误伤，不再要求 FILE_ONLY。
for a in ("read", "download", "archive", "extract"):
    ck(a in reg and reg[a]["target"] == "FILE_ONLY",
       f"T6 仅文件动作 {a} 缺 ActionTarget.FILE_ONLY 声明")
ck("fun targetHint" in act_src, "T6 缺 targetHint 统一对象层级闸")
ck("targetHint(a" in main_src, "T6 dispatchAction 未调用 targetHint 对象层级闸")

# T7 INTRINSIC 集合精确
intrinsic = {i for i, d in reg.items() if d["scope"] == "INTRINSIC"}
ck(intrinsic == {"detail", "rename", "move", "mkdir", "delete"},
   f"T7 INTRINSIC 集合漂移：{sorted(intrinsic)}")

# T8 fetch 判帧单点：PythonBridge.call 把 python 的 ERR| 一律包成 Ok，
#    凡「fetch 结果赋值 → 直接 is OpResult.Ok / when 判 data 帧」且未套 parseFetchFrame 即报红。
#    fire-and-forget（裸 fetch(...) 不接结果）允许：它不据结果判成功，不产生误导。
ck("fun parseFetchFrame" in main_src, "T8 缺 parseFetchFrame 统一判帧函数")
# 找所有 val X = ...fetch(...) 赋值行，取变量名；这些变量若在下文被判 Ok 必须经 parseFetchFrame
for m in re.finditer(r'val\s+(\w+)\s*=\s*withContext\([^)]*\)\s*\{\s*Registry\.get\([^)]*\)\?\.fetch\(', main_src):
    var = m.group(1)
    # 该赋值行本身必须包 parseFetchFrame
    line = main_src[m.start():m.start()+260]
    ck("parseFetchFrame" in line, f"T8 fetch 结果 {var} 未套 parseFetchFrame（ERR 会被吞成成功）")
# fetchLocal 内 Registry.get()?.fetch 直接喂 parseFetchFrame
ck("parseFetchFrame(Registry.get(current ?: \"quark\")?.fetch(" in main_src,
   "T8 fetchLocal 下载/预览未走 parseFetchFrame")

if fails:
    print("panel_align_check：FAIL")
    for f in fails:
        print("  ✗", f)
    sys.exit(1)
print(f"panel_align_check：PASS  注册表 {len(reg)} 动作 / 分派 {len(branches)} 分支 三端对齐")
