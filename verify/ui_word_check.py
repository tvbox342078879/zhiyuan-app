#!/usr/bin/env python3
# ui_word_check.py — i Music 文案去「内置」+ 播放态去重 + 方向盘位置持久化 机检闸（B-19）
# 三条判据：
#   C1 音乐点歌链路用户可见文案零「内置」（注释不算）；含本轮改名的 4 个连带文件
#      —— 白名单：网盘「内置源/内置公钥」、SOP 技术审计描述是不同语义，不在点歌界面，不锁
#   C2 播放态 tip 简化为「播放中：歌名」，不再拼 via；via 收进线路面板「当前来源」
#   C3 NavPadHost 锚点移到右侧（CenterEnd/BottomEnd）+ SP 持久化读写 + onDragEnd 写盘
#   C4 方案A去米白大底：主布局 Column 不再 background(MusicCream)，透 AppShell 粉渐变
#   C5 方案A副标题去重：tip 初值为空 + 条件渲染 + 副标题文案全文件仅一处
#   C6 v0.2.45：空态引导已删除（用户要求取消）
#   C7 v0.2.45：搜索框双入口（框内×清空 + 搜索按钮 + 键盘搜索键）
#   C8 v0.2.45：官方榜单（平台chip+榜单chip+doRank，无假关键词榜）
#   C9 v0.2.45：灵动岛（IslandPill/IslandPanel + SP拖动持久化 + 奶油蜜桃配色 + Box叠层）
#   C10 v0.2.45：后端榜单门面（pan_shim.cmd_music_rank + music_shim.rank 三源同构TSV）
#   C11 v0.2.46：六平台 chip（+酷我/汽水/抖音*同源）
#   C12 v0.2.46：榜单扩到几十个（>=30）+ 横滑 + 按平台 ID 映射 + 无对应榜诚实提示
#   C13 v0.2.46：灵动岛窗口级 Popup 归位（弃用嵌滚动容器的 Box+TopCenter）
#   C14 v0.2.46：后端六源榜（+qishui/kuwo/douyin alias）+ 字节系 best 兜底取链
#   C15 v0.2.47：i Music 专属矢量图标 IMusicLogo（方案C）+ 工坊宫格接线
#   C16 v0.2.48【反转】：灵动岛已删除（IslandPill/IslandPanel/Peach配色/SP位置均不存在）
#   C17 v0.2.48【反转】：默认榜单 SP 记忆已删除（SP_DEFAULT_BOARD/boardPrefs 不存在）
#   C18 v0.2.48【反转】：默认榜单切换按钮/面板已删除（showBoardPicker 不存在）
#   C19 v0.2.48：随机活榜（pickAliveBoard 洗牌+逐个试拉+第一个Ok非空锁定）
#   C20 v0.2.48：小框卡片真功能（当前曲描边+波形+▶toggle+进度seek+整卡进大框）
#   C21 v0.2.48：大框真功能（···真菜单+☰真队列面板+底部条删除）
#   C22 v0.2.48：有效线路自动探测（只读展示有效线路，无手动选插件/线路面板）
import sys, re, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = [
    "app/src/main/java/com/netdisk/app/ui/MusicScreen.kt",
    "app/src/main/java/com/netdisk/app/control/MusicRepo.kt",
    "app/src/main/java/com/netdisk/app/control/MusicAccess.kt",
    "app/src/main/java/com/netdisk/app/control/probes/MusicProbe.kt",
    "app/src/main/java/com/netdisk/app/control/LicenseManager.kt",
    "app/src/main/java/com/netdisk/app/ui/LxPluginScreen.kt",
    "app/src/main/java/com/netdisk/app/ui/MainActivity.kt",
]
NAV = "app/src/main/java/com/netdisk/app/ui/NavPad.kt"
STR = re.compile(r'"([^"\\]*(?:\\.[^"\\]*)*)"')
# 白名单：与 i Music 曲库无关的不同语义（网盘内置源、内置公钥、SOP 技术审计描述）
WHITELIST = ["内置源（只读", "内置公钥离线验签", "内置解锁码贴到通用", "plan=builtin 独立", 
             "内置解锁码请到"]


def c1(root):
    bad = []
    for f in FILES:
        p = os.path.join(root, f)
        if not os.path.isfile(p):
            bad.append((f, 0, "缺文件")); continue
        for i, line in enumerate(open(p, encoding="utf-8"), 1):
            code = line.split("//")[0]  # 去行注释；注释里的「内置」不算 UI 可见
            for m in STR.finditer(code):
                s = m.group(1)
                if "内置" in s and not any(w in s for w in WHITELIST):
                    bad.append((f, i, s[:44]))
    return bad


def c2(root):
    p = os.path.join(root, FILES[0])
    s = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
    out = []
    if 'tip = "播放中：${t.name}"' not in s:
        out.append("播放态 tip 未简化为「播放中：歌名」")
    if "播放中：${t.name}（${linkR.data.via}）" in s:
        out.append("播放态仍拼 via（两处重复未消除）")
    # v0.2.48：via 从「当前来源」线路面板改为状态条只读「有效线路：$laneNow」（手动面板已删）
    if "当前来源" not in s and "有效线路：$laneNow" not in s:
        out.append("via 未收进只读线路展示（当前来源/有效线路）")
    return out


def c3(root):
    p = os.path.join(root, NAV)
    s = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
    if "fun NavPadHost" not in s:
        return ["缺 NavPadHost"]
    h = s[s.index("fun NavPadHost"):]
    out = []
    if "Alignment.CenterEnd" not in h and "Alignment.BottomEnd" not in h:
        out.append("锚点未移到右侧（CenterEnd/BottomEnd）")
    if "getSharedPreferences" not in h:
        out.append("无 SP 持久化读")
    if "putFloat" not in h:
        out.append("无 SP 持久化写")
    return out


SUBTITLE = "插件 · JSON 通道 · i Music 曲库（作者/解锁）"
EMPTY_HINT = "从榜单或搜索框选一首开始听"


def c4(root):
    """方案A：主布局去米白大底——不得存在 fillMaxSize().background(MusicCream) 的大底写法。"""
    p = os.path.join(root, FILES[0])
    s = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
    out = []
    if "fillMaxSize().background(MusicCream)" in s:
        out.append("主布局仍是米白大底（半截分界线未消除）")
    if "背景" not in s and "AppShell" not in s:
        out.append("未见融入 AppShell 渐变的结构说明")
    return out


