package com.netdisk.app.ui

import android.content.Context
import android.widget.Toast
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.tween
import androidx.compose.foundation.gestures.detectDragGesturesAfterLongPress
import androidx.compose.runtime.*
import androidx.compose.runtime.snapshots.SnapshotStateList
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch
import kotlin.math.abs
import kotlin.math.round

/** 全局隐藏态/密码箱会话态：隐藏或恢复后 bump，触发所有网格重新读取顺序与隐藏集合。 */
object VaultState {
    var hiddenVersion by mutableIntStateOf(0)   // 隐藏态变更计数（读它即订阅）
    var unlocked by mutableStateOf(false)        // 本次会话密码箱是否已解锁
    fun bump() { hiddenVersion++ }
    fun lock() { unlocked = false }
}

/** 作者发布到公告的种子码：云端为源，中台生成后 publish 即触发公告卡重组。 */
object PublishedSeedState {
    var code by mutableStateOf("")
    fun publish(c: String) { code = c }
}

/**
 * 全局板块顺序 + 隐藏态持久化。
 * order:<ns> 存可见项 id 顺序（逗号分隔）；hidden:<ns> 存 "id@原index"（隐藏时从 order 摘除、记原槽，恢复时插回）。
 * 8 个命名空间独立 key、重启保持。隐藏只改可见性，业务一律按原 id 索引，不错位。
 */
object OrderStore {
    private const val NAME = "netdisk_order_prefs"
    private fun sp(ctx: Context) = ctx.getSharedPreferences(NAME, Context.MODE_PRIVATE)

    private fun rawOrder(ctx: Context, ns: String): MutableList<String> {
        val raw = sp(ctx).getString(ns, null)
        return (if (raw.isNullOrBlank()) emptyList() else raw.split(',').filter { it.isNotBlank() }).toMutableList()
    }
    private fun writeRaw(ctx: Context, ns: String, order: List<String>) {
        sp(ctx).edit().putString(ns, order.joinToString(",")).apply()
    }
    private fun hiddenMap(ctx: Context, ns: String): MutableMap<String, Int> {
        val raw = sp(ctx).getString("hidden:$ns", null) ?: return mutableMapOf()
        return raw.split(',').mapNotNull {
            val p = it.split('@')
            if (p.size == 2) p[0] to (p[1].toIntOrNull() ?: 0) else null
        }.toMap().toMutableMap()
    }
    private fun writeHiddenMap(ctx: Context, ns: String, m: Map<String, Int>) {
        sp(ctx).edit().putString("hidden:$ns", m.map { "${it.key}@${it.value}" }.joinToString(",")).apply()
    }

    /** 读可见顺序：隐藏项既从 order 摘除、也在 defaults 校准时跳过，保证重启不复活。 */
    fun read(ctx: Context, ns: String, defaults: List<String>): SnapshotStateList<String> {
        val hidden = hiddenMap(ctx, ns).keys
        val saved = rawOrder(ctx, ns).filter { it in defaults && it !in hidden }
        val ordered = saved.toMutableList()
        defaults.forEach { if (it !in ordered && it !in hidden) ordered.add(it) }
        return mutableStateListOf(*ordered.toTypedArray())
    }
    fun write(ctx: Context, ns: String, order: List<String>) { writeRaw(ctx, ns, order) }
    fun reset(ctx: Context, ns: String) {
        sp(ctx).edit().remove(ns).remove("hidden:$ns").apply(); VaultState.bump()
    }

    fun hiddenIds(ctx: Context, ns: String): Set<String> = hiddenMap(ctx, ns).keys

    /** 拖到顶部：从 order 摘除该 id、记原槽到 hidden、bump 刷新 UI。 */
    fun hide(ctx: Context, ns: String, id: String) {
        val order = rawOrder(ctx, ns)
        val idx = order.indexOf(id)
        if (idx < 0) return
        val hm = hiddenMap(ctx, ns); hm[id] = idx; writeHiddenMap(ctx, ns, hm)
        order.removeAt(idx); writeRaw(ctx, ns, order)
        VaultState.bump()
    }

