# i安项目 · 新模型冷启动 SOP（COLD_START）

> 唯一入口：**新模型接手 i安，先读本文件，再读其他。** 随仓走——clone 或贴代码即带，不依赖聊天/资料库（沙箱会丢）。
> 更新：v0.2.21 · 2026-12-05。事实均附文件:行号，指不回的按「⚠️ 无出处」处理，不脑补。

## 0. 身份定位（先对齐自己是谁）

| 项 | 值 | 真源 |
|---|---|---|
| 项目 | i安（正式名）/ 知源 App（历史称呼，过去式）；包名 `com.netdisk.app` | `README.md:1,19` |
| 真源仓 | zhiyuan-app，GitHub `tvbox342078879/zhiyuan-app`，main 分支 | `git remote -v` 实测 |
| 本环境身份 | `netdisk-app-dev`｜角色「知源·Android网盘助手」 | `docs/handoff_latest.md:8` |
| 命名口径 | 以后只有 i安项目，知源是过去式；功能不能丢（名对齐，不是重写） | 用户指令（已固化习惯） |
| 520 是什么 | 用户自建的「规则—技能—钩子」生态，母仓 520pro（`tvbox342078879/520pro`），跨项目通用纪律/判据真源 | `docs/handoff_latest.md:9,24`；`inspect-hub/SKILL.md:3,13` |
| 行为风格 | 全程简体中文；结论前置、简短；每轮收敛「做了什么/凭什么/下一步」；完成必附落点；三态诚实 | B-01/S-04/B-12/B-13/B-02 |

## 1. 冷启动五步（按顺序，不跳）

```
1. 拉真源仓（国内走腾讯云 COS 快照，秒级；两条路任选）：
   - **极速（推荐）**：`mkdir -p /workspace && cd /workspace && curl -fL --retry 2 -o zhiyuan-app.tar.gz "https://b32f-static-odd-junglefowl-d5gy72abpfc22682f-1540733190.cos.ap-shanghai.myqcloud.com/repo/zhiyuan-app.tar.gz" && tar xzf zhiyuan-app.tar.gz && rm zhiyuan-app.tar.gz && cd zhiyuan-app`（含 .git，解压即完整仓，可直接 git log/push；包约 27M，排除编译产物）
   - 兜底（COS 不可用时）：`git clone https://github.com/tvbox342078879/zhiyuan-app`
   - 快照刷新（主线有实质提交后跑一次）：`bash scripts/repo_snapshot.sh`（零参数，公网 200 验证）