def c5(root):
    """方案A：副标题只在标题下留一处，状态条初值空且条件渲染。"""
    p = os.path.join(root, FILES[0])
    s = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
    out = []
    if s.count(SUBTITLE) != 1:
        out.append(f"副标题文案出现 {s.count(SUBTITLE)} 次（应为 1 次）")
    if 'tip by remember { mutableStateOf("") }' not in s:
        out.append("tip 初值未置空")
    if "if (tip.isNotBlank()) Text(tip" not in s:
        out.append("状态条未条件渲染")
    return out


def c6(root):
    """v0.2.45：空态引导已按用户要求删除（原方案A加的，用户明确取消）。"""
    p = os.path.join(root, FILES[0])
    s = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
    out = []
    if EMPTY_HINT in s:
        out.append("空态引导文案仍在（用户要求取消）")
    return out


def c7(root):
    """v0.2.45：搜索框双入口——框内「×」清空 + 「搜索」按钮，键盘搜索键保留。"""
    p = os.path.join(root, FILES[0])
    s = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
    out = []
    if "trailingIcon" not in s:
        out.append("搜索框无 trailingIcon 双入口")
    if 'Text("搜索"' not in s:
        out.append("框内无「搜索」按钮")
    if 'Text("×"' not in s or "kw = \"\"" not in s:
        out.append("框内无「×」清空")
    if "ImeAction.Search" not in s or "onSearch" not in s:
        out.append("键盘搜索键丢失")
    return out


def c8(root):
    """v0.2.48【反转】：榜单切换 chip 已删（用户要求随机活榜）——平台/榜单配置与后端保留，chip UI 必须不存在。"""
    p = os.path.join(root, FILES[0])
    s = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
    out = []
    if "RANK_BOARDS" not in s or "RANK_PLATFORMS" not in s:
        out.append("缺榜单/平台配置（随机池要用）")
    if "fun doRank" not in s or "MusicRepo.rank" not in s:
        out.append("榜单未接后端 rank 接口")
    for fake in ('"孤勇者"', '"晴天"', '"海阔天空"'):
        if fake in s:
            out.append(f"假关键词榜仍在: {fake}")
    for ui in ('榜单 · 选平台', 'rankPlatform', 'rankBoardIdx'):
        if ui in s:
            out.append(f"切换榜单 UI 残留: {ui}")
    return out


def c9(root):
    """v0.2.48【反转】：灵动岛已整体删除（用户要求）——不得再有 IslandPill/IslandPanel/Peach配色/SP位置。"""
    p = os.path.join(root, FILES[0])
    s = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
    out = []
    for fn in ("IslandPill", "IslandPanel", "SP_ISLAND_POS", "islandExpanded", "islandPrefs",
               "PeachAccent", "PeachDeep", "PeachSoft", "PeachBg", "PopupProperties"):
        if fn in s:
            out.append(f"灵动岛残留未清: {fn}")
    return out


def c10(root):
    """v0.2.45：后端榜单门面——pan_shim.cmd_music_rank + music_shim.rank + 同构 TSV。"""
    ps = os.path.join(root, "app/src/main/python/pan_shim.py")
    ms = os.path.join(root, "app/src/main/python/music_shim.py")
    out = []
    p = open(ps, encoding="utf-8").read() if os.path.isfile(ps) else ""
    m = open(ms, encoding="utf-8").read() if os.path.isfile(ms) else ""
    if "def cmd_music_rank" not in p:
        out.append("pan_shim 缺 cmd_music_rank 门面")
    if "m.rank(" not in p:
        out.append("门面未接线到 music_shim.rank")
    if "def rank(" not in m or "def _rank_netease" not in m or "def _rank_qq" not in m or "def _rank_kugou" not in m:
        out.append("music_shim 缺榜单内核三源")
    if "ncm-rank" not in m or "fcg_v8_toplist_cp" not in m or "rank/song" not in m:
        out.append("缺三源接口实证锚点(60s/QQ/酷狗)")
    return out


def c11(root):
    """v0.2.46：六平台 chip（netease/qq/kugou/kuwo/qishui/douyin），抖音标*同源。"""
    p = os.path.join(root, FILES[0])
    s = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
    out = []
    for pid in ("netease", "qq", "kugou", "kuwo", "qishui", "douyin"):
        if f'"{pid}"' not in s:
            out.append(f"缺平台 {pid}")
    if '"抖音*"' not in s or "汽水同源" not in s:
        out.append("抖音未标*汽水同源")
    return out


def c12(root):
    """v0.2.48【反转】：榜池保留几十个（>=30，随机要用），但横滑 chip UI 已删。"""
    p = os.path.join(root, FILES[0])
    s = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
    out = []
    n = len(re.findall(r'\brb\("', s))
    if n < 30:
        out.append(f"榜单数不足: {n} < 30")
    if "horizontalScroll(rememberScrollState())" in s:
        out.append("榜单横滑 chip 残留未删")
    if "fun id(p: String)" not in s or "fun support(p: String)" not in s:
        out.append("缺榜单按平台 ID 映射")
    if "无法判定" not in s and "暂无" not in s:
        out.append("缺无可用榜的诚实提示")
    return out


def c13(root):
    """v0.2.48【反转】：灵动岛 Popup 浮层已删——不得再有窗口级 Popup/TopCenter 定位。"""
    p = os.path.join(root, FILES[0])
    s = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
    out = []
    for ui in ("Popup(", "Alignment.TopCenter", "topPadPx", "import androidx.compose.ui.window.Popup"):
        if ui in s:
            out.append(f"灵动岛 Popup 残留: {ui}")
    return out


def c14(root):
    """v0.2.46：后端六源榜（+qishui/kuwo/douyin alias）+ 门面 + 字节系取链 best 兜底。"""
    ms = os.path.join(root, "app/src/main/python/music_shim.py")
    m = open(ms, encoding="utf-8").read() if os.path.isfile(ms) else ""
    repo = os.path.join(root, FILES[1])
    kt = open(repo, encoding="utf-8").read() if os.path.isfile(repo) else ""
    out = []
    for fn in ("_rank_qishui", "_rank_kuwo", "_RANK_FN"):
        if fn not in m:
            out.append(f"music_shim 缺 {fn}")
    if '"qishui"' not in m or '"douyin"' not in m or '"kuwo"' not in m:
        out.append("_RANK_FN 未含汽水/抖音/酷我")
    if "api.qishui.com/luna/pc/charts" not in m:
        out.append("缺汽水榜接口锚点")
    if "kbangserver.kuwo.cn/ksong.s" not in m:
        out.append("缺酷我榜接口锚点")
    if 'track.platform == "qishui"' not in kt or "best(track.name, track.artist)" not in kt:
        out.append("字节系曲目未走 best 兜底取链")
    return out


