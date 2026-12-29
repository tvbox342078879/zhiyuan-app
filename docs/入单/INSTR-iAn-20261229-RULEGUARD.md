---
type: INSTR
project: iAn
instr_id: INSTR-iAn-20261229-RULEGUARD
actor: audit
to: iAn
repo: iAn
branch: origin/main
modules: ruleguard
ts: 2026-12-29T23:40+08:00
ddl: 2027-01-02 18:00
rules_version: v1.71
status: READY
batch: RULEGUARD
priority: P1
follows: INSTR-iAn-20261229-RULECLOSE-C
---

# INSTR-iAn-20261229-RULEGUARD · 补规则闸件 + 交接检查器适配 D-41

一单两段，同批交付。这两件都是审 `RULECLOSE-C` 交付时带出来的，**不是你的错**。

## §0.5 收到自证

回单第一段写：本单 instr_id、batch=RULEGUARD、本单 blob sha、`git rev-parse HEAD origin/main`。全对上才开工。

---

# 段一 补规则闸件（R-1~R-4）

## §1.1 怎么回事

`RULECLOSE-C` 你的 C-1 判 PARTIAL 是**对的**：本仓 `protocol/bin/` 只有 `landing_gate.py` / `pull_instr.sh` / `pull_rules.sh`，`rules_gate.sh` 和 `sync_ref.py` 都不在。你这是老实话，不是偷懒 —— T3-B 那九件只分了 `pull_rules.sh`，闸脚本没在范围内。

后果：

- `protocol/VERSION.json` 升到了 v1.71，但**本仓没有任何闸能发现版本漂移**。下次正文一动，没人拦
- 每次要验规则版本都得借 520pro 的脚本，`sync_ref.py` 一借就打成 `source=local`，验的是借来的脚本 + 本地正文，等于跨仓借验

## §1.2 要做的事

**① 两个文件从 520pro `origin/main` 原样搬进来**

| 文件 | 真源 | sha256 前缀 | 行数 |
|---|---|---|---|
| `protocol/bin/rules_gate.sh` | `520pro@origin/main:protocol/bin/rules_gate.sh` | `ab172804d2cf1bc7` | 145 |
| `protocol/bin/sync_ref.py` | `520pro@origin/main:protocol/bin/sync_ref.py` | `9ced0e654e592182` | 220 |

**必须逐字节相同。** 不许本地化、不许改路径、不许改 docstring、不许改默认参数。理由：这两个脚本是 520pro 的规则分发件，两仓一旦各改一版就开始分叉，下次谁也不知道哪份是对的。要改就派 520 改真源，再同步过来。

搬完立即自证：

```bash
sha256sum protocol/bin/rules_gate.sh protocol/bin/sync_ref.py
# 期望前缀：ab172804d2cf1bc7 / 9ced0e654e592182
```

**② 本仓跑通**

```bash
bash protocol/bin/rules_gate.sh --check .
python3 protocol/bin/sync_ref.py --check
```

两条都要 `rc=0`，第一条输出含 `semver=v1.71`。

**③ `--write` 的规矩（重要）**

`sync_ref.py` 的 `--write` 在本仓是**全文仓语义**（会拿本地正文重算指纹写回 `RULES.ref.json`）。本仓正文是 520pro 真源的副本（144218B），正常情况下算出来的值和真源一致；但**一旦正文漂了，`--write` 会把漂移值固化成"官方值"**，之后再无人能发现。

所以本仓纪律：

- 日常只用 `--check`
- 确需清零 drift，只许 `--from-git <真源仓目录>@<rev> --write`，**不许裸 `--write`** 拿本地正文写
- 加一条测试断言（放 `verify/tests/` 下）：扫本仓脚本与 git 钩子，不得出现裸调 `sync_ref.py --write`，扫到就断言失败

## §1.3 段一验收

| # | 查什么 | 期望 |
|---|---|---|
| R-1 | `sha256sum protocol/bin/rules_gate.sh` | `ab172804d2cf1bc7…`，145 行 |
| R-2 | `sha256sum protocol/bin/sync_ref.py` | `9ced0e654e592182…`，220 行 |
| R-3 | `bash protocol/bin/rules_gate.sh --check .` | `rc=0`，输出含 `semver=v1.71` |
| R-4 | `python3 protocol/bin/sync_ref.py --check` | `rc=0` `REF_OK`；且裸 `--write` 护栏（测试断言）在位 |

---

# 段二 交接检查器适配 D-41（R-5~R-7）

## §2.1 怎么回事

`verify/handoff_identity_check.py` 里写死：

