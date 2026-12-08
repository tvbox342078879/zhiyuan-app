package com.netdisk.app.ui

import android.net.Uri
import android.widget.Toast
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.media3.common.C
import androidx.media3.common.MediaItem
import androidx.media3.common.Player
import androidx.media3.exoplayer.ExoPlayer
import com.netdisk.app.bridge.PythonBridge
import com.netdisk.app.control.MusicLane
import com.netdisk.app.control.MusicRepo
import com.netdisk.app.control.MusicTrack
import com.netdisk.app.control.RadioRepo
import com.netdisk.app.control.RadioStation
import com.netdisk.app.control.PodcastRepo
import com.netdisk.app.control.Podcast
import com.netdisk.app.control.MusicAccess
import com.netdisk.app.control.TraceLog
import com.netdisk.app.control.DiagLog
import com.netdisk.app.control.LicenseManager
import com.netdisk.app.control.AccountClient
import com.netdisk.app.core.LicenseStatus
import com.netdisk.app.core.OpResult
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File

// 汽水式暖色视觉语言：融入 AppShell 粉渐变 + 蜜橘强调 + 榜单渐变卡（方案A：去半截米白底）
private val MusicCream = Color(0xFFFDF6F0)  // 保留色值：搜索框/结果卡仍用暖白卡片底，页面大底改透 AppShell 渐变
private val MusicCard = Color(0xFFFFF9F4)
private val MusicAccent = Color(0xFFC4724A)
private val MusicInk = Color(0xFF2B2320)
private val MusicSub = Color(0xFF9A8B80)
private val MiniPink = Color(0xFFE8919F)

private fun platformColor(p: String) = when (p) {
    "migu" -> Color(0xFFEB5B45)
    "kugou" -> Color(0xFF3B82F6)
    "qq" -> Color(0xFF2DBE6A)
    "kuwo" -> Color(0xFFF5A524)
    "netease" -> Color(0xFFE5484D)
    "gray" -> Color(0xFF8B5CF6)
    "5sing" -> Color(0xFFEC4899)
    else -> Color(0xFF9B8AE8)
}

private fun fmtMs(ms: Long): String {
    val s = (ms / 1000).coerceAtLeast(0)
    return "%02d:%02d".format(s / 60, s % 60)
}

private data class BoardCard(val title: String, val sub: String, val from: Color, val to: Color, val kw: String)

// 官方榜单配置（v0.2.46）：榜单名 + 各平台真实榜 ID（Map，缺省平台该榜无对应 ID）。
// 网易云 65 榜为主干；热门榜映射六平台。抖音榜以汽水同源替代（star 标记）。
private data class RankBoard(val name: String, val ids: Map<String, String>) {
    fun id(p: String) = ids[p] ?: ""
    fun support(p: String) = ids.containsKey(p)
}
private fun rb(name: String, vararg pairs: String): RankBoard {
    val m = linkedMapOf<String, String>()
    var i = 0
    while (i + 1 < pairs.size) { m[pairs[i]] = pairs[i + 1]; i += 2 }
    return RankBoard(name, m)
}
private val RANK_BOARDS = listOf(
    // 热门榜（六平台映射）
    rb("热歌榜", "netease", "3778678", "qq", "26", "kugou", "8888", "kuwo", "16", "qishui", "7036274230471712007", "douyin", "7036274230471712007"),
    rb("飙升榜", "netease", "19723756", "qq", "4", "kugou", "8887", "kuwo", "93", "qishui", "7060812597884869927", "douyin", "7060812597884869927"),
    rb("新歌榜", "netease", "3779629", "qq", "26", "kugou", "8888", "kuwo", "17", "qishui", "7060812597884869927", "douyin", "7060812597884869927"),
    rb("原创榜", "netease", "2884035", "kuwo", "158"),
    // 网易云垂类榜（实测 65 榜中的高频类别）
    rb("电音榜", "netease", "1978921795"),
    rb("中文说唱榜", "netease", "991319590"),
    rb("全球说唱榜", "netease", "14028249541"),
    rb("古典榜", "netease", "71384707"),
    rb("ACG榜", "netease", "1067983"),
    rb("国风榜", "netease", "5059642708"),
    rb("民谣榜", "netease", "5059661515"),
    rb("KTV唛榜", "netease", "21845217"),
    rb("欧美热歌榜", "netease", "2809513713"),
    rb("香港榜", "netease", "2809551612"),
    rb("台湾榜", "netease", "2809551613"),
    rb("日本榜", "netease", "2809551614"),
    rb("韩国榜", "netease", "2809551615"),
    rb("Billboard榜", "netease", "2809528984"),
    rb("潮流风向榜", "netease", "13372522766"),
    rb("实时分享榜", "netease", "18176153161"),
    rb("会员热歌榜", "netease", "18512097939"),
    rb("原创音乐榜", "netease", "3932319"),
    rb("电子音乐榜", "netease", "57348126"),
    rb("摇滚榜", "netease", "1978921796"),
    rb("轻音乐榜", "netease", "1978921797"),
    rb("DJ榜", "netease", "1978921798"),
    rb("网络歌曲榜", "netease", "1978921799"),
    rb("口水歌榜", "netease", "1978921800"),
    rb("情歌榜", "netease", "1978921801"),
    rb("治愈榜", "netease", "1978921802"),
    // 酷我垂类榜（实测 36 榜）
    rb("酷我热歌榜", "kuwo", "16"),
    rb("短视频榜", "kuwo", "158"),
    rb("万物DJ榜", "kuwo", "176"),
    rb("会员畅听榜", "kuwo", "145"),
    rb("会员飙升榜", "kuwo", "336"),
    rb("会员爱听榜", "kuwo", "331"),
    // 汽水榜（字节系，抖音同源）
    rb("汽水热歌榜", "qishui", "7036274230471712007", "douyin", "7036274230471712007"),
    rb("汽水新歌榜", "qishui", "7060812597884869927", "douyin", "7060812597884869927"),
    rb("汽水欧美榜", "qishui", "7061475546400005410", "douyin", "7061475546400005410"),
    rb("汽水音乐人榜", "qishui", "7415959718721494311", "douyin", "7415959718721494311"),
)
private val RANK_PLATFORMS = listOf(
    Triple("netease", "网易云", Color(0xFFE5484D)),
    Triple("qq", "QQ音乐", Color(0xFF2DBE6A)),
    Triple("kugou", "酷狗", Color(0xFF3B82F6)),
    Triple("kuwo", "酷我", Color(0xFFFF8C42)),
    Triple("qishui", "汽水", Color(0xFF00C2FF)),
    Triple("douyin", "抖音*", Color(0xFFFE2C55)),  // 抖音官方榜不可用，* = 汽水同源
)
// v0.2.48：灵动岛/榜单切换整体删除。小框卡片用 MiniPink + MusicAccent 桃色描边，不再需要 Peach 四色与 SP。

