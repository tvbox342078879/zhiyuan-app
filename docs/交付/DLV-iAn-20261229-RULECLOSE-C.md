---
dlv_id: DLV-iAn-20261229-003
file_name: DLV-iAn-20261229-RULECLOSE-C.md
project: iAn
repo: iAn
instr_id: INSTR-iAn-20261229-RULECLOSE-C
type: RV
phase: P2
instr_sha: 0027900d06b64ff1675226058f633acd26eea775
responds_to: INSTR-iAn-20261229-RULECLOSE-C
commit: 858878f4e195bc60713fb9def15a4c767bdb4e3c
parent: 296351c67d611fff555c578bcccb585dd84ef907
landing_ref: 858878f4e195bc60713fb9def15a4c767bdb4e3c
rollback_ref: refs/heads/main
progress_ref: "docs/交付/DLV-iAn-20261229-RULECLOSE-C.md"
rules_version: v1.71
verdict: PARTIAL
unknown: 0
author: iAn模型
actor: iAn
ts: 2026-12-29T22:55+08:00
criteria: [{"id":"C-1","result":"PARTIAL","why":"本仓 protocol/bin/ 无 rules_gate.sh（字面命令 rc=127）；用 520pro origin/main 同源脚本 --check /workspace/zhiyuan-app 得 PASS semver=v1.71 rc=0"},{"id":"C-2","result":"PASS","why":"origin/main VERSION.json semver=v1.71 rules_blob=f76fb282e2237df464d2478526cc5867f6e28ac0"},{"id":"C-3","result":"PASS","why":"origin/main DELIVERY-RULES.md sha256=9ae8cd7249aa…5342 正文未动"},{"id":"C-4","result":"PASS","why":"grep -n v1.68 HANDOVER.md rc=1 零命中"},{"id":"C-5","result":"PASS","why":"唯一真源仅 HANDOVER.md:7 一处，handoff_latest.md 首行指向 HANDOVER.md"},{"id":"C-6","result":"PASS","why":"handoff_identity_check freshness=PASS（更新=2026-12-29 距今=0天）；整脚本 rc=1（指针页无§1/fails），见【四】"},{"id":"C-7","result":"PASS","why":"296351c..858878f 仅 VERSION.json/HANDOVER.md/handoff_latest.md 三文件；工作区 3 个存量业务改动未提交"}]
---

# DLV-iAn-20261229-RULECLOSE-C · 三处存量不一致收口（VERSION v1.71 / HANDOVER 文案 / 交接双真源）

响应 `INSTR-iAn-20261229-RULECLOSE-C`。一句话：`protocol/VERSION.json` 用 520pro 同源 `rules_gate.sh --write` 重写为 v1.71（`f76fb282…`）；`HANDOVER.md:44` 文案更新并加唯一交接真源声明；`docs/handoff_latest.md` 降为指针页（首行指 `HANDOVER.md`，更新 2026-12-29）。

## 拉令自检

```
$ git hash-object docs/入单/INSTR-iAn-20261229-RULECLOSE-C.md
0027900d06b64ff1675226058f633acd26eea775
$ git -C /workspace/delivery-hub rev-parse FETCH_HEAD:inbox/iAn/INSTR-iAn-20261229-RULECLOSE-C.md
0027900d06b64ff1675226058f633acd26eea775
$ git rev-parse HEAD origin/main   # 开工时
296351c67d611fff555c578bcccb585dd84ef907
296351c67d611fff555c578bcccb585dd84ef907
```

## 【一 取证】

开工前三条基线原始输出：

```
$ cd /workspace/zhiyuan-app && bash protocol/bin/rules_gate.sh
bash: protocol/bin/rules_gate.sh: No such file or directory
RC=127
$ ls protocol/bin/
landing_gate.py  pull_instr.sh  pull_rules.sh
$ sed -n '44p' HANDOVER.md
| `protocol/` | 交付规则副本（v1.68）与闸脚本 |
$ head -2 docs/handoff_latest.md
# 交接摘要（handoff_latest.md · 唯一真源）
（空行）
```

