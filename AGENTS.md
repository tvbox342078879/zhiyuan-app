# zhiyuan-app 常驻指令

> 本文件是本仓（iAn 模型 / zhiyuan-app）的 agent 入口。依据 `INSTR-iAn-20261209-017 R-3`（v1.15）载入「看板唤醒词」一节，再依据 `INSTR-iAn-20261210-019【一】` 补载 v1.17 开工词/查词两表（RV-010 新黄整改）。授权边界：只加本节，不改用户级全局 rules、不改 `protocol/DELIVERY-RULES.md`（hub 真源）。

## 开工词与查词（D-32.7 · v1.17 · INSTR-019 补载）

| 词表 | 词 | 唯一首动作 | 禁止 | 判据 |
|---|---|---|---|---|
| **开工词** | `开工` `施工` `继续` `接着干` `开始` | 第一条命令就是**拉令**：`bash protocol/bin/bootstrap.sh iAn`（本仓脚本在 hub `origin/main`，本地 checkout 旧副本可能无；无仓则先 clone，见 D-35）。拉完一行报三数：`hub main=<sha> ｜ 最新令=<INSTR-ID> ｜ 自仓 HEAD=<sha>` | 先"深度思考"、先读 hook 旧锚点、先复述旧待办、先建任务分工、先说"没有待办" | 首命令不是拉令 → `NO_PULL_FIRST`；读旧锚点当令 → `STALE_ANCHOR` |
| **查词** | `去查` `去看` `查一下` `看交付` `核一下` | 审计方去取产物、核验、出结论（RV）；本角色收到这类词只交证据，不开新工 | 收到查词就下施工单 | 收到查词却派工单 → `WRONG_ROLE` |

拉令失败顺序（不许跳步）：① `git rev-parse` fatal → 按 D-35 clone；② clone 后仍 fetch 失败 → 贴错误原文，最多重试 2 次；③ 两次都失败 → 写 `UNKNOWN` 并停，不许猜待办。

补载依据：本次实跑「开工」首命令 = `cd /workspace/delivery-hub && git fetch origin main audit inbox/iAn`（等价拉令；bootstrap.sh 本地旧副本缺失，已现取 origin/main 核对其存在），三数 = `hub main=eec4f56 ｜ 最新令=INSTR-iAn-20261210-019 ｜ 自仓 HEAD=97c4ace`。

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
