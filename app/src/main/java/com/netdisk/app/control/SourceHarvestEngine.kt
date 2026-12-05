package com.netdisk.app.control

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.net.HttpURLConnection
import java.net.URLEncoder
import java.net.URL
import java.util.concurrent.ConcurrentLinkedQueue
import kotlin.concurrent.thread

/**
 * 源头采料引擎（v0.3.0）：从公开源头按类目采集资源元数据/链接，统一归一后 RRF 融合排序。
 * 借鉴混合盘「规则即插件」+ 元搜索 RRF 融合内核；新增源只加 sources.json 条目，不改本引擎。
 * 三态诚实（B-02）：拉取/解析失败记 UNKNOWN，不折叠成「无结果」；成功但空记 EMPTY；有料记 OK。
 * 解析器：json / 元搜索 / arxiv / html（html 用纯 Kotlin 正则复刻 CSS 选择器，不引第三方库）。
 * 能力：referer 头、分页、detail 二次请求、源健康度降权（复用 SourceHealthStore）。
 * 只采元数据与链接展示，不托管不下载（合规边界）。
 */
object SourceHarvestEngine {
    private const val ASSET_DIR = "rules/harvest"
    private const val RRF_K = 60

    /**
     * 内置教材源（用户「把这个链接也做进去源数据里面」）：教材站公开静态 JSON 二维数组。
     * 与 sources.json 分离——源清单远端热更新会整份覆盖 sources.json，内置源写死在代码里不随更新丢失。
     * 只采元数据+链接，不托管不下载；数组元素 [id,标题,链接,学科,年级,版本,类型,num]，用 textbook2d 解析。
     */
    private val BUILTIN_EDU_SOURCES: List<SourceConfig>
        get() = listOf(
            SourceConfig(
                id = "textbook_drill", name = "刘老师教材·教辅快照", category = "book",
                enabled = true, weight = 0.9, parser = "textbook2d", method = "GET",
                endpoint = "https://textbook-hub-74909.app.workbuddy.host/resources.json?sharecode=SMBRCYGNCT",
                bodyTemplate = "", listPath = "", titleKeys = emptyList(), linkKeys = emptyList(),
                metaKeys = emptyList(), queryDependent = false,
                note = "教材站教辅 2095 条二维数组；静态快照需测活",
            ),
            SourceConfig(
                id = "textbook_book", name = "刘老师教材·电子课本", category = "book",
                enabled = true, weight = 0.9, parser = "textbook2d", method = "GET",
                endpoint = "https://textbook-hub-74909.app.workbuddy.host/textbooks.json?sharecode=SMBRCYGNCT",
                bodyTemplate = "", listPath = "", titleKeys = emptyList(), linkKeys = emptyList(),
                metaKeys = emptyList(), queryDependent = false,
                note = "教材站电子课本 913 条二维数组；静态快照需测活",
            ),
        )

    class HarvestLoadFailed(reason: String) : RuntimeException(reason)

    data class SourceConfig(
        val id: String,
        val name: String,
        val category: String,
        val enabled: Boolean,
        val weight: Double,
        val parser: String,
        val method: String,
        val endpoint: String,
        val bodyTemplate: String,
        val listPath: String,
        val titleKeys: List<String>,
        val linkKeys: List<String>,
        val metaKeys: List<String>,
        val queryDependent: Boolean,
        val note: String,
        // HTML 解析（parser=html）：正则复刻插件 CSS 选择器
        val referer: String = "",
        val accept: String = "",
        val pages: Int = 1,
        val pageStep: Int = 1,
        val itemPattern: String = "",
        val idPattern: String = "",
        val titlePattern: String = "",
        val linkPattern: String = "",
        val linkTemplate: String = "",
        val metaPattern: String = "",
        val detailEndpoint: String = "",
        val detailLinkPattern: String = "",
        // 能力探测 + 缓存 TTL（Jackett/Prowlarr 范式，v0.3.1）
        val capTtlSec: Int = 2100,
        val maxResults: Int = 1000,
        val probe: Boolean = false,
    )

    data class Category(val id: String, val name: String, val emoji: String, val shortcut: String, val weight: Double)

