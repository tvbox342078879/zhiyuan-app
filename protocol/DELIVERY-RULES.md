# 交付纪律 v1（唯一真源）

rules_version: v1.3

> 本文件是三个角色（520 模型 / i安 模型 / 审计员）共用的唯一交付规矩。改本文件必须走"规则变更票"（type=FT，phase=RULE），一票一 commit，并在单里给旧条文与新条文对照。任何角色引用本文件时以本文件当前版本为准，聊天里说的不算。

## 一 身份认领与仓界（固定，不得互换）

**D-17 开工先认领身份（v1.2 新增，v1.2.1 起 `dlv.sh enter` 强制先跑）。** 任何角色动手前先跑 `dlv_whoami.py --actor <自己> --repo <当前仓> --hub-branch <要推的分支>`，首屏必须打出 `ACTOR / PROJECT / HUB_BRANCH / WRITABLE / TICKET_REQUIRED / VERDICT`。判据：`VERDICT=PASS` 才允许开工；单 front-matter 必填 `actor`，且 `actor` 必须与 `project` 一致——不一致即越界（`dlv_check.py` BLOCK）。

**D-17 附：身份是两层，不许合并、不许各写一套（v1.2 新增）。**

| 层 | 已存在/新增 | 判什么 | 落点 | 失败时 |
|---|---|---|---|---|
| **识别层**（旧，2026-11-19 起） | **已存在，保留不动** | 我在**哪个环境**：`env_id` / `role` / `version` | 各仓 `ENV_ID.json` + `hooks/next_anchor.py:126-158`，每轮注入 `🪪 环境身份：<env_id>（角色…，版本…）` | 缺失即降级 `None`、**只提示不拦截**（防串仓、防多版本混淆） |
| **授权层**（新，本版） | 新增 | 我**能写哪里**：自有仓 / 自有分支 / 白名单 | `protocol/bin/actor_map.json` + `dlv_whoami.py`，开工一次 | 越界即 `VERDICT=FAIL`、**硬拦** |

两条硬约束：

1. **授权层必须复用识别层，不许另写 ENV_ID 读取。** `dlv_whoami.py` 直接 `importlib` 调各仓现成的 `next_anchor.env_anchor()`（实测 520pro → `ENV=520pro-main（源仓·规则闭环主线，v0.8.91）`）；读不到就写 `ENV=UNKNOWN`，不伪造。理由：两处手写读取 = 副本脱钩（同病15 第 19 例）。
2. **两层冲突即越界。** 若识别层给出的 `env_id` 不是授权层名单里自己的仓 → `FAIL 身份错位`。这一条正是"串仓库"的机器版：环境说你在 A 仓，授权说你不许动 A 仓，当场拦。

识别层自己也有已知缺陷：520 侧 `verify/tests/test_env_anchor.py` 仍把 `/workspace/新生态` 写死在用例里（实测 `✗ 新生态 读出身份 ← None`），而该目录是易失环境。这是"判据写死静态路径"（病15 第 19 例同型），修法是把它换成临时 fixture 或标 `SKIP`，不是改实现。

**D-18 仓界三条（v1.2 新增）。** 默认只动「自己的仓 + 自己那条 hub 分支」，其余一律要先有票：

| 动作 | 无票 | 有票 |
|---|---|---|
| 读写自己的仓、推自己的 `inbox/<自己>` | 允许 | — |
| **读别人仓的源码、改别人仓、打 tag、推别人分支** | **禁止（BLOCK）** | 需 `type=AUTHZ` 单 |
| 改 `protocol/`（纪律真源、本表、闸脚本） | 禁止 | 需 `type=AUTHZ` + 规则变更票 |
| 改用户级 `~/.codebuddy/rules/`（跨项目共用真源） | 禁止 | 需用户当场明文授权 |
| `push --force` / 删分支 / 删 tag | 禁止 | 需用户当场明文授权 + 回滚三件 |

