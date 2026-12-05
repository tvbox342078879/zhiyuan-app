package com.netdisk.app.control

import android.content.Context
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.util.ArrayDeque

/**
 * 源头采料·我的源（本地独立层）。
 *
 * 与内置源（SourceHarvestClient 的 SP「harvest_rules」/file_* 键）物理隔离：
 * 本层用独立 SP「zhiyuan_my_sources」，清单热更新只覆写内置层，永远不动我的源。
 * 存储 SourceConfig 全字段 JSON，与内置源同结构 → 合并进 harvest 后天然参与搜索/去重/健康度台账。
 *
 * B-02 诚实：一键探测只记录"当时真实探测到的"解析配置；探测失败不伪造、不落库。
 */
object MySourcesStore {
    private const val SP = "zhiyuan_my_sources"
    private const val KEY_SOURCES = "sources"

    class BadSource(message: String) : RuntimeException(message)

    data class ProbeResult(
        val ok: Boolean,
        val parser: String,
        val note: String,
        val sample: String = "",
        val config: SourceHarvestEngine.SourceConfig? = null,
    )

    private fun sp(ctx: Context) = ctx.getSharedPreferences(SP, Context.MODE_PRIVATE)

    fun all(ctx: Context): List<SourceHarvestEngine.SourceConfig> {
        val raw = sp(ctx).getString(KEY_SOURCES, null) ?: return emptyList()
        val out = mutableListOf<SourceHarvestEngine.SourceConfig>()
        try {
            val arr = JSONArray(raw)
            for (i in 0 until arr.length()) {
                val o = arr.optJSONObject(i) ?: continue
                out.add(fromJson(o))
            }
        } catch (_: Exception) { }
        return out
    }

    fun find(ctx: Context, id: String): SourceHarvestEngine.SourceConfig? = all(ctx).firstOrNull { it.id == id }

    fun add(ctx: Context, src: SourceHarvestEngine.SourceConfig) {
        val list = all(ctx).toMutableList()
        if (list.any { it.id == src.id }) throw BadSource("源 id 已存在：${src.id}")
        list.add(src)
        save(ctx, list)
    }

    fun update(ctx: Context, src: SourceHarvestEngine.SourceConfig) {
        val list = all(ctx).map { if (it.id == src.id) src else it }
        save(ctx, list)
    }

    fun remove(ctx: Context, id: String): Boolean {
        val list = all(ctx)
        val next = list.filterNot { it.id == id }
        if (next.size == list.size) return false
        save(ctx, next)
        return true
    }

    fun setEnabled(ctx: Context, id: String, enabled: Boolean) {
        val next = all(ctx).map { if (it.id == id) it.copy(enabled = enabled) else it }
        save(ctx, next)
    }

    fun toggle(ctx: Context, id: String): Boolean {
        val cur = find(ctx, id) ?: return false
        setEnabled(ctx, id, !cur.enabled)
        return !cur.enabled
    }

    /** 内置源停用集合（只读源用「停用」代替删除，清单更新不覆盖）。 */
    private const val KEY_DISABLED_BUILTIN = "disabled_builtin"

    fun disabledBuiltin(ctx: Context): Set<String> {
        val raw = sp(ctx).getString(KEY_DISABLED_BUILTIN, null) ?: return emptySet()
        val a = try { JSONArray(raw) } catch (_: Exception) { return emptySet() }
        return (0 until a.length()).mapNotNull { a.optString(it, null) }.toSet()
    }

    fun toggleBuiltin(ctx: Context, id: String): Set<String> {
        val cur = disabledBuiltin(ctx).toMutableSet()
        if (id in cur) cur.remove(id) else cur.add(id)
        val a = JSONArray(); cur.forEach { a.put(it) }
        sp(ctx).edit().putString(KEY_DISABLED_BUILTIN, a.toString()).apply()
        return cur.toSet()
    }

    private fun save(ctx: Context, list: List<SourceHarvestEngine.SourceConfig>) {
        val arr = JSONArray()
        list.forEach { arr.put(toJson(it)) }
        sp(ctx).edit().putString(KEY_SOURCES, arr.toString()).apply()
    }

