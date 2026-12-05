package com.netdisk.app.control

/**
 * 签到 / 积分 / 补签卡核心逻辑（方案 v2）。纯计算，无 Android/网络依赖，可单测。
 *
 * 规则：
 * 1. 每天签到 +1 积分（内部用半分 halfPoints：正常签到 +2，补签 +1）。
 * 2. 连续满 7 天 → 解锁下一级权益，先临时 7 天；满 1 个月(30 天) → 转永久。
 * 3. 解锁链只到黄金；钻石须付费、星耀须作者，签到不可达。
 * 4. 一个月内断签 → 连续天数归零、临时权益回落基线；补签卡可接上断签保住连续。
 * 5. 每累计连续满 7 天得 1 张补签卡；补签只给 0.5 积分。
 * 6. 补签卡可转赠；20 积分(40 半分)换 1 张补签卡；换权益待定。
 */
object CheckInEngine {
    const val UNLOCK_DAYS = 7          // 临时解锁天数
    const val PERMANENT_DAYS = 30      // 连续满一个月转永久
    const val CARD_EVERY_DAYS = 7      // 每连续 7 天得 1 张卡
    const val CARD_COST_HALF_POINTS = 40 // 20 积分换 1 卡

    /** 签到状态快照（持久化到云数据库 / 本地缓存） */
    data class State(
        val baseTier: Tier = Tier.BRONZE,        // 授权码基线档位
        val unlockedTier: Tier = Tier.BRONZE,    // 签到已解锁到的档位
        val unlockExpireDay: Long? = null,       // 解锁到期 epochDay；null=永久；非 null 且过期则回落
        val streak: Int = 0,                     // 当前连续天数
        val lastDay: Long = -1,                  // 最近一次签到 epochDay
        val totalHalfPoints: Int = 0,            // 累计半分（花费兑换后扣减）
        val cards: Int = 0,                      // 补签卡数量
        val cardsIssued: Int = 0,                // 已发卡数（按连续里程碑计，防重复发）
    )

    /** 动作结果：新状态 + 人类可读提示 */
    data class Result(val state: State, val message: String, val ok: Boolean = true)

    /** 当前生效档位：临时解锁过期则回落基线 */
    fun effectiveTier(s: State, today: Long): Tier {
        val exp = s.unlockExpireDay ?: return s.unlockedTier
        return if (exp < today) s.baseTier else s.unlockedTier
    }

    /**
     * 正常签到。重复当天签到返回 ok=false。
     * 断签（隔天以上）：无补签则连续归零、临时权益回落。
     */
    fun checkIn(s: State, today: Long): Result {
        if (today == s.lastDay) return Result(s, "今天已签到", ok = false)
        // 补签只能补过去的缺口；正常签到日必须 >= lastDay
        if (today < s.lastDay) return Result(s, "不能回溯签到，请用补签卡", ok = false)

        val gap = if (s.lastDay < 0) 1 else today - s.lastDay
        var work = s
        if (gap > 1) {
            // 断签：连续归零，临时解锁失效回基线
            work = work.copy(
                streak = 0,
                unlockedTier = work.baseTier,
                unlockExpireDay = null,
                cardsIssued = 0,
            )
        }
        val newStreak = work.streak + 1
        work = work.copy(streak = newStreak, lastDay = today, totalHalfPoints = work.totalHalfPoints + 2)

        // 里程碑：解锁 / 转永久 / 发卡
        val notes = mutableListOf<String>()
        val nxt = Tier.nextByCheckIn(work.unlockedTier)
        if (nxt != null && newStreak >= UNLOCK_DAYS && work.unlockExpireDay == null) {
            work = work.copy(unlockedTier = nxt, unlockExpireDay = today + UNLOCK_DAYS)
            notes += "解锁${nxt.label}权益 ${UNLOCK_DAYS} 天"
        }
        if (work.unlockExpireDay != null && newStreak >= PERMANENT_DAYS) {
            work = work.copy(unlockExpireDay = null)
            notes += "连续满一个月，${work.unlockedTier.label}转永久"
        }
        val shouldHaveCards = newStreak / CARD_EVERY_DAYS
        if (shouldHaveCards > work.cardsIssued) {
            val add = shouldHaveCards - work.cardsIssued
            work = work.copy(cards = work.cards + add, cardsIssued = shouldHaveCards)
            notes += "得补签卡 ×$add"
        }
        val msg = buildString {
            append("签到成功 +1 积分 · 连续 $newStreak 天")
            if (notes.isNotEmpty()) append("\n").append(notes.joinToString("；"))
        }
        return Result(work, msg)
    }

