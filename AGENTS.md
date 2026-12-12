# zhiyuan-app 常驻指令（唯一开工入口）

> **本文件是本仓唯一开工入口**（INSTR-iAn-20261213-115 D1 收口）。新机/新模型不看任何别的文档，只读本文件即可走到收令。顺序写死：**收令 → 判据 → 交单**，三步不许跳、不许换门。其余自称「入口」的文件（README.md / docs/COLD_START.md）已降级为指针，只指回本文件。
>
> 身份：`zhiyuan-app-main`（与 `ENV_ID.json:env_id` 一致）；跨项目的 `netdisk-app-dev` 是 AppV2 串台身份，已作废，见 `INSTR-115 D1`。
>
> 授权边界：只加本节，不改用户级全局 rules、不改 `protocol/DELIVERY-RULES.md`（hub 真源，v1.60 已对齐）。

## 开工三步（收令 → 判据 → 交单）

```
1. 收令：git fetch origin main && git merge --ff-only origin/main，读 docs/入单/ 最新 INSTR-<本仓>-<日期>-<序号>.md
         （真源 hub inbox/iAn/；本地入单由审计侧 API 直投。STALE 时先同步，不下缺陷结论）
2. 判据：python3 verify/sync_guard.py --repo . --fetch → 必须 CLEAN 0/0 才动手
         （fresh-clone 先 bash boot/judge/install.sh；闸活自证 gate_liveness --repro）
3. 交单：回执落 docs/交付/，responds_to 指回令号；python3 <hub>/protocol/bin/dlv_check.py <单> → PASS
         再 git push origin HEAD:main（落点闸自动跑）。纯取证令不施工，只写回执。
```

以上三步为本仓唯一开工路径。查词（去查/看交付/核一下）只交证据不开新工，见下表；看板唤醒词另节，不属开工路径。

## 开工词与查词（D-32.7 · v1.17 · INSTR-019 补载）

| 词表 | 词 | 唯一首动作 | 禁止 | 判据 |
|---|---|---|---|---|
| **开工词** | `开工` `施工` `继续` `接着干` `开始` | 照本文件顶部「开工三步」走：`收令 → 判据 → 交单`（收令首命令 `git fetch origin main && git merge --ff-only origin/main`，读 `docs/入单/` 最新令；判据 `sync_guard --fetch` CLEAN 0/0；交单走 dlv_check + push）。旧 join.sh 首动作已废（INSTR-115 D1 收口，join.sh 属 hub 收令器非本仓入口） | 先"深度思考"、先读 hook 旧锚点、先复述旧待办、先建任务分工、先说"没有待办"；STALE 时下缺陷结论 → `STALE_CLAIM` | 首命令不是「收令」→ `ENTRY_SKIP`；读旧锚点当令 → `STALE_ANCHOR`；另建第二开工入口 → `ENTRY_FORK` |
| **查词** | `去查` `去看` `查一下` `看交付` `核一下` | 审计方去取产物、核验、出结论（RV）；本角色收到这类词只交证据，不开新工 | 收到查词就下施工单 | 收到查词却派工单 → `WRONG_ROLE` |

拉令失败顺序（不许跳步）：① `git rev-parse` fatal → 按 D-35 clone；② clone 后仍 fetch 失败 → 贴错误原文，最多重试 2 次；③ 两次都失败 → 写 `UNKNOWN` 并停，不许猜待办。

入口变更依据：INSTR-iAn-20261213-115 §D1 裁定本文件为唯一开工入口，写死「收令→判据→交单」。旧 join.sh（`INSTR-046 T1`）、旧「bootstrap.sh 拉令」（v1.17）首动作均已作废，不再作为开工门。收令真源为 hub `inbox/iAn/`，本地 `docs/入单/` 由审计侧 API 直投。规则版本 v1.60（DELIVERY-RULES.md 已对齐，见 D7 结案）。

## 看板唤醒词（D-32.7 / D-32.8 · v1.15 保持）

以下六词属**看板唤醒**（另一组，勿与上面开工词/查词混）：

用户或任一代理说出以下任一词，即命中：

`拉看板` / `查进度` / `看进度` / `进度咋样` / `开工看板` / `board`

**命中后第一动作只回一行，然后停：**

```
看板 https://4mpc1wx6etwzj.doubao.link/app/app_17knsdn6hb7 ｜ 生成 <最新生成时间> ｜ iAn 11/14
```

**明禁**：不反问要哪种看板、不贴六块全文、不解释思考过程、不把唤醒词当查业务库卡/项目卡（D-32.8）、不现场猜仓库路径反复试。

**只有用户明确要明细时**，才照抄这条绝对路径命令，不改路径：

```
python3 /workspace/delivery-hub/protocol/bin/board.py --hub /workspace/delivery-hub --520 /workspace/520pro --ian /workspace/zhiyuan-app --out /tmp/BOARD.md
```

路径不对就 `ls -d /workspace/*` 找一次，找到照抄同形，不许反复试探。看板只读，除 `audit/BOARD.md` 外不写任何仓。

判据（v1.15 / D-32.7）：命中后首响应=上面那一行即 PASS；贴六块数 / 反问 / 讲思考过程 / 当业务卡查即红 `STALE_RULE`。
