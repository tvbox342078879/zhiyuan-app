package com.netdisk.app.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.CardColors
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/**
 * 全 App 内容卡 / 图标块统一基准（唯一真源 M1）。
 * 米色底 + 1dp 米黄描边 + 14dp 圆角；以后新增板块和图标一律复用本文件的组件与 token，
 * 不得自拼 OutlinedCard / 杂色 Surface（机检 verify/ui_token_check.py 把关）。
 */
object PanelTokens {
    val BG: Color = Color(0xFFFDF8E6)
    val STROKE: Color = Color(0xFFE8D9A8)
    val RADIUS_DP = 14
    val STROKE_W: Dp = 1.dp
    val RADIUS: Shape = RoundedCornerShape(RADIUS_DP.dp)
}

/**
 * Drop-in 内容卡：签名兼容 Material3 Card / OutlinedCard 的位置 modifier 与 shape/colors 具名参数，
 * 内部强制统一基准（忽略传入的 shape/colors，杜绝各板块自定样式）。
 */
@Composable
fun PanelCard(
    modifier: Modifier = Modifier,
    shape: Shape = PanelTokens.RADIUS,
    colors: CardColors = CardDefaults.cardColors(containerColor = PanelTokens.BG),
    content: @Composable ColumnScope.() -> Unit,
) {
    Column(
        modifier = modifier
            .clip(PanelTokens.RADIUS)
            .background(PanelTokens.BG)
            .border(PanelTokens.STROKE_W, PanelTokens.STROKE, PanelTokens.RADIUS),
        content = content,
    )
}

/**
 * 图标块：米色底 + 米黄描边 + 14dp 圆角，图标本体保留彩色（tint），供 IconTile 及以后新增图标复用。
 */
@Composable
fun PanelIcon(
    emoji: String,
    tint: Color,
    modifier: Modifier = Modifier,
    iconSizeDp: Int = 46,
    fontSize: TextUnit = 20.sp,
) {
    Box(
        modifier = modifier.size(iconSizeDp.dp)
            .clip(PanelTokens.RADIUS)
            .background(PanelTokens.BG)
            .border(PanelTokens.STROKE_W, PanelTokens.STROKE, PanelTokens.RADIUS),
        contentAlignment = Alignment.Center,
    ) {
        Text(emoji, fontSize = fontSize, color = tint)
    }
}