def c15(root):
    """v0.2.47：i Music 专属矢量图标 IMusicLogo（方案C：渐变圆角方+白音符）+ 工坊宫格接线。"""
    ui = os.path.join(root, "app/src/main/java/com/netdisk/app/ui/UiTiles.kt")
    main = os.path.join(root, FILES[6])
    u = open(ui, encoding="utf-8").read() if os.path.isfile(ui) else ""
    m = open(main, encoding="utf-8").read() if os.path.isfile(main) else ""
    out = []
    if "fun IMusicLogo" not in u:
        out.append("UiTiles 缺 IMusicLogo 矢量图标")
    for anchor in ("Brush.linearGradient", "drawPath", "drawCircle", "drawRoundRect"):
        if anchor not in u:
            out.append(f"IMusicLogo 缺绘制锚点 {anchor}")
    if "customIcon" not in u:
        out.append("IconTile 未开放 customIcon 入口")
    if 'name == "i Music"' not in m or "IMusicLogo(size = 40.dp)" not in m:
        out.append("工坊宫格 i Music 未接线矢量图标")
    return out


def c16(root):
    """v0.2.48【反转】：灵动岛常驻待机胶囊已删——idle/点歌即播/待机渲染均不存在。"""
    p = os.path.join(root, FILES[0])
    s = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
    out = []
    for ui in ("idle: Boolean", "idle = playing == null", "点歌即播", "IMusicLogo(size = 17.dp"):
        if ui in s:
            out.append(f"灵动岛待机态残留: {ui}")
    return out


def c17(root):
    """v0.2.48【反转】：默认榜单 SP 记忆已删——SP_DEFAULT_BOARD/boardPrefs/新歌榜缺省均不存在。"""
    p = os.path.join(root, FILES[0])
    s = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
    out = []
    for ui in ("SP_DEFAULT_BOARD", "imusic_default_board", "boardPrefs", '"netease" to 2'):
        if ui in s:
            out.append(f"默认榜单 SP 残留: {ui}")
    if "LaunchedEffect(Unit)" not in s or "pickAliveBoard()" not in s:
        out.append("未改为进页面随机活榜")
    return out


def c18(root):
    """v0.2.48【反转】：默认榜单切换按钮/面板已删——showBoardPicker/默认榜单记忆按钮不存在。"""
    p = os.path.join(root, FILES[0])
    s = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
    out = []
    for ui in ("showBoardPicker", "选择默认榜单", "默认榜单："):
        if ui in s:
            out.append(f"默认榜单切换 UI 残留: {ui}")
    return out


def c19(root):
    """v0.2.48：随机活榜——pickAliveBoard 洗牌 + 逐个试拉 + 第一个 Ok 非空锁定 + 全失败三态。"""
    p = os.path.join(root, FILES[0])
    s = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
    out = []
    for a in ("fun pickAliveBoard", "combos.shuffle()", "for ((pid, b) in combos)", "is OpResult.Ok -> if (r.data.isNotEmpty())",
              "ok = true; break", "无法判定：榜单均不可用", "LaunchedEffect(Unit) { pickAliveBoard() }"):
        if a not in s:
            out.append(f"随机活榜缺锚点: {a}")
    return out


def c20(root):
    """v0.2.49【反转】：曲目行播放按钮已删——点整行选中载入方框，无▶toggle/词按钮/跳页。"""
    p = os.path.join(root, FILES[0])
    s = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
    out = []
    # 保留：当前曲描边 + 整行点选
    for a in ("val isCur = idx == currentIdx", "clickable { playTrack(idx) }"):
        if a not in s:
            out.append(f"曲目行缺锚点: {a}")
    # 锁删除：行尾两个播放按钮 + 跳页 + 当前曲 toggle
    for a in ("if (isCur) showLyricsPage = true", "openLyrics = true",
              "if (isCur) hostPlayer?.playWhenReady = !miniPlaying", 'Text("词"'):
        if a in s:
            out.append(f"曲目行播放按钮残留: {a}")
    return out


def c21(root):
    """v0.2.48：大框真功能——···真菜单 + ☰真队列面板 + 底部条删除。"""
    p = os.path.join(root, "app/src/main/java/com/netdisk/app/ui/PlayerScreen.kt")
    s = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
    out = []
    for a in ("var showMenu by remember", "var showQueue by remember",
              "modifier = Modifier.clickable { showMenu = true }",
              "modifier = Modifier.clickable { showQueue = true }",
              "if (showMenu)", "if (showQueue)", "onQueueSelect?.invoke(i)",
              "queue.forEachIndexed"):
        if a not in s:
            out.append(f"大框真功能缺锚点: {a}")
    if "audioBottomBar" in s or "♡ 收藏" in s:
        out.append("播放页底部功能条残留未删")
    return out


def c22(root):
    """v0.2.48：有效线路自动探测——只读展示当前有效线路，无手动选插件/线路面板。"""
    p = os.path.join(root, FILES[0])
    s = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
    out = []
    if "有效线路：$laneNow" not in s:
        out.append("缺只读有效线路状态条")
    if "showLanes" in s or "线路面板" in s:
        out.append("手动线路选择面板残留")
    if "lane = ln" in s:
        out.append("手动指定线路写入残留")
    return out


def c23(root):
    """v0.2.49：顶部榜单选择区融合——六平台胶囊 + 榜单▾ + 随机 + 三卡▶，全在页面顶部。"""
    p = os.path.join(root, FILES[0])
    s = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
    out = []
    for a in ("RANK_PLATFORMS.forEach", '"榜单 ▾"', '"🎲 随机"',
              "showBoardMenu", "hotBoards", '"▶"', "顶部榜单选择区"):
        if a not in s:
            out.append(f"顶部榜单选择区缺锚点: {a}")
    return out


def c24(root):
    """v0.2.49：曲目行无播放按钮，点整行选中载入方框。"""
    p = os.path.join(root, FILES[0])
    s = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
    out = []
    if "点整行 = 选中该曲" not in s or "正在播放" not in s:
        out.append("缺点整行选中/正在播放标")
    for a in ('Text("词"', "if (isCur) showLyricsPage", "openLyrics = true"):
        if a in s:
            out.append(f"曲目行按钮残留: {a}")
    return out


def c25(root):
    """v0.2.49：常驻播放态——进页面拉榜后自动起播；播放器大页删除，队列面板内移。"""
    p = os.path.join(root, FILES[0])
    s = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
    out = []
    for a in ("applyAlive", "currentIdx = if (tracks.isNotEmpty()) 0 else -1", "showQueue", "ModalBottomSheet",
              "▣ 播放方框", "歌词（随进度高亮）"):
        if a not in s:
            out.append(f"常驻播放态缺锚点: {a}")
    if "PlayerScreen(" in s:
        out.append("播放器大页跳转残留")
    return out


