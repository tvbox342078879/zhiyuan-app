#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""账号系统权限联动闸（G1-G9）：验签身份 baseline 与生效角色 activeRole 分层后，
切档/后门/跨设备统一改 activeRole，功能门禁与配额统一读 activeRole，普通用户隔离；
G7 锁账号卡两区 UI（身份 baseline / 作者五档切档+后门 + 一行状态条，功能等级块已删）；
G8 锁账号系统为宫格同层入口（与每日签到平级，点开才展开账号卡，不再常驻宫格顶部）；
G9 锁去重重排：账号卡无「②功能等级/5项权限清单」，权益唯一真源在等级卡。
G10 锁权益矩阵：我的等级页按 app 板块分区 × 五档绿圈/红圈/配额，当前档位浅黄高亮，数据真源 39 项不可删。
G11 锁升级通道正名：权益宫格入口/矩阵项「授权码升级」=全员输入授权码验证升级（全员开放）；作者签发=授权通道已在中台单列（作者专属），禁回退成「签发授权码」名实不符。
G12 锁补签根治：makeUp 一次补齐 lastDay+1..targetDay 全缺口（need 张卡）、lastDay 推进到补签日、连续+need、半分+need；UI 传 target=today-1 且仅缺口>0 显示。
G13 锁归零补完：loadCheckIn 本地分支解析失败抛 CheckInLoadFailed（不再 runCatching 折叠真0），CLOUD 分支已有。
G14 锁半分显示：pointsText 处理奇数半分输出 .5，积分显示/台账/密码箱全走它，pts 类型 String?。
G15 锁权益真源单一化：RightsTable.ROWS 为 39 项唯一真源，RoleGate/PanelActions/展示矩阵全读它，禁 MainActivity 内联矩阵。
G16 锁越权修复：授权上架=仅作者、删除任意=仅作者、重命名/移动=黄金+（从矩阵推导）。
G17 锁拿不到修复：取直链=黄金+、链接信息=全员、资源搜索=全员。
G18 锁配额真源：发布 青铜1/黄金4、下载线程 青铜锁16(仅8/16)/黄金32/体验钻石星耀64 与矩阵一致。
G16 锁可见性统一：中台7格恒渲染(无if canManage整组隐藏)+每格rightKey锁定态；数据找回钻石+；工坊传role按矩阵锁；宝藏页钻石+锁。
G17 锁给错修复：增量/全量同步钻石+（不再复用canSearch）、云盘搜索全员文案。

用法：python3 account_gate.py            # 实扫
      python3 account_gate.py --selftest # 正反变异自检
