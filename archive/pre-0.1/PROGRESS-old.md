# 知源 Android 网盘助手 · 进度真源

## ✅ v0.7.104/156 七步流程八项优化（2026-12-04，用户「全部修」P1-P8 · 已交付 APK）
- P1 台账分链接：CleanItem 加 link 字段、持久化带来源（purify_ledger.json），门禁只锁当前链接，其它来源第 6 步分区提示不拦。
- P2 删 run 拦截：台账过宽拦截移除，锁只留第 7 步转存按钮一处（只想先看清单不再被拒）。
- P3 真处置：「已处理」弹三选一（改名已完成/已删除/确认保留）留痕 purify_disposed.json；「撤销」改文案「移出台账」。
- P4 标待净化默认排除出本次转存；第 6 步加「仅登记（不转存）」入口。
- P5 批量单条转存过黑名单：saveOne 先列清单，blocked_n>0 剔除后按顶层 fid 转存；整包命中取消。
- P6 keepBatch：批量板「单条净化」runPipeline(true) 结果与批量板叠放不互清。
- P7 黑名单两粒度：按文件名（同名全拦）/按路径（目录连子树拦），pan.py `_blacklist_filter` 字符串+dict 两类条目、shim addp；自测 7/7 PASS。
- P8 空链接登录：PurifyLoginCard 加 platOverride，第 4 步先选平台再贴 cookie。
- 出包流程根治：新增 `pkg.sh` 零参数正门（预编译→dry-run→出包→复核一条龙）；修编译错两处（run→runPipeline 前向引用崩 8 错连锁；PurifyLoginCard 尾随 lambda 只能绑最后形参，onLoggedIn 挪尾）。首轮预编译 60s 即暴露 6 错——机制首战生效。
- 验证：py_compile OK；黑名单自测 7/7；claim 6/6；account_gate 234/234；check_scroll PASS；版本机检 PASS（name=0.7.104 code=156 三处一致）。
- 交付：/workspace/交付/知源-v0.7.104-流程八项优化版-debug.apk（71201326B，md5=4979b9838cfd9d9f849d2f9ee23863e7），RELEASES md5 已回填。
- 注：PROGRESS 自 v0.7.98 起未逐版落账（欠账），以 RELEASES.md + claims/ 为准。
- owner=我 · 状态=已交付待真机 · next=真机验八项流程闭环（台账分链接/处置三选一/黑名单两粒度/空链登录）· due=真机反馈。

## ✅ v0.7.97 竖排六步与勾选转存（2026-12-04，用户「同意，施工」· 已交付）
- 删除横排执行步骤，解析/测活/净化/登录/清单/转存六步收进竖排卡片，每步仅一个 Switch；净化摘要不再另铺 PurifyResultBoard。
- 清单独立展示文件名/大小/三档判定并勾选；开始处理只跑只读步骤，转存必须点确认，只提交勾选 fid。
- 转存目录可选：quark/UC 在目标目录下新建独立批次（transfer_clean 新增 parent_fid），其它平台走 cmd_pan_save_sel 的目标目录参数。
- 同时根治 ship.sh 占位行校验/回填按反序列拼接导致标准版本行永远不匹配的问题；check_scroll 登记新增目录弹窗为独立窗口滚动。
- 证据：claim 5/5、panel 13/13、capability 36/36、history 15/15、ACCOUNT 234/234、check_scroll selftest 通过、TRANSFER_PARENT_CONTRACT_OK；Kotlin BUILD SUCCESSFUL；ship_delivery COMPLETE rc=0；APK md5=9e1199bda471b719575a51e7052b480d、size=71103018。
- 施工中修复两处出包机制漏检：标准 RELEASES 行占位符顺序不匹配；md5 回填丢换行导致相邻版本行合并。后者由交付判定 UNKNOWN 实证，修复后 COMPLETE。
- 三态：源码/机检/出包实物=真阳性；真机六步观感、目录选择与真实转存=无法判定（无真实登录态端到端验证）。
- owner=我 · next=真机确认竖排布局、清单勾选和目录转存 · due=用户装包反馈后销账。

## 🔒 交付机制化纪律（v0.7.85 · 根治「交付总被压到最后/反复催」）
> 取代旧的两条纯文本纪律（原 1437/1508 行）——文本约定反复失效，改为脚本+hook 强制。用户 2026-12-04「为何又把 app 交付放到最后？把 app 交付进程提前，机制化根治」。
- **根因**：① ship.sh 把交付设计成 [4/4] 最后一步；② 话术把交付推到「下一步」，APK 产出却不当轮交付（10:56 出包、11:00 才交付实证）；③ 施工派子代理致黑盒+失实自述+返工。
- **P0 出包前置**（`ship.sh`）：APK 产出即发 `DELIVER_READY` + 写「可交付(待验证)」状态；机检后置不扣包。机器凭据始终由 EXIT trap 按真实 rc 写，绝不提前宣告 COMPLETE（诚实底线）。
- **P1 交付闸**（`verify/deliver_gate.py`）：复用 ship_delivery 三态 + 交付状态镜像信号，一致且 COMPLETE → 输出 `DELIVER_NOW`（rc=0）。**约定：任一轮 `--ver` 判 DELIVER_NOW，必须同一轮 present_files 交付，禁止压到下一轮**。selftest 6/6。
- **P2 派单硬闸**（`~/.codebuddy/hooks/dispatch_scope_guard.py`，PreToolUse·Agent）：prompt 含施工动词（改真实项目/出包/git push/部署/交付APK）且未声明只读 → deny；子代理只做探查取证。只读/显式授权放行。selftest 8/8。
- **P3 状态常驻**（`交付状态.json`）：ship.sh 出包时自动写 ver/apk_path/md5/size/ship_state/可交付/更新时间，trap 按 rc 收口。问「到哪了」直接读此文件，不再现查现算。
- **三态**：DELIVER_NOW=当轮交付；FAILED=明确失败不交付；UNKNOWN=fail-closed 禁止交付、不替后台宣布结果。

## 🔨 v0.7.80 源头采料四 tab 重排 + 我的源增删（2026-12-04，用户「一起做，施工」· 待出包确认）
- 用户诉求链：四 tab 抽屉（源清单/详情5步/选网盘/选类目）+ 搜索框常驻；源清单=内置源（只读可停用），选网盘默认全选可切换，选类目针对教育资源（教材站年级→学科→版本）；加「我的源」手动增删 + 一键探测，且「我添加的源能搜出结果」。
- 数据层真源（子代理落盘 source_manage_data.md）：SourceConfig 28-61 / RuleSet 73-76 在 SourceHarvestEngine.kt；内置源 SP「harvest_rules」只覆写 file_*/version/fallback 三键（Client:70-72）。
- 新增文件：① `MySourcesStore.kt`——独立 SP「zhiyuan_my_sources」与内置层物理隔离不被覆盖；SourceConfig 全字段 JSON 序列化；`probe()` 真实 GET（{q} 测试词），只认 JSON 对象数组（BFS 找数组推断 listPath/keys）或含网盘链的 HTML，探测失败 ok=false 不落库；内置源停用集合「disabled_builtin」独立键。② `EduCatalog.kt`——读 assets/rules/harvest/edu_catalog.json（教材快照 2865 条去重，从教材站公开数据转对象数组，去 sharecode 依赖），三步 options/filter 全本地不联网，标注「静态快照需测活」不把在清单当能用。
- UI（MainActivity.kt SourceHarvestScreen）：顶部四抽屉 tab + 搜索框常驻；抽屉①源清单（内置源只读可停用+我的源增删改+添加源弹层 AddSourceDialog）、②详情5步（读真字段）、③选网盘（默认全选可切换，结果按 link 域名 panOf() 本地过滤、每条标平台）、④选类目（教材三步本地筛+名称关键词）。run() 入口合并 `builtin.filterNot{停用} + mySources.filter{enabled}` 成 rules.copy(sources=...)，我的源走同一引擎天然参与搜索/去重/健康台账；bound key 带我的源指纹防缓存串味。
- 机检：claim 7/7、panel 13/13、capability 36/36、history 15/15、ACCOUNT_GATE 234/234、DRY_RUN_OK。
- 三态：源码/claim/机检=真阳性；出包完成=待通知后 `ship_delivery.py --ver 0.7.80` 判 COMPLETE（不预先宣布）；真机观感（四 tab 交互/一键探测准确性/教材筛选/我的源搜出结果）=无法判定，待用户装包验。
- owner=我 · next=收到出包通知跑凭据判定→交付 APK→真机验四 tab + 我的源 · due=真机确认后销账。

## ✅ v0.7.79 五步融合回源头采料页 + 判定入口根治（2026-12-04，用户「步骤挺好的，只是不需要这样显示，看看如何融合」· 已交付 APK）
- 用户意图：v0.7.78 把五步全删错了——用户要的是「信息保留但别平铺」，不是删光。v0.7.78 作废不交。
- 融合方案（MainActivity.kt:4517-4568）：五步从 5 张卡平铺收成 1 行状态 + 点「详情▾」折叠。采料中=「正在拉取 N 个源…」+ 细进度条；完成=「✓ 采料完成 · N源·M条」一行，点开才展开五步明细。明细全取真字段（version/perSource/items/count/okSrc/emptySrc/unknownCount/catCnt），不编造百分比进度。
- 判定入口根治（verify/ship_delivery.py）：加 `--ver` 按版本名自动匹配凭据（去点名优先、带点名兜底），根治我手拼文件名找错白跑两趟 + 误报「机制空转」的问题；selftest 7/7（原 5 态 + 按版本名自动找 + 找不到 UNKNOWN）。
- 机检：claim 4/4、panel 13/13、capability 36/36、history 15/15、ACCOUNT_GATE 234/234、DRY_RUN_OK。
- 出包：`SHIP_OK ver=0.7.79 code=131 md5=b0a93a2ae27905ef9a147ec2fde6a8ce size=76339766`；用新判定入口 `ship_delivery.py --ver 0.7.79` 自动匹配凭据（免手拼名）判 COMPLETE rc=0，APK 实物 md5 一致——判定入口根治首次真出包实战通过。
- 三态：源码/claim/判定脚本/出包完成=真阳性；真机观感（折叠交互/明细是否符合预期）=无法判定，待用户装包验。
- owner=我 · next=交付 APK→真机看融合交互 · due=真机确认后销账。

## ✅ v0.7.78 源头采料页重做（2026-12-04，用户五问「丑/不知放了哪些源/失效不知道/排版乱/要简单好用」· 已出包但因五步删光与用户新意图冲突，作废不交）
- 痛点根因（截图坐实）：`SourceHarvestScreen`（MainActivity.kt:4386）五步流水卡（①载入②筛选③并发④融合⑤分栏）+ 米黄堆卡 + 8 类目 + 双按钮 = 调试面板感；源状态只在采料后以「无法判定」露出，进页看不到有哪些源、哪些失效。
- 数据层零改，只重写 UI：① 删五步流水卡与 InfoHint(ruleNote) 堆卡；② 搜索框置顶单行、一句人话「搜全网公开网盘资源·只给链接」；③ 源清单 PanelCard 默认收起、点开展每源状态灯；④ 结果直出，三态不折叠保留（unknownCount 仍提示「拉取失败不代表没资源」）。
- 状态灯不伪造（B-05/B-02）：读 `SourceHealthStore.all(ctx)` 真实台账（ok/fail/lastOkTs/lastFailTs）——连续失败>成功且 24h 内=红「异常·已降权」、成功但>24h 未更新=黄「久未更新」、无记录=灰「未采样」、否则绿「正常·今天」；采料写回后 healthTick++ 刷新。无任何伪造失效数据。
- 机检：claim 5/5（C1 删五步卡/C2 搜索置顶/C3 源状态灯/C4 结果直出/C5 版本联动）、capability 36/36、ACCOUNT_GATE 234/234、DRY_RUN_OK。踩坑：claim 初版用 `steps.forEachIndexed` 做 absent，误伤云盘净化页 4333 行同款写法，改「⑤ 结果分栏」专锚点后绿。
- 出包：`SHIP_OK ver=0.7.78 code=130 md5=779aac2b80d78642431d4968c928c2e7 size=76339770`；trap 凭据 `ship_result_v0778.json`（去点名），`ship_delivery.py` 判 COMPLETE rc=0。
- 收尾：因用户看了截图后说「这些步骤挺好的，只是不需要这样显示」，五步删光与意图冲突 → v0.7.78 作废不交，转 v0.7.79 融合版。
- 三态：源码机检/claim/dry-run/出包判定=真阳性；真机观感（清爽度/状态灯）=未验（该包未交）。
- owner=我 · next=已转 v0.7.79 · due=转版销账。

## ✅ v0.7.77 云盘净化判据全量升级（2026-12-04，用户「做全，不是借鉴520/探源司么，咋就这两点」· 已交付 APK）
- 方向纠正：云端 probe_engine 判据那次（P0）曾说「端侧零改动/测活立即变强」是**错误断言**——工坊四步面板走 App 内置 probe_alive.py 裸 HEAD，没接云端通道（会话 L85487/L85495/L85506 坐实）。本次按用户「做在 app 上、不云端调用」全量落端侧本地，云端只当判据思想来源。
- 判据真源清单（子代理只读取证落点 `purify_judge_probe.md` + `tanyuansi_full.md`）：探源司十类能力中跟网盘判活/诊断相关的全搬——真出流 Range、死因分型、provider 识别、三态不折叠、码表三态、批量同序；不搬的明确：写源/修源/4K解析/壳源抠链（影视源生态）、check_parse（需无头浏览器）、语义测活（需大模型）、monitor diff（依赖 520pro+Git token）。
- 施工：① probe_alive.py 新增 `judge_full()` 出 state/stateZh/provider/deathCause/confidence/detail/detailFull，`judge()` 复用它仍返回三态字符串——消除「四步面板裸 HEAD vs 一键测活云端五字段」两套判据不同源；假活(200+登录/反爬 HTML)降级不报活，unknown 一律低置信不鼓励删链接；判据真源内联（DEAD=404/410、UNKNOWN=401/403/405/412/429/5xx + 9 家域名 + 反爬词），不依赖 assets 里不存在的 alive_rules.json。② ad_scanner.py 词表统一唯一真源（8 词，机检与 ad_keywords.json 同步）+ 弱词 vx/xmly 需≥2次或共现降误报，D-08 docx/图片恒无法判定不伪造。③ MainActivity 测活步接 judge_full 进 detailFull，PurifyResultBoard 结论置顶按判据态统计（死链步骤是"完成"不能按 r.state 误报全绿）+ 每步人话 + 技术码折叠 + 异常处置按钮。
- 自测：判活 4/4（真出流/死链/需登录/反爬）、引流 6/6（强词/弱词单次不报/多次 hit/docx 不伪造）、词表 SYNC=True；claim 5/5、panel 13/13、capability 36/36、history 15/15、ACCOUNT_GATE 234/234、DRY_RUN_OK。
- 出包：`SHIP_OK | ver=0.7.77 code=129 | md5=39a308a04e49855c6db12e9f28630df1 | size=76339770 | SHIP_RC=0`；trap 实写凭据 `ship_result_v0777.json`（注意文件名是 `${VER//./}` 去点，非带点名），`ship_delivery.py` 判 COMPLETE rc=0，APK 已 present_files 交付。
- 三态：源码判据自测/机检/出包凭据判定=真阳性；真机判据准确性（四类样本真跑）=无法判定，待用户装包验。
- owner=我 · next=真机四类样本（真出流/死链/需登录/反爬）验收 · due=真机确认后销账。

## ✅ 出包完成判定机制化（2026-12-04，用户质疑"编译完如何判定/你自己取如何判定在完的点"，无 APK 交付）
- 根因（用户实问）："我何时去取"靠后台完成通知 + 肉眼读日志，不是确定性判定；我说"不用你盯编译完我取 md5 交付"讲得比实际满。
- 机制（取代人肉）：ship.sh 结束点 trap EXIT 写机器凭据 `$LOGDIR/ship_result_v<ver>.json`（status/rc/ver/code/md5/size/apk/ts，rc 取真实退出码，set -e 下中途失败也记 FAILED，dry-run 分支在 trap 前 exit 不写）；`verify/ship_delivery.py` 读凭据后**实核 APK 存在+md5/size 实算一致+version.properties 与 RELEASES 版本行联动**，三态输出 COMPLETE(0)/FAILED(1)/UNKNOWN(2)，UNKNOWN fail-closed 禁止交付（没查到≠没有，不折叠）。
- 交付动作新约定：收到后台完成通知 → 跑 `python3 verify/ship_delivery.py <凭据>` → 仅 rc=0 COMPLETE 才 present_files 交付；rc=2 明说"还在跑/凭据与实物不符，无法判定"，不替后台宣布结果。
- 验证：selftest 5/5（真凭据/rc!=0/无凭据/md5被改/APK丢失三态全覆盖）；bash -n ship.sh + ast.parse 全绿；真 v0.7.76 APK 构造凭据判定端 COMPLETE rc=0（md5 351b747f… 实物一致）。
- 三态：脚本级 selftest + 真产物 COMPLETE + v0.7.77 真出包 trap 实写凭据被 ship_delivery 判 COMPLETE=真阳性（机制闭环已验证，不再是"无法判定"）。
- 坑：凭据文件名是 `${VER//./}` 去点（v0.7.77→`ship_result_v0777.json`），不是带点名；取判定前按去点名找，别再找错当"机制空转"。
- owner=我 · 状态=已销账（下次出包沿用此正门即可）。

## ✅ 规则闭环补强 2 项（2026-12-04，审计挂载点后，无 APK 交付）
- 背景：全量复核 P0/P1/P2 的挂载点，两疑点（dispatch 字段、guard_cmd 空转）证伪（是装闸晚于违规、经 next_anchor 间接调用）；定位两个真漏点并施工。
- 漏点1·ship 记账时序：ship_dryrun_guard 旧版在 PreToolUse 就记 dry-run 账，dry-run 实际执行失败也记账→裸出包假放行。修：记账移到 ship.sh 的 DRY_RUN_OK 成功点（set -e 保证机检全过才写），guard 只读不写。自验 12/12（新增「dry-run本闸不记账」「未记账出包仍deny」）；E2E 真失败（无占位行 rc=1）不记账+guard deny、成功记账后放行，均验证。
- 漏点2·B-19 经验闸空转：exp_probe.gate() 全仓无调用、next_anchor 只做文本提示；judge_exp 接 Stop 判据链——文本声称「复用/走了经验E-001」且账本 reuse_count=0 才拽回，判「声称 vs 机器记账」确定性形态，fail-open。6/6 正反样本（含中文紧邻 \b 失败的正则修正）；MSG_EXP 单行；test_stop_guard 64/64、test_guard_cmd 121/121 未回归。stop_guard 真源(520pro)+用户级两副本一致。
- 为何不用 PostToolUse：transcript/hooks 无该 payload 实证，改挂有 fail-closed 误伤风险（取不到退出码→dry-run 失败也记账回原漏洞）——用 ship.sh 成功点记账达成同等目标且不依赖未证实事件。
- owner=我 · next=下次真出包实测 ship 闸实拦/放行（selftest+E2E 已过，真机 PreToolUse 触发属未验证）· due=真机出包验证后销账。

## ✅ 规则闭环硬化（2026-12-04，全量取证→P0/P1/P2 施工，无 APK 交付）
- 背景：出包连错三次（漏参数/文件名错）后，用户要求把违规闭环「往强的上」。取证 11 条违规（9 条硬落点）+ 摸清 hook/verify 能力边界，根因=判据脚本用户级缺失致 Stop 五判据 fail-open 空转 + guard_cmd._repo_root 非 git 场景恒红 + 无出包/派单硬闸。
- P0：判据脚本 rule_trace/delivery_trace/premise_trace/discipline_trace/session_evidence/exp_probe + rule_map/病号映射表/test_guard_cmd 部署到 `/root/.codebuddy/verify/`；Stop 五判据从空转到可加载。
- P1：guard_cmd._repo_root 改为「cwd/祖先含 verify/tests/test_guard_cmd.py 即用，否则回退用户级」——netdisk audit 从 8/8 裸闸转 bare=[]；真源 520pro + 用户级两处同步，test_guard_cmd 121/121（含元变异）全绿。
- P2：`dispatch_report_guard.py`（S-11 派单缺阶段回报 deny，12/12 自验）挂 PreToolUse·Agent；`ship_dryrun_guard.py`（裸出包未先 dry-run deny，10/10 自验）挂 PreToolUse·Bash；均 fail-open + 逃生口。settings.json 注册已验证 JSON 合法。
- 附带修 B-06 判据过宽：premise_trace._META_TALK 旧宽模式把「规则已退役了」误当元话语放过（B-06 最典型句式漏拦）；收紧为须带「这类/写法/指的是」等显式讨论标记，真源+副本一致，7/7 验证通过；test_stop_guard 64/64 未回归。
- 三态：脚本级自验/机检=真阳性；真机触发闸是否有效=无法判定（需下次出包/派单实测）。
- owner=我 · next=下次出包先跑 `./ship.sh --dry-run` 验 ship_dryrun_guard 实拦/放行 · due=真机出包验证闸生效后销账。

## 🔨 最新交付：v0.7.53 百度新建 errno=2 根治（2026-12-03，真机截图反馈）
- 用户反馈：百度新建失败，截图报「百度新建文件夹被拒: errno=2 见 err_no 码」——v0.7.52 声称修好但真机仍失败。
- 根因：v0.7.52 照改名模板误用 `/api/filemanager?opera=mkdir`（该 opera 不是百度新建契约，真机 errno=2）；上次动态测试用 fake errno=0 + 只验自洽契约，掩盖真机失败。
- 正解（web 端新建契约，公开资料取证）：`POST /api/create?a=commit&channel=chunlei&web=1&app_id=250528&bdstoken=<bt>&clienttype=0`，body `path=<父目录/新名完整路径>&isdir=1&block_list=[]`。path 传父目录→errno=2，传含新名完整路径→成功。
- 改：pan_shim `_baidu_mkdir` 换接口+构造完整 path，errno hint 补 2/(-8)；capability_check T6/T7 锚点同步改正，T7 新增「path=完整路径（防 errno=2 回归）」「errno=2 不吞码」两条断言。机检 36/36、动态真身验证 `MKDIR_CREATE_CONTRACT_OK` 均过。
- 三态：源码机检+动态契约=真阳性；真机百度新建=无法判定，须真机确认。
- owner=我 · next=ship.sh 出包→交付 APK→真机百度根/子目录各建一个看是否还报 errno=2 · due=真机确认后写 RELEASES ✅。

## 🔨 施工中锚点：v0.7.49 三卡平铺 + 路径记录根治（2026-12-03 14:35，用户截图+反馈）
- 用户诉求（按 1→2 顺序）：①图中浏览/下载/操作三卡别单独放「历史记录」文件夹，拿出来和密码箱那些放一起；②路径没做，相关操作没记录。
- ①根因：v0.7.48 三卡藏在权益宫格「历史记录」二级入口内，多一层。改：三卡从 BUCKETS 真源直接生成宫格入口（label/icon/色全取注册表），与密码箱/诊断中心/数据找回同级；HistoryBoard 加 initialKind 直接展开目标桶、删内部重复三卡宫格与「历史记录」总入口。
- ②根因：ActivityLog 六操作点（重命名/删除/移动/新建/上传/创建分享）调 attempt 时都不传路径，原仅 BROWSE_DIR 记 trail；detail 会被 UI 紫色行渲染但写入时为空。改：新增统一 dirTrail()（dirStack 拼当前目录，空栈=根目录），六点补 detail=dirTrail()（RENAME 拼接原名→新名），BROWSE_DIR 复用同口径。机制级：路径口径只在一处定义。
- 验证：源码三闸全绿（claim 5/5、panel 13/13、capability 17/17）；出包+release_check 待 ship.sh。
- 三态：源码机检=真阳性；真机交互（点三卡直达/历史显示路径）=无法判定，须真机确认。
- owner=我 · next=ship.sh 出包→交付 APK→真机看三卡在权益宫格平级、操作历史显示路径 · due=真机确认后写 RELEASES ✅。
- v0.7.49 已出包交付（SHIP_OK md5=4d57ef2a984dd3e88dc7220b7cca44cf 3s）。本版实际跑 3 次：8s（dirTrail 局部函数前向引用编译炸）→24s（RELEASES 占位符 ⏳≠⏳待构建 回填炸）→3s 全绿。返工 32s 暴露出包正门两处漏检，已机制级根治（用户强烈不满交付慢）：
  - A 占位行前置：ship.sh [1/4] 三闸后加「RELEASES 必含 `APK名 | ⏳待构建 |`」校验，纯文本能查的绝不留到出包后回填才炸。
  - B 前向引用闸：claim_gate.py 新增 `order` 断言类型（def 位置 < call 位置），v0.7.49 C4 加 dirTrail 定义<调用断言，把"局部函数写到调用点之后"从编译期错误前移到机检期。
  - 验证：claim_gate --selftest PASS（闸非摆设）；真实清单 5/5；dry-run 对已交付版本正确报「缺待构建行」（fail-closed 符合预期）；正向回填由 IDlXzf 成功出包证明。
- 机制收益：以后这两类返工（约占本轮 32s）在编译前就被拦，出包一次过。

## 🔨 施工中锚点：v0.7.29 E4 JNI ClassLoader 隔离根治（2026-12-02 23:00，真机图 E4 FAIL 真因链反馈）
- 真机证据（1000020506.jpg）：E4 FAIL=`native@loadPackaged(System.loadLibrary)失败: InvocationTargetException: 无消息 <- UnsatisfiedLinkError: dalvik.system.InMemoryDexClassLoader[DexPathList[[dex file "InMemoryDexFile[cookie=[0,-547636762254]]]"、nativelibraryDirectories=...]]`：native 类由 InMemoryDexClassLoader 加载，System.loadLibrary 的 so 由主 ClassLoader 加载，JNI 按 ClassLoader 隔离查找不匹配。so预加载OK（预加载只让 loadLibrary 不报错，救不了 JNI 绑定）。E1/E2/E3/E5 PASS（E3 LOGIN size=652023），下载走 Python 兜底未受影响。
- 根因链（连续 4 版同型=模式）：v0.7.26 Writable dex → v0.7.27 内存加载 → v0.7.28 真因被吞 → v0.7.29 JNI ClassLoader 隔离。运行时加载云取 dex 这条路本身与 native 不兼容，云取自身把 bridge 类编进主 dex。
- 取证（nm -D + androguard dex 实测）：so 导出标准 `Java_dev_turbodl_nativebridge_NativeBridge_n*` 18 符号，无 JNI_OnLoad 动态注册（纯名字查找）；`nCapabilities()Ljava/lang/String;` 无参、insns=0 纯 JNI 探针。
- 根治：①主 dex 新增 `dev/turbodl/nativebridge/NativeBridge.kt`（包名/类名/签名照抄云取，external nCapabilities）；②TurboDlNative 弃 InMemoryDexClassLoader，直接用主 dex bridge 类（与主 ClassLoader so 同 ClassLoader → JNI 名字查找命中）；③保留 describe cause 链。三态诚实不变，下载仍 Python 兜底。
- 验证：claim 3/3 PASS；check_scroll PASS；release T5 待出包补 md5。
- 三态：编译/claim/滚动/入包=真阳性；真机 E4 探针结果=无法判定（无 Android runtime，须真机）。
- owner=我 · next=Gradle8.13 出包验 NativeBridge 入主 dex + so md5 一致 → 交付 → 真机丢同链接看 E4 应从 FAIL 变 PASS（capabilities 非空）· due=真机确认后写 RELEASES ✅、探针通再切 native 引擎。

## v0.7.28 E4 InvocationTargetException 真因诊断（2026-12-02 22:50，真机图 E4 FAIL 反馈）
- 真机证据：v0.7.27 真机 E4 FAIL=`native 加载失败: InvocationTargetException: ;`（空消息）；E1/E2/E3/E5/E6 全 PASS（E3 LOGIN size=652023），下载走 Python 兜底未受影响。Writable dex 报错已消失 → InMemoryDexClassLoader 修复生效。
- 根因：TurboDlNative.kt:99 只取 `e.message`，InvocationTargetException.message 常空、真因在 cause 链（如 UnsatisfiedLinkError: dlopen failed）被吞，无法定位哪一环红。
- 改：①describe() 展开 cause 链 4 层 + 阶段标记 phase（preloadSo/buildLoader/loadClass/loadPackaged/capabilities/parseResult），真因显式显示；②init 开头用主 dex classLoader 预加载 turbodl_engine.so（消除 InMemoryDexClassLoader 找不到 so 这类失败，已加载去重无害）。三态诚实不变、下载仍 Python 兜底。
- 验证：claim 3/3 PASS、check_scroll PASS；Gradle8.13 出包中（T5 待包）。沙箱无 Android runtime，真因链=须真机确认。
- 三态：真机报错/源码改动/claim/滚动=真阳性；真机 E4 真因显示=须真机确认。
- owner=我 · next=出包验 describe/预加载入 dex → 交付 → 真机看 E4 真因链（应显式 dlopen/JNI 真因，不再是空 InvocationTargetException）→ 按真因修或判不可搬 · due=真机拿真因才收敛。

## v0.7.27 E4 dex 加载 SecurityException 根治（2026-12-02 22:43，真机图 E4 FAIL 反馈）
- 真机证据：v0.7.26 真机六环 E1/E2/E3/E5 全 PASS（E3 LOGIN size=652023），E4 FAIL=`native 加载失败: SecurityException: Writable dex file '/data/user/0/com.netdisk.app/files/turbodl/yunget.dex' is not allowed`；下载仍走 Python 兜底（真机 E5 PASS，未受影响）。
- 根因：TurboDlNative.releaseDex 把 dex 复制到 filesDir（可写）→ DexClassLoader 加载，Android 禁止从可写目录加载 dex。
- 改：API>=26 用 InMemoryDexClassLoader 从 assets 读字节到 DirectByteBuffer 内存加载（不落地）；API<26 兜底落私有目录+DexClassLoader（旧系统无此限制）；loader 字段 DexClassLoader→ClassLoader。三态诚实不变、下载仍 Python 兜底。
- 验证：claim 3/3 PASS、check_scroll PASS；Gradle8.13 出包中（T5 待包）。沙箱无 Android runtime，E4 探针结果=无法判定须真机。
- 三态：SecurityException 报错/源码改动/claim/滚动=真阳性；真机 E4 PASS=须真机确认。
- owner=我 · next=出包验 InMemoryDexClassLoader 入 dex → 交付 → 真机看 E4：应从 FAIL 变真实状态（PASS=capabilities 非空 / FAIL=明确新异常）；探针通再评估切 native 下载引擎 · due=真机确认后写 RELEASES ✅。

## v0.7.26 E4 TurboDL native 从云取 APK 照搬（2026-12-02 22:20，用户「直接从云取 app 抄，不要又去仓库卡」）
- 决策：推翻「整栈迁移需拍板」——用户明确真抄 native、拒仓库卡。正门=不拉仓库/不引 Maven SDK/不反编译 188 类，**从云取 APK 原样抽 so+dex 照搬**。
- 证据链（全实证）：①云取 proguard-rules.pro:44 `-keep class dev.turbodl.nativebridge.** { *; }` → 桥接类签名未混淆；②dex 实测 NativeBridge 19 个 native 方法签名全在、loadPackaged() 指令 = `System.loadLibrary("turbodl_engine")`、capabilities() 仅 5 指令（纯 JNI 探针）；③so 从云取 APK 直抽 md5 一致（turbodl_engine e714121e / quickjs 7c1ae636）；④BFS 闭包 9182 类（nativebridge→混淆 mixin 全局）→ 弃 NativeTransferClient 包装类、走原生层探针。
- 施工：①so 入 jniLibs/arm64-v8a、dex 入 assets/turbodl/yunget.dex（md5 599e2b66）；②新增 TurboDlNative.kt（DexClassLoader 加载 dex→反射 loadPackaged()+capabilities() 三态探针，PASS/FAIL/UNKNOWN）；③E4 从写死 UNKNOWN（MainActivity.kt:3955）改真实探测；④过时文案更新（:3904/:4007）。
- **诚实边界**：下载仍走 Python 引擎兜底——探针未真机验通前不切 native 引擎，避免假绿。E4 PASS = so+JNI 加载可用，E5 下载成功仍属 Python。
- 验证：claim 3/3 PASS、check_scroll PASS；Gradle8.13 出包中（T5 待包）。沙箱无 Android runtime，native 端到端=无法判定须真机。
- 三态：so/dex/keep 规则/JNI 签名/loadPackaged 指令/claim/滚动=真阳性；真机 native 探针 PASS=须真机确认。
- owner=我 · next=出包验 so 入包 → 交付 → 真机看 E4：应显示 native 加载真实状态（PASS=capabilities 非空 / FAIL=明确异常），非写死 UNKNOWN；探针通再评估切 native 下载引擎 · due=真机确认后写 RELEASES ✅。

## 🔨 施工中锚点：E4 真抄云取 native（照搬路径已定，2026-12-02 22:15）
- **探源结论（推翻整栈迁移）**：不拉仓库、不反编译 188 类、不引 Maven SDK（用户「直接从云取 app 抄，不要又去仓库卡」）。走 dex 提取 + so 入 jniLibs + JNI 反射直调原生层。
- **决定性证据（全实证）**：
  - `proguard-rules.pro:44` `-keep class dev.turbodl.nativebridge.** { *; }` → nativebridge 类未被混淆，签名完整。
  - dex 实测 NativeBridge 19 个 native 方法签名全在（nCreate/nSubmit/nPoll/nQuery/nControl/nDestroy/nCapabilities…），`loadPackaged()` 指令 = `System.loadLibrary("turbodl_engine")` + `load(File)` 走 `System.load(path)`——标准 Android jniLibs，无 Chaquopy/路径花招。
  - so 从云取 APK 直接抽：`libturbodl_engine.so` md5 e714121e…、`libquickjs.so` md5 7c1ae636…。
  - **避坑**：BFS 依赖闭包 9182 类（nativebridge→混淆类 mixin 全局）→ 不能只搬 NativeTransferClient 包装类；改**直调 NativeBridge 原生层 nCreate/nSubmit/nPoll**，绕开混淆包装类。
- **接法**：①dex 提取 nativebridge 类（NativeBridge/NativeSnapshot 等 keep 类）→ 我方 app 可反射；②so 入 `app/src/main/jniLibs/arm64-v8a/`；③Kotlin 提供 TurboDlNative 门面（loadPackaged→nCreate→nSubmit→nPoll→nDestroy）；④E4 从写死 UNKNOWN 改真实状态；⑤Python 引擎保留兜底。
- 三态：so/keep 规则/JNI 签名/loadPackaged=真阳性（源码+dex+指令实证）；native 端到端下载=须真机。
- owner=我 · next=按接法①→⑤施工，沙箱验 so 入包/JNI 符号 → 出包 v0.7.26 · due=真机确认 native 下载才落完成态，不假绿。

## 🔨 施工中锚点：E4 整栈迁移真抄云取（2026-12-02 22:12，用户「肯定要真能下载，都说了抄云取了」= 选①整栈迁移，拒②保持现状）
- 定位：推翻上条「需用户拍板」——用户明确要真抄 native，不让 E4 停在 UNKNOWN。正门=按云取原样拉 TurboDL SDK+仓，不反编译 188 类自造（用户 SOP「别自己搞一套」）。
- **本地实证的关键卡点**：云取 SDK 是**私有 mavenLocal 发布**，非公开仓库——`app/build.gradle.kts:763` 注释「从 mavenLocal 解析 dev.turbodl:*」、`settings.gradle.kts:17`「dev.turbodl:* 发布在本地 Maven（~/.m2）」；`~/.m2/repository/dev/turbodl` 不存在，沙箱 `--offline` 无法解析。无 .gitmodules（同级仓 TurboDL 未取）。
- **可能的正门**：云取 APK 的 dex 已含全部 188 个 dev.turbodl.* 类字节码 + libturbodl_engine.so，可从 APK 直接提取打包（字节码级照搬，不依赖 Maven/源码）——待子代理确认可达性。
- 台账：#1066 探源云取 TurboDL 仓地址/Maven 来源（子代理后台 Explore-1）→ #1067 接入 → #1068 验证出包 v0.7.26。
- 三态（22:12）：SDK 私有 mavenLocal + 仓未取=真阳性（源码实证）；APK dex 字节码可提取性=待子代理/本地验证；真机 native 下载=须真机。
- owner=我 · next=收子代理探源结论→定正门（拉 SDK 或 APK dex 提取）→接 E4 → 沙箱验证 → 出包 v0.7.26 · due=SDK 需私有凭证则诚实回报用户，不硬造不假绿。

## 🔨 施工中锚点：E4 TurboDL native 接入（2026-12-02 21:51，用户「接」= 接上轮唯一剩项 E4）
- 背景：v0.7.25 真机登录态链跑通（E1/E2/E3/E5 PASS），唯一剩 E4=UNKNOWN（TurboDL native 未接入、Python 引擎顶）。用户「接」=立项接 native。
- 我方现状：E4 写死 UNKNOWN（MainActivity.kt:3955）；`Engine` 枚举已预留 TURBODL（PanDownload.kt:39）但下载写死 PYTHON（:229）；无 jniLibs 目录；abiFilters 含 arm64-v8a/armeabi-v7a（build.gradle.kts:31）。
- 已知资产：云取 APK 解出 libturbodl_engine.so（14.6MB AArch64 md5 e714121e…）+ dex 内 dev.turbodl.* JNI 桥接类；但 TurboDL 是同级仓、Kotlin 侧 TurbodlCore 源码未取。
- 台账：#1063 取证 native 桥接层（子代理后台 Explore-1）→ #1064 接入 → #1065 出包。
- 三态（21:51）：我方接入点/资产=真阳性；so 可搬性/JNI 可跑=待子代理取证；真机 native 下载=须真机。
- **取证结论（22:0x，子代理+主会话实证）**：**不是搬一个 .so，是整栈迁移，需用户拍板**。
  - so 确在：`yunget/apk/ext/lib/arm64-v8a/libturbodl_engine.so`（14.6MB ELF64 AArch64，19 个 JNI 导出），NEEDED 仅 libz/libdl/libm/libc（C++/OpenSSL 静态链入），不依赖 Chaquopy/Python——**so 本身可入我方 jniLibs**。
  - 桥接层：dex 实测 **188 个 dev.turbodl.* 类**（plugin/js 84、plugin/runtime 54、plugin/parser 16、plugin/native 8、plugin/bootstrap 5、core 5、nativebridge 2+内部类），`NativeTransferClient` 全套方法签名在（submit/poll/query/pause/resume/cancel/close/capabilities），源码不在云取仓（同级仓 TurboDL 未取），可从 dex 反编译补齐但工作量大。
  - **SDK 强依赖**：`dev.turbodl:*:0.5.0.10` 四个 Maven 依赖（core/runtime/bootstrap/parser/js+quickjs-android），**mavenLocal 无**（`~/.m2/repository/dev/turbodl` 不存在），沙箱离线（`--offline` 构建）无法解析。另有动态插件框架（LINK_PARSER/PROTOCOL_HANDLER 注册）。
  - 三态：so 可入包=真阳性；整栈可编译跑通=**无法判定**（SDK 离线不可用 + 桥接源码缺 + 强绑外部仓）；真机 native 下载=无法判定。
- owner=用户 · next=拍板方向：① 联网拉 dev.turbodl SDK + 反编译 188 类补桥接（大工程、引入外部依赖、E4 才可能 PASS）／② 保持现状（E4 UNKNOWN 诚实标注、Python 引擎下载已真机跑通、不假绿）／③ 只入 so 做加载探针（验证 dlopen+nCreate 能否跑，仍不接整栈） · due=用户定方向才开工，不硬造不假绿。

## 🔨 施工中锚点：登录态 B 方案（2026-12-02 21:31，用户「做②」= 云取登录态免转存/转存）
- 背景：v0.7.24 真机 E2 PASS、E3 FAIL 在 download 401/31001；子代理取证确认 31001 非参数 bug，是该分享游客取不到（云取游客态同样限制），云取真能下靠**登录态**（带 Cookie 走免转存/转存）。
- **我方 21001 根因已坐实**：`cmd_pan_resolve` 登录态把**分享短码**当 file_id 传 `_quark_my_dlink`（pan_shim.py:3925→1238→594），body 仅 `{'fids':[短码]}`（:613）打 `file/download` → 21001 file not found。而云取正解：sharepage/token 拿 stoken → detail 拿 fid+share_fid_token → file/download 带六字段（fids/fids_token/pwd_id/stoken/...）+ Cookie。
- **可复用现成能力**：`_guest_share_dlink`（:3749-3855）已跑通 stoken→detail→六字段 download 全链，只差「带账号 Cookie + 不做游客 50MB 限制」。登录态免转存大概率=这条链带 Cookie。
- 台账：#1060 取证云取真源（子代理后台 Explore-1 跑）→ #1061 改登录态取链 → #1062 验证出包。
- 三态（21:31）：我方根因/云取游客限制=真阳性（源码+真机图）；云取登录态确切参数=待子代理取证；沙箱真登录取链=无法判定（无真 Cookie，须真机）。
- owner=我 · next=收子代理云取免转存/转存真源→定最小改法→改 pan_shim 登录分支 · due=沙箱契约验证+出包 v0.7.25、真机确认才算完成态。
- **子代理真源回归（21:3x）**：登录态免转存＝游客同六字段(fids/fids_token/pwd_id/stoken/speedup_session/token)＋CK（QuarkApi.kt:565-603），token/detail/download **三步全带 CK**（:137/:193/:581）；失败回退转存（:359-394 save→task 轮询 save_as_top_fids[0]→再取链；KernelProvisioner.kt:455-463）。云取登录判定 Cookie 含 __pus/__puus。
- **改造完成（21:4x）**：新增 `_login_share_dlink`（pan_shim.py:3857+）——stoken/detail/download 三步带 CK、六字段免转存、失败回退转存拿新 fid 再取链；`cmd_pan_resolve` 登录分支（:3925 区）夸克/UC 改调新函数，非夸克族保留原 `_resolve_dlink` 注册表。游客链零改动。
- 验证：py_compile OK；pan_shim selftest OK；**mock 契约 2/2 全绿**（场景1 六字段带CK免转存拿直链、场景2 免转存 31001→回退转存 NEWFID）；claim 3/3、check_scroll PASS。版本 0.7.25/code78。
- 三态：云取真源/mock 契约/claim/滚动/出包=真阳性；**沙箱无真 Cookie，真登录取链端到端=无法判定（须真机）**。
- **真机确认（21:49，用户贴图）**：关游客开关走登录态后六环——E1 PASS(quark id=a61de18533f2)、E2 PASS("已过 stoken+detail、列目录已成功，E3 才拿到直链")、E3 **PASS(模式=LOGIN size=2573650)**、E4 UNKNOWN(TurboDL native 未接入诚实标注、Python 引擎顶)、E5 PASS(落私有 cache→DownloadService→公共 Download/)、顶部"开始下载(真)"已提交+中台下载历史可查。登录态免转存/转存链真机跑通，21001/31001 已消。RELEASES 真机列 ✅。
- owner=已完成 · next=E4 TurboDL native 未接入是唯一剩项（云取 .so 可从 APK 提取但 Kotlin 侧源码/Chaquopy 实跑未验），要接入需独立立项 · due=用户定是否推进 E4 native。

## v0.7.24 E2 会话/列目录三态根治（2026-12-02 17:25，用户真机图「这样，E2不修么」）
- 起因：v0.7.23 真机图六环，E1 PASS、E2 UNKNOWN、E3 FAIL(download 401/31001)、E4/E5/E6 READY。用户问 E2 为何不修。
- 根因：E2 卡 `MainActivity.kt:3945` 写死 `setStage(1,"UNKNOWN",...)`，是**假态**（与 E1 假 PASS 同型，B-02）——不是真探测。E2 对应的云取会话层（stoken+detail 列目录）其实在 E3 guest resolve 里真跑了（`pan_shim.py:3758 stoken → :3782 detail → :3811 download`），只是没上报给 E2 卡。
- 关键陷阱：`31001/require login` 在 Python 两处出现——stoken 步 `:3772`（会话层 FAIL）和 download 步 `:3837`（会话层已过）。截图正是 download 步。故不能用 `contains("31001")` 判 E2 FAIL，否则假红。
- 改（只 Kotlin，零 Python/网络/schema 变动）：①`PanDownload.sessionState(dl,mode)` 从 resolve 结果反推 E2——**双白名单**：会话层前缀(stoken/detail/未找到文件)→FAIL、download 步前缀(8 个)→PASS、其余(平台不支持/异常/打包/登录态无会话层)→UNKNOWN（三态诚实不猜）。②`MainActivity` 删写死 UNKNOWN，E2 改在 E3 resolve 后设、FAIL return 前已落。
- 验证：真值表 17/17 全绿（截图 download 401/31001→PASS、stoken 31001→FAIL、平台不支持/异常→UNKNOWN）；claim 2/2 PASS；check_scroll PASS；py 无关。版本 0.7.24/code77。
- 三态：真值表/claim/滚动/出包=真阳性；真机 E2 显示 PASS（该链接会话层已过）=需真机确认。
- **真机确认（21:25，用户贴图）**：E2 已从 UNKNOWN→**PASS**，detail 显示"会话层通过（已过 stoken+detail、定位到 fid，失败在 download 步）；会话层见 pan_shim.py:3758-3805"——判定逻辑真机生效，无假红。E1 PASS（quark id=bff539b59723）、E3 FAIL 在 download 步 401/31001（require login，游客态客观限制、云取同），E4/E5/E6 READY。RELEASES 真机列 ✅。
- owner=已完成 · next=E3 游客态 31001 是「该分享游客取不到」的非 bug，若要真正下该文件需推进登录态 B 方案（fidToken 免转存 / 转存拿新 fid）· due=用户定登录态方向才开工。

## v0.7.23 游客取链 E3 两处根治（2026-12-02 17:12，用户「都修」= 上轮 PROGRESS:26 next 两项）
- 起因：v0.7.22 真机 E1 修复生效（真 PASS quark id=f18abd176cd3），但 E3 报「游客取链未找到可下载文件（分享为空/需指定 file_ref）」。沙箱实跑钉死两处根因，均属"真因被折叠吞掉"同型病（B-15 判为模式，两处一次根治）。
- 根因①Origin 带尾斜杠：v0.7.21 按云取加 Origin 时用 `pf0['referer']`=`https://pan.quark.cn/`（带斜杠），云取 `QuarkApi.kt:196/296` 硬编码 `https://pan.quark.cn`（无斜杠）；CORS 规范 Origin 无 path，带斜杠 detail→`HTTP 403 Invalid CORS request`。
- 根因②失败正文被折叠：`pan_shim.py:3789` `items=... if ok else []` 把 ok=False 折叠成空列表，落到 `:3800` 误报"未找到可下载文件"，真 403 吞掉（同 E3 401 丢 body 病根）。
- 改（pan_shim.py 两处）：①`origin=pf0['referer'].rstrip('/')`（去尾斜杠，quark/uc 通用）；②detail 步 ok=False 直接 `return ERR|游客取链 detail 请求失败: <服务端正文>`，status!=200 业务失败透 code/message，成功才解析 list。
- **沙箱实跑铁证（真实 pwd_id=f18abd176cd3）**：步1 stoken status=200；步2 detail 三变体——无斜杠(修复后)→status=200 列到 1 文件 / 带斜杠(旧 bug)→`HTTP 403 Invalid CORS request`；端到端 `cmd_pan_resolve(mode=guest)` 走到 download 步拿 `401/31001 require login [pc web guest only allows single image]` 正文（不再误报"未找到文件"，该分享本就需登录，云取游客态同样取不到——非 bug）。
- 验证：py_compile OK；pan_shim selftest OK；claim 3/3 PASS；check_scroll PASS；release_check PASS（0.7.23/code76）。
- **已交付（17:19）**：APK `/workspace/交付/知源-v0.7.23-游客取链403根治版-debug.apk` md5 `8473328a3521f4074e60185cb42be552`（53M）。首轮构建被会话压缩中断（日志停在 processDebugResources、无 BUILD SUCCESSFUL、交付目录无APK=真阴性），17:19 重跑 Gradle8.13 rc=0 23s、日志 `> Task :app:checkScroll` 前置闸真跑、BUILD SUCCESSFUL；构建内 python 源含两处改动（rstrip 5处含 detail 1、detail 业务失败透传1）；RELEASES 首行 md5 回填。
- 三态：py_compile/自测/三变体实跑/claim/滚动/出包/入包=真阳性；真机 E3 显示与端到端下载=需真机确认。
- owner=用户 · next=真机丢同一链接看 E3：应不再报"未找到文件"、携出真实 401/31001 或列到文件下载；确认后回我写 RELEASES ✅ · due=真机确认才落完成态、才写 SOP。

## 🔨 施工中锚点：下载技能化（按优先级 G0→P3）（2026-12-02 15:37，用户「同意，定锚点开工，别跳步骤」）
- 总方案（已拍板）：`/workspace/交付/知源-链接下载技能-总方案-按优先级.html`。口径：全程云取那一套、只搬不造；统一入口 + 平台注册表按云取加；搬过来自己会修；下载终点对齐中台下载历史。
- **G0 取证门禁**（✅ 完成 15:4x，子代理只读取证 + 主会话确认源码目录在位 76M）：
  - E1 解析整包可搬（ShareLinkParser.kt:41,87 纯 Kotlin Regex/13 平台无 SDK）；E2 会话/列目录整包可搬（ShareResolveRepository.kt:29-30 + 13 平台）；E3 取链三态整包可搬（:45-49/58-62/70-75，游客 `__pugs` :207）；E5 落盘部分可搬（DownloadSaver.kt:134/152/208，SHA-256 在 native 不在此）；E6 任务库整包可搬（DownloadTaskEntity.kt:10-18/92-96 Room 五态）。
  - **E4 TurboDL 不可搬-需真机验**：TurboDownloadManager.kt 只是调度壳（队列 :158/分片 :431-518/断点 :1174/换链 :1179/:1986），分片并发+合并+字节校验在 SDK+native；`dlopen("libturbodl_engine.so")` 是加载桥接非源码。依赖是 Maven `dev.turbodl:*:0.5.0.10`（build.gradle.kts:765-772，:763 注 mavenLocal），.so 靠 `-P` 外部传入(:25-38)；全盘 find 确认沙箱无该 .so（仅 libaria2c.so / gopeed-classes.jar），无 TurboDL 源码仓。
  - 整条链沙箱能否编译跑通：**无法判定**（未实际跑 Gradle，只实证关键二进制缺失；不判真阴性/真阳性）。
  - 云取源码真源：`/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d64-1139ab417000/yunget/src/YunGet-main`（76M）。
- **P0 地基**：统一入口 + 六环节搬运 + 双轨落盘对齐中台（文件→公共 Download/、记录→history_download.jsonl）+ 预留探针位；一条链接跑通为验收。
- **P1 扩展**：平台注册表 + 可插拔解析器，加一家只动两处（注册表一行 + 云取解析器文件）。
- **P2 自修**：每环边界探针 + E1–E6 锚点日志 + 配置热更 + 单环重试 + 诊断包；E4 native 只包围观测。
- **P3 交付**：编译出包 + 真机验机条目（云取整包移植/六环逐项/新增网盘演练/自修闭环）。
- 台账：#1051 G0 取证 → #1052 P0 工坊接入（云取同源）→ #1053 P0 中台适配 → #1054 P3 出包验机。
- **P0 施工决策（15:45，用户「好，继续施工」=同意 E4 调整走法）**：G0 判 E4 TurboDL native 不可搬 → P0 按已确认调整：E1/E2/E3/E5/E6 复用现有 PanDownload.parse/resolve + downloadDirect + DownloadService + HistoryBody（这些本就是照云取搬的），E4 用现有 Python 引擎顶上（TurboDL 标未接入、不假绿）。P0 真改动只有两处编排：① PanDownload 加顶层 `download(linkText,mode)` 编排（复用四组件、不新造通道）；② 工坊加「链接下载」卡 + 六环展示页。中台零改（HistoryBody 已读 download）。
- **G0 修正（16:0x，用户上传云取 APK 取证）**：用户在资料库上传云取 APK（nodeId Je5ud2uGp6tZr2ChsQHCzK，14.2MB），解包见 `lib/arm64-v8a/libturbodl_engine.so`（14.6MB，ELF64 AArch64，md5 e714121efb4f49ed5786645bf8281e4e）+ dex 内全套 `dev.turbodl.*` 桥接类 + `Java_dev_turbodl_nativebridge_NativeBridge_n{Create,Submit,Poll,Query,Control,Destroy}` 导出符号。→ **E4 二进制缺口已补上**：TurboDL 是云取同级独立仓 `../TurboDL`（不在 YunGet-main 内，这才是 G0 判不可搬的根因），但 native .so 可从 APK 提取；JNI 桥接类在 dex。仍无法判定：Kotlin 侧 TurbodlCore 源码（同级仓未取）、能否在 Chaquopy/Android 实跑（须真机）。
- **编译卡点解除（16:0x）**：上一轮 `./gradlew` 不存在（无 wrapper）+ 系统 gradle 9.3 不兼容 AGP 8.13（VersionNumber 移除）→ 误入下载 8.13 慢坑 15-19 分钟。真入口一直在：`/opt/gradle813/gradle-8.13/bin/gradle`（Gradle 8.13，历史 v0.5.x 均用它 rc=0）。两条白跑下载已 kill。用该路径重编即可。
- **P0 已交付（16:11）**：APK `/workspace/交付/知源-v0.7.18-链接下载技能统一入口版-debug.apk` md5 `db4d83e473b043d45120ac9da1c516bb`（53M）。Gradle8.13（/opt/gradle813）rc=0 1m35s；claim_gate 4/4 PASS、release_check PASS name=0.7.18 code=71。入包验证用 claim_gate 源码断言（dex 中文为 MUTF-8/CESU-8，UTF-8 字节搜不到属既有坑，非失败）。RELEASES 首行已补文件名+md5。真机确认列 ⏳。
- **🔧 v0.7.18 真机闪退根治（16:21，用户贴崩溃栈 `Vertically scrollable component measured with infinity maximum height`）**：根因=`LinkDownloadScreen`(MainActivity.kt:3970) 根 Column 套内层 `verticalScroll`，嵌在 AppShell 外层 `verticalScroll(pageScroll)` 内 → 内层 infinity max height。**闭环为何没拦住（用户问「前面不是做过闭环了」）**：`scripts/check_scroll.py` 闸 v0.2.8 早已建，但从未接进构建、靠人记跑，上轮施工漏跑即复发（MO-12 第三次复发）。两处修（S-02 机制级非补丁）：①删 LinkDownloadScreen 内层 verticalScroll，滚动交外层；②`app/build.gradle.kts` 把 check_scroll.py 接进 Gradle `preBuild` 前置——任何 assemble 先跑，未登记滚动即 GradleException 失败，不再靠人记。验证：改后 check_scroll 实扫 PASS（11登记/10白名单）、selftest 正反双 PASS、`gradle checkScroll` task 独立跑通；claim 2/2、release_check 待出包补 md5。版本 0.7.19/code72。
- **v0.7.19 已交付（16:23）**：APK `/workspace/交付/知源-v0.7.19-嵌套滚动崩溃闭环根治版-debug.apk` md5 `9831a86cd05e1ba613d52615cda8df56`（53M）。Gradle8.13 rc=0（26s），日志 `> Task :app:checkScroll` 证实前置闸在 assemble 中真跑；release_check PASS name=0.7.19/code72、claim 2/2、check_scroll PASS+selftest 双 PASS。RELEASES 首行补 md5，真机列 ⏳。
- **E3 401 诊断补全施工（16:31，用户「施工」=同意上轮建议）**：真机图确认 MO-12 修复生效（六环页不闪退，E1 PASS/E2 UNKNOWN/E3 FAIL(http_401)/E4–E6 READY），但失败分支 `pan_shim.py:3803` 只带状态码 `rs`、丢了服务端正文（`pan.py:283` err_body=True 已回传 `(code, body)`），无法分辨风控/失效/需登录。改一处：401 时把正文片段（去换行截160字）拼进 detail，E3 一眼可辨——这才是「搬过来自己会修」的落点。
- **v0.7.20 已交付（16:32）**：APK `/workspace/交付/知源-v0.7.20-E3取链诊断补全版-debug.apk` md5 `857f06b151928c9bec9fc5318d3931b2`（53M）。Gradle8.13（/opt/gradle813）rc=0 21s，日志 `> Task :app:checkScroll` 前置闸真跑；claim 1/1 PASS、check_scroll PASS、py_compile OK、release_check PASS（0.7.20/code73）。
- **v0.7.20 真机结论（16:3x，用户贴图）**：诊断补全生效——E3 detail 带出服务端正文 `code 31001 / require login [pc web guest only allows single image]`，一眼可辨。但登录态切过去变 `21001 file not found`：我方登录取链走错接口（`pan_shim.py:594` `/1/clouddrive/file/download` body 仅 fids，用分享短码打"我的网盘文件下载"接口，云取只在转存后用），云取正解是带 fidToken/stoken 六字段免转存（QuarkApi.kt:566）或先转存拿新 fid（:120）。用户定「先做免登录下载的」→ 本轮聚焦游客态。
- **游客态按云取对齐施工（16:41，用户「先做免登陆下载的」=选游客态路径）**：取证发现游客态三处搬偏：①stoken body 缺 `support_visit_limit_private_share=true`（云取 getShareToken QuarkApi.kt:135）；②stoken/detail 用 PAN_UA、download 用 QUARK_PC_UA，云取全程 API_USER_AGENT（常量值与我方 QUARK_PC_UA 逐字相同）；③detail 缺 ver=2/_sort/_fetch_banner/fetch_relate_conversation 与 Origin 头（云取注释缺 Origin 可能 400）。改：pan.py `_pan_req` 开放可选 ua/origin（默认不变，十余处调用零影响）；pan_shim 步1 补字段+统一 UA、步2 对齐参数+Origin。claim 3/3 PASS、check_scroll PASS、py_compile OK。版本 0.7.21/code74。- **v0.7.21 已交付（16:46）**：APK `/workspace/交付/知源-v0.7.21-游客态按云取对齐版-debug.apk` md5 `2823b82fe04c91b0078c3ac7fcb72a05`（53M）。Gradle8.13 rc=0 22s，日志 `> Task :app:checkScroll` 前置闸真跑；claim 3/3、check_scroll PASS、py_compile OK、release_check PASS（0.7.21/code74）。owner=我 · next=真机丢回同一链接看游客态 E3 是否脱离 31001 · due=游客态能取则写 RELEASES ✅ 推进登录态，仍 31001 则保留诊断边界不假绿、转登录态 B 方案。
- **E1 假 PASS 根治施工（17:00，用户「修」=同意上轮建议）**：真机两图坐实——同一输入开关前后 E1 不同（图1 游客开 E1 假 PASS `平台=ERR id=认不出分享链接`，图2 登录关 E1 真 PASS）。根因：E1 只吃 text 不传 mode（MainActivity.kt:3937），开关不改变 E1；真 bug 是 `cmd_pan_parse` 认不出返回 `ERR|认不出分享链接`（pan_shim.py:3858/3862），而 `PanDownload.parse` 的 Ok 分支直接 `split("|")` 把 `platform="ERR"` 包成 Ok（:77-85），对比 `resolve()` 已正确处理 `LINK|`/`ERR|`（:111-116）。修：parse 识别 `ERR|` 前缀返回 OpResult.Err，认不出即 E1 标红。模式排查：门面内仅 parse 一处漏检（其余 split("|") 属本地 state/凭证/license 不同契约）。版本 v0.7.22/code75。- **v0.7.22 已交付（17:02）**：APK `/workspace/交付/知源-v0.7.22-E1假PASS根治版-debug.apk` md5 `6de26fd036661e4007bc90ba479fbb6d`（53M）。Gradle8.13（/opt/gradle813）rc=0 51s，日志 `> Task :app:checkScroll` 前置闸真跑；claim 2/2 PASS、check_scroll PASS、release_check PASS（0.7.22/code75）；dex 全扫 classes3/8 含 PanDownload+改动标记入包。owner=我 · next=真机丢认不出的链接看 E1 标红、正常链接 E1 仍真 PASS · due=真机确认后写 RELEASES ✅ 并推进登录态 B 方案。
- **v0.7.22 真机结论 + 新根因（17:08，用户贴图）**：E1 修复生效——真 PASS（`平台=quark id=f18abd176cd3`），不再假 PASS。但 E3 失败文案变成「游客取链未找到可下载文件（分享为空/需指定 file_ref）」（`pan_shim.py:3800` 的 `if not fid`）。沙箱实跑钉死根因：步1 token 成功（stoken 拿到，v0.7.21 私有分享对齐生效），步2 detail 返回 `HTTP 403 Invalid CORS request`——上轮 v0.7.21 我按云取加 `origin=pf0['referer']`=`https://pan.quark.cn/`（带尾斜杠），而云取 `QuarkApi.kt:185` 硬编码 `https://pan.quark.cn`（无斜杠）；CORS 规范 Origin 无 path，带斜杠直接 403。三变体铁证：无斜杠→200 拿到1文件 / 带斜杠→403 / 不传→200。且 `pan_shim.py:3787` 把 `ok=False` 折叠成空列表→`:3800` 报误导性"未找到可下载文件"，真 403 又被吞一次（同 E3 401 丢 body 病根）。owner=我 · next=改 origin 为无斜杠常量 + 把 detail 失败正文透进 E3 detail（不再折叠）· due=真机丢同一链接 E3 脱离 403/未找到、能列到文件并取链。
- **v0.7.21 真机两图定性（16:56，用户「打开开关和关闭开关出来的是这样」）**：游客态 ON → E1 显示 PASS 但 detail `平台=ERR id=认不出分享链接（platform/shareId 为空）`、E3 FAIL `游客取链当前仅夸克/UC 支持，平台=ERR`；登录态 OFF → E1 真 PASS `平台=quark id=f18abd176cd`、E3 FAIL `AUTH取直链失败 HTTP 404 code 21001 file not found`（上轮已定性=登录走错接口，未修）。
  - **新发现确定性 bug：E1 假 PASS（三态折叠，B-02）**。`cmd_pan_parse` 认不出时返回 `ERR|认不出分享链接（platform/shareId 为空）`（pan_shim.py:3860），但 `PanDownload.parse`（PanDownload.kt:77-85）split("|") 后**未检查 parts[0]=="ERR"**，parts=["ERR","认不出…"] 两者非空 → 判为 OpResult.Ok，ParsedShare(platform="ERR")。对比 `resolve()`（:111-116）正确识别 `LINK|`/`ERR|` 前缀。→ 认不出链接被伪装成 PASS，platform="ERR" 污染下游 E3。孤例（其余解析点均有三态），但污染整条判定链。
  - **parse 与 guestMode 无关**（MainActivity.kt:3937 `PanDownload.parse(text)` 只吃文本、不传 mode）→ 两图 E1 不同只能来自两次输入文本不同（截图框内链接被截断，具体差异无法判定）。
  - 本轮只诊断 + 落盘，零代码改动。owner=我 · next=修 E1 假 PASS（PanDownload.parse 识别 ERR| 前缀 → OpResult.Err，认不出链接 E1 正确标 FAIL）· due=用户确认后施工出包，不跳步。
- **v0.7.20 真机确认（16:34，用户贴真机图）**：E3 detail 已带出服务端正文 `{"status":401,"code":31001,"message":"require login [pc web guest only allows single image]",...}` —— 诊断补全生效，一眼可辨。六环页不闪退（MO-12 保持根治）。定性：31001=需登录，云取 `QuarkApi.kt:472/476/530` 明确游客态仅约 50MB 小文件可用、这条必须登录，云取游客态同样取不到 → 非我方 bug、非风控、非失效。出路：六环页游客开关（MainActivity.kt:3911/3982）关掉切 LOGIN，夸克已登录即可取。owner=我 · next=真机关闭游客开关切登录态重跑同一链接，E3 应 PASS 并走通落盘→中台 · due=全流程通后写 RELEASES ✅ 并推进 P1。
- **v0.7.20 登录态真机确认（16:37，用户贴真机图）**：切登录态后 E3 从 `31001 require login` 变为 `HTTP 404 / code 21001 file not found`，file_id 回显 `[f18abd176cd3]`。取证坐实**我方登录取链走错接口**：`cmd_pan_resolve(mode=login)` 因 UI 未传 fileRef（`PanDownload.resolve` 默认 `fileRef=""`，MainActivity.kt:3935/3947 只传 mode）→ `file_ref or share_id` 用分享短码 → `_resolve_dlink` → `_quark_my_dlink`（pan_shim.py:594）打 `/1/clouddrive/file/download`、body 仅 `{'fids':[file_id]}`（:613/:624）——这是**"我的网盘文件下载"接口**（对齐云取 `getDownloadLink` QuarkApi.kt:443，转存后才用），分享短码不是登录账号名下 fid → 21001。云取对分享链接登录态走两条正解：①免转存 `getShareDownloadLinkWithoutSave` body 六字段 `fids/fids_token/pwd_id/stoken/speedup_session/token`（QuarkApi.kt:566-576）；②先转存拿新 fid 再 getDownloadLink（QuarkResolveRepository.kt:120 注释明说为躲 21001）。**这恰是 E2 未接入的代价**：E1 只解 shareId、未解 fidToken/stoken，六环页 E2 自己标 UNKNOWN。**无法判定**：方括号 `[...]` 是否我方双重包裹（仅见服务端响应回显，未见请求 body 原文）。owner=我 · next=按云取补登录分享取链（E2 解 fidToken/stoken + 六字段 body，或转存拿新 fid）· due=E3 登录态 PASS 并走通落盘→中台，不跳步等用户确认走哪条。

## ✅ 已交付：v0.5.9 UC视频HLS下载版（2026-11-30 22:02，用户「授权施工」）
- APK：`/workspace/交付/知源-v0.5.9-UC视频HLS下载版-debug.apk` md5 `d0f52d8ad4704f1aa84a5fcae8cb6fde`（Gradle8.13 rc=0，16s；解 pyc 验 hls_engine 模块 + pan_shim 的 download_hls 调用入包）。
- 自检 117 项（114→117）；claims 12 断言全在；机检全绿。owner=我 · next=真机复测（应下到完整原片mp4；若失败带HLS诊断一次定位）· due=已交付，待真机确认。

## 📌 施工记录：v0.5.9 UC视频HLS下载版（2026-11-30 21:5x，用户「授权施工」）
- 真根因（v0.5.8 观测诊断确证）：UC视频原画直链是 m3u8(#EXTM3U/#EXT-X-PLAYLIST-TYPE:VOD/CL=15131)，非视频文件；465.5MB是HLS流总大小。通用Range下载把15KB列表当文件→0.0MB。前几版头对齐/无Range复探方向全错。
- 云取实证：TurboDownloadManager.kt:995把.m3u8路由HLS装配后端，实现在native .so（libturbodl_engine.so, app/build.gradle.kts:768），Kotlin无源码可抄；NativePreviewRouting.kt:93-104靠扩展名识别；AES-128旧实现支持但.so不可读。
- 改：新增 hls_engine.py（纯Python VOD HLS：m3u8解析→ts相对路径补全→逐片带Cookie/UA/Ref下载→按序拼接mp4；AES-128明确拒绝；非m3u8返NOT_HLS）；cmd_pan_fetch对UC视频优先试HLS、显式带Cookie（dl_headers不含Cookie的真bug已修）、NOT_HLS/异常回退通用下载。普通文件/夸克零改动。
- 自检117项（114→117，新增v0.5.9七项）；机检全绿（DL-01 PASS，MO-16既有债）。owner=我 · next=编译出包+登记三台账+真机复测 · due=本轮。


## ✅ 已交付：v0.5.8 探测观测版（2026-11-30 21:48，用户「授权施工」）
- APK：`/workspace/交付/知源-v0.5.8-探测观测版-debug.apk` md5 `b1f8051fe064f8d5bda592994bc1d0a3`（Gradle8.13 rc=0，23s 完整重编；解 pyc 验 probe 参数含 expected_size/obs、闭包 _small_suspicious 阈值 1MB、size_mismatch_err 含 obs 入包）。
- 自检 110 项（107→110）；claims 8 断言全在；机检全绿。owner=我 · next=真机复测（无Range复探可能直接修好；若仍失败，错误文案带探测诊断[HTTP/body]，一次定位）· due=已交付，待真机确认。

## 📌 施工记录：v0.5.8 探测观测版（2026-11-30 21:4x，用户「授权施工」）
- 根因链收敛：v0.5.7 真机标注 1352.7→465.5MB（=play_info.size，证明取链全链已通），但直链实际仍 0.0MB——range 首探 bytes=0-0 拿到极小 total 疑似错误页；probe 不记录 HTTP 状态/响应体，无从判定 0.0MB 是 403 错误页还是 206 total=0。
- 改（只动探测层）：① probe 加可选 expected_size/obs；② 极小 total(<1MB) 自动无 Range GET 复探真实 Content-Length（照云取 engine_fallback.go:81/115）——可能直接修好；③ probe 把首探/复探 HTTP 状态/Content-Range/响应体前80字节写入 obs；④ size_mismatch_err 透出 obs 到错误文案，真机一次定位。取链/头/普通下载零改动。
- 自检 110 项（107→110）；机检全绿（DL-01 PASS，MO-16 既有债无关）。owner=我 · next=编译出包+登记三台账+真机复测 · due=本轮。


## ✅ 已交付：v0.5.7 UC视频原画链下载头对齐版（2026-11-30 21:39，用户「授权施工」）
- APK：`/workspace/交付/知源-v0.5.7-UC视频下载头对齐版-debug.apk` md5 `69069b450f1048d003bc02b00be67275`（Gradle8.13 rc=0；解 pyc 验 `_bind_link_meta`/`_dl_url` 含 header_override + 3 新函数入包）。
- 自检 107 项（104→107）；claims 7 断言全在源码；panel_align 13/13、capability 17/17、ui_token/lane_guard 绿、DL-01 PASS。
- owner=我 · next=真机用该 1.32GB 文件复测（原画链应下到完整原片；若仍 0.0MB 则导出诊断定位）· due=已交付，待真机确认。

## 📌 施工记录：v0.5.7 UC视频原画链下载头对齐版（2026-11-30 21:3x，用户「授权施工」）
- 根因：v0.5.6 原画链取到直链但真机下载 0.0MB（错误页）——下载头没对齐云取。UC 原画 OSS 直链按 Referer/Origin 鉴权；我方缺 Origin、Referer 错用 pan.quark.cn、UA 用 Electron 串。云取正确头：UCConstants.kt:28/30/32 + UCCoudViewModel.kt:328-333/392（Chrome/120 UA + drive.uc.cn Referer/Origin + 登录 Cookie）。
- 改：① `pan_shim.py` 新增 `uc_video_download_headers()`/`parse_video_preview_size()` 纯函数 + 三常量；② `_uc_video_original_dlink` 返回 `(url,size)`；③ `_dl_url` 加 `header_override`（仅原画链传入时覆盖，普通路径零改动，QUARK_PC_UA 不污染——否则 23018）；④ 用 play_info.size 做 expected_size；⑤ 清除 v0.5.5 "会员试看片段/开会员"臆断文案。
- 边界：沙箱无真账号，头对齐为源码实证 + 强推测，0.0MB 是否纯由头引起需真机确认。owner=我 · next=编译出包+登记三台账+真机复测 · due=本轮。


## ✅ 已交付：v0.5.6 UC视频原画直链版（2026-11-30 21:1x，用户「施工」授权）
- APK：`/workspace/交付/知源-v0.5.6-UC视频原画直链版-debug.apk` md5 `1edd8b52514d035f186cb8cade5b9c51`（Gradle8.13 rc=0）。

- 触发：用户质疑「下载和会员有啥关系，下载用的是我们的下载机制」——推翻我 v0.5.5 写进产品的「会员试看片段」臆断文案（已认错撤回）。真 bug：UC 1.32GB 视频下成 14.6MB 错文件，v0.5.5 size 校验只识别错文件、未修根因。
- 取证（子代理实读云取源码 YunGet-main）：`UCCoudViewModel.kt:274` 明证「UC 非会员视频直接取链(OSS/play)会被换成 14.6MB 官方宣传片」；解法 `:279-302` 自动建1天分享→解析拿 pwd_id/stoken/fid_token→`video_preview` 取原画直链（play_info.url）。`UCApi.kt:588/634` 换片源码明证。夸克侧无 video_preview（QuarkApi.kt 全仓搜证）。我方取链参数与云取一致（排除参数问题）；`pan.py:469-471` 本就有带分享凭证取链能力，但 App 下载链 `cmd_pan_fetch` 只传 file.id+size、无凭证。
- 施工（照云取走、不自造）：`pan_shim.py` 新增 4 纯函数（is_uc_video_name/uc_share_create_body/uc_video_preview_query/parse_video_preview_url）+ `_uc_video_original_dlink` 6步链（建分享→task轮询→share/password→share/token→transfer_share/detail→video_preview），逐参数对齐云取 UCApi.kt。cmd_pan_fetch 加 file_name 参数，UC 视频优先原画链、失败回退 v0.5.2 原链（零回归）；Kotlin 两 adapter 传 file.name；DL-01 SOP 断言同步新签名。
- 验证：py_compile OK；自检 104 项（100→104，新增 v0.5.6 四条）；panel_align 13/13、capability 17/17、ui_token 绿、apply_sop DL-01 PASS（MO-16 是既有账目债、指向已删代码、与本次无关）。
- 边界（三态诚实）：沙箱无真账号，video_preview 全链端到端**无法判定**；只落地可证的纯函数+参数对齐。真机必须用该 1.32GB 文件验证。owner=我 · next=真机用该 1.32GB 文件验能否拿到完整原片（成功=下到1.32GB、失败应回退原链被size校验红字拦截）· due=用户真机确认。


## ✅ 已交付：v0.5.5 下载大小一致性校验版（2026-11-30 21:0x，用户「授权施工」）
- 触发：用户真机「下载大文件下载的是错误的，官方 1.32GB，下载出来不是原文件」+ 三张截图（官方列表 1.32GB / UC 官方播放器弹「开通会员享高清高速播放」且进度仅 1:00 / 我方下载历史 14.6MB X-MATROSKA）。
- 根因（确证+推测分离）：确证——`QuarkAdapter.kt:47`/`NetDiskAdapter.kt:60` fetch 只传 `file.id` 不传 `file.size`；`cmd_pan_fetch(file_id,platform,dest_path,chunks)` 无 expected_size 形参（`pan_shim.py:3289`）；`dl_engine.download` 只信 `probe()` 从直链读的 total、从不与网盘标注 size 对照（`:606`），下完即写 DONE。推测——UC 非会员对该大文件返回 1 分钟试看片段直链（14.6MB），沙箱无真账号未直接取链验证，证据链强（官方播放器弹会员+size 差 98.9%）。
- 修（机制级根治，一处贯通）：①`dl_engine.size_mismatch_err(total,expected_size)` 纯函数——差异>10% 判试看片段/受限文件，`expected_size<=0` 不臆断；②`download(...,expected_size=0)` 在 probe 后、落盘前拦截，写 state=ERR 不写 DONE；分片降级单流递归透传 expected_size；③`cmd_pan_fetch(...,expected_size='0')` → `_dl_url(...,expected_size=0)` → `dl_engine.download` 全链贯通；④Kotlin 两 adapter fetch 传 `file.size.toString()`（file 已含 size，Model.kt:41）；⑤DL-01 SOP 断言同步新签名（`TreasureScreen.kt:546`/`apply_sop.py:600,602` 旧签名硬编码，不改会机检红）。
- 验证：py_compile OK；test_dl_engine 100 项自检（96→100，新增 v0.5.5 四条：试看片段拦截/正常±10%放行/无标注不臆断/±10%边界）；panel_align 13/13、capability 17/17、ui_token 绿、lane_guard 绿、release_check PASS、claim_gate 3/3（均改前版本跑过，签改后仅 Python 单测覆盖）。
- 出包：Gradle8.13 rc=0（/tmp/build_size.log）；APK `/workspace/交付/知源-v0.5.5-下载大小一致性校验版-debug.apk` md5 `36356b737eb62381fbc44e051dbb2294`；version 0.5.5/code38；dex 验 `cmd_pan_fetch+expected_size` 入包（classes3.dex）；release_check/claim_gate 复检绿。
- owner=我 · next=真机用该 1.32GB 文件复测（非会员应红字提示「直链实际 14.0MB 与网盘标注 1260.4MB 严重不符」、会员应下到完整原片）；确认后写 SOP · due=真机确认。

## ✅ 已交付：v0.5.4 安装权限声明版（2026-11-30 20:5x，用户「授权施工」）
- 触发：用户真机「提示说我没有安装权限，点开了没有，应该是代码问题」+「看下载速度和安装权限」→ 授权施工。
- 权限根因（实查非猜）：`AndroidManifest.xml` 无 `REQUEST_INSTALL_PACKAGES`（原 grep NONE），全代码无安装调起（保存走 MediaStore、`MainActivity.kt:3961` 打开走 `ACTION_VIEW`+mime）。Android 8+ 该权限不声明→系统「安装未知应用」设置不出现本应用开关，用户"点开没反应"对得上。
- 修：`AndroidManifest.xml:13` 加 `<uses-permission android:name="android.permission.REQUEST_INSTALL_PACKAGES"/>`。用户安装 v0.5.4 后需到 系统设置→应用→知源→安装未知应用 打开开关（首次安装 APK 时系统也会弹授权）。
- 提速项：子代理取证推翻上一轮方案——alist quark_uc 驱动实测 10MB/片、并发 3（`raw.githubusercontent.com/AlistGo/alist/v3.66.0/drivers/quark_uc/driver.go` Init `DownConcurrency→3`/`DownPartSize→10`），我方 12MB/3片（`pan_shim.py:932-933` max_chunks=4 + `dl_engine.py:36,643` 4MB对齐）已在最优区间；「串行提交防412」真实出处是 aliyunpan issue #525 非 alist（本文件旧 :78 出处挂错，待订正）。16并发会否触发412真机未测=无法判定；35MB属速率不可比窗口。**故撤回细分片/16并发改动，不拿未验证改动冒充提速**。
- 验证：Gradle8.13 rc=0（/tmp/build_perm.log）；解包 APK 二进制 manifest 的 UTF-16 字符串池命中 `REQUEST_INSTALL_PACKAGES`；py_compile OK；release_check T3 首行登记补后复检。
- 出包：`/workspace/交付/知源-v0.5.4-安装权限声明版-debug.apk` md5 `6d013bad6d734865fab05726b29fa834`；version 0.5.4/code37。
- owner=我 · next=真机装 v0.5.4：安装 APK 时不再报无权限（或系统设置出现开关）；下载仍正常。提速待 ≥200MB 真机 A/B 数据再定，不盲改 · due=真机确认才落完成态。

> 本文件是当前任务的进度唯一真源（跨会话 / 跨模型 / 跨压缩稳定）。每轮开工、收尾更新。
> 「看进度」直接读本文件，不再翻 transcript、也不依赖平台全局任务台账（788 条跨项目污染）。
> 身份见 `ENV_ID.json`；交付 APK 在 `/workspace/交付`。
> **写 SOP 前必读**：`SOP编写规范.md`（五态分类 + 新增条目 6 步流程，2026-11-27 用户拍板云盘按五态分、不按平台分）。

## ✅ 已交付：v0.5.3 真机确认即收尾机制版 + UC-03 SOP
- **触发**：用户「到哪了，写 sop 了没」→ 实查 SOP 没写、RELEASES 真机列 ⏳ 未回真；用户质问「你不是说已经机制化，为何还要我提醒」→ 认账：机制只做了拦截侧（confirm_gate 不许没确认宣布完成），没做「真机确认→触发收尾」链，且这是模式（v0.4.5~v0.5.2 真机列全 ⏳）。用户「同意，施工」+ 中途纠偏「不要打补丁，从根源修」。
- **根修（非补丁）**：①`scripts/confirm_delivery.py` 单一原子入口——一次调用完成账本 verify + RELEASES 回真 + PROGRESS 收尾 + 一致性自检，幂等可重跑；②`verify/confirmation_gate.py` 纯函数闸（E1 标✅无账本 / E2 进度未收尾 / E3 账本确认却⏳），两脚本 selftest 4/4 正反变异通过；③施工中发现并根修两处机制 bug：gate 正则 `re.S`+`.*` 贪婪吞掉标记行致 E2 误报（改 `^##[^\n]*版本` 同行匹配）、confirm 的 PROGRESS 子串替换留半截旧句「不宣称根治」（改整行替换）。
- **v0.5.2 真机确认原子收尾**：账本 WS-024 verify=yes（绑 UC-03）+ RELEASES ⏳→✅ + PROGRESS owner 行收尾；`apply_sop.py gate UC-03` PASS（真机确认 1/未确认 0）。
- **UC-03 SOP 6 步**：定态下载态 / id UC-03 / `TreasureScreen.kt:316` 十字段 SopEntry + `:1125` CLOUD_STATE_OF 登记 + `apply_sop.py:310` verify 型 patch；verify UC-03 4/4 断言在位。角标 ALL_CLOUD_SOPS.size 自动 +1。
- **机检**：96/96 自检 + 承诺闸 6/6 + 对齐 13/13 + 能力 17/17 + ui_token 绿 + 真机确认闸绿 + py_compile OK + apply_sop sync-kotlin 双向差集 0 + Gradle 8.13 rc=0（BUILD SUCCESSFUL 56s）。
- **出包**：`/workspace/交付/知源-v0.5.3-真机确认即收尾机制版-debug.apk` md5 `f38c11cba44225972158be8d0723e191`（54,958,246 bytes）；解包 UC-03 标题串在 classes3.dex 命中 1 处（SOP 进 dex 实证）。
- **三态诚实**：v0.5.2 真机下载 403 根治已用户确认（35.3MB apk 100%/206 分片）；机制本身 selftest 正反变异实证；v0.5.3 为机制/SOP 改动、功能同 v0.5.2，真机列保持 ⏳ 不冒认。owner=我 · next=用户真机装 v0.5.3 验证 SOP 条目可见 + 下载仍正常（可选，非阻塞）。due=用户真机反馈或默认通过。

## ✅ 已交付：v0.5.2 照云取走精确参数对齐版（UA + 取链 query）
- **触发**：真机装 v0.5.1 点 UC 36.1MB apk 仍 403（照云取走四机制全接仍失败）；用户确认文件「从自己网盘」（排除分享 __pugs 路线）；令「去看云取，照着做」。
- **定性（B-02 三源交叉）**：子代理逐行深读云取登录态下载链——v0.5.1 搬了四机制行为但漏了云取两个**硬编码常量**。真差异：`QuarkConstants.kt:28-30` UA=`Electron/18.3.5.12-a038f7b798 ... Channel/pckk_other_ch`（app 仍是第三方 quark-drive-mcp 的 18.3.5.4/395ed7d3）；`QuarkConstants.kt:63` query=`pr=ucpro&fr=pc&sys=win32&ve=3.23.2`（app 是空 uc_param_str、无 sys/ve）。云取全仓 `x_pan_*` 零匹配，再证 OAuth 是自造。
- **施工**：①`pan_shim.QUARK_PC_UA` 对齐云取精确串（取链下载共用 PAN_UA，一处生效）；②两处取链入口（`_quark_my_dlink`、`cmd_pan_link`）query 补 sys/ve 去 uc_param_str，UC 的 pr=UCBrowser 由现有 replace 保留不臆改。③B 项 skipProbeWhenSizeKnown **经架构评估未启用**：app 取链未带出 size、probe 是 total 唯一通道且含 412/416 兜底（dl_engine.py:234-248），强行跳过会 total=0 失败——诚实记为未启用（同 v0.5.0 MD3 处理）。
- **三态诚实**：沙箱无真账号 Cookie，端到端能否根治真机 36MB apk 403 无法验证；云取登录态大文件真机是否走通用户未确认（无法判定）；不宣称根治、不写 SOP。
- **机检**：96/96 自检（含 v0.5.2 两条对齐单测）+ 承诺闸 4/4 + 对齐 13/13 + 能力 17/17 + ui_token 绿 + lane_guard 绿 + py_compile OK + Gradle 8.13 rc=0。
- **已出包（2026-11-30）**：`/workspace/交付/知源-v0.5.2-照云取参数对齐版-debug.apk` md5 `29e3b5cf664a9073c89050fd44481300`（54,941,858 bytes）。
owner=我 · done=已真机确认 · **✅ 真机已确认（2026-11-30 20:21）**：用户真机 2026-11-30 20:08 反馈：装 v0.5.2 点 35.3MB apk 下载 100% 完成、满屏 HTTP 206 分片生效，403 根治。三处已由 confirm_delivery 原子收尾。

## ✅ 已交付：v0.5.1 照云取走纠正版（砍 OAuth 自造通道 + 接全四机制）
- **触发**：真机装 v0.5.0 点 UC apk（魔音音乐_5.1.0.apk 35.3MB）仍 403，红字首次带出 v0.4.9 埋的诊断：`官方通道诊断[取链:开放平台取链失败(errno 404): HTTP 4... {"status":-1,...}]`。用户质问「云取走通为何自造通道」。
- **定性（B-02）**：`errno 404` = HTTP 404（`quark_openapi.py:135` 把 `e.code` 塞进 errno），即 v0.4.7 自造的 OAuth 端点 `/open/v1/file/multi_get_download_url` 根本不通；云取源码从无 `open-api-drive.quark.cn` 域名——OAuth 优先是偏离，认账。
- **施工（照云取走）**：①砍 OAuth 优先——`pan_shim.OAUTH_FIRST=False` 开关常量，默认只走云取唯一路线（网页 Cookie 取链 `/1/clouddrive/file/download`）；OAuth 代码保留可开做对照实验。②接全 MD2/MD3/MD4——MD2 取链时刻头固化 `.linkmeta`（UA/Referer/Cookie，size 来自取链 API 重试不冲掉）；MD3 鉴权失败按 size 双校验决定清片/续传（size 一致不清片按字节续传，云取 stable key 复用分片）；MD4 403 重试降 curl UA（`fallback_ua`，仅 quark/uc，`_dl_url` 加 `ua_override` 默认 None）。③`lane_guard` 守界从"禁 ua_override"改为"默认必须 None"（真降级须显式传值，百度路 UA 不切换仍锁死）。
- **三态诚实**：沙箱无真账号 Cookie，端到端能否根治真机 35.3MB apk 403 无法验证；UA 降级具体串在外部 aar 无法判定、不臆造。不宣称根治、不写 SOP。
- **机检**：94/94 自检（含 v0.5.1 四条接线单测）+ 承诺闸 6/6 + 对齐 13/13 + 能力 17/17 + ui_token 绿 + lane_guard 绿 + py_compile OK + Gradle 8.13 rc=0。
- **已出包（2026-11-30）**：`/workspace/交付/知源-v0.5.1-照云取走纠正版-debug.apk` md5 `03a23a7c77939beee99a7cf3774db24c`（54,941,866 bytes）。
- owner=我 · next=待用户真机装 v0.5.1 点 UC apk 复测；红字仍发我定真因。due=用户真机反馈。真机登录态确认前不宣称根治、不写 SOP。

## ✅ 已交付：v0.5.0 云取登录态四机制移植（施工ing→出包）
- 用户令「按云取走，云取走通了为何我们还要自己造」→ 纠正方向：严格照云取源码搬四机制，不自创协议、不改登录方式、不作废已绑 Cookie。
- 子代理逐行实证四机制（行号见 PROGRESS 查证里程碑）：①Cookie 新鲜度合并 ②取链时刻头固化 ③换链 size 双校验 ④403 UA 降级。
- 施工（用户「施工」=MD1→MD4）：四个纯函数落 `dl_engine.py:485+`（merge_from_setcookies/without_puus/bind_link_headers/rebind_cookie/should_clear_parts/fallback_ua，带云取行号注释）；**MD1 接线启用**——`pan.py` 新增 `http_get_cookie_aware`（独立函数不改单一事实源 http_get，零影响其它调用），`pan_shim._quark_my_dlink` 取链读响应 Set-Cookie → `_merge_cookie_freshness` 合并 __puus/__pus 回写凭证（有变化才写、非 quark/uc 不碰、无能力降级 _pan_req 零回归）。
- **三态诚实**：MD2/MD3/MD4 纯函数已备但**接线未启用**——沙箱无真账号 Cookie，端到端能否根治真机 40MB apk 403 无法判定，不冒然改下载/清片策略（防坏文件合并）；UA 降级具体串在外部 TurboDL aar 无法判定，不臆造。不宣称根治、不写 SOP。
- 机检：test_dl_engine 90/90 PASS（新增四机制纯函数+接线自检）、承诺闸 5/5、对齐 13/13、能力 17/17、ui_token 绿、py_compile OK。
- **已出包（2026-11-30）**：`/workspace/交付/知源-v0.5.0-云取四机制移植版-debug.apk` md5 `4d7aa1d84225a0a27a452b157f504c47`（54,941,862 bytes）。Gradle 8.13 rc=0（首用系统 gradle 9.3 报 VersionNumber 缺失 rc=1，换 `/opt/gradle813/gradle-8.13` 后 BUILD SUCCESSFUL）。
- owner=我 · next=待用户拍板：①要不要把 MD2/MD3/MD4 接线也启用（需真机配合验证，风险=未验证的换链/清片/UA 可能引入坏文件合并）；②或先真机测 v0.5.0 的 MD1（Cookie 新鲜度合并）是否让 UC/quark 403 有变化。due=用户定。真机登录态确认前不宣称根治、不写 SOP。

## 🔬 查证里程碑（2026-11-30）：沙箱游客态 UC 下载真跑通 + 云取完整源码核对
- 用户令「深挖到沙箱跑通 UC 下载」。零 APK 施工，纯查证 + PoC。
- **云取(YunGet)完整源码核对**（33.7MB zip，UNZIP_OK）：raw 直取结论三支柱全坐实、行号无误——`QuarkApi.kt:41-91/421-434/806-812`（`__puus/__pus` 每次响应合并回 Cookie 落库）、`:559`（直链签名绑定取链时刻 Cookie）、`QuarkCdn.kt:22-30`（`fastest()` 原样返回直链，改写 host/探测触发 412）、`TurboDownloadManager.kt:975/1964-1986`（请求头持久化到 DB + 过期自动换链续传）、`:499`（403 时浏览器 UA 自动降级 curl/aria2）。额外发现：云取**不走官方 OAuth**，走网页 Cookie + 新鲜度维护，与我此前"必须 OAuth"判断相左。
- **沙箱真跑通（游客态单图，全程无账号 Cookie）**：出口国内电信 IP（43.139.x / 114.132.x，非机房墙外）；复刻协议四步 `sharepage/token`(pwd_id+passcode+share_for_transfer=true) → `transfer_share/detail`(带 stoken，Referer=fast.uc.cn，拿与 stoken 绑定的 share_fid_token) → `file/download`(entry=ft) → CDN Range 分段下载。靶子 `6626715a08684` 单图 5,656,228B，实下 md5 `08d468bf1cb0be3190ecb14e7fb19eab` = API 返回 md5 ✅，PNG 结构校验 OK（1773×2364 RGB）。两次复跑 PASS。
- **关键边界（三态诚实）**：确定①游客态仅允许单图/小文件，40MB zip/190MB zip 取链即返回 `31001 require login [pc web guest only allows single image]`（服务端限制，非协议错、非 CDN 403）；确定②`__pugs` 是 download 响应才下发、须回带 CDN；确定③UC 的 `share_fid_token` 必须走 transfer_share/detail+stoken，用 v2/detail+passcode 拿的 token 会 `41020 token校验异常`。**无法判定**：真机登录态 40MB apk 的 403 根因——沙箱无账号 Cookie，游客态跑通不能替代登录态验证。
- **产物**：`/workspace/交付/UC游客态下载PoC-沙箱复现.py`（可复现）、`/workspace/交付/沙箱UC游客下载验证.png`（5.6MB 实证）。
- owner=我 · next=待用户定：①移植云取登录态机制（Cookie 新鲜度合并 + 请求头成对绑定 + 403/410 换链续传 + UA 降级）出 v0.5.0（不改登录方式、不作废已绑 Cookie）；②维持 v0.4.9 OAuth 等真机诊断头。due=用户拍板。真机登录态确认前不宣称根治、不写 SOP。

## 🔨 当前在途：v0.4.9 官方通道诊断版（施工ing）
- 真机反馈：v0.4.8 官方授权成功（UI 显示「已授权：剩余约7天」），但点 UC apk 仍 403、红字是网页 Cookie 降级的兜底文案；填进输入框的 32 位十六进制串报 errno 11022「授权码已使用」（非 AAC- 码，忽略即可）。
- 定性：授权 token 有效、官方通道被触发却没走通，`cmd_pan_fetch` 的官方通道取链失败/异常/CDN 失败全被 `except: pass` 吞（`pan_shim.py:3235-3236` 旧），最终红字只显示网页降级兜底 → 失败点（取链 errno vs CDN 状态）无法判定。沙箱无账号无法定真因，属"无法判定"，不猜。
- 施工：① `_attempt` 官方通道每步失败留痕——取链失败记 errno、CDN 下载被拒记状态、异常记类型消息，每次 attempt 重置只留最终次；② token 侧读不到/异常也留痕（`_token_diag`，暴露 UI 显示已授权但 Python 读不到的情况）；③ 失败红字拼「｜官方通道诊断[…]」，成功路径/其它平台零影响、限长不堆整段。
- 机检：test_dl_engine 82/82 PASS（新增两条 v0.4.9 诊断自检）；承诺闸 4/4 + selftest、对齐 13/13、能力 17/17、ui_token 绿、py_compile OK。
- **已出包（2026-11-30）**：`/workspace/交付/知源-v0.4.9-官方通道诊断版-debug.apk` md5 `ca8bba79e63f9204d27eafb8b424f393`（54,941,878 bytes）。Gradle 8.13 rc=0。
- owner=我 · next=真机：装 v0.4.9 → 点 UC apk → 看红字末尾「｜官方通道诊断[…]」内容（取链 errno / CDN 状态 / token 态）→ 发我定真因再对症改。due=用户真机测。真机确认前 RELEASES 0.4.9 保持 ⏳、不写 SOP。

## ✅ 已交付：v0.4.8 授权码回填（修 v0.4.7 OAuth 卡点）
- 真机反馈：v0.4.7 点「浏览器授权」跳夸克页，页面显示「还差一步，复制授权码 AAC-… 回到 Agent 会话粘贴发送」——官方是**授权码回填模式**，v0.4.7 只做了自动轮询（`aac_by_pagecode`）、UI 无粘贴框，用户拿到码没地方填，卡死。
- 三态：确定底层 `cmd_quark_oauth_token(aac)` 能吃 `AAC-` 码换 token 落私有目录（`quark_openapi.py:250-277`）、门面 `QuarkOAuth.exchange` 在（`QuarkOAuth.kt:54`），只缺 UI 回填口；确定 v0.4.7 官方授权区只有「浏览器授权」+「清除」两按钮（`CloudLoginSheet.kt:419-443`）；无法判定轮询那条路是否会自己拿到码（授权页既让回填，多半不）。
- 施工：① `CloudLoginSheet` 加 `oaacInput` 状态 + 授权码粘贴框 +「用授权码完成授权」按钮，调 `QuarkOAuth.exchange(code, plat)`；② `doExchangeAac()` 先清 `oauthPoll` 停自动轮询，防两协程同写 `oauthHint` 竞态；③ 补 AAC- 横线码透传单测。
- 机检：test_dl_engine 80/80 PASS；承诺闸 4/4 + selftest、对齐 13/13、能力 17/17、ui_token 绿、py_compile OK。
- **已出包（2026-11-30）**：`/workspace/交付/知源-v0.4.8-授权码回填版-debug.apk` md5 `7280acd4b04aae171a3910aa9a459134`（54,941,878 bytes）。Gradle 8.13 rc=0。
- owner=我 · next=真机：云盘页点「重绑」→官方授权区点「浏览器授权」→授权页复制 AAC- 码→粘贴到新框→点「用授权码完成授权」→看提示「官方授权完成」→再点 UC apk 看是否不再 403。due=用户真机测。真机确认前 RELEASES 0.4.8 保持 ⏳、不写 SOP。

## ✅ 已交付：v0.4.7 官方 OAuth 接入根治 UC/Quark 403
- 用户诉求：真机反馈 v0.4.6 降并发到4后 UC apk 仍 403，要求从根上。三源查证坐实协议：官方 quark-skill-driver v0.1.1 源码（auth/api.go 授权四端点在 `/agent/v1/*`、authorizePageReq/exchangeReq 字段、TokenSet 字段；api/client.go `Do` 签名三头+Bearer；README 传输表明确 CDN 下载鉴权=`Cookie: x_pan_client_id+x_pan_access_token` 缺省即 412、真机「下载回读✅（Cookie 鉴权修复后）」）。
- **底座纠错**：v0.4.6 的 `quark_openapi.py` 端点写成 `/open/v1/oauth/*`（错误），实际 `/agent/v1/*`；v0.4.7 修正并补全。
- 施工（用户「施工」=接 A）：① `quark_openapi.py` 补全四步 `cmd_quark_oauth_begin/poll/token/open_dlink` + `cdn_auth_cookie`，token 落私有 0600（与网页 Cookie 分离，不覆盖）；② `cmd_pan_fetch` 官方 token 优先取链+CDN 专用 Cookie 下载、失败静默降级网页 Cookie、双缺明确报错；③ Kotlin 新建 `QuarkOAuth.kt` 门面 + `CloudLoginSheet` 加「官方授权（根治403）」区（Intent.ACTION_VIEW 拉浏览器→2s轮询180s→aac 换 token→落库）；④ D 文案去重（通道错误只留一处「非登录态」）。
- 三态诚实：沙箱无真账号，**OAuth 端到端授权 + CDN 下载能否成功无法验证**（单测只覆盖纯函数：签名/端点/参数/Cookie/降级）。同账号仅一助手在线会互踢（errno 11001/53000），重授权会使本地凭证失效。未真机确认前不宣称根治。
- 机检：test_dl_engine 79/79 PASS（新增 A接入四项纯函数自检）；承诺闸 6/6 + selftest PASS、对齐 13/13、能力 17/17、ui_token 绿、py_compile OK。
- **已出包（2026-11-30）**：`/workspace/交付/知源-v0.4.7-官方OAuth根治403版-debug.apk` md5 `eacfea8dfa717bac2e348ce4c555d304`（54,925,494 bytes）。Gradle 8.13 rc=0。
- owner=我 · next=真机验证：云盘登录面板对 quark/uc 点「浏览器授权」→夸克/UC 页确认→回 App 看是否提示「官方授权完成」→再点那个 UC apk 下载，看是否不再 403。due=用户真机测。真机确认前 RELEASES 0.4.7 保持 ⏳、不写 SOP。

## ✅ 已交付：v0.4.6 UC/Quark 403 从根上 + 三项止血（底座+BCD）
- 用户诉求：403 从根上解决，先看业内和官方。查证三源：仓库 `pan.py:176-181`（UC CDN 18/18 403、5组头实验全403、与请求头无关——机房出口被拒）；官方 quark-skill-driver v0.1.1（真机核验：CDN 下载鉴权依赖 `Cookie: x_pan_client_id + x_pan_access_token`，缺省即 412；当前网页 Cookie 路线从不带这两头）；业内 alist-tvbox#1082（API全通+带全头仍412，v5.0.18 靠**串行提交**修复并发412）。
- 根因分层：①路线层（真根）——网页端取链，CDN 只认开放平台鉴权 Cookie；②风控层——机房出口/并发提交触发 CDN 拒绝；③打包层——单文件失败整体失败。
- 三态诚实：A 官方 OAuth 协议要素（clientID/signKey/签名算法/端点）已公开取到，但**沙箱无真实账号，OAuth 授权链与真机下载无法端到端验证**；signKey 公开可取、AGPL 只借鉴协议要素不复制源码、改登录方式需用户拍板——用户选「底座+BCD一起做」，A 默认不接调用链，仅能力储备。
- 施工（用户选底座+BCD）：A 新建 `quark_openapi.py`（SHA256 签名三头/CDN 专用鉴权头/包络解析/OAuth URL，默认不接入）；B `dl_engine.clamp_chunks` + quark/uc DL_SPECS max_chunks=4（串行化防412），清片目录同步钳制；C `cmd_pan_archive` 多文件跳过缺失项并汇总、单文件缺失仍 ERR；D `_diag_head` 抽诊断头，通道文案三层收敛成一句。
- 机检：test_dl_engine 75/75 PASS（新增 A/B/C/D 四项自检）；承诺闸 6/6 + selftest PASS、对齐闸 13/13、能力闸 17/17、ui_token 绿、py_compile OK。
- **已出包（2026-11-30）**：`/workspace/交付/知源-v0.4.6-403根治底座与止血版-debug.apk` md5 `1f53849d5efce1e097e988b8b1ba396c`（54,925,494 bytes）。Gradle 8.13 rc=0（仅历史弃用警告）。
- owner=我 · next=真机两点：①单文件打包 403 文案是否一句清晰+带诊断头、多文件跳过是否如实、并发降4后还报不报403；②是否要启用 A（改 OAuth 登录，需真机浏览器授权配合）。due=用户真机测。真机确认前 RELEASES 0.4.6 保持 ⏳、不写 SOP。

## ✅ 已交付：v0.4.5 UC下载403文案根治 + 诊断头带出
- 真机反馈：v0.4.4 判帧生效，报错从「源文件不存在」变成如实透传「UC 下载 HTTP 403 直链签名失败，请重绑 Cookie」。
- 定性（三态诚实）：确定不是打包 bug（三处共用 cmd_pan_fetch `:1631/1678/1759`）；确定不是 Cookie 过期（能列目录→Cookie 对 API 有效 `:2908`）；403 在下载 CDN 独立鉴权（`dl_engine.py:174`）；**文案误导**——`:3203` 注释自认签名类重绑无效，`:3209` 却让用户重绑；百度已有 errno 分流＋测试禁该句式（`test_dl_engine.py:730`），uc/quark 漏修（模式问题）。无法判定真因（沙箱无真凭证）。
- 施工：① `_cdn_errno_hint(plat,r)` 从仅百度扩成通用（非百度 403/412+签名/鉴权词归通道类）；② `cmd_pan_fetch` 兜底文案去掉误导「重新绑定 Cookie」，改「重绑 Cookie 无效」并带 plat；③ `dl_engine.classify_http` 403 文案中性化＋诊断头 X-Quark-Error 截断 60→120、`_trim_err` 80→160（为下次真机定真因）。
- 机检：test_dl_engine 71/71 PASS（含更新 quark 端到端断言）；四闸全绿。
- **已出包（2026-11-30）**：`/workspace/交付/知源-v0.4.5-下载403文案根治版-debug.apk` md5 `f177aef61c9e9f8af39a4b153f92b10d`（54,925,494 bytes）。Gradle 8.13 rc=0（仅历史弃用警告）；承诺闸 7/7+自检 PASS。
- owner=我 · next=真机再点打包/下载：403 红字应说「非登录态、重绑无效」并带 X-Quark-Error 诊断头；把完整红字发我定真因。due=用户真机测。真机确认前 RELEASES 0.4.5 保持 ⏳、不写 SOP。

## ✅ 已交付：v0.4.4 打包失败根治（fetch 判帧单点）
- 真机反馈：排序通过，打包失败——报「源文件不存在或越界: /data/user/0/.../dl_xxx」，其实是下载失败被吞。
- 根因（模式问题）：`PythonBridge.call` 把 python 的 `ERR|…` 一律包成 `OpResult.Ok`；正常下载 `fetchLocal:1759` 有完整帧解析，但打包 `:1608`/解压 `:1655` 只判 `is Ok`→下载失败误入压缩→shim 查不到源文件报越界，真实失败原因被掩盖。
- 施工：新增 `parseFetchFrame(r, destPath)` 单点判帧（ERR|/PAUSE|/ok| 三态 + 校验文件真实落地）；打包/解压/下载预览三处统一调用；对齐闸加 T8（fetch 结果未套 parseFetchFrame 即报红，已反向验证）。
- **已出包（2026-11-30）**：`/workspace/交付/知源-v0.4.4-打包判帧修复版-debug.apk` md5 `854ee4ecc50c964668d70808efc6196d`（54,909,110 bytes）。Gradle 8.13 rc=0（仅历史弃用警告）。
- owner=我 · next=真机验打包：真失败原因如实透传（登录态/取链），不再误报「源文件不存在」；下载/预览/解压无回归。due=用户真机测。真机确认前 RELEASES 0.4.4 保持 ⏳、不写 SOP。

## ✅ 已交付：v0.4.3 链接信息诚实三态 + 排序做全 + 压缩解压闭环
- 用户四项：①点链接信息报错（文件名当分享 URL 喂 shim）②压缩/解压格式可选 ③打包产物接面板 ④排序维度做全；追加「排序维度再增加些」。
- 深挖复核推翻上轮 7 处漏洞：NetFile 无 url/时间字段、无分享上下文、T7 锁死 INTRINSIC、baidu/xunlei 上传=web、本地产物进不了 opTarget、sortMode 用 remember 不持久、RAR 不打包却用 junrar。
- 施工：①链接信息改诚实三态（真分享 URL 才解析，否则如实告知）+ hasLink 收紧为真 URL；②NetFile 加 mtime/platform（TSV 第6列 platform 真值，mtime 真身无源降级按名称）、sortMode 9维×双向 rememberSaveable、两 adapter 补 archive 词；③shim 新增 cmd_pan_archive/cmd_pan_extract（Python 标准库 zip/tar/tar.gz/tar.bz2，路径白名单防穿越）、PanelActions 加 archive/extract、能力表两键（quark/uc native 余 web）、Kotlin 打包/解压执行链（fetch→压缩→upload→刷新）；④对齐闸 T2 自动覆盖新动作。
- 承诺闸 claims/v0.4.3.json 10/10 + selftest PASS；压缩 fixture 4/4 PASS（越界/7z 拒绝正确）；对齐闸 13 动作/13 分支；capability 17/17；py_compile OK。
- **已出包（2026-11-30）**：`/workspace/交付/知源-v0.4.3-排序压缩版-debug.apk` md5 `1b05f0d5abd5dd452239e3b71e224430`（54,909,110 bytes）。Gradle 8.13 rc=0（仅历史弃用警告）。
- owner=我 · next=真机验四点（①点链接信息不再吐 ERR 报错、本机网盘文件无 info 格 ②排序 9 维×双向点击切换、时间维度无源时给降级提示、切 tab 不重置 ③quark/uc 单文件打包选格式→上传回当前目录→产物接面板；文件夹打包给提示 ④解压 zip/tar.gz→文件回当前目录）· due=用户真机测。真机确认前 RELEASES 0.4.3 保持 ⏳、不写 SOP。

## ✅ 已交付：v0.4.2 水晶面板能力判定重构 + 统一入口闸
- 用户真机三截图：quark DIR 7 项 / baidu DIR 只 2 项 / OTHER zip 12 项，判定混乱。用户点名「新建/删除是所有文件夹都该有的能力」，并要求「统一入口，新功能进来自动对齐」。
- 病根：一张能力表混装「文件夹自带操作」与「平台真身操作」，凡标 web 就隐藏 → baidu 文件夹丢掉新建/删除。另 ⋯ 入口被 canDelete 卡死、mkdir 作用 dirStack、pause 假动作、zip 显 OTHER。
- 方案（8 处 + 统一出口闸）：①PanelActions 加 ActionScope，详情/重命名/移动/新建/删除标 INTRINSIC（只过角色+对象类型门，不查能力表），余标 PLATFORM（查表）；②能力表**保留四键**（shim 执行真身判定仍查表，删键会让 quark/uc 真写全降级——落点修正，不删）；③删 pause 假动作；④⋯ 入口恒开；⑤mkdir 用点中文件夹 id（DIR）；⑥archive 词补齐；⑦统一入口对齐闸 panel_align_check.py（注册表↔分派↔能力表三端强制对齐，数据驱动、反向可拦）；⑧版本联动。
- 承诺闸 `claims/v0.4.2.json` 十项写死落点；`verify/panel_align_check.py` 数据驱动对齐闸（11 动作/11 分支 PASS，篡改 detail 反向报 T3+T7 红）。
- 改动文件：`control/PanelActions.kt`（ActionScope 分层+删 pause）、`ui/MainActivity.kt`（⋯ 入口/mkdir 作用域/删 pause 分支/文案）、`adapters/NetDiskAdapter.kt`（archive 词）、`version.properties`（0.4.2/code25）、`claims/v0.4.2.json`（新增）、`verify/panel_align_check.py`（新增）。
- **已出包（2026-11-30）**：`/workspace/交付/知源-v0.4.2-面板判定重构版-debug.apk` md5 `6f9fdd3171007a19c73b5d72bc12e6c5`（54,892,686 bytes）。
- 收尾机检全绿：claim_gate 10/10、panel_align_check PASS(11动作/11分支)、capability_check 17/17、ui_token 绿、check_scroll 11处 PASS、Gradle 8.13 rc=0（仅两处历史 Divider 弃用警告）、版本机检三处联动 PASS。
- owner=我 · next=真机验三平台面板一致（baidu 文件夹有新建/删除、DIR 无下载、zip 分类正确）· due=用户真机测。真机确认前 RELEASES 0.4.2 保持 ⏳、不写 SOP。

## 🔨 当前在途：v0.4.1 温馨提示列全 + 撤公告种子码（施工ing）
- 用户四轮文案迭代：撤种子码板块→温馨提示重写突出功能/引导→加安全价值→人性化特色→「把介绍列全，包括引导用户解锁等级」→「看效果图」→「同意，开始施工」。效果图 `/workspace/知源-温馨提示列全与等级引导-效果图.html`。
- 施工（仅 App，云端不动）：①徽章「4 个板块」（实列 5 条、数字不符）改「全功能速览」；②功能介绍 5 条→8 条（搜索/网盘/群聊/网站/官池/知源/账号/权益）；③新增「② 想解锁更多 · 这样升等级」段（签到7天/USER→黄金、体验24h、DIAMOND→钻石、AUTHOR→星耀，权益页复制设备号申请）；④新增「③ 放心用」4 条（本地加密/绑设备/配额规则/失效标注）；⑤撤公告「🌱种子码发布」卡整块；⑥删启动拉 published() 的 LaunchedEffect（撤卡后失效请求）；⑦过期文案改：注册弹层「没有邀请码？向好友或在公告区获取种子码」→「向好友获取，或到权益页自助邀请」、作者账台「种子码已生成并同步到公告卡」→「邀请码已生成，点码复制发给好友」。
- 承诺闸 `claims/v0.4.1.json` 九项写死落点；claim_gate **9/9**、selftest PASS。
- **已出包（2026-11-30）**：`/workspace/交付/知源-v0.4.1-温馨提示列全版-debug.apk` md5 `36740f4ee9a89d0d695583ada8a61f74`（54,892,686 bytes）。改动文件：`app/src/main/java/com/netdisk/app/ui/MainActivity.kt`（公告卡段 + 删 published 拉取 + 两处文案）、`version.properties`（0.4.1/code24）、`claims/v0.4.1.json`、RELEASES 表首行。
- 收尾机检全绿：claim_gate 9/9、selftest PASS、check_scroll 11 处 PASS、ui_token 绿、Gradle 8.13 rc=0（仅两处历史 Divider 弃用警告）、版本机检 PASS(0.4.1/code24 三处联动)。
- owner=我 · next=真机验三点（①温馨提示卡 8 条+等级引导+安全段样式 ②公告种子码卡不再出现 ③注册提示与作者账台文案无「种子码/公告卡」残留）· due=用户真机测。真机确认前 RELEASES 0.4.1 保持 ⏳、不写 SOP。

## 🔨 当前在途：v0.4.0 水晶面板统一 + 承诺闸根治（施工ing）
- 用户两问：①「挑着做、做一部分就说好」从根源解 ②上轮取证再深入查漏点。
- 根因实证（B-15 模式非孤例）：完成态=机检绿(单点断言)+Agent 口头「施工完毕」，现有四闸(work_ledger/release_check/apply_sop/check_scroll)无一读「方案承诺 N 项」逐项核对 → 承诺 5 项落 2 项照样过闸。历史同投诉 4 次（会话 L6825/L51505/L60804/L61206）均口头承认+个案补齐，未走机制修（S-02）。
- 根治：`claims/v0.4.0.json` 十项清单（每项写死文件+断言）+ `verify/claim_gate.py` 逐项核 N/N 才出包，缺一 rc=1，正反变异自检；挂出包前置。
- 面板取证修正（上轮错漏如实认）：cmd_ 实为 23 个非 22；「4 类无入口」错判 3 类（转存/取链/暂停/测活都有入口），真无 UI 仅 `cmd_pan_dl:2983`/`cmd_pan_info:2423`；面板 8 项；注释幻影 `:2091`；死代码 `BatchOps.kt:10`/`GlobalSearch.kt:7`。
- 方案 10 步：①claims+闸 ②能力表 capabilities.json(公开仓热更新) ③PanelActions.kt 10 项注册表 ④CapabilityGate.can()+shim 查表 ⑤UI 统一网格(一种方格/细线图标 14px/文字 11sp)+顶部入口删 ⑥补 2 入口 ⑦修注释+标死代码 ⑧fixture ⑨机检全套 ⑩编译出包 md5。
- 真身边界（不伪造）：quark/uc native 真写；baidu share native 其余 web 降级；xunlei/未知 web 降级。契约缺失三态无法判定。
- **已出包（2026-11-30）**：`/workspace/交付/知源-v0.4.0-统一面板承诺闸版-debug.apk` md5 `fe2211d63e4b92cbea89113c83311190`（54,892,686 bytes）。改动落点：新增 claims/v0.4.0.json（十项承诺）、verify/claim_gate.py（承诺闸+正反变异自检）、verify/capability_check.py（三端同源 fixture 17/17）、assets/rules/harvest/capabilities.json（能力表三态）、control/CapabilityGate.kt（mode/can/pushToShim）、control/PanelActions.kt（12 项动作注册表）；改 SourceHarvestClient.kt:31（FILES 加 capabilities.json）、pan_shim.py（set_capabilities/_cap_mode + _write_guard 与 rm/mv 删硬编码白名单改查表 fail-closed）、MainActivity.kt（顶部删写入口+opTarget 改 PanelActionCell 统一方格循环渲染+补 doDirectLink/doLinkInfo+启动 push+修注释幻影）；公开仓 capabilities.json 新增 + meta v3→4 触发热更新。
- 收尾机检全绿：claim_gate **10/10**、Gradle 8.13 rc=0、版本机检 PASS(0.4.0/code23 三处联动)、滚动闸 11 处 PASS、capability_check 17/17、账本 gap 硬缺口 0、SOP verify 全 PASS、dex+assets 入包 10/10。
- owner=我 · next=真机验五点（①面板统一方格+图标小 ②baidu 新建/上传不再报「尚未接入真身」而是隐藏该格 ③quark/uc 新建/上传真写 ④取直链/链接信息两格可用 ⑤能力表热更新生效）· due=用户真机测。真机确认前 RELEASES 0.4.0 保持 ⏳、不写 SOP。

## 🔨 当前在途：v0.3.1 元搜索内核补齐（三层去重+能力探测+查询重写，施工ing）
- 用户连续两轮「以下的做了么」核对元搜索五机制 → 实证：RRF(✅)、配置即插件+热更新(✅) 完整；三层去重缺 SimHash+语义、能力探测缺 capabilities/TTL2100/上限1000/耗时判健康、Bang 缺查询重写扩展（3 条半做）。用户「定锚点，按你说的施工」=上轮细化方案全做。
- 方案（纯本地、不引第三方库）：①去重三段漏斗 URL hash→SimHash(64位汉明≤3)→语义(Jaccard≥0.8)，score 累加不丢；②SourceConfig 增 capTtlSec=2100/maxResults=1000/probe，SourceResult 增 latencyMs/capOk，SourceHealthStore 增 capabilities SP 缓存(TTL2100)+latencyFactor(clamp(1-lat/30000,0.5,1.0))，fetchOne 探测+截断+计时；③新增 synonyms.json(aliases/synonyms/stop/typos)，rewriteQuery 别名归一+纠错(编辑距离≤1)+同义词扩展(≤3)+停用词去除，Bang 剥前缀后接入。
- 施工顺序：数据层(synonyms.json+字段+client FILES)→引擎层(simHash/jaccard+漏斗+探测+latency)→UI 层(rewrite)→fixture 补三类样例+机检+编译出包。
- **已出包（2026-11-30）**：`/workspace/交付/知源-v0.3.1-元搜索内核补齐版-debug.apk` md5 `579032779b79e62780bc90bc2c16a009`（55,113,191 bytes）。改动落点：SourceHarvestEngine.kt（SynRules/rewriteQuery/editDistance/parseSynRules、dedupe 三段漏斗+simHash/jaccard/normalizeTitle、SourceConfig 三字段+SourceResult 两字段、fetchOne 上限+计时、harvest 能力探测跳过、report 文案）、SourceHarvestClient.kt:31（FILES 加 synonyms.json）、SourceHealthStore.kt（capability/saveCapability/latencyFactor/latency 记录+reset 清 KEY_CAP）、MainActivity.kt run()（rewriteQuery 接入）+流水第④步文案；新增 assets/rules/harvest/synonyms.json；公开仓 zhiyuan-harvest-rules 四文件同步 meta v2→3（触发热更新）。
- 收尾机检全绿：Gradle 8.13 rc=0、版本机检 PASS(0.3.1/code22 三处联动)、dex 命中 16/16、check_scroll 11 处 PASS、fixture harvest_kernel_check 13/13 PASS（多层去重/查询重写/能力探测降权）、账本 gap 硬缺口 0、SOP verify 全 PASS。
- owner=我 · next=真机验四类（①!书/!盘 Bang 仍切类目 ②别名/纠错/同义词扩展命中召回 ③三层去重后近似标题不重复刷屏 ④源挂了 TTL 内跳过不硬凑）· due=用户真机测。真机确认前 RELEASES 0.3.1 保持 ⏳、不写 SOP。

## 🔨 当前在途：v0.3.0 源头采料能力补全（修「结果不行」，已出包，待真机确认）
- 用户反馈「功能可用但结果不行，搜索站没接全」→ 全量实读引擎372行+sources.json8源+混合盘3插件，确认真因：netdisk 类目只有 PanSou 单源(公共站限流)，三个真磁力取链站 btlm/sefan/cilido 没接、引擎无 HTML 解析。用户「全做」=上轮三拍板点全做(含我建议本轮不做的 detail/分页/源健康度)。
- 引擎增强 SourceHarvestEngine.kt：新增 parser=html(纯Kotlin正则复刻三插件CSS选择器，不引Jsoup/JS引擎)、request 增 referer=self/accept、分页(pages/pageStep逐页收敛)、detail 二次请求补链框架、健康度降权(RRF权重×SourceHealthStore.factor)。新增 SourceHealthStore.kt(SP存成功/失败/lastOk，0.85^n降权下限0.2+24h TTL重置，三态写回不写库不回显)。
- sources.json 补三站(category=netdisk)：btlm(`ul.list-unstyled[id]`→magnet)、sefan(同上)、cilido(`div.ssbox`→magnet)，meta version 1→2 触发热更新。公开仓 zhiyuan-harvest-rules 三文件已带sha更新(commit 3aba979/7037d4b/7435187)，远端确认 11 源+version=2。
- PanSou merged_by_type 已确认无漏取(引擎:222-224 主results+merged.* 两处 collect)。
- fixture 离线自检三站 3/3 PASS(标题/magnet/meta 抠取正确)；滚动闸实扫 PASS；版本 0.3.0/code21。
- 三站 TCP 端口可达，但沙箱 HTTP 104(代理拦非标端口 65533/39988)——按 B-02 记**无法判定**，真机另测，不伪造已通。
- owner=我 · next=真机验 netdisk 类目采到 btlm/sefan/cilido 磁力结果 + 分页 + 某源失败显示无法判定 · due=用户真机测。真机通过才转正 RELEASES+写 WK 类 SOP；未确认前 RELEASES 0.3.0 保持⏳。

## 🔨 当前在途：v0.2.9 源头采料一条龙（已出包，待真机确认）
- 用户主线（多轮拍板）：混合盘借鉴 → 网盘源头采料 → 扩到全类目全行业 → 借鉴元搜索内核 → 出效果图 → 「施工」。全程先调研后施工，本轮开工。
- 形态：工坊第三宫格「🧭源头采料」，全类目采料流水线。借鉴混合盘「规则即插件」（新增源只加配置不改代码）+ 元搜索 RRF 倒数排名融合 + 三层 hash 去重 + 三态诚实。
- 8 类源（前几轮实测可用）：PanSou(网盘,POST实测103条14类)/Gutendex(书)/arXiv+OpenAlex(学术)/iTunes音乐+软件/AnimeGarden(动漫)/混合盘热搜榜(资讯)。合规=只采元数据与链接展示，不托管不下载，成人/敏感不纳入。
- 新文件：control/SourceHarvestEngine.kt（通用JSON路径解析+pansou多源合并+arxiv Atom正则+RRF融合+URL/标题hash去重+报告）、SourceHarvestClient.kt（公开仓免token热更新+SP缓存+meta.version比对+assets底座降级）；assets/rules/harvest/{meta,sources,categories}.json。
- 真源仓：GitHub 公开仓 `tvbox342078879/zhiyuan-harvest-rules`（本轮建，gh api 推 3 文件确认；新增行业源只改 sources.json，App 不发版）。
- UI：MainActivity PipelineGrid items 加第三项+图标🧭；PipelineScreen 加 harvestOpen 路由；SourceHarvestScreen 五步流水+类目Tab+!类目快捷语法+热榜入口+按类目分栏+复制取链/热词+源健康台账。**新页不套内层 verticalScroll**（MO-12），check_scroll 实扫 11 处登记 PASS + 自检 PASS rc=0，无需新增白名单。
- 版本号 0.2.9/code20。真机确认前不写 SOP、RELEASES 保持 ⏳。
- owner=我 · next=真机验四态（①关键词采到多类目结果②!类目快捷跳转③热榜入口④某源失败显示无法判定不折叠）+联网更新/断网底座 · due=用户真机测。

## ✅ v0.2.8 嵌套滚动崩溃根治（2026-11-29 23:29 真机确认通过，已归档）：违禁词检测页打开即闪退 `Vertically scrollable component was measured with an infinity maximum height constraints`（ScrollingLayoutNode.measure）。根因=WordCheckScreen(MainActivity.kt:3219) 根 Column 套无上限 verticalScroll，嵌在 AppShell 外层 verticalScroll(pageScroll) 内→内层 infinity max height；MO-12 SOP 靠人记、P0.71 只删两处补丁，v0.2.7 新增页复发。**从源头修（B-15/S-02 非补丁）**：①删 WordCheckScreen 内层滚动交外层；②新建 `scripts/check_scroll.py` 机检闸——全部 verticalScroll/LazyColumn 按「文件+顶层函数」登记白名单（10 项），未登记即报红 rc=1，把规矩从人记 SOP 变构建机检，正反变异自检通过；③工单 WS-022 绑 MO-12。机检自检 PASS/实扫 11 处登记 PASS。版本号 0.2.8/code19。
- **2026-11-29 23:29 用户真机确认通过**：违禁词检测页打开不再闪退、功能可正常使用。WS-022 verify=yes；MO-12 SOP 升级为根治版（steps 增 check_scroll.py 机检闸断言、checks 跨文件指向脚本）；RELEASES 0.2.8 转 ✅。SOP 属归档文档，按 0.2.6 先例不重出包，APK md5 不变。
- 收尾机检全绿：SOP verify MO-12 5/5 + WK-05 5/5、gate MO-12 PASS（真机确认）、sync-kotlin 双向差集 0（73/73）、滚动闸实扫 11 处 PASS + 自检 PASS、账本 gap 硬缺口 0、版本机检 PASS(0.2.8/code19)。owner=我 · 状态=已完成归档。

## ✅ v0.2.7 违禁词检测一条龙（2026-11-29 23:29 真机确认功能可正常使用，已转正 + 归档 WK-05 SOP）
- 工坊新增宫格「违禁词检测」，一条龙五步：整理文案→载入词库→分层扫描→命中判定→生成报告，照云盘净化。
- 两种输入（用户 2026-11-29 补要求）：①粘贴文本直接扫；②粘贴链接异步抓 js_content/article 正文再扫，抓失败记「无法判定」不伪造（LinkContentFetcher.kt，实测公众号链接可抓 2341 字）。
- 词库真源=GitHub 公开仓 `tvbox342078879/zhiyuan-wordcheck-rules`（L1极限57/L2功效30/L3导流30/L4诱导24+变体12组+平台权重+来源声明，共141词）；contents API 拉取免 token + raw 备选，meta.version 比新才落 SP 缓存，失败用 assets 底座并标「未取到最新/非官方全量」。
- 新文件：control/WordCheckEngine.kt（分层匹配+变体还原+三态+上下文+建议+hash防串）、WordCheckClient.kt（拉取/缓存/降级）、LinkContentFetcher.kt（链接抓正文）；MainActivity PipelineGrid + WordCheckScreen。
- 出包：`/workspace/交付/知源-v0.2.7-违禁词检测版-debug.apk` md5 `74ab851cb86bf37315d2a926daf85091`；编译 rc=0、版本机检 PASS(0.2.7/code18)、dex 三项核心类+两输入文案入包、8 词库文件入包、离线自检命中/干净/变体三例全对。
- **2026-11-29 23:29 用户真机确认**：违禁词检测功能可正常使用。RELEASES 0.2.7 转 ✅；新增 WK-05 SOP（工坊/违禁词检测，两处同步 TreasureScreen.kt + apply_sop.py，verify 5/5、gate UNKNOWN 无修复工单属功能条目正常、sync-kotlin 零差集）。注：用户未逐项报四态+联网更新/断网底座，按 B-02 只确认「功能可正常使用」这一整体态，细分四态标无法判定，不伪造。

## v0.2.6 公众号文章直达（2026-11-29，⏳ 待真机确认）
- 改动：`openOfficial` 的 `article` 空位填入公众号文章链接 `https://mp.weixin.qq.com/s/3fS7ZWiExK2ZPYSz8cqFkQ`（MainActivity.kt:3592），「去关注 →」改为直达文章页（顶部可关注），打开失败回退拉微信+复制名称；QQ群直达、长按复制不变。
- 出包：`/workspace/交付/知源-v0.2.6-公众号文章直达版-debug.apk`，md5 `b8f66689836c7824dfb734de6e52852d`，54,769,576 字节；编译 rc=0（1m30s），版本机检 PASS（0.2.6/code17 三处联动），dex 命中文章 URL/openOfficial/去关注/知源峰汇/weixin:// 全入包。
- **真机已确认通过（2026-11-29 22:18，截图：反馈卡「加群 →」「去关注 →」按钮）**，RELEASES 0.2.6 已转 ✅。
- SOP 纳入：新增 MO-18（更多·反馈通道），三处同步 TreasureScreen.kt SopEntry / apply_sop.py SOP_PATCHES / RELEASES；`apply_sop.py verify MO-18` 5/5、全量 verify 全绿。
- 结论：反馈卡一键直达功能闭环，真机通过 + SOP 归档完成。

## v0.2.5 反馈卡一键直达（2026-11-29 19:55 · 用户看截图「这个做了能直接跳转，如何做」→ 方案→「都做」=P0→P2 全施工 + 公众号①②两方案都落地）
用户痛点：反馈卡 QQ群/公众号两栏只有「复制」，想直接跳转。截图实证反馈卡 QQ群 `1130862276`/公众号 `知源峰汇`、两按钮复制。方案两条能力：QQ群直达（装 QQ 走 mqqapi 加群卡片、未装回退 qun.qq.com 网页）、公众号直达（有文章链接跳文章顶部可关注 / 留空则拉微信+复制名让用户粘贴搜索——微信无公开指定公众号 scheme）+ 长按文字复制兜底；targetSdk 35 必须 `<queries>` 声明包可见性否则 resolveActivity 恒 null。改动：①`MainActivity.kt:3533` FeedbackCard 两按钮改「加群 →」「去关注 →」、文字加 `combinedClickable` 长按复制兜底；②新增 `openQQGroup`/`openOfficial` 两顶层函数（`openOfficial` 留 `article=""` 文章链接位，填链接即跳文章）；③加 import `ExperimentalFoundationApi`/`combinedClickable` + `@OptIn`（首编因实验 API 未 OptIn 失败 RC=1，补后过）；④`AndroidManifest.xml:12-15` 加 `<queries>` 声明 com.tencent.mobileqq/com.tencent.mm。核验：Gradle 8.13 assembleDebug RC=0（37s，0 error）、版本机检 PASS name=0.2.5 code=16 三处联动、dex 字节命中 8 项（openQQGroup/openOfficial/mqqapi scheme/qun.qq.com/加群/去关注/weixin:// /知源峰汇）、AXML UTF-16LE 命中 queries+两包名。交付 `/workspace/交付/知源-v0.2.5-反馈卡直达版-debug.apk` md5 `c175f27e136f058ada08be1aed35fc37`（54,769,572 bytes）。**按用户规矩：只改代码发 APK，未真机确认前不写 SOP/账本**（RELEASES 保持 ⏳）。owner=我 · next=真机验「点加群拉 QQ 加群页/未装 QQ 走浏览器/点去关注拉微信且剪贴板有知源峰汇/长按文字仍复制；公众号若有文章链接给我填上即改跳文章」· due=待用户真机。

## v0.1.0–v0.1.9 全部转正（2026-11-29 19:43 · 用户「全转正」= 承上轮「要转正哪条说版本号」，本轮一次清掉剩余 10 条 ⏳）
- 真机确认：用户「全转正」即确认 v0.1.0–v0.1.9 十条功能真机通过（早期功能，用户日常使用中已验证）。
- 转正：`RELEASES.md:15-24` 十条真机确认列 ⏳→✅，全表 ⏳ 归零（现 0.1.0–0.2.4 共 15 条全 ✅）。
- **未新增 SOP/账本条目**（如实标注，不硬造）：这 10 条是功能迭代非独立 bug，坑点已被现有 65 条 SOP 覆盖——签到归零=MB-04、历史迁私有仓=MO-13、历史 fail-closed=MO-17、云盘列目录/401=各平台 BD/QK/UC/XL/TY 域、密码箱=MO-09、换口令=MO-14/15、五级角色门禁=MB-01、签到抬 Tier=MB-02、工坊/粘贴净化=WK-03/GY 域、后台恢复=MO-13；版本号机制/背景对齐/提交入口合并/分享通道/资源名/体验档等为纯功能增强，无「症状-根因-修法」独立坑，按 S-07 素材为准不凭空立条。
- 验证：版本机检 PASS、RELEASES 全表 ⏳=0。未改功能/版本/APK，纯确认列转正。

## v0.2.0/v0.2.1 真机确认转正 + SOP/账本纳入（2026-11-29 19:22 · 用户「转正」= 承上轮「v0.2.0/v0.2.1 真机验过说一声同样补转正」）
- 真机确认：用户「转正」即确认账号系统（v0.2.0）与用户自助邀请+公告种子码发布（v0.2.1）真机通过。
- 转正：`RELEASES.md:13/14` v0.2.1、v0.2.0 真机确认列 ⏳→✅（更早 v0.1.x 的 ⏳ 不在本轮承诺范围、不动）。
- SOP 纳入两条（均归 AC 账号体系，非云盘条目无五态映射）：
  - **AC-05**「零成本账号系统：PBKDF2+SCF+GitHub 账本注册登录」——`TreasureScreen.kt:435` ACCOUNT_SOPS 加 SopEntry 十字段、`apply_sop.py` 验证型条目 4 checks（AccountClient.kt register/salt/login + 云端 index.py op=register + account_store.py register 签名）。
  - **AC-06**「用户自助邀请+邀请数据看板+公告种子码发布」——`TreasureScreen.kt` ACCOUNT_SOPS 加 SopEntry、`apply_sop.py` 验证型条目 5 checks（inviteSeed/myInvites/published + 云端 op=invite-seed/published + state/published.json）。
- 账本：加 WS-020 绑 AC-05、WS-021 绑 AC-06，均 verify=yes（沿用用户真机凭据）。
- 验证：verify AC-05 4/4、AC-06 5/5 PASS、sync-kotlin 71/71 零差集、gate AC-05/06 均 PASS（真机确认1）、gap 硬缺口0、py_compile OK、版本机检 PASS 0.2.4/code15；Gradle 8.13 assembleDebug rc=0、dex 命中 AC-05/AC-06 入包。未改功能/版本/APK，纯文档层纳入。

## v0.2.3 真机确认转正 + SOP/账本纳入（2026-11-29 19:20 · 用户「转正」= 承上轮承诺「v0.2.3 真机验过说一声同样补转正」）
- 真机确认：用户「转正」即确认 v0.2.3 超时崩溃根治真机通过（弱网进历史页不闪退）。
- 转正：`RELEASES.md:11` v0.2.3 真机确认列 ⏳→✅（现全表仅 v0.2.0/v0.2.1 仍 ⏳）。
- SOP 纳入（新增 MO-17「历史页网络超时崩溃根治：网络异常转 Failed + 调用方补 catch」，归 MO 更多·稳定性，非云盘条目无五态映射）：两处同步——`TreasureScreen.kt:867` MORE_SOPS 加 SopEntry（十字段齐全）、`apply_sop.py` SOP_PATCHES 加验证型条目（4 checks 跨文件指向 GitLedger.kt:37-65 try-catch-finally 与 MainActivity.kt:3174-3181 需求汇总 catch）。
- 账本：加 WS-019 工单绑 MO-17，verify=yes（沿用用户真机凭据）。
- 验证：verify MO-17 4/4 PASS、sync-kotlin 69/69 零差集、gate MO-17 PASS（真机确认1）、gap 硬缺口0、py_compile OK；Gradle 8.13 assembleDebug rc=0、dex 命中 MO-17/网络失败/需求汇总读取失败/throw Failed 入包。未改功能/版本/APK，纯文档层纳入。

## v0.2.4 真机确认转正 + SOP/账本纳入（2026-11-29 19:19 · 用户「卡顿已经修好了」）
- 真机确认：用户 19:18 报首次进首页点板块不再卡顿，v0.2.4 收口兑现（上轮承诺「通过后补 SOP/账本」）。
- 转正：`RELEASES.md:10` v0.2.4 真机确认列 ⏳→✅。
- SOP 纳入（新增 MO-16「首屏首次点板块卡顿：启动网络副作用从 Main 移到 IO」，归 MO 更多·稳定性，非云盘条目无五态映射）：两处同步——`TreasureScreen.kt:855` MORE_SOPS 加 SopEntry（十字段齐全）、`apply_sop.py` SOP_PATCHES 加验证型条目（4 checks 跨文件指向 MainActivity.kt:718-737 两处 withContext）。
- 账本：加 WS-018 工单绑 MO-16，verify=yes（沿用用户真机凭据，19:18 实测）。
- 验证：verify MO-16 4/4 PASS、sync-kotlin 68/68 零差集、gate MO-16 PASS（真机确认1）、gap 硬缺口0、py_compile OK、Gradle 8.13 assembleDebug rc=0。

## v0.2.4 首屏首次点击卡顿根治（2026-11-29 19:12 · 用户贴录屏「第一次进首页点板块明显卡顿」→ 诊断 →「修」）
- 根因：首页两个 `LaunchedEffect(Unit)` 跑在 Main，直接同步调 `runBlocking(IO)` 的网络函数——①`MainActivity.kt:722 refresh()` → `ledger.loadPosts()` → `GitLedger.kt:115 runBlocking(IO)` 列 GitHub 目录+逐文件 GET（每个 15s/25s 超时）；②`:725-730 AccountClient.published()` → `AccountClient.kt:51 runBlocking(IO)` SCF read25s。主线程被挂住直到网络完成，首次进首页点板块撞此窗口；之后再进不再触发（Unit 只一次），故只卡首次。
- 排除板块切换本身：`goTab :439-461` 只改 tab state+轻量 SP；群聊/云盘/权益副作用均已 withContext(IO)，非元凶。视频抽帧 `/tmp/zhiyuan_video_frames/contact.jpg` 佐证前几秒迟滞。
- 修法：`MainActivity.kt:718-737` 两处 LaunchedEffect 改 `withContext(Dispatchers.IO){...}` 取数、回主线程更新 state；保留 `refresh()` 供 6 处提交后刷新调用（:855/881/928/945/956）不变。纯 App 改动，云端不动。
- 收口：Gradle 8.13 assembleDebug rc=0；版本机检 PASS 0.2.4/code15 三处联动；APK `/workspace/交付/知源-v0.2.4-首屏卡顿根治版-debug.apk` md5 `2184ba92e6be3f4838c96ff9dd22e101`（54.8MB）。
- 收口：用户 19:18 真机确认「卡顿已经修好了」，转正 + MO-16 纳入见本文件顶部条目，本条闭环。

## v0.2.3 历史页网络超时崩溃根治（2026-11-29 19:01 · 用户贴崩溃栈 `SocketTimeoutException @ GitLedger.req:51` →「看一下咋回事」诊断 →「修」）
- 根因链三层：①`GitLedger.kt:51` conn.responseCode 裸奔无 try-catch（原仅读 body 的 :53-55 有 catch），GitHub 列 board/ GET 遇 25s readTimeout 抛 SocketTimeoutException 直接穿透；②`LedgerStore.kt:176-179` GIT 后端 loadPosts fail-closed 故意抛异常交调用方；③`MainActivity.kt:3168` 历史页 refreshHistory 的 scope.launch 里 loadPosts 无 catch、异常冒泡主线程 →「未捕获崩溃·main」。
- 模式判定：非孤例——首页 `MainActivity.kt:719-720` refresh 早有 try-catch（只写 historyErr 不崩），历史页 :3168 漏补，同类调用 2 处中 1 处漏。
- 修复：①`GitLedger.req` 整个请求体 try-catch-finally，IOException→Failed("网络失败...请检查网络后重试")、disconnect 挪 finally（fail-closed 不吞空历史）；②`MainActivity.kt:3168` 补 try-catch 只显示「需求汇总读取失败」不崩。纯 App，云端不动。
- owner=我 · next=真机验弱网/断网进历史页不闪退、显示「需求汇总读取失败」提示 · 通过后补 SOP/账本 · due=待用户真机。施工已完成：Gradle 8.13 rc=0（0 error）、版本机检 PASS 0.2.3/code14、dex 字节命中「网络失败/请检查网络后重试/需求汇总读取失败」、出包 md5 06b7f313afe829c71251054ea137e925。

## 账号系统纳入 SOP/账本体系（2026-11-29 18:57 · 用户「纳入」= 承上轮「给账号立 SOP+工单」）
用户拍板把账号系统正式纳入 SOP/账本。新增 AC-04「作者口令豁免同设备注册绑定」——SOP 两处同步：①`TreasureScreen.kt:421` ACCOUNT_SOPS 加 SopEntry（十字段齐全、platform=账号、evidence 指 account_store.py:207/222 + index.py:109-113 + APK 名）；②`apply_sop.py:509` SOP_PATCHES 加 AC-04（验证型 kind=verify、ops 空、checks 4 项跨文件指向交付目录 signer）。账本 `work_ledger.py add` WS-017 绑 AC-04（收尾闸通过）+ `verify --by 用户真机 --result yes`（沿用上轮三点真机凭据）。核验：`verify AC-04` 4/4 PASS、`sync-kotlin` 脚本67/app67 零差集、`gate AC-04` PASS（真机确认1/未确认0）、`gap` 硬缺口0/工单17/SOP67、`py_compile` 两脚本 OK。改动仅文档层（SOP 展示 + 账本登记），不动功能/版本/APK。编译核验：Gradle 8.13 assembleDebug rc=0（32s/48 tasks，0 error）、dex 命中 AC-04/admin_bypass 入包。规范符合：`SOP编写规范.md:19` AC 属非云盘条目不进五态归属表、无需 CLOUD_STATE_OF 登记。owner=我 · next=无（纳入完成）· due=本轮。

## v0.2.2 真机确认转正（2026-11-29 18:53 · 用户「这个通过了」= 三点真机全过）
用户真机验过 v0.2.2 三点：①作者本机已有号→填作者口令→同设备成功注册第二号；②普通用户不填仍被设备锁拦；③口令错也拦。按规矩（确认才转正）落确认态：`RELEASES.md:10` v0.2.2 真机确认列 ⏳→✅。**SOP/账本不造条目（如实记体系外，比照本文件 :51 方向盘定位先例）**：账号系统（v0.2.0–0.2.2）从未进 16 工单账本体系（`LEDGER.jsonl` 23 行最新止于 2026-11-27 的 WS-013/015/016，无注册/豁免工单）；SOP 侧 `ACCOUNT_SOPS` 仅 AC-01/02/03（凭证存储/真实设备号/三态登录，见 `TreasureScreen.kt:381-421`），无「注册/设备绑定/作者豁免」条目可 mark；`apply_sop.py` 是 bug 补丁模型（未修复→已修复 swap），账号新功能无补丁可打。故本轮只转正 RELEASES 确认列，不凭空立 SOP/工单（S-07 素材为准）。若要纳入体系需用户另示「给账号系统立 SOP+工单」，届时新建 AC-04 + 对应 WS 工单再 verify/gate。owner=我 · next=若用户要账号体系 SOP 则新建 AC-04+WS 工单走 gate，否则本轮收尾 · due=待用户定。

## v0.2.2 作者口令豁免设备绑定（2026-11-29 16:55 · 用户真机注册遇「该设备已绑定其他账号，不可再注册」→「这个对作者豁免，看看如何做」→方案→「批准」）
作者在注册弹层填「作者口令」（即签发口令 SIGN_ADMIN_TOKEN），云端验对则跳过「同设备只能注册一个账号」限制，解决作者本机已有测试号后无法再注册自己账号。改动：①`account_store.py:207` register 加 `admin_bypass=False` 参数、`:221-223` 设备检查改 `if not admin_bypass and bound and ...`；②`index.py:109` register 分支局部比对 token 与 ADMIN_TOKEN 得 bypass（口令错误不豁免也不报错，走正常设备锁）；③`AccountClient.kt:72` register 加可选 `adminToken` 透传；④`MainActivity.kt:4182` 注册弹层加「作者口令（可选）」密码框、`:4225` 透传。核验：`py_compile` 3 文件 OK + `selftest_account.py` 24 项 PASS（新增 3 项：作者豁免同设备注册第二号成功/非豁免第三号仍 409/devices 记录指向最新）；云端 `deploy.py update` UPDATE_OK（RequestId 92460bea-aab8-449c-bf1c-1fd0261cd40b）。Gradle 8.13 assembleDebug rc=0（48 tasks，0 error）；版本机检 PASS name=0.2.2 code=13 三处联动；dex 命中 adminToken；交付 `/workspace/交付/知源-v0.2.2-作者豁免版-debug.apk` md5 `f8bce72cd3b13f60e328fb3c6fad359d`（54,769,500 bytes）；线上冒烟带口令/不带口令均走到账本层「邀请码无效」（新 register 分支执行、token 参数被接收、未污染账本）。owner=我 · next=真机验「作者本机已有号→注册弹层填作者口令→同设备成功注册第二号 / 普通用户不填仍被设备锁拦 / 口令错也拦」· due=已交付待真机。

## v0.2.1 用户自助邀请+邀请数据看板+公告种子码发布（2026-11-29 15:43 · 用户「公告温馨提示后加种子码发布胶囊+作者生成后自动同步」→方案→「重新设计，用户自己也能生成种子码+看邀请数据」→效果图→「同意施工」）
用户两轮加需求：①公告里温馨提示卡后加独立「种子码发布」卡，作者中台生成后自动同步；②用户自己也要能生成自己的种子码去邀请、并看自己的邀请数据。方案定双层邀请（作者码放公告拉新 / 用户码发好友自裂变，共用 GitHub 私有仓账本、零成本）。改动：①云端 `account_store.py:140` seed() 生成后加写 `state/published.json` 指针（永远指向最新作者码），新增 `published()`(免token读)、`invite_seed(account,hash,max)`(用户自助生成 owner=本人、不进公告)、`my_invites(account,hash)`(扫 invite-codes 取本人所有码+用量、扫 accounts 取 inviter=本人的「我邀请的人」、聚合 max/used/remain)；②`index.py` _account 加 3 op，published/my-invites/invite-seed 走用户态（账号+pwd=hash 自证，免作者口令），seed/list-users 仍要 token；③App `AccountClient.kt` 加 Published/InviteCode/Invitee/Invites 数据类 + Result 两字段 + published()/inviteSeed()/myInvites()；④`ui/Reorder.kt` 加全局态 `PublishedSeedState.code/publish()`（仿 VaultState）；⑤`MainActivity.kt` HomeScreen 加 LaunchedEffect 进首页拉云端 published、公告 `noticeTab==0` 温馨提示卡后加独立「种子码发布」卡（空→等待作者发布，有值→点码复制）、作者中台 seed 成功后本机 `PublishedSeedState.publish(seedCode)`（文案改「已同步到公告卡」）、权益页 `AccountCard` 已登录态加「🌱我的邀请」按钮 → 新增 `InviteCenterDialog`（KPI 已邀/剩余、我的码列表点复制、生成新码、我邀请的人）。核验：`py_compile` 3 文件 OK + `selftest_account.py` 21 项 PASS（含 published 指向最新、自助码不覆盖公告码、错误 hash 401 拒、I-ALICE+自助码都在、我邀请的人=bob、remain=59）；Gradle 8.13 `assembleDebug` rc=0（48 tasks，仅警告）；版本机检 PASS name=0.2.1 code=12 `三处联动一致`；多 dex 解包命中 InviteCenterDialog/PublishedSeedState/myInvites/inviteSeed/种子码发布；云端 `deploy.py update` UPDATE_OK（RequestId 79c24e65）。交付 `/workspace/交付/知源-v0.2.1-用户自助邀请版-debug.apk` md5 `cecbeaa7e450d36d8341bcf492a7cd4f`（54,753,116 bytes）。**按用户规矩：只改代码发 APK，未真机确认前不写 SOP/账本**。owner=我 · next=真机验「作者生成种子码→公告卡自动显示→用户复制注册 / 用户权益页我的邀请→自助生成好友码成功→看邀请数据对 / 换机登录邀请数据仍在（云端）/ 错误口令进不去我的邀请」· due=已交付待真机。

## v0.1.7 baidu 分享 NameError 修复（2026-11-29 12:58 · 用户真机截图「创建分享失败: py.pan_shim.cmd_pan_share 执行异常: NameError: name '_json' is not defined」）
根因：v0.1.6 新增的 `_baidu_share_pset`（pan_shim.py:3273）第 3281 行只 `import random, string`，但第 3295 行用了 `_json.dumps`——同文件其他函数都是函数内 `import json as _json`，唯独这个新函数漏了。真机点 baidu 分享在构造 data 时即抛 NameError（还没走到网络请求）。修复：3281 行补 `import json as _json`。核验：py_compile OK；纯 mock 离线验证（不联网/不碰真凭证）`_baidu_share_pset` 返回 `ok|https://pan.baidu.com/s/FAKELINK?pwd=xxxx`，无 NameError，path_list/pwd/链接拼接正确；确认真身 `_baidu_req(url,ck,data=None,timeout=20)`（pan.py:1110）接受 timeout 关键字，修复后不会炸下一个 TypeError；编译 Gradle 8.13 rc=0；解包 marshal 加载 Chaquopy pan_shim.pyc 硬证据——`_baidu_share_pset` 的 co_varnames 含 `_json`、co_names 不含，证明局部 import 确实编进函数；版本机检 PASS name=0.1.7 code=8。交付 `/workspace/交付/知源-v0.1.7-baidu分享修复版-debug.apk` md5 `168cb1810008e7ac1e7c39498933fc8f`（54,687,580 bytes）。**按用户规矩：只改代码发 APK，未真机确认前不写 SOP/账本**。owner=我 · next=真机验「baidu 点分享不再报 _json NameError，能出链接跳资源页 / 若百度接口契约已变会明确报 errno 拒绝而非伪造成功」· due=已交付待真机。

## v0.1.6 全平台分享统一入口+资源名自动带入（2026-11-29 12:58 · 用户「1.所有网盘都做，统一入口 2.资源名称没自动填，默认应为具体分享资源名但可改」→ 方案→「同意，施工」）
用户真机截图：UC 分享链接已带入资源页，但资源名框只显示占位提示「资源名称（已自动识别，可修改）」未填真名——根因 UC 分享原文是纯链接、share_parser 抽不出名字；而 `doShare` 时 `f.name`（被分享文件真名）没随 ShareBridge 下传。改动：① `ShareBridge.Pending` 加 `name` 字段，`offer(raw,source,name="")` 兼容旧调用；`doShare` → `offer(r.data,"云盘分享",f.name)`；系统分享 `ingestShareIntent` 用 `EXTRA_SUBJECT` 兜底；消费端 `applyPaste` 后若 p.name 非空则 `note=p.name`（源头真名优先于原文抽取），note 框本就可改；② 全平台统一入口：`cmd_pan_share` 加第四参 `path=''`，按 platform 单入口分流——baidu 走新增 `_baidu_share_pset(path,name,plat)`（BaiduPCS-Go 1b91318 取证：POST share/pset，path_list=[完整路径]+schannel=4+channel_list=[]+period=0+pwd=4位+share_type=9，返回 link 即短链，本地生成 4 位提取码拼 ?pwd=），quark/uc 仍走 fid 三步链；两 adapter.share() 把 `file.path` 下传（baidu 用、quark/uc 忽略）；`_write_guard` 只放 baidu「创建分享」，重命名/新建/移动仍禁；self_check 登记新函数。新网盘实现真身即复用全链路、UI/桥零改。核验：Python py_compile OK + self_check OK（12 平台注册）+ 门禁离线验证正确（baidu 分享放行/重命名禁、xunlei 分享仍禁）；编译 Gradle 8.13 rc=0（仅 2 条 Divider 弃用警告）；解包 dex 含资源名提示串、Chaquopy pan_shim.pyc 含 share/pset/path_list/share_type/_baidu_share_pset；版本机检 PASS name=0.1.6 code=7。交付 `/workspace/交付/知源-v0.1.6-全平台分享与资源名版-debug.apk` md5 `9f4e358be55081b68349abadba5400b7`（54,687,584 bytes）。**按用户规矩：只改代码发 APK，未真机确认前不写 SOP/账本**。owner=我 · next=真机验「云盘点分享资源名自动带进资源框且可改 / baidu 点分享能出链接跳资源页（share/pset 需真机联调，契约取开源逆向不保证百度接口永久稳定）/ 其余平台统一入口不变」· due=已交付待真机。

## v0.1.5 统一分享通道（2026-11-29 12:14 · 用户「点云盘里的分享没效果，点分享能复制链接→跳资源网盘→粘贴」→ 方案「按推荐做」→ 追加「统一通道，新网盘可复用」）
用户真机视频：云盘文件弹窗点「分享」→ 报 `创建分享失败: baidu 的创建分享尚未接入真身...`（真身分享 quark/uc 已在 `pan_shim.py:3329 cmd_pan_share` 实现，baidu/xunlei 被 `_write_guard:3276` 禁）。方案=统一通道：新增 `control/ShareBridge.kt` 单例（`offer(raw,source)` 三入口共用、`seq` 递增、`take()` 一次性消费、带原文复用 share_parser.clean 识别资源名/提取码）。接线：① `MainActivity.kt` 冷启动 `ingestShareIntent` + `onNewIntent` 收 ACTION_SEND(text/plain) → offer("系统分享")；② `NetDiskScreen.doShare` 真身 Ok → 内联写剪贴板 + offer("云盘分享")，不再弹 shareLink 对话框；baidu/xunlei 未接真身 → 提示走网页端「分享到知源」自动导入；③ AppShell `shareJump` + LaunchedEffect(seq) 监听 → goTab(首页)；④ HomeScreen LaunchedEffect(seq) → take → 切资源 tab+submitKind=0+清旧值+applyPaste+runResourcePurify。Manifest 加 SEND/text/plain intent-filter。新网盘零改：share() 产出链接并 offer 即自动复用全链路。核验：编译首编失败（局部函数前向引用 runResourcePurify/copyLocal）——消费端移到 runResourcePurify 定义后、doShare 内剪贴板改内联；Gradle 8.13 重编 rc=0（仅 2 条 Divider 弃用警告）；解包 ShareBridge/Pending/系统分享/云盘分享/ingestShareIntent/shareJump 全入 dex；版本机检 PASS name=0.1.5 code=6。交付 `/workspace/交付/知源-v0.1.5-统一分享通道版-debug.apk` md5 `bb1a33ca29b683bc2ac264bcdc2061b6`（54,687,588 bytes）。**按用户规矩：只改代码发 APK，未真机确认前不写 SOP/账本**。owner=我 · next=真机验「quark/uc 点分享自动复制并跳资源页粘贴出资源名+提取码 / baidu 提示走网页端 / 网页端分享到知源冷启动+热启动都能导入 / 同一条分享只消费一次」· due=已交付待真机。

## v0.1.4 云盘索引全量修复（2026-11-29 11:50 · 用户「全量看，这个索引还有没有其他问题」→ 全量诊断出 6 个真问题 →「全部修，施工」）
用户真机：UC 云盘页能看到 16 项，但同步报 `uc:列目录失败：网络错误 timeout`。全量只读诊断结论：云盘页与同步走同一套列目录代码（`NetDiskAdapter.kt:30`/`pan_shim.py:2949`/`pan.py:186`），差异在编排层——同步多平台并发+每层4路+全局 20s，而 `_pan_req` 单请求 timeout=30s，单请求撞穿预算即被记 timeout；另查出索引另有 5 个真 bug。改动：① `pan_shim.py:2905` `_quark_my_list` 的 `_pan_req` 显式 `timeout=8`（只影响夸克/UC 列目录，分享/转存/下载仍默认 30s），不再撞穿 20s 全局预算；② `CloudIndexSync.kt` 重写——失败域按平台独立（`failedHere` 替代全局 failed 判 complete，一家失败不再全员标未完成），目录额度按平台分摊（`perPlatformVisits=maxVisits/平台数`，先跑平台不再吃光 400），新增 `force` 入参（全量重扫先 clearPlatform 本平台、忽略 isScanned，发现已扫子目录新增），12 层截断设 `depthCapped` 标记不再静默，Result 新增 `truncated/fullRescan`；③ `CloudIndexStore.kt:140` markMeta 成功时强制清 error（`error = if(complete) "" else ...`，原来 `ifBlank` 保留旧错导致 error 永挂）+ 仅在 complete 时刷 lastScan；④ `MainActivity.kt` 同步入口 syncCloudIndex 加 force 参数，同步页两个按钮（增量同步·20秒 / 全量重扫·查新增），失败原因由首条 1 条改 `take(3)` 3 条、加 12 层截断提示。核验：编译 Gradle 8.13 rc=0（仅 2 条无关 Divider 弃用警告）；解包 fullRescan/truncated/perPlatformVisits/failedHere/clearPlatform 入 dex，Chaquopy app.imy 内 pan_shim.pyc 含 timeout 关键字；版本机检 PASS name=0.1.4 code=5。交付 `/workspace/交付/知源-v0.1.4-云盘索引全量修复版-debug.apk` md5 `8f1e4a2334ee8df2f2a5c2acc553372b`（54,687,480 bytes）。**按用户规矩：只改代码发 APK，未真机确认前不写 SOP/账本**。owner=我 · next=真机验「UC 同步不再 timeout / 一家失败别家 lastScan 仍刷新且 error 清空 / 全量重扫发现新增 / 先跑平台不吃光额度 / 12层截断与多失败原因提示」· due=已交付待真机。

## v0.1.3 历史迁 GitHub 私有仓根治丢失（2026-11-29 11:16 · 用户「直接新建吧」→ 方案问「结合git仓、不用腾讯云也不影响使用」→ 选「A 只搬历史、IM推送留腾讯云」）
背景：资源 posts + 群聊 CHAT 历史同存被隔离的 CloudBase PG 实例（Isolated，`PG instance not found`），两次"数据看不了"根因都在这；用户拍板重建但旧数据不可逆，选方案 A 把历史搬 GitHub 私有仓根治。改动：① 新增 `control/GitLedger.kt`——数据模型每人一文件 `board/<deviceHash>.json`（append-only 数组）天然避开多用户写冲突，同设备并发用 contents API 的 `sha` 乐观锁+冲突重试一次；读=列目录→逐文件 GET→base64 解码→合并按 ts DESC；token 复用 `LedgerBackup.getToken(ctx)`（用户手贴、MODE_PRIVATE，不硬编码不打印）；fail-closed=无 token/网络失败抛 NoToken/Failed；去重与云函数 submit 同语义（作者豁免），markInvalid/delete 按目标 deviceHash 比对权限；群聊走独立目录 `board/chat/<userID>.json`（kind=CHAT 不在 Post 枚举，独立 ChatMsg）。② `LedgerStore.kt` 新增 `POST_BACKEND=GIT` 开关，posts 四方法（load/submit/markInvalid/delete）切 GitLedger，签到/流水仍走 CloudLedger 不动；`findFingerprint/putFingerprint` 仅 LOCAL 分支用。③ `ImHub.kt` 存 `appCtx`，`persistChat/loadChatHistory` 切 GitLedger.appendChat/loadChat，IM 实时推送不动。④ `MainActivity.kt` `refresh()` 对 loadPosts 加 catch，失败写入 `historyErr` 显示在"已上架"标题前，不再吞成空历史当真。核验：编译 Gradle 8.13 rc=0（daemon 首编意外退出，改 daemon 模式重编成功）；解包 GitLedger/xhiyuan-netdisk-archive/NoToken/appendChat/loadChat/board-chat 全入 dex；版本机检 PASS name=0.1.3 code=4。交付 `/workspace/交付/知源-v0.1.3-Git仓历史版-debug.apk` md5 `032843e39f9dd3ed6d4c53944098d612`（54,687,480 bytes）。私有仓匿名 GET 返回 404 属私有仓正常隐藏（非异常），须真机带 token 验。**按用户规矩：只改代码发 APK，未真机确认前不写 SOP/账本**。owner=我 · next=真机验「数据恢复页填 token→资源提交落 Git 仓→换设备看历史→群聊发消息跨设备可见→无 token 显示原因不空白」；注意旧 posts/CHAT 找不回（实例回收）· due=已交付待真机。

## v0.1.2 粘贴即整理 + 资源净化（2026-11-29 09:42 · 用户「改动通过，接下来做以下优化」→ 多轮澄清「内容净化=整段原文洗话术分发填表 / 资源名自动识别 / 具体资源净化云盘那种」→「开工」）
用户痛点：从网盘复制的整段原文案（话术+干扰串+口令+链接+「666」标题）粘进「资源」框不会自动加工，还得手动摘链接；说明框=资源名要自动识别；除名称外还要走「云盘净化那种」四步。方案经多轮确认（开工声明默认口径：粘贴后自动跑只读三步、转存手动不默认开）。改动：① 新增 Python 净化真源 `share_parser.clean(text)`（NFKC归一化+去零宽→白名单抽 link/name/code/platform，去话术干扰串靠只取有效字段，无链接 fail-closed），回归机检 `verify/paste_clean_check.py` 4/4 绿（用户夸克真机样本+百度分离码+阿里pwd+无链接）；② `MainActivity.kt` 抽 `runPurify`（顶层 suspend，四步+每步开关+三态诚实+eventTag+needFileList）作为工坊与资源卡唯一共用内核——工坊 `run()` 改造为调它（事件标签"工坊测活"），彻底消除两套逻辑漂移；③ HomeScreen 新增粘贴整理状态（pasteRaw/pasteCode/purifyDetail/purifyHit/purifyAlive/purifyForLink/purifyBusy/showRaw）+ `applyPaste()`（粘贴特征含http+换行/「」/提取码/口令→clean→预填 input/note/提取码，不覆盖用户输入）+ `runResourcePurify()`（网盘粘贴后自动跑只读三步：解析/测活三态/引流，转存关、needFileList=false）；④ 资源卡链接框 onValueChange 触发整理、链接变即让旧净化结论失效，说明框占位改「资源名称（已自动识别，可修改）」，加提取码/净化摘要/查看原文/撤销/重新净化按钮；⑤ `submitPost` 净化门槛：仅当 `purifyForLink==input`（结论对应当前链接）才生效——引流命中拦上架、测活 FAIL→status=INVALID 标注失效、UNKNOWN 不折叠不拦；4位分离型提取码拼 `?pwd=` 入链接。数据层零改（Post/Kind 不动，云端兼容）。核验：编译 Gradle 8.13 rc=0；解包新文案入包；版本机检 name=0.1.2 code=3、UI token 绿、净化真源 4/4。交付 `/workspace/交付/知源-v0.1.2-粘贴整理与资源净化版-debug.apk`。**按用户规矩：只改代码发 APK，未真机确认前不写 SOP/账本**。owner=我 · next=真机验整段原文粘贴自动抽链接/资源名/提取码、撤销、网盘自动净化三态、引流命中拦截、失效标注、工坊四步未回归 · due=已交付待真机。

## v0.1.1 提交入口统一（2026-11-29 08:48 · 用户看视频纠正「说的是提交入口统一」→「统一，开始施工」）
上一轮我讲的是浏览入口合并，用户看视频纠正：要的是**提交入口统一**（网盘「发布网盘链接」/网站「提交网站」/官池「发布到官池」三套提交表单）。方案原文已确认（会话 transcript assistant message），用户「统一，开始施工」=认可方案施工。改动全在 `MainActivity.kt` HomeScreen 单点：① `subTabs` 6→4（公告/资源/群聊/知源），原网盘/网站/官池三入口合为「资源」(sub=1)；② 新增 `submitKind`(0网盘/1书签/2官池)，`submitPost` 判断源从 `sub` 全改 `submitKind`（kind 映射/权限/指纹/状态/文案），status 随类型网盘官池=LISTED、书签=SUBMITTED；③ 资源卡三类型胶囊+共用 input/note、placeholder/按钮文案随类型，三类数据混排（网盘保留指纹去重取最新）每条带类型徽章（PostCard 加 `showKind`），官池按钮仅作者 enabled、配额按当前类型 kind 计；④ 搜索跳转 `when(p.kind)` 三类统一重定位 sub=1 并同步 submitKind，群聊 DEMAND 仍进 sub=2；⑤ 公告板块说明 6→4 条。数据层零改：`LedgerStore.Kind` 四值保留（云端兼容），显示文案「网站」→「书签」，群聊 `submitDemand` 独立不并入，首页改名「发现」未确认不动。OrderStore.read 天然按新 defaults 过滤旧名（网盘/网站/官池），旧排序丢弃属方案内降级（无旧 key 残留到 UI）。核验：编译 Gradle 8.13 rc=0（1m5s，仅 2 条 Divider 弃用警告）；解包 13 项新文案/标识（资源/统一提交/三按钮文案/submitKind 等）全入包；版本机检 PASS name=0.1.1 code=2、UI token 绿。交付 `/workspace/交付/知源-v0.1.1-提交入口统一版-debug.apk` md5 `b8acba6b81fb312a55258242f7a8bff6`（54,654,680 bytes）。**按用户规矩：只改代码发 APK，未真机确认前不写 SOP/账本**。owner=我 · next=真机验三类型胶囊切换/表单随类型变/提交落对应 Kind/混排徽章/搜索跳转/官池作者权限 · due=已交付待真机。

## 云盘登录态：现有 IconTile 上三态可视（2026-11-27 18:31 · 用户「云盘图标登录态不明显，给方案」→「不美观，在现有基础上改」）
上一轮给的「加角标/降饱和/橙登录标」方案被否（不美观）。改为完全在现有四列 84dp IconTile 上改，只按登录态传 tint/labelColor，不动布局/reorderDrag/数据层：`MainActivity.kt:1637-1654` 已登录=平台实心色块+同色标签（bound）、未登录=同色 `copy(alpha=0.38f)` 半透明块+橙字 `0xFFEF6C00`、未接入=灰块 `0xFFE0E0E0`+灰字。一眼分三态，零新增组件/依赖。**按用户规矩：只改代码发 APK，未真机确认前不写 SOP/账本**。owner=我 · next=真机验三态视觉区分度 + 拖动不受影响 · due=已交付待真机。

## 丝滑根治：拖动零重组（2026-11-27 18:12 · 用户「还不行，方向盘那么丝滑，图标不丝滑，参考方向盘设计啊」）
双轴版真机仍反馈不丝滑。对比方向盘（`NavPad.kt:130-137`）与图标 `Reorder.kt` 找到真内核差异：方向盘拖动全程只有 `dragX/dragY` 两个状态 → `offset` 绘制，**零重组**；图标旧版 onDrag 每次跨格都 `order.removeAt+add+onChanged` → SnapshotStateList 变更触发整页 8 宫格重组 + 每个 item 的 `LaunchedEffect(index)` 补间重调度 + 插位后 `dragX -= 格宽` 位移回退跳动——拖动路径上每帧跨格都在重组，这才是「不丝滑」根因。**机制级修 `Reorder.kt` 单点**：① onDrag 退化成只累加 `dragX/dragY` 交给 `graphicsLayer` 绘制，完全不碰 order、不触发重组（对标方向盘零重组内核）；② `order.removeAt+add+onChanged` 全部挪到 `onDragEnd` 松手一次性落位，位移换算目标槽（跨行跨列随意排位保留）；③ 去掉插位后的位移回退（不再跳）。激活方式保留 `detectDragGesturesAfterLongPress` 长按——探查实证图标宫格全在 `verticalScroll` 页面内（MainActivity.kt:483/846/3534），方向盘能「按下即拖」是因悬浮在滚动区外，图标按下即拖会 consume 手势劫持页面滚动；丝滑真内核是零重组而非激活方式。顶部隐藏判定（hideX/hideY 向上主导）、双轴补位均保留。**按用户规矩：只改代码发 APK，未真机确认前不写 SOP/账本**。owner=我 · next=真机验拖动跟手无卡顿 + 松手落位补位 + 竖滚页面不受影响 + 拖顶部隐藏仍可用 · due=已交付待真机。

## 双轴自由拖动 + 落点插位 + 自动补位（2026-11-27 18:02 · 用户「还不行，只能左右拖动，不能随意拖动，要像方向盘一样可以随意拖，可以随意排位，可以自动补位」）
上一轮阈值修复后真机仍反馈「只能左右拖」。源码实查根因：不是阈值，是**单轴锁死**——`reorderDrag` 旧签名 `horizontal: Boolean = true`，`acc += if(horizontal) amount.x else amount.y` 只累加 x，`translationX=dragX / translationY=0` 恒不显示纵向；Grep 实证 8/8 调用点无一传 `horizontal`，全部吃默认 true 被锁横排。方向盘（`NavPad.kt:129-137`）则是双轴 `detectDragGestures` + `offset(x,y)` + 任意位置固定。**机制级重写 `Reorder.kt` 单点（一处改、全板块受益）**：① 废弃 horizontal 开关，改 `columns: Int`（网格=4/横排=1），dragX/dragY 双轴同时驱动 translationX/Y——像方向盘跟手；② 落点插位：`onGloballyPositioned` 实测格子宽高，把拖动项视觉中心换算成网格行列 → 目标槽，直接 `removeAt(cur)+add(target)` 插到任意槽，跨行跨列一次到位=「随意排位」（旧版只跟相邻换一格）；③ 自动补位：被挤开项 index 变化用两个 `Animatable` 双轴从旧槽滑到新槽 200ms（旧版仅单轴 settle）；④ 插位后回退拖动项跟手位移相应格数，视觉中心仍压手指不跳；⑤ 隐藏判定仍用独立 hideX/hideY + 向上主导门槛，与换位解耦。5 个网格调用点（云盘/工坊/中台/权益/宝藏）传 `columns=4`，3 个横排（底部导航/首页子导航/五态）保持默认 1。**按用户规矩：只改代码发 APK，未真机确认前不写 SOP/账本**。owner=我 · next=真机验双轴跟手+跨行跨列随意排位+补位动画+拖顶部隐藏仍可用 · due=已交付待真机。

## 全局拖动机制级根治（2026-11-27 17:53 · 用户「认可刚做的云盘改动 / 所有板块图标都不能随意拖动，做机制级修复，不然以后还出现」）
用户认可云盘改动（四列图标+拖动修复真机通过），随即要求全局拖动机制级修复。探查（子代理 very thorough，只读）确证 8 处宫格（底部导航/首页6入口/云盘/工坊/中台/权益/宝藏/五态）全部 `.reorderDrag().clickable{}` 同链，病根集中在 Reorder.kt 单点：① 换位阈值 `swapPx=cellPx*0.55` 随 cellDp 在 18.7~46.2dp 间分裂——8 板块 4 种手感，云盘上次个案 110→84 正是治标；② hide 判定复用被换位回退污染的 `dragY/dragX`（水平换位只回退 dragX、dragY 保留原始垂直位移，换位越多越易 `abs(dragY)>abs(dragX)` 误判进密码箱）——这正是「一拖就进箱」真因；③ hide 阈值硬编码 96dp 偏低。**机制级修法（一处改、8 板块全受益，不动任何调用点）**：swapPx 统一 42dp（与 cellDp 彻底解耦，cellDp 仅留作让位补间动画）；hide 判定改用独立累计原始位移 hideX/hideY（不受换位回退污染）+ 向上主导门槛 `hideY < -140dp && abs(hideY) > abs(hideX)*1.6`；hidePx 96→140dp。三态（onDragStart/End/Cancel）同步清 hideX/hideY。编译 rc=0（16s），交付 `/workspace/交付/知源-全局拖动机制级修复版-debug.apk` md5 `43baae202b14b297ea23dc1d276fc049`。**按用户规矩：本轮只改代码发 APK，未真机确认前不写 SOP/账本**。owner=我 · next=真机验 8 板块拖动同手感 + 水平排序不误进密码箱 + 拖顶部隐藏仍可用 · due=已交付待真机。

## 云盘图标重构 + 拖动误进密码箱根治（2026-11-27 17:40 · 用户「云盘图标太大不美观重新设计 / 图标不能全局拖动 / 一拖就进密码箱 / 对齐现有机制」）
对照 RightsGrid（权益）/PipelineGrid（工坊）现有 IconTile 机制修云盘平台宫格。根因（源码实查）：云平台卡片旧写法是三列 `fillMaxWidth().height(126.dp)` + 圆圈包全名文字 + 卡内塞「登录/账号/重绑」按钮（MainActivity.kt:1625-1659 原），无 IconTile；cellDp=110 使换位阈值 60.5px、hide 阈值硬编码 96.dp（Reorder.kt:129-130），用户想排序上下拖即误触 hide 进密码箱（Reorder.kt:179-184）。修法（对齐现有机制，非新造）：① 平台卡照搬 RightsGrid 四列 `weight(1f).height(84.dp)` + `IconTile`（emoji+短名+状态色），新增 platIcons/platTints 映射 12 家；② cellDp 110→84（阈值 46px，与工坊/权益同手感），`ns="cloud"` 保留——拖到顶部隐藏是全局统一机制，不单独砍；③ 卡内不再塞按钮（避免抢 drag 手势），未绑定点图标→loginTarget、已绑定→enter(id)，账号/重绑移到进入目录后的 toolbar（:1673-1678），功能不丢；④ InfoHint 明写「点未绑定图标登录／已绑定进目录／长按拖动排序／拖顶部移入密码箱」。首编 rc=1 因 `platName` 定义在列表分支、目录分支作用域外（:1676），改内联查名后重编。**按用户规矩：本轮只改代码发 APK，未真机确认前不写 SOP/账本**（gate 保持原状）。owner=我 · next=真机验四列图标视觉 + 拖动排序不误进密码箱 + 账号/重绑 toolbar 可用 · due=已交付待真机。

## 真机确认批量转正（2026-11-27 17:26 · 用户「备份和找回正常，工坊图标正常，方向盘定位正常」）
用户三条真机确认，按规矩（确认才做 SOP）落确认态：① WS-015（MO-14 备份口令入口）verify yes——用户「备份和找回正常」，备份口令输入+从仓找回端到端实测；`gate MO-14` 由 HARD 转 PASS rc=0。② WS-013（WK-04 工坊/中台图标）verify yes——用户「工坊图标正常」，四列 IconTile 视觉实测；`gate WK-04` 转 PASS rc=0。③ 方向盘定位（任意位置固定，代码 NavPad.kt:131「P0.66：任意位置固定，不再吸附两角、不再归位」）真机正常——但该批次（P0.66 悬浮方向盘）从未进 SOP/账本 16 工单体系，无工单可转正、无 SOP 条目可 mark，如实记为「真机确认正常、体系外」，不擅自造 SOP（S-07 素材为准，无对应修复工单不凭空立条）。核验：`gate MO-14`/`gate WK-04` 均 rc=0、`check_close` 已绑工单确认态刷新。账本 append-only，两条 verify 串行写（同一 LEDGER.jsonl 共享资源，B-04）。owner=我 · next=把两条确认态+锚点同步私有仓 · due=本轮。

## 真机确认闸落地（2026-11-27 17:14 · 用户立规矩：确认修好才做 SOP，不许沙箱跑通就写）
用户拍板：「做 SOP 是在我确认修好了才做，不是你沙箱跑通了你就写 SOP」。这是 MO-14/MO-15 两次抢跑（编译通过即写 SOP+账本，用户未真机验）的模式级纠正（B-15/S-02）。机制落点（非靠记性）：① `apply_sop.py` 新增 `gate [ID|all]` 真机确认闸——SOP 若已绑账本工单，必须有 `verified=yes` 才算真机确认，否则 `[HARD]` rc=1 不许宣布完成；无工单的历史条目记 `[UNKNOWN]` 不硬拦（B-02 三态不折叠）。② `verify`=代码断言在位（沙箱层）、`gate`=真机确认（账本层），两者都过才算完成，交付前必跑 gate。③ 账本 append-only，确认态走 `work_ledger.py verify --result yes --by 用户真机 --note 凭据`，真源唯一 LEDGER.jsonl 不复制进 SOP。本轮把 WS-016（换口令）verify yes（用户 17:13 真机「换口令成功」三态实测），MO-15 gate 转 PASS；MO-14 未获真机确认 gate 如实 HARD。核验：`gate MO-15` rc=0 / `gate MO-14` rc=1、`verify all` 66 PASS、`check_close` 零差集 HARD 0、py_compile OK。**三态**：闸机制/确认态落账本=真阳性（实测 rc）；MO-15 换口令真机=真阳性（用户明确「换口令成功」）；MO-14 备份口令入口真机=未验（gate HARD 如实拦）。owner=我 · next=用户真机确认 MO-14 备份口令入口后再 verify yes 转正 · due=用户测备份口令输入。

## 真机 bug 修复（2026-11-27 17:08 · 换口令死循环，MO-15/WS-016）
用户真机反馈：「备份/找回都走通了，但点『更换口令』必弹『口令不正确』，无法换口令」（视频 17:02）。根因与 MO-14 **同型第二次**：`DataRecoveryScreen.kt` 设口令后 `pass` 清空、①区 passSet=true 隐藏输入框，「更换口令」按钮仍用 `pass` 校验（恒空串）→必败。按 S-02 机制级修（非补丁）：新增独立 `changeOldPass`+`changingPass` 状态，点「更换口令」展开独立旧口令验证框（label「输入当前恢复口令以验证（仅本次校验，不存本机）」），用 changeOldPass 校验通过才 `LedgerBackup.clearVerifier(ctx)` 清旧校验串再进重设（新增 clearVerifier，避免内存态清了但重启后又变「已设置」）。补 MO-15 SOP（app+脚本双写）+ WS-016 账目（绑 MO-15）。核验：`verify all` 66 PASS/0 FAIL、`sync-kotlin` 66=66 零差集、`gap` 硬缺口 0、64 项 Python 单测全绿；编译 Gradle 8.13 rc=0（31s）、解包 dex 验 `changeOldPass`/`clearVerifier` 入包；账本+SOP 脚本+3 零件推私有仓 commit `fec5cbf`（远端 HEAD 实测一致）。交付 `/workspace/交付/知源-换口令死循环修复版-debug.apk` md5 `35626ebebb2a402ac29f3fe4722ea9a5`（53M）。**三态**：编译/入包/机检/落仓/备份上仓=真阳性（仓内 `devices/cfd2ffa9585e88ae/ledger.json.enc` 7168B，commit ca269b4 实证）；换口令真机互验=未验（等用户测）。owner=我 · next=用户真机验换口令（旧口令验证失败提示/成功进重设/重启后不回退）· due=用户真机测。

## 锚点（2026-11-27 16:07 · 文本真源收口）
**当前阶段**：阶段0（补真源）+ 阶段1（补 SOP）——用户「定锚点，按你的建议走」授权，两者文本零风险。阶段2 找回通道 / 阶段3 我侧账本 / 阶段4 组装 / 阶段5 清残留待后续，本轮不动。
**三态口径（B-02）**：全文凡「next=真机验…」且无真机通过凭据者，一律记 **未验（无法判定）**，不因「已交付 APK」升级为已验；共 7 处（P0.58/59/61/62/64/65/返回栈）。
**阶段0 补登（真源缺 3 条，据上轮全量盘点；文件行号本轮实查）**：
- P0.66 返回栈 + 方向盘手势：`NavPad.kt:65/83`（popIfPresent/PageNavBack）、`MainActivity.kt:478/496/511`、`TreasureScreen.kt:937`、`NavPad.kt:113/179`（悬浮方向盘+PadKey 22dp）。交付 `知源-手势方向修正与密码箱免密版-debug.apk`（md5 `36d89bd0…`）。
- P0.67 诊断框架 + 崩溃捕获：`DiagCenter.kt:44`（DiagCenterScreen）、`control/probes/` 6 探针、`DiagRegistry`、`CrashCapture` 全局捕获。交付 `知源-全功能通用诊断框架版-debug.apk`（md5 `aede733a…`）。
- P0.71 嵌套滚动崩溃修复：去密码箱/诊断中心内层 verticalScroll、滚动交 AppShell 外层。交付 `知源-嵌套滚动崩溃修复版-debug.apk`（md5 `97623b97…`）。
**阶段1 已完成（本轮收尾 16:13）**：补 9 条缺失 SOP + 消 2 处双写不一致。新增：MB-04 签到归零三根因、MO-06 返回栈、MO-07 拖动丝滑、MO-08 隐藏图标、MO-09 密码箱、MO-10 忘密不扣分、WK-04 云盘净化宫格、BD-10 观看态首条（cmd_pan_link/Media3）、SPEC-CLOUD-01 补进脚本；WK-01 补进 app（原脚本有 app 无）。落点：`TreasureScreen.kt`（60 SopEntry + SPEC）/`apply_sop.py`（61 条）/`SOP编写规范.md`（30→31 条、观看态 0→1）。核验：app 61 条 = 脚本 61 条零差集、云盘 31 条零漏登记、五态 19/4/1/1/6；`verify all` 61 PASS / 0 FAIL；Gradle 8.13（默认 ~/.gradle home，去掉 /tmp/gradle-home-clean 覆盖，因该冷 home 缺 zxing/imsdk 缓存）BUILD SUCCESSFUL rc=0（19s，中途修 1 处 Kotlin 字符串插值 `hidden:$ns`→`hidden:\$ns`）；解包 dex 验 15 项新文案/ID 全入包。交付 `/workspace/交付/知源-SOP全量补齐与双写统一版-debug.apk` md5 `4d8d7919dbe850be02bab8a7fb71fff0`（53M）。owner=我 · next=真机验宝藏板块新 SOP 显示 + 五态观看态 tab · due=已完成。
**阶段2 已完成（本轮收尾 16:23）**：台账上私有仓 + 换机找回通道——用户「继续」授权（B-17=接着中断处做）。私有仓 `github.com/tvbox342078879/zhiyuan-netdisk-archive`（private，commit `e838a1b` 推 README）。新建 `control/LedgerCrypto.kt`（PBKDF2WithHmacSHA256 12万次→AES-256/GCM，salt16+iv12+密文，口令校验串不存原文）、`control/LedgerBackup.kt`（8 类台账聚合 JSON：签到状态/流水/积分/授权额度/授权码/拖动顺序/隐藏图标/密码箱开通态+问答SHA256/下载历史索引/诊断轨迹日志崩溃摘要；**绝不传** cookie/token/链接原文/密码明文/问答明文；GitHub contents API PUT+GET+列目录，token 手贴存 MODE_PRIVATE，换机按列全设备目录选旧 hash 恢复）、`ui/DataRecoveryScreen.kt`（权益二级页，不套 verticalScroll 避 P0.71 崩溃；设口令/贴token/备份/列设备/解密预览/确认合并）。`MainActivity.kt:3209-3217` 权益宫格加「🔄数据找回」(ns=null 不可隐藏)、`:3308` 二级分发。编译：Gradle 8.13 rc=0（31s，修 2 处：`LedgerStore.deviceHash` 是实例方法→本地 sha256.take(16)、`InfoHint` private→自带 RecoveryHint）；解包 dex 验 14 项新类/字符串全入包。交付 `/workspace/交付/知源-台账上仓与换机找回版-debug.apk` md5 `5d89fbf3fe649567f689a31c9685ae75`（53M）。**三态**：仓通道/编译/入包=真阳性；真机 token 同步与换机恢复=未验（无法判定，无真机+无用户 token）。owner=我 · next=真机验备份/找回闭环 · due=用户真机测。
**阶段3 已完成（本轮收尾 16:31）**：我侧账本 + 收尾闸——用户「把你侧的先做完」授权。新建 `LEDGER.jsonl`（append-only 工单真源，事件型 work/bind/verify 按 id 折叠，字段 id/date/module/symptom/rootCause/fix/evidence/sopId/status/verified，UTC+8）、`scripts/work_ledger.py`（add/list/show/bind/verify/gap；**收尾闸**：add/bind 时 sopId 必填且须已在 SOP_PATCHES 登记，否则 REJECT rc=1；evidence 须指回文件+行号）、`scripts/check_close.py`（三处交叉比对：账本×SOP脚本×app SopEntry，三态 PASS/HARD/UNKNOWN）。首批 12 条工单：WS-001~008 为 P0.62/65/61 已修项（MB-04/MO-06~10/WK-04/BD-10），WS-009~012 为诊断框架/滚动崩溃/找回通道/SOP双写。WS-009/010/011 初版未绑 sopId，闸实测 HARD=3 精确抓出——补写 MO-11/12/13 三条 SOP（app+脚本双写）后 bind 归零，验证闸有效。机制级修复：`apply_sop.py verify_sop` 支持 `@相对路径::断言` 跨文件校验（原单文件断言让跨模块 SOP 假失败，非砍断言打补丁）；新增 `sync-kotlin` 校验型子命令（脚本↔app 双向差集，刻意不覆盖生成：SopEntry 多出 symptom/cause/evidence/fixedIn 字段，自动覆盖=静默降级 B-10）。核验：`verify all` 64 PASS/0 FAIL；`sync-kotlin` 64=64 零差集；`check_close` HARD=0、闭环 12；`gap` 硬缺口 0；编译 Gradle 8.13 rc=0（18s）；解包 dex 验 11 项新 SOP 文案/ID 全入包。交付 `/workspace/交付/知源-我侧账本收尾闸版-debug.apk` md5 `a2edfb60149a0816d756ceee3dbfbdea`（53M）。账本推私有仓 `zhiyuan-netdisk-archive` commit `77d0452`（`work/LEDGER.jsonl` + `work/scripts/` 三脚本）。**三态**：闸/机检/编译/入包/落仓=真阳性；11 条已修项真机验=未知（UNKNOWN 63，含历史 SOP 无工单）。owner=我 · next=阶段4 组装（framework/features/manifest）或阶段5 清残留（工坊双层图标统一、空壳类）· due=待用户点。
**阶段4 已完成（本轮收尾 16:41）**：通用/专用零件库 + 组装器——用户「按顺序做完」授权（B-17）。私有仓 `tvbox342078879/zhiyuan-netdisk-archive` 新建 `manifest.json`（framework 通用底座 39 文件 + 7 专用板块 files/deps/status/verified + full/lite 组；状态来自 LEDGER）、`assemble.py`（list/sync/check/build 四子命令）、`framework/`+`features/`<板块> 零件副本（sync 写 SOURCE.md5）、`_rejected/workshop`（WS-007 open 隔离）、`assemblies/`（拼出工程，gitignore 不进仓）、`releases.md`（功能组合清单）。**诚实边界**：MainActivity.kt 揉合全部 Screen，lite 为声明级分组（不减功能/体积），真裁剪待抽 Screen。**机制修复两次**（S-02 非打补丁）：① build 路径双重前缀（`rel.split` 前导斜杠）② 白名单漏 HistoryStore/RuleVault/PdfOutline 内核依赖致组装产物编译失败→改 java/python 整棵复制 + sdk.dir 读源工程真值。核验：sync 73 零件、check HARD=0/UNKNOWN=0、full/lite build rc=0、凭证红线（pem/b64/ENV_ID/apk/local.properties）零命中、**从仓零件组装的 full 工程 gradle assembleDebug rc=0（48 tasks 全执行）**=零件库真能还原可编译 app。仓 commit `ba421cf`→`c330b81`(清产物)→`d7e1235`(路径修复)→`10e548d`(机制修复)，远端 HEAD 实测 `10e548d`。owner=我 · next=真机验工坊视觉 · due=已完成。
**阶段5 已完成（本轮收尾 16:41）**：图标全局统一 + 空壳清理——工坊 `PipelineGrid` 与中台 `ConsoleTile` 卡片改 `weight(1f)+84dp+IconTile+repeat 补位`（中台 badge 拼进 label），对齐权益/宝藏，`MainActivity.kt:2563-2572/2939-2948`；删零引用纯占位 `features/OfflineCache.kt`，其余 6 个空壳类（零外部引用）保留为未接线零件、不进可组装集合。账本追加 WS-013/014（绑 WK-04）+ WS-007 verify unknown（代码已修真机未验，工坊保持隔离）。核验：编译 Gradle 8.13 rc=0（28s）、解包 dex 验 `IconTile`/补位常量入包 + `OfflineCache` 消失；`verify all` 64 PASS/0 FAIL、`sync-kotlin` 64=64 零差集、`check_close` HARD=0、`gap` 硬缺口 0。交付 `/workspace/交付/知源-工坊中台图标统一与空壳清理版-debug.apk` md5 `85b8f060d113e666bb6e871d421f61bc`（53M）。**三态**：编译/入包/机检/组装=真阳性；工坊视觉与图标真机=未验（用户测）。owner=我 · next=真机验工坊/中台图标 · due=用户真机测。
**真机 bug 修复（本轮 16:53）**：用户真机反馈「设了恢复口令→备份台账到仓弹『请输入已设置的恢复口令』却没有输入框」。根因 `DataRecoveryScreen.kt`：设口令后 `pass` 被清空(:88)、①区在 passSet=true 隐藏输入框(:70-76)，备份仍复用 `pass` 校验(原:131-137)→死循环。修复：新增独立 `backupPass` 状态(:49-51)、passSet 时在③备份区显式渲染口令输入框(:131-140)、备份按钮按 passSet 分流取值校验(:141-150)。补 MO-14 SOP（app+脚本双写）+ WS-015 账目（绑 MO-14）。核验：`verify MO-14` PASS、`verify all` 65 PASS/0 FAIL、`sync-kotlin` 65=65 零差集、`check_close` HARD=0、`gap` 硬缺口 0；编译 Gradle 8.13 rc=0（28s）、解包 dex 验 5 项入包；账本+SOP 脚本推私有仓 commit `3735735`。交付 `/workspace/交付/知源-备份口令入口修复版-debug.apk` md5 `472e94edf1bf2fb32a2ee406634659ba`（53M）。**三态**：编译/入包/机检/落仓=真阳性；备份→仓→换机恢复全流程真机=未验（等用户重测）。owner=我 · next=用户真机重测备份口令入口与换机恢复 · due=用户真机测。

**下一步**：全阶段 0–5 + 本轮真机 bug 已落地。待用户真机验：①找回通道备份（设口令→③区输入→备份到仓→换机恢复）②工坊云盘净化视觉（通过后 `work_ledger.py verify WS-007 --result yes` → manifest workshop 转 fixed 落 features）③中台图标 ④新 SOP 显示/观看态 tab。真裁剪（lite 减体积）需先把 MainActivity.kt 各 Screen 抽成独立文件，属后续源码改造。

## 当前主线
潇洒包「全搬」到知源网盘助手：百度登录态修复史复盘 + 12 平台取链/下载底座。
P0.38（App 直链双 sha1 算法层）、P0.39（天翼/阿里取链 + 139 改名）、P0.40（阿里/天翼扫码）均已完工并交付 APK。

## 下一步
Next: P0.62 三项待优化根治 APK（用户「按建议走」=按 2数据→1返回→3手感 顺序施工，已交付 APK）：① **签到归零根治**——三处根因：读失败 `runCatching?:State()` 把"无法判定"折叠成真0（LedgerStore.kt:50）+ `LaunchedEffect(role)` 无条件 saveCheckIn 把0态写回覆盖（MainActivity.kt:3325-3328）+ UTC 天在北京零点跳天误判断签（CheckInEngine.kt:52）。改：loadCheckIn 读失败抛 `CheckInLoadFailed` 禁止当0；CheckInCard state 可空、读失败保留空且**不写回云端**、role 变化只内存同步不 save；`localEpochDay()=(now+8h)/86400` 与云函数 day() 同口径（两处调用点 553/3331）；签到/补签/兑换各上报 append-only 流水（CloudLedger.logCheckin/checkinLogs + LedgerStore.appendCheckinLog/loadCheckinLogs），签到卡加「查看签到台账」展开。② **返回准确性**——新增 `AppNav` 二级页返回栈（NavPad.kt push/pop/popIfPresent/remove + `PageNavBack` DisposableEffect），AppShell 加 `BackHandler { AppNav.pop() }`、底座 ◀ 改 `popIfPresent()` 优先；权益 rightsOpen(3188)/工坊 purifyOpen(2615)/宝藏 level>0(TreasureScreen:761) 三处注册。③ **拖动丝滑**——Reorder.kt reorderDrag 加 graphicsLayer 跟手位移 translationX/Y + 缩放1.06/阴影12/alpha0.92 + 换位后基准回退，签名不变 8 接入点不动。Gradle 8.13（/opt/gradle813）BUILD SUCCESSFUL rc=0（29s，中途修 3 处编译错：NavPad object 提前闭合/forEach 内 Text/缺 CloudLedger import）；解包 11 dex 验英文常量(log_checkin/checkin_logs/deltaHalf/streakAfter/CheckinLog/PageNavBack/localEpochDay)+中文文案(查看签到台账/签到状态读取失败/正在读取签到状态/收起签到台账/数据未被覆盖)全入包。交付 `/workspace/交付/知源-返回栈签到台账丝滑拖动版-debug.apk` md5 `586b2e98ada24f9f9da1b557d5b365da`（54,441,637 bytes）。**云函数部署（P0.63 已解除，见下）**：云函数 `ledger` 源码已改好（`/root/.codebuddy/artifact/.../ledger_fn/index.py` 新增 `checkin_log` 表 + `log_checkin`/`checkin_logs` action + day() 改 UTC+8，py_compile OK），P0.62 当时因凭证 `AuthFailure.SignatureFailure` + 账户欠费 `410 InsufficientBalance` 未部署；P0.63 用户充值 + 换新凭证后已部署成功并闭环验证。owner=我 · next=真机验三处返回 + 拖动跟手 · due=已交付。

- P0.63 签到云函数部署阻塞解除（用户提供新凭证 + 充值，已施工验证）：新 SecretId/SecretKey 写入 `/tmp/.ledger_cred` 0600（不回显），`deploy_ledger.py verify` = `AUTH_OK total=3 FOUND ledger Active`。充值前线上 `user`=410 欠费、充值后 `user`=code0 恢复。`deploy_ledger.py deploy` = `UPDATE_OK 3f88871b-...`，函数经 `Updating`(约 50s) 转 `Active`（CODE_SIZE=0 为 SCF 元数据正常态）。实测新 action 生效：`checkin_logs` 空 hash → code0 `data:[]`（旧代码为 unknown action）。**写读闭环验证**：`log_checkin`（deviceHash=probe_verify_* / logAction=SIGN / day=20600 / deltaHalf=1 / streakAfter=3 / note=闭环验证）→ `{"code":0,"msg":"logged"}`；`checkin_logs` 读回完整行（action/day/delta_half/streak_after/note中文/ts 全对）。⇒ append-only 签到流水台账云端已上线，客户端「查看签到台账」真实可查。计费现状：`DescribeBillingInfo` 显示环境 `odd-junglefowl-d5gy72abpfc22682f` 为 `baas_trial` 免费试用包（PayMode=PREPAYMENT, EnableOverrun=false, 到期 2027-05-25），充值冲正后函数已恢复，按量付费 SDK 无现成开关（tcb 仅 CreatePostpayPackage），当前非必需。测试流水 delete action 需 id 参数删不掉（probe 孤立数据，不影响真实用户）。owner=我 · next=真机验签到台账写入/查询 · due=已完成。

## 下一步（本轮·P0.65，丝滑拖动 + 权益密码箱已施工交付）
Next: P0.65 丝滑拖动 + 权益密码箱（用户「通过，附加一条，作者的豁免，保持现在的状态」拍板上一轮方案）：① **丝滑拖动**——重写 `Reorder.kt` reorderDrag：拖动项 graphicsLayer 跟手位移 + 抬升缩放1.09/阴影18/alpha0.93；换位后其余项用 `Animatable`+`snapTo((prevIndex-index)*cellPx)`→`animateTo(0, tween200)` 做**让位补间**（不再瞬间跳）；阈值改 0.55 格、拖动项跟手基准回退整格。签名加 `ns`（默认 null 兼容）；8 处接入中 6 处启用顶部隐藏（home/cloud/pipeline/console/profile/treasure），nav 底部导航 + cloudstate 五态 tab 不隐藏（保入口/导航常驻）。② **顶部静默隐藏**——拖动结束 `dragY<-96dp 且 |dragY|>|dragX|` 即 `OrderStore.hide()`：从 order 摘除 id + `hidden:<ns>` 存 "id@原槽" + bump 刷新；过程中不画任何隐藏区/垃圾桶，只 Toast「已移入密码箱」。重启不复活（read 校准跳过 hidden）。③ **权益密码箱**——新建 `control/VaultStore.kt`（纯本地 SharedPreferences，初始密码 DmaxPro908、首次强制改密+自设安全问答、作者 Role.AUTHOR 豁免免开通免密）；`MainActivity.kt` 加 `VaultScreen`：未开通两路径（60积分=120半分兑换 / 钻石等级自动开通）、忘记密码=答对安全问答+扣30积分(60半分)→回初始密码→强制再改密（防同行拿初始码）、箱内按 ns 列隐藏项可恢复、修改密码/锁定；积分扣分走签到账本 saveCheckIn + appendCheckinLog 流水；权益宫格加「🔒 密码箱」入口且该入口不可隐藏。作者豁免保持现状直接管理。静态核验：6 处 ns 隐藏 + 8 处 hiddenVersion 记忆键 + 5 处 orderedBy hidden 过滤全在。Gradle 8.13（/opt/gradle813）BUILD SUCCESSFUL rc=0（29s，中途修 3 类编译错：sumOf 不支持→删未用方法/suspend snapTo 在回调→rememberCoroutineScope 再 launch/scope receiver 不匹配→dragScope）。解包全 dex 验 18 项（权益密码箱/已移入密码箱/忘记密码/安全问题/60 积分兑换开通/钻石等级免费开通/验证并重置/作者豁免/DmaxPro908/VaultStore/VaultState/hiddenVersion/allHidden/dragScope/setSecurity/verifyAnswer 等）全入包（gestureScope=编译期变量、让位补间=注释，MISS 属预期）。交付 `/workspace/交付/知源-丝滑拖动密码箱版-debug.apk` md5 `96524184be7190219b61240dfc254cfb`（55,163,778 bytes）。owner=我 · next=真机验丝滑让位手感 + 6 处拖到顶部静默隐藏 + 密码箱两路径开通/改密/安全问答重置/恢复 + 作者豁免直入 · due=本轮。

## 下一步（旧·P0.64，新四家网盘 SOP 已施工交付）
Next: P0.64 新四家网盘 SOP（用户「现在做新增那几个网盘的sop，sop不是改成按五态走了么，看看具体咋说的」触发，按 SOP编写规范.md 六步流程施工交付）：云盘原有 19 条全是百度/夸克/UC/迅雷，新接入四家（天翼/光鸭/123/阿里）此前未按五态规范写成 SOP。补写 11 条（十字段齐全含 platform、五态判定、evidence 可溯源）：天翼 TY-01 账密RSA(TY-01)/status数字0(TY-02)/302Cookie链(TY-03)/取链签名(TY-04 取链态)、光鸭 GY-01 device flow/GY-02 token_type 拼接、123 P123-01 账密 sign_in/P123-02 App内二维码+Open Token、阿里 ALI-01 bizExt refreshToken/ALI-02 refresh JSON body/ALI-03 轮询容错。**落点**：TreasureScreen.kt 新增 TIANYI_SOPS/GUANGYA_SOPS/P123_SOPS/ALI_SOPS 四组 + CLOUD_STATE_OF 补 11 映射（30 条，零漏登记）+ ALL_CLOUD_SOPS 接入八平台 + 云盘角标改 `ALL_CLOUD_SOPS.size`；apply_sop.py 加 11 条 verify 型（ops=[] 功能已落地、checks 用源码断言）；SOP编写规范.md 五态表/归属表 19→30 条 + 判定问句补 RSA/device flow/status 归一/取链签名 + 角标口径四→八平台。静态核验：11 SopEntry / 30 映射 / 零漏登记 / 五态分布 登录19·取链4·下载1·观看0·权益6 全对；apply_sop.py verify 11 条全 PASS（rc=0）；Gradle 8.13（/opt/gradle813）BUILD SUCCESSFUL rc=0（4s）；解包全 dex 验 12 项新文案/ID（天翼账密走 RSA 直登/status 是数字 0 不是空串/OAuth device flow/粘贴 Open Token JSON/pds_login_result.refreshToken/refresh 换 token 用 JSON body/网络抖动是 WAIT/TY-01/GY-01/P123-01/ALI-01/ALL_CLOUD_SOPS）全入包。交付 `/workspace/交付/知源-新四家网盘SOP五态版-debug.apk` md5 `029f061cfc88d07ae5fda553f16e077c`（55,138,502 bytes）。owner=我 · next=真机验云盘五态 tab 新增条目显示 + 复制/详情 · due=本轮。

## 下一步（旧·P0.61，已交付待真机）
Next: P0.61 全局拖动 + 工坊/权益改版 + 全量复制 + 规范板块 APK 交付（用户「做」拍板四模块统一方案，已施工交付）：**四模块一次落地**。① 全局拖动 8 处——新建 `Reorder.kt`（`OrderStore` 用 SharedPreferences `order:<ns>` 存业务 id 顺序、`reorderDrag` 原生 pointerInput 长按250ms越过半格换位、`orderedBy` 按 order 排序），核心安全策略=显示顺序与业务索引解耦：order 只存 id 控视觉，`when(sub)`/`tabs.indexOf`/`t.key`/`id` 全按原业务表索引，重排不错位。8 ns：nav/home/cloud/console/treasure/cloudstate/pipeline/profile 各独立 key、重启保序。接入点 `MainActivity.kt` 底部导航/首页6入口/云盘平台网格/中台图标网格/工坊宫格/权益宫格、`TreasureScreen.kt` 宝藏7tile/五态tab。② 形态改造——工坊改两级（一级宫格「云盘净化」→点进原四步步骤页，标题「处理工坊」→「云盘净化」+返回，用 purifyOpen 提前 return）；权益改底部直达宫格（4块：我的等级/每日签到/签发授权码/下载线程，rightsOpen 过滤各卡片+返回），逻辑（开关/签到/兑换/授权码/线程档位/RoleGate）一律不动。③ 全量复制——SOP 列表卡片加「复制」、详情症状根因/验证/证据块各加复制、中台 detailOf 类「复制本页」、权益等级功能卡复制，复用 copyText/sopToMarkdown。④ 规范板块——宝藏第8板块「📐规范」，`SPEC-CLOUD-01` 内容由 `SOP编写规范.md` §一~§五同步（五态判定/19条归属/6步流程/十字段+platform/出处纪律），整条可复制发新模型。静态核验：8 ns 各 1 read、8 处 reorderDrag、机制组件齐全、规范/形态落点全在 PASS。Gradle 8.13 BUILD SUCCESSFUL rc=0（5s，中途修过一次注解重复：插入 RightsGrid 挤掉 ProfileScreen 的 @Composable）；解包 dex 验新文案全入包（云盘净化/我的等级/每日签到/签发授权码×9/下载线程×3/规范×8/复制本页×2/长按可拖动排序/云盘领域）。交付 `/workspace/交付/知源-全局拖动与权益工坊改版-debug.apk` md5 `a710df7b271336d8ac382c2d5cbfae4a`（55,055,473 bytes）。owner=我 · next=真机验 8 处长按拖动+重启保序+工坊/权益两级+复制+规范板块 · due=本轮。

## 下一步（旧·P0.58，已交付待真机）
Next: P0.58 阿里 refresh 换 token form→JSON 根因修复 APK 交付（真机截图 1000020129 红字「授权确认但未拿到登录态：阿里 refresh 换 token 请求失败: http_400」触发）：P0.57 已把 bizExt→pds_login_result.refreshToken→REF| 全链路走通（真机截图说明 refreshToken 提取成功、走到了换 token 这步），唯一断点在 `_cas_ali_exchange` REF| 分支用 `data=dict` 发 **form 表单**，而潇洒真身 `C0/b.p.I()→G()` 用 `jsonObject.toString()` 发 **JSON 字符串**。双向铁证：① 源码 `/tmp/ali_full_src.txt:765-767`（`jsonObject.addProperty(refresh_token/grant_type)` → `F("https://auth.aliyundrive.com/v2/account/token", jsonObject)`，`F()` 在 738-750 把 `jsonObject.toString()` 交给 `FM.m.c.g(str, body, s())`）、`:1228-1230`（`G()` 同构）坐实 body 是 JSON；② 沙箱真端点实测 form→`http_400 {"code":"InvalidContentType","message":"Content type 'application/x-www-form-urlencoded;charset=UTF-8' not supported"}`、JSON→`http_400 {"code":"InvalidParameter.RefreshToken"}`（格式层已过，只差真 token）。此前 mock 用 dict 当 data 掩盖 bug（真 `_qr_http` 把 dict 编成 form）。修：`_cas_ali_exchange` REF| 分支 `payload=json.dumps({'grant_type':'refresh_token','refresh_token':rt})`、`headers={'Content-Type':'application/json',...}`；CODE 路（P0.40 真机验证过的另一条路）不动。64 项单测全绿（新增第 44c 项锁死 JSON 字符串 body + application/json + 端点，防 form 回归）。owner=我 · next=真机扫码验 400 消失+落库+取链 · due=本轮。

## 下一步（旧·P0.57，已交付待真机）
Next: P0.57 彻底看完整潇洒阿里登录全套 dex（用户「把潇洒搞这个的全部过程看完，照着搞，别只照着一步」）——jadx MCP 反编译 FM/o.y、FM/d.d、FM/d.a、C0/b.p、PanAli、d/h 完整 Java 源码（`/tmp/ali_full_src.txt`），@SerializedName 铁证推翻前 4 版逐字段猜测。真身全流程：① 生成 `q()` = generate.do→`d.g(resp).b().c()`(content.data)→url=codeContent + token=11参数Map(t/ck/...)；② 轮询 `n()` = query.do+11参数→`d.g(resp).b().c()`→`f()`=`qrCodeStatus=="CONFIRMED" && bizExt非空`→`e()` 取登录态；③ **`d.e()` = `Base64.decode(bizExt)→Gson(FM/d/a)→.a().b()`，@SerializedName 铁证 `a()`=`pds_login_result`、`b()`=`refreshToken` ⇒ 登录态=`bizExt解码["pds_login_result"]["refreshToken"]`（是 refreshToken！不是 accessToken）**；④ 落库 `s()`/`L()` 存 ali_tk=refreshToken；⑤ 取链 `C0/b.p.I()` POST v2/account/token {grant_type:refresh_token, refresh_token} 换 access_token，Authorization=token_type+" "+access_token。P0.57 据此重构：`_ali_g_to_login` 精确取 `["pds_login_result"]["refreshToken"]` 返回 `REF|rt`（不再无脑递归/猜字段）；`_cas_ali_exchange` 新增 REF| 分支照真身换 token 落库 `access_token=Bearer AT; refresh_token=RT`；`_ali_token` 放行空格保留 Bearer 前缀。owner=我 · next=真机扫码验：确认后跳出+落库+取链成功 · due=本轮。

- P0.61 全局拖动 + 工坊/权益改版 + 全量复制 + 规范板块（用户连发多轮需求最后「做」拍板，已施工交付，详见「下一步」完整记录）：四模块一次落地，新建 `Reorder.kt` 机制（OrderStore 8 ns 独立持久化 + reorderDrag 长按拖动 + orderedBy 排序），核心=显示顺序与业务索引解耦；工坊改两级（宫格→云盘净化步骤页）、权益改底部直达四块宫格；SOP 列表/详情/中台文档/权益长文本全加复制；宝藏新增第8板块「规范」`SPEC-CLOUD-01`（可整条复制发新模型）。Gradle rc=0（5s），解包验新文案全入 dex，交付 `/workspace/交付/知源-全局拖动与权益工坊改版-debug.apk` md5 `a710df7b271336d8ac382c2d5cbfae4a`。owner=我 · next=真机验收 · due=本轮。
- P0.60 SOP 加具体网盘标注（用户「虽然按五态，但具体 SOP 要知道修的是哪一个具体网盘，加进去」触发，已施工交付）：五态只标「修哪一层」，缺「修哪个盘」。给 `SopEntry` 加 `platform` 字段（id 后第二位），与 `domain`（问题域）正交。批量回填全 40 条：云盘 19 条填具体盘名（百度9/夸克4/UC2/迅雷4），其他 21 条填所属板块（账号/会员/下载/授权/工坊/更多）。UI 列表卡片+详情页各加 T_OK 绿底 platform chip；`sopToMarkdown` 导出标题加「网盘：${platform}」。规范真源 `SOP编写规范.md` 九字段→十字段，写明 platform 必填 + 取值表 + id 前缀↔盘名对照（含新四家 TY/GY/P123/ALI）。静态核验 40/40 platform 与前缀映射一致 PASS、云盘 19 条盘名集合正确。`apply_sop.py` 按 id 索引、不含 platform，未动。Gradle 8.13 BUILD SUCCESSFUL rc=0（5s）；解包 dex 验「网盘：」文案入包。交付 `/workspace/交付/知源-宝藏SOP标注网盘版-debug.apk`。owner=我 · next=真机点云盘验每条 SOP 显示所属网盘 + 按规范写新四家 SOP（天翼/光鸭/123/阿里）· due=本轮。
- P0.59 宝藏云盘按五态分类 + SOP 编写规范真源（用户「看图先改app，云盘按四态分类」「具体归纳为多少类」「五态，现在就做好界定，让新模型知道如何写sop」触发，已施工交付）：看过视频 1000020154.mp4（云盘二级 tab 旧为百度/夸克/UC/迅雷按平台分）+ 全 40 条 SOP domain 词频，用户拍板**云盘按五态分、不按平台分**。五态=登录态/取链态/下载态/观看态/账号权益态，判定按「修复手法/问题域」非平台名（如 QK-04 归登录态、XL-03 归取链态）。建规范真源 `SOP编写规范.md`（五态定义+判定问句+19条归属表+新增6步流程+两处同步纪律），PROGRESS 头部登记指针（新模型必读，M5）。改 `TreasureScreen.kt`：删 `OTHER_PLATFORMS`/`sopsOf(platform)`，新增 `CLOUD_STATES`+`CLOUD_STATE_OF`(19条映射)+`ALL_CLOUD_SOPS`+`sopsOfState(state)`；状态变量 platform→cloudState（默认首态），UI tab 渲染五态+分类说明+空态占位，首页文案改「云盘(五态分类)」。19/19 映射覆盖静态核验 PASS（登录9/取链3/下载1/观看0/账号权益6，与规范表一致）。Gradle 8.13 BUILD SUCCESSFUL rc=0（30s）；解包 dex 验五态中文常量+「按修复环节分类」+「云盘(五态分类)」+空态占位全入包。交付 `/workspace/交付/知源-宝藏云盘五态分类版-debug.apk` md5 `0f18d1ee349a84bf9d208a575f3ea768`（55,018,464 bytes）。owner=我 · next=真机点云盘验五个 tab 分类正确 + 后续按规范写新四家 SOP · due=本轮。
- P0.58 阿里 refresh 换 token form→JSON 根因修复 APK（真机截图 1000020129 红字「阿里 refresh 换 token 请求失败: http_400」触发，已施工交付）：P0.57 真机已证明 bizExt→pds_login_result.refreshToken→REF| 链路走通（否则走不到换 token 步），唯一断点在 `_cas_ali_exchange` REF| 分支用 `data=dict` 发 **form 表单** 被拒。真身源码（`/tmp/ali_full_src.txt:765-767` F 方法 `:738-750`、`:1228-1230` G 方法）铁证 body=`jsonObject.toString()` JSON 字符串；沙箱真端点实测 form→http_400 InvalidContentType（"application/x-www-form-urlencoded;charset=UTF-8 not supported"）、JSON→http_400 InvalidParameter.RefreshToken（格式层已过，只差真 token）。此前 mock 用 dict 当 data 掩盖 bug（真 `_qr_http` 把 dict 编 form）。修 REF| 分支 `data=json.dumps({'grant_type':'refresh_token','refresh_token':rt})` + `Content-Type: application/json`；CODE 路（P0.40 真机验证过的另一条路）不动。pan.py 真身零改。64 项单测全绿（新增第 44c 项锁死 JSON 字符串 body + application/json + 端点，防 form 回归）。Gradle 8.13 BUILD SUCCESSFUL rc=0（14s）；解包 app.imy/pan_shim.pyc 验 application/json/refresh_token/Content-Type + dumps 全入包。交付 `/workspace/交付/知源-阿里扫码refresh换JSON版-debug.apk`。owner=我 · next=真机扫码验 400 消失+落库+取链 · due=本轮。
- P0.57 阿里扫码照搬潇洒全套 dex（用户「全部过程看完照着搞，别只照一步」触发，已施工）：jadx-headless MCP（`/tmp/milk/assets/mcp/jadx-headless-mcp-0.7.1-all.jar`）反编译阿里全套类到 `/tmp/ali_full_src.txt`（FM/o.y 34K + FM/d.d + FM/d.a + FM/b.u 39K + C0/b.p 39K + PanAli + b.i + d.b/d.f/d.h）。@SerializedName 铁证（此前 dex 静态只搜字符串常量无法定、OCR 把 pds_login_result 误读成 penFindIn_result）：FM/d/d 字段 a=data/b=content/c=t/d=ck/e=codeContent/f=qrCodeStatus/g=bizExt；FM/d/a 字段 a=pds_login_result/b=refreshToken + 20 字段（accessToken/userId/...）。真身完整链：q()生成→n()轮询 f()判断→d.e()=Base64(bizExt)→["pds_login_result"]["refreshToken"]→s()存 ali_tk→C0/b.p.I() POST v2/account/token{grant_type:refresh_token}换 access_token→Authorization=token_type+" "+access_token。改码：`_ali_g_to_login` 精确取 pds_login_result.refreshToken 返回 `REF|rt`（删无脑递归 `_ali_walk_token` 调用 + 臆造的 `_ali_token_sane` 512/换行门槛）；`_cas_ali_exchange` 新增 REF| 分支（POST v2/account/token grant_type=refresh_token + refresh_token，落库 access_token=Bearer AT + refresh_token）；`_ali_token` 正则放行空格保留 Bearer 前缀。pan.py 真身零改。63 项单测全绿（第44项真身结构 + REF换token + code兜底；44b P0.57 真身契约；第63/64项改真身结构）。沙箱实调 refresh 端点假 token 返 http_400（端点可达业务拒绝，非 404），真身提取链 `REF|RT_REAL` 正确。Gradle 8.13 BUILD SUCCESSFUL rc=0（21s）；解包 app.imy/pan_shim.pyc 验新码全入包（pds_login_result/refreshToken/REF|/grant_type/refresh_token/Bearer/_ali_g_to_login/未换到 access_token/token_type 全 OK）。交付 `/workspace/交付/知源-阿里扫码真身全套版-debug.apk` md5 `3b0fd132e903a7ae1057ecba20d3ad83`（55,017,604 bytes）。owner=我 · next=真机扫码验跳出+落库+取链 · due=本轮。

- P0.54 阿里扫码 bizExt 真身载体修复 APK（真机截图 1000020120 自描述摘要触发，已施工）：推翻 P0.52/P0.53 两个字段猜测——真机 CONFIRMED 的 data 字段清单坐实无 code、无 g，登录态在 `bizExt`（Base64 JSON，解码前缀逐字 `{"penFindIn_result":`，dex 里 bizExt/accessToken/ali_tk 常量实证）。机制修（S-02 深度递归取代逐字段猜）：新增 `_ali_b64_decode`（Base64 padding/URL_SAFE 容错）与 `_ali_walk_token`（任意层 dict/list/嵌套 JSON 字符串全扫，access 键优先 refresh 兜底，深度上限 6）；`_ali_g_to_login` 改为解 bizExt→深度递归取 token，裸 token 兼容。`_cas_ali_poll` CONFIRMED 三路：① bizExt → `TICKET|<token>` ② code → `TICKET|CODE|...` ③ g → 兜底；全取不到 → 摘要打 `bizExt(decoded)=<解码后结构>`（不再打截断 Base64），真机一次截图定死字段。pan.py 真身零改。62 项单测全绿（第44项重写为 CONFIRMED 带 bizExt+code+g 验 bizExt 优先 + code/g 兜底 + 无字段自描述 + bizExt 无 token 时摘要含 decoded + 取链闭环；第63/64项 g-only mock 仍走兜底）。沙箱实调真端点：generate 真 ck+t、query 11 参数 NEW 态、bizExt 解码链取 `AT_REAL` 正确。Gradle 8.13 BUILD SUCCESSFUL rc=0（10s）；解包 app.imy/pan_shim.pyc 验新码入包（_ali_b64_decode/_ali_walk_token/_ALI_LOGIN_KEYS/_ALI_REFRESH_KEYS/bizExt/penFindIn_result/深度递归 全 OK；bizExt(decoded)= 与 TICKET|AT_BIZ MISS 系运行时拼接/仅测试常量，非漏编）。交付 `/workspace/交付/知源-阿里扫码bizExt版-debug.apk` md5 `c62aa9310288fb6d347f4e2265933423`（55,017,604 bytes）。owner=我 · next=真机扫码验 bizExt 路跳出+落库+取链；若仍失败发「bizExt(decoded)=...」摘要截图定内层字段 · due=本轮。

- P0.53 阿里扫码 code 优先双路兜底 APK（真机截图 1000020118「g=」空触发，已施工交付）：推翻 P0.52「潇洒无换 token 步」误判——回查 PROGRESS:63/70 P0.40 读 code→v2/account/token 换 token 真机验证 OK + dex oauth 三件套实证（authorization_code/grant_type/client_id + v2/account/token + alicloud/callback?code=），P0.52 把 code 路删掉改赌单一 dex 混淆字段 g，真机 g= 空坐实错路。机制修（S-02）：`_cas_ali_poll` CONFIRMED 三路——① `code` 非空 → `TICKET|CODE|<code>`（真机验证路，优先）② g 非空 → Base64→JSON 多候选键名兜底（P0.52 `_ali_g_to_login` 保留）③ 都空 → `ERR|阿里已确认但未取到登录态（data字段: ...）` 输出整个 data 键值自描述，真机一次截图定字段，不再逐字段猜。`_cas_ali_exchange` 恢复 `CODE|` 分支：POST v2/account/token（grant_type=authorization_code + code + c78079... client_id + oplist callback）拿 access_token/refresh_token 落库供取链；保留 P0.52 裸 token/完整凭证/JSON 三形态。恢复 `_ALI_OAUTH_CLIENT`/`_ALI_OAUTH_REDIR` 常量。pan.py 真身零改。62 项单测全绿（第44项重写：CONFIRMED 带 code+g 验 code 优先 + oauth 换 token 落库 + g 兜底 + 自描述 + CODE| 空 ERR；第63/64项 g-only mock 仍走兜底不变）。沙箱实调真端点：generate 拿真 ck+t、query 11 参数 NEW 态、oauth 假 code 返 http_400（端点可达业务拒绝，非 404）。Gradle 8.13 BUILD SUCCESSFUL rc=0（9s）；解包 app.imy/pan_shim.pyc 验 P0.53 新码全入包（CODE|/client_id c78079/alicloud/callback/data字段/阿里已确认但未取到登录态/_ALI_OAUTH_CLIENT/_ali_g_to_login/未换到 token 全 OK）。交付 `/workspace/交付/知源-阿里扫码code优先双路版-debug.apk` md5 `361580ff0a278777e26bf926ab7ea313`（55,017,604 bytes）。真机结果：仍失败（截图 1000020120），自描述摘要坐实 data 无 code/g → 触发 P0.54。

- P0.52 阿里扫码协议重写 APK（用户「1」=按潇洒重写+抓确认态响应，已施工交付）：照 P0.52 取证三处纠正——① generate URL 补全潇洒原文全参数（appName 重复项/appEntrance=web/isMobile=false/lang=zh_CN/returnUrl=/bizParams=，strings.txt:14208）；② query.do POST 补齐 11 参数（t/ck/appName/appEntrance/isMobile/lang/returnUrl/fromSite/bizParams/navlanguage/navPlatform，此前只带 ck+t）；③ 成功态读 `content.data.g`（Base64→JSON→登录态），不再读 code、不再走 auth.aliyundrive.com/v2/account/token 换 token（潇洒根本无此步，是抄错的另一条路）。新增 `_ali_g_to_login`（多候选键名 accessToken/access_token/token/u/ali_tk/refreshToken + 裸 token + 嵌套 data 层 + Base64 padding/URL_SAFE 容错）+ `_cas_ali_exchange` 三形态落库（完整凭证串原样/JSON 取 token/裸 token 包 access_token=，与 _ali_token 取链闭环）。EXPIRED 明确 ERR 终止（治无限空转）。pan.py 真身零改。62 项单测全绿（第44项重写为 11 参数+g Base64 断言、第63项 CONFIRMED 改带 g、新增第64项多候选键名/裸token/嵌套/EXPIRED/取不到如实ERR/exchange三形态）。沙箱实调真端点：generate 全参数接受（拿到真 ck+t+codeContent）、query 11 参数返回 NEW（未扫码预期），协议层通。Gradle 8.13 BUILD SUCCESSFUL rc=0（JDK=/root/.sdkman/candidates/java/current，20s）；解包 app.imy/pan_shim.pyc 递归验 11 参数键名全在（navPlatform/navlanguage/MacIntel/zh-CN/fromSite/bizParams/returnUrl/appEntrance/isMobile OK）+ `_ali_g_to_login`/`_ALI_QUERY_FIXED`/`EXPIRED`/`未取到登录态`/`access_token=` 全 OK（首轮 MISS 是 dict 键存在 marshal tuple 常量里、walk 只收 str 所致，递归 tuple 后全绿，非漏编）。交付 `/workspace/交付/知源-阿里扫码协议重写版-debug.apk` md5 `eb92316637ee92dc132228b7acebbf47`（55,017,604 bytes）。边界：g 真实键名需真机确认态验证，取不到弹窗给 g 原文摘要供抓包，不编造。
  - 旧：P0.52 阿里扫码协议抄错取证（查类，未改码）：潇洒 spider.jar!classes.dex 反编译（androguard `str(ins)` 取值法，绕开坏掉的 get_string API）拿到阿里扫码真身链路——`merge/FM/o/y.q()`(generate) 存 `{url:data.a(), token:data.d()}`；`y.n()`(poll) 取 token→Map→POST query.do→`FM/d/d.g(resp).b().c()`→`f()`=="CONFIRMED"&&`g()`非空→`s("ali", e())`；`FM/d/d.e()`=Base64.decode(g)→Gson→`FM/d/a.a().b()`=字段 u=登录态；`FM/d/d.d()`=轮询 11 参数表。我方 `_cas_ali_begin/_cas_ali_poll` 只带 ck+t、读 `qrCodeStatus`+`code`——登录态字段读错是「确认后拿不到登录态」根因。机制教训（比照 P0.40）：**字符串实证 ≠ 协议结构实证**；P0.40 只验了 qrCodeStatus/code/CONFIRMED 字符串存在就断言"与我方一致"，没验读取结构与参数表，导致假绿延续到 P0.51。沙箱实测佐证：有效 ck 未扫码→qrCodeStatus=NEW，无效 ck→EXPIRED（我方把 EXPIRED 当普通 WAIT 空转 3 分钟，次生问题）。dex 里 `CONFIRMED` 前的 `\t` 是长度字节 0x09 非真值空白，排除该假设。

- P0.51 阿里扫码轮询网络抖动容错 — 交付 `/workspace/交付/知源-阿里扫码轮询容错版-debug.apk`，md5 `d7ad1ed4927628c2f0f7009cde2d5274`（55,017,604 bytes）。根因：真机截图「阿里轮询请求失败: URLError: <urlopen error [Errno 103] Software caused connection abort>」是普通网络中断，`_cas_ali_poll`/通用 CAS poll 把它折叠成 ERR → UI 当终止信号判「授权失败」，而其余 4 平台（百度/迅雷/光鸭/天翼）同类一律 WAIT。机制级修复：两处网络失败/非 JSON 改 WAIT 继续轮，靠 pollMax 超时兜底；参数错 ck 空仍 ERR。潇洒 dex 取证：generate.do/query.do 端点与我方逐字一致，协议没抄错，问题在我方容错。61 项单测全绿（新增第 61 项网络抖动→WAIT 判据），Gradle 8.13 rc=0，解包验 pyc 三条 WAIT 文案全在。

## 已完成（近期）
- P0.50 123 App 内二维码 — 交付 `/workspace/交付/知源-123云盘App内扫码版-debug.apk`，md5 `0001d472bfd84535949ffedd62857490`（55,017,604 bytes）。改动：pan_shim.py 新增 cmd_123_qr（POST /start 禁跟随→302 拿 123 官方 auth URL+state，web 模式）+ cmd_cas_begin 加 123 分支；CloudLoginSheet 123 扫码 tab 从「复制授权链接」换成 app 内 ZXing 二维码（复用 qrBmp/startCas）+ 刷新 + 粘贴 Open Token JSON 兜底，123 跳过票据轮询；清理 clipboard/AnnotatedString 残留。60 项单测全绿，Gradle 8.13 BUILD SUCCESSFUL rc=0，解包验 pyc（cmd_123_qr 在 co_names + auth URL/start 端点常量）+ dex 入包。真身取证：视频 1000020098.mp4 解码二维码=yun.123pan.com/auth?...state=<uuid>，/start 302 同格式复现（沙箱实调 cmd_123_qr 拿到真 URL）。
  - 关键教训：P0.49 判错——把摸鱼儿的「App 内直接扫码」误做成「复制链接去浏览器+粘贴」，且 P0.49 链接带 server_use=true（callback 页不吐 token 给用户，token 推给主程序本地服务），用户根本拿不到 JSON。P0.50 改 web 模式 + app 内出码 + 粘贴兜底。
  - 真机反馈（用户「二维码出了，123不能跳转相册，扫不了码，验不了后面的，我用账密试了可以」）：二维码已正常显示（app 内出码生效）；但 123 App 无法从相册识别二维码 → 扫码路真机走不通，后端 Open Token 环节无法验证。账密路真机可用。判定：扫码路到此为止不再推进（手机侧无 TVBox 本地 push 通道 + 123 App 相册码识别受限），123 登录以账密为准。
  - 边界（如实）：litepan 只有 popup-status/{state} 吐 confirmed 不吐 token；server_use 推 token 给主程序本地服务（摸鱼儿 TVBox 靠 127.0.0.1:9978 csp_Push 接收），手机 App 无此本地推送通道，故全自动扫码落库在此架构下做不到（除非内嵌 WebView 抓 callback，属用户反对的"自创"，未采用）。

## 已完成（近期）
- P0.49 123 云盘扫码登录（Open Token 导入）APK 编译交付（用户「开工」+ 资料库摸鱼儿包取证触发）：先纠「123 无官方扫码」旧结论——摸鱼儿走 123 官方 OAuth 经 litepan 中转，dex 铁证 oauth_url + quick-start 链接(302 真跳 yun.123pan.com/auth 带二维码) + 复制/粘贴 Open Token JSON + 取链 download_info Bearer。资料库「摸鱼儿.zip」与本地 spider.jar md5 一致(53b51f8c…)。改动：pan_shim.py 新增 cmd_123_open_token（JSON/裸token/Bearer前缀三形态 → token_type 非Bearer拒绝 → user/info Bearer 探活 → 落库裸token → 复用 _123_my_dlink）；CasAuth.import123OpenToken 门面；CloudLoginSheet 123 扫码 tab 换成「复制授权链接 + 粘贴 Open Token JSON + 导入并登录 + 改用账密」四件套，替掉空白提示。token 交回方式是**手动复制粘贴**（非 WebView 自动抓回调，dex 文案坐实）。59 项单测全绿（新增第59项三形态+拒绝+探活失败+空输入不落库）。Gradle 8.13 assembleDebug --offline BUILD SUCCESSFUL（rc=0，1m50s；中途误用 sdkman 9.3.0 报 org/gradle/util/VersionNumber 缺类，换 /opt/gradle813 解决）。四重入包实证：dex classes3 含 do123OpenToken/import123OpenToken/oauth.litepan.top 链接、app.imy 解出 pan_shim.pyc co_names 含 cmd_123_open_token + 常量含 user/info 端点与错误文案。交付 md5 6926a6ec752e73adad8d2eb9c571f5ac（54376113 bytes）。owner=我 · next=真机验扫码授权+粘贴导入+取链 · due=本轮

## 123 扫码真相（P0.48，截图取证 S-07）
用户截图 1000020072「请使用浏览器扫描二维码」+「手动输入」，1000020071「请输入123云盘账号密码」。用 cv2 解码二维码 = `http://192.168.0.104:9978/proxy?do=push&operate=web` —— 潇洒**内网推送页**，不是 123 官方 OAuth。dex 全域搜无 123 qrcode/login 官方端点（沙箱实测 /b/api/login/qrcode 等 4 个候选全 404）。结论：潇洒「扫码」= 浏览器扫内网推送页→网页输账号密码推送，本质与账密同一真身。我方只接账密（b/m.j），扫码 tab 对 123 显示引导去账密，不展示无效二维码。

## 已完成（近期）
- P0.48 123 云盘账密登录：用户「光鸭好了，看123」触发。照潇洒 dex `b/m.j`（helpers_dump cloud123 + sign_in 端点）实现 `cmd_123_login`：POST `login.123pan.com/api/user/sign_in`（body passport/password/remember，headers referer/origin=www.123pan.com、platform=open_platform、UA=Dart/2.19(dart:io)、app-version=3）→ message=success 取 data.token → `Authorization: Bearer <token>` GET `open-api.123pan.com/api/v1/user/info` 探活 message=ok → 落库裸 token 供 `_123_my_dlink` 取链闭环。UI：CloudLoginSheet 123 账密输入框（复用 tyAccount/tyPassword）+ CasAuth.login123 门面；扫码 tab 对 123 显示引导（无官方扫码）。pan.py 真身零改。58 项单测全绿（新增 sign_in headers/body+Bearer 探活+落库裸 token+失败不落库判据）；沙箱实调假号业务错「账号不存在」。
- 交付：`/workspace/交付/知源-123云盘账密登录版-debug.apk`，md5 `af99cfc0d810823a8b9e227c40a8a0e0`（53M）。Gradle BUILD SUCCESSFUL（rc=0，35s）；解包 pyc 含 sign_in/open_platform/Dart UA/user/info/cmd_123_login 全指纹，dex 含 do123Login 门面。

## 光鸭探活 401 根因（P0.47，S-02 机制级）
真机 1000020069：扫码授权成功、token 拿到，但 `/v1/user/me` 探活 401。逐指令复核潇洒 dex：`d/y`(Ga) 数据类 a=token_type、b=access_token、c=refresh_token（`toString` 实证 `tokenType='`+a / `accessToken='`+b），`a()` = 字段 a + 空格 + 字段 b = `token_type access_token`；`b/G.t` 探活 `Authorization: y.a()` 用拼接串。我方 P0.46 poll 只返回裸 `access_token`、丢 token_type → 探活/取链 401。修：`_cas_guangya_poll` 取响应 `token_type`（缺省 Bearer）拼入 TICKET = `token_type access_token`，exchange 探活与落库、取链全用拼接串。教训：竞品从 token 响应取的每个字段都要对齐，别只取 access_token。pan.py 真身零改。
- 交付：`/workspace/交付/知源-光鸭token_type修复版-debug.apk`，md5 `5b3085acc5080eb08f89aa18de34db51`（53M）。Gradle BUILD SUCCESSFUL（rc=0，11s）；解包 marshal 常量含 `TICKET|%s`/`' '`/`Bearer`/`token_type` 拼接逻辑。

## 光鸭扫码（P0.46，照潇洒 device flow）
- 用户点明「潇洒是扫码登」+ 截图确认：光鸭扫码弹窗 = OAuth 2.0 device flow（同迅雷），**不是**手贴 Cookie。此前光鸭只有取链 `_guangya_my_dlink`（需 Authorization），无登录通道。
- 潇洒 dex 逐指令取证（`/tmp/xiaosa_dex_strings.txt` + androguard dump）：
  - `m/G.buildGuangyaQrInfo`：POST `account.guangyapan.com/v1/auth/device/code`，JSON body `client_id=aMe-8VSlkrbQXpUR`、`scope=user`，UA Chrome151，取 `verification_uri_complete`(二维码) + `device_code`(token)。
  - `m/G.handleGuangya`：POST `/v1/auth/token`，JSON body `client_id`+`device_code`+`grant_type=urn:ietf:params:oauth:grant-type:device_code`，取 `access_token`。
  - `b/G.t(String)`: `Authorization: <access_token>`（**无 Bearer 前缀**）GET `/v1/user/me` 探活取 `sub`/`name`，落 `guangya.txt`（我方 `.guangya_cookie`）。
- 沙箱实调 device/code：真 device_code + verification_uri_complete 到手，expires_in=120/interval=2，参数被服务端接受。
- 实现：`pan_shim.py` 新增 `_cas_guangya_begin/poll/exchange` 三函数 + `cmd_cas_*` 三路由；`_qr_http` 加 str/bytes body 直发（JSON body 必需，dict 仍走 form）；`CloudLoginSheet.kt hasCasLogin` 加 `guangya`（默认 tab=0 扫码）。pan.py 真身零改。
- 57 项单测全绿（新增光鸭判据：client_id/scope JSON + device_code→access_token + user/me 探活 Authorization 无前缀 + 落库取链闭环 + 探活失败不落库）；5 种错误态边界验证全区分。
- 交付：`/workspace/交付/知源-光鸭扫码登录版-debug.apk`，md5 `6ac2a5e6ea462b3a11167093ea2b61b5`（53M）。Gradle BUILD SUCCESSFUL（rc=0，23s）；解包 pyc 含 `aMe-8VSlkrbQXpUR`/`auth/device/code`/`auth/token`/grant-type/`user/me`/`_cas_guangya_begin` 全指纹。

## 根因纠正（S-02 机制级，P0.43）
P0.41 天翼账密用「内嵌 WebView 手动登录 → 提取 Cookie → sessionKey」是**自创错路**，真机白屏且读不到 sessionKey（用户截图 1000020058）。用户录屏坐实潇洒天翼账密真相 = **账号密码框 + RSA 直登**（helpers_dump.txt b() 2597-2770）：udb_login.jsp→location.href→+pageKey=normal 取 lt/paramId/returnUrl/RSA_KEY/captchaToken → 纯 Python RSA-PKCS1 加密账号密码（{RSA} 前缀，潇洒 merge/m/c.a）→ POST loginSubmit.do（header lt+Referer）→ result:0+toUrl → GET toUrl 拿 Cookie → n() Cookie→getUserBriefInfo→sessionKey → e() MD5 签名换 accessToken（与我方 _ty_sign_qr 完全一致）→ 落库。已照此改：pan_shim.cmd_tianyi_login + _ty_rsa_pkcs1；CloudLoginSheet 天翼 tab=1 改账号密码输入框；CasAuth.login 门面。真身 pan.py 零改。教训：竞品有明确 UI/协议实现时，先逐帧看视频+逐指令抄 dump，不要自造路径。

## 在途
（空）真机 P0.41 报「天翼不行」+ 用户录屏确认潇洒有扫码+账密两条路 → 沙箱重测推翻「appConf 22001 无解」旧结论：潇洒 k()Z（helpers_dump:2166-2281）appConf.do 必带 lt+reqId header、Referer=loginUrl 跳转URL，实测返回 result:0+paramId+新reqId，getUUID 拿到二维码 URL；二维码内容潇洒 j()=decode(encodeuuid)=qrClinentLogin.do URL（旧用 encryuuid hex 是假码，真机扫不出第二根因）；poll 用小写 reqid header+全参数（uuid/encryuuid），未扫码 status:-106=WAIT，确认后 GET redirectUrl 拿 Cookie→getUserBriefInfo→sessionKey；exchange 带 Cookie 签名换 token 落库 accessToken+cookie。54 项单测全绿（第45项重写为新链路判据）。owner=我 · next=编译→解包验入包→交付真机 · due=本轮

## 已完成（近期）
- P0.45 天翼扫码 302 Cookie 链修复 APK（真机截图 1000020065 触发）：P0.44 修好数字 0 判据后不再 WAIT，但报「未拿到登录 Cookie」。根因：`_qr_http` 用 `urlopen` 自动跟随 302，丢掉中间跳的 Set-Cookie（沙箱本地 server 实证：/redirect 302 带 LOGIN_TICKET → /final 200 带 OTHER，urlopen 只拿到 OTHER）；天翼 callbackUnify.action 302 跳最终页时登录 Cookie 恰在中间跳。修法：新增 `_qr_http_cookie_chain`（禁自动重定向的 opener，逐跳收集合并 Set-Cookie，后续跳带已收 Cookie），poll 改用它。单测新增 302 链判据（新函数收齐两跳 / 旧 urlopen 必丢双向断言），56 项全绿；边界实测多跳 302 与单跳 200 都收齐。Gradle BUILD SUCCESSFUL（rc=0，12s）；入包实证 dex/pyc 含 _qr_http_cookie_chain + _st_raw + 全链路。交付 md5 1f83fcc6aa6b85f684241d60d51fe762。owner=我 · next=真机验扫码确认后自动跳出+取链 · due=本轮
- P0.44 天翼扫码「登录成功但不跳转」根因修复 APK（真机截图 1000020062/0063 触发）：根因 `_cas_tianyi_poll` 用 `st = str(j.get('status') or '')` 判 `== '0'`，服务端 status 是 JSON **数字 0**，`0 or ''` 吞成空串 → 判据永不成立 → 官方登录成功但 app 一直 WAIT（潇洒 dump[063] `getInt` 证实数字态）。上一轮只把 mock 改成字符串 `"0"` 掩盖真身 bug，本轮机制级修：显式判 None 不用 `or ''`，数字 0/字符串 `'0'` 都归一。判模式：孤例（阿里 CONFIRMED/百度 v/迅雷 access_token 均非数字状态码，不受影响）。修复 pan_shim.py:1363-1369；单测 test_dl_engine.py:974-985 用 json.dumps 覆盖数字 0 与字符串 '0' 双形态；反向验证旧写法 `old(0)=''` vs 新写法 `new(0)='0'` 通过。55 项全绿；Gradle BUILD SUCCESSFUL（rc=0，12s）；入包实证 dex 含 doTianyiLogin、app.imy/pan_shim.pyc 含 `_st_raw`/qrcodeLoginState.do/redirectUrl 全链路。交付 md5 f0f5a0a44d0c74f0b4699bc29beb47aa。真机待验：扫码确认后自动跳出二维码页 + 取链下载。
- P0.43 天翼账密 RSA 登录 APK 编译交付（用户批评「别自己搞一套，照潇洒步骤走」触发）：照 helpers_dump.txt b()2597-2770/n()/e() 逐指令——udb_login.jsp→location.href→+pageKey=normal 取 lt/paramId/RSA_KEY/captchaToken→纯 Python RSA-PKCS1 加密账号密码(_ty_rsa_pkcs1，{RSA}前缀)→POST loginSubmit.do(header lt+Referer)→result:0+toUrl→GET toUrl 拿 Cookie→getUserBriefInfo→sessionKey→MD5 签名换 accessToken→落库取链闭环。UI 天翼 tab=1 从 WebView 改成账号+密码输入框（doTianyiLogin），CasAuth.login 门面。55 项单测全绿（新增第53项账密 RSA 全链判据）。沙箱实调前置链真参数全拿到（lt/paramId/RSA_KEY 216字符/captcha），loginSubmit.do 假号返回业务码 -149「用户名不合法」（证明 RSA 密文+参数+lt header 被服务端接受，非接口层拒绝）。Gradle 8.13 BUILD SUCCESSFUL（BUILD_RC=0，37s）；入包实证 dex 含 doTianyiLogin、app.imy/pan_shim.pyc 含 loginSubmit.do/RSA_KEY/_ty_rsa_pkcs1/cmd_tianyi_login/pageKey=normal/{RSA}/getAccessTokenBySsKey.action。交付 md5 b046494e7dac31782f958e038ffd221a。真机待验：账号密码输入框出现+真实账号登录成功+取链下载。
- P0.42 天翼扫码根治 APK 编译交付：Gradle 8.13 assembleDebug --offline BUILD SUCCESSFUL（BUILD_RC=0，22s）；54 项单测全绿（第45项重写为 appConf 带 lt/reqId + 二维码 decode(encodeuuid) + poll 小写 reqid + Cookie 换 token 落库闭环）；入包实证 pyc 含 _ty_login_url_final/encodeuuid/reqid/getAccessTokenBySsKey.action（accessToken=%s 常量在，marshal 拆分为独立常量故整串搜不到属正常）。交付 md5 8ce35bb37d4073feb67975ed0ef12718
- P0.42 天翼扫码 22001 根因坐实（推翻旧结论）：旧判「appConf 被天翼来源校验挡死，纯 HTTP 过不了」是**假阴性**——潇洒 k()Z（helpers_dump.txt:2166-2281）逐指令：loginUrl.action 跟随 302 → 最终 URL 提取 lt/reqId → appConf.do POST **带 `lt`+`reqId` header、Referer=最终URL** → 得 paramId/新reqId → getUUID.do **带新reqId** → encryuuid/uuid/encodeuuid。沙箱纯 header 无会话实测：appConf `result:0`+paramId、getUUID `result:0`+qrClinentLogin.do URL，全通。二维码内容潇洒 j()（2868-2870）=decode(encodeuuid)=URL；我方旧用 encryuuid（hex）是假二维码（真机扫不出的第二根因）。poll 按潇洒 u()（2429-2530）带小写 `reqid` header+uuid/encryuuid/paramId 全参数，未扫码 status:-106 如实 WAIT。机制教训：判「接口无解」前必须对齐竞品真实 header/参数，不能只试常规头组合就下死结论
- P0.41 天翼 WebView 登录根治（用户「同意」后施工，编译交付）：照潇洒 n()/e() 逐指令——天翼 tab 默认落账密 WebView（defaultTabOf），提取登录态时 Cookie 经 cmd_tianyi_token_from_cookie → getUserBriefInfo.action 拿 sessionKey → getAccessTokenBySsKey.action（签名复用 _ty_sign_qr，header 带 Cookie，潇洒 e()[011]）拿 accessToken → 落库 `accessToken=<at>; <cookie>`；换取失败如实 ERR 不落半成品凭证（拒绝假绿）。pan.py 真身零改。54 项单测全绿（新增全链路 1 项）；Gradle 8.13 BUILD SUCCESSFUL（BUILD_RC=0）；入包实证 dex 含 defaultTabOf/tokenFromCookie/cmd_tianyi_token_from_cookie、pyc 含 getUserBriefInfo.action + getAccessTokenBySsKey.action。交付 md5 9c49ac4b4059b2020da14b81c83a06fc
- P0.41 天翼扫码根治（真机实测 P0.40 失败触发，已施工编译中）：真机截图确认阿里扫码 OK，天翼报「二维码生成失败：appConf 缺 paramId」。沙箱穷尽——appConf.do 沙箱/真机均稳定 22001「非正确来源」（6 组头/5 组参数/带 cookie/完整导航链拿 lt 后带参均被拒），纯 HTTP 过不了。**查证决断点**：helpers_dump.txt 逐指令还原潇洒天翼登录真相——它主推账密 loginSubmit.do，paramId 取自登录页 JS 非 appConf（我方 bug 源）；登录后 Cookie→getUserBriefInfo→sessionKey→getAccessTokenBySsKey→accessToken（签名与我方 _ty_sign_qr 完全一致）。**施工（用户「同意」）**：天翼 tab 默认落账密 WebView（defaultTabOf），提取登录态时 Cookie 经 cmd_tianyi_token_from_cookie 换新 accessToken 落库（header 带 Cookie，潇洒 e()[011]）；54 项单测全绿（新增 1 项全链路）。owner=我 · next=编译 APK→交付→真机验 WebView 登录+取链 · due=本轮
- 机制教训（S-02）：P0.40 天翼扫码是个「dex 端点齐、字符串实证全」却**端到端没跑通**的假绿——53 项单测 mock 了 happy path，但没有一项真调 appConf.do。以后凡涉第三方登录端点，必须加一条沙箱实调判据（能通/明确 22001 类拒因），不能只验字段名与签名 golden。
- P0.41 查证决定（`潇洒咋登录的` → helpers_dump.txt 逐指令）：潇洒天翼主推**账密登录** `loginSubmit.do`，非扫码——`m.cloud.189.cn/udb/udb_login.jsp` 正则提取 `lt`/`paramId`/`returnUrl`/`RSA_KEY`（paramId 来自登录页 JS，**不是 appConf.do**！我方差取处即 bug 源）；RSA 公钥加密账号密码（`merge/m/c.a`）POST loginSubmit.do → 响应 `"result":0` + `toUrl` → GET toUrl 拿 Cookie → `n()`：Cookie 调 `getUserBriefInfo.action` 得 `sessionKey/nickname/userAccount` → `e()` 用 sessionKey 调 `getAccessTokenBySsKey.action`（签名 `AppKey=600100422&Timestamp=<ms>&sessionKey=<sk>` MD5，与我方 `_ty_sign_qr` 完全一致）得 `accessToken/expiresIn` → 落库 `cloud189.txt`={Cookie,sessionKey,accessToken,...} + 账号密码（供刷新）。出处 helpers_dump.txt:2597-2764(b账密)/2282-2368(n落库)/2102-2153(e换token)/2172-2279(k取参)。**解开死结**：accessToken 不依赖 appConf/扫码，只要登录 Cookie 就能经 getUserBriefInfo→sessionKey→getAccessTokenBySsKey 换到——故 WebView 登录（拿 Cookie）+补这一步换取=完整可用登录态，非假绿。沙箱实测 getUserBriefInfo 未登录返回 `{}`（与潇洒 n() 判空一致），登录后路径待真机。

## 已完成（近期）
- P0.40 APK 编译交付：Gradle 8.13 assembleDebug --offline BUILD SUCCESSFUL（BUILD_RC=0，1m23s）；四重入包实证——dex 含 hasCasLogin 白名单 + baidu/quark/tianyi/xunlei 常量、Chaquopy app.imy 内 pan_shim.pyc 含 qrcode/generate.do + qrcodeLoginState.do + getAccessTokenBySsKey + v2/account/token 四个扫码接口、53 项单测全绿。交付包 md5 f4768525044b57a8227064cef1a6a9af
- P0.40 扫码链路静态取证（沙箱穷尽，真机前置）：潇洒 spider.jar!classes.dex 字节级坐实 qrCodeStatus/code/status/CONFIRMED/sessionKey/redirectUrl 字段 + getAccessTokenBySsKey.action?sessionKey= 端点，与我方 _cas_ali_poll/_cas_tianyi_poll 取值一致（非臆测）；三层链路全通——UI hasCasLogin 含 ali/tianyi 且 tab 默认 0、CasAuth.begin/poll/exchange 透明透传、pan_shim cmd_cas_* 三函数均含 ali/tianyi 分支。上一轮真机「暂无支持」已由白名单修复，本轮无新断点
- P0.40 阿里/天翼扫码落地（沙箱跑通，真身零改）：照搬潇洒 spider.jar!classes.dex——阿里 generate.do/query.do 端点沙箱实测可用（codeContent+ck+t，qrCodeStatus=NEW/CONFIRMED），auth.aliyundrive.com/v2/account/token 用 dex 实证 oplist client_id 换 token 落库；天翼 appConf/getUUID/qrcodeLoginState/getAccessTokenBySsKey 全 dex 字符串实证，签名 = 我方 _tianyi_sign 同款 MD5 无盐（两 golden 45dc915b/2e05847a 验过）。纠错上一轮报告：oplist client_id c78079b7 是阿里非天翼。新增 2 项单测（阿里 generate/query 三态+code 换 token+取链闭环、天翼签名 golden+二维码构造+sessionKey 换 token+取链闭环），53 项全过
- 520pro 三笔全推送（远端 main=a29e83d）：`50fac1f`（非 git 双源定位+3 处正门失配）→ `b1db724`（容器根 cwd=/workspace 补级根治看不了进度）→ `e0d1ce1`（space-hub 正门 bug 修复）+ `a29e83d`（核销回执）。pre-push 三闸全过；TLS 反复 -110，用 `git -c http.version=HTTP/1.1` 推成功
- 进度锚容器根补级根治（b1db724）：修「看不了进度」二次串仓——用户对话 cwd 恒为 /workspace（容器根），上一笔只补 cwd-env/command-env 漏此场景，仍回退 last_repo=520pro 注入错位「推送两笔」。_resolve_root 增一级：容器根扫一级子目录中「非 git + ENV_ID + PROGRESS.md」工作区（netdisk-app 型），唯一命中才定位、git 子仓跳过、多命中打歧义不臆测。5 项新判据 + /workspace 端到端注入实证全绿
- archive 正门 bug 根治（e0d1ce1）——纠正上一轮「服务端枚举整体故障」误判：真根因是诊断时裸调脚本没走 resolve_space 致 SPACE=None（正门走命令行入口自动解析，服务端正常）。两处真 bug：① 迁 library 新正门后取 `data.node_id`，实际字段是 `data.nodeBlockId` → node_id 恒空 → 回读必失败 → 回执写不出 → 欠账永远核销不了；② 回读只用 _kids 枚举（有传播延迟），改 node-info parentId 强凭据优先、枚举兜底。修复后正门一次成功，D-b1db724-F02 机器核销
- P0.38 百度 App 直链双 sha1 算法层（node golden 对齐，真身 pan.py 零改）
- DoH 5 家失败轮换（12 项测试全过）
- P0.39 天翼取链（MD5 签名对齐）+ 阿里分享链取链 + 139 改名「移动云盘」
- 三份取证报告归档云端（百度复盘 159 条 / 潇洒盘点 89 条 / 阿里天翼 40 条）
- test_dl_engine.py 51 项全过、lane_guard / self_check 绿、pyc 入包已验（防 UP-TO-DATE 假绿）

## 诚实边界
- 天翼/阿里真取链需真登录 token，沙箱无凭证只验算法层；缺 token 明确 AUTH，不臆造直链
- catvod 框架/搜片/IPTV/爬虫属另一架构，盘点报告给了不可搬证据

## P0.63 云盘 D 版图标落地（2026-11-27）
- 用户否 A/B/C 三版后定 D 版（风格② 渐变白线底 + 名字入图标 + 登录态绿红）。
- 新建 `ui/CloudPlatformTile.kt`：品牌渐变底 + Canvas 白色线性图形 + 平台名入块 + 块下登录态（已登录绿点绿字/未登录红点红字/未接入灰）；纯 Canvas 无新依赖；外层 reorderDrag 拖动零重组机制原样保留。
- `MainActivity.kt` 云盘宫格 84→96dp 替换为此组件；更多网盘格 showStatus=false 只显示"—"。
- 编译两坑：① 全局 gradle 9.3.0 缺 `org.gradle.util.VersionNumber` → 改用 `/opt/gradle813/gradle-8.13/bin/gradle`；② 删 clickable 时误删 `Text` import → 补 `androidx.compose.material3.Text`。最终 BUILD_RC=0。
- 交付：`知源-云盘D版图标登录态绿红-debug.apk`，md5 `2f0aa790f252cb9a2ccbdfe7c3c09bd3`。待真机确认后按 gate 转正。

## P0.64 云盘图标全局统一中台口径（2026-11-27）
- 用户真机确认 D 版「可以了」后提新优化：图标大小不一致，以中台为参照全局统一。
- 探查：中台/工坊/权益/宝藏全卡片 84dp、图标块约 32dp、columns4/cellDp84/spacedBy10；唯云盘 D 版卡片 96dp、块 64dp。
- 改：云盘卡片 96→84dp、图标块 64→46dp、Canvas 30→22dp、名字 10→8sp；MainActivity.kt 云盘宫格 height/cellDp 96→84、＋占位 96→84；保留名字入块+绿红登录态+reorderDrag 拖动。
- 交付：`知源-云盘图标统一中台尺寸版-debug.apk`，md5 `fd5800557e800abbe9efe1489926e20d`。待真机确认。

## P0.64 列目录 guest 401 共性根治（2026-11-27，S-02 机制级）
- 用户真机：阿里/迅雷/光鸭/天翼/123 登录成功但列目录 401 `require login [guest]`，判定共性、要源头解决、不要一家家修。
- 探查根因：这 8 家只有取链实现、从不列自己网盘目录；`cmd_pan_list` 硬编码 baidu/xunlei/quark 三分支，其余静默 fallback 夸克协议（pan.py:194 `or PAN_PLATFORMS['quark']`）→ 拿别家 token 打夸克域名 → guest 401。`cmd_verify_login` 还谎报"已保存并验证有效"。取链层有 DL_SPECS 注册表，列目录层没有——架构不对称是源头。
- 机制级修复（pan_shim.py，pan.py 真身零改）：① 建 `LIST_SPECS` 列目录能力表（对齐 DL_SPECS），`cmd_pan_list`/`cmd_verify_login` 统一查表分发；② 未注册平台 fail-closed 明确报"未注册列目录能力"，禁止静默串夸克；③ verify 不再按 _EXTRA_PLATS 假绿，无能力只认"凭证已落库、未验证"；④ 首批注册 4 家公开列目录真身：ali(/adrive/v3/file/list)、123(/b/api/file/list)、tianyi(/api/open/file/listFiles)、115(webapi.115.com/files)，复用已有凭证解析，沙箱无真凭证未端到端验证，失败明确 AUTH/ERR 不假绿；⑤ 光雅/蓝奏/139 无公开列目录契约保持未注册，fail-closed 提示。
- 自检：test_dl_engine.py 65 项全过（新增 fail-closed 不发网络请求/注册走 lister/verify 不谎报 3 项回归）；py_compile OK。待编译。
- 编译：`BUILD_RC=0`（Gradle 8.13），APK 20:12 新生成。交付：`知源-列目录guest401共性根治版-debug.apk`，md5 `35d30339f2ae6b62a10ba3e26d0a264b`。待真机确认阿里/123/天翼/115能否列目录、其余fail-closed提示是否清晰；确认后按 gate 转正。

## P0.65 列目录真身契约修正（2026-11-27，真机 401/404/400 反馈）
- 用户真机：D版机制骨架生效（报错已定位具体平台、不再串夸克 guest 401），但 ali 401/123 404/tianyi 400——机制对了、实现错了。
- 根因：上一版拿 web 端协议套开放平台 token。①阿里 token 打 api.aliyundrive.com/adrive/v3 且 drive_id 硬编码 root（真值须 getDriveInfo 取 default_drive_id）；②123 开放平台 token 打 www.123pan.com web 域名（应 open-api.123pan.com/api/v2/file/list + Platform:open_platform）；③天翼参数 parentId/limit/offset 全错（应 folderId/pageSize/pageNum，返回 fileListAO.folderList+fileList）。
- 取证：AList aliyundrive_open/driver.go+util.go、123_open（go-123pan SDK）、189/util.go、139/util.go 真身源码，2026-11-27 联网抓；三家改开放平台真身，115 保持 webapi Cookie（用户未报失败）；139/光雅/蓝奏/蓝奏优享无凭证通道保持 fail-closed。
- 回归：test_dl_engine.py 66 项全过（新增 P0.65 三家契约回归：阿里取真实drive_id/123开放平台v2/天翼folderId分页）；py_compile OK。沙箱无真凭证，端到端仍待真机验证。
- 编译 BUILD_RC=0（Gradle 8.13），APK 20:23 新生成。交付：知源-列目录三家真身契约修正版-debug.apk，md5 `6b9bb167d01bd735edeb9768c3fbf332`。待真机验 ali/123/天翼三家能否列目录，确认后按 gate 转正。

## P0.66 列目录取证版（2026-11-27，真机 ali/123 空、天翼 400、迅雷 401）
- 用户真机三家真身契约版：ali/123「目录为空」、tianyi http_400、xunlei http_401、guangya 正确 fail-closed。机制骨架对，但沙箱无真凭证、照公开源码猜契约连续两版失败——方法错误。
- 根因（代码证据）：`_list_http_json:2274` 与 `_xunlei_my_list:323` 调 `http_get` 未传 `err_body=True`，HTTP 400/401 服务端原始 message 被丢弃（只留 `http_400`），真机看不到服务端说了啥；ali/123 HTTP 成功但解析字段没对上，原始 body 也没留。
- 取证版改动：① `_list_http_json` 加 `err_body=True,return_status=True`，错误返回 `HTTP <code>: <服务端原文>`；② xunlei 同样带原文；③ ali/123/tianyi 空结果返回 `DIAG|...原始响应=<body前300>`；④ `NetDiskAdapter.list` 把 `DIAG|` 显示为「【抓包】...」让真机可见。
- 目的：真机进失败网盘截图即可看到服务端原始返回，据此一次定位精确修，不再盲猜。
- 编译 BUILD_RC=0（Gradle 8.13），APK 新生成。交付：知源-列目录抓包取证版-debug.apk，md5 `1cb1730303bf0c01af376db94e759871`。待真机进失败网盘截图回传服务端原文，据此精确修。

## P0.67 真机原文定位精确修（2026-11-27，抓包取证版回传）
- 真机原文分层（不再盲猜）：①阿里/123「目录为空」实为 AUTH| 业务失败被 Kotlin 吞（NetDiskAdapter.list 只认 ERR|/DIAG|）——取证链路最后断点；②天翼 400 `check ip error curlip≠cookiesip`=session 绑登录 IP，代码无解；③迅雷 401 `invalid auth header`=裸 token 缺 Bearer；④guangya 正确 fail-closed。
- 分层判定（子代理凭证链探查）：阿里/123=契约可修(A)；迅雷=B 存疑(凭证混塞 x_token)；天翼=C 服务端风控不可修；115=A 未报失败。
- 改动：①NetDiskAdapter.list 补 `AUTH|` 显示（不再吞成空目录，真业务错误可见）；②阿里 getDriveInfo 对齐 AList POST 无 body（空 dict 不序列化成 "{}"）；③迅雷 Authorization 补 Bearer 前缀（对齐 OAuth 网关）。阿里/123 端点契约经 AList aliyundrive_open/driver.go+go-123pan SDK 复核无误。
- 回归：test_dl_engine.py 67 项全过（新增 P0.67 两项：getDriveInfo 无 body/迅雷 Bearer）；py_compile OK。天翼 IP 绑定需真机重绑登录（换网后 session 失效）才能列目录，代码层不动。

## P0.68 官方/业内真身取证纠正（2026-11-27，用户「去业内和官方看，别自己猜」）
- 取证：AList 仓库已迁 AlistGo/alist（旧 alist-org 路径部分404，是前几版误源之一）。抓官方真身源码：
  - 阿里 web 版 drivers/aliyundrive/driver.go:54 `POST api.alipan.com/v2/user/get` 取 user_id；util.go:95 `Authorization:"Bearer\t"+token`；util.go:161 `POST api.alipan.com/v2/file/list` body{drive_id,parent_file_id,limit,marker}；driver.go:58/71 drive_id=SHA256(user_id)。
  - 123 SDK go-123pan/client.go:25 DefaultBaseURL=open-api.123pan.com；Platform=open_platform；Authorization=Bearer；file.go List GET /api/v2/file/list（当前实现已一致，未改）。
  - 迅雷 thunder/types.go:63 Token()=TokenType+" "+access_token；driver.go:510-512 Request 双头 Authorization+X-Captcha-Token。
  - 天翼 189/util.go getFiles folderId/pageSize/pageNum；InvalidSessionKey→newLogin() 重登（服务端 session 绑 IP，真机 curlip≠cookiesip 属换网后 cookie 失效，代码层需重登，非契约）。
- 根因（此前几版盲猜）：App 存的是**web token**（auth.aliyundrive.com/v2/account/token 换的），却是拿开放平台域名 open.aliyundrive.com + /adrive/v1.0/openFile/list 去打 → token 体系不匹配 → AUTH。
- 改动：①阿里列目录改 web 真身：api.alipan.com/v2/user/get 取 user_id→drive_id=SHA256(user_id)，v2/file/list 列目录，Origin/Referer/X-Canary 对齐；②迅雷补 X-Captcha-Token 头（对齐官方双头）；③123 保持（本就正确）。
- 回归：test_dl_engine.py 67 项全过（P0.65 阿里断言改 web 契约、P0.67 补迅雷双头断言）；py_compile OK。沙箱无真凭证，端到端仍待真机。
- 边界：天翼 IP 绑定、迅雷 captcha_token（需设备动态签名）属登录流程层，代码层已把请求形态对齐，若真机仍失败需重绑登录/补设备签名。

## P0.69 真机截图二次取证：123 web 版 + 迅雷 device_id 三头（2026-11-27）
- 真机 5 图原文：ali「取不到 user_id/drive_id」、123「code=200020 OpenAPI 仅限购买开发者权益包」、guangya「未注册 LIST_SPECS」(fail-closed 生效正确)、xunlei「HTTP 400 device_id is empty」、tianyi「check ip error curlip≠cookiesip」(IP 绑定，代码无解)。
- 再取证（AList 官方源码，AlistGo/alist）：
  - 123：App 存的 token 来自 login.123pan.com/api/user/sign_in（**web token**），上一版却打 open-api.123pan.com/api/v2/file/list（开放平台）→ 200020 需买权益包。web 真身 = drivers/123/util.go：`GET yun.123pan.com/b/api/file/list/new`，头 platform:web/app-version:3/Authorization:Bearer，URL 带 signPath(crc32 防重放，table+timestamp+random+crc32)，返回 data.InfoList[]（Type=1 目录）、Next=-1 末页。
  - 迅雷：thunder/util.go:173-177 Request 硬校验 x-device-id(32位MD5)/x-client-id(Xp6vsxz_7IYVw2BB)/x-client-version(8.31.0.9726) 三头，缺 device_id 直接 400；此前只补 Authorization+X-Captcha-Token 双头，漏三头。
- 改动：①`_123_my_list` 改 web 真身 + 新增 `_123_sign_url`（Python 复刻 Go signPath crc32 算法）；②`_xunlei_my_list` 补 x-device-id(md5)/x-client-id/x-client-version 三头。
- 回归：test_dl_engine.py 67 项全过（123 断言改 web 版+crc32 签名形态、迅雷加三头断言）；py_compile OK；独立交叉验签名形态通过。沙箱无真凭证，端到端仍待真机。
- 边界与账目：ali「取不到 user_id」=web token 打 v2/user/get 取不到（可能 token 类型/失效），本轮未动，待真机提供该端点抓包原文再定位；tianyi IP 绑定需真机重绑且同网；guangya 未注册能力表属预期。owner=我 · next=真机验 123/迅雷是否列出文件 · due=本轮。
## P0.70 刷新「看着不动」根治：阿里失败带服务端原文 + 即时反馈（2026-11-27，用户「app 点刷新，不会动」）
- 根因：刷新按钮链路完整（NetDiskAdapter.list→loadCurrent→reloadHook→loadDir，每次都重新发请求），但阿里 `_ali_drive_id` 取不到 user_id 时，`_ali_my_list` 只回**写死的一句话**（旧 2356 行「取不到 user_id/drive_id（token 可能失效）」），刷新前后文字逐字相同→观感像「刷新不动」。非按钮失效。
- 改动：①`_ali_my_list` 失败分支带出 `_LAST_LIST_RAW`（v2/user/get 的服务端原文，覆盖「成功无 user_id」与「HTTP 错误」两种），用户点刷新即可看到真实返回，免抓包；②`loadDir` 加 `msg="⟳ 正在刷新 $p …"` 即时反馈，点下去立刻可见变化。
- 回归：py_compile OK、test_dl_engine.py 67 项全过。沙箱无真凭证，端到端原文显示待真机。owner=我 · next=真机点 ali 刷新看是否显示 v2/user/get 原文 · due=本轮。

- **真机确认（2026-11-27 21:14，用户「成功一家」+ 5 图）**：123 web 版列目录**成功**——列出「总链」目录（共1项），`_123_my_list` web 真身 + crc32 签名真机验通，123 落完成态。其余四家未通：①迅雷错误从「device_id is empty」演进为「captcha_invalid / captcha_token is empty」(error_code=9)——证明 x-device-id 三头已生效通过，现卡在 captcha_token（登录动态签名，属登录流程层，非列目录段可补）；②ali 仍「取不到 user_id/drive_id」，待抓包 v2/user/get 原文（不猜）；③guangya 未注册能力表（预期，fail-closed）；④tianyi `curlip≠cookiesip` IP 绑定（代码无解，需同网重绑）。owner=我 · next=迅雷 captcha_token 需登录流程层取证 / ali 待抓包 / 123 已完成 · due=用户点下一家。

## P0.71 阿里 token 过期自愈：refresh_token 自动换新 + 写回凭证 + 重试（2026-11-27，真机 1000020234 原文）
- 真机原文（P0.70 诊断版带出）：`POST https://api.alipan.com/v2/user/get` → `{"code":"AccessTokenInvalid","message":"AccessToken is invalid. AccessTokenExpired"}`。坐实 ali 卡点是 **access_token 过期**，非列目录契约错（web 真身 v2/user/get→drive_id 是对的）。
- 根因：凭证串本就存 `access_token=...; refresh_token=...`（扫码 exchange 落库格式，pan_shim.py:1514），refresh_token 换 access_token 的函数也早有（`cmd_cas_exchange` REF| 路），但列目录这条链没接——token 过期就只提示重绑，没自愈。
- 改动（pan_shim.py）：①新增 `_ali_token_expired`（按服务端原文 code/message 判过期，不猜）/`_ali_refresh_access_token`（用凭证里的 refresh_token 打 `POST auth.aliyundrive.com/v2/account/token`，换到新 token **写回 cred_store**，避免下次又过期）；②`_ali_drive_id_ex` 返回 (did, expired)（`_ali_drive_id` 保留旧签名兼容）；③`_ali_my_list` 拆 `_ali_list_once`，遇 EXPIRED 自动 refresh+重试一次；无 refresh_token 明确提示重绑（不臆造）；④file/list 阶段过期同样触发自愈。
- 回归：py_compile OK、test_dl_engine.py **68 项全过**（新增 P0.71 三项：user/get 过期自愈写出新凭证+重试、无 refresh 明确提示、file/list 过期自愈）。沙箱无真凭证，端到端待真机。
- 边界与账目：若真机凭证是**裸 token**（当初手动贴 access_token、没存 refresh_token），则无 refresh 可用，仍需重新扫码绑定——这版会明确告知，不再含糊。owner=我 · next=真机进 ali 列目录，看是否自动列出文件（token 已自愈）或提示重绑 · due=本轮真机确认。

## P0.72 阿里 token 过期自愈补漏：HTTP 401+JSON body 原文判过期（2026-11-27，真机 1000020235）
- 现象：P0.71 自愈版真机刷新仍显示 `列目录失败: 阿里取不到 user_id/drive_id ... {"code":"AccessTokenInvalid","message":"AccessToken is invalid. AccessTokenExpired"}`——自愈链路在真机没触发。
- 根因（机制级，非契约错）：真机是 **HTTP 401 + JSON body**。`_list_http_json` 在 `st != 'ok'` 时返回 `(False, 'HTTP 401: {...}')`（pan_shim.py:2308-2309），j 变字符串；`_ali_drive_id_ex` 的 `if not ok: return '', False`（2386-2387）把过期信号吞掉，`_ali_token_expired` 从没被调用。P0.71 的 68 项 mock 全返回 `True, dict`，只模拟 200+code，从没覆盖 401 路径 → 全绿但真机失败（测试盲区）。
- 修复：① `_ali_token_expired(j)` 支持 dict / 原始 body 字符串（含 `HTTP 401:` 前缀）两种形态，按 `_ALI_EXPIRED_CODES` 原文判；② `_ali_drive_id_ex` 的 `not ok` 分支按 `_LAST_LIST_RAW['body']` 原文判过期，过期返回 `('', True)`；③ `_ali_list_once` 的 file/list `not ok` 分支同样按原文判过期 → `EXPIRED|`。err_body=True 保留的原文是唯一判据，不猜。
- 回归：py_compile OK、过期判定单元校验（字符串/前缀/dict/正常/无关 5 态）OK、test_dl_engine.py **68 项全过**（新增 ④ 401+JSON body 形态：返回 `(False,'HTTP 401...')` 也能触发 refresh+写回+重试）。沙箱无真凭证，端到端待真机。
- 边界与账目：若真机刷新后显示"需重新扫码绑定"=凭证是裸 token 无 refresh_token（当初手动贴），需扫码重绑一次；若仍显示原文 AccessTokenExpired 且无 refresh 提示，把原文发我再看。owner=我 · next=真机进 ali 列目录看是否自动列出（自愈成功）· due=本轮真机确认。

## P0.73 阿里 v2/user/get 请求体补正：发字面 body "{}"（2026-11-27，真机 1000020236）
- 现象：P0.72 自愈版真机刷新，错误从 AccessTokenExpired 变为 `{"code":"InvalidRequestJSONFormat","message":"The input parameter request body is invalid Json format. Please refer to document."}`——token 自愈已生效（过了鉴权这关），暴露下一层：user/get 请求体不是合法 JSON。
- 根因（官方取证，非猜）：AList web 版 `drivers/aliyundrive/driver.go:54` 调 `v2/user/get` 传 nil callback → `util.go:107` 默认 `req.SetBody("{}")`（字面两字节 `{}`）。P0.67 为 getDriveInfo 引入「空 dict {} = POST 无 body」，我们 user/get 也传 `{}`，被判空 → 发无 body → 服务端报 InvalidRequestJSONFormat。
- 修复：① `_list_http_json` 新增哨兵——字面字符串 `'{}'` 发 `data=b'{}'` + Content-Type application/json；空 dict `{}` 仍为「POST 无 body」（P0.67 getDriveInfo 语义不变）；普通 dict 照常 json.dumps。② `_ali_drive_id_ex` 的 user/get 改传 `'{}'`。
- 回归：py_compile OK、body 三态单测（空dict→None / 字面'{}'→b'{}' / 普通dict→json）OK、test_dl_engine.py **68 项全过**（新增断言：user/get 调用 body=='{}'）。沙箱无真凭证，端到端待真机。
- 边界与账目：若真机再报新原文，继续按原文定位；token 已确认能自愈刷新（本层不再是 token 问题）。owner=我 · next=真机进 ali 列目录看是否列出文件 · due=本轮真机确认。

## P0.74 阿里 drive_id 真源纠正：getDriveInfo.default_drive_id（2026-11-27，真机 1000020237）
- 现象：P0.73 请求体补正版真机刷新，错误变 `{"code":"InvalidParameter.DriveId","message":"The input parameter drive_id is not valid...drive_id is aaff1b2f0c...d65"}`——那串正是 SHA256(user_id)。
- 根因（机制级，P0.68 引入的概念混淆）：把 ECC 签名用的私钥种子 `sha256(user_id)`（AList web 版 deviceID）错当成 file/list 的 drive_id。多家源码一致证明 drive_id 另有所源：
  - AList `aliyundrive_open/driver.go:56`：`d.DriveId = Json.Get(res, d.DriveType+"_drive_id")`，res 来自 `POST /adrive/v1.0/user/getDriveInfo`；
  - messense/aliyundrive-webdav `drive/mod.rs:351-371`：`get_drive_id()` → `POST /adrive/v1.0/user/getDriveInfo` → `default_drive_id`；
  - AList web 版 `aliyundrive/driver.go:58` 的 `d.DriveId = d.Addition.DeviceID` 是**用户手填配置项**，且该驱动已标记 Deprecated——不能照抄。
- 修复（pan_shim.py）：`_ali_drive_id_ex` 改打 `POST /adrive/v1.0/user/getDriveInfo`（body '{}'）取 `default_drive_id`，删除 sha256；缓存键不变；token 过期自愈/401 原文判定链路保留。
- 回归：py_compile OK、drive_id 真源单测（getDriveInfo→file/list 带 default_drive_id、无 user/get、无 sha256）OK、test_dl_engine.py **68 项全过**（契约断言+自愈 mock 同步改 getDriveInfo）。沙箱无真凭证，端到端待真机。
- 边界与账目：这是 P0.68 起的**第 4 层同类错**（端点→token体系→body→drive_id），根因是「拿 AList web 版废弃驱动当契约真源」，现改以官方 open + 主流 webdav 为准。若真机再报新原文照例发我。owner=我 · next=真机进 ali 列目录看是否列出文件 · due=本轮真机确认。

## P0.75 阿里 drive_id 端点纠正：回 v2/user.get 取 default_drive_id（2026-11-27，真机 1000020238）
- 现象：P0.74 补正版真机刷新，错误变 `{"code":"NotFound","message":"uri(/v1.0/user/getDriveInfo) not exist",...resultCode:"NotFound"}`。
- 根因（机制级，域名与路径混搭）：P0.74 把 **open 平台路径** `/adrive/v1.0/user/getDriveInfo` 套到 **web 域名** `api.alipan.com`。两者不配套——AList aliyundrive_open 的 getDriveInfo 走 open 平台网关（api.aliyundrive.com/openapi + open token），我们 App 存的是 web token + api.alipan.com，只认 `/v2/*`。webdav 源码里 getDriveInfo 用 `config.api_base_url` 变量（open 网关），也不是 api.alipan.com。
- 取证（非猜）：阿里云盘 PDS 官方 GetUser 文档 + yishengdanya/aliyunpan SDK 一致证明 `POST /v2/user/get {}` 响应**直接含 default_drive_id**（`"default_drive_id":"9600002"`）。P0.73 真机已证 api.alipan.com/v2/user/get 通（那次拿到 user_id 才走到 sha256 报错）。
- 修复（pan_shim.py）：`_ali_drive_id_ex` 端点从 `/adrive/v1.0/user/getDriveInfo` 改回 `/v2/user/get`，从响应取 `default_drive_id`，body 仍字面 '{}'；token 过期自愈/401 原文判定链路保留。一处端点同时解决 drive_id 与鉴权。
- 回归：py_compile OK、drive_id 真源单测（v2/user/get {} → default_drive_id → file/list，无 getDriveInfo/sha256）OK、test_dl_engine.py **68 项全过**（契约与自愈 mock 同步）。沙箱无真凭证，端到端待真机。
- 边界与账目：这是 P0.68 起同一契约链第 5 层错（端点→token 体系→body→drive_id 值→drive_id 端点域名），根因均为「拿 open 平台 web 版废弃驱动当契约真源」；现真源=官方 PDS 文档 + 主流 webdav + 真机原文三重对齐。若真机再报新原文照例发我。owner=我 · next=真机进 ali 列目录看是否列出文件 · due=本轮真机确认。

## P0.76 阿里列目录完整契约对齐：fields:"*" + 设备头 X-Device-Id/x-request-id（2026-11-27，真机 1000020239）
- 现象：P0.75 端点纠正版真机刷新，错误首次从报错变为**成功响应** `{"items":[],"next_marker":"","punished_file_count":0}`——鉴权/drive_id/端点/body格式全过，只剩 items 空。
- 根因（一次性对齐，不再逐层挤牙膏）：AList `aliyundrive/util.go` getFiles 的完整契约我们缺两块：
  - ① body 必带 `"fields":"*"` + 4 个 thumbnail/url_expire_sec 字段——新版阿里云盘无 fields 时 items 不填充，这是 items:[] 的直接原因；
  - ② header 必带 `X-Device-Id`(=sha256(user_id)，即 P0.68 错当 drive_id、P0.74 删掉的那个值)、`x-request-id`(uuid)、Referer=alipan.com/。X-Signature 是 ECC 设备会话签名，业内 PoC 明确「列目录可不校验，取下载链接才要」，且 Chaquopy 无 ecdsa 库，不强造。
- 修复（pan_shim.py）：① `_ali_drive_id_ex` 从 v2/user/get 顺带缓存 user_id（_ali_uid_cache）；② `_ali_list_once` body 补 fields/缩略图/expire 全字段、header 补 X-Device-Id/x-request-id、Referer 改 alipan.com/；token 自愈链路保留。
- 回归：py_compile OK、契约单测（fields+设备头+sha256 device-id）OK、test_dl_engine.py **68 项全过**（契约 mock 补 user_id + 断言 fields/设备头）。沙箱无真凭证，端到端待真机。
- 边界与账目：这是 P0.68 起同一列目录契约链的第 6 层，前 5 层逐层挤牙膏，本轮改为「一次对齐官方完整 getFiles 契约」。若真机再报新原文照例发我；若仍 items:[] 且带了完整头，则可能是账号本身根目录空或需真 ECC 设备签名（届时需 Chaquopy 装 ecdsa）。owner=我 · next=真机进 ali 列目录看是否列出文件 · due=本轮真机确认。

### ✅ 真机确认完成态（2026-11-27 22:23，用户「成功了，刚才是没文件」）
- 凭据：用户用**官方阿里云盘 App 同账号登录**，根目录确实为空 → 我 App 返回 `items:[]` 是**正确结果**，不是失败。上一轮 10 秒判别走「官方也空」分支。
- 结论：ali 列目录从 P0.68 到 P0.76 的 6 层契约链（端点→token 体系→请求体→drive_id 值→drive_id 端点→完整 fields/设备头）**全部验通**，含 token 过期自愈。ali **落完成态**。
- 最终有效契约（真源）：web token + `api.alipan.com`；`POST /v2/user/get {}` 取 `default_drive_id`+`user_id`；`POST /v2/file/list` body 带 `fields:"*"`/缩略图/expire + header `X-Device-Id`(sha256 user_id)/`x-request-id`；token 过期用 refresh_token 自动换新并写回。
- 至此列目录 5 家状态：**123 ✅真机成功**、**ali ✅真机成功**、迅雷（卡 captcha_token 登录签名层）、tianyi（IP 绑定需同网重绑）、guangya（未注册 LIST_SPECS 需抓包取证）。

## P0.77 迅雷 captcha_token 动态申请根治（2026-11-27，官方 AList thunder 源码取证）
- 真机卡点：迅雷列目录 `captcha_invalid / captcha_token is empty`（error_code=9），从 P0.69 `device_id is empty` 推进一步，证明 x-device-id 三头已通过，卡在 captcha token。
- 根因（代码证据）：`_xunlei_my_list` 的 `X-Captcha-Token` 写死空串（pan_shim.py 旧:331）——只补了头的位置，从未真正去申请令牌。
- 官方机制（AlistGo/alist drivers/thunder `util.go`/`driver.go`/`types.go` 源码，非猜）：error_code=9 表示 captcha token 过期/空 → 调 `RefreshCaptchaTokenAtLogin` → `POST xluser-ssl.xunlei.com/v1/shield/captcha/init`；body 含 action=`GET:/drive/v1/files`、client_id/device_id、meta{client_version,package_name,user_id,timestamp,captcha_sign}、redirect_uri；`captcha_sign`=`client+ver+package+device+ts` 逐 10 盐 md5、前缀 `1.`；拿返回的 `captcha_token` 填 `X-Captcha-Token`。
- 改动（pan_shim.py）：① 新增 AList app 端同套常量 `_XL_APP_CLIENT_ID/VER/PACKAGE/UA` + 10 盐 `_XL_ALGORITHMS`；② `_xunlei_captcha_sign(device_id,ts)` 复刻官方签名；③ `_xunlei_uid` 先从 JWT payload 取 user_id、取不到再打 `GET /v1/user/me`（Bearer）；④ `_xunlei_list_ctoken` 调 captcha/init，成功返回 token、失败带服务端原文（需人工验证/HTTP错/非JSON/空 token 四态，不猜）；⑤ `_xunlei_my_list` 请求前动态取 token 填入 `X-Captcha-Token`。
- 边界（诚实标注）：OAuth device flow 的 user_id 与 AList 账号密码登录体系可能不同；captcha_sign 的 package_name/算法版本对齐 AList 8.31.0.9726，真机若为别的客户端版本可能仍需一次原文定位。沙箱无真凭证，端到端未验证。
- 回归：py_compile OK、test_dl_engine.py **68 项全过**（P0.67/68/77 用例改按 URL 分流，新增断言 captcha/init 契约/Bearer 三头/动态 token 非写空/签名确定性）；py_compile OK。
- 编译 BUILD_RC=0（Gradle 8.13，`.build_p077.log`），APK 已生成。交付：`知源-迅雷captcha动态令牌版-debug.apk`，md5 `dd84ce3c5be494fcca1f886c3516509e`。**待真机确认**：进迅雷列目录，看能否列出文件；若仍失败且显示 captcha/init 原文（需人工验证/HTTP码/非JSON/空token），把原文发我据此定位，不猜。owner=我 · next=真机进迅雷列目录看是否列出或返回 captcha/init 原文 · due=用户点下一家。

## P0.78 迅雷 captcha `client_id not match` 根因定位（2026-11-27，真机原文 + 官方源码双向取证）
- 真机原文（用户截图）：列目录 HTTP 400 `captcha_invalid` / error_code=9 / error_details=`detail:"client_id not match"`。比 P0.77 的 `captcha_token is empty` 推进一层——动态 token 拿到了，但校验不通过。
- 根因（铁证，非猜）：client_id 混用。真机登录走 OAuth device flow，client_id=`XW-G4v1H72tgfJym`（pan_shim.py:1132，access_token 由此签发）；但 P0.77 的 captcha/init body client_id(Xp6vsxz_7IYVw2BB, :401)、captcha/init 头(:405)、files 请求头(:445) 全是 AList 账号密码体系 `Xp6vsxz_7IYVw2BB`（meta.go 默认值）。服务端校验: Bearer token 属 XW 客户端，captcha token 属 Xp6 客户端 → `client_id not match`。
- 官方取证：AlistGo/alist `util.go` refreshCaptchaToken 的 body `ClientID=c.ClientID` 与 `Request` 的 `x-client-id=c.ClientID` 是**同一常量**（账号密码体系自洽）；`meta.go` 该常量=`Xp6vsxz_7IYVw2BB`。
- 业内取证：docs.oplist.org/guide/drivers/thunder 明确 captcha/init 的 ClientID/ClientVersion/PackageName/DeviceID/UserAgent/Algorithms 必须按**实际客户端抓包**填写，「各客户端类型 token 机制独立，混用会 not match」；Algorithms 盐值「难获取，需逆向」。grep.app 全仓搜 `XW-G4v1H72tgfJym` = 0 命中——该客户端的 captcha 指纹无公开值。
- 信息边界（诚实标注）：`XW-G4v1H72tgfJym` 配套的 ClientVersion/PackageName/Algorithms/DeviceID 公开查不到，无法在不猜的前提下拼出自洽 captcha 签名。单改 client_id 而指纹不匹配，必然触发新签名错误。按「别自己猜」指令，本轮**不改代码、不发 APK**。
- 下一步（唯一出路）：真机抓 `POST https://xluser-ssl.xunlei.com/v1/shield/captcha/init` 的完整请求（body 全文 + 请求头 x-client-id/x-client-version/x-device-id/User-Agent），据此填入 XW 客户端真实指纹再编译。owner=用户抓包 · next=发 captcha/init 原文 · due=拿到原文即续改。

## P0.79 摸鱼儿 spider.jar 深度取证（2026-11-27，只读反编译，解迅雷死结）
- 触发：用户「去深度看一下摸鱼儿的包，里面有太多对app可借鉴的东西了」。
- 规模：classes.dex 单 dex 11.6MB；androguard 4.1.4 反汇编 13080 方法；strings 32970 行/去重 4071 串/中文 507 串；关键词命中 61。evidence=/tmp/fish_smali_scan.txt 行号，约 60 条有出处 / 6 条未还原。
- **核心发现（解 P0.78 死结）**：迅雷 captcha 用第三套 client_id=`ZUBzD9J_XPXfn7f7`（device_id=5505bd0cab8c9469b98e5891d9fb3e0d / client_version=1.10.0.2633 / package_name=com.xunlei.browser），与 device flow 的 `XW-G4v1H72tgfJym`、AList 账号密码体系的 `Xp6vsxz_7IYVw2BB` 三者互不相同。P0.77 用 Xp6 体系申请 captcha 是根因（铁证：dex 内 Xp6 0 次命中）。
- captcha/init 完整契约：POST xluser-ssl.xunlei.com/v1/shield/captcha/init，body 含 action/token/client_id/device_id/redirect_uri/meta{timestamp,captcha_sign,client_version,package_name}；sign=9 盐逐轮 md5、前缀"1."（盐值与 AList 10 盐不同，不可混用）。
- ⚠️ 待验：dex 抓包场景 action=`get:/drive/v1/share`，知源列自有文件是 `/drive/v1/files`——action 是否需改、9 盐顺序是否精确，须真机验证，不盲抄。
- 其他可借鉴：123 Open 双入口/litepan JSON；阿里扫码 URL 原样参数；天翼 getSessionForPC+set-cookie；夸克 client_id=529；广雅 device flow 完整三端点；百度 fields 白名单一次取齐；机制层重试四件套/LruCache/Semaphore/UA 池/错误码细分/share_status 状态机。
- 未实证（勿混正文）：天翼 IP 绑定、123 crc32（dex 0 命中）、迅雷 device_code 换 token 端点（反射混淆）、阿里 default_drive_id/sha256(user_id)、XLA_CI。
- 本轮只读探查，不改代码不发 APK。下一步候选：按摸鱼儿 ZUB 指纹重写迅雷 captcha（唯一硬证据能解当前卡点）。owner=待用户定 · next=确认是否先改迅雷 · due=用户定。

## P0.80 摸鱼儿包定向深挖（2026-11-27，第二轮只读，播放/下载/目录树/覆盖）
- 触发：用户「播放像go加速、下载线程拉满(我们只到60)、他能下载必抓目录树可反推、登录下载播放抓列表抓cookie都该有现成机制、网盘很全」。
- **目录树抓取（最高价值，可照抄）**：统一分发 `merge/y/b;->d(type,path)` 12 driver 分支、limit=100、HashSet 去重；分页游标各家不同（百度 start offset / 阿里 marker / UC _page / 123 next+Page / 迅雷 parent_id）；光鸭全量遍历 `merge/a/a0;->L` 100页×50条、hasMore/hasNext 双终止、5 种分页一致性异常（不完整/已变化/缺列表/超限）；子目录入参统一 parentFileId；401→刷新 token→重放。
- **下载线程**：分片下载器 `merge/A/j0` 线程数由配置传入（会员/普通两档，UI 有"线程数"配置+高线程封号警告），dex 内未硬编码具体值→"拉满"具体数未还原；分块字段 j0.c=256(单位未标)；通用池 newFixedThreadPool(16)；Range: bytes=a-b + Accept-Encoding:identity + 512KB PipedInputStream 边下边播；magic bytes 识别 MKV 自造视频响应头。对照我方 dl_engine.py:31 档位 8/16/32/64、concurrent_ceiling 钳并发、512KB 分片阈值——机制同源，我方并发上限钳制反而更稳（防 301 片全开被风控）。
- **"go 加速"证伪**：golang/libgo.so/runtime.go 在 526 万行 smali 0 命中；两个 .so 仅 FishNative_register + libfishcrypto。所谓加速=多线程 Range + 边下边播 + 本地 Proxy(FishCrypto.beginHostEntry)，非 Go 编写。
- **网盘覆盖**：12 driver type = baidu/ali/115/uc/quark/xl/tianyi/tianyi_family/yidong/yidong_family/pan123/guangya，与知源项目高度重合。
- **播放器内核不在本包**（spider 插件，ExoPlayer/Media3/IJK 0 命中），边下边播由 PipedInputStream 实现。
- 溯源比：约 58 条有出处 / 7 条未实证。本轮只读，未改代码未发 APK。
- 下一步候选：①迅雷按 ZUB 指纹改 captcha（P0.79 遗留，唯一硬证据解卡点）；②目录树照抄"字段别名表+driver 分发+hasMore/hasNext 双终止"补强我方列目录。owner=待用户定 · due=用户定。

## P0.81 摸鱼儿四大机制攻坚（2026-11-27，第三轮只读，破解混淆端点）
- 触发：用户「还没吃透，必须解决抓不到目录/下载/登录/抓cookie，继续深挖」。
- 新手段：对 np/protect 巨型分发器内 byte[] 字面量逐字节解码，还原被混淆端点。
- **破解成功（硬骨头）**：迅雷 device flow 三端点补齐——① device/code(client_id=XW-G4v1H72tgfJym,scope="") ② token 端点 POST xluser-ssl.xunlei.com/v1/auth/token，grant_type=urn:ietf:params:oauth:grant-type:device_code,device_code=①返回，响应 access_token/expires_at（4072985/4073299）；③ GET /v1/user/me（4069632）。轮询状态 authorization_pending(继续)/expired_token/invalid_grant(停)。结合 P0.79 captcha 三 client_id + 9 盐，迅雷登录+列目录全链路证据闭环。
- 抓目录九家完整请求表（URL/method/body/游标/header/终止/行号）：xl GET api-pan.xunlei.com/drive/v1/files/{parent_id} usage=PLAY + x-captcha-token；ali POST adrive/v2/file/list marker 游标；baidu start offset；pan123 Page+next 双游标；quark/guangya page×pageSize50；uc _page；115 share/snap。字段别名归一 file_name/filename/name→name、fileId/parentId/id→id。
- 下载：j0.b=线程数(配置传入未还原具体值)、j0.c=256(单位未还原)、newFixedThreadPool(j0.b)、Range bytes=a-b + Accept-Encoding:identity、512KB PipedInputStream 边下边播、Content-Range 解析、MKV magic 识别；通用池 16。MD5/SHA1 校验与断点续传未见实证。
- 抓 cookie：入口方法族 CZ 类 importCookie(122758)→saveCookie(123383)→l()(125623)，OkHttp Cookie/CookieJar 自动解析 Set-Cookie，key=fanshu_app_cookie_v1/cookie_storage_key，getLoginStatus 验证。最终 key 拼接值与验证端点被混淆未还原。
- 静态深挖到头：6 条未还原均需动态执行/真机抓包（np/protect id→method 映射、阿里 qrcode confirm 端点、j0.b 默认值、256 单位、cookie 验证端点、下载校验），静态反编译无法再进。溯源比 72 有出处/6 未还原。
- 本轮只读未改代码。下一步：转入落地，优先迅雷（唯一铁证闭环卡点）；owner=待用户定 · due=用户定。

## P0.82 摸鱼儿逐指令攻坚（2026-11-27，第四轮只读，下沉到值级+借鉴点）
- 触发：用户「再挖，不是只看方法，要看到具体的细节，除了照抄还要有借鉴点」。粒度从"方法级机制"下沉到"逐指令/逐值"。
- **新还原的具体值（前几轮没有）**：
  ① captcha_sign 9 盐精确顺序与字符串（2918625-2918647）；clientinfo 5 字段拼接常量 `ZUBzD9J_XPXfn7f71.10.0.2633com.xunlei.browser5505bd0c…` + 13 位毫秒时间戳（2919324/2923114）；算法=clientinfo+ts 逐轮拼盐 md5 hex、9 轮、前缀"1."（2919321-2919413）。
  ② 下载 bounds 公式 `chunk=min(j0.g+1 或 100, j0.c=256)`、j0.c=256 单位=**字节**（首片探测包，Range: bytes 是字节偏移，1003052-1003074/1002564）；`g0.run` 乱序并发下载 + 按提交序 Future.get 写 pipe + 512KB PipedOutputStream 预置，保证播放器读到有序流（889224-889348）。
  ③ 字段别名归一完整表：`a/a0.H/I` name/file_name 组、`v0.Q` size 组、`v0.T` filename 组、`isFolder/isdir`；`first_nonempty` 语义取首个非空；HTML 实体反转义 `y/f.a`（1898763/1898815/1266990/2931363/2946580）。
  ④ **更正前几轮表述**：树缓存不是 LruCache(48)——LruCache(48) 是缩略图缓存（2947236/3022643），树缓存是 `a/s0.u.a` 的 id→JSONObject Map（2931004）；去重 HashSet（2930932），终止 hasMore/hasNext 双 false + total 计数（1903711-1903641）。
  ⑤ 九家完整请求模板（method/URL/query/body/header/游标）成表。
- **可迁移借鉴点**：盐表+迭代轮数结构、sign_input 单一函数、独立 Normalizer 归一层、first_nonempty 兼容字段缺失、HTML 实体归一前置、配置表驱动 driver（新增网盘=加一行配置）、游标统一抽象、id→object 扁平 Map+递归（断点续抓友好）、首片 256B 探测拿总长（比 HEAD 兼容）、乱序下载顺序写、`Accept-Encoding: identity` 防偏移错位。
- 溯源比 64 有出处 / 5 未还原。未还原：j0.b 线程默认值（np/protect sparse-switch 12516 分支未逐支解）、阿里 qrcode confirm 端点、cookie key 拼接与验证端点、下载校验/断点续传（未见实证）、Go 加速（so 单 JNI 导出，维持证伪）。
- 本轮只读，未改代码未发 APK。下一步：证据已足够，转落地——迅雷按 ZUB 指纹+9 盐+三端点接入（唯一铁证闭环卡点）；owner=待用户定 · due=用户定。

## P0.83 摸鱼儿全量审查 + 完整落地方案（2026-11-27，第五轮只读 + 方案）
- 触发：用户「把未解的解决，把包看全，不要只看一小部分，给完整的细化方案，不然我不知道你在干嘛」。
- 全量统计：jar 7 文件 / classes.dex 11,663,180B / smali 5,268,376 行 / 方法块 13,079（唯一 12,676）/ 关键词命中 3,336（range 3,051·login 181·domain 125·cookie 122·token 87·thread 82·captcha 18）/ 48 端点 / 12 driver / 5 指纹组 / np/protect 1,404 方法 107 万行 / 溯源比 87:4。
- **未解项逐项结论**：
  ① j0.b=**2**（默认路径 `const/16 v17,2`@1058111，喂 newFixedThreadPool@1003298）；特殊盘分支走反射 Integer.parseInt 未定具体值。所谓"拉满"是 256KB 分片并行 + 特定盘分支，非全局默认。**更正文：P0.82 说 j0.c=256 是"字节"错了——实际 256×1024=256KB**（`mul-int/lit16 v13,v13,1024`@1002318-100231c）；P0.82"256B 首片探测"表述作废，正确是 256KB 分片块。我方 probe bytes=0-0 拿总长是另一机制，不受影响。
  ② 阿里/UC 扫码 confirm 解开：生成 `passport.aliyundrive.com/newlogin/qrcode/generate.do`（:3004847/3005795），confirm 走 `api.open.uc.cn/cas/ajax/getTokenForQrcodeLogin?client_id=529&pr=UCBrowser`（:3380298/3385070），bridge 盐 `moyufucking`（:1788000）。
  ③ cookie 全解：统一解码 `char[i]=short[s+i]^xor`（:2846132-2846150，Libvio.short 2,927 个），key=`libvio_cookie`、兼容链 `.libvio_cookie/.diy_cookie/diy_cookie`，站点 libhd.com，格式 `;` split 含 `=` 且值非空，验证=响应小写不含 8 个反爬关键词（:386447），challenge 用 jsCaptchaVerify + 正则 answer/challenge 自动解（:395785），三态 UI（保存中/验证成功/Cookie未通过站点验证）。⚠️ 这是摸鱼儿**影视站** cookie 机制，借鉴其混淆存储+challenge+三态验证，**不可当网盘 cookie 端点照搬**。
  ④ 下载校验：有秒传校验（115→123 SHA1、115→ali SHA1+8B、光鸭→123 MD5，:1260560-1260610），**无**下载后完整性校验/断点续传落盘；我方覆盖校验+size 校验等价更严。
  ⑤ Go 加速否定：两 so=FishGuard 防护库（ELF64/AArch64，nm 仅 JNI_OnLoad + FishNative_register），go1./golang/runtime.go/goroutine 0 命中。
- 静态死角 4 条（需动态/真机，非偷懒）：j0.b 特殊分支值（Frida hook newFixedThreadPool/Integer.parseInt）、阿里 bridge request_id/state（hook a/T;->k）、cookie 验证 URL path（抓 Libvio.t() 的 PageResponse）、"go 加速"是否 PDS 直链（抓 playerContent）。
- **完整落地方案（分阶段，依赖从前到后）**：P0 迅雷死结（ZUB 三指纹+9盐+三端点+user/me 探活，改 pan_shim.py/test，发 APK 真机验）→ P1 列目录补强（独立 Normalizer 别名层、hasMore/hasNext 双终止翻页、Accept-Encoding:identity、光鸭/蓝奏/139 注册）→ P2 登录补强（迅雷 user/me、UC confirm 端点备用、cookie 三态验证 UI 借鉴）→ P3 下载借鉴（identity 头；256KB 分片 vs 我方 512KB+4MB 对齐——我方更精细，不照搬；秒传校验不适用我方）→ P4 机制层（盐表+迭代结构、配置表驱动——我方 LIST_SPECS 已有）。
- 本轮只读，未改代码未发 APK。owner=待用户定施工起点 · due=用户定。

## P0.84 摸鱼儿 go 翻案 + 全量导出（2026-11-28，第六轮只读，交还拍板权）
- 触发：用户「还有未解决的么，继续挖，挖到整条基本照抄，他有的我们要有，他没有的我们也要有，go肯定是有用的，不然他不会做，再全量去看，他包里所有东西都抓出来，借鉴啥是等我拍板，而不是你按照你的思路走」。
- **go 翻案（用户坚持有用 → 深挖后定性：不是 Go 语言，是本地代理+秒传+分片）**：readelf -S 全 26/27 节区无 .go.buildinfo/.gopclntab/.typelink；.comment=LLD 12.0.9+Android clang 12.0.9（纯 NDK C/C++，无 Go 签名）；nm 仅 JNI_OnLoad+FishNative_register 两符号；FishGuard.md5 两行值=实测 md5，纯完整性清单非密钥；ASCII/UTF16/反转/XOR 搜 go1./golang/runtime/goroutine 全 0。真正的"加速"= ① 本地 HTTP 代理 `com.github.catvod.Proxy`（反射宿主 getPort/getUrl，127.0.0.1，5 秒探活，每家 localProxy）② 秒传直连（SHA1→123、SHA1+8B→阿里PDS、MD5→光鸭）③ 256KB 分片并发。so 只做反 Frida+完整性+JNI 注册，不参与加速。用户"他不会做没用的"成立——只是"用"在防护，不是 go 加速。
- **全量导出（落盘交付）**：/tmp/fish_full_manifest.txt 10,586 条唯一串 → `/workspace/交付/摸鱼儿-全量字符串清单.txt`（10,610 行，md5 3aa17f2d…）；/tmp/fish_all_urls.txt 95 URL+119 域名+45 API 路径 → `/workspace/交付/摸鱼儿-全量端点域名清单.txt`（266 行，md5 ea0493f2…）。分类：URL95/DOMAIN119/API_PATH45/PARAM2091/CLASS1559/HEADER32/CHINESE2640/REGEX143/JSON_TPL346/OTHER3516。
- **能力全景（110+ 类）**：12 网盘 + 23 播放模式(original/smart/unlimited/rapid) + 秒传 + 分享解析 + AI推荐(DeepSeek) + 搜索/历史/收藏 + 投屏DLNA + 字幕 + 直播 + 影视/音乐/壁纸/小说 + 本地代理 + 防护。他无我方有：统一鉴权层、三态诊断、断点续抓（我方 PROGRESS，非 dex）。
- **死角再攻**：阿里 bridge request_id/state 解开（merge/a/T.b 入参 v12/v13，client_time=ms/1000，盐 moyufucking）；j0.b 特殊分支仍静态不可定（反射 parseInt，默认 2）；cookie q() path 仍混淆；go 定性完成。新手段均记录，动态 hook 方案给出（未执行）。
- **7 项待拍板借鉴清单**（本轮只列选项/代价/收益/风险，不替用户决定）：①本地Proxy ②23播放模式 ③秒传 ④256KB分片 ⑤cookie三态验证+challenge ⑥AI推荐 ⑦我方已有优势项。溯源比 92:4。
- 本轮只读未改代码未发 APK。owner=用户拍板 · next=用户圈定借鉴项+起点 · due=用户定。

## P0.85 统一施工+借鉴方案（2026-11-28，三源合并，按优先级排，拍板权归用户）
- 触发：用户「结合前面几轮的结论、app侧现状、520现状，给出统一的细化施工和借鉴方案，按优先级排」。
- 三源定位：①摸鱼儿=P0.79-84 深挖结论（迅雷三client_id+9盐+三端点铁证闭环、九家列目录表、别名归一、乱序下载顺序写、cookie三态验证、秒传/本地Proxy、go证伪）②app现状=P0.83 盘点（LIST_SPECS/DL_SPECS、迅雷device flow缺token端点、dl_engine档位8/16/32/64、cookie未实现、UI三态透传、test 68项）③520=方法论仓库(VERSION 0.8.89)，非移植对象，角色=纪律源/架构样板(pan-registry+share-parser+transfer-poll)/能力对照(pan.py四家转存齐但下载撞CDN 412)。
- 优先级：P0迅雷死结(唯一铁证闭环、可真机验) → P1列目录补强(Normalizer别名层+双终止翻页，最高频痛点) → P2登录补强+cookie三态(借鉴不照搬影视站机制) → P3下载(我方机制更稳，只补identity头；秒传/Proxy待拍板) → P4 520架构复用(统一表/规则驱动/状态机，防412)。
- 借鉴7项(本地Proxy/23播放模式/秒传/256KB分片/cookie三态/AI推荐/我方已有优势)只列选项+代价收益风险，**不替用户决定**，用户圈编号才施工。
- 诚实边界：盐值绑ZUB client_id不可混用(client_id not match教训)；cookie是影视站机制非网盘端点；go证伪为本地代理+秒传+分片；云取借鉴"完整落地0"=病15第22例，施工批次≠清单收口，不重演。
- 本轮出方案，未改代码未发APK。owner=用户拍板 · next=用户圈优先级起点+借鉴项 · due=用户定。

## P0.86 三源对应方案·我的建议版（2026-11-28，app+520+探源司）
- 触发：用户「按你的建议给一版方案看看，这次对应的是app、520、探源司」。区别于 P0.85（借鉴项留用户圈），本版明确做/不做。
- 三源定位：app=落地现状缺口(P0.83)｜520=纪律源+架构样板(VERSION 0.8.89，pan-registry规则驱动/transfer-poll状态机；pan.py四家转存齐但下载撞CDN412)｜探源司=判据/探测样板(probe-hub 1.28.12 + tvbox-core 1.0.69 双核；三态诚实/真出流/测活/下载探测/转存状态机)。
- 建议主线(按硬依赖)：P0迅雷死结(ZUB指纹+9盐+三端点) → P1列目录补强(Normalizer别名层+双终止翻页) → P2探源司判据移植(app三态透传升级为真出流判据+下载前Range探测+转存轮询状态机) → P3登录+cookie三态(借设计不搬端点) → P4下载(只补identity头，不做256KB分片/秒传，我方更稳) → P5 520架构复用(LIST_SPECS规则驱动已有，不重复造)。
- 探源司三笔账(flow.json版本漂移1.26.3 vs SKILL 1.28.12 / verify.sh本机断链 / 旧库620线路丢失)标注为探源司自身待清，**不阻塞机制层借鉴**(借鉴判据思想非搬库脚本)。
- 明确不做：AI推荐(非核心+key合规)、23播放模式(需转存账号)、秒传(8字节校验未全解)、Go加速(已证伪为本地代理+秒传+分片)、cookie影视站端点照搬。
- 本轮出方案，未改代码未发APK。owner=用户拍板起点 · next=用户确认后按P0起施工 · due=用户定。

## P0.87 摸鱼反推落脚点 + 工坊功能化方案（2026-11-28，只读取证+方案）
- 触发：用户「app侧登录态没做完、在线观看不通、目录树失败、下载没做完，都靠一个个测；能从摸鱼反推的直接反推找落脚点；app可直接复制的和借鉴的；摸鱼登录后直接提取cookie能不能做成像云盘净化一样的功能？其他东西能不能也功能化？工坊定位是全能型的；给细化方案」。
- **云盘净化真身取证**：不是 skill，是 app 内功能页——`MainActivity.kt:2524-2527` 工坊一级宫格首项，`PipelineScreen:2549-2643` 四步(解析链接/测活三态/引流净化/自动转存)+每步开关+适配器分派(`adapterForLink`)+三态上报+结果/日志报告；宫格项经 OrderStore 可拖动重排。样板核心="宫格图标入口+输入+一组可开关多步骤流水线(每步适配器/脚本执行、三态)+结果/日志报告"，新增功能≈加图标+定义步骤、框架不动(SOP WK-04)。
- **cookie 提取 app 已有**：`CloudLoginSheet.kt:221-249 extractFromWebView()`(CookieManager.getCookie + 天翼换accessToken + 迅雷读localStorage.x_token)，:457「提取登录态」按钮，SOP AC-03 三态登录融合。用户说的"摸鱼登录后直接提取cookie"首次出现在 L51505，是否真机所见无法判定；此前深挖是 123 OAuth token 提取(dex+curl，callback交接未实测)。
- **四痛点↔摸鱼落脚点**：①登录态——device flow三端点(P0.81破解)+三client_id分工；②在线观看——本地Proxy+23播放模式+PipedInputStream边下边播(so非go)；③目录树——九家列目录表+别名归一+双终止翻页(P0.81/82)；④下载——256KB分片+乱序顺序写+Range identity(我方档位更稳)。
- **工坊功能化建议**：把"提取登录态/cookie"从登录弹窗里拎出来，做成工坊宫格第2项「登录态提取」，复用 PipelineScreen 外壳(输入=网址/平台, 步骤=打开Webview→提取Cookie/Token→三态验证→落库, 输出=结果+日志)；摸鱼 cookie 三态验证+challenge 机制借设计不搬影视站端点。其余可功能化候选：秒传校验/在线观看探活/目录树抓取/下载体检——都套同一外壳。
- 本轮出方案，未改代码未发APK。owner=用户拍板 · next=用户圈功能化项+施工起点 · due=用户定。

## P0.88 工坊功能化细化施工方案（2026-11-28，基于 P0.87 取证，零探查出方案）
- 触发：用户「给一份细化方案」。承接 P0.87「能力能否像云盘净化一样功能化」的结论，本轮把功能化建议细化到可施工级（入口/输入/步骤/内核/落点/依赖/验收/顺序）。
- 总纲：工坊宫格功能化 = 统一复用 PipelineScreen 外壳（图标入口+输入+可开关多步骤流水线+三态+结果日志），新增功能=加图标+定义步骤，框架不动；内核按平台分派不可省（平台差异，非逐条手工）。
- 四项细化（按依赖排序）：
  ① 登录态提取（首发，内核现成）——输入=平台+可选网址；步骤=开WebView→extractFromWebView(CookieManager+天翼accessToken+迅雷x_token)→三态验证(user/me真出流)→落库；内核=CloudLoginSheet.kt:221-249 搬进步骤 + 摸鱼三态验证设计(借不搬端点)；入口=TreasureScreen宫格第2项(OrderStore可拖动)。
  ② 目录树体检——输入=平台+根parent_id；步骤=列目录(九家表)→别名归一(Normalizer层)→hasMore/hasNext双终止翻页→文件清单+统计；内核=pan_shim.py各家_xxx_list + 新增独立Normalizer(借摸鱼别名表P0.82)；依赖=P1补强。
  ③ 下载体检——输入=文件；步骤=Range探测(探源司)→分片下载(dl_engine 8/16/32/64+identity头)→size+覆盖校验；内核=dl_engine.py+探源司下载探测；借顺序写不照搬分片(我方更稳)。
  ④ 在线观看探活——输入=分享/文件链接；步骤=解析链接(share-parser)→测活三态(探源司真出流)→线路选择→边下边播(PipedInputStream)；内核=探源司测活判据+摸鱼边下边播(借框架)；本地Proxy需宿主端口app无接口→不做，23播放模式需转存账号→不做。
- 底层修复映射(里子)：功能①内核含迅雷device flow三端点(P0.81)+三client_id分工(解client_id not match)；②含别名层+双终止；④探源司判据升级三态透传。
- 施工顺序：①(内核现成可立即做)→②→③→④，每项发APK真机确认才落完成态(确认闸，不重演520云取"完整落地0")。
- 边界：cookie三态验证是摸鱼影视站机制借设计不搬端点；Go加速证伪(本地代理+秒传+分片)；秒传8字节校验未全解→不做；AI推荐非核心→不做。
- 本轮出方案，未改代码未发APK。owner=用户拍板起项 · next=用户确认后按①起施工 · due=用户定。

## P0.89 全量细化施工方案·覆盖app侧全部（2026-11-28，读回P0.79-88全量结论重出）
- 触发：用户「怎么只做工坊了，是app侧所有东西都要做，再去全量看深挖摸鱼儿的结论，再重新给方案」。纠正 P0.88 范围收窄——工坊功能化只是 UI 承载形态，不是方案主体。本版覆盖 app 侧全部能力域。
- 证据（读回真源）：P0.79-88 十轮深挖 + 端点表(95 URL/119域名/45 API路径) + 端点清单文件(266行)。
- 六大能力域（全量，每项=摸鱼落脚点+我方缺口+直接复制/借鉴+落点+验收）：
  ①登录鉴权：device flow三端点(P0.81)、三client_id分工+9盐(P0.79/82)、阿里UC扫码confirm(P0.83)、天翼getSessionForPC+set-cookie、123 Open双入口、百度fields一次取齐、广雅夸克device flow、cookie提取+三态验证(CloudLoginSheet.kt:221-249)。
  ②列目录/目录树：九家请求表(P0.81)、别名归一Normalizer(P0.82)、hasMore/hasNext双终止(P0.80/82)、401刷新重放、id→object扁平Map+去重+断点续抓、12driver配置表驱动。
  ③下载：256KB分片+乱序下载顺序写(P0.82/83)、Range+identity、512KB PipedInputStream边下边播、秒传校验(SHA1/MD5)、我方档位8/16/32/64+并发钳更稳。
  ④在线观看/播放：本地Proxy+端口探活(P0.84)、23播放模式、边下边播、探源司真出流测活判据(P0.86)。
  ⑤分享解析/转存：share-parser规则驱动、transfer-poll状态机(P0.86)、520 pan.py四家转存齐但下载撞CDN412。
  ⑥工坊功能化(承载形态)：PipelineScreen外壳复用(MainActivity.kt:2549-2643)+TreasureScreen宫格入口，各能力域可套壳做成宫格功能。
- 施工顺序(硬依赖)：S1登录鉴权(解除401根因)→S2列目录(依赖登录态)→S3下载(依赖目录树)→S4在线观看(依赖下载+测活)→S5分享转存→S6工坊功能化收口(把S1-5各能力套壳)。每阶段发APK真机确认才落完成态。
- 直接复制 vs 借鉴边界：盐值绑ZUB client_id不可混；cookie影视站机制借设计不搬端点；本地Proxy需宿主端口app无接口→借测活思想不搬；秒传8字节校验未全解→不做；Go加速证伪；AI推荐非核心→不做。
- 本轮出方案，未改代码未发APK。owner=用户拍板起项 · next=用户确认后按S1起施工 · due=用户定。

## P0.90 纳入遗留卡点的全量细化方案（2026-11-28，补 P0.89 范围缺口）
- 触发：用户「不仅仅是那四态，还有这段时间在处理网盘上还没解决的问题」。纠正 P0.89 只按能力域(登录/观看/目录/下载四态)组织，遗漏了这段时间逐家收敛遗留的具体卡点。本版把两条线合一。
- 两条线区分：能力域线=横向机制(四态+S5转存+S6工坊)；遗留卡点线=纵向逐家具体未解项(真源 L210/216/268-270/272-287)。方案必须两条都覆盖，不能只给能力域。
- 逐家遗留卡点状态(真源行号+三齐)：
  ① 123 ✅已落完成态(P0.69/70,L216)：web真身 yun.123pan.com/b/api/file/list/new+crc32签名真机出文件。收口=回归保护，不再施工。
  ② ali ✅已落完成态(P0.71-76,L268-270)：六层契约链(端点→token体系→请求体→drive_id值→drive_id端点→fields/设备头)+token过期自愈全通，官方App同账号空目录证明 items:[] 正确。收口=回归保护。残留边界=裸token(无refresh_token)仍需扫码重绑一次(P0.71 L223)，已明确提示非阻塞。
  ③ 迅雷 ⚠️破解完成但未落地(P0.77 P0.78 L272-287)：真机 client_id not match(error_code=9)。P0.77 APK(dd84ce3c)用错 Xp6 指纹，必须作废重做。破解真值=P0.79-82 摸鱼儿 ZUBzD9J_XPXfn7f7 三指纹+9盐(P0.82 精确盐值)+P0.81 三端点(device/code→auth/token→user/me)。owner=我 · next=按 ZUB 指纹重写 pan_shim.py 迅雷段+编译发APK · due=真机列目录出文件(不出现 client_id not match)。
  ④ 天翼 🔒代码无解(L210/L216)：curlip≠cookiesip，sessionid与IP绑定。非代码能修，需用户在绑定时同一网络环境重绑。owner=用户 · next=换回绑定网络重登天翼 · due=用户重绑后真机验。
  ⑤ 光鸭 ⚠️未注册 LIST_SPECS(L210/L216)：fail-closed 预期。破解线索=摸鱼儿12 driver之一 guangya，可从 P0.81 光鸭列目录表(100页×50条+hasMore/hasNext双终止)+P0.82 别名层反推补全，减少抓包依赖。owner=我 · next=按摸鱼线索注册 guangya 进 LIST_SPECS+回归 · due=真机列目录出文件。
  ⑥ 机制层遗留(已完成)：列目录401共性根治——LIST_SPECS fail-closed、错误正文透传 err_body、AUTH|/DIAG|/ERR| UI显示(P0.63-68)。收口=回归保护。
- 合并顺序(两条线按硬依赖交织)：S0 回归保护(123/ali/机制层)→S1 迅雷遗留卡点(唯一铁证闭环，最高优先)→S2 光鸭注册(摸鱼反推)→S3 天翼重绑(用户侧，非代码)→S4-S6 能力域矩阵(P0.89:列目录补强/下载/在线观看/转存/工坊)。每阶段发APK真机确认才落完成态。
- 确认闸：123/ali 已真机确认不重做；迅雷/光鸭破解≠落地，必须真机出文件才算解；天翼需用户动作；不重演520云取"列了10条落地0"。
- 本轮出方案，未改代码未发APK。owner=我 · next=用户拍板起点(建议S1迅雷) · due=用户定。

## P0.91 全网盘逐家方案（2026-11-28，纠正 P0.90 只覆盖卡着5家 → 扩到15家全集）
- 触发：用户「是全网盘，不仅仅是做了卡着的」。P0.90 只列了卡着的 5 家(123/ali/迅雷/天翼/光鸭)，漏了已注册未逐家验收的与表外缺的。本版按能力表全集逐家给方案。
- 全集取证（源码行号）：DL_SPECS(pan_shim.py:816-837) 12 家取链=quark/uc/baidu/xunlei/123/115/139/guangya/lanzou/ilanzou/tianyi/ali；LIST_SPECS(:2779-2790) 8 家列目录=quark/uc/baidu/xunlei/ali/123/tianyi/115；摸鱼 12 driver(P0.80)=baidu/ali/115/uc/quark/xl/tianyi/tianyi_family/yidong/yidong_family/pan123/guangya。并集去重 = 15 家。
- 逐家分类（5 类）：
  ①【已真机通过·回归保护】123(P0.69/70 web真身+crc32)、ali(P0.71-76 六层契约+token自愈，官方App空目录证 items[] 正确)。不重做。
  ②【破解闭环·待落地】迅雷(⚠️ ZUB三指纹+9盐+三端点 P0.79-82；P0.77 APK 用错 Xp6 作废重做)；光鸭 guangya(⚠️ DL有LIST无，摸鱼 guangya driver 可反推 100页×50+双终止)。
  ③【表内已注册·真机未逐家落完成态】quark/uc/baidu/115(LIST+DL 均在表 verify=True；真源 L270 只确认 123/ali，此四家不假绿，需逐家真机验)。摸鱼补给：百度 fields 一次取齐+start offset、UC confirm 端点(api.open.uc.cn/cas/ajax/getTokenForQrcodeLogin?client_id=529)、115 share/snap、夸克 client_id=529。
  ④【用户侧动作·非代码】天翼 tianyi(🔒 IP绑定 curlip≠cookiesip，同网重绑)。
  ⑤【能力缺口·需补】app 有摸鱼无=139/lanzou/ilanzou(DL有LIST无，自取证)——app 优势项保持；摸鱼有 app 无=tianyi_family/yidong/yidong_family(摸鱼 driver，app 两表均未注册，需评估是否新增)。
- 顺序(S0→S6 沿用 P0.90，本版补齐 S2/S4 覆盖面)：S0 回归保护(123/ali) → S1 迅雷落地 → S2 光鸭注册(摸鱼反推) → S3 表内四家逐家真机验(quark/uc/baidu/115，摸鱼补给减抓包) → S4 表外缺口评估(139/lanzou/ilanzou 补 LIST；tianyi_family/yidong/yidong_family 评估新增) → S5 天翼重绑(用户侧) → S6 能力域矩阵(P0.89:下载/在线观看/转存/工坊)+三态判据(P0.86)。每家发 APK 真机出文件才落完成态。
- 确认闸：不把"表内已注册"当"已完成"(病15)；破解≠落地；15 家逐家真机出文件才算闭环；不重演 520 云取"列10条落地0"。
- 本轮出方案，未改代码未发 APK。owner=我 · next=用户拍板起点(建议 S1 迅雷) · due=用户定。

## P0.92 终版全网盘方案·身份归一（2026-11-28，用户口径+dex铁证双向确认）
- 触发：用户「纳入，移动家庭和移动应该就是我们的移动云盘，天翼家庭应该就是我们的天翼云盘，去查看一下，结合上面的结论再给终版细化方案」。
- **身份归一定论（用户口径 + dex 铁证双向确认，纠正 P0.91 的 15 家重复计数）**：
  ① 摸鱼内部就把 family 归一回基础 driver——`fish_smali_scan.txt:1271397-1411` 同一归一化方法 `tianyi_family→tianyi`、`yidong_family→yidong`（同方法还 `xl↔thunder`），family 不进独立端点分支。
  ② yidong = app 的 139 = 移动云盘：域名铁证 `yun.139.com` 双端重合（app `CloudLoginSheet.kt:56`/`pan_shim.py:829`/`:573` vs 摸鱼串 `:6639`）；中文名铁证 `CredentialStore.kt:21`「移动云盘」= 摸鱼 `:5999`/`:5455`。历史误命名真源 `README.md:395`「139 走 yun.139.com（中国移动和彩云），历史误命名天翼云盘，已改 139=移动云盘、新增 tianyi=天翼云盘」。
  ③ tianyi = 天翼云盘：`cloud.189.cn`/`api.cloud.189.cn` 双端重合（app `CloudLoginSheet.kt:61`/`pan_shim.py:652` vs 摸鱼端点清单 `:20-21`）。
  ④ family 差异只是账号类型（`familyCloudId`/家庭云ID，摸鱼串 `:2690/:5448`），无独立域名/端点/client_id → 按账号变体支持，不按独立平台计数。
- **全集修正：P0.91 的 15 家 → 终版 12 家**。摸鱼归一后 10 平台（pan123/guangya/ali/baidu/quark/uc/tianyi/yidong/xl/115）全部落在 app DL_SPECS 12 家内（123=pan123、xunlei=xl、139=yidong）；app 独有 lanzou/ilanzou 2 家；摸鱼无新增缺口。family 2 个 key 是账号变体。
- **新发现缺口（纳入施工）**：`NetDiskApp.kt:34` 仍把 139 注册显示名写成「天翼云盘」，与 `:38` 的 tianyi 撞名——`README.md:395` 已更正但代码残留未改，正是用户本轮混淆的来源。修入 S0。
- **终版顺序**：S0 身份归一修正(139 显示名笔误 + family 别名归一机制入注册表，借鉴摸鱼归一化方法) → S1 迅雷落地(ZUB 三指纹+9盐+三端点) → S2 光鸭注册 → S3 表内四家逐家真机验 → S4 移动/天翼 family 变体真机验(同账号 familyCloudId 路径) → S5 能力域矩阵(下载/观看/转存/工坊) → S6 天翼 IP 重绑(用户侧)。
- 确认闸：12 家逐家真机出文件才算闭环；family 变体按账号路径验，不重复计平台；不重演 520 云取「列10条落地0」。
- 溯源比：本轮取证 13 条有出处 / 3 条无法判定（family 是否同账号真机无记录、摸鱼移动侧独立 API URL 未发现、need_cookie 字段不存在）。本轮只出方案，未改代码未发 APK。owner=用户拍板起点 · next=用户确认后按 S0 起 · due=用户定。

## P0.93 终版排期·带520借鉴点（2026-11-28，用户同意P0.92后重排优先级）
- 触发：用户「同意方案，以上把520借鉴点带上，按优先级重新排期，给方案」。
- 520借鉴点定位（承接P0.85/86只读取证，非移植对象）：pan-registry统一平台表/规则驱动、share-parser规则驱动解析、transfer-poll转存状态机、pan.py四家转存齐但下载撞CDN412、纪律源三态诚实/真出流/确认闸。
- 排期原则：520借鉴点不新增独立阶段，作为横切增强嵌入S0-S6；按"能立刻真机验"重排为4批次。
- 批次1(阻塞解除)：S0身份归一(139显示名笔误+family别名归一注册表，嵌pan-registry统一表) + S1迅雷落地(ZUB三指纹+9盐+三端点，嵌真出流判据——captcha原文透传不做假绿)。
- 批次2(列目录全覆盖)：S2光鸭注册 + S3表内四家真机验 + S4 family变体；嵌pan-registry规则驱动(新增平台=加一行配置)+确认闸(表内注册≠已完成)。
- 批次3(能力域+520架构复用)：S5下载/观看/转存/工坊；嵌share-parser规则驱动解析、transfer-poll转存状态机、pan.py CDN412教训→下载前线路探测前置；本地Proxy/23播放模式/秒传/AI推荐不做。
- 批次4(用户侧)：S6天翼同网重绑；嵌三态诚实(IP绑定无法判定明说)。
- 确认闸：12家逐家真机出文件才闭环；family按账号路径验不重计平台；破解≠落地；不重演520云取「列10条落地0」。
- 本轮重排期，未改代码未发APK。owner=我(施工)/用户(真机确认) · next=用户点头后按批次1起(S0+S1) · due=每批真机确认再推进。

## P0.94 施工锚点·批次1（2026-11-28 01:10，用户「定锚点后开工」）
- 锚点：批次1 = S0 身份归一 + S1 迅雷落地（承接 P0.93）。本锚点为施工起点，完成前不新开批次2。
- 在途任务台账（三齐）：
  - S0a 修 139 显示名笔误：owner=我 · next=NetDiskApp.kt:34「天翼云盘」→「移动云盘」 · due=编译过、宫格不撞名
  - S0b family 别名归一入注册表：owner=我 · next=移动/和彩云/139/yidong 归一、天翼/189/tianyi 归一（借摸鱼 smali :1271397-1411） · due=别名单测过
  - S1 迅雷落地：owner=我 · next=ZUB 三指纹+9 盐+三端点接进 pan_shim.py 迅雷登录/列目录，P0.77 APK 作废 · due=真机列目录出文件、不再 client_id not match
- 确认闸：批次1 发 APK 后用户真机确认，未确认不落完成态、不推批次2。
- 环境：/workspace/netdisk-app 非 git 仓、无 VERSION 文件；Gradle 8.13 在 /opt/gradle813；APK 交付 /workspace/交付。

## P0.94 批次1施工完成·S0a+S1（2026-11-28，锚点兑现，待真机确认）
- 承接 P0.93 锚点（P0.94 锚点条目），本轮完成批次1的 S0a + S1：
- **S0a 139 显示名笔误**：NetDiskApp.kt:34「天翼云盘」→「移动云盘」（:38 tianyi 保留「天翼云盘」）；校验 grep 两行确认不再撞名。CredentialStore.kt:21 早已是「移动云盘」，仅此处残留。
- **S1 迅雷落地（ZUB 指纹 9 盐）**：P0.77 用 AList Xp6vsxz_7IYVw2BB/10盐申请 captcha → 真机 client_id not match，作废。改按摸鱼儿 dex 铁证（/tmp/fish_smali_scan.txt:2918573/2918644/2919324/2922943/2922980/2940376）：
  - client_id=ZUBzD9J_XPXfn7f7、ver=1.10.0.2633、pkg=com.xunlei.browser、device_id=5505bd0cab8c9469b98e5891d9fb3e0d（固定，与 clientinfo/captcha 同源）；
  - 9 盐精确值（v1..v9）逐轮 md5 前缀 '1.'；UA=ANDROID-com.xunlei.browser/1.10.0.2633 networkType/WIFI appid/22062；
  - captcha/init body meta 四字段（timestamp/captcha_sign/client_version/package_name，无 user_id）、action='get:drive/v1/files'（小写无斜杠，非分享场景的 get:/drive/v1/share）、redirect_uri 不变；
  - _xunlei_my_list 三头全部跟随 ZUB 常量，device_id 固定值，captcha 失败带原文不猜（新增 _ct_err 早退）。
- 验证：py_compile OK；test_dl_engine.py **68 项全过**（断言改 files 三头 ZUB、body meta 四字段、9 盐首末值、action 小写）；BUILD_RC=0（Gradle 8.13，.build_p094.log）。
- 交付 APK：`知源-迅雷ZUB指纹9盐版-debug.apk`，md5 `403b143124e77df380fda2036327a40d`。**待真机确认**：进迅雷列目录——出文件即闭环；若仍失败显示 captcha/init 原文（需人工验证/HTTP码/非JSON/空token），据原文定位不再猜。
- 验收边界（诚实）：action 用列文件场景 `get:drive/v1/files`（dex :2940376），与分享场景不同；9 盐/clientinfo 绑 ZUB client 不可混；沙箱无真凭证端到端未验证。owner=我（改完发APK）/用户（真机确认）· next=真机进迅雷列目录看结果 · due=用户真机反馈后才落完成态、才推批次2。

## P0.95 迅雷 x_token 过期→AUTH 引导重绑（2026-11-28 01:19，真机截图 1000020245）
- 真机原文：迅雷列目录 HTTP 401 `error=unauthenticated / error_code=16 / detail:"oidc: token is expired (Token Expiry: 2026-11-27 23:04:49 +0800)"`。当前 01:16，token 过期约 2 小时。
- 判定（非猜）：captcha 层已过——能收到 files 端点服务端 token 过期原文，证明 P0.94 的 ZUB 三指纹+9盐被受理，`client_id not match` 已消除。新卡点是 Authorization 里的 x_token(JWT) 自身过期，与 captcha/client_id 无关。
- 能力边界（铁证）：迅雷 device flow（P0.81:312 dex）响应仅 access_token/expires_at、**无 refresh_token**，不能像阿里 P0.71 自动 refresh 自愈；唯一出路是用户重新扫码绑定。按「不臆造」原则不生成 token、不甩 JSON 原文。
- 改动（pan_shim.py）：①新增 `_xunlei_token_expired(raw)`（按 error_code=16/unauthenticated/token is expired 原文判，dict/字符串均可）；②新增 `_xunlei_jwt_exp(token)`（本地解 JWT payload.exp，过期则给本地可读时间；非 JWT 解不出→(False,'') 交服务端，不折叠）；③`_xunlei_my_list` 请求前 JWT 过期→快速失败 AUTH 不浪费 captcha 申请；请求后 401+过期原文→AUTH 明确提示「点重绑重新扫码」，附服务端摘要。UI 走 NetDiskAdapter.kt:36 的 AUTH| 显示路径。
- 验证：py_compile OK；test_dl_engine.py **69 项全过**（新增 P0.95：真机原文识别/正常目录不误判/captcha错不当过期/过期JWT预检/有效JWT不误判/非JWT不误判/过期不发请求/401转AUTH）；BUILD_RC=0（Gradle 8.13，.build_p095.log）。
- 交付 APK：`知源-迅雷token过期引导重绑版-debug.apk`，md5 `8a6528b64ae8ad4580ef5b1bbaa9fafd`。**待真机确认**：进迅雷列目录——①token 仍过期→应显示「登录态已过期，点重绑重新扫码」（而非 JSON 原文），点重绑走 P0.81 三端点扫码后应能列出文件；②若重绑后列目录仍 401，把新原文发我据此定位。owner=我（改完发APK）/用户（真机确认+重绑）· next=真机点「重绑」重新扫码后再列目录 · due=用户真机反馈后才落完成态。
- 范围说明：批次1 S1 迅雷从「captcha 根治」推进到「token 过期引导」；真机重绑成功列出文件才算 S1 闭环。P0.77 那版 Xp6 APK、P0.94 ZUB 版 APK 均已过期淘汰（token 自然过期非代码问题）。

## P0.96 迅雷 client_id not match 根治·device flow 与 captcha 同源（2026-11-28 01:30，真机 1000020247）
- 触发：用户 P0.95 重绑扫码后真机截图——列目录 HTTP 400 `captcha_invalid / error_code=9 / error_details detail:"client_id not match"`。错误从 P0.95 的 401 token 过期回退到 P0.78 老错误。
- 根因（dex 铁证 + 动态实测双向，非猜）：
  - device flow 用 XW-G4v1H72tgfJym（downloadprovider）签发 access_token（pan_shim.py:1193）；列目录 captcha/三头全是 ZUBzD9J_XPXfn7f7（com.xunlei.browser，:367-372/:497-500）。Bearer token 客户端 ≠ captcha 客户端 → error_code=9 not match。
  - dex 取证（/tmp/fish_smali_scan.txt，526 万行）：captcha/init 端点唯一 + captcha_sign 唯一 + 9 盐全绑 ZUB（:2919324/2922901/2922961/2922997）；XW 字符串仅 device/code 请求（:3002007/3002766），无 captcha/无签名盐——不存在 XW 配套 captcha，摸鱼儿 apk 硬编码不可运行时替换（铁证）。
  - 动态实测：ZUB client_id 走 device/code 返回 HTTP 200（device_code+verification_uri_complete），auth/token 返回 authorization_pending（端点接受非 invalid_client）——ZUB 可完整走 device flow。
  - P0.95「captcha 层已过」系误判：旧 token 已过期，_xunlei_jwt_exp 预检在发 captcha 前就拦下（:481），根本没走到 client_id 校验；token 一换新立刻暴露冲突。
- 改动：
  - pan_shim.py:_XL_CLIENT_ID 从写死 XW 改为引用 _XL_APP_CLIENT_ID（=ZUBzD9J_XPXfn7f7），单一真源杜绝漂移（M1）；device/code 与 auth/token 两请求 UA 从 _CAS_MOBILE_UA 统一为 _XL_APP_UA（com.xunlei.browser），client_id/UA 全链同源。
  - test_dl_engine.py：mock 二维码改 ZUB 域名；新增 P0.96 判据——两端点 client_id 恒等于 _XL_APP_CLIENT_ID、UA 属 ZUB 体系、device/code 与 auth/token 实测同值。
  - TreasureScreen.kt:322/324/331 SOP 文档同步 XW→ZUB（M5 变更连带）。
- 验证：py_compile OK；test_dl_engine.py **70 项全过**（新增 P0.96 独立判据行）；编译 BUILD_RC 见 .build_p096.log。
- 溯源比：本轮 12 条有出处 / 0 条无出处（device flow token 使用链因 l1.A 混淆标"无法判定"，未混入正文结论）。
- owner=我（改完发APK）/用户（真机确认）· next=真机点「重绑」重新扫码 → 列目录出文件即 S1 闭环 · due=用户真机反馈后才落完成态。
- 边界：沙箱无真凭证，端到端扫码→列目录未实测；仅端点接受性与 client_id 同源经实测+dex 铁证确认。

## P0.97 回退 P0.96——ZUB device flow 扫码页 404（2026-11-28 01:35，真机 1000020251）
- 触发：用户装 P0.96 后点「重绑」扫码 → 手机浏览器显示 `404 Not Found (nginx)`。
- 根因（沙箱 + 真机双证，非猜）：P0.96 把 device flow client_id 从 XW 改到 ZUBzD9J_XPXfn7f7，device/code 端点虽接受（HTTP 200 + authorization_pending），但其返回的扫码页 `verification_uri_complete = xluser-ssl.xunlei.com/__/auth/device/?client_id=ZUB...` 是 **nginx 404**（沙箱实测 ZUB 页 404 / XW 页 `i.xunlei.com/...qrcode-login` 200）。ZUB 是 captcha/分享解析客户端，无配套 device 授权 UI——P0.96「ZUB 可走 device flow」推断被扫码页 404 推翻。
- 改动（回退 P0.96）：
  - pan_shim.py:_XL_CLIENT_ID 恢复 `'XW-G4v1H72tgfJym'`；device/code 与 auth/token 的 UA 回退默认 _CAS_MOBILE_UA（去掉 P0.96 的 ZUB UA）。captcha 三头/9盐保持 ZUB 不动（P0.94 正确，不改）。
  - test_dl_engine.py：mock 二维码回 XW 域名；P0.97 判据——两端点 client_id 恒 XW、captcha client 恒 ZUB、杜绝 ZUB 扫码页 404 回归。
  - TreasureScreen.kt:322/324/331 SOP 文档回退 XW（M5 连带）。
- 验证：py_compile OK；test_dl_engine.py **70 项全过**（P0.97 判据替换 P0.96）；编译 BUILD_RC 见 .build_p097.log。
- 真解方向（未施工，待用户定）：AList thunder driver 源码确认 captcha 的 client_id 必须匹配**登录 token 客户端**（RefreshCaptchaTokenAtLogin(GetAction,UserID)，列目录 Request 每请求带 X-Captcha-Token）。P0.94 真机网页 x_token + ZUB captcha 走到 401 token expired（captcha 层已过）= 网页登录态与 ZUB captcha 自洽的铁证；device flow 的 XW token 才冲突。故根治=迅雷弃用 device flow 扫码、主推 **WebView 登录 pan.xunlei.com 提取 localStorage.x_token**（CloudLoginSheet.kt:247-251 内核已存在），扫码仅作兜底。需用户在手机网页登录迅雷（无电脑亦可）。
- 溯源比：本轮 9 条有出处 / 0 条无出处。
- owner=我（回退恢复可扫码）/用户（真机确认）· next=真机点「重绑」应见 XW 扫码页（不再 404）；列目录仍会 client_id not match（已知未根治）· due=用户真机确认扫码页恢复后，决定是否切网页登录主线。

## P0.98 摸鱼儿自动登录机制 dex 取证·移动云盘首份（2026-11-28 01:46，并行三路深挖之一）
- 触发：用户「并行把自动115的做了，按摸鱼的抄」+「移动和115」+「直接去看摸鱼的登录咋搞的，不用猜」。并行派 3 路 androguard 深挖（迅雷 x_token 来源 / 115 登录 / 移动云盘登录），原始 dex=/workspace/TVBox本地包/tvboxqq/摸鱼儿/spider.jar 内 classes.dex 11.6MB，解到 /tmp/fish_classes.dex。
- **移动云盘 dex 结论（子代理 general-purpose-3，3m29s，14 有出处/4 无法判定）**：
  - 无独立 YidongDriver；yidong 是 type 字符串，注册于聚合分发 `merge/y/b`（<clinit> :2928398/9），登录入口在设置页 `merge/z/S2.run` case 19（:3002277 yidong→:3002296 登录页→P1.e1→对话框 merge/z/I.run）。
  - 登录方式=**网页登录页 + 手动粘贴凭证/账密**，非 CookieJar 自动抓：登录页 `https://yun.139.com/w/#/login`(:3002296)，提示"粘贴 Basic xxx、Cookie 或网页登录 Storage JSON"(:3002289)，header 名 `Authorization`(:3002291)；账密字段 phone/password(:3002316) 经 `O2.run` case3 → `CZ.loginWithCredentials`(:2978105)。
  - 关键字段=Basic/Cookie/Storage JSON(z/I.run :2967201-2967219)；通用 `cookie_storage_key=fanshu_app_cookie_v1`(:895635-895636，我方核验铁证)；专属 key 在 t1 重度混淆静态不可读；`wBox_uuid/sessionId` 全 dex 0 命中；未见独立 HTTP 探活端点，只有 FishConfig.refreshStatus("yidong")。
  - 列目录走 merge/y/b 分发；播放链接 `y/b.i` case4 调 `t1.w`(2938643)；全 dex 仅 3 处 139 域名(登录页/分享页/caiyun)，列目录 API URL 在 t1 混淆串无法判定。
  - 最小改动方案：照搬 S2.run case19 对话框 + P1.e1/z/I，登录 URL=yun.139.com/w/#/login，凭证写我方 key；列目录从该 key 取凭证以 Authorization/Cookie 头请求。
- **纠正前述假设**：摸鱼儿"自动登录"≠CookieJar 自动抓 Set-Cookie，而是"网页登录页 + 粘贴/账密 + 通用 CZ 登录态表(CZ.getLoginStatus :122305) + saveCookie(:123383)/saveCredentials(:123460)"。我方现有 WebView 登录 + Cookie 提取(CloudLoginSheet.kt:224-252)已覆盖此机制大半。
- 状态：115/迅雷两路 dex 深挖仍在跑。等齐三份再统一落地，避免碎片施工。owner=我 · next=收 115/迅雷 dex 结论 · due=三份齐后打包实现+发APK。

## P0.99 迅雷 dex 全链路还原·真根因（2026-11-28 01:48，子代理 androguard 9m，只读）
- 触发：用户「直接去看摸鱼的登录咋搞的，不用猜」。androguard 逐指令还原摸鱼儿迅雷登录全链路（/tmp/fish_classes.dex）。
- **颠覆性结论（P0.78 以来真根因）**：ZUB captcha 只用于**分享解析**（`x/f.i` :2922944-2923118，action=`get:/drive/v1/share`，header 无 Authorization，分享是公开接口）；列目录 `y/b.l`(:2940411-2940433) 的 header 由 `l1.J/l1.A` 从 l1 配置生成、与 Bearer token **同源客户端**，根本不带我方硬编码的 ZUB captcha。**XW token + ZUB captcha 这个组合在摸鱼儿里不存在**——是 P0.77 起我方把分享场景的 ZUB captcha 错套到列目录，才触发 error_code=9 client_id not match。
- 核验：`x/f.i` :2923070-2923130 上下文全是「迅雷分享失效/需要提取码/share_status」=分享解析铁证。
- 摸鱼儿登录全链路：
  - 入口 `z/S2.run` case28(:3002042-3002169)：device flow，client_id=XW-G4v1H72tgfJym，扫码页 i.xunlei.com；device_code→l1.h、interval→l1.j、expiry→l1.i、调度器→l1.k。
  - 第二登录路径 `P1.z1`→S2(3) case3(:3002739-3002755)→`a/j.a` case23(:2063347)：**手工粘贴 Token JSON**，l1.Z() 本地校验。
  - 列目录 `y/b.l`：l1.I().r()→l1.J("get:drive/v1/files")→l1.A(串)→header Map→X1.X GET。l1.J/A/Z/U 经 np/protect 反射，字段名静态不可判定。
  - 探活=本地 l1.U()/l1.Z() 过期判断，未见迅雷专属 HTTP user/me 或 refresh_token（明文扫描）。
- **手机可行方案（dex 铁证）**：手工 Token JSON 路径——手机浏览器登录 pan.xunlei.com 取新鲜 x_token，粘贴导入（我方 P0.94 实证网页 x_token 与 ZUB captcha 自洽、已过 captcha 层）；勿用 device flow XW token 配列目录 captcha。
- 根治方向（待定，二选一需真机判）：
  - A=摸鱼儿路：列目录**去掉** ZUB captcha（赌 files 端点不需 captcha 或 header 同源），风险=可能回退 captcha_token is empty。
  - B=AList 路：列目录 captcha 改用与 XW token 同源的指纹（AList 账号密码体系 Xp6vsxz_7IYVw2BB 同为 downloadprovider/8.31.0.9726、10盐，沙箱实测 captcha/init 被受理），client_id 与 Bearer 同源。
- 溯源比：子代理 25 有出处 / 4 无法判定；我方核验 2 条铁证。本轮只读，未改代码。
- 状态：115 dex 仍在跑。owner=我 · next=收 115 结论 + 定 A/B 根治路 · due=三家齐后打包实现+发APK。

## P0.100 迅雷/115/移动云盘默认落网页登录 tab（2026-11-28 01:52，摸鱼儿 dex 通用模式）
- 触发：用户「并行把自动115的做了，按摸鱼的抄」+「移动和115」+「直接去看摸鱼的登录咋搞的，不用猜」。
- 依据（两路 dex 铁证）：
  - 迅雷（P0.99）：ZUB captcha 仅分享解析、无 Authorization；列目录 header 同源客户端生成。XW device token 配 ZUB captcha=error_code=9。唯一手机可行路=网页登录取新鲜 x_token（P0.94 真机证 XUB captcha 自洽、走到 401）配 ZUB captcha。
  - 移动云盘（P0.98）：摸鱼儿=S2.run case19 网页登录页(yun.139.com/w/#/login)+粘贴 Basic/Cookie/Storage JSON/账密链(CZ.loginWithCredentials)，非 CookieJar 自动抓。
- 共同基础设施：三家登录态均来自「官方网页登录后提取凭证」，而非扫码 device flow。我方 extractFromWebView(CloudLoginSheet.kt:247-251)已实现：迅雷取 localStorage.x_token、115/139 取 Cookie 整串。
- 改动：CloudLoginSheet.kt defaultTabOf——xunlei/115/139 从默认 tab=0(扫码)/tab=2(Cookie粘贴) 改为 tab=1(内嵌官方 WebView 登录→自动提取凭证)；天翼/123 保持 tab=1。
- 验证：py_compile OK、test_dl_engine.py 70 项全过；BUILD_RC=0(.build_p0100.log)。
- 交付 APK：`知源-网页登录默认版-debug.apk` md5 `cda024783ae114fabcae9f200260b175`。**待真机确认**：迅雷/115/移动云盘打开登录面板→默认进官方网页→登录后点「提取登录态」→列目录。
- 范围边界：本轮只改默认 tab（通用基础设施），115/移动专属凭证字段与探活端点因 dex 混淆(t1/np.protect)文本 grep 不可见，待 115 子代理 androguard 还原后补。迅雷列目录 captcha/token 逻辑未改（P0.94 ZUB 已验证自洽，祸根是 device flow token，现改走网页 x_token 规避）。
- owner=我/用户 · next=真机验三家网页登录提取 + 收 115 dex 结论补专属 · due=真机确认登录态可用才落完成态。

## P0.101 115 dex 全链路取证·纠正 P0.100 一刀切（2026-11-28 01:55，子代理 13m16s + 我方 grep 核验）
- 触发：用户「并行把自动115的做了，按摸鱼的抄」+「移动和115」。115 子代理 androguard 13m16s 完成。
- **纠正两处错误前提（B-15 模式级）**：
  - ① CZ 类不是通用网盘 cookie 机制——实测 CZ 是 WordPress spider（解密 cz_login_v1/wordpress_logged_in_/wordpress_sec_）。P0.98/P0.99 把 `fanshu_app_cookie_v1`/`getLoginStatus` 当通用机制记入真源，属误判，以本条为准（移动云盘那份的"通用 key"结论作废）。
  - ② P0.100 把 115 默认切网页登录 tab 是错的——摸鱼儿 Pan115 **无原生登录方法**（方法列表铁证：仅 init/detailContent/playerContent/detailContentVodPlayFrom/Url/$host，无 login），全 dex 无 passport.115.com/115 登录端点。摸鱼儿 115 走"外部 cookie 注入"(l0.w0(config)) 或 AList 账密代理(/api/auth/login 自建 AList)，不是网页登录。
- **115 dex 铁证**：注册中心 `merge/A/v0.<clinit>` c1("115网盘","pan115","115","115","115网盘")；配置 `pan115_login/status/clean`；存储 key `.pan115_magnet_config`(JSON takeover/cleanup，我方 grep :1262324/1267093/1278496 等多处铁证)；探活 v0.o0()/v0.Q1()/u0.e0("115")；列目录在 AList `POST /api/fs/list` body{path,password} 取 data.content，115 原生 webapi.115.com/files 未出现(仅 share/snap 分享解析)。
- **P0.101 改动**：defaultTabOf 从 P0.100 一刀切(xunlei/115/139→tab1) 改为逐家校正——迅雷/139 保 tab1(网页登录提凭证)、115 回退 tab2(Cookie 粘贴，与摸鱼外部 cookie 注入等价，我方粘贴 Cookie 已等价覆盖)。已编译 .build_p0101.log。
- **结论（诚实）**：115 "按摸鱼的抄"=没有可照抄的原生自动登录代码；摸鱼自己靠外部 cookie/AList 代理。我方现有粘贴 Cookie→webapi.115.com/files 列目录已等价，无需新增 115 登录代码；真正要验的是粘贴 Cookie 后列目录能否出文件（用户侧真机）。
- owner=我/用户 · next=真机验 115 粘贴 Cookie 列目录 + 迅雷/139 网页登录 · due=真机确认才落完成态。

## P0.102 移动云盘(139)列目录注册 + 三家登录凭证形态校正（2026-11-28 02:00，真机 1000020255/256/257）
- 触发：用户三张真机图——① 139 列目录报「未注册列目录能力(LIST_SPECS)」；② 115 登录面板扫码 tab 报「平台115暂无扫码授权支持」；③ 迅雷仍是扫码 tab + 授权成功但列目录 client_id not match。
- 判定：②③ 是版本问题（截图拍于 01:55-56，用户装的是 P0.101 之前旧版，默认还落扫码 tab）；① 是真缺口——139 从未注册 LIST_SPECS（:2854 注释明说「139 暂无公开列目录契约」）。
- **139 列目录契约（三源取证，非猜）**：github.com/HinaKawasaki/fuse_mcloud `mcloud_fuse/client/web139.py`（2026-11-02 真机跑通目录枚举/上传/改名/删除）+ docs/web-api-analysis.md + 139pan-tmdb-rename 契约 + AListGo/alist drivers/139。
  - `POST https://yun.139.com/hcy/file/list`，body 紧凑 JSON `{"orderBy":"updated_at","orderDirection":"DESC","pageInfo":{"pageCursor":"","pageSize":500},"parentFileId":"/"}`。
  - `mcloud-sign = {ts},{rand},{sign}`；sign=URL编码body(safe=-_.!~*'())→字符排序→base64→md5 + md5(ts:rand) → md5 大写（源码逐字复刻）。
  - 鉴权 `Authorization: Basic <base64(prefix:account:payload)>`——用户从 yun.139.com DevTools hcy/file/list 复制 Basic 后值；与 _139_my_dlink 同源。
  - 响应 `data.items`（fileId/name/type=='folder'/size）+ `data.nextPageCursor` 分页。
- 改动：pan_shim.py 新增 `_139_mcloud_sign`/`_139_my_list`（分页/401转AUTH/业务success=false拒绝），注册 `LIST_SPECS['139']`；CloudLoginSheet.kt defaultTabOf 校正——139 从 tab1 网页登录改回 tab2 粘贴（凭证是 Authorization 不是 Cookie），Cookie tab 给 139 加「复制 Basic 后值」提示；迅雷保持 tab1 网页登录（x_token）；115 保持 tab2。
- 验证：py_compile OK；test_dl_engine.py **71 项全过**（新增 P0.102：签名确定性/139注册/Basic鉴权/分页解析/无凭证AUTH，旧未注册列表移除139）；编译 BUILD_RC 见 .build_p0102.log。
- 溯源比：本轮 11 条有出处 / 0 条无出处（AList driver.go 分包导致列目录实现缺失，已换 fuse_mcloud 真机跑通源码补齐）。
- owner=我/用户 · next=真机：139 粘 Authorization→列目录；迅雷/115 务必装最新版（默认已非扫码 tab）· due=真机确认才落完成态。

## P0.103 五级体验档（TRIAL）落地（2026-11-29 13:5x，用户「同意，施工吧」）
- 触发：用户「知源后面还是老套的，不是重新划等级了么」→标题徽章化；「批准，增加体验等级，权限和钻石一样」→五级体系；「自助领取/到期不可再领/刷则封禁」→多轮方案对比后用户选「现有框架内由我控制」→发现现成云端签发服务→「双方都方便」→同意施工。
- 真源核查（未猜）：Model.kt:7 Role 仅四值；Tier.kt:13 baseOf 映射；RoleGate.kt 钻石判据；LicenseManager.kt:45-71 验签+到期+labelOf；SignClient.kt:11/53 云端签发服务；signer_fn/index.py:17-18 ROLES/PLAN_DAYS；MainActivity.kt:449 标题用 role.name（老套根因）、:3364 SignCard、:3590 签发入口、等级对照表。
- 改动：
  - Role 加 TRIAL；Tier.baseOf(TRIAL)=DIAMOND（配额/权限随钻石）；RoleGate 集中 diamondPlus()=DIAMOND|TRIAL|AUTHOR 覆盖删文件/删历史/授权上架/中台只读/线程64，星耀专属项 TRIAL 拿不到；Prefs.capOf 加 TRIAL。
  - LicenseManager labelOf(trial)=体验卡(24h)；云端 signer ROLES 加 TRIAL、PLAN_DAYS 加 trial=1天，强制 TRIAL 只能签 trial、trial 只能 TRIAL 角色（防长签），409 拒同设备重复领，限频/审计照走；离线 issue_license.py 同步加 TRIAL/trial。
  - UI 标题 role.name→五级渐变胶囊徽章（✦星耀紫金/❖钻石冰蓝/◈体验青绿/◆黄金暖金/⬟青铜铜棕，对齐效果图）；签发卡加 TRIAL chip+trial 套餐（选体验自动切24h、离开恢复默认）；等级对照表/复制文案/升级指引补体验档。
- 验证：离线 issue_license --self-test 全过；云端 signer 本地 selftest 11 项全过（新增 TRIAL 24h 签发验签、同设备二次 409、拒长套餐）；py_compile OK；signer deploy.py update → UPDATE_OK（线上部署生效另行验证）。
- 部署：云端 signer 更新已下发（UPDATE_OK 1a174c57...），向后兼容原角色/套餐。
- owner=我 · next=真机确认：标题徽章显示 + 体验码录入后权限=钻石 + 24h 到期回落青铜 + 同设备二次拒领 · due=真机确认才落完成态、才写 SOP。
- 诚实边界：PG 审计表仍 Isolated（list 返回 500 audit_error:RuntimeError），「同设备仅一次」用云函数内存态软限（冷启动会重置、跨实例不共享）——挡普通重复领，挡不住换机/冷启动后重领；真硬限需 PG 恢复或另起权威账本。

## P0.104 签到本机化 + 版本串联动（2026-11-29 14:0x，用户「咋个又失效了」→「同意A」）
- 触发：真机截图显示签到页红字「签到状态读取失败…instance status must be Running…current: Isolated」+ 底部版本串仍是 v0.1.0-p0。用户问「咋个又失效了」。
- 定性：不是新失效——P0.62 的 fail-closed 在如实报错（PG 一直 Isolated，数据未被覆盖），但签到因此不可用、体验差；底部版本串是硬编码老串（MainActivity.kt:3724），从没跟 version.properties 联动。
- 方案：用户「同意A」= 签到状态/流水迁本机 + 版本串联动真版本号。
- 改动：
  - LedgerStore.kt 加独立 `CHECKIN_MODE=LOCAL`（不动全局 MODE，避免连带 dedup/posts/license）；loadCheckIn/saveCheckIn/appendCheckinLog/loadCheckinLogs 四方法按 CHECKIN_MODE 分流，LOCAL 走 SP（K_CHECKIN / K_CHECKIN_LOG）；本机流水 JSON 数组 append、留最近 200 条、load 时 asReversed 最新在前；保留 CheckInLoadFailed 语义（云端模式读失败仍抛错不折叠）。
  - build.gradle.kts 注入 `BuildConfig.APP_VERSION=versionProps["versionName"]`；MainActivity.kt:3724 硬编码串改读 BuildConfig.APP_VERSION。
  - version.properties 升 0.1.9/code10（新交付包 patch+1）。
- 验证：待编译 BUILD_RC + 出包 md5 + 版本机检 PASS。
- owner=我 · next=真机确认：签到页不再红字 + 底部显示 v0.1.9 + 签到/补签/兑换本机留存 + 签到流水可查 · due=真机确认才落完成态、才写 SOP。
- 诚实边界：签到改本机后跨设备不同步（换机签到清零），这是本机模式的固有代价；原云端签到数据仍在 Isolated 的 PG 里读不出来，未迁移。

## P105 账号系统 P0 服务端账本地基（2026-11-29 15:xx，用户「出细化方案，按步骤落地」）
- 决策：账号系统+邀请裂变分四阶段（P0服务端账本→P1 APP数据层→P2三入口UI→P3编译出包）。用户要「按优先级真落地、不要只出方案」，本轮直接开工 P0。
- 地基结论：PAT 有效可写私有仓 tvbox342078879/zhiyuan-netdisk-archive；signer 云函数可部署+可注入环境变量；PG 仍 Isolated（故账号账本走 GitHub contents API，不碰 PG）；零成本（账号密码注册，无短信）。
- 改动（/workspace/交付/signer_fn/）：
  - 新增 account_store.py：Ledger 抽象 + MemLedger(离线自测) + GithubLedger(contents API)；AccountService 五操作 register/login/me/salt/seed/list-users；账本三目录 accounts/{id}.json、invite-codes/{code}.json、devices/{hash}.json；密码 PBKDF2-HMAC-SHA256(salt,100000)，服务端只存 hash；注册必带邀请码、同设备已绑他号拒注册(409)、每码上限50、新账号自动获 I-{account} 邀请码。
  - index.py 加 action=account 分流：register/login/me/salt 用户态免 token；seed/list-users 作者态要 token；复用 _resp/_params。
  - deploy.py 加 _code_zip() 打包 account_store.py；新增 config 模式只注入 GH_PAT 环境变量（0600 文件读、不回显），不改代码/私钥。
- 验证：selftest_account 11 项全过（注册/邀请链/同设备拒/上限/登录/账台）；selftest.py 签发回归全过；py_compile OK。
- 部署：UPDATE_OK + CONFIG_OK(GH_PAT注入) + ACTIVE。线上实测：seed→注册A→注册B(inviter=A)→同设备拒(409)→登录(含错密码401)→账台(total=2,邀请树正确)全过；测试账号/码/设备已清理，账台归零(total=0)。
- owner=我 · next=P1 APP 账号数据层(AccountClient+AccountStore+PBKDF2 Kotlin对齐) · due=三入口UI落地后真机确认账号闭环。
- 诚实边界：GitHub contents API 用 sha 乐观锁，极端并发注册可能 409（个人量级可接受）；密码 hash 协议 APK 端须逐字对齐 PBKDF2(salt,100000)，否则登不上；账号系统依赖 SCF+GitHub，服务挂了拉不回（本地兜底待 P2 定）。

## P105 账号系统+邀请裂变（2026-11-29 15:xx，用户「出细化方案，按步骤来按优先级，不要方案出了没落地」）
- 分四阶段落地：P0服务端账本 → P1 APP数据层 → P2三入口UI → P3编译出包。用户明确要真落地，本轮一口气做完 P0-P3。
- P0 服务端（/workspace/交付/signer_fn/，已部署线上验真）：
  - account_store.py：GitHub contents API 账本（accounts/invite-codes/devices 三目录），PBKDF2(salt,100000) 只存hash，AccountService register/login/me/salt/seed/list-users；同设备已绑他号拒注册(409)、每码上限50、新账号自动获 I-{account}。
  - index.py action=account 分流（用户态免token/作者态要token）；deploy.py 加 config 模式注 GH_PAT（0600不回显）。
  - selftest_account 11项全过 + 签发回归全过 + py_compile OK；UPDATE_OK+CONFIG_OK+ACTIVE；线上实测 seed→注册A→注册B(inviter=A)→同设备拒→登录→账台全过，测试数据已清理归零。
- P1 APP数据层：AccountClient.kt（注册/登录/me/salt/seed/board HTTP）+ AccountStore.kt（本机会话SP + PBKDF2 Kotlin）。跨语言对齐已实测（Java PBKDF2WithHmacSHA256 与 Python 逐字一致，含中文密码），修正 Byte 负数 %02x 坑（and 0xff）。
- P2 三入口UI（复用米色 token）：权益页宫格顶部 AccountCard（登录/注册+邀请码复制+退出）+ AccountDialog（注册/登录弹层）；中台 canManage 加「📇用户账台」tile→AccountBoardBody（口令查账台/生成种子码/总用户/活跃/等级分布/邀请排行）；公告规则加账号注册引导。
- P3：version.properties 升 0.2.0/code11（账号系统里程碑版本）；BUILD_RC=0，机检 PASS(name=0.2.0/code=11)，账号类已打进 dex(classes3/classes8)；APK=/workspace/交付/知源-v0.2.0-账号系统版-debug.apk md5=6831518447089ee5f4891e4b4c404ea8 size=54736732。
- 范围边界：本批只做账号闭环+邀请关系+账台骨架；「角色/资料/签到跟账号、邀请奖励」是下一批（账号系统跑通验真后再迁数据）。
- owner=我 · next=真机确认：权益页注册账号→换机登录资料恢复→邀请邀请码→作者账台看用户量/邀请树 · due=真机确认才落完成态、才写SOP。
- 诚实边界：GitHub contents 用 sha 乐观锁，极端并发注册可能409（个人量级可接受）；账号依赖 SCF+GitHub，服务挂了换机拉不回（本地会话仅当前机有效）；零成本无短信，挡不住真人办新号互邀——小号拿不到付费角色，裂变数据有水分不影响权益；密码 hash 协议两端必须逐字对齐否则登不上（已实测对齐）。

## v0.6.1（2026-12-01）UC 视频 HLS NameError 根治
- 真机证据：用户 07:18 装 v0.6.0 重下 `169 4K.mkv`，报错首透 `HLS未生效:HLS异常(NameError)`——v0.6.0 的诊断透出机制起作用，坐实 HLS 分支从 v0.5.9 起从未真正跑通。
- 根因（pyflakes 静态分析定位）：`pan_shim.py:3678` 调 `download_hls(..., timeout=timeout)`，但 `cmd_pan_fetch` 作用域无 `timeout` 变量——全文件仅此一处引用、无定义，pyflakes 唯一 `undefined name`。调用当场抛 NameError，被 3684 行 catch 后回退通用下载。此前「import 静默吞 / &amp; 反转义 / 时间对不上=旧记录」三轮判断全是被静默回退误导的误判，已撤回。
- 为何全绿出包两个版本：py_compile 不解析动态名字（运行期才 NameError）；`test_dl_engine.py` HLS 单测直接调 `download_hls` 不经过 `cmd_pan_fetch` 调用处实参求值 → 漏覆盖。属机制缺口（S-02），非孤例。
- 修：①删 `timeout=timeout` 实参，走 `download_hls` 默认 `DEF_TIMEOUT=60`（hls_engine.py:25 / dl_engine.py:32）；②新增 `verify/undefined_check.py` 静态闸，只拦 `undefined name`、忽略 unused/placeholder 历史债，纳入 claim C2 与出包前置。
- 机检：undefined闸 PASS(3文件无undefined)、py_compile OK、test_dl_engine 117项、claim_gate 4/4、capability 17/17、panel 13/13、ui_token 绿、apply_sop（MO-16 既有债非本次）、release T5 待出包补。
- 范围：普通文件/夸克/其它平台零改动；只影响 UC 视频 HLS 调用处。
- owner=我 · next=出包后真机重下 `169 4K.mkv`，成功应合并出 mp4；仍失败时新报错必带 `HLS诊断[...]` 或 `HLS未生效:原因`，据文案精确定位 · due=真机确认才落完成态、才写 SOP。

## v0.6.2（2026-12-01 07:28）UC视频HLS分片 IncompleteRead 断点续传根治
- 触发：v0.6.1 真机 07:24 首透 `连接失败:IncompleteRead｜HLS诊断[HLS清单字节:15079; HLS清单头:#EXTM3U…; HLS分片数:26; HLS累计秒:121.0]` —— **坐实 HLS 分支已真正跑通**（清单读取/解析/分片枚举全成功），失败在下载某个 ts 分片时。
- 根因：单个 ts 分片 CDN 提前关闭连接、声明的 Content-Length 未读满 → urllib 一次性 `r.read()` 抛 `http.client.IncompleteRead`。两处读取函数（hls_engine.py `_read_text` / pan_shim.py 内联 `_read`）均无续传，单片抖动即整单失败。1.32GB/26片≈每片50MB，大分片更易触发。
- 修（同源双修）：`_read_text`/`_read` 加按字节断点续传——IncompleteRead 取 `e.partial` 已读字节、下次发 `Range: bytes=N-` 续传、最多3次；server 忽略 Range 返 200 则整体重来防重复拼接；分块读(64KB)降内存；诊断加 `HLS当前片X/Y` 定位失败分片（pan_shim.py:1110 / hls_engine.py:148）。
- 机制补：新增 3 项离线续传自检（partial+剩余拼接 / 忽略Range整体重来 / 续传耗尽明确报错），自检 117→120 项。
- 机检：py_compile OK、undefined闸 PASS、自检120、claim 4/4、capability 17/17、panel 13/13、ui_token 绿、apply_sop（MO-16 既有债）、Gradle rc=0、反解 pyc 验续传字节码入包、release PASS。
- owner=我 · next=出包后真机重下 `169 4K.mkv`，成功应合并出 mp4；仍失败时新报错带 `HLS当前片X/Y`+`HLS诊断[...]`，据片号与文案精确定位 · due=真机确认才落完成态、才写 SOP。

## UC视频HLS进度条恒0%根治 v0.6.3（2026-12-01 07:41）
- 触发：用户 07:41 反馈"一直不会动、看不到进度"。
- 根因：HLS 两处进度 state 写 `DOWN|done|0`（total 恒 0）——hls_engine.py:186/194、pan_shim.py:1146/1153。Kotlin `parseDlState`(MainActivity.kt:409) `pct=if(t>0) d*100/t else 0`，total=0 → 进度条永久 0%；且点下载瞬间预置 `DL|0|1321942272`(MainActivity.kt:1749) 被 HLS 首帧 `DOWN|0|0` 冲成 0。分片其实在下，UI 拿不到 total 算不出百分比。
- 修（同源双修）：`_state_write`/内联 `_sw` 对齐通用引擎契约(dl_engine.py:350/385/393) `DL|done|expected_size`——首帧 `DL|0|total`、分片帧 `DL|done|total`，total 取 play_info.size(真机 465.5MB)；expected_size<=0 保留 total=0（不伪造占比）；DONE 帧不变。百分比为近似值(ts拼接 vs play_info.size 封装差异)，诚实标注不臆造精确值。
- 机制补：新增 2 项离线自检（首帧total>0 / expected_size<=0不伪造），自检 120→122 项。
- 机检：py_compile OK、undefined闸 PASS、自检122、claim 4/4、capability 17/17、panel 13/13、ui_token 绿、apply_sop（MO-16 既有债）；Gradle rc=0 / pyc入包 / release PASS 待出包后补。
- owner=我 · next=出包后真机重下 `169 4K.mkv`，进度条应随分片推进、最终合并出 mp4；若仍 0% 或失败，报 `HLS诊断[...]` 或 `HLS当前片X/Y` 文案定位 · due=真机确认进度可见+下载成功才落完成态、才写 SOP。

## UC视频HLS并发下载提速 v0.6.4（2026-12-01 08:24）
- 触发：用户 08:19 反馈"看到进度了，速度不行"（截图 1%·8.5MB/465.5MB、显示"并发4/4·206"）。
- 根因：HLS 引擎 26 个 ts 分片**串行逐片下载**（hls_engine.py 的 for 循环，download_hls 无 chunks 参数）。截图"并发4/4"是通用下载引擎的 DIAG side-car 残留（MainActivity.kt:396 仅通用引擎写 DIAG），HLS 引擎实际零并发。
- 修（同源双修）：`hls_engine.download_hls` 与 `pan_shim._inline_hls_download` 同源加 `chunks` 并发——并发度钳 1..4（对齐 DL_SPECS max_chunks=4，alist v5.0.18 实证并发过高触发 CDN 412）；各分片写独立 `.segN` 临时文件（无竞态）再按 m3u8 原序拼接（乱序完成仍按序）；ThreadPoolExecutor import 失败自动降级串行（Chaquopy 兼容）；seg 临时文件成功/异常都清理；诊断加 `HLS并发N`；调用点(cmd_pan_fetch:3720)透传 chunks。
- 机制补：新增 2 项离线自检（乱序按序拼接+chunks钳4清理 / chunks=1走串行无标记），自检 122→124 项。
- 诚实边界：并发对单连接限速有效、对整 IP 总限速无效；实际提速需真机对比，不臆造倍数。
- 机检：py_compile OK、undefined闸 PASS、自检124、claim 4/4、capability 17/17、panel 13/13、ui_token 绿；Gradle rc=0 / pyc入包 / release PASS 待出包后补。
- owner=我 · next=出包后真机重下 `169 4K.mkv`，观察速度是否提升、能否合并出 mp4；诊断带 `HLS并发N` 可确认并发生效 · due=真机确认提速+下载成功才落完成态、才写 SOP。

## v0.6.5 · UC视频HLS成功帧鉴权误判根治（2026-12-01 08:31，已出包待真机确认）
- 用户反馈：装 v0.6.4 后「刚开始可以下，下了一点以后跳」红字『登录态已失效或直链鉴权失败…(ok|44035804)』。
- 根因（模式级）：`_is_auth_err`(pan_shim.py:3612) 用裸子串 `'403' in r` 判鉴权，HLS 成功返回 `ok|44035804`（44MB）字节数含 `403` 子串 → 成功帧被误判鉴权失败 → 触发重取链重试 → 再成功又被误判 → 拼成 :3816 自相矛盾文案（括号内明明是 ok| 成功值）。任何字节数含 403/412 的文件全平台通杀。
- 修：①`_is_auth_err` 开头排除 `ok|`/`PAUSE|`/`WEB|`/`QR|` 成功/非下载帧 ②403/412 改单词边界 `\b(?:403|412)\b`（独立 HTTP 码/errno 仍识别、纯数字字节流不命中）③`cmd_pan_fetch` 双保险成功帧直接返回不进鉴权重试。
- 机制补：新增 7 条成功帧误判回归断言（含真鉴权仍识别/429 不判），自检 124→125 项。
- 机检：py_compile OK、undefined闸 PASS、自检125、claim 4/4、capability 17/17、panel 13/13、ui_token 绿；Gradle rc=0 / pyc入包 / release PASS 见下。
- owner=我 · next=出包后真机重下 `169 4K.mkv`，本次成功帧不再被误判、应正常合并出 mp4；若仍失败，报错不再出现自相矛盾的 (ok|…) 括号 · due=真机确认下载成功才落完成态、才写 SOP。

## v0.6.6 · UC视频HLS清单特征诊断（2026-12-01 09:18，已出包待真机取证）
- 用户反馈：装 v0.6.5 下载成功但「刚开始 1G 多 / 下载中 400 多 M / 下好 42M，不对」。三档数字各自来源：1.32GB=文件真实大小；465.5MB=`video_preview.size` 声明；42MB=实际 m3u8 流拼接（44035804 字节）。
- 定性（跨源取证，非臆断）：码率铁证——121s×2.78Mbps≈480p/720p 低清转码流；标注 1.32GB/121s≈87Mbps 才是 4K 原画，差 30 倍。根因链：云取把 `video_preview.url` 当原画 OSS 直链（`UCApi.kt:590`、`UCResolveRepository.kt:135` 硬编码 `isHls=false`），但该视频返回 m3u8 转码流（云取自己 `CloudPreview.kt:52` 注释承认回退链路会下转发码流）；我方取链参数逐项对齐（`pan_shim.py:1237-1244` 无清晰度参数），拿到同样东西。
- 盲区：诊断只留清单头 80 字节，无全文。三种互斥修法（①master多码率选最高变体 ②BYTERANGE字节范围下载 ③单码低清单换取链）不能盲改。
- 修（先取证）：新增 `manifest_features` 纯函数（变体数/BYTERANGE数/分片URI去重/逐片秒min~max）+ `feature_str` 压缩串 + `_write_hls_diag` 写 `.diag` side-car（`DIAG|HLS|片数|并发|0|特征串`，对齐 Kotlin `parseDlDiag` 进度行持续显示）；成功/失败都透出，obs 加 `HLS清单特征`（失败帧红字可见）；清单头 80→200 字节；内联兜底同源内置（不 import hls_engine）。自检 125→129 项。
- 机检：py_compile OK、undefined闸 PASS、自检129、claim 4/4、capability 17/17、panel 13/13、ui_token 绿；Gradle rc=0 / pyc入包 / release PASS 见下。
- owner=我 · next=出包后真机重下 `169 4K.mkv` 一次，把进度行带 `HLS清单特征` 或错误红字带 `HLS诊断[...HLS清单特征...]` 的截图发回；据特征据实选一条根治（master选码率/BYTERANGE/换取链），不动无据部分 · due=拿到清单特征证据才选定根治、真机确认原画下载成功才落完成态、才写 SOP。

## v0.6.9 · 登录失败根因根治 + 登录注册三项优化（2026-12-01 13:45）
- 触发：用户「昨天我注册过，用昨天注册的账号登录进不去，看看啥问题，ABC同意」。
- 诊断（跨源实证，推翻上会话结论）：账号 `lwd203318` 真实存在账本（created 2026-11-29 18:51 CST、salt=c6dd…9b98、inviter=author、inviteCode=I-LWD203318），线上 `me/salt` 返回 200、`login` 对错误密码返回 401 密码错误（账号存在的铁证）。上会话「账号不存在=注册没成功」结论被证伪。
- 真根因（模式排查 B-15）：`交付/signer_fn/account_store.py` 六个账号接口里，register:208/login:245/me:258/invite_seed:159/my_invites:172 五处均有 `str(account).strip().lower()`，唯独 `salt():202` 漏 lower 直接用原始账号拼 `accounts/{account}.json`。用户录屏输入首字母大写 `Lwd203318`，注册时 register 内部 lower 存成 `accounts/lwd203318.json`（成功），今天登录第一步取盐用原始大写拼 `accounts/Lwd203318.json` → 404「账号不存在」，根本没走到 login。实测：`salt(Lwd203318)=404`、`salt(lwd203318)=200`，坐实。
- 修（双保险根治）：①服务端 `salt()` 补 `str().strip().lower()`，selftest 新增第11段4断言（原始小写/首字母大写/全大写+空格命中、不存在仍404），全过；②客户端账号框 `onValueChange` 加 `lowercase`，输入即归一化。两端同口径，旧客户端/新客户端都不会再踩。
- A块：注册邀请码空本地拦截（给获取途径）、「一键填入公开种子码」按钮调 `published()` 自动填、账号不存在文案改准确引导（确认账号名/没注册过切注册填邀请码）。
- B块：超时 connect 15s→8s、read 25s→12s（`AccountClient.kt`）；登录注册分3步进度文案（核对账号/验证密码/登录）+CircularProgressIndicator转圈，onDone 切回主线程。
- C块：登录/注册 FilterChip 自定义 colors（选中主紫底白字、未选中灰底）+🔑/✍️图标+加粗；默认落登录（原默认注册致选错入口）。
- 机检：py_compile OK、selftest全过(含salt归一化4变体)、undefined PASS、capability 17/17、panel 13/13、ui_token 绿、claim_gate 5/5；Gradle rc 待编译。
- 诚实边界：账号密码是否输对沙箱无法判定（服务端只回 401 密码错误），本次修的是「账号不存在」误报；若真机仍失败且报「密码错误」，则是密码记错、需重置。沙箱无真机，真机登录验证待用户确认、确认前不写 SOP。
- owner=我 · next=出包后真机用 `Lwd203318` 登录验证（应不再报账号不存在；若报密码错误则密码问题另案） · due=真机确认登录成功才落完成态、才写 SOP。

## v0.7.0 · P0登录阻塞解除 + P1一套钥匙（资源搬账号云函数）（2026-12-01 15:20）
- 触发：用户「授权施工」，针对上一轮收拢的一条主线（P0登进去→P1一套钥匙→P2多人同步→P3自动保鲜）。本轮落地 P0 + P1，P2/P3 下期。
- 施工前重大发现（推翻原方案地基）：资源走服务端那条通道 `CloudLedger.kt:19` → 云函数 d8dzrvzdfh（CloudBase PG）实测 `action=posts` 返回 `instance status must be Running...current: Isolated`，PG 实例被隔离且 SDK 无恢复 API，`POST_BACKEND=CLOUD` 会读空+提交报错。账号云函数 ft53p2ehtn（GitHub 私有仓）正常。等价替代：资源搬账号云函数新增 `action=board`，复用服务端 GH_PAT，不碰坏 PG。
- P0（改线上账本）：账号 lwd203318 真实存在，但账本 hash 不是用户坚称密码 Lwd203318 算出的（169候选碰撞全不中）。用 PAT 把 hash 重置为 H("Lwd203318",salt=c6dd…9b98)=381785b2…d1dd7af，改前备份 artifact/lwd203318.before.json（可回退）。线上 login 实测 code=200。可逆边界：备份在手。
- P1 服务端（signer_fn）：新增 `board_store.py`（BoardService：list/post/report_invalid/remove，账号+pwd_hash 自证鉴权、全员共享私有仓 board/、list 内存缓存90s压GitHub API）；index.py 加 `action=board` 分流（免 ADMIN_TOKEN，与 account 同级）；deploy.py 打包清单加 board_store.py。实测暴露并根治一个 bug：release 按 deviceHash 比对导致本人删不掉自己资源（客户端 deviceHash 是 SHA256(deviceId).take16，与账本原始 device 永远不等）——资源条目加 owner 字段、按 owner 判定本人、旧数据回退 deviceHash，selftest 补断言。selftest_board ALL_PASS（鉴权/共享/去重/失效/删除权限/缓存）。已 deploy.py update 部署线上（UPDATE_OK 79d7c57c），线上实测：list读到存量4条、错误hash 401、正确hash发布200、全员可见；测试项已用PAT清理。
- P1 客户端：新增 `BoardClient.kt`（走 action=board，账号+hash 自证零token，fail-closed）；`LedgerStore.kt` 加 `PostBackend.BOARD` 并设为当前（GIT/CLOUD 保留可回退），loadPosts/submit/markInvalid/delete 四处优先走 BOARD；发资源不再读 LedgerBackup.getToken(ctx)。标失效权限随 report_invalid 对任何登录用户开放（修掉旧UI显示但后端拒绝的不一致）。
- 生效链：用户装新版→账号登录（本地存 account+hash）→资源读写自动带这把会话钥匙→全员读写同一份私有仓 board/，零 GitHub token。
- 机检：客户端 claim 4/4、undefined PASS、capability 17/17、panel 13/13、ui_token 绿；服务端 py_compile OK、selftest_account ALL_PASS、selftest_board ALL_PASS。release_check PASS name=0.7.0 code=53。Gradle 8.13 rc=0，classes8.dex 实测含 action=board/BoardClient/report_invalid，APK md5=719d2dec097952c9c659291f3c5edd4b (55MB)。
- 诚实边界：①P0 改的是线上账本 hash，密码现为 Lwd203318（用户坚称），备份在手可回退；②P2 自动刷新、P3 一键测活全覆盖（现仅每条手动标失效走通回传+踢出+同步）、生命周期到期清理，均待下期；③沙箱无真机，多人同步与登录真机验证待用户确认、确认前不写 SOP。
- owner=我 · next=真机验 v0.7.1 瘦身版（两处文案已改、资源分享/标记失效照常）与 v0.7.0 遗留项（账号登录+多人同步）· due=真机确认才落完成态、才写 SOP。

## v0.7.1 · App瘦身全量清理（2026-12-01 16:26）
- 触发：用户「全量看，做app瘦身，那些没用的的和垃圾全清了」，授权项：中间APK直接删 + 出新版。
- 范围纪律：只清 netdisk-app + 交付；520pro 另一生态项目的 pyc/log 不碰（跨项目误删风险）。
- A/B级（文件清理，先移 .purge_staging 快照核验后真删）：66个.bak + 27个.python-backups + 52个__pycache__/.pytest_cache + 18个.build_*.log + 115个未登记中间APK(5.83G)。白名单53个已发布APK按RELEASES.md文件名精确比对、抽查8个md5全符、全部保留。交付目录8.5G→2.8G；APK 168→53；bak 66→0。剩余59个pyc在app/build/python/(Gradle依赖产物、编译重建)、非源码垃圾、保留。
- C级（App内部，源码改动前备份到 artifact/slim_backup 可回滚）：①两处界面误导——MainActivity.kt:1258「请到数据恢复页配GitHub token」改为「请确认已登录，资源走账号云同步」(现POST_BACKEND=BOARD零token)；:4511云端同步开关「换来看全站热度榜与失效库」改为「众包看板暂不可用」(MonitorReporter走webhook.site 2026-11-30到期、fetchBoard仍被调用故保留类但去空头承诺)。②删9个全仓无调用死类：features/{TransferList,StorageUsage,RecentFavorites,BatchOps,AccountSwitch,GlobalSearch}.kt、monitor/HotRanking.kt、core/AdScanner.kt、control/ShareBoard.kt(verify/claims/manifest均无断言/注册)。③删LedgerStore.kt:38 PREF_LEGACY常量、AccountClient.kt:99-112无调用me()。
- 未动（有意保留）：GIT/CLOUD可回退分支(CloudLedger d8dzrvzdfh PG Isolated、真源明示保留)、MonitorReporter/BalanceReporter等有真实调用类、私钥/换机包/账本真源。
- 机检全绿：claim_gate 4/4、undefined PASS、capability 17/17、panel 13/13、ui_token绿、confirmation PASS、paste 4/4、release_check PASS(name=0.7.1 code=54)。Gradle 8.13 assembleDebug --offline BUILD SUCCESSFUL rc=0(1m16s，2处Kotlin warning在findFingerprint既有代码非本次引入)。解包验：9死类dex零命中(TransferList命中系Media3 TransferListener子串误匹配、源码零引用)、新文案入classes3.dex、0.7.1版本串入包。
- 交付：/workspace/交付/知源-v0.7.1-瘦身版-debug.apk md5=ea751e5a9805faa55dcdc8b55fbd6d90 size=53M。
- 三态诚实：清理/编译/入包/机检=真阳性；真机表现待用户确认、确认前不写SOP。
- owner=我 · next=真机验两处界面文案已改+资源分享正常 · due=真机确认才落完成态、才写SOP。

## v0.7.2 · P2自动刷新 + P3一键测活全覆盖 + 到期清理(软删除归档)（2026-12-01 16:45）
- 触发：用户「接着做」+旧进度表，选「三项全做含到期清理」。表内两处界面误导/死代码已在v0.7.1做完(表过期)。
- 关键口径校正：用户原话"失效踢出后再同步更新"=从共享列表踢出，非硬删私有仓。故到期清理按软删除(移出board/进board_archive/保留可回滚)实现，不需"多久算到期"天数规则，也不臆造天数。诚实边界已先报用户。
- 服务端(signer_fn,备份artifact/p23_backup)：board_store.py ①report_invalid 改走 _archive()：条目移出 board/<dev>.json、写 board_archive/<dev>.json(全字段+status=INVALID+invalidAt+invalidBy，可回滚)；②新增 report_invalid_batch(ids)：一次鉴权、去重、命中/未命中分流、批量归档；③list 只读 board/ 故失效条目对全员消失。index.py:_params 白名单加 ids、_board 加 report_invalid_batch 分流(逗号分隔)。selftest_board.py 重写[5][6][7][8]：失效移出列表+归档元数据、批量去重分流、错误hash 401、作者/本人删除仍通，ALL_PASS。deploy.py update 线上 UPDATE_OK 754e5acf；线上冒烟：假hash调新接口→401密码错误(证明op已上线，非op无效)、list通道→200。
- 客户端(netdisk-app,备份artifact/p23_backup/*.p23)：BoardClient.reportInvalidBatch(ids逗号拼接)；LedgerStore.markInvalidBatch + probeAll(suspend/IO逐条PythonBridge probe_alive.judge三态/FAIL收集批量上报/UNKNOWN保留/进度回调切Main)；MainActivity 进入资源tab自动重拉(LaunchedEffect(sub==1))、一键测活按钮(probeBusy禁重入、进度N/M、结果三态统计文案)、手动刷新按钮(scope.launch包withContext)。实现取舍:未用PullToRefreshBox实验API(离线编译风险)，改用进入tab自动刷新+显式按钮，实质满足"能看到别人新发/失效更新"。
- 三态不折叠：probe_alive.judge 200-399=alive、404/410=dead、其余/超时=unknown；仅dead批量踢出，unknown不误删。
- 未动：GIT/CLOUD可回退分支、MonitorReporter等有调用类、私钥/换机包/账本真源、520pro另一生态项目。
- 机检全绿：服务端 py_compile OK、selftest_board ALL_PASS、selftest_account ALL_PASS(回归)；客户端 claim4/4、undefined、capability17/17、panel13/13、ui_token绿、confirmation、paste4/4、release PASS(name=0.7.2 code=55)。Gradle8.13 assembleDebug --offline BUILD SUCCESSFUL rc=0(25s；4处warning: LedgerStore findFingerprint两处+MainActivity Divider两处，均既有代码非本次引入)。解包验 report_invalid_batch/probeAll/runProbeAll/测活完成/一键测活 入dex；board_archive为服务端串不在客户端dex(符合预期)。
- 交付：/workspace/交付/知源-v0.7.2-自动保鲜版-debug.apk md5=606945754a656cb6afc3c33745d52bdd size=54M。
- 三态诚实：服务端部署/编译/入包/机检/线上冒烟=真阳性；一键测活端到端与自动刷新真机表现待用户确认、确认前不写SOP。
- owner=我 · next=真机验 v0.7.2（进入资源tab自动刷新、一键测活显示三态统计并把失效资源从列表踢出、别人发布对方可见）· due=真机确认才落完成态、才写SOP。

## v0.7.3 · P0.75 从机制上修发布闪退 + 以后问题可定位（2026-12-01 17:34）
- 触发：用户反馈点"发布到资源池"闪退、诊断中心③"暂无崩溃栈"，要求"从机制上修，以后出问题可以知道问题出在哪里"。授权"嗯"=同意三层方案施工。
- 诊断实证：录屏28sApp重启无崩溃弹窗+诊断中心③暂无栈→本次非Java异常、是ANR被系统杀；崩溃捕获器(CrashCapture)只抓uncaughtException、天生抓不到ANR。发布链路submitPost()在主线程直接调ledger.submit→BoardClient.runBlocking(IO)+8s/12s超时，阻塞>5s触发ANR。
- ①治本(删主线程阻塞)：six处主线程网络调用全改协程——submitPost/submitDemand/标失效/删除/授权上架(HomeScreen+PostCard)+refresh()，统一 scope.launch+withContext(IO) 后台执行、runCatching异常兜底CrashCapture.record记栈、回主线程更新state；失败不清空表单。
- ②补盲区(ANR自检)：新建AnrWatchdog.kt——后台守护线程每2s往主线程post心跳、连续2次(4s)未推进即判ANR、抓Looper主线程栈+最近慢操作落盘(CrashCapture.recordAnr)，阈值4s早于系统5s杀窗口、只抓Java层栈(诚实边界:native/binder卡死只剩框架帧、靠埋点补语义)。CrashCapture.kt加recordAnr/[isAnr]标志/慢操作环形缓冲noteSlow(≥800ms记最近12条)。BoardClient.call+PythonBridge.call在finally加耗时埋点、不吞异常不改语义。
- ③统一出口：崩溃弹窗与诊断中心③按isAnr区分"检测到上次卡死·主线程栈"/"闪退·崩溃栈"、文案"诊断栈"/"暂无崩溃/卡死记录"。
- 备份：artifact/mechanism_backup(CrashCapture/BoardClient/MainActivity/DiagCenter 4文件)。服务端本轮未改、selftest_board+account回归ALL_PASS。
- 机检全绿：claim4/4、undefined、capability17/17、panel13/13、ui_token绿、confirmation、paste4/4、release PASS(name=0.7.3 code=56)。Gradle8.13 assembleDebug --offline BUILD SUCCESSFUL rc=0(1m9s；7处warning均既有Divider/DiagReport弃用非本次引入)。解包验AnrWatchdog/recordAnr/noteSlow/isAnr/最近慢操作/发布资源异常/检测到上次卡死 全入dex。
- 交付：/workspace/交付/知源-v0.7.3-机制根治版-debug.apk md5=02a42e11c8230f83ce141e5f3b8dfa4d size=53M。
- 三态诚实：编译/入包/机检/服务端回归=真阳性；"发布不闪退"与"卡死自检能落盘"需真机确认(复现原闪退操作应不再闪退；模拟卡死则下次启动弹卡死栈)、确认前不写SOP。
- owner=我 · next=真机验 v0.7.3 发布不再闪退 + 诊断中心③能显示卡死栈(若再卡) · due=真机确认才落完成态、才写SOP。

## v0.7.4 · 资源防绕过三项根治（2026-12-01 18:20）
- 触发：用户「刚发布了一条没看到上架，还有肯定要防绕过，看看问题在哪」+录屏，诊断后「按你说的施工」=授权上一轮给出的 1/2/3 方案（第4条作者白名单留给用户定）。
- 问题1显示 bug（真阳性）：发布已入库（线上原6条 LISTED 含用户刚发那条），但 App 显示"已上架(0)"。根因 `index.py:112` 返回 `{"posts":[...]}`（JSONObject），`BoardClient.kt:71` 旧代码 `data as? JSONArray ?: return emptyList()` 强转失败吞空。修：兼容 optJSONArray("posts")，结构都不符则 fail-closed 抛 BoardException 不静默吞空。属 v0.7.0 BOARD 上线即有的两端口径不一致，非 v0.7.3 引入。
- 问题2服务端无校验（真漏洞）：board_store.post 只验账号+hash+指纹去重，无数额/频次、status 采信客户端、ts 采信客户端、hash 走 GET query 明文。修三项：①status 按 kind 权威生成 STATUS_BY_KIND（网盘/官池 LISTED、书签/需求 SUBMITTED，不信客户端自报）②ts 服务端生成（堵伪造昨天规避配额）③每板块每日配额按账号账本 tier 强制 TIER_QUOTA（BRONZE5/GOLD10/DIAMOND20/STAR无限），按 owner+kind+北京日计数（_epoch_day 与客户端 localEpochDay 同口径），超409；role=AUTHOR/tier=STAR 豁免。
- 问题3凭据面：新增 callPost 走 POST body，post/report_invalid/report_invalid_batch/remove 的 hash 从 GET query 移入 body；GET 仅留 list 只读。request() 抽出统一 GET/POST、P0.75 耗时埋点保留。
- 备份：artifact/antidodge_backup_1796120199（board_store/index/selftest_board/BoardClient 4文件）。
- 机检全绿：客户端 claim3/3、undefined、capability17/17、panel13/13、ui_token绿、confirmation、paste4/4；服务端 py_compile OK、selftest_board ALL_PASS（含[9]五条防绕过断言）、selftest_account 回归 ALL_PASS。部署 deploy.py update 线上 UPDATE_OK(16ed3f6f)、status ACTIVE；冒烟：list 返回 dict+8posts（坐实显示 bug 根因+修复方向）、POST body 假hash→401密码错误（证明新代码上线+body鉴权生效）。Gradle/解包见下。
- 诚实边界：作者授权码离线验签，服务端账号账本无 AUTHOR 字段（注册写死 GUEST/BRONZE），服务端验不了真实作者——官池作者服务端校验需另设账号白名单（第4条，留给用户定）；当前仅 role=AUTHOR/tier=STAR 账本记录可豁免，真实作者账号若账本非该值仍受限，属已知未闭环项。sandbox 无真机，真机确认前不写 SOP。
- 机检/编译/入包/版本：release_check PASS(name=0.7.4 code=57)；Gradle8.13 assembleDebug --offline BUILD SUCCESSFUL rc=0(52s，2处Divider弃用warning均既有代码非本次引入)；解包 dex 验 callPost×1/optJSONArray×3/posts×9/MUTF-8中文"资源列表结构异常"×2"缺posts字段"×1/版本0.7.4×2 全入包。
- 交付：/workspace/交付/知源-v0.7.4-资源防绕过版-debug.apk md5=9051c0f1e6670283b0ac3de4f306b012 size=53M。
- 三态诚实：部署/编译/入包/机检/线上冒烟=真阳性；发布后列表可见+配额409+status打回需真机确认、确认前不写SOP。
- owner=我 · next=真机验 v0.7.4 发布后列表能看到自己那条（已上架计数>0）+ 青铜第6条被服务端409拦截 + 书签自报LISTED被打回SUBMITTED · due=真机确认才落完成态、才写SOP；作者白名单规则待用户定。

## P0.64 作者号测试等级切换（test_tier）· 2026-12-01 18:28
- 起因：用户反馈"升级作者号=顶格星耀、都是最高级、测试不方便；现在青铜还能体验哪里有问题"。缺陷根源=作者权益(role)与配额桶(tier)绑在同一个升级动作里，作者号一升级就免配额/免审核，青铜的坑全测不到。
- 方案：账本加可选 test_tier 字段覆盖 tier 做配额模拟；作者权益(role/官池/授权)不看 tier 保留。关键=测试态必须屏蔽作者豁免，否则作者切青铜仍无限、坑复现不了；非法 test_tier 回退青铜 fail-closed 不放大权限。
- 改：board_store.py:99-118 tier 由 test_tier 覆盖、test_tier 存在时 is_author 只认 STAR（屏蔽 role=AUTHOR 豁免）；account_store.py 账本结构兼容（test_tier 为可选字段，无需改 register）；新增 test_tier.py（读写私有仓账本，凭证走 /tmp/.gh_pat 不回显，六用法 bronze/gold/diamond/star/off/只读，off 删字段恢复真实 tier）；selftest_board.py 补[10]三条断言（作者切青铜被拦/off恢复豁免/非法值fail-closed）。
- 验证：py_compile OK；selftest_board ALL_PASS（原9段+新3段）；selftest_account ALL_PASS；test_tier.py 只读冒烟（role=GUEST 真实tier=BRONZE 账本可达）；写通路 bronze→读→off→读 往返验证且零净变化；deploy.py update UPDATE_OK(66d09d60) ACTIVE；线上冒烟 list 返回 dict+8posts。
- 三态：编译/自测/命令往返/部署/线上list=真阳性；作者号切青铜真机复现坑=需真机确认。纯服务端改动，无 APK 版本变更（version.properties 未动，仍 0.7.4/57）。
- owner=我 · next=真机用 `python3 test_tier.py lwd203318 bronze` 复现青铜坑（第6条409/书签待审核），验证后 `off` 恢复 · due=真机确认才落完成态；作者白名单规则仍待用户定。

## 补：test_tier 四档自测对齐（用户「只做了青铜？把等级做全」）
- 起因：用户问是否只做了青铜。实查：命令层四档全支持（test_tier.py LEVEL 四档）、服务端四档配额齐全（board_store.py:24 TIER_QUOTA 5/10/20/10^9），缺口只在 selftest_board.py[10] 只验了青铜一档，黄金/钻石/星耀的配额边界从未机器验证。
- 补：selftest_board.py 加[11]——三个独立账号 tgold/tdiamond/tstar（owner 隔离计数不串味、role 全设 AUTHOR 顺带验测试态对黄金/钻石屏蔽作者豁免/星耀保留），验黄金前10条第11条409、钻石前20条第21条409、星耀连发25条不限；test_tier.py 只读分支加显「有效等级=xx 每日配额=xx条/板块」（配额数 import board_store.TIER_QUOTA 唯一真源不复制 M2）。
- 验证：py_compile OK；selftest_board ALL_PASS（[11]三档边界全绿）；selftest_account ALL_PASS；test_tier.py lwd203318 只读显示「有效等级=BRONZE 每日配额=5条/板块」正常。
- 三态：四档边界自测=真阳性；真机各档复现=需真机确认。board_store.py 本次未改（四档逻辑上一轮已部署上线），纯自测+命令可读性改动，无需重新部署/出包（仍 0.7.4/57）。
- owner=我 · next=真机按档切 test_tier 验对应配额边界（黄金第11条/钻石第21条/星耀不限），验完 off 恢复 · due=真机确认才落完成态。

## v0.7.5 作者专属切档 UI（用户「做啊，这是作者专属」+「五档做全」）
- 起因：用户要在 App 内看到/切换当前有效等级，且限定作者专属。探查关键结论：服务端验不了本机授权码（离线验签、只存本地），但已有作者口令 ADMIN_TOKEN 机制 + 口令输入框可复用；action=board 免 token，故切档 op 必须独立校口令否则任何登录用户可切星耀绕配额。
- 设计：双重门禁——客户端 RoleGate.canEditRules(role) 本机作者码只控入口可见（软），服务端 set_test_tier 强制 ADMIN_TOKEN 校验（真闸门）。五档 bronze/gold/diamond/star/off 全做。
- 改：board_store.py 抽 _effective()（M1 真源，post 与 effective_tier/set_test_tier 共用，测试态屏蔽作者豁免、非法值回退青铜）；index.py _board 加 whoami/set_test_tier、_params 白名单补 tier；BoardClient.kt 加 whoami/setTestTier（POST body）；MainActivity 我的等级卡内 AuthorTierSwitchCard（口令输入+五档按钮+当前有效等级/配额+协程化+异常记栈）。selftest[12] 五档断言。
- 验证：py_compile OK；selftest_board ALL_PASS（[12]五档+非法值）；account 回归 ALL_PASS；机检 claim3/3/undefined/capability17/17/panel13/13/ui_token/confirmation/paste4/4 全绿；deploy UPDATE_OK(a5c337c1) ACTIVE；线上冒烟 set_test_tier 假口令→401、whoami 假hash→401；Gradle rc=0(23s)；解包验 setTestTier/whoami/作者测试档位等全入dex；APK md5 201d5abe955906c20a8d5840d31296ec。
- 三态：编译/入包/机检/部署/冒烟/自测=真阳性；真机作者口令切档全流程=需真机确认。诚实边界：服务端认不出本机授权码持有者，作者身份靠口令。
- owner=我 · next=真机用作者口令在「我的等级」切五档验配额/审核变化 · due=真机确认才落完成态、才写SOP。

## v0.7.6 作者号白名单免口令（2026-12-01 19:05）
- 需求：等级码签发 + 切档都改成"只认作者号、免口令"，一起做；用户强调"定好锚点别做落"。
- 缺陷根因：作者身份靠共享口令 ADMIN_TOKEN，谁拿到都能签/切；服务端账本已有 role 字段却没用。且 lwd203318 账本 role=GUEST——不先设 AUTHOR，白名单空转全 403（最易做落的一处，已抓到并处理）。
- 改：account_store.py 加 require_author() 唯一真源（账号+hash 自证+账本 role==AUTHOR）；index.py 签发分流免口令、台账保留口令、切档 op 去口令闸、加 _author_ledger() 测试钩子；board_store.set_test_tier 作者闸下沉 svc 复用真源；新增 set_author.py 管理脚本并把 lwd203318 设 AUTHOR；客户端 SignClient 加 post()+sign 改账号作者号、BoardClient.setTestTier 去 token、MainActivity 两卡删口令框改账号即凭证。
- 验证：py_compile OK；selftest.py 签发 12 PASS（含非作者403/错hash401）；selftest_board ALL_PASS（含[13]非作者切档403、作者放行）；机检 claim3/3/undefined/capability17/17/panel13/13/ui_token/confirmation/paste4/4 全绿；deploy UPDATE_OK(76f162c1) ACTIVE；线上冒烟签发假hash→401/旧口令→400/切档假hash→401；Gradle rc=0(20s)；解包验作者号免口令/账号即凭证/仅作者号可签发/0.7.6 全入dex；APK md5 cce227709c7b1f2341192f5abaf206f6。
- 三态：编译/入包/机检/部署/冒烟/自测/账本=真阳性；真机作者号免口令签发+切档全流程=需真机确认。
- 诚实边界：作者真源=账本 role（管理员 set_author.py 维护，非用户自助）；台账 action=list 与用户账台 AccountBoardBody 口令本次未动（不在本次范围）；真机确认前不写 SOP。
- owner=我 · next=真机验作者号免口令签发授权码 + 切五档 + 确认 lwd203318 已可签发 · due=真机确认才落完成态、才写SOP。

## v0.7.7 账号作者号免口令收尾（用户「按你的建议做」）
- 做了：用户账台(op=list-users/seed)从 ADMIN_TOKEN 口令闸改 require_author（账号+hash+账本 role=AUTHOR，与签发/切档同真源）；seed owner 用自证账号不信 caller（防挂名）；_account 账本走 _author_ledger() 钩子（生产 GithubLedger/自测 MemLedger 不写真实仓）。客户端 AccountClient 加 post()（hash 进 body）、board/seed 改账号自证；MainActivity AccountBoardBody 删口令框。台账 action=list 保留口令（全局审计无 owner 字段）、注册页作者口令(豁免设备绑定)不动。
- 验证：py_compile OK；selftest.py 17 PASS（新[11-15]账台非作者403/错hash401/作者放行/seed owner 自证）；selftest_board ALL_PASS；机检 claim3/3/undefined/capability17/17/panel13/13/ui_token/confirmation/paste4/4 全绿；deploy UPDATE_OK(e4d04e6e) ACTIVE；线上冒烟账台假hash→401/台账假口令→401；Gradle rc=0(1m30s)；解包验中文文案/0.7.7 入dex；APK md5 5f872f9d62d6a9493bb1f13ea0f08be2(53M)。
-三态：编译/入包/机检/部署/冒烟/自测/账本=真阳性；真机账台免口令+seed+全流程=需真机确认。
- 诚实边界：作者真源=账本 role（管理员 set_author.py 维护，非用户自助）；台账 action=list 仍口令（全局审计）；sandbox 无真机，真机确认前不写 SOP。
- owner=我 · next=真机验账台免口令查账台/生成种子码 + 台账仍可用口令查 · due=真机确认才落完成态、才写SOP。

## v0.7.8 作者入口修复（2026-12-01 20:10）
- 问题：用户反馈「作者号登录找不到切档入口」，截图身份 GUEST。根因——上轮签发/切档/账台服务端鉴权已改账号作者号（账本 role=AUTHOR），但客户端三处入口门禁仍只读本机授权码 role，作者号本机无授权码则 role=GUEST，入口全隐藏；账号卡身份也是注册写死 GUEST 的过期缓存。
- 改：AppShell 顶层 whoami 一次读服务端账本 role（账号+hash 自证只读，失败/未登录 fail-closed=false）得 accountAuthor/accountRole 下传；切档卡(4518)/签发卡(4531)/中台管理卡(3999/4008/4013)门禁统一「本机码 OR accountAuthor」；账号卡当前身份(4921-4923)显示账本真值（whoami 异步回传刷新，登出 acct 空则不同步）。服务端零改动（whoami 已返回 role）。
- 验证：机检全绿 claim3/3/undefined/capability17/17/panel13/13/ui_token/confirmation/paste4/4；Gradle8.13 rc=0(1m7s,2处Divider弃用warning均既有代码)；解包验 whoami/accountAuthor/accountRole/当前身份/0.7.8 全入dex、服务端口令串0(已下线)；APK md5 420bb22dff5c9f1b73158dd2b1434e0b(53M)。
-三态：编译/入包/机检/账本=真阳性；真机作者号登录见入口+切档+签发=需真机确认。
- 诚实边界：账号作者身份由 whoami 账本 role 判定；冷启动首帧账号卡可能短暂显示缓存旧值后刷新（whoami 异步回传）。
- owner=我 · next=真机用 lwd203318 登录验权益页「我的等级」底部见作者测试档位卡 + 签发卡可见 + 身份显示 AUTHOR · due=真机确认才落完成态、才写SOP。

## P0.62 续 · v0.7.9 作者测试档位显示同步（2026-12-01 21:28）
- 问题：用户「切不了」+视频——点档位按钮灰→紫、底部状态行变「有效等级 STAR」，但顶部徽章与「我的等级」页「当前等级」一直显示青铜，看着像没切。服务端实测切档链路正常（切青铜→BRONZE/5条、切回 STAR 成功，账本已还原），缺陷纯在客户端显示口径：两处读本机授权码 tier=Tier.baseOf(role)，不跟服务端 test_tier 走；切档结果困在 AuthorTierSwitchCard 子组件 info 状态，父级拿不到。
- 改（MainActivity.kt）：AppShell whoami 追加读 effectiveTier（仅 r.role==AUTHOR 套用服务端有效档，普通账号回退本机码，fail-closed=null）；新增 roleOfTier() 把 BRONZE/GOLD/DIAMOND/STAR 映射显示 Role（未知回 null 回退）；displayRole=roleOfTier(effectiveTier) ?: role 驱动顶部 LevelBadge(524) 与权益页「当前等级」(4492)；切档 exec 成功 onTierChanged(it.tier) 上抛(5291)，ProfileScreen 回调写回 effectiveTier 实时刷新。功能门禁（canEditRules/canSign/中台）仍用本机码 OR accountAuthor，切青铜只改显示与配额、不夺作者权限。服务端零改动。
- 验证：Gradle8.13 assembleDebug --offline rc=0(1m15s,2处Divider弃用warning均既有代码)；解包 dex roleOfTier×1/displayRole×2/effectiveTier×5 入包；机检 claim3/3 PASS + release_check PASS(name=0.7.9 code=62 三处联动一致)；APK md5 96be263747ded9f2244c51b5278d2591(53M)。
-三态：编译/入包/claim/版本机检/服务端切档实测=真阳性；真机徽章与等级文字跟随=需真机确认。
- 诚实边界：显示档位仅作者号套用服务端测试档，普通账号仍按本机码；切档不改功能门禁；sandbox 无真机，真机确认前不写 SOP。
- owner=我 · next=真机用 lwd203318 登录后点「青铜」，验顶部徽章与「当前等级」同步变青铜、点「恢复」变回星耀 · due=真机确认才落完成态、才写SOP。

## P0.62 续2 · v0.7.10 统一测活入口+可视化+人工复核闭环（2026-12-01 22:36）
- 用户诉求链：8条/显示2条对不上→无法判定2条在哪→卡片要能看出测活状态好删→链接要能点开人工判真假→网盘和网站测活标准是否一样→探源司标准够不够→网盘覆盖太少→同意按优先级一次做完+统一入口（新增判据/分类不从头来）。
- 根因：判活跑端侧 probe_alive.py 单一 HEAD 8s，网盘/网站共用一套、无分类，alive_rules.json 写了没读；probeAll 逐条结果用完即弃，UNKNOWN 只计数不写回，卡片无测活标记——2条无法判定混在已上架里肉眼分不出；测活判不了真假失效，人工看完无写回通道。
- 施工（A→B→C 一次做完，锚点逐条落地）：
  - A1/A2 服务端：新增 signer_fn/probe_engine.py provider 注册表（PAN_DOMAINS 9家/JUDGES 三判据/_route 三路，新增网盘加一行、判据注册函数、分类改路由）；index.py 加 action=probe（账号+hash 自证，items≤50，judge_batch 并发8）；三态铁律看不懂归 unknown 永不误判死。
  - C2 服务端：board_store.py 加 restore()（归档移回主列表+按 kind 恢复权威 status+清失效元数据+清缓存）+ archived()（list 不读归档，单独暴露复核入口）；index.py 加 board op=restore / op=archived；owner/作者校验复用 remove 口径。
  - B1 客户端：BoardClient 重构 callPostAction 支持非 board action，加 probe()/archived()/restore()；LedgerStore 加旁路 SP key probe_results（ProbeRecord 逐条三态+中文死因，不动云端8字段），probeAll 改调云函数（失败 fail-closed 全 unknown 不改资源），加 loadProbeRecords/saveProbeRecords/archived/restore。
  - B2/C1/C3 UI：AppShell 加 probeRecords/archivedPosts/probeFilter 三态，refresh/首屏/测活完成同步拉取；PostCard 加三态角标（存活🟢/失效🔴/无法判定🟡+死因）、「打开」按钮（正则提 http(s) URL+ACTION_VIEW+resolveActivity 回退）、归档卡「恢复上架」；列表统计行可点筛选（全部/存活/无法判定/失效）+异常置顶分组+已归档分组；probeAll/restore 写 AuditLog 留痕。
- 验证：probe_engine 路由5类/分类6态/batch顺序全绿；selftest_board [14] restore 七项全绿（owner恢复/bookmark回SUBMITTED/非owner403/作者放行/归档无此id404）；selftest.py ALL_PASS；Gradle8.13 rc=0(59s)；解包 dex ProbeResult×19/K_PROBE_RESULTS×1/loadProbeRecords×4/archived×14/restore×125/resolveActivity×4；claim3/3 PASS；APK md5 71ab0fe2b651ab535560d4f4cf4f827f。
- 顺手修 verify/claim_gate.py 版本排序 bug：字典序把 v0.7.9 当最新（字符9>1），改语义版本 tuple 排序，否则每次验错版本。
- 三态：编译/入包/自测/机检=真阳性；真机卡片角标/筛选/打开链接/恢复闭环 + 云函数判活真实准确率=需真机+部署确认。
- 诚实边界：云函数判活需部署 probe_engine.py+index.py+board_store.py 后才生效（端侧 probe_alive.py 保留但 probeAll 已不依赖）；判活是概率判断（NIST 87.6%~93.4%），三态+人工兜底是正解不是妥协；sandbox 无真机，真机确认前不写 SOP。
- 云函数部署（2026-12-01 晚）：deploy.py 打包清单补 probe_engine.py（否则线上 import 失败），deploy.py update rc=0（UPDATE_OK 98a507f3），status=ACTIVE。线上验收全通：action=probe 三路判据（web 需登录/pan 百度404/tail 人工复核）、board op=archived 返回200、op=restore 不存在id→404"归档中无此资源"、错hash→401"密码错误"、鉴权与业务错误口径正确。触发URL https://1540733190-ft53p2ehtn.ap-guangzhou.tencentscf.com。
- owner=我 · next=真机用作者号测活，验「无法判定」卡片角标+死因、点「打开」能进浏览器、统计筛选下钻、假失效「恢复上架」真回列表 · due=真机确认才落完成态、才写SOP。
- v0.7.11（2026-12-02 凌晨）：真机验收反馈两处修复，已交付 APK。①「没看到恢复上架按钮」根因=线上归档 0 条→归档案整块不渲染（实测 ARCHIVED count 0，主列表 8=6 LISTED+2 SUBMITTED）。改：归档区常驻显示+引导文案；测活异常卡片加「确认正常」就地复核（点开链接看过是假失效后清异常角标，只改本地旁路不动云端/不占配额+AuditLog）；恢复按钮语义不变（归档卡片才有，owner/作者校验服务端）。②「请求打开百度网盘」提示=百度网页自己弹的 deep link 确认，纯浏览器 ACTION_VIEW 绕不开。改：NetDiskLink 按 host 映射 12 家网盘 App 包名，setPackage 直连指定分享页跳过浏览器确认框，未装回退浏览器；Manifest queries 包可见性（数字段包名改 browsable intent）。gradle rc=0/dex 验 6 关键字入包/claim 2/2 PASS/md5 92216171。
- owner=我 · next=真机验 v0.7.11：①点网盘卡片「打开」直接进百度/UC 网盘 App 指定页、不再弹「请求打开」确认框 ②测活异常卡片点「确认正常」角标消失 ③标失效一条后进「已归档」区见「恢复上架」按钮并可救回 · due=真机确认才落完成态、才写SOP。
- v0.7.12（2026-12-02 凌晨）：真机反馈「卡片太占位置 + 如何知道谁分享」。①紧凑化：元信息 weight(1f) 与 6 按钮争宽被挤成竖排撑高约 280px——元信息挪出 Row 独立全宽单行（maxLines=1）、链接正文压单行、按钮 contentPadding 6dp，降到约 90px。②分享者：查实服务端已透传 owner（board_store.py:167 存 lower 账号、list() 透传无过滤；线上 8 条中 5 条带 owner，3 条旧数据无值降级不显示），服务端零改；客户端 Post 加 owner 字段+双端解析+元信息行「by 账号」，作者全显/普通用户 take(2)+*** 脱敏，作者标志 AppShell→HomeScreen→PostCard 下传。gradle rc=0/dex 验 ownerText×3/accountAuthor×5/contentPadding×16/claim 2/2 PASS/md5 8f54a4d3。
- owner=我 · next=真机验 v0.7.12：①卡片是否紧凑（约 90px、一屏 5-6 条、元信息不再竖排）②作者号登录卡片元信息显示「by lwd203318」完整账号、普通用户看脱敏尾号 · due=真机确认才落完成态、才写SOP。

## P0.62 续3 · v0.7.13 首页资源板块重设计（2026-12-02 05:17）
- 用户诉求链：首页凌乱→云盘板块好看→连出 11 版效果稿→最终定第 11 版（去健康度面板、数据融进别处）→「施工」。
- 施工（纯 Compose UI 重排，数据结构/服务端零改动）：①资源 tab 角标——二级 tab「资源」带资源总数 resCount（posts 非 DEMAND 计数），统计融进入口；②状态 chips——原「测活 全部N 存活🟢N 无法判定🟡N 失效🔴N」TextButton 行改带色点+计数胶囊（全部/存活/待复核/失效），去「测活」字样与独立面板，probeFilter 下钻不变；③卡片视觉——按网盘 host 取彩色渐变图标块（夸/百/阿/123/115/网/官/资）+资源名做标题，状态胶囊 emoji 改色点，unknown 中文死因保留独立小字行（三态诚实），分享者 by 账号/打开/复制/确认正常/恢复/标失效/删除全部保留。
- 验证：gradle8.13 assembleDebug --offline rc=0(45s，2处 Divider 弃用 warning 均既有行)；解包 dex resCount×2/kindIco×2/stateLabel×2/待复核×1（中文源码注释不进 dex 属正常）；claim 3/3 PASS；release_check PASS(name=0.7.13 code=66)；APK md5 ca5e430d6e0b65aec62307cceb5760a1(53M)。
- 三态：编译/入包/claim/版本机检=真阳性；真机视觉与交互=需真机确认。
- 诚实边界：健康度面板从未落地代码（仅效果稿设计元素），本版确认不新增；彩色图标块按 host 关键字匹配，非穷举域名走通用「资」图标；纯 UI 改动不触碰测活判据/云端 schema/权限。
- owner=我 · next=真机验 v0.7.13：①资源 tab 是否带总数角标、状态 chips 是否带色点计数且点击能筛选 ②卡片是否彩色图标块+资源名标题+状态色点、失效卡片死因小字是否在、by 账号与打开/复制/恢复是否照常 · due=真机确认才落完成态、才写 SOP。

## P0.64 · v0.7.14 下载能力完整打通（2026-12-02 11:45）
- 用户诉求链：近 6 轮调研云取（YunGet/TurboDL）→ 定「保原生 + 统一入口 + 注册式扩展」路线 → 出 v3 综合方案 →「同意，施工纪律：定锚点、按步骤、每步沙箱跑通才落 app、列真机验证、不制造通道、遇问题先去云取取证」。
- 施工（P0-1→P2 八锚点全做完，每步沙箱验证）：
  - P0-1 统一门面 `control/PanDownload.kt`（ParsedShare/DirectLink/DownloadResult 契约 + Mode GUEST/LOGIN/TRANSFER + Engine PYTHON/TURBODL；parse/resolve/coverage 薄包装，复用现成 PythonBridge.call/DL_SPECS，不新造通道）；`HistoryStore.HistoryItem` 加可空 mode/engine（向后兼容，老记录 optString 空→null 不显示）。Python 加 cmd_pan_parse/cmd_pan_resolve/cmd_pan_coverage 三薄包装。
  - P0-2 游客取链 `_guest_share_dlink`：照云取 QuarkApi.kt:496-535 getGuestShareDownloadLink——复用 pan.py 现成 sharepage/token→detail→download 四步，用 http_get_cookie_aware 捕获响应 Set-Cookie 的 __pugs 回带 CDN（缺它 412），不传账号 Cookie；GUEST_MAX_BYTES=50MB，23018/31001 三态映射。
  - P0-3 补 123/115：123 结构化 file_ref（_ref_obj 支持 JSON）+ 五参数 body（ShareKey/FileID/S3KeyFlag/Size/Etag）+ 双形态 base64 直链解码（_123_decode_url，云取 Pan123Api.kt:805）；115 走 proapi 电脑端加密通道，port 云取 Pan115Crypto.kt 为独立 `pan115_crypto.py`（RSA modPow+XOR+base64，零第三方、零 AGPL），失败回退 webapi。139/光雅/蓝奏/优享 4 家强依赖真机凭证/JS 引擎，沙箱无法端到端，保留现成端点+明确 ERR，列待取证。
  - P0-4 dl_engine 加 `sha256_file()` 纯函数 + download(expected_sha256) 可选内容校验（默认空向后兼容）；TurboDL 本地 m2 无离线包且 --offline 构建，按方案降级——Engine.TURBODL 接口预留、不引第三方。
  - P1-1 UI（克制）：卡片操作行加紫色「下载」按钮（parse→resolve GUEST→直链下载）；资源 tab 顶部加可折叠统一下载面板（粘贴框+游客/登录模式+覆盖度读注册表）；DownloadService 加 ACTION_START_DIRECT 直链模式（复用 dl_engine，不新造引擎）；HomeScreen 加 downloadDirect 执行入口（复用 downloadFile 去重/历史/前台服务模式，内联 destOf 哈希避免局部函数前向引用）。首页排版保持 v0.7.13 不动（未真机验收不叠加未验证改动）；群聊无本地数据源（ImHub 内存+云端），搜索不造假。
  - P1-2 HistoryBody 详情多一行「来源·引擎」（guest→游客/login→登录态/transfer→转存，turbodl→TurboDL 否则自研），老记录空值不显示，只存本机口径不变。
  - P2 收尾：gradle assembleDebug rc=0；解包 dex11 关键字全入包；app.imy 验 pan115_crypto.pyc 入包；claim 6/6 PASS；release_check PASS(0.7.14/code67)；APK md5 f168e00f85f468e2f4ebd3fe18b0fa03(55M)。
- 三态：编译/入包/claim/版本机检/115 crypto 单测/游客 fail-closed/123 解码=真阳性；真机下载（游客取链 50MB 边界、123/115 真链、卡片下载、面板下载、历史来源引擎行）=需真机验证。
- 诚实边界：AGPL 红线守住（未接云取 :core，115 crypto 为独立实现）；引擎不是瓶颈故取链排引擎前；不制造通道（全复用现成门面/注册表/服务）；云取 download 接口路径/参数经取证 QuarkApi.kt 坐实；TurboDL 无包不硬塞。
- owner=我 · next=真机验清单（见交付回复）：①游客粘贴夸克链接≤50MB 能否下、超限是否清晰提示 ②卡片/面板下载是否真下 ③登录态 123/115 取链（需各网盘登录凭证）④历史来源/引擎行显示 ⑤覆盖度列表 ⑥首页排版未动仍为 v0.7.13，确认是否维持 · due=真机逐条确认才落完成态、才写 SOP；139/光雅/蓝奏/优享待真机取证补参数。

## v0.7.15 遗留三项一次做完 + 4 家取链补全（2026-12-02 13:05）
- 触发：用户「都做，一次性做了给真机验机条目」。实查 hook 锚点（P0.62 三项根治：签到归零/返回/拖动）为过期条目——三项代码全在（CheckInLoadFailed/localEpochDay/AppNav/PageNavBack/graphicsLayer），PROGRESS:366 有交付记录。故"都做"响应的是 v0.7.14 交付末尾列的遗留：首页排版接着改、搜索(资源+群聊)、4 家取链补参数。
- 施工（按施工纪律：定锚点、每步沙箱跑通才落 app、遇问题先去云取取证、不制造通道）：
  - ①首页排版：资源 tab 顶部加常驻搜索卡（v15 效果稿「搜索资源与群聊」+ 范围切换 trailing chip），输入即过滤下方列表（matches 复用 query，不新造搜索通道）。
  - ②搜索扩资源+群聊：公告搜索页加范围 chips（全部/资源/群聊）+ 结果分组；群聊命中从 ImHub.loadChatHistory(100)（云端账本 CHAT 历史真实数据源）IO 拉取按 query 过滤，未连接广场如实提示；matches 在"群聊"范围返回 false 不混资源。群聊本地无持久化消息，命中范围=云端已存历史，不造假。
  - ③4 家取链（云取取证报告 + 云取源码逐指令 port，全复用 _pan.http_get/DL_SPECS）：蓝奏 acw_sc__v2（40 位 arg1→位置表重排→mask XOR）+ downprocess 参数双路解析（data 对象/固定变量名）；139 AES-CBC body（IV 前置+PKCS7，密钥 PVGDwmcvfs1uV3d1）+ Authorization 解 pc:账号:authToken + dlFromOutLinkV3→redrUrl；优享 AES-ECB 时间戳（密钥 lanZouY-disk-app）+ appToken/uuid；光雅设备签名/captcha 盾未入 dump → 保留明确 ERR 不假绿。
  - 加密：新建 pan_aes.py 纯 Python AES-128/192/256 ECB/CBC（零第三方；Chaquopy 只有 pypdf，装不了 pycryptodome），FIPS-197（AES-128 向量 69c4e0d8…/192/256）+ NIST SP800-38A CBC（7649abac…）+ PKCS7 self_check 全过。
- 验证：gradle8.13 assembleDebug --offline rc=0(1m10s，2处Divider弃用warning均既有行)；Claim 5/5 PASS；release_check PASS(0.7.15/code68)；解包 dex 验 searchScope×4/loadChatHistory×6/chatHits×4/ImHub×35 + 中文「搜索资源与群聊」×2，app.imy 验 pan_aes.pyc(20329B)/pan_shim.pyc 入包；py_compile 3 文件 OK；pan_shim self_check PASS（12 平台注册表不变）；蓝奏 acw_sc__v2 向量 d2c71865…/139 AES 往返/优享时间戳 32hex 离线全过。APK md5 144075bd4bc895ac4942c51a9038c20f(55M)。
- 三态诚实：编译/入包/claim/版本机检/全套机检(undefined/capability17/panel13/ui_token/confirmation/paste4)/算法离线向量=真阳性；4 家端到端下载、群聊搜索真机命中、资源 tab 搜索卡视觉=需真机确认。
- 诚实边界：139 coID（列目录 Step1）/蓝奏文件页结构与提取码/优享 appToken+uuid 强依赖真机凭证，沙箱只落地算法与参数构造，端到端列真机取证；光雅未取证明确 ERR；下载历史上云（P1-3）涉隐私本轮仍未做、需单独点头；首页 v0.7.13 卡片视觉未动（仅加搜索卡，用户此前批"越权做卡片视觉"，本轮克制不碰）。
- owner=我 · next=真机验：①资源 tab 顶部搜索卡输入能否过滤列表、范围切换（全部/资源/群聊）是否正常 ②公告搜索页群聊命中是否拉到真实历史、未连接广场是否如实提示 ③登录态蓝奏（提取码分享页）能否取链、139（需 coID+Authorization）、优享（需 appToken+uuid）逐家取证 ④光雅下载是否明确 ERR 不假绿 · due=真机逐条确认才落完成态、才写 SOP。

## v0.7.16（2026-12-02 13:47）搜索入口去重：砍公告搜索，群聊搜索接入资源 tab
- 用户指令：「资源里面有搜索，公告里面也有搜索，把公告里面的搜索砍了」+「群聊接搜索接进去资源里面」。
- 改动（MainActivity.kt 纯 UI/结构）：①公告 tab 三胶囊（公告/搜索/反馈）→两胶囊（公告/反馈），noticeTab 默认 0、进公告 tab 重置 0；②删公告搜索页整块（原 1454-1514），反馈索引 2→1；③群聊命中展示搬进资源 tab 搜索卡下方（searchScope 含群聊且 query 非空展示，matches 在群聊范围恒 false 故资源列表隐藏、此处独占），未连接广场如实提示；④温馨提示「搜索」文案改指资源 tab。
- 未做（诚实）：测活统计与列表不同步（probeMsg 独立 loadPosts vs UI posts 两次调用实例）本轮未动——用户本轮只点名砍公告搜索，已给诊断+理清方向待点头，不越权连带改；卡片视觉未碰。
- 验证：gradle rc=0（51s，2处Divider弃用warning均既有行）；claim 4/4 PASS；release_check PASS(0.7.16/code69)；全套机检绿（undefined/capability17/panel13/ui_token/confirmation/paste4）；解包 dex 验 noticeCaps×1/chatHits×4 + 中文「群聊 · 」×1「无匹配群聊消息」×1 入包。
- 交付：/workspace/交付/知源-v0.7.16-搜索去重群聊入资源版-debug.apk，md5 26e34a8d43e1ce40936e458e7c49d158，55,122,451 bytes。
- owner=我 · next=真机验：①公告 tab 是否只剩公告/反馈两胶囊、默认落公告页 ②资源 tab 搜索卡切「群聊」范围输入关键词，是否展示云端账本真实群聊命中、未连接广场是否如实提示 ③资源 tab「全部」范围是否资源+群聊分组都在 · due=真机逐条确认才落完成态、才写 SOP。

## v0.7.17（2026-12-02 13:52）测活同源根治 + 资源 tab 分区去重
- 用户指令：「施工」=确认上轮「测活统计8条 vs 列表0条」诊断的三点定案（同源/分区/空态）。
- 改动（MainActivity.kt 纯 UI/状态，不碰卡片视觉）：①同源——取消独立测活统计文案（原「共N条/存活N/失效踢出N/无法判定N」→「测活完成，列表已更新」），胶囊/列表统一从 posts+probeRecords 派生；关键：5 处 loadPosts 失败不再 getOrDefault(emptyList()) 清 0，改失败保留上次数据（fail-closed），这是「测活说8条列表全0」的真正根因；②分区——发布表单（三胶囊+分享框+资源名+指纹/提取码/净化+发布按钮）收进 publishOpen 折叠卡默认收起，数据区置顶，下载保持折叠；③空态——posts 空且无 query 且无错误显示「云端暂无资源·请先登录」。
- 未做（诚实）：真机 posts=0 确切触发点沙箱无法判定（reload失败/换账号/云端空），已机制级改为失败保留不清 0；卡片视觉未碰。
- 验证：gradle rc=0（18s，2处Divider弃用warning均既有行4714/4931）；claim 4/4 PASS；release_check PASS(0.7.17/code70)；全套机检绿（undefined/capability17/panel13/ui_token/confirmation/paste4）；解包 dex 验 publishOpen×4 + 中文「测活完成，列表已更新」×1「云端暂无资源」×1 入包。
- 交付：/workspace/交付/知源-v0.7.17-测活同源与发布折叠版-debug.apk，md5 043d11263e77c63a487a39fbe46c33bd，55,122,451 bytes。
- owner=我 · next=真机验：①测活后列表是否不再全0、胶囊计数与列表是否一致 ②断网/未登录时刷新是否保留上次列表并显示历史读取失败而非清零 ③发布表单默认收起、点「＋发布资源」展开、数据区置顶是否正常 ④posts空时是否显示「云端暂无资源」· due=真机逐条确认才落完成态、才写 SOP。

## v0.7.30 锚点 · E4 从探针切 native 真下载（2026-12-02 23:15，用户真机六环全绿图 + 「切 native 真下载」）
- 触发：真机图 E1–E6 全 PASS，但 E4 自标「下载仍走 Python 引擎兜底」parity_verified:false——native 只验探针。用户确认切真下载。
- 取证（子代理，报告 `/workspace/交付/云取native下载JNI取证报告.md`）：so 导出 18 个 JNI 符号全实证；最小下载路径=4 方法：nCreate`([BIIJI)J`、nSubmit`(J[B[B[B[B[[B[[BIJII[[BIII[B)J`、nQuery`(JJ)NativeSnapshot`、nDestroy`(J)V`。NativeSnapshot 字段 counters[14]/message/sha256，state counters[2]（6=完成/7=失败/8=取消），downloaded[5]/total[4]。落盘实证=Java 只传目标绝对路径 UTF-8，native 直接写文件，Java 层零 FileOutputStream。
- 施工四锚点（每步沙箱编译过才落）：① NativeBridge.kt 补 4 个 external 声明 + NativeSnapshot 类（@JvmField 字段名精确）；② TurboDlNative 加 downloadBlocking（create→submit→query 循环写 state 文件→destroy，三态诚实）；③ DownloadService 加 EXTRA_ENGINE 分支，turbodl 走 native，成功复用 saveToDownloads+历史回填零改；④ PanDownload.submit 加 engine 参数（默认 PYTHON 向后兼容首页），工坊链接下载传 TURBODL，E4 文案改 native 真下载。首页下载保持 Python 不动（用户此前批越权改首页）。
- 施工实际：① NativeBridge 改 object+@JvmStatic 补 4 external + NativeSnapshot；② TurboDlNative.download() 真执行器（create→submit→query 循环写 state→destroy，三态带 cause）；③ DownloadService EXTRA_ENGINE 分流；④ PanDownload.submit engine 参数（默认 PYTHON），工坊传 TURBODL。
- 验证（已跑）：gradle rc=0（Gradle 8.13；首两轮 Kotlin 控制流编译错 Any/Unit 已修——try 语句化+分支 return+不可达兜底）；解包 dex androguard 精验 NativeBridge 5 个 native 方法签名入包（nCreate`[BIIJI`J / nSubmit 16 参 / nQuery`JJ`NativeSnapshot / nDestroy`J`V / nCapabilities）；so 18 JNI 符号；claim 4/4、release_check 0.7.30/code83 三处联动 PASS。
- 交付：/workspace/交付/知源-v0.7.30-native真下载版-debug.apk，md5 c8a62ae97e5063543565d0b6e8e20a4d，76,240,862 bytes。
- owner=我 · next=真机逐条验：①工坊链接下载 quark/123/115 走 native 真下到公共 Download/（看 E4 不再显示 Python 兜底）②中台下载历史 engine=turbodl 回填 ③失败三态带 cause（非假绿）④首页下载仍 Python 不受影响 · due=真机 native 真下载成功才落完成态、才写 SOP；sandbox 无真机部分已诚实标注。

## v0.7.31 锚点（2026-12-03 00:05，真机回传「工坊过了为何中台没下载」）
- 真机现象：工坊 E1-E6 全 PASS，但中台下载历史记 `引擎 TurboDL · 失败：native 下载失败 code=11 msg=`。工坊 PASS 是链路节点展示（探针/入队/历史写入），非下载成功；下载在 DownloadService 异步执行，失败如实回填历史。
- 取证（子代理，报告 `/workspace/交付/云取native错误码11取证.md`，26 条正文 20 有出处）：① errorCode 在 dex 不解释，11 是 native 原始码（dex 无码表、so 符号裁剪，td 自定义码精确语义未取证）；②**msg 空真因 = NativeSnapshot 两个 String 参数顺序写反**——云取 dex 构造器 smali `iput v2→sha256 / v3→message`，so nQuery 的 NewObject 按位置传 `x4=sha256/x5=message`，我方 v0.7.30 写成 `(counters,message,sha256)`，真实 curl 错误文本落进 sha256、message 读到空串；③错误文本来自 curl_easy_strerror（so 内编入 libcurl 8.23.0 实证）。
- 修：NativeBridge.NativeSnapshot 字段顺序改 `(counters,sha256,message)`；TurboDlNative 失败上报补 `http=counters[11]` + `sha256` 前16位（拿到 403/200 区分过期 vs 服务器异常）。版本 0.7.31/code84。
- 未做（诚实）：code=11 的 td 枚举定义、真机 httpStatus、直链有效期仍未取证；修好字段后真机读真实 msg 再分流，不盲改 URL/header。
- 交付（2026-12-03 00:21）：gradle 8.13 rc=0（BUILD SUCCESSFUL 51s）；出包 `/workspace/交付/知源-v0.7.31-错误文本诊断版-debug.apk`（md5 73e4ec70fa9bb62e7c1feb4cc166c4ef）； dex 精验 NativeSnapshot 三字段入包（classes9.dex）、claim 3/3、release_check 0.7.31/code84 三处联动 PASS；RELEASES 行 md5 回填。构造器 bytecode 逐指令解析因工具 API 报错未取，字段顺序以源码+三方交叉取证报告为准。
- owner=我 · next=真机重跑读 `code/http/msg` 真实文本 → 按文本分流修复 · due=真机 native 真下载成功且历史显示成功才落完成态。

## v0.7.32 锚点（2026-12-03 00:40，真机回传 code=11 http=0 msg=Server identity verification failed）
- 真机文本（截图 00:41）：`失败: native 下载失败 code=11 http=0 msg=Server identity verification failed sha=`；http=0 说明 TLS 握手阶段就失败、请求未发出，不是链接过期。v0.7.31 修字段顺序后读到了真实错误串，验证有效。
- 取证（子代理，报告 `/workspace/交付/云取TLS证书校验失败取证.md`，18 条有出处 / 6 项诚实标推断未取证）：① SO 反汇编 `td_engine::run()` 0x5aec0c 实证 code=11 与该错误串同址赋值（偏移 0x1cccdb 串长 35）；② 云取 `Network.encoded()` 8 项实证第4项=caBundle=AndroidCAStore 系统根证书导出 PEM 到 filesDir/native-system-ca.pem、传【路径】字节（g0.j() 实证，非内容）；③ 第13参=`httpVersion|(insecureTls?0x100:0)`，生产 trustAllCerts=false 强制校验，靠 caBundle 通过；④ 云取走 nSubmitHttp 24 参但第12/13参 ABI 与 nSubmit 一致。
- 修（TurboDlNative.kt）：① 加 `systemCaBundle(ctx)` 照云取 smali 导出系统根 PEM；② network 8 项从全 null 改空串字节（云取默认非 null，§2.3），index3 塞 CA 文件路径；③ 第13参保持 0（保留证书校验，不开 insecureTls 避免中间人）。版本 0.7.32/code85。
- 未取证（诚实）：native 把 network[3] 当路径还是内容（云取传路径为实证，照做）、quark 证书链是否落在 Android 系统根覆盖范围（若非公开 CA 签约则方案 A 也会失败）。真机若仍失败，下一步兜底第13参改 0x100（insecureTls，带中间人风险）。
- 交付（2026-12-03 01:03）：gradle 8.13 rc=0（BUILD SUCCESSFUL 56s；中途一次编译错 TurboDlNative.kt:122 表达式体 return → 改块体函数）；出包 `/workspace/交付/知源-v0.7.32-CA证书修复版-debug.apk`（md5 87aba7e6b1113ba9b2c8e1cfcf75b4f4）；claim 3/3、release_check 0.7.32/code85 联动 PASS；RELEASES md5 回填。
- 真机（2026-12-03 10:01，截图 1000020527/0528）：**v0.7.32 TLS 修复生效，native 真下载成功**——弹窗「已下载完成，保存在本机下载目录」，文件落 /storage/emulated/0/Download/，历史 engine=turbodl、state=完成。CA 方案 A 通过，无需兜底 insecureTls。但**文件名错**：落盘 `f659ad1aae68`（shareId hash）、格式 `*/*`，云盘真实名是「九年级（上）英语Unit 1 Section A（1a-2d）分层练习（人教版）.pdf」（636KB）。
- v0.7.33 锚点（文件名根治）：根因 detail items[].file_name 已拿到却只返回三元组 (url,headers,size)，UI 拿 shareId 当 name。修 4 处：① _guest/_login_share_dlink 返回四元组带 fname；② cmd_pan_resolve payload 加 name；③ DirectLink+decodeLink 解析 name；④ UI submit 用 dl.data.name 回退 shareId（MainActivity.kt:3963）。mimeOf 按 .pdf 扩展名自动出 application/pdf，格式 */* 一并解决。版本 0.7.33/code86。
- 交付（2026-12-03 10:06）：gradle 8.13 rc=0（BUILD SUCCESSFUL 1m26s）；出包 `/workspace/交付/知源-v0.7.33-文件名修复版-debug.apk`（md5 7174933a887951fc0301aa8a43012b13）；Python py_compile OK、源码 payload 第4087行 `'name': name` 已入链、claim 3/3、release_check 0.7.33/code86 联动 PASS；RELEASES md5 回填。
- 备注：Python 走 Chaquopy 编进 dex 非 assets（APK 内无独立 pan_shim.py 属正常），name 契约由源码 + py_compile + claim 三重保证。
- owner=我 · next=真机重跑确认落盘用真实 pdf 名、格式 application/pdf、中台历史名正确 · due=真机文件名与格式均正确才落完成态。
- v0.7.34 锚点（原生分享）：用户要「安卓原生+微信+云盘分享能力不丢失」。做能做的——OpenWithSheet 三卡并列（📱系统应用原样保留 / 📤分享新增 / ℹ️查看详情），分享走 ACTION_SEND+createChooser 弹系统面板（微信/QQ/微博/钉钉）。API29+ mediaUri=MediaStore content:// 直分享；低版本绝对路径经 FileProvider（新增 res/xml/file_paths.xml + manifest provider，authority=${applicationId}.fileprovider）转 content://。云盘私有后端能力（公开链接/加密链接/发送到电脑）依赖其账号后端，知源无此云接口，未做已告知。版本 0.7.34/code87。
- 交付（2026-12-03 10:47）：gradle 8.13 rc=0（BUILD SUCCESSFUL 56s）；出包 `/workspace/交付/知源-v0.7.34-原生分享版-debug.apk`（md5 389ce9e436d859ff5cd60b521207b7eb）；解包验 file_paths.xml 入包、源码 ACTION_SEND/createChooser/getUriForFile/onShare 落点齐；claim 4/4、release_check 0.7.34/code87 联动 PASS；checkScroll MO-12 PASS；RELEASES md5 回填。
- owner=我 · next=真机验「打开方式」三卡、分享弹系统面板含微信/QQ、原系统应用打开仍可用 · due=真机分享到微信成功且原打开不丢才落完成态。

## v0.7.35 锚点（2026-12-03 11:05，用户「用这三个 打开、分享、详情」= 确认极简命名方案）
- 用户先要「极简」，给定极简三词命名后确认「用这三个 打开、分享、详情」。施工仅文案：OpenWithSheet 三卡 📱系统应用→「打开」、📤分享→「分享」、ℹ️查看详情→「详情」，去副标题（OpenWithCard 去 sub 参数），三卡回调 onOpenApp/onShare/onDetail 与底层能力零改。
- 版本联动 0.7.35/code88；交付（2026-12-03 11:08）：gradle 8.13 rc=0（BUILD SUCCESSFUL 1m2s）；出包 `/workspace/交付/知源-v0.7.35-极简命名版-debug.apk`（md5 5b422b212864af7fefcebb65fde64676，76,241,342 bytes）；claim 4/4、release_check 0.7.35/code88 三处联动 PASS；RELEASES md5 回填。
- owner=我 · next=真机确认三卡显示「打开/分享/详情」且点击行为不变 · due=真机确认后落完成态。

## v0.7.36 锚点（2026-12-03 11:32，用户「点打开所在文件夹直接进文件，不要这个面板，功能和前面重复」）
- 施工：删「打开方式」面板全链路——openWith 状态、OpenWithSheet、OpenWithCard、调用块全删；已完成下载项单击直接 ACTION_VIEW 打开文件（mediaUri + mime，FLAG_GRANT_READ_URI_PERMISSION + NEW_TASK），未完成项仍进详情；shareDownloadedFile 保留但入口移除。版本 0.7.36/code89。
- 交付（2026-12-03 11:36）：gradle 8.13 rc=0（BUILD SUCCESSFUL 1m13s）；出包 `/workspace/交付/知源-v0.7.36-直开文件版-debug.apk`（md5 252ecac6b71ad6c61e751e99ca1dc913，76,241,342 bytes）；claim 4/4（C1 直开不弹面板 / C2 面板符号清零 / C3 未完成进详情 / C4 版本联动）、release_check 0.7.36/code89 联动 PASS；RELEASES md5 回填。
- 交付纪律（根治「每次都要用户催」）：根因不是编译——后台每次都 BUILD SUCCESSFUL 并落盘；问题是收尾把「交付 APK」挂成回合末尾的「下一步待办」，交付被推迟到不会自己启动的下一轮，必须用户发话触发。改为：① 后台出包命令完成通知一到，同一轮直接 present_files 交付，回合末尾禁写「等编译→交付」悬空锚点；② 每轮开头扫 /workspace/交付 有新包且未交付的直接发；③ 未交付前状态=待交付，交付后即刻翻完成态。
- owner=我 · 状态=已撤销（2026-12-03 11:43，用户指出改错：不是取消水晶面板，面板三卡是核心功能要保留）。
- v0.7.37 锚点（2026-12-03 11:44，用户纠正「不是取消面板，是详情里面点打开文件夹直接跳本地下载目录」）：
  - 撤销 v0.7.36 误删——恢复水晶面板全链路：openWith 状态（4431）、PanelCard 已完成→openWith=h（4532）、openWith?.let 调用块（4650）、OpenWithSheet/OpenWithCard 定义（3468/3504）。三卡极简命名「📱打开/📤分享/ℹ️详情」保持 v0.7.35 确认态。
  - 详情「📁 打开所在文件夹」→ openDownloadDir(ctx, prog.mediaUri, prog.name)（3657-3658）本就直跳本地「下载」目录并 EXTRA_INITIAL_URI 高亮文件，v0.7.36 该项本就正确、未动。用户那句"详情里面不用再打开其他东西"= 详情内不重复放"打开"卡，只留"打开文件夹"，当前代码即如此。
  - 交付（2026-12-03 11:45）：gradle 8.13 rc=0（BUILD SUCCESSFUL 19s，增量）；出包 `/workspace/交付/知源-v0.7.37-面板恢复版-debug.apk`（md5 6d0dcfdd4d095b5e46f85eb2b54c81d1，76,241,342 bytes）；claim 4/4（C1 三卡恢复 / C2 点击重弹面板 / C3 详情打开文件夹直跳 / C4 版本联动）、release_check 0.7.37/code90 联动 PASS；RELEASES md5 回填。**完成通知到达当轮直接交付，兑现新纪律（未等用户催）。**
- owner=我 · 状态=已交付（2026-12-03 11:45） · next=真机确认三卡恢复且点详情「打开所在文件夹」直跳本地下载目录 · due=真机确认后落完成态。
- v0.7.38 锚点（2026-12-03 11:48，用户真机截图反馈「点打开所在文件夹弹的是打开方式 chooser」）：
  - 根因：截图 chooser（保存到夸克/发送到电脑/在线查看/文件）来自 openDownloadDir 主路径失败后回退 ACTION_VIEW **单文件**。用户要的是直进本地「下载」目录、不弹 chooser。
  - 修复：openDownloadDir 改用 SAF tree uri（primary:Download）直达 DocumentsUI「下载」目录；EXTRA_INITIAL_URI 用 SAF document uri 定位文件；**删掉单文件 ACTION_VIEW 回退**（chooser 根源）；保留三级兜底。代码 3420-3464。
  - 交付（2026-12-03 11:48）：gradle 8.13 rc=0（BUILD SUCCESSFUL 14s，增量）；出包 `/workspace/交付/知源-v0.7.38-下载目录直达版-debug.apk`（md5 1c91df411bbc383717ca9003930d3528，76,241,342 bytes）；claim 4/4（C1 SAF tree uri 直达 / C2 单文件回退已删 / C3 EXTRA_INITIAL_URI 定位 / C4 版本联动）、release_check 0.7.38/code91 联动 PASS；RELEASES md5 回填。**完成通知到达当轮直接交付，兑现新纪律。**
- owner=我 · 状态=已交付（2026-12-03 11:48） · next=真机确认点「打开所在文件夹」直进本地下载目录、不再弹 chooser · due=真机确认后落完成态。
- v0.7.39 锚点（2026-12-03 11:50，用户真机截图：点打开所在文件夹弹 toast「打不开下载目录，请到本机文件管理器看「下载」文件夹」）：
  - 双根因：① v0.7.38 用 SAF tree uri（tree/primary:Download），ACTION_VIEW 打开目录只认 document uri（document/primary:Download），tree uri 是授权用；② targetSdk 35 + <queries> 白名单只含网盘/QQ/微信，未声明目录 mime intent/DocumentsUI 包，系统解析不到任何 Activity → 三路全落空弹 toast。
  - 修复：openDownloadDir 改 buildDocumentUri("primary:Download")；Manifest <queries> 补 <intent mimeType=vnd.android.document/directory> + com.android.documentsui + com.huawei.hidisk；四级兜底（原生 ACTION_VIEW→显式 DocumentsUI→显式华为文件管理→SAF ACTION_OPEN_DOCUMENT_TREE）。仍绝不回退 ACTION_VIEW 单文件（chooser 根源）。代码 3420-3463、Manifest 39-48。
  - 版本 0.7.39/code92；claim v0.7.39（C1 document uri / C2 Manifest 可见性 / C3 四级兜底 / C4 版本联动）；后台任务 1GKH39 编译+出包+回填+机检中。
- 交付（2026-12-03 11:51）：gradle 8.13 rc=0（BUILD SUCCESSFUL 12s）；出包 `/workspace/交付/知源-v0.7.39-下载目录直达修复版-debug.apk`（md5 a2fbb3ab785fc1be320e363d3030d382，76,241,454 bytes）；claim 4/4（C1 document uri / C2 Manifest 可见性 / C3 四级兜底 / C4 版本联动）、release_check 0.7.39/code92 联动 PASS；RELEASES md5 回填。**完成通知到达当轮直接交付，兑现新纪律。**
- owner=我 · 状态=已交付（2026-12-03 11:51） · next=真机确认点「打开所在文件夹」直进下载目录、不弹 chooser 不弹 toast · due=真机确认后落完成态。
- v0.7.40 锚点（2026-12-03 12:00，用户「下载历史增加新建/选择下载目录功能，都做，看看有没有更好方案」）：
  - 方案选型：弃纯 SAF 写任意目录（会破坏 MediaStore 链路：详情路径查不到/分享 uri 失效/权限丢）；采用 SAF tree uri 持久授权 + DocumentsContract.createDocument 写入 + documentId 反解路径，DownloadService 分流。系统 ACTION_OPEN_DOCUMENT_TREE 自带「新建文件夹」，故不自建 mkdir。
  - 改动：Prefs 加 downloadTreeUri/setDownloadDir/resetDownloadDir/downloadDirLabel；DownloadSupport 加 saveToTree + safPathOf，publicPathOf 对 /document/ uri 先走 safPathOf；DownloadService 落盘分流 + 失败原因透传；MainActivity ConsoleScreen 加 dlDirLabel 状态 + pickDlDir launcher（OpenDocumentTree + takePersistableUriPermission），下载历史 tile 展开处加「📁 下载目录」卡（选择/新建目录、恢复默认）。默认无 tree 时行为零变更。
  - 首轮编译失败（Q1pRH8 rc=1）：dlDirLabel/pickDlDir 声明在 `val ctx = LocalContext.current` 之前 → 6 处 Unresolved reference 'ctx'；已把该块移到 ctx 之后，重编译 v5cIYe 后台中。
  - 版本 0.7.40/code93；claim v0.7.40（C1 Prefs / C2 DownloadSupport / C3 Service 分流 / C4 UI 目录卡 / C5 版本联动，首轮 5/5 PASS）。
- owner=我 · 状态=已交付（2026-12-03 12:03，后台 v5cIYe BUILD SUCCESSFUL 24s / claim 5/5 / release PASS / md5 4ced8a7d20d6ffc40fdee12a333257b1） · next=真机确认下载历史页能选/新建目录、下载落到该目录、恢复默认可用 · due=真机确认后落完成态。

## P0.63 历史统一入口（机制级）· v0.7.41/code94 · 后台 TYcJKy
- 诉求：预览历史为0 → 用户要"都做、从机制上做、统一入口、以后增加方便"。
- 根因：历史写入散落两套系统十余点（HistoryStore preview/download + AuditLog），每加一种要到处改；tile 硬编码；备份写死 download 且预览历史不在备份里（换机丢）。
- 改动：新增 `control/ActivityLog.kt` 门面——`Act` 事件枚举（audit 名 + bucket）集中"事件→归档"映射、`BUCKETS` 注册表（browse/download/operation）、`record/operation/audit/history/migrate` 四入口。十余处写入点全改走门面（重命名/创建分享/新建/上传/删除/移动/预览成败/播放成败/下载/转存/测活/本地打开/分享）。UI tile、labelOf、三卡加载、增删清全从 BUCKETS 生成；预览历史更名"浏览历史"并纳入失败/打开/分享，旧 `history_preview.jsonl` 一次性迁移到 browse。LedgerBackup 备份/恢复遍历所有 bucket（写 `histories`，兼容老 `downloadHistory`）。
- 边界：LedgerStore 三处签到审计（354/403/424）属签到专属、不进用户历史卡，保留直连不动。
- 版本 0.7.41/code94；claim v0.7.41（C1 门面/C2 写入点收敛/C3 UI注册表/C4 备份机制化/C5 版本）。
- owner=我 · 状态=已交付（2026-12-03 12:17，重编译 FnF5J1 --no-daemon BUILD SUCCESSFUL 28s / claim 5/5 / release PASS / md5 0976278f87e812c314e8f914fa907769） · next=真机确认三卡显示、浏览历史有数据、操作历史可查、旧预览历史已迁移 · due=真机确认后落完成态。

## v0.7.42（2026-12-03 12:30）操作历史留痕根治
- 起因：真机视频取证——重命名"6.赫拉克利特…mp3"失败，顶部误提示"无法判定：返回格式异常，WEBbaidu…请用网页端操作"；操作历史为空。三现象=1 设计边界（百度改名 mode=web 降级）+ 2 真 bug。
- 根因①：shimResult 只认 ERR|/ok|/ok，pan_shim.py:4634 返回的 `WEB|…mode=web` 落 else 被误判「返回格式异常/无法判定」。
- 根因②：v0.7.41 操作类事件只在 OpResult.Ok 分支记（1880/1905/1930/1951/2249/2288/3746），Err/Unknown/null 全丢 → 操作历史常年为 0。
- 改动：`shimResult` 补 `WEB|` → Err(不可重试) 明确降级；`ActivityLog` 增 `attempt()`（Outcome 四态 ✓成功/✗失败/↗需网页端/?无法判定 + 三态归一），7 操作点全改走 attempt（成败/降级/无法判定都记一条带状态+原因）；操作历史卡按四态上色显示、失败带原因（保留 2 处本地打开/分享 + 3 处预览失败直接用 operation，无结果对象场景）。
- 版本 0.7.42/code95；claim v0.7.42（C1 WEB分支/C2 attempt/C3 七点收敛/C4 UI四态/C5 版本）。
- owner=我 · 状态=已交付（后台 pKdyQN rc=0，BUILD SUCCESSFUL 42s / claim 5/5 / release PASS / md5 3453bc066cefaaeb25a1af2cba97dad4） · next=真机确认重命名失败留痕显示↗需网页端、操作历史有数据 · due=真机确认后落完成态。

## v0.7.43（2026-12-03 12:48）历史可读化 + 浏览目录留痕
- 起因：用户真机截图——操作历史有「青听音乐test…」但不知做了啥；浏览历史没记录，问两类如何判定。
- 判定真源：`ActivityLog.Act` 每项自带 bucket（ActivityLog.kt:20-35）——browse=预览/播放/本地打开/分享 6 项，operation=转存/重命名/删除/移动/新建/上传/创建分享 7 项，download=下载。**点进目录不是注册事件**，故浏览历史不动；重命名归 operation 属按设计走，非串卡。
- 看不懂根因：`doRename` 传了 `detail="${f.name}→$nv"`（MainActivity.kt:1886），但 `attempt()` 只把 detail 写进 AuditLog（ActivityLog.kt:103），HistoryItem 只写 `reason=shown`（状态标记）——动作名与旧名全没落历史卡。
- 改动（用户「按推荐走」= 保留浏览历史并补 BROWSE_DIR）：① HistoryItem 加 `act/detail` 可空字段 + JSONL 读写（老记录空值不显示）；② Act 加 `BROWSE_DIR("查看目录","browse")`，record/operation/attempt 三入口统一回填 act=act.audit、detail；③ enterDir 写一条浏览事件，路径 trail 带全路径；④ 门面内同目录 60s 节流防刷屏；⑤ HistoryBody 第二行带动作名、detail 单独一行。
- 版本 0.7.43/code96；claim v0.7.43（C1 数据字段/C2 事件+节流/C3 三入口/C4 enterDir/C5 版本）。
- 交付（2026-12-03 12:50）：gradle 8.13 rc=0（BUILD SUCCESSFUL 40s，--no-daemon）；出包 `/workspace/交付/知源-v0.7.43-历史可读化版-debug.apk`（md5 4c6f1376648f72dc4569d46269c53d99，76,274,222 bytes）；claim 6/6（C1 数据字段/C2 事件+节流/C3 三入口/C4 enterDir/C5 渲染/C6 版本）、release_check 0.7.43/code96 联动 PASS；RELEASES md5 回填。**完成通知到达当轮直接交付，兑现新纪律。**
- owner=我 · 状态=已交付（2026-12-03 12:50） · next=真机确认改名条目显示「重命名 · DIR · 时间」+ 旧名→新名+✓成功、翻目录进浏览历史且同目录不刷屏 · due=真机确认后落完成态。

## v0.7.44（2026-12-03 12:57）百度改名真身
- 起因：用户「做」= 上一轮收敛的「把百度改名做成应用内真身」三步。
- 根因链：cmd_pan_rename 原只实现 quark/uc 的 /1/clouddrive/file/rename；能力表 baidu 重命名=web，shim _write_guard 直接返 WEB| 降级；且 CapabilityGate 优先读 SP 旧表，改 assets 不生效。
- 改动：① pan_shim 新增 _baidu_rename（xpan/file?method=filemanager&op=rename，path 取百度列目录首列完整路径，bdstoken 走 _baidu_bdstoken，errno 非0带中文提示）；② cmd_pan_rename 分流 baidu；③ capabilities.json baidu 重命名 native + version 2；④ CapabilityGate.load 随包 version 优先，远端缓存不高于随包时不覆盖。
- 版本 0.7.44/code97；claim v0.7.44（C1 真身/C2 表/C3 缓存/C4 单测/C5 版本）。
- owner=我 · 状态=已交付（2026-12-03 13:00） · 编译 BUILD SUCCESSFUL 52s、claim 5/5 PASS、release_check PASS、md5 fe5fab66295292480f2f4777e425539a 回填 RELEASES · next=真机确认百度改名真身成功、历史显示✓成功；登录态失效时明确报 errno 原因。

## P0.65 百度改名 404 根治（2026-12-03 13:08）
- 起因：用户真机截图 v0.7.44 改名报 `✗ 失败: 百度重命名请求失败: 百度请求失败: http_404`。
- 根因：v0.7.44 `_baidu_rename` 用开放平台路径 `/xpan/file?method=filemanager&op=rename`，该路径需 access_token，而应用手里是 web cookie+bdstoken → 404；单测只断言"URL 含 filemanager"，契约写错仍通过（假阳性）。
- 改动：① URL 改 web 契约 `/api/filemanager?opera=rename&async=0&onnest=fail&channel=chunlei&web=1&bdstoken`，filelist 补 `ondup=fail`；② 单测改逐项比对完整 URL+ondup+旧路径 absent。
- 版本 0.7.45/code98；claim v0.7.45（C1 契约/C2 文档/C3 真单测/C4 版本）。
- owner=我 · 状态=已交付（2026-12-03 13:10） · 编译 BUILD SUCCESSFUL 1m3s、claim 4/4 PASS、release_check PASS、md5 4b4da7d24b8a0c9477d143868897a5cf 回填 RELEASES · next=真机确认百度改名不再 404、改名成功且历史显示✓成功 · due=真机确认后落完成态。

## 交付机制（v0.7.46 起唯一出包入口）
- 根因：每版手拼 10 段命令、机检拆在编译前后两处（v0.7.45 编译启动后才发现单测断言错临时改 needle）、gradle 无缓存——慢且返工。
- 正门脚本 `ship.sh`：机检前置一次性跑完 → 编译（缓存+并行，daemon 崩自动回退 --no-daemon）→ 出包 → md5 回填 → 交付。用法 `./ship.sh <版本名> <版本码> <APK文件名> <claim文件>`；`--dry-run` 只跑机检。
- `gradle.properties` 开 `org.gradle.caching/parallel` + `workers.max=2`。
- 验证：bash -n OK、dry-run 4 机检全过（claim 4/4 / release / panel_align / capability 17/17）rc=0；首版实编译待下一版出包验证耗时。
- owner=我 · 状态=已交付（2026-12-03 13:24） · v0.7.46 首版走 ship.sh 正门出包：BUILD SUCCESSFUL 54s（13 执行/36 up-to-date，比上版 63s 快）、源码机检 4 项全过、实体包 release_check PASS、md5 ed9960cca5fb4257f4c91e8651d0c2de 回填 RELEASES · next=真机确认新建文件夹与当前目录平级（不再建进选中子目录内） · due=真机确认后落完成态。
- v0.7.48（历史搬家）：owner=我 · 状态=施工中（ship.sh 正门后台编译 ZPAUIk） · 抽 HistoryBoard 组件、中台删历史只留管理卡、权益宫格加「历史记录」入口、独立 history 命名空间；dry-run 源码机检 4 项全过 rc=0 · next=编译通知到直接交付 APK，中间不插探查 · due=真机确认权益页历史三卡可用、中台不再显示历史。
- 交付纪律（用户连续反馈交付慢，2026-12-03 固化）：ship.sh 的 SHIP_OK 行 = 唯一交付凭据（已含 md5/size/APK 路径，release_check 已在脚本内跑 PASS）。编译完成通知到达后直接取结果 + 交付 APK，中间禁止再插落位核对、日志路径翻找、耗时诊断；诊断类探查必须放到交付之后，不得挡在 APK 前面。

## v0.7.55（2026-12-03）账号系统权限联动
- 起因：用户「走联动，跨设备也拉，五档含体验档，按步骤施工别跳过」——作者切档此前只换徽章、门禁读验签 role，切青铜仍能签发/进中台、配额没变。
- 设计：验签身份 baseRole 只作 baseline，新增 activeRole 作全局生效真源；切档/后门/启动 whoami 三方统一改 activeRole，所有屏幕门禁(HomeScreen 11 处 license.role→activeRole / NetDisk / Console / Profile)与发布配额统一读 activeRole。
- 改动：① 服务端 board_store.py TIER_QUOTA 加 TRIAL:20、set_test_tier 接受 trial、selftest_board 补 3 断言全过、deploy.py update 部署 UPDATE_OK（bf0916f9）；② 客户端 roleOfTier 补 TRIAL→Role.TRIAL、切档 UI 五档含「体验⏱」、后门「恢复作者」按钮清服务端 test_tier+还原 baseline；③ 跨设备仅测试态套用服务端档、作者真实档不被 whoami 误判青铜；④ 普通用户验签升级/回退即时跟随、无切档区隔离。
- 机检：新增 verify/account_gate.py G1–G6（29 锚点）+ 正反变异自检 4/4；接入 ship.sh 正门；claim 8/8；panel 13/13、capability 36/36、history 15 覆盖全绿。
- 出包：ship.sh 前台同步，BUILD SUCCESSFUL，SHIP_OK ver=0.7.55 code=108 md5=2cbdc56ee4f27193c7f1ef1709912989 size=76274234 apk=/workspace/交付/知源-v0.7.55-账号权限联动版-debug.apk；release_check PASS。
- owner=我 · 状态=已交付（同回合前台出包） · next=真机确认作者切青铜后中台/签发真进不去+配额5+徽章青铜、切体验权限同钻石20条、点后门全权限回来、跨设备 B 机同步降权 · due=真机确认后落完成态。

## v0.7.56（2026-12-03）账号系统 UI 按效果图落地
- 起因：用户真机截图反馈「面板没变、和效果图不一样」——v0.7.55 只做了逻辑联动（activeRole/门禁/配额/五档/TRIAL），但账号卡 UI 没动，切档仍藏在「我的等级」二级页；旧机检只查逻辑锚点、0 条查界面，放过半成品。
- 改动：① AccountCard 扩参数 displayRole/authorBaseline/onTierChanged/onRestoreAuthor，一张卡铺开三区——①身份验签 baseline 只读 / ②功能等级当前生效（徽章 Tier.baseOf(displayRole)+配额+5 项权限清单读 RoleGate）/ ③作者切档区五档+恢复后门（仅 authorBaseline 可见，普通用户永不显示）；② 切档入口从「我的等级」二级页上移到账号卡首屏，删旧入口防重复；③ 机检闸新增 G7 账号卡三区 UI 锚点（7 锚点）+ 变异4 锁死「界面没变」漏洞。
- 机检：account_gate 正反向 5/5、实扫 36/36；capability 36/36、history 15 覆盖、panel/claim 全绿。
- 出包：ship.sh 前台同步，BUILD SUCCESSFUL，SHIP_OK ver=0.7.56 code=109 md5=306896284e6ec1721a0e5f57677a0c7d size=76290618 apk=/workspace/交付/知源-v0.7.56-账号系统UI版-debug.apk；release_check PASS。
- owner=我 · 状态=已交付（同回合前台出包） · next=真机确认权益页账号卡首屏三区全显示：身份只读/功能等级徽章配额权限/五档切档+后门，切青铜真降权+配额5、点后门还原、普通用户无切档区 · due=真机确认后落完成态。

## v0.7.57（2026-12-03）账号系统收成宫格同层入口
- 起因：用户真机截图反馈「太乱了，把账号系统做成每日签到这种功能入口，和每日签到同层」——v0.7.56 账号卡三区常驻权益页顶部（黄块），占首屏太大。
- 改动：① RightsGrid items/icons/tints 加「账号系统」👤（紫 0xFF6A5ACD），与每日签到同层；② ProfileScreen 首屏去掉常驻 AccountCard，改点宫格「账号系统」才在二级页展开账号卡三区（身份/等级配额/五档切档+后门）；③ 机检 G8 锁宫格入口（items+图标+色+展开锚点）+ 首屏常驻回归正则拦截 + 变异5。
- 机检：account_gate 正反向 6/6、实扫 40/40；claim 5/5、capability 36/36、history 15 覆盖全绿。
- 出包：ship.sh 前台同步，BUILD SUCCESSFUL，SHIP_OK ver=0.7.57 code=110 md5=47ac2fdc2afedbce318147d52886edf0 size=76290618 apk=/workspace/交付/知源-v0.7.57-账号系统宫格入口版-debug.apk；release_check PASS。
- owner=我 · 状态=已交付（同回合前台出包） · next=真机确认权益页宫格首行有「账号系统」👤、与每日签到同排；不点不展开、点开才见账号卡三区；首屏不再有常驻黄块 · due=真机确认后落完成态。

## v0.7.58（2026-12-03）账号系统与我的等级去重重排
- 起因：用户真机两图反馈「我的等级和账号系统重复、两个都好乱」——账号卡②功能等级块（徽章+配额+5项权限清单）与等级卡重复说当前等级；等级卡五档权限长文堆叠。
- 改动：① AccountCard 删「② 功能等级·当前生效」整块，压成一行状态条「当前生效 X·配额 →查看权益」+ onNavigate 回调跳「我的等级」；② 我的等级五档 RoleFeatureRow 长文改四列表格（档位/核心权益/配额/授权，当前档位高亮，TRIAL 特判高亮体验行），复制/如何升级/口径保留，末尾「作者切档请到账号系统」指引；③ 权益唯一真源收敛到等级卡，账号卡不再重复当前等级/权限。
- 机检：G7 由锁三区改为锁两区+状态条；新增 G9 锁表格去重（防②块回退）；FORBID 加 3 条（禁②块/5项清单/五档长文回归）；正反变异 8/8、实扫 49/49。
- 出包：ship.sh 前台同步，BUILD SUCCESSFUL，SHIP_OK ver=0.7.58 code=111 md5=65f5fd897d853bfeab946931601813c0 size=76290618 apk=/workspace/交付/知源-v0.7.58-账号等级去重版-debug.apk；release_check PASS。
- owner=我 · 状态=已交付（同回合前台出包） · next=真机确认账号系统卡无②块只见一行状态条+查看权益跳转、我的等级五档表格一屏扫完且当前档高亮、两卡不再重复 · due=真机确认后落完成态。

## v0.7.59（2026-12-03）账号卡删①③序号标题
- 起因：用户真机截图反馈「看着不简洁，序号①③删除」——账号卡身份区「① 身份·验签 baseline」与切档区「③ 作者切档区（五档·仅作者可见）」两行纯标题冗余。
- 改动：① 删 MainActivity.kt 两行序号 Text（:5610 身份标题、:5652 切档区标题），保留账号/邀请码/退出/状态条/分隔线/「作者测试档位」小标题/五档按钮/恢复后门全部不动；② 机检 G7 锚点由序号标题换成「当前身份」行+切档调用，FORBID 加 2 条禁①③序号回退，变异8 专锁序号冒回；③ ② 行 v0.7.58 已压状态条，本轮未动。
- 机检：account_gate 正反向 9/9、实扫 51/51；capability 36/36、history 15 覆盖全绿。
- 出包：ship.sh 前台同步，BUILD SUCCESSFUL，SHIP_OK ver=0.7.59 code=112 md5=707a92c20890b29ef200780b74d9607b size=76290618 apk=/workspace/交付/知源-v0.7.59-账号卡去序号版-debug.apk；release_check PASS。
- owner=我 · 状态=已交付（同回合前台出包） · next=真机确认账号卡身份区直接显示账号、切档区无③标题只见「作者测试档位」小标题+五档按钮，功能/后门/联动全在 · due=真机确认后落完成态。

## v0.7.60（2026-12-03）我的等级页落地最终权益矩阵
- 起因：用户「施工」= 上一轮绿圈/红圈效果图拍板落地——把最终权益总表做进「我的等级」页。
- 改动：① MainActivity.kt 我的等级页 5194 起旧四列表格替换为 rightsMatrix 39 项（6 板块分区：首页资源/云盘/工坊/中台/权益/宝藏 × 五档），格值 "+"=绿圈开放(OK)、"-"=红圈不开放(BAD)、其余=配额原文；当前档位 hiCol 浅黄高亮；复制文案同步矩阵；保留如何升级/口径/作者指引；② 机检 G9 重写（删失效标题/核心权益/旧数据行锚点）+ 新增 G10 锁矩阵 10 锚点 + FORBID 禁旧四列表格回归 2 条 + 变异7 改锁板块 + 变异9 锁旧表回退；③ claim v0.7.60（C1 矩阵/C2 机检/C3 版本）；版本 0.7.60/code113；RELEASES 占位行。
- 校验：account_gate 正反向 10/10、实扫 61/61；claim 3/3；panel 13/13、capability 36/36、history 15 覆盖；release_check PASS 三处联动。
- 出包：ship.sh 前台同步，BUILD SUCCESSFUL，SHIP_OK ver=0.7.60 code=113 md5=4b657edf51151c4b7016ce5e36c81baa size=76290618 apk=/workspace/交付/知源-v0.7.60-权益矩阵版-debug.apk；release_check PASS。
- 数据核对：绿圈 114 + 红圈 66 = 180 格（36 圈项×5 档）+ 3 配额项 + 6 板块名，与效果图 39 项一致。
- owner=我 · 状态=已交付（同回合前台出包） · next=真机确认我的等级页按板块分区_当前档位浅黄列高亮_绿红圈与配额数字全显示_复制文案同步 · due=真机确认后落完成态。

## v0.7.61（2026-12-03）权益入口正名：签发授权码→授权码升级
- 起因：用户「权益里面的签发授权码名字和功能是错的，功能和名字不一样，看看这个是升级通道还是授权通道，更正过来」。
- 定性：该宫格入口点开后全员看到「输入授权码→验证并应用→升级等级」=升级通道（全员可用）；作者签发是授权通道，已在中台「发授权码/规则设置」单列且作者专属。故「签发授权码」名实不符。
- 改动：① MainActivity 9 处同步——宫格 items/icons/tints、SignCard 判断、输入卡判断、矩阵行「签发授权码|-|-|-|-|+」→「授权码升级|+|+|+|+|+」（全员开放）、中台文案、升级文案；残留 5 处均为作者签发能力/中台描述，语义正确保留；② 机检 G8 锚点+变异5 同步新名、G10 加全员开放锚点、G11 锁正名、FORBID 禁旧名回退 2 条、变异10 锁名实不符回退；③ claim v0.7.61（C1 正名/C2 授权通道保留/C3 机检/C4 版本）；版本 0.7.61/code114；RELEASES 占位行。
- 校验：account_gate 正反向 11/11、实扫 64/64；claim 4/4；panel 13/13、capability 36/36、history 15 覆盖；dry-run 全过；release_check PASS 三处联动。
- 出包：ship.sh 前台同步，SHIP_OK ver=0.7.61 code=114 md5=d2236404f4f9c751f1b942063386b54e size=76290618 apk=/workspace/交付/知源-v0.7.61-升级通道正名版-debug.apk。
- owner=我 · 状态=已交付 · next=真机确认权益页入口显示「授权码升级」且全员可点开输入码升级_中台发授权码仍作者专属 · due=真机确认后落完成态。

## v0.7.62（2026-12-03）签到三修根治（按序：1补签→2归零→3显示）
- 起因：用户「全修，按顺序施工别跳过」承接上轮积分体检 6 项问题。
- 修复：①补签根治（含问题1/2/5）——CheckInEngine.makeUp 重写：一次补齐 lastDay+1..targetDay 全缺口(need张卡)、lastDay 推进到补签日(旧bug补完仍判断签归零)、连续/积分按 need 计(旧公式恒0不涨连续)、断签>1天可一次补齐；UI 传 target=today-1、仅缺口>0 显示按钮、文案显示补签天数。②归零补完——LedgerStore.loadCheckIn 本地分支解析失败抛 CheckInLoadFailed(旧 runCatching 折叠真0，CLOUD分支已有)。③半分显示——pointsText 处理奇数半分输出 .5，签到卡/台账/密码箱积分全替换，pts 类型 Int?→String?。
- 问题6跨设备：实测签到云函数 `code:500 instance status must be Running...current: Isolated`（环境硬约束，客户端不可恢复），未改 CHECKIN_MODE；已在签到卡说明行如实告知「存本机、暂不跨设备同步，诊断中心 LEDGER-CLOUD-01 可见」，挂账 owner=平台方/next=云实例恢复后 CHECKIN_MODE 切 CLOUD 并择机迁移/due=实例 Running 后。
- 校验：account_gate 正反向 14/14、实扫 84/84；claim 5/5；panel 13/13、capability 36/36、history 15 覆盖；dry-run 全过；release_check PASS。
- 出包：ship.sh 前台同步，SHIP_OK ver=0.7.62 code=115 md5=0999f4d6df43728d7f56d596c332960d size=76290614 apk=/workspace/交付/知源-v0.7.62-签到三修版-debug.apk。
- owner=我 · 状态=三修已交付 · next=真机确认断签2天补签按钮显示补2天且补后连续+2/lastDay推进今日可续签、积分0.5显示、损坏SP不归零 · due=真机确认后落完成态。

## v0.7.63（2026-12-03）B方案统一入口：权益真源单一化+全板块收敛
- 起因：用户「按B方案，统一入口，具体开放条件以等级权益一览表为准，给细化方案」→「同意施工，定好锚点，严格按步骤执行」，中途插话「体验档以一览表为准」。
- 关键定性修正：矩阵「体验列」与「钻石列」有 4 项不同（发布配额4vs20/删除清历史-vs+/线程8–32vs8–64），故不能用"体验=钻石"排名归一——改为按档位列独立取值(cell(feature,role)!="-")，体验档按第2列独立解析。
- P0 真源：新建 RightsTable.kt（39项ROWS+cell/can/minRoleOf），RoleGate/PanelActions/展示矩阵全读它；MainActivity 删内联矩阵改 RightsTable.ROWS；越权修复(授权上架=仅作者/删任意=仅作者/重命名移动=黄金+)。
- P1 拿不到：取直链黄金+/链接信息全员/资源搜索全员/云盘搜索全员文案(全由真源列值驱动)。
- P2 可见性统一+给错：中台7格去 if(canManage) 整组隐藏→恒渲染+rightKey灰显🔒+点开弹升级引导；数据找回钻石+(原作者限定)；工坊传role按矩阵锁(链接下载/源头采料钻石+、违禁词黄金+)；宝藏页钻石+锁；增量/全量同步钻石+(不再复用canSearch)。
- P3 配额真源：Tier.kt BRONZE 5→1/GOLD 10→4、board_store.py TIER_QUOTA 同步、selftest 断言与业务流账户(alice/bob设test_tier=STAR豁免、carol青铜1条边界)同步；矩阵三处一致 1/4/20/20/∞。
- 编译坑：PanelActions roleNeed 曾改 need() 函数调用破坏 panel_align 正则(要求Role.XXX字面量)→恢复字面量+unlocked走rightKey查表，门禁真身不变。
- 校验：account_gate 正反向19/19、实扫142/142；panel_align13/13、capability36/36、history15覆盖、claim7/7；board selftest ALL_PASS；gradle compileDebugKotlin RC=0；dry-run全过；release_check PASS。
- 出包：ship.sh前台同回合，SHIP_OK ver=0.7.63 code=116 md5=116e223851be152ed6dcf953db0edf80 size=76290618 apk=/workspace/交付/知源-v0.7.63-权益统一版-debug.apk。
- owner=我 · 状态=已交付 · next=真机按一览表逐档验：青铜1条/黄金4条配额、体验档删除清历史红圈且线程8-32、中台低档7格灰显🔒点开弹升级、宝藏页低档锁、工坊链接下载低档Toast拦截、增量同步钻石+可点 · due=真机逐档确认后落完成态。

## v0.7.64（2026-12-03）三项优化：工坊🔒标志 + 青铜线程16 + 改名教程
- 起因：用户四点——①工坊技能上锁了但没锁标志；②下载线程基础档默认16、仅8/16切换；③首页重命名教程；④知源重命名教程(放App功能使用指导)。澄清后方案：底部首页→知源、首页内资源→分享/知源→教程、顶部品牌知源不动；用户「工坊上锁就行不用标灰，其他按方案走，别跳步骤」。
- 施工顺序（P1工坊锁→P2线程→P3改名→P4出包，未跳步）：
  - P1 工坊🔒：新增 pipelineRightKey(name) 单一映射（宫格角标与点击门禁共用，杜绝口径漂移）；PipelineGrid 无权项图标带🔒角标但**保留 CRYSTAL_PRIMARY 原色不标灰**（依用户指示）；点击仍 Toast 升级引导。
  - P2 青铜线程16：Prefs 加 BRONZE_DEFAULT=16/BRONZE_MAX=16、optionsFor(青铜仅8/16)、defaultOf(青铜16)、capOf 改 when(青铜16/黄金32/其余64)、chunks/setChunks 走 optionsFor；RoleGate.threadCap=Prefs.capOf；UI 用 Prefs.optionsFor(role) 只渲染本档值+文案改「青铜默认16仅8/16」；矩阵「下载线程上限」青铜列 基础→8/16。注意 DEFAULT_CHUNKS=32 常量保留（TreasureScreen/apply_sop 哨兵依赖）。
  - P3 改名显示层：navLabel(首页→知源)、subLabel(资源→分享/知源→教程) 仅渲染层映射，**内部 tab/subTabs id 不动**（OrderStore 持久化不迁移、when(sub)/goTab 业务索引不漂移）；教程 tab 内容 PoolCard 改为「App 功能使用指导」六板块清单。顶部品牌「知源」不动。
  - 机检：新增 G20_工坊锁标志/G20b_改名显示/G20c_教程内容 + FORBID 禁回退(无🔒/灰显/旧tab名/源头资产库) + 变异20(抹🔒)/21(改名回退)；selftest 20/20→22/22。
- 校验：account_gate 实扫 171/171、正反向 22/22；claim 5/5；panel 13/13、capability 36/36、history 15 覆盖；dry-run 全过；版本 0.7.64/code117 三处联动。
- 出包：ship.sh 后台，SHIP_OK ver=0.7.64 code=117 md5=c0a2939195fb67a3843c5ca4f95df466 size=76290618 apk=/workspace/交付/知源-v0.7.64-工坊上锁与改名版-debug.apk。
- owner=我 · 状态=编译出包中 · next=SHIP_OK 后真机确认：工坊无权项带🔒且原色/青铜线程只有8·16默认16/底部首页显示知源·首页内资源显示分享·知源tab显示教程且含功能指导 · due=真机逐项确认后落完成态。

## v0.7.65（2026-12-03）分享页精简三项
- 起因：用户三点——①删分享页「统一下载」(写错成「同意下载」，已澄清=统一下载，工坊已有下载功能)；②底部「发布资源」移到搜索下面；③删已上架资源卡片「打开」后的下载按钮。
- 施工：
  - P1 删统一下载：移除 Row 按钮+downloadPanelOpen 面板(MainActivity 1488-1545)、4个状态变量(downloadPanelOpen/downloadInput/downloadModeGuest/coverage)+coverage 的 LaunchedEffect；clean 死函数 downloadDirect（工坊链接下载仍走 PanDownload.parse/resolve/submit 门面，import 保留）。
  - P2 发布块移位：整块 Button+if(publishOpen) 表单从列表底部(pub_start..pub_end)摘出，插到原统一下载位置——即搜索框+群聊搜索结果之后、一键测活之前；只挪渲染位置，submitPost/applyPaste 逻辑不动。
  - P3 删卡片下载：移除 PostCard 内「下载」TextButton(1171-1193)，保留网盘/复制/打开/删除/标失效/确认正常/恢复上架。
  - 机检：新增 G21_分享页精简(锚点)+G21b 位置顺序检查(i_query<i_pub<i_probe)+FORBID(统一下载文案/PanDownload.parse(p.link)/downloadDirect 函数)+变异22/23/24；selftest 22/22→25/25。
- 校验：account_gate 实扫 176/176、正反向 25/25；panel 13/13、capability 36/36、history 15 覆盖；claim 5/5、release 三处联动；版本 0.7.65/code118。
- 出包：ship.sh 后台，SHIP_OK ver=0.7.65 code=118 md5=861da73769f56e348e44b64172738d9b size=76290618 apk=/workspace/交付/知源-v0.7.65-分享页精简版-debug.apk。
- owner=我 · 状态=待出包 · next=SHIP_OK 后回填 md5 并真机确认：分享页无统一下载按钮、发布资源在搜索框下方、已上架卡片无下载按钮 · due=真机逐项确认后落完成态。

## v0.7.66（2026-12-03）搜索态纯结果视图
- 起因：用户搜「博雅」后截图反馈——群聊命中与已上架之间夹着发布表单/测活/筛选一大堆，视觉不好；方案获同意后施工。
- 施工（P1显示隐藏→P2逻辑豁免→P3机检→P4出包，未跳步）：
  - P1 显示层：PoolCard(资源) 开头加 `val searching=query.isNotBlank()`；搜索框 trailingIcon 由单 scope 改 Row(Scope+✕清空)，✕ `clickable{query=""}` 仅搜索态显示；两处 `if(!searching)` 整段包住 ①发布按钮+表单+测活/刷新+probeMsg(1454-1561) ②状态筛选chips+异常复核区(1589-1621)；群聊命中卡(1440-1453)与资源命中卡保留。
  - P2 逻辑：filtered 改 `if(searching || probeFilter.isBlank())` 豁免搜索态二次过滤（否则chips藏了但仍生效致结果空）；加搜索态专门空态文案「无匹配资源与群聊消息」。非搜索态空态提示保留（FORBID 曾误伤已删）。
  - P3 机检：新增 G22_搜索态隐藏(7锚点)+G22b 结构检查(searching声明在群聊命中前、两处门控齐)+FORBID(filtered回退)+变异25(searching恒false→G22红)/26(filtered回退→G22红)；selftest 25/25→27/27。
- 校验：account_gate 实扫 184/184、正反向 27/27；claim 5/5；panel 13/13、capability 36/36、history 15 覆盖、release 三处联动；版本 0.7.66/code119。
- 出包：ship.sh 后台，SHIP_OK ver=0.7.66 code=119 md5=8f5e47d62fd9a93aed07fbe225c3f88c size=76290618 apk=/workspace/交付/知源-v0.7.66-搜索结果页精简版-debug.apk。
- owner=我 · 状态=待出包 · next=SHIP_OK 后回填 md5 并真机确认：搜关键词后发布/测活/筛选/异常整段消失、只剩搜索框(✕)/群聊命中/已上架命中；✕清空后整段恢复且表单内容不丢；无命中显示「无匹配资源与群聊消息」 · due=真机逐项确认后落完成态。

## v0.7.67（2026-12-03）群聊四根因根治 + 方向盘默认折叠
- 起因：用户两点——①群聊无历史、刚发消息切页就没；②方向盘每次打开都是大展开态。子代理全量取证认定与签到归零同型（读失败折叠成假空 + 状态不持久化，模式非孤例）。
- 施工（P1→P5 未跳步）：
  - P1 消息单例：ImHub 加 messageStore(synchronizedList) + rememberMsg(去重+上限50) + snapshotMessages；ImLivePanel 的 msgs 从 Composable remember 改为 ImHub 单例快照，切页重进续上——根治「刚发切页丢」。
  - P2 历史三态：ImHub 加 HistoryResult(Ok/Fail带原因) + loadChatHistoryResult，捕获 NoToken/Failed/未知分别带原因；旧 loadChatHistory 签名保留委托（搜索页 runCatching 依赖）；ImLivePanel 历史拉取改读三态，Fail 显示「历史：原因」红色而非「暂无消息」——根治「无提示假空」。FORBID 精确锁旧吞异常 Log.w。
  - P3 持久化可见：ImHub 加 PersistResult(Saved/Unsaved带原因) + persistChatResult；收消息与发消息两处失败均显示「已发送·未留存：原因」——根治「保存失败假绿」。
  - P4 入群诚实：ImHub joinOK 记录真实 joinGroup 结果 + joinedGroup()；ImLivePanel status 改 when(登录+入群) 三分支，不再只看 isLoggedIn 假「已连接」。
  - P5 方向盘：NavPad 提取 const DEFAULT_COLLAPSED=true 真源，collapsed 初值读它；点小圆钮展开、双击中心收起保留。
- 机检：新增 G23 方向盘折叠 + G24a-e 群聊四根因(消息单例/历史三态/持久化可见/入群诚实/UI接线) + FORBID 禁回退(内存remember/假连接/吞异常历史/暂无消息旧文案) + 变异27-31；selftest 27/27→32/32。
- 校验：account_gate 实扫 209/209、正反向 32/32；claim 5/5；panel 13/13、capability 36/36、history 15 覆盖；版本 0.7.67/code120 三处联动。
- 无法判定：设备是否配置 GitHub token、私有仓 chat 目录是否有数据（代码查不到）——修复后 UI 会明示原因，不再给模糊假空。
- 出包：ship.sh 后台，SHIP_OK ver=0.7.67 code=120 md5=078c8acddcac539813eeeb724519869f size=76290618 apk=/workspace/交付/知源-v0.7.67-群聊根治与方向盘折叠版-debug.apk。
- owner=我 · 状态=已出包待真机 · next=SHIP_OK 后回填 md5 并真机确认：发消息切页重进仍在、历史失败显示原因、保存失败明示、未入群不假「已连接」、方向盘默认小圆钮 · due=真机逐项确认后落完成态。

## v0.7.68（2026-12-03）群聊历史零 token（服务端 GH_PAT 代理）
- 起因：用户截图反馈群聊看不到历史、发了切页就没；v0.7.67 根治四根因后仍卡在「未配置 token，消息仅本机可见」。用户点破正解——把钥匙放腾讯云，让云函数自己从仓库拉。查证确认：signer_fn 云函数环境变量已有 GH_PAT 指向同一私有仓（account_store.py:20-21），资源板 action=board 已有零 token 套路，群聊历史漏迁。
- 施工（P1服务端→P2客户端→P3机检出包，未跳步）：
  - P1 服务端：新建 chat_store.py（ChatService：list 全员读免登录+90s缓存、append 账号+hash自证登录态门槛+from格式校验、每人上限200条、ts正序）；index.py 加 action=chat(list/append)；deploy.py 打包清单加 chat_store.py。py_compile + MemLedger 自测（空/写/读/正序/limit/错hash/空文本/from注入/超长/上限200 全过）。身份边界如实标注：from 是 IM userID 与账号 device 指纹不同套，服务端不强绑定，靠 UserSig 实时层认证。
  - 部署：GH_PAT 只读探测 200（私有仓 main）；deploy.py update → UPDATE_OK 4b95a6df；云端实测 action=chat list 返回 code=200 msgs=2（含历史 test + 种子消息）——证明服务端读到账本历史。
  - P2 客户端：新建 ChatClient（仿 BoardClient 零 token，list GET 免登录/append POST 账号自证）；ImHub 持久化与历史改走 ChatClient 主路，GitLedger 保留降级兜底（云函数不可用且配过 token 的设备仍可读写）；类头注释同步。编译 BUILD SUCCESSFUL rc=0。
  - P3 机检：新增 G25a-e（服务端chat/云函数路由/打包含chat/客户端ChatClient/ImHub主路云函数）+ FORBID 禁回退 + 变异32/33；G24 旧锚点随 v0.7.68 语义演进同步（Fail文案变「云端/账本」、GitLedger从主路变降级属合法保留删误伤FORBID）；selftest 32/32→34/34。
- 校验：account_gate 实扫 226/226、正反向 34/34；claim 5/5；panel 13/13、capability 36/36、history 15 覆盖；云端 chat 接口实测 200+真实历史；版本 0.7.68/code121。
- 出包：ship.sh 后台，SHIP_OK ver=0.7.68 code=121 md5=17246abfebee486423f3cb304801f4e9 size=76290618 apk=/workspace/交付/知源-v0.7.68-群聊零token版-debug.apk。
- owner=我 · 状态=已出包待真机 · next=SHIP_OK 后回填 md5 并真机确认：群聊进页面即拉到全员历史（无需配token）、发消息切页仍在、云端不可用时配过token的设备可降级 · due=真机逐项确认后落完成态。

## v0.7.69（2026-12-03）一键测活仅星耀/作者号
- 起因：用户截图（分享板块「一键测活（全部资源）」按钮）要求「一键测活设置成仅星耀用户可用」，随后澄清「仅星耀和作者号可用，也就是作者号豁免」。
- 施工（单目标四层，未跳步）：
  - 真源：RightsTable 矩阵「一键测活」行 `-|+|+|+|+` → `-|-|-|-|+`（仅星耀）——39项真源唯一，展示与门禁同源。
  - 门禁：RoleGate 加 `canProbe(role)=RightsTable.can(role,"一键测活")`；HomeScreen 加 `canProbeNow()=RoleGate.canProbe(activeRole)||accountAuthor` 单一门禁（星耀 OR 作者号 whoami 真值，与 canEditRules||accountAuthor 同口径）。AppShell→HomeScreen 已传 accountAuthor 真值(:630-633)。
  - UI：按钮全员可见，无权灰显🔒文案「🔒 一键测活（星耀/作者）」+点击 Toast 升级引导；有权才显示「一键测活（全部资源）」。
  - 逻辑双闸：runProbeAll() 开头 `if(!canProbeNow())` 拦截，防绕过 UI 直调；按钮 enabled 保持 !probeBusy。
- 机检：G15 旧矩阵断言同步新值；新增 G26(单一门禁/双闸/UI文案/引导)+G26b(RoleGate真源)+FORBID(矩阵旧值/无门禁直调)+变异34(矩阵回退)/35(作者号豁免抹掉)；selftest 34/34→36/36。
- 校验：account_gate 实扫 234/234、正反向 36/36；claim 5/5；panel 13/13、capability 36/36、history 15 覆盖；Gradle BUILD SUCCESSFUL rc=0；版本 0.7.69/code122。
- 出包：ship.sh 后台，SHIP_OK ver=0.7.69 code=122 md5=29931243269d7b3626e7f3f787166701 size=76290618 apk=/workspace/交付/知源-v0.7.69-一键测活门禁版-debug.apk。
- owner=我 · 状态=已出包待真机 · next=SHIP_OK 后回填 md5 并真机确认：青铜/黄金/体验/钻石点一键测活灰显🔒弹升级引导不执行；星耀可点执行；作者号(whoami真值)即使显示档位非星耀也可点 · due=真机逐项确认后落完成态。

## v0.7.70（2026-12-03）工坊知源浏览器·凭证采集
- 起因：用户视频（Via 浏览器登录 drive.uc.cn 后「查看 Cookie」读 ctoken/UDRIVE_TRANSFER_SESS 并复制）要求工坊做 cookie 提取，且要通用浏览器+采集能力。查证：Via 读的是 WebView 内核 cookie 库（HttpOnly 可读），非 JS document.cookie；CloudLoginSheet.kt:317-345 已有同层内核提取实现可复用。区分 PROGRESS.md:557 反对的「偷偷内嵌 WebView 抓 callback 冒充扫码」——本次是用户主动打开/登录/点提取的显式面板，性质不同。
- 方案收敛：浏览器只负责能可靠拿到的层（当前域 cookie + 迅雷 localStorage.x_token + 网页实际发出的 x-* 键名）；OAuth access_token / captcha_token / device_id 走 pan_shim 已有扫码/本地生成/服务端申请通道，UI 如实标注「走现有通道」不伪造（S-07/B-02）。落库复用 CredentialStore.save → cred_store.py 0600，不重造第二通道（B-08）。
- 施工（P1-P5 未跳步）：
  - P1 新建 control/CookieCapture.kt：纯函数层（platformOf 域映射12家 / mask 脱敏只留键名+值前8位 / keyCount / authHeaderKeys 只收 x-* 键名不收值），无副作用不落盘不写日志。
  - P2 新建 ui/BrowserCapturePanel.kt：通用 WebView 任意网址（地址栏/前进后退刷新/4快捷站点/桌面UA）+ shouldInterceptRequest 只收 x-* 键名 + CookieManager.getCookie 内核读当前域 + 迅雷 evaluateJavascript 读 localStorage.x_token + 四层状态如实展示 + 未知站点只脱敏不落库 + 凭证经 CredentialStore.save 落本机。首次编译被 check_scroll.py MO-12 拦（内层套 verticalScroll 触发 infinity max height 崩溃）——根治：去掉内层滚动，与工坊其他二级页同级靠 AppShell 外层 pageScroll，不登记白名单绕过。
  - P3 工坊接线：items 加「知源浏览器」🌐；pipelineRightKey 映射全员键「云盘净化」→ 不设🔒不标灰不拦（G20 锚点 val locked = !RightsTable.can 保持不动）；PipelineScreen 加 browserOpen 状态+when 分支+面板渲染。
  - P4 机检：account_gate.py 新增 G27a/b/c（工坊入口全员/解析层纯函数/浏览器采集与复用凭证库）+ FORBID 禁挂回门禁·禁凭证写日志·禁自建落库 + 变异36/37；selftest 38/38。
  - P5 版本 v0.7.70/code123 三处联动；RELEASES 占位行+回填；claim 4/4。
- 校验：account_gate 实扫 259/259、正反向 38/38；claim 4/4；panel 13/13、capability 36/36、history 15；undefined 3 文件、ui_token 绿；check_scroll PASS+selftest；release_check PASS name=0.7.70 code=123。
- 出包：ship.sh 后台，SHIP_OK ver=0.7.70 code=123 md5=cf79217183d26dc59895ea5a4195feac size=76323386 apk=/workspace/交付/知源-v0.7.70-知源浏览器凭证采集版-debug.apk。
- 边界（如实）：浏览器 cookie 库与系统 Chrome/Via 不共享，只在本面板登录过的域读得到；OAuth/captcha/device 非浏览器可抓，仍走现有通道；https-only（manifest 禁明文），http 站点打不开。
- owner=我 · 状态=已出包待真机 · next=真机确认：工坊第5卡🌐全员可点无🔒、地址栏开任意网址、登录后点提取读到当前域 cookie（脱敏预览）、迅雷能取 x_token、非网盘站不落库 · due=真机逐项确认后落完成态。

## v0.7.71（2026-12-03）知源浏览器改纯CK提取器
- 起因：用户真机反馈 v0.7.70「没有登录界面么…你这是接通网盘还是咋了…逻辑上应该是从这里提取ck然后到云盘复制」，并明确「这是单独的技能：①实现浏览器功能 ②有采集能力」。三质疑坐实：浏览器只 getCookie(:77)+localStorage.x_token(:100)，顶部「①OAuth令牌已采集」是读本机凭证库历史态(:52/:130)与面板无关，属误导展示；「登录界面」Via 也不另做，用网站自身登录页；「到云盘」底层本就通(共用CredentialStore)。出修正效果图 /workspace/交付/知源浏览器-CK提取到云盘-修正效果图.html。
- 施工（P1-P3 未跳步）：
  - P1 重写 ui/BrowserCapturePanel.kt：删四层凭证状态面板(OAuth/请求头/Cookie层/本地生成)；改四步引导(输入→登录→提取→云盘)+登录态弱判定置灰提取按钮+登录后点亮+脱敏预览+「去云盘」出口；签名改 onBack+onGoCloud 双回调；onPageFinished 后 refreshLogin。
  - control/CookieCapture.kt 新增 isLoggedIn(plat,cookie)：确证平台用标志键(baidu=BDUSS/uc=ctoken)，其余平台「键数>=2」启发式，未知站点不拦；不编造各平台私有字段(S-07)，判不了就不算登录(B-02三态)。
  - P2 MainActivity：AppNav 新增全局 goCloud 回调(NavPad.kt:goCloud)，AppShell LaunchedEffect 绑定 goTab(云盘)；面板 onGoCloud 走 AppNav.goCloud?.invoke()。关键：不动 PipelineScreen 签名——G16 锚点写死 `fun PipelineScreen(deviceId: String, role: Role) {`，首版改签名致 G16 红，回退改用 AppNav 全局回调正门(复用 back/forward 现成机制)，非绕过。
  - P2 机检：account_gate.py G27a/b/c 锚点重写(双回调/四步引导/isLoggedIn/置灰/去云盘出口)，FORBID 新增禁四层状态回退(凭证采集状态/OAuth令牌/请求头鉴权/本地生成/shouldInterceptRequest)，变异38(四层回退)/39(去云盘出口抹掉)；selftest 40/40。
  - P3 版本 v0.7.71/code124 三处联动；RELEASES 占位行+回填；claim 4/4(absent 校验无四层状态)。
- 校验：account_gate 实扫 267/267、正反向 40/40；claim 4/4；panel 13/13、capability 36/36、history 15；check_scroll PASS；release_check PASS name=0.7.71 code=124。
- 出包：ship.sh SHIP_OK ver=0.7.71 code=124 md5=3383813be2eb2850f15cf916f172e527 size=76323386 apk=/workspace/交付/知源-v0.7.71-知源浏览器纯CK提取版-debug.apk。
- 边界（如实）：登录态判定是弱判定(标志键/键数启发式)，仅用于置灰提取按钮、非门禁；登录用网站自身页面(App 不另做)，Via 同理；未知站点只脱敏不落库；凭证只走本机0600。
- owner=我 · 状态=已出包待真机 · next=真机确认：工坊🌐卡进去顶部是四步引导无四层凭证状态、打开 pan.baidu.com 显示百度自身登录页、未登录时提取置灰、登录后点亮并提取、脱敏预览下有「去云盘」按钮直跳云盘tab且对应平台显示已绑定 · due=真机逐项确认后落完成态。

## v0.7.72（2026-12-03）知源浏览器·完整浏览器主体+工具箱采集
- 起因：用户真机反馈 v0.7.71「把功能全砍了，先做纯粹的浏览器，看看用哪一个好，在浏览器的基础上实现刚才说的那些功能才是正确选择」，附两张参考图（极简浏览器 / 迅雷浏览器）。定性：v0.7.70 浏览器只是采集壳、v0.7.71 砍光采集，都不对；正解=完整浏览器做底座、采集作为浏览器上的工具层叠加，两者都要。
- 内核选型（回答"用哪一个好"）：两张参考图本质都是 Chromium/WebView 套壳；Android WebView 是唯一 App 内完全可控、且能读 cookie/拦请求头/JS 取值、零增量体积（系统自带）的内核；Custom Tabs 进程隔离读不到 cookie、GeckoView +几十MB、外部浏览器无法回传凭证给 App，均否决。项目已有 CloudLoginSheet.kt WebView 提取正门可复用。
- 施工（P1-P3 未跳步）：
  - P1 重写 ui/BrowserCapturePanel.kt：完整浏览器主体=主页快捷站点网格(UC/百度/夸克/迅雷)+地址栏+前进后退刷新主页+固定高度WebView+底部工具栏；采集归位到工具箱抽屉（菜单弹出，不侵占主界面）：四层状态(Cookie内核读/请求头x-*只观察不拦截/迅雷x_token/OAuth走现有通道如实标注)+提取按钮+脱敏预览+去云盘出口；shouldInterceptRequest 只收 x-* 键名不拦请求。不套内层 verticalScroll（MO-12）。清掉未用 ctx 与 LocalContext import。
  - P2 机检：account_gate.py G27 注释段+G27c 锚点从"纯提取"改回"完整浏览器+分层采集工具箱"；FORBID 撤销 shouldInterceptRequest 禁项（新面板合法使用），保留禁误导四层状态；变异37 替换串同步 save(p、新增变异40 测"砍浏览器主体"；selftest 41/41。实扫 274/274。
  - P3 版本 v0.7.72/code125 三处联动；RELEASES 占位行+回填；claim 5/5（C1-C5）。
- 校验：account_gate 实扫 274/274、正反向 41/41；claim 5/5；panel 13/13、capability 36/36、history 15；check_scroll PASS；undefined 绿；ui_token 绿；release_check PASS name=0.7.72 code=125。
- 出包：ship.sh SHIP_OK ver=0.7.72 code=125 md5=856f60169ec39658807311c19240b407 size=76323382 apk=/workspace/交付/知源-v0.7.72-完整浏览器加工具箱采集版-debug.apk。
- 边界（如实）：浏览器 cookie 库与系统 Chrome/Via 不共享，只在本面板登录过的域读得到；请求头 x-* 只收键名不收值；OAuth/captcha/device 仍走 pan_shim 现有通道不伪造；未知站点只脱敏不落库；凭证只走本机0600；https-only。
- owner=我 · 状态=已出包待真机 · next=真机确认：工坊🌐卡进去是完整浏览器(快捷网格+地址栏+导航+底部工具栏)、任意网址可开、登录用网站自身页面、菜单里有工具箱入口、工具箱内四层采集状态+提取+脱敏预览+去云盘、请求头只观察不拦页面 · due=真机逐项确认后落完成态。

## v0.7.73（2026-12-03）按用户要求移除知源浏览器
- 起因：v0.7.72 真机反馈「打开个网址都打不开」，定位根因（地址栏 OutlinedTextField 只有 onValueChange、无回车/打开按钮触发 navigate；快捷站点走 navigate 故能点）。修复到一半用户改口「把你做的浏览器取消吧，看不下去了，删除他」——立即停修，转删除。
- 删除范围（全量引用零残留）：
  - 文件：删 ui/BrowserCapturePanel.kt、control/CookieCapture.kt。
  - MainActivity.kt：pipelineRightKey 去「知源浏览器」映射；items 回退 4 卡；去🌐图标；删 browserOpen 状态、when 分支、if(browserOpen) 面板渲染、条件里的 browserOpen、AppNav.goCloud 绑定与注释。
  - NavPad.kt：AppNav 删 goCloud 回调及其注释。
  - verify/account_gate.py：删 G27a/b/c 锚点、FORBID 浏览器回退项、变异36-40、COOKIE_CAPTURE/BROWSER_PANEL 两常量、G27 注释段；selftest 41→35、实扫 234/234。
  - claims/v0.7.73.json：3 项删除验收 claim（C1 工坊回退4卡+无残留锚点、C2 机检删G27、C3 版本联动），用现存文件 absent 类型（absent 对已删文件会红，故不指已删文件）。
- 校验：源码+机检 grep 零残留；account_gate 234/234、selftest 35/35；undefined PASS 3 文件；check_scroll PASS；claim 3/3；release_check PASS name=0.7.73 code=126。
- 出包：ship.sh SHIP_OK ver=0.7.73 code=126 md5=e6d324f9ee29f0de1ef3950eb4da50a9 size=76290614 apk=/workspace/交付/知源-v0.7.73-移除浏览器版-debug.apk。
- 边界：仅移除浏览器功能本身；云盘 tab 的凭证体系（CredentialStore/CasAuth/pan_shim）未动，原有登录/下载不受影响。v0.7.70-0.7.72 的 APK 与 RELEASES 历史行保留（历史交付记录不删）。
- owner=我 · 状态=已出包待真机 · next=真机确认工坊回到4卡（无🌐浏览器）、其余功能不变 · due=真机确认后落完成态。

## v0.7.74（2026-12-03）探源司判据移植进云端 probe_engine（端侧零发版）
- 起因：用户问「520pro 探源司有啥能力、如何接进知源 app」，选定推荐主线 P0——只改云端判据，端侧零发版。
- 定性（B-06 实查）：真判活走云端 action=probe（index.py:247 + BoardClient.kt:148），端侧 probe_alive.py 是遗留简化 HEAD 版不在调用链；云端 probe_engine.py 已有三态+死因码+12家注册表，唯一缺口是「真出流验证」（旧版 GET 读 64KB 页面正文就算活，没验真能下载）。
- 移植（借鉴思想非搬库脚本，PROGRESS:826 决议）：探源司 livecheck.py 9342 行写死 ~/.codebuddy/skills 路径+依赖 tvbox-core，不能当云函数；只移植两条判据思想——① 真出流：直链 Range: bytes=0-1023 真拿到字节才算活；② death_cause 死因分型：只归类原因不改判定（对齐 livecheck.py:606 三态契约）。
- 改动（/workspace/交付/signer_fn/）：
  - probe_engine.py 增量：DIRECT_EXT 直链扩展名表（mp4/zip/apk/pdf 等，网盘域名在 _route 里优先于扩展名，pan.baidu.com/x.mp4 仍走 pan 判据）；_probe_stream() Range 探测 + _classify_stream() 三态（206+字节/200+非html字节→alive，404/410→dead，403/412/429/5xx→unknown，200+html/零字节→unknown）；_judge_direct() 异常兜 unknown 不误杀；death_cause() 网盘语境分型（网络不可达/服务端故障/反爬拦截/需登录/需渲染/人工复核/资源已删除/分享已过期），先特殊后一般（412 反爬优先于泛化需登录）；judge() 出口新增 deathCause 字段（端侧可选读，state/detail/provider/stateZh 原样不变→零发版）。
  - selftest_probe.py 新建：32 项离线自验（路由6/真出流9/分型7/三态异常兜底2/judge出口4/批量同序4），注入假 _probe_stream 不联网。
- 排错：首轮 31/32，death_cause 对「需登录/反爬 HTTP 412」误判成「需登录」——根因分型顺序泛化项在前，按探源司「先特殊后一般」改判据顺序（改源码非迁就测试），复跑 32/32。
- 验证：py_compile OK；selftest_probe 32/32；selftest.py / selftest_account.py / selftest_board.py 三套回归 ALL_PASS；deploy.py update UPDATE_OK(e8eadfa9) status ACTIVE；线上只读冒烟 action=probe 假账号 404 账号不存在（鉴权生效）、非法 items 400（probe 分支已上线）。
- 部署：SCF signer 广州，URL https://1540733190-ft53p2ehtn.ap-guangzhou.tencentscf.com。probe_engine.py 已在 deploy.py 打包清单。
- 边界（如实）：① 真出流只对「路径以文件扩展名结尾的直链」生效，网盘分享页仍走保守页面判据；② 判活是概率判断（NIST 87.6%~93.4%），三态+死因分型+人工兜底是正解；③ deathCause 为新增可选字段，旧端侧不读不影响；④ 本次仅云端改动，端侧 APK 不变（v0.7.73 仍是最新包）。
- owner=我 · 状态=已上线待真机 · next=真机工坊「云盘净化」测活确认：直链资源显示「真出流 N 字节·存活」、失效显示死因分型、超时/需登录显示无法判定不误删；真机验后再定 P1（下载前 Range 探测）/P2（采料判据对齐）· due=真机逐项确认后落完成态。
