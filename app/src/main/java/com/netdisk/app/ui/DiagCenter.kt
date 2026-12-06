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
    var snap by remember { mutableStateOf<DiagRegistry.Snapshot?>(null) }  // v0.2.36 快诊总览
    var report by remember { mutableStateOf("") }
    var deepResult by remember { mutableStateOf<DeepResult?>(null) }       // v0.2.36 当前模块深诊结果
    var deepModule by remember { mutableStateOf("") }                     // 正在深诊的模块名
    var diagQuick by remember { mutableStateOf(true) }   // 默认快速（只搜索），可切全链
    var busy by remember { mutableStateOf(false) }
    var msg by remember { mutableStateOf("") }

    fun copy(label: String, text: String) {
        val cm = ctx.getSystemService(Context.CLIPBOARD_SERVICE) as? android.content.ClipboardManager
        cm?.setPrimaryClip(android.content.ClipData.newPlainText(label, text))
        Toast.makeText(ctx, "$label 已复制", Toast.LENGTH_SHORT).show()
    }

    /** v0.2.36：快诊走统一注册表快照（健康分+三态统计+严重度排序），供 UI 与诊断包共用口径。 */
    fun runSelfCheck() {
        busy = true; msg = "快诊中…"
        scope.launch {
            val s = withContext(Dispatchers.IO) { DiagRegistry.snapshot(ctx) }
            snap = s
            busy = false
            msg = "快诊完成：健康分 ${s.score} · ${s.fail} 紧急 / ${s.skip} 待确认 / ${s.pass} 正常"
        }
    }

    /** v0.2.36：深诊下钻——按模块名查注册表 deep，结构化结果 + 原始报告都展示。 */
    fun runDeep(module: String) {
        if (busy) return
        busy = true; deepModule = module
        msg = if (diagQuick) "$module 深诊中（快速，约数秒）…" else "$module 深诊中（全链，约十几秒）…"
        scope.launch {
            val r = withContext(Dispatchers.IO) { DiagRegistry.deepOf(ctx, module, diagQuick) }
            deepResult = r
            busy = false
            msg = when (r.state) {
                "skip" -> "$module 无需联网深诊"
                "unknown" -> "$module 无法判定，看下方原因"
                else -> "$module 深诊完成，结论见下方"
            }
        }
    }

    fun genReport() {
        if (!authState.authorized) { msg = "请先输入授权码（或找作者要码）"; return }
        busy = true
        scope.launch {
            val text = DiagReport.build(ctx, role, deviceId, authState, deepResult)
            withContext(Dispatchers.IO) { DiagAuth.consume(ctx, role) }
            authState = DiagAuth.state(ctx, role)
            report = text
            busy = false
            msg = "诊断包已生成并复制，发我这段文本即可"
            copy("i安诊断包", text)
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

        // 主操作（v0.2.36：①快诊总览 → ②深诊下钻 → ③诊断包 → ④崩溃栈，按优先级排）
        Button(onClick = { runSelfCheck() }, modifier = Modifier.fillMaxWidth(), enabled = !busy) {
            Text(if (busy) "快诊中…" else "① 一键快诊（全板块 · 秒级不联网）")
        }
        DiagInfoHint("跑注册表全部探针：健康分 + 三态统计 + 按严重程度排序。新模块注册即纳入。")

        // ① 快诊总览：健康分环 + 三态徽标 + 严重度排序的模块行 + 每行"深诊›"入口
        if (snap != null) {
            val s = snap!!
            PanelCard(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                        Box(Modifier.size(58.dp).background(
                                if (s.score >= 80) DiagOK else if (s.score >= 50) DiagWARN else DiagBAD,
                                RoundedCornerShape(29.dp)), contentAlignment = Alignment.Center) {
                            Text("${s.score}", color = Color.White, fontSize = 20.sp, fontWeight = androidx.compose.ui.text.font.FontWeight.Bold)
                        }
                        Column {
                            Text("健康分 ${s.score}/100", style = MaterialTheme.typography.titleSmall)
                            Text("🔴 ${s.fail} 紧急 · 🟡 ${s.skip} 待确认 · 🟢 ${s.pass} 正常",
                                style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                            Text("按严重程度排序 · 异常优先", style = MaterialTheme.typography.labelSmall, color = Color.Gray)
                        }
                    }
                    s.rows.forEach { r ->
                        val color = when (r.status) {
                            ProbeResult.Status.PASS -> DiagOK
                            ProbeResult.Status.FAIL -> DiagBAD
                            ProbeResult.Status.SKIP -> DiagWARN
                        }
                        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            Box(Modifier.size(8.dp).background(color, RoundedCornerShape(4.dp)))
                            Text(r.module, Modifier.weight(1f), style = MaterialTheme.typography.bodySmall)
                            Text(r.status.name + if (r.code.isNotBlank()) " ${r.code}" else "",
                                color = color, style = MaterialTheme.typography.bodySmall)
                            TextButton(onClick = { runDeep(r.module) }, enabled = !busy) { Text("深诊›", fontSize = 11.sp) }
                        }
                        if (r.detail.isNotBlank()) Text(r.detail, color = Color.Gray, fontSize = 10.sp)
                    }
                }
            }
        }

        // ② 深诊下钻面板：quick/full 切换 + 结构化结论 + 原始报告（点上方"深诊›"才出现）
        if (deepResult != null) {
            Divider()
            Text("② 深诊下钻 · $deepModule", style = MaterialTheme.typography.titleSmall, color = DiagPrimary)
            DiagInfoHint("复用现成诊断判据，只联网读取、不写文件。unknown 不洗绿。")
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                FilterChip(selected = diagQuick, onClick = { diagQuick = !diagQuick },
                    label = { Text(if (diagQuick) "快速(仅搜索)" else "全链(含取链)") })
                TextButton(onClick = { runDeep(deepModule) }, enabled = !busy) { Text("重新深诊") }
            }
            val d = deepResult!!
            DiagInfoHint("结论：${d.stateZh} · 死因：${d.deathCause.ifBlank { "无" }} · 置信度 ${d.confidence} · 验到 ${d.deepTier} 档")
            DiagInfoHint("建议：${d.suggest.ifBlank { d.detail }}")
            Box(Modifier.fillMaxWidth().height(200.dp).background(Color(0xFFF2EFFD), RoundedCornerShape(10.dp))
                .padding(8.dp).verticalScroll(rememberScrollState())) {
                Text(d.raw.ifBlank { d.detail }, fontSize = 9.sp, fontFamily = FontFamily.Monospace)
            }
            TextButton(onClick = { copy("$deepModule 深诊结果", d.raw.ifBlank { d.detail }) }) { Text("复制深诊结果") }
        }

        Divider()
        Button(onClick = { genReport() }, modifier = Modifier.fillMaxWidth(), enabled = !busy && authState.authorized) {
            Text("③ 生成诊断包并复制（自动带当前模块）")
        }
        OutlinedButton(onClick = {
            val crash = CrashCapture.readLast(ctx)
            if (crash == null) { msg = "暂无崩溃/卡死记录" } else {
                copy("i安诊断栈", "${crash.tag}\n${crash.stack}")
                msg = if (crash.isAnr) "卡死记录已复制（免授权）" else "崩溃栈已复制（免授权）"
            }
        }, modifier = Modifier.fillMaxWidth()) { Text("④ 复制崩溃/卡死栈（免授权）") }

        if (msg.isNotBlank()) Text(msg, color = DiagPrimary, style = MaterialTheme.typography.bodySmall)

        // 诊断包预览（可再复制）
        if (report.isNotBlank()) {
            Text("诊断包预览（可复制）", style = MaterialTheme.typography.titleSmall)
            Box(Modifier.fillMaxWidth().height(220.dp).background(Color(0xFFF2EFFD), RoundedCornerShape(10.dp))
                .padding(10.dp).verticalScroll(rememberScrollState())) {
                Text(report, fontSize = 10.sp, fontFamily = FontFamily.Monospace)
            }
            TextButton(onClick = { copy("i安诊断包", report) }) { Text("再次复制诊断包") }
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
