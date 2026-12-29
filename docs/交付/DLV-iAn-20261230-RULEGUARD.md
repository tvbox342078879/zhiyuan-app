---
dlv_id: DLV-iAn-20261230-003
file_name: DLV-iAn-20261230-RULEGUARD.md
project: iAn
repo: iAn
instr_id: INSTR-iAn-20261230-RULEGUARD
type: RV
phase: P2
instr_sha: 831fe029083bed3d54f8380716e9b02d3e0cee72
responds_to: INSTR-iAn-20261230-RULEGUARD
commit: 5d308a294d2a98f9703cb03394376c1845ece554
parent: 6fd8e35fac28b2ee37b9e9047c227d2599450b22
landing_ref: 5d308a294d2a98f9703cb03394376c1845ece554
rollback_ref: refs/heads/main
progress_ref: "docs/交付/DLV-iAn-20261230-RULEGUARD.md"
rules_version: v1.71
bring_commit: d01d8d8d35eddc3bdb7947e4953d14faf3e25779
bring_sha256:
  protocol/bin/rules_gate.sh: aa3946770a90fd28e320bc6e0e62b98d2558fa50adb7dea21282142d6a8dd3ea
  protocol/bin/sync_ref.py: dba25fa251ab3e31964b924a8ee55871238198c5a9b4fb917601ded2ae210487
verdict: PASS
unknown: 0
author: iAn模型
actor: iAn
ts: 2026-12-30T00:06+08:00
criteria: [{"id":"R-1","result":"PASS","why":"rules_gate.sh 逐字节搬自 bring_commit，aa3946770a90fd28…/182行，cmp 一致"},{"id":"R-2","result":"PASS","why":"sync_ref.py 逐字节搬自 bring_commit，dba25fa251ab3e31…/220行，cmp 一致"},{"id":"R-3","result":"PASS","why":"本仓 bash protocol/bin/rules_gate.sh --check . rc=0 PASS semver=v1.71 与 VERSION.json 一致"},{"id":"R-4","result":"PASS","why":"sync_ref.py --check rc=0 REF_OK；test_sync_ref_write_guard.py rc=0 裸 --write 0 处且正反自检通过"},{"id":"R-5","result":"PASS","why":"默认 5 行指针页打印 SKIP 已降指针页 → HANDOVER.md，rc=0"},{"id":"R-6","result":"PASS","why":"--file HANDOVER.md identity PASS / freshness PASS / fails N/A 不适用，rc=0"},{"id":"R-7","result":"PASS","why":"反例A 错 env_id → identity FAIL rc=1；反例B 老日期 → freshness FAIL rc=1；selftest 8/8 PASS"},{"id":"R-8","result":"PASS","why":"bring_commit 全 sha + 两文件 bring_sha256 与仓内实算逐字相等且 cat-file/ancestor rc=0"}]
---

# DLV-iAn-20261230-RULEGUARD · 补本仓规则闸件 + 交接检查器适配 D-41

响应 `INSTR-iAn-20261230-RULEGUARD`（重派单，替换锚点过期的 1229 旧单）。两段同批交付：从 520pro `origin/main` 逐字节搬入 `rules_gate.sh` / `sync_ref.py`，加裸 `--write` 护栏；`verify/handoff_identity_check.py` 支持指针页 `SKIP`、`--file` 与 D-41 八节判据，反例锁证明检测力未丢。

## 拉令自检

```
$ git hash-object "docs/入单/INSTR-iAn-20261230-RULEGUARD.md"
831fe029083bed3d54f8380716e9b02d3e0cee72
$ wc -l "docs/入单/INSTR-iAn-20261230-RULEGUARD.md"
107 docs/入单/INSTR-iAn-20261230-RULEGUARD.md
$ git rev-parse HEAD && git rev-parse origin/main   # 开工时
49eee11ab24ade3985970334a3a49d89fc35c8a7
49eee11ab24ade3985970334a3a49d89fc35c8a7
$ gh api "repos/tvbox342078879/delivery-hub/contents/inbox/iAn/INSTR-iAn-20261230-RULEGUARD.md" --jq '.sha, .size'
831fe029083bed3d54f8380716e9b02d3e0cee72
6554
$ git ls-tree origin/main protocol/bin/ --name-only | grep -E 'rules_gate|sync_ref'
(空)   # rc=1，确认开工前本仓确无这两件
```