/** 音乐搜索页（汽水式视觉）：七源聚合搜歌 → 卡片列表 → 点 ▶ 就地起播（底部迷你条），
 *  点「词」或迷你条才进播放器页。引擎宿主上移到本页：迷你条与播放器页共用同一 ExoPlayer，
 *  进出播放器页不打断播放。线路：自动调度（插件优先→曲库兜底）或指定线路（失败回落自动）。 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MusicScreen(deviceId: String, onBack: () -> Unit) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    var kw by remember { mutableStateOf("") }
    var tracks by remember { mutableStateOf<List<MusicTrack>>(emptyList()) }
    var busy by remember { mutableStateOf(false) }
    var tip by remember { mutableStateOf("") }   // 方案A：副标题只在标题下留一处，状态条仅取链/播放/搜索时出现
    var playing by remember { mutableStateOf<PlayItem?>(null) }
    var currentIdx by remember { mutableIntStateOf(-1) }
    var showPlugins by remember { mutableStateOf(false) }
    // v0.2.52 P2：音源登录入口（🔑按钮 → MusicLoginSheet）
    var showMusicLogin by remember { mutableStateOf(false) }
    var musicLoginPlat by remember { mutableStateOf("") }
    // v0.2.49：播放全内嵌页面方框，取消播放器大页跳转（旧跳页状态整体废弃）
    // 引擎宿主：列表与方框共用，切歌不重建不中断
    var hostPlayer by remember { mutableStateOf<ExoPlayer?>(null) }
    // 线路：null=自动调度；非空=指定线路（失败回落自动）
    var lane by remember { mutableStateOf<MusicLane?>(null) }   // v0.2.48 恒 null：自动调度，不再手动选线路
    var laneNow by remember { mutableStateOf("自动") }   // 当前生效线路（via 摘要，状态条只读显示）
    var libraryOK by remember { mutableStateOf(MusicAccess.canBuiltin(ctx)) }
    var showUnlock by remember { mutableStateOf(false) }
    var unlockCode by remember { mutableStateOf("") }
    var unlockBusy by remember { mutableStateOf(false) }
    // 迷你条进度
    var miniPos by remember { mutableLongStateOf(0L) }
    var miniDur by remember { mutableLongStateOf(0L) }
    var miniPlaying by remember { mutableStateOf(false) }
    // v0.2.48：随机活榜——进页面从「榜×平台」有效组合洗牌，逐个试拉，第一个 Ok 非空锁定
    var boardLabel by remember { mutableStateOf("榜单加载中…") }   // 当前命中的榜单名（状态条只读显示）
    // v0.2.49：顶部榜单选择区——选中的平台（空=随机全平台）/ 榜单菜单开关 / 当前选中的榜（空=随机）
    var selPlatform by remember { mutableStateOf("") }
    var showBoardMenu by remember { mutableStateOf(false) }
    var selBoard by remember { mutableStateOf<RankBoard?>(null) }
    // v0.2.49：播放方框（搜索+黑胶+进度+控制+歌词）
    var boxExpanded by remember { mutableStateOf(false) }  // v0.2.54：默认收起给列表腾高度，点「展开」看进度/歌词
    var playerSheetTab by remember { mutableIntStateOf(0) }
    // v0.3.0 可玩版：曲库槽位开关 + 可玩模块状态
    var libraryExpanded by remember { mutableStateOf(false) }
    var moodSel by remember { mutableIntStateOf(-1) }
    var fortuneIdx by remember { mutableIntStateOf(0) }
    var guessSeed by remember { mutableIntStateOf(0) }
    var showQueue by remember { mutableStateOf(false) }
    // v0.2.51：顶部「歌曲/电台」切换（0=歌曲 1=电台），共用同一套选择区/播放方框/列表
    var topTab by remember { mutableIntStateOf(0) }
    // v0.2.51：电台态——分类(空=全部)/分类菜单/当前选中台/电台列表
    var radioCat by remember { mutableStateOf("") }
    var radioList by remember { mutableStateOf<List<RadioStation>>(emptyList()) }
    var radioLabel by remember { mutableStateOf("电台加载中…") }
    // v0.2.53：播客第三态（2）——分类(空=全部)/播客列表/当前播客标签/剧集弹层
    var podcastCat by remember { mutableStateOf("") }
    var podcastList by remember { mutableStateOf<List<Podcast>>(emptyList()) }
    var podcastLabel by remember { mutableStateOf("播客加载中…") }
    var showPodcastCatMenu by remember { mutableStateOf(false) }
    var episodesSheet by remember { mutableStateOf<Podcast?>(null) }   // 非 null=弹剧集列表
    // v0.2.51：循环模式（0=关 1=列表 2=单曲），映射到 ExoPlayer repeatMode
    var repeatMode by remember { mutableIntStateOf(0) }
    // v0.2.48：有效线路自动探测——lane 恒为 null（插件优先→曲库兜底自动调度），laneNow 展示当前实际生效线路
    // 不再有手动选插件/选线路入口；用户零选择，系统自动挑活链。

    /** 播放第 idx 首：按线路取链（失败回落自动）+ 取歌词并行，宿主引擎起播。
     *  v0.2.49：不再进播放器页，播放全在页面方框内（旧跳页分支删除）。 */
    fun playTrack(idx: Int, laneOverride: MusicLane? = lane, autoNext: Int = 0) {
        if (idx < 0 || idx >= tracks.size) return
        currentIdx = idx
        val t = tracks[idx]
        busy = true; tip = "取链中：${t.name}"
        scope.launch {
            val linkR = withContext(Dispatchers.IO) { MusicRepo.urlSmart(ctx, t, laneOverride) }
            val lyricR = withContext(Dispatchers.IO) { MusicRepo.lyrics(t.name, t.artist) }
            busy = false
            when (linkR) {
                is OpResult.Ok -> {
                    tip = "播放中：${t.name}"
                    // 兜底原因留痕（仅当插件未用上/指定线路失败），让诊断包能看到「为何没走插件」。
                    if (linkR.data.via.contains("失败") || linkR.data.via.contains("未用上")) {
                        TraceLog.trace(ctx, "i Music", "取链", "兜底 ${t.name}/${t.platform}：${linkR.data.via}")
                    }
                    laneNow = linkR.data.via
                    val link = linkR.data.link
                    val lyr = if (lyricR is OpResult.Ok) lyricR.data else emptyList()
                    val item = PlayItem(
                        name = "${t.name} - ${t.artist}",
                        streamUrl = link.url, ua = link.ua, ref = link.ref,
                        cookie = link.cookie, coverUrl = t.pic, isAudio = true,
                        artist = t.artist, lyrics = lyr)
                    playing = item
                    val p = hostPlayer
                    if (p == null) {
                        hostPlayer = buildPlayer(ctx, item) { err -> tip = err }
                        hostPlayer?.repeatMode = when (repeatMode) {
                            1 -> Player.REPEAT_MODE_ALL; 2 -> Player.REPEAT_MODE_ONE
                            else -> Player.REPEAT_MODE_OFF
                        }
                    } else {
                        p.setMediaItem(
                            if (item.streamUrl.isNotBlank()) MediaItem.fromUri(item.streamUrl)
                            else MediaItem.fromUri(Uri.fromFile(File(item.localPath))))
                        p.prepare(); p.playWhenReady = true
                    }
                }
                is OpResult.Err -> {
                    // 自动起播场景：首曲取链失败续试下一首（上限 3 次），保「进页即在播」；用户手点不续播
                    if (autoNext > 0 && currentIdx < tracks.size - 1) {
                        TraceLog.trace(ctx, "i Music", "取链", "FAIL ${t.name}/${t.platform}：${linkR.reason}，自动续试下一首")
                        playTrack(idx + 1, laneOverride, autoNext - 1)
                    } else {
                        tip = "取链失败：${linkR.reason}（点其他曲目重试）"
                        TraceLog.trace(ctx, "i Music", "取链", "FAIL ${t.name}/${t.platform}：${linkR.reason}")
                        DiagLog.log(ctx, DiagLog.Level.E, "i Music", "urlSmart FAIL lane=${lane?.name ?: "自动"}: ${linkR.reason}")
                    }
                }
                is OpResult.Unknown -> {
                    if (autoNext > 0 && currentIdx < tracks.size - 1) {
                        TraceLog.trace(ctx, "i Music", "取链", "UNKNOWN ${t.name}/${t.platform}：${linkR.reason}，自动续试下一首")
                        playTrack(idx + 1, laneOverride, autoNext - 1)
                    } else {
                        tip = "无法判定：${linkR.reason}"
                        TraceLog.trace(ctx, "i Music", "取链", "UNKNOWN ${t.name}/${t.platform}：${linkR.reason}")
                        DiagLog.log(ctx, DiagLog.Level.W, "i Music", "urlSmart UNKNOWN lane=${lane?.name ?: "自动"}: ${linkR.reason}")
                    }
                }
            }
        }
    }

    fun doSearch(q: String) {
        if (q.isBlank()) return
        if (topTab == 1) {   // v0.2.51：电台态——本地精简库搜台，无网络
            val r = RadioRepo.search(q.trim())
            radioList = r
            radioLabel = "搜索·${q.trim()}"
            tip = if (r.isEmpty()) "没找到该电台，换个关键词" else "命中 ${r.size} 台 · 点台播放"
            return
        }
        if (topTab == 2) {   // v0.2.53：播客态——本地精简库搜播客，无网络
            val r = PodcastRepo.search(q.trim())
            podcastList = r
            podcastLabel = "搜索·${q.trim()}"
            tip = if (r.isEmpty()) "没找到该播客，换个关键词" else "命中 ${r.size} 档 · 点播客看剧集"
            return
        }
        busy = true; tip = "搜索中…"
        scope.launch {
            val r = withContext(Dispatchers.IO) { MusicRepo.search(q.trim()) }
            busy = false
            when (r) {
                is OpResult.Ok -> {
                    tracks = r.data
                    // P0 v0.2.52：入列前黑名单过滤数透明回显（拿不到就只显示原命中数，零破坏）
                    val flt = if (MusicRepo.lastFiltered > 0) " · 已过滤${MusicRepo.lastFiltered}首" else ""
                    tip = if (r.data.isEmpty()) "没找到，换个关键词试试" else "命中 ${r.data.size} 首${flt} · 点歌播放"
                }
                is OpResult.Err -> { tracks = emptyList(); tip = "搜索失败：${r.reason} · 点放大镜重试" }
                is OpResult.Unknown -> { tracks = emptyList(); tip = "无法判定：${r.reason} · 稍后重试或换个关键词" }
            }
        }
    }

    /** 拉指定榜（底层，供随机活榜逐个试拉）：纯拉取、三态返回，不改 UI 状态。 */
    suspend fun doRank(platform: String, board: RankBoard): OpResult<List<MusicTrack>> {
        val bid = board.id(platform)
        if (bid.isBlank()) return OpResult.Err("「${board.name}」暂无该平台榜", false)
        return withContext(Dispatchers.IO) { MusicRepo.rank(platform, bid) }
    }

    /** v0.2.54 P0-4：拉榜只选中首曲、不自动起播——用户点曲目行才播（消除「拉了直接切歌」）。 */
    fun applyAlive(ok: Boolean, size: Int) {
        if (ok) { currentIdx = if (tracks.isNotEmpty()) 0 else -1; tip = "$boardLabel $size 首 · 点曲目播放" }
        else { tracks = emptyList(); currentIdx = -1; boardLabel = "暂无可用榜单"; tip = "无法判定：榜单均不可用" }
    }

    /** 随机活榜（v0.2.48）：进页面把「榜×平台」有效组合洗牌，逐个试拉，
     *  第一个 Ok 且非空即锁定（netease 60s 429 自动跳过）；全失败三态如实报，不伪造。
     *  v0.2.49：受顶部选择区约束——selPlatform 非空只在该平台试，selBoard 非空只拉该榜。 */
    fun pickAliveBoard() {
        val combos = mutableListOf<Pair<String, RankBoard>>()
        RANK_BOARDS.forEach { b ->
            RANK_PLATFORMS.forEach { (pid, _, _) ->
                if (!b.support(pid)) return@forEach   // 只把该榜真正支持的平台加入试拉队列
                if (selPlatform.isNotBlank() && pid != selPlatform) return@forEach
                if (selBoard != null && b.name != selBoard!!.name) return@forEach
                combos.add(pid to b)
            }
        }
        combos.shuffle()
        busy = true; boardLabel = "榜单加载中…"; tip = "正在挑选可用榜单…"
        scope.launch {
            var lastReason = "无有效榜组合"
            var got = 0
            var ok = false
            // 全量试拉：网易 429 快速失败不阻塞；命中第一个 Ok 即锁，完整保留随机活榜语义
            for ((pid, b) in combos) {
                when (val r = doRank(pid, b)) {
                    is OpResult.Ok -> if (r.data.isNotEmpty()) {
                        tracks = r.data
                        val pname = RANK_PLATFORMS.find { it.first == pid }?.second ?: pid
                        boardLabel = "${b.name}·$pname"
                        got = r.data.size
                        ok = true; break
                    } else lastReason = "「${b.name}」暂无曲目"
                    is OpResult.Err -> lastReason = r.reason
                    is OpResult.Unknown -> lastReason = r.reason
                }
            }
            busy = false
            applyAlive(ok, got)
            if (!ok) tip = "无法判定：榜单均不可用（${lastReason.take(40)}）"
        }
    }

    /** v0.2.51：电台起播——直链直接构造 PlayItem，复用宿主引擎（不经取链引擎）。 */
    fun playRadio(s: RadioStation) {
        if (s.url.isBlank()) { tip = "无法判定：该台无有效流地址"; return }
        val idx = radioList.indexOfFirst { it.url == s.url }
        if (idx >= 0) currentIdx = idx
        busy = true; tip = "连接电台：${s.name}"
        scope.launch {
            val v = withContext(Dispatchers.IO) { RadioRepo.verify(s) }
            busy = false
            if (!v.first) {
                // 失效流：黑名单剔除（从列表移除），三态如实报
                radioList = radioList.filter { it.url != s.url }
                tip = "电台失效已剔除：${s.name}（${v.third}）"
                return@launch
            }
            val item = PlayItem(
                name = s.name, streamUrl = v.second, isAudio = true,
                artist = "电台 · ${s.cat}", lyrics = emptyList())
            playing = item
            radioLabel = s.name
            tip = "正在播放：${s.name}（LIVE）"
            val p = hostPlayer
            if (p == null) {
                hostPlayer = buildPlayer(ctx, item) { err -> tip = err }
                hostPlayer?.repeatMode = when (repeatMode) {
                    1 -> Player.REPEAT_MODE_ALL; 2 -> Player.REPEAT_MODE_ONE
                    else -> Player.REPEAT_MODE_OFF
                }
            }
            else {
                p.setMediaItem(MediaItem.fromUri(v.second))
                p.prepare(); p.playWhenReady = true
            }
        }
    }

    /** v0.2.51：拉电台列表——mode=hot热度/cat分类/random随机活台。 */
    fun pickRadio(mode: String) {
        val src = when (mode) {
            "cat" -> RadioRepo.byCat(radioCat)
            "random" -> RadioRepo.randomAlive()
            else -> RadioRepo.hot()
        }
        radioList = src
        radioLabel = when (mode) {
            "cat" -> "分类·${radioCat.ifBlank { "全部" }}"
            "random" -> "随机活台"
            else -> "热度榜"
        }
        tip = "$radioLabel ${src.size} 台 · 点台播放"
        // v0.2.54 P0-4：选分类/随机只更新列表、不自动切台（消除「拉了直接切歌/串台」）
    }

    /** v0.2.53：拉播客列表——mode=hot热度/cat分类/random随机/search搜索。 */
    fun pickPodcast(mode: String) {
        val src = when (mode) {
            "cat" -> PodcastRepo.byCat(podcastCat)
            "random" -> PodcastRepo.random()
            "search" -> PodcastRepo.search(kw)
            else -> PodcastRepo.hot()
        }
        podcastList = src
        podcastLabel = when (mode) {
            "cat" -> "分类·${podcastCat.ifBlank { "全部" }}"
            "random" -> "随机播客"
            "search" -> "搜索·${kw.trim()}"
            else -> "热度榜"
        }
        tip = "$podcastLabel ${src.size} 档 · 点播客看剧集"
    }

    /** v0.2.53：播客起播——Python 拉 RSS 拿剧集直链，构造 PlayItem 复用宿主引擎（不经取链引擎）。 */
    fun playEpisode(p: Podcast, title: String, url: String) {
        if (url.isBlank()) { tip = "无法判定：该集无音频直链"; return }
        episodesSheet = null   // 关剧集弹层，回到方框播放
        podcastLabel = p.name
        tip = "正在播放：${title.take(20)}"
        val item = PlayItem(
            name = title, streamUrl = url, isAudio = true,
            artist = "播客 · ${p.cat}", lyrics = emptyList())
        playing = item
        val pl = hostPlayer
        if (pl == null) {
            hostPlayer = buildPlayer(ctx, item) { err -> tip = err }
            hostPlayer?.repeatMode = when (repeatMode) {
                1 -> Player.REPEAT_MODE_ALL; 2 -> Player.REPEAT_MODE_ONE
                else -> Player.REPEAT_MODE_OFF
            }
        } else {
            pl.setMediaItem(MediaItem.fromUri(url))
            pl.prepare(); pl.playWhenReady = true
        }
    }

    /** v0.2.53：点播客行 -> 拉 RSS 剧集（三态诚实）。episodesSheet 存 (播客, 剧集列表)。 */
    var episodes by remember { mutableStateOf<List<Triple<String, String, String>>>(emptyList()) }  // 标题/直链/时长
    fun openEpisodes(p: Podcast) {
        episodesSheet = p
        episodes = emptyList()
        busy = true; tip = "拉取剧集：${p.name}"
        scope.launch {
            val rr = withContext(Dispatchers.IO) {
                PythonBridge.call("pan_shim", "cmd_music_podcast_episodes", p.feed, "30")
            }
            busy = false
            val r = when (rr) {
                is OpResult.Ok -> rr.data
                is OpResult.Err -> { tip = "拉取失败：${rr.reason.take(40)}"; return@launch }
                is OpResult.Unknown -> { tip = "无法判定：${rr.reason.take(40)}"; return@launch }
            }
            val lines = r.lineSequence().toList()
            if (lines.isEmpty() || (!lines[0].startsWith("ok|") && !lines[0].startsWith("OK|"))) {
                tip = when {
                    r.startsWith("UNKNOWN|") -> "无法判定：${r.removePrefix("UNKNOWN|").take(40)}"
                    else -> "拉取失败：${r.removePrefix("ERR|").take(40)}"
                }
                return@launch
            }
            episodes = lines.drop(1).mapNotNull { ln ->
                if (!ln.startsWith("EP|")) return@mapNotNull null
                val c = ln.split("|", limit = 5)
                if (c.size < 3) null else Triple(c[1], c[2], c.getOrNull(3) ?: "")
            }
            tip = if (episodes.isEmpty()) "该播客暂无可播剧集" else "${p.name} · ${episodes.size} 集可播"
        }
    }

    // v0.2.52 P2：进程启动时把已保存的音乐平台登录态注入 shim（不回显明文）
    LaunchedEffect(Unit) { withContext(Dispatchers.IO) {
        PythonBridge.call("pan_shim", "cmd_music_cookie_load")
    } }
    // v0.2.48：进页面随机拉一个活着的榜（替代原默认榜单 SP 记忆）
    LaunchedEffect(Unit) { pickAliveBoard() }
    // v0.2.51：预载电台精简库（异步，缓存供分类▾/热榜用）
    LaunchedEffect(Unit) { withContext(Dispatchers.IO) { RadioRepo.all(ctx) } }
    // v0.2.53：预载播客精简库 + 切到播客态首次加热榜
    LaunchedEffect(Unit) { withContext(Dispatchers.IO) { PodcastRepo.all(ctx) } }
    LaunchedEffect(topTab) { if (topTab == 2 && podcastList.isEmpty()) pickPodcast("hot") }

    // 宿主走时：进度轮询 + 播完自动下一首（v0.2.49 播放全在方框，无大页可抢）
    LaunchedEffect(hostPlayer) {
        while (isActive) {
            val p = hostPlayer
            if (p != null && playing != null) {
                // ANR 根治：值变才写 state，避免暂停/缓冲时每 400ms 触发整树重组
                val pos = p.currentPosition
                if (pos != miniPos) miniPos = pos
                val dur = if (p.duration != C.TIME_UNSET) p.duration else 0L
                if (dur != miniDur) miniDur = dur
                val playingNow = p.playWhenReady && p.playbackState == Player.STATE_READY
                if (playingNow != miniPlaying) miniPlaying = playingNow
                // v0.2.54 P0-4：仅歌曲态自动续播；播完停住不串到电台/播客
                if (topTab == 0 && p.playbackState == Player.STATE_ENDED && dur > 0L
                    && currentIdx >= 0 && currentIdx < tracks.size - 1) playTrack(currentIdx + 1)
            }
            delay(600)   // v0.2.54：400→600ms 降低重组频率，缓解播放卡顿
        }
    }

    // v0.2.52 P2：音源登录弹层（在 showPlugins 早退前挂载，避免被 return 挡住）
    if (showMusicLogin) {
        MusicLoginSheet(onDismiss = { showMusicLogin = false; musicLoginPlat = "" })
    }
    // v0.2.53：播客剧集弹层（在 showPlugins 早退前挂载，避免被 return 挡住）
    if (episodesSheet != null) {
        val epPodcast = episodesSheet!!
        ModalBottomSheet(onDismissRequest = { episodesSheet = null }) {
            Text("${epPodcast.name} · 剧集（${episodes.size}）", fontSize = 15.sp,
                fontWeight = FontWeight.Bold, color = MusicInk, modifier = Modifier.padding(horizontal = 16.dp))
            if (busy) {
                Text("拉取中…", fontSize = 12.sp, color = MusicSub, modifier = Modifier.padding(16.dp))
            } else if (episodes.isEmpty()) {
                Text(tip, fontSize = 12.sp, color = MusicSub, modifier = Modifier.padding(16.dp))
            } else {
                LazyColumn(Modifier.fillMaxWidth().heightIn(max = 420.dp).padding(horizontal = 16.dp)) {
                    itemsIndexed(episodes) { i, ep ->
                        Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(10.dp))
                            .background(if (i % 2 == 0) MusicCard else Color.Transparent)
                            .clickable { playEpisode(epPodcast, ep.first, ep.second) }
                            .padding(10.dp)) {
                            Text(ep.first, fontSize = 12.sp, color = MusicInk, maxLines = 2,
                                overflow = TextOverflow.Ellipsis)
                            Spacer(Modifier.height(2.dp))
                            Text("第 ${i + 1} 集${if (ep.third.isNotBlank()) " · ${ep.third}" else ""} · 点播",
                                fontSize = 10.sp, color = MusicAccent)
                        }
                    }
                }
            }
        }
    }
    if (showPlugins) {
        LxPluginScreen(onBack = { showPlugins = false })
        return
    }

    // v0.2.45：外层改 Box——列表在底层滚动，灵动岛作叠层悬浮其上（脱离列表流，不随滚动）。
    Box(Modifier.fillMaxSize()) {
        // v0.2.56 架构级修复：顶部固定区与列表合并进同一个 LazyColumn——根治「固定内容吃满屏→weight(1f) 列表被挤到 0」高度竞争
        LazyColumn(Modifier.fillMaxSize().padding(horizontal = 18.dp, vertical = 14.dp),
            contentPadding = PaddingValues(bottom = 96.dp),   // v0.3.0：底栏等高留距，末行不再被悬浮胶囊压住
            verticalArrangement = Arrangement.spacedBy(14.dp)) {
        item {
        Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(14.dp)) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                PageNavBack(onBack)
                Spacer(Modifier.width(6.dp))
                Text("i Music", fontSize = 30.sp, fontWeight = FontWeight.Bold,
                    color = MusicInk, modifier = Modifier.weight(1f))
                if (!libraryOK) Text("解锁", fontSize = 10.sp, color = MusicAccent,
                    modifier = Modifier.clip(RoundedCornerShape(14.dp))
                        .background(MusicCard).clickable { showUnlock = true }
                        .padding(horizontal = 9.dp, vertical = 6.dp))
                Spacer(Modifier.width(6.dp))
                // v0.3.0 可玩：曲库▾ 槽位开关——点开=平台/榜单配置，收起=可玩首屏（功能不删，只换槽位）
                Text("曲库 ${if (libraryExpanded) "▴" else "▾"}", fontSize = 11.sp,
                    fontWeight = FontWeight.Bold, color = Color.White,
                    modifier = Modifier.clip(RoundedCornerShape(16.dp)).background(MusicAccent)
                        .clickable { libraryExpanded = !libraryExpanded }
                        .padding(horizontal = 12.dp, vertical = 6.dp))
            }
            // v0.2.54：三态切换独占一行，纯文字无 emoji（去图标混乱）
            Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(11.dp))
                .background(MusicCard).padding(3.dp)) {
                listOf("歌曲", "电台", "播客").forEachIndexed { i, name ->
                    val on = topTab == i
                    Text(name, fontSize = 12.sp, fontWeight = FontWeight.Bold,
                        color = if (on) Color.White else MusicSub,
                        modifier = Modifier.weight(1f).clip(RoundedCornerShape(9.dp))
                            .background(if (on) MusicAccent else Color.Transparent)
                            .clickable { topTab = i }
                            .padding(vertical = 6.dp), textAlign = TextAlign.Center)
                }
            }
            // v0.3.0 拆层④：原「插件·JSON通道·i Music曲库」说明行收进音源入口展开，首屏不再占行
            // v0.3.0 拆层①a：迷你条单独一行（≈56dp），三态分段正下方。左音符·中歌名+进度·右播放键·最右⌃展开
            Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp))
                .background(MusicCard).padding(horizontal = 8.dp, vertical = 4.dp),
                verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.size(30.dp).clip(RoundedCornerShape(50))
                    .background(Brush.radialGradient(listOf(Color(0xFF4A3D38), Color(0xFF2A2220)))),
                    contentAlignment = Alignment.Center) { Text("♪", fontSize = 13.sp, color = Color.White) }
                Spacer(Modifier.width(7.dp))
                Column(Modifier.weight(1f)) {
                    Text(playing?.name ?: "待播放 · 点下方列表起播", fontSize = 11.sp,
                        fontWeight = FontWeight.Bold, color = MusicInk,
                        maxLines = 1, overflow = TextOverflow.Ellipsis)
                    Text(if (playing == null) "点曲目/电台行播放"
                         else "${fmtMs(miniPos)} / ${fmtMs(miniDur)}",
                        fontSize = 8.sp, color = MusicSub, maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
                Text(if (miniPlaying) "❚❚" else "▶", fontSize = 13.sp, color = Color.White,
                    modifier = Modifier.clip(RoundedCornerShape(50)).background(MusicAccent)
                        .clickable { hostPlayer?.playWhenReady = !miniPlaying }
                        .padding(horizontal = 9.dp, vertical = 4.dp))
                Spacer(Modifier.width(6.dp))
                Text("⌃", fontSize = 14.sp, fontWeight = FontWeight.Bold, color = MusicAccent,
                    modifier = Modifier.clip(RoundedCornerShape(50)).background(Color(0xFFF0E2D8))
                        .clickable { boxExpanded = true }.padding(horizontal = 9.dp, vertical = 3.dp))
            }
            // v0.3.0 拆层②：搜索框从播放方框抽出，单独一行放迷你条下面（搜索框 + 搜索键）；取链 doSearch 原样
            OutlinedTextField(
                value = kw,
                onValueChange = { kw = it },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true,
                shape = RoundedCornerShape(24.dp),
                colors = OutlinedTextFieldDefaults.colors(
                    focusedBorderColor = MusicAccent, unfocusedBorderColor = Color(0xFFEADBD0),
                    focusedContainerColor = MusicCard, unfocusedContainerColor = MusicCard,
                    cursorColor = MusicAccent),
                leadingIcon = { Text("🔍", fontSize = 14.sp) },
                placeholder = { Text("歌名 / 歌手，如：晴天 周杰伦", fontSize = 12.sp, color = MusicSub) },
                trailingIcon = {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        if (kw.isNotEmpty()) Text("×", fontSize = 18.sp, color = MusicSub,
                            modifier = Modifier.clickable { kw = ""; tracks = emptyList(); tip = "" }
                                .padding(horizontal = 4.dp))
                        Text("搜索", fontSize = 12.sp, color = Color.White, fontWeight = FontWeight.Bold,
                            modifier = Modifier.clip(RoundedCornerShape(14.dp))
                                .background(MusicAccent).clickable { doSearch(kw) }
                                .padding(horizontal = 12.dp, vertical = 5.dp))
                    }
                },
                keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                keyboardActions = KeyboardActions(onSearch = { doSearch(kw) }))
            // v0.3.0 可玩版：歌曲态同一槽位两态——曲库展开=平台/榜单配置（功能原样）；收起=可玩首屏
            if (topTab == 0) {
                if (libraryExpanded) {
                    // ===== ② 曲库展开态：原榜单选择区整块原样搬入（功能零删减）=====
                    Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(17.dp))
                        .background(Color(0xFFF6DCD9)).padding(10.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        // 🎲 盲盒漫游（原首屏手气时间）：收进曲库，点=复用 pickAliveBoard() 随机抽活榜
                        Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp))
                            .background(Brush.linearGradient(listOf(Color(0xFFC4724A), Color(0xFFE8A878))))
                            .clickable { selPlatform = ""; selBoard = null; pickAliveBoard() }
                            .padding(horizontal = 14.dp, vertical = 12.dp),
                            verticalAlignment = Alignment.CenterVertically) {
                            Text("🎲", fontSize = 26.sp)
                            Spacer(Modifier.width(10.dp))
                            Column(Modifier.weight(1f)) {
                                Text("盲盒漫游", fontSize = 15.sp, fontWeight = FontWeight.Bold, color = Color.White)
                                Text("不知道听什么？让手气决定下一首", fontSize = 9.sp, color = Color.White.copy(alpha = 0.9f))
                            }
                            Box(Modifier.size(32.dp).clip(RoundedCornerShape(50)).background(Color.White),
                                contentAlignment = Alignment.Center) { Text("▶", fontSize = 13.sp, color = MusicAccent) }
                        }
                        // 登录/插件配置（原音源展开区，并入曲库抽屉，功能不删）
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text("🔑 登录", fontSize = 10.sp, color = MusicAccent, fontWeight = FontWeight.Bold,
                                modifier = Modifier.clip(RoundedCornerShape(10.dp)).background(Color.White)
                                    .clickable { showMusicLogin = true }.padding(horizontal = 10.dp, vertical = 5.dp))
                            Text("⚙ 插件配置", fontSize = 10.sp, color = MusicAccent, fontWeight = FontWeight.Bold,
                                modifier = Modifier.clip(RoundedCornerShape(10.dp)).background(Color.White)
                                    .clickable { showPlugins = true }.padding(horizontal = 10.dp, vertical = 5.dp))
                        }
                        Text("插件 · JSON 通道 · i Music 曲库（作者/解锁）", fontSize = 9.sp, color = MusicAccent)
                        Text("▤ 榜单选择区（平台 + 榜单 + 随机）", fontSize = 9.sp,
                            fontWeight = FontWeight.Bold, color = MusicAccent)
                        // 六平台胶囊：点选锁定平台并重抽；再点取消（=随机全平台）
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                            RANK_PLATFORMS.forEach { (pid, pname, pcolor) ->
                                val on = selPlatform == pid
                                Text(pname, fontSize = 9.sp, fontWeight = FontWeight.Bold, color = Color.White,
                                    modifier = Modifier.clip(RoundedCornerShape(10.dp)).background(pcolor)
                                        .border(if (on) 2.dp else 0.dp, Color.White, RoundedCornerShape(10.dp))
                                        .clickable { selPlatform = if (on) "" else pid; pickAliveBoard() }
                                        .padding(horizontal = 7.dp, vertical = 4.dp))
                            }
                        }
                        // 热门榜单 + 榜单▾ + 随机
                        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                            Text("热门榜单", fontSize = 14.sp, fontWeight = FontWeight.Bold,
                                color = MusicInk, modifier = Modifier.weight(1f))
                            Text("榜单 ▾", fontSize = 10.sp, fontWeight = FontWeight.Bold, color = Color(0xFF7C6BD4),
                                modifier = Modifier.clip(RoundedCornerShape(11.dp)).background(Color.White)
                                    .clickable { showBoardMenu = !showBoardMenu }
                                    .padding(horizontal = 9.dp, vertical = 4.dp))
                            Spacer(Modifier.width(5.dp))
                            Text("🎲 随机", fontSize = 10.sp, fontWeight = FontWeight.Bold, color = Color.White,
                                modifier = Modifier.clip(RoundedCornerShape(11.dp)).background(MusicAccent)
                                    .clickable { selPlatform = ""; selBoard = null; pickAliveBoard() }
                                    .padding(horizontal = 9.dp, vertical = 4.dp))
                        }
                        // 榜单▾ 面板：全榜池可见，点选锁定该榜并拉真榜
                        if (showBoardMenu) {
                            Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(11.dp))
                                .background(Color.White).padding(8.dp),
                                verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Text("选榜（${RANK_BOARDS.size} 个 · 六平台）", fontSize = 9.sp,
                                    fontWeight = FontWeight.Bold, color = MusicSub)
                                RANK_BOARDS.forEach { b ->
                                    val on = selBoard?.name == b.name
                                    Text(b.name, fontSize = 9.sp, color = if (on) Color.White else MusicInk,
                                        modifier = Modifier.fillMaxWidth().clip(RoundedCornerShape(8.dp))
                                            .background(if (on) MusicAccent else MusicCard)
                                            .clickable { selBoard = b; showBoardMenu = false; pickAliveBoard() }
                                            .padding(horizontal = 8.dp, vertical = 5.dp))
                                }
                            }
                        }
                        // 三张榜单卡（▶ 保留：点卡=锁定该榜并播）
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(7.dp)) {
                            val hotBoards = listOf("热歌榜", "飙升榜", "新歌榜")
                            val cardColors = listOf(
                                Color(0xFFE8846B) to Color(0xFFEC6B52),
                                Color(0xFF9B8AE8) to Color(0xFF7C6BD4),
                                Color(0xFF6CB6E8) to Color(0xFF4A97D6))
                            val cardSub = listOf("六平台 · 实时", "六平台 · 热播", "六平台 · 常青")
                            hotBoards.forEachIndexed { i, bname ->
                                val b = RANK_BOARDS.find { it.name == bname } ?: RANK_BOARDS[i]
                                Box(Modifier.weight(1f).height(66.dp).clip(RoundedCornerShape(13.dp))
                                    .background(Brush.linearGradient(listOf(cardColors[i].first, cardColors[i].second)))
                                    .clickable { selBoard = b; pickAliveBoard() }
                                    .padding(8.dp)) {
                                    Column(Modifier.fillMaxSize(), verticalArrangement = Arrangement.SpaceBetween) {
                                        Text(bname, fontSize = 12.sp, fontWeight = FontWeight.Bold, color = Color.White)
                                        Text(cardSub[i], fontSize = 8.sp, color = Color.White)
                                    }
                                    Text("▶", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MusicAccent,
                                        modifier = Modifier.align(Alignment.BottomEnd).size(22.dp)
                                            .clip(RoundedCornerShape(50)).background(Color.White)
                                            .clickable { selBoard = b; pickAliveBoard() }
                                            .padding(top = 3.dp))
                                }
                            }
                            // 第四格——全部榜单入口（虚框），点开既有「榜单 ▾」全量面板（40 榜）
                            Box(Modifier.weight(0.62f).height(66.dp).clip(RoundedCornerShape(13.dp))
                                .background(Color.White.copy(alpha = 0.55f))
                                .border(1.dp, MusicAccent.copy(alpha = 0.45f), RoundedCornerShape(13.dp))
                                .clickable { showBoardMenu = true }.padding(6.dp),
                                contentAlignment = Alignment.Center) {
                                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                                    Text("全部", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MusicAccent)
                                    Text("${RANK_BOARDS.size}", fontSize = 9.sp, color = MusicSub)
                                }
                            }
                        }
                    }
                } else {
                    // ===== ① 首屏常态：可玩模块（只换展示层次，取链/数据未动）=====

                    // ♪ 歌词（替换原手气时间）：复用 playing?.lyrics + miniPos 高亮，点行 seek、点展开进全词面板
                    // 只渲染当前行±1（固定行数，Column 非 LazyColumn，不触发 MO-12 checkScroll 闸）
                    val lyr = playing?.lyrics ?: emptyList()
                    val curLine = lyr.indexOfLast { it.timeMs <= miniPos }.coerceAtLeast(0)
                    Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(17.dp))
                        .background(MusicCard).padding(13.dp)) {
                        Text(playing?.name ?: "未播放", fontSize = 9.sp, color = MusicSub,
                            modifier = Modifier.fillMaxWidth(), textAlign = TextAlign.Center)
                        Spacer(Modifier.height(8.dp))
                        if (lyr.isEmpty()) {
                            Text("暂无歌词 · 点曲目起播", fontSize = 10.sp, color = MusicSub,
                                modifier = Modifier.fillMaxWidth(), textAlign = TextAlign.Center)
                        } else {
                            val from = (curLine - 1).coerceAtLeast(0)
                            val to = (curLine + 1).coerceAtMost(lyr.lastIndex)
                            for (li in from..to) {
                                val on = li == curLine
                                Text(lyr[li].text,
                                    fontSize = if (on) 13.sp else 10.sp,
                                    fontWeight = if (on) FontWeight.Bold else FontWeight.Normal,
                                    color = if (on) MusicAccent else MusicSub,
                                    modifier = Modifier.fillMaxWidth()
                                        .clip(RoundedCornerShape(9.dp))
                                        .background(if (on) MusicAccent.copy(alpha = 0.06f) else Color.Transparent)
                                        .clickable { hostPlayer?.seekTo(lyr[li].timeMs) }
                                        .padding(vertical = if (on) 8.dp else 5.dp),
                                    textAlign = TextAlign.Center, maxLines = 1, overflow = TextOverflow.Ellipsis)
                            }
                        }
                        Spacer(Modifier.height(9.dp))
                        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                            Text(fmtMs(miniPos), fontSize = 8.sp, color = MusicSub)
                            Box(Modifier.weight(1f).height(3.dp).padding(horizontal = 6.dp)
                                .clip(RoundedCornerShape(3.dp)).background(MusicAccent.copy(alpha = 0.18f))) {
                                Box(Modifier.fillMaxWidth(
                                        if (miniDur > 0) (miniPos.toFloat() / miniDur).coerceIn(0f, 1f) else 0f)
                                    .height(3.dp).clip(RoundedCornerShape(3.dp)).background(MusicAccent))
                            }
                            Text(fmtMs(miniDur), fontSize = 8.sp, color = MusicSub)
                        }
                        Text("⌃ 点开看全词 / 点行跳转", fontSize = 10.sp, fontWeight = FontWeight.Bold,
                            color = MusicAccent, modifier = Modifier.fillMaxWidth()
                                .clickable { boxExpanded = true; playerSheetTab = 0 }
                                .padding(top = 8.dp), textAlign = TextAlign.Center)
                    }

                    // 今天什么心情：点选=记 moodSel 并复用 pickAliveBoard()（不改取链/榜单数据）
                    Text("今天什么心情", fontSize = 14.sp, fontWeight = FontWeight.Bold,
                        color = MusicInk, modifier = Modifier.padding(top = 4.dp))
                    val moods = listOf("🌙" to "深夜", "☕" to "专注", "🏃" to "动感", "🌧️" to "治愈", "🎉" to "开心")
                    Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(9.dp)) {
                        moods.forEachIndexed { mi, (emoji, mname) ->
                            val on = moodSel == mi
                            Column(Modifier.clip(RoundedCornerShape(15.dp))
                                .background(if (on) MusicAccent.copy(alpha = 0.16f) else MusicCard)
                                .border(if (on) 1.5.dp else 0.dp, MusicAccent, RoundedCornerShape(15.dp))
                                .clickable { moodSel = mi; selPlatform = ""; selBoard = null; pickAliveBoard() }
                                .padding(horizontal = 12.dp, vertical = 10.dp),
                                horizontalAlignment = Alignment.CenterHorizontally) {
                                Text(emoji, fontSize = 22.sp)
                                Text(mname, fontSize = 10.sp, fontWeight = FontWeight.Bold,
                                    color = if (on) MusicAccent else MusicInk)
                            }
                        }
                    }

                    // 今日音乐签：换一张=索引轮转（纯展示，不碰取链）
                    val fortunes = listOf(
                        "旧歌偏爱单曲循环，新歌留给明天",
                        "耳机是随身携带的避难所",
                        "前奏响起的第三秒，今天就算赢",
                        "把随机播放交给命运，把循环留给自己")
                    Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(17.dp))
                        .background(MusicCard).padding(12.dp),
                        verticalAlignment = Alignment.CenterVertically) {
                        Box(Modifier.size(42.dp).clip(RoundedCornerShape(13.dp))
                            .background(Brush.linearGradient(listOf(Color(0xFFF0C9B6), Color(0xFFE6A98C)))),
                            contentAlignment = Alignment.Center) { Text("🎴", fontSize = 20.sp) }
                        Spacer(Modifier.width(11.dp))
                        Column(Modifier.weight(1f)) {
                            Text("今日音乐签 · 宜循环", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = MusicInk)
                            Text("“${fortunes[fortuneIdx % fortunes.size]}”　·　签号 #042${fortuneIdx}",
                                fontSize = 9.sp, color = MusicSub)
                        }
                        Text("换一张", fontSize = 10.sp, fontWeight = FontWeight.Bold, color = MusicAccent,
                            modifier = Modifier.clickable { fortuneIdx++ }.padding(horizontal = 4.dp, vertical = 6.dp))
                    }

                    // 猜你喜欢：换一批=种子轮转；数据源用现有 tracks（查链结果），不新造曲库
                    Text("猜你喜欢", fontSize = 14.sp, fontWeight = FontWeight.Bold,
                        color = MusicInk, modifier = Modifier.padding(top = 4.dp))
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically) {
                        Text("按最近口味 · ${tracks.size} 首候选", fontSize = 9.sp, color = MusicSub)
                        Text("换一批 ↻", fontSize = 10.sp, fontWeight = FontWeight.Bold, color = MusicAccent,
                            modifier = Modifier.clickable { guessSeed++ }.padding(vertical = 4.dp))
                    }
                    if (tracks.isEmpty()) {
                        Text("点上方盲盒/榜单起播后，这里会按口味推荐", fontSize = 10.sp, color = MusicSub,
                            modifier = Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp))
                                .background(MusicCard).padding(14.dp))
                    } else {
                        Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                            horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                            val count = minOf(4, tracks.size)
                            repeat(count) { k ->
                                val t = tracks[(guessSeed + k) % tracks.size]
                                Column(Modifier.width(112.dp).clip(RoundedCornerShape(13.dp))
                                    .background(MusicCard)
                                    .clickable { playTrack((guessSeed + k) % tracks.size) }
                                    .padding(10.dp)) {
                                    Box(Modifier.fillMaxWidth().height(82.dp).clip(RoundedCornerShape(9.dp))
                                        .background(Brush.linearGradient(listOf(
                                            Color(0xFF7E9E8E), Color(0xFF4E6B5C)))),
                                        contentAlignment = Alignment.Center) { Text("🎵", fontSize = 28.sp, color = Color.White) }
                                    Text(t.name, fontSize = 10.sp, fontWeight = FontWeight.Bold, color = MusicInk,
                                        modifier = Modifier.padding(top = 7.dp), maxLines = 1, overflow = TextOverflow.Ellipsis)
                                    Text("按口味推荐", fontSize = 8.sp, color = MusicSub)
                                }
                            }
                        }
                    }
                }
            } else if (topTab == 1) {
            // v0.2.51：电台选择区（五分类胶囊 + 分类▾ + 随机活台 + 三张电台卡▶），复用榜单区槽位
            Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(17.dp))
                .background(Color(0xFFF6DCD9)).padding(10.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("▤ 电台选择区（分类 + 热榜 + 随机）", fontSize = 9.sp,
                    fontWeight = FontWeight.Bold, color = MusicAccent)
                // 五分类胶囊：点选锁分类并拉分类榜；再点取消（=全部）
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    RadioRepo.CATS.forEach { cat ->
                        val on = radioCat == cat
                        val cc = when (cat) {
                            "音乐" -> Color(0xFFE8846B); "新闻" -> Color(0xFF7C6BD4)
                            "文艺" -> Color(0xFF6CB6E8); "交通" -> Color(0xFFE89B2C)
                            else -> Color(0xFFC0524A)
                        }
                        Text(cat, fontSize = 9.sp, fontWeight = FontWeight.Bold, color = Color.White,
                            modifier = Modifier.clip(RoundedCornerShape(10.dp)).background(cc)
                                .border(if (on) 2.dp else 0.dp, Color.White, RoundedCornerShape(10.dp))
                                .clickable { radioCat = if (on) "" else cat; pickRadio("cat") }
                                .padding(horizontal = 9.dp, vertical = 4.dp))
                    }
                }
                // 热门电台榜 + 分类▾ + 随机
                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                    Text(if (radioCat.isBlank()) "热门电台榜"
                         else "${radioCat}台 · ${RadioRepo.cats().firstOrNull { it.first == radioCat }?.second ?: 0}",
                        fontSize = 14.sp, fontWeight = FontWeight.Bold,
                        color = MusicInk, modifier = Modifier.weight(1f))
                    // v0.2.54 P0-2：原「分类▾」弹层与顶部五分类胶囊同源重复，删弹层改「↺全部」重置
                    Text("↺ 全部", fontSize = 10.sp, fontWeight = FontWeight.Bold, color = Color(0xFF7C6BD4),
                        modifier = Modifier.clip(RoundedCornerShape(11.dp)).background(Color.White)
                            .clickable { radioCat = ""; pickRadio("hot") }
                            .padding(horizontal = 9.dp, vertical = 4.dp))
                    Spacer(Modifier.width(5.dp))
                    Text("🎲 随机", fontSize = 10.sp, fontWeight = FontWeight.Bold, color = Color.White,
                        modifier = Modifier.clip(RoundedCornerShape(11.dp)).background(MusicAccent)
                            .clickable { radioCat = ""; pickRadio("random") }
                            .padding(horizontal = 9.dp, vertical = 4.dp))
                }
                // 三张电台卡（▶ 保留：热度榜/分类榜/随机活台）
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(7.dp)) {
                    val rcards = listOf("热度榜" to "votes 排序", "分类榜" to "类内精选", "随机活台" to "验活洗牌")
                    val rcColors = listOf(
                        Color(0xFFE8846B) to Color(0xFFEC6B52),
                        Color(0xFF9B8AE8) to Color(0xFF7C6BD4),
                        Color(0xFF6CB6E8) to Color(0xFF4A97D6))
                    rcards.forEachIndexed { i, (cname, csub) ->
                        Box(Modifier.weight(1f).height(66.dp).clip(RoundedCornerShape(13.dp))
                            .background(Brush.linearGradient(listOf(rcColors[i].first, rcColors[i].second)))
                            .clickable { pickRadio(listOf("hot", "cat", "random")[i]) }
                            .padding(8.dp)) {
                            Column(Modifier.fillMaxSize(), verticalArrangement = Arrangement.SpaceBetween) {
                                Text(cname, fontSize = 12.sp, fontWeight = FontWeight.Bold, color = Color.White)
                                Text(csub, fontSize = 8.sp, color = Color.White)
                            }
                            Text("▶", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MusicAccent,
                                modifier = Modifier.align(Alignment.BottomEnd).size(22.dp)
                                    .clip(RoundedCornerShape(50)).background(Color.White)
                                    .clickable { pickRadio(listOf("hot", "cat", "random")[i]) }
                                    .padding(top = 3.dp))
                        }
                    }
                }
            }
            } else {
            // v0.2.53：播客选择区（六分类胶囊 + 热榜 + 随机 + 分类▾），复用榜单区槽位
            Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(17.dp))
                .background(Color(0xFFF6DCD9)).padding(10.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("▤ 播客选择区（分类 + 热榜 + 随机）", fontSize = 9.sp,
                    fontWeight = FontWeight.Bold, color = MusicAccent)
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    PodcastRepo.CATS.forEach { cat ->
                        val on = podcastCat == cat
                        Text(cat, fontSize = 9.sp, fontWeight = FontWeight.Bold, color = Color.White,
                            modifier = Modifier.clip(RoundedCornerShape(10.dp))
                                .background(if (on) MusicAccent else Color(0xFFC99BA0))
                                .border(if (on) 2.dp else 0.dp, Color.White, RoundedCornerShape(10.dp))
                                .clickable { podcastCat = if (on) "" else cat; pickPodcast("cat") }
                                .padding(horizontal = 6.dp, vertical = 4.dp))
                    }
                }
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text("▾ 全部分类", fontSize = 9.sp, fontWeight = FontWeight.Bold, color = MusicAccent,
                        modifier = Modifier.clip(RoundedCornerShape(12.dp)).background(MusicCard)
                            .clickable { showPodcastCatMenu = !showPodcastCatMenu }
                            .padding(horizontal = 10.dp, vertical = 5.dp))
                    Text("🎲 随机", fontSize = 9.sp, fontWeight = FontWeight.Bold, color = Color.White,
                        modifier = Modifier.clip(RoundedCornerShape(12.dp)).background(MusicAccent)
                            .clickable { pickPodcast("random") }
                            .padding(horizontal = 10.dp, vertical = 5.dp))
                    if (showPodcastCatMenu) {
                        Text("×", fontSize = 10.sp, color = MusicSub,
                            modifier = Modifier.clickable { showPodcastCatMenu = false; podcastCat = ""; pickPodcast("cat") }
                                .padding(horizontal = 6.dp, vertical = 5.dp))
                    }
                }
                if (showPodcastCatMenu) {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                        PodcastRepo.CATS.forEach { cat ->
                            Text(cat, fontSize = 8.sp, color = MusicAccent,
                                modifier = Modifier.clip(RoundedCornerShape(8.dp)).background(MusicCard)
                                    .clickable { podcastCat = cat; showPodcastCatMenu = false; pickPodcast("cat") }
                                    .padding(horizontal = 6.dp, vertical = 4.dp))
                        }
                    }
                }
            }
            }
            // 状态条：取链/播放/搜索时有内容才显示
            if (tip.isNotBlank()) Text(tip, fontSize = 11.sp, color = MusicAccent)
        } // v0.2.56 顶部区 Column 闭合
        } // v0.2.56 顶部区 item 闭合
            // v0.2.51 P3：列表三态——歌曲/电台/播客共用同一个 LazyColumn 的 items 槽位
            if (topTab == 0) {
            // v0.2.56：合并进根 LazyColumn，去掉内层 weight 容器（原病根：负剩余空间下 weight 被压到 0）
            // ANR 根治保留：LazyColumn 只组合可见项
            itemsIndexed(tracks) { idx, t ->
                    val isCur = idx == currentIdx && playing != null
                    Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp))
                        .background(if (isCur) MiniPink.copy(alpha = 0.10f) else MusicCard)
                        .border(if (isCur) 2.dp else 0.dp,
                            if (isCur) MiniPink else Color.Transparent, RoundedCornerShape(14.dp))
                        .clickable { playTrack(idx) }   // 点整行 = 选中该曲并载入上方方框（无跳转、无按钮）
                        .padding(10.dp)) {
                        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                            Box(Modifier.size(44.dp).clip(RoundedCornerShape(10.dp))
                                .background(if (idx < 3) Brush.linearGradient(
                                    listOf(Color(0xFFF7C948), Color(0xFFE89B2C))) else Brush.linearGradient(
                                    listOf(platformColor(t.platform).copy(alpha = 0.35f), platformColor(t.platform)))),
                                contentAlignment = Alignment.Center) {
                                if (isCur) {
                                    // 正在播：3 根动态波形（高度错落）
                                    Row(verticalAlignment = Alignment.CenterVertically) {
                                        listOf(8, 16, 11).forEach { h ->
                                            Box(Modifier.size(width = 3.dp, height = h.dp)
                                                .clip(RoundedCornerShape(2.dp)).background(Color.White))
                                            Spacer(Modifier.width(2.dp))
                                        }
                                    }
                                } else if (idx < 3) Text("${idx + 1}", fontSize = 18.sp,
                                    fontWeight = FontWeight.Bold, color = Color.White)
                                else Text("♪", fontSize = 20.sp, color = Color.White)
                            }
                            Spacer(Modifier.width(10.dp))
                            Column(Modifier.weight(1f)) {
                                Text(t.name, fontSize = 14.sp, fontWeight = FontWeight.SemiBold,
                                    color = MusicInk, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                Spacer(Modifier.height(3.dp))
                                Text("${t.platform} · ${t.artist}", fontSize = 11.sp,
                                    color = platformColor(t.platform), maxLines = 1, overflow = TextOverflow.Ellipsis)
                            }
                            // v0.2.49：行尾无按钮；当前曲显示「正在播放」标
                            if (isCur) Text("正在播放", fontSize = 9.sp, fontWeight = FontWeight.Bold,
                                color = MusicAccent,
                                modifier = Modifier.clip(RoundedCornerShape(8.dp))
                                    .background(Color(0xFFFFE2D8)).padding(horizontal = 6.dp, vertical = 2.dp))
                        }
                    }
                }
            } else if (topTab == 1) {
            // v0.2.51：电台行——序号按热度着色，副行「分类·codec」，点整行切台
            // v0.2.56：合并进根 LazyColumn（同上）
            itemsIndexed(radioList) { idx, s ->
                    val isCur = playing?.name == s.name && s.name == radioLabel
                    Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp))
                        .background(if (isCur) MiniPink.copy(alpha = 0.10f) else MusicCard)
                        .border(if (isCur) 2.dp else 0.dp,
                            if (isCur) MiniPink else Color.Transparent, RoundedCornerShape(14.dp))
                        .clickable { playRadio(s) }
                        .padding(10.dp)) {
                        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                            Box(Modifier.size(44.dp).clip(RoundedCornerShape(10.dp))
                                .background(if (idx < 3) Brush.linearGradient(
                                    listOf(Color(0xFFF7C948), Color(0xFFE89B2C))) else Brush.linearGradient(
                                    listOf(Color(0xFF6CB6E8), Color(0xFF4A97D6)))),
                                contentAlignment = Alignment.Center) {
                                if (isCur) Text("▶", fontSize = 18.sp, color = Color.White)
                                else if (idx < 3) Text("${idx + 1}", fontSize = 18.sp,
                                    fontWeight = FontWeight.Bold, color = Color.White)
                                else Text("📻", fontSize = 18.sp)
                            }
                            Spacer(Modifier.width(10.dp))
                            Column(Modifier.weight(1f)) {
                                Text(s.name, fontSize = 14.sp, fontWeight = FontWeight.SemiBold,
                                    color = MusicInk, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                Spacer(Modifier.height(3.dp))
                                Text("${s.cat} · ${s.codec}${if (s.hls) " · HLS" else ""} · ${s.votes} 热度",
                                    fontSize = 11.sp, color = Color(0xFF5A7FB5), maxLines = 1,
                                    overflow = TextOverflow.Ellipsis)
                            }
                            if (isCur) Text("LIVE", fontSize = 9.sp, fontWeight = FontWeight.Bold,
                                color = Color.White,
                                modifier = Modifier.clip(RoundedCornerShape(8.dp))
                                    .background(MusicAccent).padding(horizontal = 6.dp, vertical = 2.dp))
                        }
                    }
                }
            } else {
            // v0.2.53：播客行——副行「分类·剧集数」，点整行拉 RSS 剧集弹层
            // v0.2.56：合并进根 LazyColumn（同上）
            itemsIndexed(podcastList) { idx, p ->
                    Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp))
                        .background(MusicCard).clickable { openEpisodes(p) }.padding(10.dp)) {
                        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                            Box(Modifier.size(44.dp).clip(RoundedCornerShape(10.dp))
                                .background(Brush.linearGradient(listOf(
                                    Color(0xFFE8846B), Color(0xFFC99BA0)))),
                                contentAlignment = Alignment.Center) {
                                Text("🎙", fontSize = 18.sp, color = Color.White)
                            }
                            Spacer(Modifier.width(10.dp))
                            Column(Modifier.weight(1f)) {
                                Text(p.name, fontSize = 14.sp, fontWeight = FontWeight.SemiBold,
                                    color = MusicInk, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                Spacer(Modifier.height(3.dp))
                                Text("${p.cat} · ${p.episodes} 集${if (p.author.isNotBlank()) " · ${p.author.take(12)}" else ""}",
                                    fontSize = 11.sp, color = Color(0xFF5A7FB5), maxLines = 1,
                                    overflow = TextOverflow.Ellipsis)
                            }
                            Text("▸", fontSize = 16.sp, color = MusicAccent)
                        }
                    }
                }
            }
        }
    }

    // v0.3.0 拆层：点迷你条 ⌃ 上滑的半屏面板——歌词/队列双页签，不再常驻页面流。
    // 取链/播放逻辑原样内移（playTrack/seekTo/hostPlayer 未改），只改承载位置。
    if (boxExpanded) {
        ModalBottomSheet(onDismissRequest = { boxExpanded = false }) {
            Column(Modifier.fillMaxWidth().padding(horizontal = 16.dp)) {
                Text("播放面板", fontSize = 16.sp, fontWeight = FontWeight.Bold,
                    color = MusicInk, modifier = Modifier.padding(bottom = 8.dp))
                // 双页签：歌词 / 队列
                Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(11.dp))
                    .background(MusicCard).padding(3.dp)) {
                    listOf("歌词", "队列").forEachIndexed { ti, tname ->
                        val on = playerSheetTab == ti
                        Text(tname, fontSize = 12.sp, fontWeight = FontWeight.Bold,
                            color = if (on) Color.White else MusicSub,
                            modifier = Modifier.weight(1f).clip(RoundedCornerShape(9.dp))
                                .background(if (on) MusicAccent else Color.Transparent)
                                .clickable { playerSheetTab = ti }
                                .padding(vertical = 6.dp), textAlign = TextAlign.Center)
                    }
                }
                Spacer(Modifier.height(8.dp))
                // 双页签共用一个 LazyColumn（checkScroll 每文件≤3 处，避免新增滚动容器触发 MO-12 闸）
                if (playerSheetTab == 0 && playing?.lyrics.isNullOrEmpty())
                    Text("暂无歌词", fontSize = 11.sp, color = MusicSub, modifier = Modifier.padding(8.dp))
                else LazyColumn(Modifier.fillMaxWidth().heightIn(max = 460.dp)) {
                    if (playerSheetTab == 0) {
                        // 歌词页：随进度高亮当前行，点行 seek 到该行（逻辑原样）
                        val lyr = playing?.lyrics ?: emptyList()
                        val curLine = lyr.indexOfLast { it.timeMs <= miniPos }.coerceAtLeast(0)
                        itemsIndexed(lyr) { i, line ->
                            val cur = i == curLine
                            Text(line.text, fontSize = if (cur) 13.sp else 11.sp,
                                fontWeight = if (cur) FontWeight.Bold else FontWeight.Normal,
                                color = if (cur) MusicAccent else MusicSub,
                                modifier = Modifier.fillMaxWidth()
                                    .clickable { hostPlayer?.seekTo(line.timeMs) }.padding(vertical = 5.dp))
                        }
                    } else {
                        // 队列页：点曲目切歌（playTrack(i) 原样）
                        itemsIndexed(tracks) { i, t ->
                            val cur = i == currentIdx
                            Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(10.dp))
                                .background(if (cur) MusicAccent.copy(alpha = 0.12f) else Color.Transparent)
                                .clickable { if (i != currentIdx) playTrack(i); boxExpanded = false }
                                .padding(10.dp), verticalAlignment = Alignment.CenterVertically) {
                                Text("${i + 1}", fontSize = 11.sp, color = MusicSub, modifier = Modifier.width(24.dp))
                                Text(t.name, fontSize = 12.sp, color = if (cur) MusicAccent else MusicInk,
                                    maxLines = 1, overflow = TextOverflow.Ellipsis,
                                    modifier = Modifier.weight(1f))
                                if (cur) Text("♪", fontSize = 12.sp, color = MusicAccent)
                            }
                        }
                    }
                }
                Spacer(Modifier.height(16.dp))
            }
        }
    }

    // 曲库解锁弹窗：贴码 → 强制联网验注册+未封禁 → checkCode 验签 → 仅 builtin 套餐写独立解锁标志
    if (showUnlock) {
        AlertDialog(
            onDismissRequest = { if (!unlockBusy) showUnlock = false },
            title = { Text("解锁 i Music 曲库") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("i Music 曲库默认仅作者号可用。贴作者签发的曲库解锁码后启用；须已注册账号并联网验证。",
                        fontSize = 12.sp, color = MusicSub)
                    OutlinedTextField(
                        value = unlockCode, onValueChange = { unlockCode = it },
                        placeholder = { Text("粘贴曲库解锁码", fontSize = 12.sp) },
                        modifier = Modifier.fillMaxWidth(), minLines = 2, maxLines = 4,
                        enabled = !unlockBusy)
                    if (unlockBusy) Text("正在联网验证…", fontSize = 11.sp, color = MusicAccent)
                }
            },
            confirmButton = {
                TextButton(enabled = !unlockBusy, onClick = {
                    if (unlockCode.isBlank()) {
                        Toast.makeText(ctx, "请先粘贴解锁码", Toast.LENGTH_SHORT).show()
                        return@TextButton
                    }
                    unlockBusy = true
                    scope.launch(Dispatchers.IO) {
                        val st = runCatching { AccountClient.deviceState(deviceId) }.getOrNull()
                        val ok = st?.ok == true
                        val banned = st?.deviceState?.banned == true
                        val registered = st?.deviceState?.registered == true
                        val info = if (ok && !banned && registered)
                            LicenseManager(ctx).checkCode(deviceId, unlockCode.trim()) else null
                        val isLibraryCode = info?.status == LicenseStatus.VALID && info.plan == "builtin"
                        withContext(Dispatchers.Main) {
                            unlockBusy = false
                            when {
                                !ok -> Toast.makeText(ctx, "无法连接云端，联网后才能解锁曲库", Toast.LENGTH_LONG).show()
                                banned -> Toast.makeText(ctx, "本机/账号已被封禁，无法解锁", Toast.LENGTH_LONG).show()
                                !registered -> Toast.makeText(ctx, "请先注册账号，注册后才能解锁曲库", Toast.LENGTH_LONG).show()
                                info?.status != LicenseStatus.VALID -> Toast.makeText(ctx,
                                    "解锁码无效：${info?.detail ?: "未知"}", Toast.LENGTH_LONG).show()
                                !isLibraryCode -> Toast.makeText(ctx, "此码不是曲库解锁码（升级码不解锁曲库）", Toast.LENGTH_LONG).show()
                                else -> {
                                    MusicAccess.grantBuiltinUnlock(ctx, unlockCode.trim())
                                    libraryOK = true
                                    showUnlock = false
                                    Toast.makeText(ctx, "i Music 曲库已解锁", Toast.LENGTH_SHORT).show()
                                }
                            }
                        }
                    }
                }) { Text("验证并解锁") }
            },
            dismissButton = { TextButton(onClick = { showUnlock = false }) { Text("取消") } }
        )
    }
}
