package com.netdisk.app.control

import com.netdisk.app.core.Role

/**
 * v0.7.63 权益唯一真源（M1）：39 项矩阵，与「我的等级」页展示完全同源。
 * - ROWS：格值 "+"开放 "-"不开放 其余=配额文本；列序=青铜/黄金/体验/钻石/星耀。
 * - 门禁门槛由每行第一个非"-"列自动推导，杜绝「展示说开放、点击被拦」两张皮。
 * - RoleGate.canXxx / PanelActions.roleNeed / 展示矩阵 全部读这张表。
 * - fail-closed：功能未在表登记 → 判不可达（B-02 不臆测放行）。
 */
object RightsTable {
    val COLS = listOf("青铜", "黄金", "体验", "钻石", "星耀")
    val TIERS = listOf(Role.GUEST, Role.USER, Role.TRIAL, Role.DIAMOND, Role.AUTHOR)

    /** 39 项拍板矩阵（唯一真源；原内联在 MainActivity 的 rightsMatrix 已迁此）。 */
    val ROWS = listOf(
        "#首页 · 资源",
        "统一下载 / 转存|+|+|+|+|+",
        "资源搜索|+|+|+|+|+",
        "一键测活|-|-|-|-|+",   // v0.7.69 仅星耀可用
        "发布 · 网盘/日|1条|4条|20|20|∞",
        "发布 · 书签/日|1条|4条|20|20|∞",
        "授权上架资源|-|-|-|-|+",
        "官池发布|-|-|-|-|+",
        "删除任意资源|-|-|-|-|+",
        "#云盘",
        "浏览 / 预览 / 详情|+|+|+|+|+",
        "云盘搜索|+|+|+|+|+",
        "新建 / 上传 / 重命名|-|+|+|+|+",
        "分享|+|+|+|+|+",
        "移动|-|+|+|+|+",
        "删除 / 清历史|-|-|+|+|+",
        "取直链|-|+|+|+|+",
        "链接信息|+|+|+|+|+",
        "打包|-|-|-|+|+",
        "解压|-|-|-|+|+",
        "增量同步|-|-|-|+|+",
        "全量重扫|-|-|-|+|+",
        "下载线程上限|8/16|8–32|8–64|8–64|8–64",
        "#工坊",
        "云盘净化|+|+|+|+|+",
        "链接下载|-|-|-|+|+",
        "违禁词检测|-|+|+|+|+",
        "源头采料|-|-|-|+|+",
        "#中台",
        "中台只读|+|+|+|+|+",
        "需求汇总|-|-|-|+|+",
        "监测看板|-|-|-|+|+",
        "发授权码 / 规则设置|-|-|-|-|+",
        "审计导出 / 签发台账|-|-|-|-|+",
        "用户账台|-|-|-|-|+",
        "#权益",
        "每日签到|+|+|+|+|+",
        "授权码升级|+|+|+|+|+",
        "浏览/下载/操作历史|+|+|+|+|+",
        "密码箱|+|+|+|+|+",
        "下载线程设置|-|+|+|+|+",
        "数据找回|-|-|-|+|+",
        "诊断中心|+|+|+|+|+",
        "#宝藏",
        "宝藏页|-|-|-|+|+"
    )

    /** 排名：AUTHOR=0 最高 → GUEST=4 最低。仅用于文案，不用于门禁判定（矩阵按列位独立取值）。 */
    fun rank(r: Role) = r.ordinal

    /** 档位列序：青铜0/黄金1/体验2/钻石3/星耀4——与矩阵每行列值一一对应。 */
    private fun colOf(role: Role) = when (role) {
        Role.GUEST -> 0
        Role.USER -> 1
        Role.TRIAL -> 2
        Role.DIAMOND -> 3
        Role.AUTHOR -> 4
    }

    /** 取某功能在指定档位的格值：+ =开放 / - =不开放 / 其余=配额文本(视为开放)；未登记→"-"（fail-closed）。 */
    fun cell(feature: String, role: Role): String {
        val row = ROWS.firstOrNull { it == feature || it.startsWith(feature + "|") } ?: return "-"
        val cells = row.split("|")
        val i = colOf(role) + 1
        return if (cells.size > i) cells[i] else "-"
    }

    /**
     * 门禁判定：按该档位列格值独立取值——格值 != "-" 即开放（+ 或数字配额都算开放）。
     * 体验档按第2列独立取值，不做「体验=钻石」归一：矩阵里体验的发布配额(4)/删除(-)/线程(8-32)与钻石不同。
     */
    fun can(role: Role, feature: String): Boolean = cell(feature, role) != "-"

    /** 该档位是否开放（等价 can，供 UI 语义化调用）。 */
    fun openAt(role: Role, feature: String): Boolean = can(role, feature)

    /** 最低开放档（文案用）：第一个非"-"列对应 Role；未登记→null。 */
    fun minRoleOf(feature: String): Role? {
        val row = ROWS.firstOrNull { it == feature || it.startsWith(feature + "|") } ?: return null
        val cells = row.split("|")
        if (cells.size < 2 || cells[0].startsWith("#")) return null
        val idx = cells.drop(1).indexOfFirst { it != "-" }
        return if (idx in TIERS.indices) TIERS[idx] else null
    }
}