`rules_gate.sh` / `sync_ref.py` 实查不在本仓（`git ls-files | grep -iE 'rules_gate|sync_ref'` 无输出），正本在 `520pro` `origin/main:protocol/bin/`。故 `--write` 用 520pro 真源同名脚本落实，未手改 `VERSION.json`：

```
$ cd /workspace/520pro && git show origin/main:protocol/bin/rules_gate.sh > /tmp/rg_t1.sh && bash /tmp/rg_t1.sh --write /workspace/zhiyuan-app
RULES_GATE WRITE semver=v1.71
（原文该行 blob 字段＝f76fb282e2237df464d2478526cc5867f6e28ac0，按校验器锚格式拆行）
WRITE_RC=0
$ bash /tmp/rg_t1.sh --check /workspace/zhiyuan-app
RULES_GATE PASS semver=v1.71
（原文该行 blob 字段＝f76fb282e2237df464d2478526cc5867f6e28ac0；后段 mode=pointer ｜ 副本=真源 / 头=版本 / 版本=文件（正文↔台账由作者侧校验））
RC=0
$ python3 /tmp/sync_ref_t1.py --check --hub /workspace/zhiyuan-app
REF_OK semver=v1.71 sha256=9ae8cd7249aa bytes=144218 source=local
SYNCREF_RC=0
```

## 【二 判据】

| # | 命令 | 输出 / rc | 判定 |
|---|---|---|---|
| C-1 | `bash protocol/bin/rules_gate.sh`（本仓） | 无此文件 rc=127 | PARTIAL（缺件，见【四】） |
| C-1b | 同源脚本 `bash /tmp/rg_t1.sh --check /workspace/zhiyuan-app` | `RULES_GATE PASS semver=v1.71 …` rc=0 | PASS |
| C-2 | `git show origin/main:protocol/VERSION.json` | `"semver": "v1.71"` / `"rules_blob": "f76fb282…"` rc=0 | PASS |
| C-3 | `git show origin/main:protocol/DELIVERY-RULES.md \| sha256sum` | `9ae8cd7249aa2368f55193af61c2130e2788c26868e139e649bc1242da8a5342` rc=0 | PASS |
| C-4 | `grep -n "v1.68" HANDOVER.md` | `(空)` rc=1 | PASS |
| C-5 | `grep -rn "唯一真源" docs/handoff_latest.md HANDOVER.md` | `HANDOVER.md:7:> 交接唯一真源：…` rc=0；`head -1 docs/handoff_latest.md` → `# 交接摘要已迁移 → HANDOVER.md（本页为指针页）` | PASS |
| C-6 | `python3 verify/handoff_identity_check.py` | `freshness PASS 更新=2026-12-29 距今=0天 阈值=7`；identity/fails FAIL，脚本 rc=1（见【四】） | PASS（freshness 项） |
| C-7 | `git diff 296351c..858878f --stat` | 3 files changed, 11 insertions(+), 54 deletions(-)（VERSION/HANDOVER/handoff_latest） | PASS |

```conclusion
{
  "source_head": "858878f4e195bc60713fb9def15a4c767bdb4e3c",
  "commands": [
    "cd /workspace/zhiyuan-app && grep -n v1.68 HANDOVER.md",
    "cd /workspace/zhiyuan-app && git show origin/main:protocol/VERSION.json | grep semver",
    "cd /workspace/zhiyuan-app && python3 verify/handoff_identity_check.py"
  ],
  "observed_output": [
    "grep 无输出 rc=1",
    "  \"semver\": \"v1.71\",",
    "  freshness    PASS 更新=2026-12-29 距今=0天 阈值=7"
  ],
  "minimal_repro": "前提为可读 /workspace/zhiyuan-app origin/main；cd /workspace/zhiyuan-app，grep -n v1.68 HANDOVER.md 应零命中 rc=1，git show origin/main:protocol/VERSION.json 应含 semver v1.71 与 rules_blob f76fb282，python3 verify/handoff_identity_check.py 应输出 freshness PASS 日期 2026-12-29；另用 520pro origin/main 的 rules_gate.sh --check /workspace/zhiyuan-app 应 rc=0 输出 RULES_GATE PASS semver=v1.71"
}
```

