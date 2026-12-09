# 身份认领三步（v1.3）

目的：任何时刻问"你是谁、你能改哪"，机器能答、你能自证。做完一次，之后每张单一句话。

## 第 0 步 自检（10 秒，先看现在什么状态）

```bash
python3 protocol/bin/dlv_whoami.py --actor <520|iAn> --repo .
```
输出 `VERDICT=PASS` 才继续；`FAIL` 下面会有一行 `✗ …` 直接说明错在哪。常见两种：

- `✗ 身份错位：环境身份 xxx 不是你的仓` → `ENV_ID.json` 的 `env_id` 没含自己仓名
- `✗ 当前仓不在自己名下` → 你在别人仓里，先 `cd` 回自己的

## 第 1 步 修 ENV_ID.json（只改一处）

把模板拷进仓根覆盖旧文件：

```bash
cp identity/ENV_ID.<工程>.template.json ENV_ID.json
```

要点只有一条：**`env_id` 里必须出现自己仓的名字**（`520pro` / `zhiyuan-app`）。旧值 `netdisk-app-dev`、`repo: local`、"非 git 仓"这类说法与实际不符的，一律作废。

然后重跑第 0 步，必须 `VERDICT=PASS`。

## 第 2 步 每张单写一行 actor

```yaml
actor: iAn        # 或 520
```

`dlv_check.py` 会拒：`BLOCK 交付单不合格 - front-matter 缺字段 actor`。

规则版本从 v1.9 之前的老单不用回头补，**新单一律 v1.3**，另加 `progress_ref: commit:<sha>`。

## 第 3 步 开工与回话各一句

- 开工：贴 `dlv_whoami` 输出的 `ACTOR= / ENV= / VERDICT=` 三行
- 每轮回话首行：`STEP=<清单编号> <标题>`

## 判据（拿去自查，别问我）

| 检查 | 命令 | 合格 |
|---|---|---|
| 身份 | `dlv_whoami.py --actor X --repo .` | `VERDICT=PASS` |
| 单合规 | `dlv_check.py <单>` | `PASS` |
| 进度 | `progress.py --check X .` | `rc=0` |

三条都过 = 你有身份、在清单内、可溯源。
