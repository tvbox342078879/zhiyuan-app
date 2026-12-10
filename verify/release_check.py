#!/usr/bin/env python3
"""版本机检：version.properties 真源 ↔ build.gradle.kts ↔ RELEASES.md 三处联动 + code 只增不减。
仿 ui_token_check.py：退出码 0=全绿 / 1=红；可独立跑。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROPS = ROOT / "version.properties"
GRADLE = ROOT / "app" / "build.gradle.kts"
RELEASES = ROOT / "RELEASES.md"
DELIVERY = ROOT / "release"  # 新线交付目录（旧线 /workspace/交付 作废，勿用）

errs = []

# T1 真源存在且格式合法
if not PROPS.exists():
    errs.append("T1 缺 version.properties")
    name = code = None
else:
    txt = PROPS.read_text(encoding="utf-8")
    m_name = re.search(r"(?m)^versionName=([^\s#]+)", txt)
    m_code = re.search(r"(?m)^versionCode=(\d+)", txt)
    name = m_name.group(1) if m_name else None
    code = int(m_code.group(1)) if m_code else None
    if not name or not re.fullmatch(r"\d+\.\d+\.\d+", name):
        errs.append(f"T1 versionName 非法：{name!r}（须 x.y.z）")
    if code is None or code < 1:
        errs.append(f"T1 versionCode 非法：{code!r}")

# T2 build.gradle.kts 必须读真源，不得写死
if not GRADLE.exists():
    errs.append("T2 缺 build.gradle.kts")
else:
    g = GRADLE.read_text(encoding="utf-8")
    if "version.properties" not in g or "versionProps" not in g:
        errs.append("T2 build.gradle.kts 未读 version.properties/versionProps")
    if re.search(r"(?m)^\s*versionCode\s*=\s*\d+", g):
        errs.append("T2 build.gradle.kts 仍写死 versionCode 数字")
    if re.search(r'(?m)^\s*versionName\s*=\s*"', g):
        errs.append('T2 build.gradle.kts 仍写死 versionName 字符串')

# T3 登记表首行版本 == 真源；T4 code 只增不减（表内自上而下递减，顶行=当前）
if not RELEASES.exists():
    errs.append("T3 缺 RELEASES.md")
else:
    r = RELEASES.read_text(encoding="utf-8")
    rows = re.findall(r"^\|\s*(\d+\.\d+\.\d+)\s*\|\s*(\d+)\s*\|", r, re.M)
    if not rows:
        errs.append("T3 RELEASES.md 无版本行")
    else:
        top_name, top_code = rows[0]
        if name and top_name != name:
            errs.append(f"T3 登记表首行版本 {top_name} != 真源 {name}")
        if code is not None and int(top_code) != code:
            errs.append(f"T3 登记表首行 code {top_code} != 真源 {code}")
        codes = [int(c) for _, c in rows]
        # 白名单并列：一对一硬编码，版本对精确相等（排序元组），禁用子串匹配——
        # 病15第22例(EXP-d86604d-l)：子串匹配会让 WIPED_FIELDS 仍含子串而假绿。
        WHITELIST = {("0.2.59", "0.2.60")}  # 只此一对，依据 6cdfa95「回填0.2.60/52」
        canon = lambda p: tuple(sorted(p))
        WL_CANON = {canon(p) for p in WHITELIST}
        for i in range(1, len(codes)):
            pair = canon((rows[i - 1][0], rows[i][0]))
            if codes[i] == codes[i - 1]:
                if pair in WL_CANON:
                    # 白名单命中必须脚注齐：较新版本行(表上方)『做了什么』列含 同码:<较旧版本名>
                    newer, older = rows[i - 1][0], rows[i][0]
                    nl = next((ln for ln in r.splitlines()
                               if re.match(r"^\|\s*" + re.escape(newer) + r"\s*\|", ln)), "")
                    cols = [c.strip() for c in nl.split("|")]
                    what = cols[4] if len(cols) > 4 else ""
                    need = "同码:" + older
                    if need not in what:
                        errs.append(f"T4 NO_FOOTNOTE：{newer} 行『做了什么』列缺 {need}")
                    else:
                        print(f"T4 白名单并列 {older}/{newer}（依据 6cdfa95）")
                else:
                    errs.append(f"T4 code 非严格递减：第{i+1}行 {codes[i]} >= 第{i}行 {codes[i-1]}（白名单外并列）")
            elif codes[i] > codes[i - 1]:
                errs.append(f"T4 code 非严格递减：第{i+1}行 {codes[i]} > 第{i}行 {codes[i-1]}（真倒挂）")

# T5 最新交付 APK 文件名带当前版本号（软校验：只在发现 v 开头包时核对，不阻断首次交付）
if name and DELIVERY.exists():
    # v0.1.4 品牌更名 知源→i安：新旧前缀都认，历史交付包属溯源记录不做重命名
    v_names = [p.name for p in DELIVERY.glob("知源-v*.apk")] + [p.name for p in DELIVERY.glob("i安-v*.apk")]
    if v_names:
        # 语义版本排序：字典序会把 v0.7.9 当最新（字符9>1），验错版本
        import re
        v_names.sort(key=lambda n: tuple(int(x) for x in re.findall(r"\d+", n)))
        latest = v_names[-1]
        if f"v{name}" not in latest:
            errs.append(f"T5 最新交付包 {latest} 未带当前版本 v{name}")

if errs:
    print("版本机检：FAIL")
    for e in errs:
        print("  ✗", e)
    sys.exit(1)
print(f"版本机检：PASS  name={name} code={code}  三处联动一致")
