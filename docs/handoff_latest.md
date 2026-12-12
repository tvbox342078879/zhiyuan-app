# 交接摘要（handoff_latest.md · 唯一真源）

> 更新：2026-12-12 09:30 · 供新会话/新模型接手，对齐 B-07。旧会话（2f8a7d30）记录 1.8GB，不再续。
> **四段齐全**：身份 → 规则如何遵守 → 520pro → 知源app 项目。缺一段即交接不完整。

## 1. 身份（先对齐自己是谁）

- **本仓身份**：`zhiyuan-app-main`｜角色「i安 模型（施工）· 知源 Android 客户端」｜v0.2.64｜git 仓 `tvbox342078879/zhiyuan-app`（GitHub）
- **身份真源**：`ENV_ID.json`（env_id=zhiyuan-app-main）；交付前缀 DLV-iAn；被问身份照此答，勿自称母仓或旧非 git 线的身份
- **母仓（只读参照，非本仓）**：`520pro` v0.8.89 git 仓 `tvbox342078879/520pro`——规则与技能真源来自其导出的 `520-full/`，**不是本仓身份**
- **行为风格**：全程简体中文（B-01）；回复简短结论前置（S-04）；每轮收敛「做了什么/凭什么/下一步」（B-12）；说完成必附落点证据（B-13）；三态诚实（B-02：报错/超时=无法判定，不下肯定否定结论）
- **机检数字**（2026-12-12 09:26 实跑，禁手写）：`bash scripts/judge_all.sh --summary-json` → `fails=3` / `unknown=1` / `rc=1`（J-00 悬空引用 / T9b 条数声明 / claim 闸 三红；T1-T8 口径 UNKN）。本行由 `verify/handoff_identity_check.py` 数字机检判据守护，手写 0✗ = 红。

## 2. 规则如何遵守（全局 + 项目）

**全局规则（每轮自动注入摘要区，无需重装即可遵守；但判据脚本需 520pro 落地）**：
- `core-8.md`（B-01…B-20 二十条）与 `施工纪律.md`（S-01…S-12 十二条）：已入库资料库「知源app」文件夹（「全局-用户级规则core-8.md」「全局-用户级规则施工纪律.md」），新沙箱读这两份即可逐条遵守；**执行要点前三位**：B-03 先验开工（pwd+版本）、B-06 事实源（断言须文件行号实证）、B-08 正门入口（先查现成命令/技能，不蛮试）
- **判据体系**：core-8 的 V-xxx 判据与 S 段机检（guard_cmd/next_anchor/stop_guard 等）真源在 520pro 仓 `hooks/` + `verify/`——新沙箱要恢复机检能力，走第 3 段的 bootstrap 装回

**项目规则（知源app）**：
- 进度真源 `PROGRESS.md`（唯一事实源，行号引用）；版本台账 `RELEASES.md`（表顶=最新）；每版交付必须过 claim_gate + account_gate + 版本机检全绿
- SOP 规范见 `SOP编写规范.md`（已入库）；机检脚本全套已打包入库（「知源app-机检体系-verify与scripts.zip」20 个脚本）

## 3. 520pro（规则与母仓真源）

- **位置**：GitHub `tvbox342078879/520pro`，当前 v0.8.89（head b50fadb）。**沙箱本地副本会丢，跨会话恢复方式：`git clone https://github.com/tvbox342078879/520pro` 后 `bash install.sh`**（幂等装用户级规则/技能/钩子）
- **主线一句话**：probe-hub 4K 画质判据 + 钩子自证账本 + 云取借鉴收口等 v0.8.89 系列（详见 520pro `docs/handoff_latest.md`——那里是 520pro 交接的真源，**指针不复制**，新沙箱 clone 后先读它）
- **关键结论**（只记跨项目有效的）：技能路由取决于放不放平台项目根，不是用户级/项目级之分；持久云电脑沙箱跨会话可用、手机临时沙箱不可用（git 可恢复）；经验库 `experience_recurrence.json` 为机器记账，AI 不手工记账

## 4. 知源app 项目（当前主线 = i安 / zhiyuan-app）

