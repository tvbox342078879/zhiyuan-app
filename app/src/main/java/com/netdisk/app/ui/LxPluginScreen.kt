package com.netdisk.app.ui

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.netdisk.app.control.lx.LxPlatform
import com.netdisk.app.control.lx.LxPluginRepo
import com.netdisk.app.control.lx.LxPluginStore
import com.netdisk.app.control.lx.LxSourceRecord
import com.netdisk.app.core.OpResult
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

private val PluginCream = Color(0xFFFDF6F0)
private val PluginCard = Color(0xFFFFF9F4)
private val PluginAccent = Color(0xFFC4724A)
private val PluginInk = Color(0xFF2B2320)
private val PluginSub = Color(0xFF9A8B80)

/** 音源插件管理页（Step 4）：填 .js 脚本地址或订阅 .json 清单 → 导入 → 启停/删除。
 *  与音乐页共用汽水式暖色视觉；纯 Column 不套内层滚动（MO-12：AppShell 外层已有 pageScroll）。 */
@Composable
fun LxPluginScreen(onBack: () -> Unit) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    var url by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var tip by remember { mutableStateOf("填 .js 脚本地址，或 .json 订阅清单地址（自动识别）") }
    var records by remember { mutableStateOf<List<LxSourceRecord>>(emptyList()) }

    fun refresh() { records = LxPluginStore.list(ctx) }
    LaunchedEffect(Unit) { withContext(Dispatchers.IO) { refresh() } }

    fun doImport() {
        if (url.isBlank() || busy) return
        busy = true; tip = "导入中…"
        scope.launch {
            val r = withContext(Dispatchers.IO) { LxPluginRepo.importSmart(ctx, url.trim()) }
            busy = false
            tip = when (r) {
                is OpResult.Ok -> r.data.joinToString("\n")
                is OpResult.Err -> "导入失败：${r.reason}"
                is OpResult.Unknown -> "无法判定：${r.reason}"
            }
            refresh()
        }
    }

    // 本地导入：系统文件选择器选 .js / .json，读文本走同一条判定链路
    val picker = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        if (uri == null || busy) return@rememberLauncherForActivityResult
        busy = true; tip = "读取本地文件…"
        scope.launch {
            val out = withContext(Dispatchers.IO) {
                val text = runCatching {
                    ctx.contentResolver.openInputStream(uri)?.bufferedReader(Charsets.UTF_8)?.use { it.readText() }
                }.getOrNull()
                if (text == null) OpResult.Err("读不到本地文件内容", false)
                else LxPluginRepo.importText(ctx, text, uri.toString())
            }
            busy = false
            tip = when (out) {
                is OpResult.Ok -> out.data.joinToString("\n")
                is OpResult.Err -> "导入失败：${out.reason}"
                is OpResult.Unknown -> "无法判定：${out.reason}"
            }
            refresh()
        }
    }

    fun toggle(rec: LxSourceRecord) {
        scope.launch {
            withContext(Dispatchers.IO) { LxPluginRepo.setEnabled(ctx, rec.id, !rec.enabled) }
            refresh()
        }
    }

    fun del(rec: LxSourceRecord) {
        scope.launch {
            withContext(Dispatchers.IO) { LxPluginRepo.remove(ctx, rec.id) }
            refresh()
        }
    }

    Column(Modifier.fillMaxSize().background(PluginCream)) {
        Column(Modifier.fillMaxSize().padding(horizontal = 18.dp, vertical = 14.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                PageNavBack(onBack)
                Spacer(Modifier.width(6.dp))
                Column {
                    Text("音源插件", fontSize = 26.sp, fontWeight = FontWeight.Bold, color = PluginInk)
                    Text("LX 自定义音源 · 插件优先 · 七源兜底", fontSize = 11.sp, color = PluginAccent)
                }
            }
            OutlinedTextField(
                value = url,
                onValueChange = { url = it },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true,
                shape = RoundedCornerShape(20.dp),
                colors = OutlinedTextFieldDefaults.colors(
                    focusedBorderColor = PluginAccent, unfocusedBorderColor = Color(0xFFEADBD0),
                    focusedContainerColor = PluginCard, unfocusedContainerColor = PluginCard,
                    cursorColor = PluginAccent),
                leadingIcon = { Text("🔗", fontSize = 13.sp) },
                placeholder = { Text("https://…/source.js 或 …/plugins.json", fontSize = 12.sp, color = PluginSub) },
                keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
                keyboardActions = KeyboardActions(onDone = { doImport() }))
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Button(
                    onClick = { doImport() },
                    enabled = !busy && url.isNotBlank(),
                    modifier = Modifier.weight(1f).height(44.dp),
                    shape = RoundedCornerShape(22.dp),
                    colors = ButtonDefaults.buttonColors(containerColor = PluginAccent)) {
                    Text(if (busy) "导入中…" else "导入", fontSize = 14.sp, color = Color.White)
                }
                OutlinedButton(
                    onClick = { picker.launch("*/*") },
                    enabled = !busy,
                    modifier = Modifier.weight(1f).height(44.dp),
                    shape = RoundedCornerShape(22.dp),
                    colors = ButtonDefaults.outlinedButtonColors(contentColor = PluginAccent)) {
                    Text("本地导入", fontSize = 14.sp)
                }
            }
            Text(tip, fontSize = 12.sp, color = PluginAccent)

            Text("已装插件 ${records.size}", fontSize = 15.sp, fontWeight = FontWeight.Bold, color = PluginInk)
            if (records.isEmpty()) {
                Text("还没有插件。粘贴 LX 音源的 .js / .json 地址点「导入」，或点「本地导入」从手机里选文件。",
                    fontSize = 12.sp, color = PluginSub)
            }
            records.forEach { rec ->
                Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp))
                    .background(PluginCard).padding(12.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text("${rec.name} v${rec.version}", fontSize = 14.sp,
                                fontWeight = FontWeight.SemiBold, color = PluginInk,
                                maxLines = 1, overflow = TextOverflow.Ellipsis)
                            Text(rec.author.ifBlank { rec.description.take(40) }, fontSize = 11.sp,
                                color = PluginSub, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        }
                        Switch(checked = rec.enabled, onCheckedChange = { toggle(rec) })
                    }
                    val caps = rec.capabilities.keys.mapNotNull { k -> LxPlatform.labels[k] }
                    if (caps.isNotEmpty()) {
                        Text("支持：${caps.joinToString(" / ")}", fontSize = 11.sp, color = PluginAccent)
                    }
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
                        Text("删除", fontSize = 12.sp, color = Color(0xFFD25B4A),
                            modifier = Modifier.clickable { del(rec) }.padding(4.dp))
                    }
                }
            }
            Text("说明：手机版 / 桌面版（CommonJS）插件均支持；点歌即插件优先取链，坏链自动换源，失败退回 i Music 曲库。",
                fontSize = 11.sp, color = PluginSub)
        }
    }
}
