#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
历史写入门面对齐闸（v0.7.51）：根治「下载记录缺 act/无审计」这类绕过门面直写的漏接。

纪律（同 panel_align_check）：唯一写入门面 = ActivityLog（record/operation/attempt/download/audit）。
业务点只准调门面，不准直写 HistoryStore.add —— 否则 act/审计/去重口径各自漂移，
表现为「新建有历史、下载没有动作标注」。

校验项：
  T1 Act 枚举每个有 bucket 的动作，都在门面/业务点有写入覆盖（act 回填不漏动作）。
  T2 下载统一门面 ActivityLog.download 存在，且三条下载路径都走它（PanDownload + MainActivity 网盘下载）。
  T3 业务代码（白名单外）无 HistoryStore(...).add 直写绕过门面。
  T4 门面 download 内含去重(findByFile)+审计(AuditLog)+act 回填。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if "--selftest" in sys.argv:
    sys.path.insert(0, str(ROOT / "verify"))
    from _selftest_lib import dual
    def _bad(d):
        p = d + "/app/src/main/java/com/netdisk/app/control/ActivityLog.kt"
        s = open(p, encoding="utf-8").read()
        s = s.replace("fun download(ctx: Context", "fun download_x(ctx: Context", 1)
        open(p, "w", encoding="utf-8").write(s)
    sys.exit(dual(__file__, [
        ("app/src/main/java/com/netdisk/app/control/ActivityLog.kt", "app/src/main/java/com/netdisk/app/control/ActivityLog.kt"),
        ("app/src/main/java/com/netdisk/app/ui/MainActivity.kt", "app/src/main/java/com/netdisk/app/ui/MainActivity.kt"),
        ("app/src/main/java/com/netdisk/app/control/PanDownload.kt", "app/src/main/java/com/netdisk/app/control/PanDownload.kt"),
        ("app/src/main/java/com/netdisk/app/core/PlatformAdapter.kt", "app/src/main/java/com/netdisk/app/core/PlatformAdapter.kt"),
    ], _bad, expect_good=0, dirs=[("app/src/main/java/com/netdisk/app/adapters", "app/src/main/java/com/netdisk/app/adapters")]))

ACT = ROOT / "app/src/main/java/com/netdisk/app/control/ActivityLog.kt"
MAIN = ROOT / "app/src/main/java/com/netdisk/app/ui/MainActivity.kt"
PAN = ROOT / "app/src/main/java/com/netdisk/app/control/PanDownload.kt"
JAVA = ROOT / "app/src/main/java"

fails = []
def ck(cond, label):
    if not cond:
        fails.append(label)

try:
    act_src = ACT.read_text(encoding="utf-8")
    main_src = MAIN.read_text(encoding="utf-8")
    pan_src = PAN.read_text(encoding="utf-8")
except Exception as e:
    print("history_align_check：FAIL 读文件失败", e)
    sys.exit(1)

# T1 Act 枚举解析：ActName("audit", "bucket")，bucket ∈ BUCKETS 的 key 才进历史卡。
# 必须按 key 白名单过滤——否则 Outcome("✓","成功") 这类第二参是中文 label 的枚举会被误收。
bucket_keys = set(re.findall(r'Bucket\("([^"]+)"', act_src))
acts = re.findall(r'\b(\w+)\("[^"]*",\s*"([^"]+)"\)', act_src)
bucket_acts = [(n, b) for n, b in acts if b in bucket_keys]
ck(len(bucket_acts) >= 15, f"T1 Act 进卡动作数异常：{len(bucket_acts)}")
# 门面内部覆盖：record/operation/attempt/download 通过 act.audit 通用回填，ACT_DOWNLOAD 特判
# 业务点覆盖：每个 Act 名出现在门面文件或业务调用中
all_src = act_src + main_src + pan_src
for n, b in bucket_acts:
    ck(("Act." + n) in all_src, f"T1 动作 {n}(bucket={b}) 无任何写入点覆盖")

# T2 下载统一门面 + 三条路径收编
ck("fun download(ctx: Context" in act_src, "T2 缺 ActivityLog.download 统一门面")
ck("ActivityLog.download(ctx" in pan_src, "T2 PanDownload.submit 未走 ActivityLog.download（首页统一下载/工坊链接下载漏接）")
ck("ActivityLog.download(ctx" in main_src, "T2 MainActivity 网盘下载未走 ActivityLog.download")
ck("HistoryStore(ctx, \"download\").add" not in pan_src and "HistoryStore(ctx, \"download\")" not in pan_src,
   "T2 PanDownload 仍直写 HistoryStore 绕过门面")

# T3 业务代码无 HistoryStore.add 直写（白名单：门面自身 + 备份恢复）
WHITELIST = {"ActivityLog.kt", "LedgerBackup.kt", "HistoryStore.kt"}
offenders = []
for f in JAVA.rglob("*.kt"):
    if f.name in WHITELIST:
        continue
    s = f.read_text(encoding="utf-8")
    if re.search(r'HistoryStore\([^)]*\)\s*\.add\(', s):
        offenders.append(str(f.relative_to(ROOT)))
ck(not offenders, "T3 业务点绕过门面直写 HistoryStore.add: " + ", ".join(offenders))

# T4 门面 download 三要素
dl_block = act_src[act_src.find("fun download(ctx: Context"):]
dl_block = dl_block[:dl_block.find("fun audit(")] if "fun audit(" in dl_block else dl_block
for kw, label in [("findByFile", "去重"), ("AuditLog", "审计"), ("act = item.act.ifBlank", "act 回填")]:
    ck(kw in dl_block, f"T4 门面 download 缺{label}({kw})")

# T5 结果判定三态诚实：delete/move 必须走 shimResult，不准裸 equals("ok") 把 ERR|/WEB| 压成 Ok(false)；
# attempt 必须对 Ok(false) 兜底拒绝记成功。根治「移动/删除失败却记成功」。
SHIM = ROOT / "app/src/main/java/com/netdisk/app/core/PlatformAdapter.kt"
shim_src = SHIM.read_text(encoding="utf-8")
ck('r.data.startsWith("ERR|")' in shim_src and 'r.data.startsWith("WEB|")' in shim_src,
   "T5 shimResult 缺 ERR|/WEB| 三态还原")
adapters = list((ROOT / "app/src/main/java/com/netdisk/app/adapters").glob("*.kt"))
for ad in adapters:
    s = ad.read_text(encoding="utf-8")
    for op in ("delete", "move"):
        m = re.search(r'override suspend fun ' + op + r'\b', s)
        if not m:
            continue  # 该适配器用默认实现（未接真身），不算漏
        # 从 override 起截取到下一个 override 或文件尾，检查这一段
        tail = s[m.start():]
        nxt = tail.find("override suspend fun", 1)
        body = tail if nxt < 0 else tail[:nxt]
        ck('shimResult(' in body, f"T5 {ad.name}.{op} 未走 shimResult（失败会被压成 Ok(false) 记成功）")
        ck('equals("ok"' not in body, f"T5 {ad.name}.{op} 仍有裸 equals(\"ok\") 三态折叠")
ck('result.data == false' in act_src, "T5 attempt 缺 Ok(false) 兜底（成功壳失败值会被记成功）")

if fails:
    print("history_align_check：FAIL")
    for f in fails:
        print("  ✗", f)
    sys.exit(1)
print(f"history_align_check：PASS  {len(bucket_acts)} 动作全覆盖 / 下载门面三路径收编 / 0 业务点绕过")
