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

// ── M0 事件流判据（v2 收口第4步，不搬 HealthScreen.kt 本体）─────────────
private data class Criterion(val id: String, val desc: String, val issue: String)
private val MCriteria = listOf(
    Criterion("GEO-0",  "事件流五字段齐", ""),
    Criterion("MUS-1",  "url_link PASS 带 laneWon", ""),
    Criterion("MUS-2",  "url_link 带 laneTried", ""),
    Criterion("PLAY-1", "play_ready durMs≥0", ""),
    Criterion("CLOUD-1","share_ls listed==total 或 truncated", "P-001"),
    Criterion("CLOUD-2","tree_toggle ↔ clean_items", "P-001"),
    Criterion("CLOUD-3","clean_hint dirErrors 提示", "P-001"),
    Criterion("SAVE-1", "save_result n_ok+n_fail==n", ""),
    Criterion("DL-1",   "dl_submit→dl_end 闭合", "P-003"),
    Criterion("DL-2",   "dl_end FAIL 带原因", "P-003"),
    Criterion("PAN-1",  "pan_op FAIL 带原因/路径", ""),
    Criterion("LED-1",  "台账每条有 criteria_id", "")
)

/** M0 十二条判据真判定（INSTR-122 C1 三态化）。
 *  null=无数据（灰，不计红绿）｜true=PASS｜false=真 FAIL。
 *  口径：空集不判绿；"没测"不算红，"没数据"不算绿；UNKNOWN 不算绿。
 *  D 级：CLOUD-3 读真实发射点 clean_hint（原 clean_items 零发射）；
 *         CLOUD-2/DL-1/DL-2 依赖零发射点 tree_toggle/clean_items/dl_submit/dl_end，
 *         按 D 级"改判据跟事实走"处置——相关 action 全缺时判 null（无数据），不假绿。 */
