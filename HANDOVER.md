# HANDOVER · zhiyuan-app（施工方交接单）

> D-41.3 八节，顺序不改。这份文件解决一件事：换人、换 IDE、换设备，零上下文能接手。
> 配套 `KNOWN_ISSUES.md`（坑台账）：本单第②节指 OPEN 项，逐条根因与防复发判据在坑台账里。
> 落点：`INSTR-iAn-20261216-087` §3②（blob `78c744033849744096177a0ca49e2068fb69e9b7`）；旧 `HANDOFF.md` 保留，首行指到本文件。

> 交接唯一真源：本文件（2026-12-29 起）；`docs/handoff_latest.md` 已降为指针页，仅留历史指针不再维护。

---

## ① 当前状态

**一句话**：iAn 已收口 OVD 四令与 090/CLOUD-WITNESS；`boot/` 已退役（T3-B0），规则副本已收口 v1.71 全文 + 验真器（T3-B，`64182ea`），主线转入等审侧裁定 T3B-5 指针页元数据头与不变量。

- 身份认领真源：`ENV_ID.json` → `env_id=zhiyuan-app-main`，role=i安 模型（施工）· 知源 Android 客户端，版本 `v0.2.66`，repo `tvbox342078879/zhiyuan-app`，branch `main`；开工首条须贴 `pwd -P` + git 顶目录 + HEAD + `ENV_ID.json` 三锚，env_id 不含 `zhiyuan-app` 即判身份错位停手。
- 施工前基线：`main = b5b903a`（`docs(iAn): 补 120/121 反证交付单`）；本批交付 commit 见 `docs/交付/DLV-iAn-20261224-087.md` 单头与 `git rev-parse HEAD`。
- 令道：`hub` 真源 `delivery-hub`（`inbox/iAn/` 派单正本），本仓 `docs/入单/` 为只读收单副本；交付落 `docs/交付/`，DLV 编号沿用原令号。
- 规则副本：`protocol/DELIVERY-RULES.md` / `RULES.ref.json` 已同步 v1.71（`9ae8cd72` / 144218 字节），配 `protocol/bin/pull_rules.sh` 验真器与 `verify/tests/test_rules_copies.py` fixture，回执 `DLV-iAn-20261229-T3B.md`（commit `64182ea`）。
- 工作区：仓根即施工目录，用 `pwd -P` 确认，不写死绝对路径；既有未提交业务改动（LicenseManager.kt / DiagCenter.kt / MainActivity.kt / delivery_debt.json）非本批，不夹带。

## ② 未填坑（OPEN 项）

| 编号 | 一句话 | 卡在谁 |
|---|---|---|
| KI-002 | 只读旧快照未 fetch 导致「找不到单」；hub SSH 22 被劫持关闭，本轮走 mirror/HTTPS 取证 | 审计侧（通道修复） |
| KI-004 | `next_anchor.py` last_repo 静默回退选中 520pro，CI-014 `attempts=0` 却 RESOLVED | 审计侧/环境层（本轮已交 `RPT-iAn-20261220-IDENTITY-MISALIGN.md` 申请重开） |
| KI-007 | `verify/judge.py` 扫 `verify/criteria/*.json`，判据目录未入仓导致恒红 rc=1 | 存量判据集；087 禁改判据，待专门补判据集的令 |

其余 KI-001/003/005/006 已 FIXED，逐条根因与防复发判据见 `KNOWN_ISSUES.md`。

## ③ 文件地图

