package com.netdisk.app.control

import android.content.Context
import android.util.Base64
import com.netdisk.app.bridge.PythonBridge
import com.netdisk.app.control.lx.LxPluginRepo
import com.netdisk.app.control.lx.LxPluginStore
import com.netdisk.app.core.OpResult
import org.json.JSONObject

/** 音乐搜索命中项：字段对齐 music_shim.search_all 的 row| 列顺序。
 *  row|platform|name|artist|songid|pic|copyrightId|resourceType|album_id */
data class MusicTrack(
    val platform: String,
    val name: String,
    val artist: String,
    val songid: String,
    val pic: String = "",
    val copyrightId: String = "",
    val resourceType: String = "",
    val albumId: String = "",
)

/** 音乐直链：与 StreamLink 同构，产出的 url/ua/ref/cookie 可直接填 PlayItem 交 Media3 播放，
 *  或交 cmd_pan_fetch_direct 走 dl_engine 16 路分片下载。 */
data class MusicLink(val url: String, val ua: String, val ref: String, val cookie: String)

/** 取链结果 + 来源标注：via=「插件·xx」或「i Music 曲库」，给状态条展示。
 *  tried=本次真实尝试过的线路名序列（INSTR-122 B1），只记实际走过的，缺省空（不改既有构造点）。 */
data class SmartLink(val link: MusicLink, val via: String, val tried: List<String> = emptyList())

/** 播放线路：插件一条一线路（isPlugin=true，id=插件id），曲库一条（id="builtin:平台"）。 */
data class MusicLane(val id: String, val name: String, val isPlugin: Boolean)

/** 同步歌词行：timeMs 为该行起始毫秒，text 为歌词文本。 */
data class LyricLine(val timeMs: Long, val text: String)

/**
 * 音乐取链控制层：把 music_shim 七源内核（经 pan_shim 门面）桥接为强类型结果。
 * 业务能力全在 Python，本层只做编排与协议解析——与 StreamLinkRepo 同风格。
 *
 * 上游链路：Kotlin -> PythonBridge.call("pan_shim", "cmd_music_*") -> music_shim 七源内核
 * 下游消费：MusicLink -> PlayItem -> PlayerScreen(Media3) / dl_engine 下载
 */
object MusicRepo {

    /** P0 v0.2.52：入列前黑名单过滤数（TSV filter|N 行），UI 只读显示「已过滤 N 首」。
     *  每次 search()/rank() 重置；不落盘、不参与曲目列表。 */
    var lastFiltered: Int = 0
        private set

    /** 七源聚合搜歌：咪咕/酷狗/QQ/酷我/网易云/灰色站/5sing。 */
    fun search(kw: String): OpResult<List<MusicTrack>> =
        when (val r = PythonBridge.call("pan_shim", "cmd_music_search", kw)) {
            is OpResult.Ok -> parseTracks(r.data)
            is OpResult.Err -> OpResult.Err(r.reason, r.retryable)
            is OpResult.Unknown -> OpResult.Unknown(r.reason)
        }

    /** 官方榜单（v0.2.45）：platform(netease/qq/kugou) + 榜ID -> 真实榜单曲目。
     *  后端返回与 search_all 同构 TSV，复用 parseTracks；点歌走既有 urlSmart 取链。 */
    fun rank(platform: String, board: String): OpResult<List<MusicTrack>> =
        when (val r = PythonBridge.call("pan_shim", "cmd_music_rank", platform, board)) {
            is OpResult.Ok -> parseTracks(r.data)
            is OpResult.Err -> OpResult.Err(r.reason, r.retryable)
            is OpResult.Unknown -> OpResult.Unknown(r.reason)
        }

    /** 端到端取链：关键词搜歌 + 逐源逐曲试，首个有效直链胜出。 */
    fun best(kw: String, artist: String = ""): OpResult<MusicLink> =
        when (val r = PythonBridge.call("pan_shim", "cmd_music_best", kw, artist)) {
            is OpResult.Ok -> parseLink(r.data)
            is OpResult.Err -> OpResult.Err(r.reason, r.retryable)
            is OpResult.Unknown -> OpResult.Unknown(r.reason)
        }

    /** 指定源取链：用 search 返回的 MusicTrack 字段定位。
     *  字节系榜单曲目（qishui，含抖音同源）曲库无取链实现 → 按歌名+歌手走 best 全网搜链兜底（v0.2.46）。 */
    fun url(track: MusicTrack): OpResult<MusicLink> {
        if (track.platform == "qishui") {
            return best(track.name, track.artist)
        }
        return when (val r = PythonBridge.call(
            "pan_shim", "cmd_music_url", track.platform, track.songid,
            track.copyrightId, track.resourceType.ifBlank { "2" }, track.albumId, "PQ"
        )) {
            is OpResult.Ok -> parseLink(r.data)
            is OpResult.Err -> OpResult.Err(r.reason, r.retryable)
            is OpResult.Unknown -> OpResult.Unknown(r.reason)
        }
    }

