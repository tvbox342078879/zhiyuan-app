package com.netdisk.app.ui

import android.content.Intent
import android.net.Uri
import android.widget.Toast
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.netdisk.app.BuildConfig
import com.netdisk.app.core.Role
import com.netdisk.app.control.UpdateClient
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/**
 * 权益页「检查更新」二级面板（v0.1.3 策略化）。
 * 版本信息全员可见；网盘转存全员可用（作者收益）；自动下载平时隐藏，作者开关开才对普通用户出现，作者号豁免；
 * 强制态下普通用户不可关闭/不可返回，只走网盘转存；作者开关写云端 update.json，下次检查生效。
 */
@Composable
fun UpdatePanel(role: Role = Role.GUEST) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    val isAuthor = role == Role.AUTHOR
    // 0=未查 1=查中 2=有新版 3=已是最新 4=失败 5=下载中 6=待安装
    var phase by remember { mutableStateOf(0) }
    var info by remember { mutableStateOf<UpdateClient.Info?>(null) }
    var err by remember { mutableStateOf("") }
    var pct by remember { mutableStateOf(0) }
    var doneB by remember { mutableStateOf(0L) }
    var totalB by remember { mutableStateOf(0L) }
    var speedB by remember { mutableStateOf(0L) }
    var dl by remember { mutableStateOf<UpdateClient.DlResult?>(null) }

    fun applyInfo(i: UpdateClient.Info) {
        info = i
        val hasNew = i.versionCode > BuildConfig.VERSION_CODE
        phase = if (!i.updateEnabled || !hasNew) 3 else 2
    }

    fun doCheck() {
        if (phase == 1 || phase == 5) return
        phase = 1; err = ""
        scope.launch {
            when (val r = withContext(Dispatchers.IO) { UpdateClient.check() }) {
                is UpdateClient.Result.Ok -> applyInfo(r.info)
                is UpdateClient.Result.Err -> { err = r.msg; phase = 4 }
            }
        }
    }

    fun doDownload(i: UpdateClient.Info) {
        if (phase == 5) return
        phase = 5; pct = 0; doneB = 0L; totalB = i.size; speedB = 0L; dl = null
        scope.launch {
            val r = withContext(Dispatchers.IO) {
                UpdateClient.download(ctx, i) { d, t, s ->
                    doneB = d; totalB = t; speedB = s
                    pct = if (t > 0) (d * 100 / t).toInt().coerceIn(0, 100) else 0
                }
            }
            dl = r
            phase = when (r) {
                is UpdateClient.DlResult.Ok -> 6
                is UpdateClient.DlResult.Err -> { err = r.msg; 4 }
            }
        }
    }

    fun openLink(url: String) {
        runCatching { ctx.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }
            .onFailure { Toast.makeText(ctx, "无法打开浏览器：${it.message}", Toast.LENGTH_SHORT).show() }
    }

    fun copyCode(code: String) {
        if (code.isBlank()) return
        val cm = ctx.getSystemService(android.content.Context.CLIPBOARD_SERVICE) as? android.content.ClipboardManager
        cm?.setPrimaryClip(android.content.ClipData.newPlainText("提取码", code))
        Toast.makeText(ctx, "提取码 $code 已复制", Toast.LENGTH_SHORT).show()
    }

    LaunchedEffect(Unit) { doCheck() }

    // 强制态：普通用户不可返回/不可关闭（作者豁免）
    val locked = phase == 2 && info?.force == true && !isAuthor
    AppNav.updateLocked = locked
    DisposableEffect(locked) { onDispose { if (locked) AppNav.updateLocked = false } }
    androidx.activity.compose.BackHandler(enabled = locked) { /* 吞掉系统返回 */ }

    val card = Modifier.fillMaxWidth()
        .background(Color(0xFFFFFCF0), RoundedCornerShape(12.dp))
        .padding(14.dp)
    val orange = Color(0xFFDC5A2B)
    val orangeSoft = Color(0xFFFFF4EE)
    val red = Color(0xFFC0392B)

    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(
            "当前版本：v${BuildConfig.APP_VERSION}（code ${BuildConfig.VERSION_CODE}）",
            fontSize = 14.sp, fontWeight = FontWeight.Medium, color = Color(0xFF3A3520)
        )
        when (phase) {
            1 -> Text("正在检查更新…（查询云端清单）", color = Color.Gray, fontSize = 13.sp)
            3 -> Column(card) {
                Text(if (info?.updateEnabled == false) "更新已暂停" else "已是最新版本", fontWeight = FontWeight.Medium)
                Text(if (info?.updateEnabled == false) "作者已关闭更新入口" else "云端版本与本机一致",
                    fontSize = 12.sp, color = Color.Gray)
            }
            4 -> Column(card) {
                Text("无法判定是否有新版本", fontWeight = FontWeight.Medium, color = red)
                Text(err, fontSize = 12.sp, color = Color.Gray)
                Text("重试检查", color = orange, fontSize = 13.sp,
                    modifier = Modifier.clickable { doCheck() }.padding(top = 8.dp))
            }
            2 -> info?.let { i ->
                if (i.force && !isAuthor) {
                    Column(Modifier.fillMaxWidth()
                        .background(Color(0xFFFFF0ED), RoundedCornerShape(12.dp))
                        .padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text("发现新版本，必须更新", fontSize = 15.sp, fontWeight = FontWeight.Bold, color = red)
                        Text("当前版本已停止服务，请转到网盘下载新版安装后继续使用",
                            fontSize = 12.sp, color = Color(0xFF8A5048))
                        Text("此页不可关闭、不可返回 · 无「稍后再说」", fontSize = 10.sp, color = Color.Gray)
                    }
                }
                Column(card, verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("发现新版本：v${i.versionName}（code ${i.versionCode}）", fontWeight = FontWeight.Medium)
                    Text(i.notes, fontSize = 12.sp, color = Color(0xFF555048))
                    // 自动下载：作者豁免常驻；普通用户仅云端 autoDownload=true 时出现；强制态普通用户不给
                    val showAuto = isAuthor || (i.autoDownload && !i.force)
                    if (showAuto) {
                        Text("立即自动下载 v${i.versionName}", color = Color.White, fontSize = 14.sp,
                            fontWeight = FontWeight.Medium,
                            modifier = Modifier.fillMaxWidth()
                                .background(orange, RoundedCornerShape(8.dp))
                                .clickable { doDownload(i) }
                                .padding(vertical = 10.dp), textAlign = androidx.compose.ui.text.style.TextAlign.Center)
                        if (isAuthor) Text("作者号豁免：开关关着也能用", fontSize = 10.sp, color = Color.Gray)
                    } else {
                        Text("自动下载未开放（作者可开启）", fontSize = 11.sp, color = Color.Gray)
                    }
                }
            }
            5 -> Column(card, verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("正在下载 v${info?.versionName ?: ""}… $pct%", fontSize = 13.sp)
                LinearProgressIndicator(progress = { pct / 100f }, modifier = Modifier.fillMaxWidth())
                Text("已下载 ${doneB / 1024 / 1024} MB / ${totalB / 1024 / 1024} MB · " +
                    (if (speedB > 0) "${speedB / 1024} KB/s" else "连接中…"),
                    fontSize = 12.sp, color = Color(0xFF3A3520))
                Text("断点续传；完成后校验 md5 再安装", fontSize = 11.sp, color = Color.Gray)
            }
            6 -> Column(card, verticalArrangement = Arrangement.spacedBy(8.dp)) {
                val ok = dl as? UpdateClient.DlResult.Ok
                Text("下载完成", fontWeight = FontWeight.Medium)
                Text(if (ok?.verified == true) "md5 校验通过" else "md5 清单未回填，未做校验（如实标注）",
                    fontSize = 12.sp, color = Color.Gray)
                Text("打开浏览器下载安装（应用不发起安装）", color = orange, fontSize = 14.sp,
                    modifier = Modifier.clickable {
                        // 审计整改：不落盘、不调系统安装器，直接把 apkUrl 交给浏览器。
                        if (!UpdateClient.openInBrowser(ctx, info?.apkUrl ?: ""))
                            Toast.makeText(ctx, "下载地址不可用，请稍后重试", Toast.LENGTH_SHORT).show()
                    }.padding(vertical = 6.dp))
            }
        }
        // 网盘转存：所有阶段常驻可见（含"已是最新"），作者收益入口不再被版本态隐藏
        info?.let { i ->
            if (phase != 5 && phase != 6) {
                Column(card, verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    i.panLinks.forEach { link ->
                        Column(Modifier.fillMaxWidth()
                            .background(orangeSoft, RoundedCornerShape(8.dp))
                            .clickable { openLink(link.url) }
                            .padding(10.dp)) {
                            Text("${link.name} · 提取码 ${link.code}", fontSize = 13.sp,
                                fontWeight = FontWeight.Medium, color = orange)
                            if (link.code.isNotBlank())
                                Text("点复制提取码", fontSize = 10.sp, color = Color.Gray,
                                    modifier = Modifier.clickable { copyCode(link.code) }.padding(top = 4.dp))
                        }
                    }
                }
            }
        }
    }
}