private fun evalMCriteria(ctx: Context): Map<String, Boolean?> {
    val ev = EventLog.recent()
    val acts = ev.map { it.action }
    val res = mutableMapOf<String, Boolean?>()
    val evEmpty = ev.isEmpty()
    res["GEO-0"] = if (evEmpty) null else ev.all {
        it.module.isNotBlank() && it.action.isNotBlank() && it.result.isNotBlank() }

    // MUS/PLAY：事件流整体空 → null（无数据）；非空但缺本 action → false（真 FAIL）
    res["MUS-1"] = if (evEmpty) null else ev.any { it.action == "url_link" && it.result == "PASS" }
    res["MUS-2"] = if (evEmpty) null else ev.any { it.action == "url_link" }
    res["PLAY-1"] = if (evEmpty) null else ev.any { it.action == "play_ready" && it.durMs >= 0 }

    val share = ev.filter { it.action == "share_ls" }
    res["CLOUD-1"] = if (share.isEmpty()) null else share.any { e ->
        e.extra["truncated"] == "true" ||
        (e.extra["listed"] != null && e.extra["listed"] == e.extra["total"]) }
    // CLOUD-2：tree_toggle/clean_items 两边都 0 → null（D 级零发射点，不假绿）
    val toggles = acts.count { it == "tree_toggle" }
    val cleans = acts.count { it == "clean_items" }
    res["CLOUD-2"] = if (toggles == 0 && cleans == 0) null else toggles <= cleans
    // CLOUD-3：D 级口径改读 clean_hint（pan.py 既有真实发射点，带 dirErrors）
    val hints = ev.filter { it.action == "clean_hint" }
    res["CLOUD-3"] = if (hints.isEmpty()) null else hints.all { it.extra["dirErrors"].isNullOrBlank() }

    val save = ev.filter { it.action == "save_result" }
    res["SAVE-1"] = if (save.isEmpty()) null else save.all { e ->
        val n = e.extra["n"]?.toIntOrNull()
        val a = e.extra["n_ok"]?.toIntOrNull() ?: 0
        val b = e.extra["n_fail"]?.toIntOrNull() ?: 0
        n == null || n == a + b }
    // DL-1/DL-2：dl_submit/dl_end 零发射点 → 两边都 0 时 null（D 级不假绿）
    val dlSubmit = acts.count { it == "dl_submit" }
    val dlEnd = acts.count { it == "dl_end" }
    res["DL-1"] = if (dlSubmit == 0 && dlEnd == 0) null else dlSubmit <= dlEnd
    val dlFails = ev.filter { it.action == "dl_end" && it.result == "FAIL" }
    res["DL-2"] = if (dlEnd == 0) null else dlFails.all { !it.extra["reason"].isNullOrBlank() }

    val panOps = ev.filter { it.action == "pan_op" && it.result == "FAIL" }
    res["PAN-1"] = if (panOps.isEmpty()) null else panOps.all { !it.extra["reason"].isNullOrBlank() }
    res["LED-1"] = null   // 未接入：iAn 台账为仓内 LEDGER.jsonl，运行时不可达且无 criteria_id
    return res
}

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

        // ② 深诊下钻面板（v0.2.38：结论卡片化置顶，原始 JSON 折叠——不再让一屏 raw 淹没结论）
        if (deepResult != null) {
            val d = deepResult!!
            val conclusionColor = when (d.state) {
                "alive" -> DiagOK
                "dead" -> DiagBAD
                "skip" -> Color.Gray
                else -> DiagWARN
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

        // ③ M0 事件流判据（v2 收口第4步）：读 EventLog.recent() 真判定，LED-1 未接入灰显
        // INSTR-122 性能：evalMCriteria 读盘+解析 JSON，不能在 composition 主线程跑——
        // 初始空 Map（12 条先灰显），LaunchedEffect(Unit) 切 IO 异步填充，避免点开诊断中心卡帧。
        var mVerdicts by remember { mutableStateOf<Map<String, Boolean?>>(emptyMap()) }
        LaunchedEffect(Unit) {
            mVerdicts = withContext(Dispatchers.IO) { evalMCriteria(ctx) }
        }
        val mGreen = mVerdicts.values.count { it == true }
        val mRed   = mVerdicts.values.count { it == false }
        PanelCard(Modifier.fillMaxWidth()) {
            Column(Modifier.padding(12.dp)) {
                Text("③ M0 事件流判据 · 绿 $mGreen / 红 $mRed",
                    style = MaterialTheme.typography.titleSmall, color = DiagPrimary)
                Spacer(Modifier.height(6.dp))
                MCriteria.forEach { c ->
                    val v = mVerdicts[c.id]
                    val na = v == null; val ok = v == true
                    val dc = when { na -> Color.Gray; ok -> DiagOK; else -> DiagBAD }
                    Row(Modifier.fillMaxWidth().padding(vertical = 2.dp),
                        verticalAlignment = Alignment.CenterVertically) {
                        Text("●", fontSize = 12.sp, color = dc)
                        Spacer(Modifier.width(6.dp))
                        Text("${c.id}  ${c.desc}", Modifier.weight(1f), fontSize = 12.sp,
                             color = if (na) Color.Gray else Color.Unspecified)
                        if (c.issue.isNotBlank())
                            Text("挂 ${c.issue}", fontSize = 10.sp, color = DiagBAD)
                        Text(when { na -> "N/A"; ok -> "PASS"; else -> "FAIL" },
                             fontSize = 11.sp, color = dc, fontFamily = FontFamily.Monospace)
                    }
                    // INSTR-122 C2：null 提示按判据区分——LED-1 保留原文案，其余统一「无数据」。
                    if (na) Text(
                        if (c.id == "LED-1") "未接入：iAn 台账为仓内 LEDGER.jsonl，无 criteria_id 字段"
                        else "无数据",
                        fontSize = 10.sp, color = Color.Gray,
                        modifier = Modifier.padding(start = 18.dp))
                }
                Spacer(Modifier.height(4.dp))
                TextButton(onClick = {
                    scope.launch { mVerdicts = withContext(Dispatchers.IO) { evalMCriteria(ctx) } }
                }) { Text("重跑判定") }
            }
        }

        // ④ 诊断包 + ⑤ 崩溃栈：次要操作，收敛为并排小按钮（v0.2.38 主次分层）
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
