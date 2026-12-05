package com.netdisk.app.control

import android.content.Context
import com.netdisk.app.core.FileKind
import com.netdisk.app.core.NetFile
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * 云盘本地增量索引（根治实时全盘递归卡死）。
 *
 * 思路（对齐 Android 官方文档：云端 provider 用 EXTRA_LOADING + 增量拉取，
 * 搜索结果只回 document、不回目录；App 侧先查本地、后台增量补）：
 * - 浏览云盘目录时顺手把该目录条目 upsert 进索引（浏览即积累）；
 * - 搜索只查本地索引，毫秒级返回，绝不联网阻塞；
 * - 后台同步器按已扫目录增量拉取，带总超时/并发/错误分类。
 *
 * 索引只存文件名/路径/类型/父链，不含 cookie、不含流地址，留在本机私有目录，
 * 绝不上报、绝不出网。
 */
object CloudIndexStore {
    @Volatile private var instance: Impl? = null
    fun get(ctx: Context): Impl = instance ?: synchronized(this) {
        instance ?: Impl(ctx.applicationContext).also { instance = it }
    }

    data class Entry(
        val platform: String,
        val file: NetFile,
        val dirStack: List<Pair<String, String>>,  // 父链 [(fid,name)]，不含命中项自身
        val ts: Long,
    )

    data class Meta(
        val lastScan: Long = 0L,
        val complete: Boolean = false,
        val error: String = "",
    )

    class Impl(ctx: Context) {
        private val file = File(ctx.filesDir, "cloud_index_v1.json")
        private val lock = Any()
        private var entries: MutableList<Entry> = mutableListOf()
        private var meta: MutableMap<String, Meta> = mutableMapOf()
        // "platform|fid"：已成功列过的目录；增量同步据此跳过
        private var scanned: MutableSet<String> = mutableSetOf()

        init { load() }

        private fun dkey(platform: String, fid: String) = "$platform|$fid"

        private fun load() = synchronized(lock) {
            if (!file.exists()) return@synchronized
            runCatching {
                val root = JSONObject(file.readText())
                val arr = root.optJSONArray("entries") ?: JSONArray()
                entries = (0 until arr.length()).mapNotNull { i ->
                    val o = arr.optJSONObject(i) ?: return@mapNotNull null
                    val kind = runCatching { FileKind.valueOf(o.optString("k")) }
                        .getOrDefault(FileKind.OTHER)
                    val f = NetFile(
                        id = o.optString("id"), name = o.optString("n"),
                        path = o.optString("pa"), size = o.optLong("s"),
                        kind = kind, dirId = o.optString("di", "0"),
                    )
                    val ds = o.optJSONArray("ds")
                    val stack = mutableListOf<Pair<String, String>>()
                    if (ds != null) for (k in 0 until ds.length()) {
                        val p = ds.optJSONArray(k) ?: continue
                        stack.add(p.optString(0) to p.optString(1))
                    }
                    Entry(o.optString("p"), f, stack, o.optLong("t"))
                }.toMutableList()

                val mo = root.optJSONObject("meta") ?: JSONObject()
                meta = mo.keys().asSequence().mapNotNull { key ->
                    val o = mo.optJSONObject(key) ?: return@mapNotNull null
                    key to Meta(o.optLong("last"), o.optBoolean("complete"), o.optString("err"))
                }.toMap().toMutableMap()

                val sa = root.optJSONArray("scanned") ?: JSONArray()
                scanned = (0 until sa.length()).mapNotNull { sa.optString(it, null) }.toMutableSet()
            }
        }

        private fun save() = synchronized(lock) {
            val arr = JSONArray()
            entries.forEach { e ->
                val o = JSONObject()
                o.put("p", e.platform); o.put("id", e.file.id); o.put("n", e.file.name)
                o.put("pa", e.file.path); o.put("s", e.file.size); o.put("k", e.file.kind.name)
                o.put("di", e.file.dirId); o.put("t", e.ts)
                val ds = JSONArray()
                e.dirStack.forEach { (id, name) ->
                    val p = JSONArray(); p.put(id); p.put(name); ds.put(p)
                }
                o.put("ds", ds); arr.put(o)
            }
            val mo = JSONObject()
            meta.forEach { (k, v) ->
                val o = JSONObject(); o.put("last", v.lastScan)
                o.put("complete", v.complete); o.put("err", v.error); mo.put(k, o)
            }
            val sa = JSONArray(); scanned.forEach { sa.put(it) }
            val root = JSONObject()
            root.put("entries", arr); root.put("meta", mo); root.put("scanned", sa)
            file.writeText(root.toString())
        }

