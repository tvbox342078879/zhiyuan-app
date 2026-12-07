package com.netdisk.app.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/**
 * 公共图标块（中台样式，D）：彩色圆角块 + 大 emoji + 单行标签 + 统一高度。
 * 各一级/二级宫格共用，保证全 App 图标视觉一致；底部导航是矢量图标，不走本组件。
 */
@Composable
fun IconTile(
    emoji: String,
    label: String,
    tint: Color,
    modifier: Modifier = Modifier,
    heightDp: Int = 84,
    labelColor: Color = Color.Unspecified,
    customIcon: (@Composable () -> Unit)? = null,
) {
    Column(
        modifier.fillMaxWidth().height(heightDp.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        if (customIcon != null) customIcon() else PanelIcon(emoji, tint)
        Spacer(Modifier.height(6.dp))
        Text(label, style = MaterialTheme.typography.labelSmall, maxLines = 1, color = labelColor)
    }
}

/**
 * i Music 专属矢量图标（v0.2.47 方案C，用户定稿）：奶油蜜桃渐变圆角方 + 白色「i」音符融合。
 * 圆点=音符头、竖干=i 字母身、右侧符尾成八分音符。供工坊宫格入口与灵动岛圆圈共用（单一真源）。
 * [withTile] = true 画外层渐变圆角方块（工坊宫格）；false 只画白色音符本体（灵动岛圆圈内嵌）。
 * 纯 Canvas 绘制，不依赖字体/emoji，跨平台一致。
 */
@Composable
fun IMusicLogo(
    modifier: Modifier = Modifier,
    size: Dp = 34.dp,
    withTile: Boolean = true,
) {
    Canvas(modifier.size(size)) {
        val s = size.toPx()
        if (withTile) {
            drawRoundRect(
                brush = Brush.linearGradient(listOf(Color(0xFFFFD9CB), Color(0xFFF2836B))),
                cornerRadius = CornerRadius(s * 0.28f),
                size = Size(s, s),
            )
        }
        // 以 64×64 归一化坐标绘制音符，缩放到实际尺寸
        val k = s / 64f
        // i 圆点（音符头）
        drawCircle(Color.White, radius = 5f * k, center = Offset(25f * k, 21f * k))
        // i 竖干（字母身）
        drawRoundRect(
            Color.White, topLeft = Offset(21f * k, 27f * k), size = Size(7f * k, 22f * k),
            cornerRadius = CornerRadius(3.5f * k),
        )
        // 八分音符符尾：从竖干右上勾出，落一个符头
        val flag = Path().apply {
            moveTo(28f * k, 30f * k)
            cubicTo(36f * k, 28f * k, 42f * k, 31f * k, 42f * k, 38f * k)
            lineTo(42f * k, 50f * k)
            cubicTo(42f * k, 44f * k, 38f * k, 43f * k, 34f * k, 45f * k)
            lineTo(34f * k, 35f * k)
            cubicTo(34f * k, 32f * k, 32f * k, 31f * k, 28f * k, 32f * k)
            close()
        }
        drawPath(flag, Color.White)
    }
}
