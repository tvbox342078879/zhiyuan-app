已收 INSTR-iAn-20261227-CLOUD-WITNESS，commit=c17c33c

# WITNESS-iAn-20261230-CLOUD-PROOF · 云端见证：520 落库凭据核验

见证方：iAn（与 520 同属 WorkBuddy 同一账号、共享云端资料库）。
依据：`INSTR-iAn-20261227-CLOUD-WITNESS`（blob `9cd52186…`）§1–§7。只出事实，不评价 520 方案，不修不补。

**四态定义（按令 §2，不合并）**：MATCH=节点存在且 parent_id、bytes、sha256 全一致；MISMATCH=节点存在但任一项不符（写明哪项、实测值、清单值）；ABSENT=按 node_id 查不到该节点；UNKNOWN=我这边调不通（写明原始报错）。

## 一 清单来源

```
$ git -C /workspace/520pro log --oneline -1 FETCH_HEAD
2c80326 INSTR: 投递 INSTR-520-20261229-T3A.md 到仓内收单口（审计侧 API 直投，真源 hub inbox/520/）
$ git -C /workspace/520pro -c core.quotepath=false rev-parse FETCH_HEAD:docs/交付/CLOUD-PROOF-520-20261227.tsv
12a95ed5378bbf8a774e763d62d36457db82fcfc
$ git -C /workspace/520pro -c core.quotepath=false show FETCH_HEAD:docs/交付/CLOUD-PROOF-520-20261227.tsv | sha256sum
fee80ba6e37b8353246e1648b11a82a7488ff658096bc522cf0cf0b294664577  -
```

清单实查在 520pro 的 `docs/交付/CLOUD-PROOF-520-20261227.tsv`（FETCH_HEAD `2c80326`）；hub 侧 `FETCH_HEAD`（`8861239`）的 `git ls-tree -r --name-only` 无 `CLOUD-PROOF` 文件（`NO_CLOUD_PROOF`）。清单共 9 个数据行（8 行 N/A 未落库 + 1 行已真查节点）。

## 二 逐行四态结论表

| # | 文件名 | node_id | parent_id | 结论 | 依据 |
|---|---|---|---|---|---|
| 1 | DLV-520-20261217-126.md | N/A(未落库) | N/A(未落库) | ABSENT | 清单自报 NO_CLOUD_PROOF 无 node_id；search-objects 按标题精确匹配 0 |
| 2 | DLV-520-20261218-110.md | N/A(未落库) | N/A(未落库) | ABSENT | 同上，精确匹配 0 |
| 3 | DLV-520-20261218-125.md | N/A(未落库) | N/A(未落库) | ABSENT | 同上，精确匹配 0 |
| 4 | DLV-520-20261219-112.md | N/A(未落库) | N/A(未落库) | ABSENT | 同上，精确匹配 0 |
| 5 | DLV-520-20261219-125-REJUDGE.md | N/A(未落库) | N/A(未落库) | ABSENT | 同上，精确匹配 0 |
| 6 | DLV-520-20261220-127.md | N/A(未落库) | N/A(未落库) | ABSENT | 同上，精确匹配 0 |
| 7 | DLV-520-20261220-129.md | N/A(未落库) | N/A(未落库) | ABSENT | 同上，精确匹配 0 |
| 8 | DLV-520-20261224-130.md | N/A(未落库) | N/A(未落库) | ABSENT | 同上，精确匹配 0 |
| 9 | RPT-520-20261213-PG-LOCK.md | foJpNRYVQdY4f3H5n8lYX0 | GMeFNeBTxuo3yXwzhrnnCj | MISMATCH | 节点存在+parent一致；导出 sha256 与清单一致；导出 bytes=6271 ≠ 清单 bytes=5628（node.size=5628） |
| 汇总 | 合计 9 行 | 说明见下 | 说明见下 | MATCH=0 / MISMATCH=1 / ABSENT=8 / UNKNOWN=0 | 9 行逐行已核；无 UNKNOWN 项 |

## 三 逐行命令原文与输出

### 行 9（MISMATCH，节点存在但 bytes 项不符）

```
$ cd /root/.codebuddy/skills/library && python3 space_api.py space.workspace.node-info --node-id foJpNRYVQdY4f3H5n8lYX0
{"api":"space.workspace.node-info","data":{"node":{"docForm":"smartdoc","id":"foJpNRYVQdY4f3H5n8lYX0","version":4,"type":"node","title":"RPT-520-20261213-PG-LOCK","name":"RPT-520-20261213-PG-LOCK.md","kind":"doc","ext":"md","nodes":[],"parentId":"GMeFNeBTxuo3yXwzhrnnCj","parentTable":"block","spaceId":"dPQlQDHy2BUBWH2Zecy8Kd","enabled":true,"createdBy":"23baa189-5080-4e11-a28c-30923a2abf36","createdAt":1797092501409,"updatedBy":"23baa189-5080-4e11-a28c-30923a2abf36","updatedAt":1797092501714,"table":"block","url":"https://www.workbuddy.cn/space/d/foJpNRYVQdY4f3H5n8lYX0","spaceName":"我的资料","size":5628},"contentVersion":"1797092935809"},"traceid":"e0cb8c3dae7b3fa52ea7f69c9f800f7b"}
```

