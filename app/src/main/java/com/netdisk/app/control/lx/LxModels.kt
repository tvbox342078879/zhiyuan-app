package com.netdisk.app.control.lx

import com.netdisk.app.control.MusicTrack
import kotlinx.serialization.Serializable

/** 一个 LX 脚本对某平台声明的能力。键是 LX 协议的 kw/kg/tx/wy/mg/qs/local。 */
@Serializable
data class LxCapability(
    val name: String = "",
    val actions: List<String> = emptyList(),
    val qualities: List<String> = emptyList(),
)

@Serializable
data class LxSourceRecord(
    val id: String = "",
    val name: String = "",
    val description: String = "",
    val version: String = "",
    val author: String = "",
    val homepage: String = "",
    val sourceUrl: String = "",
    val scriptHash: String = "",
    val enabled: Boolean = true,
    val capabilities: Map<String, LxCapability> = emptyMap(),
    val desktop: Boolean = false,
)

data class LxScriptMetadata(
    val name: String,
    val description: String = "",
    val version: String = "",
    val author: String = "",
    val homepage: String = "",
    val desktop: Boolean = false,
)

data class LxUpdateNotice(
    val sourceId: String,
    val name: String,
    val log: String,
    val updateUrl: String = "",
)

/** 取链统一结果：直链 + 档位 + 扩展名，能直接填 MusicLink 交播放/下载。plugin=胜出的插件名（调度层标注）。 */
data class LxStream(
    val url: String,
    val quality: String,
    val ext: String,
    val bitrate: Int = 0,
    val plugin: String = "",
    // v0.2.31 头透传：验活环回填的 Referer/UA/Cookie，交 MusicLink 交播放器防盗链。
    // 默认空保持所有现有构造点契约不变；脚本取不到 header 时由验活门面按 host 映射补 ref。
    val ua: String = "",
    val ref: String = "",
    val cookie: String = "",
)

/** 协议层曲目模型：从知源 MusicTrack 适配，补齐 LX 脚本需要的字段。 */
data class LxSong(
    val id: String = "",
    val name: String = "",
    val artist: String = "",
    val album: String = "",
    val cover: String = "",
    val duration: Int = 0,
    val source: String = "",
    val extra: Map<String, String> = emptyMap(),
) {
    companion object {
        fun from(t: MusicTrack): LxSong = LxSong(
            id = t.songid,
            name = t.name,
            artist = t.artist,
            source = t.platform,
            cover = t.pic,
            extra = buildMap {
                if (t.copyrightId.isNotBlank()) put("copyright_id", t.copyrightId)
                if (t.resourceType.isNotBlank()) put("resource_type", t.resourceType)
                if (t.albumId.isNotBlank()) put("album_id", t.albumId)
                // mymusic 对齐（MiguProvider.kt:537-543）：migu 歌曲必须带 content_id/song_id，
                // 字节码壳类脚本普遍校验 contentId，缺了直接 param error。
                if (t.platform == "migu") {
                    put("content_id", t.songid)
                    put("song_id", t.songid)
                }
            },
        )
    }
}

object LxPlatform {
    const val PROVIDER_ID = "lx"
    const val PROVIDER_NAME = "洛雪"

    private val providerToLx = mapOf(
        "netease" to "wy", "qq" to "tx", "kugou" to "kg", "kuwo" to "kw",
        "migu" to "mg", "local" to "local", "soda" to "qs",
    )

    val labels = linkedMapOf(
        "kw" to "酷我", "kg" to "酷狗", "tx" to "QQ", "wy" to "网易云",
        "mg" to "咪咕", "qs" to "汽水", "local" to "本地",
    )

    fun sourceKey(providerId: String): String? = providerToLx[providerId]
    fun providerId(sourceKey: String): String? = providerToLx.entries.firstOrNull { it.value == sourceKey }?.key
}

/** 脚本头元数据解析：手机版 @注解 + 桌面版 CommonJS 双重识别。 */
internal object LxScriptHeaders {
    private val fields = listOf("name", "description", "version", "author", "homepage")

    fun parse(script: String): LxScriptMetadata {
        require(script.isNotBlank()) { "脚本内容为空" }
        require(script.toByteArray(Charsets.UTF_8).size <= MAX_SCRIPT_BYTES) { "脚本超过 2 MB，无法导入" }
        if (isDesktopModule(script)) return parseDesktop(script)
        val header = script.take(16_384)
        val values = fields.associateWith { field ->
            Regex("""(?im)^\s*(?:/\*+|\*/?|//)?\s*@$field\s+([^\r\n*]+)""")
                .find(header)?.groupValues?.get(1)?.trim().orEmpty()
        }
        require(values["name"].orEmpty().isNotBlank()) { "缺少 @name，不是有效的 LX 自定义音源脚本" }
        return LxScriptMetadata(
            name = values["name"].orEmpty().clean(120),
            description = values["description"].orEmpty().clean(500),
            version = values["version"].orEmpty().clean(60),
            author = values["author"].orEmpty().clean(120),
            homepage = values["homepage"].orEmpty().clean(2048),
        )
    }

    private fun String.clean(maxLength: Int): String = trim()
        .filterNot { it.isISOControl() && it != '\n' && it != '\r' && it != '\t' }
        .take(maxLength)

    fun isDesktopModule(script: String): Boolean =
        script.contains("module.exports") && (script.contains("require(\"") || script.contains("require('"))

    private fun parseDesktop(script: String): LxScriptMetadata {
        fun field(name: String): String =
            Regex("""(?m)^\s*$name\s*:\s*["']([^"'\r\n]{1,200})["']""")
                .find(script)?.groupValues?.get(1)?.trim().orEmpty().clean(120)
        val name = field("platform").ifBlank { field("name") }
        require(name.isNotBlank()) { "缺少 @name，也不是能识别的 LX 桌面版插件（没有导出 platform 名）" }
        return LxScriptMetadata(
            name = name, description = field("description"), version = field("version"),
            author = field("author"), homepage = field("srcUrl"), desktop = true,
        )
    }
}

internal const val MAX_SCRIPT_BYTES = 2 * 1024 * 1024