def c26(root):
    """v0.2.51：歌曲/电台同页切换——topTab + 标题切换条 + 电台选择区/列表两态 + 循环真功能。"""
    p = os.path.join(root, FILES[0])
    s = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
    out = []
    for a in ("var topTab by remember", "\"歌曲\", \"电台\", \"播客\"", "if (topTab == 0)",
              "RadioRepo.CATS", "RadioStation", "itemsIndexed(radioList)",
              "repeatMode", "Player.REPEAT_MODE_ALL", "Player.REPEAT_MODE_ONE"):
        if a not in s:
            out.append(f"歌曲电台切换缺锚点: {a}")
    rp = os.path.join(root, "app/src/main/java/com/netdisk/app/control/RadioRepo.kt")
    r = open(rp, encoding="utf-8").read() if os.path.isfile(rp) else ""
    if "data class RadioStation" not in r or "fun randomAlive" not in r:
        out.append("RadioRepo 门面缺锚点")
    if "radio_rank.json" not in r:
        out.append("精简库未接入")
    return out


def c27(root):
    """v0.2.52 ANR 根治：主列表两态 + 队列改 LazyColumn 只组合可见项，进度轮询值变才写。"""
    p = os.path.join(root, FILES[0])
    s = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
    out = []
    for a in ("import androidx.compose.foundation.lazy.LazyColumn",
              "import androidx.compose.foundation.lazy.itemsIndexed",
              "itemsIndexed(tracks)", "itemsIndexed(radioList)",
              "LazyColumn(Modifier.fillMaxSize().padding",
              "heightIn(max = 420.dp)", "val pos = p.currentPosition",
              "if (pos != miniPos) miniPos = pos"):
        if a not in s:
            out.append(f"ANR根治缺锚点: {a}")
    # 主列表不得再有全量 tracks.forEachIndexed（队列亦已改）
    if "tracks.forEachIndexed" in s:
        out.append("主列表仍有全量 tracks.forEachIndexed（未根治）")
    # scroll 闸必须登记 MusicScreen
    sc = os.path.join(root, "scripts/check_scroll.py")
    scs = open(sc, encoding="utf-8").read() if os.path.isfile(sc) else ""
    if "('MusicScreen.kt', 'MusicScreen')" not in scs:
        out.append("check_scroll 未登记 MusicScreen LazyColumn")
    return out


def c28(root):
    """v0.2.52 P0：黑名单入列前过滤——模块 + 四类规则 + search_all/rank 接线 + 计数行 + 门面。"""
    bl = os.path.join(root, "app/src/main/python/music_blacklist.py")
    if not os.path.isfile(bl):
        return ["缺 music_blacklist.py"]
    b = open(bl, encoding="utf-8").read()
    out = []
    for a in ('"trial"', '"paid"', '"keyword"', '"platform"', 'def filter(', 'def merge_rules', 'def selftest'):
        if a not in b:
            out.append(f"黑名单模块缺: {a}")
    ms = os.path.join(root, "app/src/main/python/music_shim.py")
    m = open(ms, encoding="utf-8").read()
    for a in ("def set_blacklist_rules", "def _apply_blacklist",
              'items, filtered_n = _apply_blacklist(items)',
              'collected, filtered_n = _apply_blacklist(collected)',
              '"filter|%d" % filtered_n'):
        if a not in m:
            out.append(f"黑名单接线缺: {a}")
    ps = os.path.join(root, "app/src/main/python/pan_shim.py")
    p = open(ps, encoding="utf-8").read()
    if "def cmd_music_blacklist_set" not in p:
        out.append("黑名单门面缺失")
    kt = os.path.join(root, "app/src/main/java/com/netdisk/app/control/MusicRepo.kt")
    k = open(kt, encoding="utf-8").read()
    for a in ("var lastFiltered", 'startsWith("filter|")'):
        if a not in k:
            out.append(f"Kotlin 计数回显缺: {a}")
    ui = os.path.join(root, FILES[0])
    if "已过滤${MusicRepo.lastFiltered}首" not in open(ui, encoding="utf-8").read():
        out.append("UI 未回显已过滤计数")
    return out


def c29(root):
    """v0.2.52 P1：可增线路——千千/猫耳/咪咕接入 + 三态诚实边界。"""
    ms = os.path.join(root, "app/src/main/python/music_shim.py")
    m = open(ms, encoding="utf-8").read()
    out = []
    for a in ("_missevan_search", "_missevan_url", "qianqian",
              '"migu"', '"missevan"', '"qianqian"'):
        if a not in m:
            out.append(f"可增线路缺: {a}")
    return out


def c30(root):
    """v0.2.52 P2：音源登录入口——顶部🔑按钮 + 音乐平台 Cookie 落库门面 + 注入 + 汽水诚实边界。"""
    ui = os.path.join(root, FILES[0])
    s = open(ui, encoding="utf-8").read()
    out = []
    for a in ("Text(\"🔑\"", "showMusicLogin", "musicLoginPlat"):
        if a not in s:
            out.append(f"音源登录按钮缺: {a}")
    ps = os.path.join(root, "app/src/main/python/pan_shim.py")
    p = open(ps, encoding="utf-8").read()
    for a in ("cmd_music_cookie_set", "cmd_music_cookie_get"):
        if a not in p:
            out.append(f"Cookie 门面缺: {a}")
    ms = os.path.join(root, "app/src/main/python/music_shim.py")
    m = open(ms, encoding="utf-8").read()
    if "set_music_cookie" not in m or "_MUSIC_COOKIE" not in m:
        out.append("Cookie 注入内核缺")
    return out


def c31(root):
    """v0.2.53：播客第二批——第三态topTab==2 + 精简库 + RSS剧集门面 + 真中文过滤。"""
    ui = os.path.join(root, FILES[0])
    s = open(ui, encoding="utf-8").read() if os.path.isfile(ui) else ""
    out = []
    for a in ("\"歌曲\", \"电台\", \"播客\"", "topTab == 2", "PodcastRepo", "Podcast", "openEpisodes",
              "playEpisode", "itemsIndexed(podcastList)", "cmd_music_podcast_episodes"):
        if a not in s:
            out.append(f"播客第三态缺锚点: {a}")
    pr = os.path.join(root, "app/src/main/java/com/netdisk/app/control/PodcastRepo.kt")
    r = open(pr, encoding="utf-8").read() if os.path.isfile(pr) else ""
    if "data class Podcast" not in r or "fun byCat" not in r or "fun search" not in r:
        out.append("PodcastRepo 门面缺")
    if "podcast_rank.json" not in r:
        out.append("播客精简库未接入")
    ps = os.path.join(root, "app/src/main/python/pan_shim.py")
    p = open(ps, encoding="utf-8").read()
    if "cmd_music_podcast_episodes" not in p:
        out.append("RSS 剧集门面缺")
    ms = os.path.join(root, "app/src/main/python/music_shim.py")
    m = open(ms, encoding="utf-8").read()
    if "def podcast_episodes" not in m or "enclosure" not in m:
        out.append("RSS 解析内核缺")
    return out