`type=AUTHZ` 单必须四件齐：① 用户授权原文（引号原样，不许转述）② 授权对象与范围（仓 / 分支 / 文件）③ 有效期（到某时刻或某一票结束）④ 授权人＝用户。缺一 → BLOCK。**模型之间不得互相授权，只有用户能授权。**

越界不是技术故障，是纪律事件：当场停手 → `dlv.sh incident <工程> "<谁 何时 动了什么 有无票>"` 在自己仓 `docs/交付/` 生成 `INCIDENT-*.md`（越界者本就无权写 `audit`，所以不要求它写台账）→ 随自己 `inbox` 分支推 → 审计员读后转记 `audit/LEDGER.md`。

角色与写界（表即权限，改表即改权限）：

| 角色 | 自有仓 | hub 分支 | 可写 | 凭据 |
|---|---|---|---|---|
| 520 模型（施工） | `520pro` | `inbox/520` | 自有仓 + `inbox/520` | push 权 |
| i安 模型（施工） | `zhiyuan-app` | `inbox/iAn` | 自有仓 + `inbox/iAn` | push 权 |
| 审计员（复核） | 无 | `audit` | 仅 `audit`（回单与台账自落，不再经他人代抄） | push 权（仅 audit，靠 `BRANCH_GUARD` 与纪律约束） |

理由：审计员若同时能改工程仓，复核独立性消失；施工方若能改纪律或别人仓，闸就形同虚设。**"能读"不等于"能动"**——只读别人仓取证是允许的，但要在单里写清读了什么、为什么读。

## 二 四条硬纪律

**D-01 交付即入库。** 未进 hub `inbox/<工程>/` 的工作 = 未交付。聊天里说"已完成"、把内容贴成文字、只给 commit sha 而不落单，一律按未交付处理（UNKNOWN）。

**D-02 一票一单。** 一个 commit 对应一张交付单，单号 `DLV-<工程>-<YYYYMMDD>-<三位序号>`，全局唯一，不得复用。跨票夹带改动 → 退回（D-11）。

**D-03 六段固定。** 顺序与标题不可改：【一 取证】【二 判据】【三 改动】【四 未做与UNKNOWN】【五 回滚】【六 待拍板】。缺段即不合格。

**D-04 判据成对。** 每条改动至少一组：正判据（该绿的绿）+ 反判据（该红的红）。反判据没有真红输出（rc 非 0 或 BLOCK 原文），该条记 FAIL，不记 PASS——这是本条的唯一口径。

## 三 证据形态

**D-05 三行体。** 每条判据三行：`$ 命令` / 输出（≤10 行，长输出落盘给路径）/ `verdict: PASS|BLOCK|FAIL|SKIP|UNKNOWN`。命令必须可复制执行，禁止"已运行过"。

**D-06 文件:行硬要求。** 任何"改了 X"必须给 `path:line`。给不出 → 该条 UNKNOWN。

**D-07 禁词。** 禁用：基本可用、大体、应该没问题、差不多、大概率、已基本完成、问题不大、已验证。结论只能落在 verdict 行。

**D-07b 通道词唯一所指（2026-12-08，作废 core-8 M3 原「二选一分别点头」口径）。**
- **推代码** = `commit/push` 自己仓 `main` + hub `inbox/<自己>`。默认必须做，不问人。
- **发线上** = `publish.sh` 门2（COS `update/*.bin` / GH Release / 更新清单）。自动，受 `deliver_gate` 三值一致闸；不过即 BLOCK，不问人。
- **推仓库** = APK zip 上传到**WorkBuddy「资料库」→「我的资料」→「i安」→「APK」夹**。死 ID：`parent=7VFU0secUZrWXqsCtjUgqc`、`space=dPQlQDHy2BUBWH2Zecy8Kd`，工具=宿主 `LibraryUpload`。
  - **不是**百度网盘 / bdpan / COS / GitHub / 任何第三方网盘；
  - **不是** App 内的「云盘」「网盘转存」页面——那是产品功能，与交付通道同名不同物；
  - 回执必带 `node_id` 与 `parent_id`，缺一即按未交付（D-01）。
