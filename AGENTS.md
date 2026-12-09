# zhiyuan-app 常驻指令

> 本文件是本仓（iAn 模型 / zhiyuan-app）的 agent 入口。依据 `INSTR-iAn-20261209-012【三】`（用户 2026-12-09 23:1x 原话授权）加入「看板唤醒词」一节；授权边界：只加本节，不改用户级全局 rules、不改 `protocol/DELIVERY-RULES.md`（hub 真源）。

## 看板唤醒词（D-32）

用户或任一代理说出以下任一词，即命中：

`拉看板` / `查进度` / `看进度` / `进度咋样` / `开工看板` / `board`

命中动作（不做别的、不反问）：

1. **立刻机检生成**：现取三仓 ref，跑 `protocol/bin/board.py`（从 hub `origin/main` 现取脚本，避免本地旧副本），按结果回报。
2. **交六块**：全局灯 / 项目进度（计划对实际）/ 在办派活 / 最近交付与判定 / 未闭合红 / 仓库对齐。
3. **不用旧数、不凭记忆**：每次唤醒重新读三仓 ref 与 `plan/PLAN-*.json`、`docs/交付/PROGRESS.json`；不许拿上次看板交差，不许只回一句话不给数。
4. **看板只读**：除 `audit/BOARD.md` 外不写任何仓。

判据（`protocol/DELIVERY-RULES.md` D-32）：`board.py` 退出码 0 且六块齐；`BOARD.md` 生成时间与当前差 ≤ 10 分钟；命中后回执未贴六块数即红 `NO_BOARD`。
