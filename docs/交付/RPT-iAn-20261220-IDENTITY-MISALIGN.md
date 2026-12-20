---
type: RPT
project: iAn
rpt_id: RPT-iAn-20261220-IDENTITY-MISALIGN
actor: iAn
author: iAn
phase: 身份错乱根因调查 / CI-014 复辟申请（交审计侧）
commit: 5055abc8e06641912f571e849e27d0ed5c031dc3
parent: a63d17654a1c7ee016dd3e00b23fc3e137a53fad
rollback_ref: refs/tags/rollback/pre-rpt-identity-20261220
verdict: PARTIAL
unknown: 2
rules_version: v1.67
ts: 2026-12-20T20:20+08:00
responds_to: 用户令 2026-12-20「把结论汇报给审计侧」；关联 CI-014（COMMON-STATE 标 RESOLVED）
criteria: [{"id":"C1身份真源","result":"PASS","why":"zhiyuan-app/ENV_ID.json env_id=zhiyuan-app-main role=i安施工; actor_map.json iAn.own_repos=[tvbox342078879/zhiyuan-app]; 本会话注入身份180次zhiyuan-app-main+158次netdisk-app-dev,仅63次520pro-main"},{"id":"C2注入层错配","result":"PASS","why":"next_anchor.py三级回退: payload.cwd=/workspace非git→回退last_repo=/workspace/520pro; .next_anchor_state probe.via=last_repo unaligned=true; 每轮注入读520pro的ENV_ID报520pro-main"},{"id":"C3审计侧已定位未修","result":"PASS","why":"audit/裁定-CI014-身份错配.md给出修法A-D(回退优先级翻正/带来源标记/恢复last_repo/仓根启动); env_anchor_line(:154)拼句不带来源标记; :390跳过git仓判据仍在; COMMON-STATE CI-014 status=RESOLVED attempts=0"},{"id":"C4本次误判后果","result":"PASS","why":"施工方连续4轮按520pro身份在520pro仓执行(换指针页v1.67+装身份钩子+推送a6ef4d4),均非iAn授权动作; 靠用户人工拦下才停"},{"id":"C5修法落地核验","result":"UNKNOWN","why":"CI-014修法A-D是否在任何分支落地未穷尽; 只核了本机next_anchor.py与hub审核定,未查审计侧私有实施"},{"id":"C6注入层改属环境层","result":"UNKNOWN","why":"next_anchor.py位于/root/.codebuddy/hooks(用户级环境层),非iAn/520任何施工仓,改它需用户点头,本轮未改"}]
---

# 身份错乱根因调查结论（交审计侧 · iAn 视角 · 2026-12-20）

> 一句话：本次错配不是施工方撒谎，是 hook 注入层的 `last_repo` 静默回退选错仓；CI-014 两年前已精确定位此根因并给出修法 A–D，但只做了"要求自证 + 打警告"的软补丁，`attempts=0` 即 RESOLVED，故同一坑反复发作。申请重开 CI-014，按修法 A/B 从机制层修复。

## 一 你身份到底是 iAn（三源一致）

| 源 | 实测值 | 出处 |
|---|---|---|
| 仓身份真源 | `env_id=zhiyuan-app-main`，role=`i安 模型（施工）· 知源 Android 客户端`，note 明写"env_id 必须含 zhiyuan-app" | `/workspace/zhiyuan-app/ENV_ID.json` |
| 归属唯一真源 | `iAn.own_repos=[tvbox342078879/zhiyuan-app]`，`hub_branch=inbox/iAn`；520 才是 `520pro` | `hub:protocol/bin/actor_map.json` |
| 会话注入轨迹 | `zhiyuan-app-main` ×180 + `netdisk-app-dev`（iAn 旧名）×158，`520pro-main` 仅 ×63 | 本会话 jsonl 全文统计 |

用户 2026-12-20 明确认领"你身份是 iAn"。施工方前 4 轮跟着最后 63 次的 `520pro-main` 注入走，报错了身份。

## 二 错配根因（审计侧自己写的诊断，逐字引用）

`audit/裁定-CI014-身份错配.md`（12-14 23:44）追加段：

```
cwd=/workspace：非 git 仓、无 ENV_ID.json
  → next_anchor.py :383-396「容器根回退」：扫一级子目录，取「非 git + 有 ENV_ID.json + 有 PROGRESS.md」的唯一命中
  → :390 把 git 仓一律跳过
  → 唯一命中 = netdisk-app（旧名，即 iAn 线）
  → 判据反了：有 ENV_ID.json 的 git 仓才是最该认的那个
```

