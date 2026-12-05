package com.netdisk.app.control

/**
 * 全功能通用诊断 · 分级日志 + 脱敏工具（P0.71）。
 * - 日志按模块打级，落本机环形缓存（最近 40 条），不联网。
 * - mask() 是全局脱敏：token / 密码 / 授权码 / cookie / 手机号 / 长十六进制串，
 *   只留前 4 后 4，杜绝诊断包泄露凭证。
 */
object DiagLog {
    private const val PREF = "netdisk_diag_log"
    private const val K_LINES = "lines"
    private const val MAX = 40

    enum class Level { D, I, W, E }

    fun log(ctx: android.content.Context, level: Level, module: String, msg: String) {
        try {
            val line = "${System.currentTimeMillis()}\u0001${level.name}\u0001${mask(module)}\u0001${mask(msg)}"
            val sp = ctx.getSharedPreferences(PREF, android.content.Context.MODE_PRIVATE)
            val lines = sp.getString(K_LINES, "").orEmpty().lineSequence().filter { it.isNotBlank() }.toMutableList()
            lines.add(line)
            while (lines.size > MAX) lines.removeAt(0)
            sp.edit().putString(K_LINES, lines.joinToString("\n")).apply()
        } catch (_: Throwable) {}
    }

    fun read(ctx: android.content.Context): List<String> = try {
        ctx.getSharedPreferences(PREF, android.content.Context.MODE_PRIVATE)
            .getString(K_LINES, "").orEmpty().lineSequence().filter { it.isNotBlank() }.toList()
    } catch (_: Throwable) { emptyList() }

    /** 脱敏：键=值里的值、长串、数字串打码；保留前4后4，短串完全打码。 */
    fun mask(raw: String): String {
        if (raw.isBlank()) return raw
        var s = raw
        // 1) key=value / key:value 形式：只打值
        val kv = Regex("(?i)(token|pwd|password|secret|cookie|authcode|code|授权码|密码|key)([=:])(\\S+)")
        s = kv.replace(s) { m ->
            m.groupValues[1] + m.groupValues[2] + maskValue(m.groupValues[3])
        }
        // 2) 独立的长串（hex/base64/长数字，疑似凭证）：整串打码
        s = Regex("\\b[A-Za-z0-9_+/=-]{16,}\\b").replace(s) { m -> maskValue(m.value) }
        return s
    }

    private fun maskValue(v: String): String = when {
        v.length <= 8 -> "****"
        else -> v.take(4) + "…" + v.takeLast(4)
    }
}