"""
import sys, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app/src/main/java/com/netdisk/app/ui/MainActivity.kt"
ROLE_GATE = ROOT / "app/src/main/java/com/netdisk/app/control/RoleGate.kt"
TIER = ROOT / "app/src/main/java/com/netdisk/app/control/Tier.kt"
# v0.7.105 退役：signer_fn 云函数服务端交付物（board/chat/index/deploy）已弃用，
# 相关服务端闸 G6_服务端TRIAL/G18b_服务端配额/G25a/b/c 一并移除，仅保留本地客户端闸。
ENGINE = ROOT / "app/src/main/java/com/netdisk/app/control/CheckInEngine.kt"
LEDGER = ROOT / "app/src/main/java/com/netdisk/app/control/LedgerStore.kt"
RIGHTS = ROOT / "app/src/main/java/com/netdisk/app/control/RightsTable.kt"
PANEL = ROOT / "app/src/main/java/com/netdisk/app/control/PanelActions.kt"
TREASURE = ROOT / "app/src/main/java/com/netdisk/app/ui/TreasureScreen.kt"
PREFS = ROOT / "app/src/main/java/com/netdisk/app/control/Prefs.kt"
NAVPAD = ROOT / "app/src/main/java/com/netdisk/app/ui/NavPad.kt"
IMHUB = ROOT / "app/src/main/java/com/netdisk/app/im/ImHub.kt"
IMLIVE = ROOT / "app/src/main/java/com/netdisk/app/ui/ImLivePanel.kt"
CHATCLIENT = ROOT / "app/src/main/java/com/netdisk/app/control/ChatClient.kt"

def txt(p):
    return p.read_text(encoding="utf-8") if p.exists() else ""

ANCHORS = {
    "G1_分层": (APP, [
        "fun AppShell(baseRole: Role,",
        "var activeRole by remember { mutableStateOf(baseRole) }",
        "var authorBaseline by remember { mutableStateOf(baseRole == Role.AUTHOR) }",
        "if (!authorBaseline) activeRole = baseRole",
    ]),
    "G2_切档五档含TRIAL": (APP, [
        '"trial" to "体验⏱"',
        "onTierChanged = { activeRole = roleOfTier(it) ?: baseRole }",
        '"TRIAL" -> Role.TRIAL',
    ]),
    "G3_后门": (APP, [
        "onRestoreAuthor = { activeRole = Role.AUTHOR }",
        'BoardClient.setTestTier(ctx, "off")',
        'Text("高级 · 恢复作者身份"',
        "if (authorBaseline) AuthorTierSwitchCard(ctx, onTierChanged, onRestoreAuthor)",
    ]),
    "G4_跨设备": (APP, [
        'if (r.testTier.isNotBlank()) (roleOfTier(r.tier) ?: Role.AUTHOR) else Role.AUTHOR',
    ]),
    "G5_门禁读activeRole": (APP, [
        "ConsoleScreen(deviceId, activeRole, isAuthor)",
        "NetDiskScreen(activeRole, deviceId)",
        "ProfileScreen(activeRole, license, deviceId, onLicense, authorBaseline",
        "if (RoleGate.canSign(role)) {",   # v0.1.1：签发区改块形式，中台 issue 入口仍走 SignCard
    ]),
    "G6_客户端配额": (TIER, [
        "Role.DIAMOND, Role.TRIAL -> DIAMOND",
    ]),
    # G7 账号卡两区 UI：锁住"面板真变了"——身份 baseline + 一行状态条 + 作者五档切档+后门
    "G7_账号卡两区UI": (APP, [
        'fun AccountCard(deviceId: String, onRefresh: () -> Unit = {}, accountRole: String = "",',
        'displayRole: Role = Role.GUEST, authorBaseline: Boolean = false,',
        'Text("当前身份：", fontSize = 11.sp, color = Color.Gray)',
        'LevelBadge(displayRole)',
        'Text("查看权益 →"',
        'val curTier = Tier.baseOf(displayRole)',
        'if (authorBaseline) AuthorTierSwitchCard(ctx, onTierChanged, onRestoreAuthor)',
    ]),
    # G8 账号系统宫格同层入口：与每日签到平级；点开才展开账号卡；首屏不再常驻大卡
    # v0.1.1：「我的等级」改名「权益速览」，锚点同步（改名不改门禁语义）
    "G8_账号系统宫格入口": (APP, [
        'val items = listOf("账号系统", "权益速览", "每日签到", "授权码升级", "下载线程") +',
        '"账号系统" to "👤"',
        '"账号系统" to Color(0xFF6A5ACD)',
        'if (rightsOpen == "账号系统") AccountCard(deviceId, accountRole = accountRole, displayRole = displayRole,',
    ]),
    # G9 去重重排：权益唯一真源在「权益速览」四列表格；账号卡不再重复当前等级/权限清单
    # v0.1.1：「我的等级」改名「权益速览」，锚点同步
    "G9_去重重排": (APP, [
        'Text("如何升级等级"',
        'if (authorBaseline) Text("作者切档请到「账号系统」→"',
        'modifier = Modifier.clickable { onNavigate("权益速览") })',
    ]),
    # G10 权益矩阵：按 app 板块分区 × 五档，绿圈开放/红圈不开放/数字配额，当前档位浅黄高亮
    "G10_权益矩阵": (APP, [
        'val rightsMatrix = RightsTable.ROWS',
        'val hiCol = when (displayRole) {',
        'Text("●", fontSize = 11.sp, color = if (open) OK else BAD)',
        'Text(t, fontSize = 9.sp, fontWeight = FontWeight.Bold,',
        'Text("等级权益一览（绿●开放 · 红●不开放 · 数字=配额/线程）"',
    ]),
    # G15 权益真源单一化：39 项矩阵在 RightsTable，门禁全读它
    "G15_权益真源": (RIGHTS, [
        'object RightsTable {',
        'val ROWS = listOf(',
        '"#首页 · 资源"',
        '"一键测活|-|-|-|-|+"',   # v0.7.69 仅星耀
        '"发布 · 网盘/日|1条|4条|20|20|∞"',
        '"删除 / 清历史|-|-|+|+|+"',
        '"授权上架资源|-|-|-|-|+"',
        '"宝藏页|-|-|-|+|+"',
        '"授权码升级|+|+|+|+|+"',
        'fun minRoleOf(feature: String): Role?',
        'fun can(role: Role, feature: String): Boolean',
        'private fun colOf(role: Role) = when (role) {',
        'Role.TRIAL -> 2',
        'fun can(role: Role, feature: String): Boolean = cell(feature, role) != "-"',
    ]),
    "G15b_门禁读真源": (ROLE_GATE, [
        'fun canSearch(role: Role) = RightsTable.can(role, "资源搜索")',
        'fun canAuthorizeSite(role: Role) = RightsTable.can(role, "授权上架资源")',
        'fun canSeeConsole(role: Role) = RightsTable.can(role, "中台只读")',
        'fun canEditRules(role: Role) = RightsTable.can(role, "发授权码 / 规则设置")',
        'fun canDeleteAny(role: Role) = RightsTable.can(role, "删除任意资源")',
    ]),
    "G15c_面板读真源": (PANEL, [
        'fun rank(r: Role) = RightsTable.rank(r)',
        'ActionScope.INTRINSIC, "删除 / 清历史")',
        'ActionScope.PLATFORM, "取直链")',
        'ActionScope.PLATFORM, "链接信息")',
        'val rightKey: String = ""',
        'fun unlocked(role: Role, a: PanelAction): Boolean',
        'return RightsTable.can(role, key)',
    ]),
    # G12 补签根治：一次补齐多缺口 + lastDay 推进 + 连续/积分按 need 计
    "G12_补签根治": (ENGINE, [
        'fun pointsText(half: Int): String = if (half % 2 == 0) "${half / 2}" else "${half / 2}.5"',
        'if (s.cards <= 0) return Result(s, "没有补签卡", ok = false)',
        'if (s.lastDay < 0) return Result(s, "尚无签到记录，请先签到一天", ok = false)',
        'val need = (targetDay - s.lastDay).toInt()',
        'if (s.cards < need) return Result(s, "补 $need 天需 $need 张卡，现有 ${s.cards} 张", ok = false)',
        'val bridgedStreak = s.streak + need',
        'lastDay = targetDay,                        // 关键：推进到补签日，今天签到不再断签',
    ]),
    "G12b_补签UI": (APP, [
        'if (cur.cards > 0 && cur.lastDay < today - 1) {',
        'val target = today - 1  // v0.7.62 一次补齐到昨天，补完今天签到即连续',
        'Text("补签缺口 ${today - 1 - cur.lastDay} 天（保连续 · 每卡 +0.5 积分）")',
    ]),
    # G13 归零补完：本地分支解析失败抛错，禁止折叠真 0
    "G13_归零补完": (LEDGER, [
        'throw CheckInLoadFailed(e.message ?: e.javaClass.simpleName)',
        '// v0.7.62 归零补完：本地分支解析失败同样抛错，禁止 runCatching 折叠成真 0 再写回覆盖',
    ]),
    # G14 半分显示：整数除法已全部换 pointsText
    "G14_半分显示": (APP, [
        'var pts by remember { mutableStateOf<String?>(null) }',
        'Text("积分 ${CheckInEngine.pointsText(cur.totalHalfPoints)}", style = MaterialTheme.typography.bodyMedium)',
        'CheckInEngine.pointsText(ledger.loadCheckIn().totalHalfPoints)',
    ]),
    "G16_可见性统一": (APP, [
        'val tiles = listOf(',
        'ConsoleTile("issue", "🔑", "发授权码", Color(0xFFB8860B), rightKey = "发授权码 / 规则设置")',
        'val tileLocked = t.rightKey.isNotBlank() && !RightsTable.can(role, t.rightKey)',
        'if (curLocked) {',
        'DataRecoveryScreen(ctx, deviceId, RightsTable.can(role, "数据找回"))',
        'fun PipelineScreen(deviceId: String, role: Role, onOpenMusic: () -> Unit) {',
        'PipelineGrid(ctx, role) { name ->',
        '"宝藏" -> TreasureScreen(activeRole)',
    ]),
    "G16b_宝藏锁": (TREASURE, [
        'fun TreasureScreen(role: Role) {',
        'val treasureLocked = !RightsTable.can(role, "宝藏页")',
        'if (treasureLocked) {',
    ]),
    "G17_给错修复": (APP, [
        'val canSync = RightsTable.can(role, "增量同步")',
        'Text(if (cloudScanning) "同步中…" else if (canSync) "增量同步·20秒" else "🔒增量同步·钻石+")',
        'placeholder = { Text("搜我的云盘（文件+文件夹，本地索引）", fontSize = 12.sp) },',
    ]),
    "G18_配额真源": (TIER, [
        'BRONZE("青铜", 1)',
        'GOLD("黄金", 4)',
        'DIAMOND("钻石", 20)',
    ]),
    "G18c_矩阵配额": (RIGHTS, [
        '"发布 · 网盘/日|1条|4条|20|20|∞"',
        '"发布 · 书签/日|1条|4条|20|20|∞"',
    ]),
    # G19 线程档位：青铜默认16/仅8-16，黄金32，体验钻石星耀64；UI 只渲染本档可选值
    "G19_青铜线程16": (PREFS, [
        'const val BRONZE_DEFAULT = 16',
        'const val BRONZE_MAX = 16',
        'fun optionsFor(r: Role): List<Int> = if (r == Role.GUEST) listOf(8, 16) else OPTIONS',
        'fun defaultOf(r: Role) = if (r == Role.GUEST) BRONZE_DEFAULT else DEFAULT_CHUNKS',
        'Role.GUEST -> BRONZE_MAX',
    ]),
    "G19b_矩阵线程": (RIGHTS, [
        '"下载线程上限|8/16|8–32|8–64|8–64|8–64"',
    ]),
    "G19c_UI只渲染本档": (APP, [
        'val threadOpts = Prefs.optionsFor(role)',
        'threadOpts.forEach { n ->',
    ]),
    "G19d_RoleGate同源": (ROLE_GATE, [
        'fun threadCap(role: Role) = Prefs.capOf(role)',
    ]),
    # G20 工坊上锁标志：无权项带🔒角标但保留原色（不标灰），映射函数宫格与点击共用
    "G20_工坊锁标志": (APP, [
        'private fun pipelineRightKey(name: String) = when (name)',
        'val locked = !RightsTable.can(role, rk)',
        'IconTile(icon, if (locked) "$name 🔒" else name, CRYSTAL_PRIMARY, heightDp = 84,',
    ]),
    # G20b 改名显示层：内部 id 不动（OrderStore 持久化不迁移），仅渲染层映射
    "G20b_改名显示": (APP, [
        'private fun navLabel(name: String) = when (name)',
        '"首页" -> "i安"',
        'private fun subLabel(name: String) = when (name)',
        '"资源" -> "分享"',
        '"知源" -> "教程"',
        'Text(navLabel(t), fontSize = 11.sp',
        'Text(subLabel(t), fontSize = 10.5.sp',
    ]),
    "G20c_教程内容": (APP, [
        'PoolCard("教程", "App 功能使用指导")',
    ]),
    # G21 v0.7.65 分享页精简：统一下载/卡片下载删除，工坊为唯一下载入口；发布块保留
    "G21_分享页精简": (APP, [
        '// v0.7.65 分享页统一下载/卡片下载入口已移除',
        '＋ 发布资源（网盘 / 书签 / 官池）',
    ]),
    # G22 v0.7.66 搜索态纯结果视图：searching 门控两处整段隐藏 + ✕清空 + probeFilter豁免 + 专门空态
    "G22_搜索态隐藏": (APP, [
        'val searching = query.isNotBlank()',
        'if (!searching) {',
        '} // v0.7.66 !searching 发布表单段结束',
        '} // v0.7.66 !searching 筛选+异常段结束',
        '.clickable { query = "" }',
        'val filtered = if (searching || probeFilter.isBlank()) merged else merged.filter { stateOf(it.id) == probeFilter }',
        'Text("无匹配资源与群聊消息", style = MaterialTheme.typography.bodySmall, color = Color(0xFF8B8470))',
    ]),
    # G23 v0.7.67 方向盘默认折叠
    "G23_方向盘默认折叠": (NAVPAD, [
        'val DEFAULT_COLLAPSED = true',
        'var collapsed by remember { mutableStateOf(DEFAULT_COLLAPSED) }',
    ]),
    # G24 v0.7.67 群聊四根因根治：单例不丢 / 历史三态 / 持久化可见 / 入群诚实
    "G24a_消息单例": (IMHUB, [
        'private val messageStore = Collections.synchronizedList(mutableListOf<Msg>())',
        'fun rememberMsg(m: Msg): Boolean = synchronized(messageStore)',
        'fun snapshotMessages(): List<Msg> = synchronized(messageStore) { messageStore.toList() }',
    ]),
    "G24b_历史三态": (IMHUB, [
        'sealed class HistoryResult',
        'fun loadChatHistoryResult(limit: Int = 100): HistoryResult',
        'return HistoryResult.Fail("历史读取失败（云端:${e.javaClass.simpleName}/账本:${e2.javaClass.simpleName}）")',
        'is HistoryResult.Ok -> r.msgs',
    ]),
    "G24c_持久化可见": (IMHUB, [
        'sealed class PersistResult',
        'fun persistChatResult(text: String, fromId: String): PersistResult',
        'PersistResult.Unsaved("云端与账本均未保存，消息仅本机可见")',
    ]),
    "G24d_入群诚实": (IMHUB, [
        '@Volatile private var joinOK = false',
        'fun joinedGroup(): Boolean = joinOK && isLoggedIn()',
    ]),
    "G24e_UI接线": (IMLIVE, [
        'var msgs by remember { mutableStateOf(ImHub.snapshotMessages()) }',
        'if (ImHub.rememberMsg(m)) msgs = ImHub.snapshotMessages()',
        'ImHub.joinedGroup() -> "已连接广场 · 已登录"',
        'when (val hr = withContext(Dispatchers.IO) { ImHub.loadChatHistoryResult() })',
        '"已发送·未留存：${pr.reason}"',
        '"历史：$historyErr" else "广场暂无实时消息"',
    ]),
    # G25 v0.7.68 群聊历史零 token：云函数服务端（G25a/b/c）已退役移除，仅留客户端 ChatClient + ImHub 主路
    "G25d_客户端ChatClient": (CHATCLIENT, [
        'object ChatClient {',
        'private const val ENDPOINT = "https://1540733190-ft53p2ehtn.ap-guangzhou.tencentscf.com"',
        'fun list(limit: Int = 100): List<ChatMsg>',
        'fun append(ctx: android.content.Context, from: String, text: String, ts: Long)',
    ]),
    "G25e_ImHub主路云函数": (IMHUB, [
        'import com.netdisk.app.control.ChatClient',
        'ChatClient.append(appCtx, fromId, text, System.currentTimeMillis())',
        'ChatClient.list(limit).map { Triple(it.from, it.text, it.ts) }',
        'GitLedger.loadChat(appCtx, limit).map { Triple(it.from, it.text, it.ts) }',
    ]),
    "G26_一键测活门禁": (APP, [
        'fun canProbeNow(): Boolean = RoleGate.canProbe(activeRole ?: Role.GUEST) || accountAuthor',
        'if (!canProbeNow()) {',
        'val probeLocked = !canProbeNow()',
        '"🔒 测活" else "测活"',
        '"🔒「测活」仅星耀或作者号可用，到「权益」页授权码升级"',
    ]),
    "G26b_RoleGate真源": (ROLE_GATE, [
        'fun canProbe(role: Role) = RightsTable.can(role, "一键测活")',
    ]),
}

# 禁止回归的旧写法：这些若出现说明联动/去重重排被回退
FORBID = [
    (APP, "if (r.role == \"AUTHOR\") effectiveTier = r.tier"),
    (APP, "ProfileScreen(role, license, deviceId, onLicense, accountAuthor"),
    (APP, "ConsoleScreen(deviceId, role, accountAuthor)"),
    (APP, "if (RoleGate.canEditRules(role) || accountAuthor) AuthorTierSwitchCard"),
    # 旧切档藏在二级页的写法回归 → 挡住
    (APP, "作者专属测试档位：本机作者码 OR 账号作者号"),
    # 账号卡回到宫格顶部常驻的写法回归 → 挡住（与每日签到同层入口被破坏）
    (APP, "// P105 账号入口：注册后资料跟账号走、换机登录恢复；零成本账号密码"),
    # v0.7.58 去重回归：账号卡重新铺「②功能等级/5项权限清单」或等级卡回到五档长文 → 挡住
    (APP, 'Text("② 功能等级 · 当前生效"'),
    (APP, '"云盘写入" to RoleGate.canMove(displayRole)'),
    (APP, 'RoleFeatureRow("青铜(游客)"'),
    # v0.7.59 序号标题回归：①③ 两行纯标题删除后不得再出现 → 挡住"看着不简洁"回退
    (APP, 'Text("① 身份 · 验签 baseline（本机独立 · 只读）"'),
    (APP, 'Text("③ 作者切档区（五档 · 仅作者可见）"'),
    # v0.7.60 权益矩阵回归：旧四列表格/旧说明标题回来 → 挡住"面板没变/又乱了"
    (APP, 'Text("等级权益一览（授权码解锁；签到/积分只加配额不加功能）"'),
    (APP, 'Text("核心权益"'),
    (APP, 'listOf("青铜(游客)", "浏览/下载/预览/详情/排序、标失效、群聊/转存/同步"'),
    # v0.7.61 升级通道正名回归：旧「签发授权码」名/作者专属权限回来 → 挡住名实不符
    (APP, '"签发授权码|-|-|-|-|+",'),
    (APP, 'val items = listOf("账号系统", "我的等级", "每日签到", "签发授权码", "下载线程") +'),
    # v0.7.62 签到三修回归：旧补签公式/旧 lastDay 不推进/折叠真0/整数吞半分 → 挡住
    (ENGINE, 'val bridgedStreak = if (anchor < 0) 1 else (anchor - targetDay + 1).toInt() + s.streak'),
    (ENGINE, 'cards = s.cards - 1,'),
    (LEDGER, '}.getOrElse { CheckInEngine.State() }'),
    (APP, 'val target = cur.lastDay + 1'),
    (APP, 'Text("积分 ${cur.totalHalfPoints / 2}", style = MaterialTheme.typography.bodyMedium)'),
    # v0.7.63 权益统一回归：内联矩阵/硬编码门禁/错门槛回退 → 挡住"两张皮/越权/拿不到"
    (APP, 'val rightsMatrix = listOf('),
    (ROLE_GATE, 'fun canSearch(role: Role) = role != Role.GUEST'),
    (ROLE_GATE, 'fun canAuthorizeSite(role: Role) = diamondPlus(role)'),
    (ROLE_GATE, 'fun canSeeConsole(role: Role) = diamondPlus(role)'),
    (PANEL, 'PanelAction("link",     "取直链", "⧉", "取直链",     Role.DIAMOND'),
    (PANEL, 'PanelAction("info",     "链接信息", "◈", "链接信息", Role.DIAMOND'),
    (PANEL, 'PanelAction("rename",   "重命名", "✎", "重命名",     Role.GUEST'),
    (PANEL, 'PanelAction("move",     "移动",   "▣", "移动",       Role.GUEST'),
    (RIGHTS, 'Role.TRIAL -> Role.DIAMOND.ordinal'),
    (PANEL, 'fun unlocked(role: Role, a: PanelAction) = rank(role) <= rank(a.roleNeed)'),
    (APP, 'if (canManage) {\n                add(ConsoleTile("issue"'),
    (APP, 'DataRecoveryScreen(ctx, deviceId, role == Role.AUTHOR)'),
    (APP, '"宝藏" -> TreasureScreen()'),
    (APP, 'fun PipelineScreen(deviceId: String) {'),
    (APP, 'val canSearchCloud = RoleGate.canSearch(role)\n                            // 增量/全量共用'),
    (TIER, 'BRONZE("青铜", 5)'),
    (TIER, 'GOLD("黄金", 10)'),
    # v0.7.64 线程回归：青铜回默认32/可选全档/UI渲染OPTIONS/矩阵旧值 → 挡住"基础档默认16只8/16"被回退
    (PREFS, 'const val DEFAULT_CHUNKS = 32              // 默认档：青铜/黄金锁 32'),
    (PREFS, 'fun capOf(r: Role) = if (r == Role.DIAMOND || r == Role.TRIAL || r == Role.AUTHOR) 64 else LOW_MAX'),
    (PREFS, 'fun setChunks(ctx: Context, v: Int) {\n        if (v !in OPTIONS) return'),
    (APP, 'Prefs.OPTIONS.forEach { n ->'),
    (RIGHTS, '"下载线程上限|基础|8–32|8–64|8–64|8–64"'),
    # v0.7.64 工坊锁/改名回归：无🔒角标、灰显、旧tab名硬编码回退 → 挡住
    (APP, 'IconTile(icon, name, CRYSTAL_PRIMARY, heightDp = 84)\n                    }'),
    (APP, 'IconTile(icon, if (locked) "$name 🔒" else name, if (locked) Color.Gray else CRYSTAL_PRIMARY'),
    (APP, 'Text(t, fontSize = 11.sp,\n                                color = if (selected) CRYSTAL_PRIMARY else Color(0xFF777790)'),
    (APP, 'PoolCard("源头资产库", "")'),
    # v0.7.65 分享页精简回归：统一下载按钮/卡片下载按钮/死函数回来 → 挡住
    (APP, '统一下载（粘贴即下）'),
    (APP, 'PanDownload.parse(p.link)'),
    (APP, 'fun downloadDirect('),
    # v0.7.66 搜索态回退：无 searching 门控 / 旧 filtered / 旧空态 → 挡住"搜索结果页又夹一堆"
    (APP, 'val filtered = if (probeFilter.isBlank()) merged else merged.filter { stateOf(it.id) == probeFilter }'),
    # v0.7.67 群聊回退：内存 remember 消息 / 假连接 / 吞异常的旧历史拉取
    (IMLIVE, 'val msgs = remember { mutableStateListOf<ImHub.Msg>() }'),
    (IMLIVE, 'status = if (ready) "已连接广场 · 已登录"'),
    (IMLIVE, 'val history = withContext(Dispatchers.IO) { ImHub.loadChatHistory() }'),
    (IMLIVE, 'Text("广场暂无实时消息", fontFamily = LiShuFont,'),
    (IMHUB, 'Log.w(TAG, "loadChatHistory fail'),
    # v0.7.68 回退：ImHub 历史/持久化只走本机 token 账本（没云端主路）→ 挡住"没token看不到历史"回归
    (IMHUB, 'val list = try {\n            GitLedger.loadChat(appCtx, limit)'),
    (RIGHTS, '"一键测活|-|+|+|+|+"'),
    (APP, 'Button(onClick = { runProbeAll() }, enabled = !probeBusy,'),
]

def run(content_override=None):
    """返回 (ok, 失败明细列表)。content_override: {path: content} 用于变异自检。"""
    fails = []
    ov = content_override or {}
    for gate, (p, anchors) in ANCHORS.items():
        c = ov.get(str(p), txt(p))
        for a in anchors:
            if a not in c:
                fails.append(f"{gate} 缺锚点: {a[:60]}")
    for p, bad in FORBID:
        c = ov.get(str(p), txt(p))
        if bad in c:
            fails.append(f"回归旧写法: {bad[:60]}")
    # RoleGate 仍只读入参 role（联动靠调用方传 activeRole，不在这里写状态）
    rg = ov.get(str(ROLE_GATE), txt(ROLE_GATE))
    for fn in ("canSeeConsole", "canEditRules", "canSign", "canDeleteAny", "threadCap"):
        if not re.search(r"fun\s+" + fn + r"\(role: Role\)", rg):
            fails.append(f"RoleGate.{fn} 签名异常")
    # 首屏常驻补丁：rightsOpen==null 分支不得再出现 AccountCard 调用
    appc = ov.get(str(APP), txt(APP))
    m = re.search(r"if \(rightsOpen == null\) \{(.{0,400}?)\n    \}", appc, re.S)
    if m and "AccountCard(" in m.group(1):
        fails.append("G8 首屏仍常驻账号卡，应收成宫格入口")
    # G21b 发布块位置：必须在搜索框之后（v0.7.65「发布资源移到搜索下面」）
    # v0.2.41 测活/刷新已挪到标题行（在搜索框之前），故不再用测活作后置参照，
    # 改以「筛选+异常段」注释作后置锚点，确保发布块仍在搜索框之后、数据区之前。
    i_query = appc.find("OutlinedTextField(value = query, onValueChange = { query = it },")
    i_pub = appc.find("＋ 发布资源（网盘 / 书签 / 官池）")
    i_after = appc.find("} // v0.7.66 !searching 筛选+异常段结束")
    if not (0 <= i_query < i_pub < i_after):
        fails.append("G21b 发布块不在搜索框之后/数据区之前，位置回退")
    # G22b 搜索态结构：两处 !searching 门控必须都在（发布段+筛选段），且 searching 声明在群聊命中之前
    i_decl = appc.find("val searching = query.isNotBlank()")
    i_chat = appc.find("群聊 · ${chatHits.size} 条")
    gates = [i for i in (appc.find("if (!searching) {", i_chat), appc.find("if (!searching) {", appc.find("if (!searching) {", i_chat) + 1)) if i >= 0]
    if not (0 <= i_decl < i_chat) or len(gates) < 2:
        fails.append("G22b 搜索态门控缺失或顺序错（searching 须在群聊命中前、两处 !searching 门控）")
    return (not fails), fails

def selftest():
    ok, _ = run()
    assert ok, "正向实扫应全绿"
    # 变异1：抹掉 activeRole 声明 → G1 红
    a = txt(APP).replace("var activeRole by remember { mutableStateOf(baseRole) }", "var activeRole by remember { mutableStateOf(Role.GUEST) }")
    ok1, f1 = run({str(APP): a})
    assert not ok1 and any("G1" in x for x in f1), "变异1 应 G1 红"
    # 变异2：恢复旧门禁调用 → G5 红或回归红
    b = txt(APP).replace("ConsoleScreen(deviceId, activeRole, isAuthor)", "ConsoleScreen(deviceId, role, accountAuthor)")
    ok2, f2 = run({str(APP): b})
    assert not ok2, "变异2 应红"
    # 变异3：退役服务端 TRIAL 闸已移除，改测客户端配额真源抹掉 → G6_客户端配额 红
    c = txt(TIER).replace('Role.DIAMOND, Role.TRIAL -> DIAMOND', '')
    ok3, f3 = run({str(TIER): c})
    assert not ok3 and any("G6" in x for x in f3), "变异3 应 G6 红"
    # 变异4：抹掉账号卡状态条 → G7 红（专锁"去重状态条没做"）
    d = txt(APP).replace('Text("查看权益 →"', 'Text("权益"')
    ok4, f4 = run({str(APP): d})
    assert not ok4 and any("G7" in x for x in f4), "变异4 应 G7 红"
    # 变异5：抹掉宫格「账号系统」入口 → G8 红（专锁"没做成同层入口"）
    e = txt(APP).replace('val items = listOf("账号系统", "权益速览", "每日签到", "授权码升级", "下载线程") +',
                         'val items = listOf("权益速览", "每日签到", "授权码升级", "下载线程") +')
    ok5, f5 = run({str(APP): e})
    assert not ok5 and any("G8" in x for x in f5), "变异5 应 G8 红"
    # 变异6：恢复账号卡 5 项权限清单 → 回归红（专锁"②块回退"）
    f = txt(APP).replace('// v0.7.58 去重：原「② 功能等级·当前生效」',
                         '"云盘写入" to RoleGate.canMove(displayRole)\n                // v0.7.58 去重：原「② 功能等级·当前生效」')
    ok6, f6 = run({str(APP): f})
    assert not ok6 and any("回归旧写法" in x for x in f6), "变异6 应红"
    # 变异7：抹掉真源表板块分组 → G15 红（专锁"矩阵真源没做"）
    g = txt(RIGHTS).replace('"#首页 · 资源",', '"首页资源",')
    ok7, f7 = run({str(RIGHTS): g})
    assert not ok7 and any("G15" in x for x in f7), "变异7 应 G15 红"
    # 变异8：把删除的①序号标题加回 → 回归红（专锁"序号又冒出来"）
    h = txt(APP).replace('Text("当前身份：", fontSize = 11.sp, color = Color.Gray)',
                         'Text("① 身份 · 验签 baseline（本机独立 · 只读）"\n                Text("当前身份：", fontSize = 11.sp, color = Color.Gray)')
    ok8, f8 = run({str(APP): h})
    assert not ok8 and any("回归旧写法" in x for x in f8), "变异8 应红"
    # 变异9：把旧四列表格说明标题加回 → 回归红（专锁"旧乱表回退"）
    i = txt(APP).replace('Text("等级权益一览（绿●开放 · 红●不开放 · 数字=配额/线程）"',
                         'Text("等级权益一览（授权码解锁；签到/积分只加配额不加功能）"')
    ok9, f9 = run({str(APP): i})
    assert not ok9 and any("回归旧写法" in x for x in f9), "变异9 应红"
    # 变异10：把升级通道改回旧「签发授权码」名+作者专属 → 回归红（专锁名实不符回退）
    j = txt(RIGHTS).replace('"授权码升级|+|+|+|+|+",', '"签发授权码|-|-|-|-|+",')
    ok10, f10 = run({str(RIGHTS): j})
    assert not ok10 and any("G15" in x for x in f10), "变异10 应 G15 红"
    # 变异11：补签公式回退成旧恒0写法 → 回归红（专锁补签不涨连续）
    k = txt(ENGINE).replace('val bridgedStreak = s.streak + need',
                            'val bridgedStreak = if (anchor < 0) 1 else (anchor - targetDay + 1).toInt() + s.streak')
    ok11, f11 = run({str(ENGINE): k})
    assert not ok11 and any("回归旧写法" in x for x in f11), "变异11 应红"
    # 变异12：loadCheckIn 本地分支回退成 runCatching 折叠真0 → 回归红（专锁归零）
    l = txt(LEDGER).replace('throw CheckInLoadFailed(e.message ?: e.javaClass.simpleName)',
                            'CheckInEngine.State()')
    ok12, f12 = run({str(LEDGER): l})
    assert not ok12 and any("G13" in x for x in f12), "变异12 应 G13 红"
    # 变异13：积分显示回退成整数除法吞 0.5 → 回归红（专锁半分显示）
    m = txt(APP).replace('Text("积分 ${CheckInEngine.pointsText(cur.totalHalfPoints)}", style = MaterialTheme.typography.bodyMedium)',
                         'Text("积分 ${cur.totalHalfPoints / 2}", style = MaterialTheme.typography.bodyMedium)')
    ok13, f13 = run({str(APP): m})
    assert not ok13 and any("回归旧写法" in x for x in f13), "变异13 应红"
    # 变异14：矩阵内联回退到 MainActivity → 回归红（专锁"两张皮"）
    n = txt(APP).replace('val rightsMatrix = RightsTable.ROWS', 'val rightsMatrix = listOf("#首页 · 资源")')
    ok14, f14 = run({str(APP): n})
    assert not ok14 and any("回归旧写法" in x for x in f14), "变异14 应红"
    # 变异15：授权上架门禁回退钻石+ → 回归红（专锁越权）
    o = txt(ROLE_GATE).replace('fun canAuthorizeSite(role: Role) = RightsTable.can(role, "授权上架资源")',
                               'fun canAuthorizeSite(role: Role) = diamondPlus(role)')
    ok15, f15 = run({str(ROLE_GATE): o})
    assert not ok15 and (any("回归旧写法" in x for x in f15) or any("G15b" in x for x in f15)), "变异15 应红"
    q = txt(APP).replace('val tiles = listOf(', 'val tiles = buildList { if (false) listOf(')
    ok16, f16 = run({str(APP): q})
    assert not ok16 and any("G16" in x for x in f16), "变异16 应 G16 红"
    r = txt(APP).replace('val canSync = RightsTable.can(role, "增量同步")   // 矩阵：钻石+（体验档按第2列独立取值）',
                         'val canSync = RoleGate.canSearch(role)')
    ok17, f17 = run({str(APP): r})
    assert not ok17 and any("G17" in x for x in f17), "变异17 应 G17 红"
    t = txt(TIER).replace('BRONZE("青铜", 1)', 'BRONZE("青铜", 5)')
    ok18, f18 = run({str(TIER): t})
    assert not ok18 and any("回归旧写法" in x for x in f18), "变异18 应红"
    # 变异19：青铜线程默认回退成32 → G19 红（专锁"基础档默认16只8/16"）
    u = txt(PREFS).replace('const val BRONZE_DEFAULT = 16', 'const val BRONZE_DEFAULT = 32')
    ok19, f19 = run({str(PREFS): u})
    assert not ok19 and any("G19" in x for x in f19), "变异19 应 G19 红"
    # 变异20：工坊🔒角标抹掉 → G20 红（专锁"上锁没标志"）
    v = txt(APP).replace('IconTile(icon, if (locked) "$name 🔒" else name, CRYSTAL_PRIMARY, heightDp = 84,',
                         'IconTile(icon, name, CRYSTAL_PRIMARY, heightDp = 84,')
    ok20, f20 = run({str(APP): v})
    assert not ok20 and any("G20" in x for x in f20), "变异20 应 G20 红"
    # 变异21：改名显示映射回退 → G20b 红（专锁"首页/i安→教程/知源"）
    w = txt(APP).replace('"首页" -> "i安"', '"首页" -> "首页"')
    ok21, f21 = run({str(APP): w})
    assert not ok21 and any("G20b" in x for x in f21), "变异21 应 G20b 红"
    # 变异22：统一下载按钮回归 → 回归红（专锁「分享页删统一下载」）
    x = txt(APP).replace('// v0.7.65 分享页统一下载/卡片下载入口已移除',
                         'Text(if (downloadPanelOpen) "统一下载（粘贴即下）")\n    // v0.7.65 分享页统一下载/卡片下载入口已移除')
    ok22, f22 = run({str(APP): x})
    assert not ok22 and any("回归旧写法" in x for x in f22), "变异22 应红"
    # 变异23：卡片下载按钮回归 → 回归红（专锁「已上架删下载」）
    y = txt(APP).replace('// v0.7.65 分享页统一下载/卡片下载入口已移除',
                         'val parsed = PanDownload.parse(p.link)\n    // v0.7.65 分享页统一下载/卡片下载入口已移除')
    ok23, f23 = run({str(APP): y})
    assert not ok23 and any("回归旧写法" in x for x in f23), "变异23 应红"
    # 变异24：发布块挪到数据区之后 → G21b 红（专锁「发布资源移到搜索下面」）
    # v0.2.41 测活已挪到标题行，后置参照改「筛选+异常段结束」注释
    z = txt(APP)
    pub_marker = 'Button(onClick = { publishOpen = !publishOpen }, modifier = Modifier.fillMaxWidth()) {'
    pz = z.index(pub_marker)
    pe = z.index('if (publishOpen) {', pz)
    pub_btn = z[pz:pe]
    z2 = z[:pz] + z[pe:]                       # 先从搜索下面摘掉按钮
    anchor = '} // v0.7.66 !searching 筛选+异常段结束'
    after = z2.index(anchor) + len(anchor)
    z2 = z2[:after] + pub_btn + z2[after:]     # 插到数据区之后（回退成底部发布）
    ok24, f24 = run({str(APP): z2})
    assert not ok24 and any("G21b" in x for x in f24), "变异24 应 G21b 红"
    # 变异25：搜索态门控抹掉一整段 → G22 红（专锁「搜索结果页隐藏管理动作」）
    aa = txt(APP).replace('val searching = query.isNotBlank()', 'val searching = false')
    ok25, f25 = run({str(APP): aa})
    assert not ok25 and any("G22" in x for x in f25), "变异25 应 G22 红"
    # 变异26：filtered 回退成无搜索豁免 → 回归红（专锁「隐藏chips仍二次过滤」）
    bb = txt(APP).replace('val filtered = if (searching || probeFilter.isBlank()) merged else merged.filter { stateOf(it.id) == probeFilter }',
                          'val filtered = if (probeFilter.isBlank()) merged else merged.filter { stateOf(it.id) == probeFilter }')
    ok26, f26 = run({str(APP): bb})
    assert not ok26 and any("G22" in x for x in f26), "变异26 应 G22 红"
    # 变异27：方向盘默认折叠回退成展开 → G23 红
    cc = txt(NAVPAD).replace('val DEFAULT_COLLAPSED = true', 'val DEFAULT_COLLAPSED = false')
    ok27, f27 = run({str(NAVPAD): cc})
    assert not ok27 and any("G23" in x for x in f27), "变异27 应 G23 红"
    # 变异28：消息单例改回 Composable 内 remember（模拟切页丢消息回退）→ G24e 红
    d1 = txt(IMLIVE).replace('var msgs by remember { mutableStateOf(ImHub.snapshotMessages()) }',
                             'var msgs by remember { mutableStateOf(emptyList<ImHub.Msg>()) }')
    ok28, f28 = run({str(IMLIVE): d1})
    assert not ok28 and any("G24" in x for x in f28), "变异28 应 G24 红"
    # 变异29：历史 Fail 吞成空 → G24b 红
    d2 = txt(IMHUB).replace('return HistoryResult.Fail("历史读取失败（云端:${e.javaClass.simpleName}/账本:${e2.javaClass.simpleName}）")',
                            'return HistoryResult.Ok(emptyList())')
    ok29, f29 = run({str(IMHUB): d2})
    assert not ok29 and any("G24" in x for x in f29), "变异29 应 G24 红"
    # 变异30：假连接（status 回退成只看登录）→ FORBID 红
    d3 = txt(IMLIVE).replace('ImHub.joinedGroup() -> "已连接广场 · 已登录"',
                             'ready -> "已连接广场 · 已登录"')
    ok30, f30 = run({str(IMLIVE): d3})
    assert not ok30 and any("G24" in x for x in f30), "变异30 应 G24 红"
    # 变异31：持久化恒 Saved（假绿）→ G24c 红
    d4 = txt(IMHUB).replace('PersistResult.Unsaved("云端与账本均未保存，消息仅本机可见")',
                            'PersistResult.Saved')
    ok31, f31 = run({str(IMHUB): d4})
    assert not ok31 and any("G24" in x for x in f31), "变异31 应 G24 红"
    # 变异32：ImHub 主路云函数抹掉（回退成只靠本机 token）→ FORBID/G25 红
    e1 = txt(IMHUB).replace('ChatClient.list(limit).map { Triple(it.from, it.text, it.ts) }',
                            'emptyList()')
    ok32, f32 = run({str(IMHUB): e1})
    assert not ok32 and any("G25" in x for x in f32), "变异32 应 G25 红"
    # 变异33：服务端 chat 路由已退役；改测客户端 ChatClient 抹掉 → G25d 红
    e2 = txt(CHATCLIENT).replace('object ChatClient {', 'object ChatClientDisabled {')
    ok33, f33 = run({str(CHATCLIENT): e2})
    assert not ok33 and any("G25" in x for x in f33), "变异33 应 G25 红"
    f1 = txt(RIGHTS).replace('"一键测活|-|-|-|-|+"', '"一键测活|-|+|+|+|+"')
    ok34, f34 = run({str(RIGHTS): f1})
    assert not ok34 and any("一键测活" in x for x in f34), "变异34 应红"
    f2 = txt(APP).replace('fun canProbeNow(): Boolean = RoleGate.canProbe(activeRole ?: Role.GUEST) || accountAuthor',
                          'fun canProbeNow(): Boolean = RoleGate.canProbe(activeRole ?: Role.GUEST)')
    ok35, f35 = run({str(APP): f2})
    assert not ok35 and any("G26" in x for x in f35), "变异35 应 G26 红"
    print("SELFTEST_OK 正反向 35/35（正向绿 + 35 变异红，含 G7/G8/G10/G11 + 补签/归零/半分 + 真源/越权/可见性/给错/配额/线程/工坊锁/改名/分享页精简/搜索态隐藏/方向盘折叠/群聊四根因/群聊零token/一键测活门禁）")

if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    else:
        ok, fails = run()
        total = sum(len(v[1]) for v in ANCHORS.values()) + len(FORBID) + 5
        if ok:
            print(f"ACCOUNT_GATE PASS {total}/{total}")
        else:
            print("ACCOUNT_GATE FAIL:")
            for f in fails:
                print("  -", f)
            sys.exit(1)