    private fun toJson(s: SourceHarvestEngine.SourceConfig) = JSONObject().apply {
        put("id", s.id); put("name", s.name); put("category", s.category); put("enabled", s.enabled)
        put("weight", s.weight); put("parser", s.parser); put("method", s.method); put("endpoint", s.endpoint)
        put("bodyTemplate", s.bodyTemplate); put("listPath", s.listPath)
        put("titleKeys", JSONArray(s.titleKeys)); put("linkKeys", JSONArray(s.linkKeys)); put("metaKeys", JSONArray(s.metaKeys))
        put("queryDependent", s.queryDependent); put("note", s.note)
        put("referer", s.referer); put("accept", s.accept); put("pages", s.pages); put("pageStep", s.pageStep)
        put("itemPattern", s.itemPattern); put("idPattern", s.idPattern); put("titlePattern", s.titlePattern)
        put("linkPattern", s.linkPattern); put("linkTemplate", s.linkTemplate); put("metaPattern", s.metaPattern)
        put("detailEndpoint", s.detailEndpoint); put("detailLinkPattern", s.detailLinkPattern)
        put("capTtlSec", s.capTtlSec); put("maxResults", s.maxResults); put("probe", s.probe)
    }

    /**
     * 一键探测（IO 线程调用）：粘一个网址 → 真实 GET 一次（{q} 用测试词）→ 判格式 + 推断解析字段。
     * 只认：① JSON 对象数组（能找到含"标题/链接"语义字段的数组）② 含网盘分享链接的 HTML。
     * 探测不到就 ok=false，UI 不许存——杜绝"存了也搜不出"的假象（B-02）。
     */
    suspend fun probe(ctx: Context, urlRaw: String, name: String, category: String): ProbeResult = withContext(Dispatchers.IO) {
        val url = urlRaw.trim()
        if (!url.startsWith("http://") && !url.startsWith("https://"))
            return@withContext ProbeResult(false, "", "网址要以 http:// 或 https:// 开头")
        val body = try {
            val probeUrl = url.replace("{q}", URLEncoder.encode("test", "UTF-8")).replace("{page}", "1")
            val c = URL(probeUrl).openConnection() as HttpURLConnection
            c.requestMethod = "GET"; c.connectTimeout = 12_000; c.readTimeout = 15_000
            c.setRequestProperty("User-Agent", "Mozilla/5.0 (Linux; Android) AppleWebKit/537.36")
            try {
                val code = c.responseCode
                if (code !in 200..299) return@withContext ProbeResult(false, "", "HTTP $code，站点拒绝访问")
                BufferedReader(InputStreamReader(c.inputStream, "UTF-8")).use { it.readText() }
            } finally { c.disconnect() }
        } catch (e: Exception) {
            return@withContext ProbeResult(false, "", "连不上：${e.javaClass.simpleName}")
        }
        if (body.isBlank()) return@withContext ProbeResult(false, "", "返回空内容")

        // ① JSON 对象数组：广度优先找第一个"元素含字符串字段"的数组，推断字段
        try {
            val root = JSONObject(body)
            val found = findObjArray(root, 0)
            if (found != null) {
                val keys = mutableListOf<String>()
                val sample = found.first
                for (k in sample.keys()) keys.add(k)
                val titleKeys = pickKeys(keys, listOf("title", "name", "note", "文件名", "标题", "name_zh", "text"))
                val linkKeys = pickKeys(keys, listOf("url", "link", "href", "download", "pan", "share", "链接"))
                if (titleKeys.isNotEmpty()) {
                    val cfg = SourceHarvestEngine.SourceConfig(
                        id = "my_" + System.currentTimeMillis(), name = name.ifBlank { "我的源" },
                        category = category, enabled = true, weight = 1.0, parser = "json", method = "GET",
                        endpoint = url, bodyTemplate = "", listPath = found.path,
                        titleKeys = titleKeys, linkKeys = linkKeys, metaKeys = emptyList(),
                        queryDependent = url.contains("{q}"), note = "我的源·一键探测于 ${System.currentTimeMillis()}",
                    )
                    return@withContext ProbeResult(true, "json",
                        "识别为 JSON：listPath=${found.path}，${found.count} 条样例",
                        sample.toString().take(120), cfg)
                }
            }
        } catch (_: Exception) { }

        // ② HTML：含网盘分享链接才认（复用 share_parser 的域名特征）
        val panHit = Regex("pan\\.quark\\.cn|pan\\.baidu\\.com|drive\\.uc\\.cn|115\\.com/s|pan\\.xunlei\\.com|aliyundrive\\.com|alipan\\.com")
            .find(body)
        if (panHit != null) {
            val cfg = SourceHarvestEngine.SourceConfig(
                id = "my_" + System.currentTimeMillis(), name = name.ifBlank { "我的源" },
                category = category, enabled = true, weight = 1.0, parser = "html", method = "GET",
                endpoint = url, bodyTemplate = "", listPath = "", titleKeys = emptyList(), linkKeys = emptyList(),
                metaKeys = emptyList(), queryDependent = url.contains("{q}"),
                note = "我的源·HTML探测命中网盘链，需确认提取规则",
            )
            return@withContext ProbeResult(true, "html", "网页含网盘链接（${panHit.value}），保存后可能需调提取规则",
                body.length.toString() + " 字节", cfg)
        }
        ProbeResult(false, "", "没识别到可解析的数据（既非 JSON 对象数组，也无网盘链接），换个网址试试")
    }

