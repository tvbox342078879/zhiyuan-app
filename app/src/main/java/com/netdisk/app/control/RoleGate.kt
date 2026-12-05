package com.netdisk.app.control

import com.netdisk.app.core.Role

/**
 * 五级权益门禁（v0.7.63 口径：全部读 RightsTable 唯一真源，与「等级权益一览」矩阵同源）。
 * Role = 青铜(GUEST)/黄金(USER)/体验(TRIAL,24h)/钻石(DIAMOND)/星耀(AUTHOR)。
 * 功能线只认授权码 Role——签到/积分只抬配额(Tier)，永不写 Role，故敏感功能签到拿不到。
 * 门禁一律 RightsTable.can(role, 功能名) → 展示与执行同源，杜绝「展示说开放、点击被拦」。
 */
object RoleGate {
    private fun diamondPlus(role: Role) = role == Role.DIAMOND || role == Role.TRIAL || role == Role.AUTHOR

    fun canBrowse(role: Role) = RightsTable.can(role, "浏览 / 预览 / 详情")     // 全员
    fun canSearch(role: Role) = RightsTable.can(role, "资源搜索")               // 全员（含青铜）
    fun canViewHistory(role: Role) = RightsTable.can(role, "浏览/下载/操作历史") // 全员
    fun canMarkInvalid(role: Role) = true                             // 标失效：所有人
    fun canChat(role: Role) = true                                    // 群聊：所有人，不限条数
    fun canTransfer(role: Role) = RightsTable.can(role, "统一下载 / 转存")      // 全员
    fun canSyncMonitor(role: Role) = true                             // 同步监测：所有人
    fun canProbe(role: Role) = RightsTable.can(role, "一键测活")        // v0.7.69 一键测活：仅星耀
    fun canChangeThreads(role: Role) = RightsTable.can(role, "下载线程设置")    // 黄金+

    fun canMove(role: Role) = RightsTable.can(role, "移动")                    // 黄金+
    fun canDelete(role: Role) = RightsTable.can(role, "删除 / 清历史")          // 体验+(矩阵第3列起)
    fun canClearHistory(role: Role) = RightsTable.can(role, "删除 / 清历史")     // 体验+
    fun canAuthorizeSite(role: Role) = RightsTable.can(role, "授权上架资源")     // 仅星耀（P0 越权修复）

    fun canSeeConsole(role: Role) = RightsTable.can(role, "中台只读")           // 全员可见（只读态）
    fun canEditRules(role: Role) = RightsTable.can(role, "发授权码 / 规则设置")  // 仅星耀
    fun canPlay(role: Role) = role == Role.AUTHOR                       // 播放器：仅作者（矩阵未列，保留）
    fun canPublishOfficial(role: Role) = RightsTable.can(role, "官池发布")      // 仅星耀
    fun canDeleteAny(role: Role) = RightsTable.can(role, "删除任意资源")        // 仅星耀
    fun canSign(role: Role) = role == Role.AUTHOR                       // 签发授权码：仅作者（授权通道）

    /** 下载线程上限：读矩阵「下载线程上限」行——青铜16/黄金32/体验·钻石·星耀64。 */
    fun threadCap(role: Role) = Prefs.capOf(role)
}
