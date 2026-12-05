package com.netdisk.app.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.*
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/**
 * 云盘平台图标块（对齐中台 IconTile 样式 P0.107）：
 * 米色小方块（米底 + 1dp 米黄描边 + 14dp 圆角，与 PanelIcon 同款）+ 彩色品牌线性图形，
 * 名字写在方块下方（不再写进块里）——与中台宫格同一视觉语言。
 * 登录态为云盘特有（绿点已登录 / 红点点击登录 / 灰未接入），中台无此行。
 * 图标本体保留品牌线性图形（米底上用彩色才看得见），非白色。
 * 拖动排序由外层 reorderDrag 负责，本组件不碰 order，零重组。
 */
@Composable
fun CloudPlatformTile(
    id: String,
    name: String,
    bound: Boolean,
    supported: Boolean,
    modifier: Modifier = Modifier,
    showStatus: Boolean = true,
) {
    val tint = cloudTint(id, supported)
    Column(
        modifier.fillMaxWidth().height(84.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        Box(
            Modifier.size(44.dp).clip(PanelTokens.RADIUS)
                .background(PanelTokens.BG)
                .border(PanelTokens.STROKE_W, PanelTokens.STROKE, PanelTokens.RADIUS),
            contentAlignment = Alignment.Center,
        ) {
            Canvas(Modifier.size(26.dp)) { drawCloudGlyph(id, tint) }
        }
        Spacer(Modifier.height(4.dp))
        Text(
            name, fontSize = 10.sp, color = Color(0xFF4A4638),
            textAlign = TextAlign.Center, maxLines = 1,
        )
        if (showStatus) {
            Spacer(Modifier.height(3.dp))
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.Center) {
                val (dot, label) = when {
                    !supported -> Color(0xFFC7CCD3) to "未接入"
                    bound -> Color(0xFF1FA463) to "已登录"
                    else -> Color(0xFFE23B3B) to "点击登录"
                }
                Canvas(Modifier.size(5.dp)) { drawCircle(dot) }
                Spacer(Modifier.width(3.dp))
                Text(label, color = dot, fontSize = 9.sp, maxLines = 1)
            }
        } else {
            Text("—", color = Color(0xFFC7CCD3), fontSize = 9.sp, maxLines = 1)
        }
    }
}

/** 品牌主色（取原渐变深色，米底上清晰）；未接入灰。 */
private fun cloudTint(id: String, supported: Boolean): Color {
    if (!supported) return Color(0xFF9AA2AD)
    return when (id) {
        "quark" -> Color(0xFF3B47C8)
        "baidu" -> Color(0xFF2C6FD6)
        "xunlei" -> Color(0xFFE8633C)
        "uc" -> Color(0xFFEF7E28)
        "123" -> Color(0xFF2585C8)
        "115" -> Color(0xFF3758A6)
        "139" -> Color(0xFF1E8E96)
        "guangya" -> Color(0xFF828D9B)
        "lanzou" -> Color(0xFF249584)
        "ilanzou" -> Color(0xFF4472C4)
        "tianyi" -> Color(0xFF2E86C8)
        "ali" -> Color(0xFF6353C4)
        else -> Color(0xFF5560B8)
    }
}

