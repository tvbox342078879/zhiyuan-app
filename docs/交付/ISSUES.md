# ISSUES 挂账（iAn · 未闭环项账目）

> 未闭环项按 B-14 三齐登记（owner / next / due）；关闭须附 B-13 证据（file:行号 或 commit:sha），不得默认放过。
> 本账未清条目联动 `交付状态.json` 的 NOT_FOR_RELEASE：账不清 → 不得标可交付。

## ISSUE-001 · 服务端强制闸未部署（状态 OPEN）

- 来源：DLV-iAn-20261208-004【四 UNKNOWN】；用户 2026-12-08 13:33 复核第⑤b 条。
- 事实：pre-push 只在本机 `.git/hooks/pre-push`，含 `SKIP_PREPUSH` 逃生口（`:7,12-15`），`install.sh` 未跑，服务端未强制。本机自证 ≠ 已强制。
- owner：用户（服务端部署决策）+ iAn（配合接闸；iAn 无服务端部署权，D-18）
- next：服务端部署 + 用户授权（强制闸上线 + type=AUTHZ 票四件齐）
- due：服务端强制闸上线且用户授权完成后关闭；此前交付状态保持 NOT_FOR_RELEASE
- 关闭判据：`file:<服务端闸落点>:<行号>` 或 `commit:<sha>` 证明服务端强制生效，且 AUTHZ 票号可查。
- 禁止：不得写成"已强制"；不得以本机自证替代服务端强制；不得随阶段推进默认放过。

## ISSUE-002 · 0.2.59 与 0.2.60 同 code 52 致升级不存在（状态 OPEN · 只登记不修）

- 来源：INSTR-iAn-20261210-042【五 T5】；用户批 B 方案（DEC-iAn-20261210-004 authz_quote="b批"）。
- 事实：0.2.59 与 0.2.60 `versionCode` 同为 52（实证 `6cdfa95`「版本回填0.2.60/52」+ `a8790b2`「回填0.2.59/52」）。Android 以 code 判升级 → 0.2.59 用户点检查更新会判「已是最新」，这一步升级在系统层面不存在。与手机上长期停留 0.2.26/code19 同源。
- owner：iAn（版本线 owner）；修需 FT 票 + 重排 code 全表（属 FAKE_HISTORY 边界，本单不动历史码）
- next：另立 FT 票裁定 code 重排方案（0.2.60 让位 + 后续顺延 vs 保留双码白名单永久化），经批准后改 `version.properties` 与 `RELEASES.md` code 列
- due：FT 票裁定并落地、且真机验证 0.2.59→目标版升级路径存在后关闭；此前保持 NOT_FOR_RELEASE
- 关闭判据：`INSTR-`（AUTHZ/FT）裁定 sha + 真机 `file:`<升级验证读点>`:`<行>`
- 禁止：不得在本单改 0.2.59/0.2.60 历史 code（FAKE_HISTORY）；不得泛化放宽 T4（LOOSEN_GATE）。

## ISSUE-002 · 0.2.59 与 0.2.60 同 versionCode 52（状态 OPEN · 只登记不修）

- 来源：INSTR-iAn-20261210-042【五 T5】；DEC-iAn-20261210-004 批 B 方案（白名单并列 + 账不动）。
- 事实：0.2.59 与 0.2.60 的 `versionCode` 同为 52（实证 `6cdfa95`「版本回填0.2.60/52」）。Android 以 code 判升级版本 → 0.2.59 用户点"检查更新"会判"已是最新"，**这一步升级在系统层面不存在**。与手机上长期停留 0.2.26/code19 同源。
- 现状：release_check T4 已加白名单并列 `("0.2.59","0.2.60")` + 0.2.60 行脚注，使闸"有据可过"，但**历史 code 一个数未改**。
- owner：用户（是否重排历史 code 的决策）+ iAn（执行，需 AUTHZ）
- next：用户裁定是否接受"0.2.59→0.2.60 无系统升级路径"这一既成事实；若补发须走新版本号 bump，不改历史 code
- due：用户裁定后关闭；此前保持 NOT_FOR_RELEASE
- 关闭判据：用户书面裁定的 `INSTR-`（AUTHZ）或 `file:ISSUES.md:<行>` 附裁定结论。
- 禁止：不得改 0.2.59/0.2.60 历史 code（FAKE_HISTORY）；不得泛化放宽 T4（LOOSEN_GATE）。