关键字段：节点存在（title `RPT-520-20261213-PG-LOCK`，name `RPT-520-20261213-PG-LOCK.md`），`parentId=GMeFNeBTxuo3yXwzhrnnCj` 与清单 `parent_id` 一致，`size=5628` 与清单 `bytes=5628` 一致。

```
$ cd /root/.codebuddy/skills/library && python3 export/export_node.py --node-id foJpNRYVQdY4f3H5n8lYX0 --kind doc --out /tmp/witness_export/RPT-520-20261213-PG-LOCK.md
KS_NODE_EXPORT {"node_id":"foJpNRYVQdY4f3H5n8lYX0","kind":"doc","file_name":"RPT-520-20261213-PG-LOCK.md","file_type":"md","download_url":"[已脱敏：临时签名URL]","local_path":"/tmp/witness_export/RPT-520-20261213-PG-LOCK.md"}
KS_USER_REPLY	已导出「RPT-520-20261213-PG-LOCK.md」。
$ sha256sum /tmp/witness_export/RPT-520-20261213-PG-LOCK.md && wc -c /tmp/witness_export/RPT-520-20261213-PG-LOCK.md
bdcbe146fb37850e93b00cd4f79065b34475621583d7e2afd6291636ef2f67a6  /tmp/witness_export/RPT-520-20261213-PG-LOCK.md
6271 /tmp/witness_export/RPT-520-20261213-PG-LOCK.md
```

对照清单：`sha256=bdcbe146fb37850e93b00cd4f79065b34475621583d7e2afd6291636ef2f67a6` 与导出件一致；`bytes=5628` 与导出件 `6271` 不一致（差值 +643）。清单该行 note 自述「node.size=5628；导出正文实测 6271 bytes（sha256 同左，NORMALIZED_MATCH）」。按令 §1「bytes 与 sha256 与清单值完全一致」判定：bytes 项不符 → **MISMATCH**（sha256 项一致、parent 项一致、节点存在项一致）。

### 行 1–8（ABSENT，清单自报未落库；资料库按标题精确检索 0 命中）

```
$ cd /root/.codebuddy/skills/library && python3 space_api.py space.searcher.search-objects --query "<文件名去.md>" --spaceIds '["dPQlQDHy2BUBWH2Zecy8Kd"]' --pageSize 50
DLV-520-20261217-126.md         items=48 exact=NONE
DLV-520-20261218-110.md         items=46 exact=NONE
DLV-520-20261218-125.md         items=48 exact=NONE
DLV-520-20261219-112.md         items=48 exact=NONE
DLV-520-20261219-125-REJUDGE.md items=48 exact=NONE
DLV-520-20261220-127.md         items=48 exact=NONE
DLV-520-20261220-129.md         items=48 exact=NONE
DLV-520-20261224-130.md         items=48 exact=NONE
```

8 行 `node_id` 均为 `N/A(未落库)`，清单自报 `NO_CLOUD_PROOF` 且无 node_id 可查；按标题在资料库空间 `dPQlQDHy2BUBWH2Zecy8Kd` 精确检索均无同名节点 → **ABSENT**。

## 四 汇总与事实陈述

- MATCH：0 行
- MISMATCH：1 行（`RPT-520-20261213-PG-LOCK.md`，仅 bytes 项不符：清单 5628，导出件 6271；sha256 一致）
- ABSENT：8 行（8 份 DLV，均无 node_id、标题检索 0）
- UNKNOWN：0 行

## 五 未越权自证

- 全程仅 `node-info` / `export_node` / `search-objects` 只读调用，未写、未移动、未修改任何资料库节点；未替 520 落库。
- `git -C /workspace/520pro status --short | wc -l` → `0`（520 仓无改动）。
- 未把本单结论写进 iAn 自己的 DLV 当已定稿；本报告为独立见证件，正文与 DLV 分文件。

## 六 结构判据自跑

```
$ cd /workspace/zhiyuan-app && python3 verify/cloud_witness_check.py --root . ; echo WITNESS_CHECK_RC=$?
  ✓ [cloud-witness] 见证报告 docs/交付/WITNESS-iAn-20261230-CLOUD-PROOF.md
      ✓ C1  报告存在：docs/交付/WITNESS-iAn-20261230-CLOUD-PROOF.md
      ✓ C2  四态齐全
      ✓ C3  数据行 10 行全部有结论
      ✓ C4  回执标识齐
      ✓ C5  UNKNOWN 诚实性需人工复核（本判据只查结构）
WITNESS_CHECK_RC=0
```
