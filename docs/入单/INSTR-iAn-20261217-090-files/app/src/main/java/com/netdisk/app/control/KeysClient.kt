package com.netdisk.app.control

import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder

/**
 * 冷启动签发（v0.2.64 · 挂 D-26 附八）。
 *
 * 用途：作者在 App 里点一下，得到一行「冷启动口令」，复制发给客户/施工方；
 * 对方把那一行发给自己的模型（或直接执行），自己取包、换钥匙、接入，全程不用再找作者要东西。
 *
 * 鉴权：签发口令（服务端 ISSUE_TOKEN，短口令，不落盘、不进仓、不写进 APK）。
 * 票一次性、绑项目、默认 72 小时；永久票换出的钥匙不受到期约束（停手/名单/版本仍管）。
 */
object KeysClient {
    private const val ENDPOINT = "https://1540733190-1ls5kvnxob.ap-guangzhou.tencentscf.com"

    class IssueException(val code: Int, message: String) : Exception(message)

    data class Ticket(
        val ticket: String,
        val proj: String,
        val permanent: Boolean,
        val hours: Int,
        val say: String,
        val cmd: String,
    )

    private fun enc(s: String) = URLEncoder.encode(s, "UTF-8")

    fun issue(pass: String, proj: String, permanent: Boolean, hours: Int): Ticket {
        val sb = StringBuilder(ENDPOINT).append("?action=issue_ui")
            .append("&token=").append(enc(pass))
            .append("&proj=").append(enc(proj))
            .append("&permanent=").append(if (permanent) "1" else "0")
            .append("&hours=").append(hours)
        val conn = (URL(sb.toString()).openConnection() as HttpURLConnection).apply {
            requestMethod = "GET"
            connectTimeout = 12000
            readTimeout = 12000
        }
        try {
            val code = conn.responseCode
            val body = if (code in 200..299) conn.inputStream else conn.errorStream
            val txt = body?.bufferedReader()?.use(BufferedReader::readText) ?: ""
            if (code !in 200..299) {
                val msg = runCatching { JSONObject(txt).optString("msg") }.getOrDefault("HTTP $code")
                throw IssueException(code, msg)
            }
            val d = JSONObject(txt).getJSONObject("data")
            return Ticket(
                ticket = d.optString("ticket"),
                proj = d.optString("proj"),
                permanent = d.optBoolean("permanent"),
                hours = d.optInt("expires_in_hours", hours),
                say = d.optString("say"),
                cmd = d.optString("cmd"),
            )
        } finally {
            conn.disconnect()
        }
    }
}
