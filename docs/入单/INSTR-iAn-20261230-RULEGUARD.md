---
type: INSTR
project: iAn
instr_id: INSTR-iAn-20261230-RULEGUARD
actor: audit
to: iAn
repo: zhiyuan-app
branch: origin/main
modules: ruleguard
ts: 2026-12-30T00:45+08:00
ddl: 2026-12-31 18:00
rules_version: v1.71
status: READY
batch: RULEGUARD
priority: P1
ref: 替换 INSTR-iAn-20261229-RULEGUARD（锚点过期；用户 2026-12-30 已批重派）
---

# INSTR-iAn-20261230-RULEGUARD（重派）· 补本仓规则闸件 + 交接检查器适配 D-41

## ① 为什么重派

上一张 `INSTR-iAn-20261229-RULEGUARD` 里写死了两个锚点，**现在全部过期**：

| 文件 | 旧单写的锚点 | 520pro 现行 |
|---|---|---|
| `protocol/bin/rules_gate.sh` | `ab172804d2cf1bc7` / 145 行 | `aa3946770a90fd28` / **182 行** |
| `protocol/bin/sync_ref.py` | `9ced0e654e592182` / 220 行 | `dba25fa251ab3e31` / 220 行（内容变了） |

520 昨天在 `RULECLOSE-A` 单里给闸补了 `STALE_REF` 和指针页豁免，两个文件都动了。**是我的单写错了，不是你的事**。

所以这版改成：**锚点由你自报，判据取回你报的那个 commit 复核**，不再写死指纹。以后上游再改，你搬当时那一版就是对的，不会每次都被判红。

## ② 两段（一单两段，同批交付）

### 段一：补本仓规则闸件

`protocol/bin/` 现只有 `landing_gate.py` / `pull_instr.sh` / `pull_rules.sh`，缺 `rules_gate.sh` 与 `sync_ref.py`。后果：`VERSION.json` 昨天升到了 v1.71，**本仓没有任何闸能自查漂移**，那次升级只能靠借 520pro 的脚本才验过。

做法：

1. 从 520pro `origin/main` **逐字节搬** `protocol/bin/rules_gate.sh` 与 `protocol/bin/sync_ref.py`，不许本地化改造。
2. 搬时把当下 `520pro origin/main` 的 commit 全 sha 记为 **`bring_commit`**，把两个文件搬完后的实算 sha256 记为 **`bring_sha256`**，两个值都写进交付单。
3. `--write` 护栏：本仓是**全文仓**，`sync_ref.py --write` 会拿本地正文重算指纹，正文一漂就把漂移值固化成「官方值」。所以本仓**只许 `--check`**；要清零 drift 只能 `--from-git <真源仓>@<rev> --write`。加一条测试断言：扫裸 `--write` 调用（不带 `--from-git`）必须为 0 处。

### 段二：交接检查器适配 D-41

`verify/handoff_identity_check.py` 现在硬编码 `DEFAULT_HANDOFF = docs/handoff_latest.md`，而该文件 12-29 已降为 5 行指针页、真源迁到 `HANDOVER.md`（D-41.3 八节结构）。现在靠指针页里「更新：2026-12-29」一行侥幸让 freshness PASS，`identity` / `fails` 恒红，整脚本 `rc=1`。

做法：

1. **先判指针页**：正文 ≤8 行且首行含「已迁移」或「指针页」→ 打印 `SKIP` 并 `rc=0`，不判红。
2. **加 `--file` 参数**，对 `HANDOVER.md` 走 D-41 八节判据：`identity` 从 `## ①` 段取 `env_id`，`freshness` 从 `## ⑧ 交接时间` 取日期，`fails` 因 D-41 该格式无 `fails=N` 字段判「不适用」**而不是判红**。
3. 整脚本对 `HANDOVER.md` 跑 `rc=0`。

## ③ 口径