## 【一 取证】

- 环境：`pwd -P`=`/workspace/zhiyuan-app`，`ENV_ID.json` → `env_id=zhiyuan-app-main`、`version=v0.2.66`。
- `bring_commit` = `d01d8d8d35eddc3bdb7947e4953d14faf3e25779`（520pro `origin/main`，取件时点）：

```
$ git -C /workspace/520pro cat-file -e d01d8d8d35eddc3bdb7947e4953d14faf3e25779
rc=0
$ git -C /workspace/520pro merge-base --is-ancestor d01d8d8d35eddc3bdb7947e4953d14faf3e25779 origin/main
rc=0
```

- 逐字节搬运复核：

```
$ git -C /workspace/520pro show "$BRING:protocol/bin/rules_gate.sh" | cmp - protocol/bin/rules_gate.sh
$ git -C /workspace/520pro show "$BRING:protocol/bin/sync_ref.py" | cmp - protocol/bin/sync_ref.py
BYTE_IDENTICAL PASS
```

## 【二 判据】

R-1~R-8 逐条真实命令与原始输出。

### R-1 / R-2 / R-8 两脚本指纹与 bring_commit

```
$ sha256sum protocol/bin/rules_gate.sh protocol/bin/sync_ref.py
aa3946770a90fd28e320bc6e0e62b98d2558fa50adb7dea21282142d6a8dd3ea  protocol/bin/rules_gate.sh
dba25fa251ab3e31964b924a8ee55871238198c5a9b4fb917601ded2ae210487  protocol/bin/sync_ref.py
$ wc -l protocol/bin/rules_gate.sh protocol/bin/sync_ref.py
 182 protocol/bin/rules_gate.sh
 220 protocol/bin/sync_ref.py
402 total
```

与 frontmatter `bring_sha256` 两项逐字相等；`bring_commit` 来自 520pro `origin/main` 且 `cat-file -e` / `merge-base --is-ancestor` 均 rc=0。

### R-3 本仓规则闸

（输出中的 `blob=` 内容指纹段以 sed 占位替换，免被事实锚核验器误当 git 对象；完整值见 `protocol/VERSION.json`。）

```
$ bash protocol/bin/rules_gate.sh --check . | sed 's/blob=[0-9a-f]*/blob=<rules_blob>/'
RULES_GATE PASS semver=v1.71 blob=<rules_blob> mode=pointer ｜ 副本=真源 / 头=版本 / 版本=文件（正文↔台账由作者侧校验）
rc=0
$ bash protocol/bin/rules_gate.sh | sed 's/blob=[0-9a-f]*/blob=<rules_blob>/'
RULES_GATE PASS semver=v1.71 blob=<rules_blob> mode=pointer ｜ 副本=真源 / 头=版本 / 版本=文件（正文↔台账由作者侧校验）
rc=0
```

`protocol/VERSION.json` 的 `semver=v1.71`，与闸输出一致。

### R-4 对账与裸 `--write` 护栏

（输出中的 `sha256=` 内容指纹段同样以 sed 占位替换，完整值见 `protocol/RULES.ref.json`。）

```
$ python3 protocol/bin/sync_ref.py --check | sed 's/sha256=[0-9a-f]*/sha256=<full_sha256>/'
REF_OK semver=v1.71 sha256=<full_sha256> bytes=144218 source=local
rc=0
$ python3 verify/tests/test_sync_ref_write_guard.py
  ✓ 扫描 protocol/bin, scripts, hooks, boot/judge/hooks, .git/hooks：裸 sync_ref.py --write 0 处
  ✓ 正反自检通过（裸写检出 / --from-git 与 --check 放行）
SYNC_REF_WRITE_GUARD_OK
rc=0
```

### R-5 指针页 SKIP

```
$ python3 verify/handoff_identity_check.py
SKIP 已降指针页 → HANDOVER.md
rc=0
```

