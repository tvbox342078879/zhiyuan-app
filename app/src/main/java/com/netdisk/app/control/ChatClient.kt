package com.netdisk.app.control

import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.runBlocking

/**
 * 广场群聊历史客户端（v0.7.68 零 token）。
 *
 * 走账号云函数 signer 的 action=chat，与账号系统同一端点、同一把服务端 GH_PAT：
 * 用户零 token（历史不再依赖本机 GitHub token），账号+hash 自证登录态门槛。
 * - list：全员可读（免登录），拉全员共享历史
 * - append：需登录（account+hash），写一条到服务端 board/chat/
 * 网络/业务失败抛异常交调用方 fail-closed，不吞成空。
 */
object ChatClient {
    private const val ENDPOINT = "https://1540733190-ft53p2ehtn.ap-guangzhou.tencentscf.com"

    class ChatException(val code: Int, message: String) : Exception(message)

    data class ChatMsg(val from: String, val text: String, val ts: Long)

    private fun enc(s: String) = URLEncoder.encode(s, "UTF-8")

    /** 只读：GET query（list 免登录）。 */
    private fun callGet(vararg kv: String): Any? {
        val sb = StringBuilder(ENDPOINT).append("?action=chat")
        var i = 0
        while (i + 1 < kv.size) { sb.append('&').append(enc(kv[i])).append('=').append(enc(kv[i + 1])); i += 2 }
        return request("GET", sb.toString(), null)
    }

    /** 写：POST body（hash 不进 URL）。 */
    private fun callPost(vararg kv: String): Any? {
        val body = JSONObject()
        var i = 0
        while (i + 1 < kv.size) { body.put(kv[i], kv[i + 1]); i += 2 }
        return request("POST", ENDPOINT + "?action=chat", body.toString())
    }

    private fun request(method: String, url: String, bodyJson: String?): Any? = runBlocking(Dispatchers.IO) {
        val conn = URL(url).openConnection() as HttpURLConnection
        conn.requestMethod = method
        if (bodyJson != null) {
            conn.doOutput = true
            conn.setRequestProperty("Content-Type", "application/json; charset=utf-8")
        }
        conn.connectTimeout = 8000
        conn.readTimeout = 12000
        try {
            if (bodyJson != null) conn.outputStream.use { it.write(bodyJson.toByteArray(Charsets.UTF_8)) }
            val status = conn.responseCode
            val stream = if (status in 200..299) conn.inputStream else (conn.errorStream ?: conn.inputStream)
            val text = BufferedReader(InputStreamReader(stream, "UTF-8")).use { it.readText() }
            val root = JSONObject(text)
            val code = root.optInt("code", -1)
            if (code != 200) throw ChatException(code, root.optString("msg"))
            root.opt("data")
        } finally {
            conn.disconnect()
        }
    }

    /** 本地会话账号+hash，未登录返回 null（append 需要）。 */
    private fun self(ctx: android.content.Context): Pair<String, String>? {
        val a = AccountStore.account(ctx)
        val h = AccountStore.hash(ctx)
        return if (a.isBlank() || h.isBlank()) null else a to h
    }

    /** 全员历史，ts 正序；网络/业务失败抛（fail-closed 不吞空）。 */
    fun list(limit: Int = 100): List<ChatMsg> {
        val data = callGet("op", "list", "limit", limit.toString()) as? JSONObject
            ?: throw ChatException(-1, "历史结构异常")
        val arr = data.optJSONArray("msgs") ?: throw ChatException(-1, "历史缺 msgs 字段")
        return (0 until arr.length()).mapNotNull { i ->
            val j = arr.optJSONObject(i) ?: return@mapNotNull null
            ChatMsg(j.optString("from"), j.optString("text"), j.optLong("ts"))
        }
    }

    /** 写一条；需登录，未登录抛 401。 */
    fun append(ctx: android.content.Context, from: String, text: String, ts: Long) {
        val (a, h) = self(ctx) ?: throw ChatException(401, "请先登录")
        callPost("op", "append", "account", a, "hash", h, "from", from,
            "text", text, "ts", ts.toString())
    }
}