/** 白色线性图形：每个平台一个可辨简笔，纯 Canvas 绘制，无额外依赖。颜色由调用方传入（彩色）。 */
private fun DrawScope.drawCloudGlyph(id: String, c: Color) {
    val cx = size.width / 2f
    val cy = size.height / 2f
    val s = size.width / 48f
    val w = 2.6f * s
    when (id) {
        "quark" -> { // 漩涡：同心圆弧
            drawCircle(c, radius = 12f * s, center = Offset(cx, cy), style = Stroke(w))
            drawCircle(c, radius = 4.5f * s, center = Offset(cx, cy), style = Stroke(w))
            drawArc(c, 0f, 250f, false,
                topLeft = Offset(cx - 17f * s, cy - 17f * s), size = Size(34f * s, 34f * s), style = Stroke(w))
        }
        "baidu" -> { // 熊掌：四趾 + 掌
            listOf(-9f, -3f, 3f, 9f).forEach { dx ->
                drawCircle(c, radius = 3f * s, center = Offset(cx + dx * s, cy - 7f * s), style = Stroke(w * 0.85f))
            }
            drawOval(c,
                topLeft = Offset(cx - 9f * s, cy - 1f * s), size = Size(18f * s, 15f * s), style = Stroke(w))
        }
        "xunlei" -> { // 闪电
            val p = Path().apply {
                moveTo(cx + 3f * s, cy - 14f * s); lineTo(cx - 8f * s, cy + 3f * s)
                lineTo(cx - 1f * s, cy + 3f * s); lineTo(cx - 3f * s, cy + 14f * s)
                lineTo(cx + 9f * s, cy - 3f * s); lineTo(cx + 2f * s, cy - 3f * s); close()
            }
            drawPath(p, c, style = Stroke(w))
        }
        "uc" -> { // U 形
            drawLine(c, Offset(cx - 8f * s, cy - 12f * s), Offset(cx - 8f * s, cy + 2f * s), w)
            drawLine(c, Offset(cx + 8f * s, cy - 12f * s), Offset(cx + 8f * s, cy + 2f * s), w)
            drawArc(c, 0f, 180f, false,
                topLeft = Offset(cx - 8f * s, cy - 6f * s), size = Size(16f * s, 16f * s), style = Stroke(w))
            drawCircle(c, radius = 1.2f * s, center = Offset(cx, cy + 16f * s))
        }
        "115" -> { // 文档
            drawRect(c, topLeft = Offset(cx - 9f * s, cy - 13f * s), size = Size(18f * s, 26f * s), style = Stroke(w))
            listOf(-6f, 0f, 6f).forEach { dy ->
                drawLine(c, Offset(cx - 5f * s, cy + dy * s), Offset(cx + 5f * s, cy + dy * s), w * 0.8f)
            }
        }
        "guangya" -> { // 太阳
            drawCircle(c, radius = 6f * s, center = Offset(cx, cy), style = Stroke(w))
            for (i in 0 until 8) {
                val a = Math.toRadians(i * 45.0).toFloat()
                drawLine(c,
                    Offset(cx + kotlin.math.cos(a) * 10f * s, cy + kotlin.math.sin(a) * 10f * s),
                    Offset(cx + kotlin.math.cos(a) * 15f * s, cy + kotlin.math.sin(a) * 15f * s), w)
            }
        }
        "lanzou", "ilanzou" -> if (id == "lanzou") { // 音符
            drawCircle(c, radius = 4f * s, center = Offset(cx - 5f * s, cy + 7f * s), style = Stroke(w))
            drawCircle(c, radius = 4f * s, center = Offset(cx + 8f * s, cy + 4f * s), style = Stroke(w))
            drawLine(c, Offset(cx - 1f * s, cy + 7f * s), Offset(cx - 1f * s, cy - 12f * s), w)
            drawLine(c, Offset(cx + 12f * s, cy + 4f * s), Offset(cx + 12f * s, cy - 15f * s), w)
            drawLine(c, Offset(cx - 1f * s, cy - 12f * s), Offset(cx + 12f * s, cy - 15f * s), w)
        } else { // 星
            val p = Path()
            for (i in 0 until 10) {
                val r = if (i % 2 == 0) 15f * s else 6.5f * s
                val a = Math.toRadians(-90.0 + i * 36.0).toFloat()
                val x = cx + kotlin.math.cos(a) * r
                val y = cy + kotlin.math.sin(a) * r
                if (i == 0) p.moveTo(x, y) else p.lineTo(x, y)
            }
            p.close(); drawPath(p, c, style = Stroke(w))
        }
        "139" -> { // 手机
            drawRoundRect(c, topLeft = Offset(cx - 8f * s, cy - 14f * s), size = Size(16f * s, 28f * s),
                cornerRadius = androidx.compose.ui.geometry.CornerRadius(3f * s), style = Stroke(w))
            drawLine(c, Offset(cx - 3f * s, cy + 11f * s), Offset(cx + 3f * s, cy + 11f * s), w)
        }
        else -> { // 云（123 / tianyi / ali / 更多）
            drawCircle(c, radius = 6.5f * s, center = Offset(cx - 6f * s, cy), style = Stroke(w))
            drawCircle(c, radius = 9f * s, center = Offset(cx + 1f * s, cy - 3f * s), style = Stroke(w))
            drawCircle(c, radius = 5.5f * s, center = Offset(cx + 9f * s, cy), style = Stroke(w))
            drawLine(c, Offset(cx - 12f * s, cy + 5f * s), Offset(cx + 13f * s, cy + 5f * s), w)
        }
    }
}
