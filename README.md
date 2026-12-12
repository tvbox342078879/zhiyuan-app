# 知源 App（zhiyuan-app）— 新线真源

> 新线起点：**v0.1.0 / code 1**（2026-12-05）。基线 = 资料库「0.7.105 播放优化版10」全套功能（源码树来自另一模型交接包）。旧 0.1.x～0.7.x 版本线已作废、归档于 [`archive/pre-0.1/`](archive/pre-0.1/)，**勿用**。

## 新模型接手第一步

> **唯一开工入口是 [`AGENTS.md`](AGENTS.md)**（收令→判据→交单三步），一切开工先看它。本页与 `docs/COLD_START.md` 已降级为细节指针，不再自称入口。下面五步是接手后的背景阅读，不是开工门。

```
1. 读 HANDOFF.md      —— 当前状态 / 术语 / 习惯 / 下一步（本文件是导航，不是状态）
2. 读 PROGRESS.md     —— 进度真源：已完 / 在途 / 待办（owner+next+due）
3. 读 RELEASES.md     —— 版本台账：表顶=当前版本，逐版一行「做了啥+为什么」
4. 读 docs/项目地图.md —— 关键文件行号指针、施工约定、凭证路径（零明文）
5. 看 git log -5      —— 最近交付的 commit message（格式：vX.Y.Z 做了什么 · 为什么）
```

读完这五处即可接手，**不要靠猜、不要问用户"版本对不上"**——版本对不上是因为新线从 0.1.0 重起，旧的忽略。

## 这是什么

Android 网盘/资源工坊 App：七步工坊（贴链接→解析→测活→净化→登录→清单→台账→转存）、百度/夸克/UC 网盘真身操作、音乐音源插件、黑名单社区共享、账号邀请体系。Kotlin + Compose + Chaquopy(Python 3.11)。

## 三条硬规矩（违反必翻车）

1. **版本三联动**：改版本只改 `version.properties`（`versionName`/`versionCode`）→ `RELEASES.md` 表顶加一行 → `claims/vX.Y.Z.json`。改完跑 `python3 verify/release_check.py`，绿了才算数。
2. **出包正门**：`bash pkg.sh`（零参数，预编译→dry-run→出包→回填→复核）。不手写 gradle 命令出包。
3. **凭证零明文**：凭证只留路径+键名说明在 `docs/`，明文绝不进仓（B-05）。本机已恢复：`~/.git-credentials`、`~/.config/gh/hosts.yml`、`/root/tc_cred.json`(0600)。

## 关键契约

- 进度真源 `PROGRESS.md`｜版本台账 `RELEASES.md`（表顶=最新）｜交接 `HANDOFF.md`
- 自动更新：`release/update.json`（versionName/versionCode/apkUrl/apkFallback/md5/size/notes）—— APK 走腾讯云 COS 主 + GitHub Releases 兜底，清单走 git + 云函数代理查询
- 黑名单 `~/.codebuddy/blacklist.json`（字符串=按文件名、dict(path)=按路径拦子树）
- `runPipeline(keepBatch)` 别改回 `run()`；PurifyLoginCard 签名尾随 lambda 绑最后形参

## 目录

| 路径 | 作用 |
|---|---|
| `app/` | Android 源码（Kotlin + Python + 资源） |
| `docs/` | 项目地图 / 施工约定 / 凭证路径 / 功能清单 / 构建说明 / 规则(core-8、施工纪律) |
| `release/update.json` | 自动更新清单（App 查询契约） |
| `claims/` | 每版交付校验清单 |
| `verify/` `scripts/` | 机检体系（含 release_check.py） |
| `archive/pre-0.1/` | 旧线材料（README/PROGRESS/RELEASES/交接摘要/凭证说明）—— **勿用** |
