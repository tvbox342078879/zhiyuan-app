---
dlv_id: DLV-PROJ-DATE-SEQ
project: iAn
type: FT
phase: P0
commit: xxxxxxx
parent: xxxxxxx
rollback_ref: refs/tags/wip/xxxx
verdict: PARTIAL
unknown: 0
author: 模型名
rules_version: v1
ts: 1970-01-01T00:00+08:00
responds_to: 无
---

# DLV-PROJ-DATE-SEQ · <一句话标题>

## 【一 取证】
```
$ <命令原样>
<输出原样，只留关键 10 行内；长输出落盘写路径>
```

## 【二 判据】
```
$ <正判据命令>; echo rc=$?
<输出>
verdict: PASS

$ <反判据命令>; echo rc=$?
<输出，必须真红：rc 非 0 或 BLOCK 原文>
verdict: PASS
```

## 【三 改动】
| 文件:行 | 改法 | 判据 |
|---|---|---|
| `path:line` | 一句话 | 上面哪条判据 |

## 【四 未做与UNKNOWN】
- <项名> | <为什么判不了> | <需要什么条件才能判>
```
verdict: UNKNOWN
```

## 【五 回滚】
```
$ git cat-file -e <ref>; echo rc=$?
rc=0
恢复命令：git reset --hard <sha>
```

## 【六 待拍板】
1. <选择项>：A <选项与代价> / B <选项与代价>
