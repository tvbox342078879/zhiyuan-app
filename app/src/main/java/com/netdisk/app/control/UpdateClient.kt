package com.netdisk.app.control

import android.content.Context
import android.content.Intent
import androidx.core.content.FileProvider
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
    private const val READ_MS = 30_000

    data class Info(
        val versionName: String,
        val versionCode: Int,
        val apkUrl: String,
        val apkFallback: String,
        val md5: String,
        val size: Long,
        val notes: String,
        val force: Boolean
    ) {
        /** md5 未回填时如实标注，不假装校验通过 */
        val canVerifyMd5: Boolean get() = md5.trim().matches(Regex("^[0-9a-fA-F]{32}$"))
    }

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
        Result.Ok(Info(
            versionName = d.optString("versionName", ""),
            versionCode = vc,
            apkUrl = d.optString("apkUrl", ""),
            apkFallback = d.optString("apkFallback", ""),
            md5 = d.optString("md5", ""),
            size = d.optLong("size", 0L),
            notes = d.optString("notes", ""),
            force = d.optBoolean("force", false)
        ))
    }.getOrElse { Result.Err("检查更新无法判定：${it.message ?: "网络异常"}") }

    /** IO 线程调用。主链失败切备链；进度 0..100；md5 不符丢弃文件。 */
    fun download(ctx: Context, info: Info, onProgress: (Int) -> Unit): DlResult {
        val dir = File(ctx.cacheDir, "update").apply { mkdirs() }
        val file = File(dir, "zhiyuan-${info.versionName}.apk")
        val urls = listOf(info.apkUrl, info.apkFallback)
            .filter { it.startsWith("https://") && it.isNotBlank() }
            .distinct()
        if (urls.isEmpty()) return DlResult.Err("清单未提供有效 APK 地址")
        var lastErr = ""
        for (url in urls) {
            try {
                file.delete()
                onProgress(0)
                val conn = URL(url).openConnection() as HttpURLConnection
                conn.requestMethod = "GET"
                conn.connectTimeout = CONNECT_MS
                conn.readTimeout = READ_MS
                conn.instanceFollowRedirects = true
                val code = conn.responseCode
                if (code !in 200..299) {
                    lastErr = "HTTP $code"
                    conn.disconnect()
                    continue
                }
                val total = if (info.size > 0) info.size else conn.contentLength.toLong()
                FileOutputStream(file).use { out ->
                    conn.inputStream.use { inp ->
                        val buf = ByteArray(64 * 1024)
                        var n: Int
                        var done = 0L
                        while (inp.read(buf).also { n = it } != -1) {
                            out.write(buf, 0, n)
                            done += n
                            if (total > 0) onProgress((done * 100 / total).toInt().coerceIn(0, 100))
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
                    file.delete()
                    return DlResult.Err("md5 校验失败（期望 ${info.md5}，实得 $actual），已丢弃安装包")
                }
                onProgress(100)
                return DlResult.Ok(file, actual, verified)
            } catch (e: Exception) {
                lastErr = e.message ?: "下载异常"
                file.delete()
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

    /** 拉起系统安装器；FileProvider authority 与 Manifest 一致。 */
    fun install(ctx: Context, file: File) {
        val uri = FileProvider.getUriForFile(ctx, "${ctx.packageName}.fileprovider", file)
        val intent = Intent(Intent.ACTION_VIEW).apply {
            setDataAndType(uri, "application/vnd.android.package-archive")
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }
        ctx.startActivity(intent)
    }
}
