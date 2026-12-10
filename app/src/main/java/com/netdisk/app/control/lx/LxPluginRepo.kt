package com.netdisk.app.control.lx

import android.content.Context
import com.netdisk.app.bridge.PythonBridge
import com.netdisk.app.control.MusicTrack
import com.netdisk.app.core.OpResult
import kotlinx.coroutines.CancellationException
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.OkHttpClient
import okhttp3.Request
import java.security.MessageDigest
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.TimeUnit

/**
 * LX 音源插件门面（Step 3 建内核 / Step 4 加调度）：导入 → 建引擎 → init 能力表 → 取链。
 *
 * 插件源与 Python 七源是两条取链链，但 v0.2.31 起共用同一验活判据：取链后调 pan_shim.cmd_music_verify
 * （Range+帧头+Referer，单一真源），坏链换下一个插件，避免插件给假音频/404 直接进播放器。
 * smartUrl/bestUrlFor 实现插件优先、七源兜底由 MusicRepo 编排。
 * 三态诚实（B-02）：成功 Ok；明确失败 Err；环境/超时等无法判定走 Unknown。
 */
object LxPluginRepo {
    private var client: OkHttpClient? = null
    private val json = Json { ignoreUnknownKeys = true }
    private val engines = ConcurrentHashMap<String, LxEngineHandle>()

    @Synchronized
    private fun http(): OkHttpClient = client ?: OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(30, TimeUnit.SECONDS)
        .callTimeout(45, TimeUnit.SECONDS)
        .build().also { client = it }

    // ---------- 导入 ----------

    /** 智能导入（URL）：下载后按内容判定是订阅清单（JSON）还是单个脚本。返回给 UI 的逐条结果行。 */
    suspend fun importSmart(ctx: Context, url: String): OpResult<List<String>> {
        val body = when (val r = fetchBody(url, 1 * 1024 * 1024)) {
            is OpResult.Ok -> r.data
            is OpResult.Err -> return OpResult.Err(r.reason, r.retryable)
            is OpResult.Unknown -> return OpResult.Unknown(r.reason)
        }
        return importText(ctx, body, url)
    }

    /** 按内容判定导入：JSON 清单 or 单脚本。URL 导入与本地文件导入共用这一条判定链路。 */
    suspend fun importText(ctx: Context, text: String, sourceUrl: String = ""): OpResult<List<String>> {
        val head = text.trimStart().take(1)
        val looksJson = head == "{" || head == "["
        return if (looksJson && !text.take(600).contains("@name")) {
            importSubscription(ctx, sourceUrl.ifBlank { "local" }, text)
        } else when (val r = importScriptText(ctx, text, sourceUrl)) {
            is OpResult.Ok -> OpResult.Ok(listOf("✅ ${r.data.name} v${r.data.version} 导入成功"))
            is OpResult.Err -> OpResult.Err(r.reason, r.retryable)
            is OpResult.Unknown -> OpResult.Unknown(r.reason)
        }
    }

    /** 订阅清单导入：LX 格式 [{id,name,url}] / {"sources":[...]} / MusicFree {"plugins":[...]}（桌面插件同样支持）。 */
    private suspend fun importSubscription(ctx: Context, jsonUrl: String, body: String): OpResult<List<String>> {
        val items = runCatching { parseSubscription(body) }.getOrElse {
            return OpResult.Err("清单解析失败：${it.readableMessage()}", false)
        }
        if (items.isEmpty()) return OpResult.Err("清单里没有可导入的条目", false)
        val results = items.take(MAX_SUBSCRIPTION_ITEMS).mapIndexed { i, item ->
            when (val r = importScript(ctx, item.url)) {
                is OpResult.Ok -> "✅ ${r.data.name} v${r.data.version}"
                is OpResult.Err -> "✗ ${item.name}：${r.reason.take(70)}"
                is OpResult.Unknown -> "? ${item.name}：无法判定 ${r.reason.take(70)}"
            }
        }
        val extra = if (items.size > MAX_SUBSCRIPTION_ITEMS) "（清单共 ${items.size} 条，本轮取前 $MAX_SUBSCRIPTION_ITEMS 条）" else ""
        return OpResult.Ok(results + extra)
    }

