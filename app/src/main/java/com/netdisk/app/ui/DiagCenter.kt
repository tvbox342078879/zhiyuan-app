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
import com.netdisk.app.bridge.PythonBridge
import com.netdisk.app.core.OpResult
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
    var calib by remember { mutableStateOf<org.json.JSONObject?>(null) }  // P13 线路校准结果
    var calibExpanded by remember { mutableStateOf(false) }               // P13 逐条证据折叠
    var calibRunning by remember { mutableStateOf(false) }
    var lanesMatrix by remember { mutableStateOf<org.json.JSONObject?>(null) } // P32 16条lane矩阵
    var lanesExpanded by remember { mutableStateOf(false) }
    var diagQuick by remember { mutableStateOf(true) }   // 默认快速（只搜索），可切全链
    var authExpanded by remember { mutableStateOf(false) } // v0.2.38：授权区默认收起，主操作优先
    var rawExpanded by remember { mutableStateOf(false) }  // v0.2.38：原始 JSON 默认折叠
    var authorExpanded by remember { mutableStateOf(false) } // v0.2.38：作者发码默认收起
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

    /** P13：线路校准 —— 走 lane_calibration.calibration_json，一次拿摘要+逐条证据。 */
    fun runCalibration() {
        if (busy || calibRunning) return
        calibRunning = true
        msg = "线路校准中（逐线 search 留证 + 判定内核复核，约数秒）…"
        scope.launch {
            val obj = withContext(Dispatchers.IO) {
                try {
                    val r = PythonBridge.call("lane_calibration", "calibration_json")
                    val s = when (r) {
                        is OpResult.Ok -> r.data
                        else -> ""
                    }
                    if (s.isNotBlank()) org.json.JSONObject(s) else null
                } catch (t: Throwable) { null }
            }
            calib = obj
            calibRunning = false
            msg = if (obj != null) "线路校准完成：${obj.optString("summary")}" else "线路校准失败（判据不可用）"
        }
    }

    /** P32：16 条 lane 矩阵 —— 走 music_shim.lanes_json，全量可见 + volatile 标记。 */
    fun loadLanesMatrix() {
        scope.launch {
            val obj = withContext(Dispatchers.IO) {
                try {
                    val r = PythonBridge.call("music_shim", "lanes_json")
                    val s = when (r) { is OpResult.Ok -> r.data; else -> "" }
                    if (s.isNotBlank()) org.json.JSONObject(s) else null
                } catch (t: Throwable) { null }
            }
            lanesMatrix = obj
        }
    }
    LaunchedEffect(Unit) { loadLanesMatrix() }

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
        DiagInfoHint("当前位置：${TraceLog.currentModule}${if (TraceLog.currentPage.isNotBlank()) " / ${TraceLog.currentPage}" else ""} · 本机脱敏不联网")

        // 主操作置顶（v0.2.38 重排：快诊是主功能，授权不抢占视觉焦点）
        Button(onClick = { runSelfCheck() }, modifier = Modifier.fillMaxWidth(), enabled = !busy) {
            Text(if (busy) "快诊中…" else "① 一键快诊 · 全板块秒级体检（不联网）")
        }
        DiagInfoHint("本机跑全部探针 → 健康分 + 三态 + 按严重程度排序；新模块注册即纳入。")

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

        // ①b 线路校准（P13）：假阴性/假阳性/时间，点开看逐条证据（平台/音质/state/detail）
        PanelCard(Modifier.fillMaxWidth()) {
            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("线路校准", style = MaterialTheme.typography.titleSmall, color = DiagPrimary,
                        modifier = Modifier.weight(1f))
                    TextButton(onClick = { runCalibration() }, enabled = !busy && !calibRunning) {
                        Text(if (calibRunning) "校准中…" else if (calib == null) "跑一次" else "重跑", fontSize = 11.sp)
                    }
                }
                if (calib != null) {
                    val c = calib!!
                    val fn = c.optInt("fn"); val fp = c.optInt("fp")
                    val gold = c.optInt("gold"); val neg = c.optInt("negative")
                    val pass = fp == 0 && gold > 0 && fn * 10 <= gold
                    Text("假阴性 $fn/$gold · 假阳性 $fp/$neg · ${c.optString("summary").substringBefore("  GOLD")}",
                        style = MaterialTheme.typography.bodySmall,
                        color = if (pass) DiagOK else DiagBAD)
                } else {
                    DiagInfoHint("四态判定器的准绳：GOLD 44 条（11 条非 volatile lane×2 首×2 档）本该可播，NEGATIVE 6 条不可播。点「跑一次」复核。")
                }
                TextButton(onClick = { calibExpanded = !calibExpanded }, enabled = calib != null) {
                    Text(if (calibExpanded) "收起逐条证据" else "展开逐条证据", fontSize = 11.sp)
                }
                if (calibExpanded && calib != null) {
                    val arr = calib!!.optJSONArray("rows")
                    Box(Modifier.fillMaxWidth().heightIn(max = 200.dp).background(Color(0xFFF6F3E8), RoundedCornerShape(10.dp))
                        .padding(8.dp).verticalScroll(rememberScrollState())) {
                        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                            if (arr != null) for (i in 0 until arr.length()) {
                                val r = arr.optJSONObject(i) ?: continue
                                val st = r.optString("state")
                                val stColor = when (st) {
                                    "playable" -> DiagOK; "alive" -> DiagWARN
                                    "dead" -> DiagBAD; "unknown" -> Color.Gray
                                    else -> Color.Gray
                                }
                                Text("${r.optString("type")} ${r.optString("lane")}/${r.optString("fmt")} " +
                                    "songid=${r.optString("songid").ifBlank { "-" }} → ${r.optString("state")}",
                                    fontSize = 10.sp, color = stColor)
                                Text("  ${r.optString("detail")}", fontSize = 9.sp, color = Color.Gray)
                            }
                        }
                    }
                }
            }
        }

        // ①c 线路矩阵（P32）：16 条 lane 全可见，volatile 有标记
        PanelCard(Modifier.fillMaxWidth()) {
            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("线路矩阵", style = MaterialTheme.typography.titleSmall, color = DiagPrimary,
                        modifier = Modifier.weight(1f))
                    TextButton(onClick = { lanesExpanded = !lanesExpanded }, enabled = lanesMatrix != null) {
                        Text(if (lanesExpanded) "收起" else "展开全部", fontSize = 11.sp)
                    }
                }
                if (lanesMatrix == null) {
                    DiagInfoHint("16 条取链线路加载中…")
                } else {
                    val m = lanesMatrix!!
                    val rows = m.optJSONArray("rows")
                    val volCnt = (0 until (rows?.length() ?: 0)).count { rows?.optJSONObject(it)?.optBoolean("volatile") == true }
                    Text("共 ${m.optInt("total")} 条 · 其中 $volCnt 条 volatile（波动线路，不进校准基线）",
                        style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                    if (lanesExpanded && rows != null) {
                        Box(Modifier.fillMaxWidth().heightIn(max = 220.dp).background(Color(0xFFF6F3E8), RoundedCornerShape(10.dp))
                            .padding(8.dp).verticalScroll(rememberScrollState())) {
                            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                for (i in 0 until rows.length()) {
                                    val r = rows.optJSONObject(i) ?: continue
                                    val vol = r.optBoolean("volatile")
                                    val fmts = (0 until (r.optJSONArray("formats")?.length() ?: 0))
                                        .joinToString("/") { r.optJSONArray("formats")!!.optString(it) }
                                    Text("${r.optString("platform")}/${r.optString("lane")} " +
                                        "[${r.optString("kind")}] $fmts" +
                                        (if (vol) " · volatile" else "") +
                                        (if (r.optString("note").isNotBlank()) " · ${r.optString("note")}" else ""),
                                        fontSize = 10.sp,
                                        color = if (vol) DiagWARN else DiagOK)
                                }
                            }
                        }
                    }
                }
            }
        }

        // ② 深诊下钻面板（v0.2.38：结论卡片化置顶，原始 JSON 折叠——不再让一屏 raw 淹没结论）
        if (deepResult != null) {
            val d = deepResult!!
            val conclusionColor = when (d.state) {
                "playable" -> DiagOK        // P11 四色：可播放绿
                "alive" -> DiagWARN         // 端点存活黄
                "unknown" -> Color.Gray     // 无法判定灰
                "dead" -> DiagBAD           // 失效红
                else -> Color.Gray
            }
            PanelCard(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically) {
                        Text("② 深诊 · $deepModule", style = MaterialTheme.typography.titleSmall, color = DiagPrimary)
                        TextButton(onClick = { runDeep(deepModule) }, enabled = !busy) { Text("重诊", fontSize = 11.sp) }
                    }
                    // 结论主卡：状态大字 + 死因/置信度/验到档，一眼看懂
                    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        Text(d.stateZh, color = conclusionColor,
                            style = MaterialTheme.typography.headlineSmall)
                        Column(Modifier.weight(1f)) {
                            Text("死因：${d.deathCause.ifBlank { "无" }}", style = MaterialTheme.typography.bodySmall)
                            Text("置信度 ${d.confidence} · 验到 ${d.deepTier} 档",
                                style = MaterialTheme.typography.labelSmall, color = Color.Gray)
                        }
                    }
                    val advice = d.suggest.ifBlank { d.detail }
                    if (advice.isNotBlank()) {
                        Text("建议：$advice", style = MaterialTheme.typography.bodyMedium, color = DiagPrimary)
                    }
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalAlignment = Alignment.CenterVertically) {
                        FilterChip(selected = diagQuick, onClick = { diagQuick = !diagQuick },
                            label = { Text(if (diagQuick) "快速" else "全链", fontSize = 11.sp) })
                        TextButton(onClick = { rawExpanded = !rawExpanded }) {
                            Text(if (rawExpanded) "收起原文" else "查看原文", fontSize = 11.sp)
                        }
                        TextButton(onClick = { copy("$deepModule 深诊结果", d.raw.ifBlank { d.detail }) }) {
                            Text("复制结果", fontSize = 11.sp)
                        }
                    }
                    if (rawExpanded) {
                        Box(Modifier.fillMaxWidth().heightIn(max = 180.dp).background(Color(0xFFF6F3E8), RoundedCornerShape(10.dp))
                            .padding(8.dp).verticalScroll(rememberScrollState())) {
                            Text(d.raw.ifBlank { d.detail }, fontSize = 10.sp, fontFamily = FontFamily.Monospace)
                        }
                    }
                }
            }
        }

        // ③ 诊断包 + ④ 崩溃栈：次要操作，收敛为并排小按钮（v0.2.38 主次分层）
        Divider()
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = { genReport() }, modifier = Modifier.weight(1f), enabled = !busy && authState.authorized) {
                Text("生成诊断包", fontSize = 12.sp)
            }
            OutlinedButton(onClick = {
                val crash = CrashCapture.readLast(ctx)
                if (crash == null) { msg = "暂无崩溃/卡死记录" } else {
                    copy("i安诊断栈", "${crash.tag}\n${crash.stack}")
                    msg = if (crash.isAnr) "卡死记录已复制（免授权）" else "崩溃栈已复制（免授权）"
                }
            }, modifier = Modifier.weight(1f)) { Text("复制崩溃栈", fontSize = 12.sp) }
        }

        // 授权区：默认收起为一行状态 + 「兑换/修改」入口，点开才展开输入框（v0.2.38）
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            val authText = when {
                authState.isAuthor -> "作者免码 · 无限次"
                authState.authorized -> "已授权 · 剩 ${authState.remain} 次"
                else -> "未授权（诊断包需码，崩溃栈免码）"
            }
            Text(authText, style = MaterialTheme.typography.labelSmall,
                color = if (authState.authorized || authState.isAuthor) DiagOK else DiagWARN,
                modifier = Modifier.weight(1f))
            if (!authState.isAuthor && !authState.authorized) {
                TextButton(onClick = { authExpanded = !authExpanded }) {
                    Text(if (authExpanded) "收起" else "兑换码", fontSize = 11.sp)
                }
            }
        }
        if (authExpanded && !authState.isAuthor && !authState.authorized) {
            OutlinedTextField(value = codeInput, onValueChange = { codeInput = it },
                label = { Text("授权码 ZD-次数-校验") }, singleLine = true, modifier = Modifier.fillMaxWidth())
            Button(onClick = {
                val n = DiagAuth.parseTimes(codeInput)
                if (n == null) { msg = "授权码格式或校验位不对" } else {
                    authState = DiagAuth.redeem(ctx, codeInput)
                    msg = if (authState.authorized) "兑换成功，可用 ${authState.remain} 次" else "兑换失败"
                    codeInput = ""
                    if (authState.authorized) authExpanded = false
                }
            }, modifier = Modifier.fillMaxWidth()) { Text("兑换授权码") }
        }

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

        // 作者发码格：仅作者可见，默认折叠为一行（v0.2.38 主次分层）
        if (isAuthor) {
            Divider()
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Text("🎟 作者发码（不限次）", style = MaterialTheme.typography.labelSmall, color = DiagWARN,
                    modifier = Modifier.weight(1f))
                TextButton(onClick = { authorExpanded = !authorExpanded }) {
                    Text(if (authorExpanded) "收起" else "展开", fontSize = 11.sp)
                }
            }
            if (authorExpanded) {
                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedTextField(value = genTimes, onValueChange = { genTimes = it },
                        label = { Text("次数 1-99") }, singleLine = true, modifier = Modifier.weight(1f))
                    Button(onClick = {
                        val n = genTimes.toIntOrNull()
                        if (n == null || n < 1 || n > 99) { msg = "次数需 1-99" } else {
                            val code = DiagAuth.makeCode(n)
                            copy("诊断授权码", code)
                            msg = "已生成并复制：$code（通用码，发用户即可）"
                        }
                    }) { Text("发码", fontSize = 12.sp) }
                }
            }
        }

        Text("本机计次同码同设备只算一次 · 卸载清空 · 新功能注册探针即纳入",
            style = MaterialTheme.typography.labelSmall, color = Color.Gray)
    }
}
