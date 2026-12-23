# HANDOFF — 交接真源（每次交付更新）

> 2026-12-24 起双档制（D-41 / INSTR-iAn-20261216-087）：现行交接单见 `HANDOVER.md`，历史坑台账见 `KNOWN_ISSUES.md`；本文件保留为 2026-12-05 历史快照，不再更新。

> 更新：2026-12-05 · 新线 v0.1.8 / code 9 · 身份 `netdisk-app-dev`「i安·Android网盘助手」

## 当前状态

- **新线已建立并推远端**：以资料库 0.7.105（播放优化版10）源码树为基线，版本 0.1.1/code2 起算（基线 v0.1.0/code1）。旧 0.7.x 线作废、进 `archive/pre-0.1/`。远端 `tvbox342078879/zhiyuan-app` main 分支，tag `base/0.1.0`、Release `v0.1.0`（引导版）、`v0.1.1`（当前）。
- **v0.1.1 授权码体系整理（用户实测 4 处反馈，本版已修）**：
  1. 中台「发授权码」点开给真签发表单（`MainActivity.kt` 中台 `when(cur)` 的 `"issue" -> SignCard`，非作者仍走 `curLocked` 门禁）。
  2. 权益「授权码升级」重排三区：① 我的配备码（设备号+复制）② 输入授权码 ③ 作者签发区（仅 `RoleGate.canSign` 可见）；等级 chip 改短标签「星耀/钻石/体验/黄金/青铜」防竖排挤压。
  3. 取消「我的等级」的「当前等级」卡，设备号+复制移入配备码区；当前等级状态仍在「账号系统」卡。
  4. 「我的等级」全量改名「权益速览」（宫格/标题/跳转/注释共 7 处）。
- **五期自动更新闭环已完工**（v0.1.0）：云函数 `action=version` 部署 SCF，`curl ?action=version` 返回清单 code 200；`release/update.json` 契约；权益宫格第 12 格「检查更新」+ `UpdateClient`（三态诚实/主备链/md5/FileProvider 安装）；`./pkg.sh` 出包 SHIP_OK。
- **v0.1.8 策略入中台+图标回归（当前，2026-12-05）**：三项 UI 调整——①作者控制台从检查更新页迁出，改为中台「更新策略」小图标格（ConsoleScreen tiles 加 `updatepolicy`，展开 `AuthorPolicyConsole()` 三开关，作者 rightKey「发授权码 / 规则设置」门禁不变，进入读云端、切换写 action=setpolicy、回读覆盖）；②app 图标从"抠盾羽化"回归材料原图整图整图铺满（legacy/foreground 整图、round 裁圆、background 粉底 249,194,193），消除发虚，两工程同步；③网盘转存卡删「网盘转存下载 · 支持作者」标题后缀。出包凭据：md5 `e7c73eba7595e15cf9e6d769de709540`、size 75572068；claim 4/4；account_gate 222/222；SHIP_OK；commit `9cdf0c1` + tag `v0.1.8` 已推远端（remote main=HEAD）；Release asset `zhiyuan-v0.1.8.apk`；COS `zhiyuan-v0.1.8.bin` 公共读 206。**自动更新逻辑审查**：`hasNew = i.versionCode > BuildConfig.VERSION_CODE`，云端 `action=version` 单一最新清单（update.json），任何旧版本都拿同一份最新版、直接跳最新，不做逐版本升级——「不管在哪个版本有新版装最新」逻辑正确。
- **v0.1.7 图标居中+面板修复（2026-12-05）**：用户两处反馈——①图标盾牌偏下：foreground 从"整图铺满被系统安全区裁偏"改为羽化熔接（盾在粉底正中、占比落 66% 安全区、无双层方框），legacy/round 同图，zhiyuan-app + netdisk-app 两工程同步；②"网盘转存/强制更新成果看不到"：根因是写在 `phase==2`（有新版）分支，用户装最新版走 phase3 被隐藏——已把网盘卡+作者控制台提到 `when(phase)` 外所有阶段常驻可见（phase 5/6 下载态除外），强制锁页逻辑不变。出包凭据：md5 `11377a51e88a26431c7c47f80e025e55`、size 75561496；claim 4/4；账号闸门 222/222；history_align 15 动作；SHIP_OK；commit `502fd6c` + tag `v0.1.7` 已推远端；Release asset `zhiyuan-v0.1.7.apk` 206；COS `zhiyuan-v0.1.7.bin` 上传+公共读 206；云函数 version 回传 v0.1.7/code8/md5 一致、3 网盘链接在。**改名审计结论**：zhiyuan 是 netdisk 完整移植（b57315f 基线 0.7.105，80/87 同名 kt 逐字节一致），101kt/23356 行 > 87kt/20943 行，12 项核心功能全在、netdisk 独有 0 个；差异是版本时间差（0.7.111 黑名单2.0），非改名丢失。名对齐仅"知源峰汇"公众号名用户可见（外部实体待用户定），其余内部 id/历史 APK 证据名保留有意。
- **v0.1.6 方案二图标+开屏（历史，2026-12-05）**：按用户给的资料库品牌包重做——①5 档密度图标全换方案二（粉底圆角方+奶白盾+心形 i）：background 粉底 `(249,197,197)`、foreground 整图铺满（盾牌主体约58%<66%安全区）、legacy 整图、round 裁圆；②启动页换材料整图 `App启动页Splash-1024x1536.png`（`drawable-nodpi/ian_splash_bg.png`，CENTER_CROP），替换 v0.1.5 的白底小 logo；③Android12+ 系统开屏图标同步 `@mipmap/ic_launcher`。`netdisk-app` 旧线（材料写死的工程路径，现状知源0.7.111）图标也按同规格同步，但不出包不 publish。出包凭据：md5 `1ee703e543f747440d3b863e2ee8679d`、size 75777136；claim 4/4；账号闸门 222/222；SHIP_OK；commit `6cd47d9` + tag `v0.1.6` 已推远端；Release asset `zhiyuan-v0.1.6.apk` 206；COS `zhiyuan-v0.1.6.bin` 上传+公共读 206；云函数 version 回传一致。
- **v0.1.5 品牌启动页**：新建 `SplashActivity.kt` 作 MAIN/LAUNCHER，白底居中 i安 logo +「i安」+「有爱 · 更安全」，1.5s 淡入进 MainActivity、返回可跳过；`values-v31/themes.xml` 对齐 Android12+ 系统开屏；分享 SEND 仍在 MainActivity 直达不经过开屏。出包凭据：md5 `49142b995217b062f5360f5c3ab46c1b`、size 73857191；claim 4/4；账号闸门 222/222；SHIP_OK；commit `8b7c6c5` + tag `v0.1.5` 已推远端；Release asset `zhiyuan-v0.1.5.apk` 206。
- **v0.1.1 出包凭据**：APK md5 `96fe9203714774a444d248c0aae465e4`、size 73983588；编译 rc=0（58s）；claim 6/6；账号闸门 222/222；`SHIP_OK`；GitHub Release v0.1.1 asset 直链 302→200、size 一致。
- **凭证**：`~/.git-credentials` + `~/.config/gh/hosts.yml`（gh 已登录 tvbox342078879）+ `/root/tc_cred.json`（0600，腾讯云子账号 usrsig-agent）。
- **COS 写权限已恢复（2026-12-05 实查）**：`put_object`/`put_object_from_local_file` 均 OK，主链改回 COS `.bin`。**坑**：`put_object_from_local_file` 上传的新对象默认私有（无 AllUsers:READ），匿名 GET 返回 403；每次上传后必须 `put_object_acl(..., GrantRead='uri="http://cam.qcloud.com/groups/global/AllUsers"')` 补公共读，否则主链 403。v0.1.5 已补并复验 206。`apkFallback` 保留 GitHub Releases（ghfast.top 镜像）。

