package com.netdisk.app.ui

import android.content.Context
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.*
import androidx.compose.material3.Text
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.launch

/**
 * 全局方向盘：单一激活模型。
 * 同一时刻只有一个可见页面，页面用 NavPadEffect 声明自己的四个动作；
 * 后者覆盖前者（不再用栈 push/pop，避免父页 LaunchedEffect 误改顶层页面动作）。
 */
object NavPadHub {
    data class Actions(
        val label: String = "",          // 位置数据：1/9 · L2 · N/6 · 页码
        val up: (() -> Unit)? = null,
        val down: (() -> Unit)? = null,
        val back: (() -> Unit)? = null,
        val forward: (() -> Unit)? = null,
    )

    private val _current = mutableStateOf(Actions())
    val current: Actions get() = _current.value
    fun set(a: Actions) { _current.value = a }
}

/**
 * 全局导航基座：AppShell 维护「浏览器式 tab 历史栈」+ 页面滚动条，
 * 各页面通过它拿到 ◀回退 / ▶前进 / ▲▼滚动 的统一能力，中心位置数据单独给。
 */
object AppNav {
    var back: (() -> Unit)? = null
    var forward: (() -> Unit)? = null
    var scrollState: androidx.compose.foundation.ScrollState? = null
    var scrollScope: kotlinx.coroutines.CoroutineScope? = null
    // v0.7.86 作者身份重新识别：AppShell 注册回调，账号卡失败时点击重试（无参全局回调，不改函数签名）。
    var retryIdentity: (() -> Unit)? = null
    // v0.2.0 设备门禁：注册/登录解锁后请求重查设备状态（AppShell 注入）。
    var reloadAccess: (() -> Unit)? = null
    var whoamiErr: String = ""
    var whoamiBusy: Boolean = false
    // v0.1.3 强制更新锁：普通用户强制态时吞掉系统返回与底座 ◀（作者豁免不受锁）。
    // Compose State：改动触发顶部返回钮重组隐藏。
    private val _updateLocked = mutableStateOf(false)
    var updateLocked: Boolean
        get() = _updateLocked.value
        set(v) { _updateLocked.value = v }

    /**
     * P0.62 全局二级页返回栈：权益详情/工坊净化/宝藏层级等进入时注册 back，退出时注销。
     * 系统返回键与底座 ◀ 优先消费它，栈空才回退 tab——根治"从签到按返回跳中台"。
     * 单一激活 + 后注册覆盖，DisposableEffect 退出恢复上一个，天然支持嵌套。
     */
    private val stack = mutableListOf<() -> Unit>()
    val canBack: Boolean get() = stack.isNotEmpty()
    fun push(back: () -> Unit) { stack.add(back) }
    fun pop() {
        if (updateLocked) return   // 强制更新锁：吞掉返回，不弹栈不回退 tab
        if (stack.isNotEmpty()) stack.removeAt(stack.lastIndex).invoke()
        else back?.invoke()   // 栈空回退 tab
    }
    fun popIfPresent(): Boolean {
        if (updateLocked) return true   // 已消费（底座 ◀ 不再回退 tab）
        if (stack.isEmpty()) return false
        stack.removeAt(stack.lastIndex).invoke(); return true
    }
    fun remove(back: () -> Unit) { stack.remove(back) }

    /** 相对滚动一屏（▲▼ 真翻页），clamp 到 [0, maxValue]。 */
    fun scrollBy(delta: Int) {
        val s = scrollState ?: return
        val scope = scrollScope ?: return
        scope.launch {
            s.animateScrollTo((s.value + delta).coerceIn(0, s.maxValue))
        }
    }
}

/** 二级页进入注册返回动作、退出注销；系统返回键/底座 ◀ 统一消费。 */
@Composable
fun PageNavBack(back: () -> Unit) {
    DisposableEffect(back) {
        AppNav.push(back)
        onDispose { AppNav.remove(back) }
    }
}

/** 主题色：与 MainActivity.CrystalColors 同源值（避免跨包引用私有常量）。 */
/** v0.7.67 默认折叠：方向盘真源开关。改这里一处即可，机检 G23 锁此常量。 */
const val DEFAULT_COLLAPSED = true

object NavPadColors {
    val PRIMARY = Color(0xFF6D5BD0)
    val GLASS = Color(0xEEFFFFFF)
    val STROKE = Color(0x449B8AE8)
    val DISABLED = Color(0x66AAAAAA)
}

