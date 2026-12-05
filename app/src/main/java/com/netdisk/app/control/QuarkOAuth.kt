package com.netdisk.app.control

import com.netdisk.app.bridge.PythonBridge
import com.netdisk.app.core.OpResult

/**
 * 夸克/UC 官方开放平台 OAuth 门面（403 根治）。
 *
 * 根因：网页 Cookie 取链成功，但 CDN 下载只认开放平台签发的
 * x_pan_client_id + x_pan_access_token Cookie（缺省 412/403）。
 * 链路：begin 创建授权会话 → 浏览器打开 authorize_page_url → 用户授权
 * → poll 轮询拿 agent_auth_code → token 换 token 落私有 0600 文件。
 *
 * 三态诚实：沙箱无真实账号，端到端授权 + 下载须真机验证；本门面只做
 * 字符串分派与判帧，不宣称"已根治"。凭证与网页 Cookie 分开存储，
 * 授权失败时 Python 侧自动降级网页 Cookie 路线，不影响既有功能。
 */
sealed class OAuthState {
    data class Begin(val url: String, val pageCode: String) : OAuthState()
    object Waiting : OAuthState()
    data class Code(val aac: String) : OAuthState()
    data class Failed(val reason: String) : OAuthState()
}

object QuarkOAuth {
    /** ① 创建授权会话：BEGIN|url|page_code / ERR。 */
    fun begin(plat: String): OAuthState = when (val r = PythonBridge.call("quark_openapi", "cmd_quark_oauth_begin", plat)) {
        is OpResult.Ok -> {
            val d = r.data.trim()
            val parts = d.split("|", limit = 3)
            if (d.startsWith("BEGIN|") && parts.size >= 3) OAuthState.Begin(parts[1], parts[2])
            else OAuthState.Failed(d.removePrefix("ERR|").ifBlank { "授权会话创建异常" })
        }
        is OpResult.Err -> OAuthState.Failed(r.reason)
        is OpResult.Unknown -> OAuthState.Failed(r.reason)
    }

    /** ② 轮询授权结果：OK|aac / WAIT| / ERR。 */
    fun poll(pageCode: String, plat: String): OAuthState = when (val r = PythonBridge.call("quark_openapi", "cmd_quark_oauth_poll", pageCode, plat)) {
        is OpResult.Ok -> {
            val d = r.data.trim()
            when {
                d.startsWith("OK|") -> OAuthState.Code(d.removePrefix("OK|"))
                d.startsWith("WAIT|") -> OAuthState.Waiting
                d.startsWith("ERR|") -> OAuthState.Failed(d.removePrefix("ERR|"))
                else -> OAuthState.Waiting
            }
        }
        is OpResult.Err -> OAuthState.Waiting  // 网络抖动不打断轮询，靠超时上限兜底
        is OpResult.Unknown -> OAuthState.Waiting
    }

    /** ③ aac 换 token 并落库：ok / ERR（Ok 内容 ERR| 需二次判帧）。 */
    fun exchange(aac: String, plat: String): OpResult<String> {
        val r = PythonBridge.call("quark_openapi", "cmd_quark_oauth_token", aac, plat)
        return if (r is OpResult.Ok && r.data.trim().startsWith("ERR|"))
            OpResult.Err(r.data.trim().removePrefix("ERR|"), false)
        else r
    }

    /** 本地 token 状态：yes|user|剩余秒 / expired / no。 */
    fun status(plat: String): String =
        (PythonBridge.call("quark_openapi", "cmd_quark_oauth_status", plat) as? OpResult.Ok)?.data?.trim().orEmpty()

    /** 清除官方授权（不动网页 Cookie）。 */
    fun clear(plat: String): OpResult<String> =
        PythonBridge.call("quark_openapi", "cmd_quark_oauth_clear", plat)
}
