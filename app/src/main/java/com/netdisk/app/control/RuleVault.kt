package com.netdisk.app.control

import android.content.Context
import java.security.MessageDigest

/**
 * 规则只读：测活判据/引流词表编译进 assets/rules，运行时只读不写。
 * 用户配置与规则物理分离（SharedPreferences 只放开关/主题）。
 * 启动时校验 apk 签名指纹，被人改规则重签名则拒绝启动。
 */
class RuleVault(private val ctx: Context) {
    /** 读只读规则（从 assets） */
    fun read(name: String): String =
        ctx.assets.open("rules/$name").bufferedReader().use { it.readText() }

    /** 校验 apk 签名指纹：返回 true 才放行 */
    fun verifySignature(expectedSha256: String): Boolean {
        val actual = runCatching {
            @Suppress("DEPRECATION")
            val info = ctx.packageManager.getPackageInfo(ctx.packageName, 0)
            val cert = info.signatures?.firstOrNull()?.toByteArray()
            cert?.let { sha256(it) }
        }.getOrNull()
        return actual == expectedSha256
    }

    private fun sha256(bytes: ByteArray): String =
        MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it) }
}