    /** 查询重写规则（v0.3.1）：别名归一/同义扩展/停用词/纠错。 */
    data class SynRules(
        val aliases: Map<String, String> = emptyMap(),
        val synonyms: Map<String, List<String>> = emptyMap(),
        val stop: Set<String> = emptySet(),
        val typos: Map<String, String> = emptyMap(),
    )

    data class RuleSet(
        val version: Int, val sources: List<SourceConfig>, val categories: List<Category>,
        val syn: SynRules = SynRules(),
    )

    /** 归一结果：hash 去重键 + 展示字段 */
    data class Item(
        val hash: Int,
        val sourceId: String,
        val source: String,
        val category: String,
        val title: String,
        val link: String,
        val meta: String,
        var score: Double = 0.0,
    )

    enum class State { OK, EMPTY, UNKNOWN }

    data class SourceResult(
        val sourceId: String, val source: String, val state: State, val count: Int, val note: String,
        val items: List<Item> = emptyList(),
        val latencyMs: Long = 0L, val capOk: Boolean = false,
    )

    data class HarvestResult(
        val items: List<Item>,
        val perSource: List<SourceResult>,
        val query: String,
        val category: String,
        val ruleVersion: Int,
        val unknownCount: Int,
    )

    // ── 配置载入 ────────────────────────────────────────────────
    fun load(reader: (String) -> String): RuleSet = try {
        val meta = JSONObject(reader("meta.json"))
        val version = meta.optInt("version", 0)
        val sources = mutableListOf<SourceConfig>()
        val sArr = JSONObject(reader("sources.json")).optJSONArray("sources") ?: JSONArray()
        for (i in 0 until sArr.length()) {
            val o = sArr.optJSONObject(i) ?: continue
            fun strArr(key: String) = (o.optJSONArray(key) ?: JSONArray()).let { arr ->
                (0 until arr.length()).map { arr.optString(it) }.filter { it.isNotBlank() }
            }
            sources.add(SourceConfig(
                id = o.optString("id"),
                name = o.optString("name"),
                category = o.optString("category"),
                enabled = o.optBoolean("enabled", true),
                weight = o.optDouble("weight", 1.0),
                parser = o.optString("parser", "json"),
                method = o.optString("method", "GET"),
                endpoint = o.optString("endpoint"),
                bodyTemplate = o.optString("bodyTemplate"),
                listPath = o.optString("listPath"),
                titleKeys = strArr("titleKeys"),
                linkKeys = strArr("linkKeys"),
                metaKeys = strArr("metaKeys"),
                queryDependent = o.optBoolean("queryDependent", true),
                note = o.optString("note"),
                referer = o.optString("referer"),
                accept = o.optString("accept"),
                pages = o.optInt("pages", 1),
                pageStep = o.optInt("pageStep", 1),
                itemPattern = o.optString("itemPattern"),
                idPattern = o.optString("idPattern"),
                titlePattern = o.optString("titlePattern"),
                linkPattern = o.optString("linkPattern"),
                linkTemplate = o.optString("linkTemplate"),
                metaPattern = o.optString("metaPattern"),
                detailEndpoint = o.optString("detailEndpoint"),
                detailLinkPattern = o.optString("detailLinkPattern"),
                capTtlSec = o.optInt("capTtlSec", 2100),
                maxResults = o.optInt("maxResults", 1000),
                probe = o.optBoolean("probe", false),
            ))
        }
        // 内置教材源合并（按 id 去重，远端清单若也有同 id 不重复）；不随 sources.json 热更新丢失
        val builtinIds = sources.map { it.id }.toSet()
        sources.addAll(BUILTIN_EDU_SOURCES.filterNot { it.id in builtinIds })
        val categories = mutableListOf<Category>()
        val cArr = JSONObject(reader("categories.json")).optJSONArray("categories") ?: JSONArray()
        for (i in 0 until cArr.length()) {
            val o = cArr.optJSONObject(i) ?: continue
            categories.add(Category(
                id = o.optString("id"),
                name = o.optString("name"),
                emoji = o.optString("emoji"),
                shortcut = o.optString("shortcut"),
                weight = o.optDouble("weight", 1.0),
            ))
        }
        val syn = try { parseSynRules(JSONObject(reader("synonyms.json"))) } catch (_: Exception) { SynRules() }
        RuleSet(version, sources, categories, syn)
    } catch (e: Exception) {
        throw HarvestLoadFailed(e.message ?: "配置解析失败")
    }

