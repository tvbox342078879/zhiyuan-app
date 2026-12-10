# INSTR-iAn-20261210-037 · SA-1 交付
owner: iAn-sa-ledger
> 仅取证 + 方案，未改任何 .kt/.py 业务代码、版本文件、RELEASES。事实均带 `file:行号`，指不回源码处标「⚠️ 无出处（推测）」。取证源为真源 `app/src/main/java/com/netdisk/app/`；行号为本文撰写时 HEAD `1ebb4ce` 的快照。方案部分为设计提议（尚未落地），其中非源码可证处单独标注。

## 分项 1 · 取证：10 本账 + 2 日志的定义位置与写入点

### 1.1 命中清单

| # | 类 | 定义位置（file:行号） | 持久化载体 | 主要写入方法（定义行号） | 源码内引用数 |
|---|---|---|---|---|---|
| 1 | LedgerStore | `app/src/main/java/com/netdisk/app/control/LedgerStore.kt:23` | SP `ledger_v2` + CloudLedger/GitLedger/BoardClient 三后端 | `saveCheckIn`:100 `appendCheckinLog`:129 `putFingerprint`:179 `submit`:219 `markInvalid`:278 `markInvalidBatch`:300 `saveProbeRecords`:336 `confirmAlive`:351 `probeAll`:373 `delete`:452 `persistPosts`:474 | 90 |
| 2 | ActivityLog | `app/src/main/java/com/netdisk/app/control/ActivityLog.kt:14` | 门面（分发到 AuditLog + HistoryStore） | `record`:57 `operation`:77 `attempt`:93 `download`:134 `audit`:158 | 50 |
| 3 | HistoryStore | `app/src/main/java/com/netdisk/app/control/HistoryStore.kt:62` | JSONL `history_<kind>.jsonl`（:64/:73） | `add`:73 `dedupeDownloads`:83 `remove`:99 `clear`:105 `update`:108 `rewrite`:112 | 17 |
| 4 | GitLedger | `app/src/main/java/com/netdisk/app/control/GitLedger.kt:24` | GitHub 私有仓 `board/<hash>.json`（:17-20） | `submit`:120 `mutate`:161 `markInvalid`:196 `delete`:202 `appendChat`:211 | 18 |
| 5 | CloudLedger | `app/src/main/java/com/netdisk/app/control/CloudLedger.kt:18` | 云函数 `call`:23（签到/流水/帖子） | `checkIn`:84 `makeUp`:89 `exchange`:94 `logCheckin`:101 `submit`:155 `markInvalid`:162 `delete`:167 `transfer`:171 | 18 |
| 6 | AuditLog | `app/src/main/java/com/netdisk/app/control/AuditLog.kt:19` | JSONL `audit.jsonl`（:21/:31） | `append`:24 | 15 |
| 7 | DiagLog | `app/src/main/java/com/netdisk/app/control/DiagLog.kt:9` | SP `netdisk_diag_log`（环形 ≤40 条，:10-12/:23） | `log`:16 `mask`:33 | 32 |
| 8 | TraceLog | `app/src/main/java/com/netdisk/app/control/TraceLog.kt:12` | SP `netdisk_trace_log`（环形 ≤30 步，:13-15/:37） | `trace`:27 `context`:43 `clear`:56 | 21 |
| 9 | LedgerBackup | `app/src/main/java/com/netdisk/app/control/LedgerBackup.kt:28` | GitHub 私有仓 `devices/<hash>/ledger.json.enc`（:214） | `saveToken`:40 `saveVerifier`:49 `upload`:206 `restore`:288 | 25 |
| 10 | LedgerCrypto | `app/src/main/java/com/netdisk/app/control/LedgerCrypto.kt:17` | 纯函数（AES/GCM，:35-36），无自身落盘 | `encrypt`:32 `decrypt`:46 `verifier`:60 | 13 |

引用数口径：`grep -c '\b类名\b' app/src/main` 逐文件合计，前 6 项与派单给出的 90/50/17/18/18/15 精确吻合；后 4 项实测 DiagLog 32 / TraceLog 21 / LedgerBackup 25 / LedgerCrypto 13。

### 1.2 写入点明细（外部调用，排除类自身定义）

