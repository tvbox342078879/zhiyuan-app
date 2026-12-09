# zhiyuan-app 常驻指令

> 本文件是本仓（iAn 模型 / zhiyuan-app）的 agent 入口。依据 `INSTR-iAn-20261209-017 R-3`（v1.15 口径，替换 INSTR-012 旧版）载入「看板唤醒词」一节；授权边界：只加本节，不改用户级全局 rules、不改 `protocol/DELIVERY-RULES.md`（hub 真源）。

## 看板唤醒词（D-32.7 / D-32.8 · v1.15）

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
