package com.netdisk.app.control

import android.content.Context

/**
 * i Music 曲库权限单一真源（v0.2.1）：
 * - 作者号：本地 session.role==AUTHOR（服务端 whoami 成功后 AccountStore.save 落盘的镜像）。
 * - 存量用户：有任意授权码 或 已登录账号 → 永久豁免（用户拍板"永久豁免存量，只对新装收紧"），
 *   与 v0.2.0 门禁存量口径一致。
 * - 已解锁：曲库解锁码（plan=builtin）验签通过后写独立标志，不碰 license.code、不改角色。
 * - 纯新装（无码未登录未解锁）：曲库锁定，只留插件 + JSON 通道。
 *
 * 判定集中于此：取链(urlSmartAuto)、线路清单(lanes)、UI 锁标共用，杜绝两处口径漂移。
 * 三态诚实：这里只判"有无权限"，不把"无法判定"折叠成"无权限"——解锁需联网验注册由 UI 层负责。
 */
object MusicAccess {
    private const val PREF = "music_builtin"
    private const val K_UNLOCK = "unlocked"       // 曲库解锁标志（独立，不写 license.code）
    private const val K_CODE = "unlock_code"      // 解锁码留档（作者核验/撤销用）

    private fun sp(ctx: Context) = ctx.getSharedPreferences(PREF, Context.MODE_PRIVATE)

    /** 作者号：本地账本镜像（登录/whoami 写入，服务端 role 为真源）。 */
    fun isAuthor(ctx: Context): Boolean = AccountStore.session(ctx)?.role == "AUTHOR"

    /** 存量豁免：有任意授权码（含过期）或已登录账号。 */
    fun isLegacy(ctx: Context): Boolean =
        LicenseManager(ctx).hasAnyCode() || AccountStore.isLoggedIn(ctx)

    /** 是否已用曲库解锁码解锁。 */
    fun hasBuiltinUnlock(ctx: Context): Boolean = sp(ctx).getBoolean(K_UNLOCK, false)

    /** 曲库总开关：作者 / 存量 / 已解锁 三者其一即可用。 */
    fun canBuiltin(ctx: Context): Boolean =
        isAuthor(ctx) || isLegacy(ctx) || hasBuiltinUnlock(ctx)

    /** 写入曲库解锁（仅验签通过的 builtin 码可调用）。 */
    fun grantBuiltinUnlock(ctx: Context, code: String) {
        sp(ctx).edit().putBoolean(K_UNLOCK, true).putString(K_CODE, code).apply()
    }

    /** 撤销曲库解锁（账号封禁联动时用；正常不变）。 */
    fun revokeBuiltinUnlock(ctx: Context) {
        sp(ctx).edit().putBoolean(K_UNLOCK, false).remove(K_CODE).apply()
    }

    /** 锁定原因（状态条/线路面板诚实提示；空串=可用）。 */
    fun lockedReason(ctx: Context): String = when {
        canBuiltin(ctx) -> ""
        else -> "i Music 曲库需解锁：贴曲库解锁码（须已注册）或升为作者号"
    }
}
