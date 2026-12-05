package com.netdisk.app.control

/**
 * 设备访问门禁（i安 v0.2.0）：
 * - 存量用户（已有授权码 或 已登录账号）豁免，行为完全不变。
 * - 新用户（无码未登录）：云端 device state 为计时/封禁真源。
 *   - 封禁 → 锁设备（只能注册/登录解锁）。
 *   - 已注册 → 青铜。
 *   - 未注册 + 24h 体验期内 → 体验档 TRIAL。
 *   - 未注册 + 体验到期 → 锁设备。
 * - 离线无法判定（三态诚实）：宽限体验档，不误锁；但贴码仍强制联网。
 *
 * 时间基准用云端 trialStart 与 serverNow（同一时间轴），改本地系统时间无效。
 */
object AccessGate {
    const val TRIAL_MS = 24L * 3600 * 1000

    enum class Verdict { EXEMPT, TRIAL, BRONZE, LOCKED }

    data class Decision(
        val verdict: Verdict,
        val reason: String,
        val remainMs: Long = 0L,
    )

    /**
     * @param hasCode 本地是否存过任意授权码（含过期）——存量判据
     * @param loggedIn 是否已登录账号——存量判据
     * @param ds 云端设备状态；null=离线无法判定
     */
    fun decide(hasCode: Boolean, loggedIn: Boolean, ds: AccountClient.DeviceState?): Decision {
        if (hasCode || loggedIn) return Decision(Verdict.EXEMPT, "存量用户豁免")
        if (ds == null) return Decision(Verdict.TRIAL, "离线宽限体验档（联网后校准）")
        if (ds.banned) {
            return Decision(Verdict.LOCKED,
                if (ds.deviceBanned) "本机已被封禁，注册账号或联系作者解封" else "账号已被封禁")
        }
        if (ds.registered) return Decision(Verdict.BRONZE, "已注册账号，开放青铜")
        val remain = ds.trialStart + TRIAL_MS - ds.serverNow
        return if (remain > 0) Decision(Verdict.TRIAL, "体验档剩余 ${remain / 3600000} 小时", remain)
        else Decision(Verdict.LOCKED, "24 小时体验已到期，注册账号后解锁青铜")
    }
}
