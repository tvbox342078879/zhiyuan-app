package com.netdisk.app.ui

import android.content.Context
import android.media.AudioManager
import android.net.Uri
import android.view.ViewGroup
import com.netdisk.app.control.DiagLog
import com.netdisk.app.control.EventLog
import androidx.activity.ComponentActivity
import coil.compose.AsyncImage
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.blur
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import androidx.media3.common.AudioAttributes
import androidx.media3.common.C
import androidx.media3.common.MediaItem
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player
import androidx.media3.datasource.DefaultDataSource
import androidx.media3.datasource.DefaultHttpDataSource
import androidx.media3.exoplayer.DefaultLoadControl
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.source.DefaultMediaSourceFactory
import androidx.media3.ui.AspectRatioFrameLayout
import androidx.media3.ui.PlayerView
import com.netdisk.app.control.MediaCache
import com.netdisk.app.control.ResumeStore
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import java.io.File

/**
 * 播放模块（从干净基线重建，不复用旧的 VideoPlayer / PlayerIcon / InAppViewer 播放分支）。
 * 引擎构造冻结为 buildPlayer()，参数定版后不再随 UI 改动（本轮页面改造一行未动它）。
 * controller 照搬 OK 三区结构并按真机反馈升级：顶部信息层、中央键按需显隐、
 * 底部缓冲态进度；黑屏给 Loading + 12s 超时诊断，不再是纯黑 + 常驻大箭头。
 */
private val PLAYER_BG = Color(0xFF141416)
private val PLAYER_SCRIM = Color.Black.copy(alpha = 0.55f)
private val PLAYER_ACCENT = Color(0xFF9B8AE8)
// 音乐态米黄粉色板（用户 2026-12-05 选定）：米黄底 + 米粉强调 + 深褐文字
private val MusicPlayerCream = Color(0xFFFDF3E4)
private val MusicPlayerPink = Color(0xFFE8919F)
private val MusicPlayerPinkDeep = Color(0xFFD9768C)
private val MusicPlayerInk = Color(0xFF6E4B44)
private val MusicPlayerSub = Color(0xFFA8867A)
private val PUA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
private const val PREFERER = "https://pan.quark.cn/"

/** 播放入参：由 MainActivity 取链后填入。 */
data class PlayItem(
    val name: String,
    val streamUrl: String = "",
    val ua: String = "",
    val ref: String = "",
    val cookie: String = "",
    val localPath: String = "",
    val prefetchLocalPath: String = "",
    // 音乐态：纯音频无视频画面，PlayerView 只剩黑底 → 用封面+歌名填满，避免"黑屏错觉"。
    // 默认空/false，网盘视频路径不受影响。
    val coverUrl: String = "",
    val isAudio: Boolean = false,
    val artist: String = "",
    val lyrics: List<com.netdisk.app.control.LyricLine> = emptyList(),
)

/** 冻结的引擎构造：能播基线参数定版——DefaultHttpDataSource 带 header 直连 + 大缓冲 + 重定向跟随。
 *  分片代理（RangeProxy）真机黑屏已证伪，不进链路。此函数一旦定版不再改，UI 变化不动它。
 *  internal：音乐页迷你播放条需要复用同一引擎（宿主上移），网盘路径不变。 */
internal fun buildPlayer(ctx: Context, item: PlayItem, onError: (String) -> Unit): ExoPlayer {
    // 只附非空 header：空 Cookie 会被部分 CDN 当成无效鉴权直接拒（412/403），导致黑屏起播失败
    val headers = mutableMapOf<String, String>()
    if (item.ref.isNotBlank()) headers["Referer"] = item.ref else headers["Referer"] = PREFERER
    if (item.cookie.isNotBlank()) headers["Cookie"] = item.cookie
    val http = DefaultHttpDataSource.Factory()
        .setUserAgent(item.ua.ifBlank { PUA })
        .setDefaultRequestProperties(headers)
        .setAllowCrossProtocolRedirects(true)
    val dsFactory = DefaultDataSource.Factory(ctx, http)
    // B3 磁盘缓存：缓存优先、未命中回落原上游（header 逻辑不变）；上限 500MB/LRU 由 MediaCache 统一管
    val cachedFactory = MediaCache.wrap(ctx, dsFactory)
    val loadControl = DefaultLoadControl.Builder()
        .setBufferDurationsMs(20_000, 60_000, 2_000, 5_000)
        .setPrioritizeTimeOverSizeThresholds(true)
        .build()
    val mediaItem = if (item.streamUrl.isNotBlank()) MediaItem.fromUri(item.streamUrl)
                    else MediaItem.fromUri(Uri.fromFile(File(item.localPath)))
    // B1 音频焦点：USAGE_MEDIA/CONTENT_TYPE_MUSIC + handleAudioFocus=true（来电/他App起播自动暂停，结束恢复）
    val audioAttrs = AudioAttributes.Builder()
        .setUsage(C.USAGE_MEDIA)
        .setContentType(C.AUDIO_CONTENT_TYPE_MUSIC)
        .build()
    return ExoPlayer.Builder(ctx)
        .setMediaSourceFactory(DefaultMediaSourceFactory(cachedFactory))
        .setLoadControl(loadControl)
        .setAudioAttributes(audioAttrs, true)
        .build()
        .apply {
            // INSTR-122 B2：从构建（≈点播放）到首次 READY 的实测毫秒；实例级只记一次，seek/循环不重复刷。
            val readyT0 = System.currentTimeMillis()
            var readyLogged = false
            addListener(object : Player.Listener {
                override fun onPlaybackStateChanged(playbackState: Int) {
                    if (playbackState == Player.STATE_READY && !readyLogged) {
                        readyLogged = true
                        val dur = (System.currentTimeMillis() - readyT0).coerceAtLeast(0)
                        runCatching {
                            EventLog.emit(module = "music", page = "", action = "play_ready",
                                target = item.name, result = "PASS", durMs = dur, ctx = ctx)
                        }
                    }
                }
                override fun onPlayerError(error: PlaybackException) {
                    // INSTR-076 埋点①：PLAY_ERR 落 DiagLog（B12 取证）。
                    // 键名用 ec/nm/host，避开 DiagLog.mask 的 "code=" 脱敏正则；
                    // host 只取域名（不含 query/路径参数），用于区分 DNS/403/断流。
                    val host = try { java.net.URI(item.streamUrl).host ?: "-" } catch (_: Throwable) { "-" }
                    DiagLog.log(ctx, DiagLog.Level.E, "i Music",
                        "PLAY_ERR ec=${error.errorCode} nm=${error.errorCodeName} pos=${currentPosition} host=$host")
                    onError("播放失败：${error.errorCodeName} ${error.message ?: ""}")
                }
            })
            setMediaItem(mediaItem)
            prepare()
            playWhenReady = true
        }
}

