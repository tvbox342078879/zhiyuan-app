# 520 生态全景导览（新会话必读）

> 目的：让接手模型一眼看清「520 是什么、有哪些能力、谁归谁管、接着做什么去哪找」。
> 真源：`/workspace/520pro/README.md`、`MANIFEST.json`（`layers` 段）、`通用层/skills/*/SKILL.md`、`能力层/tvbox/skills/*/SKILL.md`、`docs/探源司安装卡.md`。本文件是**投影**，冲突以真源为准（M2 引用不复制）。
> 随 boot 包装到 `~/.codebuddy/PANORAMA.md`；每次 520 能力变更后重生成 `boot/PANORAMA.md` 并刷新 COS 包。

---

## 0. 一句话定位

520 是自建的「**规则—技能—钩子**」三层生态，母仓 `520pro`（GitHub `tvbox342078879/520pro`），跨项目纪律与判据真源。核心升级：把平台硬机制（账号指令/用户级技能路由/子代理/云沙箱）接到可移植业务上。规则双轨：平台账号指令（硬·跨设备）+ `~/.codebuddy/rules/core-8.md`（本地兜底）。

四通道：`~/.codebuddy/rules/core-8.md`（用户规则） → `<项目>/.codebuddy/CODEBUDDY.md`（项目薄壳，必注入） → `~/.codebuddy/skills/`（用户级技能，平台注册可路由） → 手机 App 指令（粘贴 `手机指令.md`）。`channels` 真源：`MANIFEST.json`。

## 1. 规则层（全局纪律，跨项目硬约束）

| 文件 | 内容 | 判据 |
|---|---|---|
| `core-8.md` | B-01…B-20 通用铁律（语言/三态诚实/先验开工/并行/零明文凭证/事实源/换模型对账/正门入口/产物纪律/拦截即停止/后台落盘/回合收敛/完成态凭落点/账目三齐/孤例还是模式/双核必保/代号即确认/产出可溯源/经验前置闸/项目汇报与全局进度）+ M1–M7 元规则 | `verify/terminology_check.py`（T4 双向核对 `rule_map.json`），人工判据 `V-MANUAL-xx` 不算机检通过 |
| `施工纪律.md` | S-01…S-12（进度锚点/机制解决/验证后推/简洁输出/遵循指令/分步与如实/素材为准/风格一致/搜索顺序/派单语言/子代理闭环/施工节点必报） | `hooks/next_anchor.py`（每轮注入锚点）、`hooks/stop_guard.py#judge_s_discipline`（S-09/S-10 拽回） |
| `zh-style.md` | 项目级文档/输出纪律契约（仅项目隔离模式装到 `<项目>/.codebuddy/rules/`） | — |

规则双轨（`MANIFEST.json:rule_dual_track`）：**硬轨** = 平台「设置→给 WorkBuddy 的指令」（账号级跨设备强注入）；**软轨** = `~/.codebuddy/rules/core-8.md`（本地兜底）。换模型/换会话两轨都不变（B-07）。

## 2. 技能层（用户级，按触发词路由）

### 2.1 通用层（18 个，装 `~/.codebuddy/skills/`，跨项目）

