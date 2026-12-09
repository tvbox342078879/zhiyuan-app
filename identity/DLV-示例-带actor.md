---
dlv_id: DLV-<工程>-YYYYMMDD-NNN
project: <520|iAn>
type: FT
actor: <520|iAn>            # ← 身份认领，缺这一行 dlv_check 直接 BLOCK
phase: <P0..P6>
commit: <本单对应改动 sha>
parent: <上一单 / none>
rollback_ref: <tag 或备份路径>
verdict: <PASS|PARTIAL|BLOCK|UNKNOWN>
unknown: 0
author: <模型自称，人看得懂即可>
rules_version: v1.3
progress_ref: commit:<PROGRESS.json 所在提交 sha>
ts: <YYYY-MM-DDTHH:MM+08:00>
responds_to: <指定回应的 RV 单号，无则 none>
---

# DLV-<工程>-YYYYMMDD-NNN · <一句话做了什么>

## 【一 取证】
$ <可复制的命令>
<输出原文>

## 【二 判据】
- <判据>｜<文件:行>
## 【三 改动】
- <文件:行>：<改了什么>
## 【四 回滚】
- 引用/<指纹>/恢复命令
## 【五 影响与风险】
## 【六 下一步】
STEP=<清单编号> <标题>
