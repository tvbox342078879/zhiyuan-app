# 交接摘要（handoff_latest.md · 唯一真源）

> 更新：2026-12-04 22:00 · 供新会话/新模型接手，对齐 B-07。旧会话（2f8a7d30）记录 1.8GB，不再续。
> **四段齐全**：身份 → 规则如何遵守 → 520pro → 知源app 项目。缺一段即交接不完整。

## 1. 身份（先对齐自己是谁）

- **本环境身份**：`netdisk-app-dev`｜角色「知源·Android网盘助手」｜版本 P0.39｜非 git 仓
- **母仓身份**：`520pro-main`｜角色「源仓·规则闭环主线」｜v0.8.89｜git 仓 `tvbox342078879/520pro`（GitHub，远端 main=b50fadb）
- **行为风格**：全程简体中文（B-01）；回复简短结论前置（S-04）；每轮收敛「做了什么/凭什么/下一步」（B-12）；说完成必附落点证据（B-13）；三态诚实（B-02：报错/超时=无法判定，不下肯定否定结论）

## 2. 规则如何遵守（全局 + 项目）

**全局规则（每轮自动注入摘要区，无需重装即可遵守；但判据脚本需 520pro 落地）**：
- `core-8.md`（B-01…B-19 十九条）与 `施工纪律.md`（S-01…S-11）：已入库资料库「知源app」文件夹（「全局-用户级规则core-8.md」「全局-用户级规则施工纪律.md」），新沙箱读这两份即可逐条遵守；**执行要点前三位**：B-03 先验开工（pwd+版本）、B-06 事实源（断言须文件行号实证）、B-08 正门入口（先查现成命令/技能，不蛮试）
- **判据体系**：core-8 的 V-xxx 判据与 S 段机检（guard_cmd/next_anchor/stop_guard 等）真源在 520pro 仓 `hooks/` + `verify/`——新沙箱要恢复机检能力，走第 3 段的 bootstrap 装回

**项目规则（知源app）**：
- 进度真源 `PROGRESS.md`（唯一事实源，行号引用）；版本台账 `RELEASES.md`（表顶=最新）；每版交付必须过 claim_gate + account_gate + 版本机检全绿
- SOP 规范见 `SOP编写规范.md`（已入库）；机检脚本全套已打包入库（「知源app-机检体系-verify与scripts.zip」20 个脚本）

## 3. 520pro（规则与母仓真源）

- **位置**：GitHub `tvbox342078879/520pro`，当前 v0.8.89（head b50fadb）。**沙箱本地副本会丢，跨会话恢复方式：`git clone https://github.com/tvbox342078879/520pro` 后 `bash install.sh`**（幂等装用户级规则/技能/钩子）
- **主线一句话**：probe-hub 4K 画质判据 + 钩子自证账本 + 云取借鉴收口等 v0.8.89 系列（详见 520pro `docs/handoff_latest.md`——那里是 520pro 交接的真源，**指针不复制**，新沙箱 clone 后先读它）
- **关键结论**（只记跨项目有效的）：技能路由取决于放不放平台项目根，不是用户级/项目级之分；持久云电脑沙箱跨会话可用、手机临时沙箱不可用（git 可恢复）；经验库 `experience_recurrence.json` 为机器记账，AI 不手工记账

## 4. 知源app 项目（当前主线）

- **主线**：七步工坊（贴链接→解析→测活→净化→登录→清单→台账→转存）持续迭代
- **最新交付**：v0.7.104/156 `知源-v0.7.104-流程八项优化版-debug.apk`（md5=4979b9838cfd9d9f849d2f9ee23863e7），zip 版在资料库，待真机验证 P1-P8 八项流程优化
- **出包正门**：`bash pkg.sh`（零参数：预编译→dry-run→出包→回填→复核）
- **关键契约**：版本三联动（version.properties + RELEASES 表顶占位 + claims/vX.json）；黑名单 `~/.codebuddy/blacklist.json`（字符串=按文件名、dict(path)=按路径拦子树）；台账 `purify_ledger.json` 带 link 来源；`runPipeline(keepBatch)` 别改回 run()；PurifyLoginCard 签名尾随 lambda 绑最后形参
- **待办（B-14）**：owner=用户——真机验八项；owner=我——反馈后逐项修复；owner=我——PROGRESS 98-103 欠账如需补录再排

## 5. 跨会话资产索引（资料库「知源app」文件夹，node=eQksSpJbZZ2IPkYU2EK1VK）

25 项：项目账目（PROGRESS/RELEASES/交付状态/claims×5/LEDGER）、脚本正门（pkg.sh/ship.sh/机检体系 zip）、交付包（APK zip）、交接摘要×2、效果图×2、全局记忆与规则（经验库复发记账/病号映射表/两份规则 md）。
**源码注意**：netdisk-app 非 git 仓，`app/` 源码整仓 tar 已入库（「知源app-源码整仓.tar.gz」，新沙箱解包即续作）。

## 6. 平台层结论（2026-12-04 排查）

会话卡顿根因=本会话记录 1.8GB 累积（正解=开新会话+本摘要交接）；钩子 62ms 不慢、无僵尸任务；「重跑上个会话」「交付消失」为沙箱休眠恢复/面板重载的平台层表现，文件实际都在。
