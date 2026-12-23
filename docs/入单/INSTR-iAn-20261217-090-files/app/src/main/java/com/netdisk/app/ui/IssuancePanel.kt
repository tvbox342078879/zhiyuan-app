package com.netdisk.app.ui

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.widget.Toast
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.netdisk.app.control.KeysClient
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/**
 * 中台「签发台」（v0.2.64）：作者点一下，得到一行冷启动口令，复制给客户/施工方。
 * 票一次性、绑项目；永久票换出的钥匙不受到期约束（停手/名单/版本仍管）。
 * 口令是本机手输的短口令（服务端 ISSUE_TOKEN），不内置进 APK。
 */
@Composable
fun IssuanceConsole() {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    var pass by remember { mutableStateOf("") }
    var proj by remember { mutableStateOf("iAn") }
    var permanent by remember { mutableStateOf(true) }
    var hours by remember { mutableStateOf("72") }
    var busy by remember { mutableStateOf(false) }
    var say by remember { mutableStateOf("") }
    var err by remember { mutableStateOf("") }

    fun copy(text: String) {
        val cm = ctx.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        cm.setPrimaryClip(ClipData.newPlainText("冷启动口令", text))
        Toast.makeText(ctx, "已复制，直接发给对方", Toast.LENGTH_SHORT).show()
    }

    Column(Modifier.fillMaxWidth().padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Text("签发冷启动口令", fontWeight = FontWeight.Bold, fontSize = 16.sp)
        Text("对方拿到这一行，发给自己的模型或直接执行即可开工，不再找你贴包/贴钥匙。",
            fontSize = 12.sp, color = Color.Gray)

        OutlinedTextField(value = pass, onValueChange = { pass = it; err = "" },
            label = { Text("签发口令") }, singleLine = true, modifier = Modifier.fillMaxWidth())

        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            listOf("iAn", "520").forEach { p ->
                val on = proj == p
                if (on) Button(onClick = { proj = p }, shape = RoundedCornerShape(12.dp)) { Text(p) }
                else OutlinedButton(onClick = { proj = p }, shape = RoundedCornerShape(12.dp)) { Text(p) }
            }
            OutlinedTextField(value = proj, onValueChange = { proj = it }, label = { Text("项目") },
                singleLine = true, modifier = Modifier.weight(1f))
        }

        Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
            Switch(checked = permanent, onCheckedChange = { permanent = it })
            Spacer(Modifier.width(8.dp))
            Text(if (permanent) "长期钥匙（不受到期约束）" else "限期钥匙", fontSize = 13.sp)
            Spacer(Modifier.width(12.dp))
            if (!permanent) {
                OutlinedTextField(value = hours, onValueChange = { hours = it.filter { c -> c.isDigit() } },
                    label = { Text("小时") }, singleLine = true, modifier = Modifier.width(110.dp))
            }
        }

        Button(onClick = {
            if (pass.isBlank()) { err = "先填签发口令"; return@Button }
            if (proj.isBlank()) { err = "先填项目"; return@Button }
            busy = true; err = ""; say = ""
            scope.launch(Dispatchers.IO) {
                val r = runCatching { KeysClient.issue(pass, proj.trim(), permanent, hours.toIntOrNull() ?: 72) }
                withContext(Dispatchers.Main) {
                    busy = false
                    r.onSuccess { say = it.say }
                        .onFailure { e ->
                            err = when {
                                e is KeysClient.IssueException && e.code == 403 -> "签发口令不对"
                                e is KeysClient.IssueException -> "签发失败：${e.message}"
                                else -> "网络不通：${e.message}"
                            }
                        }
                }
            }
        }, enabled = !busy, shape = RoundedCornerShape(14.dp), modifier = Modifier.fillMaxWidth()) {
            Text(if (busy) "签发中…" else "生成冷启动口令")
        }

        if (err.isNotBlank()) Text(err, color = Color(0xFFC0392B), fontSize = 13.sp)

        if (say.isNotBlank()) {
            Text("发给对方（整行复制）", fontWeight = FontWeight.Bold, fontSize = 13.sp)
            Text(say, fontFamily = FontFamily.Monospace, fontSize = 12.sp,
                modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp))
            Button(onClick = { copy(say) }, shape = RoundedCornerShape(12.dp), modifier = Modifier.fillMaxWidth()) {
                Text("复制这一行")
            }
            Text("票一次性：用过即废，贴在聊天里也换不出第二把。", fontSize = 11.sp, color = Color.Gray)
        }
    }
}
