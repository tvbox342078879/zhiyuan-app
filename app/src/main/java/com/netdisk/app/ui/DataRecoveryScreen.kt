package com.netdisk.app.ui

import android.content.Context
import android.widget.Toast
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.netdisk.app.control.LedgerBackup
import com.netdisk.app.control.LedgerCrypto
import kotlinx.coroutines.launch

/**
 * 阶段2 数据找回通道（权益二级页）。
 * - 作为权益宫格的子页挂在 rightsOpen 状态机里，滚动交给 AppShell 外层，内层不再套 verticalScroll
 *   （P0.71 真机栈已证实内层滚动触发 infinity height 崩溃）。
 * - 顶部：设恢复口令（只存校验串，不存原文）+ 填 GitHub token（MODE_PRIVATE，手贴）。
 * - 备份：聚合台账 → 加密 → 推私有仓。
 * - 找回：列仓内全部设备（换机后 hash 变了也能看到旧设备）→ 选一台 → 输口令解密 → 确认合并。
 */
private val RECOVERY_OK = Color(0xFF2E7D32)
private val RECOVERY_WARN = Color(0xFFEF6C00)

@Composable
private fun RecoveryHint(text: String) {
    PanelCard {
        Text(text, Modifier.padding(12.dp), fontSize = 13.sp, color = Color(0xFF5B4BA8))
    }
}