/** 作者控制台：更新策略三开关，从检查更新页迁入中台，以中台小图标格形式对齐其他功能。
 *  云端为真源：进入时读取、切换写回 action=setpolicy、成功后回读覆盖。仅作者号可见。 */
@Composable
fun AuthorPolicyConsole() {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    var info by remember { mutableStateOf<UpdateClient.Info?>(null) }
    var msg by remember { mutableStateOf("读取云端策略…") }
    var busy by remember { mutableStateOf(false) }

    fun load() {
        scope.launch {
            when (val r = withContext(Dispatchers.IO) { UpdateClient.check() }) {
                is UpdateClient.Result.Ok -> { info = r.info; msg = "" }
                is UpdateClient.Result.Err -> msg = "读取失败：${r.msg}"
            }
        }
    }
    LaunchedEffect(Unit) { load() }

    fun apply(force: Boolean, auto: Boolean, enabled: Boolean) {
        if (busy) return
        busy = true; msg = "写入云端…"
        scope.launch {
            val r = withContext(Dispatchers.IO) { UpdateClient.setPolicy(ctx, force, auto, enabled) }
            busy = false
            when (r) {
                is UpdateClient.PolicyResult.Ok -> { info = r.info; msg = "已生效，所有用户下次检查更新按新策略" }
                is UpdateClient.PolicyResult.Err -> { msg = r.msg; Toast.makeText(ctx, r.msg, Toast.LENGTH_SHORT).show() }
            }
        }
    }

    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        val i = info
        if (i == null) {
            Text(msg, fontSize = 12.sp, color = Color.Gray)
        } else {
            PolicySwitch("强制更新开关", i.force) { v -> apply(v, i.autoDownload, i.updateEnabled) }
            PolicySwitch("自动下载开关", i.autoDownload) { v -> apply(i.force, v, i.updateEnabled) }
            PolicySwitch("更新总开关", i.updateEnabled) { v -> apply(i.force, i.autoDownload, v) }
            if (msg.isNotBlank()) Text(msg, fontSize = 11.sp, color = Color.Gray)
            Text("开关写入云端，对所有用户生效", fontSize = 10.sp, color = Color.Gray)
        }
        Text("重新读取", fontSize = 11.sp, color = Color(0xFFDC5A2B),
            modifier = Modifier.clickable { load() }.padding(top = 4.dp))
    }
}

@Composable
private fun PolicySwitch(label: String, checked: Boolean, onToggle: (Boolean) -> Unit) {
    Row(Modifier.fillMaxWidth().clickable { onToggle(!checked) }
        .padding(vertical = 8.dp), verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.SpaceBetween) {
        Text(label, fontSize = 12.sp, color = Color(0xFF3A3520))
        Box(Modifier.width(40.dp).height(22.dp)
            .background(if (checked) Color(0xFFDC5A2B) else Color(0xFFCCC7BC), RoundedCornerShape(11.dp))
            .padding(2.dp)) {
            Box(Modifier.size(18.dp)
                .offset(x = if (checked) 18.dp else 0.dp)
                .background(Color.White, RoundedCornerShape(50)))
        }
    }
}