def c32(root):
    """v0.2.54：体验修复——顶部去emoji图标按钮 + 分类去重 + 播放方框折叠 + 不自动起播。"""
    ui = os.path.join(root, FILES[0])
    s = open(ui, encoding="utf-8").read() if os.path.isfile(ui) else ""
    out = []
    # ①顶部：纯文字三态 + 圆形图标按钮，去旧 emoji
    for a in ("\"歌曲\", \"电台\", \"播客\"", "Text(\"🔑\"", "Text(\"⚙\"", "Text(\"登录\"", "Text(\"音源\""):
        if a not in s:
            out.append(f"顶部图标按钮缺: {a}")
    for old in ("🎵歌曲", "📻电台", "🎙播客"):
        if old in s:
            out.append(f"顶部 emoji 残留: {old}")
    # ②分类去重：删 showCatMenu 弹层，改 ↺全部
    if "showCatMenu" in s:
        out.append("分类弹层重复未删")
    if "↺ 全部" not in s:
        out.append("分类重置按钮缺")
    # ③折叠：boxExpanded 开关 + 迷你条 + 列表最小高度
    for a in ("boxExpanded by remember", "if (!boxExpanded)", "⌃ 展开", "item {"):
        if a not in s:
            out.append(f"折叠态缺: {a}")
    # ④不自动起播 + 轮询降频 + 守卫
    for old in ("playTrack(0, autoNext = 3)", "playRadio(src[0])"):
        if old in s:
            out.append(f"自动起播残留: {old}")
    if "delay(600)" not in s:
        out.append("轮询未降频")
    if "topTab == 0 && p.playbackState == Player.STATE_ENDED" not in s:
        out.append("自动续播无歌曲态守卫")
    return out


def c33(root):
    """v0.2.57：展开态播放框无内部滚动——根 LazyColumn 的 item{} 内套 verticalScroll 会拿
    infinity max height 崩溃（Compose 禁嵌套）；展开态改为普通 Column 随页面整体滚动。"""
    ui = os.path.join(root, FILES[0])
    s = open(ui, encoding="utf-8").read() if os.path.isfile(ui) else ""
    out = []
    for a in ("v0.2.57 展开态无内部滚动 Column 闭合",
              "Column(Modifier.fillMaxWidth(),"):
        if a not in s:
            out.append(f"展开态无内部滚动缺: {a}")
    # 旧病根必须消失：item{} 内不得有 verticalScroll / heightIn(max=200)（infinity 崩溃源）
    for bad in (".verticalScroll(rememberScrollState())", "heightIn(max = 200.dp)"):
        if bad in s:
            out.append(f"infinity 崩溃源仍在: {bad}")
    # import 必须清掉（否则死代码）
    if "import androidx.compose.foundation.verticalScroll" in s:
        out.append("verticalScroll import 未清理")
    return out


def c34(root):
    """v0.2.56：架构级根治列表不显示——根 LazyColumn 单一滚动容器，顶部固定区包成 item{}，三态列表 itemsIndexed 同槽，消除 weight 高度竞争。"""
    ui = os.path.join(root, FILES[0])
    s = open(ui, encoding="utf-8").read() if os.path.isfile(ui) else ""
    out = []
    for a in ("LazyColumn(Modifier.fillMaxSize().padding",
              "v0.2.56 架构级修复",
              "顶部区 Column 闭合", "顶部区 item 闭合",
              "itemsIndexed(tracks) { idx, t ->",
              "itemsIndexed(radioList) { idx, s ->",
              "itemsIndexed(podcastList) { idx, p ->"):
        if a not in s:
            out.append(f"架构级根治缺锚点: {a}")
    # 旧病根必须消失：列表不再用 weight(1f)/heightIn(min)，避免负剩余空间被压到 0
    for old in ("LazyColumn(Modifier.fillMaxWidth().weight(1f).heightIn(min = 180.dp)",
                ".weight(1f).heightIn(min = 180.dp)"):
        if old in s:
            out.append(f"旧高度竞争写法残留: {old}")
    return out


def c35(root):
    """v0.2.57：infinity 崩溃根治——根 LazyColumn 的 item{} 内不得再套 verticalScroll（item 在
    infinite 高约束下测量，内部滚动容器拿 infinity max height 必崩）。展开态播放框改普通 Column。"""
    ui = os.path.join(root, FILES[0])
    s = open(ui, encoding="utf-8").read() if os.path.isfile(ui) else ""
    out = []
    for a in ("v0.2.57 展开态无内部滚动 Column 闭合",
              "infinite 高约束下测量"):
        if a not in s:
            out.append(f"infinity 根治缺锚点: {a}")
    # 整个文件不得再有 verticalScroll 调用（根 LazyColumn 单一滚动容器 + 弹层 heightIn 有界 LazyColumn）
    if ".verticalScroll(" in s:
        out.append("仍有 verticalScroll 调用（infinity 崩溃风险）")
    return out


def c36(root):
    """v0.2.58：二级全屏页（i Music）必须在 AppShell 滚动 Column 之外渲染——根治第二次同栈崩溃。

    真根因：AppShell:714 的 Column(verticalScroll(pageScroll)) 给所有非首页 tab 施加 infinite max
    height；旧实现 musicOpen 埋在 PipelineScreen（工坊 tab）内，`if(musicOpen){MusicScreen();return}`
    的内部 return 切不断宿主 Column 的布局约束，MusicScreen 根 LazyColumn(fillMaxSize) 拿 infinity
    必崩。v0.2.57 改展开态 verticalScroll 完全不在这条链上（第二次崩溃实证）。
    修法：musicFullscreen 状态提升到 AppShell，MusicScreen 作为 Box(fillMaxSize) 直接子级、
    与滚动 Column 平级互斥渲染；PipelineScreen 收 onOpenMusic 回调，不再自己渲染 MusicScreen。
    """
    main = os.path.join(root, FILES[6])  # MainActivity.kt
    s = open(main, encoding="utf-8").read() if os.path.isfile(main) else ""
    out = []
    for a in ("var musicFullscreen by remember { mutableStateOf(false) }",
              "if (musicFullscreen) {\n                MusicScreen(deviceId) { musicFullscreen = false }",
              "onOpenMusic: () -> Unit",
              "onOpenMusic = { musicFullscreen = true }",
              "\"i Music\" -> onOpenMusic()"):
        if a not in s:
            out.append(f"全屏早退架构缺锚点: {a}")
    # 旧病根必须消失：PipelineScreen 内不得再持有 musicOpen 或直接渲染 MusicScreen
    # （抓「fun PipelineScreen(...){ ... 到 PageNavBack」段）
    m = re.search(r'fun PipelineScreen\(.*?\)\s*\{(.*?)\n    PageNavBack', s, re.S)
    seg = m.group(1) if m else ""
    if not seg:
        out.append("未定位 PipelineScreen 函数体（判据失效）")
    for old in ("var musicOpen by remember", "MusicScreen(deviceId)"):
        if old in seg:
            out.append(f"PipelineScreen 内旧全屏写法残留: {old}")
    return out