| 技能 | 中文名 / 职责 | 正门 |
|---|---|---|
| `machine-bootstrap` | 换机司：一键换机/克隆工作副本，环境三态自检 + 技能安装边界 + 弱网 raw 补包 | `scripts/raw_sync.py` |
| `learn-hub` | 学习工坊：资料采集/分类/精炼/质检/入库/监测（13 模块，网盘取料 `pan.py` 2026-11-12 自 probe-hub 迁入） | `scripts/learn.py`、`scripts/pan.py`、`scripts/pan_monitor.py` |
| `space-hub` | 库务司：云端库总管，清理/归纳/建库/搬运，四层空间解析不绑账号，拒收回执三元组 | `scripts/space_hub.py`、`scripts/classify_rules.json`（归纳真源） |
| `inspect-hub` | 巡检司：520 自家健康 8 面巡检，卦门合阵面板，检查器失灵报「无法判定」绝不装绿 | `scripts/inspect_hub.py`、`scripts/inspect_registry.json` |
| `foundry` | 熔铸司：横向工具能力板块（jadx 26 工具接线 / 63 目录能力面 / REA 名册） | `scripts/foundry.py` |
| `foundry-core` | **共享库，无 SKILL.md 不路由**：26 工具 inputSchema + 真调配方 + jadx 泛化内核 | `scripts/core.py` |
| `pan-registry` | **共享库，无 SKILL.md 不路由**：网盘 provider 四类差异唯一真源（正则/有效期/轮询/文案） | `scripts/registry.py` |
| `cred-vault` | 凭证安全落盘：AES-GCM + AAD 域分离 + PBKDF2 21 万轮 / 0600 / 一次性失效 | `scripts/cred_vault.py` |
| `download-probe` | 下载能力探测：Range 探测识别 HTML 假成功页 + SSRF 拒内网 | `scripts/probe.py` |
| `diag-ops` | 诊断运维：启动对账幂等 + 崩溃现场导出 + 日志脱敏 | `scripts/diag_ops.py` |
| `market-verify` | 技能市场包校验：sha256/体积/签名三重 + schema 版本门控 + 安装失败回滚 | `scripts/market_verify.py` |
| `transfer-poll` | 云转存轮询状态机 + 设备标识（task_id 三态 / 平台间隔表 / div101 签名） | `scripts/transfer_poll.py` |
| `share-parser` | 网盘分享链接统一解析（平台正则表 + 密码双通道 + 有效期映射） | `scripts/share_parser.py` |
| `skill-sync-check` | 技能版本对比：本地 vs 远端 contracts 逐技能四态报告，只读不触网 | `scripts/skill_sync_check.py` |
| `artifact-store` | 本地产物轻量化·防手机卡顿 | — |
| `push-safe` | 安全推送：推送前自检，不裸推 | — |
| `ad-audit` | 网盘文档正文微信引流/广告扫描 | — |
| `seagull-pentest` | 渗透工程（授权先行 + 中转站保护 + 证据驱动） | `scripts/http_recon.py` |
| `github-connector` / `gongfeng-connector` / `figma-connector` 等 | 平台侧连接器（非 520 自建，随平台） | — |

> 无 SKILL.md 的共享库（`foundry-core`/`pan-registry`）**故意不路由**：技能列表里看不到是对的，不是装漏。能力层的 `tvbox-core` 同理（见 2.2）。

### 2.2 能力层 TVBox（3 个：probe-hub / tvbox-pipeline / tvbox-core，可用户级或项目级）

| 技能 | 中文名 / 职责 | 正门 |
|---|---|---|
| `probe-hub` | 探源司（对外·上游侦察）：仓库监测/搜源/采线路/写源/修源/破甲/HLS 净化，56 子命令 | `scripts/probe.py`、`scripts/livecheck.py` |
| `tvbox-pipeline` | 整包坊（对内·出品）：接口转 json / 测活 / 入库 / 配置同步 | `scripts/collect.py` 等 |
| `tvbox-core` | **共享代码库，无 SKILL.md 不路由**：`core.py`/`concurrency.py`/`link.py`/`pipeline.py`/`blk.py`；probe-hub 硬依赖，缺则 `ModuleNotFoundError`（B-16 双核必保） | `scripts/core.py` |


`probe-hub`（找源，1.6M 入口） + `tvbox-pipeline`（做成能用的成品） 是两个会被平台路由的入口；`tvbox-core` 是被两者 import 的共享库，故意不放 SKILL.md。2 入口 + 1 库是"路由准"与"上下文不爆"的折中。

## 3. 钩子层（11 个脚本 + settings.json 接线）

| 钩子 | 管什么 |
|---|---|
| `next_anchor.py` | 每轮 UserPromptSubmit 注入「下一步 + 在途任务台账 + 三问 + 经验」 |
| `guard_cmd.py` | PreToolUse·Bash 拦截（G4 双核删除 / G7 前台 sleep≥30 / G8 工具洪水 / 明文密钥等），返回 reason/target/method |
| `stop_guard.py` | Stop 判完成态：S-09/S-10 跨源查证与派单语言拽回 |
| `task_wait_guard.py` | 子任务时限：防后台白等/轮询 |
| `agent_turns_guard.py` | 子代理轮次上限 |
| `dispatch_report_guard.py` | 派单阶段回报 |
| `dispatch_scope_guard.py` | 派单范围 |
| `parallel_guard.py` | 并行判据（B-04 单发识别 / 共享资源串行） |
| `ship_dryrun_guard.py` | 出包 dry-run 闸 |
| `hook_heartbeat.py` | 钩子心跳（证明钩子活着） |
| `session_evidence.py` | 会话取证标记（S-09 完成态判定源） |

接线事件：`PreToolUse`(8) + `UserPromptSubmit`(1) + `Stop`(1) + `SessionStart`(1) = 11 条；模板在 boot 包 `settings.hooks.json`，`__CB__` 占位符按实际 HOME 填充。判据测试：`verify/tests/test_guard_cmd.py`、`test_stop_guard.py`、`test_parallel_guard.py`、`test_task_wait_guard.py`、`test_hook_heartbeat.py`、`test_session_evidence.py`，正反样本可红可绿。

