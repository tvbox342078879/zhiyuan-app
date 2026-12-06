package com.netdisk.app.ui

import android.net.Uri
import android.widget.Toast
import androidx.compose.foundation.background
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
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.media3.common.C
import androidx.media3.common.MediaItem
import androidx.media3.common.Player
import androidx.media3.exoplayer.ExoPlayer
import com.netdisk.app.control.MusicLane
import com.netdisk.app.control.MusicRepo
import com.netdisk.app.control.MusicTrack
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

// 汽水式暖色视觉语言：奶油底 + 蜜橘强调 + 榜单渐变卡
private val MusicCream = Color(0xFFFDF6F0)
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

/** 音乐搜索页（汽水式视觉）：七源聚合搜歌 → 卡片列表 → 点 ▶ 就地起播（底部迷你条），
 *  点「词」或迷你条才进播放器页。引擎宿主上移到本页：迷你条与播放器页共用同一 ExoPlayer，
 *  进出播放器页不打断播放。线路：自动调度（插件优先→内置兜底）或指定线路（失败回落自动）。 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MusicScreen(deviceId: String, onBack: () -> Unit) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    var kw by remember { mutableStateOf("") }
    var tracks by remember { mutableStateOf<List<MusicTrack>>(emptyList()) }
    var busy by remember { mutableStateOf(false) }
    var tip by remember { mutableStateOf("插件 · JSON 通道 · 内置七源（作者/解锁）") }
    var playing by remember { mutableStateOf<PlayItem?>(null) }
    var currentIdx by remember { mutableIntStateOf(-1) }
    var showPlugins by remember { mutableStateOf(false) }
    // 点歌不跳转：playing=正在播的曲，showLyricsPage=是否进入播放器页（两者分离）
    var showLyricsPage by remember { mutableStateOf(false) }
    // 引擎宿主：迷你条与播放器页共用，进出页面不重建不中断
    var hostPlayer by remember { mutableStateOf<ExoPlayer?>(null) }
    // 线路：null=自动调度；非空=指定线路（失败回落自动）
    var lane by remember { mutableStateOf<MusicLane?>(null) }
    var laneNow by remember { mutableStateOf("自动") }   // 当前生效线路（via 摘要，迷你条显示）
    var showLanes by remember { mutableStateOf(false) }
    var builtinOK by remember { mutableStateOf(MusicAccess.canBuiltin(ctx)) }
    var showUnlock by remember { mutableStateOf(false) }
    var unlockCode by remember { mutableStateOf("") }
    var unlockBusy by remember { mutableStateOf(false) }
    // 迷你条进度
    var miniPos by remember { mutableLongStateOf(0L) }
    var miniDur by remember { mutableLongStateOf(0L) }
    var miniPlaying by remember { mutableStateOf(false) }

    /** 播放第 idx 首：按线路取链（失败回落自动）+ 取歌词并行，宿主引擎起播。
     *  openLyrics=true 时顺带进播放器页（列表「词」按钮）。 */
    fun playTrack(idx: Int, laneOverride: MusicLane? = lane, openLyrics: Boolean = false) {
        if (idx < 0 || idx >= tracks.size) return
        currentIdx = idx
        val t = tracks[idx]
        busy = true; tip = "取链中：${t.name}"
        showLyricsPage = openLyrics
        scope.launch {
            val linkR = withContext(Dispatchers.IO) { MusicRepo.urlSmart(ctx, t, laneOverride) }
            val lyricR = withContext(Dispatchers.IO) { MusicRepo.lyrics(t.name, t.artist) }
            busy = false
            when (linkR) {
                is OpResult.Ok -> {
                    tip = "播放中：${t.name}（${linkR.data.via}）"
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
                    } else {
                        p.setMediaItem(
                            if (item.streamUrl.isNotBlank()) MediaItem.fromUri(item.streamUrl)
                            else MediaItem.fromUri(Uri.fromFile(File(item.localPath))))
                        p.prepare(); p.playWhenReady = true
                    }
                }
                is OpResult.Err -> {
                    tip = "取链失败：${linkR.reason}（可点迷你条换线路）"
                    // v0.2.34 接入诊断中心：死因落盘，用户一键自检/诊断包即可看到「为什么播不了」，无需复述。
                    TraceLog.trace(ctx, "i Music", "取链", "FAIL ${t.name}/${t.platform}：${linkR.reason}")
                    DiagLog.log(ctx, DiagLog.Level.E, "i Music", "urlSmart FAIL lane=${lane?.name ?: "自动"}: ${linkR.reason}")
                }
                is OpResult.Unknown -> {
                    tip = "无法判定：${linkR.reason}"
                    TraceLog.trace(ctx, "i Music", "取链", "UNKNOWN ${t.name}/${t.platform}：${linkR.reason}")
                    DiagLog.log(ctx, DiagLog.Level.W, "i Music", "urlSmart UNKNOWN lane=${lane?.name ?: "自动"}: ${linkR.reason}")
                }
            }
        }
    }

    fun doSearch(q: String) {
        if (q.isBlank()) return
        busy = true; tip = "搜索中…"
        scope.launch {
            val r = withContext(Dispatchers.IO) { MusicRepo.search(q.trim()) }
            busy = false
            when (r) {
                is OpResult.Ok -> {
                    tracks = r.data
                    tip = if (r.data.isEmpty()) "没找到，换个关键词试试" else "命中 ${r.data.size} 首 · 点歌播放"
                }
                is OpResult.Err -> { tracks = emptyList(); tip = "搜索失败：${r.reason} · 点放大镜重试" }
                is OpResult.Unknown -> { tracks = emptyList(); tip = "无法判定：${r.reason} · 稍后重试或换个关键词" }
            }
        }
    }

    // 宿主走时：迷你条进度 + 播完自动下一首（播放器页打开时由页内处理，这里不抢）
    LaunchedEffect(hostPlayer, showLyricsPage) {
        if (showLyricsPage) return@LaunchedEffect
        while (isActive) {
            val p = hostPlayer
            if (p != null && playing != null) {
                miniPos = p.currentPosition
                miniDur = if (p.duration != C.TIME_UNSET) p.duration else 0L
                miniPlaying = p.playWhenReady && p.playbackState == Player.STATE_READY
                if (p.playbackState == Player.STATE_ENDED && miniDur > 0L
                    && currentIdx < tracks.size - 1) playTrack(currentIdx + 1)
            }
            delay(400)
        }
    }

    if (showPlugins) {
        LxPluginScreen(onBack = { showPlugins = false })
        return
    }

    val boards = listOf(
        BoardCard("热歌榜", "七平台 · 实时", Color(0xFFFF8A7A), Color(0xFFF2604B), "孤勇者"),
        BoardCard("飙升榜", "全网 · 热播", Color(0xFFA88BFF), Color(0xFF6D4BE8), "晴天"),
        BoardCard("经典榜", "怀旧 · 常青", Color(0xFF6BC5F8), Color(0xFF3B8FE8), "海阔天空"),
    )

    // 布局保守化（第10版）：本页被托管在 AppShell 的 Column(verticalScroll) 里（无限高度约束），
    // 版8 的 weight / 版9 的 heightIn 铺满尝试均伴随整页空白，回退到旧版已验证的 fillMaxSize 结构，
    // 迷你条改列表末尾流程内渲染；右上角带版本徽标，真机一看便知装的是哪一版。
    Column(Modifier.fillMaxSize().background(MusicCream)) {
        Column(Modifier.fillMaxSize().padding(horizontal = 18.dp, vertical = 14.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)) {
            // 顶部：返回 + 杂志感大标题 + 音源插件入口（含版本徽标）
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                PageNavBack(onBack)
                Spacer(Modifier.width(6.dp))
                Column(Modifier.weight(1f)) {
                    Text("i Music", fontSize = 30.sp, fontWeight = FontWeight.Bold, color = MusicInk)
                    Text("插件 · JSON 通道 · 内置七源（作者/解锁）", fontSize = 11.sp, color = MusicAccent)
                }
                if (!builtinOK) Text("内置解锁", fontSize = 12.sp, color = MusicAccent,
                    modifier = Modifier.clip(RoundedCornerShape(14.dp))
                        .background(MusicCard).clickable { showUnlock = true }
                        .padding(horizontal = 10.dp, vertical = 6.dp))
                Text("音源 v10", fontSize = 13.sp, color = MusicAccent,
                    modifier = Modifier.clip(RoundedCornerShape(14.dp))
                        .background(MusicCard).clickable { showPlugins = true }
                        .padding(horizontal = 12.dp, vertical = 6.dp))
            }
            // 搜索框：暖色圆角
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
                keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                keyboardActions = KeyboardActions(onSearch = { doSearch(kw) }))
            // 榜单卡：三张渐变圆角卡
            Text("热门榜单", fontSize = 15.sp, fontWeight = FontWeight.Bold, color = MusicInk)
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                boards.forEach { b ->
                    Box(Modifier.weight(1f).height(110.dp).clip(RoundedCornerShape(18.dp))
                        .background(Brush.linearGradient(listOf(b.from, b.to)))
                        .clickable { kw = b.kw; doSearch(b.kw) }
                        .padding(12.dp)) {
                        Column(Modifier.fillMaxHeight(), verticalArrangement = Arrangement.SpaceBetween) {
                            Text(b.title, fontSize = 15.sp, fontWeight = FontWeight.Bold, color = Color.White)
                            Text(b.sub, fontSize = 9.sp, color = Color.White.copy(alpha = 0.85f))
                        }
                        Box(Modifier.align(Alignment.BottomEnd).size(28.dp).clip(RoundedCornerShape(50))
                            .background(Color.White.copy(alpha = 0.9f)), contentAlignment = Alignment.Center) {
                            Text("▶", fontSize = 11.sp, color = b.to)
                        }
                    }
                }
            }
            // 状态条
            Text(tip, fontSize = 12.sp, color = MusicAccent)
            // 结果卡片列表：整卡点击=播放（不跳转）；右侧 ▶ + 词 双按钮
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                tracks.forEachIndexed { idx, t ->
                    Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp))
                        .background(MusicCard)
                        .clickable { playTrack(idx) }
                        .padding(10.dp), verticalAlignment = Alignment.CenterVertically) {
                        // 序号块 / 前三名金铜渐变；正在播的曲高亮描边
                        Box(Modifier.size(44.dp).clip(RoundedCornerShape(10.dp))
                            .background(if (idx < 3) Brush.linearGradient(
                                listOf(Color(0xFFF7C948), Color(0xFFE89B2C))) else Brush.linearGradient(
                                listOf(platformColor(t.platform).copy(alpha = 0.35f), platformColor(t.platform)))),
                            contentAlignment = Alignment.Center) {
                            if (idx < 3) Text("${idx + 1}", fontSize = 18.sp,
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
                        Spacer(Modifier.width(6.dp))
                        // 双按钮：▶ 播放（停留本页）+ 词 歌词（进播放器页）
                        Box(Modifier.size(32.dp).clip(RoundedCornerShape(50))
                            .background(MusicAccent.copy(alpha = 0.12f))
                            .clickable { playTrack(idx) }, contentAlignment = Alignment.Center) {
                            Text("▶", fontSize = 12.sp, color = MusicAccent)
                        }
                        Spacer(Modifier.width(6.dp))
                        Box(Modifier.size(32.dp).clip(RoundedCornerShape(50))
                            .background(MiniPink.copy(alpha = 0.14f))
                            .clickable { playTrack(idx, openLyrics = true) }, contentAlignment = Alignment.Center) {
                            Text("词", fontSize = 12.sp, color = MiniPink)
                        }
                    }
                }
            }
            // 迷你播放条（流程内，列表末尾）：点歌起播后出现，点本体或「词」进播放器页
            if (playing != null && !showLyricsPage) {
                Row(Modifier.fillMaxWidth()
                    .clip(RoundedCornerShape(16.dp)).background(MusicCard)
                    .clickable { showLyricsPage = true }
                    .padding(horizontal = 10.dp, vertical = 8.dp),
                    verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.size(36.dp).clip(RoundedCornerShape(10.dp))
                        .background(Brush.linearGradient(listOf(Color(0xFFF6B8C4), MiniPink))),
                        contentAlignment = Alignment.Center) {
                        Text("♪", fontSize = 16.sp, color = Color.White)
                    }
                    Spacer(Modifier.width(8.dp))
                    Column(Modifier.weight(1f)) {
                        Text(playing!!.name, fontSize = 13.sp, fontWeight = FontWeight.SemiBold,
                            color = MusicInk, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        Text("▣ ${lane?.name ?: laneNow.take(18)} · ${fmtMs(miniPos)}/${fmtMs(miniDur)}",
                            fontSize = 10.sp, color = MusicSub, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    }
                    // 线路胶囊：点开线路面板
                    Text("线路", fontSize = 11.sp, color = MusicAccent,
                        modifier = Modifier.clip(RoundedCornerShape(50))
                            .background(MusicAccent.copy(alpha = 0.1f))
                            .clickable { showLanes = true }
                            .padding(horizontal = 10.dp, vertical = 5.dp))
                    Spacer(Modifier.width(6.dp))
                    Text(if (miniPlaying) "❚❚" else "▶", fontSize = 16.sp, color = MusicInk,
                        modifier = Modifier.clickable {
                            hostPlayer?.playWhenReady = !miniPlaying
                        })
                    Spacer(Modifier.width(10.dp))
                    Text("词", fontSize = 13.sp, color = MiniPink, fontWeight = FontWeight.SemiBold,
                        modifier = Modifier.clickable { showLyricsPage = true })
                }
            }
        }
    }

    // 播放器页：Dialog 浮层，共用宿主引擎，关闭回列表不打断播放
    if (playing != null && showLyricsPage) {
        PlayerScreen(playing!!, onClose = { showLyricsPage = false }, posLabel = "音乐",
            onPrev = { if (currentIdx > 0) playTrack(currentIdx - 1) else showLyricsPage = false },
            onNext = { if (currentIdx < tracks.size - 1) playTrack(currentIdx + 1) else showLyricsPage = false },
            sharedPlayer = hostPlayer)
    }

    // 线路面板：自动调度 + 已启用插件 + 内置线路；点选即按该线路重取链续播
    if (showLanes && playing != null && currentIdx in tracks.indices) {
        val t = tracks[currentIdx]
        ModalBottomSheet(onDismissRequest = { showLanes = false }) {
            Column(Modifier.fillMaxWidth().padding(horizontal = 18.dp, vertical = 8.dp)) {
                Text("播放线路", fontSize = 16.sp, fontWeight = FontWeight.Bold, color = MusicInk)
                Spacer(Modifier.height(10.dp))
                val laneItems = listOf(null to "自动（插件优先${if (builtinOK) " → 内置兜底" else "，内置未启用"}）") +
                    MusicRepo.lanes(ctx, t).map { it to it.name } +
                    (if (!builtinOK) listOf(null to "🔒 内置七源（需解锁）") else emptyList())
                laneItems.forEach { (ln, label) ->
                        val active = ln?.id == lane?.id
                        Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp))
                            .background(if (active) MiniPink.copy(alpha = 0.12f) else MusicCard)
                            .clickable {
                                if (label.startsWith("🔒")) {
                                    showLanes = false; showUnlock = true; return@clickable
                                }
                                lane = ln
                                showLanes = false
                                playTrack(currentIdx)
                            }
                            .padding(horizontal = 12.dp, vertical = 12.dp),
                            verticalAlignment = Alignment.CenterVertically) {
                            Text(if (active) "●" else "○", fontSize = 13.sp, color = MiniPink)
                            Spacer(Modifier.width(10.dp))
                            Text(label, fontSize = 13.sp, color = MusicInk,
                                fontWeight = if (active) FontWeight.Bold else FontWeight.Normal,
                                modifier = Modifier.weight(1f))
                            if (active) Text("使用中", fontSize = 10.sp, color = MiniPink)
                        }
                        Spacer(Modifier.height(6.dp))
                    }
                Spacer(Modifier.height(14.dp))
            }
        }
    }

    // 内置解锁弹窗：贴码 → 强制联网验注册+未封禁 → checkCode 验签 → 仅 builtin 套餐写独立解锁标志
    if (showUnlock) {
        AlertDialog(
            onDismissRequest = { if (!unlockBusy) showUnlock = false },
            title = { Text("解锁内置七源") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("内置七源默认仅作者号可用。贴作者签发的内置解锁码后启用；须已注册账号并联网验证。",
                        fontSize = 12.sp, color = MusicSub)
                    OutlinedTextField(
                        value = unlockCode, onValueChange = { unlockCode = it },
                        placeholder = { Text("粘贴内置解锁码", fontSize = 12.sp) },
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
                        val isBuiltin = info?.status == LicenseStatus.VALID && info.plan == "builtin"
                        withContext(Dispatchers.Main) {
                            unlockBusy = false
                            when {
                                !ok -> Toast.makeText(ctx, "无法连接云端，联网后才能解锁内置", Toast.LENGTH_LONG).show()
                                banned -> Toast.makeText(ctx, "本机/账号已被封禁，无法解锁", Toast.LENGTH_LONG).show()
                                !registered -> Toast.makeText(ctx, "请先注册账号，注册后才能解锁内置", Toast.LENGTH_LONG).show()
                                info?.status != LicenseStatus.VALID -> Toast.makeText(ctx,
                                    "解锁码无效：${info?.detail ?: "未知"}", Toast.LENGTH_LONG).show()
                                !isBuiltin -> Toast.makeText(ctx, "此码不是内置解锁码（升级码不解锁内置）", Toast.LENGTH_LONG).show()
                                else -> {
                                    MusicAccess.grantBuiltinUnlock(ctx, unlockCode.trim())
                                    builtinOK = true
                                    showUnlock = false
                                    Toast.makeText(ctx, "内置七源已解锁", Toast.LENGTH_SHORT).show()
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