/**
 * 页面注册方向盘动作：每次成功组合后把动作写进全局 Hub（单一激活，后者覆盖）。
 * 页面只描述自己的四个动作，不再自己画「← 返回」。
 */
@Composable
fun NavPadEffect(actions: NavPadHub.Actions) {
    SideEffect { NavPadHub.set(actions) }
}

/**
 * 全局悬浮方向盘（可拖动吸附左右边缘、双击中心收起）。
 * ▲▼ 上/下、◀ 回退、▶ 前进；中心显示位置数据。
 * 单一真源：只在 AppShell 挂一次，所有页面共享。
 */
@Composable
fun NavPadHost() {
    val ctx = LocalContext.current
    val sp = remember { ctx.getSharedPreferences("navpad_pos", Context.MODE_PRIVATE) }
    var collapsed by remember { mutableStateOf(DEFAULT_COLLAPSED) }   // v0.7.67 默认折叠：不再每次打开都是一个大方向盘，点小圆钮展开
    // 位置持久化：初值读 SP，拖动落点写回，重启后仍在用户放的位置（不再弹回默认、不再遮挡操作说明）
    var dragX by remember { mutableFloatStateOf(sp.getFloat("x", 80f)) }   // 默认偏右（配合 BottomEnd）
    var dragY by remember { mutableFloatStateOf(sp.getFloat("y", -70f)) }  // 默认上移，避开底部导航
    val a = NavPadHub.current
    val c = NavPadColors

    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.BottomEnd) {
        Box(
            Modifier
                .offset(x = dragX.dp, y = dragY.dp)
                .padding(bottom = 88.dp, end = 12.dp) // 抬到底部胶囊导航之上、贴右侧
                .shadow(8.dp, CircleShape)
                .clip(RoundedCornerShape(22.dp))
                .background(c.GLASS)
                .border(1.5.dp, c.STROKE, RoundedCornerShape(22.dp))
                .pointerInput(Unit) {
                    detectDragGestures(
                        onDragEnd = {
                            // 落点写盘：下次打开仍在此位置
                            sp.edit().putFloat("x", dragX).putFloat("y", dragY).apply()
                        }
                    ) { change, drag ->
                        change.consume()
                        // 保留 dragX/dragY，落点即当前位置；仅按可用区域 clamp，避让底部导航
                        dragX = (dragX + drag.x).coerceIn(-128f, 128f)
                        dragY = (dragY + drag.y).coerceIn(-150f, 40f)
                    }
                }
                .padding(6.dp),
            contentAlignment = Alignment.Center
        ) {
            if (collapsed) {
                Box(
                    Modifier.size(36.dp).clip(CircleShape).background(c.PRIMARY)
                        .clickable { collapsed = false },
                    contentAlignment = Alignment.Center
                ) {
                    Text(if (a.label.isBlank()) "▤" else a.label.take(5), color = Color.White,
                        fontSize = 10.sp, fontWeight = FontWeight.Bold, maxLines = 1)
                }
            } else {
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    PadKey("▲", a.up, c)
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        PadKey("◀", a.back, c)
                        Box(
                            Modifier.size(36.dp).clip(CircleShape).background(c.PRIMARY)
                                .pointerInput(Unit) {
                                    detectTapGestures(
                                        onDoubleTap = { collapsed = true },
                                        onTap = { /* 位置展示，无动作 */ }
                                    )
                                },
                            contentAlignment = Alignment.Center
                        ) {
                            Text(a.label.ifBlank { "导航" }, color = Color.White,
                                fontSize = 9.sp, fontWeight = FontWeight.Bold, maxLines = 1)
                        }
                        PadKey("▶", a.forward, c)
                    }
                    PadKey("▼", a.down, c)
                }
            }
        }
    }
}

@Composable
private fun PadKey(sym: String, action: (() -> Unit)?, c: NavPadColors) {
    val enabled = action != null
    Box(
        Modifier
            .size(22.dp)
            .clip(RoundedCornerShape(7.dp))
            .background(if (enabled) Color(0x22FFFFFF) else Color(0x08FFFFFF))
            .then(if (enabled) Modifier.clickable { action?.invoke() } else Modifier),
        contentAlignment = Alignment.Center
    ) {
        Text(sym, color = if (enabled) c.PRIMARY else c.DISABLED,
            fontSize = 14.sp, fontWeight = FontWeight.Bold)
    }
}
