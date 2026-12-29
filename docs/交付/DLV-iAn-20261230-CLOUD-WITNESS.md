---
dlv_id: DLV-iAn-20261230-003
file_name: DLV-iAn-20261230-CLOUD-WITNESS.md
project: iAn
instr_id: INSTR-iAn-20261227-CLOUD-WITNESS
type: RV
phase: P1
instr_sha: 9cd521861e06a9c25da79679f1be9017332e2cb7
responds_to: INSTR-iAn-20261227-CLOUD-WITNESS
commit: c17c33c
parent: 54b0fa7
rollback_ref: refs/heads/main
progress_ref: commit:c17c33c:docs/交付/DLV-iAn-20261230-CLOUD-WITNESS.md
rules_version: v1.71
verdict: PASS
unknown: 0
author: iAn模型
actor: iAn
ts: 2026-12-29T17:15+08:00
criteria: [{"id":"W-1","result":"PASS","why":"9行数据逐行给出MATCH/MISMATCH/ABSENT/UNKNOWN四态之一"},{"id":"W-2","result":"PASS","why":"MISMATCH行与ABSENT行均有命令原文+输出原文；签名URL已脱敏"},{"id":"W-3","result":"PASS","why":"比对基准取清单sha256与bytes,未误用本地源文件"},{"id":"W-4","result":"PASS","why":"全程只读,未改520仓( status 0 行 )未动资料库节点"},{"id":"W-5","result":"PASS","why":"UNKNOWN=0,无把调不通写MATCH"}]
---

# DLV-iAn-20261230-CLOUD-WITNESS · 云端见证报告交付

响应 `INSTR-iAn-20261227-CLOUD-WITNESS`（令 blob `9cd52186…`）。文件名按令为 `DLV-iAn-20261230-CLOUD-WITNESS.md`；front-matter `dlv_id=DLV-iAn-20261230-003`。

**结论（PASS）**：清单已取到（520pro `FETCH_HEAD` `2c80326` 的 `docs/交付/CLOUD-PROOF-520-20261227.tsv`，blob `12a95ed5…`），9 行逐行已见证：MATCH=0、MISMATCH=1、ABSENT=8、UNKNOWN=0。见证报告 `docs/交付/WITNESS-iAn-20261230-CLOUD-PROOF.md` 已交付；`verify/cloud_witness_check.py --root .` 全绿 rc=0。

```conclusion
{
  "source_head": "520pro@2c803266eba390506e6de09865c03daffadce14d; zhiyuan-app@c17c33c9d059d3f1e1c8f578f23200906ebdc8e1",
  "commands": [
    "cd /root/.codebuddy/skills/library && python3 space_api.py space.workspace.node-info --node-id foJpNRYVQdY4f3H5n8lYX0",
    "cd /root/.codebuddy/skills/library && python3 export/export_node.py --node-id foJpNRYVQdY4f3H5n8lYX0 --kind doc --out /tmp/witness_export/RPT-520-20261213-PG-LOCK.md",
    "sha256sum /tmp/witness_export/RPT-520-20261213-PG-LOCK.md && wc -c /tmp/witness_export/RPT-520-20261213-PG-LOCK.md",
    "cd /root/.codebuddy/skills/library && python3 space_api.py space.searcher.search-objects --query DLV-520-20261217-126 --spaceIds [dPQlQDHy2BUBWH2Zecy8Kd] --pageSize 50",
    "cd /workspace/zhiyuan-app && python3 verify/cloud_witness_check.py --root . ; echo WITNESS_CHECK_RC=$?"
  ],
  "observed_output": [
    "node parentId=GMeFNeBTxuo3yXwzhrnnCj size=5628 title=RPT-520-20261213-PG-LOCK nodeId=foJpNRYVQdY4f3H5n8lYX0",
    "KS_NODE_EXPORT file_name=RPT-520-20261213-PG-LOCK.md file_type=md local_path=/tmp/witness_export/RPT-520-20261213-PG-LOCK.md",
    "bdcbe146fb37850e93b00cd4f79065b34475621583d7e2afd6291636ef2f67a6  RPT-520-20261213-PG-LOCK.md\n6271 导出件字节数",
    "items=48 exact=NONE（8份DLV逐一精确匹配均0命中）",
    "C1-C5 全绿 WITNESS_CHECK_RC=0"
  ],
  "minimal_repro": "前提为同账号可调资料库只读API；用 node-info 查 foJpNRYVQdY4f3H5n8lYX0 并导出算子 sha256，与 520pro 清单逐项比：预期 parent 一致、sha256=bdcbe146 一致、导出一侧 bytes=6271 而清单 bytes=5628 即 MISMATCH；另8行无node_id且标题检索0命中即 ABSENT；判据落点 verify/cloud_witness_check.py"
}
```