        /** 搜索只查本地索引，不联网。返回按命中时间倒序。
         *  v0.7.47：文件夹与文件分开取配额。此前按 ts 倒序 take(limit)，宽泛词命中时
         *  海量文件把文件夹全部挤出结果（截图搜「1」200 项全是 pdf），导致"只能搜到
         *  文件、搜不到文件夹"。现文件夹独立配额（limit/4，至少 20），文件夹在前、
         *  文件补齐，总数仍 <= limit。 */
        fun search(q: String, limit: Int = 200): List<Entry> = synchronized(lock) {
            if (q.isBlank()) return@synchronized emptyList()
            val hits = entries.filter { it.file.name.contains(q, true) }
                .sortedByDescending { it.ts }
            val dirPart = hits.filter { it.file.kind == FileKind.DIR }
                .take((limit / 4).coerceAtLeast(20))
            val filePart = hits.filter { it.file.kind != FileKind.DIR }
                .take(limit - dirPart.size)
            dirPart + filePart
        }

        /** 浏览某目录成功后增量写入；同名目录下条目整体替换，避免残留。 */
        fun upsertDir(platform: String, dirFid: String, files: List<NetFile>,
                      stack: List<Pair<String, String>>, ts: Long = System.currentTimeMillis()) =
            synchronized(lock) {
                entries.removeAll { it.platform == platform && it.file.dirId == dirFid }
                files.forEach { entries.add(Entry(platform, it, stack, ts)) }
                markScannedLocked(platform, dirFid)
                save()
            }

        fun isScanned(platform: String, fid: String): Boolean = synchronized(lock) {
            dkey(platform, fid) in scanned
        }

        fun markScanned(platform: String, fid: String) = synchronized(lock) {
            markScannedLocked(platform, fid); save()
        }

        private fun markScannedLocked(platform: String, fid: String) { scanned.add(dkey(platform, fid)) }

        fun meta(platform: String): Meta = synchronized(lock) { meta[platform] ?: Meta() }

        fun markMeta(platform: String, complete: Boolean, error: String = "") = synchronized(lock) {
            val prev = meta[platform] ?: Meta()
            // complete 时刷新 lastScan 并强制清空 error：上次 timeout 挂着的错误，本次成功必须抹掉。
            // 失败时保留上次 lastScan，写入新 error（空则沿用上一次，避免进度文案被吞）。
            meta[platform] = Meta(
                lastScan = if (complete) System.currentTimeMillis() else prev.lastScan,
                complete = complete,
                error = if (complete) "" else error.ifBlank { prev.error },
            )
            save()
        }

        fun clearPlatform(platform: String) = synchronized(lock) {
            entries.removeAll { it.platform == platform }
            scanned.removeAll { it.startsWith("$platform|") }
            meta.remove(platform)
            save()
        }

        fun total(): Int = synchronized(lock) { entries.size }

        fun scannedCount(): Int = synchronized(lock) { scanned.size }

        fun summary(): String = synchronized(lock) {
            val last = meta.values.map { it.lastScan }.filter { it > 0 }.maxOrNull()
            val errs = meta.filter { it.value.error.isNotBlank() }
                .map { "${it.key}:${it.value.error}" }.joinToString("；")
            val t = last?.let {
                val d = java.util.Date(it)
                java.text.SimpleDateFormat("MM-dd HH:mm", java.util.Locale.getDefault()).format(d)
            } ?: "从未"
            "索引 ${entries.size} 项 · 已扫 ${scanned.size} 目录 · 最后同步 $t" +
                if (errs.isNotBlank()) " · 异常：$errs" else ""
        }
    }
}
