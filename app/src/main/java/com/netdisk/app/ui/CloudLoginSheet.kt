package com.netdisk.app.ui

import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Color as AndroidColor
import android.net.Uri
import android.webkit.CookieManager
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.*
import coil.compose.AsyncImage
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.google.zxing.BarcodeFormat
import com.google.zxing.qrcode.QRCodeWriter
import com.netdisk.app.control.CasAuth
import com.netdisk.app.control.CasState
import com.netdisk.app.control.CredentialStore
import com.netdisk.app.control.OAuthState
import com.netdisk.app.control.QuarkOAuth
import com.netdisk.app.core.OpResult
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

private val CLS_PRIMARY = Color(0xFF6D5BD0)
private val CLS_OK = Color(0xFF2E7D32)
private val CLS_WARN = Color(0xFFEF6C00)

/** 123 云盘 OAuth 授权入口（照公开实现 字面量 oauth_url，留作文档）：
 *  现二维码由 Python cmd_123_qr 调 /start 动态拿官方 auth URL（带服务端 state）本地绘制，
 *  不再用此静态链接。扫码确认 → callback 页出 Open Token JSON → 粘贴回 App 落库。
 *  litepan 是第三方 OAuth 中转（code 换 token 的 secret 在它服务端），只取它吐出的 token。 */
private const val P123_OAUTH_URL =
    "https://oauth.litepan.top/quick-start?driver_type=123%E4%BA%91%E7%9B%98Open"

/** 官方登录地址：扫码/账密共用同一 WebView 容器，登录完成后从 CookieManager 提取凭证。 */
internal fun loginUrlOf(plat: String) = when (plat) {
    "quark" -> "https://pan.quark.cn/"
    "baidu" -> "https://pan.baidu.com/"
    "xunlei" -> "https://pan.xunlei.com/"
    "uc" -> "https://drive.uc.cn/"
    // P0.37 新增 6 家：账密 WebView 官方登录页（CookieManager 提取登录态）
    "123" -> "https://www.123pan.com/"
    "115" -> "https://115.com/"
    "139" -> "https://yun.139.com/"
    "guangya" -> "https://www.guangyapan.com/"
    "lanzou" -> "https://pan.lanzoui.com/"
    "ilanzou" -> "https://www.ilanzou.com/"
    // P0.39 新增：天翼（电信 189）/阿里官方登录页
    "tianyi" -> "https://cloud.189.cn/"
    "ali" -> "https://www.alipan.com/"
    else -> "https://pan.quark.cn/"
}

/** 无 CAS 扫码支持的平台：登录面板默认落 Cookie tab（避开扫码失败误导）。 */
internal fun hasCasLogin(plat: String) = plat in setOf("quark", "uc", "baidu", "xunlei", "ali", "tianyi", "guangya")

/** 默认 tab（P0.101 按公开实现 逐家校正，非一刀切）：
 *  - 迅雷：device flow XW token 与列目录 ZUB captcha 客户端错配(必 error_code=9)，唯一手机路是
 *    网页登录取新鲜 x_token(P0.94 真机证自洽) → tab=1 内嵌 WebView。
 *  - 139/移动云盘：公开实现 S2 case19=官方网页登录页(yun.139.com/w/#/login)+提取凭证 → tab=1。
 *  - 115：公开实现 Pan115 无原生登录(方法列表铁证)，走外部 cookie 注入；我方粘贴 Cookie 已等价覆盖，
 *    网页登录拿不到列目录所需 Cookie，故保持 tab=2(Cookie 粘贴)，不切网页。
 *  - 139/移动云盘：列目录/取链用 Authorization(Basic 后值, P0.102)，网页登录拿不到，保持 tab=2 粘贴。
 *  - 天翼/123 主推账密输入框（无官方扫码 API），tab=1。 */
internal fun defaultTabOf(plat: String) = when {
    plat == "tianyi" || plat == "123" -> 1
    plat == "xunlei" -> 1   // 网页登录提取 x_token，与列目录 captcha 同源
    plat == "115" || plat == "139" -> 2  // 粘贴 Cookie / Authorization(Basic 后值)
    hasCasLogin(plat) -> 0
    else -> 2
}