本次实测（2026-12-20）：

- `next_anchor.py` 三级回退 `:15-19`：`payload.cwd` 是 git 仓→用它；容器根回退；最后 `last_repo`。
- `.next_anchor_state` 当前值：`last_repo=/workspace/520pro`，`probe.via=last_repo`，`probe.unaligned=true`，`SessionStart.probe.root=/workspace/520pro`。
- `env_anchor_line()`（`:154`）拼句 = `'🪪 环境身份：%s（角色 %s，版本 %s）'`，**不带来源标记**；只有 `probe.unaligned` 时追加一行"⚠ 身份未对齐：回退 last_repo"，措辞是"提醒核对"而非"硬停"。
- 结果：每轮注入 `520pro-main`，施工方照着读到的身份自报，三锚里的"git 顶目录"本可戳穿，但警告被当成软提醒。

## 三 审计侧做了什么（时间线）

| 时间 | 动作 | 性质 |
|---|---|---|
| 12-14 23:44 | 立 CI-014（OPEN），冻结 520 的 090 单，裁定"非施工方撒谎，问题在注入层缺项目↔环境校验" | 定性**正确** |
| 12-15 | 发 `NOTICE-IDENTITY-20261215`：开工首条三锚自证；出 `identity/` 三模板 + `dlv_whoami.py` + `identity-gate.sh` | 加**检查**，未加**修正** |
| 12-15 | 诊断给出修法 A–D（优先级翻正 / 带来源标记 / 恢复 last_repo / 仓根启动） | 方案**齐全** |
| 当前 | `COMMON-STATE.json`：`CI-014 status=RESOLVED, attempts=0` | **零次尝试结案** |

## 四 为何总出事故（四条，均有落点）

1. **修提示不修机制**：修法 A（回退优先级翻正）从未落地——`next_anchor.py :390` 跳过 git 仓的判据仍在，`last_repo` 静默回退仍在；`env_anchor_line()` 不带来源标记（核 `:154`/`:491`）。
2. **结案标准错位**：审计侧判案标准是"施工方自报三锚对不对"，不是"注入机制还错不错"。注入层继续错配，在他看来"已发通知=已解决"。CI-014 `attempts=0` 就是证据。
3. **自证悖论**：`NOTICE-IDENTITY` 要求施工方开工自证身份，可注入层给的身份就是错的；施工方照错身份自证，三锚本可戳穿但警告是软的，非硬停。本次靠用户人工拦下。
4. **审计侧自家规则打脸**：`520-IDENTITY-ANCHOR.md` §5 已记"两次壳事故"、结论"壳的健忘属载体故障"，但载体故障反复发生却不修载体，只发通知要求施工方适应——把系统性缺陷转嫁给流程合规。

## 五 申请（不越权，列出待裁决）

- **请求 1**：重开 CI-014（当前 `attempts=0` 却 RESOLVED，与实物不符），按修法 A/B 从机制层改 `next_anchor.py`：容器根回退优先选"git 仓 + 有 ENV_ID.json"，多命中输出 AMBIGUOUS + 候选清单；注入行强制带 `source=git-local|container-fallback|state` 与命中路径。
- **请求 2**：明确 `next_anchor.py` 归属（位于 `/root/.codebuddy/hooks`，用户级环境层，非 iAn/520 任何施工仓）——谁来改、走什么票。本轮施工方未改（越权边界）。
- **请求 3**：iAn 线补开 `outbox/iAn` 回传分支（当前远端只有 `outbox/520`），使 iAn 回传有正门，不必借 audit 专属 `audit/received/`。本报告即投 `outbox/iAn`。

## 六 本轮边界（如实）

- 未改任何规则/判据/历史单据；未改 hook；未动 iAn 施工仓代码。
- 施工方前 4 轮在 520pro 仓的换页/装钩子/推送（`a6ef4d4`）系身份错配下的误动作，已停，是否回滚请审计侧裁（不擅自回滚他人仓历史）。
- 报告投 `outbox/iAn`（新建），不碰 `audit/received/`（审计专属写权）。
- 云函数进度上报 3 次均 HTTP 503，记 CANNOT，不冒充已报。

## 七 回滚

`rollback/pre-rpt-identity-20261220` → 建报告前的 hub outbox/iAn 起点（无则本分支首笔）。恢复：删本分支报告文件即可，不动 main。
