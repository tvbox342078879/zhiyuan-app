package com.netdisk.app.control

import com.netdisk.app.bridge.PythonBridge
import com.netdisk.app.core.OpResult

/**
 * CAS 扫码授权门面（竞品公开实现同款协议）：调 pan_shim 的 cmd_cas_begin/poll/exchange。
 * 链路：begin 拿二维码URL → 用户用官方App扫码确认 → poll 轮询票据 → exchange 用票据换登录态落库。
 * 三态诚实：未扫码=WAIT，票据=TICKET，失败=ERR，登录态写入由 Python 侧保证只认 __pus。
 */
sealed class CasState {
    data class Qr(val url: String, val token: String) : CasState()
    object Waiting : CasState()
    data class Ticket(val ticket: String) : CasState()
    data class Failed(val reason: String) : CasState()
}

object CasAuth {
    /** ① 生成二维码：返回扫码 URL + token；失败 ERR。 */
    fun begin(platform: String): CasState = when (val r = PythonBridge.call("pan_shim", "cmd_cas_begin", platform)) {
        is OpResult.Ok -> {
            val d = r.data.trim()
            // limit=3：百度 token 形如 "sign|BAIDUID"，不能把 BAIDUID 截断丢掉
            val parts = d.split("|", limit = 3)
            if (d.startsWith("QR|") && parts.size >= 3) CasState.Qr(parts[1], parts[2])
            else CasState.Failed(d.removePrefix("ERR|").ifBlank { "二维码生成异常" })
        }
        is OpResult.Err -> CasState.Failed(r.reason)
        is OpResult.Unknown -> CasState.Failed(r.reason)
    }

    /** ③ 轮询票据：WAIT=继续轮 / TICKET=去换登录态 / ERR=停。 */
    fun poll(platform: String, token: String): CasState = when (val r = PythonBridge.call("pan_shim", "cmd_cas_poll", platform, token)) {
        is OpResult.Ok -> {
            val d = r.data.trim()
            when {
                d.startsWith("TICKET|") -> CasState.Ticket(d.removePrefix("TICKET|"))
                d.startsWith("WAIT|") -> CasState.Waiting
                d.startsWith("ERR|") -> CasState.Failed(d.removePrefix("ERR|"))
                else -> CasState.Waiting
            }
        }
        is OpResult.Err -> CasState.Waiting  // 网络抖动不打断轮询，靠超时上限兜底
        is OpResult.Unknown -> CasState.Waiting
    }

    /** ④ 票据换登录态并落库：ok / ERR。 */
    fun exchange(platform: String, ticket: String): OpResult<String> {
        val r = PythonBridge.call("pan_shim", "cmd_cas_exchange", platform, ticket)
        return if (r is OpResult.Ok && r.data.trim().startsWith("ERR|"))
            OpResult.Err(r.data.trim().removePrefix("ERR|"), false)
        else r
    }

    /** ⑤P0.41 天翼专属：WebView 登录 Cookie → sessionKey → accessToken 落库（公开实现 n() 链路）。
     *  Cookie 换取失败如实 ERR，绝不落半成品凭证造"能登录不能下载"的假绿。 */
    fun tokenFromCookie(cookie: String): OpResult<String> {
        val r = PythonBridge.call("pan_shim", "cmd_tianyi_token_from_cookie", cookie)
        val d = (r as? OpResult.Ok)?.data?.trim().orEmpty()
        return if (r is OpResult.Ok && d.startsWith("ERR|"))
            OpResult.Err(d.removePrefix("ERR|"), false)
        else r
    }

    /** ⑦P0.43 天翼账密 RSA 登录（按公开实现 b()/n()/e()）：账号密码 → RSA 登录 → accessToken 落库。
     *  P0.41 的 WebView 提取是自创错路（真机白屏+读不到 sessionKey），本路才是公开实现真身。 */
    fun login(account: String, password: String): OpResult<String> {
        val r = PythonBridge.call("pan_shim", "cmd_tianyi_login", account, password)
        val d = (r as? OpResult.Ok)?.data?.trim().orEmpty()
        return if (r is OpResult.Ok && d.startsWith("ERR|"))
            OpResult.Err(d.removePrefix("ERR|"), false)
        else r
    }

    /** ⑧123 云盘账密登录（按公开实现 b/m.j：sign_in → Bearer 探活 → 落库裸 token）。
     *  123 无官方扫码 API（公开实现二维码是内网推送页输账号密码），账密即同一真身。 */
    fun login123(account: String, password: String): OpResult<String> {
        val r = PythonBridge.call("pan_shim", "cmd_123_login", account, password)
        val d = (r as? OpResult.Ok)?.data?.trim().orEmpty()
        return if (r is OpResult.Ok && d.startsWith("ERR|"))
            OpResult.Err(d.removePrefix("ERR|"), false)
        else r
    }

    /** ⑨P0.49 123 Open Token 导入（按公开实现：浏览器开授权链接扫码 → 复制 Open Token JSON → 粘贴导入）。
     *  token 探活/落库复用账密同款（cmd_123_open_token 内部 user/info 探活 + 裸 token 落库）。 */
    fun import123OpenToken(tokenJson: String): OpResult<String> {
        val r = PythonBridge.call("pan_shim", "cmd_123_open_token", tokenJson)
        val d = (r as? OpResult.Ok)?.data?.trim().orEmpty()
        return if (r is OpResult.Ok && d.startsWith("ERR|"))
            OpResult.Err(d.removePrefix("ERR|"), false)
        else r
    }

    /** ⑥ 探活：服务端真接受才算绑定成功，杜绝"写入文件即报成功"的假绑定。 */
    fun verify(platform: String): OpResult<String> {
        val r = PythonBridge.call("pan_shim", "cmd_verify_login", platform)
        val d = (r as? OpResult.Ok)?.data?.trim().orEmpty()
        return if (r is OpResult.Ok && d.startsWith("ERR|"))
            OpResult.Err(d.removePrefix("ERR|"), false)
        else r
    }
}