    /** 插件优先取链（Step 4）：LX 插件成功即用；失败/未启用回退 i Music 曲库；两边都失败合并原因，三态不折叠。
     *  preferredLane 非空（线路切换）时先只走指定线路，失败回落自动调度（回落原因写进 via，真机可见）。 */
    suspend fun urlSmart(ctx: Context, track: MusicTrack, preferredLane: MusicLane? = null): OpResult<SmartLink> {
        if (preferredLane != null) {
            // 显式归一到 MusicLink 类型：插件直链与曲库直链才能进同一条判断链
            val forced: OpResult<MusicLink> = if (preferredLane.isPlugin) {
                when (val r = LxPluginRepo.bestUrlFor(ctx, track, onlyId = preferredLane.id)) {
                    is OpResult.Ok -> OpResult.Ok(MusicLink(r.data.url, r.data.ua, r.data.ref, r.data.cookie))
                    is OpResult.Err -> OpResult.Err(r.reason, r.retryable)
                    is OpResult.Unknown -> OpResult.Unknown(r.reason)
                }
            } else url(track)
            if (forced is OpResult.Ok) {
                return OpResult.Ok(SmartLink(
                    forced.data,                       // v0.2.31 保留验活回填的 ua/ref/cookie
                    "线路·${preferredLane.name}"))
            }
            // 指定线路失败 → 回落自动调度，原因保留在 via 里给用户看
            val laneFail = when (forced) {
                is OpResult.Err -> forced.reason
                is OpResult.Unknown -> forced.reason
                else -> "未知结果"
            }
            val auto = urlSmartAuto(ctx, track)
            return when (auto) {
                is OpResult.Ok -> OpResult.Ok(auto.data.copy(
                    via = "${auto.data.via}（指定线路「${preferredLane.name}」失败：${laneFail.take(50)}）"))
                is OpResult.Err -> OpResult.Err("线路「${preferredLane.name}」:${laneFail.take(60)}｜${auto.reason}", true)
                is OpResult.Unknown -> auto
            }
        }
        if (!MusicAccess.canBuiltin(ctx))
            return OpResult.Err("i Music 曲库未解锁（贴曲库解锁码或作者号）", true)
        return urlSmartAuto(ctx, track)
    }

    /** 自动调度核心（原 urlSmart 逻辑）：插件优先 → i Music 曲库兜底（曲库仅作者/存量/解锁者可用）。 */
    private suspend fun urlSmartAuto(ctx: Context, track: MusicTrack): OpResult<SmartLink> {
        // INSTR-122 B1：旁路累计本次真实尝试过的线路名（只记走过的，失败路径也带），不改变任何业务分支/返回值。
        val tried = ArrayList<String>()
        val plugin = LxPluginRepo.bestUrlFor(ctx, track)
        if (plugin is OpResult.Ok) {
            val via = "插件·${plugin.data.plugin.ifBlank { "LX" }}"
            tried.add(via)
            return OpResult.Ok(SmartLink(
                MusicLink(plugin.data.url, plugin.data.ua, plugin.data.ref, plugin.data.cookie),
                via, tried))
        }
        // 插件确实尝试过（有明确插件名才记，未知不凑格式）
        val pluginReason = when (plugin) {
            is OpResult.Err -> plugin.reason
            is OpResult.Unknown -> plugin.reason
            else -> null
        }
        val pluginName = pluginReason?.let { Regex("插件「([^」]+)」").find(it)?.groupValues?.getOrNull(1) }
            ?.takeIf { it.isNotBlank() }?.let { "插件·$it" }
        if (pluginName != null) tried.add(pluginName)
        if (!MusicAccess.canBuiltin(ctx)) {
            val why = when (plugin) {
                is OpResult.Err -> "插件:${plugin.reason.take(60)}｜"
                is OpResult.Unknown -> "插件:${plugin.reason.take(60)}｜"
                else -> ""
            }
            return OpResult.Err("${why}i Music 曲库未启用：贴曲库解锁码或作者号可用", true)
        }
        val builtin = "i Music·${track.platform}"
        tried.add(builtin)   // 曲库这条确实尝试了
        return when (val fallback = url(track)) {
            is OpResult.Ok -> OpResult.Ok(SmartLink(fallback.data, when (plugin) {
                is OpResult.Err -> "i Music 曲库（插件未用上：${plugin.reason.take(60)}）"
                is OpResult.Unknown -> "i Music 曲库（插件未用上：${plugin.reason.take(60)}）"
                else -> "i Music 曲库"
            }, tried))
            is OpResult.Err -> {
                // 插件失败原因无论 Err/Unknown 都带上：真机状态条直接可见，不再吞
                val pre = when (plugin) {
                    is OpResult.Err -> "插件:${plugin.reason.take(60)}｜"
                    is OpResult.Unknown -> "插件:${plugin.reason.take(60)}｜"
                    else -> ""
                }
                OpResult.Err("${pre}曲库:${fallback.reason}", true)
            }
            is OpResult.Unknown -> OpResult.Unknown(fallback.reason)
        }
    }

