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
 * 云端签名服务客户端（作者签发授权码 + 台账）。
 * 安全约定：token 只作为方法参数传入，用后即弃——不写字段、不落盘、不记住。
 * 服务端 signer HTTP 返回码：code=200 成功，401 未授权，其它为错误。
 */
object SignClient {
    private const val ENDPOINT = "https://1540733190-ft53p2ehtn.ap-guangzhou.tencentscf.com"

    data class SignResult(val ok: Boolean, val code: String = "", val msg: String = "")
    data class Record(val device: String, val role: String, val plan: String,
                      val caller: String, val ts: Long)

    private fun enc(s: String) = URLEncoder.encode(s, "UTF-8")

    /** 统一 GET，返回根 JSONObject；网络异常抛给调用方转成提示 */
    private fun get(vararg kv: String): JSONObject {
        val sb = StringBuilder(ENDPOINT).append("?")
        var i = 0
        while (i + 1 < kv.size) {
            if (i > 0) sb.append('&')
            sb.append(enc(kv[i])).append('=').append(enc(kv[i + 1]))
            i += 2
        }
        return runBlocking(Dispatchers.IO) {
            val conn = URL(sb.toString()).openConnection() as HttpURLConnection
            conn.requestMethod = "GET"
            conn.connectTimeout = 15000
            conn.readTimeout = 20000
            try {
                val status = conn.responseCode
                val stream = if (status in 200..299) conn.inputStream else (conn.errorStream ?: conn.inputStream)
                val text = BufferedReader(InputStreamReader(stream, "UTF-8")).use { it.readText() }
                JSONObject(text)
            } finally {
                conn.disconnect()
            }
        }
    }

    /** 统一 POST：参数进 body，hash 等凭据不进 URL（治 GET query 明文泄露）；返回根 JSONObject。 */
    private fun post(vararg kv: String): JSONObject {
        val body = JSONObject()
        var i = 0
        while (i + 1 < kv.size) { body.put(kv[i], kv[i + 1]); i += 2 }
        return runBlocking(Dispatchers.IO) {
            val conn = URL(ENDPOINT).openConnection() as HttpURLConnection
            conn.requestMethod = "POST"
            conn.doOutput = true
            conn.setRequestProperty("Content-Type", "application/json; charset=utf-8")
            conn.connectTimeout = 15000
            conn.readTimeout = 20000
            try {
                conn.outputStream.use { it.write(body.toString().toByteArray(Charsets.UTF_8)) }
                val status = conn.responseCode
                val stream = if (status in 200..299) conn.inputStream else (conn.errorStream ?: conn.inputStream)
                val text = BufferedReader(InputStreamReader(stream, "UTF-8")).use { it.readText() }
                JSONObject(text)
            } finally {
                conn.disconnect()
            }
        }
    }

    /** 签发（作者号免口令）：账号+hash 自证，服务端查账本 role==AUTHOR 放行。
     *  plan 支持 month/quarter/year/permanent/trial（体验24h，仅 TRIAL 角色）。 */
    fun sign(account: String, hash: String, device: String, role: String, plan: String, caller: String): SignResult = try {
        val root = post("account", account, "hash", hash, "device", device,
            "role", role, "plan", plan, "caller", caller)
        when (root.optInt("code")) {
            200 -> {
                val code = root.optJSONObject("data")?.optString("code") ?: ""
                if (code.isNotBlank()) SignResult(true, code, "签发成功")
                else SignResult(false, msg = "服务端未返回授权码")
            }
            401 -> SignResult(false, msg = "账号或密码错误，请重新登录")
            403 -> SignResult(false, msg = "仅作者号可签发授权码")
            404 -> SignResult(false, msg = "账号不存在")
            409 -> SignResult(false, msg = root.optString("msg").ifBlank { "该设备已领过体验，不可重复领取" })
            429 -> SignResult(false, msg = "操作太频繁，请稍后再试")
            else -> SignResult(false, msg = root.optString("msg").ifBlank { "签发失败" })
        }
    } catch (e: Exception) {
        SignResult(false, msg = "网络错误：${e.message ?: "无法连接"}")
    }

    /** 台账：返回近 100 条签发记录；口令错误返回空并交由调用方提示 */
    fun list(token: String): List<Record> {
        val root = get("token", token, "action", "list")
        if (root.optInt("code") != 200) return emptyList()
        val arr: JSONArray = root.optJSONObject("data")?.optJSONArray("records") ?: return emptyList()
        return (0 until arr.length()).mapNotNull { i ->
            val j = arr.optJSONObject(i) ?: return@mapNotNull null
            Record(
                device = j.optString("device"),
                role = j.optString("role"),
                plan = j.optString("plan"),
                caller = j.optString("caller"),
                ts = j.optLong("ts"),
            )
        }
    }
}
