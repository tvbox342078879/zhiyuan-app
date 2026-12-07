package com.netdisk.app.ui

import android.webkit.CookieManager
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.netdisk.app.bridge.PythonBridge
import com.netdisk.app.core.OpResult
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/** v0.2.52 P2：音乐音源登录入口。用户在内嵌官方页登录后自抓 Cookie，落独立凭证库（600，不入仓、不回显）。
 *  汽水(soda)会员曲需 bdms.node 签名（安卓无解），故不列入——入口不对其假绿。 */
private val MUSIC_LOGIN_PLATS = listOf(
    "netease" to "网易云音乐",
    "qq" to "QQ音乐",
    "kugou" to "酷狗音乐",
    "kuwo" to "酷我音乐",
    "migu" to "咪咕音乐",
)

internal fun musicLoginUrl(plat: String) = when (plat) {
    "netease" -> "https://music.163.com/"
    "qq" -> "https://y.qq.com/"
    "kugou" -> "https://www.kugou.com/"
    "kuwo" -> "https://www.kuwo.cn/"
    "migu" -> "https://music.migu.cn/"
    else -> "https://music.163.com/"
}

@Composable
fun MusicLoginSheet(onDismiss: () -> Unit) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    var plat by remember { mutableStateOf("") }
    var hint by remember { mutableStateOf("选平台 → 内嵌官方页登录 → 点「完成登录」自动抓 Cookie 落本机（仅本机私有目录，不回显）") }
    var busy by remember { mutableStateOf(false) }

    Dialog(onDismissRequest = onDismiss, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        Column(Modifier.fillMaxWidth(0.92f).clip(RoundedCornerShape(16.dp))
            .background(Color(0xFFFFF8F4)).padding(16.dp)) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Text("🔑 音源登录", fontSize = 18.sp, fontWeight = FontWeight.Bold,
                    color = Color(0xFF7C4A3F), modifier = Modifier.weight(1f))
                Text("✕", fontSize = 18.sp, color = Color(0xFF8A726C),
                    modifier = Modifier.clickable { onDismiss() }.padding(4.dp))
            }
            Spacer(Modifier.height(4.dp))
            Text("⚠️ 汽水会员曲需官方签名器（安卓无解），不在本入口内；登录仅解个人歌单/免风控。",
                fontSize = 9.sp, color = Color(0xFFB8862B))
            Spacer(Modifier.height(10.dp))

            if (plat.isEmpty()) {
                // 平台选择
                MUSIC_LOGIN_PLATS.forEach { (id, name) ->
                    Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(10.dp))
                        .background(Color(0xFFF6DCD9)).clickable { plat = id }
                        .padding(horizontal = 12.dp, vertical = 11.dp),
                        verticalAlignment = Alignment.CenterVertically) {
                        Text(name, fontSize = 13.sp, fontWeight = FontWeight.SemiBold,
                            color = Color(0xFF4A342F), modifier = Modifier.weight(1f))
                        Text("›", fontSize = 16.sp, color = Color(0xFFC0524A))
                    }
                    Spacer(Modifier.height(6.dp))
                }
            } else {
                val url = musicLoginUrl(plat)
                Text("正在登录：${MUSIC_LOGIN_PLATS.first { it.first == plat }.second}",
                    fontSize = 12.sp, fontWeight = FontWeight.Bold, color = Color(0xFF7C4A3F))
                Spacer(Modifier.height(6.dp))
                AndroidView(factory = { c ->
                    WebView(c).apply {
                        settings.javaScriptEnabled = true
                        settings.domStorageEnabled = true
                        webViewClient = WebViewClient()
                        loadUrl(url)
                    }
                }, modifier = Modifier.fillMaxWidth().heightIn(min = 260.dp, max = 380.dp)
                    .clip(RoundedCornerShape(10.dp)).background(Color.White))
                Spacer(Modifier.height(8.dp))
                Row(Modifier.fillMaxWidth()) {
                    Button(onClick = { plat = "" }, modifier = Modifier.weight(1f),
                        colors = ButtonDefaults.buttonColors(containerColor = Color(0xFFE0B8B0))) {
                        Text("换平台", color = Color(0xFF4A342F), fontSize = 11.sp)
                    }
                    Spacer(Modifier.width(8.dp))
                    Button(onClick = {
                        busy = true; hint = "正在读取登录态…"
                        scope.launch {
                            val raw = withContext(Dispatchers.Main) {
                                val cm = CookieManager.getInstance()
                                cm.flush()
                                try { cm.getCookie(url) ?: "" } catch (_: Exception) { "" }
                            }
                            if (raw.isBlank()) {
                                hint = "未读到登录 Cookie，请确认已在该页面完成登录"
                                busy = false
                            } else {
                                when (val r = withContext(Dispatchers.IO) {
                                    PythonBridge.call("pan_shim", "cmd_music_cookie_set", plat, raw)
                                }) {
                                    is OpResult.Ok -> {
                                        hint = if (r.data.startsWith("ok|")) "已保存 $plat 登录态（仅本机）" else r.data
                                        busy = false
                                        onDismiss()
                                    }
                                    is OpResult.Err -> {
                                        hint = "保存失败：${r.reason}"; busy = false
                                    }
                                    is OpResult.Unknown -> {
                                        hint = "无法判定：${r.reason}"; busy = false
                                    }
                                }
                            }
                        }
                    }, enabled = !busy, modifier = Modifier.weight(1.4f),
                        colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF7C6BD4))) {
                        Text(if (busy) "保存中…" else "完成登录", fontSize = 11.sp)
                    }
                }
            }
            Spacer(Modifier.height(8.dp))
            Text(hint, fontSize = 10.sp, color = Color(0xFF8A726C))
        }
    }
}