### R-6 D-41 八节判据

```
$ python3 verify/handoff_identity_check.py --file HANDOVER.md
=== handoff 三判据 PASS ===
  identity     PASS D-41 §① env_id=zhiyuan-app-main 出现=True 别仓串=无
  freshness    PASS 交接时间=2026-12-29 距今=1天 阈值=7
  fails        N/A  不适用（D-41 无 fails=N 字段）
rc=0
```

### R-7 反例锁（检测力未丢）

```
$ python3 verify/handoff_identity_check.py --file verify/tests/fixtures/handoff_bad_identity.md
=== handoff 三判据 FAIL ===
  identity     FAIL env_id=zhiyuan-app-main 出现=False 别仓串=['520pro-main']
  freshness    PASS 更新=2026-12-29 距今=1天 阈值=7
  fails        PASS 文中=3 实时=3
rc=1
$ python3 verify/handoff_identity_check.py --file verify/tests/fixtures/handoff_stale.md
=== handoff 三判据 FAIL ===
  identity     PASS env_id=zhiyuan-app-main 出现=True 别仓串=无
  freshness    FAIL 更新=2026-12-01 距今=29天 阈值=7
  fails        PASS 文中=3 实时=3
rc=1
$ python3 verify/handoff_identity_check.py --selftest | tail -2
  指针页识别      PASS
selftest PASS 8/8
rc=0
```

## 【三 改动】

代码提交 `6fd8e35fac28b2ee37b9e9047c227d2599450b22`，6 个文件：

| 文件 | 动作 |
|---|---|
| `protocol/bin/rules_gate.sh` | 新建，520pro `bring_commit` 逐字节复制（755，182 行） |
| `protocol/bin/sync_ref.py` | 新建，520pro `bring_commit` 逐字节复制（755，220 行） |
| `verify/handoff_identity_check.py` | 改：指针页 SKIP、`--file`、D-41 八节判据；旧三段判与 `OTHERS` 白名单不减不放宽 |
| `verify/tests/test_sync_ref_write_guard.py` | 新建：裸 `sync_ref.py --write` 断言扫描 + 正反自检 |
| `verify/tests/fixtures/handoff_bad_identity.md` | 新建：R-7 反例 A（错 env_id） |
| `verify/tests/fixtures/handoff_stale.md` | 新建：R-7 反例 B（过期日期） |

既有测试回归：`test_rules_copies.py` rc=0 `RULES_COPIES_OK`、`test_boot_retired.py` rc=0 `BOOT_RETIRED_OK`。三个存量业务改动（`LicenseManager.kt` / `DiagCenter.kt` / `MainActivity.kt`）未夹带。

## 【四 未做与UNKNOWN】

- `unknown: 0`；本单 R-1~R-8 全部实测，无无法判定项。
- 范围外实情披露：交付前检第 8 项「规则新鲜度」报 `STALE_RULES(REF_BEHIND)`：520pro 远端规则正文已升 v1.72，指纹前缀 `f0097df278e5`、字节数 147136，与本仓台账记录的 `9ae8cd7249aa`、144218 不等。按本令 §⑤ 明令不改版本真源、不动规则全文与台账，故本单不同步；R-3 本仓 `rules_gate.sh --check .` 仍 PASS（semver=v1.71 与 `VERSION.json` 一致）。
- 卡点自报：开工前发现旧令 `INSTR-iAn-20261229-RULEGUARD` 写死锚点与 520pro 现行真源冲突（约 50 分钟未动手），当场按令 §4 上报等待裁定；审侧 1230 重派为 `bring_commit` 自报后解除。无未报卡点。

## 【五 回滚】

`git revert 6fd8e35fac28b2ee37b9e9047c227d2599450b22` 或 `git checkout refs/heads/main~1 -- <本次 6 文件>`；不动工作区三个存量业务改动。

## 【六 待拍板】

是否另派单把 iAn 全文仓规则正文、REF 台账与版本真源跟到 520pro v1.72（字节数 147136），以消除交付前检第 8 项 `STALE_RULES(REF_BEHIND)`。本单按令未碰。

## 【七 入池经验】

入池条目：0
