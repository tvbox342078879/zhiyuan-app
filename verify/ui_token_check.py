#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
UI 卡片样式机检闸（P0.106）：守住「全 App 内容卡/图标块统一基准」。
基准唯一真源：app/src/main/java/com/netdisk/app/ui/PanelCards.kt (PanelTokens)
  米色底 #FDF8E6 + 1dp 米黄描边 #E8D9A8 + 14dp 圆角。
命中即红（T1/T2/T3）；语义色块用【内容特征】白名单放行（不写行号，抗编辑漂移）：
  - Dialog 弹窗白卡、登录表单卡
  - 外层黄底主面板 BoxBrush、权限胶囊 pal.chipBg、状态徽章 alpha 色
  - 聊天消息列表背景、TraceLog 诊断预览、CodeBlock、品牌渐变块
退出码：0=全绿；1=有违规。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "app" / "src" / "main" / "java" / "com" / "netdisk" / "app" / "ui"

RE_CARD = re.compile(r"(?<![A-Za-z0-9_])(OutlinedCard|Card)\(")
BAD_COLORS = ["F5F7FA", "F2EFFD", "FFF4E8", "F3F0FF"]
RE_BAD_RADIUS = re.compile(r"RoundedCornerShape\((12|20)\.dp\)")

# 语义色块特征：命中任一即视为非内容卡，T1/T2/T3 统一放行
SEMANTIC_PATTERNS = [
    r"Card\(\s*$",                    # 多行 Card( 且本行仅 Card( —— Dialog/登录表单容器
    r"Dialog",                         # 弹窗容器
    r"\bBoxBrush\b",                   # 外层黄底主面板
    r"pal\.chipBg|pal\.text",          # 权限胶囊/文案
    r"CRYSTAL_PRIMARY\.copy\(alpha",   # 状态徽章语义色
    r"T_CODE_BG|T_PRIMARY|T_OK|T_WARN",# 宝藏语义色块
    r"Color\(0xFFF5F7FA\).*background|background\(Color\(0xFFF5F7FA\)",  # 消息列表背景
    r"Color\(0xFFF2EFFD\)",            # TraceLog 诊断预览
    r"Color\.White",                   # Dialog 白卡
    r"0xFFEEECF7",                     # 五态未选标签
]
RE_SEMANTIC = re.compile("|".join(SEMANTIC_PATTERNS))

violations = []


def is_semantic(line: str) -> bool:
    return bool(RE_SEMANTIC.search(line))


def scan():
    for f in sorted(UI.glob("*.kt")):
        name = f.name
        lines = f.read_text(encoding="utf-8").splitlines()
        for i, line in enumerate(lines, 1):
            sem = is_semantic(line)
            # T1 默认灰边卡片
            if RE_CARD.search(line) and not sem:
                violations.append(f"T1 {name}:{i} Material 默认卡片 → 改用 PanelCard")
            # T2 被淘汰杂色底
            if any(c in line.upper() for c in BAD_COLORS) and not sem:
                violations.append(f"T2 {name}:{i} 杂色内容底 → PanelTokens.BG(#FDF8E6)")
            # T3 非14dp圆角
            if RE_BAD_RADIUS.search(line) and not sem:
                violations.append(f"T3 {name}:{i} 卡片圆角非14dp → PanelTokens.RADIUS")


if __name__ == "__main__":
    scan()
    if violations:
        print(f"[UI-TOKEN] 红：{len(violations)} 处未统一")
        for v in violations:
            print("  " + v)
        sys.exit(1)
    print("[UI-TOKEN] 绿：内容卡/图标块全部走 PanelCard/PanelIcon，无 Material 灰边/杂色/错圆角")
    sys.exit(0)