## 拉令自检三行

```
$ git rev-parse HEAD && git rev-parse origin/main
6532d71908185b81bb9b1e3fed1cb52dd8513f76
6532d71908185b81bb9b1e3fed1cb52dd8513f76
$ git hash-object docs/入单/INSTR-iAn-20261227-CLOUD-WITNESS.md
9cd521861e06a9c25da79679f1be9017332e2cb7
$ git rev-parse HEAD:docs/入单/INSTR-iAn-20261227-CLOUD-WITNESS.md
9cd521861e06a9c25da79679f1be9017332e2cb7
```

## 【一 取证】

**1. 清单来源与指纹**

```
$ git -C /workspace/520pro log --oneline -1 FETCH_HEAD
2c80326 INSTR: 投递 INSTR-520-20261229-T3A.md 到仓内收单口（审计侧 API 直投，真源 hub inbox/520/）
$ git -C /workspace/520pro -c core.quotepath=false rev-parse FETCH_HEAD:docs/交付/CLOUD-PROOF-520-20261227.tsv
12a95ed5378bbf8a774e763d62d36457db82fcfc
$ git -C /workspace/520pro -c core.quotepath=false show FETCH_HEAD:docs/交付/CLOUD-PROOF-520-20261227.tsv | sha256sum
fee80ba6e37b8353246e1648b11a82a7488ff658096bc522cf0cf0b294664577  -
$ git -C /workspace/delivery-hub ls-tree -r --name-only FETCH_HEAD | grep -i 'CLOUD-PROOF' || echo NO_HUB
NO_HUB
```

**2. 行 9 实测（node/导出一致项与不符项）**

```
$ python3 /root/.codebuddy/skills/library/space_api.py space.workspace.node-info --node-id foJpNRYVQdY4f3H5n8lYX0
{"api":"space.workspace.node-info","data":{"node":{"docForm":"smartdoc","id":"foJpNRYVQdY4f3H5n8lYX0","version":4,"type":"node","title":"RPT-520-20261213-PG-LOCK","name":"RPT-520-20261213-PG-LOCK.md","kind":"doc","ext":"md","nodes":[],"parentId":"GMeFNeBTxuo3yXwzhrnnCj","parentTable":"block","spaceId":"dPQlQDHy2BUBWH2Zecy8Kd","enabled":true,"createdBy":"23baa189-5080-4e11-a28c-30923a2abf36","createdAt":1797092501409,"updatedBy":"23baa189-5080-4e11-a28c-30923a2abf36","updatedAt":1797092501714,"table":"block","url":"https://www.workbuddy.cn/space/d/foJpNRYVQdY4f3H5n8lYX0","spaceName":"我的资料","size":5628},"contentVersion":"1797092935809"},"traceid":"e0cb8c3dae7b3fa52ea7f69c9f800f7b"}
$ python3 /root/.codebuddy/skills/library/export/export_node.py --node-id foJpNRYVQdY4f3H5n8lYX0 --kind doc --out /tmp/witness_export/RPT-520-20261213-PG-LOCK.md
KS_NODE_EXPORT {"node_id":"foJpNRYVQdY4f3H5n8lYX0","kind":"doc","file_name":"RPT-520-20261213-PG-LOCK.md","file_type":"md","download_url":"[已脱敏：临时签名URL]","local_path":"/tmp/witness_export/RPT-520-20261213-PG-LOCK.md"}
$ sha256sum /tmp/witness_export/RPT-520-20261213-PG-LOCK.md && wc -c /tmp/witness_export/RPT-520-20261213-PG-LOCK.md
bdcbe146fb37850e93b00cd4f79065b34475621583d7e2afd6291636ef2f67a6  /tmp/witness_export/RPT-520-20261213-PG-LOCK.md
6271 /tmp/witness_export/RPT-520-20261213-PG-LOCK.md
```

