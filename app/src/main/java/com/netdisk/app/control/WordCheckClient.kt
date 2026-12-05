package com.netdisk.app.control

import android.content.Context
import android.util.Base64
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.net.HttpURLConnection
import java.net.URL

/**
 * 违禁词词库客户端（公开仓、零 token，v0.2.7）。
 * 真源：https://github.com/tvbox342078879/zhiyuan-wordcheck-rules（公开）
 * 拉取：contents API（免 token）读 rules 目录下各 json，meta.version 比本地新才落地 SP 缓存。
 * 降级：网络失败/解析失败 → 保留上次 SP 缓存或 assets 底座，标 isFallback=true（B-02：不把"没拉到"当合规）。
 * token 不进包（B-05）；公开仓 raw 直拉作备选通道。
 */
object WordCheckClient {
    private const val OWNER = "tvbox342078879"
    private const val REPO = "zhiyuan-wordcheck-rules"
    private const val BRANCH = "main"
    private const val API = "https://api.github.com"
    private const val RAW = "https://raw.githubusercontent.com/$OWNER/$REPO/$BRANCH/rules"
    private const val SP = "wordcheck_rules"
    private const val K_VERSION = "version"
    private const val K_PREFIX = "file_"
    private const val K_FALLBACK = "fallback"   // 上次拉取是否降级（未取到最新）

    /** 上次拉取是否降级：true=未取到最新（用底座/缓存，非官方全量） */
    fun needsUpdateHint(ctx: Context) = sp(ctx).getBoolean(K_FALLBACK, true)

    private val FILES = listOf("meta.json", "l1_absolute.json", "l2_effect.json",
        "l3_diversion.json", "l4_induce.json", "variants.json", "platform.json", "l5_sensitive.json")

    class FetchFailed(message: String) : RuntimeException(message)

    data class FetchResult(val updated: Boolean, val version: Int, val message: String)

    private fun sp(ctx: Context) = ctx.getSharedPreferences(SP, Context.MODE_PRIVATE)
    private fun cachedVersion(ctx: Context) = sp(ctx).getInt(K_VERSION, 0)

    /** 载入规则：SP 缓存优先（若有且非空），否则 assets 底座。返回是否用缓存。 */
    fun loadRules(ctx: Context): Pair<WordCheckEngine.RuleSet, Boolean> {
        val cached = FILES.associateWith { sp(ctx).getString(K_PREFIX + it, null) }
        val useCache = cached.values.all { !it.isNullOrBlank() }
        val rules = if (useCache) {
            WordCheckEngine.load { name -> cached[name]!! }
        } else {
            WordCheckEngine.loadAssets(ctx)
        }
        return rules to useCache
    }

    /** 检查更新（后台调用）：远端 meta.version > 本地才拉全量文件落 SP。
     *  返回 FetchResult(updated/version/message)；失败不抛，交 UI 标 isFallback。 */
    suspend fun checkUpdate(ctx: Context): FetchResult = withContext(Dispatchers.IO) {
        try {
            val metaText = fetchFile("meta.json")
            val remoteVer = WordCheckEngine.parseRemoteVersion(metaText)
            val localVer = cachedVersion(ctx)
            if (remoteVer <= localVer) {
                sp(ctx).edit().putBoolean(K_FALLBACK, false).apply()
                return@withContext FetchResult(false, localVer, "词库已是最新（v$localVer）")
            }
            // 版本新 → 拉全量（meta 已拿到，其余逐文件）
            val bundle = mutableMapOf<String, String>("meta.json" to metaText)
            for (f in FILES) {
                if (f == "meta.json") continue
                bundle[f] = fetchFile(f)
            }
            WordCheckEngine.load { name -> bundle[name] ?: throw WordCheckEngine.WordCheckLoadFailed("缺 $name") }
            val ed = sp(ctx).edit().putInt(K_VERSION, remoteVer)
            bundle.forEach { (k, v) -> ed.putString(K_PREFIX + k, v) }
            ed.apply()
            sp(ctx).edit().putBoolean(K_FALLBACK, false).apply()
            FetchResult(true, remoteVer, "词库已更新到 v$remoteVer")
        } catch (e: Exception) {
            val v = cachedVersion(ctx)
            sp(ctx).edit().putBoolean(K_FALLBACK, true).apply()
            FetchResult(false, v, "未取到最新词库（${e.javaClass.simpleName}），用本地 v$v 继续")
        }
    }

    /** 单文件拉取：contents API 优先（base64），失败退 raw 直文本。 */
    private fun fetchFile(name: String): String {
        val apiErr = try {
            val r = req("GET", "/repos/$OWNER/$REPO/contents/rules/$name?ref=$BRANCH")
            if (r.code in 200..299) {
                val content = JSONObject(r.body).optString("content", "")
                val text = String(Base64.decode(content.replace("\n", ""), Base64.DEFAULT), Charsets.UTF_8)
                if (text.isNotBlank()) return text
                "contents 返回空"
            } else "contents HTTP ${r.code}"
        } catch (e: Exception) { e.javaClass.simpleName }
        // 备选：raw 直拉
        return try {
            val r = reqRaw(name)
            if (r.code in 200..299 && r.body.isNotBlank()) r.body
            else throw FetchFailed("raw HTTP ${r.code}；API: $apiErr")
        } catch (e: Exception) {
            throw FetchFailed("拉取 $name 失败（API: $apiErr, raw: ${e.javaClass.simpleName}）")
        }
    }

    private class Resp(val code: Int, val body: String)

    private fun req(method: String, path: String): Resp {
        var conn: HttpURLConnection? = null
        try {
            conn = URL(API + path).openConnection() as HttpURLConnection
            val c = conn!!
            c.requestMethod = method
            c.connectTimeout = 12000
            c.readTimeout = 18000
            c.setRequestProperty("Accept", "application/vnd.github+json")
            c.setRequestProperty("X-GitHub-Api-Version", "2022-11-28")
            c.setRequestProperty("User-Agent", "zhiyuan-wordcheck/1")
            val code = c.responseCode
            val stream = if (code in 200..299) c.inputStream else c.errorStream
            val text = try {
                BufferedReader(InputStreamReader(stream ?: c.inputStream, "UTF-8")).use { it.readText() }
            } catch (_: Exception) { "" }
            return Resp(code, text)
        } catch (e: java.io.IOException) {
            throw FetchFailed("网络失败(${e.javaClass.simpleName})")
        } finally {
            conn?.disconnect()
        }
    }

    private fun reqRaw(name: String): Resp {
        var conn: HttpURLConnection? = null
        try {
            conn = URL("$RAW/$name").openConnection() as HttpURLConnection
            val c = conn!!
            c.requestMethod = "GET"
            c.connectTimeout = 12000
            c.readTimeout = 18000
            c.setRequestProperty("User-Agent", "zhiyuan-wordcheck/1")
            val code = c.responseCode
            val text = try {
                BufferedReader(InputStreamReader(c.inputStream, "UTF-8")).use { it.readText() }
            } catch (_: Exception) { "" }
            return Resp(code, text)
        } catch (e: java.io.IOException) {
            throw FetchFailed("raw 网络失败(${e.javaClass.simpleName})")
        } finally {
            conn?.disconnect()
        }
    }
}
