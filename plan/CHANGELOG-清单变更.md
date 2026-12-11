# 清单变更台账（只增不改）

| 日期 | 清单 | 版本 | 变更 | 依据（文件:行 / 命令→结果） |
|---|---|---|---|---|
| 2026-12-08 | PLAN-520 | v5.1→v5.2 | 移出 `P0-2 注册 guard_cmd` | 实测两仓：`520pro` 无任何 settings 文件（`git ls-files|grep -i settings` 零命中），`zhiyuan-app` 有 `boot/settings.hooks.json`。该项落点属 iAn 仓，520 侧无对象，保留会永久挂红。依据：RV-520-20261208-001 R-17 复议。 |
| 2026-12-10 | PLAN-iAn | HYG-1 evidence | verify.sh 改三脚本自检 | 2026-12-10 HYG-1 evidence 由 verify.sh 改为三脚本自检，理由：仓内无 verify.sh，唯一副本属 520 禁改快照（boot/judge/verify.sh，ENV_ID=520pro-main）。依据：INSTR-iAn-20261209-017 R-2 / RV-iAn-009 R-2。 |
| 2026-12-10 | PLAN-iAn | HYG-1 evidence | 判据重判 | 三脚本自检实跑 36/36 + 7/7 + 6/6 rc=0，日志落 docs/交付/logs/DLV-iAn-20261209-006/（SHA256SUMS 三证齐）。evidence 命令串：`python3 verify/capability_check.py rc=0 && python3 verify/ship_delivery.py --selftest rc=0 && python3 verify/deliver_gate.py --selftest rc=0`。 |
| 2026-12-11 | PLAN-iAn | R-10 归属澄清 | 保留在册·不移出（解法①补证据 PASS） | INSTR-080 B1-2：R-10 回单已由审计方落 origin/audit（PROGRESS.json R-10 status=PASS，evidence 写实；DLV-003:20-26 实证 origin/audit 5 份 RV）。属「审计员自落+施工方补证据改 PASS」，不满足移出条件（移出仅用于本仓无对象的项，如 P0-2），故清单维持 14 项不减、CHANGELOG 补记归属。依据：INSTR-iAn-20261211-080 B1-2 解法①。 |

## v1.2.1（2026-12-08）· 地基冻结（用户令）
- 依据：用户原话「修地基这个事做完这14先停一下，按你说的地基不再扩」。
- 动作：`frozen=true`，14 项为地基全部范围；完成后不再扩项。
- 例外：仅限真实事故（有 INCIDENT 编号）且 `authz_by=用户` 的新增项，模型之间不得互授。
- 约束：冻结期内不接新功能；已勾项不改判据，只许补证据。
