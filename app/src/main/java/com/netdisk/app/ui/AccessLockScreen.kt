package com.netdisk.app.ui

import android.widget.Toast
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.netdisk.app.control.AccountClient
import com.netdisk.app.control.AccountStore
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/**
 * 设备锁页（新用户 24h 体验到期未注册 / 被封禁时整页覆盖）。
 * 唯一出路：注册或登录账号；注册成功即解锁为青铜。返回键吞掉，防绕过。
 */
@Composable
fun AccessLockScreen(deviceId: String, reason: String, onUnlocked: () -> Unit) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    var showDlg by remember { mutableStateOf(false) }
    var busy by remember { mutableStateOf(false) }

    BackHandler(enabled = true) { /* 锁页吞返回 */ }

    Box(
        Modifier.fillMaxSize().background(
            Brush.verticalGradient(listOf(androidx.compose.ui.graphics.Color(0xFFFFF6E4), androidx.compose.ui.graphics.Color(0xFFFDF3E0)))
        ),
        contentAlignment = Alignment.Center
    ) {
        Column(
            Modifier.fillMaxWidth().padding(28.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            Text("🛡", fontSize = 52.sp)
            Text("i安 · 设备已锁定", fontSize = 22.sp, fontWeight = FontWeight.Bold,
                color = androidx.compose.ui.graphics.Color(0xFF2F2B3A))
            Text(reason, fontSize = 13.sp, color = androidx.compose.ui.graphics.Color(0xFF8A5A00),
                modifier = Modifier.padding(horizontal = 12.dp), textAlign = androidx.compose.ui.text.style.TextAlign.Center)
            Spacer(Modifier.height(2.dp))
            Text("注册账号后即可解锁青铜权益，资料/角色/签到跟账号走、换机不丢。",
                fontSize = 12.sp, color = androidx.compose.ui.graphics.Color(0xFF6B6552),
                textAlign = androidx.compose.ui.text.style.TextAlign.Center)
            Button(onClick = { showDlg = true }, modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(14.dp)) {
                Text(if (AccountStore.isLoggedIn(ctx)) "登录账号解锁" else "注册账号解锁")
            }
            OutlinedButton(onClick = {
                busy = true
                scope.launch(Dispatchers.IO) {
                    val r = runCatching { AccountClient.deviceState(deviceId) }.getOrNull()
                    withContext(Dispatchers.Main) {
                        busy = false
                        if (r?.ok == true && r.deviceState?.registered == true && r.deviceState?.banned != true) {
                            Toast.makeText(ctx, "账号已识别，解锁中", Toast.LENGTH_SHORT).show()
                            onUnlocked()
                        } else {
                            Toast.makeText(ctx, "尚未识别到有效注册账号，请先注册/登录", Toast.LENGTH_SHORT).show()
                        }
                    }
                }
            }, modifier = Modifier.fillMaxWidth(), enabled = !busy,
                shape = RoundedCornerShape(14.dp)) {
                Text(if (busy) "检测中…" else "我已注册，重新检测")
            }
            Text("设备号：$deviceId", fontSize = 10.sp, color = androidx.compose.ui.graphics.Color(0xFFAAA6A0))
        }
    }

    if (showDlg) {
        AccountDialog(deviceId, onDismiss = { showDlg = false },
            onDone = { msg, _, _, _ ->
                Toast.makeText(ctx, msg, Toast.LENGTH_SHORT).show()
                showDlg = false
                onUnlocked()
            })
    }
}