    /** 解析查询重写规则；单独 try 容错——远端仓未带 synonyms.json 时降级空规则，不阻塞热更新。 */
    private fun parseSynRules(o: JSONObject): SynRules {
        fun strMap(key: String): Map<String, String> {
            val jo = o.optJSONObject(key) ?: return emptyMap()
            return jo.keys().asSequence().associate { it to jo.optString(it) }
        }
        fun listMap(key: String): Map<String, List<String>> {
            val jo = o.optJSONObject(key) ?: return emptyMap()
            return jo.keys().asSequence().associate { k ->
                val arr = jo.optJSONArray(k) ?: org.json.JSONArray()
                k to (0 until arr.length()).map { arr.optString(it) }.filter { it.isNotBlank() }
            }
        }
        val stop = (o.optJSONArray("stop") ?: org.json.JSONArray()).let { arr ->
            (0 until arr.length()).map { arr.optString(it) }.filter { it.isNotBlank() }.toSet()
        }
        return SynRules(strMap("aliases"), listMap("synonyms"), stop, strMap("typos"))
    }

    /**
     * 查询重写（v0.3.1）：别名归一 → 纠错(编辑距离≤1且词库命中) → 同义词扩展(≤3) → 停用词去除。
     * 原词与归一词保留为 OR 候选，避免归一错误导致漏召回；输出空格分隔的多词串。
     */
    fun rewriteQuery(query: String, syn: SynRules): String {
        val raw = query.trim()
        if (raw.isEmpty()) return raw
        val expanded = LinkedHashSet<String>()
        // 逐词处理：多词输入时停用词/别名/纠错按 token 生效，而非整串
        val tokens = raw.split(Regex("\\s+")).filter { it.isNotBlank() }
        val keptTokens = mutableListOf<String>()
        fun expandToken(tok: String) {
            if (tok.isBlank() || tok in syn.stop) return
            keptTokens.add(tok)
            expanded.add(tok)
            syn.aliases[tok.lowercase()]?.let { expanded.add(it) }
            syn.aliases[tok]?.let { expanded.add(it) }
            syn.typos.values.forEach { canon ->
                if (canon.length >= 2 && editDistance(tok, canon) <= 1) expanded.add(canon)
            }
            syn.typos.keys.forEach { typo ->
                if (typo.length >= 2 && editDistance(tok, typo) <= 1) syn.typos[typo]?.let { expanded.add(it) }
            }
        }
        tokens.forEach { expandToken(it) }
        // 同义词扩展：仅对原词 token（不级联扩到归一/纠错词），每词最多 3 个
        keptTokens.forEach { tok ->
            syn.synonyms[tok]?.take(3)?.forEach { expanded.add(it) }
        }
        // 整串兜底：多词且全部被停用词剔除时保留原词，避免空查询
        val out = expanded.filter { it.isNotBlank() && it !in syn.stop }.take(8)
        return out.joinToString(" ").ifBlank { raw }
    }

    /** Levenshtein，带 early-exit：超过 limit 直接返回 limit+1。 */
    private fun editDistance(a: String, b: String, limit: Int = 1): Int {
        if (a == b) return 0
        if (kotlin.math.abs(a.length - b.length) > limit) return limit + 1
        val prev = IntArray(b.length + 1) { it }
        val cur = IntArray(b.length + 1)
        for (i in 1..a.length) {
            cur[0] = i
            var rowMin = cur[0]
            for (j in 1..b.length) {
                cur[j] = minOf(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + if (a[i - 1] == b[j - 1]) 0 else 1)
                rowMin = minOf(rowMin, cur[j])
            }
            if (rowMin > limit) return limit + 1
            for (j in prev.indices) prev[j] = cur[j]
        }
        return prev[b.length]
    }

    fun loadAssets(ctx: Context): RuleSet = load { name -> readAsset(ctx, name) }

    fun parseRemoteVersion(metaText: String): Int = try {
        JSONObject(metaText).optInt("version", 0)
    } catch (_: Exception) { 0 }

    private fun readAsset(ctx: Context, name: String): String =
        ctx.assets.open("$ASSET_DIR/$name").bufferedReader().use { it.readText() }

