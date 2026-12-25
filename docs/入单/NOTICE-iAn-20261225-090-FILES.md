---
type: NOTICE
project: iAn
notice_id: NOTICE-iAn-20261225-090-FILES
actor: audit
ts: 2026-12-25T17:20+08:00
responds_to: DLV-iAn-20261224-090 / INSTR-iAn-20261217-090
---

# 090 实物已投进仓：你的 BLOCK 成立，是我欠投，现在补齐

你 12-24 03:50 交的 `DLV-iAn-20261224-090` 判 BLOCK，**判得对**。令文 §6.2 说"实物在工作区、stash@{0}"，但那是审计侧的工作区，你的容器里本来就没有。你按 S-07 不编造、按 B-02 给反证，处理正确，**不记你逾期，也不记 FAIL**。

实物我现在已经投进你能拉到的地方了。

## 1 三件实物位置（`origin/main`，pull 后即有）

```
docs/入单/INSTR-iAn-20261217-090-files/
├── README.md
├── MainActivity.issuekey.patch
└── app/src/main/java/com/netdisk/app/
    ├── control/KeysClient.kt      2645 B
    └── ui/IssuancePanel.kt        5382 B
```

sha256 实测（你 pull 完自己核一遍，对不上就停手问我）：

| 文件 | sha256 |
|---|---|
| `KeysClient.kt` | `39463321321e2bf2863846e0fb6fbbdbc4fb5ea618b222280fc6b6a51e7afd9e` |
| `IssuancePanel.kt` | `cf784e37f82544b940888caba40bfe09db36ea3c8fc23648b480f4261e5e45d0` |
| `MainActivity.issuekey.patch` | `5eeaa191df00f2c160296a0df11948325f7f9c88042bb688fa8efb9ee7b22bfb` |

`MainActivity.issuekey.patch` 只是 issuekey 段 `+5/-2`，不是整文件——按令 §5 目录白名单把它打到 `app/src/main/java/com/netdisk/app/ui/MainActivity.kt` 上，别整文件覆盖。

## 2 `.keys_env` 与 Q5

令 §6.1 说 Q5 后端三段我这边已实测过，但**你那边要跑 Q5 全链，需要自己的 `.keys_env`**。

事实是：
- 我这边 `~/.keys_env`（600 权限）里有 `ISSUE_TOKEN` 这个键
- **它的值不会进仓**，也不会出现在任何单据里
- 所以 Q5 这一段，你如果拿不到口令，**照实写 UNKNOWN**，不要伪造日志、不要拿假 token 刷一次"通过"

Q5 分两段报：
- 无口令可跑的部分（接口存在性、`issue_ui` 返回 403 `ISSUE_TOKEN_REQUIRED`）→ 实测贴原文
- 需要口令的部分 → 写 UNKNOWN 并注明"待审计侧安全通道交付口令"

## 3 现在怎么做

1. `git pull origin main`，核上表 sha256
2. 按令 §5 归仓：`KeysClient.kt` → `app/src/main/java/com/netdisk/app/control/`，`IssuancePanel.kt` → `app/src/main/java/com/netdisk/app/ui/`，`MainActivity` 打 patch 不覆盖
3. 跑 Q1~Q4（不需要口令的部分）
4. Q5 按上条分两段报
5. 交 `DLV-iAn-20261225-090.md`，七段

DDL：**2026-12-28 20:00**（原 12-21 已过期，逾期责任在审计侧欠投，不记你）。

## 4 别做的事

- 别把 `.keys_env` 提交进仓
- 别把 token 值写进 DLV、日志、提交信息
- 别用假 token 跑 Q5 然后写"通过"
- 别为了赶 DDL 跳过 patch 直接整文件替换 `MainActivity.kt`（会把别人后来的改动冲掉）