def selftest():
    import tempfile, shutil
    d = tempfile.mkdtemp()
    try:
        for f in FILES:
            p = os.path.join(d, f); os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "w", encoding="utf-8").write('val s = "i Music 曲库"\n')
        p = os.path.join(d, NAV); os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w", encoding="utf-8").write(
            'fun NavPadHost(){ Box(Modifier.align(Alignment.CenterEnd)); '
            'val sp=ctx.getSharedPreferences("navpos",0); '
            'onDragEnd={sp.edit().putFloat("x",dragX).apply()} }\n')
        music_pos = (
            'tip = "播放中：${t.name}"\nText("当前来源")\n'
            'Column(Modifier.fillMaxSize()) { // 融入 AppShell 渐变\n'
            f'Text("{SUBTITLE}")\n'
            'var tip by remember { mutableStateOf("") }\n'
            'if (tip.isNotBlank()) Text(tip\n'
            # v0.2.45 正样本：无空态引导 + 搜索双入口 + 榜单 chip + 灵动岛
            'trailingIcon { Text("×"); kw = ""; Text("搜索") }\nImeAction.Search onSearch\n'
            'RANK_BOARDS RANK_PLATFORMS fun doRank MusicRepo.rank\n'
            '"netease" "qq" "kugou" "kuwo" "qishui" "douyin" "抖音*" 汽水同源\n'
            'fun id(p: String) fun support(p: String) 暂无 无法判定\n'
            + '\n'.join(f'rb("榜{i}")' for i in range(32)) + '\n')
        # v0.2.48 正样本：随机活榜 + 小框卡片 + 有效线路 + 矢量图标（灵动岛/切换设计已删）
        music_pos += (
            'fun pickAliveBoard combos.shuffle() for ((pid, b) in combos) is OpResult.Ok -> if (r.data.isNotEmpty())\n'
            'ok = true; break 无法判定：榜单均不可用 LaunchedEffect(Unit) { pickAliveBoard() }\n'
            'val isCur = idx == currentIdx if (isCur) 2.dp else 0.dp\n'
            'clickable { playTrack(idx) } 点整行 = 选中该曲 正在播放\n'
            'detectTapGestures hostPlayer?.seekTo 有效线路：$laneNow\n'
            # v0.2.49 正样本：顶部榜单区 + 去按钮 + 常驻播放态
            'RANK_PLATFORMS.forEach "榜单 ▾" "🎲 随机" showBoardMenu hotBoards "▶" 顶部榜单选择区\n'
            'applyAlive currentIdx = if (tracks.isNotEmpty()) 0 else -1 showQueue ModalBottomSheet "▣ 播放方框" 歌词（随进度高亮）\n'
            # v0.2.51 正样本：歌曲/电台同页切换 + 两态 + 循环真功能
            'var topTab by remember "歌曲", "电台", "播客" if (topTab == 0) RadioRepo.CATS RadioStation\n'
            'itemsIndexed(radioList) repeatMode Player.REPEAT_MODE_ALL Player.REPEAT_MODE_ONE\n'
            # v0.2.52 正样本：ANR根治 + 黑名单计数回显 + 音源登录按钮
            'import androidx.compose.foundation.lazy.LazyColumn import androidx.compose.foundation.lazy.itemsIndexed\n'
            'itemsIndexed(tracks) LazyColumn(Modifier.fillMaxSize().padding heightIn(max = 420.dp)\n'
            'val pos = p.currentPosition if (pos != miniPos) miniPos = pos\n'
            '已过滤${MusicRepo.lastFiltered}首 Text("🔑") showMusicLogin musicLoginPlat\n'
            # v0.2.53 正样本：播客第三态 + RSS 剧集门面
            '"歌曲", "电台", "播客" topTab == 2 PodcastRepo Podcast openEpisodes playEpisode\n'
            'itemsIndexed(podcastList) cmd_music_podcast_episodes\n'
            # v0.2.54 正样本：体验修复四合一
            'Text("🔑") Text("⚙") Text("登录") Text("音源") "↺ 全部"\n'
            'boxExpanded by remember if (!boxExpanded) "⌃ 展开" item {\n'
            'currentIdx = if (tracks.isNotEmpty()) 0 else -1 delay(600)\n'
            'topTab == 0 && p.playbackState == Player.STATE_ENDED\n')
        open(os.path.join(d, FILES[0]), "a", encoding="utf-8").write(music_pos)
        # v0.2.47 矢量图标正样本
        ui = os.path.join(d, "app/src/main/java/com/netdisk/app/ui/UiTiles.kt")
        os.makedirs(os.path.dirname(ui), exist_ok=True)
        open(ui, "w", encoding="utf-8").write(
            'fun IMusicLogo Brush.linearGradient drawPath drawCircle drawRoundRect customIcon\n')
        open(os.path.join(d, FILES[6]), "a", encoding="utf-8").write(
            'name == "i Music" IMusicLogo(size = 40.dp)\n')
        # v0.2.51 RadioRepo 门面正样本
        rr = os.path.join(d, "app/src/main/java/com/netdisk/app/control/RadioRepo.kt")
        os.makedirs(os.path.dirname(rr), exist_ok=True)
        open(rr, "w", encoding="utf-8").write(
            'data class RadioStation val name val url val votes val cat\n'
            'object RadioRepo val CATS fun all fun cats fun byCat fun hot fun randomAlive fun search fun verify\n'
            'radio_rank.json m3u8\n')
        # v0.2.53 PodcastRepo 门面正样本
        pr = os.path.join(d, "app/src/main/java/com/netdisk/app/control/PodcastRepo.kt")
        os.makedirs(os.path.dirname(pr), exist_ok=True)
        open(pr, "w", encoding="utf-8").write(
            'data class Podcast val name val feed val cat val episodes\n'
            'object PodcastRepo val CATS fun all fun cats fun byCat fun hot fun random fun search\n'
            'podcast_rank.json\n')
        # 后端正样本
        for rf, rc in (("app/src/main/python/pan_shim.py",
                        'def cmd_music_rank m.rank('),
                       ("app/src/main/python/music_shim.py",
                        'def rank( def _rank_netease def _rank_qq def _rank_kugou def _rank_qishui def _rank_kuwo _RANK_FN '
                        '"qishui" "douyin" "kuwo" ncm-rank fcg_v8_toplist_cp rank/song '
                        'api.qishui.com/luna/pc/charts kbangserver.kuwo.cn/ksong.s')):
            rp = os.path.join(d, rf); os.makedirs(os.path.dirname(rp), exist_ok=True)
            open(rp, "w", encoding="utf-8").write(rc + "\n")
        repo = os.path.join(d, FILES[1]); os.makedirs(os.path.dirname(repo), exist_ok=True)
        open(repo, "w", encoding="utf-8").write(
            'track.platform == "qishui" best(track.name, track.artist)\n'
            # v0.2.52 c28：Kotlin 计数回显锚点
            'var lastFiltered startsWith("filter|")\n')
        # v0.2.52 c28 正样本：黑名单模块 + 接线 + 门面
        bl = os.path.join(d, "app/src/main/python/music_blacklist.py")
        os.makedirs(os.path.dirname(bl), exist_ok=True)
        open(bl, "w", encoding="utf-8").write(
            '"trial" "paid" "keyword" "platform" def filter( def merge_rules def selftest\n')
        ms = os.path.join(d, "app/src/main/python/music_shim.py")
        open(ms, "a", encoding="utf-8").write(
            'def set_blacklist_rules def _apply_blacklist items, filtered_n = _apply_blacklist(items)\n'
            'collected, filtered_n = _apply_blacklist(collected) "filter|%d" % filtered_n\n'
            # c29 可增线路
            'def _missevan_search def _missevan_url qianqian "migu" "missevan" "qianqian"\n'
            # c30 Cookie 注入
            'def set_music_cookie _MUSIC_COOKIE\n'
            # c31 播客 RSS 解析内核
            'def podcast_episodes enclosure root.findall(".//item")\n')
        ps = os.path.join(d, "app/src/main/python/pan_shim.py")
        open(ps, "a", encoding="utf-8").write(
            'def cmd_music_blacklist_set def cmd_music_cookie_set def cmd_music_cookie_get\n'
            'def cmd_music_podcast_episodes\n')
        # v0.2.52 c27：check_scroll 白名单登记正样本
        sc = os.path.join(d, "scripts/check_scroll.py")
        os.makedirs(os.path.dirname(sc), exist_ok=True)
        open(sc, "w", encoding="utf-8").write("('MusicScreen.kt', 'MusicScreen')\n")
        # v0.2.48 大框正样本：···真菜单 + ☰真队列 + 底部条删除
        ps = os.path.join(d, "app/src/main/java/com/netdisk/app/ui/PlayerScreen.kt")
        os.makedirs(os.path.dirname(ps), exist_ok=True)
        open(ps, "w", encoding="utf-8").write(
            'var showMenu by remember var showQueue by remember\n'
            'modifier = Modifier.clickable { showMenu = true }\n'
            'modifier = Modifier.clickable { showQueue = true }\n'
            'if (showMenu) if (showQueue) onQueueSelect?.invoke(i) queue.forEachIndexed\n')
        checks = (c1, c2, c3, c4, c5, c6, c7, c8, c9, c10, c11, c12, c13, c14, c15,
                  c16, c17, c18, c19, c20, c21, c22, c23, c24, c25, c26,
                  c27, c28, c29, c30, c31, c32)
        ok = all(not g(d) for g in checks)
        mp = os.path.join(d, FILES[0])
        # 负样本1：UI 字符串含「内置」
        open(mp, "a", encoding="utf-8").write('val bad="内置七源"\n')
        ok = ok and bool(c1(d))
        # 负样本2：播放态仍拼 via
        open(mp, "a", encoding="utf-8").write('tip="播放中：${t.name}（${linkR.data.via}）"\n')
        ok = ok and bool(c2(d))
        # 负样本3：方向盘仍 BottomCenter + 无 SP
        open(p, "w", encoding="utf-8").write('fun NavPadHost(){ Box(Modifier.align(Alignment.BottomCenter)) }\n')
        ok = ok and bool(c3(d))
        # 负样本4：米白大底回归
        open(mp, "a", encoding="utf-8").write('Column(Modifier.fillMaxSize().background(MusicCream))\n')
        ok = ok and bool(c4(d))
        # 负样本5：副标题重复回归
        open(mp, "a", encoding="utf-8").write(f'Text("{SUBTITLE}")\n')
        ok = ok and bool(c5(d))
        # 负样本6：空态引导回归
        open(mp, "a", encoding="utf-8").write(f'Text("{EMPTY_HINT}")\n')
        ok = ok and bool(c6(d))
        # 负样本7：搜索按钮删除
        ms = open(mp, encoding="utf-8").read()
        open(mp, "w", encoding="utf-8").write(ms.replace('Text("搜索")', 'Text("")'))
        ok = ok and bool(c7(d))
        # 负样本8：假关键词榜回归
        open(mp, "a", encoding="utf-8").write('val b="孤勇者"\n')
        ok = ok and bool(c8(d))
        # 负样本9【反转】：灵动岛残留回归（加 IslandPill/Peach 配色）
        open(mp, "a", encoding="utf-8").write('fun IslandPill PeachAccent PeachDeep PeachBg\n')
        ok = ok and bool(c9(d))
        # 负样本10：后端门面删除
        rp = os.path.join(d, "app/src/main/python/pan_shim.py")
        open(rp, "w", encoding="utf-8").write('pass\n')
        ok = ok and bool(c10(d))
        # 负样本11：六平台删 kuwo
        ms = open(mp, encoding="utf-8").read()
        open(mp, "w", encoding="utf-8").write(ms.replace('"kuwo"', '"xxxx"'))
        ok = ok and bool(c11(d))
        # 负样本12：横滑 chip 残留回归
        open(mp, "a", encoding="utf-8").write('Row(Modifier.horizontalScroll(rememberScrollState()))\n')
        ok = ok and bool(c12(d))
        # 负样本13【反转】：灵动岛 Popup 残留回归
        open(mp, "a", encoding="utf-8").write('Popup( Alignment.TopCenter PopupProperties\n')
        ok = ok and bool(c13(d))
        # 负样本14：后端汽水榜源删除
        rp = os.path.join(d, "app/src/main/python/music_shim.py")
        rs = open(rp, encoding="utf-8").read()
        open(rp, "w", encoding="utf-8").write(rs.replace('api.qishui.com/luna/pc/charts', 'removed'))
        ok = ok and bool(c14(d))
        # 负样本15：矢量图标删除
        up = os.path.join(d, "app/src/main/java/com/netdisk/app/ui/UiTiles.kt")
        open(up, "w", encoding="utf-8").write("pass\n")
        ok = ok and bool(c15(d))
        # 负样本16【反转】：灵动岛待机态残留回归
        open(mp, "a", encoding="utf-8").write('\nif (!islandExpanded) idle = playing == null 点歌即播\n')
        ok = ok and bool(c16(d))
        # 负样本17【反转】：默认榜单 SP 残留回归
        open(mp, "a", encoding="utf-8").write('\nSP_DEFAULT_BOARD boardPrefs "netease" to 2\n')
        ok = ok and bool(c17(d))
        # 负样本18【反转】：默认榜单切换 UI 残留回归
        open(mp, "a", encoding="utf-8").write('\nshowBoardPicker 选择默认榜单\n')
        ok = ok and bool(c18(d))
        # 负样本19：随机活榜洗牌删除
        ms = open(mp, encoding="utf-8").read()
        open(mp, "w", encoding="utf-8").write(ms.replace('combos.shuffle()', ''))
        ok = ok and bool(c19(d))
        # 负样本20【反转】：曲目行播放按钮回归（加行尾词按钮 + 跳页）
        open(mp, "a", encoding="utf-8").write('\nText("词") if (isCur) showLyricsPage = true openLyrics = true\n')
        ok = ok and bool(c20(d))
        # 负样本21：大框底部条残留回归
        psp = os.path.join(d, "app/src/main/java/com/netdisk/app/ui/PlayerScreen.kt")
        open(psp, "a", encoding="utf-8").write('\naudioBottomBar\n')
        ok = ok and bool(c21(d))
        # 负样本22：手动线路面板残留回归
        open(mp, "a", encoding="utf-8").write('\nshowLanes lane = ln\n')
        ok = ok and bool(c22(d))
        # 负样本23：顶部榜单选择区删除锚点
        ms = open(mp, encoding="utf-8").read()
        open(mp, "w", encoding="utf-8").write(ms.replace('"▶"', '"#"'))
        ok = ok and bool(c23(d))
        # 负样本24：曲目行按钮回归
        open(mp, "a", encoding="utf-8").write('\nText("词") openLyrics = true\n')
        ok = ok and bool(c24(d))
        # 负样本25：播放器大页跳转回归
        open(mp, "a", encoding="utf-8").write('\nPlayerScreen(\n')
        ok = ok and bool(c25(d))
        # 负样本26：删循环真功能锚点回归
        ms = open(mp, encoding="utf-8").read()
        open(mp, "w", encoding="utf-8").write(ms.replace('Player.REPEAT_MODE_ALL', 'MODE_GONE'))
        ok = ok and bool(c26(d))
        print("[ui-word] selftest", ("PASS %d/%d" % (len(checks), len(checks))) if ok else "FAIL")
        return 0 if ok else 1
    finally:
        shutil.rmtree(d, ignore_errors=True)


