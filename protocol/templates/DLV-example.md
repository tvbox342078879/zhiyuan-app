---
dlv_id: DLV-iAn-20261208-001
project: iAn
type: FT
phase: P0
commit: 35c16aa233ac7dd7a3c1f771b8b92eac9a8b9b21
parent: cda82a2
rollback_ref: refs/tags/wip/pre-merge-202612080053
verdict: PARTIAL
unknown: 3
author: i安模型
rules_version: v1
ts: 2026-12-08T01:05+08:00
responds_to: 无
---

# DLV-iAn-20261208-001 · Phase 0 分叉合流 + 两风险处置

## 【一 取证】
```
$ git rev-parse --is-shallow-repository
false
$ git rev-list --count origin/main..HEAD
3
$ git rev-list --count HEAD..origin/main
0
```

## 【二 判据】
```
$ git merge-base --is-ancestor origin/main HEAD; echo rc=$?
rc=0
verdict: PASS
$ git worktree add --detach /tmp/x origin/main && ls /tmp/x/app/src/main/java/com/netdisk/app/control/ShellGuard.kt
ls: cannot access ... rc=2
verdict: PASS   # 反判据真红，证明合流前的旧快照确实缺文件
```

## 【三 改动】
| 文件:行 | 改法 | 判据 |
|---|---|---|
| `docs/交付/phase0-证据.md:1` | 新增证据文件 | 本单即证 |
| `verify/signing_gate.py:29` | 签名门禁改指私有 key | UNKNOWN，见四 |

## 【四 未做与UNKNOWN】
- A-2 真机覆盖安装 | 未出 release 包、无真机 | 需 release 出包 + 真机实测
```
verdict: UNKNOWN
```
- A-3 新机重建签名 | 无第二台机器 | 需异地介质 + 新机重建
```
verdict: UNKNOWN
```
- rollback drill | 未实跑 | 需 reset --hard 后回读 version.properties
```
verdict: UNKNOWN
```

## 【五 回滚】
```
$ git cat-file -e refs/tags/wip/pre-merge-202612080053; echo rc=$?
rc=0
恢复命令：git reset --hard 9efb8ba
```

## 【六 待拍板】
1. hosts 是否回填：A 保持绑定（当前）/ B 改回原状（代价=push 再 502）
2. Phase 1 编号：A R2 用 B-20、R3 用 B-21（连续）/ B 保留 B-22 + B-20 占号墓碑