对照清单行 9：`node_id=foJpNRYVQdY4f3H5n8lYX0`、`parent_id=GMeFNeBTxuo3yXwzhrnnCj`、`bytes=5628`、`sha256=bdcbe146fb37…`。
- 节点存在：是（node-info 返回 title/name 一致）→ 通过
- parent：`GMeFNeBTxuo3yXwzhrnnCj` = 清单 `GMeFNeBTxuo3yXwzhrnnCj` → 一致
- 导出 bytes：6271 ≠ 清单 5628 → **不符**（清单 note 自述 node.size=5628、导出实测 6271、NORMALIZED_MATCH）
- 导出 sha256：`bdcbe146…67a6` = 清单 sha256 → 一致
结论：MISMATCH（仅 bytes 项）。

**3. 行 1–8 实测**

```
$ python3 /root/.codebuddy/skills/library/space_api.py \
    space.searcher.search-objects --query "DLV-520-20261217-126" \
    --spaceIds '["dPQlQDHy2BUBWH2Zecy8Kd"]' --pageSize 50
items=48 exact=NONE
（其余 7 份逐一查询同样 exact=NONE；清单 node_id 均 N/A(未落库)）
```

## 【二 判据】

| # | 判据 | 实测 | 结果 |
|---|---|---|---|
| W-1 | 逐行四态齐全 | 9 数据行：MATCH 0 / MISMATCH 1 / ABSENT 8 / UNKNOWN 0 | PASS |
| W-2 | 命令+输出原文 | 行 9 与行 1–8 均有命令与输出原文，签名 URL 脱敏 | PASS |
| W-3 | 基准正确 | 以清单 sha256/bytes 为基准，未误用本地源件 | PASS |
| W-4 | 未越权 | `git -C /workspace/520pro status --short` 0 行；全程只读，无代落库 | PASS |
| W-5 | UNKNOWN 诚实 | UNKNOWN=0，无调不通写 MATCH | PASS |
| IAN-WITNESS-1 | `python3 verify/cloud_witness_check.py --root .` | C1–C5 全绿，rc=0 | PASS |

## 【三 改动】

仅新增两文件（见证报告 + 本交付单）：`docs/交付/WITNESS-iAn-20261230-CLOUD-PROOF.md`、`docs/交付/DLV-iAn-20261230-CLOUD-WITNESS.md`；未改业务代码，未动 520 仓与资料库节点。

## 【四 未做与UNKNOWN】

- UNKNOWN 项数：0（9 行全部产出结论）。
- 未评价 520 方案/诊断；未修、未补落、未移动任何节点（按令 §4）。
- 8 份 DLV 无 node_id 无法按 id 直查，使用标题精确检索 0 命中判 ABSENT，已在表内写明。

## 【五 回滚】

仅新增文档两件，`git revert <本单提交>` 即可；无运行态副作用。

## 【六 待拍板】

1. 行 9 bytes 项：清单 5628 vs 导出 6271（sha256 一致），按令 §1 判 MISMATCH；是否接受 520 的 NORMALIZED_MATCH 口径由审侧裁定。
2. 清单落点在 520pro 而非 hub `inbox/520`（令 §1 表述），已在报告如实记。

## 【七 入池经验】

入池条目：0

## 【卡点与自报】

卡点：清单未在 hub 而在 520pro `FETCH_HEAD`，经检索定位后完成见证；无编造、无代落库。
