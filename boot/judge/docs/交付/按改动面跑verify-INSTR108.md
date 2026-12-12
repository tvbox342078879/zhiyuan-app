# 按改动面跑 verify --changed（INSTR-iAn-20261212-108）+ 107 整改 6.1

> 真源：`boot/judge/verify.sh`（全量自检，1057 行）+ `boot/judge/manifest/verify-map.json`（新，diff→测试唯一表）
> 口径：降等待不降标准；跳过测试逐个印名；交单/发布仍全量（不带 --changed）。

## A. verify-map.json（diff→测试映射，唯一表）

落点 `boot/judge/manifest/verify-map.json`，50 条规则 + 末条 `"*"` 兜底。结构：

```json
{"updated_at": "...", "rules": [
  {"glob": "**/scripts/pan/*.py", "tests": ["test_pan_monitor","test_pan_registry","test_share_parser"]},
  ...
  {"glob": "*", "tests": []}
]}
```

- 按 diff 路径 glob 映射，不用 mtime 猜。
- `"*"` 兜底 = 映射不到 → 回落全量，不静默跳过。
- 覆盖 64 个测试，双向对账（无孤儿/无幽灵）由哨兵守护。

## B. verify.sh --changed

- 参数：`--changed [--base <ref>]`，base 默认 `origin/main`（写进 `--help`）。
- diff：`git diff --name-only <base>...HEAD`，取并集测试。
- 三态输出（实测日志见 C）：
  - 无改动 → `[--changed] 无改动，未跑`，rc=0（测试段不执行）
  - 命中 → `[--changed] 命中改动面，只跑映射测试` + 跳过清单
  - 映射不到 → `[--changed] 未命中映射，回落全量`，跑全量
- 跳过清单逐个印名 + 理由：`[--changed] 跳过清单： <名...>` ＋ `[--changed] 理由：未触及映射路径`。
- 全量正门未动：现有 `for tf in "$TARGET"/verify/tests/test_*.py; do` 循环字面量保留（test_test_discovery 断言锚点，9/9 绿）；--changed 只在循环内按集合过滤。

## C. 三场景实测输出

**① 命中**（临时 worktree 改 `.../scripts/pan.py`，base=HEAD~1）：

```
[--changed] 命中改动面，只跑映射测试（base=HEAD~1）
  ✓ test_pan_monitor
  ✓ test_pan_registry
  ✓ test_share_parser
[--changed] 跳过清单： test_ad_audit test_artifact_scan ... (61 个全打印)
[--changed] 理由：未触及映射路径（按 manifest/verify-map.json）
```

跑 3 个测试（≤3 ✓），跳过清单非空 ✓。

**② 无改动**（base=HEAD）：

```
[--changed] 无改动，未跑（base=HEAD）
[--changed] 跳过清单：
```

rc=0，测试段未执行 ✓。

**③ 回落全量**（临时 worktree 改未映射的 `随机目录_莫名.xyz`）：

```
[--changed] 未命中映射，回落全量（未命中映射或命中兜底:随机目录_莫名.xyz）
[--changed] 跳过清单：
（跑了 64 个 test）
```

回落全量 ✓，打印提示 ✓。

## D. test_verify_map_cover.py 哨兵（绿/红各一次）

落点 `boot/judge/verify/tests/test_verify_map_cover.py`，进 glob 自动执行。双向判据：① 真实测试必须有 map 归属（防新增测试忘挂=漏跑）；② map 引用的测试名必须真实存在（防幽灵/拼写）。

- **绿**：`5 passed, 0 failed（测试 64 / 声明 64）`
- **红**：临时从 map 移除 pan 三测 → `✗ 全部测试均有 map 归属 — 无归属=test_pan_monitor,test_pan_registry,test_transfer_poll` / `4 passed, 1 failed` → 恢复后复绿。

即令 §1③③：故意让测试不写进 map，--changed 抓不到 → 哨兵当场红，补进 map 即绿。

## 107 整改 6.1（回单要求，同 DDL）

`verify/loadout_selfcheck.py` 去绝对路径依赖：

- 真源定位优先级 `--source-root` > 环境变量 `LOADOUT_SOURCE_ROOT` > 相对本仓定位；**无写死 /workspace 绝对路径**。
- 真源不可达 → verdict UNKNOWN + 3 条可执行提示（设变量/取真源/不许当 PASS），不退化成 25 个「无法判定」装成跑过。
- `--selftest` 4/4：含"真源指向不存在目录必须 UNKNOWN 不许 PASS"。
- 干净环境自证：`--source-root /nonexistent-xyz` → `verdict UNKNOWN, unknown=25, hints=3`（正确行为）。

## 边界与账本

- 不改判据内容，只改"跑哪些"；`--changed` 不用于交单/发布（仍全量）。
- 运行时账本 `boot/judge/verify/delivery_debt.json`（测试中自动写 218 行）已 `git checkout --` 还原，`snapshots/` 未 add——均未夹带。
- 临时 worktree `/tmp/chgtest2-*`、`/tmp/chgtest3-*` 已清理，未动主仓历史。