    /** 密码箱恢复：插回原槽、从 hidden 移除、bump 刷新 UI。 */
    fun restore(ctx: Context, ns: String, id: String) {
        val hm = hiddenMap(ctx, ns)
        val idx = hm.remove(id) ?: return
        writeHiddenMap(ctx, ns, hm)
        val order = rawOrder(ctx, ns)
        order.add(idx.coerceAtMost(order.size), id)
        writeRaw(ctx, ns, order)
        VaultState.bump()
    }

    /** 列出全部隐藏项：Pair(命名空间, id)，供密码箱展示与恢复。 */
    fun allHidden(ctx: Context, namespaces: Map<String, String>): List<Pair<String, String>> {
        val out = mutableListOf<Pair<String, String>>()
        namespaces.forEach { (ns, _) -> hiddenMap(ctx, ns).keys.forEach { out.add(ns to it) } }
        return out
    }
}

/** 按持久化顺序排列；hidden 里的项不参与（防被当"新增项"加回）。 */
fun <T> orderedBy(
    order: List<String>,
    items: List<T>,
    idOf: (T) -> String,
    hidden: Set<String> = emptySet(),
): List<T> {
    val byId = items.associateBy(idOf)
    return order.mapNotNull { byId[it] } + items.filter { idOf(it) !in order && idOf(it) !in hidden }
}

/**
 * 全局自由拖动（机制级）：丝滑内核对齐悬浮方向盘——拖动全程零重组、双轴跟手、松手落位、自动补位。
 *
 * 为什么用「长按激活」而非方向盘的「按下即拖」：图标宫格都在 verticalScroll 页面内，
 * 按下即拖会 consume 手势劫持页面滚动（手指落图标上就划不动页）；方向盘悬浮滚动区外才敢按下即拖。
 * 丝滑的真内核不是激活方式，而是「拖动中零重组」——这才是本次根治点。
 *
 * 机制级口径（一处改、全板块受益，勿在调用点个案调参）：
 * 1. 长按激活：detectDragGesturesAfterLongPress，与页面滚动共存不冲突；激活后即全程跟手。
 * 2. 拖动零重组：拖动全程只累加 dragX/dragY 交给 graphicsLayer 绘制，不写 order、不触发整页重组；
 *    旧版每次跨格 removeAt+add+onChanged 引发重组风暴+位移回退跳动，是「不丝滑」根因（本次根治）。
 * 3. 松手落位：onDragEnd 用 onGloballyPositioned 实测的格子宽高把最终位移换算成槽位，
 *    removeAt(旧)+add(新) 一次到位（跨行跨列随意排位）；columns 由调用点按真实布局传（网格=4/横排=1）。
 * 4. 自动补位：被挤开的项 index 变化，用 Animatable 双轴从旧槽平滑滑到新槽（200ms），不再瞬间跳。
 * 5. 顶部隐藏：ns!=null 时，用「独立原始位移」hideX/hideY 判定向上主导（垂直 > 水平 ×1.6、超 140dp），
 *    与落位位移彻底解耦——跨格排位多少次都不会误进密码箱。
 * 6. order 只存业务 id；业务一律按原 id 索引，重排/隐藏不错位。
 */
