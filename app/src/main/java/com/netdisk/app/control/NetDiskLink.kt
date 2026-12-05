package com.netdisk.app.control

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.widget.Toast

/**
 * 链接统一打开入口（新增网盘只加一行 HOST_PKG，卡片代码不动）。
 * 网盘链接：按 host 命中已装网盘 App → setPackage 直连指定分享页，
 * 跳过浏览器里「当前网站请求打开 XX 网盘」的确认框；
 * 未装 / 不可达 → 回退系统浏览器（行为与旧版一致，不劣化）。
 */
object NetDiskLink {
    data class Result(val openedByApp: Boolean, val label: String)

    // host 片段(小写) → (包名, 显示名)。统一入口，新增网盘只加一行。
    private val HOST_PKG: List<Pair<String, Pair<String, String>>> = listOf(
        "pan.baidu.com" to ("com.baidu.netdisk" to "百度网盘"),
        "yun.baidu.com" to ("com.baidu.netdisk" to "百度网盘"),
        "pan.quark.cn" to ("com.quarkcloud.quark" to "夸克网盘"),
        "quark.cn" to ("com.quarkcloud.quark" to "夸克网盘"),
        "drive.uc.cn" to ("com.uc.browser" to "UC 网盘"),
        "alipan.com" to ("com.aliyun.pan" to "阿里云盘"),
        "aliyundrive.com" to ("com.aliyun.pan" to "阿里云盘"),
        "123pan.com" to ("com.123pan" to "123 云盘"),
        "123684.com" to ("com.123pan" to "123 云盘"),
        "cloud.189.cn" to ("com.chinatelecom.cloud" to "天翼云盘"),
        "115.com" to ("com.115.netdisk" to "115 网盘"),
        "pan.xunlei.com" to ("com.xunlei.downloadprovider" to "迅雷"),
        "yun.139.com" to ("com.chinamobile.cloud" to "移动云盘")
    )

    private val URL_RE = Regex("https?://[^\\s，,；;]+")

    /** 打开文本里的首个 http(s) 链接；返回 null 表示链接无效或没有任何可打开目标。 */
    fun open(ctx: Context, text: String): Result? {
        val url = URL_RE.find(text)?.value ?: return null
        val uri = runCatching { Uri.parse(url) }.getOrNull() ?: return null
        val host = (uri.host ?: "").lowercase()

        // 1) 网盘 App 直连：setPackage 指定目标，省掉浏览器的 deep link 确认框。
        val hit = HOST_PKG.firstOrNull { (h, _) -> host == h || host.endsWith(".$h") }
        if (hit != null) {
            val (pkg, label) = hit.second
            val appIntent = Intent(Intent.ACTION_VIEW, uri).setPackage(pkg)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            try {
                if (appIntent.resolveActivity(ctx.packageManager) != null) {
                    ctx.startActivity(appIntent)
                    return Result(true, label)
                }
            } catch (_: Exception) { /* 落到浏览器兜底 */ }
        }

        // 2) 浏览器兜底：网站/书签/未装网盘 App 的链接走这里。
        val web = Intent(Intent.ACTION_VIEW, uri).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        return try {
            if (web.resolveActivity(ctx.packageManager) != null) {
                ctx.startActivity(web)
                Result(false, "浏览器")
            } else {
                Toast.makeText(ctx, "未找到浏览器或网盘 App", Toast.LENGTH_SHORT).show()
                null
            }
        } catch (_: Exception) {
            Toast.makeText(ctx, "打开失败", Toast.LENGTH_SHORT).show()
            null
        }
    }
}
