package com.netdisk.app.control

import android.content.Context
import com.netdisk.app.bridge.PythonBridge
import org.json.JSONObject

/**
 * 能力门禁（v0.4.0 三端同源根治）：UI 显隐 / Kotlin 执行 / Python shim 三处读同一张能力表
 * assets/rules/harvest/capabilities.json，随公开仓 meta.version 热更新（SourceHarvestClient.FILES）。
 *
 * 根除「有的做了有的没做」：能力表是唯一真源，新增平台/操作只改表一行，不发版、不改三处代码。
 * fail-closed：未登记或表缺失一律判 web（降级到网页端），绝不硬编码放行、绝不伪造成功态（B-02）。
 */
object CapabilityGate {
    enum class Mode { NATIVE, WEB, GUIDE }

    @Volatile
    private var cached: JSONObject? = null

    /** 载入能力表：优先公开仓 SP 缓存（SourceHarvestClient 已落地），否则 assets 底座。 */
    fun load(ctx: Context): JSONObject {
        cached?.let { return it }
        // 随包能力表是"真身版本"：远端 SP 缓存 version <= 随包 version 时以随包为准，
        // 防止旧缓存（如 baidu 重命名=web）压住随包已实现的 native；远端 version 更高才允许热更新覆盖。
        val embedded = try {
            JSONObject(ctx.assets.open("rules/harvest/capabilities.json").bufferedReader().use { it.readText() })
        } catch (e: Exception) { JSONObject() }
        val remote = try {
            ctx.getSharedPreferences("harvest_rules", Context.MODE_PRIVATE)
                .getString("file_capabilities.json", null)?.let { JSONObject(it) }
        } catch (e: Exception) { null }
        val chosen = if (remote != null && remote.optInt("version", 0) > embedded.optInt("version", 0)) remote else embedded
        cached = chosen
        return chosen
    }

    /** 查某平台某操作的模式；未登记 → WEB（降级），不硬放行。 */
    fun mode(ctx: Context, platform: String, action: String): Mode {
        val plats = load(ctx).optJSONObject("platforms") ?: return Mode.WEB
        val row = plats.optJSONObject(platform) ?: plats.optJSONObject("__default__") ?: return Mode.WEB
        return when (row.optString(action, "web")) {
            "native" -> Mode.NATIVE
            "guide" -> Mode.GUIDE
            else -> Mode.WEB
        }
    }

    /** 该操作是否应用内真身可做（UI 显隐 + 点击执行前置判断）。 */
    fun can(ctx: Context, platform: String, action: String): Boolean =
        mode(ctx, platform, action) == Mode.NATIVE

    /**
     * 把能力表原文推给 Python shim（经 PythonBridge vararg 字符串，无需改桥）。
     * Kotlin 启动/进入云盘页调一次；shim 侧 set_capabilities 解析后三端同源。
     */
    fun pushToShim(ctx: Context): Boolean {
        val text = load(ctx).toString()
        return when (val r = PythonBridge.call("pan_shim", "set_capabilities", text)) {
            is com.netdisk.app.core.OpResult.Ok -> r.data.startsWith("ok")
            else -> false
        }
    }

    /** 失败提示文案：按模式给降级引导，不再出现「尚未接入真身…已禁用」硬拒。 */
    fun degradeHint(ctx: Context, platform: String, action: String): String = when (mode(ctx, platform, action)) {
        Mode.NATIVE -> ""
        Mode.GUIDE -> "$platform 的$action 请用网页端按 App 内指引完成"
        Mode.WEB -> "$platform 的$action 请用网页端操作（应用内暂未接入真身契约）"
    }

    fun invalidate() { cached = null }
}
