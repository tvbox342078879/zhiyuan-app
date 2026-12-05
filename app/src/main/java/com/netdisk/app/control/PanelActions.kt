package com.netdisk.app.control

import com.netdisk.app.core.Role

/**
 * 水晶面板动作注册表（v0.7.0 统一入口 / 单一真源）。
 * 增删功能 = ALL 加/删一行；可见性、等级门槛、对象层级、批量归属、点击分派全部数据驱动，
 * UI / shim / 门禁自动同步，不再多处 when(a.id) 硬编码。
 *
 * 字段口径：
 * - capAction  = 能力表键（PLATFORM 才查，INTRINSIC 跳过）
 * - roleNeed   = 权益门槛（累积式：青铜6/黄金9/体验同黄金/钻石13/星耀同钻石）
 * - target     = 对象层级（ANY=文件+文件夹 / FILE_ONLY=仅具体文件 / DIR_CONTEXT=当前目录动作）
 * - batchable  = 是否进多选批量栏（增删功能自动同步，无需改批量 UI）
 * - scope      = INTRINSIC 不查能力表；PLATFORM 查能力表
 */
enum class ActionScope { INTRINSIC, PLATFORM }

/** 对象层级：ALL 里数据化声明，渲染/点击提示只读字段，不再散落 when(a.id)。 */
enum class ActionTarget { ANY, FILE_ONLY, DIR_CONTEXT }

data class PanelAction(
    val id: String,
    val label: String,
    val icon: String,
    val capAction: String,
    val roleNeed: Role,
    val order: Int,
    val target: ActionTarget = ActionTarget.ANY,
    val batchable: Boolean = false,
    val scope: ActionScope = ActionScope.PLATFORM,
    /** 矩阵功能名（RightsTable 真源键）：门禁与升级文案都查它，体验档按第2列独立取值。 */
    val rightKey: String = "",
)

object PanelActions {
    /** 全功能 13 项：门槛从「等级权益一览」矩阵推导，rightKey 指向真源行。 */
    val ALL: List<PanelAction> = listOf(
        // —— 青铜（GUEST）：详情/阅读/下载/分享（全员）——
        PanelAction("detail",   "详情",   "○", "详情",       Role.GUEST,   0, ActionTarget.ANY,        false, ActionScope.INTRINSIC, "浏览 / 预览 / 详情"),
        PanelAction("read",     "阅读",   "▷", "阅读",       Role.GUEST,   1, ActionTarget.FILE_ONLY,  false, ActionScope.PLATFORM, "浏览 / 预览 / 详情"),
        PanelAction("download", "下载",   "↓", "下载",       Role.GUEST,   2, ActionTarget.FILE_ONLY,  true,  ActionScope.PLATFORM, "统一下载 / 转存"),
        PanelAction("rename",   "重命名", "✎", "重命名",     Role.USER,    3, ActionTarget.ANY,      false, ActionScope.INTRINSIC, "新建 / 上传 / 重命名"),
        PanelAction("move",     "移动",   "▣", "移动",       Role.USER,    4, ActionTarget.ANY,        true,  ActionScope.INTRINSIC, "移动"),
        PanelAction("share",    "分享",   "⌁", "创建分享",   Role.GUEST,   5, ActionTarget.ANY,        true,  ActionScope.PLATFORM, "分享"),
        // —— 黄金/体验起：新建/上传/删除 ——
        PanelAction("mkdir",    "新建",   "＋", "新建文件夹", Role.USER,    6, ActionTarget.DIR_CONTEXT, false, ActionScope.INTRINSIC, "新建 / 上传 / 重命名"),
        PanelAction("upload",   "上传",   "↑", "上传",       Role.USER,    7, ActionTarget.DIR_CONTEXT, false, ActionScope.PLATFORM, "新建 / 上传 / 重命名"),
        PanelAction("delete",   "删除",   "×", "删除",       Role.TRIAL,   8, ActionTarget.ANY,        true,  ActionScope.INTRINSIC, "删除 / 清历史"),
        // —— 按矩阵：取直链黄金+/链接信息全员/打包解压钻石+ ——
        PanelAction("link",     "取直链", "⧉", "取直链",     Role.USER,    9, ActionTarget.ANY,        false, ActionScope.PLATFORM, "取直链"),
        PanelAction("info",     "链接信息", "◈", "链接信息", Role.GUEST,  10, ActionTarget.ANY,        false, ActionScope.PLATFORM, "链接信息"),
        PanelAction("archive",  "打包",   "▤", "压缩",       Role.DIAMOND, 11, ActionTarget.FILE_ONLY,  true,  ActionScope.PLATFORM, "打包"),
        PanelAction("extract",  "解压",   "▥", "解压",       Role.DIAMOND, 12, ActionTarget.FILE_ONLY,  false, ActionScope.PLATFORM, "解压"),
    ).sortedBy { it.order }

    /** 权限排名：仅供文案排序，门禁判定不用它（走 RightsTable 列位）。 */
    fun rank(r: Role) = RightsTable.rank(r)

    /** 等级是否够：按矩阵 rightKey 行、该档位列独立取值（格值 != "-" 即开放）。 */
    fun unlocked(role: Role, a: PanelAction): Boolean {
        val key = if (a.rightKey.isNotBlank()) a.rightKey else a.label
        return RightsTable.can(role, key)
    }

    /** 全可见：13 项恒渲染，等级/能力/对象层级限制统一在点击判定（可见但打不开）。 */
    fun visible(): List<PanelAction> = ALL

    /** 可批量项（多选批量栏数据驱动，增删功能自动同步）。 */
    fun batchables(): List<PanelAction> = ALL.filter { it.batchable }

    /** 等级中文名（升级引导用，单一真源）。 */
    fun roleLabel(r: Role) = when (r) {
        Role.GUEST -> "青铜"
        Role.USER -> "黄金"
        Role.TRIAL -> "体验"
        Role.DIAMOND -> "钻石"
        Role.AUTHOR -> "星耀"
    }

    /** 升级路径文案（与 Tier.kt / 权益说明一致，单一真源）。 */
    fun upgradeHow(r: Role) = when (r) {
        Role.USER -> "USER 授权码，或连续签到 7 天"
        Role.TRIAL -> "TRIAL 授权码（24h 体验，作者签发）"
        Role.DIAMOND -> "DIAMOND 授权码（签到不可达）"
        Role.AUTHOR -> "AUTHOR 授权码（仅作者本人）"
        Role.GUEST -> "默认无需授权码"
    }

    /** 对象层级不适用提示（点击时统一判定，返回空串表示适用）。 */
    fun targetHint(a: PanelAction, isDir: Boolean): String = when {
        a.target == ActionTarget.FILE_ONLY && isDir -> "「${a.label}」只对具体文件可用，请先点进文件夹选择文件"
        else -> ""
    }

    /** 能力降级提示（PLATFORM 才查；INTRINSIC 恒空）。 */
    fun degradeHint(ctx: android.content.Context, platform: String, a: PanelAction): String =
        if (a.scope == ActionScope.PLATFORM) CapabilityGate.degradeHint(ctx, platform, a.capAction) else ""
}
