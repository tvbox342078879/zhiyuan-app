package com.netdisk.app.control

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.BufferedReader
import java.io.InputStreamReader
import java.net.HttpURLConnection
import java.net.URL

/**
 * 链接正文抓取（违禁词检测·链接模式，v0.2.7）。
 * 公众号文章：抓 id="js_content" 区块去标签；通用网页：抓 <article>/<body> 兜底。
 * 三态诚实（B-02）：抓取失败/非文章链接返回 Err，交 UI 记「无法判定」，绝不把空正文当"干净"。
 */
object LinkContentFetcher {
    class FetchFailed(message: String) : RuntimeException(message)

    data class Fetched(val title: String, val text: String)

    suspend fun fetch(url: String): Result<Fetched> = withContext(Dispatchers.IO) {
        try {
            val u = URL(url.trim())
            if (u.protocol !in listOf("http", "https")) throw FetchFailed("仅支持 http/https 链接")
            var conn: HttpURLConnection? = null
            val html = try {
                conn = u.openConnection() as HttpURLConnection
                conn.requestMethod = "GET"
                conn.connectTimeout = 12000
                conn.readTimeout = 20000
                conn.setRequestProperty("User-Agent", "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36")
                conn.setRequestProperty("Accept-Language", "zh-CN,zh;q=0.9")
                val code = conn.responseCode
                if (code !in 200..299) throw FetchFailed("HTTP $code")
                BufferedReader(InputStreamReader(conn.inputStream, "UTF-8")).use { it.readText() }
            } finally {
                conn?.disconnect()
            }
            if (html.length < 200) throw FetchFailed("页面内容过短，非文章链接")
            val title = Regex("<title[^>]*>(.*?)</title>", RegexOption.IGNORE_CASE)
                .find(html)?.groupValues?.get(1)?.let { clean(it) }?.take(80) ?: ""
            val body = extractBody(html)
            if (body.length < 20) throw FetchFailed("未识别到正文，可能需登录或非文章页")
            Result.success(Fetched(title, body))
        } catch (e: FetchFailed) {
            Result.failure(e)
        } catch (e: Exception) {
            Result.failure(FetchFailed("抓取失败(${e.javaClass.simpleName})：${e.message}"))
        }
    }

    private fun extractBody(html: String): String {
        // 微信公众号正文
        Regex("id=[\"']js_content[\"'][^>]*>([\\s\\S]*?)</div>\\s*</div>", RegexOption.IGNORE_CASE)
            .find(html)?.let { return clean(it.groupValues[1]) }
        Regex("id=[\"']js_content[\"'][^>]*>([\\s\\S]*)", RegexOption.IGNORE_CASE)
            .find(html)?.let { return clean(it.groupValues[1]) }
        // 通用 article / body
        Regex("<article[^>]*>([\\s\\S]*?)</article>", RegexOption.IGNORE_CASE)
            .find(html)?.let { return clean(it.groupValues[1]) }
        Regex("<body[^>]*>([\\s\\S]*?)</body>", RegexOption.IGNORE_CASE)
            .find(html)?.let { return clean(it.groupValues[1]) }
        return ""
    }

    private fun clean(s: String): String = s
        .replace(Regex("<script[\\s\\S]*?</script>", RegexOption.IGNORE_CASE), "")
        .replace(Regex("<style[\\s\\S]*?</style>", RegexOption.IGNORE_CASE), "")
        .replace(Regex("<[^>]+>"), "")
        .replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
        .replace(Regex("\\s+"), " ").trim()
}
