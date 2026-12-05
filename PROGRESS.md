# PROGRESS — 进度真源（新线 v0.1.0 起）

> 唯一事实源。行号/文件可引用。旧线 0.1.x～0.7.x 进度归档于 `archive/pre-0.1/PROGRESS-old.md`，**勿用**。
> 更新约定：每版交付后更新「已完」表 + 「在途/待办」owner/next/due。

## 已完（新线）

| 期 | 内容 | 验收落点 | 状态 |
|---|---|---|---|
| 0 基线固化 | 源码落 `zhiyuan-app`；编译验证 | `gradle assembleDebug` rc=0、3m53s、73.9MB；JDK20 实测可编 | ✅ 2026-12-05 |
| — 凭证自取 | 从资料库 node=3VAQ3GDTaeKsPv5LOe4l0n 取腾讯云凭证 zip，0600 恢复 | `list_buckets` rc=0，2 桶 ap-shanghai 可读（写权限 AccessDenied，已降级） | ✅ |
| 1 git 骨架 | README/HANDOFF/PROGRESS/RELEASES/.gitignore/docs/项目地图 | 五件套齐；推远端 main + tag `base/0.1.0` | ✅ 2026-12-05 |
| 3 部署侧 | 云函数 `action=version` + `release/update.json` + 契约文档 | `curl ?action=version` code 200；commit f91fcb7 | ✅ 2026-12-05 |
| 4 App 侧 | 宫格第12格 + UpdateClient + UpdatePanel + FileProvider cache-path | 编译 rc=0（1m16s）；claim 6/6；出包 dry-run 全过；commit a01f182 | ✅ 2026-12-05 |
| 7 两处反馈修复 | ①图标盾牌居中：foreground 从"整图铺满被安全区裁偏"改羽化熔接（盾在粉底正中、落66%安全区、无双层方框），legacy/round 同图，两工程同步；②网盘卡+作者控制台从 phase==2 提到所有阶段常驻可见，"已是最新"也能看到，强制锁页逻辑不变 | 编译 rc=0；claim 4/4；account_gate 222/222；history_align 15 动作；SHIP_OK md5 `11377a51e88a26431c7c47f80e025e55`/size 75561496 | ✅ 2026-12-05 |
| 改名审计 | 用户质疑改名丢功能→审计：zhiyuan 是 netdisk 完整移植（b57315f 基线0.7.105，80/87同名kt逐字节一致），101kt/23356行 > 87kt/20943行，12项核心功能全在、netdisk独有0个；差异是版本时间差（0.7.111黑名单2.0）。名对齐仅"知源峰汇"公众号名用户可见（外部实体待定），其余内部id保留有意 | 子代理实证审计，git sha + 文件行号证据链闭合 | ✅ 2026-12-05 |
| 5 出包闭环 | `./pkg.sh` 出包 + md5 回填 + Release + 端到端验证 | SHIP_OK；APK md5 `583497eae91a370dc96cb8529b2b782d`/size 73983588；Release asset 直链 200；云函数回传新 md5；commit 13e580e | ✅ 2026-12-05 |
| v0.1.1 授权码整理 | 中台发授权码真入口 + 权益三区重排 + 取消当前等级卡 + 改名权益速览 + 短标签 | 编译 rc=0（58s）；claim 6/6；账号闸门 222/222；SHIP_OK md5 `96fe9203714774a444d248c0aae465e4`/size 73983588；Release v0.1.1 直链 302→200 | ✅ 2026-12-05 |
| v0.1.4 品牌更名 | 知源→i安：显示名/全新 logo/封面图/图标资源，包名不变 | SHIP_OK md5 `ae0d3099ee62eb827838748a9014cba6`/size 73823120；Release v0.1.4 + COS v0.1.4.bin | ✅ 2026-12-05 |
| v0.1.5 品牌启动页 | 新建 SplashActivity 作 LAUNCHER：白底 i安 logo（盾牌+心形）+「i安」+「有爱 · 更安全」，1.5s 淡入进主界面、返回可跳过；Android12+ 系统开屏同色同图；分享 SEND 留 MainActivity 直达不经过开屏；纯 View 不引依赖 | 编译 rc=0；预编译 OK；claim 4/4；account_gate 222/222；history_align 15 动作；SHIP_OK md5 `49142b995217b062f5360f5c3ab46c1b`/size 73857191；commit 8b7c6c5 + tag v0.1.5；Release asset `zhiyuan-v0.1.5.apk` 206；COS `zhiyuan-v0.1.5.bin` 补公共读后 206 | ✅ 2026-12-05 |
| v0.1.6 方案二图标+开屏 | 按资料库品牌包（用户材料）重做：5 档密度图标全换方案二粉底白盾（background 粉底 249,197,197 / foreground 整图铺满盾牌主体约58%在66%安全区 / legacy 整图 / round 裁圆）；启动页换材料整图 App启动页Splash-1024x1536.png CENTER_CROP；Android12+ 系统开屏图标同步方案二；netdisk-app 旧线同规格同步图标（材料指定工程路径，不 publish） | 预编译 OK；claim 4/4；account_gate 222/222；history_align 15 动作；SHIP_OK md5 `1ee703e543f747440d3b863e2ee8679d`/size 75777136；commit 6cd47d9 + tag v0.1.6；Release asset `zhiyuan-v0.1.6.apk` 206；COS `zhiyuan-v0.1.6.bin` 上传+公共读 206；云函数 version 回传 v0.1.6/code7/md5 一致 | ✅ 2026-12-05 |
| v0.1.7 图标居中+面板修复 | ①图标盾牌羽化熔接居中（66% 安全区、无双层方框、两工程同步）；②网盘卡+作者控制台从 phase==2 提到所有阶段常驻可见；③改名审计：zhiyuan 是 netdisk 完整移植，功能 0 丢失 | claim 4/4；account_gate 222/222；SHIP_OK md5 `11377a51e88a26431c7c47f80e025e55`/size 75561496；commit 502fd6c + tag v0.1.7；COS `zhiyuan-v0.1.7.bin` 公共读 206 | ✅ 2026-12-05 |
| v0.1.8 策略入中台+图标回归 | 三项 UI 调整：①作者控制台从检查更新页迁入中台「更新策略」小图标格（ConsoleScreen tile `updatepolicy` + `AuthorPolicyConsole()`，作者 rightKey 门禁不变，三开关写云端）；②app 图标从"抠盾羽化"回归材料原图整图（legacy/foreground 整图、round 裁圆、background 粉底），消除发虚，两工程同步；③网盘转存卡删「网盘转存下载 · 支持作者」标题后缀，只留三网盘条 | 编译 rc=0；claim 4/4；account_gate 222/222；history_align 15 动作；SHIP_OK md5 `e7c73eba7595e15cf9e6d769de709540`/size 75572068；commit 9cdf0c1 + tag v0.1.8；COS `zhiyuan-v0.1.8.bin` 公共读 206 | ✅ 2026-12-05 |
| v0.1.9 图标缩1/3+星耀入账号卡 | 两项视觉收敛：①app 图标粉框+盾牌按粉框几何中心(458,512)重新对中（原图偏左54px），统一缩至奶黄底边长1/3(341/1024)，五密度四层重做；②取消顶部标题栏「i安星耀」大徽章，等级徽章移入账号卡「当前身份」行（小号 LevelBadge），账号其余不变 | 编译 rc=0；claim 4/4；account_gate 223/223；history_align 15 动作；SHIP_OK md5 `e59736ae36ac9a48d227a5e24d9020a7`/size 75208652；commit 756a3a6 + tag v0.1.9；netdisk-app 旧线图标同步；远端 push 成功 | ✅ 2026-12-05 |
| v0.2.0 账号门禁 | 两种锁（账号锁 accounts.status + 设备锁 devices.status，中台作者号封/解封）+ 体验档放出（新用户云端计时24h、未注册到期锁设备、注册解锁青铜）+ 存量豁免（有码或已登录行为不变）+ 贴码强制联网（未注册/封禁码有效也不授权）+ 离线三态诚实 | 编译 rc=0；account_gate 223/223；claim 5/5；release_check PASS；selftest_access 20/20；云端 deploy.py update ACTIVE，线上 device/state code200 trialStart稳定；SHIP_OK md5 `0fc4bd4772e0c1f359388d5e00022549` size 75241420；commit bdf71f6 + tag v0.2.0 | ✅ 2026-12-05 |
| v0.2.22 账号卡重设计 | 按用户拍板「原配色+清爽分层」效果图施工：①头部改头像块+账号名+LevelBadge 星耀徽章同行，「换机不丢资料」作副标；②邀请码改码盒+独立「复制」按钮（原整行可点）；③「邀请好友」唯一主按钮全宽、退出登录弱化为居中小字；④「当前权益」胶囊行（身份徽章+作者/档位+配额+查看权益→）；⑤作者切档五档改等宽胶囊（选中态紫底白字）、后门「🔑 恢复作者（后门）」收成居中小字「高级 · 恢复作者身份」；⑥门禁锚点 account_gate G3 同步新文案；配色全取自 CRYSTAL 主题真源（MainActivity.kt:298-306），业务逻辑不动 | 编译 rc=0；claim 5/5；account_gate 223/223；history_align 15/15；release_check PASS；SHIP_OK md5 `fd800bd8da76747ed183a66b94d1b833` size 75257800；commit 7e47bbd + tag v0.2.22；发版待用户点头（I-01） | ✅ 2026-12-05（本地） |
| v0.2.21 施工治理固化 | ①新增 `publish.sh` 发布正门（门2：COS+ACL→GH Release→切清单→push→端到端，零参数/幂等/dry-run/三态诚实/凭证零明文）；②新增「发布询问纪律 I-01」——每轮 APK 交付必问用户是否发第二道门，脚本常驻但上线每轮单独点头；③版本号步进改末位 +0.01（0.2.21/code14 起）；④新增 `docs/COLD_START.md` 8 节接手 SOP（随仓）+ README 顶部入口；⑤handoff_latest 更新到 v0.2.2 现状。无功能改动 | 编译 rc=0；claim 5/5；account_gate 223/223；history_align 15/15；release_check PASS；publish dry-run 两态验证（缺 APK 拦下 / APK 就绪 DRY_OK）；SHIP_OK md5 `cfe24ddee51fdccb001f5188c9383eaf` size 75257800；commit 112e77a + tag v0.2.21；发版待用户点头（I-01） | ✅ 2026-12-05（本地） |
| v0.2.2 统一入口+builtin发码 | ①中台 9 tile 从底部展开改整页顶部铺开（照搬权益/工坊/宝藏既有模式：open==null 只渲染宫格后 return、非空 PageNavBack + ◀返回中台 + 标题、updateLocked 隐藏文字返回）；②发码补 builtin「内置解锁码」chip，作者 App 内可直签；③通用授权码入口拒收 builtin 码（不落角色/不落盘，引导去 i Music「内置解锁」），兑现方案「不提权不改等级」；④登记「统一入口」为全板块长期纪律 | 编译 rc=0；claim 5/5；account_gate 223/223；history_align 15/15；release_check PASS；selftest_access 20/20；SHIP_OK md5 `318783227460eb7298012508a960d6ed` size 75257800；commit 668390a + tag v0.2.2；发版：COS `update/zhiyuan-v0.2.2.bin` 匿名读200、Release v0.2.2 asset `zhiyuan-v0.2.2.apk` 存在 size 一致、ghfast 兜底 206、清单 commit 76cd62d 已推、云函数 `action=version` 端到端 PASS 回 v0.2.2/code13/md5 一致 | ✅ 2026-12-05 |
| v0.2.1 i Music内置权限 | 音乐改名 i Music（宫格/映射键/图标/点击/页标题，播放器来源标签保留）+ 内置七源权限分层（作者/存量/已解锁可用，普通用户只留插件+JSON，线路隐藏、兜底不偷调、锁定项引导解锁）+ 内置解锁码（plan=builtin 独立标志不写 license.code/不改角色，贴码强制联网验注册+未封禁，云端+离线脚本+客户端标签三处同源） | 编译 rc=0；claim 6/6；account_gate 223/223；release_check PASS；selftest_access 20/20；端到端 builtin 码 app 公钥验签 OK；云端 deploy ACTIVE，线上 version/device 接口 code200、未授权签 builtin 被拦；SHIP_OK md5 `190475e7fd63621ecf076a0ca3f1bb9e` size 75241420；commit 682efbd + tag v0.2.1 | ✅ 2026-12-05 |
| P0.62 签到归零根治（结账） | 三根因实查均已修复且随基线在仓：①读失败抛 `CheckInLoadFailed` 不折叠成0（LedgerStore.kt:73-83）；②`LaunchedEffect(role)` 只内存同步、注释明确不 saveCheckIn（MainActivity.kt:7184/7189）；③`localEpochDay()=(now+8h)/86400` 与云函数 day() 同 UTC+8 口径（MainActivity.kt:449 等3处） | git log -S CheckInLoadFailed（基线 b57315f 即含）；工作区干净 rc=0 | ✅ 2026-12-05（补记） |
| v0.2.23 SOP新线补录 | 用户拍板「74 条以后的补进去」：宝藏页 SOP 板块 +10 条新线留痕（AC-07/AC-08/AU-04/MO-19/WK-06/WK-07/WK-08/WK-09/WK-10/SPEC-02），84↔84 双向差集0、新10条 verify 全绿；存量7条旧线断言漂移（MB-02/DL-05/AU-02/WK-03/MO-04/MO-05/MO-16）为 HEAD 基线既有、非本轮引入，登记不拦包 | claim 5/5；release_check PASS；SHIP_OK md5 `840db93023c3e495debc93e936ec36b5` size 75257800；commit 6697737 + tag v0.2.23；发版待用户点头（I-01） | ✅ 2026-12-05（本地） |
| v0.2.24 SOP P系列对账补漏 | 用户拍板「都做」②P 系列对账：旧线 65 期（P0.38~104）↔ 在册出处逐一映射，漏册坑聚合 +6 条（DL-06/DL-07/ALI-04/XL-06/MB-05/WK-11，出处全带 PROGRESS-old 行号，P0.63/103 环境与功能类不入、85~94 方案轮不入、40/52-54 已由 ALI-01 覆盖结论补演进链出处）；①新线 10 条出处行号校准（PROGRESS 插 2 行后 +2 修正 6 处）；84→90↔90 双向差集 0、新 6 条 verify 全绿、存量红 7 条零新增 | claim_gate 5/5；release_check PASS；SYNC 零差集；SHIP_OK md5 `fe57ba4a19ddf7c8472b66c8a6d0fae7` size 75274184；commit 35950d6 + tag v0.2.24；用户答「不发布」，线上不动（I-01 闭环 2026-12-05） | ✅ 2026-12-05（本地） |
| v0.2.25 借鉴采集套件优化 | 用户拍板「都做，先做 ABC」（借鉴采集接口套件 2.0.0）：A 文档范式——SOP编写规范.md 加「十字段省略后果表」（12 项漏填后果，机检红/静默坏分级）、pkg.sh 顶部加 7 条真实踩坑排错清单（占位行格式/列数/claim/门禁锚点/$转义/md5 两处一致）；B 音乐搜索健壮性——music_shim search_all 串行改并发（ThreadPoolExecutor）+总时限 6s（超时源跳过用已完成部分）+轮转合并（各源均匀露脸）+clean 三层清洗（实体解码/全角空格/去标签），假源冒烟 PASS（3.0s 完成、坏源隔离、轮转交错）；C 报错建议化——MusicScreen 搜索 Err/Unknown 附操作建议后缀 | claim 6/6；release_check PASS；假源冒烟 PASS；SHIP_OK md5 `75fff3c01e9e55604e24c0fb8903d1da` size 75274188；commit 41d47d6 + tag v0.2.25；用户答不发布（2026-12-05 I-01 闭环，线上不动） | ✅ 2026-12-05（本地） |
| v0.2.26 音乐取链补源+星兰架构 | 用户拍板「按3施工」：①酷我 _kuwo_url 走 mobi.s（匿名 128/320 循环）+解析 type=1→0 修 5sing 单曲搜索 bug；②5sing _fivesing_url 走 mobileapi getSongUrl（code=1000 sq/hq/lq+backup），url_auto/url_best 接入 kuwo+5sing；③星兰 4.0.0 架构——url_best 加 LRU 缓存（TTL 6h/容量 300，签名链短 TTL 1800s）、并发 Fallback（先并发前 3 候选再串行剩余）、多路径候选（源序轮转+artist 相关度），输出契约不变；三源实测：酷我 206/320kbps、5sing 206/ID3 真音频、QQ 匿名 purl 空卡死 | 编译出包 SHIP_OK md5 `73f2900eaebbfdee133a658c9709df5f` size 75274172；claim_gate 8/8；release_check PASS；门2发布——COS `update/zhiyuan-v0.2.26.bin` 匿名读 200、Release asset `zhiyuan-v0.2.26.apk` 已传；清单 commit `16c3f5f` 经 push-safe 终验推远端 main=16c3f5f；端到端 `action=version` 回 0.2.26/code19/md5 一致 → PUBLISH_OK 全链路上线；修复 push-safe hook 502 误判（TRANSIENT_RE 补 5xx，judge 真源 line54） | ✅ 2026-12-06（全链路上线） |
| v0.2.27 取链验活防坏链 | 开源社区找借鉴：三视频模板字段层已榨干→转 Alger Music Player（GitHub 克隆成功），只移植「验活」机制（用户同意观点后施工）：①`_verify_media_url` 借鉴 Alger `verifyMediaUrl`（99 语料实测近半源返失效链）——命中 `ok|` 先 GET `Range: bytes=0-8191` 探测，audio/octet-stream/video/mpeg 放行，HTML/403/404/5xx/超时判失败自动降级，坏链不进 LRU；②JSON 端点提取内层 url 再验一层（限深2）；③`_URL_CHAIN_BUDGET_S=30s` 整链截止防慢源；三态诚实、输出契约不变；不做逐字歌词/EQ/翻译/插件化（网盘内嵌音乐模块，过度建设） | 本地假源冒烟 5/5 PASS（音频/JSON 放行、HTML/403/404 拒绝）；self_check PASS；claim 8/8；release_check PASS；SHIP_OK md5 `e4fba407a8de7a75b9b120f3af22c9eb` size 75274172；commit 待生成；用户未授权发布（I-01 待问） | ✅ 2026-12-06（本地出包） |
| v0.2.30 具体原因补强+播放正门 | 用户「要像 git 推送那样，一个动作枚举所有情况」「或许还有步骤落了或具体原因落了」：去业内抓一手源（UnblockNeteaseMusic match.js check() 按host带Referer+decode码率/content-length校验；media-parser+netease-music-mcp freeTrialInfo=试听片段；洛雪FAQ 清缓存自救；Alger）补上轮漏掉 6 类具体原因——①试听片段 freeTrialInfo 拒收换源；②防盗链按 host 映射 Referer 随探测带上；③Content-Type 假音频→新增 probe_audio_frame 帧头探针（ID3/fLaC/MP3码率/AAC/Ogg/WAV/M4A），帧头硬证据优先于 body 关键词（修死因被 vip login 误报成需登录）；④签名链 cache_ttl 按 expi 缩短缓存寿命（修20分钟签名缓存6小时）；⑤读取限流8192防误读全量；⑥批量清缓存 undo_url_cache(src=)/全清。source_doctor 升级播放正门：PLAY_CASES 枚举 21 种情况（情况→判定→兜底→自修→落点）+ --selftest 18/18。内核 selftest 26→37；端到端故障注入 4/4；真实网络三环全 alive；输出契约不变、三态诚实 | selftest 37/37；正门自检 18/18；故障注入 4/4（假音频判死且死因准确/防盗链Referer/真音频放行/Range降级）；claim_gate 6/6；release_check PASS；出包 pkg.sh ⏳；用户未授权发布（I-01 待问，攒着） | ✅ 2026-12-06（本地出包中） |
| v0.2.29 逐环自愈 | 用户「不是只跑一个过程，每个过程都要有判定和兜底、自己会修，问题去业内看」+「借鉴云盘净化模式」：新建 `music_doctor.py` 判据内核（对标 probe_alive/share_clean 三件套：judge_full 三态/死因/置信度/人话/异常分类 + judge 瘦接口返回类型不变 + selftest 26/26）；播放链四环接入——①验活环 Range GET 被 403 拒自动降普通 GET（probe_alive HEAD→GET 降级模式）+ 内核死因分型；②歌词环多关键词变体（业内 fly-island）+ 多候选 Jaro-Winkler 评分选优阈值80，错版/翻唱拒收；③缓存环坏链经 judge_cache 拒绝写入 + undo_url_cache 精确撤销（对标 undo_batch）；④source_doctor 每环用内核当单一真源（修病15：空特征致成功环显示失败死因）；端到端故障注入 5/5 PASS。业内出处逐环标注（UnblockNeteaseMusic/Alger/fly-island/lx-hub）；三态诚实、输出契约不变 | selftest 26/26；故障注入 5/5（Range降级/HTML假活/错版拒收/坏链拦截/精确撤销）；claim_gate 7/7；release_check PASS；出包 pkg.sh ⏳；用户未授权发布（I-01 待问，攒着） | ✅ 2026-12-06（本地出包中） |
| v0.2.28 音源全链兜底 | 用户「把音源修复做成兜底式、像 git 推送那样、跑整条播放链而非单点」：判模式（音源反复修=推送反复修同构，S-02/B-15），对标 push.sh 封全链。①运行时自愈——`music_shim` 加 `_SRC_HEALTH` 内存台账（不落盘、重启重置，避免临时风控固化）；连续失败 3 次熔断降权、冷却 600s 半开重试、成功清零；搜索真成功/取链验活双通过记 ok，失败/坏链/超时记 fail；`healthy_order` 健康源优先、只搜不取源(QQ)沉底、不删源防死锁；Chaquopy `PythonBridge.kt:12` 单例常驻→台账跨调用累积（门面 pan_shim.py:4228/4244/4256 真转发）。②整链诊断正门 `source_doctor.py`——一键搜索→取链验活→歌词+健康快照+可操作建议，支持 --song/--json/--quick，以后音源排查唯一入口。三态诚实、输出契约不变 | 真实网络全链冒烟 PASS（孤勇者：搜索110条→咪咕验活直链→歌词40行）；熔断三态冒烟 PASS（OPEN→冷却CLOSED→成功清零）；self_check PASS；claim 8/8；release_check PASS；用户未授权发布（I-01 待问，攒着） | ✅ 2026-12-06（本地出包） |

