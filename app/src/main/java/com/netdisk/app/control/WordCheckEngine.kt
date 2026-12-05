package com.netdisk.app.control

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException

/**
 * 违禁词检测引擎（离线底座 + 公开仓词库更新，v0.2.7）。
 * 真源：GitHub 公开仓 zhiyuan-wordcheck-rules/rules；APK 内 assets/rules/wordcheck 为底座副本。
 * 词库真读真用：从 assets 读 L1–L4 + 变体 + 平台权重 + meta，逐层匹配，输出命中/上下文/改写建议。
 * 三态诚实（B-02）：读库异常抛 WordCheckLoadFailed，交调用方记「无法判定」，绝不折叠成"干净"。
 * 防串：结果绑定「输入 hash + 词库版本」，任一变更旧结论失效。
 */
object WordCheckEngine {

    class WordCheckLoadFailed(reason: String) : RuntimeException(reason)

    /** 一条命中：词 / 类别 / 建议 / 命中变体原文 / 上下文 */
    data class Hit(val word: String, val layer: String, val suggest: String, val matched: String, val context: String)

    /** 检测结果：三态 verdict + 命中明细 + 版本 + 词数 */
    data class Result(
        val verdict: Verdict,
        val hits: List<Hit>,
        val wordCount: Int,
        val ruleVersion: Int,
        val isFallback: Boolean,   // true=离线底座（未取到最新），false=已用最新仓词库
    )

    enum class Verdict { HIT, CLEAN, UNKNOWN }

    private const val ASSET_DIR = "rules/wordcheck/"
    private val LAYERS = listOf(
        "l1_absolute.json" to "极限词",
        "l2_effect.json" to "功效承诺",
        "l3_diversion.json" to "站外导流",
        "l4_induce.json" to "诱导互动",
    )

    data class RuleSet(
        val version: Int,
        val entries: List<Triple<String, String, String>>,  // word, layer标签, suggest
        val variants: List<List<String>>,
        val platformW: Map<String, Map<String, Double>>,
    )

    /** 读 assets 底座词库（reader 固定走 assets） */
    fun loadAssets(ctx: Context): RuleSet = load { name -> readAsset(ctx, name) }

    /** 泛化载入：reader 决定每个词库文件从哪来（assets 底座 / SP 远端缓存）。
     *  任一文件缺失/损坏抛 WordCheckLoadFailed，交调用方记「无法判定」。 */
    fun load(reader: (String) -> String): RuleSet = try {
        val meta = JSONObject(reader("meta.json"))
        val entries = mutableListOf<Triple<String, String, String>>()
        for ((file, label) in LAYERS) {
            val arr = JSONObject(reader(file)).optJSONArray("entries") ?: JSONArray()
            for (i in 0 until arr.length()) {
                val o = arr.optJSONObject(i) ?: continue
                entries.add(Triple(o.optString("w"), label, o.optString("s")))
            }
        }
        val variants = mutableListOf<List<String>>()
        val vArr = JSONObject(reader("variants.json")).optJSONArray("groups") ?: JSONArray()
        for (i in 0 until vArr.length()) {
            val g = vArr.optJSONArray(i) ?: continue
            val grp = (0 until g.length()).map { g.optString(it) }
            if (grp.size >= 2) variants.add(grp)
        }
        val pw = mutableMapOf<String, Map<String, Double>>()
        val pObj = JSONObject(reader("platform.json")).optJSONObject("platforms") ?: JSONObject()
        for (k in pObj.keys()) {
            val w = pObj.getJSONObject(k)
            pw[k] = mapOf("l1" to w.optDouble("l1", 1.0), "l2" to w.optDouble("l2", 1.0),
                "l3" to w.optDouble("l3", 1.0), "l4" to w.optDouble("l4", 1.0))
        }
        if (entries.isEmpty()) throw WordCheckLoadFailed("词库为空")
        RuleSet(meta.optInt("version", 0), entries, variants, pw)
    } catch (e: WordCheckLoadFailed) {
        throw e
    } catch (e: Exception) {
        throw WordCheckLoadFailed("读词库失败：${e.message}")
    }

    private fun readAsset(ctx: Context, name: String): String = try {
        ctx.assets.open(ASSET_DIR + name).bufferedReader().use { it.readText() }
    } catch (e: IOException) {
        throw WordCheckLoadFailed("缺词库文件 $name：${e.message}")
    }