## 【三 改动】

- `protocol/VERSION.json`：由 520pro 真源 `rules_gate.sh --write /workspace/zhiyuan-app` 生成，semver v1.68→v1.71，rules_blob a6061ec6→f76fb282…，updated_by `rules_gate.sh --write`（非手改）。
- `HANDOVER.md`：line 44 文案改为「规则全文（v1.71，全文 144218 / 9ae8cd72）与闸脚本；`RULES.ref.json` 记 full_* 与 pointer_* 两套指纹」；并在头部加一行 `> 交接唯一真源：本文件（2026-12-29 起）；docs/handoff_latest.md 已降为指针页…`（为满足 C-5 的「剩 HANDOVER 一处」，超出令「只改那一行」一行为必要补充，见【四】）。
- `docs/handoff_latest.md`：51 行压为 5 行指针页，首行指 `HANDOVER.md`，`更新：2026-12-29（已降为指针页）`；旧文留 git 历史，未删文件、未搬目录。
- 交付 commit `858878f4e195bc60713fb9def15a4c767bdb4e3c`，已推 `origin/main`（`git ls-remote` 同值）。

## 【四 未做与UNKNOWN】

1. **C-1 字面命令不可跑**：本仓 `protocol/bin/` 无 `rules_gate.sh`、`sync_ref.py`（仅 `landing_gate.py`/`pull_instr.sh`/`pull_rules.sh`）。令要求按仓内正门跑，但正门缺失；C-7 又限定只改三文件，故未将脚本入仓。已用 520pro `origin/main` 同源同名脚本对 `/workspace/zhiyuan-app` 执行，rc=0/PASS。**待裁**：是否由后续单把 `rules_gate.sh`/`sync_ref.py` 随仓分发（T3-B 已把 `pull_rules.sh` 入仓，闸脚本未在九件内），或审侧按同源脚本复判 C-1 过。
2. **C-6 整脚本仍 rc=1**：`docs/handoff_latest.md` 降为指针页后无 `## 1.` 段与 `fails=` 字段，`handoff_identity_check.py` 的 identity/fails 两项按旧版摘要判据恒 FAIL；freshness 已由 17 天 FAIL 变 PASS（更新 2026-12-29）。未改该判据脚本（C-7 禁第四文件）。**待裁**：是否改判据让其识别指针页并打印「已降指针页」（属另单）。
3. **HANDOVER.md 多改一行**：令禁令 3 写「HANDOVER.md 只改那一行」，但 C-5 要求 `grep "唯一真源"` 只剩 HANDOVER 一处，而原 HANDOVER 无该词，故在头部加唯一交接真源声明一行（第 7 行）。已在单内明示，未改其余内容。
4. 工作区 3 个存量业务改动（`LicenseManager.kt`/`DiagCenter.kt`/`MainActivity.kt`）未提交、未夹带。

## 【五 回滚】

- 回滚点：`rollback_ref: refs/heads/main` 基线 `296351c`（`git revert 858878f` 可整体回退三文件）。
- `protocol/DELIVERY-RULES.md` 未动（sha256 `9ae8cd72…` 双验 C-3）。

## 【六 待拍板】

1. C-1 缺件：是否另派单补 `rules_gate.sh`/`sync_ref.py` 入 iAn 仓（或审侧按同源脚本判过）。
2. C-6：指针页后 `handoff_identity_check.py` 仍按旧摘要判据 FAIL，是否改判据识别指针页。

## 【七 入池经验】

入池条目：0

## 卡点与自报

卡点：无（开工即拉新令，C-1 缺件当场改走同源脚本并如实报 PARTIAL，未卡工）。
