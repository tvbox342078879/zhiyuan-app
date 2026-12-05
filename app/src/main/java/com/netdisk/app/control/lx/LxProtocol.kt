package com.netdisk.app.control.lx

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put

/**
 * LX 协议编解码：能力表（init）解析 + 取链请求（request）构造 + 响应解析。
 * 取自 mymusic LxProtocol.kt（Apache-2.0 / 解包读契约），只保留取链相关最小集。
 */
internal object LxProtocol {
    private val json = Json { ignoreUnknownKeys = true }
    private val standardQualities = listOf(
        "128k", "320k", "flac", "flac24bit",
        "32k", "64k", "192k", "256k", "500k", "640k", "sq", "ultra",
        "hires", "atmos", "atmos_plus", "master",
    )
    private val standardActions = listOf("musicUrl")
    private val localActions = listOf("musicUrl", "lyric", "pic")

    /** init 回包：{status:true, info:{sources:{ kg:{type:music,actions,qualitys}, ... }}} */
    fun parseInit(data: String): Map<String, LxCapability> {
        val root = json.parseToJsonElement(data).jsonObject
        if (root["status"]?.jsonPrimitive?.contentOrNull != "true") {
            throw IllegalArgumentException(root["errorMessage"]?.jsonPrimitive?.contentOrNull ?: "脚本初始化失败")
        }
        val sources = root["info"]?.jsonObject?.get("sources")?.jsonObject
            ?: throw IllegalArgumentException("脚本没有返回 sources 能力表")
        val result = linkedMapOf<String, LxCapability>()
        for ((key, element) in sources) {
            if (key !in LxPlatform.labels) continue
            val source = element as? JsonObject ?: continue
            if (source["type"]?.jsonPrimitive?.contentOrNull != "music") continue
            val allowed = if (key == "local") localActions else standardActions
            val actions = source["actions"].stringList().filter { it in allowed }.distinct()
            val qualities = if (key == "local") emptyList() else source["qualitys"].stringList().distinct()
            if (actions.isEmpty()) continue
            result[key] = LxCapability(
                name = source["name"]?.jsonPrimitive?.contentOrNull.orEmpty(),
                actions = actions, qualities = qualities,
            )
        }
        require(result.isNotEmpty()) { "脚本没有声明可用的音乐平台" }
        return result
    }

    /** 桌面版插件：导出函数表里必须有 getMediaSource，等同全平台可试。 */
    fun parseDesktopCapabilities(descriptor: String): Map<String, LxCapability> {
        val root = runCatching { json.parseToJsonElement(descriptor).jsonObject }.getOrNull()
            ?: throw IllegalArgumentException("桌面版插件没有导出任何函数")
        val functions = (root["functions"] as? JsonArray).orEmpty().mapNotNull {
            (it as? JsonPrimitive)?.contentOrNull
        }
        require("getMediaSource" in functions) { "桌面版插件没有导出 getMediaSource" }
        return LxPlatform.labels.keys.associateWith {
            LxCapability(name = "", actions = listOf("musicUrl"), qualities = standardQualities)
        }
    }

    /** 手机版取链请求体：{source, action:musicUrl, info:{type, musicInfo}}。 */
    fun requestPayload(source: String, quality: String?, song: LxSong): JsonObject =
        requestPayloadWith(source, quality, song, 0)

    /** 带 musicInfo 形态的请求体（三形态重试由调度层驱动）。 */
    fun requestPayloadWith(source: String, quality: String?, song: LxSong, variant: Int): JsonObject = buildJsonObject {
        put("source", source)
        put("action", "musicUrl")
        put("info", buildJsonObject {
            if (quality == null) put("type", JsonNull) else put("type", quality)
            put("musicInfo", musicInfoVariant(source, song, variant))
        })
    }

    fun musicInfo(source: String, song: LxSong): JsonObject = musicInfoVariant(source, song, 0)

    /** 取链形态总数：脚本校验逻辑各异（尤其字节码壳），一次取链按 3 种形态依次试。 */
    const val MUSIC_INFO_VARIANTS = 3

