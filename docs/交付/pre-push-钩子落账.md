# pre-push 钩子落账（R-9 前半，2026-12-08）

- 落点：`.git/hooks/pre-push`（v1.1，不入库，钩子本体在版本库外；闸脚本 `verify/preflight_ledger.py`、`verify/gate_version_triple.py` 入库）。
- 只跑两支轻量只读闸：双向对账（本地领先/落后 0/0）、三值互指（version.properties ↔ ENV_ID.json ↔ `v<version>` tag）。落后>0 打印 B=<数> BLOCK；不互指 BLOCK。
- 不入钩子：handoff_ledger（要票）、rollback_gate（要演练参数）——推送前轻量、收工前全量，留 `deliver_gate --ticket-gate`（R-9 后半）。
- 逃生口：`SKIP_PREPUSH=1` 可跳，必须下一张单写明原因。**本次未用逃生口**（正判据直接推放行）。
- 前提修复：原仓缺 `v0.2.58` tag 致三值不互指、钩子会挡所有推送；已建 annotated tag `v0.2.58` 指向当前 HEAD，三值互指后放行。
- 正判据：`git push --dry-run origin main` → `✓ pre-push OK`、PREFLIGHT 领先=0 落后=0、耗时 1.6s。
- 反判据：version.properties 改 0.2.99 → 钩子 `BLOCK 版本/ENV_ID/tag 三值不互指 rc=1`（点名版本与 ENV_ID 不符、缺 tag v0.2.99）；改回后 `git diff --quiet` 干净。
- 中枢覆盖：PLAN-iAn v1.2.1（frozen=true、14 项封顶）、DELIVERY-RULES.md、CHANGELOG-清单变更.md；PROGRESS plan_version=v1.2.1；check 9/14 偏差 0 rc=0。