/** 读 side-car 状态：预取完成才切本地，避免半截文件喂播放器黑屏。 */
private fun prefetchDone(path: String): Boolean = try {
    val st = File(path + ".state").readText().trim().split("|")
    st.size >= 3 && st[0] == "DONE" && File(path).let { it.exists() && it.length() > 0 }
} catch (_: Exception) { false }

private fun fmtT(ms: Long): String {
    val s = (ms / 1000).coerceAtLeast(0)
    return "%02d:%02d".format(s / 60, s % 60)
}

private fun findAct(ctx: Context): ComponentActivity? {
    var c = ctx
    while (c is android.content.ContextWrapper) {
        if (c is ComponentActivity) return c
        c = c.baseContext ?: break
    }
    return null
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PlayerScreen(item: PlayItem, onClose: () -> Unit,
                 onPrev: (() -> Unit)? = null, onNext: (() -> Unit)? = null,
                 posLabel: String = "",
                 sharedPlayer: ExoPlayer? = null,
                 // v0.2.48 真队列：传入曲目名列表 + 当前索引 + 点选切歌回调（☰ 从假 hint 改真面板）
                 queue: List<String> = emptyList(), queueIdx: Int = -1,
                 onQueueSelect: ((Int) -> Unit)? = null) {
    val ctx = LocalContext.current
    // 播放页是独立 Dialog，全局方向盘浮层会被 Dialog window 盖住，故切集放在本页顶部栏（真机可见）
    val view = LocalView.current
    val audioManager = remember { ctx.getSystemService(Context.AUDIO_SERVICE) as AudioManager }
    val maxVol = remember { audioManager.getStreamMaxVolume(AudioManager.STREAM_MUSIC) }
    var vol by remember { mutableIntStateOf(audioManager.getStreamVolume(AudioManager.STREAM_MUSIC)) }

    var immersive by remember { mutableStateOf(false) }
    var showSettings by remember { mutableStateOf(false) }
    var showInfo by remember { mutableStateOf(false) }
    var showMenu by remember { mutableStateOf(false) }     // v0.2.48 ··· 真菜单（信息/有效线路说明）
    var showQueue by remember { mutableStateOf(false) }    // v0.2.48 ☰ 真队列面板
    var locked by remember { mutableStateOf(false) }
    var controls by remember { mutableStateOf(true) }     // 点画面显隐；默认显示，起播后自动收起
    var playErr by remember { mutableStateOf("") }
    var hint by remember { mutableStateOf("") }
    var sourceLocal by remember { mutableStateOf(item.streamUrl.isBlank()) }
    var speed by remember { mutableFloatStateOf(1f) }
    var resizeMode by remember { mutableIntStateOf(AspectRatioFrameLayout.RESIZE_MODE_FIT) }
    var playerView by remember { mutableStateOf<PlayerView?>(null) }
    var pos by remember { mutableLongStateOf(0L) }
    var dur by remember { mutableLongStateOf(0L) }
    var buffering by remember { mutableStateOf(true) }
    var showRemaining by remember { mutableStateOf(false) }
    var stalled by remember { mutableStateOf(false) }     // 12s 仍无时长 → 提示取流异常
    // 音乐态功能状态
    var repeatMode by remember { mutableIntStateOf(1) }    // 0=关 1=列表循环 2=单曲循环

    fun applyImmersive(on: Boolean) {
        val window = findAct(ctx)?.window ?: return
        WindowCompat.setDecorFitsSystemWindows(window, !on)
        WindowCompat.getInsetsController(window, view)?.apply {
            if (on) {
                hide(WindowInsetsCompat.Type.systemBars())
                systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
            } else show(WindowInsetsCompat.Type.systemBars())
        }
    }
    DisposableEffect(Unit) { onDispose { applyImmersive(false) } }

    // 引擎只构造一次：item 不变则不重建，UI 状态变化不影响它。
    // sharedPlayer 非空 = 音乐页宿主持有的引擎（迷你条与播放页共用），不释放、自动续播由宿主管。
    val player = sharedPlayer ?: remember(item) { buildPlayer(ctx, item) { playErr = it } }
    if (sharedPlayer == null) {
        DisposableEffect(player) { onDispose { player.release() } }
    }

    // 走时 + 状态：dur 出来后自动收起中央键；预取完成切本地（保留进度）；起播 12s 无时长给诊断。
    LaunchedEffect(player) {
        val t0 = System.currentTimeMillis()
        var switched = false
        var endedHandled = false
        // B5 断点续听：起播时若上次曲目与本曲同名且留有进度，提示并 seekTo（进程被杀后 SP 仍在 → 判据 c）
        if (item.isAudio && item.name.isNotBlank()) {
            ResumeStore.load(ctx)?.let { rs ->
                if (rs.name == item.name && rs.positionMs > 3_000L) {
                    player.seekTo(rs.positionMs)
                    hint = "继续上次 ${fmtT(rs.positionMs)}"
                }
            }
        }
        while (isActive) {
            pos = player.currentPosition
            // B5 每轮保存进度（400ms 一次；误差 < 3s 判据 b）
            if (item.isAudio && item.name.isNotBlank() && player.currentPosition > 0L) {
                ResumeStore.save(ctx, item.name, item.artist, player.currentPosition)
            }
            dur = when {
                player.duration != C.TIME_UNSET -> player.duration
                player.contentDuration != C.TIME_UNSET -> player.contentDuration
                else -> 0L
            }
            buffering = player.playbackState == Player.STATE_BUFFERING
            // 音乐态：播完按循环模式处理（单曲循环重播 / 否则自动下一首）。
            // sharedPlayer 时宿主（迷你条态）负责自动续播，这里不抢，避免双触发。
            if (item.isAudio && sharedPlayer == null &&
                player.playbackState == Player.STATE_ENDED && dur > 0L) {
                if (!endedHandled) {
                    endedHandled = true
                    if (repeatMode == 2) { player.seekTo(0); player.playWhenReady = true }
                    else onNext?.invoke()
                }
            } else if (player.playbackState != Player.STATE_ENDED) endedHandled = false
            // 音乐是纯音频无画面：起播后保留控制条常驻（封面+歌名才是主要视觉），不能像视频那样收起
            if (dur > 0L) { stalled = false; if (!item.isAudio) controls = false }
            else if (playErr.isBlank() && System.currentTimeMillis() - t0 > 12_000L) stalled = true
            if (!switched && item.streamUrl.isNotBlank() && item.prefetchLocalPath.isNotBlank()
                && prefetchDone(item.prefetchLocalPath)) {
                val keep = player.currentPosition
                player.setMediaItem(MediaItem.fromUri(Uri.fromFile(File(item.prefetchLocalPath))))
                player.prepare()
                player.seekTo(keep.coerceAtMost(player.duration.takeIf { it > 0 } ?: keep))
                player.playWhenReady = true
                switched = true; sourceLocal = true; hint = "已切本地流畅播放"
            }
            delay(400)
        }
    }
    LaunchedEffect(hint) { if (hint.isNotBlank()) { delay(1500); hint = "" } }

    fun togglePlay() { player.playWhenReady = !player.playWhenReady; controls = true }
    fun seekBy(sec: Long) {
        val target = (player.currentPosition + sec * 1000).coerceIn(0L,
            player.duration.takeIf { it > 0 } ?: Long.MAX_VALUE)
        player.seekTo(target)
        hint = "${if (sec > 0) "快进 +" else "快退 "}${sec}s"
        controls = true
    }
    fun setVolume(delta: Int) {
        val nv = (vol + delta).coerceIn(0, maxVol)
        if (nv != vol) { vol = nv; audioManager.setStreamVolume(AudioManager.STREAM_MUSIC, nv, 0) }
        hint = "音量 $vol/$maxVol"
        controls = true
    }

    Dialog(
        onDismissRequest = onClose,
        properties = DialogProperties(usePlatformDefaultWidth = false)
    ) {
        Surface(Modifier.fillMaxSize(), color = if (item.isAudio) MusicPlayerCream else PLAYER_BG) {
            Box(Modifier.fillMaxSize()) {
                // 画面层：PlayerView 只渲染画面，controller 全由本 Composable 自绘。
                AndroidView(
                    modifier = Modifier.fillMaxSize(),
                    factory = { c ->
                        // 根治 Dialog 内视频黑屏：PlayerView 默认 SurfaceView 是独立窗口层，被 Dialog 背景盖住 →
                        // 有声音无画面。Media3 1.4.1 无公开 setSurfaceType，改为 inflate 带 app:surface_type="texture_view"
                        // 的 layout（TextureView 在 View 树内渲染，无 z-order 问题）。音乐/网盘视频共用本页，一次修好。
                        val pv = android.view.LayoutInflater.from(c)
                            .inflate(com.netdisk.app.R.layout.player_view_texture, null) as PlayerView
                        pv.apply {
                            this.player = player
                            useController = false
                            resizeMode = AspectRatioFrameLayout.RESIZE_MODE_FIT
                            setBackgroundColor(android.graphics.Color.TRANSPARENT)
                            layoutParams = ViewGroup.LayoutParams(
                                ViewGroup.LayoutParams.MATCH_PARENT,
                                ViewGroup.LayoutParams.MATCH_PARENT)
                        }.also { playerView = it }
                    }
                )

                // ── 音乐态独立播放器（米黄粉配色 + 标准音乐播放器功能）──
                // 仅 isAudio 时渲染；网盘视频路径不进这里，画面照旧。
                if (item.isAudio) {
                    val hasRealCover = item.coverUrl.startsWith("http://") || item.coverUrl.startsWith("https://")
                    val spin = rememberInfiniteTransition(label = "discSpin")
                    val discAngle by spin.animateFloat(
                        initialValue = 0f, targetValue = 360f,
                        animationSpec = infiniteRepeatable(
                            animation = tween(9000, easing = LinearEasing),
                            repeatMode = RepeatMode.Restart), label = "discAngle")
                    // 当前歌词行：按播放进度找最后一条 timeMs<=pos 的行
                    val curLyric = item.lyrics.indexOfLast { it.timeMs <= pos }.coerceAtLeast(0)
                    // 横竖屏自适应：抽出共享子组件（捕获本作用域状态），竖屏 Column / 横屏 Row 两个分支复用
                    val isLandscape = LocalConfiguration.current.screenWidthDp >
                        LocalConfiguration.current.screenHeightDp
                    val audioTopBar: @Composable () -> Unit = {
                        Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 10.dp),
                            verticalAlignment = Alignment.CenterVertically) {
                            Text("‹", color = MusicPlayerInk, fontSize = 28.sp,
                                modifier = Modifier.clickable { onClose() })
                            Column(Modifier.weight(1f), horizontalAlignment = Alignment.CenterHorizontally) {
                                Text(item.name, color = MusicPlayerInk, fontSize = 15.sp,
                                    fontWeight = FontWeight.Bold, maxLines = 1,
                                    overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis)
                                Text(if (buffering) "缓冲中" else "播放中", color = MusicPlayerPinkDeep,
                                    fontSize = 10.sp)
                            }
                            Text("···", color = MusicPlayerInk, fontSize = 22.sp,
                                modifier = Modifier.clickable { showMenu = true })
                        }
                    }
                    val audioDisc: @Composable (Dp) -> Unit = { disc ->
                        Box(Modifier.size(disc).rotate(discAngle), contentAlignment = Alignment.Center) {
                            Canvas(Modifier.size(disc)) {
                                val r = size.minDimension / 2f
                                drawCircle(Color(0xFFF0DFC4), radius = r)
                                for (f in listOf(0.92f, 0.82f, 0.72f, 0.62f)) {
                                    drawCircle(Color(0xFFD9C1A0), radius = r * f,
                                        style = androidx.compose.ui.graphics.drawscope.Stroke(1.dp.toPx()))
                                }
                            }
                            if (hasRealCover) {
                                AsyncImage(model = item.coverUrl, contentDescription = item.name,
                                    modifier = Modifier.size(disc * 0.44f).clip(RoundedCornerShape(disc / 2)))
                            } else {
                                Box(Modifier.size(disc * 0.44f).clip(RoundedCornerShape(disc / 2))
                                    .background(Brush.linearGradient(listOf(
                                        Color(0xFFF6B8C4), MusicPlayerPink))),
                                    contentAlignment = Alignment.Center) {
                                    Text("♪", color = Color.White, fontSize = 46.sp)
                                }
                            }
                        }
                    }
                    val audioLyrics: @Composable (Modifier) -> Unit = { mod ->
                        Column(mod.padding(horizontal = 28.dp),
                            horizontalAlignment = Alignment.CenterHorizontally,
                            verticalArrangement = Arrangement.Center) {
                            if (item.lyrics.isEmpty()) {
                                Text("♪ 暂无歌词 ♪", color = MusicPlayerSub, fontSize = 13.sp)
                            } else {
                                val from = (curLyric - 2).coerceAtLeast(0)
                                val to = (curLyric + 2).coerceAtMost(item.lyrics.size - 1)
                                for (i in from..to) {
                                    val ln = item.lyrics[i]
                                    Text(ln.text,
                                        color = when {
                                            i == curLyric -> MusicPlayerPinkDeep
                                            kotlin.math.abs(i - curLyric) == 1 -> MusicPlayerSub
                                            else -> MusicPlayerSub.copy(alpha = 0.45f)
                                        },
                                        fontSize = if (i == curLyric) 16.sp else 12.sp,
                                        fontWeight = if (i == curLyric) FontWeight.Bold else FontWeight.Normal,
                                        maxLines = 1, overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis,
                                        modifier = Modifier.padding(vertical = 5.dp)
                                            .clickable { player.seekTo(ln.timeMs); controls = true })
                                }
                            }
                        }
                    }
                    val audioSlider: @Composable () -> Unit = {
                        Row(Modifier.fillMaxWidth().padding(horizontal = 22.dp),
                            verticalAlignment = Alignment.CenterVertically) {
                            Text(fmtT(pos), color = MusicPlayerSub, fontSize = 10.sp)
                            Slider(
                                value = if (dur > 0) (pos.coerceAtMost(dur).toFloat() / dur) else 0f,
                                onValueChange = { f -> player.seekTo((f * dur).toLong()); controls = true },
                                modifier = Modifier.weight(1f).height(32.dp),
                                colors = SliderDefaults.colors(
                                    thumbColor = MusicPlayerPink, activeTrackColor = MusicPlayerPink,
                                    inactiveTrackColor = MusicPlayerPink.copy(alpha = 0.25f)))
                            Text(fmtT(dur), color = MusicPlayerSub, fontSize = 10.sp)
                        }
                    }
                    val audioControls: @Composable () -> Unit = {
                        Row(Modifier.fillMaxWidth().padding(horizontal = 28.dp, vertical = 8.dp),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically) {
                            Text(when (repeatMode) { 0 -> "↻" 1 -> "🔁" else -> "1" },
                                color = MusicPlayerPinkDeep, fontSize = 20.sp,
                                modifier = Modifier.clickable {
                                    repeatMode = (repeatMode + 1) % 3
                                    hint = when (repeatMode) { 0 -> "循环关闭" 1 -> "列表循环" else -> "单曲循环" }
                                })
                            Text("⏮", color = MusicPlayerInk, fontSize = 30.sp,
                                modifier = Modifier.clickable { onPrev?.invoke() ?: run { hint = "已是第一首" } })
                            Box(Modifier.size(60.dp).clip(RoundedCornerShape(30.dp))
                                .background(Brush.linearGradient(listOf(
                                    Color(0xFFF6B8C4), MusicPlayerPink)))
                                .clickable { togglePlay() }, contentAlignment = Alignment.Center) {
                                Text(if (player.playWhenReady) "❚❚" else "▶",
                                    color = Color.White, fontSize = 22.sp)
                            }
                            Text("⏭", color = MusicPlayerInk, fontSize = 30.sp,
                                modifier = Modifier.clickable { onNext?.invoke() ?: run { hint = "已是最后一首" } })
                            Text("☰", color = MusicPlayerPinkDeep, fontSize = 22.sp,
                                modifier = Modifier.clickable { showQueue = true })
                        }
                    }
                    if (isLandscape) {
                        // 横屏：左封面右歌词键区（效果图③）
                        Row(Modifier.fillMaxSize().background(
                            Brush.verticalGradient(listOf(
                                Color(0xFFFDF3E4), Color(0xFFFBE9D4), Color(0xFFF3DCC4)))),
                            verticalAlignment = Alignment.CenterVertically) {
                            Column(Modifier.weight(0.42f).fillMaxHeight(),
                                horizontalAlignment = Alignment.CenterHorizontally,
                                verticalArrangement = Arrangement.Center) {
                                audioTopBar()
                                Spacer(Modifier.height(4.dp))
                                audioDisc(150.dp)
                            }
                            Column(Modifier.weight(0.58f).fillMaxHeight().padding(end = 12.dp)) {
                                Spacer(Modifier.height(34.dp))
                                Box(Modifier.weight(1f)) {
                                    audioLyrics(Modifier.fillMaxSize())
                                }
                                audioSlider()
                                audioControls()
                                Spacer(Modifier.height(6.dp))
                            }
                        }
                    } else {
                        Column(
                            Modifier.fillMaxSize().background(
                                Brush.verticalGradient(listOf(
                                    Color(0xFFFDF3E4), Color(0xFFFBE9D4), Color(0xFFF3DCC4)))),
                            horizontalAlignment = Alignment.CenterHorizontally
                        ) {
                            audioTopBar()
                            // 黑胶唱片盘（米色盘面 + 米粉标签），旋转
                            Box(Modifier.padding(top = 8.dp), contentAlignment = Alignment.Center) {
                                audioDisc(210.dp)
                            }
                            Spacer(Modifier.height(10.dp))
                            // 歌词区：当前行高亮 + 上下行淡出，随进度滚动
                            audioLyrics(Modifier.fillMaxWidth().weight(1f))
                            // 进度条：歌词与按键之间，可拖动（避开系统手势区，不贴底）
                            audioSlider()
                            // 控制键：循环 / 上一曲 / 播放 / 下一曲 / 队列（v0.2.48 底部功能条已删，对齐参考图）
                            audioControls()
                            Spacer(Modifier.height(8.dp))
                        }
                    }
                    // hint 浮层（切模式/收藏提示）
                    if (hint.isNotBlank()) {
                        Box(Modifier.align(Alignment.BottomCenter).padding(bottom = 90.dp)
                            .clip(RoundedCornerShape(20.dp)).background(MusicPlayerInk.copy(alpha = 0.85f))
                            .padding(horizontal = 16.dp, vertical = 8.dp)) {
                            Text(hint, color = Color.White, fontSize = 12.sp)
                        }
                    }
                }

                // 手势层：竖调音量/横快进快退；点一下显隐控制层（锁屏时失效）。底部 68dp 让给 controller。
                // 音乐态有独立交互（进度条/歌词点按），不叠这层手势，避免抢触摸。
                if (!item.isAudio) Box(Modifier.matchParentSize().padding(bottom = 68.dp)
                    .pointerInput(player) {
                        var accX = 0f; var accY = 0f
                        detectDragGestures(
                            onDragStart = { accX = 0f; accY = 0f },
                            onDragEnd = { accX = 0f; accY = 0f },
                            onDragCancel = { accX = 0f; accY = 0f },
                            onDrag = { change, amount ->
                                change.consume()
                                if (kotlin.math.abs(amount.y) >= kotlin.math.abs(amount.x)) {
                                    accY += amount.y
                                    while (accY <= -24f) { setVolume(+1); accY += 24f }
                                    while (accY >= 24f) { setVolume(-1); accY -= 24f }
                                } else {
                                    accX += amount.x
                                    while (accX >= 60f) { seekBy(+5); accX -= 60f }
                                    while (accX <= -60f) { seekBy(-5); accX += 60f }
                                }
                            }
                        )
                    }
                    .clickable { if (!locked) controls = !controls })

                // ── 黑屏诊断：Loading 转圈 + 12s 超时提示（音乐态有自己的"缓冲中"文案，不叠这层）──
                if (dur == 0L && playErr.isBlank() && !immersive && !item.isAudio) {
                    Column(
                        Modifier.align(Alignment.Center),
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(14.dp)
                    ) {
                        CircularProgressIndicator(color = PLAYER_ACCENT, strokeWidth = 3.dp)
                        Text(if (stalled) "取流超时：链接可能过期或不可达"
                             else if (item.isAudio) "音乐加载中…" else "正在连接网盘并起播…",
                            color = Color.White.copy(alpha = 0.85f), fontSize = 13.sp)
                        if (stalled) {
                            Text("后台同步下载中，完成后会自动切本地播放",
                                color = Color.White.copy(alpha = 0.6f), fontSize = 12.sp)
                            PlayerGlassBtn("重试", {
                                stalled = false
                                player.seekTo(0); player.prepare(); player.playWhenReady = true
                            })
                        }
                    }
                }

                // ── 顶部栏（信息层）：返回 / 标题+状态 / 投屏 / 信息 / 锁屏 / 设置 / 全屏 / 关闭 ──
                if (!immersive && !locked && controls && !item.isAudio) {
                    Column(
                        Modifier.fillMaxWidth().align(Alignment.TopCenter)
                            .background(PLAYER_SCRIM).padding(horizontal = 12.dp, vertical = 8.dp)
                    ) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            PlayerIcon("back", Color.White, 20.dp, Modifier.clickable { onClose() })
                            Spacer(Modifier.width(10.dp))
                            Column(Modifier.weight(1f)) {
                                Text(item.name, color = Color.White, maxLines = 1,
                                    overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis,
                                    style = MaterialTheme.typography.titleSmall)
                                Text(
                                    when {
                                        sourceLocal -> "本地 · 流畅"
                                        buffering -> "缓冲中"
                                        else -> "播放中"
                                    },
                                    color = Color.White.copy(alpha = 0.6f), fontSize = 11.sp,
                                    maxLines = 1, overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis)
                            }
                            // 切集：同目录视频/音频循环切换（真机可见，不依赖被 Dialog 盖住的全局方向盘）
                            if (onPrev != null || onNext != null) {
                                Spacer(Modifier.width(4.dp))
                                PlayerGlassBtn("⏮", { onPrev?.invoke() })
                                Spacer(Modifier.width(4.dp))
                                Text(posLabel, color = Color.White, fontSize = 11.sp)
                                Spacer(Modifier.width(4.dp))
                                PlayerGlassBtn("⏭", { onNext?.invoke() })
                                Spacer(Modifier.width(6.dp))
                            }
                            // 音乐态隐藏网盘专用按钮，避免窄屏挤成竖排；音乐只需锁屏/设置/全屏
                            if (!item.isAudio) {
                                PlayerGlassBtn("投屏", { hint = "投屏暂未接入（无 DLNA 依赖）" })
                                Spacer(Modifier.width(6.dp))
                                PlayerGlassBtn("信息", { showInfo = true })
                                Spacer(Modifier.width(6.dp))
                            }
                            PlayerGlassBtn("锁屏", { locked = true; controls = true })
                            Spacer(Modifier.width(6.dp))
                            PlayerGlassBtn("设置", { showSettings = true })
                            Spacer(Modifier.width(6.dp))
                            PlayerGlassBtn(if (immersive) "退出全屏" else "全屏",
                                { immersive = !immersive; applyImmersive(immersive) })
                            Spacer(Modifier.width(6.dp))
                            PlayerIcon("close", Color.White, 18.dp, Modifier.clickable { onClose() })
                        }
                    }
                }

                // 锁屏态：只留右下解锁按钮
                if (locked && !immersive) {
                    Box(Modifier.align(Alignment.TopEnd).padding(12.dp)
                        .clip(RoundedCornerShape(50)).background(PLAYER_SCRIM)
                        .clickable { locked = false }
                        .padding(horizontal = 14.dp, vertical = 8.dp)) {
                        Text("解锁", color = Color.White, fontSize = 12.sp)
                    }
                }

                // 全屏态：右上角退出
                if (immersive) {
                    Box(Modifier.align(Alignment.TopEnd).padding(10.dp)
                        .clip(RoundedCornerShape(50)).background(PLAYER_SCRIM)
                        .clickable { immersive = false; applyImmersive(false) }
                        .padding(horizontal = 14.dp, vertical = 8.dp)) {
                        Text("退出全屏", color = Color.White, fontSize = 12.sp)
                    }
                }

                // ── 中央三键：默认隐藏，点画面/拖动手势时显出（暂停态常驻）──
                if (!immersive && !locked && (controls || !player.playWhenReady) && dur > 0L && !item.isAudio) {
                    Row(
                        Modifier.align(Alignment.Center),
                        horizontalArrangement = Arrangement.spacedBy(48.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        PlayerIcon("rewind", Color.White, 34.dp, Modifier.clickable { seekBy(-10) })
                        PlayerIcon(
                            if (player.playWhenReady) "pause" else "play",
                            Color.White, 50.dp, Modifier.clickable { togglePlay() }
                        )
                        PlayerIcon("forward", Color.White, 34.dp, Modifier.clickable { seekBy(+10) })
                    }
                }

                // ── 底部 controller（网盘视频专用）：时间 + 进度条 + 音量；音乐态用独立UI ──
                if (!immersive && !locked && controls && !item.isAudio) {
                    Column(
                        Modifier.align(Alignment.BottomCenter).fillMaxWidth()
                            .background(PLAYER_SCRIM)
                            .padding(horizontal = 12.dp, vertical = 6.dp)
                    ) {
                        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                            Text(
                                if (showRemaining && dur > 0) "-${fmtT(dur - pos)}"
                                else "${fmtT(pos)} / ${fmtT(dur)}",
                                color = Color.White, fontSize = 12.sp,
                                modifier = Modifier.clickable { showRemaining = !showRemaining })
                            Spacer(Modifier.weight(1f))
                            if (buffering) {
                                CircularProgressIndicator(
                                    color = PLAYER_ACCENT.copy(alpha = 0.8f),
                                    strokeWidth = 2.dp, modifier = Modifier.size(14.dp))
                                Spacer(Modifier.width(6.dp))
                            }
                            Text(if (sourceLocal) "本地" else "在线", color = Color.White.copy(alpha = 0.7f), fontSize = 11.sp)
                            Spacer(Modifier.width(8.dp))
                            PlayerIcon("volume", Color.White.copy(alpha = 0.85f), 16.dp,
                                Modifier.clickable { setVolume(+1) })
                        }
                        Slider(
                            value = if (dur > 0) (pos.coerceAtMost(dur).toFloat() / dur) else 0f,
                            onValueChange = { f -> player.seekTo((f * dur).toLong()); controls = true },
                            modifier = Modifier.fillMaxWidth().height(34.dp),
                            colors = SliderDefaults.colors(
                                thumbColor = PLAYER_ACCENT,
                                activeTrackColor = PLAYER_ACCENT,
                                inactiveTrackColor = Color.White.copy(alpha = 0.3f)
                            )
                        )
                    }
                }

                // 提示 / 错误：黑屏时自报根因。
                if (playErr.isNotBlank()) {
                    Column(Modifier.align(Alignment.Center),
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        Text(playErr, color = Color.White, fontSize = 13.sp,
                            modifier = Modifier
                                .background(Color(0xFFB71C1C).copy(alpha = 0.92f), RoundedCornerShape(10.dp))
                                .padding(horizontal = 16.dp, vertical = 10.dp))
                        PlayerGlassBtn("用本地文件播放", {
                            if (item.prefetchLocalPath.isNotBlank() && prefetchDone(item.prefetchLocalPath)) {
                                playErr = ""
                                player.setMediaItem(MediaItem.fromUri(Uri.fromFile(File(item.prefetchLocalPath))))
                                player.prepare(); player.playWhenReady = true; sourceLocal = true
                            } else hint = "本地文件尚未下载完成"
                        })
                    }
                }
                if (hint.isNotBlank()) {
                    Text(hint, color = Color.White, fontSize = 16.sp, fontWeight = FontWeight.Bold,
                        modifier = Modifier.align(Alignment.Center)
                            .background(Color.Black.copy(alpha = 0.65f), RoundedCornerShape(10.dp))
                            .padding(horizontal = 20.dp, vertical = 12.dp))
                }
            }
        }
    }

    // 设置弹窗：倍速 + 缩放；ijk 专属项不做。
    if (showSettings) {
        Dialog(onDismissRequest = { showSettings = false }) {
            Surface(
                Modifier.clip(RoundedCornerShape(22.dp)).background(PLAYER_BG),
                color = Color.Transparent
            ) {
                Column(Modifier.padding(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    Text("播放设置", color = Color.White, style = MaterialTheme.typography.titleMedium)
                    Text("倍速", color = Color.White.copy(alpha = 0.7f), style = MaterialTheme.typography.labelMedium)
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        listOf(0.5f, 1f, 1.5f, 2f).forEach { s ->
                            PlayerGlassBtn(if (s == 1f) "正常" else "${s}x",
                                { speed = s; player.setPlaybackSpeed(s) }, s == speed)
                        }
                    }
                    Text("画面填充", color = Color.White.copy(alpha = 0.7f), style = MaterialTheme.typography.labelMedium)
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        listOf(
                            "适应" to AspectRatioFrameLayout.RESIZE_MODE_FIT,
                            "填充" to AspectRatioFrameLayout.RESIZE_MODE_FILL,
                            "拉伸" to AspectRatioFrameLayout.RESIZE_MODE_ZOOM
                        ).forEach { (label, mode) ->
                            PlayerGlassBtn(label, {
                                resizeMode = mode
                                playerView?.resizeMode = mode
                            }, mode == resizeMode)
                        }
                    }
                    // E3 缓存清理：只清 MediaCache 的 media_cache 目录，不碰收藏/历史（判据 c）
                    Text("缓存", color = Color.White.copy(alpha = 0.7f), style = MaterialTheme.typography.labelMedium)
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalAlignment = Alignment.CenterVertically) {
                        PlayerGlassBtn("清理缓存", {
                            val freed = try {
                                val cache = MediaCache.get(ctx)
                                val before = cache.getCacheSpace()
                                cache.getKeys().forEach { cache.removeResource(it) }
                                before - cache.getCacheSpace()
                            } catch (_: Exception) { 0L }
                            hint = "已释放 ${freed / 1024 / 1024} MB 缓存"
                        }, false)
                    }
                    TextButton(onClick = { showSettings = false }, Modifier.align(Alignment.End)) {
                        Text("关闭", color = PLAYER_ACCENT)
                    }
                }
            }
        }
    }

    // 信息弹窗：文件 / 播放源 / 状态 / 时长 / 音量——把"人家有、我们没有"的信息层补上。
    if (showInfo) {
        Dialog(onDismissRequest = { showInfo = false }) {
            Surface(
                Modifier.clip(RoundedCornerShape(22.dp)).background(PLAYER_BG),
                color = Color.Transparent
            ) {
                Column(Modifier.padding(20.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text("播放信息", color = Color.White, style = MaterialTheme.typography.titleMedium)
                    InfoRow("文件名", item.name)
                    InfoRow("播放源", if (sourceLocal) "本地缓存" else "网盘在线")
                    InfoRow("状态", when {
                        playErr.isNotBlank() -> "出错"
                        buffering -> "缓冲中"
                        sourceLocal -> "本地流畅"
                        else -> "播放中"
                    })
                    InfoRow("时长", fmtT(dur))
                    InfoRow("音量", "$vol / $maxVol")
                    TextButton(onClick = { showInfo = false }, Modifier.align(Alignment.End)) {
                        Text("关闭", color = PLAYER_ACCENT)
                    }
                }
            }
        }
    }

    // v0.2.48 ··· 真菜单：歌曲信息 / 有效线路（自动探测说明）/ 音质。不再弹单一信息框。
    if (showMenu) {
        AlertDialog(
            onDismissRequest = { showMenu = false },
            title = { Text("更多", color = MusicPlayerInk) },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    listOf(
                        "ⓘ 歌曲信息" to {
                            showMenu = false; showInfo = true
                        },
                        "⇄ 有效线路（自动）" to {
                            showMenu = false
                            hint = "已自动选可用线路：${if (sourceLocal) "本地" else "在线插件/曲库"}，无需手动切换"
                        },
                        "◉ 音质" to {
                            showMenu = false
                            hint = if (sourceLocal) "本地文件" else "在线标准音质"
                        }
                    ).forEach { (label, act) ->
                        Text(label, color = MusicPlayerInk, fontSize = 14.sp,
                            modifier = Modifier.fillMaxWidth()
                                .clickable { act() }
                                .padding(vertical = 12.dp))
                    }
                }
            },
            confirmButton = { TextButton(onClick = { showMenu = false }) { Text("关闭", color = MusicPlayerPinkDeep) } }
        )
    }

    // v0.2.48 ☰ 真队列：曲目列表 + 当前曲高亮 + 点选切歌（替代原假 hint）
    if (showQueue) {
        ModalBottomSheet(onDismissRequest = { showQueue = false }) {
            Column(Modifier.fillMaxWidth().padding(horizontal = 18.dp, vertical = 8.dp)) {
                Text("播放队列（${queue.size} 首）", fontSize = 16.sp,
                    fontWeight = FontWeight.Bold, color = MusicPlayerInk)
                Spacer(Modifier.height(8.dp))
                if (queue.isEmpty()) {
                    Text("队列为空", fontSize = 12.sp, color = MusicPlayerSub)
                } else {
                    queue.forEachIndexed { i, name ->
                        val cur = i == queueIdx
                        Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(10.dp))
                            .background(if (cur) MusicPlayerPink.copy(alpha = 0.16f) else Color.Transparent)
                            .clickable {
                                showQueue = false
                                onQueueSelect?.invoke(i)
                            }
                            .padding(horizontal = 10.dp, vertical = 10.dp),
                            verticalAlignment = Alignment.CenterVertically) {
                            Text(if (cur) "♪" else "${i + 1}", fontSize = 12.sp,
                                fontWeight = if (cur) FontWeight.Bold else FontWeight.Normal,
                                color = MusicPlayerPinkDeep)
                            Spacer(Modifier.width(10.dp))
                            Text(name, fontSize = 13.sp, color = MusicPlayerInk,
                                fontWeight = if (cur) FontWeight.Bold else FontWeight.Normal,
                                maxLines = 1, overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis,
                                modifier = Modifier.weight(1f))
                            if (cur) Text("播放中", fontSize = 10.sp, color = MusicPlayerPinkDeep)
                        }
                    }
                }
                Spacer(Modifier.height(12.dp))
            }
        }
    }
}

