# iAn 提速包 v1（不是催它快，是砍掉它白等的部分）

## 一 它慢在哪（三层，按耗时排序）

**第一层：构建链本身（分钟级，占大头）**

```
abiFilters = arm64-v8a + armeabi-v7a     → Chaquopy 为每个 ABI 各装一遍 Python，跑两轮
pip { install("pypdf==3.17.4") }         → 每轮都去 PyPI 联网下载解包
buildPython("/root/.pyenv/versions/3.11.1/bin/python3.11")  → 硬编码宿主路径
```

它日志里"arm64-v8a 的 pypdf 已装完，正在跑 armeabi-v7a"就是第一轮跑完、第二轮刚开始。这一段**无法增量、必须联网**，是整个构建唯一没有缓存的部分。

**第二层：三个东西不在仓里，容器一重建就丢**

| 依赖 | 在哪 | 丢了会怎样 |
|---|---|---|
| `local.properties`（含 `irelease.key.dir`、`irelease.cert.fp`） | 被 `.gitignore` 忽略，只在容器本地 | gradle **配置期**就 `error()` 退出——连编译都进不去 |
| `irelease.jks` 签名密钥 | 仓外目录 | debug 构建也要它（C53 壳验签） |
| `CHAQ_PYTHON` 的 python3.11 | `/root/.pyenv/...` | Chaquopy 配置失败或转去下载 buildPython |

我这台机器实测，这三项里两项直接 BLOCK：

```
E1  BLOCK   local.properties 不存在——gradle 配置期会直接 error() 退出
E2  BLOCK   CHAQ_PYTHON 不存在: /root/.pyenv/versions/3.11.1/bin/python3.11
E3  UNKNOWN irelease.key.dir 未配
```

**"想半天然后卡住"有一半是这一类：它在没有报错的地方等，因为失败点在配置期，日志还没开始写。**

**第三层：交互方式（每次几十秒到几分钟，累积起来比构建还磨人）**

- 每轮开工要串跑 `dlv.sh enter` / `dlv_whoami.py` / `canon_check.py` / `dlv_check.py`，四个独立动作；
- 每张单六段固定 + 三行体证据 + `file:line`，文本产出量比代码量大；
- 把"我看进度"当成一次交付，一问一答又消耗一轮；
- 手上要同时对齐 core-8、施工纪律、判定口径卡，每轮都在做一致性演算。

## 二 砍法（收益从大到小）

| 动作 | 现在 | 之后 | 为什么成立 |
|---|---|---|---|
| 只改 Kotlin 时跑 `compileDebugKotlin` | 出整包 15–20 分钟 | 40–90 秒 | 我改的是 .kt，Chaquopy/dex/签名与"能不能编过"无关 |
| 出包时 `-PsingleAbi` | Python 装两轮 | 装一轮 | 仓里 jniLibs 本来只有 arm64-v8a 一个目录，v7a 是预留 |
| `GRADLE_USER_HOME` 挪到持久卷 | 每次首次构建 | 增量 | cwd 在 /tmp，容器重建缓存就没了 |
| pypdf 走 `app/pywheels` 本地 wheel | 每次联网下载 | 0，断网可编 | Chaquopy 支持 `pip { options("--find-links", ...) }` |
| 4 个开工闸合并成 1 条命令 | 4 次调用 | 1 次 | 都是本地脚本，串起来跑即可 |
| 后台跑 + 立刻回报日志路径 | 阻塞等结果 | 启动即回应 | 长任务不该占用一轮对话 |

前两项叠起来，一次"验编译"从 15–20 分钟压到 1 分钟内，这是最划算的一刀。

## 三 落地：一条命令体检，加 `--apply` 才改

```bash
python3 build_fast_setup.py --repo .                 # 只体检，出 diff，不动文件
python3 build_fast_setup.py --repo . --apply         # 改 abiFilters 单 ABI 开关（备份 .bak）
python3 build_fast_setup.py --repo . --apply --with-wheel   # 再连本地 wheel
```

它只碰 `app/build.gradle.kts` 两处构建配置，**不碰业务代码**：

```kotlin
// A1：-PsingleAbi 只打 arm64-v8a；不带参数仍双架构，release 不受影响
ndk {
    abiFilters += if (project.hasProperty("singleAbi")) listOf("arm64-v8a")
                 else listOf("arm64-v8a", "armeabi-v7a")
}

// A2：本地 wheel 优先，默认 --no-index（断网可编、缺包则立即红，不老等）
options(*if (project.hasProperty("pipOnline"))
    arrayOf("--find-links", "pywheels")
    else arrayOf("--no-index", "--find-links", "pywheels"))
```

## 四 交互侧的三条硬规矩（给它，不是建议）

1. **一次只做一件事、只贴一条命令**。别把"体检 + 改配置 + 出包 + 写单"揉成一回合，每揉一次就多一轮思考。
2. **长任务一律后台 + 立即回报**：`nohup … > /tmp/x.log 2>&1 & echo started`，先回"已启动 + 日志路径"，完成通知到了再报 rc。不许在对话里干等。
3. **写单最后做、一次做完**。证据先落盘（`/tmp` 或 `docs/交付/`），单子在任务结束时一次性成稿；纪律要求"一票一单"，不要求"边说边写单"。

## 五 一句总结

它慢不是因为笨，是因为**它每轮都在重付三笔固定成本**：重新装两套 Python、重新在没有报错的地方等失败、重新把纪律验一遍。这三笔都能一次性消掉——消掉以后，它剩下的时间才是真正在改代码。

## 六 落仓责任

`build_fast_setup.py` 由 iAn 自行提交（`verify/` 下的闸类脚本属其仓），提交时附上 `--repo .` 的体检原文；`app/build.gradle.kts` 的改动单独一张单，判据用 `./gradlew :app:assembleDebug -PsingleAbi` 的 rc=0 与包内 `lib/` 只剩 `arm64-v8a` 的 `unzip -l` 输出。
