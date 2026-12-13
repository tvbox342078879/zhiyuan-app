package com.netdisk.app.control

import android.content.Context
import android.content.Intent
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.io.FileOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest

/**
 * 自动更新客户端（新线第 4 期）。
 *
 * 三条纪律：
 * 1. 查询走云函数 action=version（git 清单代理），避开 raw.githubusercontent 国内不稳；
 * 2. 下载主链失败自动切备链，同一个 HttpURLConnection，用户无感；
 * 3. 三态诚实——查询失败返回 Err("无法判定")，绝不折叠成"已是最新"（B-02）。
 *    md5 占位（"待出包回填"）时跳过校验但如实标注，不假装校验通过。
 */
object UpdateClient {
    private const val ENDPOINT = "https://1540733190-ft53p2ehtn.ap-guangzhou.tencentscf.com/"
    private const val CONNECT_MS = 15_000
    // 慢链分级：连接 15s 快速失败；读 60s 容忍 15KB/s 原生链单次 64KB 块（~4s）与抖动。
    private const val READ_MS = 60_000

    data class PanLink(val name: String, val url: String, val code: String)

    data class Info(
        val versionName: String,
        val versionCode: Int,
        val apkUrl: String,
        val apkFallback: String,
        val md5: String,
        val size: Long,
        val notes: String,
        val force: Boolean,
        val updateEnabled: Boolean,
        val autoDownload: Boolean,
        val panLinks: List<PanLink>
    ) {
        /** md5 未回填时如实标注，不假装校验通过 */
        val canVerifyMd5: Boolean get() = md5.trim().matches(Regex("^[0-9a-fA-F]{32}$"))
    }

    /** 作者切策略开关：force / autoDownload / updateEnabled 写回云端 update.json（作者 hash 自证）。 */
    sealed class PolicyResult {
        data class Ok(val info: Info) : PolicyResult()
        data class Err(val msg: String) : PolicyResult()
    }

    private fun parseLinks(arr: JSONArray?): List<PanLink> {
        if (arr == null) return emptyList()
        return (0 until arr.length()).mapNotNull { i ->
            val o = arr.optJSONObject(i) ?: return@mapNotNull null
            val name = o.optString("name", "")
            val url = o.optString("url", "")
            if (name.isBlank() || !url.startsWith("https://")) null
            else PanLink(name, url, o.optString("code", ""))
        }
    }

    private fun infoOf(d: JSONObject): Info = Info(
        versionName = d.optString("versionName", ""),
        versionCode = d.optInt("versionCode", -1),
        apkUrl = d.optString("apkUrl", ""),
        apkFallback = d.optString("apkFallback", ""),
        md5 = d.optString("md5", ""),
        size = d.optLong("size", 0L),
        notes = d.optString("notes", ""),
        force = d.optBoolean("force", false),
        updateEnabled = d.optBoolean("updateEnabled", true),
        autoDownload = d.optBoolean("autoDownload", false),
        panLinks = parseLinks(d.optJSONArray("panLinks"))
    )

    sealed class Result {
        data class Ok(val info: Info) : Result()
        data class Err(val msg: String) : Result()
    }

    sealed class DlResult {
        data class Ok(val file: File, val md5: String, val verified: Boolean) : DlResult()
        data class Err(val msg: String) : DlResult()
    }

    /** IO 线程调用。失败一律 Err，不误报"无新版"。 */
    fun check(): Result = runCatching {
        val conn = URL("$ENDPOINT?action=version").openConnection() as HttpURLConnection
        conn.requestMethod = "GET"
        conn.connectTimeout = CONNECT_MS
        conn.readTimeout = CONNECT_MS
        val code = conn.responseCode
        val text = (if (code in 200..299) conn.inputStream else conn.errorStream)
            .bufferedReader().use { it.readText() }
        conn.disconnect()
        if (code !in 200..299) return@runCatching Result.Err("检查更新无法判定：云端 HTTP $code")
        val root = JSONObject(text)
        val cloudCode = root.optInt("code", -1)
        if (cloudCode != 200) return@runCatching Result.Err("检查更新无法判定：${root.optString("msg", "云端异常")}")
        val d = root.optJSONObject("data") ?: return@runCatching Result.Err("检查更新无法判定：云端返回缺少 data")
        val vc = d.optInt("versionCode", -1)
        if (vc <= 0) return@runCatching Result.Err("检查更新无法判定：版本号无效")
        Result.Ok(infoOf(d))
    }.getOrElse { Result.Err("检查更新无法判定：${it.message ?: "网络异常"}") }

    /** 作者改策略：action=setpolicy，POST body 传 account/hash + 三项开关，服务端 require_author 校验。 */
    fun setPolicy(ctx: Context, force: Boolean, autoDownload: Boolean, updateEnabled: Boolean): PolicyResult =
        runCatching {
            val account = com.netdisk.app.control.AccountStore.account(ctx)
            val hash = com.netdisk.app.control.AccountStore.hash(ctx)
            if (account.isBlank() || hash.isBlank())
                return@runCatching PolicyResult.Err("请先登录作者账号")
            val body = JSONObject().apply {
                put("account", account); put("hash", hash)
                put("force", force); put("autoDownload", autoDownload); put("updateEnabled", updateEnabled)
            }
            val conn = URL("$ENDPOINT?action=setpolicy").openConnection() as HttpURLConnection
            conn.requestMethod = "POST"
            conn.doOutput = true
            conn.setRequestProperty("Content-Type", "application/json; charset=utf-8")
            conn.connectTimeout = CONNECT_MS
            conn.readTimeout = CONNECT_MS
            conn.outputStream.use { it.write(body.toString().toByteArray(Charsets.UTF_8)) }
            val code = conn.responseCode
            val text = (if (code in 200..299) conn.inputStream else (conn.errorStream ?: conn.inputStream))
                .bufferedReader().use { it.readText() }
            conn.disconnect()
            if (code !in 200..299) return@runCatching PolicyResult.Err("策略写入失败：HTTP $code")
            val root = JSONObject(text)
            if (root.optInt("code", -1) != 200)
                return@runCatching PolicyResult.Err(root.optString("msg", "策略写入失败"))
            val d = root.optJSONObject("data") ?: return@runCatching PolicyResult.Err("云端返回缺少 data")
            PolicyResult.Ok(infoOf(d))
        }.getOrElse { PolicyResult.Err("策略写入无法判定：${it.message ?: "网络异常"}") }