    // ── 采集：并发拉全部启用源，逐源三态 ──────────────────────────
    /** 同步网络调用，调用方需包 withContext(Dispatchers.IO)。ctx 传入用于源健康度降权/写回。 */
    fun harvest(rs: RuleSet, query: String, categoryId: String, ctx: Context? = null): HarvestResult {
        val targets = rs.sources.filter { it.enabled && (categoryId == "all" || it.category == categoryId) }
        // 源健康度降权：连续失败且 24h 内无成功的源 weight 打折（Jackett/Prowlarr 范式）
        val weightOf = targets.associateWith { s ->
            s.weight * (ctx?.let { SourceHealthStore.factor(it, s.id) } ?: 1.0)
        }
        val queue = ConcurrentLinkedQueue<Pair<SourceConfig, SourceResult>>()
        val threads = targets.map { src ->
            thread(isDaemon = true) {
                // 能力探测：probe 源 TTL 内已知不可达则跳过（省请求），结果由 record 写回
                val cachedCap = if (src.probe && ctx != null)
                    SourceHealthStore.capability(ctx, src.id, src.capTtlSec) else null
                val r = if (cachedCap == false) {
                    SourceResult(src.id, src.name, State.UNKNOWN, 0,
                        "能力探测：TTL ${src.capTtlSec}s 内不可达，跳过", emptyList(), capOk = false)
                } else {
                    // 静态全量源（textbook2d）：URL 不带 query，但需把 query 传进解析器做客户端过滤
                    val effectiveQuery = if (src.queryDependent || src.parser == "textbook2d") query else ""
                    fetchOne(src, effectiveQuery)
                }
                queue.add(src to r)
            }
        }
        threads.forEach { it.join(25_000) }

        val perSource = queue.toList().map { it.second }
        // 采料结束写回健康台账（OK=成功 / UNKNOWN=失败 / EMPTY 不动）
        if (ctx != null) SourceHealthStore.record(ctx, perSource)
        val pool = mutableListOf<Item>()
        queue.toList().forEach { (src, res) ->
            res.items.forEachIndexed { idx, item ->
                // RRF：按源内名次打分，不按原始分，跨源共识结果自动靠前
                item.score += (weightOf[src] ?: src.weight) / (RRF_K + idx + 1)
                pool.add(item)
            }
        }
        val fused = dedupe(pool).sortedWith(compareByDescending<Item> { it.score }.thenBy { it.title })
        return HarvestResult(
            items = fused,
            perSource = perSource.sortedBy { it.sourceId },
            query = query,
            category = categoryId,
            ruleVersion = rs.version,
            unknownCount = perSource.count { it.state == State.UNKNOWN },
        )
    }

    /** 单源拉取 + 解析，三态返回；支持分页、每源条数上限、耗时记录。 */
    private fun fetchOne(src: SourceConfig, query: String): SourceResult {
        val start = System.currentTimeMillis()
        return try {
            val pages = src.pages.coerceAtLeast(1).coerceAtMost(10)
            val cap = src.maxResults.coerceAtLeast(1).coerceAtMost(10_000)
            val all = mutableListOf<Item>()
            for (p in 1..pages) {
                val pageNo = 1 + (p - 1) * src.pageStep.coerceAtLeast(1)
                val url = src.endpoint.replace("{q}", URLEncoder.encode(query, "UTF-8"))
                    .replace("{page}", pageNo.toString())
                val body = if (src.method == "POST")
                    src.bodyTemplate.replace("{q}", jsonEscape(query)).replace("{page}", pageNo.toString()) else null
                val text = request(src.method, url, body, src)
                val items = when (src.parser) {
                    "pansou" -> parsePanSou(text, src)
                    "arxiv" -> parseArxiv(text, src)
                    "html" -> parseHtml(text, src, url)
                    "textbook2d" -> parseTextbook2d(text, src, query)
                    else -> parseJson(text, src)
                }
                all.addAll(items)
                // 某页 0 条：后续页大概率也空，提前收敛，省请求
                if (items.isEmpty()) break
                if (all.size >= cap) break // 每源条数上限（Jackett/Prowlarr 范式）
            }
            val items = if (all.size > cap) all.take(cap) else all
            val latency = System.currentTimeMillis() - start
            if (items.isEmpty()) SourceResult(src.id, src.name, State.EMPTY, 0, "无结果（源可达）", items, latency, true)
            else SourceResult(src.id, src.name, State.OK, items.size, "${items.size} 条", items, latency, true)
        } catch (e: Exception) {
            val msg = e.message?.take(60) ?: e.javaClass.simpleName
            SourceResult(src.id, src.name, State.UNKNOWN, 0, "无法判定：$msg", emptyList(),
                System.currentTimeMillis() - start, false)
        }
    }