    private data class ArrHit(val path: String, val count: Int, val first: JSONObject)

    /** 广度优先找第一个"元素是对象且有字符串字段"的 JSONArray，记录点分 path。 */
    private fun findObjArray(root: JSONObject, depth: Int): ArrHit? {
        if (depth > 3) return null
        val queue = ArrayDeque<Pair<JSONObject, String>>()
        queue.add(root to "")
        var visited = 0
        while (queue.isNotEmpty() && visited < 60) {
            val (o, prefix) = queue.removeFirst(); visited++
            for (k in o.keys()) {
                val v = o.opt(k) ?: continue
                if (v is JSONArray) {
                    val firstObj = (0 until v.length()).map { v.optJSONObject(it) }.firstOrNull { it != null }
                    if (firstObj != null) {
                        val path = if (prefix.isBlank()) k else "$prefix.$k"
                        return ArrHit(path, v.length(), firstObj)
                    }
                } else if (v is JSONObject && prefix.length < 40) {
                    queue.add(v to (if (prefix.isBlank()) k else "$prefix.$k"))
                }
            }
        }
        return null
    }

    /** 从候选字段名里按"包含关键词"精确挑，返回第一个命中；找不到返回空。 */
    private fun pickKeys(keys: List<String>, candidates: List<String>): List<String> {
        for (c in candidates) {
            val hit = keys.firstOrNull { it.equals(c, ignoreCase = true) }
                ?: keys.firstOrNull { it.contains(c, ignoreCase = true) }
            if (hit != null) return listOf(hit)
        }
        return emptyList()
    }

    private fun strArr(o: JSONObject, key: String): List<String> {
        val a = o.optJSONArray(key) ?: return emptyList()
        return (0 until a.length()).mapNotNull { a.optString(it, null) }
    }

    private fun fromJson(o: JSONObject) = SourceHarvestEngine.SourceConfig(
        id = o.optString("id"), name = o.optString("name"), category = o.optString("category", "all"),
        enabled = o.optBoolean("enabled", true), weight = o.optDouble("weight", 1.0),
        parser = o.optString("parser", "json"), method = o.optString("method", "GET"),
        endpoint = o.optString("endpoint"), bodyTemplate = o.optString("bodyTemplate"),
        listPath = o.optString("listPath"), titleKeys = strArr(o, "titleKeys"),
        linkKeys = strArr(o, "linkKeys"), metaKeys = strArr(o, "metaKeys"),
        queryDependent = o.optBoolean("queryDependent", true), note = o.optString("note"),
        referer = o.optString("referer"), accept = o.optString("accept"),
        pages = o.optInt("pages", 1), pageStep = o.optInt("pageStep", 1),
        itemPattern = o.optString("itemPattern"), idPattern = o.optString("idPattern"),
        titlePattern = o.optString("titlePattern"), linkPattern = o.optString("linkPattern"),
        linkTemplate = o.optString("linkTemplate"), metaPattern = o.optString("metaPattern"),
        detailEndpoint = o.optString("detailEndpoint"), detailLinkPattern = o.optString("detailLinkPattern"),
        capTtlSec = o.optInt("capTtlSec", 2100), maxResults = o.optInt("maxResults", 1000),
        probe = o.optBoolean("probe", false),
    )
}