```python
DEFAULT_HANDOFF = os.path.join(ROOT, "docs", "handoff_latest.md")
```

但 `handoff_latest.md` 已经在 `RULECLOSE-C` 里降成 5 行指针页，真源迁到 `HANDOVER.md`（D-41.3 八节结构）。

现在这个脚本跑出来是：

```
=== handoff 三判据 FAIL ===
  identity     FAIL env_id=zhiyuan-app-main 出现=False 别仓串=无
  freshness    PASS 更新=2026-12-29 距今=0天 阈值=7
  fails        FAIL 文中无 fails=N
rc=1
```

- `freshness` PASS 是**侥幸** —— 指针页里恰好有一行「更新：2026-12-29」，被正则 `更新[：:]\s*(\d{4})-(\d{2})-(\d{2})` 抓到了。指针页如果哪天把这行删了，freshness 也跟着红
- `identity` / `fails` 恒红，因为它们按旧的"§1 摘要"格式找——指针页根本没有 `## 1.` 段

这是判据没跟着交接单形态一起迁移，不是文档写错了。

## §2.2 要做的事

**① 先判指针页，是则 SKIP**

在读内容之前先判：文件行数 ≤ 8 且首行含「已迁移」「指针页」任一 → 打印 `SKIP 已降指针页 → <指向的文件>`，`rc=0`，不再走三段判。

**② 支持指定文件，并对 D-41 八节格式判**

加 `--file <path>` 参数。当目标是 `HANDOVER.md`（八节结构）时，换一套判据：

| 判据 | 在 D-41 格式里怎么取 |
|---|---|
| identity | `## ①` 段内是否出现本仓 `env_id`（本仓为 `zhiyuan-app-main`）；出现别仓串（`520pro-main` / `netdisk-app-dev`）判红 |
| freshness | `## ⑧ 交接时间` 段内的 `交接时间：YYYY-MM-DD`，距今 > 7 天判红 |
| fails | D-41 格式**没有** `fails=N` 字段 → 判「不适用（D-41 无此字段）」，**不算 FAIL** |

目标仍是旧格式摘要时，走原来的三段判（不要删掉老逻辑）。

**③ 不许失去检测力（关键）**

改完后要能证明它还管用。造两份反例喂进去，都必须判红：

- 反例 A：一份旧格式摘要，`## 1.` 段里写的是别仓 `env_id` → identity 应 FAIL
- 反例 B：一份摘要，更新日期写 `2026-12-01`（距今 > 7 天）→ freshness 应 FAIL

这两条要贴命令和输出。**改造后一律放行就算红。**

## §2.3 段二验收

| # | 查什么 | 期望 |
|---|---|---|
| R-5 | `python3 verify/handoff_identity_check.py`（默认指 handoff_latest.md） | 打 `SKIP 已降指针页`，`rc=0`，不再输出两项 FAIL |
| R-6 | `python3 verify/handoff_identity_check.py --file HANDOVER.md` | identity 从 `## ①` 取到 `zhiyuan-app-main` PASS；freshness 从 `## ⑧` 取到 2026-12-29 PASS；fails 判「不适用」；`rc=0` |
| R-7 | 反例 A / 反例 B | 两份都判 FAIL，`rc=1`；贴命令与原始输出 |

---

## §3 交付（推仓三件）

1. **代码提交**：段一两脚本 + `verify/tests/` 的裸 `--write` 断言；段二 `verify/handoff_identity_check.py`。可一次提交
2. **交付单**：`docs/交付/DLV-iAn-20261229-RULEGUARD.md`，单头 `commit=` 与 `sha256=` 分两行
3. **判据 rc 原文**：R-1~R-7 的真实命令与原始输出逐条贴进单内，空输出写 `(空)`

推 `outbox/iAn`，回传审计侧。

## §4 口径与不做的事

- 两个脚本**逐字节复制**，不做任何本地适配。要改就派 520 改真源再同步，不许在本仓先改
- 不许把 `docs/handoff_latest.md` 恢复成旧内容来让检查器变绿 —— 指针页是 `RULECLOSE-C` 的交付成果，不许回退
- 不许为了 R-7 通过而在反例测试里放宽判据；反例必须真的判红
- 不许改 `protocol/VERSION.json`（已由 `RULECLOSE-C` 落实为 v1.71，本单不碰）
- 工作区里那 3 个存量业务改动（`LicenseManager.kt` / `DiagCenter.kt` / `MainActivity.kt`）继续不夹带

有任何一项判断做不了或前提不成立，停下来先问，别硬凑。