## 4. 机检判据层（`verify/`）

- `terminology_check.py`：T1–T5 口径机检（断链/词表误用/编号越界/复制条款）；`rule_map.json` 规则↔判据双向映射。
- `verify/tests/`：62 个判据脚本，覆盖钩子、规则、技能契约、凭证、下载、转存、网盘等。**非 pytest 套件**——模块级 `sys.exit`，必须 `python3 <file>` 逐脚本直跑（`verify.sh:970-977` 即此口径），pytest 收集会崩。
- **可移植判据根 `~/.codebuddy/judge/`**：boot 包随带 520pro 判据根镜像（hooks/verify/docs/规则/技能树，排除 232M assets），装完即能在本机跑全量 62 判据验证钩子+规则有效性；`selfcheck.sh` 第三段自动跑并三态判定。根镜像由 `scripts/judge_sync.sh` 从 520pro 真源同步（改真源后跑一次再 `boot_snapshot.sh`），已内化历次缺件教训（技能树/元数据/bootstrap/skill_contracts/能力层规则）。
- 环境依赖判据（读真机 HOME 或 `/workspace` 锚点，如 `test_env_anchor.py`）在隔离沙箱可能红，属环境差异≠能力缺失，单列「无法判定」不静默吞。
- `claim_gate.py` / `account_gate.py` / `release_check.py`：i安仓出包门（门 1 `pkg.sh` / 门 2 `publish.sh`）配套。

## 5. 项目层（接手三类活去哪找）

| 项目 | 仓库 / 位置 | 职责 | 真源? |
|---|---|---|---|
| **i安 / zhiyuan-app** | GitHub `tvbox342078879/zhiyuan-app`（main），本地 `/workspace/zhiyuan-app` | 当前主线 Android App（包名 `com.netdisk.app`）；接着做 App 开发在这里 | ✅ |
| **520pro** | GitHub `tvbox342078879/520pro`（main），本地 `/workspace/520pro` | 规则/技能/钩子生态母仓；接着做 520 完善在这里（改真源→`install.sh`→刷新 boot 包→`docs/registry.md` 登记） | ✅（通用层） |
| **探源司 probe-hub** | `~/.codebuddy/skills/probe-hub` + 520pro `能力层/tvbox/skills/probe-hub`；硬依赖 `tvbox-core` | 上游侦察/找源/采线路/修源；接着做探源司完善在这里（改 520pro 真源→同步用户级） | ✅（能力层） |
| netdisk-app | `/workspace/netdisk-app`，非 git | 旧线，仅图标等非真源同步 | ❌ |
| archive/pre-0.1/ | zhiyuan-app 内 | 旧 0.1.x～0.7.x 归档 | ❌ |

## 6. 资产与硬约束

- 源码真源：i安仓 git 跟踪（104 个 `.kt`）；交付：`/workspace/交付/`（不入库）；云端清单：`release/update.json` → 云函数 `action=version`。
- 冷启动：COS `repo/zhiyuan-app.tar.gz`（仓快照）+ `boot/520-boot.tar.gz`（520 能力包），一条命令见 `docs/COLD_START.md:19-29`。
- 硬约束（i安）：版本三联动（`version.properties`→`RELEASES.md`→`claims/vX.json`）；版本步进 v0.2.21/code14 起末位 +0.01；出包 `bash pkg.sh`（门 1）、发布 `bash publish.sh`（门 2）、**每轮 APK 交付必问发不发（I-01）**；凭证零明文；统一入口整页铺开；三态诚实。

## 7. 接着做 X → 打开哪

| 意图 | 真源 / 正门 |
|---|---|
| 接着做 i安开发 | `/workspace/zhiyuan-app` → `docs/COLD_START.md` → `PROGRESS.md` → 改完 `bash pkg.sh`，交付必问发布 |
| 接着做 520 完善 | `/workspace/520pro` → `README.md` + `MANIFEST.json` + `docs/registry.md`；改规则/钩子后 `install.sh`/`verify.sh`，再刷新 boot 包 |
| 接着做探源司完善 | `520pro/能力层/tvbox/skills/probe-hub`（SKILL.md + `scripts/probe.py`）+ 硬依赖 `tvbox-core/scripts/core.py`；验证走 `livecheck.py --spider` |
| 查规则/判据 | `core-8.md` B 编号 + `施工纪律.md` S 编号 + `rule_map.json` + `verify/tests/` |
