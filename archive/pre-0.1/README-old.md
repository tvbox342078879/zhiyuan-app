# 云盘助手 · P0 工程骨架

原生安卓 app（Kotlin + Compose + Chaquopy），把 520pro 已落成的网盘能力组装成产品。

## 已落地（P0 骨架）

| 层 | 内容 | 落点 |
|---|---|---|
| 底座协议 | PlatformAdapter 7 能力 + REGISTRY | `core/` |
| 夸克适配器 | 解析/列文件/转存/轮询/下载/删除/测活 | `adapters/QuarkAdapter.kt` |
| Python 桥接 | Chaquopy 调 pan.py/测活/引流/解析 | `bridge/` + `src/main/python/` |
| 控制权四件套 | 授权码离线验签 + 角色分级 + 规则只读 + 审计 | `control/` |
| 监测众包 | 上报只含哈希+三态，凭证绝不上报 | `monitor/` |
| 8 网盘功能 | 搜索/批量/传输列表/离线缓存/收藏/多账号/用量/预览 | `features/` |
| UI | 角色分界面 Compose | `ui/MainActivity.kt` |

## 构建（已验证可编译）

本环境已装 Android SDK（`/root/android-sdk`，platform 35 + build-tools 35），并用 **Gradle 8.13** 真编译通过（`BUILD SUCCESSFUL`，48 tasks）。产物：`/workspace/交付/云盘助手-P0-debug.apk`（42M，v2 签名，含 Python 3.11 runtime + arm64-v8a/armeabi-v7a 双 ABI）。

```bash
export ANDROID_HOME=/root/android-sdk ANDROID_SDK_ROOT=/root/android-sdk
export GRADLE_USER_HOME=/tmp/gradle-home-clean
/opt/gradle813/gradle-8.13/bin/gradle assembleDebug --no-daemon
```

**关键版本约束**（踩过的坑，勿改）：
- 必须用 **Gradle 8.13**，不能用 9.x——Chaquopy 16 依赖已被 Gradle 9 移除的 `org.gradle.util.VersionNumber`。
- 不用 Room/KSP——KSP 2.2.0-2.0.2 与 Kotlin 2.2 组合报 `unexpected jvm signature V`；审计表改为私有目录 JSONL 只追加文件。
- 全局 `~/.gradle/init.gradle` 曾有拼写错误 `mavelCentral()`，已修为 `mavenCentral()`。
- 仓库镜像配在 `settings.gradle.kts`（腾讯 + 阿里云），用 `FAIL_ON_PROJECT_REPOS` 模式，故不可在 init.gradle 的 allprojects 里再注入仓库。
- **Chaquopy 运行时必须在 `NetDiskApp.onCreate()` 里 `Python.start(AndroidPlatform(this))` 初始化**（P0.3 修复）：漏掉则 `Python.getInstance()` 落到 GenericPlatform，所有 Python 调用（解析/测活/凭证/引流）都抛 `Cannot use GenericPlatform`——cookie 保存只是最先暴露的点，不是凭证模块本身的问题。
- **夸克/UC 根目录 fid 固定是 `'0'`，不是 `'root'`**（P0.4 修复）：`pan.py --pdir/--to` 默认值即 `'0'`。曾从 Kotlin 传 `list("root")`，API 对非法 fid 返回空 `data.list`，被 UI 显示成"目录为空"，误判成网盘空。现 Kotlin 侧默认值+调用点全改 `'0'`，`pan_shim._fid()` 再把 `'root'/'/'/''` 兜底归一到 `'0'`；并给 `cmd_pan_list` 补业务状态判断（`status != 200` 显式报错），登录失效不再被吞成空目录。
- **文件夹必须归一成 `FileKind.DIR` 并支持进/退子目录**（P0.5 修复）：`pan_shim.cmd_pan_list` 按 `f.get('dir')` 返回 `kind='dir'`，但 `QuarkAdapter.parseKind` 漏映射导致全落 `OTHER`，UI 把文件夹当普通文件点、谎报"OTHER 暂不支持预览"。现 `Model.FileKind` 加 `DIR`，`parseKind` 映射 `dir/folder/directory`，`NetDiskScreen` 加目录栈 `dirStack`——点 `DIR` 压栈进子目录、`back()` 弹栈回上级/平台列表，其他类型一律取真直链交系统打开（不再拦截谎报）。

- **下载/预览必须走"Python 侧一步 fetch 到文件"，直链绝不跨进程**（P0.8 修复）：旧实现 Python 取 `download_url` → 把签名 URL 字符串抛给 Kotlin → 系统 `DownloadManager`/`ExoPlayer`/`HttpURLConnection` 重新请求。夸克直链带 `auth_key/token/ork` 且常含未编码空格，跨进程经 `Uri.parse` 后鉴权串被破坏，实测 `403 denied by req auth: invalid url arg auth_key`，表现就是"下载失败"和"PDF 载入失败：<一长串URL>"。正解：`pan_shim.cmd_pan_fetch` 在 Python 进程内取链后立刻用真身 urllib 下载到 app 私有文件（URL 只把空白转 `%20`、其余签名字节不动、带 UA+Referer），HTTP 412/403 明确区分不吞；Kotlin 只拿本地路径——Video/Coil/PdfRenderer 全渲染本地文件，`saveToDownloads` 用 MediaStore 复制到公共「下载」目录。这也正是主流下载引擎"app 内一步下载"的思路。注：真身注释明确机房 IP 会被 CDN 412 拒（换家宽/移动网络），那是无法判定不是文件坏。

版本：AGP 8.13 / Kotlin 2.2 / Gradle 8.13 / compileSdk 35 / Chaquopy 16（Python 3.11）。

## 作者公钥 + 真实 pan.py（P0.1 已补齐）

| 项 | 状态 | 落点 |
|---|---|---|
| 作者 EC P-256 密钥对 | ✅ 已生成，私钥 0600 | `/workspace/交付/author_private.pem`（离线留存）+ `author_public.b64` |
| 公钥烧录 | ✅ 真公钥替换占位符 | `control/LicenseManager.kt` `AUTHOR_PUBLIC_KEY_B64` |
| 离线签发工具 | ✅ 自测验签通过 | `/workspace/交付/issue_license.py` |
| role 接入验签 | ✅ 不再硬编码 AUTHOR；ANDROID_ID 验签，无码降级 GUEST | `ui/MainActivity.kt` + `ProfileScreen` 贴码框 |
| 真实 pan.py | ✅ learn-hub 1685 行原样打包（md5 一致） | `src/main/python/pan.py` |
| pan 适配层 | ✅ 不改真身一行，桥接 Kotlin 字符串接口 | `src/main/python/pan_shim.py`，自检 OK |
| 云端中转 | ✅ 已完成（webhook 临时地址 + 看板） | `monitor/MonitorReporter.kt` |

签发授权码：`python3 /workspace/交付/issue_license.py --device <设备号> --role AUTHOR|USER|GUEST --days 365`
设备号取 app「我的」页显示的 ANDROID_ID；配对自检 `--self-test`。换机/过期/设备不符一律验签失败降级 GUEST。

**私钥安全**：`author_private.pem` 权限 600、存于非 git 目录，绝不入库/回显。迁移新机需连同该私钥 + 内置公钥一致备份，否则已发码全部失效。

## 五页面去演示化（P0.2 已落地，真调用无假数据）

| 页面 | 之前 | 现在（真数据） |
|---|---|---|
| 首页 | 假榜单 + 假上报（固定 demo 设备号） | 真解析 + 真测活三态 + 真上报（用真 ANDROID_ID）；热度榜=公网看板实时聚合（GET webhook API） |
| 网盘 | 6 个写死演示文件 | 真绑 cookie 后调 `pan_shim.cmd_pan_list` 列自己网盘；点文件取真直链交系统播放器 |
| 流水线 | delay 假推进 | 真跑四步（解析/测活/引流/自动转存），到转存为止；预览下载移到网盘页 |
| 控制台 | 4 段写死演示文字 | 真读 `assets/rules` + 真本地审计日志 + 真公网看板统计；授权码显示真签发命令 |
| 我的 | 网盘"未绑定"是静态文字 | 可点弹窗贴 cookie → `cred_store.py` 真存 `~/.codebuddy/`（600）→ 真状态回显；同步开关真开关贡献 |

凭证通道：`python/cred_store.py`（save/has/list_all/clear）+ `control/CredentialStore.kt`（suspend 门面）。cookie 只存 app 私有目录、权限 600、绝不上报；与真身 `pan.py` 的 `_load_pan_cookie` 同路径，真身直接读到，零改真源。

看板：`MonitorReporter.fetchBoard()` GET webhook requests API，只聚合 verdict/来源地，凭证从不入上报。

## 应用内预览（P0.6 已落地，不跳外部 App）

点文件不再 `ACTION_VIEW` 交系统（旧版弹"打开方式"→跳夸克→返回后点不动），改为取到直链后在 app 内全屏渲染：

| 类型 | 方案 | 落点 |
|---|---|---|
| 视频/音频 | Media3 ExoPlayer + PlayerView（原生控制条，HLS 走 DefaultMediaSourceFactory） | `ui/MainActivity.kt` `VideoPlayer` |
| 图片 | Coil AsyncImage 直载 | `ui/MainActivity.kt` `ImagePreview` |
| PDF | 先下载到 `cacheDir`，再用系统 `PdfRenderer` 逐页渲染（翻页按钮） | `ui/MainActivity.kt` `PdfPreview` |
| 其他格式 | 明确提示"暂不支持应用内预览"，不谎称可打开 | `InAppViewer` |

**防盗链坑**：夸克 `download_url` 直接访问会 403，真身 `pan.py:405-406` 下载时强带 `User-Agent`+`Referer`。三处预览已同步带 header（`DL_UA`/`DL_REFERER`）：ExoPlayer 用 `DefaultHttpDataSource.Factory().setDefaultRequestProperties` + `DefaultMediaSourceFactory`；Media3 1.4.1 的 `MediaItem.Builder` 无 `setRequestHeaders`、`Factory` 无 `setDefaultRequestParams`，两个都不存在，别用、Coil 用 `ImageRequest.addHeader`、PDF 用 `HttpURLConnection.setRequestProperty`。漏任一处即为空白/加载失败，不是文件本身问题。

## 交互设计重构（P0.7 已落地）