    private fun parseSubscription(body: String): List<SubEntry> {
        val root = json.parseToJsonElement(body)
        val arr: JsonArray = when {
            root is JsonArray -> root
            root is JsonObject && root["sources"] is JsonArray -> root["sources"]!!.jsonArray
            root is JsonObject && root["plugins"] is JsonArray -> root["plugins"]!!.jsonArray
            else -> throw IllegalArgumentException("不是已知的订阅清单格式（sources/plugins/数组）")
        }
        return arr.mapNotNull { el ->
            val o = el as? JsonObject ?: return@mapNotNull null
            val url = o["url"]?.jsonPrimitive?.contentOrNull?.takeIf { it.startsWith("http") } ?: return@mapNotNull null
            val name = o["name"]?.jsonPrimitive?.contentOrNull
                ?: o["id"]?.jsonPrimitive?.contentOrNull ?: url.substringAfterLast('/').take(40)
            SubEntry(name, url)
        }
    }

    /** 下载单个脚本 → 导入。 */
    suspend fun importScript(ctx: Context, url: String, body: String? = null): OpResult<LxSourceRecord> {
        val script = body ?: when (val r = fetchBody(url, MAX_SCRIPT_BYTES + 1)) {
            is OpResult.Ok -> r.data
            is OpResult.Err -> return OpResult.Err(r.reason, r.retryable)
            is OpResult.Unknown -> return OpResult.Unknown(r.reason)
        }
        return importScriptText(ctx, script, url)
    }

    /** 脚本文本导入（URL 下载与本地文件共用）：头解析 → 落盘。 */
    suspend fun importScriptText(ctx: Context, script: String, sourceUrl: String = ""): OpResult<LxSourceRecord> {
        if (script.toByteArray(Charsets.UTF_8).size > MAX_SCRIPT_BYTES) {
            return OpResult.Err("脚本超过 2 MB，无法导入", false)
        }
        val meta = when (val r = inspect(script)) {
            is OpResult.Ok -> r.data
            is OpResult.Err -> return OpResult.Err("不是有效 LX 脚本：${r.reason.take(80)}", false)
            is OpResult.Unknown -> return OpResult.Unknown(r.reason)
        }
        // A1/C43-C45 静态可审计闸：不可审计脚本拒收（不静默导入）。C43 剥下发配置、C45 拒整体编码/反调试/eval。
        auditableCheck(script)?.let { return OpResult.Err("脚本不可审计，拒收：$it", false) }
        val id = script.sha256().take(12)
        val record = LxSourceRecord(
            id = id, name = meta.name, description = meta.description, version = meta.version,
            author = meta.author, homepage = meta.homepage, sourceUrl = sourceUrl, scriptHash = id,
            enabled = true, capabilities = emptyMap(), desktop = meta.desktop)
        LxPluginStore.upsert(ctx, record, script)
        engines.remove(id)?.close()   // 重导入新版本 → 旧引擎失效重建
        failedOpens.remove(id)
        return OpResult.Ok(record)
    }

    private suspend fun fetchBody(url: String, maxBytes: Int): OpResult<String> = try {
        val resp = http().newCall(Request.Builder().url(url)
            .header("User-Agent", "Mozilla/5.0 (Linux; Android 14) NetDiskApp/LXSource").build()).execute()
        resp.use {
            if (!it.isSuccessful) OpResult.Err("HTTP ${it.code}：$url", it.code >= 500)
            else {
                val bytes = it.body!!.byteStream().readLimited(maxBytes + 1)
                if (bytes.size > maxBytes) OpResult.Err("内容超过 ${maxBytes / 1024} KB 限制", false)
                else OpResult.Ok(bytes.toString(Charsets.UTF_8))
            }
        }
    } catch (e: CancellationException) {
        OpResult.Unknown("下载被取消")
    } catch (e: Throwable) {
        OpResult.Unknown("下载无法判定：${e.readableMessage().take(120)}")
    }

    // ---------- 引擎池 ----------

    /** 开引擎失败负缓存：id -> (过期时间戳, 结果)。静默型脚本 init 必超时（30s），负缓存避免每首歌都白等。 */
    private val failedOpens = ConcurrentHashMap<String, Pair<Long, OpResult<LxEngineHandle>>>()
    private const val FAILED_TTL_MS = 5 * 60_000L

    private suspend fun handleFor(ctx: Context, rec: LxSourceRecord): OpResult<LxEngineHandle> {
        engines[rec.id]?.let { if (!it.closed) return OpResult.Ok(it) }
        failedOpens[rec.id]?.let { (expireAt, cached) ->
            if (System.currentTimeMillis() < expireAt) return cached
        }
        val script = LxPluginStore.script(ctx, rec.id)
            ?: return OpResult.Err("脚本文件丢失，请重新导入", false)
        val result = open(ctx, rec.id, script)
        if (result is OpResult.Ok) {
            failedOpens.remove(rec.id)
            engines[rec.id] = result.data
            return OpResult.Ok(result.data)
        }
        failedOpens[rec.id] = Pair(System.currentTimeMillis() + FAILED_TTL_MS, result)
        return result
    }

