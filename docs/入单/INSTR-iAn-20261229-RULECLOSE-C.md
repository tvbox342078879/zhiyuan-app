---
type: INSTR
project: iAn
instr_id: INSTR-iAn-20261229-RULECLOSE-C
actor: audit
to: iAn
repo: zhiyuan-app
branch: origin/main
modules: ruleclose
ts: 2026-12-29T23:55+08:00
ddl: 2026-12-31 18:00
rules_version: v1.71
status: READY
batch: RULECLOSE
priority: P0
ref: 规则收口方案 T0–T6 修订版 v8（用户 2026-12-29 批）+ 审计侧 2026-12-29 取证
---

# INSTR-iAn-20261229-RULECLOSE-C · 三处存量不一致

T3-B 九件已验 PASS（`64182eae`，正文 144218 B / `9ae8cd72` / ref semver v1.71）。取证时另外撞到**三处 T3-B 范围之外的存量不一致**，本单收掉。

**这三处是今天以前就存在的，不是你 T3-B 造成的**，如实报、独立修。

---

## 零 实测基线（我查的，你核一遍）

### 1｜`protocol/VERSION.json` 停在 v1.68

```
$ git show origin/main:protocol/VERSION.json
  "semver": "v1.68",
  "rules_blob": "a6061ec683ee45473d6322b0ad22bf5a8daa2d18",

$ git show origin/main:protocol/RULES.ref.json | grep semver
  "semver": "v1.71",

$ git show origin/main:protocol/DELIVERY-RULES.md | head -3
  rules_version: v1.71
```

**后果**：`bash protocol/bin/rules_gate.sh` 在 iAn 仓会**双红**——

- `VERSION_DRIFT`：规则头 `v1.71` ≠ `VERSION.json` `v1.68`
- `VERSION_STALE`：`rules_blob`（`a6061ec6…`）≠ 正文实际 sha1（`f76fb282…`）

T3-B 九件范围不含这个文件，所以没人动它。

### 2｜`HANDOVER.md:44` 文件地图写着旧版本

```
| `protocol/` | 交付规则副本（v1.68）与闸脚本 |
```

### 3｜交接双真源：`docs/handoff_latest.md` 自称唯一真源，但与 `HANDOVER.md` 冲突

```
$ git show origin/main:docs/handoff_latest.md | head -3
# 交接摘要（handoff_latest.md · 唯一真源）
> 更新：2026-12-12 09:30 ...
```

- 该文件更新停在 **2026-12-12**，已 17 天
- 但 `HANDOVER.md:45` 写 `| HANDOVER.md | D-41 两档：坑台账 / 交接单（本文件） |`，实际最新交接单是 `HANDOVER.md`（交接时间 2026-12-29）
- 两者**都自称真源**，`handoff_identity_check.py` 的 freshness 判 FAIL

---

## 一 三件必做

### 1｜`protocol/VERSION.json` 升到 v1.71

**不要手改。** 按仓里既有机制走：

```bash
bash protocol/bin/rules_gate.sh --write
```

若 `--write` 之后 `rules_blob` 仍不对，再跑本仓 `protocol/bin/sync_ref.py --write`，然后重跑 `bash protocol/bin/rules_gate.sh` 确认 `rc=0`。

**验收口径**：改完 `VERSION.json` 的 `semver=v1.71`、`rules_blob=f76fb282e2237df464d2478526cc5867f6e28ac0`，且 `rules_gate.sh` 在本仓 `rc=0`。

### 2｜`HANDOVER.md:44` 文案更正

```
- | `protocol/` | 交付规则副本（v1.68）与闸脚本 |
+ | `protocol/` | 规则全文（v1.71，144218 B / 9ae8cd72）与闸脚本；`RULES.ref.json` 记 full_* 与 pointer_* 两套指纹 |
```

### 3｜交接双真源收口（**只出方案 + 执行最小动作，别大改**）

