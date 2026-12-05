package com.netdisk.app.control

import android.content.Context
import android.content.SharedPreferences
import android.provider.Settings
import com.netdisk.app.core.Role

/** 本机偏好：下载线程档位。青铜锁16(仅8/16)，黄金上限32，体验/钻石/星耀上限64。 */
object Prefs {
    private const val NAME = "netdisk_prefs"
    private const val KEY_CHUNKS = "chunks"
    const val DEFAULT_CHUNKS = 32              // 默认档：黄金锁 32（青铜例外默认16，见 BRONZE_DEFAULT）
    const val BRONZE_DEFAULT = 16              // v0.7.64 青铜默认16
    const val BRONZE_MAX = 16                  // v0.7.64 青铜硬上限，只能 8/16
    const val LOW_MAX = 32                     // 黄金线程硬上限
    val OPTIONS = listOf(8, 16, 32, 64)        // 体验/钻石/星耀全档可选

    private fun sp(ctx: Context): SharedPreferences =
        ctx.getSharedPreferences(NAME, Context.MODE_PRIVATE)

    /** 当前生效角色（离线验签，与 UI 同源）。 */
    private fun role(ctx: Context): Role {
        val dev = Settings.Secure.getString(ctx.contentResolver, Settings.Secure.ANDROID_ID) ?: "unknown"
        return LicenseManager(ctx).verify(dev) ?: Role.GUEST
    }

    /** 角色对应的线程上限：青铜 16，黄金 32，体验/钻石/星耀 64。 */
    fun capOf(r: Role) = when (r) {
        Role.GUEST -> BRONZE_MAX
        Role.USER -> LOW_MAX
        else -> 64
    }

    /** 角色可选线程档位：青铜仅 8/16，其余全档（UI 与写入共用，杜绝两处漂移）。 */
    fun optionsFor(r: Role): List<Int> = if (r == Role.GUEST) listOf(8, 16) else OPTIONS

    /** 角色默认线程档：青铜 16，其余 32。 */
    fun defaultOf(r: Role) = if (r == Role.GUEST) BRONZE_DEFAULT else DEFAULT_CHUNKS

    /** 读取线程档位：先按角色钳制，再校验合法性。旧偏好残留高档按当前角色上限回退。 */
    fun chunks(ctx: Context): Int {
        val r = role(ctx)
        val cap = capOf(r)
        val def = defaultOf(r)
        val opts = optionsFor(r)
        val v = sp(ctx).getInt(KEY_CHUNKS, def)
        return when {
            v !in opts -> def
            v > cap -> cap
            else -> v
        }
    }

    /** 写入线程档位：非本档可选值、超过当前角色上限一律拒绝。 */
    fun setChunks(ctx: Context, v: Int) {
        val r = role(ctx)
        if (v !in optionsFor(r)) return
        if (v > capOf(r)) return
        sp(ctx).edit().putInt(KEY_CHUNKS, v).apply()
    }

    // ── 自定义下载目录（v0.7.40）──────────────────────────
    private const val KEY_DL_TREE = "download_tree_uri"
    private const val KEY_DL_LABEL = "download_dir_label"
    const val DEFAULT_DIR_LABEL = "公共 Download/"

    /** 自定义下载目录的 SAF tree uri（空=默认公共 Download/）。 */
    fun downloadTreeUri(ctx: Context): String = sp(ctx).getString(KEY_DL_TREE, "") ?: ""

    /** 当前下载目录可读标签（仅展示）。 */
    fun downloadDirLabel(ctx: Context): String =
        sp(ctx).getString(KEY_DL_LABEL, DEFAULT_DIR_LABEL) ?: DEFAULT_DIR_LABEL

    /** 设定自定义下载目录：tree uri + 可读标签（新建文件夹由系统 SAF 选择器自带）。 */
    fun setDownloadDir(ctx: Context, treeUri: String, label: String) {
        sp(ctx).edit().putString(KEY_DL_TREE, treeUri).putString(KEY_DL_LABEL, label).apply()
    }

    /** 恢复默认公共 Download/。 */
    fun resetDownloadDir(ctx: Context) {
        sp(ctx).edit().remove(KEY_DL_TREE).remove(KEY_DL_LABEL).apply()
    }
}
