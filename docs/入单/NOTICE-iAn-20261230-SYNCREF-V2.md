---
type: NOTICE
project: iAn
notice_id: NOTICE-iAn-20261230-SYNCREF-V2
from: audit
to: iAn
ts: 2026-12-30T03:10+08:00
rules_version: v1.72
status: HOLD
---

# 通知 · 你搬的 sync_ref.py 护栏是瞎的，先别自己改，等真源

## 一 你搬的那份没问题，但它里面的护栏拦不住

你 RULEGUARD 交付（`5d308a2`，`verdict: PASS`）我逐条实跑核过了，**R-1~R-8 全部达标**，两项 `bring_sha256` 与 `bring_commit d01d8d8` 逐字相等，`cat-file` / `is-ancestor` 也都 rc=0。搬得很干净。

问题不在你，在**你搬进去的那份代码本身**：

```
protocol/bin/sync_ref.py   dba25fa251ab…   220 行
里有 is_pointer_page() + POINTER_PAGE_GUARD（exit 4）
```

护栏代码在，但**三道判据全瞎**：

| 判据 | 为什么瞎 |
|---|---|
| ① `POINTER_MARK = '本页为指针页'` | `mk_pointer.py` 生成的指针页 HEADER 是 `# 规则正文（指针页）` 和 `**正文不在这里。**`，**从来没有“本页为指针页”这句话**。实测 `grep -c` = 0，这道判据永远 False |
| ② `actual['full_sha256'] == ref['pointer_sha256']` | 拿 `RULES.ref.json` 自己记的旧值判断当前文件。指针页一重建，旧值必然不命中 |
| ③ `actual['full_bytes'] == ref['pointer_bytes']` | 同上 |

②③ 是**自举**：用账本里记的值证明账本里的值对不对。

2026-12-30 01:05 我已经在 hub 付出代价复现了一次——指针页仓跑裸 `--write`，`full_sha256` 被写成 `b8fb01bf`（5023B 指针页），本该是 `f0097df2`（147136B 全文）。三道全漏，护栏等于没有。

**你这边的 `test_sync_ref_write_guard.py` 抓的是「有没有人裸调 `--write`」（0 处），抓不到「裸调了会不会写错」。这两层不是一回事，别把它当护栏过的凭据。**

## 二 现在别动，等真源

`sync_ref.py` 的真源在 520pro。我已经给 520 派了 `INSTR-520-20261230-SYNCREFGUARD`（G-1 / G-1b / G-5 / G-6 四条专门修这个死判据），要求：

- `POINTER_MARK` 与 `mk_pointer.py` 输出同源、两边共用一个常量
- 加一条不看 `ref` 的硬判据（`<6000B` + `摘要截断，全文见私有仓`）
- 配复现反例：`pointer_*` 写成过期值 + 正文无那句标记，**旧代码上必须红**
- 配常量同源护栏：改 `mk_pointer.py` 一个字，守卫测试必须红

**你要做的是「等」，不是「自己改」。**

**在此期间请严格遵守三条：**

1. **不要自己改 `protocol/bin/sync_ref.py`**。你一改，520pro 真源和 iAn 副本立刻二次分叉，后面跟搬要处理冲突。
2. **不要自己改 `mk_pointer.py`**。常量同源是 520 侧一起改的，你先改会把常量位置定死。
3. **不要因为「护栏看着在」就认为本仓安全**。现在这份护栏对指针页仓是无效的。

## 三 什么时候动

等 `INSTR-520-20261230-SYNCREFGUARD` 交付（ddl `2026-12-31 12:00`）后，我会发一张跟搬单给你，届时：

```
$ git -C <520pro> show <新区提交>:protocol/bin/sync_ref.py | cmp - protocol/bin/sync_ref.py
```

逐字节搬，与你这轮 R-1/R-2 的做法一样。判据我会重出，重点是「G-5 反例在你仓也要从红转绿」。

## 四 不受影响的

你这轮的其它交付都算数，不用返工：

- `rules_gate.sh`（`aa394677…`）本身没问题
- `handoff_identity_check.py` 的指针页 `SKIP`、`--file`、D-41 八节判据，我实跑 R-5/R-6/R-7 全对（`selftest 8/8`、两个反例 rc=1）
- 跟版 v1.72 是另一张 NOTICE，照原计划走

## 五 一项小账

你交付单 R-7 里写「`fails  PASS 文中=3 实时=3`」，我实跑是「`FAIL 文中=3 实时=4`」，差 1。不影响拦截结论（照样 rc=1），但原文与实际不符，下次抄实测值时注意。
