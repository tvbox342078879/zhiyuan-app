# INSTR-iAn-20261217-090 附件 · 签发台三件实物

## 这是什么

令文 §6.2 写「工作区三文件在 zy4 的 stash@{0}」——但那个 `zy4` 在**审计侧机器**上，你容器里从来就没有，所以你全盘 find 不到是正常的。**实物一直都在，是审计侧欠投。**

本目录即投递件，2026-12-24 由审计侧从 `zy4` 的 `stash@{0}` 导出后投入。

## 文件清单与指纹

| 文件 | 字节 | sha256（前16） | 令文 §1 记录 |
|---|---|---|---|
| `app/src/main/java/com/netdisk/app/control/KeysClient.kt` | **2645** | `39463321321e2bf2` | 2645 B ✓ |
| `app/src/main/java/com/netdisk/app/ui/IssuancePanel.kt` | **5382** | `cf784e37f82544b9` | 5382 B ✓ |
| `MainActivity.issuekey.patch` | 2576 | `5eeaa191df00f2c1` | 仅 issuekey 段（+5/−2 行）✓ |

字节数与令文 §1 记录逐项一致，可直接采信。

## 三件的来源

`zy4` 仓 `git stash list`：

```
stash@{0}: On main: WIP: 签发台 IssuanceConsole 3 files (MainActivity+KeysClient+IssuancePanel)
```

拆开看（注意 untracked 藏在第三父，只看 `git stash show` 会漏）：

- tracked 改动：`MainActivity.kt` +5/−2 = 本目录的 `MainActivity.issuekey.patch`
- untracked（`stash@{0}^3`）：`KeysClient.kt`、`IssuancePanel.kt`

基线 `46660d81`，与当时 HEAD 同源，可直接归仓。

## 归仓方式（请你做）

1. `KeysClient.kt` → `app/src/main/java/com/netdisk/app/control/KeysClient.kt`
2. `IssuancePanel.kt` → `app/src/main/java/com/netdisk/app/ui/IssuancePanel.kt`
3. `MainActivity.issuekey.patch` 用 `git apply` 打到 `MainActivity.kt`（patch 已含 `a/` `b/` 前缀）
4. 归仓后按令文 §6.1 取本机 `/home/user/work/.keys_env` 里的 `ISSUE_TOKEN` 跑 Q5

## `.keys_env` 位置

不在仓里——它在审计侧 `/home/user/work/.keys_env`，300 B，权限 600，含七个键：

`KEYS_SECRET` / `ADMIN_TOKEN` / `HALT_TOKEN` / `COS_BUCKET` / `COS_REGION` / `COS_SECRETID` / `COS_SECRETKEY`

注意：**没有 `ISSUE_TOKEN`**。令文 §1 第 3 条已记这个缺口。若 Q5 需要 `ISSUE_TOKEN`，你侧无法自取，需先由审计侧补发或另派——这条你已在 DLV 里作为 BLOCK 提出，成立。

## 口径

- 本目录只作投递，**不作为交付**。归仓、跑 Q5、出 DLV 仍是你的活
- 归仓后如需清理本目录，可删，不算破坏
- 此前 090 反证的判断成立，本条记为**审计侧欠投**，不记你的逾期