    /**
     * 半分转人类可读积分文本（0.5 积分不再被整数除法吞掉）。
     */
    fun pointsText(half: Int): String = if (half % 2 == 0) "${half / 2}" else "${half / 2}.5"

    /**
     * v0.7.62 补签根治：一次补齐 lastDay+1..targetDay 全部缺口（每张卡补一天）。
     * UI 传 targetDay=today-1（补到昨天），补完 lastDay 推进到昨天，今天签到即连续。
     * 修三处旧 bug：①旧公式 (anchor-targetDay+1) 恒为 0 导致连续不涨；
     * ②旧逻辑不推进 lastDay 导致补完仍判断签归零；③只能补一天、断签>1 天补不回。
     * 补签每天 +0.5 积分（内部 +1 半分），里程碑按补后连续天数计算，cardsIssued 防重复发卡。
     */
    fun makeUp(s: State, targetDay: Long, today: Long): Result {
        if (s.cards <= 0) return Result(s, "没有补签卡", ok = false)
        if (s.lastDay < 0) return Result(s, "尚无签到记录，请先签到一天", ok = false)
        if (targetDay <= s.lastDay) return Result(s, "补签日期无效（须晚于最近签到日）", ok = false)
        if (targetDay >= today) return Result(s, "不能补签今天或未来", ok = false)
        val need = (targetDay - s.lastDay).toInt()  // 需补天数 = 缺口天数
        if (s.cards < need) return Result(s, "补 $need 天需 $need 张卡，现有 ${s.cards} 张", ok = false)
        val bridgedStreak = s.streak + need
        var work = s.copy(
            cards = s.cards - need,
            totalHalfPoints = s.totalHalfPoints + need, // 每补一天 +0.5 积分（+1 半分）
            lastDay = targetDay,                        // 关键：推进到补签日，今天签到不再断签
            streak = bridgedStreak,
        )
        val notes = mutableListOf<String>()
        val nxt = Tier.nextByCheckIn(work.unlockedTier)
        if (nxt != null && bridgedStreak >= UNLOCK_DAYS && work.unlockExpireDay == null) {
            work = work.copy(unlockedTier = nxt, unlockExpireDay = today + UNLOCK_DAYS)
            notes += "解锁${nxt.label}权益 ${UNLOCK_DAYS} 天"
        }
        if (work.unlockExpireDay != null && bridgedStreak >= PERMANENT_DAYS) {
            work = work.copy(unlockExpireDay = null)
            notes += "连续满一个月，${work.unlockedTier.label}转永久"
        }
        val shouldHaveCards = bridgedStreak / CARD_EVERY_DAYS
        if (shouldHaveCards > work.cardsIssued) {
            val add = shouldHaveCards - work.cardsIssued
            work = work.copy(cards = work.cards + add, cardsIssued = shouldHaveCards)
            notes += "得补签卡 ×$add"
        }
        val msg = buildString {
            append("补签 $need 天成功 · 连续 $bridgedStreak 天 · +${pointsText(need)} 积分")
            if (notes.isNotEmpty()) append("\n").append(notes.joinToString("；"))
        }
        return Result(work, msg)
    }

    /** 20 积分换 1 张补签卡 */
    fun exchangeCard(s: State): Result {
        if (s.totalHalfPoints < CARD_COST_HALF_POINTS)
            return Result(s, "积分不足（需 20 积分，现有 ${pointsText(s.totalHalfPoints)}）", ok = false)
        val work = s.copy(
            totalHalfPoints = s.totalHalfPoints - CARD_COST_HALF_POINTS,
            cards = s.cards + 1,
        )
        return Result(work, "兑换补签卡 ×1，剩余 ${pointsText(work.totalHalfPoints)} 积分")
    }

    /** 转赠补签卡（发起方扣卡；接收方加分在账本层做） */
    fun transferOut(s: State, n: Int): Result {
        if (n <= 0 || s.cards < n) return Result(s, "可转赠补签卡不足", ok = false)
        return Result(s.copy(cards = s.cards - n), "已转赠补签卡 ×$n")
    }

    fun transferIn(s: State, n: Int): Result {
        if (n <= 0) return Result(s, "转赠数量无效", ok = false)
        return Result(s.copy(cards = s.cards + n), "收到补签卡 ×$n")
    }
}