    /** 从远端 meta.json 文本解析版本号（供客户端决定是否拉最新） */
    fun parseRemoteVersion(metaText: String): Int = try {
        JSONObject(metaText).optInt("version", 0)
    } catch (e: Exception) {
        throw WordCheckLoadFailed("远端 meta 解析失败：${e.message}")
    }

    /** 检测：分层配对 + 变体还原 + 上下文；命中阈值按平台权重收紧 */
    fun check(text: String, platform: String, rules: RuleSet, isFallback: Boolean): Result = try {
        val clean = stripMarkdown(text)
        val weights = rules.platformW[platform] ?: emptyMap()
        val hits = mutableListOf<Hit>()

        // 对每个词族：原词 + 变体原文都尝试匹配，命中记「变体原文」
        for ((word, layer, suggest) in rules.entries) {
            val family = rules.variants.firstOrNull { word in it } ?: listOf(word)
            var matched: String? = null
            for (v in family) {
                if (v.isNotBlank() && clean.contains(v, ignoreCase = false)) { matched = v; break }
            }
            if (matched == null) continue
            // 平台权重 1.0 标准；权重 <1 降权（当前词库均 >=1，保留扩展位）
            val w = weights[layerKey(layer)] ?: 1.0
            if (w < 1.0 && hits.size > 30) continue
            hits.add(Hit(word, layer, suggest, matched!!, contextOf(clean, matched!!)))
        }

        val verdict = if (hits.isNotEmpty()) Verdict.HIT else Verdict.CLEAN
        Result(verdict, hits.distinctBy { it.word }, rules.entries.size, rules.version, isFallback)
    } catch (e: Exception) {
        Result(Verdict.UNKNOWN, emptyList(), 0, rules.version, isFallback)
    }

    private fun layerKey(label: String) = when (label) {
        "极限词" -> "l1"; "功效承诺" -> "l2"; "站外导流" -> "l3"; "诱导互动" -> "l4"; else -> "l1"
    }

    /** 去 Markdown 基础符号，不改变正文字符位置语义（只删标记符） */
    fun stripMarkdown(s: String) = s
        .replace(Regex("(?m)^\\s{0,3}#{1,6}\\s?"), "")
        .replace(Regex("\\*\\*|__|`"), "")
        .replace(Regex("(?m)^\\s*[-+>]\\s+"), "")
        .replace(Regex("\\[([^\\]]+)\\]\\([^)]*\\)"), "$1")

    private fun contextOf(text: String, hit: String): String {
        val i = text.indexOf(hit)
        if (i < 0) return ""
        val a = (i - 12).coerceAtLeast(0)
        val b = (i + hit.length + 12).coerceAtMost(text.length)
        return (if (a > 0) "…" else "") + text.substring(a, b) + (if (b < text.length) "…" else "")
    }

    /** 稳定 hash（防串用）：不需要密码学强度，只要同文本同值 */
    fun hash(s: String): Int {
        var h = 7
        for (c in s) h = 31 * h + c.code
        return h
    }

    /** 生成可复制报告 */
    fun report(text: String, r: Result, platform: String): String = buildString {
        append("【违禁词检测报告】\n")
        append("平台：$platform\n")
        append("范围：公开词库合并，非官方全量\n")
        append("词库：v${r.ruleVersion} · ${r.wordCount} 词${if (r.isFallback) "（离线底座，未取到最新）" else "（已取最新版本）"}\n")
        append("结论：${when (r.verdict) { Verdict.HIT -> "命中 ${r.hits.size} 处，建议修改"; Verdict.CLEAN -> "范围内未命中"; Verdict.UNKNOWN -> "无法判定" }}\n")
        if (r.hits.isNotEmpty()) {
            append("\n命中明细：\n")
            r.hits.forEachIndexed { idx, h ->
                append("${idx + 1}. [${h.layer}] ${h.word}" + (if (h.matched != h.word) "（原文：${h.matched}）" else "") + "\n")
                append("   建议：${h.suggest}\n")
                if (h.context.isNotBlank()) append("   上下文：${h.context}\n")
            }
        }
        append("\n原文（去符号后）：\n${stripMarkdown(text).take(400)}")
    }
}