def main():
    if "--selftest" in sys.argv:
        return selftest()
    fails = []
    b1 = c1(ROOT)
    if b1:
        fails.append("C1 UI 仍含「内置」: " + "; ".join(f"{f}:{l} {s}" for f, l, s in b1[:8]))
    b2 = c2(ROOT)
    if b2:
        fails.append("C2 去重未落地: " + "; ".join(b2))
    b3 = c3(ROOT)
    if b3:
        fails.append("C3 方向盘未落地: " + "; ".join(b3))
    b4 = c4(ROOT)
    if b4:
        fails.append("C4 米白大底未去: " + "; ".join(b4))
    b5 = c5(ROOT)
    if b5:
        fails.append("C5 副标题未去重: " + "; ".join(b5))
    b6 = c6(ROOT)
    if b6:
        fails.append("C6 空态引导未删: " + "; ".join(b6))
    for num, fn, label in ((7, c7, "搜索双入口"), (8, c8, "切换榜单chip已删"),
                           (9, c9, "灵动岛已删"), (10, c10, "后端榜单门面"),
                           (11, c11, "六平台配置"), (12, c12, "榜池保留+横滑chip删"),
                           (13, c13, "灵动岛Popup已删"), (14, c14, "后端六源+兜底"),
                           (15, c15, "矢量图标"), (16, c16, "灵动岛待机已删"),
                           (17, c17, "默认榜单SP已删"), (18, c18, "切换UI已删"),
                           (19, c19, "随机活榜"), (20, c20, "曲目行去按钮"),
                           (21, c21, "大框真功能"), (22, c22, "有效线路自动"),
                           (23, c23, "顶部榜单区"), (24, c24, "点整行选中"),
                           (25, c25, "常驻播放态"), (26, c26, "歌曲电台同页切换"),
                           (27, c27, "ANR根治懒加载"), (28, c28, "黑名单入列前过滤"),
                           (29, c29, "可增线路"), (30, c30, "音源登录入口"),
                           (31, c31, "播客第二批"), (32, c32, "体验修复四合一"),
                           (33, c33, "展开态无内部滚动"), (34, c34, "架构级根治列表不显示"),
                           (35, c35, "infinity崩溃根治"), (36, c36, "全屏页脱离滚动Column")):
        b = fn(ROOT)
        if b:
            fails.append(f"C{num} {label}未落地: " + "; ".join(b))
    if fails:
        print("[ui-word] FAIL")
        for x in fails: print("  -", x)
        return 1
    print("[ui-word] PASS C1零内置/C2播放态去重/C3方向盘/C4去米白底/C5副标题去重/C6删空态/C7搜索双入口/C8切换chip删/C9灵动岛删/C10后端门面/C11六平台/C12榜池保留/C13Popup删/C14后端六源兜底/C15矢量图标/C16待机删/C17默认SP删/C18切换UI删/C19随机活榜/C20曲目行去按钮/C21大框真功能/C22有效线路/C23顶部榜单区/C24点整行选中/C25常驻播放态/C26歌曲电台同页切换/C27ANR根治懒加载/C28黑名单过滤/C29可增线路/C30音源登录入口/C31播客第二批/C32体验修复四合一/C33展开态无内部滚动/C34架构级根治列表不显示/C35infinity崩溃根治/C36全屏页脱离滚动Column")
    return 0


if __name__ == "__main__":
    sys.exit(main())