/** ZXing 本地生成二维码 Bitmap（纯内存，二维码内容只含授权短链，不含任何用户凭证）。 */
private fun qrBitmap(text: String, size: Int = 640): Bitmap? = try {
    val bits = QRCodeWriter().encode(text, BarcodeFormat.QR_CODE, size, size)
    val bmp = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888)
    for (x in 0 until size) for (y in 0 until size)
        bmp.setPixel(x, y, if (bits[x, y]) AndroidColor.BLACK else AndroidColor.WHITE)
    bmp
} catch (e: Exception) { null }

/**
 * 网盘三态登录面板：扫码 / 账密 / Cookie。
 * 三态只是「拿到登录凭证」的途径不同——扫码、账密用内嵌官方页登录后提取 cookie；
 * Cookie 为粘贴兜底；迅雷额外从 localStorage 取 x_token。三者统一落到 CredentialStore.save。
 */
@Composable
fun CloudLoginSheet(
    plat: String,
    platName: String,
    onDismiss: () -> Unit,
    onSaved: () -> Unit,
) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    // 0=扫码 1=账密 2=Cookie；天翼按公开实现主推账密 RSA 登录（账号密码输入框），默认落 tab=1
    var tab by remember { mutableIntStateOf(defaultTabOf(plat)) }
    var cookieInput by remember { mutableStateOf("") }
    var xtokenInput by remember { mutableStateOf("") }
    // P0.43 天翼账密 RSA 登录（按公开实现：账号+密码输入框，非 WebView 提取）
    var tyAccount by remember { mutableStateOf("") }
    var tyPassword by remember { mutableStateOf("") }
    var tyBusy by remember { mutableStateOf(false) }
    // P0.49 123 Open Token JSON 粘贴框（扫码 tab）
    var p123TokenJson by remember { mutableStateOf("") }
    var hint by remember { mutableStateOf("") }
    var webViewRef by remember { mutableStateOf<WebView?>(null) }
    val loginUrl = loginUrlOf(plat)
    // CAS 扫码授权状态（tab=0）：进面板即生成二维码 + 后台轮询票据，扫码确认后自动落库
    var qrUrl by remember { mutableStateOf("") }
    var qrToken by remember { mutableStateOf("") }
    var qrBmp by remember { mutableStateOf<Bitmap?>(null) }
    var casBusy by remember { mutableStateOf(false) }
    // 官方 OAuth（quark/uc 403 根治）：浏览器授权 → 轮询 → token 落库，与网页 Cookie 并存
    var oauthHint by remember { mutableStateOf("") }
    var oauthBusy by remember { mutableStateOf(false) }
    var oauthPoll by remember { mutableStateOf("") }   // page_code，就绪即启动轮询
    var oaacInput by remember { mutableStateOf("") }   // 授权码回填：官方授权页给 AAC 码，粘贴换 token
    val isQuarkOAuth = plat == "quark" || plat == "uc"

    /** 官方授权第一步：begin 拿授权 URL → 拉起系统浏览器 → 启动轮询。 */
    fun startOAuth() {
        oauthBusy = true
        oauthHint = "正在创建官方授权会话…"
        oauthPoll = ""
        scope.launch {
            when (val s = withContext(Dispatchers.IO) { QuarkOAuth.begin(plat) }) {
                is OAuthState.Begin -> {
                    oauthHint = "已打开浏览器，请在夸克/UC 页面完成授权后回到这里（约 2 分钟）"
                    oauthPoll = s.pageCode
                    try {
                        ctx.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(s.url)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
                    } catch (e: Exception) {
                        oauthHint = "无法拉起浏览器，请复制授权链接到浏览器打开：${s.url.take(160)}"
                    }
                    oauthBusy = false
                }
                is OAuthState.Failed -> { oauthHint = "授权会话创建失败：${s.reason}"; oauthBusy = false }
                else -> { oauthHint = "授权会话异常"; oauthBusy = false }
            }
        }
    }

    // 官方授权轮询：page_code 就绪即启动，2s 一次，上限 90 次（180s）
    LaunchedEffect(oauthPoll) {
        if (oauthPoll.isBlank()) return@LaunchedEffect
        var tries = 0
        while (tries < 90) {
            delay(2000)
            when (val s = withContext(Dispatchers.IO) { QuarkOAuth.poll(oauthPoll, plat) }) {
                is OAuthState.Code -> {
                    oauthHint = "已获取授权码，正在换取凭证…"
                    val r = withContext(Dispatchers.IO) { QuarkOAuth.exchange(s.aac, plat) }
                    oauthHint = when (r) {
                        is OpResult.Ok<*> -> "官方授权完成：下载将走 CDN 专用鉴权（403 根治通道）。网页 Cookie 保留作降级。"
                        is OpResult.Err -> "换取凭证失败：${r.reason}"
                        is OpResult.Unknown -> r.reason
                        else -> "换取凭证异常"
                    }
                    if (r is OpResult.Ok<*>) { onSaved() }
                    oauthPoll = ""
                    return@LaunchedEffect
                }
                is OAuthState.Failed -> { oauthHint = "授权失败：${s.reason}"; oauthPoll = ""; return@LaunchedEffect }
                is OAuthState.Waiting -> oauthHint = "等待浏览器授权确认…（${(tries + 1) * 2}s）"
                else -> {}
            }
            tries++
        }
        oauthHint = "授权超时（180s），请点「官方授权下载」重试"
        oauthPoll = ""
    }

    /** 授权码回填：官方授权页给的 AAC- 码粘贴进来 → 换 token 落库。
     *  与轮询并存但互斥——回填时先停轮询，避免两协程同时写 oauthHint 竞态。 */
    fun doExchangeAac() {
        val code = oaacInput.trim()
        if (code.isBlank()) { oauthHint = "请先粘贴授权码（AAC- 开头）"; return }
        oauthPoll = ""   // 停自动轮询
        oauthBusy = true
        oauthHint = "正在用授权码换取凭证…"
        scope.launch {
            val r = withContext(Dispatchers.IO) { QuarkOAuth.exchange(code, plat) }
            oauthHint = when (r) {
                is OpResult.Ok<*> -> "官方授权完成：下载将走 CDN 专用鉴权（403 根治通道）。网页 Cookie 保留作降级。"
                is OpResult.Err -> "换取凭证失败：${r.reason}"
                is OpResult.Unknown -> r.reason
                else -> "换取凭证异常"
            }
            if (r is OpResult.Ok<*>) onSaved()
            oauthBusy = false
        }
    }

    /** 生成二维码（可重复点"刷新"）：begin 拿短链 → 本地绘二维码 → 启动轮询。 */
    fun startCas() {
        casBusy = true
        hint = "正在生成授权二维码…"
        qrBmp = null
        scope.launch {
            when (val s = withContext(Dispatchers.IO) { CasAuth.begin(plat) }) {
                is CasState.Qr -> {
                    qrUrl = s.url
                    qrToken = s.token
                    // 百度官方返回的是二维码图片 URL（passport.baidu.com/v2/api/qrcode），直接展示；
                    // 自己用 ZXing 把 URL 编成码，百度 App 扫了不认。其余平台仍本地绘二维码。
                    qrBmp = if (plat == "baidu") null
                            else withContext(Dispatchers.Default) { qrBitmap(s.url) }
                    hint = "请用${platName}App 扫二维码，并在手机上点「确认授权」"
                    casBusy = false
                }
                is CasState.Failed -> { hint = "二维码生成失败：${s.reason}"; casBusy = false }
                else -> { hint = "二维码生成异常"; casBusy = false }
            }
        }
    }

    // 轮询票据：token 就绪即启动，2s 一次；上限按平台——迅雷 device code expires_in=120s（60次），
    // 夸克/UC/百度 180s（90次）。沿用统一 180s 会让迅雷二维码过期后仍空转 60s（实测差异）。
    val pollMax = if (plat == "xunlei") 60 else 90
    LaunchedEffect(qrToken) {
        // 123 走 App 内二维码 + 授权后粘贴 Open Token JSON（litepan token 推给主程序，
        // 手机无本地推送通道，popup-status 只吐 confirmed 不吐 token），不做票据轮询。
        if (plat == "123") return@LaunchedEffect
        if (qrToken.isBlank()) return@LaunchedEffect
        var tries = 0
        while (tries < pollMax) {
            delay(2000)
            when (val s = withContext(Dispatchers.IO) { CasAuth.poll(plat, qrToken) }) {
                is CasState.Ticket -> {
                    hint = "已确认授权，正在写入并验证登录态…"
                    val r = withContext(Dispatchers.IO) { CasAuth.exchange(plat, s.ticket) }
                    when (r) {
                        is OpResult.Ok<*> -> {
                            // 写入文件≠有效登录态：必须探活通过才报成功
                            val v = withContext(Dispatchers.IO) { CasAuth.verify(plat) }
                            hint = when (v) {
                                is OpResult.Ok<*> -> "已保存并验证 $platName 登录态有效"
                                is OpResult.Err -> "授权成功但登录态无效：${v.reason}（请重新扫码或从浏览器粘贴完整 Cookie）"
                                is OpResult.Unknown -> v.reason
                            }
                            if (v is OpResult.Ok<*>) { onSaved(); onDismiss() }
                        }
                        is OpResult.Err -> hint = "授权确认但未拿到登录态：${r.reason}"
                        is OpResult.Unknown -> hint = r.reason
                    }
                    return@LaunchedEffect
                }
                is CasState.Failed -> { hint = "授权失败：${s.reason}"; return@LaunchedEffect }
                is CasState.Waiting -> hint = "等待扫码确认…（${(tries + 1) * 2}s）"
                else -> {}
            }
            tries++
        }
        hint = "授权超时（${pollMax * 2 / 60} 分钟），请点「刷新二维码」重试"
    }


    fun doSave(cookieRaw: String, tok: String) {
        if (cookieRaw.isBlank()) { hint = "未读到登录凭证，请确认已登录或已粘贴 Cookie"; return }
        var toSave = cookieRaw.trim()
        if (plat == "baidu") {
            // 手贴常混入 "Cookie:" 前缀或 Set-Cookie 属性；只留 key=value，必须含 BDUSS
            if (toSave.startsWith("Cookie:", ignoreCase = true)) toSave = toSave.substringAfter(":").trim()
            toSave = toSave.split(";").map { it.trim() }
                .filter {
                    it.contains("=") && !it.startsWith("expires=", true) &&
                        !it.startsWith("path=", true) && !it.startsWith("domain=", true) &&
                        !it.startsWith("max-age=", true)
                }
                .joinToString("; ")
            if (!toSave.contains("BDUSS=", true)) {
                hint = "百度 Cookie 缺 BDUSS：请从 pan.baidu.com → F12 → Network 复制完整 Cookie 整串"
                return
            }
        }
        if (plat == "xunlei" && tok.isNotBlank()) toSave = "x_token=$tok; $toSave"
        scope.launch {
            val r = withContext(Dispatchers.IO) { CredentialStore.save(plat, toSave) }
            if (r !is OpResult.Ok<*>) {
                hint = when (r) {
                    is OpResult.Err -> "保存失败：${r.reason}"
                    is OpResult.Unknown -> r.reason
                    else -> "保存失败"
                }
                return@launch
            }
            val v = withContext(Dispatchers.IO) { CasAuth.verify(plat) }
            hint = when (v) {
                is OpResult.Ok<*> -> "已保存并验证 $platName 登录态有效"
                is OpResult.Err -> "已保存但登录态无效：${v.reason}（请重新获取 Cookie）"
                is OpResult.Unknown -> v.reason
            }
            if (v is OpResult.Ok<*>) { onSaved(); onDismiss() }
        }
    }

    /** 从 WebView 的 CookieManager 提取当前域 cookie；迅雷异步读 localStorage.x_token 后再落库。
     *  天翼：web cookie 只是换取材料，真凭证是 accessToken（取链签名要它），须经
     *  getUserBriefInfo→sessionKey→getAccessTokenBySsKey 换取后再落库（公开实现 n() 同款）。 */
    fun extractFromWebView() {
        val cm = CookieManager.getInstance()
        cm.flush()
        val raw = cm.getCookie(loginUrl) ?: ""
        if (raw.isBlank()) { hint = "未读到登录 Cookie，请确认已在该页面完成登录"; return }
        if (plat == "tianyi") {
            hint = "正在用登录态换取 accessToken…"
            scope.launch {
                val r = withContext(Dispatchers.IO) { CasAuth.tokenFromCookie(raw) }
                when (r) {
                    is OpResult.Ok<*> -> {
                        val v = withContext(Dispatchers.IO) { CasAuth.verify(plat) }
                        hint = when (v) {
                            is OpResult.Ok<*> -> "已换取 accessToken 并保存 $platName 登录态（下载时验证有效性）"
                            is OpResult.Err -> "凭证已保存但探活未过：${v.reason}"
                            is OpResult.Unknown -> v.reason
                        }
                        if (v is OpResult.Ok<*>) { onSaved(); onDismiss() }
                    }
                    is OpResult.Err -> hint = "换取登录态失败：${r.reason}（请确认已在该页面完成登录）"
                    is OpResult.Unknown -> hint = r.reason
                }
            }
        } else if (plat == "xunlei") {
            webViewRef?.evaluateJavascript("localStorage.getItem('x_token')") { v ->
                val tok = v?.trim()?.trim('"')?.takeIf { it != "null" && it.isNotBlank() } ?: ""
                doSave(raw, tok)
            } ?: doSave(raw, "")
        } else doSave(raw, "")
    }

    /** P0.43 天翼账密 RSA 登录（按公开实现 b()/n()/e()，非 WebView 提取）：账号+密码 → 服务端 RSA 登录
     *  → accessToken 落库 → 探活通过才报成功。失败如实 ERR，不落半成品凭证。 */
    fun doTianyiLogin() {
        if (tyAccount.isBlank() || tyPassword.isBlank()) {
            hint = "请输入天翼云盘账号和密码"; return
        }
        tyBusy = true
        hint = "正在登录天翼云盘（RSA 加密账号密码）…"
        scope.launch {
            when (val r = withContext(Dispatchers.IO) { CasAuth.login(tyAccount.trim(), tyPassword) }) {
                is OpResult.Ok<*> -> {
                    val v = withContext(Dispatchers.IO) { CasAuth.verify("tianyi") }
                    hint = when (v) {
                        is OpResult.Ok<*> -> "已登录 $platName 并保存登录态（下载时验证有效性）"
                        is OpResult.Err -> "凭证已保存但探活未过：${v.reason}"
                        is OpResult.Unknown -> v.reason
                    }
                    if (v is OpResult.Ok<*>) { tyPassword = ""; onSaved(); onDismiss() }
                }
                is OpResult.Err -> hint = "天翼云盘登录失败：${r.reason}"
                is OpResult.Unknown -> hint = r.reason
            }
            tyBusy = false
        }
    }

    /** 123 云盘账密登录（按公开实现 b/m.j：sign_in → Bearer 探活 → 落库裸 token）。
     *  123 无官方扫码 API——公开实现的"扫码"二维码是内网推送页（浏览器开网页输账号密码），
     *  本质仍是账密，故直接用账号密码登录同一真身。 */
    fun do123Login() {
        if (tyAccount.isBlank() || tyPassword.isBlank()) {
            hint = "请输入 123 云盘账号和密码"; return
        }
        tyBusy = true
        hint = "正在登录 123 云盘…"
        scope.launch {
            when (val r = withContext(Dispatchers.IO) { CasAuth.login123(tyAccount.trim(), tyPassword) }) {
                is OpResult.Ok<*> -> {
                    val v = withContext(Dispatchers.IO) { CasAuth.verify("123") }
                    hint = when (v) {
                        is OpResult.Ok<*> -> "已登录 123 云盘并保存登录态"
                        is OpResult.Err -> "凭证已保存但探活未过：${v.reason}"
                        is OpResult.Unknown -> v.reason
                    }
                    if (v is OpResult.Ok<*>) { tyPassword = ""; onSaved(); onDismiss() }
                }
                is OpResult.Err -> hint = "123 云盘登录失败：${r.reason}"
                is OpResult.Unknown -> hint = r.reason
            }
            tyBusy = false
        }
    }

    /** P0.49 123 Open Token 导入（按公开实现：授权链接扫码 → 复制 Open Token JSON → 粘贴）。
     *  123 官方扫码授权经 litepan 中转，App 侧只做粘贴导入 + 探活落库，不内嵌 WebView、不自造回调抓取。 */
    fun do123OpenToken() {
        if (p123TokenJson.isBlank()) {
            hint = "请先粘贴 Open Token JSON"; return
        }
        tyBusy = true
        hint = "正在验证 123 Open Token…"
        scope.launch {
            when (val r = withContext(Dispatchers.IO) { CasAuth.import123OpenToken(p123TokenJson.trim()) }) {
                is OpResult.Ok<*> -> {
                    val v = withContext(Dispatchers.IO) { CasAuth.verify("123") }
                    hint = when (v) {
                        is OpResult.Ok<*> -> "已导入 123 Open Token 并保存登录态"
                        is OpResult.Err -> "凭证已保存但探活未过：${v.reason}"
                        is OpResult.Unknown -> v.reason
                    }
                    if (v is OpResult.Ok<*>) { p123TokenJson = ""; onSaved(); onDismiss() }
                }
                is OpResult.Err -> hint = "123 Open Token 导入失败：${r.reason}"
                is OpResult.Unknown -> hint = r.reason
            }
            tyBusy = false
        }
    }

    Dialog(onDismissRequest = onDismiss, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        Card(
            Modifier.fillMaxWidth().padding(16.dp),
            shape = RoundedCornerShape(16.dp),
            colors = CardDefaults.cardColors(containerColor = Color.White),
        ) {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Text("登录 $platName", style = MaterialTheme.typography.titleMedium,
                    color = CLS_PRIMARY, fontWeight = FontWeight.Bold)
                Text("三种方式任选其一，凭证只存本机私有目录，绝不上报、不出网。",
                    style = MaterialTheme.typography.bodySmall, color = Color.Gray)

                // 官方 OAuth（quark/uc）：根治 CDN 下载 403——CDN 只认官方授权 Cookie。
                // 与下方网页 Cookie 并存，授权失败自动降级，不影响既有登录。
                if (isQuarkOAuth) {
                    Surface(shape = RoundedCornerShape(10.dp), color = PanelTokens.BG,
                        modifier = Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text("官方授权（推荐·根治下载403）", fontWeight = FontWeight.Bold,
                                color = CLS_PRIMARY, style = MaterialTheme.typography.bodyMedium)
                            val st = QuarkOAuth.status(plat)
                            Text(when {
                                st.startsWith("yes|") -> "已授权：剩余 ${st.split("|").getOrNull(2) ?: "?"} 秒，下载走官方鉴权通道"
                                st.startsWith("expired") -> "授权已过期，请重新授权"
                                else -> "未授权：下载可能报 403，建议先授权"
                            }, style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                            Button(onClick = { startOAuth() }, modifier = Modifier.fillMaxWidth(),
                                enabled = !oauthBusy) {
                                Text(if (oauthBusy) "授权中…" else "浏览器授权（夸克/UC）")
                            }
                            Text("若授权页显示「授权码」（AAC- 开头），复制粘贴到下方完成授权：",
                                style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                            OutlinedTextField(
                                value = oaacInput, onValueChange = { oaacInput = it },
                                placeholder = { Text("粘贴授权码 AAC-…") },
                                singleLine = true, modifier = Modifier.fillMaxWidth(),
                            )
                            Button(onClick = { doExchangeAac() }, modifier = Modifier.fillMaxWidth(),
                                enabled = !oauthBusy) {
                                Text("用授权码完成授权")
                            }
                            if (oauthHint.isNotBlank()) Text(oauthHint,
                                style = MaterialTheme.typography.bodySmall, color = CLS_WARN)
                            TextButton(onClick = {
                                QuarkOAuth.clear(plat)
                                oauthHint = "已清除官方授权（网页 Cookie 保留）"
                            }) { Text("清除官方授权") }
                        }
                    }
                }

                TabRow(selectedTabIndex = tab, containerColor = Color.Transparent, contentColor = CLS_PRIMARY) {
                    listOf("扫码", "账密", "Cookie").forEachIndexed { i, t ->
                        Tab(selected = tab == i, onClick = { tab = i; hint = "" }, text = { Text(t) })
                    }
                }

                if (tab == 0) {
                    if (plat == "123") {
                        // P0.50 照公开实现真身（视频 1000020098.mp4）：App 内直接弹二维码，
                        // 手机 123 App 扫码确认。授权后 callback 页展示 Open Token JSON，粘贴导入落库。
                        Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                            Text("① 用手机 123 云盘 App 扫下方二维码，点「确认授权」：",
                                style = MaterialTheme.typography.bodySmall)
                            LaunchedEffect(Unit) { if (qrUrl.isBlank() && !casBusy) startCas() }
                            Box(Modifier.fillMaxWidth().height(240.dp), contentAlignment = Alignment.Center) {
                                if (qrBmp != null) {
                                    Image(qrBmp!!.asImageBitmap(), contentDescription = "123 授权二维码",
                                        modifier = Modifier.size(220.dp))
                                } else {
                                    CircularProgressIndicator(color = CLS_PRIMARY)
                                }
                            }
                            Button(onClick = { startCas() }, modifier = Modifier.fillMaxWidth(),
                                enabled = !casBusy) { Text(if (casBusy) "生成中…" else "刷新二维码") }
                            Text("② 授权完成后页面显示 Open Token JSON，整段复制粘贴到下方：",
                                style = MaterialTheme.typography.bodySmall)
                            OutlinedTextField(
                                value = p123TokenJson, onValueChange = { p123TokenJson = it },
                                placeholder = { Text("粘贴 Open Token JSON（含 access_token）") },
                                minLines = 3, maxLines = 6, modifier = Modifier.fillMaxWidth(),
                            )
                            Button(onClick = { do123OpenToken() }, modifier = Modifier.fillMaxWidth(),
                                enabled = !tyBusy) {
                                Text(if (tyBusy) "验证中…" else "导入并登录")
                            }
                            TextButton(onClick = { tab = 1; hint = "" },
                                modifier = Modifier.align(Alignment.CenterHorizontally)) {
                                Text("改用账号密码登录")
                            }
                        }
                    } else {
                        // 多平台统一扫码授权：本地二维码 + 自动轮询，官方 App 扫码确认即自动落库
                        // 夸克/UC=CAS 票据；百度=wappass BDUSS；迅雷/光鸭=device code access_token
                        Text("用 ${platName} App 扫下方二维码，在手机上点「确认授权」即可，无需手动提取。",
                            style = MaterialTheme.typography.bodySmall)
                        LaunchedEffect(Unit) { if (qrUrl.isBlank() && !casBusy) startCas() }
                        Box(Modifier.fillMaxWidth().height(300.dp), contentAlignment = Alignment.Center) {
                            if (plat == "baidu" && qrUrl.isNotBlank()) {
                                // 百度：官方二维码图片，App 扫码认的是这张图，不是 URL 文本
                                AsyncImage(model = qrUrl, contentDescription = "百度授权二维码",
                                    modifier = Modifier.size(260.dp),
                                    onError = { hint = "二维码图片加载失败，检查网络后点「刷新二维码」" })
                            } else if (qrBmp != null) {
                                Image(qrBmp!!.asImageBitmap(), contentDescription = "授权二维码",
                                    modifier = Modifier.size(260.dp))
                            } else {
                                CircularProgressIndicator(color = CLS_PRIMARY)
                            }
                        }
                        Button(onClick = { startCas() }, modifier = Modifier.fillMaxWidth(),
                            enabled = !casBusy) { Text(if (casBusy) "生成中…" else "刷新二维码") }
                    }
                } else if (tab == 1) {
                    if (plat == "tianyi" || plat == "123") {
                        // 按公开实现：天翼(RSA)/123(sign_in)账密都是账号+密码输入框 + 登录按钮，不是 WebView。
                        // 123 的"扫码"实为内网推送页输账号密码，本质同一账密真身，故并入此输入框。
                        val is123 = plat == "123"
                        Text(if (is123) "请输入 123 云盘账号密码登录（我们不存密码）。"
                             else "请输入天翼云盘账号密码登录（RSA 加密传输，我们不存密码）。",
                            style = MaterialTheme.typography.bodySmall)
                        OutlinedTextField(
                            value = tyAccount, onValueChange = { tyAccount = it },
                            placeholder = { Text(if (is123) "123 云盘账号（手机号/邮箱）" else "天翼云盘账号（手机号/189邮箱）") },
                            singleLine = true, modifier = Modifier.fillMaxWidth(),
                        )
                        OutlinedTextField(
                            value = tyPassword, onValueChange = { tyPassword = it },
                            placeholder = { Text(if (is123) "123 云盘密码" else "天翼云盘密码") }, singleLine = true,
                            visualTransformation = androidx.compose.ui.text.input.PasswordVisualTransformation(),
                            modifier = Modifier.fillMaxWidth(),
                        )
                        Button(onClick = { if (is123) do123Login() else doTianyiLogin() },
                            modifier = Modifier.fillMaxWidth(), enabled = !tyBusy) {
                            Text(if (tyBusy) "登录中…" else "登录")
                        }
                    } else {
                        Text("在下方官方页面输入账号密码登录（验证码需本人完成，我们不存密码），完成后点「提取登录态」。",
                            style = MaterialTheme.typography.bodySmall,
                        )
                        Box(Modifier.fillMaxWidth().height(340.dp)) {
                            AndroidView(
                                factory = { c ->
                                    WebView(c).apply {
                                        webViewRef = this
                                        settings.javaScriptEnabled = true
                                        settings.domStorageEnabled = true
                                        // 取链接口强校验「夸克 PC 客户端」UA：浏览器 UA 会触发 code=23018
                                        // download file size limit（与文件大小无关）。账密 tab 也用同款 UA，
                                        // 避免登录态拿到后取链踩坑。UC 同 API 体系一并覆盖。
                                        settings.userAgentString = if (plat == "quark" || plat == "uc")
                                            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) quark-cloud-drive/2.5.20 Chrome/100.0.4896.160 Electron/18.3.5.4 Safari/537.36 Channel/395ed7d3"
                                        else
                                            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
                                        webViewClient = WebViewClient()
                                        loadUrl(loginUrl)
                                    }
                                },
                                modifier = Modifier.fillMaxWidth(),
                            )
                        }
                        Button(onClick = { extractFromWebView() }, modifier = Modifier.fillMaxWidth()) {
                            Text("提取登录态")
                        }
                    }
                } else {
                    Text("粘贴浏览器 F12 → Network → 请求头里的 Cookie 整串；仅存本机。",
                        style = MaterialTheme.typography.bodySmall)
                    OutlinedTextField(
                        value = cookieInput, onValueChange = { cookieInput = it },
                        placeholder = { Text("Cookie 整串") }, minLines = 3, maxLines = 6,
                        modifier = Modifier.fillMaxWidth(),
                    )
                    if (plat == "xunlei") {
                        Text(
                            "迅雷另需 x_token（F12 → Application → Local Storage → pan.xunlei.com → x_token）。",
                            style = MaterialTheme.typography.bodySmall, color = CLS_WARN,
                        )
                        OutlinedTextField(
                            value = xtokenInput, onValueChange = { xtokenInput = it },
                            placeholder = { Text("x_token（JWT，eyJ 开头）") }, singleLine = true,
                            modifier = Modifier.fillMaxWidth(),
                        )
                    }
                    if (plat == "139") {
                        Text(
                            "移动云盘需 Authorization：登录 yun.139.com → F12 → Network → hcy/file/list → 请求头 Authorization，复制 Basic 后那段值粘贴到下方。",
                            style = MaterialTheme.typography.bodySmall, color = CLS_WARN,
                        )
                    }
                    Button(onClick = { doSave(cookieInput.trim(), xtokenInput.trim()) },
                        modifier = Modifier.fillMaxWidth()) { Text("保存") }
                }

                if (hint.isNotBlank())
                    Text(hint, style = MaterialTheme.typography.bodySmall,
                        color = if (hint.startsWith("已保存")) CLS_OK else CLS_WARN)
                TextButton(onClick = onDismiss, modifier = Modifier.align(Alignment.End)) { Text("取消") }
            }
        }
    }
}
