package com.netdisk.app.im

import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

/**
 * UserSig 云端签发客户端。
 *
 * 密钥（IM SecretKey）只存在腾讯云 SCF 云函数环境变量里，永不进 APK。
 * App 启动时拿本地生成的匿名 userID 换一张 UserSig（7 天有效），
 * 再用 SDKAppID + userID + userSig 登录 TIM。
 *
 * 云函数地址由 SCF「函数 URL」提供（API 网关已停售，2025-06-30）。
 * 注意：函数 URL 会把 query key 全转小写，服务端已做大小写兼容。
 */
object UserSigClient {
    const val SDK_APP_ID = 1600175111

    /** 云函数函数 URL（公网、匿名、永久不变） */
    private const val ENDPOINT = "https://1540733190-k8c5jd058x.ap-guangzhou.tencentscf.com/"

    /** 与云函数环境变量 APP_TOKEN 一致；仅用于接口鉴权，不是 SecretKey */
    private const val APP_TOKEN = "nk7602usig2026x9km"

    data class Sig(val sdkAppId: Int, val userID: String, val userSig: String)

    sealed class Result {
        data class Ok(val sig: Sig) : Result()
        data class Err(val msg: String) : Result()
    }

    /** IO 线程调用，勿在主线程。 */
    fun fetch(userID: String): Result = runCatching {
        require(userID.isNotBlank() && userID.all { it.isLetterOrDigit() }) { "userID 只能字母数字" }
        val url = "$ENDPOINT?appToken=$APP_TOKEN&userID=$userID"
        val conn = URL(url).openConnection() as HttpURLConnection
        conn.requestMethod = "GET"
        conn.connectTimeout = 10_000
        conn.readTimeout = 10_000
        val code = conn.responseCode
        val text = (if (code in 200..299) conn.inputStream else conn.errorStream)
            .bufferedReader().use { it.readText() }
        conn.disconnect()
        if (code !in 200..299) return@runCatching Result.Err("签发失败 HTTP $code: ${text.take(80)}")
        val j = JSONObject(text)
        Result.Ok(Sig(j.optInt("sdkAppID"), j.optString("userID"), j.optString("userSig")))
    }.getOrElse { Result.Err("签发异常: ${it.message}") }
}
