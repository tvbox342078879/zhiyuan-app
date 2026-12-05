package com.netdisk.app.ui

import android.content.Context
import android.widget.Toast
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.netdisk.app.control.*
import com.netdisk.app.core.Role
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

// 本文件自带配色（不复用 MainActivity 的 file-private 常量，避免跨文件访问）
private val DiagOK = Color(0xFF2E7D32)
private val DiagBAD = Color(0xFFC62828)
private val DiagWARN = Color(0xFFEF6C00)
private val DiagPrimary = Color(0xFF6D5BD0)

@Composable
private fun DiagInfoHint(text: String) {
    Text(text, style = MaterialTheme.typography.bodySmall, color = Color.Gray)
}

/**
 * 全功能通用诊断中心（P0.71）：入口公开、作者免码、本地计次。
 * - 任意板块可进；首行定位当前模块 + 触发动作，用户不用描述在哪出错。
 * - 一键自检遍历 DiagRegistry 所有探针（含以后上架的新功能）。
 * - 生成诊断包需授权（作者直达）；崩溃栈免授权可复制。
 */
@Composable
fun DiagCenterScreen(role: Role, license: com.netdisk.app.core.LicenseInfo, deviceId: String) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    val isAuthor = role == Role.AUTHOR

    var authState by remember { mutableStateOf(DiagAuth.state(ctx, role)) }
    var codeInput by remember { mutableStateOf("") }
    var genTimes by remember { mutableStateOf("3") }
    var results by remember { mutableStateOf<List<ProbeResult>>(emptyList()) }
    var report by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var msg by remember { mutableStateOf("") }

    fun copy(label: String, text: String) {
        val cm = ctx.getSystemService(Context.CLIPBOARD_SERVICE) as? android.content.ClipboardManager
        cm?.setPrimaryClip(android.content.ClipData.newPlainText(label, text))
        Toast.makeText(ctx, "$label 已复制", Toast.LENGTH_SHORT).show()
    }

    fun runSelfCheck() {
        busy = true; msg = "自检中…"
        scope.launch {
            val list = withContext(Dispatchers.IO) {
                DiagRegistry.all().map { p ->
                    try { p.probe(ctx) }
                    catch (e: Throwable) { ProbeResult(p.module, ProbeResult.Status.FAIL, "${p.module}-EX", e.toString().take(60)) }
                }
            }
            results = list
            busy = false
            msg = "自检完成：${list.count { it.status == ProbeResult.Status.FAIL }} 项异常"
        }
    }

    fun genReport() {
        if (!authState.authorized) { msg = "请先输入授权码（或找作者要码）"; return }
        busy = true
        scope.launch {
            val text = DiagReport.build(ctx, role, deviceId, authState)
            withContext(Dispatchers.IO) { DiagAuth.consume(ctx, role) }
            authState = DiagAuth.state(ctx, role)
            report = text
            busy = false
            msg = "诊断包已生成并复制，发我这段文本即可"
            copy("知源诊断包", text)
        }
    }

    // 滚动交给 AppShell 外层 Column(verticalScroll(pageScroll))：内层再套 verticalScroll
    // 会因父级无限高度约束触发 IllegalStateException（真机栈已证实），故此处不套。
    Column(Modifier.fillMaxWidth().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("🛠 诊断中心", style = MaterialTheme.typography.titleLarge, color = DiagPrimary)
        DiagInfoHint("全功能通用诊断：当前所有板块 + 以后上架的功能都能查问题。全程本机、脱敏、不联网。")
        Text("当前位置：${TraceLog.currentModule}${if (TraceLog.currentPage.isNotBlank()) " / ${TraceLog.currentPage}" else ""}",
            style = MaterialTheme.typography.bodySmall, color = Color.Gray)

        // 授权状态
        PanelCard(Modifier.fillMaxWidth()) {
            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("授权状态", style = MaterialTheme.typography.titleSmall)
                if (authState.isAuthor) {
                    Text("作者免码直达 · 无限次使用", color = DiagOK, style = MaterialTheme.typography.bodyMedium)
                } else if (authState.authorized) {
                    Text("已授权 · 剩余 ${authState.remain} 次", color = DiagOK, style = MaterialTheme.typography.bodyMedium)
                } else {
                    Text("未授权 · 输码后可生成完整诊断包（崩溃栈无需授权）", color = DiagWARN, style = MaterialTheme.typography.bodySmall)
                    OutlinedTextField(value = codeInput, onValueChange = { codeInput = it },
                        label = { Text("授权码 ZD-次数-校验") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                    Button(onClick = {
                        val n = DiagAuth.parseTimes(codeInput)
                        if (n == null) { msg = "授权码格式或校验位不对" } else {
                            authState = DiagAuth.redeem(ctx, codeInput)
                            msg = if (authState.authorized) "兑换成功，可用 ${authState.remain} 次" else "兑换失败"
                            codeInput = ""
                        }
                    }, modifier = Modifier.fillMaxWidth()) { Text("兑换授权码") }
                }
            }
        }

        // 主操作
        Button(onClick = { runSelfCheck() }, modifier = Modifier.fillMaxWidth(), enabled = !busy) {
            Text(if (busy) "处理中…" else "① 一键自检（全模块探针）")
        }
        Button(onClick = { genReport() }, modifier = Modifier.fillMaxWidth(), enabled = !busy && authState.authorized) {
            Text("② 生成诊断包并复制（自动带当前模块）")
        }
        OutlinedButton(onClick = {
            val crash = CrashCapture.readLast(ctx)
            if (crash == null) { msg = "暂无崩溃/卡死记录" } else {
                copy("知源诊断栈", "${crash.tag}\n${crash.stack}")
                msg = if (crash.isAnr) "卡死记录已复制（免授权）" else "崩溃栈已复制（免授权）"
            }
        }, modifier = Modifier.fillMaxWidth()) { Text("③ 复制崩溃/卡死栈（免授权）") }

        if (msg.isNotBlank()) Text(msg, color = DiagPrimary, style = MaterialTheme.typography.bodySmall)

        // 自检结果
        if (results.isNotEmpty()) {
            Text("自检结果", style = MaterialTheme.typography.titleSmall)
            results.forEach { r ->
                val color = when (r.status) {
                    ProbeResult.Status.PASS -> DiagOK
                    ProbeResult.Status.FAIL -> DiagBAD
                    ProbeResult.Status.SKIP -> DiagWARN
                }
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text(r.module, Modifier.weight(1f), style = MaterialTheme.typography.bodySmall)
                    Text(r.status.name + if (r.code.isNotBlank()) " ${r.code}" else "",
                        color = color, style = MaterialTheme.typography.bodySmall)
                }
                if (r.detail.isNotBlank()) Text(r.detail, color = Color.Gray, fontSize = 10.sp)
            }
        }

        // 诊断包预览（可再复制）
        if (report.isNotBlank()) {
            Text("诊断包预览（可复制）", style = MaterialTheme.typography.titleSmall)
            Box(Modifier.fillMaxWidth().height(220.dp).background(Color(0xFFF2EFFD), RoundedCornerShape(10.dp))
                .padding(10.dp).verticalScroll(rememberScrollState())) {
                Text(report, fontSize = 10.sp, fontFamily = FontFamily.Monospace)
            }
            TextButton(onClick = { copy("知源诊断包", report) }) { Text("再次复制诊断包") }
        }

        // 作者发码格：仅作者可见，发码不限次
        if (isAuthor) {
            Divider()
            PanelCard(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("🎟 作者发码（仅你可见 · 不限次）", style = MaterialTheme.typography.titleSmall, color = DiagWARN)
                    OutlinedTextField(value = genTimes, onValueChange = { genTimes = it },
                        label = { Text("可用次数 1-99") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                    Button(onClick = {
                        val n = genTimes.toIntOrNull()
                        if (n == null || n < 1 || n > 99) { msg = "次数需 1-99" } else {
                            val code = DiagAuth.makeCode(n)
                            copy("诊断授权码", code)
                            msg = "已生成并复制：$code（通用码，发用户即可）"
                        }
                    }, modifier = Modifier.fillMaxWidth()) { Text("生成授权码并复制") }
                }
            }
        }

        Text("机制边界：本地计次同码同设备只算一次；卸载清空；新功能上架注册探针即自动纳入诊断。",
            style = MaterialTheme.typography.labelSmall, color = Color.Gray)
    }
}