## 在途

| 项 | owner | next | due |
|---|---|---|---|
| v0.2.30 出包后用户真机验具体原因补强 | 用户 | 播 VIP 歌看是否不再播 6 秒提示音、断网/换 WiFi 看防盗链是否救回、`python3 source_doctor.py` 看 21 种情况清单 | 装包后 |
| v0.2.29 出包后用户真机验逐环自愈 | 用户 | 搜错版歌手看歌词是否拒收、断网看验活是否降级、播完看缓存 | 装包后 |
| 用户真机验 v0.1.1 四处改动 | 用户 | 装 v0.1.1 → 中台签发/权益三区/配备码复制/权益速览逐项验 | 用户方便时 |

## 待办（B-14）

| 项 | owner | next | due |
|---|---|---|---|
| 旧包 code157 → 新线 code2 降级 | 用户 | 首版必须卸载旧包手动装一次；v0.1.0 用户可直接覆盖（code2>code1） | 装 v0.1.1 时 |
| ~~COS 写权限不通，APK 暂走 Releases~~ | 我 | 已闭环：用户开通写权限后 COS `.bin` 为主链（v0.1.2 起），新对象须补公共读 ACL（否则匿名 403），GitHub Releases 兜底 | ✅ 已结 |
| 冷启动静默查更新（本期先做手动入口） | 我 | 首页轻提示 + 宫格红点，不弹窗打扰 | v0.1.2 |
| 项目地图.md 补 v0.1.1 行号指针（权益速览/三区/中台issue） | 我 | 更新 docs/项目地图.md 的关键文件指针 | v0.1.2 |
| 版8/9/10 三项交互真机回归未完成 | 用户 | 用户真机验（横屏不退出/点歌不跳转/线路切换） | 用户方便时 |
| qq/kuwo/5sing 搜得到取不了（music_shim url_auto 未实现） | 我 | 排期补取链 | 后续版本 |

