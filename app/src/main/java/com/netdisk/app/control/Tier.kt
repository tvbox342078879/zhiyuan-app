package com.netdisk.app.control

import com.netdisk.app.core.Role

/**
 * 权益分级（最终口径）：青铜 → 黄金 → 体验(24h) → 钻石 → 星耀(作者)。
 * Tier 只表达"量"（每日发布配额），Role 表达"功能门禁"；签到/积分只抬 Tier，永不写 Role。
 * - 青铜：无授权码 / 未签到解锁（GUEST 基线），每板块 1 条/天
 * - 黄金：签到满 7 天解锁，或 USER 码，4 条/天
 * - 体验：TRIAL 码签发（24h），钻石配额与权限，20 条/天；签到不可达
 * - 钻石：仅 DIAMOND 授权码签发，20 条/天；签到不可达
 * - 星耀：作者本人，仅 AUTHOR 码放行，签到/积分均不可达，不限量
 */
enum class Tier(val label: String, val dailyQuota: Int) {
    BRONZE("青铜", 1),      // 游客每板块 1 条/天（矩阵拍板）
    GOLD("黄金", 4),       // USER 码 4 条/天（矩阵拍板）
    DIAMOND("钻石", 20),    // DIAMOND / TRIAL 码 20 条/天
    STAR("星耀", Int.MAX_VALUE);  // 作者不限

    companion object {
        /** 授权码角色对应的基线档位（不含签到/付费增量） */
        fun baseOf(role: Role?): Tier = when (role) {
            Role.AUTHOR -> STAR
            Role.DIAMOND, Role.TRIAL -> DIAMOND
            Role.USER -> GOLD
            else -> BRONZE
        }

        /** 签到可解锁的下一档：只到黄金；钻石须付费、星耀须作者，签到不可达 */
        fun nextByCheckIn(current: Tier): Tier? = when (current) {
            BRONZE -> GOLD
            else -> null
        }

        /** 星耀作者不受额度与去重约束 */
        fun isExempt(tier: Tier) = tier == STAR
    }
}