- **ActivityLog 门面调用 18 处**：`ui/MainActivity.kt:1986/2017/2039/2060/2372/2414/2438/2448/2470/2480/2489/2537/2569/3965/4090/6693/6705` + `control/PanDownload.kt:238`。
- **HistoryStore 业务直写 = 0 处**：排除 `ActivityLog.kt` 自身（:70/:120）与 `LedgerBackup.kt:355`（恢复写）后，业务代码无 `HistoryStore(...).add(` 调用；历史写入已集中经门面（`ActivityLog.kt:163` `history()`）。
- **AuditLog.append 7 处**：`LedgerStore.kt:357/422/443` + `ActivityLog.kt:68/118/153/159`。
- **GitLedger 写动作 4 处**：`LedgerStore.kt:235/283/458` + `im/ImHub.kt:176`（`appendChat`）。
- **CloudLedger 写动作 4 处**：`LedgerStore.kt:132/248/287/464`（全部由 LedgerStore 代理，业务不直连）。
- **DiagLog.log 仅 2 处**：`ui/MusicScreen.kt:257/267`；`DiagLog.mask` 被 `DiagReport.kt:76/78/84/88/92/99/100/101/127` 等多处复用（脱敏，非写入）。
- **TraceLog.trace 8 处**：`ui/MainActivity.kt:206/239/641` + `ui/MusicScreen.kt:224/252/256/262/266`。
- **LedgerBackup 写动作 6 处**：`ui/DataRecoveryScreen.kt:92/110/133/138/172/258`。
- **LedgerStore 写方法外部调用**：`ui/MainActivity.kt:1116/1156/1277/1289/1312/1337/1360/7258/7280/7292/7301/7374/7375` + `ui/DataRecoveryScreen.kt:258`。

### 1.3 根因定性（对照用户原话）

用户原话「数据接入的时候有的不是接进来具体这个面板，在这里面看不到…有点乱」。源码证据：
- 历史数据按 `kind` 拆成 3 个独立 JSONL 文件：`ActivityLog.kt:47-51` 定义 `browse/download/operation` 三桶，`HistoryStore.kt:64` 按 `history_<kind>.jsonl` 分文件落盘。
- 签到流水另走 `CloudLedger.logCheckin`/`CloudLedger.checkinLogs`（`LedgerStore.kt:132/154`），与普通历史不同源。
- 诊断轨迹落在 `netdisk_trace_log` SP（`TraceLog.kt:13/37`），诊断日志落在 `netdisk_diag_log` SP（`DiagLog.kt:10/23`），二者与历史卡完全隔离。
- 资源/群聊历史走 GitHub 私有仓（`GitLedger.kt:17/24`），备份走加密仓（`LedgerBackup.kt:214`）。
- 结论：**数据未丢，而是分散在 ≥6 个物理容器 + 3 类后端**。面板各自读自己那一处，故"看不到"。这是模式性问题（多处分叉），非孤例——同类分叉已在 10 个类上命中（B-15）。

## 分项 2 · 方案：统一账本落地

### 2.1 单写入口 `Ledger.append()`

设计提议：新增 `object Ledger`（或复用 `LedgerStore` 的门面位），暴露唯一写入函数：

```kotlin
fun append(type: Type, sub: String, title: String, detail: String = "",
           ref: String = "", device: String, extra: String = ""): LedgerEntry
```

- 所有业务点今后只调 `Ledger.append()`，禁止再直连 `HistoryStore.add`/`AuditLog.append`/`CloudLedger.logCheckin`/`DiagLog.log`/`TraceLog.trace`（现状这些调用点见 1.2，逐条收敛）。
- `append()` 内部负责：生成 `id`、补 `ts`、脱敏（`DiagLog.mask`，`DiagLog.kt:33`）、写 `ledger_v2`、按开关执行双写（见 2.4）。
- 与现有门面的关系：`ActivityLog` 的 `record/operation/attempt/download/audit`（`ActivityLog.kt:57/77/93/134/158`）降级为 `Ledger.append()` 的薄适配层，保留 `Act` 枚举（:20-36）做 `type/sub` 映射，避免一次性改完 18 个调用点。

### 2.2 `ledger_v2` 表结构（按 INSTR-037 给定）

