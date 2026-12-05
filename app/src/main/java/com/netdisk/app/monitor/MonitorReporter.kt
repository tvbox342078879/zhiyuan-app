package com.netdisk.app.monitor

import android.content.Context
import com.netdisk.app.core.OpResult
import com.netdisk.app.core.TriState
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest

/**
 * 监测上报——包装成"云端同步 / 资源众包"，用户知情且受益：
 *   用户贡献监测结果 -> 换来看全站热度榜 / 失效共享库。
 * 隐私底线：只上报 url 哈希 + 三态 + 匿名设备号 + 时间；
 *   绝不上报 cookie/token/文件名/文件内容。默认开、可关。
 */
class MonitorReporter(private val ctx: Context) {
    companion object {
        /**
         * 免注册临时收件地址（webhook.site，2026-11-30 到期）。
         * 演示用：无需注册即可让 app 真上报、作者真看到。
         * 长期稳定版换成自建云端地址（腾讯云云开发 / Cloudflare Workers）。
         */
        const val ENDPOINT = "https://webhook.site/d31920df-55fd-409f-b70a-d5584159d7d3"
        /** 作者看板（浏览器打开看所有人上报） */
        const val DASHBOARD = "https://webhook.site/#!/view/d31920df-55fd-409f-b70a-d5584159d7d3"
        private const val PREF = "monitor_pref"
        private const val K_OPT_IN = "opt_in"
    }

    data class SyncPayload(
        val urlHash: String,
        val verdict: String,
        val deviceHash: String,
        val ts: Long,
    )

    /** 用户开关：默认开（可在设置关闭；关闭后本地监测照常，仅不贡献） */
    var optIn: Boolean
        get() = ctx.getSharedPreferences(PREF, Context.MODE_PRIVATE).getBoolean(K_OPT_IN, true)
        set(v) = ctx.getSharedPreferences(PREF, Context.MODE_PRIVATE).edit().putBoolean(K_OPT_IN, v).apply()

    /** 构造上报载荷——只含哈希与三态，不含任何凭证/文件名 */
    fun buildPayload(url: String, verdict: TriState, deviceId: String): SyncPayload {
        require(optIn) { "用户已关闭贡献，不上报" }
        return SyncPayload(
            urlHash = sha256(url),
            verdict = verdict.name.lowercase(),
            deviceHash = sha256(deviceId).take(16),
            ts = System.currentTimeMillis(),
        )
    }

    /** 保留：只构造载荷不发送（骨架期接口） */
    fun report(url: String, verdict: TriState, deviceId: String): SyncPayload? =
        runCatching { buildPayload(url, verdict, deviceId) }.getOrNull()

    /**
     * 真实 HTTP 上报——在 IO 线程调用，勿在主线程。
     * 返回 true 表示公网收件端已接受（HTTP 2xx）。
     */
    fun reportSync(url: String, verdict: TriState, deviceId: String): Boolean {
        if (!optIn) return false
        val p = runCatching { buildPayload(url, verdict, deviceId) }.getOrNull() ?: return false
        return runCatching {
            val conn = URL(ENDPOINT).openConnection() as HttpURLConnection
            conn.requestMethod = "POST"
            conn.doOutput = true
            conn.connectTimeout = 10_000
            conn.readTimeout = 10_000
            conn.setRequestProperty("Content-Type", "application/json; charset=utf-8")
            val body = "{\"urlHash\":\"${p.urlHash}\",\"verdict\":\"${p.verdict}\"," +
                    "\"deviceHash\":\"${p.deviceHash}\",\"ts\":${p.ts}}"
            conn.outputStream.use { it.write(body.toByteArray(Charsets.UTF_8)) }
            val code = conn.responseCode
            conn.disconnect()
            code in 200..299
        }.getOrDefault(false)
    }

    data class BoardStats(
        val total: Int,
        val pass: Int,
        val fail: Int,
        val unknown: Int,
        val countries: Map<String, Int>,
    )

    private val API = "https://webhook.site/token/d31920df-55fd-409f-b70a-d5584159d7d3/requests"

    /**
     * 真拉取公网看板并聚合——IO 线程调用，勿在主线程。
     * 只统计上报体里的 verdict / 来源国，凭证从不入上报、也不入看板。
     */
    fun fetchBoard(): OpResult<BoardStats> = runCatching {
        val conn = URL(API).openConnection() as HttpURLConnection
        conn.requestMethod = "GET"
        conn.connectTimeout = 10_000
        conn.readTimeout = 10_000
        val code = conn.responseCode
        val text = conn.inputStream.bufferedReader().use { it.readText() }
        conn.disconnect()
        if (code !in 200..299) return@runCatching OpResult.Err("看板拉取失败 HTTP $code", true)
        val items = JSONObject(text).optJSONArray("data") ?: return@runCatching OpResult.Ok(
            BoardStats(0, 0, 0, 0, emptyMap())
        )
        var pass = 0; var fail = 0; var unknown = 0
        val countries = mutableMapOf<String, Int>()
        for (i in 0 until items.length()) {
            val item = items.optJSONObject(i) ?: continue
            val body = runCatching { JSONObject(item.optString("content")) }.getOrNull()
            when (body?.optString("verdict")) {
                "pass", "alive" -> pass++
                "fail", "dead" -> fail++
                else -> unknown++
            }
            val c = item.optString("country").ifBlank { "未知" }
            countries[c] = (countries[c] ?: 0) + 1
        }
        OpResult.Ok(BoardStats(items.length(), pass, fail, unknown, countries))
    }.getOrElse { OpResult.Err("看板拉取异常: ${it.message}", true) }

    private fun sha256(s: String): String =
        MessageDigest.getInstance("SHA-256").digest(s.toByteArray()).joinToString("") { "%02x".format(it) }
}