@Composable
fun Modifier.reorderDrag(
    id: String,
    order: SnapshotStateList<String>,
    onChanged: () -> Unit,
    columns: Int = 1,          // 真实布局列数：横排=1；四列宫格=4。用于落点换算，不传则按横排
    cellDp: Int = 52,          // 仅作格子高度兜底；实际用 onGloballyPositioned 实测尺寸
    ns: String? = null,
): Modifier {
    val ctx = LocalContext.current
    val density = LocalDensity.current
    val hidePx = with(density) { 140.dp.toPx() }
    val index = order.indexOf(id)

    var dragging by remember(id) { mutableStateOf(false) }
    // 跟手位移（拖动项自身）
    var dragX by remember(id) { mutableFloatStateOf(0f) }
    var dragY by remember(id) { mutableFloatStateOf(0f) }
    // 被挤开项的让位补间（Animatable：从旧槽像素位平滑滑到新槽）
    val settleX = remember(id) { Animatable(0f) }
    val settleY = remember(id) { Animatable(0f) }
    // 实测格子尺寸（含间距由调用点 Row spacedBy 决定，这里取自身 size）
    var cellW by remember(id) { mutableFloatStateOf(0f) }
    var cellH by remember(id) { mutableFloatStateOf(0f) }
    var prevIndex by remember(id) { mutableIntStateOf(index) }
    val dragScope = rememberCoroutineScope()

    // 自动补间：非拖动项 index 变化时，从旧槽像素位平滑滑到新槽（双轴，按 columns 换算行列）
    LaunchedEffect(index) {
        if (!dragging && index >= 0 && index != prevIndex && cellW > 0f && cellH > 0f) {
            val cols = columns.coerceAtLeast(1)
            val oldRow = prevIndex / cols; val oldCol = prevIndex % cols
            val newRow = index / cols; val newCol = index % cols
            settleX.snapTo((oldCol - newCol) * cellW)
            settleY.snapTo((oldRow - newRow) * cellH)
            launch { settleX.animateTo(0f, tween(200, easing = FastOutSlowInEasing)) }
            launch { settleY.animateTo(0f, tween(200, easing = FastOutSlowInEasing)) }
        }
        prevIndex = index
    }

    return this
        .onGloballyPositioned { c ->
            cellW = c.size.width.toFloat()
            cellH = c.size.height.toFloat()
        }
        .graphicsLayer {
            translationX = dragX + settleX.value
            translationY = dragY + settleY.value
            scaleX = if (dragging) 1.12f else 1f
            scaleY = if (dragging) 1.12f else 1f
            shadowElevation = if (dragging) 20f else 0f
            alpha = if (dragging) 0.94f else 1f
        }
        .pointerInput(id) {
            // 丝滑内核对齐悬浮方向盘：拖动全程只累加位移交给 graphicsLayer、不碰 order（零重组）。
            // 激活用长按而非按下即拖——图标在 verticalScroll 内，按下即拖会劫持页面滚动。
            // hideX/hideY 累计原始位移只用于顶部隐藏判定，与落位解耦。
            var hideX = 0f
            var hideY = 0f
            detectDragGesturesAfterLongPress(
                onDragStart = {
                    dragging = true; hideX = 0f; hideY = 0f
                    dragScope.launch { settleX.snapTo(0f); settleY.snapTo(0f) }
                },
                onDrag = { change, amount ->
                    change.consume()
                    hideX += amount.x; hideY += amount.y
                    // 只累加跟手位移，交给 graphicsLayer 直接绘制——不写 order、不触发重组。
                    // 旧版每次跨格都 removeAt+add+onChanged，引发整页重组+补间动画，这才是卡顿根因。
                    dragX += amount.x; dragY += amount.y
                },
                onDragEnd = {
                    // 松手才一次性落位：用最终位移换算目标槽，removeAt+add 一次到位。
                    val w = cellW; val h = cellH
                    val cur = order.indexOf(id)
                    if (cur >= 0 && w > 0f && h > 0f) {
                        val cols = columns.coerceAtLeast(1)
                        val curRow = cur / cols; val curCol = cur % cols
                        val targetRow = (curRow + round(dragY / h).toInt()).coerceAtLeast(0)
                        val targetCol = (curCol + round(dragX / w).toInt()).coerceAtLeast(0)
                        val target = (targetRow * cols + targetCol).coerceIn(0, order.size - 1)
                        if (target != cur) {
                            order.removeAt(cur)
                            order.add(target, id)
                            onChanged()
                        }
                    }
                    val toHide = ns != null && hideY < -hidePx && abs(hideY) > abs(hideX) * 1.6f
                    dragging = false; dragX = 0f; dragY = 0f
                    hideX = 0f; hideY = 0f
                    if (toHide) {
                        OrderStore.hide(ctx, ns!!, id)
                        Toast.makeText(ctx, "已移入密码箱", Toast.LENGTH_SHORT).show()
                    }
                },
                onDragCancel = {
                    dragging = false; dragX = 0f; dragY = 0f
                    hideX = 0f; hideY = 0f
                },
            )
        }
}