@Composable
private fun InfoRow(label: String, value: String) {
    Row(Modifier.fillMaxWidth()) {
        Text(label, color = Color.White.copy(alpha = 0.6f), fontSize = 13.sp,
            modifier = Modifier.width(64.dp))
        Text(value, color = Color.White, fontSize = 13.sp, modifier = Modifier.weight(1f))
    }
}

/** 玻璃小按钮（播放控件复用，独立定义不与阅读器耦合）。 */
@Composable
private fun PlayerGlassBtn(text: String, onClick: () -> Unit, active: Boolean = false) {
    Box(
        Modifier.clip(RoundedCornerShape(50))
            .background(if (active) PLAYER_ACCENT.copy(alpha = 0.55f) else Color.White.copy(alpha = 0.16f))
            .border(1.dp, Color.White.copy(alpha = 0.5f), RoundedCornerShape(50))
            .clickable(onClick = onClick)
            .padding(horizontal = 12.dp, vertical = 6.dp),
        contentAlignment = Alignment.Center
    ) { Text(text, color = Color.White, fontSize = 12.sp, fontWeight = FontWeight.Medium) }
}

/** 播放控制矢量图标（Canvas 绘制，避免 emoji 变彩色方块）。 */
@Composable
private fun PlayerIcon(kind: String, tint: Color, size: Dp, modifier: Modifier = Modifier) {
    Canvas(modifier.size(size)) {
        val s = size.toPx()
        when (kind) {
            "play" -> drawPath(Path().apply {
                moveTo(s * 0.28f, s * 0.15f); lineTo(s * 0.82f, s * 0.5f)
                lineTo(s * 0.28f, s * 0.85f); close()
            }, tint)
            "pause" -> {
                drawRect(tint, Offset(s * 0.26f, s * 0.18f), Size(s * 0.16f, s * 0.64f))
                drawRect(tint, Offset(s * 0.58f, s * 0.18f), Size(s * 0.16f, s * 0.64f))
            }
            "rewind" -> {
                drawPath(Path().apply {
                    moveTo(s * 0.80f, s * 0.2f); lineTo(s * 0.42f, s * 0.5f)
                    lineTo(s * 0.80f, s * 0.8f); close()
                }, tint)
                drawPath(Path().apply {
                    moveTo(s * 0.43f, s * 0.2f); lineTo(s * 0.05f, s * 0.5f)
                    lineTo(s * 0.43f, s * 0.8f); close()
                }, tint)
            }
            "forward" -> {
                drawPath(Path().apply {
                    moveTo(s * 0.20f, s * 0.2f); lineTo(s * 0.58f, s * 0.5f)
                    lineTo(s * 0.20f, s * 0.8f); close()
                }, tint)
                drawPath(Path().apply {
                    moveTo(s * 0.57f, s * 0.2f); lineTo(s * 0.95f, s * 0.5f)
                    lineTo(s * 0.57f, s * 0.8f); close()
                }, tint)
            }
            "back" -> {
                drawPath(Path().apply {
                    moveTo(s * 0.52f, s * 0.18f); lineTo(s * 0.18f, s * 0.5f)
                    lineTo(s * 0.52f, s * 0.82f); close()
                }, tint)
                drawRect(tint, Offset(s * 0.5f, s * 0.44f), Size(s * 0.42f, s * 0.12f))
            }
            "close" -> {
                drawRect(tint, Offset(s * 0.12f, s * 0.44f), Size(s * 0.76f, s * 0.12f))
                drawRect(tint, Offset(s * 0.44f, s * 0.12f), Size(s * 0.12f, s * 0.76f))
            }
            "volume" -> {
                drawPath(Path().apply {
                    moveTo(s * 0.15f, s * 0.38f); lineTo(s * 0.4f, s * 0.38f)
                    lineTo(s * 0.62f, s * 0.18f); lineTo(s * 0.62f, s * 0.82f)
                    lineTo(s * 0.4f, s * 0.62f); lineTo(s * 0.15f, s * 0.62f); close()
                }, tint)
            }
        }
    }
}