两个文件都自称真源，必须定一个。**我的建议（你可以反对并说明理由）**：

- **`HANDOVER.md` 为唯一交接真源**（它是最新的、且 D-41 已把它定为两档之一）
- `docs/handoff_latest.md` 降为**指针页**：首行改成指向 `HANDOVER.md`，正文段落压缩成一句话，保留历史于 git（不删文件、不搬目录）

**不许做的事**：不许反过来把 `HANDOVER.md` 降级、不许两个都留着自称真源、不许用「两者内容一致」当理由（现在就不一致，日期差 17 天）。

如果你认为 `handoff_latest.md` 该保留为真源，**停下来先问**，不要自己定。

---

## 二 四条禁令

1. **不许手改 `VERSION.json`**：必须走 `--write`，手改会让 `rules_blob` 与正文脱钩
2. **不许动 `DELIVERY-RULES.md` 正文**：v1.71 是真源，一个字不改（改了就是 v1.72，本单不含）
3. **不许删文件**：`handoff_latest.md` 只改内容不删；`HANDOVER.md` 只改那一行
4. **不许把 `handoff_latest.md` 的内容搬到 `HANDOVER.md`**：两者定位不同（前者是「新会话交接摘要」，后者是「D-41 两档台账」），本单只解决「谁是真源」，不做内容合并

---

## 三 收到自证（开工第一条先做）

1. 贴本单 blob：`git hash-object docs/入单/INSTR-iAn-20261229-RULECLOSE-C.md`，与审计侧投放值比对
2. 贴 `git rev-parse HEAD` 与 `git rev-parse origin/main`，确认在 `cd833dd` 或其后
3. 贴开工前三条的原始输出：`rules_gate.sh` 的 rc 与报错、`HANDOVER.md:44` 原文、`handoff_latest.md` 首两行

---

## 四 验收（审计侧复判口径）

| # | 查什么 | 期望 |
|---|---|---|
| C-1 | `bash protocol/bin/rules_gate.sh`（iAn 本仓） | `rc=0`，输出含 `semver=v1.71` |
| C-2 | `git show origin/main:protocol/VERSION.json` | `semver=v1.71`、`rules_blob=f76fb282…` |
| C-3 | `git show origin/main:protocol/DELIVERY-RULES.md \| sha256sum` | `9ae8cd72…5342`（**证明你没动正文**） |
| C-4 | `grep -n "v1.68" HANDOVER.md` | 0 命中 |
| C-5 | `grep -rn "唯一真源" docs/handoff_latest.md HANDOVER.md` | 只剩 `HANDOVER.md` 一处；`handoff_latest.md` 首行指向 `HANDOVER.md` |
| C-6 | `python3 verify/handoff_identity_check.py`（若有 freshness 判） | freshness 不再 FAIL，或明确打印「已降指针页」 |
| C-7 | `git diff origin/main --stat` | 只改 `protocol/VERSION.json`、`HANDOVER.md`、`docs/handoff_latest.md` 三个文件 |

---

## 五 交付（推仓三件）

1. **代码提交**：上述三个文件一次提交（`VERSION.json` 由 `--write` 生成，不是你手打）
2. **交付单**：`docs/交付/DLV-iAn-20261229-RULECLOSE-C.md`
3. **判据 rc 原文**：C-1~C-7 真实命令与原始输出逐条贴进单内，空输出写 `(空)`

---

## 六 与另两张单的关系

- `RULECLOSE-A` / `RULECLOSE-B` 派 520，改 `520pro` 仓，与本单**无文件重叠**
- 本单改的是 `zhiyuan-app` 仓，按写权铁律由 iAn 自己提交，审计侧不代提交
- **本单优先级 P0**：`VERSION.json` 停在 v1.68 意味着 iAn 现在跑任何带规则闸的流程都会双红，属于「闸自己先红了，后面的判据全不可信」
