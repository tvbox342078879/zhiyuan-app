#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
嵌套滚动机检闸（MO-12 根治 · B-15/S-02 机制级）：

背景：AppShell 外层 Column(verticalScroll(pageScroll)) 给所有非首页 tab 施加
infinity max height 约束。子页若再套一层 verticalScroll/LazyColumn 且无高度上限，
内层拿到 infinity max height → 真机崩溃
`IllegalStateException: Vertically scrollable component was measured with an
infinity maximum height constraints`（ScrollingLayoutNode.measure）。

上次 P0.71 只删两处（VaultScreen/DiagCenter）是补丁；MO-12 SOP 靠人记，
v0.2.7 新增 WordCheckScreen 又套内层滚动，崩溃复发。本闸把规矩从「人记」变「机检」：

规则：ui 目录每一处真实滚动容器（verticalScroll/LazyColumn/LazyRow 调用）
必须登记在 ALLOW 白名单（键=相对文件名+所属顶层函数，值=允许处数+安全理由）。
未登记或超出允许处数 → 报红 rc=1。新增二级页若套内层滚动，函数不在白名单，
自动拦截，不再依赖人记 SOP。

排除：import 行、注释行、字符串字面量（SOP 断言串）、*.bak* 备份、build 目录。

用法：
  python3 scripts/check_scroll.py            # 扫描，全绿 rc=0 / 有未登记 rc=1
  python3 scripts/check_scroll.py --selftest # 正反变异自检：验证闸真能拦未登记滚动
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UI = os.path.join(ROOT, 'app', 'src', 'main', 'java', 'com', 'netdisk', 'app', 'ui')

# 键 = (相对文件名, 所属顶层函数名) → (允许滚动处数, 安全理由)
# 理由必须写清「为什么拿到有限高度 / 为什么不嵌在 AppShell 外层」
ALLOW = {
    ('MainActivity.kt', 'CrashReportDialog'):  (1, 'AlertDialog 独立窗口，不受 AppShell 外层约束'),
    ('MainActivity.kt', 'AppShell'):           (1, 'AppShell 唯一外层滚动源 pageScroll，本身是有限高度 Column'),
    ('MainActivity.kt', 'HomeScreen'):         (1, '首页 tab 不套外层 pageScroll，本处是该页唯一滚动容器'),
    ('MainActivity.kt', 'NetDiskScreen'):      (1, 'heightIn(max=260.dp) 有界滚动，maxHeight 有限'),
    ('MainActivity.kt', 'PdfPreview'):         (1, 'AlertDialog 目录弹窗，独立窗口'),
    ('MainActivity.kt', 'DocTextViewer'):      (2, '独立全屏 viewer + 目录 AlertDialog，非 AppShell 子页'),
    ('MainActivity.kt', 'PipelineScreen'):     (5, '七步工坊：结果/目录弹窗/新建目录弹窗/黑名单库弹窗/台账展开清单，均为独立窗口或有界滚动，不嵌 AppShell'),
    ('MainActivity.kt', 'PurifyCleanDialog'):  (1, 'AlertDialog 独立窗口 + heightIn(max=360.dp) 有界滚动，不嵌 AppShell'),
    ('MainActivity.kt', 'InviteCenterDialog'): (1, 'Dialog 独立窗口'),
    ('ImLivePanel.kt', 'ImLivePanel'):         (1, '首页 tab 内 LazyColumn 自持滚动，首页不套外层 pageScroll'),
    ('DiagCenter.kt', 'DiagCenterScreen'):     (4, '四处 Box(heightIn(max=180/200/220.dp)) 有界滚动，maxHeight 有限：原始报告折叠 + P13 线路校准逐条证据 + P32 线路矩阵(220) + 诊断包预览；均不嵌 AppShell 外层（DiagCenter 是 AppShell 滚动 Column 的子页，内层 Box 拿有限高度）'),
    ('MusicScreen.kt', 'MusicScreen'):         (3, 'v0.2.58 架构根治：musicFullscreen 状态提升到 AppShell，MusicScreen 在滚动 Column 之外与 Box(fillMaxSize) 直接子级渲染、拿有限屏高（旧注释声称「本页 if(musicOpen){MusicScreen();return} 不嵌外层」是错误断言——内部 return 切不断宿主 verticalScroll 的 infinite 约束，两次真机崩溃实证）。本页全页单一 LazyColumn(fillMaxSize)+顶部区 item{}+三态 itemsIndexed 同槽（消除 weight 高度竞争）；队列与播客剧集 ModalBottomSheet 内 heightIn(max=420.dp) 有界；v0.2.57 移除展开态播放框内部 verticalScroll，展开态改普通 Column 随页面整体滚动'),
}

