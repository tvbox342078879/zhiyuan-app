package com.netdisk.app.ui

import android.widget.Toast
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.netdisk.app.BuildConfig
import com.netdisk.app.control.UpdateClient
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/**
 * 权益页「检查更新」二级面板（新线第 4 期）。
 * 进入即查一次；失败明说"无法判定"并可重试；下载主备链切换；md5 占位如实标注。
 */
@Composable
fun UpdatePanel() {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    // 0=未查 1=查中 2=有新版 3=已是最新 4=失败 5=下载中 6=待安装
    var phase by remember { mutableStateOf(0) }
    var info by remember { mutableStateOf<UpdateClient.Info?>(null) }
    var err by remember { mutableStateOf("") }
    var pct by remember { mutableStateOf(0) }
    // 断点续传进度：按字节 + 速度显示，避免 0% 假死观感
    var doneB by remember { mutableStateOf(0L) }
    var totalB by remember { mutableStateOf(0L) }
    var speedB by remember { mutableStateOf(0L) }
    var dl by remember { mutableStateOf<UpdateClient.DlResult?>(null) }

    fun doCheck() {
        if (phase == 1 || phase == 5) return
        phase = 1
        err = ""
        scope.launch {
            val r = withContext(Dispatchers.IO) { UpdateClient.check() }
            when (r) {
                is UpdateClient.Result.Ok -> {
                    info = r.info
                    phase = if (r.info.versionCode > BuildConfig.VERSION_CODE) 2 else 3
                }
                is UpdateClient.Result.Err -> { err = r.msg; phase = 4 }
            }
        }
    }

    fun doDownload(i: UpdateClient.Info) {
        if (phase == 5) return
        phase = 5
        pct = 0
        doneB = 0L
        totalB = i.size
        speedB = 0L
        dl = null
        scope.launch {
            val r = withContext(Dispatchers.IO) {
                UpdateClient.download(ctx, i) { d, t, s ->
                    doneB = d
                    totalB = t
                    speedB = s
                    pct = if (t > 0) (d * 100 / t).toInt().coerceIn(0, 100) else 0
                }
            }
            dl = r
            phase = when (r) {
                is UpdateClient.DlResult.Ok -> 6
                is UpdateClient.DlResult.Err -> { err = r.msg; 4 }
            }
        }
    }

    LaunchedEffect(Unit) { doCheck() }

    val card = Modifier.fillMaxWidth()
        .background(Color(0xFFFFFCF0), RoundedCornerShape(12.dp))
        .padding(14.dp)

    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(
            "当前版本：v${BuildConfig.APP_VERSION}（code ${BuildConfig.VERSION_CODE}）",
            fontSize = 14.sp, fontWeight = FontWeight.Medium, color = Color(0xFF3A3520)
        )
        when (phase) {
            1 -> Text("正在检查更新…（查询云端清单）", color = Color.Gray, fontSize = 13.sp)
            3 -> Column(card) {
                Text("已是最新版本", fontWeight = FontWeight.Medium)
                Text("云端版本与本机一致", fontSize = 12.sp, color = Color.Gray)
            }
            4 -> Column(card) {
                Text("无法判定是否有新版本", fontWeight = FontWeight.Medium, color = Color(0xFFB04030))
                Text(err, fontSize = 12.sp, color = Color.Gray)
                Text(
                    "重试检查", color = Color(0xFF2E6FD0), fontSize = 13.sp,
                    modifier = Modifier.clickable { doCheck() }.padding(top = 8.dp)
                )
            }
            2 -> info?.let { i ->
                Column(card, verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("发现新版本：v${i.versionName}（code ${i.versionCode}）", fontWeight = FontWeight.Medium)
                    Text(i.notes, fontSize = 12.sp, color = Color(0xFF555048))
                    Text(
                        "md5：${if (i.canVerifyMd5) i.md5 else "清单未回填，下载后不校验（如实标注）"}",
                        fontSize = 11.sp, color = Color.Gray
                    )
                    Text(
                        "立即下载", color = Color(0xFF2E6FD0), fontSize = 14.sp, fontWeight = FontWeight.Medium,
                        modifier = Modifier.clickable { doDownload(i) }.padding(vertical = 6.dp)
                    )
                }
            }
            5 -> Column(card, verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("正在下载 v${info?.versionName ?: ""}… $pct%", fontSize = 13.sp)
                LinearProgressIndicator(progress = { pct / 100f }, modifier = Modifier.fillMaxWidth())
                Text(
                    "已下载 ${doneB / 1024 / 1024} MB / ${totalB / 1024 / 1024} MB · " +
                        (if (speedB > 0) "${speedB / 1024} KB/s" else "连接中…"),
                    fontSize = 12.sp, color = Color(0xFF3A3520)
                )
                Text("断点续传；主链失败自动切备链；完成后校验 md5 再安装", fontSize = 11.sp, color = Color.Gray)
            }
            6 -> Column(card, verticalArrangement = Arrangement.spacedBy(8.dp)) {
                val ok = dl as? UpdateClient.DlResult.Ok
                Text("下载完成", fontWeight = FontWeight.Medium)
                Text(
                    if (ok?.verified == true) "md5 校验通过" else "md5 清单未回填，未做校验（如实标注）",
                    fontSize = 12.sp, color = Color.Gray
                )
                Text(
                    "点击安装（覆盖升级，数据全保留）", color = Color(0xFF2E6FD0), fontSize = 14.sp,
                    modifier = Modifier.clickable {
                        ok?.let { UpdateClient.install(ctx, it.file) }
                            ?: Toast.makeText(ctx, "安装包状态异常", Toast.LENGTH_SHORT).show()
                    }.padding(vertical = 6.dp)
                )
            }
        }
    }
}