## 术语（别混）

| 词 | 指什么 |
|---|---|
| 新线 | 2026-12-05 起，v0.1.0/code1 起算，本仓 |
| 旧线 | 0.1.x～0.7.x，归档 `archive/pre-0.1/`，勿用 |
| 基线包 | 资料库「0.7.105 播放优化版10」= 本仓 `app/` 源码 |
| 真源 | version.properties（版本）/ PROGRESS.md（进度）/ HANDOFF.md（状态）/ RELEASES.md（台账） |
| update.json | 部署侧写、App 侧读的更新契约，git 真源，云函数代理查询 |
| 权益速览 | 原「我的等级」，v0.1.1 改名；等级权益一览表在它下面 |

## 习惯（用户偏好，违反会被纠正）

- 全程简体中文；结论前置、不说客套/开场白；每轮末尾收敛「做了什么/凭什么/下一步」。
- **要实测别猜**：报错/超时=无法判定，不给肯定否定结论；"编译未跑"就明说未跑。
- **别跑偏**：用户说百度就别按夸克修；用户说暂停就停。改动前先确认基线。
- 用户不耐烦反复拍板：默认值能定的就定，只在真正分叉处问。
- 用户给效果图/截图＝已认可样式，照着做，不自行改排版。

## 下一步（B-14 带 owner）

1. owner=用户：卸载旧包 code157，手动装 `/workspace/交付/知源-v0.1.1-授权码整理版-debug.apk`（跨 code 降级，Android 拒覆盖，这是最后一次手动）。v0.1.0 用户可直接覆盖（code2>code1）。
2. owner=用户：真机验证 v0.1.1 四处改动——中台发授权码出真表单、权益三区排版、配备码复制、权益速览改名；有问题回传现象。
3. owner=我：真机反馈有问题时按现象定位修，发 v0.1.2（版本三联动 + RELEASES 一行 + HANDOFF 更新 + commit/tag + Release 传 APK + 回填 update.json）。
4. owner=我：冷启动静默查更新（本期先做手动入口）——首页轻提示 + 宫格红点，不弹窗打扰。
5. owner=我：基线未决项（见 `docs/功能清单.md`）——版8/9/10 交互真机回归、qq/kuwo/5sing 取链缺口。

## 凭证路径（零明文，B-05）

| 通道 | 路径 | 状态 |
|---|---|---|
| git/gh | `~/.git-credentials`、`~/.config/gh/hosts.yml` | 已验，gh 已登录 |
| 腾讯云 COS | `/root/tc_cred.json`（0600） | 已验：list_buckets OK，**写权限 AccessDenied** |
| 备份原件 | 资料库「知源app」文件夹 node=eQksSpJbZZ2IPkYU2EK1VK 三个凭证 zip | 本轮自取过腾讯云那份 |

## 施工注意（v0.1.1 踩坑记）

- 改「我的等级」等关键文本时，`verify/account_gate.py` 的 G5/G8/G9 硬闸锚点会过期——本轮已同步为新文本（G5 签发门禁改块形式 `if (RoleGate.canSign(role)) {`，G8/G9 改名权益速览）。**下次动这些文本前先看该文件锚点**，否则 `pkg.sh` 会在 dry-run 阶段 ACCOUNT_GATE FAIL。
- claim 的 needle 必须抄源码真实字面量：标题用的是变量 `rightsOpen!!` 不是字面量，别写 `Text("权益速览"...)` 这种不存在的串。