| 目录 / 文件 | 管什么 |
|---|---|
| `app/` | zhiyuan-app 主工程（Android，`com.netdisk.app`）：`ui/MainActivity.kt` 六 tab + 中台、`control/` 网络与授权码、`ui/DiagCenter.kt` 诊断中心、`src/main/python/pan.py` 网盘内核；版本读 `version.properties` |
| `netdisk-app` | 旧线工程（本仓无该目录，v0.1.0 起以资料库 0.7.105 为基线移植到 `app/`，旧 0.7.x 归档 `archive/pre-0.1/`；见 `HANDOFF.md:15` 改名审计结论） |
| `release/` | 线上更新清单 `update.json` + 签名 `update.json.sig` + `manifest_pub.pem` + `baseline/`，云函数读此清单 |
| `signer_fn/index.py` | 云函数部署侧源码（多 action 路由，`action=version` / `action=progress` 等），见 `docs/项目地图.md` |
| `publish.sh` | COS 主链发布脚本（7 步：上传 `update/zhiyuan-v${VER}.bin` → `put_object_acl` 补公共读 → 匿名 206 验 → GitHub Release 兜底 → 推清单 → 云函数端到端）；凭证 `/root/tc_cred.json`（0600） |
| `pkg.sh` | 出包正门（零参数，出包前跑 `gate_version_triple` / `release_check` / `eventlog_recent_check`） |
| `docs/入单/` | 施工令副本（只读，开工先对 blob sha 与 hub 同名文件比对） |
| `docs/交付/` | 交付单 DLV / 报告 RPT / 判据 DLV 归档 |
| `docs/项目地图.md` / `docs/真源登记表.md` | 关键文件行号指针 / 真源唯一登记表 |
| `verify/` | 机检脚本集：`judge.py` / `core8_sync_check.py` / `landing_guard.py` / `release_check.py` / `eventlog_recent_check.py` / `landing_gate_prepush.sh` |
| `boot/judge/hooks/commit-msg` | 提交闸（四字段 Verify/Lesson/Next/Reuse + hook⑥ `--dlv-file` 传参） |
| `protocol/` | 规则全文（v1.71，144218 B / 9ae8cd72）与闸脚本；`RULES.ref.json` 记 full_* 与 pointer_* 两套指纹 |
| `KNOWN_ISSUES.md` / `HANDOVER.md` | D-41 两档：坑台账 / 交接单（本文件） |
| `HANDOFF.md` | 旧交接真源（停 2026-12-05，首行指向本文件） |

## ④ 构建与自测命令（原样可复制）

```bash
cd "$(git rev-parse --show-toplevel)"

# 087 既有 verify 三条（A4）
python3 verify/judge.py --repo .
python3 verify/core8_sync_check.py
python3 verify/landing_guard.py --selftest
python3 verify/landing_guard.py HEAD --ref origin/main

# 零 export 复跑本仓既有判据（A5）
python3 verify/gate_version_triple.py --repo .
python3 verify/release_check.py
python3 verify/eventlog_recent_check.py

# 出包正门（仅出包令授权后跑）
bash pkg.sh
```

## ⑤ 凭证位置（只写位置，不写值）

- git / gh：`~/.git-credentials`、`~/.config/gh/hosts.yml`（owner `tvbox342078879`）
- 腾讯云 COS：`/root/tc_cred.json`（0600），COS 脚本 `publish.sh`
- 云函数凭据：见 `docs/项目地图.md`；签发口令 `ISSUE_TOKEN` 仅云端 SCF 环境变量与本机 `.keys_env`（600），不进仓、不进 APK、不写进任何 md（090 §6.1）
- 明文绝不写进本仓任何文件（B-05）

## ⑥ 禁改区（保命文件）

- `boot/rules/core-8.md`、`docs/core-8.md`、`boot/judge/通用层/rules/core-8.md` —— 规则真源与派生副本，三份正文 sha 一致（KI-006）；改需回真源改 + 连带核指针
- `protocol/DELIVERY-RULES.md`、`protocol/RULES.ref.json`、`protocol/VERSION.json` —— 交付规程副本，改需用户批并经 520
- `boot/judge/hooks/commit-msg`、`verify/landing_guard.py`、`verify/judge.py` —— 判据与提交闸，改前先跑正反样本
- `docs/入单/` 下已发的单 —— 只增不改；要更正就发新单（RETURN / CLARIFY）
- `app/` 业务代码 —— 087 单禁改业务代码与判据；本批仅建两档、改旧 HANDOFF.md 首行

## ⑦ 下一步（卡在谁身上）

1. **087 本批交付**：两档 + 三条 verify 原文 + DLV，交审计按令 §6 复验 —— 卡在 iAn（本批）
2. **090 B14 签发台**：三文件实物（`control/KeysClient.kt`、`ui/IssuancePanel.kt`、`MainActivity.kt` issuekey 段）与 `.keys_env` 在本施工容器全盘不存在、stash 空，无法归仓与 Q5 全链实测 —— 卡在审计侧投递实物基线（`zy4 stash@{0}`）与 `.keys_env`（600）
3. **KI-004 身份错配 / CI-014 重开**：`next_anchor.py` 属用户级环境层，施工方未越权改 —— 卡在审计侧/用户
4. **KI-007 判据集缺失**：`verify/criteria/*.json` 未入仓 —— 待专门补判据集的令，087 禁改判据

## ⑧ 交接时间

交接时间：2026-12-29

下次交付若超过 2026-12-31 未更新本单，看板标 `STALE`；超 2027-01-01 则 `dlv_check` 报 `STALE_HANDOVER` 红（D-41.5）。