- **流水线止于转存**：`PipelineScreen.labels` 四步（解析/测活/去引流/自动转存），删掉原第 5 步「下载/播放」及其 `adapter.list`/`adapter.download` 调用。流水线只负责把资源搬进自己网盘，不再碰取直链。
- **预览/下载移到网盘页**：点文件弹 `AlertDialog` 二选一——「预览」= 取真直链后 `InAppViewer` 在线渲染（不落地）；「下载」= 取真直链后交系统 `DownloadManager`，带防盗链 header 落到 `Downloads` 目录（可离线看、系统通知进度）。
- **状态线程修正**：`resolveLink` 改返 `OpResult<String>` 只在 IO 取直链，`msg/preview` 等 Compose state 全在主线程写（避免跨线程写丢刷新）；审计文件写入仍留 IO。
- **下载权限**：`DownloadManager` 写公共 `Downloads` 无需 `WRITE_EXTERNAL_STORAGE`（targetSdk 35 分区存储由系统下载服务代写），Manifest 只需已有 INTERNET。

## 下载/预览 412/403 根因（P0.9 已落地，机制级修复）

**症状**：网盘页点 PDF 预览/下载，两处都报 `HTTP 412: CDN 拒绝本网络出口`。

**根因**：不是网络出口、不是文件坏。取链 API 带 cookie 成功 ≠ 下载 CDN 带 cookie 成功——两道**独立鉴权**。旧 `pan_shim._dl_url` 下载时只带 UA + 根 Referer，**漏了 Cookie**。公开实现 真机实证「逐请求带 Cookie/Referer/UA，直链不再 403」（公开实现）。`pan.py:430-441` 那段「412=机房 IP 拒绝」是**沙箱机房出口**实测，不适用于 APK 所在的手机家宽/移动出口，别再套用。

**修复**（机制级，非补丁）：
- 新增 `python/dl_engine.py`——分片并发下载引擎：全请求头契约（Cookie+Referer+UA）、Range 分片并发（8 路）、不支持 Range 回退单流、每片重试 2 次、失败显式报错不静默换下载器、抓 `X-Quark-Error` 诊断头、日志绝不回显签名 URL。
- `pan_shim._dl_url` 新增 `cookie` 参数并传入引擎；`cmd_pan_fetch` 把已读到的 `ck` 透传（一行打通两道鉴权）。
- 预览/下载共用同一 `fetchLocal` → 同走引擎，一次修复两处。

**自检**：`python3 test_dl_engine.py`（4 项：URL 清洗保签名 / 请求头含 Cookie / 412 诊断头 / 分片边界）全过；`py_compile` 全绿。真机下载是否彻底消失需装机验证。

### P0.10 取链 23018（"download file size limit"）——真根因是 UA，不是大小/网络

