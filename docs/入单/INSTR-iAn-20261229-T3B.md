---
type: INSTR
project: iAn
instr_id: INSTR-iAn-20261229-T3B
actor: audit
to: iAn
repo: zhiyuan-app
branch: origin/main
modules: t3b
ts: 2026-12-29T17:10+08:00
ddl: 2027-01-09 18:00
rules_version: v1.71
status: READY
batch: T3
priority: P2
---

# INSTR-iAn-20261229-T3B · 规则副本收口（5 处）· 全文保留但必须可验

发出：2026-12-29（审计）｜type: hard｜依据：T3 副本治理·阶段 B｜**前置：T3-A 生成器已交付验收 + T3-B0 已收口**

## 零 现象（仓内实物）

`boot/` 退役后，iAn 仓内尚存 **5 处规则正文副本**，全部与真源不符：

| 路径 | sha256 前12 | 大小 | 真源 | 判定 |
|---|---|---|---|---|
| `protocol/DELIVERY-RULES.md` | `50775f93` | 130601B | `9ae8cd72` / 144218B | **旧全文 v1.68** |
| `docs/core-8.md` | `a644277d` | 16061B | `c5ccaf94` / 18857B | 旧版 |
| `docs/施工纪律.md` | `a14d01aa` | 6618B | `f09273b7` / 9526B | 旧版 |
| `docs/判定/判定真源.md` | `eb4d7674` | 8856B | `3111dd5e` / 9403B | 旧版 |
| `05-规则与纪律/判定真源/判定真源.md` | `eb4d7674` | 8856B | `3111dd5e` / 9403B | 旧版 |

注：`v2n`（V2 仓）也持一份 `50775f93`/130601B，本单不管，另票。

## 一 关键决定：`protocol/DELIVERY-RULES.md` 保留全文，但必须可验

审计侧判定：**保留全文，不换指针页**。理由三条：

1. iAn 的会话在 WorkBuddy 侧可能离线或在受限网络下跑，指针页（5037B 摘要）**没有条文正文，判不了案**。判据要能离线执行。
2. 换成指针页只是把「手抄」换成了「读不到」，漂移问题没消失，只是从错版变成缺版。
3. 与 520pro 已有的验真器同构：`pull_rules.sh` 的三方比对（本地正文 / `full_sha256` 基准 / git 真源）本来就是为「必须有全文、又必须是真的」这个场景写的。

所以本单**不引入新的手抄，改由 T3-A 生成器产出 + 挂验真**：

- 全文由 T3-A 生成器从 520pro 真源（`protocol/DELIVERY-RULES.md`，`full_sha256=9ae8cd7249aa…`，144218B）生成，**不允许手工复制粘贴**。
- 仓内落一份 `protocol/RULES.ref.json`，字段至少含 `full_sha256` / `full_sha1` / `full_bytes` / `source_repo` / `source_branch` / `source_path`——比照 520pro 同名文件的字段。
- 挂一个验真器（复用 T1-0 `pull_rules.sh` 的实现，只改 `source_repo=tvbox342078879/zhiyuan-app` 与本仓路径；**不要重写一套**）。三态：`0 FRESH` / `5 STALE_RULES(LOCAL_BEHIND)` / `6 UNREACHABLE`。
- 挂点至少一处：开工前迟。挂哪由施工方按本仓入口定，但**必须挂在留存入口上，不得挂到已退役的 `boot/` 链上**（T3-B0 已把 `hooks/pre-push:13` 改为指向留存正门）。

## 二 其余 4 处 `docs/` 副本：改为指针，不留全文

`docs/` 与 `05-规则与纪律/` 是给人看的文档区，不是判定执行区。这 4 处保留**指针页**即可：

- 内容 = 标题 + 真源地址（520pro `protocol/DELIVERY-RULES.md` / `通用层/rules/<file>`）+ `full_sha256` + 「本文件为指针，正文见真源，勿手改」。
- 生成方式：同样走 T3-A 生成器（`--mode pointer`），不手写。
- **只动这 4 个 `.md`**；同目录的 `README-先读这个.md`、`claim_count_check.py`、`copy_consistency_check.py`、`selfcheck_paths.py`、`判定真源-粘贴版.txt` 等**一律不动**（它们是工具箱与说明，不是副本）。

## 三 验收

| # | 查什么 | 期望 |
|---|---|---|
| T3B-1 | `sha256sum` 五个目标文件 | `50775f93` / `a644277d` / `a14d01aa` / `eb4d7674`（×2）**零命中** |
| T3B-2 | `protocol/DELIVERY-RULES.md` 的 `full_sha256` 实算 | `= 9ae8cd7249aa2368f55193af61c2130e2788c26868e139e649bc1242da8a5342`，bytes=`144218` |
| T3B-3 | 造落后（对全文追加一行）→ 跑验真器 | `rc=5` 且打印新旧 sha；还原后 `rc=0` |
| T3B-4 | 造真源不可达（`source_repo` 改不存在仓） | `rc=6`，不与 5 混用 |
| T3B-5 | 4 处 docs 指针页 | 含真源地址与 `full_sha256`，**不含条文正文**（`wc -c` 均 < 3000） |
| T3B-6 | `git status` 确认工具箱文件未被改动 | `README-先读这个.md` / `claim_count_check.py` / `copy_consistency_check.py` / `selfcheck_paths.py` / `判定真源-粘贴版.txt` 的 blob sha 与 B0 前一致 |

**T3B-7（fixture 反锁）**：加一条断言防旧副本回流——`verify/tests/test_rules_copies.py`：

```python
BANNED = {'50775f93', 'a644277d', 'a14d01aa', 'eb4d7674'}  # 旧副本指纹前缀
for p in ['protocol/DELIVERY-RULES.md','docs/core-8.md','docs/施工纪律.md',
          'docs/判定/判定真源.md','05-规则与纪律/判定真源/判定真源.md']:
    h = sha256(open(p,'rb').read())[:12]
    assert h not in BANNED, f'{p} 回落到旧副本（{h}）'
```

## 三·五 收到自证（开工第一条先做）

1. 先贴本单 blob：`git hash-object docs/入单/INSTR-iAn-20261229-T3B.md`，与审计侧投放值比对，对不上停下问。
2. 贴 `git rev-parse HEAD` + `origin/main`，确认 T3-A 与 T3-B0 都已在本仓 main 上（`git log --oneline origin/main | grep -E 'T3A|T3B0'`）。
3. 贴 T3-A 生成器的 `--help` 或一次 dry 产物 sha，证明生成器可用（不是手抄）。

## 四 不做的事

1. **不改真源**：520pro 的 `protocol/DELIVERY-RULES.md` 与 `通用层/rules/` 一行不动。
2. **不重写验真器**：复用 T1-0 `pull_rules.sh`，只改源仓配置。
3. **不动 `v2n`（V2 仓）**：另票另派。
4. **不动工具箱**：见 T3B-6。
5. **不用指针页替换 `protocol/DELIVERY-RULES.md` 全文**：见 §一。

## 五 交付

交付=推仓三件：① 代码提交（全文 + `RULES.ref.json` + 验真器 + fixture + 4 处指针页）② 交付单 `docs/交付/DLV-iAn-20261229-T3B.md` ③ T3B-1~7 真实 rc 原文。回传审计侧。

## 六 前置未满足时怎么办

T3-A 生成器未交付 → **本单不开工**，直接回执「等 T3-A」。不得先用 `git clone` + `cp` 手工拿一份全文充数——那正是本单要消灭的形态。
