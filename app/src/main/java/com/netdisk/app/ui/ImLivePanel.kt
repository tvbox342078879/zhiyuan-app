package com.netdisk.app.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.LocalTextStyle
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.netdisk.app.R
import com.netdisk.app.core.Role
import com.netdisk.app.control.Tier
import com.netdisk.app.im.ImHub
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

// 方正隶书简体（内置 res/font/fz_lishu.ttf，保证无系统字体依赖也能生效）
private val LiShuFont = FontFamily(Font(R.font.fz_lishu))

/**
 * 群聊广场：直播群做实时广播+身份，消息双写账本云数据库做持久化（新用户/离线也能看到全部）。
 * onDemand：点某条消息后的「提需求」时回调，把该消息文本交给上层提交到中台（kind=DEMAND）。
 * onStatus：连接状态回调给上层展示在「无限畅聊」后面。
 * fill：是否撑满父容器（群聊 tab 传入，消息列表用 weight 铺满整块面板）。
 */
@Composable
fun ImLivePanel(
    deviceId: String, role: Role, tier: Tier = Tier.baseOf(role),
    fill: Boolean = false, modifier: Modifier = Modifier,
    onDemand: (String) -> Unit = {}, onStatus: (String, Boolean) -> Unit = { _, _ -> }
) {
    val scope = rememberCoroutineScope()
    var status by remember { mutableStateOf("连接中...") }
    var err by remember { mutableStateOf("") }
    val listState = rememberLazyListState()
    var imInput by remember { mutableStateOf("") }
    // v0.7.67 P1：消息真源在 ImHub 单例（切页不丢），本页只持快照触发重组
    var msgs by remember { mutableStateOf(ImHub.snapshotMessages()) }
    var historyErr by remember { mutableStateOf("") }   // P2 历史拉取失败原因
    var saveErr by remember { mutableStateOf("") }       // P3 持久化失败原因
    fun addMsg(m: ImHub.Msg) { if (ImHub.rememberMsg(m)) msgs = ImHub.snapshotMessages() }
    var ready by remember { mutableStateOf(false) }
    val dailyLimit = Int.MAX_VALUE   // 群聊所有人不限条数（用户最终口径）
    var sentToday by remember { mutableStateOf(0) }

    LaunchedEffect(Unit) {
        val r = withContext(Dispatchers.IO) {
            var ok = false; var m = ""
            ImHub.login(deviceId) { s, msg -> ok = s; m = msg }
            for (i in 0 until 40) { if (ImHub.isLoggedIn() || !ok && m.isNotBlank()) break; kotlinx.coroutines.delay(100) }
            if (ImHub.isLoggedIn()) {
                ImHub.joinGroup { s, msg -> ok = s; m = msg }
                for (i in 0 until 20) { if (m.isNotBlank()) break; kotlinx.coroutines.delay(100) }
            }
            ok to m
        }
        ready = ImHub.isLoggedIn()
        // v0.7.67 P4：「已连接」纳入真实入群结果，登录成功但没进群不假绿
        status = when {
            !ready -> "未连接：${r.second}"
            ImHub.joinedGroup() -> "已连接广场 · 已登录"
            else -> "已登录 · 入群失败：${r.second}"
        }
        onStatus(status, ready)
        if (ready) {
            // v0.7.67 P2：三态拉取——OK 灌入；Fail 明示原因，不再吞成「暂无消息」
            when (val hr = withContext(Dispatchers.IO) { ImHub.loadChatHistoryResult() }) {
                is ImHub.HistoryResult.Ok -> { hr.msgs.forEach { addMsg(it) }; historyErr = "" }
                is ImHub.HistoryResult.Fail -> historyErr = hr.reason
            }
        }
    }

    DisposableEffect(Unit) {
        val l = ImHub.listen { m ->
            addMsg(m)
            if (!m.self && m.text.isNotBlank()) {
                scope.launch {
                    val pr = withContext(Dispatchers.IO) { ImHub.persistChatResult(m.text, m.from) }
                    if (pr is ImHub.PersistResult.Unsaved) saveErr = pr.reason
                }
            }
        }
        onDispose { ImHub.unlisten(l) }
    }

    Column(modifier.fillMaxWidth()) {
        if (msgs.isNotEmpty()) {
            // 微信式：消息按时间正序（旧上·新下），新消息到达自动滚到底部
            LaunchedEffect(msgs.size) {
                listState.animateScrollToItem(minOf(msgs.size, 30) - 1)
            }
            LazyColumn(state = listState,
                modifier = Modifier
                    .then(if (fill) Modifier.weight(1f) else Modifier.height(300.dp))
                    .fillMaxWidth()
                    .background(Color(0xFFF5F7FA), RoundedCornerShape(12.dp))) {
                items(msgs.takeLast(30)) { m ->
                    Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp, vertical = 1.dp),
                        verticalAlignment = Alignment.CenterVertically) {
                        Text("${if (m.self) "我" else m.from.take(8)}：${m.text}",
                            fontFamily = LiShuFont, fontWeight = FontWeight.Bold,
                            fontSize = 16.sp, lineHeight = 17.sp,
                            color = Color(0xFF2F2B3A), modifier = Modifier.weight(1f))
                        Text("提需求", fontFamily = LiShuFont, fontWeight = FontWeight.Bold, fontSize = 13.sp,
                            color = Color(0xFF1976D2),
                            modifier = Modifier.clickable { onDemand(m.text) }.padding(start = 4.dp))
                    }
                }
            }
        } else {
            Text(if (historyErr.isNotBlank()) "历史：$historyErr" else "广场暂无实时消息", fontFamily = LiShuFont,
                style = MaterialTheme.typography.bodySmall,
                color = if (historyErr.isNotBlank()) Color(0xFFC62828) else Color.Gray,
                modifier = Modifier.then(if (fill) Modifier.weight(1f) else Modifier))
        }
        Spacer(Modifier.height(6.dp))
        // 悬浮发送按钮：圆角输入框 + 框内右侧胶囊按钮（带抬升阴影）
        Box(Modifier.fillMaxWidth()) {
            OutlinedTextField(
                value = imInput, onValueChange = { imInput = it },
                placeholder = { Text("发条消息/链接到广场", fontFamily = LiShuFont) },
                textStyle = LocalTextStyle.current.copy(fontFamily = LiShuFont, fontWeight = FontWeight.Bold, fontSize = 16.sp),
                modifier = Modifier.fillMaxWidth(), maxLines = 1,
                shape = RoundedCornerShape(28.dp),
                trailingIcon = { Spacer(Modifier.width(74.dp)) })
            Button(onClick = {
                if (imInput.isBlank()) return@Button
                if (sentToday >= dailyLimit) { err = "今日条数已用完"; return@Button }
                val text = imInput
                scope.launch {
                    val r = withContext(Dispatchers.IO) {
                        var res = ""; ImHub.sendText(text) { ok, msg -> res = if (ok) "ok" else msg }
                        for (i in 0 until 30) { if (res.isNotBlank()) break; kotlinx.coroutines.delay(100) }
                        res
                    }
                    if (r == "ok") {
                        imInput = ""; sentToday++
                        val me = ImHub.currentUserID()
                        addMsg(ImHub.Msg(me, text, System.currentTimeMillis(), true))
                        // v0.7.67 P3：持久化失败明示，不假绿
                        val pr = withContext(Dispatchers.IO) { ImHub.persistChatResult(text, me) }
                        saveErr = if (pr is ImHub.PersistResult.Unsaved) "已发送·未留存：${pr.reason}" else ""
                    } else err = r
                }
            }, enabled = ready,
                modifier = Modifier.align(Alignment.CenterEnd).padding(end = 6.dp),
                shape = RoundedCornerShape(24.dp),
                elevation = ButtonDefaults.buttonElevation(defaultElevation = 4.dp, pressedElevation = 8.dp)
            ) { Text("发送", fontFamily = LiShuFont, fontWeight = FontWeight.Bold) }
        }
        if (err.isNotBlank()) Text(err, fontFamily = LiShuFont,
            style = MaterialTheme.typography.labelSmall, color = Color(0xFFC62828))
        if (saveErr.isNotBlank()) Text(saveErr, fontFamily = LiShuFont,
            style = MaterialTheme.typography.labelSmall, color = Color(0xFFC62828))
    }
}