- 「推」单字仍禁用；但判据从"人点头"改为"按上面三条各自过闸"。

**D-07c 落点与代收盘（2026-12-08）。** 未拿到私有 hub 凭据的一方（现为 520），交付单落 **公开镜像** `delivery-hub-mirror` 的 `refs/heads/inbox/<工程>`；审计员每轮用镜像→私有 hub `inbox/<工程>` 代收盘（逐字不改，commit 里记来源 sha）。判据：`git ls-remote` 镜像该分支 HEAD 与 hub 该分支内容一致。
**D-07d 口径同源（canon）。** 跨仓共用的规则段落（现为「交付动作受控词」）唯一真源是 `protocol/canon/M3.md`（含 `{{REPO}}`/`{{HUB_BRANCH}}`/`{{LIB_FOLDER}}` 占位符，取值见 `protocol/canon/values.json`）。各仓副本必须与真源逐字一致，用 `protocol/bin/canon_check.py <工程> --repo <仓>` 机检，`VERDICT=PASS` 才许开工。禁各自改写措辞。

**D-08 UNKNOWN 三要素。** 每条 UNKNOWN 必须写：项名 | 为什么判不了 | 需要什么条件才能判。三要素缺失 → 退回。

## 四 入场与交接（换模型 / 新项目）

**D-09 一档入场闸（所有人、每次开工）。** 开工前必须跑 `dlv.sh enter <工程> <仓>`，并把首屏的 `PREFLIGHT 领先=A 落后=B` 两数原样抄进本单第一段。跳过 = 开工无效。B>0 且未判 merge = 禁开工。

**D-10 二档换模型交接闸。** 任何模型被替换/接手，旧模型必须交一张 `type=HANDOFF` 单，含四值（远端 HEAD / 本地 HEAD / 落后 commit 数 / 到期点+责任人）+ 三条"接手必知"+ 三条"接手禁做"。四值缺一 → `handoff_ledger.py` BLOCK，接手模型据此拒开工。只写"用户已授权不推"而无四值 = BLOCK。

**D-11 三档新项目接入闸。** 新项目第一张单必须是 `type=ONBOARD`（序号 000），填固定六项：仓地址 / 构建命令 / 测试命令 / 交付落点 / 回滚手段 / 密钥位置（只写位置不写内容）。审计员签过之前，该项目不许开工；未签先开工的部分不计入交付。

**D-12 规则版本对齐。** 每张单 front-matter 必填 `rules_version`。与本文件当前版本不一致 → 退回重填（换模型时最常见的错就是拿旧规矩干活）。

## 四之二 进度可溯源（D-19…D-22，v1.3 新增）

**D-19 清单锚。** 每轮开工与每次回话的首行必须报 `STEP=<编号> <标题>`（编号取自 `plan/PLAN-<工程>.json`）。不报 = 不知道在干哪一步 = 跑偏。跨轮、跨模型、跨设备无例外。

**D-20 只认可命中证据。** 进度打勾必须带证据，且只收两种：`file:<路径>:<行号>`（必须能在仓里读到该行）、`commit:<sha>`（必须 `git cat-file -e` 通）。`cmd:<命令> -> rc=N` 只能当补充说明，**不能单独打勾**——否则又回到"我说跑过了"。

**D-21 顺序闸。** 清单里每项都有 `prereq`（前置项）。前置未 PASS 就打勾 → `BLOCK`（跳步）。跳过前置的代价是可量的：520 跳过 `P0-1` 票据去做 `P1-1`，直接导致 B-21 的回滚演练只能写 UNKNOWN。

**D-22 偏差当轮处置。** `progress.py --check` 出现任一类偏差（`MISSING` / `FAKE` / `SKIP` / `STALE`），当轮的单里必须附三段：承认（事实与影响面）/ 纠偏动作（改什么、改到哪）/ 防复发（判据或闸）。缺一段退回。