    /** 线路清单：已启用插件逐个成线 + 当前曲所属平台的曲库线路（曲库线路与曲平台绑定，跨平台曲无法强制）。 */
    fun lanes(ctx: Context, track: MusicTrack): List<MusicLane> {
        val pluginLanes = LxPluginStore.list(ctx).filter { it.enabled }
            .map { MusicLane(it.id, it.name.ifBlank { "LX插件" }, true) }
        if (!MusicAccess.canBuiltin(ctx)) return pluginLanes
        return pluginLanes + MusicLane("builtin:${track.platform}", "i Music·${track.platform}", false)
    }

    private fun parseTracks(data: String): OpResult<List<MusicTrack>> {
        val lines = data.lineSequence().toList()
        lastFiltered = 0                                   // P0：每次重置，避免上次计数残留
        // P0 v0.2.52：首行 ok|N 之前可能有 filter|N 计数行？——后端约定 filter| 紧跟首行，
        // 故这里先扫一遍所有 filter| 行取数（与行序解耦，Kotlin 零破坏既有 row 解析）。
        for (ln in lines) if (ln.startsWith("filter|")) {
            lastFiltered = ln.removePrefix("filter|").toIntOrNull() ?: 0
        }
        if (lines.isEmpty() || !lines[0].startsWith("ok|")) {
            return if (data.startsWith("ERR|")) OpResult.Err(data.removePrefix("ERR|"), true)
            else OpResult.Unknown("音乐搜索返回格式异常: ${data.take(80)}")
        }
        val count = lines[0].removePrefix("ok|").toIntOrNull() ?: 0
        if (count == 0) return OpResult.Ok(emptyList())   // 真阴性
        val tracks = mutableListOf<MusicTrack>()
        for (line in lines) {
            if (!line.startsWith("row|")) continue
            val c = line.split("|")
            if (c.size < 5) continue   // row|platform|name|artist|songid 至少 5 列
            tracks.add(MusicTrack(
                platform = c.getOrElse(1) { "" },
                name = c.getOrElse(2) { "" },
                artist = c.getOrElse(3) { "" },
                songid = c.getOrElse(4) { "" },
                pic = c.getOrElse(5) { "" },
                copyrightId = c.getOrElse(6) { "" },
                resourceType = c.getOrElse(7) { "" },
                albumId = c.getOrElse(8) { "" },
            ))
        }
        return OpResult.Ok(tracks)
    }

    private fun parseLink(data: String): OpResult<MusicLink> {
        if (!data.startsWith("LINK|")) {
            return if (data.startsWith("ERR|")) OpResult.Err(data.removePrefix("ERR|"), true)
            else if (data.startsWith("UNKNOWN|")) OpResult.Unknown(data.removePrefix("UNKNOWN|"))
            else OpResult.Unknown("音乐取链返回格式异常: ${data.take(80)}")
        }
        return runCatching {
            val raw = String(Base64.decode(data.removePrefix("LINK|"), Base64.DEFAULT), Charsets.UTF_8)
            val o = JSONObject(raw)
            OpResult.Ok(MusicLink(
                o.getString("url"), o.optString("ua"),
                o.optString("ref"), o.optString("cookie")))
        }.getOrElse { OpResult.Unknown("音乐取链解码失败: ${it.message}") }
    }

    /** 同步歌词：歌名+歌手 -> 行列表（lrclib 内核，经 pan_shim 门面）。 */
    fun lyrics(name: String, artist: String = ""): OpResult<List<LyricLine>> =
        when (val r = PythonBridge.call("pan_shim", "cmd_music_lyrics", name, artist)) {
            is OpResult.Ok -> parseLyrics(r.data)
            is OpResult.Err -> OpResult.Err(r.reason, r.retryable)
            is OpResult.Unknown -> OpResult.Unknown(r.reason)
        }

    private fun parseLyrics(data: String): OpResult<List<LyricLine>> {
        val lines = data.lineSequence().toList()
        if (lines.isEmpty() || !lines[0].startsWith("OK|")) {
            return if (data.startsWith("ERR|")) OpResult.Err(data.removePrefix("ERR|"), true)
            else OpResult.Unknown("歌词返回: ${data.take(80)}")
        }
        val out = mutableListOf<LyricLine>()
        for (line in lines) {
            if (!line.startsWith("LINE|")) continue
            val c = line.split("|", limit = 3)
            if (c.size < 3) continue
            val ms = c[1].toLongOrNull() ?: continue
            out.add(LyricLine(ms, c[2]))
        }
        return OpResult.Ok(out)
    }
}