    // ── 解析器 ─────────────────────────────────────────────────
    /** 通用 JSON：按 listPath 取数组，按候选 key 取字段。 */
    private fun parseJson(text: String, src: SourceConfig): List<Item> {
        val root = JSONObject(text)
        val arr = pathArray(root, src.listPath)
        val out = mutableListOf<Item>()
        for (i in 0 until arr.length()) {
            val o = arr.optJSONObject(i) ?: continue
            val title = firstString(o, src.titleKeys)
            if (title.isBlank()) continue
            val link = firstString(o, src.linkKeys)
            val meta = src.metaKeys.mapNotNull { pathString(o, it)?.takeIf { v -> v.isNotBlank() } }
                .joinToString(" · ").take(120)
            out.add(makeItem(src, title, link, meta))
        }
        return out
    }

    /**
     * 教材站二维数组：[id, 标题, 链接, 学科, 年级, 版本, 类型, num]。
     * 静态全量源：客户端按 query 对「标题/学科/年级/版本/类型」做包含过滤；无 query 出全部（最多 maxResults）。
     * 空 query + 全部 3008 条会截断到 maxResults，避免一次塞爆列表；关键词命中则优先按命中排。
     */
    private fun parseTextbook2d(text: String, src: SourceConfig, query: String): List<Item> {
        val arr = try { JSONArray(text) } catch (e: Exception) { throw HarvestLoadFailed("教材数据非数组：${e.message}") }
        val q = query.trim()
        val out = mutableListOf<Item>()
        val cap = src.maxResults.coerceAtLeast(1).coerceAtMost(10_000)
        for (i in 0 until arr.length()) {
            val row = arr.optJSONArray(i) ?: continue
            val title = row.optString(1, "").trim()
            val link = row.optString(2, "").trim()
            val subject = row.optString(3, "").trim()
            val grade = row.optString(4, "").trim()
            val version = row.optString(5, "").trim()
            val type = row.optString(6, "").trim()
            if (title.isBlank() || link.isBlank()) continue
            val haystack = "$title $subject $grade $version $type"
            if (q.isNotBlank() && !haystack.contains(q, ignoreCase = true)) continue
            val meta = listOf(grade, subject, version, type).filter { it.isNotBlank() }.joinToString(" · ").take(120)
            out.add(makeItem(src, title, link, meta))
            if (out.size >= cap) break
        }
        return out
    }

    /** 元搜索：merge 结构在 data.results 与 data.merged_by_type.* 两处，取并集。 */
    private fun parsePanSou(text: String, src: SourceConfig): List<Item> {
        val root = JSONObject(text)
        if (root.optInt("code", -1) != 0) throw HarvestLoadFailed("code=${root.optInt("code")}")
        val data = root.optJSONObject("data") ?: JSONObject()
        val seen = LinkedHashMap<String, Item>()
        fun collect(arr: JSONArray) {
            for (i in 0 until arr.length()) {
                val o = arr.optJSONObject(i) ?: continue
                val title = (o.optString("note").takeIf { it.isNotBlank() }
                    ?: o.optString("title").takeIf { it.isNotBlank() }
                    ?: o.optString("url")).take(160)
                if (title.isBlank()) continue
                val link = o.optString("url")
                val pass = o.optString("password").takeIf { it.isNotBlank() }?.let { " 提取码:$it" } ?: ""
                val meta = listOf(o.optString("source"), o.optString("datetime"), o.optString("size"))
                    .filter { it.isNotBlank() }.joinToString(" · ").take(120) + pass
                val item = makeItem(src, title, link, meta)
                seen.putIfAbsent(link.ifBlank { title }, item)
            }
        }
        collect(data.optJSONArray("results") ?: JSONArray())
        val merged = data.optJSONObject("merged_by_type") ?: JSONObject()
        for (k in merged.keys()) collect(merged.optJSONArray(k) ?: JSONArray())
        return seen.values.toList()
    }

