package com.netdisk.app.control

import java.security.MessageDigest

/**
 * 资源去重指纹（方案 v2 第5条）：
 * 按「网盘具体资源」而非用户自填的资料名判重。
 *
 * 取分享链接的规范入口 = 平台 + shareId + 提取码：
 * - 同一份分享（哪怕改了资料名/说明）→ 同一指纹 → 完全重复拦截。
 * - 不同分享（不同 shareId）→ 不同指纹，即使标题相同也不拦。
 * - 同一人重发同一资源也算重复（由 LedgerStore.submit 判定 owner==self）。
 *
 * 说明：更深的"文件级哈希"需抓分享页 + cookie，易受登录态/风控影响（三态不稳），
 * 故以规范分享入口为指纹真源；这是稳定、可复现、离线的具体资源标识。
 */
object ResourceFingerprint {
    data class Parsed(val platform: String, val shareId: String, val code: String)

    private val RULES = listOf(
        "quark" to Regex("pan\\.quark\\.cn/s/([A-Za-z0-9]+)"),
        "uc" to Regex("drive\\.uc\\.cn/s/([A-Za-z0-9]+)"),
        "baidu" to Regex("pan\\.baidu\\.com/s/([A-Za-z0-9_-]+)"),
        "xunlei" to Regex("pan\\.xunlei\\.com/s/([A-Za-z0-9]+)"),
    )

    fun parse(url: String): Parsed? {
        for ((plat, re) in RULES) {
            val m = re.find(url) ?: continue
            val code = Regex("[?&]pwd=([A-Za-z0-9]{4})").find(url)?.groupValues?.get(1) ?: ""
            return Parsed(plat, m.groupValues[1], code)
        }
        return null
    }

    /** 生成指纹；无法识别的链接返回空串（不参与去重，走普通发布） */
    fun of(url: String): String {
        val p = parse(url) ?: return ""
        val raw = "${p.platform}|${p.shareId}|${p.code}"
        return MessageDigest.getInstance("SHA-256").digest(raw.toByteArray())
            .joinToString("") { "%02x".format(it) }.take(20)
    }

    /** 给用户的可读描述 */
    fun describe(url: String): String = parse(url)?.let { "${it.platform}/${it.shareId}" } ?: "未知链接"
}