    /**
     * musicInfo 三形态：
     * v0 双约定（camelCase+snake_case 并发，字符串值）——覆盖读 `?? ` 链的脚本
     * v1 官方富形态（camelCase，resourceType 数值、补 songId）——覆盖做 `typeof` 严格校验的脚本
     * v2 极简官方（只留官方字段，不带 snake_case）——覆盖做键集白名单校验的脚本
     */
    fun musicInfoVariant(source: String, song: LxSong, variant: Int): JsonObject {
        val copyrightId = song.extra["copyright_id"].orEmpty()
        val resourceType = song.extra["resource_type"].orEmpty()
        val albumId = song.extra["album_id"].orEmpty()
        val contentId = song.extra["content_id"].orEmpty()
        val songId = song.extra["song_id"].orEmpty()
        val hash = song.extra["hash"].orEmpty().ifBlank { if (source == "kg") song.id else "" }
        // songmid 双取值：官方生态 mg 用 copyrightId（mymusic LxProtocol.kt:180 同款），
        // api-server 系服务端（huibq `hash ?? songmid`）对部分曲目只认 content id——变体里各试一种
        val songMidMain = song.songMid(source)
        val songMidAlt = contentId.ifBlank { songId }.ifBlank { song.id }
        return when (variant) {
            1 -> buildJsonObject {
                put("id", song.id); put("songId", songId.ifBlank { song.id }); put("songmid", songMidMain)
                if (contentId.isNotBlank()) put("contentId", contentId)
                if (hash.isNotBlank()) put("hash", hash)
                put("name", song.name); put("singer", song.artist); put("album", song.album)
                put("source", source)
                if (copyrightId.isNotBlank()) put("copyrightId", copyrightId)
                if (albumId.isNotBlank()) put("albumId", albumId)
                if (resourceType.isNotBlank()) {
                    val n = resourceType.toIntOrNull()
                    if (n != null) put("resourceType", n) else put("resourceType", resourceType)
                }
            }
            2 -> buildJsonObject {
                put("id", song.id); put("songmid", songMidAlt)
                if (hash.isNotBlank()) put("hash", hash)
                put("name", song.name); put("singer", song.artist); put("album", song.album)
                put("source", source)
                if (copyrightId.isNotBlank()) put("copyrightId", copyrightId)
                if (contentId.isNotBlank()) put("contentId", contentId)
                if (albumId.isNotBlank()) put("albumId", albumId)
            }
            else -> buildJsonObject {
                put("id", song.id)
                put("songmid", song.songMid(source))
                // 没有哈希就不要写这个键：脚本普遍用 `hash ?? songmid ?? id` 取值，空串会让它们直接判成缺 id
                if (hash.isNotBlank()) put("hash", hash)
                put("name", song.name)
                put("songname", song.name)
                put("singer", song.artist)
                put("artist", song.artist)
                put("album", song.album)
                put("albumname", song.album)
                put("img", song.cover)
                put("cover", song.cover)
                put("source", source)
                // ID/资源类字段双约定：LX 官方生态用 camelCase（copyrightId/albumId/resourceType），
                // 第三方脚本读 snake_case；migu 补 contentId/content_id（mymusic MiguProvider 对齐）。
                if (copyrightId.isNotBlank()) { put("copyright_id", copyrightId); put("copyrightId", copyrightId) }
                if (resourceType.isNotBlank()) { put("resource_type", resourceType); put("resourceType", resourceType) }
                if (albumId.isNotBlank()) { put("album_id", albumId); put("albumId", albumId) }
                if (contentId.isNotBlank()) { put("content_id", contentId); put("contentId", contentId) }
                if (songId.isNotBlank()) { put("song_id", songId); put("songId", songId) }
                song.extra.forEach { (k, v) ->
                    if (k !in EXTRA_MIRRORED_KEYS) put(k, v)
                }
            }
        }
    }

    /** 已在上面按双约定镜像发出的键，遍历 extra 时跳过，避免重复。 */
    private val EXTRA_MIRRORED_KEYS = setOf("copyright_id", "resource_type", "album_id", "content_id", "song_id")

    /** 桌面版取链入参：{id,name,singer,artist,album,source,platform,...} */
    fun desktopMusicItem(song: LxSong): JsonObject = buildJsonObject {
        put("id", song.extra["rid"].orEmpty().ifBlank { song.id })
        put("name", song.name)
        put("singer", song.artist)
        put("artist", song.artist)
        put("album", song.album)
        put("albumName", song.album)
        put("source", song.source)
        put("platform", song.source)
        put("hash", song.extra["hash"].orEmpty())
        song.extra.forEach { (k, v) -> put(k, v) }
    }

    /** 从 request 回包里取直链：result.data.url。取不到返回 null（三态不折叠）。 */
    fun parseMusicUrl(data: String): String? {
        val root = runCatching { json.parseToJsonElement(data).jsonObject }.getOrNull() ?: return null
        if (root["status"]?.jsonPrimitive?.contentOrNull != "true") return null
        return ((root["result"] as? JsonObject)?.get("data") as? JsonObject)
            ?.get("url")?.jsonPrimitive?.contentOrNull?.takeIf { it.isNotBlank() }
    }

    fun preferredQualities(capability: LxCapability, requested: String = "auto"): List<String> {
        val preferred = when (requested.trim().lowercase()) {
            "auto" -> listOf("320k", "128k", "flac", "flac24bit")
            "preview", "standard", "128", "128k", "m500", "pq" -> listOf("128k")
            "high", "320", "320k", "m800", "hq", "exhigh", "highest" -> listOf("320k")
            "lossless", "flac", "f000" -> listOf("flac")
            "hires", "hi_res", "hi-res", "24bit", "sq", "zq", "zq24" -> listOf("hires", "flac24bit", "flac", "sq")
            "ultra", "640", "640k", "ogg", "o801" -> listOf("ultra", "hires", "flac24bit", "flac")
            "spatial", "sky", "jyeffect", "atmos", "q000", "dolby" -> listOf("atmos", "atmos_plus", "hires", "flac24bit", "flac")
            "master", "ai00", "zq32", "jymaster" -> listOf("master", "hires", "flac24bit", "flac")
            else -> emptyList()
        }
        return preferred.filter { it in capability.qualities }
    }

    fun attemptQualities(capability: LxCapability, requested: String): List<String?> =
        preferredQualities(capability, requested)
            .ifEmpty { preferredQualities(capability, "auto") }
            .ifEmpty { capability.qualities }
            .ifEmpty { listOf<String?>(null) }

    private fun LxSong.songMid(source: String): String = when (source) {
        "mg" -> extra["copyright_id"].orEmpty().ifBlank { extra["songmid"].orEmpty() }.ifBlank { id.substringBefore('|') }
        "kg" -> extra["songmid"].orEmpty().ifBlank { extra["album_audio_id"].orEmpty() }.ifBlank { id }
        "qs" -> extra["track_id"].orEmpty().ifBlank { id }
        else -> extra["songmid"].orEmpty().ifBlank { id }
    }

    private fun JsonElement?.stringList(): List<String> = (this as? JsonArray).orEmpty().mapNotNull {
        (it as? JsonPrimitive)?.contentOrNull
    }
}
