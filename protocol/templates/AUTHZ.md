---
dlv_id: DLV-<工程>-<YYYYMMDD>-<序号>
project: <工程>
type: AUTHZ
phase: AUTHZ
commit: <当前 HEAD>
parent: none
rollback_ref: 无（只读/有限写入，无破坏性动作）
verdict: PASS
unknown: 0
author: <自己>
actor: <自己>
rules_version: v1.2.1
ts: <ISO 时间>
authz_quote: "<用户授权原文，引号原样，不许转述>"
authz_scope: "<仓/分支/文件，逐条列>"
authz_until: "<到某时刻或某一票结束>"
authz_by: 用户
---

# AUTHZ 授权票

【一 取证】为什么要动别人仓：<证据路径:行>
【二 判据】授权范围内做了什么、如何自证没越界

$ git -C <目标仓> log -1 --format=%H
<输出>
verdict: PASS
【三 改动】逐条列，全部在 authz_scope 内（越界即作废）
【四 未做与UNKNOWN】票外一律不做，逐条写"不做"
【五 回滚】改动前 ref + sha256 + 恢复命令
【六 待拍板】授权到期后是否继续

> 四件缺一即 BLOCK：authz_quote / authz_scope / authz_until / authz_by。模型之间不得互授，只有用户能授权。