    /**
     * IO 线程调用。主链失败切备链；断点续传（Range）；进度按字节+速度回调（400ms 节流，
     * 避免 Compose 每 64KB 重组一次）；md5 不符丢弃整包。
     * 注意：主备异源时断点字节对两源一致（同一 APK），故失败不删已下部分，下一条链接着续；
     * 仅当 md5 校验失败才删（内容源本身坏了，换链重下也无意义）。
     */
    fun download(ctx: Context, info: Info, onProgress: (done: Long, total: Long, speed: Long) -> Unit): DlResult {
        val dir = File(ctx.cacheDir, "update").apply { mkdirs() }
        val file = File(dir, "zhiyuan-${info.versionName}.apk")
        val urls = listOf(info.apkUrl, info.apkFallback)
            .filter { it.startsWith("https://") && it.isNotBlank() }
            .distinct()
        if (urls.isEmpty()) return DlResult.Err("清单未提供有效 APK 地址")
        val declared = info.size
        var lastErr = ""
        for (url in urls) {
            try {
                val existing = if (file.exists()) file.length() else 0L
                // 只在「声明大小有效 且 已下部分不足」时续传；否则整包重来
                var resume = declared > 0 && existing in 1 until declared
                val conn = URL(url).openConnection() as HttpURLConnection
                conn.requestMethod = "GET"
                conn.connectTimeout = CONNECT_MS
                conn.readTimeout = READ_MS
                conn.instanceFollowRedirects = true
                if (resume) conn.setRequestProperty("Range", "bytes=$existing-")
                val code = conn.responseCode
                if (code !in 200..299) {
                    lastErr = "HTTP $code"
                    conn.disconnect()
                    continue
                }
                // 服务端不认 Range（返回 200）→ 从头写，已下部分作废
                if (resume && code != 206) {
                    resume = false
                    file.delete()
                }
                // 206 但起始位置不符 → 也从头写
                if (resume) {
                    val cr = conn.getHeaderField("Content-Range") ?: ""
                    if (!cr.contains("bytes=$existing-")) {
                        resume = false
                        file.delete()
                    }
                }
                val total = if (declared > 0) declared else
                    (conn.contentLength.toLong() + if (resume) existing else 0L)
                var done = if (resume) existing else 0L
                var sampleDone = done
                var sampleAt = System.currentTimeMillis()
                var lastCbAt = 0L
                onProgress(done, total, 0L)
                FileOutputStream(file, resume).use { out ->
                    conn.inputStream.use { inp ->
                        val buf = ByteArray(64 * 1024)
                        var n: Int
                        while (inp.read(buf).also { n = it } != -1) {
                            out.write(buf, 0, n)
                            done += n
                            val now = System.currentTimeMillis()
                            if (now - lastCbAt >= 400 || (total > 0 && done >= total)) {
                                val dt = (now - sampleAt).coerceAtLeast(1)
                                onProgress(done, total, (done - sampleDone) * 1000 / dt)
                                sampleDone = done
                                sampleAt = now
                                lastCbAt = now
                            }
                        }
                    }
                }
                conn.disconnect()
                if (!file.exists() || file.length() <= 0) {
                    lastErr = "下载文件为空"
                    continue
                }
                val actual = md5Of(file)
                val verified = info.canVerifyMd5
                if (verified && !actual.equals(info.md5.trim(), ignoreCase = true)) {
                    file.delete()  // 内容源坏了，整包丢弃（主备都重来）
                    lastErr = "md5 校验失败（期望 ${info.md5}，实得 $actual）"
                    continue
                }
                onProgress(done, total, 0L)
                return DlResult.Ok(file, actual, verified)
            } catch (e: Exception) {
                lastErr = e.message ?: "下载异常"
                // 保留已下部分供下一条链续传；整包损坏由 md5 闸兜底
            }
        }
        return DlResult.Err("主链与备链均失败：$lastErr")
    }

    private fun md5Of(f: File): String {
        val md = MessageDigest.getInstance("MD5")
        f.inputStream().use { inp ->
            val buf = ByteArray(64 * 1024)
            var n: Int
            while (inp.read(buf).also { n = it } != -1) md.update(buf, 0, n)
        }
        return md.digest().joinToString("") { "%02x".format(it) }
    }

    /**
     * 审计整改(诱导安装)：不再由 App 自己拉起系统安装器(需安装权限)。
     * 改为 ACTION_VIEW 打开浏览器，由浏览器完成下载与安装，应用不发起安装动作。
     * apkUrl 取自云端 update.json；为空时返回 false 由调用方提示，不静默失败。
     */
    fun openInBrowser(ctx: Context, url: String): Boolean {
        if (url.isBlank()) return false
        return try {
            val intent = Intent(Intent.ACTION_VIEW, android.net.Uri.parse(url)).apply {
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }
            ctx.startActivity(intent)
            true
        } catch (e: Exception) {
            false
        }
    }
}