分工：**清单由审计员维护（改清单要票），进度由各工程 owner 自己写**（放各自仓 `docs/交付/PROGRESS.json`，一人一仓不会有冲突）。审计员只读各仓进度，不代填。

## 五 回滚与复核

**D-13 回滚三件。** 每张 FT 单必须同时成立：引用可寻址（`git cat-file -e` rc=0）/ 指纹可校验（`sha256sum` 清单实跑）/ 恢复命令存在（一行"恢复命令：git …"）。三件缺一 → `rollback_gate.py` BLOCK。宣称"已备份"而无 ref = BLOCK。

**D-14 回单必回应。** 审计员回单里每条退回项给编号 R-n。下一张单必须以 `responds_to` 指回该回单，并在【三 改动】后附"上单整改对照表"（R-n → 改法 → 判据 → 结论）。

**D-15 审计可读性（v1.1 新增）。** 中枢必须存在一条**公开只读镜像**（`delivery-hub-mirror`），每次 `dlv.sh push` 同步推一份 `inbox/` + `audit/` + `STATE.json` + `START-HERE.md`。理由：审计员无 GitHub 凭据，私有仓对它等于不存在——已实测 `git ls-remote` 私有仓返回 `could not read Username`，即"交付了但审计员看不见 = 未交付"（D-01 的延伸）。单内仍禁写口令/密钥内容（沿用 D-06）。

## 六 推送机制（"自动推"如何成立）

1. `dlv.sh push <单>` 是**唯一推送出口**（推两条：`inbox/<工程>` + 镜像 `mirror`）：先跑 `dlv_check.py`，不过不推；过了才写进 hub `inbox/<工程>/` 并以 `DLV: <id> <verdict>` 提交、推到 `inbox/<工程>` 分支。
2. 各自仓装 pre-push 钩子，拦直推：

```bash
#!/usr/bin/env bash
# .git/hooks/pre-push
msg=$(git log -1 --format=%s)
case "$msg" in
  DLV:*|wip/*|Merge*) exit 0 ;;
  *) echo "BLOCK 直推被拦：commit message 须以 DLV: 或 wip/ 开头（交付走 dlv.sh push）"; exit 1 ;;
esac
```

3. 一人一分支（`inbox/520`、`inbox/iAn`、`audit`）→ 结构上不可能冲突，不需要 merge 演练。
4. 审计员 `git fetch` 三条分支即得全部交付，`git diff --stat inbox/<工程>` 就能判断"有没有新单"。

## 七 目录与命名

```
delivery-hub/
  START-HERE.md            唯一入口（人/模型第一步只读这个）
  STATE.json               现状快照（机器可读：各工程 head/phase/未闭环）
  protocol/                本纪律 + 模板 + 脚本 + 闸
  inbox/iAn/               i安 交付单 + INDEX.md
  inbox/520/               520 交付单 + INDEX.md
  audit/                   复核回单 + LEDGER.md
```

单文件命名只用 `DLV-…md`；索引 `INDEX.md` 一行一张单、最新在上、append-only。

### D-23 地基冻结（2026-12-08 用户令）

清单项数在地基期内是**上限**，不是起点。`frozen=true` 时：

1. **不得扩项**。任何"再补一条"的冲动一律拒绝，除非有真实事故编号。
2. **例外只有一条路径**：INCIDENT 编号 + `authz_by=用户`。模型之间不得互授（沿用 D-18）。
3. **冻结期内不接新功能**。地基没做完就开新功能，等于地基白修。
4. **已勾项判据只许补证据，不许重定义**。改了判据等于把已过的验收作废。

判据：`plan/PLAN-iAn.json` 的 `frozen` 为 `true` 且项数不增；新增项若无 INCIDENT + `authz_by=用户`，`dlv_check` 应判 BLOCK。
