package com.netdisk.app.control

import android.content.Context
import com.netdisk.app.core.FileKind
import org.json.JSONObject
import java.io.File

/**
 * 历史记录：预览历史 + 下载历史，两条独立 JSONL（应用私有目录）。
 * 只在本机、不上报；支持单条删除与清空（整文件重写，量小无需 Room）。
 * 下载记录额外保存本地缓存路径与 state 路径，供进度回显/续传/跳本地文件夹。
 */
data class HistoryItem(
    val id: String,            // 记录唯一 id（时间戳+随机）
    val fid: String,           // 网盘文件 fid
    val name: String,
    val kind: FileKind,
    val platform: String,
    val ts: Long,
    val localPath: String = "",   // app 私有缓存绝对路径
    val statePath: String = "",   // side-car 进度文件
    val mediaUri: String = "",    // 下载完成后 MediaStore 的 uri（跳本地文件夹用）
    val reason: String = "",      // 下载状态/失败原因（诊断可见，失败不再是黑盒）
    val size: Long = 0L,          // 文件预期大小（下载历史详情展示）
    val mime: String = "",        // 按真实扩展名解析的 MIME（下载历史详情展示格式）
    val savedPath: String = "",   // 下载目录里的可读路径（Download/名字），详情展示
    // v0.7.14 新增：来源模式与下载引擎，可空向后兼容（老记录 optString 为空 → null → 不显示）
    val mode: String? = null,     // guest|login|transfer 取链模式
    val engine: String? = null,   // python|turbodl 下载引擎
    // v0.7.43 新增：动作名 + 上下文（如「重命名」「原名→新名」），老记录空值自动不显示
    val act: String = "",
    val detail: String = "",
) {
    fun toJson(): JSONObject = JSONObject().apply {
        put("id", id); put("fid", fid); put("name", name); put("kind", kind.name)
        put("platform", platform); put("ts", ts); put("localPath", localPath)
        put("statePath", statePath); put("mediaUri", mediaUri); put("reason", reason)
        put("size", size); put("mime", mime); put("savedPath", savedPath)
        // JSONObject.put(key, null) 会移除键——只在非空时写，保持老文件形态干净
        if (!mode.isNullOrBlank()) put("mode", mode)
        if (!engine.isNullOrBlank()) put("engine", engine)
        if (act.isNotBlank()) put("act", act)
        if (detail.isNotBlank()) put("detail", detail)
    }

    companion object {
        fun from(o: JSONObject) = HistoryItem(
            id = o.optString("id"), fid = o.optString("fid"), name = o.optString("name"),
            kind = runCatching { FileKind.valueOf(o.optString("kind")) }.getOrDefault(FileKind.OTHER),
            platform = o.optString("platform"), ts = o.optLong("ts"),
            localPath = o.optString("localPath"), statePath = o.optString("statePath"),
            mediaUri = o.optString("mediaUri"), reason = o.optString("reason"),
            size = o.optLong("size", 0L), mime = o.optString("mime"),
            savedPath = o.optString("savedPath"),
            mode = o.optString("mode").ifBlank { null },
            engine = o.optString("engine").ifBlank { null },
            act = o.optString("act"), detail = o.optString("detail"),
        )
    }
}

class HistoryStore(private val ctx: Context, private val kind: String) {
    private val file: File
        get() = File(ctx.filesDir, "history_$kind.jsonl")

    fun all(): List<HistoryItem> {
        if (!file.exists()) return emptyList()
        return file.readLines().mapNotNull { line ->
            runCatching { HistoryItem.from(JSONObject(line)) }.getOrNull()
        }.sortedByDescending { it.ts }
    }

    fun add(item: HistoryItem) { file.appendText(item.toJson().toString() + "\n") }

    /** 按文件唯一键（平台+fid）查已有记录，返回最新一条；下载去重真源。 */
    fun findByFile(item: HistoryItem): HistoryItem? =
        all().firstOrNull { it.platform == item.platform && it.fid == item.fid && it.fid.isNotBlank() }

    /**
     * 合并同一文件的重复下载记录：保留最早的未完成记录（带 state/localPath，可续传），
     * 否则保留最新一条；其余删除。返回合并掉条数。修历史遗留的一文件多条。
     */
    fun dedupeDownloads(): Int {
        if (kind != "download" || !file.exists()) return 0
        val items = all()
        val groups = items.filter { it.fid.isNotBlank() }.groupBy { it.platform to it.fid }
        val dropIds = mutableSetOf<String>()
        groups.values.forEach { g ->
            if (g.size < 2) return@forEach
            // 优先保留未完成且带进度路径的（能续传），否则最新一条
            val keeper = g.firstOrNull { it.mediaUri.isBlank() && it.statePath.isNotBlank() }
                ?: g.maxByOrNull { it.ts }!!
            g.forEach { if (it.id != keeper.id) dropIds += it.id }
        }
        if (dropIds.isNotEmpty()) rewrite(items.filterNot { it.id in dropIds })
        return dropIds.size
    }

    fun remove(id: String) {
        if (!file.exists()) return
        val kept = all().filter { it.id != id }
        rewrite(kept)
    }

    fun clear() { if (file.exists()) file.delete() }

    /** 更新某条（如下载完成后回填 mediaUri），按 id 匹配整文件重写 */
    fun update(id: String, transform: (HistoryItem) -> HistoryItem) {
        rewrite(all().map { if (it.id == id) transform(it) else it })
    }

    private fun rewrite(items: List<HistoryItem>) {
        file.writeText(items.joinToString("") { it.toJson().toString() + "\n" })
    }
}