    /** arXiv Atom XML：正则抠 entry 内 title / id / published，避免引第三方 XML 库。 */
    private fun parseArxiv(text: String, src: SourceConfig): List<Item> {
        val entryRe = Regex("<entry>([\\s\\S]*?)</entry>")
        val titleRe = Regex("<title>([\\s\\S]*?)</title>")
        val idRe = Regex("<id>([\\s\\S]*?)</id>")
        val pubRe = Regex("<published>([\\s\\S]*?)</published>")
        val out = mutableListOf<Item>()
        for (m in entryRe.findAll(text)) {
            val title = titleRe.find(m.value)?.groupValues?.get(1)?.trim()?.replace(Regex("\\s+"), " ") ?: continue
            val link = idRe.find(m.value)?.groupValues?.get(1)?.trim() ?: ""
            val pub = pubRe.find(m.value)?.groupValues?.get(1)?.trim()?.take(10) ?: ""
            if (title.isBlank()) continue
            out.add(makeItem(src, title, link, "arXiv · $pub"))
        }
        return out
    }

    /**
     * HTML：纯 Kotlin 正则复刻混合盘插件的 CSS 选择器（不引 Jsoup/JS 引擎）。
     * itemPattern 分出每条卡片；id/title/link/meta 四个正则从卡片抠字段；
     * link 为空且配了 linkTemplate 时按 id 拼 magnet；仍为空且配了 detailEndpoint 时二次请求补链。
     */
    private fun parseHtml(text: String, src: SourceConfig, searchUrl: String): List<Item> {
        if (src.itemPattern.isBlank()) throw HarvestLoadFailed("html 源缺 itemPattern")
        val itemRe = Regex(src.itemPattern)
        val idRe = if (src.idPattern.isBlank()) null else Regex(src.idPattern)
        val titleRe = if (src.titlePattern.isBlank()) null else Regex(src.titlePattern)
        val linkRe = if (src.linkPattern.isBlank()) null else Regex(src.linkPattern)
        val metaRe = if (src.metaPattern.isBlank()) null else Regex(src.metaPattern)
        val out = mutableListOf<Item>()
        for (m in itemRe.findAll(text)) {
            val block = m.value
            val id = idRe?.find(block)?.groupValues?.get(1)?.trim()?.lowercase() ?: ""
            val title = cleanText(titleRe?.find(block)?.groupValues?.get(1) ?: "")
            if (title.isBlank()) continue
            var link = linkRe?.find(block)?.groupValues?.get(1)?.trim() ?: ""
            if (link.isBlank() && src.linkTemplate.isNotBlank() && id.isNotBlank())
                link = src.linkTemplate.replace("{id}", id)
            // detail 二次请求：搜索结果无直链但有 id 时，按 detailEndpoint 补链
            if (link.isBlank() && src.detailEndpoint.isNotBlank() && id.isNotBlank()) {
                try {
                    val dUrl = src.detailEndpoint.replace("{id}", id).replace("{q}", id)
                    val dText = request("GET", dUrl, null, src)
                    link = if (src.detailLinkPattern.isNotBlank())
                        Regex(src.detailLinkPattern).find(dText)?.groupValues?.get(1)?.trim() ?: ""
                    else ""
                } catch (_: Exception) { }
            }
            val meta = cleanText(metaRe?.find(block)?.groupValues?.get(1) ?: "")
            val metaText = listOf(src.name, meta).filter { it.isNotBlank() }.joinToString(" · ").take(120)
            out.add(makeItem(src, title, link, metaText))
        }
        return out
    }

    /** 去 HTML 标签 + 反转义常见实体 + 归一空白。 */
    private fun cleanText(raw: String): String = raw
        .replace(Regex("<[^>]+>"), " ")
        .replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<")
        .replace("&gt;", ">").replace("&quot;", "\"").replace("&#39;", "'")
        .replace(Regex("\\s+"), " ").trim()

    private fun makeItem(src: SourceConfig, title: String, link: String, meta: String): Item {
        // 三层去重键：优先链接 hash，无链用标题 hash
        val key = link.ifBlank { "${src.id}|$title" }
        return Item(hash = hash(key), sourceId = src.id, source = src.name,
            category = src.category, title = title, link = link, meta = meta)
    }