SCROLL_RE = re.compile(r'(verticalScroll|LazyColumn|LazyRow)\s*\(')
FUN_RE = re.compile(r'^(?:private\s+|internal\s+)?fun\s+([A-Za-z_]\w*)')
STR_RE = re.compile(r'"(?:[^"\\]|\\.)*"')


def top_fun(lines, idx):
    """向上找最近的顶层 fun（行首 fun / private fun / internal fun）。"""
    for j in range(idx, -1, -1):
        m = FUN_RE.match(lines[j])
        if m:
            return m.group(1)
    return '<文件级>'


def scan(lines, filename):
    """返回 (violations, allowed_count)；对每一行判定是否真实滚动容器调用。"""
    violations, allowed = [], 0
    counts = {}
    for i, raw in enumerate(lines):
        s = raw.strip()
        if not s or s.startswith('//') or s.startswith('*') or s.startswith('/*'):
            continue
        # 去字符串字面量：SOP 断言串里的 "Modifier.verticalScroll(pageScroll)" 不算真实调用
        code = STR_RE.sub('""', raw)
        if not SCROLL_RE.search(code):
            continue
        fn = top_fun(lines, i)
        key = (filename, fn)
        counts[key] = counts.get(key, 0) + 1
        if key in ALLOW:
            allowed += 1
        else:
            violations.append((filename, i + 1, fn, s[:90], '未登记滚动容器'))
    # 已登记函数若超出允许处数，超出部分报红
    for (filename2, fn), (max_n, reason) in ALLOW.items():
        got = counts.get((filename2, fn), 0)
        if got > max_n:
            violations.append((filename2, 0, fn, '', f'超出允许处数 {got}>{max_n}'))
    return violations, allowed


def real_scan():
    violations, allowed = [], 0
    for name in sorted(os.listdir(UI)):
        if not name.endswith('.kt') or '.bak' in name:
            continue
        with open(os.path.join(UI, name), encoding='utf-8') as f:
            lines = f.read().splitlines()
        v, a = scan(lines, name)
        violations += v
        allowed += a
    return violations, allowed


def selftest():
    """正反变异：未登记函数套滚动必须报红；白名单函数内滚动必须放行。"""
    bad = ['fun BrandNewScreen() {', '    Column(Modifier.verticalScroll(rememberScrollState())) {']
    bv, _ = scan(bad, 'NewScreen.kt')
    ok = bool(bv) and '未登记滚动容器' in bv[0][4]
    good = ['fun AppShell() {', '    Column(Modifier.verticalScroll(pageScroll)) {']
    gv, _ = scan(good, 'MainActivity.kt')
    ok = ok and not gv
    print(f'[selftest] 未登记新页面套滚动→拦截: {"PASS" if bv else "FAIL"}')
    print(f'[selftest] 白名单 AppShell 外层滚动→放行: {"PASS" if not gv else "FAIL"}')
    return 0 if ok else 1


def main():
    if '--selftest' in sys.argv:
        return selftest()
    violations, allowed = real_scan()
    print(f'[check_scroll] 已登记安全滚动 {allowed} 处，白名单 {len(ALLOW)} 项')
    if violations:
        print(f'[check_scroll] 未登记/超限滚动 {len(violations)} 处（B-15 机检拦截）：')
        for fn, line, fun, text, why in violations:
            loc = f'{fn}:{line}' if line else fn
            print(f'  ✗ {loc} [{fun}] {why} :: {text}')
        return 1
    print('[check_scroll] PASS：所有滚动容器均已登记安全理由，无嵌套无限高风险。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
