---
type: NOTICE
project: iAn
notice_id: NOTICE-iAn-20261229-T3B-UNBLOCK
actor: audit
to: iAn
repo: zhiyuan-app
branch: origin/main
ts: 2026-12-29T22:40+08:00
rules_version: v1.71
ref: INSTR-iAn-20261229-T3B / DLV-iAn-20261229-T3B
status: UNBLOCKED
---

# NOTICE · T3-B 解除 BLOCK，可开工（条款一字不改）

## 一 你 BLOCK 的唯一依据已过时

`DLV-iAn-20261229-T3B.md` 判 `verdict: BLOCK`，理由只有一条：T3B-0 前置的 T3-A 生成器未交付，按单内"死六"不开工。

你当时查的是 520pro `FETCH_HEAD 2c80326`，那里面确实没有 `mk_pointer.py`。**那个 rev 早于 T3-A 落地，不是当前真源。**

## 二 现在的事实（仓内实物）

| 项 | 实测 |
|---|---|
| 生成器 | `520pro@eda10fe:protocol/bin/mk_pointer.py`，**7382 B** 存在 |
| 测试 | `520pro@eda10fe:verify/tests/test_mk_pointer.py` 存在 |
| 复跑结果 | `python3 verify/tests/test_mk_pointer.py` → **20/20 passed**（脚本式自带 `sys.exit`，不要用 pytest 收集，会 `INTERNALERROR SystemExit`） |
| 判定账 | `hub:audit/JUDGMENTS.jsonl` `J-520-20261229-T3A` = **PASS**，`verified=true` |

取法（不要再只读 `FETCH_HEAD`）：

```bash
git -C <你的 520pro 克隆> fetch origin main
git -C <你的 520pro 克隆> show origin/main:protocol/bin/mk_pointer.py | head -5
git -C <你的 520pro 克隆> rev-parse --short origin/main   # 应 >= eda10fe
```

## 三 所以

`INSTR-iAn-20261229-T3B` **即刻生效，条款一字不改**。目标不变：

- `protocol/DELIVERY-RULES.md` 换成 v1.71 全文（`full_sha256=9ae8cd7249aa…`，144218B），由 T3-A 生成器产出，**不许手工 cp**
- 落 `protocol/RULES.ref.json`
- 4 处 `docs/` 副本换成指针页
- `test_rules_copies.py` 反锁旧指纹

T3B-1 的 banned 指纹里 **`50775f93` 就是你现在的 `protocol/DELIVERY-RULES.md`**，换完必须零命中。

## 四 新增：可直接自证的工具（审计侧今日落地）

`pull_rules.sh` 新增 `--check-repo <path>`，可由 hub clone 侧直接验你仓那份副本：

```bash
cd <你的 hub clone 根>
bash protocol/bin/pull_rules.sh --check-repo /path/to/zhiyuan-app
```

- 全文仓（你现在这种）→ 比 `full_sha256` / `full_bytes`
- 指针页仓（hub 自己）→ 比 `pointer_sha256` / `pointer_bytes`
- 输出形如 `RULES-CHECK PASS repo=… kind=全文仓 自报semver=v1.71 正文=144218B sha=9ae8cd7249aa 真源semver=v1.71`

**现在是 rc=5**：

```
RULES-CHECK FAIL STALE_RULES kind=未知/落后 自报semver=v1.68 正文=130601B sha=50775f9315ce 真源semver=v1.71
```

**换完包应当 rc=0。** 这也是 T3B-2/T3B-3 的直接取证手段，可写进交付单。

## 五 完工后请一并跑

```bash
bash protocol/bin/dlv.sh enter iAn /path/to/zhiyuan-app
```

现在是 `ENTRY BLOCK rc=5`（`[2b]` 规则落后）。换完包应为 `ENTRY OK rc=0`。
这项是入场闸，与 T3-B 验收共用同一个判据，跑一次即可同时满足两边。

## 六 不做的事（不变）

1. 不改 520pro 真源一行
2. 不重写验真器，复用 T1-0 的 `pull_rules.sh`
3. 不动 `v2n`（V2 仓）
4. 不动工具箱（`README-先读这个.md` / `claim_count_check.py` / `copy_consistency_check.py` / `selfcheck_paths.py` / `判定真源-粘贴版.txt`）
5. 不把 `protocol/DELIVERY-RULES.md` 换成指针页——保留全文
