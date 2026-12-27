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
 * 中台「签发台」（v0.2.64 · B14 签发台 Q2/Q3 收紧）：作者点一下，得到一行冷启动口令，复制给客户/施工方。
 * 票一次性、绑项目、默认 72h 限期票；永久票只对 520 与 ai520 开放且需二次确认，
 * 换出的钥匙不受到期约束（停手/名单/版本仍管）。
 * 口令是本机手输的短口令（服务端 ISSUE_TOKEN），不内置进 APK。
 */
@Composable
fun IssuanceConsole() {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    var pass by remember { mutableStateOf("") }
    var proj by remember { mutableStateOf("iAn") }
    var permanent by remember { mutableStateOf(false) }   // Q2：默认限期票，不默认开永久票
    var hours by remember { mutableStateOf("72") }        // Q2：默认 72h
    var busy by remember { mutableStateOf(false) }
    var say by remember { mutableStateOf("") }
    var err by remember { mutableStateOf("") }
    var confirmPerm by remember { mutableStateOf(false) } // Q2：永久票二次确认弹窗

    // Q3：永久票只对 520 与 ai520 开放，iAn 不默认给
    val permanentAllowed = proj == "520" || proj == "ai520"

    fun copy(text: String) {
        val cm = ctx.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        cm.setPrimaryClip(ClipData.newPlainText("冷启动口令", text))
        Toast.makeText(ctx, "已复制，直接发给对方", Toast.LENGTH_SHORT).show()
    }

    fun doIssue() {
        if (pass.isBlank()) { err = "先填签发口令"; return }
        if (proj.isBlank()) { err = "先填项目"; return }
        val isPerm = permanent && permanentAllowed
        busy = true; err = ""; say = ""
        scope.launch(Dispatchers.IO) {
            val r = runCatching { KeysClient.issue(pass, proj.trim(), isPerm, hours.toIntOrNull() ?: 72) }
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
    }

    Column(Modifier.fillMaxWidth().padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Text("签发冷启动口令", fontWeight = FontWeight.Bold, fontSize = 16.sp)
        Text("对方拿到这一行，发给自己的模型或直接执行即可开工，不再找你贴包/贴钥匙。默认 72 小时限期票。",
            fontSize = 12.sp, color = Color.Gray)

        OutlinedTextField(value = pass, onValueChange = { pass = it; err = "" },
            label = { Text("签发口令") }, singleLine = true, modifier = Modifier.fillMaxWidth())

        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            // Q3：三线齐（iAn / ai520 / 520）
            listOf("iAn", "ai520", "520").forEach { p ->
                val on = proj == p
                if (on) Button(onClick = { proj = p; if (!permanentAllowed) permanent = false },
                    shape = RoundedCornerShape(12.dp)) { Text(p) }
                else OutlinedButton(onClick = { proj = p; if (!permanentAllowed) permanent = false },
                    shape = RoundedCornerShape(12.dp)) { Text(p) }
            }
            OutlinedTextField(value = proj, onValueChange = { proj = it; if (!permanentAllowed) permanent = false },
                label = { Text("项目") }, singleLine = true, modifier = Modifier.weight(1f))
        }

        Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
            Switch(
                checked = permanent && permanentAllowed,
                enabled = permanentAllowed,
                onCheckedChange = { want ->
                    if (!want) permanent = false
                    else if (permanentAllowed) confirmPerm = true   // Q2：选永久票先二次确认
                }
            )
            Spacer(Modifier.width(8.dp))
            Text(
                when {
                    !permanentAllowed -> "限期钥匙 72h（iAn 不支持永久票）"
                    permanent -> "长期钥匙（不受到期约束）"
                    else -> "限期钥匙 72h"
                },
                fontSize = 13.sp
            )
            Spacer(Modifier.width(12.dp))
            if (!permanent || !permanentAllowed) {
                OutlinedTextField(value = hours, onValueChange = { hours = it.filter { c -> c.isDigit() } },
                    label = { Text("小时") }, singleLine = true, modifier = Modifier.width(110.dp))
            }
        }

        Button(onClick = { doIssue() }, enabled = !busy, shape = RoundedCornerShape(14.dp),
            modifier = Modifier.fillMaxWidth()) {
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

    // Q2：永久票二次确认弹窗，文案写明后果
    if (confirmPerm) {
        AlertDialog(
            onDismissRequest = { confirmPerm = false },
            title = { Text("确认签发永久票？") },
            text = { Text("永久票换出的钥匙不受到期约束，只受停手 / 名单 / 版本管控。确认要签发给 $proj 吗？") },
            confirmButton = {
                TextButton(onClick = { permanent = true; confirmPerm = false }) { Text("确认永久票") }
            },
            dismissButton = {
                TextButton(onClick = { permanent = false; confirmPerm = false }) { Text("改用 72h 限期票") }
            }
        )
    }
}
