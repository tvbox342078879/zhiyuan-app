package com.netdisk.app.control

import android.content.Context
import org.json.JSONArray
import java.net.HttpURLConnection
import java.net.URL
import kotlin.random.Random

/** v0.2.51：电台命中项——字段对齐 assets/radio_rank.json 精简库。
 *  n=名 u=流地址 c=codec h=hls(0/1) v=votes热度 t=分类。 */
data class RadioStation(
    val name: String,
    val url: String,
    val codec: String = "MP3",
    val hls: Boolean = false,
    val votes: Int = 0,
    val cat: String = "",
)

/**
 * 电台控制层：读 assets 精简库（radiohub.db 中国区 5 类快照，剔除其他/未分类），
 * 提供分类/热度榜/随机活台/搜索/验活。电台流是直链（m3u8 或 mp3），不经取链引擎，
 * 播放时直接构造 PlayItem 交 Media3（ExoPlayer 已含 HLS 依赖）。
 */
object RadioRepo {
    private const val ASSET = "radio_rank.json"
    @Volatile private var cache: List<RadioStation>? = null

    val CATS = listOf("音乐", "新闻", "文艺", "交通", "财经")

    /** 全库（按 votes 降序，热度榜可直接取前 N）。 */
    fun all(ctx: Context): List<RadioStation> {
        cache?.let { return it }
        val loaded = synchronized(this) {
            cache ?: run {
                val txt = ctx.assets.open(ASSET).bufferedReader(Charsets.UTF_8).use { it.readText() }
                val arr = JSONArray(txt)
                val list = (0 until arr.length()).map { i ->
                    val o = arr.getJSONObject(i)
                    RadioStation(
                        name = o.optString("n"),
                        url = o.optString("u"),
                        codec = o.optString("c", "MP3"),
                        hls = o.optInt("h", 0) == 1,
                        votes = o.optInt("v", 0),
                        cat = o.optString("t"),
                    )
                }
                cache = list
                list
            }
        }
        return loaded
    }

    /** 五分类标签 + 台数（分类▾ 面板展示）。 */
    fun cats(): List<Pair<String, Int>> = CATS.map { c ->
        c to (cache?.count { it.cat == c } ?: 0)
    }

    /** 分类榜：按分类过滤（cat 空=全部）。 */
    fun byCat(cat: String): List<RadioStation> {
        val src = cache ?: emptyList()
        return if (cat.isBlank()) src else src.filter { it.cat == cat }
    }

    /** 热度榜：全库 votes 降序前 n。 */
    fun hot(n: Int = 30): List<RadioStation> = (cache ?: emptyList()).take(n)

    /** 随机活台：洗牌取 n（快照已验活，端侧验活兜底在播放失败时剔除）。 */
    fun randomAlive(n: Int = 30): List<RadioStation> =
        (cache ?: emptyList()).toMutableList().apply { shuffle(Random(System.currentTimeMillis())) }.take(n)

    /** 搜台：名称/分类包含关键词。 */
    fun search(kw: String): List<RadioStation> {
        if (kw.isBlank()) return emptyList()
        val q = kw.trim().lowercase()
        return (cache ?: emptyList()).filter { it.name.lowercase().contains(q) || it.cat.lowercase().contains(q) }
    }

    /** 端侧验活：HLS(m3u8) 直接放行（ExoPlayer 支持）；音频流用 Range 探测响应码。
     *  真阳性=2xx，真阴性=4xx/5xx，无法判定=异常（调用方按无法判定静默跳过，不伪造成功）。 */
    fun verify(s: RadioStation): Triple<Boolean, String, String> {
        if (s.hls || s.url.contains(".m3u8", true)) return Triple(true, s.url, "HLS")
        var conn: HttpURLConnection? = null
        return try {
            conn = URL(s.url).openConnection() as HttpURLConnection
            conn.requestMethod = "GET"
            conn.setRequestProperty("Range", "bytes=0-1023")
            conn.setRequestProperty("User-Agent", "Mozilla/5.0")
            conn.connectTimeout = 8000
            conn.readTimeout = 8000
            val code = conn.responseCode
            if (code in 200..299) Triple(true, s.url, "HTTP $code")
            else Triple(false, "", "HTTP $code")
        } catch (e: Exception) {
            Triple(false, "", "无法判定：${e.message?.take(40) ?: "异常"}")
        } finally {
            conn?.disconnect()
        }
    }
}