    /**
     * 三层去重漏斗（v0.3.1）：
     * ① URL hash 精确层 —— 同链接直接合并 score（RRF 共识增强）；
     * ② SimHash 内容指纹层 —— 64 位指纹汉明距离 ≤3 判近似（短标题 <8 字跳过，防误判）；
     * ③ 语义验证层 —— 标题去噪后 Jaccard ≥0.8 判同一资源。
     * 任一层命中都把 score 累加到先出现者，不丢分。
     */
    private fun dedupe(pool: List<Item>): List<Item> {
        val byLink = LinkedHashMap<Int, Item>()
        val fingerprints = mutableListOf<Pair<Long, Item>>()
        val out = mutableListOf<Item>()
        for (item in pool) {
            val lk = if (item.link.isBlank()) hash("${item.sourceId}|${item.title}") else item.hash
            // ① URL hash 精确层
            if (byLink.containsKey(lk)) {
                byLink[lk]!!.score += item.score
                continue
            }
            val title = normalizeTitle(item.title)
            // ② SimHash 内容指纹层（短标题跳过）
            var dup = false
            if (title.length >= 8) {
                val fp = simHash(title)
                for ((existingFp, existing) in fingerprints) {
                    if (java.lang.Long.bitCount(fp xor existingFp) <= 3) {
                        existing.score += item.score
                        dup = true
                        break
                    }
                }
                if (!dup) fingerprints.add(fp to item)
            }
            // ③ 语义验证层：Jaccard ≥0.8
            if (!dup) {
                for (existing in out) {
                    if (jaccard(title, normalizeTitle(existing.title)) >= 0.8) {
                        existing.score += item.score
                        dup = true
                        break
                    }
                }
            }
            if (dup) continue
            byLink[lk] = item
            out.add(item)
        }
        return out
    }

    /** 标题去噪：去书名号/常见话术后缀/提取码尾巴，全半角与大小写归一，用于语义层。 */
    private fun normalizeTitle(raw: String): String = raw
        .lowercase()
        .replace(Regex("[《》【】\\[\\]（）()\"'’‘:：·\\-—_.]"), " ")
        .replace(Regex("(完整版|高清版|迅雷下载|免费下载|种子|磁力链接|全集|最新|mp4|mkv|epub|pdf|txt)"), " ")
        .replace(Regex("提取码\\s*\\w+"), " ")
        .replace(Regex("\\s+"), " ").trim()

    /** 64 位 SimHash：字符 bigram 投到 64 位向量（+1/-1），majority vote 得指纹。 */
    private fun simHash(text: String): Long {
        val bits = LongArray(64)
        if (text.length < 2) return hash(text).toLong()
        for (i in 0 until text.length - 1) {
            val token = text.substring(i, i + 2)
            val t = hash(token).toLong()
            for (b in 0 until 64) {
                if ((t ushr b) and 1L == 1L) bits[b]++ else bits[b]--
            }
        }
        var fp = 0L
        for (b in 0 until 64) if (bits[b] > 0) fp = fp or (1L shl b)
        return fp
    }

    /** Jaccard：按字符 bigram 集合求交/并。 */
    private fun jaccard(a: String, b: String): Double {
        if (a.isEmpty() || b.isEmpty()) return 0.0
        if (a == b) return 1.0
        fun grams(s: String) = (0 until s.length - 1).map { s.substring(it, it + 2) }.toSet()
        val ga = grams(a); val gb = grams(b)
        val inter = ga.count { it in gb }
        val union = ga.size + gb.size - inter
        return if (union == 0) 0.0 else inter.toDouble() / union
    }

    // ── JSON 路径工具 ──────────────────────────────────────────
    private fun pathArray(root: JSONObject, path: String): JSONArray {
        if (path.isBlank()) return JSONArray()
        var cur: Any = root
        for (seg in path.split('.')) {
            when (cur) {
                is JSONObject -> cur = cur.opt(seg) ?: return JSONArray()
                else -> return JSONArray()
            }
        }
        return cur as? JSONArray ?: JSONArray()
    }

