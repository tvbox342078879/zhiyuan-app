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
