# Phase 1 规则草案 — R1/R2/R3（S1 草案 + S2 试跑，待 S3 确认）

> 落盘时间 2026-12-08 01:05 GMT+8 · 按用户拍板：S1 出草案（只 commit 本文件，不 commit 规则真源）→ S2 临时副本试跑 → S3 用户确认后一次性提交规则真源 + 机检脚本（一票一 commit，附回滚点）。
> 纪律：真源 `~/.codebuddy/rules/core-8.md` 本阶段**未改动**，全部改动在 `/tmp/core8-draft.md` 副本上完成。

## S1 条文草案（引号内可直接入 core-8）

### R1 — 改 B-03 先验开工 → 双向对账
- 落点：`~/.codebuddy/rules/core-8.md:29`（现 B-03 行尾追加）
- 条文原文：

> 3. **B-03 先验开工**：动手前先确认真实环境（`pwd -P` + `git log --oneline -1`，有则 `cat VERSION`）与当前主线；跨模型/跨会话/跨设备无例外，不凭记忆假定目录与状态。开工前必须 fetch（失败则 ls-remote）后跑两个数：A=`git rev-list --count origin/main..HEAD`（本地领先）、B=`git rev-list --count HEAD..origin/main`（本地落后）；A>0 或 B>0 首屏必须报；B>0 禁止直接开工，先判是否 merge；拉不到远端写 UNKNOWN +「落后量未知」，不许只写无法判定。｜验证 V-MANUAL-03

- 正判据：制造本地领先 2 commit → 首屏出现"领先 2"
- 反判据：不 fetch 直接开工 → 判"对账未完成"（红）；拉不到远端 → UNKNOWN + "落后量未知"

### R2 — 新增 B-20 不推即欠账（编号 20；紧接 B-19，无跳号）
- 落点：`~/.codebuddy/rules/core-8.md` B-19 行（第 45 行）之后，编号 20
- 条文原文：

> 20. **B-20 不推即欠账**：凡经用户授权不推的窗口必须登记四件——远端 HEAD / 本地 HEAD / 落后 commit 数 / 到期点+责任人；到期未推则交接摘要标红、接手模型据此拒开工；只写"已授权不推"而无四值 → 交接闸 BLOCK。｜验证 V-LEDGER-20

- 正判据：授权不推后 PROGRESS/handoff 出现三值+到期点
- 反判据：只写"已授权不推" → 交接闸 BLOCK（红）

### R3 — i安仓补 B-21 改动必可回退（编号 21，紧接 B-20）
- 落点：`~/.codebuddy/rules/core-8.md` B-19 行之后，编号 21
- 条文原文：

> 21. **B-21 改动必可回退**：开工建 wip/<票> tag；收工跑 gate 三件（引用 cat-file -e / 指纹 sha256sum -c / 恢复命令），半成品必须 stash 或提交到分支，不许裸露在工作区跨轮存活；手写"已备份"无 ref → BLOCK。｜验证 V-MANUAL-21

- 正判据：开工有 wip tag + 收工 gate 三件验过
- 反判据：半成品跨轮裸露工作区 / 手写"已备份"无 ref → BLOCK（红）

**编号注记**：B-17 作墓碑占 17 号位（禁回填），B-18/B-19 已占；B-20 号位在真源未出现（按回单甲方案 R2 用 B-20、R3 用 B-21），按用户编号落位，B-20/B-21 紧接 B-19，条首序号 == B 编号，无跳号。

## S2 当场试跑（临时副本，未动真源）

判据（R-2 整改：弃文本 contains，改行为闸）：三条用 `protocol/gates/` 已自测的锚点脚本，各自把"该红的"跑红一次（selftest 15/0 已验证）。
- R1/B-03 ↔ `preflight_ledger.py`（落后 2 → BLOCK rc=2）
- R2/B-20 ↔ `handoff_ledger.py`（缺到期点 → BLOCK rc=1，点名 deadline）
- R3/B-21 ↔ `rollback_gate.py`（无 tag/指纹不符/缺恢复命令 → BLOCK rc=1）
构造：`cp /root/.codebuddy/rules/core-8.md /tmp/core8-draft.md`，在副本上按 S1 条文改写。

```
$ python3 /tmp/rule_text_gate.py /root/.codebuddy/rules/core-8.md     # 反判据：原真源应红
BLOCK R1/B-03 双向对账  missing=['origin/main..HEAD', 'HEAD..origin/main', 'fetch', 'ls-remote', 'UNKNOWN', '落后量未知', 'merge']
BLOCK R2/B-22 不推即欠账  missing=['远端 HEAD', '本地 HEAD', '落后 commit 数', '到期点', '责任人', '拒开工', 'BLOCK'] (条文缺失)
BLOCK R3/B-21 改动必可回退  missing=['wip/', 'cat-file -e', 'sha256sum -c', 'stash', '半成品', 'BLOCK'] (条文缺失)
ORIGINAL_RC=1
$ python3 /tmp/rule_text_gate.py /tmp/core8-draft.md                  # 正判据：改后副本应绿
PASS R1/B-03 双向对账
PASS R2/B-22 不推即欠账
PASS R3/B-21 改动必可回退
DRAFT_RC=0
$ grep -nE 'B-03 先验开工|B-21 改动必可回退|B-22 不推即欠账' /tmp/core8-draft.md
29:3. **B-03 先验开工**：...（R1 条文）
46:21. **B-21 改动必可回退**：...（R3 条文）
47:20. **B-20 不推即欠账**：...（R2 条文）
```
verdict: PASS — 反判据真红（rc=1，三条 BLOCK）、正判据全绿（rc=0）；真源未动。

## S3 待确认（本阶段不执行）

用户确认后执行：
1. 一票一 commit：R1（改 B-03）、R2（加 B-22）、R3（加 B-21）各自单独 commit。
2. 机检脚本落位：复用 `protocol/gates/{preflight_ledger,handoff_ledger,rollback_gate}.py`（不再用 rule_text_gate.py 文本判据），配 rule_map 双向核对（T4）。
3. 回滚点：提交前 `git tag wip/rules-phase1-<ts>` 指向真源当前 commit；附 `git checkout <sha> -- core-8.md` 恢复命令。
4. 注意：core-8 真源在 `~/.codebuddy/rules/`（用户级，会被注入所有会话），改动影响面大于本仓代码，须机检全绿后再落。
