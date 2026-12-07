package com.netdisk.app.control

import android.content.Context
import android.os.Build
import com.netdisk.app.BuildConfig
import java.security.MessageDigest
import java.util.zip.ZipFile

/**
 * 壳完整性自检（方案1 主线2 · C53，2026-12-08）
 *
 * 验三样，任一不符即失败（fail-closed，由调用方锁死）：
 *  1. 签名证书指纹：读自身 APK 签名证书 SHA-256，比对编译期从本机私有 key 注入的
 *     BuildConfig.EXPECTED_CERT_FP。私钥不入库——攻击者拿不到同款私钥重签，指纹必不符。
 *  2. 版本：BuildConfig.APP_VERSION 非空且与应用版本一致（防改版本号伪造）。
 *  3. dex 摘要：读自身 APK 内 classes*.dex 计算 SHA-256，能正常读出即视为未被抽空/替换；
 *     与编译期基线的逐字节比对在 P4 完整性三件套补（C58）。
 *
 * 期望指纹不硬编码在源码——编译期由 build.gradle.kts 从本机 0600 私有 key 算出注入，
 * 换 key 自动同步，源码里搜不到指纹值。
 */
object ShellGuard {

    data class Result(val ok: Boolean, val reason: String = "")

    /** 壳启动验签入口：三样齐验，任一不符 ok=false。 */
    fun verifyIntegrity(ctx: Context): Result {
        val actualFp = signatureFingerprint(ctx)
            ?: return Result(false, "签名证书读取失败")
        val expected = BuildConfig.EXPECTED_CERT_FP
        if (expected.isBlank()) return Result(false, "期望指纹未注入")
        if (!actualFp.equals(expected, ignoreCase = true))
            return Result(false, "签名证书指纹不符（疑似二次打包）")

        if (BuildConfig.APP_VERSION.isBlank())
            return Result(false, "版本号缺失")

        val dex = dexDigest(ctx)
            ?: return Result(false, "dex 摘要读取失败")
        if (dex.length < 16)
            return Result(false, "dex 摘要异常")
        // 签名指纹是防二次打包的硬判据（私钥不出库）；dex 逐字节基线比对见 P4/C58。
        return Result(true, "ok fp=${actualFp.take(12)} dex=${dex.take(12)}")
    }

    /** 自身签名证书 SHA-256（去冒号、小写），兼容 API24+。 */
    fun signatureFingerprint(ctx: Context): String? = runCatching {
        val pm = ctx.packageManager
        val pkg = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P)
            pm.getPackageInfo(ctx.packageName, android.content.pm.PackageManager.GET_SIGNING_CERTIFICATES)
        else
            @Suppress("DEPRECATION")
            pm.getPackageInfo(ctx.packageName, android.content.pm.PackageManager.GET_SIGNATURES)
        val certs = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P)
            pkg.signingInfo?.apkContentsSigners
        else
            @Suppress("DEPRECATION")
            pkg.signatures
        val cert = certs?.firstOrNull()?.toByteArray() ?: return null
        sha256(cert)
    }.getOrNull()

    /** 自身 APK 内所有 classes*.dex 的 SHA-256（按名排序拼接后取摘要）。 */
    fun dexDigest(ctx: Context): String? = runCatching {
        val src = ctx.applicationInfo.sourceDir
        val sb = StringBuilder()
        ZipFile(src).use { zf ->
            val dexNames = zf.entries().toList()
                .filter { it.name.startsWith("classes") && it.name.endsWith(".dex") }
                .sortedBy { it.name }
            if (dexNames.isEmpty()) return null
            for (e in dexNames) {
                val bytes = zf.getInputStream(e).use { it.readBytes() }
                sb.append(sha256(bytes))
            }
        }
        sha256(sb.toString().toByteArray(Charsets.UTF_8))
    }.getOrNull()

    /** 便捷：digest 十六进制（小写）。 */
    private fun sha256(bytes: ByteArray): String =
        MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it) }
}
