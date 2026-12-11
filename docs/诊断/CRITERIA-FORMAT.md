# CRITERIA 字段约定（B0-3 · 唯一版）

> 适用于 `verify/criteria/*.json`（M0 十二条判据，以及后续各批新增判据）。
> 机检：`python3 docs/判定/criteria_map_check.py`（每条 `bad_code` 必须命中 D 码表、无孤儿、无重号）。

## 一 七字段（缺一个字段即判据无效）

| 字段 | 类型 | 含义 | 约束 |
|---|---|---|---|
| `id` | string | 判据编号 | 全表不重复；例 `MUS-1` |
| `bad_code` | string | 失败归因的 D 号 | 必须在 `D-码表.md` 命中；一条只挂一个 |
| `severity` | string | 严重度 | **只许三档**：`red` / `yellow` / `blue` |
| `positive` | object | 正例（应通过） | 含 `cmd` 或 `fixture` 之一 |
| `negative` | object | 反例（应判红） | 必须有；没有反例的判据不许入表 |
| `evidence` | string | 证据形态 | `events` / `ledger` / `stdout` 之一 |
| `owner` | string | 归属批次 | 例 `B2` |

## 二 severity 三档

| 档 | 含义 | 处置 |
|---|---|---|
| `red` | 功能不可用或数据错 | 必须修，判据红则批次不能结 |
| `yellow` | 可降级、可提示 | 允许 COND-PASS，但要在台账留条目 |
| `blue` | 观测量不足/无法判定 | 只记录，不阻塞 |

## 三 硬规则

1. **反例必须有**：一条判据只写正例 = 没写判据（先红后绿的载体）。
2. **不许「文本 contains」冒充行为判据**（R-2 老毛病）：判据要跑出可判真假的结构化输出。
3. **一条判据一个 D 号**：要归两个因，就拆两条。
4. **改判据 = 改口径**：改后 sha 与冻结值不同，按 v3.1「五造假信号」第 2 条处理。

## 四 样例

```json
{
  "id": "MUS-2",
  "bad_code": "D-302",
  "severity": "red",
  "positive": { "cmd": "judge.py --case url_link_pass" },
  "negative": { "fixture": "fixtures/url_link_no_reason.jsonl" },
  "evidence": "events",
  "owner": "B2"
}
```