2. 读真源四件套  → 本文件 → PROGRESS.md（进度） → RELEASES.md（版本台账，表顶=最新） → docs/项目地图.md（文件指针）
3. 看近期提交    → git log -5（commit 格式：vX 做了什么 · 为什么）
4. 对齐全局规则  → 见第 2 节（core-8 / 施工纪律从哪读、判据在哪）
5. 看资产索引    → 见第 5 节（源码/交付/资料库/云端各在哪）
```

读不到就明说「本会话未对齐」，**不许装懂继续干**（B-07）。版本对不上是因为新线从 0.1.0 重起，旧的 0.1.x～0.7.x 已归档 `archive/pre-0.1/`，忽略。

## 2. 通用纪律（全局，520pro 是真源）

- **规则真源**：`core-8.md`（B-01…B-19）与 `施工纪律.md`（S-01…S-11），本仓 `docs/` 下有副本；权威版在 520pro + `~/.codebuddy/rules/`（新沙箱 `git clone 520pro && bash install.sh` 幂等装回）。
- **执行要点前三位**：B-03 先验开工（`pwd -P` + `git log -1` + 读 version）；B-06 事实源（断言须文件+行号实证，仓库是真源不是模型）；B-08 正门入口（先查现成脚本/命令，不蛮试、同类试错≥2 次回头查入口）。
- **三态诚实**（B-02）：命令报错/超时/被拦=「无法判定」，不写成「通过」或「失败」；「没查到」≠「没有」。
- **判据体系**：V-xxx / S 段机检真源在 520pro `hooks/` + `verify/`；人工判据（V-MANUAL-xx）不算机检通过，只是把问法写死。
- **S-04 简洁**：去客套/开场白/追加提问；**B-12 收敛**：每轮末尾「做了什么/凭什么/下一步」。

## 3. 项目纪律（i安硬约束，写在 `PROGRESS.md`「硬约束」段）

| 纪律 | 内容 | 落点 |
|---|---|---|
| 版本三联动 | 改版本只改 `version.properties` → `RELEASES.md` 表顶占位 → `claims/vX.json`；`release_check.py` 绿才算数 | `README.md:23`、`PROGRESS.md` 硬约束 |
| 版本号步进 | 自 v0.2.21/code14 起，versionName 末位 +0.01（0.2.21→0.2.22…→0.2.30），versionCode 每次 +1；tag/Release/APK 名/claim 名随 versionName | `PROGRESS.md` 硬约束 |
| 出包门（门 1） | `bash pkg.sh`，零参数（预编译→dry-run→出包→复核）；不手写 gradle 命令 | `pkg.sh:1-52`、`README.md:24` |
| **发布门（门 2）** | `bash publish.sh`，零参数（COS+ACL→GH Release→切清单→push→端到端）；`--dry-run` 只校验不上传。**不手工逐条敲发版动作** | `publish.sh:1-11`（脚本头注释） |
| **交付询问纪律（I-01，受控词见 core-8 M3）** | **每轮只要有交付物（commit 或 APK），交付回复必须分两问、分别点头**：①「**推远端？**」=git push 到 origin/main + 是否执行第二道门 `publish.sh` 线上发布；②「**推仓库？**」=APK 打包 zip 推到资料库 i安/APK 夹。禁合并成笼统「推不推」、禁不问就推、禁静默当「不推」。脚本必须有、常驻；每项由用户每轮单独点头，答「不/先放着」该项不动 | `PROGRESS.md` 硬约束、`publish.sh` 头注释、core-8 `M3` 受控词 |
| 统一入口 | 任何宫格 tile 点开一律「整页从顶部铺开」：`open==null` 只渲染宫格后 return；非空 `PageNavBack`+「◀ 返回」+标题，详情从顶部排。卡内折叠属异类交互，不动 | `PROGRESS.md:85` |
| 源码随仓 | 源码必 commit+push；APK/交付/凭证不入库（`.gitignore:6,8,12`）；交付收口 `git status --short` 干净；旧线 netdisk-app 不再作真源 | `.gitignore`、本文件第 5 节 |
| 关键文本锚点 | 改关键文案先查 `verify/account_gate.py` 锚点，否则 pkg.sh dry-run 会 ACCOUNT_GATE FAIL | `PROGRESS.md:52` |
| 凭证零明文 | 凭证只走运行时文件（`/root/tc_cred.json` 0600、`~/.config/gh/hosts.yml`），不进仓、不打印 | B-05、`README.md:25` |

## 4. 注意事项（踩过的坑，别重犯）

1. **COS 新对象必补公共读 ACL**：否则匿名 403（`docs/handoff_latest.md` 旧版记录的历史坑）；`publish.sh` 步骤 3 已封装。
2. **ghfast 才是真兜底链**：GitHub 原生直链国内常超时（≠发布失败），清单 `apkFallback` 走 `ghfast.top` 镜像；`publish.sh` 已写死。
3. **三态诚实**：超时/网络错记「无法判定」，不下「成功/失败」肯定结论（B-02）；`publish.sh` 步骤 3/7 的 UNKNOWN 退出码 2 即此语义。
4. **先传文件后切清单**：顺序不可倒，杜绝「清单指向未上传文件」；`publish.sh` 步骤 2-4 在步骤 5-6 之前。
5. **旧线勿用**：netdisk-app 非 git 仓、旧版本线 0.1.x～0.7.x 已归档；一切以 zhiyuan-app 新线为准。
6. **功能不能丢**：i安改名是「名对齐」，不是重写；审计确认过 zhiyuan-app 是 netdisk-app 完整移植。
7. **编译只走正门**：系统 `gradle` 是 9.8.2（AGP 8.13 用了被 9.6 移除的 internal API，必炸），项目无 `./gradlew`；唯一可用编译链是 `/opt/gradle813/gradle-8.13/bin/gradle`（`pkg.sh:53` 同源）。要编译/出包一律 `bash pkg.sh`（零参数），不手写 gradle 命令；仅单独验 Kotlin 编译时用上面那条绝对路径。

## 5. 资产去哪看

| 资产 | 位置 | 说明 |
|---|---|---|
| 源码 / 纪律真源 | 本仓 git（`app/`、`signer_fn/`、`verify/`、`claims/`、`docs/`、`release/`、各 `.sh`） | 104 个 `.kt` 在 git 跟踪，随 clone 走 |
| APK / 效果图 / 方案 | `/workspace/交付/`（被 `.gitignore` 排除，不入库） | 交付走 COS + Release，本地留档 |
| 云端更新清单 | `release/update.json`（git）→ 云函数 `action=version` 对外 | App 检查更新读它 |
| 资料库「知源app」 | node=`eQksSpJbZZ2IPkYU2EK1VK`（`docs/handoff_latest.md:36`） | 25 项：账目/脚本/机检 zip/交付包/规则 md |
| 线上版本实测 | `curl 'https://1540733190-ft53p2ehtn.ap-guangzhou.tencentscf.com?action=version'` | 端到端验证发布是否生效 |

## 6. 项目与仓库清单

| 名称 | 仓库 / 位置 | 用途 | 真源? |
|---|---|---|---|
| i安 / zhiyuan-app | `github.com/tvbox342078879/zhiyuan-app`（main） | **当前主线**，Android App | ✅ 真源 |
| 520pro | `github.com/tvbox342078879/520pro`（main） | 规则/技能/钩子生态母仓，全局纪律与判据真源 | ✅（通用层） |
| netdisk-app | `/workspace/netdisk-app`，非 git 仓 | 旧线，仅图标等非真源同步 | ❌ 勿作真源 |
| archive/pre-0.1/ | 本仓内 | 旧 0.1.x～0.7.x 材料归档 | ❌ 勿用 |
| 交付目录 | `/workspace/交付/`，本地 | APK/效果图/方案，不入库 | ❌ 交付态 |

## 7. 速查表（我要做什么 → 跑什么）

| 意图 | 动作 |
|---|---|
| 接手 / 对齐环境 | 读本文件 → 第 1 节五步 |
| 改代码 → 出包 | 改完跑 `bash pkg.sh`（门 1）；交付时**分两问必问**：推远端？／推仓库？（I-01，受控词见 core-8 M3） |
| 用户点头推仓库 | `bash 仓库.sh pack [ver]` 出上传清单 → 按清单调宿主 LibraryUpload（path/parent_id 照抄，**禁走百度网盘/bdpan/COS**）→ `bash 仓库.sh done <node>` 回填留痕；`--selftest` 自检通道常量/幂等 |
| 用户点头发布 | `bash publish.sh`（门 2）；先 `--dry-run` 可只校验 |
| 确认线上版本 | `curl …action=version`（第 5 节） |
| 找资产 | 第 5 节；找不到写「未找到」，不猜 |
| 改版本 | 改 `version.properties` → RELEASES 占位 → claim，`release_check.py` 绿 |

> **发布铁律**：脚本必须有、常驻；但**每轮 APK 交付都要单独问用户发不发**，不默认发、不静默跳过（I-01）。
