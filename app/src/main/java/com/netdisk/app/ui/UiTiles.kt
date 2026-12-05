package com.netdisk.app.ui

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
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
) {
    Column(
        modifier.fillMaxWidth().height(heightDp.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        PanelIcon(emoji, tint)
        Spacer(Modifier.height(6.dp))
        Text(label, style = MaterialTheme.typography.labelSmall, maxLines = 1, color = labelColor)
    }
}