    // ---------- 调度：插件优先取链 ----------

    /** 遍历启用的插件：找声明了该平台取链能力的，按档位尝试，首个直链胜出。
     *  onlyId 非空时只试该插件（线路切换用），失败不回落其它插件——回落由调用方决定。 */
    suspend fun bestUrlFor(ctx: Context, track: MusicTrack, quality: String = "auto",
                           onlyId: String? = null): OpResult<LxStream> {
        val enabled = LxPluginStore.list(ctx).filter { it.enabled && (onlyId == null || it.id == onlyId) }
        if (enabled.isEmpty()) return OpResult.Err(if (onlyId != null) "指定插件未启用或不存在" else "未启用 LX 插件", false)
        val key = LxPlatform.sourceKey(track.platform)
            ?: return OpResult.Err("LX 无 ${track.platform} 对应平台", false)
        val song = LxSong.from(track)
        var last: OpResult<LxStream> = OpResult.Err("无插件声明平台 $key", false)
        for (rec in enabled) {
            val h = when (val o = handleFor(ctx, rec)) {
                is OpResult.Ok -> o.data
                is OpResult.Err -> { last = OpResult.Err("插件「${rec.name}」：${o.reason}", true); continue }
                is OpResult.Unknown -> { last = OpResult.Unknown("插件「${rec.name}」：${o.reason}"); continue }
            }
            val cap = h.capabilities[key] ?: continue
            for (q in LxProtocol.attemptQualities(cap, quality).take(2)) {
                last = when (val r = h.url(key, q, song)) {
                    is OpResult.Ok -> {
                        // v0.2.31 验活接线：与 i Music 曲库共用判据，坏链（假音频/404）换下一个，不进播放器。
                        // 三态：确认坏链(ERR)→换源；无法判定(UNKNOWN)→放行（保守，避免误杀能播链）。
                        val v = verifyPluginUrl(r.data.url)
                        when (v.state) {
                            Verify.ALIVE -> return OpResult.Ok(r.data.copy(
                                plugin = rec.name,
                                ref = v.ref,                 // 验活回填的 Referer 透传给播放器防盗链
                            ))
                            Verify.DEAD -> OpResult.Err("插件「${rec.name}」取到坏链", true)
                            Verify.UNKNOWN -> return OpResult.Ok(r.data.copy(plugin = rec.name))
                        }
                    }
                    is OpResult.Err -> r
                    is OpResult.Unknown -> r
                }
            }
        }
        return last
    }

    /** 验活三态 + 回填的 Referer（对 pan_shim.cmd_music_verify 返回协议的本地映射）。 */
    private enum class Verify { ALIVE, DEAD, UNKNOWN }
    private data class VerifyResult(val state: Verify, val ref: String = "")

    private fun verifyPluginUrl(url: String): VerifyResult = when (val r = PythonBridge.call("pan_shim", "cmd_music_verify", url)) {
        // 门面三态都在 Ok.data 的首行协议里；Python 异常才走 Err/Unknown。
        is OpResult.Ok -> when {
            r.data.startsWith("OK|") -> {
                val parts = r.data.split("|", limit = 3)     // OK|<url>|<ref>
                VerifyResult(Verify.ALIVE, parts.getOrNull(2) ?: "")
            }
            r.data.startsWith("ERR|") -> VerifyResult(Verify.DEAD)      // ERR|dead = 确认坏链
            else -> VerifyResult(Verify.UNKNOWN)                        // UNKNOWN|... = 无法判定
        }
        is OpResult.Err -> VerifyResult(Verify.UNKNOWN)     // Python 执行异常：保守放行
        is OpResult.Unknown -> VerifyResult(Verify.UNKNOWN)
    }

    // ---------- 管理 ----------

    fun setEnabled(ctx: Context, id: String, enabled: Boolean): OpResult<Unit> {
        val rec = LxPluginStore.list(ctx).firstOrNull { it.id == id }
            ?: return OpResult.Err("插件不存在", false)
        LxPluginStore.upsert(ctx, rec.copy(enabled = enabled), null)
        if (!enabled) engines.remove(id)?.close()
        return OpResult.Ok(Unit)
    }

    fun remove(ctx: Context, id: String) {
        LxPluginStore.delete(ctx, id)
        engines.remove(id)?.close()
    }

    private data class SubEntry(val name: String, val url: String)

    private fun String.sha256(): String =
        MessageDigest.getInstance("SHA-256").digest(toByteArray(Charsets.UTF_8))
            .joinToString("") { "%02x".format(it) }

