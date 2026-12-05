package com.netdisk.app.control.lx

import android.content.Context
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.decodeFromJsonElement
import kotlinx.serialization.json.encodeToJsonElement
import kotlinx.serialization.json.jsonArray
import java.io.File

/**
 * LX 插件持久化（Step 4）：records.json（元数据）+ <id>.js（脚本本体），存 filesDir/lx_plugins。
 * 与引擎池零共享状态——本层只管落盘，引擎生命周期归 LxPluginRepo。
 */
object LxPluginStore {
    private val json = Json { ignoreUnknownKeys = true; prettyPrint = true }

    private fun dir(ctx: Context): File = File(ctx.filesDir, "lx_plugins").apply { mkdirs() }
    private fun recordsFile(ctx: Context) = File(dir(ctx), "records.json")

    @Synchronized
    fun list(ctx: Context): List<LxSourceRecord> = runCatching {
        val f = recordsFile(ctx)
        if (!f.exists()) emptyList()
        else json.parseToJsonElement(f.readText()).jsonArray.map { json.decodeFromJsonElement<LxSourceRecord>(it) }
    }.getOrDefault(emptyList())

    @Synchronized
    fun upsert(ctx: Context, record: LxSourceRecord, script: String?) {
        val records = list(ctx).filterNot { it.id == record.id } + record
        recordsFile(ctx).writeText(records.joinToString(",", "[", "]") {
            json.encodeToJsonElement(it).toString()
        })
        if (script != null) File(dir(ctx), "${record.id}.js").writeText(script)
    }

    @Synchronized
    fun script(ctx: Context, id: String): String? = runCatching {
        File(dir(ctx), "$id.js").takeIf { it.exists() }?.readText()
    }.getOrNull()

    /** 真删除：记录 + 脚本一起清。 */
    @Synchronized
    fun delete(ctx: Context, id: String) {
        val records = list(ctx).filterNot { it.id == id }
        recordsFile(ctx).writeText(records.joinToString(",", "[", "]") {
            json.encodeToJsonElement(it).toString()
        })
        File(dir(ctx), "$id.js").delete()
    }
}
