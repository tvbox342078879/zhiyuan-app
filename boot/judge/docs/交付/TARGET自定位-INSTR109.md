# INSTR-109 · TARGET 自定位整改交付

## 1. 令要求（令 §2）

108 已 PASS（审计侧独立实测 `--changed` 主路径真生效）。整改一条：
`TARGET` 改自定位，不许依赖 cwd——优先 `--target`，否则 `git rev-parse --show-toplevel`
加 `boot/judge` 探测，都定位不到 → 明确报「TARGET 未定位」rc=2，不许静默降级成「计划解析失败」。

## 2. 根因（真实咬人点）

原 `TARGET="$(pwd)"`：在仓根跑 `bash boot/judge/verify.sh --changed` 时 TARGET=仓根，
但 `manifest/verify-map.json` 与 `verify.sh` 在 `boot/judge` 下，路径全错 → plan 解析异常 →
静默回落全量。审计侧第一次实测即踩此坑。

## 3. 改动（唯一文件 boot/judge/verify.sh）

- 初始化 `TARGET=""`（不再等于 pwd）。
- 参数解析后插入自定位块（`# ★ INSTR-109 §2`）：
  1. 显式 `--target` 优先；
  2. 否则 `_top=$(git rev-parse --show-toplevel)`，若 `_top/boot/judge` 存在 → TARGET=该目录；
  3. 若 `_top/verify.sh` 存在 → TARGET=仓根（通用兜底）；
  4. 都取不到 → 打印「TARGET 未定位」+ 可执行提示，`exit 2`。
- `--help` 增一行说明自定位优先级。测试循环 glob 字面量未动（test_test_discovery 锚点保留）。

## 4. 三场景实测（命令 + 输出 + rc）

| 场景 | 命令 | 结果 |
|---|---|---|
| ① 仓根跑 | `cd /workspace/zhiyuan-app && bash boot/judge/verify.sh --changed --base HEAD` | `TARGET=/workspace/zhiyuan-app/boot/judge`；出 `[--changed] 无改动，未跑`；**无「计划解析失败」** |
| ② /tmp 跑 | `cd /tmp && bash /workspace/zhiyuan-app/boot/judge/verify.sh --changed` | `REAL_RC=2`；打印 `TARGET 未定位：当前目录不在含 boot/judge 的 git 仓内，且未给 --target…` |
| ③ judge 目录跑 | `cd boot/judge && bash verify.sh --changed --base HEAD` | `TARGET=/workspace/zhiyuan-app/boot/judge`；出 `[--changed]` 正常输出（原路径不回归） |

## 5. 锚点与边界

- `bash -n verify.sh` → SYNTAX_OK
- `python3 verify/tests/test_test_discovery.py` → 9 passed, 0 failed
- `python3 verify/tests/test_verify_map_cover.py` → 5 passed, 0 failed（测试 64 / 声明 64）
- 运行时账本 `delivery_debt.json`（测试自动写 235 行）已 `git checkout --` 还原，`snapshots/` 未跟踪不夹带。
- 令 §3（520 全量 155s 搬 `--changed`）为通知项，非本令范围；520 侧若来问 map/哨兵实现细节照实回答。