| 字段 | 含义 | 来源映射（源码锚点） |
|---|---|---|
| `id` | 条目唯一 id | 现有 `HistoryItem.id`（`HistoryStore.kt:14`）、`LedgerStore.Post.id`（:55） |
| `ts` | 时间戳 | `HistoryItem.ts`（:19）、`AuditEvent.ts`（`AuditLog.kt:15`） |
| `type` | 九枚举 | 见 2.3 |
| `sub` | 子类型/业务标签 | `ActivityLog.Act.audit`（`ActivityLog.kt:20-36`）、`HistoryStore.kind`（:62） |
| `title` | 标题/主文本 | `HistoryItem.name`（:16）、`AuditEvent.event`（`AuditLog.kt:13`） |
| `detail` | 详情/原因 | `HistoryItem.detail`/`reason`（:31-32/23）、`AuditEvent.detail`（:16） |
| `ref` | 关联键（fid/链接/id） | `HistoryItem.fid`（:15）、`LedgerStore.Post.link`（:58） |
| `device` | 设备标识 | `AuditEvent.device`（`AuditLog.kt:14`）、`LedgerStore.deviceHash`（`LedgerStore.kt:66`） |
| `extra` | 扩展 JSON（mode/engine/size/mime/三态等） | `HistoryItem.mode/engine/size/mime`（:28-29/24-25）、`ActivityLog.Outcome`（:39-42） |

type 九枚举：`download / browse / search / transfer / checkin / auth / diag / update / error`。

### 2.3 三视图映射

设计提议（映射关系为方案定义，源码只提供被映射的源数据，映射本身「⚠️ 无出处（推测）」——INSTR-037 派单文本给定九枚举，仓内无现成映射表可指）：

| 视图 | 消费 type | 现有对应源（源码锚点） | 可见性 |
|---|---|---|---|
| V1 历史卡视图 | `browse` `search` `download` `transfer` | `ActivityLog.BUCKETS` 三桶（`ActivityLog.kt:47-51`）、`HistoryStore`（:62） | 用户可删（现状 `HistoryStore.remove/clear`:99/105） |
| V2 审计视图 | `checkin` `auth` `update` `error` | `AuditLog`（`AuditLog.kt:19`）、`LedgerStore.confirmAlive/probeAll` 留痕（:357/422） | 全留痕不可删（`AuditLog.kt:8` 注释） |
| V3 诊断视图 | `diag` | `TraceLog`（:12）、`DiagLog`（:9）、`DiagReport`（`DiagReport.kt:51/64/84`） | 可见化方案见 3.2 |

九枚举覆盖校验：3+4+1 = 8，缺 `search` 单列进 V1 → V1 实为 `browse/search/download/transfer` 4 类，合计 4+4+1=9，无遗漏、无重叠。

### 2.4 三步迁移与每步验证判据

**Step 1 双写（dual-write）**
- 动作：`Ledger.append()` 写 `ledger_v2` 的同时，按 type 继续调用旧写入点（`HistoryStore.add`:73 / `AuditLog.append`:24 / `CloudLedger.logCheckin`:101 / `DiagLog.log`:16 / `TraceLog.trace`:27）。旧读路径不动，用户无感。
- 验证判据（正向）：同一操作后，`ledger_v2` 与旧载体各增 1 条且 `ref`/`ts` 一致；用 `LedgerProbe`（`app/src/main/java/com/netdisk/app/control/probes/LedgerProbe.kt:1` 附近）读两处比对。
- 验证判据（反向/fail-closed）：任一旧写入失败不得阻止 `ledger_v2` 落盘；写失败记 `type=error` 一条（`ActivityLog.kt:39-42` 三态归一可复用）。

**Step 2 切读（read-cutover）**
- 动作：面板读取改走 `ledger_v2` 查询接口（按 type/sub/视图过滤），旧数据用一次性迁移函数回填（比照 `ActivityLog.migrate`:166-173 的既有迁移写法）。
- 验证判据：三视图展示条数与旧载体条数一一对应（V1 对 `HistoryStore.all()`:66、V2 对 `AuditLog.recent()`:35、V3 对 `TraceLog.recent()`:48）；切换前后抽样 N 条 `id` 集合相等。

**Step 3 停旧写（stop-legacy-write）**
- 动作：删除 `Ledger.append()` 内的旧写入调用，仅保留 `ledger_v2`；旧类降级为只读兼容或归档。
- 验证判据：全局 grep 旧写入方法调用点归零（见 1.2 清单），仅 `Ledger.append()` 内保留唯一写入通道；编译通过 + 三视图数据不回退。

## 分项 3 · 面板改造清单与诊断历史可见化

### 3.1 需改读 `ledger_v2` 的面板（源码锚点）