## 硬约束

- 版本三联动：version.properties + RELEASES 表顶 + claims/vX.json，`release_check.py` 绿。
- 出包正门 `bash pkg.sh`，零参数（内置预编译→dry-run→出包→复核）。
- 凭证零明文进仓（B-05）；三态诚实，查询失败不误报"无新版"（B-02）。
- 发版门（门 2）唯一入口 `bash publish.sh`（零参数：COS+ACL → GH Release → 切清单 → push → 端到端；`--dry-run` 只校验）；**禁止手工逐条敲发版动作**（v0.2.21 起，原「发版固定动作」手工序列作废）。门 1 出包仍走 `pkg.sh`。
- **发布询问纪律（i安项目 I-01，每轮 APK 交付必问）**：每轮施工只要有 APK 交付（pkg.sh 出包完成），交付回复**必须先问用户「是否执行第二道门发布（publish.sh）？」**；不问就发、或问了静默当「不发」均不允许。脚本必须有、常驻，但**是否上线由用户每轮单独点头**——答「发布」才跑门 2，答「不/先放着」只交本地 APK、线上不动。判据：人工回读交付回复，有 APK 交付而无询问即未做到。
- **版本号步进（v0.2.21 起）**：自 v0.2.21/code14 起，versionName 末位 +0.01（0.2.21→0.2.22→…→0.2.30，不回退到 0.2.3），versionCode 每次 +1；tag/Release/APK 名/claim 名随 versionName。
- 改关键文本先查 `verify/account_gate.py` 锚点（G5/G8/G9 本轮已同步），否则 `pkg.sh` dry-run 会 ACCOUNT_GATE FAIL。
- **统一入口纪律（v0.2.2 起，全板块通用）**：任何宫格 tile 点开的功能，一律「整页从顶部铺开」——`open==null` 只渲染宫格后 return；非空时 `PageNavBack` + 「◀ 返回」+ 标题，详情从顶部排列，禁止接在宫格底部。已达标：权益/工坊/宝藏/中台。卡内折叠（云盘监测每盘看细节、步骤卡展开、帮助折叠）属另一类交互，不在此纪律内。新增板块照此实现，不再逐个等用户反馈。