- **现象**：真机点文件报「取链失败: HTTP 400 {"code":23018,"message":"download file size limit"}」；小文件（35.mp4）却能预览。
- **误判链**：P0.9 以为下载 412/403 是 CDN 漏 Cookie，改了下载引擎——但 23018 发生在**取链阶段**，`cmd_pan_fetch` 的 `_pan_req` 就被拒，压根没走到下载引擎。修错层，诚实记录。
- **真根因**：`pan.py:182` 的 `PAN_UA` 是普通 `Chrome/120.0.0.0`。夸克 `/1/clouddrive/file/download` 强校验「夸克 PC 客户端 UA」，普通浏览器 UA（含 120/131）一律 23018，与文件实际体积无关。三源实证：[公开实现/src/config.js](https://公开实现) `DEFAULT_USER_AGENT` 注释「实测 Chrome 120/131 均失败」；clawhub batch-downloader「客户端 UA 绕过 size limit」；gopeed 扩展「用 PC 端 UA 绕过 23018」。小文件走 visitor 免登录直链、不过这道校验，故能预览。
- **修复**：`pan_shim.py` 模块加载时运行时覆盖 `_pan.PAN_UA = QUARK_PC_UA`（含 `quark-cloud-drive/2.5.20 ... Channel/395ed7d3`），不改 pan.py 真身一行、保持同源。取链/列目录/下载共用此 UA。自检加回归用例（UA 必含 `quark-cloud-drive`、不得含 `Chrome/120`）。
- **边界**：免费账号下超大文件仍可能被 23018 挡（会员才解锁）——换 UA 后若大文件仍报，是账号等级问题非代码问题；如实告知用户，不谎称"已解决"。

**自检更新为 5 项**（新增 23018 UA 回归），全过；`py_compile` 全绿。

### P0.11 下载 403/412 残留失败——真根因是「失败无自愈闭环」+「陈旧分片污染」

- **现象**：真机下载历史仍见 `HTTP 403：直链鉴权失败` / `HTTP 412：请求头未满足`，用户只能来找作者。
- **纠偏**：历史重试**不会复用旧直链**——`HistoryItem` 只存 localPath/statePath/reason，无 URL 字段；点重试走 START→`cmd_pan_fetch` 重新取链（MainActivity.kt:2043 / DownloadService.kt:124）。早前"旧链签名过期"的归因不成立，诚实更正。
- **真根因**（三处缺口）：
  1. `cmd_pan_fetch` 取链/下载只试一次，403/412 立刻 `_Fatal` 判死，无「重取链重试」——直链签名偶发错配/短时失效无自愈机会。
  2. 鉴权失败后 part 分片 + `.state` 残留，下次 resume 把失效直链的旧片当有效进度复用→合并错文件。
  3. 错误文案只给 HTTP 码，不指路，用户不知道要去云盘重绑 Cookie。
- **修复**（机制级，非补丁）：`pan_shim.cmd_pan_fetch` 加有界自愈闭环——鉴权类失败（`_is_auth_err`：403/412/鉴权/登录态/Cookie）→ `_clear_stale_parts` 清本文件隔离分片目录 + state → 重取链重试**一次**；仍失败返回「请到云盘页重新绑定 Cookie」明确指路；非鉴权错误（如 429）不重试，三态不折叠。`cmd_pan_link`（播放器直链）未动。
- **边界**：Cookie 真过期时重取链也救不了，此时明确指路重绑——这是用户能在 App 内自助的终点；纯接口风控/账号等级问题如实告知，不谎称已解决。
- **自检**：`test_dl_engine.py` 扩到 21 项（新增 3 项：失败清片+重取链+指路 / 重取链成功用户无感 / 429 不重试），全过；`py_compile` 全绿。真机是否消失需装机验证。

### P0.12 加新网盘需改代码——真根因是「取链阶段无统一入口」+ 6 处平台硬编码

- **诉求**：其他网盘是否也有 403/412、一起修；形成统一入口，以后加新网盘不用再改代码。
- **探查结论**（子代理隔离取证）：P0.11 的自愈壳在平台分支**外层**，四平台**下载阶段**全覆盖；缺口在**取链阶段**——① `_is_auth_err` 只文本匹配，漏掉百度 errno（186行）/迅雷 token（238/244行）这类无 HTTP 码的鉴权失败；② `cmd_pan_fetch` 内 `if plat in ('baidu','xunlei')` 双分支，新平台默认掉进夸克分支（最危险）；③ 6 处 `if plat == 'xxx'` 散在取链/下载/预览/删除。UC 下载 403 已实证是出口 IP 拒绝（pan.py:176-181），重试无效——P0.11 对它重试属无害但无效，归"指路"更准。
- **修复**（机制级根治）：`pan_shim.py` 建 `DL_SPECS` 统一下载能力表——每平台一行 `{resolve, referer, ua, unescape_amp, max_seg, alt_ua}`。① `_resolve_dlink` 改查表分发，未注册平台明确报错**不默认落夸克分支**；② `cmd_pan_fetch` / `cmd_pan_dl` 删平台双分支，统一走 `_resolve_dlink`，自愈壳对四平台+新平台一概生效；③ `_is_auth_err` 加结构化 `AUTH|` 标记（resolver 显式标鉴权类），百度 errno 白名单/迅雷 token 打标，HTTP 码文本兜底，429 不误判；④ `_dl_url` / `cmd_pan_link` 的下载头/分片约束改从 meta 读，删 `if plat=='baidu'` 特例；⑤ `cmd_pan_link` 按"有无 referer meta"分支，新平台注册即自动接入预览。破坏性门禁（rm/mv/_write_guard）的平台判断**保留**——那是安全设计非取链分发。
- **新平台接入成本**：Kotlin 层早已闭环（新建适配器 + `Registry` 注册一格）；Python 层从"必改 6+ 处"降为"`DL_SPECS` 加一行 + 写一个 resolver 函数"，自动获得取链+自愈+指路。
- **边界**：迅雷/百度取链真身未在真机验证（登录面板 x_token 提取待验证）；UC 出口 IP 403 真机仍可能出现，届时指路换网络/手动下载，不谎称已解决。
- **自检**：`test_dl_engine.py` 扩到 26 项（新增 5 项：未注册平台报错 / 新平台注册一行即自愈 / 结构化鉴权含百度 errno+迅雷 token / 业务 errno 不重试 / cmd_pan_dl 查表），全过；`py_compile` 全绿；`self_check` 纳入 DL_SPECS 校验。

### P0.13 下载失败用户自助——真根因是「指路文案不可点，用户办不了」
- **诉求**：用户下载失败只能找作者，作者再找开发者。要让用户在 App 内自助修复。
- **缺口**：P0.11/P0.12 的 Python 自愈 + 指路文案（「请到云盘页重新绑定 Cookie」）只给文字，没有可点动作；登录面板 `loginTarget` 状态锁在 NetDiskScreen（MainActivity.kt:827），ConsoleScreen 的中台失败卡够不到。
- **修复**（UI 层，机制级）：① 抽统一下载入口 `launchDownload(ctx,item,action,size)`（MainActivity.kt:1989），重试/继续/暂停/登后自愈共用同一 Intent 模板；② `isAuthReason()`（:2006）仅对鉴权类失败显示【重新登录】，限流等失败不误导用户重登；③ DownloadDetail 失败态按钮改为【重新取链】+ 条件【重新登录】（:2066-2080）；④ ConsoleScreen 独立持有 `loginTarget`+`pendingRetry`（:2296-2297，不跨 tab 耦合），点【重新登录】记下失败项并弹三态登录面板，保存成功自动 `launchDownload(START)` 重取链（:2482-2498），用户无感。
- **边界**：Cookie 真过期时重登是唯一解，面板已就位；纯风控/账号等级问题重登也无效，仍显示【重新取链】指路，不谎称已解决。
- **自检**：`BUILD SUCCESSFUL`（RC=0）；真机链路未验证（登录面板 WebView 提取 Cookie 待真机确认）。

### P0.14 借鉴竞品个人中心 + 新用户注册引导（先搬前两块）
- **来源**：公开实现配置包（`classes.dex` 字符串）——个人中心显示 用户/会员/到期/空间 + 「新用户注册（送1T空间）」按钮；账号接口 `pan.quark.cn/account/info`、`drive.uc.cn/account/info?st=`、`pan.baidu.com/api/quota`（**dex 未逐行反编译，字段结构属推断**）。
- **搬了什么**：① Python `pan_shim.cmd_account_info(plat)`——读本机 cookie 调各平台账号接口，按候选键尽力解析昵称/会员/到期/空间（百度 quota 字节→GB），**拿不到标"未知"不编造**（B-02）；迅雷无接口如实全"未知"。② Kotlin `AccountInfo` 门面 + `AccountCenterSheet` 个人中心弹窗 + 云盘卡已绑定态新增【账号】入口；注册按钮跳**官方注册页**（不接竞品返利链）。
- **不搬什么**：竞品 APP 授权模式（需开放平台 client_id + 第三方扫码组件，属 第三方客户端专属、第三方能否用无法判定）与统一代理下载通道（我方 PythonBridge 已等价）。只借鉴"信息展示"设计，不引入 dex 代码/竞品 client_id。
- **自检**：`test_dl_engine.py` 扩到 29 项（新增 3 项：未绑定报错 / 缺字段标未知+注册链接 / 百度 quota 字节→GB），全过；`py_compile` 全绿。
- **边界**：账号接口字段结构未真机联调，能否解析出真实昵称/会员/空间**无法判定**——解析不到显示"未知"是设计内降级，非失败；注册引导跳官方首页而非带邀请参数的专属落地页（参数需作者提供）。

### P0.15 个人中心"三项未知"根治（真机实测字段 + 双接口合并）
- **症状**：P0.14 装机后截图实证——昵称"彧韫"读到了，但会员/到期/空间全是"未知"；竞品同账号能显示 SUPER_VIP / 2027-04-02 / 696.20GB / 6.00TB。
- **根因**：`account/info`（夸克/UC）**只返回昵称**；会员/到期/空间在**独立接口 `clouddrive/member`**（`drive-pc.quark.cn` / `pc-api.uc.cn`），P0.14 从未请求它，候选键也全猜错。
- **取证（真机实测，非推断）**：用本机 UC cookie 实调三接口——`account/info`→`data.nickname`；`member`→`data.member_type` / `super_vip_exp_at` / `vip_exp_at` / `use_capacity` / `total_capacity`（字节）；竞品 dex 字符串 `user_nickname`/`vip_type`/`vip_expire`/`total_capacity`/`use_capacity` 交叉印证。
- **改法**：`_MEMBER_API` 表登记两平台 member 接口；`cmd_account_info` 双接口独立取数各自降级——昵称从 account/info，会员/到期/空间从 member；新增 `_fmt_expire`（毫秒→日期）/ `_fmt_space`（字节→TB/GB 自适应）；**到期字段随会员等级**（SVIP 用 super_vip_exp_at，普通用 vip_exp_at，杜绝历史假到期）；NORMAL→"普通用户"（真读到非会员，非"未知"）。
- **实测结果**：UC 号读出 `彧韫 / 普通用户 / 2026-04-11 / 181.91GB / 3.01TB`，四项全中。
- **自检**：`test_dl_engine.py` 扩到 31 项（新增 2 项：双接口合并+SVIP到期选对 / 普通号不误用历史到期），全过；`py_compile` 全绿。

### P0.16 借鉴竞品CAS扫码授权（夸克/UC 官方App扫码，替代网页根扫码）
- **来源**：竞品公开实现截图9976（弹窗二维码+"请使用夸克浏览器扫描二维码"+APP授权/手动输入/远程输入）+ dex 字符串。我方旧版扫码=WebView 加载 `pan.quark.cn/` 网页根、扫网页二维码后落到文件页、还要手点"提取登录态"。
- **硬取证（非推断）**：① 用 cv2 解码竞品截图二维码得 `https://su.quark.cn/4_eMHBJ?token=sta…&client_id=532&ssb=weblogin…`；② 实测 `getTokenForQrcodeLogin?client_id=532`(夸克)/529(UC) **无需凭证返 token 200**；③ 把我方新 token 换进该短链仍返"端内登录确认页"；④ dex 有 UC 短链 `su.uc.cn/9_iCI3h?token=`；⑤ `getServiceTicketByQrcodeToken` 未扫码返 `50004001 Query result is empty`；⑥ `account/info?st=` 实测下发 Set-Cookie。
- **改法**：Python 新增 `cmd_cas_begin`（token→二维码短链）/`cmd_cas_poll`（轮询票据三态）/`cmd_cas_exchange`（ticket 换登录态落库，**只认 `__pus`，ctoken 是 CSRF token 假票也下发、绝不算登录**）；Kotlin 新增 `CasAuth` 门面 + ZXing 二维码 Bitmap，`CloudLoginSheet` 扫码 tab（夸克/UC）改为进面板即出二维码 + 2s×90 轮询，官方App扫码确认→自动换登录态→onSaved 落库，百度/迅雷无 CAS 回退原网页扫码。
- **自检**：`test_dl_engine.py` 扩到 32 项（新增 QR短链构造+轮询WAIT/TICKET+只认__pus不认ctoken），全过；`py_compile` 全绿；真 token 实测 begin 拿二维码+poll 返 WAIT 符合未扫码预期。
- **边界（如实）**：竞品依赖淘宝登录 SDK 的 `QrScanActivity`，我方用公开 client_id 走同协议、未使用该 SDK；`__pus` 是否随真 ticket 下发、跨设备扫码是否放行、UC 短链是否仍有效——**真机未验证，拿不到如实报错不编造**（B-02）。真机扫码失败则退回账密/Cookie tab。

### P0.17 百度/迅雷官方 App 扫码授权（四平台扫码统一，去掉网页手点提取）
- **来源**：竞品公开实现截图 9978（"请使用百度网盘扫描二维码"）/ 9979（"请使用迅雷扫描二维码"）。我方旧版两家扫码=WebView 加载网盘网页根 + 手点"提取登录态"，与竞品"本地二维码+官方App确认"体验不一致。
- **硬取证（非推断）**：① cv2 解码竞品截图二维码——百度得 `wappass.baidu.com/wp/?qrlogin&sign=…`，迅雷得 `i.xunlei.com/center/account/personal/qrcode-login/?client_id=XW-G4v1H72tgfJym&scope=user pan sync offline&user_code=…`；② 百度 `getqrcode?lp=pc` 实测返 sign，`qrbdusslogin?bduss=` 实测下发 BDUSS/PTOKEN/STOKEN，`channel/unicast` 未扫码时长轮询挂起（符合预期）；③ 迅雷 `POST device/code`（client_id=竞品公开值）实测返回 `verification_url` 与竞品截图二维码**逐字一致**、`expires_in=120`/`interval=2`；④ `device/token` 假 code 返 `invalid_argument`（非 `invalid_client`），证明无需 client_secret，纯本地可做、不引入竞品 dex/SDK。
- **改法**：`pan_shim` 新增 `_qr_http`（POST form+Set-Cookie 收集）与两组协议函数——百度 `_cas_baidu_begin/poll/exchange`（getqrcode→wappass 二维码→unicast 三态→qrbdusslogin 验 BDUSS 落库）、迅雷 `_cas_xunlei_begin/poll/exchange`（device/code→确认页二维码→device/token 轮询→access_token 存 x_token）；三个 `cmd_cas_*` 按 platform 分派，夸克/UC 原逻辑不变。`CloudLoginSheet` 扫码 tab 四平台统一走本地 ZXing 二维码+自动轮询，删掉百度/迅雷 WebView 手点提取分支（账密/Cookie tab 保留兜底）。
- **自检**：`test_dl_engine.py` 扩到 33 项（新增百度/迅雷 QR 构造+三态轮询+BDUSS 必验+x_token 落库），全过；`py_compile` 全绿。
- **边界（如实）**：百度二维码限"手机百度/百度网盘 App 摄像头扫码"（图库选图不被允许，来源 nest.moe 实测），需两台设备或本机摄像头；百度 unicast 是长轮询未扫码会挂起至超时，UI 显示"等待扫码"属正常；迅雷 access_token 是否直接等价于 pan 真身所需 x_token、跨设备扫码是否放行——**真机未验证，拿不到如实报错不编造**（B-02）。真机扫码失败则退回账密/Cookie tab。

### P0.18 百度 errno=-6 假绑定根治（用户真机反馈：显示成功绑定但目录为空）
- **现象**：手贴 Cookie 与扫码都显示"成功绑定"，进目录报 `列目录失败：百度列目录业务失败(errno=-6)`。
- **取证**：实测 `pan.baidu.com/api/list` 空 Cookie / 假 BDUSS 均返回 `errno=-6`，即服务端判"未登录"；旧 `doSave` 只要写文件成功就报"已保存"，`has()` 只判文件非空——**绑定成功是假象**。`getqrcode` 下发的 BAIDUID 被 `_cas_baidu_begin` 丢弃，`qrbdusslogin` 未带 BAIDUID，换到的登录态不完整。
- **修复**：① `_cas_baidu_begin` 把 BAIDUID 随 token 透传，`poll` 带进 TICKET，`exchange` 带 BAIDUID 调 `qrbdusslogin`；② `exchange` 与手填 `doSave` 落库前必须探活（列根目录），-6 直接报错不落库、不报成功；③ 新增 `cmd_verify_login` + `CasAuth.verify` 供 UI 探活；④ 手贴 Cookie 去 `Cookie:` 前缀/Set-Cookie 属性并强制校验 BDUSS；⑤ errno 表补 -6，文案含"登录态无效"触发失败卡【重新登录】。
- **自检**：`test_dl_engine.py` 34 项全过（新增 BAIDUID 透传、qrbdusslogin 带 Cookie、探活失败不落库、cmd_verify_login 拦截 -6）；`py_compile` 全绿；gradle `assembleDebug` rc=0。
- **边界（如实）**：真机扫码确认后 BAIDUID 配套是否足以拿到 pan 域有效登录态，需装机复测；若仍 -6，说明手机端点确认未完成或账号受限——App 现在会明确报错而非假装成功（B-02）。

### P0.19 百度扫码"绑定后仍扫不了"回归修复（用户真机二次反馈：贴 CK 能拉目录，扫码不行）
- **现象**：手贴完整 Cookie 能列目录；P0.18 版扫码 exchange 仍失败——"授权成功但登录态无效"。
- **根因**：`_cas_baidu_begin` 把 BAIDUID 透传给 `qrbdusslogin` 请求，但 `exchange` 落库 ck **只拼响应 Set-Cookie（BDUSS/PTOKEN/STOKEN），漏并 BAIDUID**；探活 `errno=-6` 被正确拦截，故表现为"扫码扫不了"，而手贴 CK 带全 BAIDUID 能过。测试桩把 `_baidu_my_list` stub 成恒真，掩盖了此回归。
- **修复**：① `exchange` 落库前把透传的 BAIDUID `setdefault` 并入 ck（不覆盖响应新值）；② `begin` 加 body 中 baiduid 兜底读取（个别响应不放 Set-Cookie）；③ 自检探活桩改为"缺 BAIDUID 即 -6"，并加落库 ck 必含 BAIDUID 的回归哨兵——再次漏并即红灯。
- **自检**：`test_dl_engine.py` 34 项全过；`py_compile` 全绿；gradle `assembleDebug` rc=0，APK md5 与产物一致。
- **边界（如实）**：新扫码 ck 现在与手贴 CK 字段等价（含 BAIDUID）；真机扫码确认后的有效性仍需装机验证，失败 App 会显示具体 -6 原因。

### P0.20 百度扫码按公开实现已验证做法（用户三次反馈"改了又不行，看公开实现的"）
- **做法转变**：停止在上版基础上堆协议，改为反编译公开实现 `spider.jar`（classes.dex）逐条取证其百度扫码实现，按已验证协议对齐。
- **硬证据（dex 字符串实证）**：公开实现用 `getqrcode?lp=pc&qrloginfrom=pc` → `channel/unicast?channel_id=` → `qrbdusslogin?v=<v>&bduss=<v>`，并用正则 `BDUSS=([^;]+)` 从响应 cookie 提取。
- **三个根因（我此前全错）**：① **二维码内容错**——我拿 `wappass.baidu.com/wp/?qrlogin...` 自己 ZXing 编码，百度 App 扫了不认；官方 `getqrcode` 直接返回 `imgurl`（二维码图片），公开实现展示的就是它。② **换票参数错**——我只带 `bduss=`，公开实现带 `?v=<v>&bduss=<v>`。③ `getqrcode` 漏 `qrloginfrom=pc`。
- **修复**：① `begin` 返回官方 `imgurl` 作为二维码内容（兜底 wappass 页），Kotlin 侧百度改用 Coil `AsyncImage` 加载网络二维码图片、其余平台仍 ZXing；② `getqrcode` 补 `qrloginfrom=pc`；③ `exchange` 换票 URL 改 `?v=<v>&bduss=<v>`；④ 自检加三条回归哨兵（禁自拼 wappass、必官方 imgurl、必 `?v=&bduss=`）。
- **自检**：34/34 全过、`py_compile` 全绿、gradle rc=0、APK md5 一致。
- **边界（如实）**：官方二维码图片需联网加载（Coil），断网时显示失败提示可刷新；真机扫码确认后落库有效性仍需装机验证。

### P0.21 百度个人中心"三项未知"根治（用户真机反馈：扫码能登录但个人中心无信息）
- **根因**：P0.14 百度账号信息只接了 `api/quota`（只有 used/total），昵称/会员字段根本没有数据源 → 恒"未知"。公开实现 其实还有第二个接口 `rest/2.0/xpan/nas?method=uinfo`，返回 `baidu_name`/`netdisk_name`/`uk`/`vip_type`，我此前只读了 quota 就下了"百度无独立账号接口"的错误结论（P0.14 注释为证）。
- **取证（本地真 cookie 实测）**：`quota` → `used/total`；`uinfo` → `baidu_name=彧彧网盘, uk=1100645580551, vip_type=2`。改前 `cmd_account_info('baidu')` 实跑输出 `未知/未知/未知/1.42TB / 10.00TB`，改后输出 `彧彧网盘/超级会员/未知/1.42TB / 10.00TB`。
- **修复**：`_MEMBER_API['baidu']` 接 uinfo；`cmd_account_info` 百度分支从 uinfo 取 `baidu_name`/`netdisk_name`/`uk` 作昵称、`vip_type` 按 0/1/2 映射普通/VIP/超级会员，空间仍取 quota；**到期 uinfo 实测无此字段，如实标"未知"不编造**（B-02）。
- **自检**：测试桩 26 改为按 URL 分派（uinfo 返回昵称+vip_type，quota 返回字节），新增 vip_type=2→超级会员断言；34/34 全过、`py_compile` 全绿、gradle rc=0。
- **边界（如实）**：到期字段百度 web 接口未提供，个人中心恒"未知"属真实无数据、非故障。（**此结论后被 P0.22 推翻**：membership 接口实有到期。）

### P0.22 百度到期"未知"根治 + 空间差异说明（用户真机反馈：夸克四项全显，百度缺到期/空间）
- **用户反馈**：夸克个人中心四项齐全；百度用户/会员已显（P0.21 生效），但「到期」「已用/总量」仍"未知"。
- **到期根因（实测推翻 P0.21 结论）**：百度到期**不在** quota/uinfo，而在 `rest/2.0/membership/user?method=query` 的 `reminder.svip.leftseconds`（剩余秒）+ 顶层 `currenttime`（当前秒）。本地真 cookie 实测 `leftseconds=18621026, currenttime=1795663768` → 到期 `2027-06-29`。业内公开做法（baiduwp-php `Account.php` 同款），非臆造。
- **空间差异（如实，三态不折叠）**：本地真 cookie `cmd_account_info('baidu')` 空间实测有值（1.42TB/10.00TB）；用户真机仍"未知"——真机扫码落库的 cookie 字段构成与本地手贴不同，**具体原因无法判定**（拿不到真机 cookie，B-02）。代码侧 quota 取数路径与公开实现一致，未改动；本次补 `current_product.detail_cluster` 兜底会员。
- **修复**：`pan_shim.py` 新增 `_BAIDU_VIP_API`，百度分支独立请求 membership 取 `leftseconds+currenttime` 算到期；解析失败不影响其余字段（三接口独立降级）。改后本地实测四项全出：`彧彧网盘/超级会员/2027-06-29/1.42TB / 10.00TB`。
- **自检**：测试桩 26 加 membership mock + 到期日期断言；34/34 全过、`py_compile` 全绿、gradle rc=0。
- **边界（如实）**：真机空间若仍"未知"，需用户提供其百度 cookie 字段清单才能定因；到期取的是「当前时间+会员剩余秒」，与百度 App 展示口径一致。

### P0.23 百度空间"未知"根治——UA 才是真根因（P0.22 悬案破掉，按公开实现重建 Android UA）
- **用户反馈**：到期已修好显示真值，唯「已用/总量」仍"未知"，"照着公开实现的搞"。
- **破案（控制变量实测）**：固定仅 BDUSS（扫码落库 cookie 无 STOKEN），只切换 UA——
  - Windows UA（原 `BAIDU_UA`）→ quota `errno=-6`，total/used 无值；
  - Android UA（标准 Android UA）→ quota `errno=0`，`total=10995116277760/used=1556045613190` 有值。
  - 且仅 BDUSS 时 uinfo 仍 errno=0、membership 仍有 reminder——**完美解释真机"用户/会员/到期都有、唯空间未知"**：三者只有 quota 对 UA 敏感。
  - 排除项：`clienttype=1&app_id=250528` 在 Windows UA 下仍 -6，非参数问题；STOKEN 换取接口（gettemplatevariable 等）纯 BDUSS 也 -6，非缺 STOKEN 可补。
- **修复**：`pan_shim.py` 新增 `BAIDU_ACCOUNT_UA`（Android 13），`_fetch_account_json` 对百度（`ref==BAIDU_REF`）用该 UA；列目录/取链等其他路径不变。模拟"仅 BDUSS 扫码落库"实跑 `cmd_account_info('baidu')` 四项全出（含空间 `1.42TB / 10.00TB`）。
- **自检**：新增回归哨兵（quota 请求 UA 必须含 Android，防改回 Windows），35/35 全过、`py_compile` 全绿。
- **边界（如实）**：此修法不依赖扫码落库带 STOKEN，只要 BDUSS 有效即可读空间——与公开实现 Android 环境一致；真机装机验证为准。

### P0.24 宝藏·知识库板块（把修复过程沉成可溯源 SOP，长期知识库）
- **诉求**：App 单独开一个板块，把百度修复全过程写成 SOP，分开写（用户/会员/到期/容量/扫码登录/目录加载等），以后每次修复都留痕、可溯源，形成专业知识库。
- **形态（用户拍板）**：底部独立第 6 个 tab「宝藏」（与首页/云盘/工坊/中台/权益平级，**不进中台**）；点进去第一屏是图标格（仿中台 4 列 `ConsoleTile`），首位高亮图标「云盘」带 9 条角标，其余灰显待建；点云盘进第二屏（平台切换 + 9 条百度 SOP 卡片）；点条目进第三屏五段时间线（① 症状 ② 根因 ③ 修复 ④ 验证 ⑤ 证据锚点）。
- **实现**：新增 `ui/TreasureScreen.kt`（`SopEntry` 数据类 + `BAIDU_SOPS` 9 条 + 三层 Compose 页面），`MainActivity.kt` 的 tabs/dispatch/`NavGlyph` 各接一处（宝箱矢量图标，非默认"我的"图形）。
- **可溯源纪律（对应 B-18）**：每条 SOP 五段齐全，证据锚点写「文件+函数 / README P0 编号 / 交付 APK 名」；精确 commit sha/行号施工时从 transcript 回填，**不靠记忆编造**。9 条对应：BD-01 扫码官方 imgurl、BD-02 errno=-6 探活、BD-03 BAIDUID 补全、BD-04 统一取链、BD-05 uinfo、BD-06 vip_type、BD-07 membership 到期（纠 P0.21 误判）、BD-08 Android UA 容量、BD-09 失败自愈。
- **扩展位**：夸克/UC/迅雷平台 tab 留占位，其余分类图标灰显；后续修复按同模板追加一条 SOP 即可，无需改页面结构。

### P0.25 知识库升级为「可照抄 runbook + 自动安装脚本」（用户反馈"教程看不懂，要人和机器都能照抄"）
- **诉求**：五段叙述只讲"为什么"，照着做不出来；改为编号操作步骤（含代码片段+预期）+ 一键修复脚本 + 验证命令期望，人和机器都能直接照抄。
- **页面**：`TreasureScreen.kt` 的 `SopEntry` 扩为 `SopStep(text/code/expect)` 列表 + `checks` + `fixedIn`；详情五段重构为 ① 症状根因 ② 操作步骤（编号卡+代码块+✓预期）③ 一键修复脚本（幂等✓）④ 验证（命令+期望+断言）⑤ 证据锚点。列表卡加「脚本」角标（点按直接复制 applyCmd），详情顶部「复制整条」导出完整 Markdown，`CodeBlock` 点按复制。
- **脚本真身**：新增 `scripts/apply_sop.py`——声明式 `SOP_PATCHES` 表（9 条各登记 marker 幂等检测 + ops + checks + steps），命令 `list`/`show`/`verify`/`apply`（支持 `all`、`--dry-run`）。op 三型 `swap`/`after`/`before` 文本全部与 `pan_shim.py` **逐字一致**，可回退可应用。三态诚实：APPLIED/SKIP / NOT_APPLIED / UNDETERMINED（锚点缺失不硬改）/ FAILED。原子写 + `.sop.bak` 备份，零明文凭证。
- **机制级验证（非已修复态空跑）**：`test_reproduce.py` 把 9 条补丁从源码逆向回退 → 逐条 apply → verify，9/9 全部 PASS，证明补丁表可从零复现全部修复；当前真机源码 `verify all` 亦 9/9 PASS、`apply all --dry-run` 全 SKIP（幂等）。
- **注意**：Kotlin 页 steps/checks 与脚本表 SOP_PATCHES 一一对应，改一处须同步两处（否则页面与脚本脱节）。

### P0.26 补齐夸克/UC/迅雷 SOP + 对照公开实现修掉两处未修问题（19 条知识体系）
- **三平台 SOP 10 条**：夸克 QK-01..04（扫码落地下载页→官方 CAS 四步、账号双接口 member 字段、取链 23018 换 PC UA、账密 tab WebView UA）、UC UC-01..02（同构 CAS client_id=529、member.data 毫秒单位）、迅雷 XL-01..04（OAuth Device Code Flow RFC8628、expires_in=120/interval=2、x_token 来源、轮询上限）。证据取会话实测（errno/字段/数值/竞品 dex 字符串）+ 源码文件行号，逐条标注。
- **对照公开实现发现的「还没真修好」两处，本轮一并修**：
  1. `CloudLoginSheet.kt:settings.userAgentString` 账密 tab 硬编码 Chrome/120 浏览器 UA——扫码链已按 QK-03 修，账密链没同步，取链仍报 23018。改为按平台分派：quark/uc 用 quark-cloud-drive/2.5.20 PC 客户端串（QK-04）。
  2. `CloudLoginSheet.kt` 轮询上限硬编码 90×2s=180s，但迅雷 device/code 实测 expires_in=120s——二维码过期后仍空转 60s。改为 `pollMax = if (plat=="xunlei") 60 else 90`，超时文案随之动态算分钟（XL-04）。
- **脚本扩到 19 条**：`apply_sop.py` 新增 `LOGIN_KT` 目标文件，QK-04/XL-04 的补丁落在 Kotlin 源码（ops 逐字逐行）；`test_reproduce.py` 升级为按 file 分组、每组独立临时文件回退复现——19/19 PASS（SHIM 17 条 + Kotlin 2 条），`verify all` 19/19 PASS。过程中抓出并修正三处 ops 缺陷：XL-01 marker 与 ops 错位、多条 after/before 空插入、XL-04 只改 while 未覆盖 pollMax 定义行——均非已修复态空跑能发现。
- **页面**：`TreasureScreen.kt` 新增 QUARK_SOPS/UC_SOPS/XUNLEI_SOPS，`sopsOf(platform)` 按 tab 分发，首页角标显示 19 条，去掉"待建"占位。四平台 tab 均可点开看完整 runbook。
- **验证**：`py_compile` 全绿、`gradle assembleDebug` RC=0（第一次因多余 `}` 编译失败，已修正）、`verify all` 19/19、回退复现 19/19。

### P0.27 全量过程 SOP 落到 7 板块（41 条知识体系，可溯源）
- **诉求**：全量查看做 app 全过程，把 SOP 落到具体板块，没有的板块自己新建；所有都要带验证、别写出错的。
- **取证**：三路子代理隔离扫 35936 行会话 jsonl（账号授权权益 / 下载工坊社区 / UI 中台搜索），全部强证据——症状+实测根因+源码行号+会话 L 号，只写亲眼见到的，未找到的（品牌图标制作、分享/上传独立踩坑、搜索仅方案未施工）如实不写。
- **板块与条目（新增 22 条，总 41）**：账号 AC-01..03（凭证 0600/真 ANDROID_ID/三态登录）、会员 MB-01..03（RoleGate 四级/Tier 分离签到/云账本）、下载 DL-01..05（一步 fetch/CDN 双鉴权/分片续传/前台 Service/线程档位）、授权 AU-01..03（ECDSA 签核/云端 signer/换机）、工坊 WK-01..03（资源卡复制删除/TIM 群聊/工坊改名）、更多 MO-01..05（Chaquopy 初始化/fid 归一/DIR 目录栈/中台合并历史/悬浮导航）。云盘板块仍是四平台 19 条。
- **两类 SOP 机制（关键，诚实不造假）**：① **补丁型**（BD/QK/UC/XL 共 19 条）——有「未修复→已修复」逐字 swap，可回退复现；② **验证型**（新增 22 条）——功能是新写的、没有坏值可回退，`apply` 返回 `NOOP`（绝不往源码插伪哨兵，那会破坏 Python 语法/伪造修复），证伪靠 `checks` 真实断言。两类统一 `verify <id>` 命令。
- **单一数据源**：Kotlin 页 22 条由 `gen_kotlin_sops.py` 从 `apply_sop.py` 的 `SOP_PATCHES` 直接生成（checks/steps/domain/title），页面与脚本一一对应（P0.25 纪律）；生成器内置断言校验——抓出并修正 4 处跨文件 check（MB-02/DL-02/DL-05/WK-02/MO-04）写错文件的问题，非人工目检能发现。
- **页面**：`TreasureScreen.kt` 7 板块角标全可点（原 6 个"待建"填实）；云盘板块内保留四平台 tab，其余板块直接列 SOP；详情五段不变；返回文案通用化。
- **验证**：`py_compile` 全绿、`verify all` 41/41 PASS、回退复现 19/19 补丁型 PASS（验证型跳过，靠 verify 断言）、`apply all` 补丁型全 SKIP + 验证型全 NOOP；源码 md5 未变（测试只动暂存区）；`gradle assembleDebug` RC=0。

### P0.28 全局悬浮方向盘 NavPad（统一所有页面的返回/翻页）
- **诉求**：图中指出两处返回设计不合理；后期各板块还会新增类似内容，所有「带走返回」的设计都不方便操作。全 app 统一一个**可拖动的方向键悬浮按钮**：上下翻页、左右回退、中心显示位置数据。
- **单一真源**：新增 `ui/NavPad.kt`——`NavPadHub.Actions(label/up/down/back/forward)` + 栈式管理（底层页面先注册、覆盖层后入栈、退出自动 pop 回落）；`NavPadEffect(actions)` 页面只描述自己的四个动作，不再各画一套「← 返回」；`NavPadHost()` 在 `AppShell` 全局只挂一次（P0.27 MO-05 悬浮导航的实体化）。
- **交互**：可拖动、左右边缘吸附、双击中心收起/展开；▲▼ 上下、◀ 回退、▶ 前进；中心显示位置数据（云盘 `L层级`、宝藏 `序号/总数`）；无动作的键灰显不可点。
- **接入页面**：① 云盘 `NetDiskScreen` —— 新增 `forwardStack` 使 ◀ 回上级 / ▶ 前进成对，替代目录内文字返回；② 宝藏 `TreasureScreen` —— 详情页 ▲▼ 上下篇 SOP、◀ 逐级回退、中心 `idx+1/size`，替代两处文字返回。两处旧文案改为方向盘提示（不删可点入口的语义，只统一到悬浮键）。
- **边界（诚实）**：播放器 / 阅读器 / 登录面板 / 移动选择器等是独立 `Dialog` 浮层，系统 window 盖在悬浮键之上且自带关闭/返回键，方向盘不接管这类临时弹窗——统一的是**页面级**导航，不是所有弹窗；真机手感（吸附阈值、层级栈在快速切 tab 时的回落）需装机确认。
- **验证**：`gradle assembleDebug` RC=0（首个编译因 `NavPad.kt` 漏 `Text` import 报 `Unresolved reference`，补 `androidx.compose.material3.Text` 后通过）；APK md5 7fa0f0d8cf33c0a11aba3c29f2ee8661。

### P0.29 阅读/面板/历史/打开方式/格式五修 + 方向盘全页历史栈
- **① 点文件=预览**：`MainActivity.openFile(f)` 按格式分派——图片/文档(PDF·DOCX·TXT)→应用内预览、视频/音频→流式播放、压缩包/其他→提示走水晶面板下载；`MainActivity.kt:1531` 从 `downloadFile(f)` 改为 `openFile(f)`，下载只走水晶面板「下载」按钮。DOCX 由 `doc_reader.py` 的 `zipfile`→`word/document.xml`→`w:t` 抽正文（应用内渲染，非二进制乱码）。
- **② 水晶面板三段式**：`opTarget` 弹窗重排为「主操作（阅读·下载两列渐变大按钮）→ 文件管理（详情·重命名·分享·移动四列网格）→ 危险操作（删除红条）」；新建/上传回云盘页顶部工具栏，面板内不再重复；角色门禁沿用 `RoleGate`。
- **③ 方向盘全页历史栈**：`NavPad` 从栈式改为**单一激活模型**（`NavPadHub.set`，页面 `SideEffect` 覆盖，修掉栈式 replaceTop 误改顶层的隐患）；新增 `AppNav` 基座持有全局 tab 历史栈（◀ 回退 / ▶ 前进，主页↔云盘↔中台↔宝藏都入栈）与页面滚动条（▲▼ 真滚动一屏 420px，clamp 到 [0,max]）；云盘/宝藏用各自 `NavPadEffect` 覆盖成目录层级/SOP 上下篇；中心位置数据同步（N/6、L层级、序号/总数）。
- **新2 下载历史详情**：`HistoryItem` 加 `size`/`mime`/`savedPath` 三字段（JSONL 向后兼容 `optLong/optString` 默认值）；下载提交时按真实扩展名写入；历史卡显示「格式·大小·进度条·存储路径」，详情弹窗同字段齐备。
- **新3 打开方式加下载目录**：已完成文件点开不再直接 `ACTION_VIEW`，先出自建 `OpenWithSheet`（系统应用 / 下载目录 / 详情）；`openDownloadDir` 用 `MediaStore.Downloads.EXTERNAL_CONTENT_URI` 打开系统下载目录，失败逐级回退到文档本身。
- **新4 格式错误根治**：`DownloadSupport.kt` 旧实现把 `FileKind.DOC` 全部写死 `application/pdf`，导致 docx/xlsx/pptx/txt 落盘后被系统当 PDF 打开而格式错误。新增 `mimeOf(name, kind)` 按真实扩展名取 MIME（`MimeTypeMap.getMimeTypeFromExtension`），解析不到才按 kind 兜底（DOC 不再写死 PDF）。
- **验证**：`gradle assembleDebug --offline` 最终 RC=0、BUILD SUCCESSFUL（中间三次失败逐一修复：KDoc 中 `*/` 提前闭合注释、openFile 前置引用局部函数、`getParentDocumentId` API 不存在）；`apply_sop.py verify all` 41/41 PASS、0 FAIL（新增改动未让既有 SOP 断言回退）。APK md5 26c3d8dcab5b9697809ab2b5a5083f3a。
- **需真机确认**：新4 各机型 MIME 关联打开是否正确、新3 下载目录直达在各 ROM 的落地深度、方向盘 ▲▼ 滚动步长手感。

## 打包前必填（作者机操作）

1. ~~作者公钥~~ ✅ 已烧录（见上）。
2. `MonitorReporter.ENDPOINT` — 云端地址已填 webhook 临时地址；7 天后需续或换永久云（腾讯云云开发/Cloudflare Workers）。
3. `RuleVault.verifySignature` 的期望指纹 — 作者签名 sha256（规则签名盾，未启用）。
4. ~~真实 pan.py~~ ✅ 已打包（见上）。
5. ~~role 验签~~ ✅ 已接入（见上）。

## P0.11（下载提速 / 断点续传 / 进度可见 / 移动删除 / 角色说明）

- **下载引擎 v2**（`dl_engine.py`）：分片 8→16；每片独立 part 文件；后台线程每 0.3s 把「已下/总量/状态」原子写 side-car `dl_<id>.state`（`DL|done|total`，完成写 `DONE`）。一个 part 目录同时服务提速、断点续传、进度显示三处，不是三套实现（S-02）。
- **断点续传**：Kotlin 缓存文件名从「时间戳+fid」改为按 fid 稳定命名；resume 时 part 大小吻合即跳过已完成片；直链每次重取（1h 时效），用 total 校验一致性。
- **进度可见**：Kotlin 轮询 state 文件 → 确定进度条 + `pct · 已下/总量 · 速度`；视频播放器加 `mm:ss/mm:ss` 时间文本；PDF 翻页改半透明悬浮底栏 + 左右滑动切页。
- **移动 / 删除**：移动为四层新增（`pan.py` 真身无此命令，shim 用底层 `_pan_req` 实现 `/1/clouddrive/file/move`，防环 BFS 限深 8/500 项）；删除复用真身 `cmd_pan_rm` 门禁；两者均 `RoleGate.canDelete/canMove`（AUTHOR/USER）可见，UI 二次确认。文件项「⋯」与操作弹窗均接入。
- **角色与升级说明**：「我的」页加 GUEST/USER/AUTHOR 功能对照表 + 「设备号→作者签发→粘贴授权码」升级指引，权限解锁在 app 内可见。
- **自检**：`python3 test_dl_engine.py` 8 项全过（新增 state 原子读写、续传 part 判定、mv 能力）；`py_compile` 全绿。

**验证边界**：真机下载速度受单账号 CDN 并发上限约束，分片翻倍不保证线性提速；换账号/网盘文件被改用 total 校验兜底、不一致重下；移动防环在极端深目录依赖服务端错误兜底；GUEST 看不到删除/移动/控制台属设计如此。

## P0.12（流式预览 / 线程档位 / 历史记录 / 暂停续传）

- **流式预览**：视频/音频先走 `cmd_pan_link` 只取直链+请求头（LINK|base64(url/ua/ref/cookie)，空白只转 %20 不破签名），Kotlin 用 `DefaultHttpDataSource.setDefaultRequestProperties` 带 Cookie/Referer/UA 边下边播、秒开不等整文件；失败自动回退本地落地。图片/PDF 仍落地渲染（PdfRenderer/Coil 需随机访问整文件）。App 与参考实现同网络出口，靠补全请求头契约而非"换网络"解决 403/412。
- **线程档位**：`dl_engine.download(chunks=..)` 不再写死，`cmd_pan_fetch` 第 4 参透传；「我的」页 8/16/32/64 档位，默认 16；GUEST 锁定默认，USER/AUTHOR 经 `RoleGate.canChangeThreads` 可切（存 SharedPreferences）。
- **历史记录**：`HistoryStore` 两条 JSONL（preview/download，应用私有目录），GUEST 可看、USER+ 可单删/清空（网关 `canViewHistory`/`canClearHistory`）；下载历史进详情读 state 显示进度。
- **暂停/续传**：`dl_engine.pause(state_file, on)` 标志 + 分片循环每块检查，暂停保留所有 part、state 写 `PAUSE` 不写 DONE；Kotlin `cmd_pan_pause` 控制，继续时 `resume=True` 从各片已下字节续（非整片跳过）；下载完成回填 MediaStore uri，详情页「打开所在文件夹」跳系统下载目录。

**自检**：`python3 test_dl_engine.py` 11 项全过（新增 pause 标志切换、chunks 透传、cmd_pan_link LINK 契约）；`py_compile` 全绿。

**验证边界**：流式 Range 逐请求带全 header 需真机验证，个别 CDN 若拒 Range 会自动回退落地播放；线程档位翻倍不保证线性提速（单账号 CDN 并发上限）；暂停靠进程内标志，App 被杀后续传仍靠 part 文件+state 恢复。

## P0.13（全屏 / 手势 / 流畅 / PDF 目录）

**诉求**：文档没全屏、视频无全屏按钮且卡顿、音量与快进要手势+增强、PDF 要 WPS 式翻页与目录树。

**机制**
- **全屏**：`InAppViewer` 进入时 `WindowInsetsControllerCompat.hide(systemBars)` + `setDecorFitsSystemWindows(false)`，退出恢复；四类预览统一；标题栏加「全屏 ⛶」按钮（视频/音频/图片/文档），全屏态留「退出全屏」。
- **流畅（机制级）**：流式秒开的同时后台用现成 `cmd_pan_fetch` 16 分片预取到本地；Media3 从 `DefaultHttpDataSource` 换成 `DefaultDataSource.Factory(ctx, http)`——同一播放器同时吃 http 直链与 file 本地；轮询 `state=DONE` 且本地文件就绪后 `setMediaItem(file)` 并 `seekTo(keep)` 保留进度，无缝切本地流畅播放。预取失败静默、继续流式。缓冲 `DefaultLoadControl(20s/60s/2s/5s)` + `prioritizeTimeOverSize`。
- **手势/音量**：播放器上叠一个 `detectDragGestures`，按主轴区分——竖向每 24px 一档调 `STREAM_MUSIC` 音量、横向每 60px ±5s 快进快退；`LoudnessEnhancer` 挂 `audioSessionId`，滑条 0–100 → 0–20dB 响度增强；底部常显时间/音源标识/音量条。
- **PDF WPS 式**：`detectTapGestures` 点左半屏上一页、右半屏下一页（每次严格一页、首尾不越界），长按弹目录；左右滑动仍可切页。目录用 `pdf_outline.py`（pypdf 离线读 outline → base64 JSON 树，层级 `OutlineNode`），`PdfOutlineRepo` 解析；无书签/无 pypdf 回退 6 列页码网格，不卡死。pypdf 3.17.4 由 Chaquopy pip 打进包。

**自检**：`python3 test_dl_engine.py` 13 项、`python3 pdf_outline.py` outline 层级+页码解析，全过；`py_compile` 全绿。

**验证边界**：响度增强真机听感、手势与原生控制条是否抢事件、切本地瞬间的进度衔接——三项需装机确认；目录依赖 PDF 自身是否带书签，无书签只能页码跳。

### P0.30 预览静默落地 + 阅读器按文件名判格式 + 真实下载路径回填（三修，带回归）

用户真机视频取证：点文件仍显示 `0%·0B/1.3MB` 像下载、DOCX 阅读吐 `PK/[Content_Types].xml` 乱码、详情大小 0B 且路径是 `/data/user/0/...` 私有缓存。P0.29 换 MIME 没治到点上——三处真根因逐条修：

- **① 预览静默落地（观感=下载）**：`fetchLocal(f, silent=true)` 不再预置 `DL|0|size`、不启 `startPoll`、不更新 `dlProg`；只有真下载才显示进度百分比。预览只显示「载入中…」，落地后直接进阅读器，不写下载历史。
- **② 阅读乱码（真根因=判定，非格式/MIME）**：缓存文件 `destOf()` 落的是无扩展名 `dl_<hash>`，`doc_reader.read_doc` 旧代码靠 `path.endswith('.docx')` 判格式 → 永不命中 → 按文本读 ZIP 字节吐 `PK`。改为 `read_doc(path, name)` 用网盘原始文件名判 docx/txt，缺失时 ZIP magic（`PK`）兜底；`.doc/.xlsx/.pptx` 给明确提示不吐乱码；Kotlin `DocTextViewer` 传 `item.file.name`。回归：新增「无扩展名缓存+文件名」「ZIP magic 兜底」两条自检。
- **③ 下载详情/路径**：`DownloadSupport.publicPathOf` 查 MediaStore 把 `content://` 转真实公共路径 `/storage/emulated/0/Download/名`；下载完成回填 `savedPath`+真实文件大小（不再是写死的 `Download/名` 假值和 0B）；卡片/详情只显示真实路径，旧记录无精确路径明说、不露私有缓存；「下载目录」按钮按文件名查 MediaStore 文档 uri，用 `EXTRA_INITIAL_URI` 让文件管理器高亮定位到具体文件，失败回退集合根/直接打开。

**验证**：`gradle assembleDebug --offline` RC=0；`python3 doc_reader.py` 自检 PASS（txt/docx/无扩展名缓存/ZIP 兜底四场景）；解码后正文提取 PASS×2；`apply_sop.py verify all` 41/41 PASS、0 FAIL。APK md5 `e6ff15ef6ca6b505cc0cae929083ab7a`，54,830,145 字节。

**验证边界（需真机）**：① 点 DOCX 进阅读器是否只显示「载入中」无进度条；② 文档正文是否正常中文、目录是否可跳；③ 详情大小/路径是否正确、「下载目录」能否高亮定位到文件（部分 ROM 不支持 EXTRA_INITIAL_URI 会回退直接打开）。

### P0.31 阅读三主题 + 下载详情收敛 + 视频取链兜底与切集（三修）
- **阅读美观**：`MainActivity.kt` 新增 `READ_PALETTES`（纸质默认浅底深字/护眼米黄/夜间深底），`InAppViewer` 顶栏加主题循环钮，`ViewerGlassButton`/`PdfPreview`/`DocTextViewer` 全部跟随主题配色，改掉此前清一色 `VIEWER_BG` 深底白字的割裂感。
- **下载历史收敛**：删「打开方式」里的「下载目录」按钮（详情已有真实路径）；「打开所在文件夹」此前误发 `ACTION_VIEW */*`（与「系统应用」同指令，故表现一样）改为调 `openDownloadDir` 真跳 Downloads 目录并按文件名高亮；详情路径支持长按复制；三按钮改渐变玻璃大卡片 `OpenWithCard`。
- **视频预览**：`StreamLinkRepo.fetchWithFallback` 主路失败自动走 alt 备用 UA 通道（抗 23018/412）再回退本地；`PlayerScreen.buildPlayer` 只附非空 Cookie/Referer（空 Cookie 被部分 CDN 当无效鉴权拒）；播放页顶部栏加 ⏮/⏭ 切集（同目录视频循环，真机可见——全局方向盘是 Activity 浮层会被 Dialog window 盖住，故不注册到 NavPad）。
- **验证**：`gradle assembleDebug --offline` RC=0、BUILD SUCCESSFUL in 27s（首次因 `.background(if 返回 Brush/Color 两种类型)` 类型不匹配失败，改统一 `pal.barBg` 纯色后通过）；`apply_sop.py verify all` 41/41 PASS、0 FAIL。APK md5 `090893b55e8f9b13fc069774d826686a`，54,838,668 字节。
- **验证边界（需真机）**：① 阅读器顶栏主题钮三态切换（纸质/护眼/夜间）；② 「打开所在文件夹」是否真跳下载目录（ROM 差异：不支持 EXTRA_INITIAL_URI 会回退 Downloads 根）；③ 视频点开即播成功率、alt 兜底是否生效、⏮/⏭ 切集。

### P0.32 百度下载 403 根因：CDN errno 诊断 + 下载 UA 拆分（带回归）

用户真机：能进网盘、能看到文件、取链成功，唯独下载 403，重绑 Cookie/重扫码都无效。取证确认故障在**下载 CDN 阶段**而非登录态（登录态失败会卡在列目录/取链）。

- **① errno 说真话（机制级·确定正确）**：`dl_engine.classify_http` 旧代码把所有 403 一律报「Cookie 或签名无效/过期」，误导用户反复重绑。现在读 403 响应体解析百度 CDN errno：`31326`=防盗链命中（下载 UA 不符）/`31360`=直链过期（dlink 约 8h）/`31362`=签名错误（`&amp;` 未还原），给精准文案；非 JSON/无 errno 回退旧兜底，三态不折叠、不回显签名 URL。
- **② 下载 UA 拆分 + 有界回退（有依据·待真机证实）**：旧代码 `DL_SPECS['baidu'].ua=BAIDU_UA`（浏览器 UA）被取链和下载共用。百度开放平台文档写下载头 UA 必填、示例 `pan.baidu.com`，行业工具实证浏览器 UA 下载百度 dlink 必 403。拆成三值独立：`resolve_ua`=浏览器 UA（取链 API 正常，不动）/ `ua`=`pan.baidu.com`（下载 CDN）/ `ua_fallback`=浏览器 UA；下载走 `ua`，`cmd_pan_fetch` 鉴权失败清旧片重取链后第二次用 `ua_fallback` 再试一次，两个都失败弹窗带已解析 errno 精准指路。取链流程与现有自愈壳不动。
- **验证**：`python3 test_dl_engine.py` **40 项全过**（新增 5 项：errno 诊断多码+非JSON回退、UA 三值独立哨兵、下载头 UA、自愈回退换 UA、取链 UA 未污染）；`pan_shim.self_check()` OK；`py_compile` 全绿；`apply_sop.py verify all` 41/41 PASS。
- **验证边界（诚实·需真机）**：「下载 UA 必须 pan.baidu.com」是最可能候选、依据官方文档+行业实证，**未经本机真机证实**（浏览器网页端自己下载也是浏览器 UA）。所以设计成第一步先让 errno 说真话：装机后下一个文件，若仍失败弹窗会直接显示 errno 数字（31326/31360/31362），据此一次修到位，不再靠猜。31360 由现有自愈（重取链）覆盖。
- **构建/交付**：`gradle assembleDebug --offline` RC=0、BUILD SUCCESSFUL（Chaquopy UP-TO-DATE 后经解包 `app.imy` 内核验：`dl_engine.pyc` 含 31326/31360/31362/pan.baidu.com、`pan_shim.pyc` 含 resolve_ua/ua_fallback，确认新代码入包）。APK `知源-百度403errno诊断与下载UA拆分-debug.apk`，md5 `6a238be7bb5a2dfd040fcb335d30aee1`，54,838,668 字节。

### P0.33 真机 11% 卡死根治：并发钳制 + 通道文案 + 续传无反应（三修·带验证）

用户真机视频：第5期 1.17GB 下到 11%（144MB）转「已暂停」，并发显示 **301/301**；第4期失败红字 `errno=31326 防盗链/UA 不符` 但前半句却写「请重新绑定 Cookie」自相矛盾；点「继续下载」没反应。

- **① 并发钳制（机制级·根治 11% 卡死）**：`dl_engine.download` 旧代码 `ceiling = len(bounds)`，百度 4MB 分片对齐后 1.17GB 切 301 片 → **301 线程全开**，必然触发百度 CDN 风控（真机 11% 转 PAUSE 的典型形态）。新增 `concurrent_ceiling(nparts, chunks) = max(1, min(分片数, 线程档位))`，分片边界不动、只在途数受限于用户档位（8/16/32/64）。`AdaptiveLimiter` 以此为 ceiling 与初值。
- **② errno 文案分流（修红字矛盾）**：`pan_shim` 新增 `_cdn_errno_hint(plat, r)`，仅百度识别 31326/31360/31362 为「通道类故障」，最终文案改为「百度下载通道被拒（X）：非登录态问题，重绑 Cookie 无效；请稍后重试…」，不再误导用户反复重登；其它 errno/平台仍走原鉴权指引。
- **③ 续传无反应（DownloadService）**：`onStartCommand` 旧代码 `if (jobs[hid]?.isActive == true) return`，而暂停走 Python 侧标志、外层 job 协程可能仍 active → 点「继续」被直接吞掉。改为续传时先 `old.cancel()` 再起新 job，state/part 全保留、`dl_engine` 从断点接。
- **验证**：`python3 test_dl_engine.py` **43 项全过**（新增 3 项：并发钳制 5 组边界、errno 分流平台/码隔离、端到端 31326 文案不提重绑 Cookie）；`py_compile` 全绿；`gradle assembleDebug --offline` RC=0、BUILD SUCCESSFUL。解包 `app.imy` 内核验：`dl_engine.pyc` 含 `concurrent_ceiling`、`pan_shim.pyc` 含 `_cdn_errno_hint`，确认新代码入包（排除 Chaquopy UP-TO-DATE 假绿）。
- **验证边界（需真机）**：① 大文件并发数应显示 ≤ 档位（如 32），不再 301/301，且不再 11% 卡死；② 若仍失败，红字应为「通道被拒…重绑 Cookie 无效」而非矛盾文案；③ 点「继续下载」应从断点续传而非无反应。
- **构建/交付**：APK `知源-并发钳制与通道文案修复-debug.apk`，md5 `bac7b3d9bae11d7df5b3991ade96bf93`，54,838,668 字节。

### P0.34 三路硬隔离 + 参考实现降级单流：回退假 UA、根治"下不完"、源头定界

用户反馈：改下载把登录也带坏的耦合必须根治，"登录/下载/观看各走一条路，源头把界限定死"。取证：11-24 会话 L23600/L23633 实证「取链 UA 与下载 UA 字符串完全相同（都是 Chrome 120）」才是能下版本；31326 真含义=百度风控码(hitcode 104/119)，头号诱因单片超 5MB，上轮"要求 pan.baidu.com"是单测 mock 出的假因果。

- **C 三路硬隔离（源头定界·机制级）**：`pan_shim.py` 定义四个独立命名常量——`BAIDU_AUTH_UA`(登录)/`BAIDU_RESOLVE_UA`(取链)/`BAIDU_DL_UA`(下载)同值浏览器 UA、`BAIDU_ACCOUNT_UA`(账号)独立 Android UA；`BAIDU_UA` 保留为兼容别名（登录函数体一字未改）。新增 `lane_guard.py` AST 静态守界机检（不执行真身/不联网）：验四常量独立、下载 UA 非 pan.baidu.com、DL_SPECS 无 ua_fallback、`_dl_url` 无 ua_override、三路引用本路常量、降级判据在位，退出码 0/1。
- **A 回退假配置**：`DL_SPECS['baidu'].ua` 从 pan.baidu.com 改回浏览器 UA、删 `ua_fallback`；`_dl_url` 删 `ua_override` 假回退分支；`cmd_pan_fetch` 自愈简化为「403→清片重取链→再试」（UA 始终一致）；31326 文案改为实话「风控拦截：分片超5MB/请求头不一致/直链过期（非登录态）」，不甩锅 UA、不叫重绑 Cookie。
- **B 引擎三招（治"下不完"）**：`dl_engine.py` 新增 `should_fallback_single()`——分片模式一片未成(done=0)且致命通道错(风控/403)时清旧片、降为单流重试一次（无并发/无分片，绕开分片风控，慢但下得完；已下过字节不降级，保留续传）；`is_permanent_channel_err()` 明确 403/412/风控/签名为永久错、不进 THROTTLED 重排队轰炸；沿用并发钳制 `concurrent_ceiling`。
- **验证**：`python3 test_dl_engine.py` **45 项全过**（新增 2 项：引擎三招判据 11 组边界、守界机检集成；改写 35/35b/35c/34 适配回退）；`py_compile` 全绿；`pan_shim.self_check()` OK（真身 1685 行不变，登录能力完好）；`lane_guard.py` OK；`gradle assembleDebug --offline` RC=0、BUILD SUCCESSFUL。解包 `app.imy` 内 pyc 确认 `should_fallback_single`/`is_permanent_channel_err`/`BAIDU_AUTH_UA`/`BAIDU_RESOLVE_UA` 入包（排除 UP-TO-DATE 假绿）。
- **验证边界（需真机）**：登录态保持原样（未改登录函数体）；同一大文件重下若仍报 31326，应走降级单流（慢但能下完），红字说实话不甩锅 UA；中途暂停点继续仍从断点接。
- **构建/交付**：APK `知源-三路隔离降级单流-debug.apk`，md5 `a906d8f8bd5e101689c64d7dbf27adee`，54,838,668 字节。

### P0.35 通用防劫持 net_guard（DNS over HTTPS，三路共用）
- **需求**：DNS 劫持把域名解析到错误 IP → 取链/下载/CAS 扫码莫名失败；用户要求"防劫持做到通用层"，且三路（取链/下载/登录）都该覆盖。
- **机制**：新增 `net_guard.py`——运行时替换 `urllib` 底层 `socket.getaddrinfo`，用 DoH（`doh.pub`，实测可达）拿真实 IP 建连，**SNI/Host 仍用原域名**（TLS 证书校验不破）。装在 `pan_shim.py` 顶部一次，覆盖取链/下载/CAS 三路 urllib；真身 `pan.py` 的 `urlopen` 自动被覆盖，**pan.py 一行不改**（md5 `0abe46b0...` 前后一致）。
- **三态**：DoH 成功→真实 IP；失败/超时→退系统 DNS；可重入闸 `in_doh` 防 DoH 自身请求递归爆栈；域名→IP TTL 缓存 300s 不拖慢分片。WebView 账密不走 Python，平台无法覆盖（登记例外）。
- **验证**：`test_net_guard.py` 7 项 + 主套件第 40 项；真实 HTTPS 经 guard 握手 0.10s 成功；`lane_guard.py` 增防劫持守界绿；48 项全过；编译 RC=0、解包 pyc 含 `in_doh`/`doh.pub`。
- **交付**：APK `知源-通用防劫持DoH-debug.apk`，md5 `054a5ba5dbff2ced75bf5085c84c19d5`。

### P0.36 下载引擎底座 4 机制 + 6 网盘取链接入
- **底座 4 机制**（`dl_engine.py`，取证 `@取链端点取证报告`）：`verify_coverage`（合并前查分片缺口，防错位坏文件）、`resume_by_fingerprint`（前 2 片各 64KB 与服务端比对，默认关故不接主流程）、`is_stalled`（45s 零进账看门狗，重排队未完成片）、`is_auth_expiry_err`（401/403/410 鉴权时效单独口径）。
- **6 网盘接入**：`share_parser.py` 加 123/115/139/光雅/蓝奏/蓝奏优享分享正则；`pan_shim.DL_SPECS` 加 6 resolver（真实端点）；Kotlin `NetDiskApp` 注册 6 个 `NetDiskAdapter(id)`。
- **诚实边界（重要）**：沙箱实测这 6 家**只能拿到分享页，拿不到直链**——123 需 JS 动态 shareKey/token、蓝奏需 HopGuard 算 `acw_sc__v2` Cookie、115/139/光雅需登录 token/额外参数。resolver 一律返回**明确 ERR 指引**（说清缺什么），不臆造 URL、不默认落夸克分支、不假绿。登录凭证接进 `ck` 后改对应 resolver 即可激活，无需重写取链。
- **验证**：48 项全过（新增第 42 项 6 resolver 明确 ERR + 分享正则）；`lane_guard` 绿、`pan_shim.self_check()` 绿、真身 md5 一致。


### P0.37 6 家解锁登录 + 凭证路径错配根治
- **问题**：P0.36 把 6 家写进 `CredentialStore.PLATFORMS` 时设为 `supported=false`，UI 显示"未接入"灰卡、卡片不可点，用户无法登录 → 无法验证下载；用户反馈"你把界面锁着我如何登录"。
- **修复**：`CredentialStore.PLATFORMS` 6 家全改 `supported=true`；`CloudLoginSheet.loginUrlOf()` 补 123/115/139/光雅/蓝奏/蓝奏优享官方登录 URL，新增 `hasCasLogin()`——无 CAS 的平台默认落到 Cookie tab（可手贴），账密走内嵌 WebView。
- **凭证路径错配根治**：真身 `pan.py::_load_pan_cookie()` 的 else 分支把非夸克/UC/迅雷/百度一律读 `.quark_cookie`。不改真身（登录红线），在 `pan_shim.py` 加 `_EXTRA_PLATS` + `_load_ck(plat)`，6 家从 `cred_store._path(plat)` 读各自 cookie 文件，替换 8 处读取点。实测 `cred_store.save('123', ...)` → `_load_ck('123')` 命中 → `cmd_verify_login('123')` 返回"已保存，待下载验证"（不假探活）。
- **交付**：APK `知源-6家开放登录可验证-debug.apk`，md5 `01c3cf6b02caba1b600707921272f8c1`，54,839,212 字节；全 11 dex 解包确认 `hasCasLogin`/`123pan.com`/`ilanzou.com`/6 家中文名入包。

### P0.38 百度 App 直链签名算法层（公开实现 getAppShareUrl 同款，纯函数离线对齐）
- **增量边界（三态诚实）**：盘点证实百度 7 条登录/取链机制我方**全已接**（P0.18–P0.23/P0.32），无重复施工空间；公开实现唯一我方没有的相关能力是 `7.22修复包/lib/pan/baidu.js::getAppShareUrl` 的**分享文件 share/list 双 sha1 直链**。与我自己网盘 `filemetas` 取链场景不同、非替代关系。
- **落地**：`pan_shim.py` 新增纯函数 `_baidu_app_sha1/_baidu_app_bduss/_baidu_app_sign/_baidu_app_list_url`——双 sha1（`sha1(sha1(BDUSS)+uid+SALT1+time+devuid+SALT2)`，常量逐字对齐 `baidu.js:483/492-499`）、BDUSS 正则（`:486`）、objectToQuery（`:501-513`，`|`→`%7C`）。**不改真身 pan.py（md5 `0abe46b0...` 不变）、不改已修好的 `DL_SPECS['baidu']`、不联网、不写假实现**。
- **验证**：golden 由 node 跑公开实现原版公式生成（非 Python 自证）：`RAND=757fc2ce0328aaa95c791affc0554613efce9559`；单测断言签名精确匹配 + 三字段敏感性（BDUSS/uid/time 任一错即失配）+ URL 11 个 query 片段 + `%7C` 编码。`test_dl_engine.py` **49 项全过**、`py_compile` 全绿。
- **未闭合（如实）**：uid 需联网取 `mbd.baidu.com/userx/v1/info/get`，真取链需真 BDUSS + 分享 shareid/uk/fsid/randsk——沙箱无真凭证，只验证算法层，接入真取链待真机。


### P0.39 公开实现 全搬：天翼/阿里取链接入 + 139 命名修正
- **来源**：用户"以上全做，公开实现的全搬"。两路 dex 深挖（40 条有出处 / 0 无出处，`ali_tianyi_forensics.md` 已归档云端）**推翻盘点初判**——阿里/天翼协议不在 JS 层而在 `spider.jar` dex，两家均可函数级还原。
- **天翼（电信 189）**：`pan_shim._tianyi_sign`（MD5 `AccessToken=&Timestamp=&dt=1&fileId=&shareId=`，逐指令对齐 `merge/b/l::h`+`merge/m/I::a`）+ `_tianyi_my_dlink`（真端点 `api.cloud.189.cn/open/file/getFileDownloadUrl.action`，头 accesstoken/signature/timestamp/sign-type=1）。golden 由 node 跑公开实现原版公式生成（`c65ce64894c41e0f288697f6e78ec37c`），非 Python 自证。
- **阿里**：`_ali_my_dlink` 落地分享链真实端点（`get_share_token` + `getVideoPreviewPlayInfo`，头 x-share-token/X-Canary）；凭证解析 `_ali_token`。**边界如实**：access_token 首登依赖第三方中转 `api.oplist.org`（本地无法闭合）、"原画"路径 `merge/F/a.c/d()` 无明文端点——缺 token 明确 AUTH，标无法判定，不臆造。
- **139 命名修正**：`139` 走 `yun.139.com`（中国移动和彩云），历史误命名"天翼云盘"；真正的天翼是 `cloud.189.cn`（电信）。改为 139="移动云盘"、新增 `tianyi`="天翼云盘"，避免两个同名卡片。仅改显示名，plat id/凭证路径不变。
- **接入**：DL_SPECS 注册 2 家（`_resolve_dlink` 自动分发）、`cred_store` 加 `.tianyi_cookie`/`.ali_cookie`、`share_parser` 加阿里分享正则、UI 三处（CredentialStore.PLATFORMS / NetDiskApp Registry / CloudLoginSheet loginUrlOf）加 2 家、`_EXTRA_PLATS` 统一探活跳过分支（新增平台自动覆盖）。
- **验证**：`test_dl_engine.py` **51 项全过**（新增 3 项：天翼 MD5 golden+顺序敏感+无凭证 AUTH、阿里凭证解析+无 token AUTH+分享识别、DL_SPECS 注册）；`lane_guard` 绿、`self_check` 绿（12 平台）、`py_compile` 全绿、真身 `pan.py` md5 `0abe46b0...` 不变。
- **未闭合（如实）**：两家真取链需真登录 token（天翼 accessToken+Cookie、阿里 access_token），沙箱无凭证只验算法层/端点构造；真机登录有效性待验。
- **交付/入包验证**：APK `知源-12平台全搬dex取证-debug.apk`，md5 `d19a696b8015ce45168feba02df4c382`，54,839,311 字节。解包 `app.imy` 读 pyc 常量池确认 `_tianyi_sign`/`_tianyi_my_dlink`/`_ali_my_dlink`/`_ali_token`/`_baidu_app_sha1` + DoH 5 家备选全部入包；11 dex 扫 `tianyi`=3/`天翼云盘`=2/`移动云盘`=1（139 改名生效）。注意：编译「48 tasks 1 executed 47 up-to-date」须解包验 pyc 防假绿，已验。


## 纪律（已固化在代码）

- 三态诚实：dead 删 / unknown 留，不折叠（`probe_alive.py`）。
- 凭证零明文：cookie/token 永不离开本机；上报只含 url 哈希+三态+匿名设备号（`MonitorReporter`）。
- 规则只读：测活判据/引流词表编译进 `assets/rules`，用户侧无写入口。
- 加网盘零改动主流程：只写 adapter + 注册表加一行。