@Composable
fun DataRecoveryScreen(ctx: Context, deviceId: String, isAuthor: Boolean) {
    val scope = rememberCoroutineScope()
    var pass by remember { mutableStateOf("") }
    var passSet by remember { mutableStateOf(LedgerBackup.hasVerifier(ctx)) }
    // 更换口令：当前口令验证值独立，绝不再复用 pass（passSet=true 时 pass 恒空，
    // 原「更换口令」按钮用 pass 校验 → 必弹「口令不正确」死循环，与 MO-14 同型）。
    var changeOldPass by remember { mutableStateOf("") }
    var changingPass by remember { mutableStateOf(false) }
    var token by remember { mutableStateOf(LedgerBackup.getToken(ctx)) }
    var tokenShown by remember { mutableStateOf(false) }

    var phase by remember { mutableStateOf(0) }  // 0=主菜单 1=备份中 2=找回列表 3=确认恢复 4=结果
    var message by remember { mutableStateOf("") }
    var devices by remember { mutableStateOf<List<LedgerBackup.RemoteDevice>>(emptyList()) }
    var selected by remember { mutableStateOf<LedgerBackup.RemoteDevice?>(null) }
    var recoveryPass by remember { mutableStateOf("") }
    // 备份时验证用：与①区的设置/更换口令解耦（设置后 pass 会被清空，
    // 原实现复用 pass 导致「已设口令却无处输入」——真机反馈 bug）
    var backupPass by remember { mutableStateOf("") }
    var restorePreview by remember { mutableStateOf<org.json.JSONObject?>(null) }
    var restoreResult by remember { mutableStateOf<LedgerBackup.RestoreResult?>(null) }

    fun requireSetup(): Boolean {
        if (!passSet && !LedgerCrypto.acceptable(pass)) {
            Toast.makeText(ctx, "恢复口令至少 6 位", Toast.LENGTH_SHORT).show(); return false
        }
        if (token.isBlank()) {
            Toast.makeText(ctx, "请先粘贴 GitHub token", Toast.LENGTH_SHORT).show(); return false
        }
        return true
    }

    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        RecoveryHint("台账上私有仓 · 端到端加密（口令只有你知道）· 换机从仓找回，不依赖本机")

        // ── 恢复口令 ──
        PanelCard(Modifier.fillMaxWidth()) {
            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("① 恢复口令（解密密钥，忘了无法找回）", style = MaterialTheme.typography.titleSmall)
                if (passSet) {
                    Text("✓ 本机已设置恢复口令", color = RECOVERY_OK, fontSize = 13.sp)
                    if (!changingPass) {
                        TextButton(onClick = { changingPass = true; changeOldPass = "" }) { Text("更换口令") }
                    } else {
                        // 独立的旧口令验证框（仅本次校验，不存本机），验证通过才清 verifier 进入重设
                        OutlinedTextField(
                            value = changeOldPass, onValueChange = { changeOldPass = it },
                            label = { Text("输入当前恢复口令以验证（仅本次校验，不存本机）") },
                            visualTransformation = PasswordVisualTransformation(),
                            modifier = Modifier.fillMaxWidth(), singleLine = true,
                        )
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            Button(onClick = {
                                if (LedgerBackup.verifyPass(ctx, changeOldPass)) {
                                    LedgerBackup.clearVerifier(ctx)
                                    passSet = false; pass = ""; changeOldPass = ""; changingPass = false
                                    Toast.makeText(ctx, "旧口令已验证，请设新口令", Toast.LENGTH_SHORT).show()
                                } else Toast.makeText(ctx, "当前口令不正确", Toast.LENGTH_SHORT).show()
                            }) { Text("验证并更换") }
                            TextButton(onClick = { changingPass = false; changeOldPass = "" }) { Text("取消") }
                        }
                    }
                } else {
                    OutlinedTextField(
                        value = pass, onValueChange = { pass = it },
                        label = { Text("设一个 ≥6 位的恢复口令") },
                        visualTransformation = PasswordVisualTransformation(),
                        modifier = Modifier.fillMaxWidth(), singleLine = true,
                    )
                    Button(onClick = {
                        if (!LedgerCrypto.acceptable(pass)) Toast.makeText(ctx, "至少 6 位", Toast.LENGTH_SHORT).show()
                        else {
                            LedgerBackup.saveVerifier(ctx, pass)
                            passSet = true; pass = ""
                            Toast.makeText(ctx, "恢复口令已设置", Toast.LENGTH_SHORT).show()
                        }
                    }) { Text("设置恢复口令") }
                }
            }
        }

        // ── GitHub token ──
        PanelCard(Modifier.fillMaxWidth()) {
            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("② GitHub token（fine-grained，仅此仓 contents:write）", style = MaterialTheme.typography.titleSmall)
                OutlinedTextField(
                    value = token, onValueChange = { token = it },
                    label = { Text("粘贴 token，仅存本机、不上传别处") },
                    visualTransformation = if (tokenShown) androidx.compose.ui.text.input.VisualTransformation.None
                        else PasswordVisualTransformation(),
                    modifier = Modifier.fillMaxWidth(), minLines = 2, maxLines = 4,
                )
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    TextButton(onClick = { tokenShown = !tokenShown }) { Text(if (tokenShown) "隐藏" else "显示") }
                    Button(onClick = {
                        LedgerBackup.saveToken(ctx, token)
                        Toast.makeText(ctx, "token 已存本机", Toast.LENGTH_SHORT).show()
                    }) { Text("保存 token") }
                    if (LedgerBackup.hasToken(ctx)) {
                        TextButton(onClick = {
                            LedgerBackup.clearToken(ctx); token = ""
                            Toast.makeText(ctx, "token 已清除", Toast.LENGTH_SHORT).show()
                        }) { Text("清除") }
                    }
                }
                Text("token 随手机丢失无所谓：新机重新生成一个贴进来即可，仓和口令在就能找回。",
                    fontSize = 12.sp, color = Color.Gray)
            }
        }

        // ── 操作区 ──
        PanelCard(Modifier.fillMaxWidth()) {
            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Text("③ 备份 / 找回", style = MaterialTheme.typography.titleSmall)
                // 已设口令时必须给出当场输入入口（否则提示让输却没有框——真机反馈）
                if (passSet) {
                    OutlinedTextField(
                        value = backupPass, onValueChange = { backupPass = it },
                        label = { Text("输入已设置的恢复口令（仅本次校验，不存本机）") },
                        visualTransformation = PasswordVisualTransformation(),
                        modifier = Modifier.fillMaxWidth(), singleLine = true,
                    )
                }
                Button(onClick = {
                    if (!requireSetup()) return@Button
                    val effectivePass = if (passSet) backupPass else pass
                    if (passSet && !LedgerBackup.verifyPass(ctx, effectivePass)) {
                        Toast.makeText(ctx, "恢复口令不正确", Toast.LENGTH_SHORT).show(); return@Button
                    }
                    if (!passSet && !LedgerCrypto.acceptable(effectivePass)) {
                        Toast.makeText(ctx, "恢复口令至少 6 位", Toast.LENGTH_SHORT).show(); return@Button
                    }
                    phase = 1; message = "正在加密并上传…"
                    scope.launch {
                        val r = LedgerBackup.upload(ctx, deviceId, isAuthor, effectivePass)
                        message = r.message; phase = 0
                        Toast.makeText(ctx, r.message, Toast.LENGTH_LONG).show()
                    }
                }, modifier = Modifier.fillMaxWidth(), enabled = phase == 0) {
                    Text(if (phase == 1) "备份中…" else "📤 备份台账到仓")
                }

                Button(onClick = {
                    if (!requireSetup()) return@Button
                    phase = 2; message = "正在读取仓内设备列表…"
                    scope.launch {
                        devices = LedgerBackup.listDevices(ctx)
                        message = if (devices.isEmpty()) "仓内暂无台账或 token 无权限" else "共 ${devices.size} 台设备的台账"
                        Toast.makeText(ctx, message, Toast.LENGTH_SHORT).show()
                    }
                }, modifier = Modifier.fillMaxWidth(), enabled = phase == 0) {
                    Text("📥 从仓找回")
                }

                if (phase == 1 || (phase == 2 && message.contains("读取"))) {
                    Text(message, color = Color.Gray, fontSize = 13.sp)
                }
            }
        }

        // ── 找回：设备列表 ──
        if (phase == 2 && devices.isNotEmpty()) {
            PanelCard(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("选一台设备（换机后旧设备 hash 与本机不同，正常）", style = MaterialTheme.typography.titleSmall)
                    devices.forEach { d ->
                        PanelCard(Modifier.fillMaxWidth().clickable {
                            selected = d; phase = 3; recoveryPass = ""; restorePreview = null
                        }) {
                            Column(Modifier.padding(12.dp)) {
                                Text("设备 ${d.hash.take(8)}…", fontSize = 14.sp)
                                Text("台账 ${d.size / 1024} KB", fontSize = 12.sp, color = Color.Gray)
                            }
                        }
                    }
                    TextButton(onClick = { phase = 0 }) { Text("取消") }
                }
            }
        } else if (phase == 2 && devices.isEmpty() && message.isNotBlank()) {
            Text(message, color = RECOVERY_WARN, fontSize = 13.sp)
            TextButton(onClick = { phase = 0 }) { Text("返回") }
        }

        // ── 找回：输口令解密 + 预览 ──
        if (phase == 3 && selected != null) {
            PanelCard(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("解密设备 ${selected!!.hash.take(8)}… 的台账", style = MaterialTheme.typography.titleSmall)
                    OutlinedTextField(
                        value = recoveryPass, onValueChange = { recoveryPass = it },
                        label = { Text("输入该台账的恢复口令") },
                        visualTransformation = PasswordVisualTransformation(),
                        modifier = Modifier.fillMaxWidth(), singleLine = true,
                    )
                    Button(onClick = {
                        scope.launch {
                            val r = LedgerBackup.download(ctx, selected!!.path, recoveryPass)
                            if (r.ok && r.data != null) {
                                restorePreview = r.data; message = "解密成功，请确认恢复"
                            } else {
                                message = r.message; Toast.makeText(ctx, r.message, Toast.LENGTH_LONG).show()
                            }
                        }
                    }, modifier = Modifier.fillMaxWidth()) { Text("解密并预览") }

                    restorePreview?.let { data ->
                        val secs = data.optJSONArray("sections")
                        Text("台账内容：", style = MaterialTheme.typography.titleSmall)
                        Text("备份时间：${java.text.SimpleDateFormat("yyyy-MM-dd HH:mm", java.util.Locale.getDefault()).format(java.util.Date(data.optLong("ts")))}",
                            fontSize = 13.sp, color = Color.Gray)
                        if (secs != null) {
                            (0 until secs.length()).forEach { i ->
                                Text("· ${secs.optString(i)}", fontSize = 13.sp)
                            }
                        }
                        Text("恢复会覆盖本机同名项；下载历史按文件去重追加。密码箱只恢复开通态，密码需重设。",
                            fontSize = 12.sp, color = RECOVERY_WARN)
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            Button(onClick = {
                                scope.launch {
                                    val rr = LedgerBackup.restore(ctx, data)
                                    restoreResult = rr; phase = 4
                                }
                            }) { Text("确认恢复") }
                            TextButton(onClick = { phase = 2 }) { Text("返回") }
                        }
                    }
                    if (restorePreview == null && message.isNotBlank()) {
                        Text(message, color = RECOVERY_WARN, fontSize = 13.sp)
                    }
                }
            }
        }

        // ── 结果 ──
        if (phase == 4 && restoreResult != null) {
            PanelCard(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text("✓ 恢复完成", style = MaterialTheme.typography.titleMedium, color = RECOVERY_OK)
                    restoreResult!!.applied.forEach { Text("· 已恢复：$it", fontSize = 13.sp) }
                    restoreResult!!.skipped.forEach { Text("· 跳过：$it", fontSize = 13.sp, color = RECOVERY_WARN) }
                    TextButton(onClick = { phase = 0; restoreResult = null }) { Text("完成") }
                }
            }
        }
    }
}
