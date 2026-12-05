package com.netdisk.app.control

import android.content.Context
import org.json.JSONObject
import java.io.File

/**
 * 只追加审计表：转存/下载/删除/改配置留痕，用户版不可删表。
 * 用应用私有目录内的 JSONL 文件实现（只追加、不依赖 Room/KSP），
 * 避免注解处理器在部分 Kotlin/Gradle 组合下的兼容问题。
 */
data class AuditEvent(
    val event: String,
    val device: String,
    val ts: Long = System.currentTimeMillis(),
    val detail: String = "",
)

class AuditLog(private val ctx: Context) {
    private val file: File
        get() = File(ctx.filesDir, "audit.jsonl")

    /** 追加一条；同步写，保证进程重启后不丢 */
    fun append(e: AuditEvent) {
        val obj = JSONObject().apply {
            put("event", e.event)
            put("device", e.device)
            put("ts", e.ts)
            put("detail", e.detail)
        }
        file.appendText(obj.toString() + "\n")
    }

    /** 最近 N 条（倒序） */
    fun recent(limit: Int = 200): List<AuditEvent> =
        all().asReversed().take(limit)

    /** 全部（正序）；坏行跳过，不让单条损坏拖垮审计 */
    fun all(): List<AuditEvent> {
        if (!file.exists()) return emptyList()
        return file.readLines().mapNotNull { line ->
            runCatching {
                val o = JSONObject(line)
                AuditEvent(
                    event = o.getString("event"),
                    device = o.getString("device"),
                    ts = o.getLong("ts"),
                    detail = o.optString("detail"),
                )
            }.getOrNull()
        }
    }

    /** 作者版导出用：返回文件内容 */
    fun export(): String = if (file.exists()) file.readText() else ""
}