1. **逐字节搬，不许本地化**。搬完用 sha256 自证与 `bring_commit` 上同路径文件相等。
2. **`bring_commit` 必须真实存在**于 520pro `origin/main` 祖先链上，我会 `git cat-file -e` + `git merge-base --is-ancestor` 复核。编一个假 sha 出来直接判红。
3. **本仓 `--write` 只禁裸调用**，`--from-git ... --write` 允许。
4. **不顺手改判据让它别误报**。段二加 `SKIP` / `不适用` 是为了让健康状态不红，不是为了把所有红都放行 —— 段三的反例锁就是防这个。

## ④ 施工项

- 段一：搬两文件 + `--write` 护栏 + 裸 `--write` 断言扫描
- 段二：`handoff_identity_check.py` 指针页 `SKIP` + `--file` + D-41 八节判据
- 段三（反向锁）：造两份反例必须都判红 —— ①摘要里 `env_id` 写错（如 `520pro-main`）；②更新日期写老（如 `2026-12-01`）。两份都判红才证明改造没把检测力改丢。

## ⑤ 提醒（不做的事）

- 不改 `VERSION.json`、不动 `HANDOVER.md`、不改 `docs/handoff_latest.md`。本单只补闸件与改检查器。
- 不代改 520pro。上游两个文件由 520 自己维护。
- 不用 `--no-verify` 推。
- 不要在段二顺手把 `identity` 的 `OTHERS` 白名单扩大来消红（那会把「身份写错」也放行）。
- 本单不涉及 `RULECLOSE-C` 已交付的内容（C-1 的 PARTIAL 由段一承接，其余 C-2~C-7 已 PASS，不动）。

## ⑥ 验收

| # | 查什么 | 期望 |
|---|---|---|
| R-1 | `rules_gate.sh` 入仓且与 `bring_commit` 同路径逐字节相同 | 缺失 / 本地化改造 / `bring_commit` 不可复核 → 红 |
| R-2 | `sync_ref.py` 同上 | 同上 |
| R-3 | 本仓 `rules_gate.sh` rc=0，输出 PASS 且 semver 与本仓 `VERSION.json` 一致 | 判据里不许写死具体 semver |
| R-4 | `sync_ref.py --check` rc=0 REF_OK；裸 `--write` 被禁用或加来源校验 | 裸 `--write` 可直接跑通 → 红 |
| R-5 | 对 5 行指针页 → `SKIP` rc=0，不再 identity/fails 双 FAIL | 仍 rc=1 → 红 |
| R-6 | 对 `HANDOVER.md` rc=0，identity 取 `## ①`、freshness 取 `## ⑧`、fails 判「不适用」 | 仍 rc≠0 / 把无 fails 字段判成 FAIL → 红 |
| R-7 | 两份反例（错 env_id / 老日期）必须都判红 rc=1 | 一律放行 → 红 |
| R-8 | 交付单给出 `bring_commit` 全 sha + 两文件 `bring_sha256` 实算值，与仓内实算逐字相等 | 缺项 / 对不上 → 红 |

判据文件：`verify/criteria/ruleguard.json`（R-1~R-8，已在 `origin/main` 上）。

## ⑦ 交付（推仓三件）

1. **代码提交**：推 `zhiyuan-app` `origin/main` —— 两个闸件 + 改后 `handoff_identity_check.py` + 反例 fixture。
2. **交付单**：`docs/交付/DLV-iAn-20261230-RULEGUARD.md`，frontmatter 带 `criteria` 逐条结果、`unknown` 计数、`instr_sha`、**`bring_commit` + `bring_sha256`**。
3. **判据 rc 原文**：附 R-1~R-8 每条的命令与原始输出；`git cat-file -e <bring_commit>` 与 `git merge-base --is-ancestor` 两行也给。

## ⑧ 收到自证（开工第一条）

```
$ git hash-object "docs/入单/INSTR-iAn-20261230-RULEGUARD.md"
$ wc -l "docs/入单/INSTR-iAn-20261230-RULEGUARD.md"
$ git rev-parse HEAD && git rev-parse origin/main
$ git ls-tree origin/main protocol/bin/ --name-only | grep -E 'rules_gate|sync_ref'
```

前三条对上、第四条确认本仓确实还没有这两个文件，再动手。`A/B` 未追平先 stash → `rebase origin/main`，禁 merge、禁 `--no-verify`。