| 面板 | 当前取数入口（file:行号） | 改读目标 |
|---|---|---|
| 历史卡（浏览/下载/操作） | `ui/MainActivity.kt:6531`（`ActivityLog.BUCKETS.associate { ... .all() }`） | V1 |
| 审计/作者面板 | `ui/MainActivity.kt:6373`（`AuditLog(ctx).recent(20)`） | V2 |
| 资源/群聊历史面板 | `ui/MainActivity.kt:6384`（`LedgerStore(...).loadPosts()`）、`ui/TreasureScreen.kt:936`（`HistoryStore(ctx,"preview"/"download").all()`） | V1（type=browse/download） |
| 诊断中心 | `ui/DiagCenter.kt:101`（`DiagReport.build`）、`control/DiagReport.kt:51/64/76/84` | V3 |
| 数据恢复面板 | `ui/DataRecoveryScreen.kt:172/258`（`LedgerBackup.upload/restore`） | 备份/恢复改读 `ledger_v2` 聚合，直接取 `LedgerBackup.collect`:89 |
| 音乐面板诊断 | `ui/MusicScreen.kt:224/252/256/262/266/267`（`TraceLog.trace`/`DiagLog.log`） | 写入收敛到 `Ledger.append(type=diag)` |

### 3.2 `type=diag` 如何让诊断历史可见

现状：`TraceLog` 最近 30 步仅存 SP（`TraceLog.kt:13-15/37`），`DiagLog` 最近 40 条仅存 SP（`DiagLog.kt:10-12/23`），两者只在 `DiagReport.build` 里被拼进一键复制文本（`DiagReport.kt:51/64/84`），面板无独立列表。

方案：
1. `TraceLog.trace`/`DiagLog.log` 内部（或业务点经 `Ledger.append(type=diag)`）双写一条 `ledger_v2`，`sub` 用 module、`title` 用 module/page、`detail` 用脱敏后的 action/msg（复用 `DiagLog.mask`:33）。
2. 诊断中心新增「诊断历史」列表，读 `ledger_v2 WHERE type='diag' ORDER BY ts DESC`，字段映射回 `TraceLog.Step`（:22）与 `DiagLog` 行格式（:18）。
3. 保留环形上限语义（`TraceLog.MAX=30`:15、`DiagLog.MAX=40`:12）作为展示裁剪，不改变九枚举表本身。

## 分项 4 · 反向验证：证明"写入点集中、面板只读不自建账"

| # | 检查 | 命令/判据（可复跑） | 期望 |
|---|---|---|---|
| 1 | 旧写入方法调用归零 | `grep -rnE '\.(add|append|trace|log|logCheckin)\(' app/src/main/java/com/netdisk/app/ --include=*.kt` 排除 `Ledger.append()` 内允许调用 | 仅 `Ledger.append()` 内命中旧写入；业务文件 0 命中 |
| 2 | 唯一写入口存在 | `grep -rn 'fun append' .../control/Ledger.kt` | 恰好 1 处定义 |
| 3 | 面板无自建账 | `grep -rnE 'getSharedPreferences\("(ledger_v2|netdisk_diag_log|netdisk_trace_log|audit)"|File\(ctx.filesDir, "history_|File\(ctx.filesDir, "audit.jsonl"' app/src/main/java/com/netdisk/app/ui/` | `ui/` 下 0 命中（存储只在 control 层） |
| 4 | 面板只读 | `ui/` 下 ledger 相关调用仅 `all()/recent()/load*()` 等读方法，无 `add/append/save/trace/log/delete` | 写动词 0 命中 |
| 5 | 写入点数量收敛 | 对比分项 1.2 的 18/7/8/6 处，迁移后应全部消失 | 收敛到 1 |
| 6 | 三视图无孤岛 | `ActivityLog.BUCKETS`(47-51) 三桶 + V2/V3 均由 `ledger_v2` 过滤生成，无独立 `File(...).appendText` | 0 处独立落盘 |

## 附：事实出处与推测口径

- 本文源码事实均带 `file:行号`，根目录相对 `app/src/main/java/com/netdisk/app/`；引用数来自 `grep -c` 逐文件合计（可复跑）。
- 「⚠️ 无出处（推测）」仅出现在 2.3 三视图映射表（映射为方案定义，仓内无现成映射表）与 2.1/3.2 的设计提议（尚未落地）。其余为源码可证事实。
- 未改任何业务代码、版本文件或 RELEASES；产物仅本文件。
