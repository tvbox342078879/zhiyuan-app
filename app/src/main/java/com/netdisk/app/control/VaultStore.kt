package com.netdisk.app.control

import android.content.Context
import com.netdisk.app.core.Role

/**
 * 权益密码箱（P0.66）：纯本地 SharedPreferences，不碰云端、零费用。
 * - 初始密码 DmaxPro908 长期有效，全员不强制改密；改密/设安全问答改为箱内可选入口。
 * - 忘记密码：答对安全问答 → 密码回初始 DmaxPro908（不扣任何积分）。
 * - 开通两路径：60 积分兑换 或 钻石等级及以上自动开放；作者（Role.AUTHOR）默认已开通，
 *   但进箱同样要输密码（DmaxPro908 或机主自设），不豁免密码校验。
 * - 积分账户复用签到账本（CheckInEngine.State.totalHalfPoints，单位=半分），仅开通扣一次。
 */
object VaultStore {
    const val INITIAL_PWD = "DmaxPro908"
    const val OPEN_COST_HALF = 120   // 60 积分 = 120 半分（仅开通扣一次）
    private const val NAME = "netdisk_vault_prefs"
    private fun sp(ctx: Context) = ctx.getSharedPreferences(NAME, Context.MODE_PRIVATE)

    fun isOpened(ctx: Context): Boolean = sp(ctx).getBoolean("opened", false)
    fun setOpened(ctx: Context) { sp(ctx).edit().putBoolean("opened", true).apply() }

    /** 当前密码；未设置返回初始密码。 */
    fun currentPwd(ctx: Context): String = sp(ctx).getString("pwd", null) ?: INITIAL_PWD
    fun setPwd(ctx: Context, p: String) { sp(ctx).edit().putString("pwd", p).apply() }

    fun securityQuestion(ctx: Context): String = sp(ctx).getString("q", "") ?: ""
    fun securityAnswer(ctx: Context): String = sp(ctx).getString("a", "") ?: ""
    fun hasSecurity(ctx: Context): Boolean = securityQuestion(ctx).isNotBlank() && securityAnswer(ctx).isNotBlank()
    fun setSecurity(ctx: Context, q: String, a: String) {
        sp(ctx).edit().putString("q", q.trim()).putString("a", a.trim()).apply()
    }

    fun verifyPwd(ctx: Context, input: String): Boolean = input.isNotBlank() && input == currentPwd(ctx)
    fun verifyAnswer(ctx: Context, input: String): Boolean =
        input.isNotBlank() && input.trim() == securityAnswer(ctx)

    /** 作者默认开通（免开通门槛），但进箱仍需输密码——与全员一致，不豁免密码校验。 */
    fun isExempt(role: Role): Boolean = role == Role.AUTHOR
    fun isOpenFor(ctx: Context, role: Role): Boolean = isExempt(role) || isOpened(ctx)

    /** 钻石及以上自动开通（签到账户 effectiveTier 达 DIAMOND/STAR）。 */
    fun tierQualifies(tier: Tier): Boolean = tier == Tier.DIAMOND || tier == Tier.STAR
}