    /**
     * A1/C43-C45 静态可审计闸：返回拒收原因（null=可读放行）。
     * C43 下发配置特征、C45 整体编码/eval/反调试。命中即拒收、不静默导入（判据 b）。
     * 注意只查代码特征，不查正常注释/文档，避免误杀。
     */
    private fun auditableCheck(script: String): String? {
        val code = script.substringBefore("//@ sourceMappingURL")
        val banned = listOf("updateUrl", "SERVER_SCRIPT_CONFIG", "signSalt", "fingerprint", "apiUrl")
        val hit = banned.firstOrNull { code.contains(it, ignoreCase = true) }
        if (hit != null) return "含下发配置特征 $hit（C43/C44）"
        if (Regex("""\beval\s*\(""").containsMatchIn(code) || Regex("""\bFunction\s*\(""").containsMatchIn(code))
            return "含动态执行 eval/Function（C45）"
        // 整体 base64 主体：单行超长且高熵（≥2000 连续无空格 base64 串）视为不可审计
        if (Regex("""[A-Za-z0-9+/=]{2000,}""").containsMatchIn(code)) return "疑似整体编码主体（C45）"
        return null
    }

    private const val MAX_SUBSCRIPTION_ITEMS = 10

    /** 解析脚本头元数据（只读、不执行）。 */
    fun inspect(script: String): OpResult<LxScriptMetadata> = try {
        OpResult.Ok(LxScriptHeaders.parse(script))
    } catch (e: Throwable) {
        OpResult.Err(e.readableMessage(), false)
    }

    /**
     * 建引擎并初始化，返回能力表。引擎句柄由调用方持有并在用完 close()。
     * 手机版走 LX 事件协议（LxScriptEngine），桌面版 CommonJS 走独立宿主（LxDesktopEngine），
     * 两条链对外统一成 LxEngine；取链后由 bestUrlFor 走同一个验活/换源判据（v0.2.32）。
     */
    suspend fun open(
        ctx: Context,
        sourceId: String,
        script: String,
    ): OpResult<LxEngineHandle> {
        val meta = when (val r = inspect(script)) {
            is OpResult.Ok -> r.data
            is OpResult.Err -> return OpResult.Err(r.reason, r.retryable)
            is OpResult.Unknown -> return OpResult.Unknown(r.reason)
        }
        return try {
            val engine: LxEngine
            val caps: Map<String, LxCapability>
            if (meta.desktop) {
                val desktop = LxDesktopEngine(ctx, sourceId, meta, script, http())
                caps = desktop.start()
                engine = desktop
            } else {
                val mobile = LxScriptEngine(ctx, sourceId, meta, script, http())
                caps = mobile.start()
                engine = mobile
            }
            OpResult.Ok(LxEngineHandle(sourceId, meta, engine, caps))
        } catch (e: Throwable) {
            OpResult.Unknown("引擎初始化无法判定：${e.readableMessage()}")
        }
    }

    /** 引擎句柄：取链 + 关闭。 */
    class LxEngineHandle(
        val sourceId: String,
        val metadata: LxScriptMetadata,
        private val engine: LxEngine,
        val capabilities: Map<String, LxCapability>,
    ) {
        /** 引擎是否已关闭（供池化判断重建）。 */
        val closed: Boolean get() = engine.isClosed
        /** 指定平台取链；quality=null 让脚本自选。musicInfo 三形态依次重试，参数校验严的脚本也有机会命中。 */
        suspend fun url(source: String, quality: String?, song: LxSong): OpResult<LxStream> {
            if (engine.isClosed) return OpResult.Err("引擎已关闭", false)
            if (source !in capabilities) return OpResult.Err("脚本未声明平台 $source", false)
            var last: OpResult<LxStream> = OpResult.Err("未尝试", false)
            for (v in 0 until LxProtocol.MUSIC_INFO_VARIANTS) {
                last = try {
                    val u = engine.musicUrl(source, quality, song, v)
                    if (!u.startsWith("http://") && !u.startsWith("https://")) {
                        OpResult.Unknown("脚本返回非 HTTP 地址：${u.take(80)}")
                    } else {
                        val ext = u.substringBefore('?').substringAfterLast('.', "m3u8").lowercase().take(8)
                        return OpResult.Ok(LxStream(u, quality ?: "auto", ext))
                    }
                } catch (e: CancellationException) {
                    return OpResult.Unknown("取链被取消")
                } catch (e: Throwable) {
                    OpResult.Unknown("取链无法判定：${e.readableMessage()}")
                }
            }
            return last
        }

        fun close() = engine.close()
    }
}
