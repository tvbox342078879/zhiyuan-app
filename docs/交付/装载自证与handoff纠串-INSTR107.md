# 装载自证 + handoff 纠串（INSTR-iAn-20261212-107）· 取证与判据

> 真源：`/workspace/520-full`（通用层 18 + 能力层 tvbox 3 = 21 技能；通用层/rules 4 件）
> 取证时间：2026-12-12 09:2x（+08:00）；三态不折叠（B-02 / M-R60）。

## 一、装载点清单（本机所有"技能在这"的目录）

| # | 落点路径 | 目录数 | 说明 |
|---|---|---|---|
| 1 | `/root/.codebuddy/skills` | 77 项（21 真源命名 + 数字ID公众号技能 + README） | 用户级主装载点；本轮已加载 probe-hub 成功 |
| 2 | `/root/.codebuddy/rules` | 2（core-8、施工纪律） | 用户级规则落点 |
| 3 | `/root/.codebuddy-origin/skills` | 6（computer-use/figma/github/gongfeng/sites/README） | 初始副本落点（非真源安装目标） |
| 4 | `/root/.codebuddy/judge/通用层/{skills,rules}` + `能力层/tvbox/skills` | skills/rules 在册 | judge 判定侧副本（随 boot 同步） |
| 5 | `/workspace/zhiyuan-app/boot/skills` + `boot/judge/{通用层,能力层}` | 在册 | 业务仓随仓分发的判定侧副本 |
| 6 | `/workspace/520-full/{通用层,能力层}` | 21 技能 + 4 规则 | **真源**（导出基线，不是运行时落点） |

豆包运行时 `.user_skills`：`find /root /workspace /home -maxdepth 6 -name .user_skills` → **未取到（0 处）**，记「无法判定/本机不存在该落点」，不写 3/21 的推测数。审计侧报的「豆包 .user_skills 3/21」属另一运行时，本机无法实证，如实标注。

## 二、逐项对账（应装 21 技能 + 4 规则）

技能对账（目录存在 + 入口文件 sha256；工程库 foundry-core/pan-registry/tvbox-core 无 SKILL.md，按 manifest.json 比）：

- 应装 21 / 本地存在 20 / **缺 1**：`tvbox-pipeline`（真源在能力层，本地 `~/.codebuddy/skills` 无目录）
- **分叉 1**：`probe-hub`（local `b75a8aba…` ≠ 真源 `429738c0…`）
- 一致 19。

规则 4 件（`/root/.codebuddy/rules` vs `520-full/通用层/rules`）：

- 应装 4 / 本地 2 / **缺 2**：`判定真源.md`、`zh-style.md`（从未进用户级清单）
- **分叉 2**：`core-8.md`（`122034b0…`≠`982d98de…`）、`施工纪律.md`（`d6eb974e…`≠`f09273b7…`）
- 一致 0。

> 分叉点名（令 §2 要求）：probe-hub / core-8 / 施工纪律，三文件与仓内不一致，非"版本旧"笼统带过。
> 补装方案（令 §2 要求，先报后补、不"重装一遍"了事）：① 改安装器支持多落点（见 §五）；② 用 sha256 逐文件校验而非"存在即通过"；③ 分叉文件以真源为准覆盖并留 `.bak`。

## 三、可复算自证命令（令 §1③）

```bash
python3 verify/loadout_selfcheck.py          # 人读：逐条状态 + 汇总
python3 verify/loadout_selfcheck.py --summary-json   # 机读：给判据用
```

判据三条（脚本内实现）：① 每个技能落点存在（21 项目录 + 规则 4 件）；② 入口 SKILL.md/manifest.json 与真源 sha256 相同、软链则指向真源判 EQ；③ 规则 4 件齐。三态：缺/分叉=FAIL，根读不到=UNKNOWN，全齐=PASS。

**实测输出（本轮真跑）**：

```
verdict FAIL
summary {'应装': 25, '一致': 19, '缺': 3, '分叉': 3, '无法判定': 0}
missing ['技能:tvbox-pipeline', '规则:判定真源', '规则:zh-style']
forked  ['技能:probe-hub', '规则:core-8', '规则:施工纪律']
```

自证命令判 FAIL 是**如实反映缺项**，不是脚本故障——隐瞒缺项才记 FAIL（令 §2）。

## 四、handoff 纠串（令 §5.1）

| 项 | 改前 | 改后 | 判据 |
|---|---|---|---|
| §1 身份 | `netdisk-app-dev` + 母仓 `520pro-main` 首屏 | `zhiyuan-app-main`（EVN_ID 真源），母仓降为"只读参照非本仓" | identity：§1 必须出现本仓 env_id，出现别仓身份串=红 |
| 下一步/日期 | 更新 2026-12-04（距今 8 天） | 更新 2026-12-12 + §4 今日主线 | freshness：距今>7 天=红 |
| fails 数 | 无/手写 | `fails=3`（judge_all --summary-json 实跑抄入） | fails：文中与实时数不符=红 |
| 三条判据 | 无 | `verify/handoff_identity_check.py` + `--selftest`（正反例 4/4）+ 挂入 judge_all | 造假的假 handoff 必须红（selftest 反例） |

判据实跑：`verify/handoff_identity_check.py` → PASS 3/3；`--selftest` → PASS 4/4。

## 五、多落点最小改法（令 §2「若安装器也只能装一个落点」）

本轮查：520 仓 `install.sh` 的 `MANIFEST.json` 已声明 `user-skill`/`all` 多目标，但审计侧实测豆包运行时 3/21（install.sh 只认一个目标目录）。最小改法：安装器读一份落点清单（用户级 `~/.codebuddy/skills` + 项目级 `<repo>/.codebuddy/skills` + 运行时 `.user_skills`），逐落点安装后跑本自证命令验收；`doctor`/`install-map` 属审计侧待提交补丁（令 §4 边界），本轮不改 520 仓。

## 六、边界遵守

- 未改 520 仓（doctor / install-map 未动）；未用 `--no-verify`；未改钩子跳闸。
- 缺项如实报出 3 缺 3 分叉 + 豆包落点无法判定；无隐瞒。
- 运行时账本 `boot/judge/.../space-hub/scripts/snapshots/` 未纳入提交。