    private fun pathString(root: JSONObject, path: String): String? {
        var cur: Any = root
        val segs = path.split('.')
        for (i in segs.indices) {
            val seg = segs[i]
            val arrMatch = Regex("^(.+)\\[(\\d+)\\]$").find(seg)
            when (cur) {
                is JSONObject -> {
                    if (arrMatch != null) {
                        val base = arrMatch.groupValues[1]
                        val idx = arrMatch.groupValues[2].toInt()
                        val arr = cur.optJSONArray(base) ?: return null
                        cur = arr.opt(idx) ?: return null
                    } else {
                        cur = cur.opt(seg) ?: return null
                    }
                }
                else -> return null
            }
        }
        return when (cur) {
            is String -> cur
            is Number -> cur.toString()
            is Boolean -> cur.toString()
            else -> null
        }
    }

    private fun firstString(o: JSONObject, keys: List<String>): String {
        for (k in keys) pathString(o, k)?.takeIf { it.isNotBlank() }?.let { return it }
        return ""
    }

    private fun jsonEscape(s: String) = s.replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", "\\n")

    /** 稳定 hash（与 WordCheckEngine 同口径，防串/去重） */
    fun hash(s: String): Int {
        var h = 7
        for (c in s) h = 31 * h + c.code
        return h
    }

    // ── HTTP ───────────────────────────────────────────────────
    /** referer/accept 从源配置读，不硬编码；HTML 站必需 referer。 */
    private fun request(method: String, url: String, body: String?, src: SourceConfig?): String {
        var conn: HttpURLConnection? = null
        try {
            conn = URL(url).openConnection() as HttpURLConnection
            val c = conn!!
            c.requestMethod = method
            c.connectTimeout = 12_000
            c.readTimeout = 18_000
            c.setRequestProperty("User-Agent",
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/109.0.0.0 Safari/537.36")
            c.setRequestProperty("Accept", src?.accept?.takeIf { it.isNotBlank() }
                ?: "application/json, text/html, application/atom+xml, */*")
            when (src?.referer) {
                "self" -> c.setRequestProperty("Referer", url)
                else -> if (!src?.referer.isNullOrBlank()) c.setRequestProperty("Referer", src!!.referer)
            }
            if (body != null) {
                c.setRequestProperty("Content-Type", "application/json; charset=utf-8")
                c.doOutput = true
                c.outputStream.use { it.write(body.toByteArray(Charsets.UTF_8)) }
            }
            val code = c.responseCode
            if (code !in 200..299) throw HarvestLoadFailed("HTTP $code")
            return BufferedReader(InputStreamReader(c.inputStream, "UTF-8")).use { it.readText() }
        } catch (e: java.io.IOException) {
            throw HarvestLoadFailed("网络失败(${e.javaClass.simpleName})")
        } finally {
            conn?.disconnect()
        }
    }

    /** 复制报告（可带源健康摘要） */
    fun report(r: HarvestResult, cats: List<Category>, ctx: Context? = null): String = buildString {
        append("【源头采料报告】\n")
        append("关键词：${r.query.ifBlank { "（热榜/全类目）" }} · 类目：${r.category}\n")
        val catName = cats.firstOrNull { it.id == r.category }?.name ?: "全部"
        append("范围：$catName · 源清单 v${r.ruleVersion}\n")
        val ok = r.perSource.count { it.state == State.OK }
        val empty = r.perSource.count { it.state == State.EMPTY }
        append("源状态：命中 $ok · 无结果 $empty · 无法判定 ${r.unknownCount}\n")
        append("去重融合后 ${r.items.size} 条（RRF + URL hash/SimHash/语义 三层去重）\n")
        if (r.unknownCount > 0) append("⚠️ ${r.unknownCount} 个源无法判定，未折叠成无结果\n")
        append("\n结果：\n")
        r.items.take(40).forEachIndexed { idx, it ->
            append("${idx + 1}. [${it.source}] ${it.title.take(60)}\n")
            if (it.link.isNotBlank()) append("   ${it.link.take(120)}\n")
            if (it.meta.isNotBlank()) append("   ${it.meta}\n")
        }
        if (ctx != null) {
            append("\n源健康：\n")
            r.perSource.forEach { ps ->
                append("  ${ps.source}：${SourceHealthStore.summary(ctx, ps.sourceId)}\n")
            }
        }
        append("\n仅采元数据与链接展示，不托管不下载。")
    }
}
