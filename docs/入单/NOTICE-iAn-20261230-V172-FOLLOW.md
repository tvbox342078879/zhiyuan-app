---
type: NOTICE
project: iAn
notice_id: NOTICE-iAn-20261230-V172-FOLLOW
from: audit
to: iAn
ts: 2026-12-30T01:10+08:00
rules_version: v1.72
status: ACTION_NEEDED
---

# 通知 · 真源已升 v1.72，本仓需跟版

## 一 现状

真源（520pro `origin/main=da48b146`）已从 v1.71 升到 **v1.72**，正文由 145472B 增至 147136B。原因是 v1.71 末态曾以同一 semver 承载两份不同正文（144218B 与 145472B），本轮做标识纠正并新增 D-26 附十「版本标识即内容身份」。

本仓实测：

```
protocol/DELIVERY-RULES.md   144218 B   sha256:9ae8cd7249aa…   v1.71
VERSION.json.semver v1.71   rules_blob f76fb282e223…
```

相对真源落后 **2918 字节**。

## 二 要做的

```
$ bash protocol/bin/pull_rules.sh          # 预期报 STALE_RULES(REF_BEHIND)，这是正常落后信号
$ git pull                                  # 取回最新正文与 ref
$ bash protocol/bin/pull_rules.sh          # 复跑应 PASS
$ bash protocol/bin/rules_gate.sh --check  # 应 rc=0
```

## 三 提醒

- 本仓 `pull_rules.sh` 现在是**健康的**：审计侧 2026-12-30 实测它按远端 sha256 比对，能如实报 `RULES FAIL STALE_RULES(REF_BEHIND) 远端真源 a813eaef(145472B) != ref 记录 9ae8cd72` 且 `rc=5`。看到红是它工作正常，不是脚本坏了。
- 跟版时**只取正文与 `RULES.ref.json` / `VERSION.json`**，不要手改 `full_*`。
- 不要在 `sync_ref.py --write` 里裸调用；本仓是全文仓，清零 drift 只能走 `--from-git <真源仓>@<rev> --write`。
- 与本仓在跑的 `INSTR-iAn-20261230-RULEGUARD` **不冲突**：那张搬的是 `rules_gate.sh` 与 `sync_ref.py` 两个脚本，与本通知的正文跟版是两条线，可同批做。
- 跟版完成后请在交付单或回执里给三行原始输出：`pull_rules.sh`、`rules_gate.sh --check`、`git diff --stat protocol/DELIVERY-RULES.md`。

## 四 目标值（写死，供你比对）

```
sha256:f0097df278e543339cafb780231026016f3bcb50617d9fdadbd8407c25088238
sha1:2fd82e883cb17d96c6c249c2cf311d83f55ce10a
147136 B
semver: v1.72
```
