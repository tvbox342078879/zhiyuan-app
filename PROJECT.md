# PROJECT.md — 换项目先读（v4 S5）

- 项目名：i安 / zhiyuan-app（知源网盘助手）
- 仓路径：`/workspace/zhiyuan-app`（git main）；520 规则真源 `/workspace/520pro`
- 入口命令：`bash scripts/switch.sh /workspace/zhiyuan-app`（新会话第一条）
- 绑定 520 版本：0.8.89（tag `520/v0.8.89`）；boot_commit=`e520c07`（当前包值，S3 刷包后更新为最新真源 HEAD）
- 当前状态：S0–S4 完工（欠账核销/两仓已推/S4 六件）；S3 刷包 + S6 实名闭环待收
- 未完成交接（≤3）：
  1. S3 唯一一次刷包（pack_boot.sh 四断言已绿，待 `boot_snapshot.sh` 上传）
  2. S0④ `__probe_readonly__` 卡作废（云函数 report 写侧 503，记 CANNOT）
  3. 线上 progress 卡 status 收敛为四枚举（gate_report 红证据 3 张）

## 最近 3 个坑
1. 判据夹具 mock 掉含补丁函数 → 元变异注掉补丁也不红=假绿（病75，已入台账）
2. 交付欠账被还原账本+游标前移隐藏 → 非真核销（S1 重现后逐笔落库销账）
3. zhiyuan 与远端发布线分叉 → merge 不 rebase（rebase 会让已外溢包 evidence 悬空）

## 换项目先读
- 本项目：`docs/COLD_START.md`（冷启动五步 + 复述对齐关卡）
- 520 交接：`/workspace/520pro/docs/handoff_latest.md`（唯一真源）
- 全景：`~/.codebuddy/PANORAMA.md`（装完 520 才有）
- 印记：`~/.codebuddy/ENV_ID.json`（boot_commit/boot_version/pkg_sha256/installed_at）

> 本卡 ≤40 行；换项目先 `switch.sh <dir>`，首屏必须同时见身份卡/印记布尔/最近3坑。
