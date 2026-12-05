package com.netdisk.app.control

import android.content.Context

/**
 * 全功能通用诊断 · 跨板块动作轨迹 + 模块上下文（P0.71）。
 * - 最近 30 步环形缓存，落本机 SharedPreferences（崩溃前也留痕）。
 * - 全局维护"当前模块/页面/触发动作"，诊断包首行直接写明，不靠用户描述。
 * - 任何板块（含以后上架的新功能）崩，轨迹一样有；不绑网盘。
 * - 严格脱敏：写入前过一遍 DiagLog.mask。
 */
object TraceLog {
    private const val PREF = "netdisk_trace_log"
    private const val K_STEPS = "steps"
    private const val MAX = 30

    /** 当前模块上下文：页面进入时更新，崩溃/报障时读它写诊断包首行。 */
    @Volatile var currentModule: String = "启动"
    @Volatile var currentPage: String = ""
    @Volatile var currentAction: String = ""

    data class Step(val time: Long, val module: String, val page: String, val action: String)

    private fun sp(ctx: Context) = ctx.getSharedPreferences(PREF, Context.MODE_PRIVATE)

    /** 记一步。module/page/action 全部脱敏后落盘，环形保留最近 30 步。 */
    fun trace(ctx: Context, module: String, page: String, action: String) {
        try {
            val m = DiagLog.mask(module)
            val p = DiagLog.mask(page)
            val a = DiagLog.mask(action)
            currentModule = m; currentPage = p; currentAction = a
            val lines = sp(ctx).getString(K_STEPS, "").orEmpty()
                .lineSequence().filter { it.isNotBlank() }.toMutableList()
            lines.add("${System.currentTimeMillis()}\u0001$m\u0001$p\u0001$a")
            while (lines.size > MAX) lines.removeAt(0)
            sp(ctx).edit().putString(K_STEPS, lines.joinToString("\n")).apply()
        } catch (_: Throwable) {
        }
    }

    /** 只更新上下文、不落一步（用于高频页面渲染，避免刷屏）。 */
    fun context(module: String, page: String) {
        currentModule = DiagLog.mask(module)
        currentPage = DiagLog.mask(page)
    }

    fun recent(ctx: Context): List<Step> = try {
        sp(ctx).getString(K_STEPS, "").orEmpty().lineSequence().filter { it.isNotBlank() }
            .mapNotNull { line ->
                val p = line.split('\u0001')
                if (p.size == 4) Step(p[0].toLongOrNull() ?: 0L, p[1], p[2], p[3]) else null
            }.toList()
    } catch (_: Throwable) { emptyList() }

    fun clear(ctx: Context) {
        try { sp(ctx).edit().remove(K_STEPS).apply() } catch (_: Throwable) {}
    }
}
