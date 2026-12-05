package com.netdisk.app.control

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject

/**
 * 源头采料·选类目（教育资源三步筛选）。
 *
 * 真源：assets/rules/harvest/edu_catalog.json —— 教材站公开快照（2026-12-04，2865 条去重）。
 * 全本地过滤，不联网、不带 sharecode；链接可能失效，展示时明确标注"静态快照需测活"，
 * 复制后走云盘净化测活，不把"在清单里"当"还能用"（B-02 诚实）。
 */
object EduCatalog {
    data class Book(val name: String, val link: String, val subject: String, val grade: String, val version: String)

    /** 图2三步标准序列：教学顺序；复习/高中用本地快照实际口径命名，保证每个选项都能筛出结果。 */
    private val GRADE_ORDER = listOf(
        "幼小衔接","一年级上册","二年级上册","三年级上册","四年级上册","五年级上册","六年级上册",
        "七年级上册","八年级上册","九年级上册","一年级下册","二年级下册","三年级下册","四年级下册",
        "五年级下册","六年级下册","七年级下册","八年级下册","九年级下册",
        "小升初","中考","会考","高一","高二","高三","高中通用")
    private val SUBJECT_ORDER = listOf("语文","数学","英语","物理","化学","生物","政治","历史","地理","科学")
    private val VERSION_ORDER = listOf("人教版","北师大版","教科版","沪科版","沪粤版","苏科版","鲁科版")

    private var cache: List<Book>? = null

    fun load(ctx: Context): List<Book> {
        cache?.let { return it }
        val out = mutableListOf<Book>()
        try {
            val text = ctx.assets.open("rules/harvest/edu_catalog.json").bufferedReader().use { it.readText() }
            val arr = JSONObject(text).optJSONArray("items") ?: JSONArray()
            for (i in 0 until arr.length()) {
                val o = arr.optJSONObject(i) ?: continue
                out.add(Book(
                    name = o.optString("n"), link = o.optString("l"), subject = o.optString("s"),
                    grade = o.optString("g"), version = o.optString("v"),
                ))
            }
        } catch (_: Exception) { }
        cache = out
        return out
    }

    /** 维度值：kind = subject / grade / version。标准教学顺序在前，其余按频次降序补齐，全量返回不截断。 */
    fun options(ctx: Context, kind: String): List<String> {
        val field = when (kind) {
            "subject" -> { b: Book -> b.subject }
            "grade" -> { b: Book -> b.grade }
            "version" -> { b: Book -> b.version }
            else -> return emptyList()
        }
        val order = when (kind) {
            "grade" -> GRADE_ORDER
            "subject" -> SUBJECT_ORDER
            "version" -> VERSION_ORDER
            else -> return emptyList()
        }
        val freq = load(ctx).asSequence().map(field)
            .filter { it.isNotBlank() && it != "全科" && !it.contains(",") }
            .groupingBy { it }.eachCount()
        val head = order.filter { it in freq }
        val tail = freq.keys.filter { it !in order }.sortedByDescending { freq[it] }
        return head + tail
    }

    /**
     * 三步筛选 + 关键词：年级/学科/版本任一为空表示不限；kw 对名称做包含匹配。
     * 学科支持逗号串（一条资源覆盖多科），命中任一即算。
     */
    fun filter(ctx: Context, grade: String, subject: String, version: String, kw: String): List<Book> {
        val q = kw.trim()
        return load(ctx).asSequence().filter { b ->
            (grade.isBlank() || b.grade.contains(grade)) &&
            (subject.isBlank() || b.subject.split(",").any { it.trim() == subject }) &&
            (version.isBlank() || b.version.contains(version)) &&
            (q.isBlank() || b.name.contains(q, ignoreCase = true))
        }.take(300).toList()
    }
}