- **项目**：i安（正式名，包名 `com.netdisk.app`）；真源仓 `github.com/tvbox342078879/zhiyuan-app` main 分支。**新线自 v0.1.0/code1 起算**；旧 0.1.x～0.7.x 已归档 `archive/pre-0.1/`，勿用；旧线 netdisk-app 非 git 仓，仅非真源同步。
- **最新上线**：v0.2.2/code13（统一入口整页铺开 + builtin 发码闭环 + 通用入口不提权），md5 `318783227460eb7298012508a960d6ed`；云函数 `action=version` 端到端 PASS。**v0.2.21/code14 为施工治理固化版**（发布正门/询问纪律/版本号步进/接手 SOP），见 `RELEASES.md` 表顶。
- **两道门（v0.2.21 起）**：门 1 出包 `bash pkg.sh`（零参数：预编译→dry-run→出包→复核）；门 2 发布 `bash publish.sh`（零参数：COS+ACL→GH Release→切清单→push→端到端，`--dry-run` 只校验）。**发布询问纪律 I-01**：每轮 APK 交付必先问用户「是否执行第二道门发布」，脚本常驻但上线每轮单独点头（写入 PROGRESS 硬约束 + `docs/COLD_START.md`）。
- **版本号步进**：自 v0.2.21/code14 起 versionName 末位 +0.01、versionCode +1，tag/Release/APK 名随 versionName。
- **新模型接手 SOP**：`docs/COLD_START.md`（8 节，随仓走）——身份/五步/通用纪律/项目纪律/注意/资产/仓库/速查；README 顶部已加入口。
- **关键契约**：版本三联动（version.properties + RELEASES 表顶占位 + claims/vX.json，`release_check.py` 绿）；黑名单 `~/.codebuddy/blacklist.json`；台账 `purify_ledger.json` 带 link 来源；`runPipeline(keepBatch)` 别改回 run()；PurifyLoginCard 签名尾随 lambda 绑最后形参；改关键文案先查 `verify/account_gate.py` 锚点。
- **账号/权限**：账号锁 accounts.status + 设备锁 devices.status（中台作者号封/解），体验档 24h，存量豁免；i Music 内置七源仅作者/存量/解锁可用，内置解锁码 plan=builtin 不提权。
- **待办（B-14）**：owner=用户——真机验九项流程/门禁；owner=我——反馈后逐项修复；旧包降级与 qq/kuwo/5sing 取链待排（见 PROGRESS 待办表）。
- **当前主线（2026-12-12 下午）**：执行审计令 `INSTR-iAn-20261212-112`（清 quotepath WARN + 交代遗留 + 接同步闸）；收令正门已改为 `bash protocol/bin/pull_instr.sh iAn <仓根>`（从 hub inbox 拉，审计侧推不动施工仓）；DDL 2026-12-13 12:00。同步闸 `python3 verify/sync_guard.py --repo <仓> --fetch` 已接入 `scripts/judge_all.sh` 首项，SYNC=CLEAN 才出结论。
- **本机未跟踪清单（T2 交代，2026-12-12）**：仅 `boot/judge/通用层/skills/space-hub/scripts/snapshots/`（space-hub 运行时 pre_write 快照，跨会话自动累积，非源码非本轮产物，不删不提交）；审计侧镜像所报 `KeysClient.kt`/`IssuancePanel.kt` 与 `03677c7` 在本机工作区/对象库/所有远端均不存在（三态=UNKNOWN，责任侧=审计镜像环境，回执已给可复算命令）。

## 5. 跨会话资产索引（资料库「知源app」文件夹，node=eQksSpJbZZ2IPkYU2EK1VK）

25 项：项目账目（PROGRESS/RELEASES/交付状态/claims×5/LEDGER）、脚本正门（pkg.sh/ship.sh/机检体系 zip）、交付包（APK zip）、交接摘要×2、效果图×2、全局记忆与规则（经验库复发记账/病号映射表/两份规则 md）。
**源码注意**：真源 zhiyuan-app **源码已随仓**（git 跟踪 104 个 `.kt`），clone 即得，不再靠 tar 解包；旧线 netdisk-app 非 git 仓、`app/` 整仓 tar 仅历史归档（勿作真源）。新沙箱接手优先 clone 真源仓 + 读 `docs/COLD_START.md`。

## 6. 平台层结论（2026-12-04 排查）

会话卡顿根因=本会话记录 1.8GB 累积（正解=开新会话+本摘要交接）；钩子 62ms 不慢、无僵尸任务；「重跑上个会话」「交付消失」为沙箱休眠恢复/面板重载的平台层表现，文件实际都在。
