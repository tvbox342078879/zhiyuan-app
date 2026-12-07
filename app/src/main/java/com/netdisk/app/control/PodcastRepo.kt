package com.netdisk.app.control

import android.content.Context
import org.json.JSONArray
import kotlin.random.Random

/** v0.2.53：播客命中项——字段对齐 assets/podcast_rank.json 精简库。
 *  n=名 f=feedUrl a=作者 g=中文分类 k=剧集数。 */
data class Podcast(
    val name: String,
    val feed: String,
    val author: String = "",
    val cat: String = "",
    val episodes: Int = 0,
)

/**
 * 播客控制层：读 assets 精简库（radiohub.db iTunes 快照筛真中文 3145 档，六类），
 * 提供分类/热度榜/随机/搜索。剧集直链由 Python 门面 cmd_music_podcast_episodes 拉 RSS，
 * 播客库本地只读、不联网，播放时把 enclosure 直链交 Media3（ExoPlayer 支持 m4a/mp3/m3u8）。
 */
object PodcastRepo {
    private const val ASSET = "podcast_rank.json"
    @Volatile private var cache: List<Podcast>? = null

    val CATS = listOf("音乐", "新闻", "文化", "商业", "科技", "生活")

    fun all(ctx: Context): List<Podcast> {
        cache?.let { return it }
        val loaded = synchronized(this) {
            cache ?: run {
                val txt = ctx.assets.open(ASSET).bufferedReader(Charsets.UTF_8).use { it.readText() }
                val arr = JSONArray(txt)
                val list = (0 until arr.length()).map { i ->
                    val o = arr.getJSONObject(i)
                    Podcast(
                        name = o.optString("n"),
                        feed = o.optString("f"),
                        author = o.optString("a"),
                        cat = o.optString("g"),
                        episodes = o.optInt("k", 0),
                    )
                }
                cache = list
                list
            }
        }
        return loaded
    }

    /** 六分类标签 + 档数。 */
    fun cats(): List<Pair<String, Int>> = CATS.map { c -> c to (cache?.count { it.cat == c } ?: 0) }

    /** 分类榜：cat 空=全部。 */
    fun byCat(cat: String): List<Podcast> {
        val src = cache ?: emptyList()
        return if (cat.isBlank()) src else src.filter { it.cat == cat }
    }

    /** 热度榜：按剧集数降序前 n。 */
    fun hot(n: Int = 30): List<Podcast> = (cache ?: emptyList()).take(n)

    /** 随机：洗牌取 n。 */
    fun random(n: Int = 30): List<Podcast> =
        (cache ?: emptyList()).toMutableList().apply { shuffle(Random(System.currentTimeMillis())) }.take(n)

    /** 搜播客：名称/作者包含关键词。 */
    fun search(kw: String): List<Podcast> {
        if (kw.isBlank()) return emptyList()
        val q = kw.trim().lowercase()
        return (cache ?: emptyList()).filter {
            it.name.lowercase().contains(q) || it.author.lowercase().contains(q)
        }
    }
}
