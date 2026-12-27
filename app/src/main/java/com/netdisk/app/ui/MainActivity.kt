package com.netdisk.app.ui

import android.app.DownloadManager
import android.content.Context
import android.content.ClipboardManager
import android.content.ClipData
import com.netdisk.app.control.AccountStore
import com.netdisk.app.control.BoardClient
import com.netdisk.app.control.AccountClient
import com.netdisk.app.control.Tier
import com.netdisk.app.control.RightsTable
import com.netdisk.app.control.VaultStore
import com.netdisk.app.control.WordCheckEngine
import com.netdisk.app.control.WordCheckClient
import com.netdisk.app.control.LinkContentFetcher
import com.netdisk.app.control.SourceHarvestEngine
import com.netdisk.app.control.SourceHarvestClient
import com.netdisk.app.control.SourceHealthStore
import com.netdisk.app.control.MySourcesStore
import com.netdisk.app.control.EduCatalog
import com.netdisk.app.control.AccountInfo
import com.netdisk.app.control.AccountInfoRepo
import com.netdisk.app.control.CheckInEngine
import com.netdisk.app.control.CloudLedger
import com.netdisk.app.control.CloudIndexStore
import com.netdisk.app.control.CloudIndexSync
import com.netdisk.app.control.LedgerStore
import com.netdisk.app.control.NetDiskLink
import com.netdisk.app.control.CloudMonitor
import com.netdisk.app.control.PanDownload
import com.netdisk.app.control.TurboDlNative
import com.netdisk.app.control.CrashCapture
import com.netdisk.app.control.DiagRegistry
import com.netdisk.app.control.TraceLog
import com.netdisk.app.control.probes.VaultProbe
import com.netdisk.app.control.probes.LedgerProbe
import com.netdisk.app.control.probes.AuthProbe
import com.netdisk.app.control.probes.SopProbe
import com.netdisk.app.control.probes.WorkshopProbe
import com.netdisk.app.control.probes.NetDiskProbe
import com.netdisk.app.control.probes.QuickJsProbe
import com.netdisk.app.control.probes.LxPluginProbe
import com.netdisk.app.control.probes.MusicProbe
import com.netdisk.app.control.probes.HistoryProbe
import com.netdisk.app.control.probes.ShareCleanProbe
import com.netdisk.app.control.ResourceFingerprint
import com.netdisk.app.control.ShareBridge
import com.netdisk.app.im.ImHub
import android.content.Intent
import android.content.IntentFilter
import android.graphics.Bitmap
import android.graphics.pdf.PdfRenderer
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.ParcelFileDescriptor
import android.util.Base64
import android.provider.Settings
import android.view.ViewGroup
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.ui.draw.clip
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import coil.compose.AsyncImage
import coil.request.ImageRequest
import com.netdisk.app.NetDiskApp
import com.netdisk.app.bridge.PythonBridge
import com.netdisk.app.core.*
import com.netdisk.app.control.AuditEvent
import com.netdisk.app.control.AuditLog
import com.netdisk.app.control.ActivityLog
import com.netdisk.app.control.CredentialStore
import com.netdisk.app.control.LicenseManager
import com.netdisk.app.control.AccessGate
import com.netdisk.app.control.RoleGate
import com.netdisk.app.control.RuleVault
import com.netdisk.app.control.SignClient
import com.netdisk.app.control.DownloadService
import com.netdisk.app.control.DownloadSupport
import com.netdisk.app.control.HistoryItem
import com.netdisk.app.control.HistoryStore
import com.netdisk.app.control.Prefs
import com.netdisk.app.control.PdfOutlineRepo
import com.netdisk.app.control.OutlineNode
import com.netdisk.app.control.StreamLinkRepo
import com.netdisk.app.control.PanelActions
import com.netdisk.app.control.PanelAction
import com.netdisk.app.control.CapabilityGate
import com.netdisk.app.monitor.MonitorReporter
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.ui.input.pointer.pointerInput
import java.io.File
import java.io.FileOutputStream
import java.net.HttpURLConnection
import java.net.URL
import org.json.JSONArray
import org.json.JSONObject

/**
 * 下载提交用应用级 scope：不能用 Composable 的 rememberCoroutineScope——
 * 点完下载立刻切页面会 cancel 掉 scope，导致 startService 根本没执行、任务丢失。
 * 此 scope 只在进程存活期有效，与任何页面生命周期无关。
 */
private val DownloadSubmitScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

/**
 * 按贴入的分享链接自动选适配器：先用 share_parser 解析出 platform（id|code|platform），
 * 再取对应适配器；未接入/认不出则回退 quark（其 parseShare 会给出明确解析失败）。
 * 贴百度/迅雷/UC 链接时自动走各自真身，不再写死 quark。
 */
fun adapterForLink(url: String): PlatformAdapter {
    val plat = when (val r = PythonBridge.call("share_parser", "parse", url)) {
        is OpResult.Ok -> r.data.split("|").getOrNull(2) ?: ""
        else -> ""
    }
    return Registry.get(plat) ?: Registry.get("quark")!!
}

/** 上传用：把系统文件选择器返回的 content:// Uri 复制到 app 私有缓存，返回绝对路径。
 *  Chaquopy Python 只能读真实路径，不能直接读 Android Uri；失败返回 null（三态不折叠）。 */
private fun copyUriToCache(ctx: android.content.Context, uri: Uri): String? {
    return try {
        val name = uri.lastPathSegment?.substringAfterLast('/')
            ?.takeIf { it.isNotBlank() } ?: ("upload_" + System.currentTimeMillis())
        val dest = File(ctx.cacheDir, "up_" + System.currentTimeMillis() + "_" + name)
        val input = ctx.contentResolver.openInputStream(uri) ?: return null
        input.use { ins -> FileOutputStream(dest).use { out -> ins.copyTo(out) } }
        if (dest.length() <= 0L) null else dest.absolutePath
    } catch (e: Exception) {
        null
    }
}

/** 主界面：同一 apk 按授权码角色渲染不同可见页；全部为真调用（无演示数据） */
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        CrashCapture.install(this)   // P0.67 真机崩溃栈落盘，下一次启动可查看复制
        val deviceId = Settings.Secure.getString(contentResolver, Settings.Secure.ANDROID_ID) ?: "unknown"
        val lm = LicenseManager(this)
        val initialInfo = lm.currentInfo(deviceId)
        // P0.71 全功能通用诊断：启动时一次性注册所有探针（含以后上架的新功能在此加一行）
        DiagRegistry.register(VaultProbe())
        DiagRegistry.register(LedgerProbe(deviceId, initialInfo.role == Role.AUTHOR))
        DiagRegistry.register(AuthProbe(initialInfo.role))
        DiagRegistry.register(SopProbe())
        DiagRegistry.register(WorkshopProbe())
        DiagRegistry.register(NetDiskProbe())
        DiagRegistry.register(QuickJsProbe())
        DiagRegistry.register(LxPluginProbe())
        DiagRegistry.register(MusicProbe())   // v0.2.34：i Music 曲库接入诊断中心
        DiagRegistry.register(HistoryProbe())   // v0.2.37：留痕数据库（浏览/下载/操作/审计/轨迹）接入诊断
        DiagRegistry.register(ShareCleanProbe()) // v0.2.37：云盘净化判据健康度接入诊断
        TraceLog.trace(this, "启动", "App", "打开App")
        // P0.74 统一分享通道：冷启动由「分享到知源」带入文本，递送桥后自动填入资源表单
        ingestShareIntent(intent)
        setContent {
            var role by remember { mutableStateOf(initialInfo.role ?: Role.GUEST) }
            var license by remember { mutableStateOf(initialInfo) }
            CrystalTheme {
                AppShell(role, license, deviceId, onLicense = { code ->
                    val info = lm.checkCode(deviceId, code.trim())
                    // v0.2.2：builtin 是独立解锁种类、只解 i Music 曲库、不提权不改等级。
                    // 通用「授权码升级」入口拒绝落角色/不落盘，引导去 i Music「曲库解锁」（该链路只写独立标志）。
                    if (info.status == LicenseStatus.VALID && info.plan == "builtin") {
                        LicenseInfo(LicenseStatus.INVALID,
                            detail = "曲库解锁码请到 i Music 页右上角「曲库解锁」使用，不提升等级")
                    } else if (info.status == LicenseStatus.VALID) {
                        lm.saveCode(code.trim())
                        license = info
                        role = info.role ?: Role.GUEST
                        info
                    } else info
                })
                CrashReportDialog()
            }
        }
    }

    /** P0.74 统一分享通道：接收 ACTION_SEND(text/plain)，递送桥由资源表单消费 */
    private fun ingestShareIntent(i: Intent?) {
        if (i?.action != Intent.ACTION_SEND || i.type != "text/plain") return
        val text = i.getStringExtra(Intent.EXTRA_TEXT)?.trim()
        if (text.isNullOrBlank()) return
        val subject = i.getStringExtra(Intent.EXTRA_SUBJECT)?.trim().orEmpty()
        ShareBridge.offer(text, "系统分享", subject)
        TraceLog.trace(this, "统一分享通道", "App", "收到外部分享文本 ${text.length} 字")
    }

    /** 热启动：App 已在前台时再次「分享到知源」走 onNewIntent */
    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        ingestShareIntent(intent)
    }
}

/** P0.67 崩溃报告弹框：上次启动若崩溃，展示可复制的真实栈，供用户发给作者一次定位。 */
@Composable
private fun CrashReportDialog() {
    val ctx = LocalContext.current
    var rec by remember { mutableStateOf(CrashCapture.readLast(ctx)) }
    rec?.let { r ->
        AlertDialog(
            onDismissRequest = { CrashCapture.clear(ctx); rec = null },
            // P0.75 区分卡死与崩溃：ANR 走 watchdog 落盘，不是 Java 异常，文案如实反映。
            title = { Text(if (r.isAnr) "检测到上次卡死 · 主线程栈" else "检测到上次闪退 · 崩溃栈") },
            text = {
                Column(Modifier.verticalScroll(rememberScrollState())) {
                    Text(r.tag, style = MaterialTheme.typography.labelSmall, color = WARN)
                    Text(java.text.SimpleDateFormat("MM-dd HH:mm:ss", java.util.Locale.getDefault()).format(java.util.Date(r.time)),
                        style = MaterialTheme.typography.labelSmall, color = Color.Gray)
                    Spacer(Modifier.height(8.dp))
                    Text(r.stack, fontSize = 11.sp, fontFamily = androidx.compose.ui.text.font.FontFamily.Monospace)
                }
            },
            confirmButton = {
                TextButton(onClick = {
                    val cm = ctx.getSystemService(Context.CLIPBOARD_SERVICE) as? android.content.ClipboardManager
                    cm?.setPrimaryClip(android.content.ClipData.newPlainText("i安诊断栈", "${r.tag}\n${r.stack}"))
                    Toast.makeText(ctx, "诊断栈已复制，发给作者即可", Toast.LENGTH_SHORT).show()
                }) { Text("复制诊断栈") }
            },
            dismissButton = {
                TextButton(onClick = { CrashCapture.clear(ctx); rec = null }) { Text("清除并关闭") }
            },
        )
    }
}

private val OK = Color(0xFF2E7D32)
private val BAD = Color(0xFFC62828)
private val WARN = Color(0xFFEF6C00)
// 预览容器底色（夜间主题沿用；浅主题见 READ_PALETTES）
private val VIEWER_BG = Color(0xFF1C1C1E)

// 阅读器三主题：纸质(默认浅底深字)/护眼(米黄)/夜间(深底浅字)。与全 App 水晶浅玻璃风一致。
private data class ReadPalette(
    val bg: Color, val text: Color, val sub: Color,
    val barBg: Color, val barText: Color, val chipBg: Color, val chipText: Color,
    val label: String,
)
private val READ_PALETTES = listOf(
    ReadPalette(Color(0xFFFBF7EF), Color(0xFF2B2B2B), Color(0xFF8A8578),
        Color(0xEEFBF7EF), Color(0xFF4A3F2E), Color(0xCCFFFFFF), Color(0xFF4A3F2E), "纸质"),
    ReadPalette(Color(0xFFF5E9C8), Color(0xFF3A321F), Color(0xFF8A7B52),
        Color(0xEEF5E9C8), Color(0xFF5A4A20), Color(0xCCFFF7DB), Color(0xFF5A4A20), "护眼"),
    ReadPalette(VIEWER_BG, Color(0xFFF0F0F0), Color(0xFF9A9A9E),
        Color(0xEE2C2C30), Color.White, Color(0x33FFFFFF), Color.White, "夜间"),
)

// ── 水晶主题：单一真源，全 6 页统一配色（影视水晶版皮肤）──────────────────
private val CRYSTAL_PRIMARY = Color(0xFF6D5BD0)
private val CRYSTAL_PRIMARY_LIGHT = Color(0xFF9B8AE8)
private val CRYSTAL_BG_TOP = Color(0xFFF5C5C3)   // v0.2.40 启动页配色：顶 粉
private val CRYSTAL_BG_MID = Color(0xFFFBB1B6)    // 中 粉红
private val CRYSTAL_BG_BOTTOM = Color(0xFFF5E7CE) // 底 米色
private val CRYSTAL_GLASS = Color(0xCCFFFFFF)     // 白玻璃
private val CRYSTAL_STROKE = Color(0x99FFFFFF)    // 白描边
// 知源首页黄底主题（稿 v13：采样自用户 App 图标底色）
private val BOX_A = Color(0xFFFAF1CF)
private val BOX_B = Color(0xFFF3E3A8)
private val BOX_LINE = Color(0xFFE8D9A8)
private val BOX_INNER = Color(0xFFFDF8E6)
private val BOX_LAV = Color(0xFFF4EFFF)
private val BoxBrush = Brush.linearGradient(listOf(BOX_A, BOX_B))

private val CrystalColors = lightColorScheme(
    primary = CRYSTAL_PRIMARY,
    onPrimary = Color.White,
    primaryContainer = Color(0xFFE8E3F8),
    onPrimaryContainer = Color(0xFF3E2E86),
    secondary = CRYSTAL_PRIMARY_LIGHT,
    secondaryContainer = Color(0xFFEEEAFB),
    onSecondaryContainer = Color(0xFF3E2E86),
    background = CRYSTAL_BG_TOP,
    onBackground = Color(0xFF1A1A2E),
    surface = Color.White,
    onSurface = Color(0xFF1A1A2E),
    surfaceVariant = Color(0xFFF0EEFA),
    onSurfaceVariant = Color(0xFF555570),
)

@Composable
fun CrystalTheme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = CrystalColors, content = content)
}

/** v0.2.40 渐变背景：启动页配色 顶粉→中粉红→底米，全 App 统一品牌底 */
private val CrystalBgBrush = Brush.verticalGradient(listOf(CRYSTAL_BG_TOP, CRYSTAL_BG_MID, CRYSTAL_BG_BOTTOM))

/** v0.2.40 统一入口：六板块操作说明按 tab 生成（集中单一真源，悬浮 HelpFold 用） */
private fun helpTextOf(tabName: String, role: Role, accountAuthor: Boolean): String = when (tabName) {
    "首页" -> "公告看通知、资源贴链接提交与搜索、群聊互通、知源看权益；资源支持粘贴净化+测活，坏链自动换源。"
    "云盘" -> "点未绑定图标登录、已绑定图标进目录；长按拖动排序、拖到顶部移入密码箱。绑定后点文件即预览，下载点文件右侧「⋯」。"
    "工坊" -> "点图标进具体操作；云盘净化全员可用，链接下载/源头采料需钻石+、违禁词需黄金+，🔒项到权益升级；长按可拖动排序。"
    "中台" -> if (RoleGate.canEditRules(role) || accountAuthor)
        "作者可签发授权码/改规则/查台账；规则读自 assets/rules，审计为本地真实日志、看板为公网统计。🔒项到权益升级。"
    else "只读号可看规则/审计/看板/需求/签发台账，不能签发或改规则；🔒项到权益升级。"
    "权益" -> "点方块查看该项细则，长按可拖动排序；授权码离线验签（无服务器），cookie 只存本机；浏览/下载/操作三卡为本地留痕。"
    "宝藏" -> "按板块选教程：云盘/账号/会员/下载/授权/工坊/规范/更多；每条含症状→根因→步骤→脚本→验证，可照抄可溯源。"
    else -> ""
}

/**
 * v0.2.40 统一入口：悬浮操作说明——固定在底栏上方、向上展开（内容在按钮上方）。
 * 六板块共用一份，位置/方向一次定死；用户点按钮内容向上冒出，底栏与页面滚动不受影响。
 */
@Composable
private fun HelpFold(text: String, modifier: Modifier = Modifier) {
    var expanded by remember { mutableStateOf(false) }
    Column(modifier, horizontalAlignment = Alignment.CenterHorizontally) {
        if (expanded && text.isNotBlank())
            Box(Modifier.fillMaxWidth().clip(RoundedCornerShape(10.dp))
                .background(Color(0xEEFFFDF5)).border(1.dp, BOX_LINE, RoundedCornerShape(10.dp))
                .padding(horizontal = 10.dp, vertical = 8.dp)) {
                Text(text, fontSize = 11.sp, color = Color(0xFF8B8470), lineHeight = 16.sp)
            }
        TextButton(onClick = { expanded = !expanded }) {
            Text(if (expanded) "▾ 收起操作说明" else "▸ 操作说明",
                fontSize = 11.sp, color = Color(0xFF8B8470))
        }
    }
}

/** v0.4.0 水晶面板统一方格：一种样式走到底，细线图标 14px + 文字 11sp 居中，无大小/颜色差异 */
@Composable
private fun PanelActionCell(icon: String, label: String, enabled: Boolean = true, locked: Boolean = false, onClick: () -> Unit) {
    // v0.7.0：等级锁定格可见但打不开——灰显 + 🔒 角标，仍可点（点了弹升级引导），刺激升级。
    val fg = if (locked) Color(0xFF9A9AB0) else CRYSTAL_PRIMARY
    Box {
        OutlinedButton(
            onClick = onClick, enabled = enabled,
            modifier = Modifier.fillMaxWidth().height(52.dp),
            border = BorderStroke(1.dp, if (locked) Color(0xFFC9C4DD) else CRYSTAL_PRIMARY),
            shape = RoundedCornerShape(14.dp),
            colors = ButtonDefaults.outlinedButtonColors(contentColor = fg, containerColor = Color.Transparent),
            contentPadding = PaddingValues(4.dp)
        ) {
            Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center) {
                Text(icon, fontSize = 14.sp, lineHeight = 16.sp)
                Text(label, fontSize = 11.sp, maxLines = 1)
            }
        }
        if (locked) Text("🔒", fontSize = 10.sp, modifier = Modifier.align(Alignment.TopEnd).padding(3.dp))
    }
}

/** 紫蓝渐变 + 高光的水晶主按钮 */
@Composable
private fun CrystalButton(text: String, onClick: () -> Unit, modifier: Modifier = Modifier, enabled: Boolean = true) {
    Button(onClick = onClick, enabled = enabled,
        modifier = modifier.background(Brush.horizontalGradient(listOf(CRYSTAL_PRIMARY, CRYSTAL_PRIMARY_LIGHT)),
            RoundedCornerShape(28.dp)),
        colors = ButtonDefaults.buttonColors(containerColor = Color.Transparent)) {
        Text(text, fontWeight = FontWeight.Medium)
    }
}

/** 阅读器玻璃小按钮：颜色随主题（默认白玻璃，夜间沿用），替代深灰文字按钮 */
@Composable
private fun ViewerGlassButton(text: String, onClick: () -> Unit, enabled: Boolean = true,
                              pal: ReadPalette? = null) {
    val fg = pal?.chipText ?: Color.White
    val bg = pal?.chipBg ?: Color.White.copy(alpha = 0.16f)
    val st = if (pal != null) pal.text.copy(alpha = 0.3f) else Color.White.copy(alpha = 0.5f)
    Box(
        Modifier.clip(RoundedCornerShape(50))
            .background(bg)
            .border(1.dp, st, RoundedCornerShape(50))
            .clickable(enabled = enabled, onClick = onClick)
            .padding(horizontal = 13.dp, vertical = 7.dp),
        contentAlignment = Alignment.Center
    ) {
        Text(text, color = fg, fontSize = 12.sp, fontWeight = FontWeight.Medium)
    }
}

/** 阅读器顶栏紫蓝渐变玻璃刷（单一真源，InAppViewer 用） */
private val ViewerBarBrush = Brush.horizontalGradient(
    listOf(CRYSTAL_PRIMARY, CRYSTAL_PRIMARY_LIGHT)
)

// ── 下载进度：引擎写 side-car state 文件（DL|done|total），Kotlin 轮询显示 ────
private data class DlProgress(val pct: Int, val done: Long, val total: Long,
                              val status: String = "DL", val speed: String = "",
                              val diag: String = "")

// ── 云盘全盘搜索命中：平台 + 文件/文件夹 + 所在目录栈（点击可跳转定位）──────
data class CloudHit(
    val platform: String,
    val file: NetFile,
    val dirStack: List<Pair<String, String>>,  // 从根到所在目录的 [(fid,name)]，不含命中项自身
)
// 跳转请求：切到云盘 tab 后进入指定平台的指定目录（dirStack），并可选高亮文件
data class CloudNav(
    val platform: String,
    val dirStack: List<Pair<String, String>>,
    val highlightId: String = "",
)
// 中台图标格：key 用于展开匹配，icon 为图形符号，label 文案，tint 圆角色，badge 角标（如历史条数）
data class ConsoleTile(
    val key: String,
    val icon: String,
    val label: String,
    val tint: Color,
    val badge: String = "",
    /** 矩阵功能名（RightsTable 真源键）：按档位列独立取值定锁定态，空=全员可见。 */
    val rightKey: String = "",
)

// side-car .diag：引擎写 DIAG|206/200|分片数|并发峰值|限流次数|说明。
// 目的是让"16线程是否真并发"在真机上一眼可见——下载慢时能判定单流退化 vs 账号限速。
private fun parseDlDiag(stateFile: File): String = try {
    val df = File(stateFile.absolutePath + ".diag")
    if (!df.exists()) "" else {
        val p = df.readText().trim().split("|")
        if (p.size >= 5 && p[0] == "DIAG")
            "并发 ${p[3]}/${p[2]} · ${p[1]}" + (if (p[4] != "0") " · 限流${p[4]}次" else "") +
                (if (p.size > 5 && p[5].isNotBlank()) " · ${p[5]}" else "")
        else ""
    }
} catch (_: Exception) { "" }

private fun parseDlState(f: File): DlProgress? = try {
    if (!f.exists()) null else {
        val p = f.readText().trim().split("|")
        if (p.size < 3) null else {
            val d = p[1].toLongOrNull() ?: 0L
            val t = p[2].toLongOrNull() ?: 0L
            DlProgress(if (t > 0) (d * 100 / t).toInt().coerceIn(0, 100) else 0, d, t, p[0],
                diag = parseDlDiag(f))
        }
    }
} catch (_: Exception) { null }

/** epochDay：与云函数 day() 逐字同口径（UTC+8 时间戳偏移后整除 86400）。
 *  用 Calendar 自造编码会与云端 last_day 绝对值错位 → gap 误判断签归零，故必须用同一公式。 */
private fun localEpochDay(): Long = (System.currentTimeMillis() + 8 * 3600_000L) / 86_400_000L

private fun fmtSize(b: Long): String = when {
    b >= (1L shl 30) -> "%.2fGB".format(b / (1L shl 30).toFloat())
    b >= (1L shl 20) -> "%.1fMB".format(b / (1L shl 20).toFloat())
    b >= (1L shl 10) -> "%.0fKB".format(b / (1L shl 10).toFloat())
    else -> "${b}B"
}



/** 从 Compose Context 里剥离 ContextWrapper 找到宿主 Activity（全屏切系统栏用）。 */
private fun findActivity(ctx: Context): android.app.Activity? {
    var c = ctx
    while (c is android.content.ContextWrapper) {
        if (c is android.app.Activity) return c
        c = c.baseContext ?: break
    }
    return null
}


/** 五级等级徽章：渐变胶囊 + 符号，配色对齐方案效果图（星耀紫金/钻石冰蓝/体验青绿/黄金暖金/青铜铜棕） */
@Composable
private fun LevelBadge(role: Role, large: Boolean = false) {
    val (label, icon, c1, c2, c3) = when (role) {
        Role.AUTHOR  -> Quad("星耀", "✦", 0xFF6D5BD0, 0xFFB08AE8, 0xFFE7C46A)
        Role.DIAMOND -> Quad("钻石", "❖", 0xFF4FA6D8, 0xFF7FD4E8, 0xFFBEEAF2)
        Role.TRIAL   -> Quad("体验", "◈", 0xFF1F9C86, 0xFF3CC5A6, 0xFF9CE8D2)
        Role.USER    -> Quad("黄金", "◆", 0xFFD9A02E, 0xFFF0C85A, 0xFFF7E2A0)
        Role.GUEST   -> Quad("青铜", "⬟", 0xFF9A6B4F, 0xFFC08A64, 0xFFDDB08C)
    }
    Box(
        modifier = Modifier
            .clip(RoundedCornerShape(40.dp))
            .background(Brush.linearGradient(listOf(Color(c1), Color(c2), Color(c3))))
            .padding(horizontal = if (large) 12.dp else 9.dp, vertical = if (large) 5.dp else 3.dp),
        contentAlignment = Alignment.Center
    ) {
        Text("$icon $label", color = Color.White, fontWeight = FontWeight.Bold,
            fontSize = if (large) 14.sp else 12.sp)
    }
}

private data class Quad(val label: String, val icon: String, val c1: Long, val c2: Long, val c3: Long)

/** 服务端有效档位字符串 → Role（联动后同时驱动门禁+配额+显示，不再只做显示）。未知值回 null 让调用方回退本机码。
 *  六档与 board_store.py TIER_QUOTA / roleOfTier 对齐：TRIAL=体验档（权限同钻石、配额20）。 */
private fun roleOfTier(tier: String?): Role? = when (tier?.uppercase()) {
    "STAR" -> Role.AUTHOR
    "DIAMOND" -> Role.DIAMOND
    "TRIAL" -> Role.TRIAL
    "GOLD" -> Role.USER
    "BRONZE" -> Role.GUEST
    else -> null
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AppShell(baseRole: Role, license: LicenseInfo = LicenseInfo(), deviceId: String = "", onLicense: (String) -> LicenseInfo = { LicenseInfo() }) {
    val navCtx = LocalContext.current
    // 账号作者号（服务端账本真值）：whoami 账号+hash 自证只读，失败/未登录 fail-closed=false。
    var accountAuthor by remember { mutableStateOf(false) }
    var accountRole by remember { mutableStateOf("") }
    // 联动真源：功能门禁/配额/徽章统一读 activeRole；验签身份 baseRole 只作 baseline，不随切档写。
    var activeRole by remember { mutableStateOf(baseRole) }
    // 作者 baseline：本机 AUTHOR 码 OR 账号 AUTHOR 号，只置一次；后门「恢复作者」据此还原，防自锁。
    var authorBaseline by remember { mutableStateOf(baseRole == Role.AUTHOR) }
    // v0.7.86 源头根治「作者切档卡因 whoami 单次失败永久隐藏」：三态可见 + 可重试，不再吞失败折叠成假 false。
    // 真因：whoami 只在 LaunchedEffect(Unit) 跑一次、runCatching.getOrNull() 吞异常，冷启动网络抖动即永久 authorBaseline=false。
    var whoamiRetry by remember { mutableIntStateOf(0) }      // 重试计数：变更即重跑 whoami
    var whoamiErr by remember { mutableStateOf("") }          // 失败原因（空=未失败/成功）
    var whoamiBusy by remember { mutableStateOf(false) }
    LaunchedEffect(whoamiRetry) {
        whoamiBusy = true
        val res = withContext(Dispatchers.IO) { runCatching { BoardClient.whoami(navCtx) } }
        whoamiBusy = false
        val r = res.getOrNull()
        if (r != null) {
            whoamiErr = ""
            accountRole = r.role
            if (r.role == "AUTHOR") {
                authorBaseline = true
                // 跨设备：仅服务端处于测试档（testTier 非空）才套用该档（B 机切青铜同步降权）；
                // 否则作者号恒为 AUTHOR——防真实 tier 非 STAR 时被 whoami 误判成青铜（用户原诉）。
                activeRole = if (r.testTier.isNotBlank()) (roleOfTier(r.tier) ?: Role.AUTHOR) else Role.AUTHOR
            } else {
                activeRole = baseRole
            }
        } else {
            // 失败如实记原因，不静默折叠；账号卡据此显示「重新识别」入口，不再永久隐藏切档卡。
            whoamiErr = res.exceptionOrNull()?.message?.take(60) ?: "云端无响应"
        }
    }
    // 全局重试入口：账号卡点「重新识别」即触发（无参回调经 AppNav 传，不改任何函数签名）
    AppNav.retryIdentity = { whoamiRetry++ }
    AppNav.whoamiErr = whoamiErr
    AppNav.whoamiBusy = whoamiBusy
    // 普通用户升级/回退：验签码一变立即跟随；作者则由服务端档位接管（上面 whoami 分支），不被本机码回退覆盖
    LaunchedEffect(baseRole) {
        if (!authorBaseline) activeRole = baseRole
        if (baseRole == Role.AUTHOR) authorBaseline = true
    }
    // ── 设备门禁（v0.2.0）：存量豁免；新用户联网判体验档/青铜/锁设备 ──
    // 放在 baseRole/whoami 之后声明：首次组合时最后执行，新的 activeRole 不被旧逻辑覆盖。
    var accessDecision by remember { mutableStateOf<AccessGate.Decision?>(null) }
    var gateRetry by remember { mutableIntStateOf(0) }
    LaunchedEffect(deviceId, gateRetry, baseRole) {
        val lm0 = LicenseManager(navCtx)
        val legacy = lm0.hasAnyCode() || AccountStore.isLoggedIn(navCtx)
        val res = withContext(Dispatchers.IO) { runCatching { AccountClient.deviceState(deviceId) }.getOrNull() }
        val ds = if (res?.ok == true) res.deviceState else null
        val d = AccessGate.decide(legacy, AccountStore.isLoggedIn(navCtx), ds)
        accessDecision = d
        if (!legacy && d.verdict != AccessGate.Verdict.LOCKED) {
            when (d.verdict) {
                AccessGate.Verdict.TRIAL -> activeRole = Role.TRIAL
                AccessGate.Verdict.BRONZE -> activeRole = Role.GUEST
                else -> Unit
            }
        }
    }
    AppNav.reloadAccess = { gateRetry++ }
    val isAuthor = activeRole == Role.AUTHOR
    val displayRole = activeRole
    // 底部导航显示顺序：order 存 tab 名；业务索引用 tabs 原表（见下方 displayTabs），重排不错位
    val navOrder = remember { OrderStore.read(navCtx, "nav", listOf("首页", "云盘", "工坊", "中台", "权益", "宝藏")) }
    fun OrderStore.saveNav() = OrderStore.write(navCtx, "nav", navOrder)
    var tab by remember { mutableIntStateOf(0) }
    // v0.2.58 架构根治：i Music 二级全屏页状态提升到 AppShell 顶层——渲染在 AppShell 滚动 Column
    // 之外，直接拿 Box(fillMaxSize) 的有限屏高。旧实现把 musicOpen 埋在 PipelineScreen 内，
    // 内部 return 切不断外层 Column(verticalScroll) 的 infinite max height 约束 → 根 LazyColumn
    // 拿 infinity 必崩（两次真机未捕获崩溃实证，CheckScrollableContainerConstraints.kt:35）。
    var musicFullscreen by remember { mutableStateOf(false) }
    // 浏览器式 tab 历史栈：◀ 回退 / ▶ 前进（主页↔云盘↔中台↔宝藏…都入栈）
    var tabHistory by remember { mutableStateOf(listOf(0)) }
    var tabCursor by remember { mutableIntStateOf(0) }
    val pageScroll = rememberScrollState()
    val tabs = buildList {
        add("首页"); add("云盘"); add("工坊")
        add("中台")   // 历史并入中台：所有角色可见，历史两卡全开放、管理卡按 role 门禁
        add("权益")
        add("宝藏")   // 知识库：每次修复留痕，可溯源（首版云盘/百度 9 条 SOP）
    }
    fun goTab(i: Int) {
        if (tab == i) return
        val trimmed = tabHistory.take(tabCursor + 1)
        tabHistory = if (trimmed.lastOrNull() == i) trimmed else trimmed + i
        tabCursor = tabHistory.lastIndex
        tab = i
        // P0.71 跨板块轨迹：切 tab 即记一步，任意板块崩溃都能钉死"崩在哪个板块"
        try { TraceLog.trace(navCtx, tabs.getOrNull(i) ?: "未知板块", "tab", "切换到${tabs.getOrNull(i) ?: "未知"}") } catch (_: Throwable) {}
    }
    fun tabBack() { if (tabCursor > 0) { tabCursor--; tab = tabHistory[tabCursor] } }
    fun tabForward() { if (tabCursor < tabHistory.lastIndex) { tabCursor++; tab = tabHistory[tabCursor] } }

    // P0.74 统一分享通道：桥一有递送就跳首页资源 tab，HomeScreen 以 shareSeq 消费原文。
    // 用 remember 保存 seq 快照，避免热启动 onNewIntent 在首页时只更新 seq 却不触发跳转。
    var shareJump by remember { mutableIntStateOf(ShareBridge.seq) }
    LaunchedEffect(ShareBridge.seq) {
        if (ShareBridge.seq > shareJump) {
            shareJump = ShareBridge.seq
            goTab(tabs.indexOf("首页"))
        }
    }

    Scaffold(
        containerColor = Color.Transparent,
        bottomBar = {
            // 悬浮水晶胶囊底栏：圆形图标 + 小字，选中紫蓝渐变高亮（照视频样式）
            Box(Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 10.dp)) {
                Row(
                    Modifier.fillMaxWidth().clip(RoundedCornerShape(40.dp))
                        .background(CRYSTAL_GLASS)
                        .border(1.dp, CRYSTAL_STROKE, RoundedCornerShape(40.dp))
                        .padding(vertical = 6.dp, horizontal = 2.dp),
                    horizontalArrangement = Arrangement.SpaceAround,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    navOrder.forEach { t ->
                        val i = tabs.indexOf(t)   // 业务索引：按原表反查，显示顺序与业务解耦
                        if (i < 0) return@forEach
                        val selected = tab == i
                        Column(
                            Modifier.weight(1f).clip(RoundedCornerShape(26.dp))
                                .reorderDrag(t, navOrder, { OrderStore.saveNav() })
                                .clickable { goTab(i) }.padding(vertical = 4.dp),
                            horizontalAlignment = Alignment.CenterHorizontally,
                            verticalArrangement = Arrangement.spacedBy(3.dp)
                        ) {
                            Box(
                                Modifier.size(38.dp).clip(RoundedCornerShape(19.dp))
                                    .then(if (selected) Modifier.background(
                                        Brush.horizontalGradient(listOf(CRYSTAL_PRIMARY, CRYSTAL_PRIMARY_LIGHT)),
                                        RoundedCornerShape(19.dp)) else Modifier),
                                contentAlignment = Alignment.Center
                            ) {
                                NavGlyph(t, if (selected) Color.White else Color(0xFF777790))
                            }
                            Text(navLabel(t), fontSize = 11.sp,
                                color = if (selected) CRYSTAL_PRIMARY else Color(0xFF777790),
                                fontWeight = if (selected) FontWeight.Bold else FontWeight.Normal)
                        }
                    }
                }
            }
        },
    ) { pad ->
        Box(Modifier.fillMaxSize().background(CrystalBgBrush)) {
            // 把 tab 历史栈与滚动条注入全局基座，供各页面方向盘共用
            LaunchedEffect(Unit) {
                AppNav.back = { tabBack() }
                AppNav.forward = { tabForward() }
            }
            // P0.62 系统返回键：优先消费二级页返回栈（签到→权益），栈空才回退 tab
            BackHandler(enabled = true) { AppNav.pop() }
            AppNav.scrollState = pageScroll
            AppNav.scrollScope = rememberCoroutineScope()

            // 底座方向盘：◀▶ 走 tab 历史栈、▲▼ 滚动当前页；中心显示 tab 位置 N/6。
            // 云盘/宝藏页会用各自的 NavPadEffect 覆盖成更贴页面的动作（目录层级/SOP 上下篇）。
            NavPadEffect(NavPadHub.Actions(
                label = "${tab + 1}/${tabs.size}",
                up = { AppNav.scrollBy(-420) },
                down = { AppNav.scrollBy(420) },
                back = { if (!AppNav.popIfPresent()) tabBack() },
                forward = { tabForward() },
            ))

            // v0.2.58 架构根治：i Music 二级全屏页在滚动 Column 之外渲染——
            // 原实现嵌在工坊 tab 的 Column(verticalScroll) 内（PipelineScreen 内部 return 切不断宿主约束），
            // 根 LazyColumn(fillMaxSize) 拿到 infinite max height → 真机崩溃两次。
            // 这里把 musicFullscreen 分支提到 Box(fillMaxSize) 直接子级、与滚动 Column 平级互斥，
            // MusicScreen 拿到 Box 的有限屏高；其余 tab 维持原 verticalScroll 结构不变。
            if (musicFullscreen) {
                // INSTR-076 E9-1/E9-3：全屏音乐页此前未吃 Scaffold 的 pad——底部被胶囊导航盖住、
                // 顶部封面压住状态栏时间。此处补状态栏安全区 + Scaffold bottomBar 内边距，
                // Box(fillMaxSize) 仍给 MusicScreen 有限高（不回退 infinite 崩溃）。
                Box(Modifier.fillMaxSize().statusBarsPadding().padding(pad)) {
                    MusicScreen(deviceId) { musicFullscreen = false }
                }
            } else {
                Column(Modifier.padding(pad).fillMaxSize()
                    .then(if (tabs.getOrNull(tab) == "首页") Modifier else Modifier.verticalScroll(pageScroll))) {
                    when (tabs.getOrNull(tab)) {
                        "首页" -> HomeScreen(deviceId, license,
                            onGoPipeline = { goTab(tabs.indexOf("工坊")) },
                            onGoProfile = { goTab(tabs.indexOf("权益")) },
                            accountAuthor = accountAuthor, activeRole = activeRole)
                        "云盘" -> NetDiskScreen(activeRole, deviceId)
                        "工坊" -> PipelineScreen(deviceId, activeRole,
                            onOpenMusic = { musicFullscreen = true })
                        "中台" -> ConsoleScreen(deviceId, activeRole, isAuthor)
                        "权益" -> ProfileScreen(activeRole, license, deviceId, onLicense, authorBaseline, accountRole, displayRole,
                            onTierChanged = { activeRole = roleOfTier(it) ?: baseRole },
                            onRestoreAuthor = { activeRole = Role.AUTHOR })
                        "宝藏" -> TreasureScreen(activeRole)
                    }
                }
            }
            // v0.2.40 统一入口：悬浮操作说明——固定底栏上方、六板块共用，向上展开
            // INSTR-076 E9-2：音乐全屏页此浮层会盖住列表标题（用户截图实证），该页不渲染浮层，
            // 从源头去掉遮挡；其余板块浮层保留。
            if (!musicFullscreen) {
                Box(Modifier.align(Alignment.BottomCenter).padding(bottom = 92.dp, start = 16.dp, end = 16.dp)) {
                    HelpFold(helpTextOf(tabs.getOrNull(tab) ?: "", activeRole, isAuthor))
                }
            }
            // P0.66 左边缘右滑返回（同视频"后退"）：贴左边缘 22dp 起手向右滑 → 消费二级页返回栈。
            // 点击不 consume 可穿透；栈空 popIfPresent 返回 false，不误退 tab；方向盘 z 更高不受影响。
            Box(
                Modifier.align(Alignment.CenterStart).fillMaxHeight().width(22.dp)
                    .pointerInput(Unit) {
                        var total = 0f
                        var fired = false
                        detectHorizontalDragGestures(
                            onDragStart = { total = 0f; fired = false },
                            onDragEnd = { total = 0f; fired = false },
                            onDragCancel = { total = 0f; fired = false },
                        ) { change, dragAmount ->
                            if (change.isConsumed) return@detectHorizontalDragGestures
                            total += if (dragAmount > 0f) dragAmount else dragAmount * 0.5f
                            if (total > 110f && !fired) {
                                fired = true
                                AppNav.popIfPresent()
                            }
                        }
                    }
            )
            // 全局悬浮方向盘：单一真源，挂一次；各页面用 NavPadEffect 注册自己的动作
            NavPadHost()
            // 设备锁页：体验到期未注册/被封禁时整页覆盖，唯一出路是注册/登录
            if (accessDecision?.verdict == AccessGate.Verdict.LOCKED) {
                AccessLockScreen(deviceId, accessDecision?.reason ?: "设备已锁定") { gateRetry++ }
            }
        }
    }
}

/** v0.7.64 导航显示名：内部 id 保持原值（OrderStore 持久化/业务索引不迁移），仅渲染层改名。 */
private fun navLabel(name: String) = when (name) {
    "首页" -> "i安"
    "宝藏" -> "SOP"   // 内部 id 不动，仅显示名改为 SOP（知识库）
    else -> name
}

/** v0.7.64 首页内入口显示名：资源→分享、知源→教程（内部 subTabs id 不动，when(sub) 索引不漂移）。 */
private fun subLabel(name: String) = when (name) {
    "资源" -> "分享"
    "知源" -> "教程"
    else -> name
}

/** 底栏矢量图标：用 Canvas 画，避免 emoji 被系统渲染成彩色方块 */
@Composable
private fun NavGlyph(name: String, tint: Color) {
    Canvas(Modifier.size(22.dp)) {
        val s = size.width
        val st = Stroke(s * 0.11f)
        when (name) {
            "首页" -> drawPath(Path().apply {
                moveTo(s * 0.14f, s * 0.46f); lineTo(s * 0.5f, s * 0.16f); lineTo(s * 0.86f, s * 0.46f)
                moveTo(s * 0.26f, s * 0.44f); lineTo(s * 0.26f, s * 0.86f)
                lineTo(s * 0.74f, s * 0.86f); lineTo(s * 0.74f, s * 0.44f)
            }, tint, style = st)
            "云盘" -> {
                drawCircle(tint, s * 0.19f, androidx.compose.ui.geometry.Offset(s * 0.34f, s * 0.60f), style = st)
                drawCircle(tint, s * 0.26f, androidx.compose.ui.geometry.Offset(s * 0.60f, s * 0.52f), style = st)
                drawLine(tint, androidx.compose.ui.geometry.Offset(s * 0.24f, s * 0.76f),
                    androidx.compose.ui.geometry.Offset(s * 0.80f, s * 0.76f), s * 0.10f)
            }
            "工坊" -> for (i in 0..2) {
                val y = s * (0.30f + i * 0.22f)
                drawCircle(tint, s * 0.05f, androidx.compose.ui.geometry.Offset(s * 0.20f, y))
                drawLine(tint, androidx.compose.ui.geometry.Offset(s * 0.32f, y),
                    androidx.compose.ui.geometry.Offset(s * 0.86f, y), s * 0.09f)
            }
            "历史" -> {
                drawCircle(tint, s * 0.34f, androidx.compose.ui.geometry.Offset(s * 0.5f, s * 0.5f), style = st)
                drawLine(tint, androidx.compose.ui.geometry.Offset(s * 0.5f, s * 0.5f),
                    androidx.compose.ui.geometry.Offset(s * 0.5f, s * 0.28f), s * 0.09f)
                drawLine(tint, androidx.compose.ui.geometry.Offset(s * 0.5f, s * 0.5f),
                    androidx.compose.ui.geometry.Offset(s * 0.68f, s * 0.56f), s * 0.09f)
            }
            "中台" -> {
                drawRect(tint, androidx.compose.ui.geometry.Offset(s * 0.14f, s * 0.14f),
                    androidx.compose.ui.geometry.Size(s * 0.32f, s * 0.32f), style = st)
                drawRect(tint, androidx.compose.ui.geometry.Offset(s * 0.54f, s * 0.14f),
                    androidx.compose.ui.geometry.Size(s * 0.32f, s * 0.32f), style = st)
                drawRect(tint, androidx.compose.ui.geometry.Offset(s * 0.14f, s * 0.54f),
                    androidx.compose.ui.geometry.Size(s * 0.32f, s * 0.32f), style = st)
                drawRect(tint, androidx.compose.ui.geometry.Offset(s * 0.54f, s * 0.54f),
                    androidx.compose.ui.geometry.Size(s * 0.32f, s * 0.32f), style = st)
            }
            "宝藏" -> { // 宝箱：箱盖弧 + 箱体 + 锁扣
                drawPath(Path().apply {
                    moveTo(s * 0.16f, s * 0.44f)
                    lineTo(s * 0.20f, s * 0.30f); lineTo(s * 0.80f, s * 0.30f); lineTo(s * 0.84f, s * 0.44f)
                }, tint, style = st)
                drawRect(tint, androidx.compose.ui.geometry.Offset(s * 0.18f, s * 0.44f),
                    androidx.compose.ui.geometry.Size(s * 0.64f, s * 0.40f), style = st)
                drawLine(tint, androidx.compose.ui.geometry.Offset(s * 0.18f, s * 0.52f),
                    androidx.compose.ui.geometry.Offset(s * 0.82f, s * 0.52f), s * 0.08f)
                drawCircle(tint, s * 0.05f, androidx.compose.ui.geometry.Offset(s * 0.5f, s * 0.58f))
            }
            else -> { // 我的：圆头 + 肩
                drawCircle(tint, s * 0.14f, androidx.compose.ui.geometry.Offset(s * 0.5f, s * 0.33f), style = st)
                drawPath(Path().apply {
                    moveTo(s * 0.22f, s * 0.86f); lineTo(s * 0.30f, s * 0.62f)
                    lineTo(s * 0.70f, s * 0.62f); lineTo(s * 0.78f, s * 0.86f)
                }, tint, style = st)
            }
        }
    }
}

@Composable
private fun InfoHint(text: String) {
    PanelCard(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.secondaryContainer)) {
        Text(text, modifier = Modifier.padding(12.dp), style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSecondaryContainer)
    }
}

@Composable
private fun StatusBadge(verdict: String) {
    val c = when (verdict) {
        "有效", "alive", "pass" -> OK; "失效", "dead", "fail" -> BAD; else -> WARN
    }
    val label = when (verdict) {
        "alive", "pass" -> "有效"; "dead", "fail" -> "失效"; "unknown" -> "无法判定"; else -> verdict
    }
    Surface(color = c.copy(alpha = 0.12f), shape = MaterialTheme.shapes.small) {
        Text(label, color = c, fontSize = 12.sp, modifier = Modifier.padding(horizontal = 8.dp, vertical = 2.dp))
    }
}

// ── 首页三区块：转存 / 我分享的 / 用户分享的（规划锚点：会话 L26562）────────────
private fun fmtShareTs(ts: Long): String =
    java.text.SimpleDateFormat("MM-dd HH:mm", java.util.Locale.getDefault()).format(java.util.Date(ts))

@Composable
fun HomeScreen(deviceId: String, license: LicenseInfo = LicenseInfo(), onGoPipeline: () -> Unit, onGoProfile: () -> Unit = {}, accountAuthor: Boolean = false, activeRole: Role = Role.GUEST) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    val ledger = remember { LedgerStore(ctx, deviceId, activeRole == Role.AUTHOR) }
    var sub by remember { mutableIntStateOf(0) }   // 默认进第一个入口（公告）
    // 四个入口：公告/资源/群聊/知源（v0.1.1 提交入口统一：网盘/网站/官池三类提交并入「资源」）
    // 公告入口内做三胶囊（公告/搜索/反馈），默认落搜索；知源=权益页
    val subTabs = listOf("公告", "资源", "群聊", "知源")
    // 首页入口显示顺序：order 存入口名；业务索引 sub 仍按 subTabs 原表（when(sub) 依赖），重排不错位
    val subOrder = remember(VaultState.hiddenVersion) { OrderStore.read(ctx, "home", subTabs) }
    fun OrderStore.saveHome() = OrderStore.write(ctx, "home", subOrder)

    var input by remember { mutableStateOf("") }   // 链接或需求
    var note by remember { mutableStateOf("") }    // 说明 = 资源名称（自动识别，可改）
    var msg by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    // P3 一键测活：进度/结果三态统计；测活期间禁重复点击
    var probeBusy by remember { mutableStateOf(false) }
    var probeMsg by remember { mutableStateOf("") }
    var probeProgress by remember { mutableIntStateOf(0) }
    // v0.1.2 粘贴即整理 + 资源净化状态
    var pasteRaw by remember { mutableStateOf("") }       // 粘贴的原始文案（查看/撤销用）
    var pasteCode by remember { mutableStateOf("") }      // 净出的提取码（仅展示；Post 结构零改，不写入）
    var purifyDetail by remember { mutableStateOf("") }   // 四步净化结论摘要
    var purifyHit by remember { mutableStateOf(false) }   // 引流命中 → 不许上架
    var purifyAlive by remember { mutableStateOf<TriState?>(null) } // 测活三态；null=未测，FAIL 标失效
    var purifyForLink by remember { mutableStateOf("") }  // 净化结论只对此链接有效；链接变了即失效
    var purifyBusy by remember { mutableStateOf(false) }
    var showRaw by remember { mutableStateOf(false) }
    var posts by remember { mutableStateOf<List<LedgerStore.Post>>(emptyList()) }
    // 测活逐条结果（旁路 SP）+ 已归档案 + 异常筛选态：卡片角标/置顶分组/统计下钻的数据源
    var probeRecords by remember { mutableStateOf<Map<String, LedgerStore.ProbeRecord>>(emptyMap()) }
    var archivedPosts by remember { mutableStateOf<List<LedgerStore.Post>>(emptyList()) }
    var probeFilter by remember { mutableStateOf("") }  // ""全部 / unknown / dead / alive
    var chatStatus by remember { mutableStateOf("") }   // 广场连接状态（展示在"无限畅聊"后）
    var chatReady by remember { mutableStateOf(false) }
    var query by remember { mutableStateOf("") }   // 本板块搜索（资源 tab 顶部搜索卡与公告搜索页共用）
    // v0.7.15 搜索范围：全部 / 资源 / 群聊；群聊命中从云端账本 CHAT 历史真实拉取（不造假）
    var searchScope by remember { mutableStateOf("全部") }
    var chatHits by remember { mutableStateOf<List<ImHub.Msg>>(emptyList()) }
    var chatSearchMsg by remember { mutableStateOf("") }
    // 首页「公告」入口内三胶囊：0公告 / 1搜索(居中,固定默认) / 2反馈
    var noticeTab by remember { mutableIntStateOf(0) }   // 公告 tab：0公告 / 1反馈；搜索已统一到资源 tab
    var noticeCapsExpanded by remember { mutableStateOf(false) } // v0.2.40 公告/反馈胶囊默认折叠（同操作说明）
    var publishOpen by remember { mutableStateOf(false) }   // v0.7.17 发布表单折叠，默认收起、数据区置顶
    // 「资源」统一提交：类型胶囊 0网盘(OPEN_PAN) / 1书签(OPEN_SITE) / 2官池(OFFICIAL)
    var submitKind by remember { mutableIntStateOf(0) }
    val today = localEpochDay()
    val myTier = (runCatching { CheckInEngine.effectiveTier(ledger.loadCheckIn(), today) }
        .getOrDefault(Tier.baseOf(activeRole))).let {
        if (it == Tier.BRONZE) Tier.baseOf(activeRole) else it
    }
    val quota = myTier.dailyQuota
    val myHash = ledger.deviceHash(deviceId)
    val exempt = Tier.isExempt(myTier)

    // 历史改走 GitHub 私有仓：无 token / 网络失败 fail-closed，显示原因而不是空白当真。
    var historyErr by remember { mutableStateOf("") }
    // P0.75 防 ANR：loadPosts 内部 runBlocking(IO)+网络，改后台协程取数、回主线程更新 state。
    fun refresh() {
        scope.launch {
            val r = withContext(Dispatchers.IO) { runCatching { ledger.loadPosts() } }
            if (r.isSuccess) posts = r.getOrThrow()   // v0.7.17 失败保留上次数据，不清 0（三态诚实）
            historyErr = r.exceptionOrNull()?.message ?: ""
            // 测活留痕与归档案随刷新同步（旁路 SP 读本地，开销可忽略）
            probeRecords = withContext(Dispatchers.IO) { runCatching { ledger.loadProbeRecords() }.getOrDefault(emptyMap()) }
            archivedPosts = withContext(Dispatchers.IO) { runCatching { ledger.archived() }.getOrDefault(emptyList()) }
        }
    }
    // 首屏不卡：loadPosts 内部是 runBlocking(IO)，直接在 LaunchedEffect(Main) 调会阻塞主线程直到
    // GitHub 列目录+逐文件 GET 全部完成。改为 IO 线程取数、回主线程更新 state。
    LaunchedEffect(Unit) {
        val result = withContext(Dispatchers.IO) { runCatching { ledger.loadPosts() } }
        if (result.isSuccess) posts = result.getOrThrow()   // v0.7.17 失败保留，不清 0
        historyErr = result.exceptionOrNull()?.message ?: ""
        probeRecords = withContext(Dispatchers.IO) { runCatching { ledger.loadProbeRecords() }.getOrDefault(emptyMap()) }
        archivedPosts = withContext(Dispatchers.IO) { runCatching { ledger.archived() }.getOrDefault(emptyList()) }
    }
    // P2 自动刷新：每次切到「资源」tab 即从服务端重拉，看到别人新发/失效的更新（IO 线程，不阻塞）。
    LaunchedEffect(sub) {
        if (sub == 1) {
            val result = withContext(Dispatchers.IO) { runCatching { ledger.loadPosts() } }
            if (result.isSuccess) posts = result.getOrThrow()   // v0.7.17 失败保留，不清 0
            historyErr = result.exceptionOrNull()?.message ?: ""
        }
    }
    // v0.7.69 一键测活门禁单一真源：星耀（矩阵）或 作者号（服务端 whoami 自证）。
    // 与 canEditRules(role)||accountAuthor 同口径（:4503），展示与执行共用此函数，杜绝两张皮。
    fun canProbeNow(): Boolean = RoleGate.canProbe(activeRole ?: Role.GUEST) || accountAuthor

    // P3 一键测活：遍历全部发布资源逐条 HEAD 判活，FAIL 批量上报踢出，UNKNOWN 保留。
    fun runProbeAll() {
        // v0.7.69 逻辑双闸：星耀 或 作者号豁免（服务端 whoami 真值）；绕过 UI 直调也拦
        if (!canProbeNow()) {
            msg = "🔒 测活仅星耀/作者号可用，到「权益」页授权码升级"
            return
        }
        if (probeBusy) return
        probeBusy = true
        probeMsg = "测活中…"
        probeProgress = 0
        scope.launch {
            val result = runCatching { ledger.probeAll { done, total -> probeProgress = done; probeMsg = "测活 $done/$total" } }
            result.onSuccess { s ->
                // v0.7.17 同源：不再显示独立统计数字；胶囊/列表统一从 posts+probeRecords 派生，严格一致
                val fresh = withContext(Dispatchers.IO) { runCatching { ledger.loadPosts() } }
                if (fresh.isSuccess) posts = fresh.getOrThrow()   // 失败保留测活前列表，不清 0
                else historyErr = "刷新失败（保留上次数据）：${fresh.exceptionOrNull()?.message ?: "网络异常"}"
                probeRecords = withContext(Dispatchers.IO) { runCatching { ledger.loadProbeRecords() }.getOrDefault(emptyMap()) }
                archivedPosts = withContext(Dispatchers.IO) { runCatching { ledger.archived() }.getOrDefault(emptyList()) }
                probeMsg = if (s.total == 0) "暂无资源可测活" else "测活完成，列表已更新"
            }.onFailure { e ->
                probeMsg = "测活失败：${e.message ?: "网络异常"}（未改动任何资源）"
            }
            probeBusy = false
        }
    }

    // v0.1.2 粘贴即整理：整段原始文案 → share_parser.clean() 白名单抽 link/name/code → 预填表单。
    // 只产出预填值；无链接 fail-closed（保留原文不打扰），资源名填空框即"说明=资源名"。
    fun applyPaste(raw: String) {
        if (!raw.contains("http")) return
        when (val r = PythonBridge.call("share_parser", "clean", raw)) {
            is OpResult.Ok -> {
                val p = r.data.split("|")
                val link = p.getOrNull(0).orEmpty()
                if (link == "ERR" || link.isBlank()) { msg = "未识别到链接，请手动填写"; return }
                val name = p.getOrNull(1).orEmpty()
                val code = p.getOrNull(2).orEmpty()
                pasteRaw = raw
                input = link
                if (name.isNotBlank()) note = name
                pasteCode = code
                msg = "已自动识别" + (if (name.isNotBlank()) "资源名「$name」" else "链接") +
                    (if (code.isNotBlank()) " · 提取码 $code" else "")
            }
            else -> msg = "整理未成功，请手动填写"
        }
    }

    // 资源提交卡：粘贴后跑只读三步（解析 / 测活三态 / 引流净化），转存默认关。
    // 三态诚实（B-02）：Err/Unknown 记 UNKNOWN，不折叠成失效；结论只针对当前 input（purifyForLink）。
    fun runResourcePurify(linkText: String) {
        val target = linkText.trim()
        if (target.isBlank()) { purifyDetail = ""; return }
        purifyBusy = true
        scope.launch {
            val out = runPurify(target, ctx, deviceId,
                listOf("解析链接", "测活（三态）", "引流净化", "自动转存"),
                listOf(true, true, true, false), "资源测活", needFileList = false)
            purifyForLink = target
            purifyAlive = if (out.aliveKnown) out.alive else null
            purifyHit = out.adHit
            purifyDetail = buildString {
                append("解析：").append(if (out.share != null) "完成" else "失败")
                    .append(" · 测活：").append(if (out.aliveKnown) out.alive.name else "无法判定")
                    .append(" · 引流：").append(out.adDetail)
                if (out.adHit) append("\n⛔ 含引流内容，净化未通过，不能上架")
                else if (out.aliveKnown && out.alive == TriState.FAIL) append("\n⚠ 链接已失效，可提交但会标注失效")
                else if (!out.aliveKnown) append("\n测活无法判定，如实标注，不阻断提交")
            }
            purifyBusy = false
        }
    }

    // P0.74 统一分享通道消费端：桥递送的原文（云盘真身分享 / 系统分享面板 / 网页端复制）
    // 统一在这里落到「资源」网盘表单——切 tab、定类型、粘贴整理、跑只读净化。
    // 新网盘零改：只要 share() 产出链接并 offer，自动复用本段。
    LaunchedEffect(ShareBridge.seq) {
        val p = ShareBridge.take() ?: return@LaunchedEffect
        sub = subTabs.indexOf("资源").coerceAtLeast(0)
        submitKind = 0
        input = ""; note = ""; pasteCode = ""; pasteRaw = ""; purifyDetail = ""
        applyPaste(p.raw)
        // 携带名（被分享文件的真名）优先；applyPaste 只从原文抽到时才写 note，这里覆盖为源头真名
        if (p.name.isNotBlank()) note = p.name
        if (submitKind == 0 && input.isNotBlank()) runResourcePurify(input)
        msg = "已从${p.source}导入" + (if (note.isNotBlank()) "，资源名「${note}」" else "") + "，请核对后提交"
    }

    // 发布配额按板块独立计数：网盘/网站各自 every-day 上限（青铜5/黄金10/钻石20/星耀不限）
    fun todayCount(kind: LedgerStore.Kind): Int = posts.count {
        it.deviceHash == myHash && it.kind == kind && it.ts / 86_400_000L == today
    }
    // v0.1.1 提交入口统一：判断源从 sub 改为 submitKind（0网盘/1书签/2官池），不再依赖板块索引
    fun submitPost() {
        if (input.isBlank()) { msg = "请先填内容"; return@submitPost }
        val kind = when (submitKind) {
            1 -> LedgerStore.Kind.OPEN_SITE   // 书签（原网站）
            2 -> LedgerStore.Kind.OFFICIAL    // 官池
            else -> LedgerStore.Kind.OPEN_PAN // 网盘
        }
        // 状态随类型：网盘机器去重/官池作者直发=LISTED，书签待人工审核=SUBMITTED
        val status = if (submitKind == 1) LedgerStore.Status.SUBMITTED else LedgerStore.Status.LISTED
        // 网盘/书签各自计配额；官池(作者)不受此限
        if (kind == LedgerStore.Kind.OPEN_PAN || kind == LedgerStore.Kind.OPEN_SITE) {
            if (!exempt && todayCount(kind) >= quota) { msg = "本板块今日额度已用完（每板块每天 $quota 条）"; return@submitPost }
        }
        // 官池仅作者可发
        if (kind == LedgerStore.Kind.OFFICIAL && activeRole != Role.AUTHOR) { msg = "仅作者可发布到官池"; return@submitPost }
        // 网盘链接机器审核需指纹
        val fp = if (kind == LedgerStore.Kind.OPEN_PAN) ResourceFingerprint.of(input.trim()) else ""
        if (kind == LedgerStore.Kind.OPEN_PAN && fp.isBlank()) { msg = "无法识别的网盘链接，请用官方格式链接"; return@submitPost }
        // v0.1.2 净化门槛：仅当净化结论仍对应当前链接时生效（链接改了需重新净化，不拿旧结论拦人）
        val purifiedNow = purifyForLink == input.trim()
        var finalStatus = status
        if (kind == LedgerStore.Kind.OPEN_PAN && purifiedNow) {
            if (purifyHit) { msg = "引流净化未通过（含引流内容），请清理后再发布"; return@submitPost }
            // 测活失效→标注 INVALID 可发；UNKNOWN（无法判定）不折叠、不拦截
            if (purifyAlive == TriState.FAIL) finalStatus = LedgerStore.Status.INVALID
        }
        // 提取码拼回链接（仅网盘、且链接未带 pwd）：分离型提取码随链接走，别人拿到可用。
        // 随链接型（?pwd=/口令）pasteCode 只是核对展示，链接本身已带，不重复拼。
        var finalLink = input.trim()
        if (kind == LedgerStore.Kind.OPEN_PAN && pasteCode.isNotBlank() && pasteCode.length == 4 &&
            purifiedNow && !finalLink.contains("pwd=", true)) {
            finalLink = "$finalLink?pwd=$pasteCode"
        }
        busy = true
        val post = LedgerStore.Post(
            id = "${System.currentTimeMillis()}-${myHash}",
            kind = kind,
            text = note.ifBlank { input },
            link = finalLink,
            status = finalStatus,
            deviceHash = myHash,
            ts = System.currentTimeMillis(),
            fingerprint = fp,
        )
        // P0.75 根治发布闪退：submit 底层是 BoardClient.runBlocking(IO)+网络超时，
        // 直接在按钮 onClick(主线程) 调会阻塞 UI 超 5s 触发 ANR 被系统杀（崩溃捕获器抓不到）。
        // 改为后台协程执行；失败兜底记栈；回主线程更新 state 与刷新。
        scope.launch {
            val r = withContext(Dispatchers.IO) { runCatching { ledger.submit(post, exempt = exempt, onDuplicate = { dup -> msg = dup }) } }
            val ok = r.getOrDefault(false)
            r.exceptionOrNull()?.let { CrashCapture.record(ctx, "发布资源异常", it) }
            msg = when {
                r.exceptionOrNull() != null -> "发布失败：${r.exceptionOrNull()?.message ?: "网络异常"}"
                !ok && msg.isBlank() -> "提交失败"
                ok && kind == LedgerStore.Kind.OFFICIAL -> "已发布到官池"
                ok && kind == LedgerStore.Kind.OPEN_SITE -> "书签已提交，待人工审核上架"
                ok && kind == LedgerStore.Kind.OPEN_PAN && finalStatus == LedgerStore.Status.INVALID ->
                    "链接已失效，已标注提交（测活判定，不阻断）"
                ok && kind == LedgerStore.Kind.OPEN_PAN -> "网盘链接已提交（机器去重通过）"
                else -> msg
            }
            if (ok) {
                input = ""; note = ""
                pasteRaw = ""; pasteCode = ""; purifyDetail = ""; purifyHit = false; purifyAlive = null; purifyForLink = ""
            }
            busy = false
            refresh()
        }
    }

    // 群聊里点消息后的「提需求」：把该消息文本作为需求提交，作者在「中台」的需求汇总里可见
    fun submitDemand(text: String) {
        val t = text.trim()
        if (t.isBlank()) { msg = "消息为空，无法提需求"; return }
        // 群聊提需求不限条数
        busy = true
        val post = LedgerStore.Post(
            id = "${System.currentTimeMillis()}-${myHash}-d",
            kind = LedgerStore.Kind.DEMAND,
            text = t,
            link = "",
            status = LedgerStore.Status.SUBMITTED,
            deviceHash = myHash,
            ts = System.currentTimeMillis(),
            fingerprint = "",
        )
        // P0.75 同发布：submit 走网络，移出主线程防 ANR；失败兜底记栈。
        scope.launch {
            val r = withContext(Dispatchers.IO) { runCatching { ledger.submit(post, exempt = exempt, onDuplicate = { dup -> msg = dup }) } }
            val ok = r.getOrDefault(false)
            r.exceptionOrNull()?.let { CrashCapture.record(ctx, "提需求异常", it) }
            msg = when {
                r.exceptionOrNull() != null -> "提需求失败：${r.exceptionOrNull()?.message ?: "网络异常"}"
                !ok && msg.isBlank() -> "提需求失败"
                ok -> "已提需求，我在中台能看到"
                else -> msg
            }
            busy = false
            refresh()
        }
    }

    // v0.7.65 分享页统一下载/卡片下载入口已移除（工坊「链接下载」为唯一 UI 下载入口）；
    // PanDownload 门面保留，工坊链接下载仍走 parse/resolve/submit 同一真源。

    @Composable
    fun PostCard(p: LedgerStore.Post, showAudit: Boolean = false, showKind: Boolean = false,
                 archived: Boolean = false, accountAuthor: Boolean = false) {
        val invalid = p.status == LedgerStore.Status.INVALID
        var confirmDelete by remember { mutableStateOf(false) }
        // 删除：作者可删任意资源；发布者本人可删自己；其余等级不可
        val canDelete = RoleGate.canDeleteAny(activeRole ?: Role.GUEST) || p.deviceHash == myHash
        // 测活三态角标：读旁路留痕；unknown 附中文死因（需登录/反爬/超时…）
        val rec = probeRecords[p.id]
        // 分享者：作者全显账号，普通用户脱敏（owner 是服务端下发的 lower 账号）
        val ownerText = p.owner.let { o ->
            if (o.isBlank()) "" else if (accountAuthor) "by $o" else "by ${o.take(2)}***"
        }
        val badge = when (rec?.state?.lowercase()) {
            "alive", "pass" -> Pair("存活🟢", Color(0xFF2E7D32))
            "dead", "fail" -> Pair("失效🔴", BAD)
            "unknown" -> Pair("无法判定🟡 ${rec.detail}", WARN)
            else -> null
        }
        // v0.7.13 卡片视觉：按网盘 host 取彩色图标块 + 资源名标题；状态胶囊带色点
        val kindIco = when {
            p.link.contains("quark", true) -> Triple("夸", Color(0xFF5B8DEF), Color(0xFF7AA8F5))
            p.link.contains("baidu", true) -> Triple("百", Color(0xFF4A90E2), Color(0xFF6FB8F0))
            p.link.contains("aliyun", true) || p.link.contains("alipan", true) -> Triple("阿", Color(0xFF3FC9A0), Color(0xFF6FE0BD))
            p.link.contains("123pan", true) || p.link.contains("123", true) -> Triple("123", Color(0xFFF5A623), Color(0xFFFFC46B))
            p.link.contains("115", true) -> Triple("115", Color(0xFFEF6A6A), Color(0xFFFF9B9B))
            p.kind == LedgerStore.Kind.OPEN_SITE -> Triple("网", CRYSTAL_PRIMARY, CRYSTAL_PRIMARY_LIGHT)
            p.kind == LedgerStore.Kind.OFFICIAL -> Triple("官", Color(0xFFF5A623), Color(0xFFFFC46B))
            else -> Triple("资", Color(0xFF8A86A0), Color(0xFFB0AEC0))
        }
        PanelCard(colors = CardDefaults.cardColors(
            containerColor = if (invalid) BAD.copy(alpha = 0.10f) else MaterialTheme.colorScheme.surfaceVariant)) {
            Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                // 标题行：彩色图标块 + 资源名 + 状态胶囊（保留测活角标，色点替 emoji）
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.size(34.dp).clip(RoundedCornerShape(10.dp))
                        .background(androidx.compose.ui.graphics.Brush.linearGradient(listOf(kindIco.second, kindIco.third))),
                        contentAlignment = Alignment.Center) {
                        Text(kindIco.first, color = Color.White, fontWeight = FontWeight.Bold,
                            fontSize = if (kindIco.first.length > 2) 10.sp else 14.sp)
                    }
                    Spacer(Modifier.width(9.dp))
                    Text(if (p.text.isNotBlank() && p.text != p.link) p.text else "${kindIco.first}资源",
                        style = MaterialTheme.typography.bodyMedium,
                        fontWeight = FontWeight.Bold, color = if (invalid) Color.Gray else Color(0xFF2F2B3A),
                        maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f),
                        textDecoration = if (invalid) androidx.compose.ui.text.style.TextDecoration.LineThrough else null)
                    if (badge != null) {
                        val stateLabel = badge.first.substringBefore(" ").let {
                            it.replace("🟢", "").replace("🔴", "").replace("🟡", "")
                        }
                        Row(verticalAlignment = Alignment.CenterVertically,
                            modifier = Modifier.clip(RoundedCornerShape(999.dp))
                                .background(badge.second.copy(alpha = 0.12f)).padding(horizontal = 7.dp, vertical = 2.dp)) {
                            Box(Modifier.size(5.dp).clip(RoundedCornerShape(50)).background(badge.second))
                            Spacer(Modifier.width(4.dp))
                            Text(stateLabel, style = MaterialTheme.typography.labelSmall, color = badge.second)
                        }
                    }
                }
                Text(p.link, style = MaterialTheme.typography.bodySmall, maxLines = 1, overflow = TextOverflow.Ellipsis,
                    color = if (invalid) Color.Gray else Color.Unspecified,
                    textDecoration = if (invalid) androidx.compose.ui.text.style.TextDecoration.LineThrough else null)
                // 死因保留到独立小字行（三态诚实：unknown 的中文死因不丢）
                if (badge != null && badge.first.contains(" ")) {
                    Text(badge.first.substringAfter(" "), style = MaterialTheme.typography.labelSmall, color = badge.second,
                        maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
                // 元信息独立成行（全宽单行），避免与一排按钮争抢宽度折成竖排撑高卡片
                Text("${p.status.name} · ${fmtShareTs(p.ts)} · ${p.deviceHash.take(6)}" +
                        (if (ownerText.isNotBlank()) " · $ownerText" else ""),
                    style = MaterialTheme.typography.labelSmall, color = Color.Gray,
                    maxLines = 1, overflow = TextOverflow.Ellipsis)
                Row(verticalAlignment = Alignment.CenterVertically) {
                    if (showKind) {
                        val badge = when (p.kind) {
                            LedgerStore.Kind.OPEN_PAN -> "网盘"
                            LedgerStore.Kind.OPEN_SITE -> "书签"
                            LedgerStore.Kind.OFFICIAL -> "官池"
                            else -> "需求"
                        }
                        Text(badge, fontSize = 9.5.sp, fontWeight = FontWeight.Bold, color = CRYSTAL_PRIMARY,
                            modifier = Modifier.clip(RoundedCornerShape(999.dp)).background(BOX_LAV).padding(horizontal = 7.dp, vertical = 2.dp))
                        Spacer(Modifier.width(5.dp))
                    }
                    if (invalid) Text("已失效", style = MaterialTheme.typography.labelSmall, color = BAD)
                    // 复制：链接+提取码（p.link 即发布时填的完整串），网盘/网站/官池共用此卡
                    TextButton(onClick = {
                        val cm = ctx.getSystemService(Context.CLIPBOARD_SERVICE) as? android.content.ClipboardManager
                        cm?.setPrimaryClip(android.content.ClipData.newPlainText("资源链接", p.link))
                        Toast.makeText(ctx, "链接和提取码已复制", Toast.LENGTH_SHORT).show()
                    }, contentPadding = PaddingValues(horizontal = 6.dp, vertical = 0.dp)) { Text("复制", style = MaterialTheme.typography.labelSmall) }
                    // 打开链接：网盘链接按 host 直连对应 App 指定分享页（跳过浏览器 deep link 确认框），
                    // 未装/网站链接回退浏览器。统一入口 NetDiskLink，新增网盘只加一行映射。
                    TextButton(onClick = {
                        val r = NetDiskLink.open(ctx, p.link)
                        if (r == null) Toast.makeText(ctx, "链接无效", Toast.LENGTH_SHORT).show()
                        else if (r.openedByApp) Toast.makeText(ctx, "已在 ${r.label} 打开", Toast.LENGTH_SHORT).show()
                    }, contentPadding = PaddingValues(horizontal = 6.dp, vertical = 0.dp)) { Text("打开", style = MaterialTheme.typography.labelSmall) }
                    // 确认正常：测活判异常(无法判定/失效)的在架资源，人工点开链接看过是假失效后，
                    // 就地确认存活——清掉异常角标、不再计入异常分组（只改本地旁路，不动云端/不占配额）。
                    if (!archived && (rec?.state?.lowercase().orEmpty()) in setOf("unknown", "dead", "fail")) {
                        TextButton(onClick = {
                            scope.launch {
                                withContext(Dispatchers.IO) { runCatching { ledger.confirmAlive(p.id) } }
                                probeRecords = withContext(Dispatchers.IO) {
                                    runCatching { ledger.loadProbeRecords() }.getOrDefault(emptyMap())
                                }
                                msg = "已确认正常，异常角标已清除"
                            }
                        }, contentPadding = PaddingValues(horizontal = 6.dp, vertical = 0.dp)) { Text("确认正常", style = MaterialTheme.typography.labelSmall, color = Color(0xFF2E7D32)) }
                    }
                    // 恢复上架：仅归档案显示，人工复核为假失效→移回共享列表（owner/作者校验在服务端）
                    if (archived) {
                        TextButton(onClick = {
                            scope.launch {
                                val r = withContext(Dispatchers.IO) { runCatching { ledger.restore(p.id) } }
                                val okRestore = r.getOrDefault(false)
                                r.exceptionOrNull()?.let { CrashCapture.record(ctx, "恢复上架异常", it) }
                                msg = when {
                                    r.exceptionOrNull() != null -> "恢复失败：${r.exceptionOrNull()?.message ?: "网络异常"}"
                                    okRestore -> "已恢复上架，同步给所有人"
                                    else -> "恢复失败：请先登录或无权操作"
                                }
                                refresh()
                            }
                        }, contentPadding = PaddingValues(horizontal = 6.dp, vertical = 0.dp)) { Text("恢复上架", style = MaterialTheme.typography.labelSmall, color = Color(0xFF2E7D32)) }
                    }
                    // 删除：作者/授权用户/发布者本人，二次确认防误删与乱删
                    if (canDelete) {
                        TextButton(onClick = { confirmDelete = true }, contentPadding = PaddingValues(horizontal = 6.dp, vertical = 0.dp)) {
                            Text("删除", style = MaterialTheme.typography.labelSmall, color = BAD)
                        }
                    }
                    // 失效标记：对所有等级开放；不占用发布窗口
                    if (!invalid) {
                        TextButton(onClick = {
                            // P0.75 防 ANR：markInvalid 走网络，移出主线程；失败兜底记栈。
                            scope.launch {
                                val r = withContext(Dispatchers.IO) { runCatching { ledger.markInvalid(p.id) } }
                                val okMark = r.getOrDefault(false)
                                r.exceptionOrNull()?.let { CrashCapture.record(ctx, "标失效异常", it) }
                                msg = when {
                                    r.exceptionOrNull() != null -> "标记失败：${r.exceptionOrNull()?.message ?: "网络异常"}"
                                    okMark -> "已标记失效，同步给所有人"
                                    else -> "标记失败：请先登录"
                                }
                                refresh()
                            }
                        }, contentPadding = PaddingValues(horizontal = 6.dp, vertical = 0.dp)) { Text("标失效", style = MaterialTheme.typography.labelSmall) }
                    }
                }
                if (confirmDelete) {
                    Dialog(onDismissRequest = { confirmDelete = false }) {
                        PanelCard(Modifier.fillMaxWidth().padding(16.dp)) {
                            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                                Text("确认删除这条资源？删除后不可恢复。", style = MaterialTheme.typography.bodyMedium)
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    TextButton(onClick = { confirmDelete = false }, modifier = Modifier.weight(1f)) {
                                        Text("取消")
                                    }
                                    Button(onClick = {
                                        // P0.75 防 ANR：delete 走网络，移出主线程；失败兜底记栈。
                                        scope.launch {
                                            val r = withContext(Dispatchers.IO) { runCatching { ledger.delete(p.id, authorized = canDelete) } }
                                            val ok = r.getOrDefault(false)
                                            r.exceptionOrNull()?.let { CrashCapture.record(ctx, "删除资源异常", it) }
                                            confirmDelete = false
                                            msg = when {
                                                r.exceptionOrNull() != null -> "删除失败：${r.exceptionOrNull()?.message ?: "网络异常"}"
                                                ok -> "已删除"
                                                else -> "删除失败（无权或网络异常）"
                                            }
                                            refresh()
                                        }
                                    }, modifier = Modifier.weight(1f)) { Text("确认删除") }
                                }
                            }
                        }
                    }
                }
                if (showAudit && RoleGate.canAuthorizeSite(activeRole ?: Role.GUEST) &&
                    p.status != LedgerStore.Status.LISTED && p.status != LedgerStore.Status.REJECTED) {
                    TextButton(onClick = {
                        // P0.75 防 ANR：submit 走网络，移出主线程；失败兜底记栈。
                        scope.launch {
                            val r = withContext(Dispatchers.IO) {
                                runCatching { ledger.submit(p.copy(status = LedgerStore.Status.LISTED), exempt = true) }
                            }
                            r.exceptionOrNull()?.let { CrashCapture.record(ctx, "授权上架异常", it) }
                            if (r.isSuccess) msg = "已授权上架"
                            else msg = "上架失败：${r.exceptionOrNull()?.message ?: "网络异常"}"
                            refresh()
                        }
                    }) { Text("授权上架") }
                }
            }
        }
    }

    @Composable
    fun PoolCard(title: String, desc: String, status: String = "", statusOk: Boolean = false,
                 actions: (@Composable () -> Unit)? = null, content: @Composable () -> Unit) {
        // v13 定稿：黄底统一面板内直接排布，不再套独立白卡
        Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(title, fontSize = 16.sp, fontWeight = FontWeight.Bold, color = CRYSTAL_PRIMARY)
                if (desc.isNotBlank())
                    Text(desc, style = MaterialTheme.typography.labelSmall, color = Color(0xFF6B6552),
                        modifier = Modifier.clip(RoundedCornerShape(999.dp)).background(BOX_LAV).padding(horizontal = 8.dp, vertical = 2.dp))
                // v0.2.41 标题行追加操作胶囊（测活/刷新），与 desc 同款样式
                if (actions != null) actions()
                // 连接状态紧跟"无限畅聊"同一行
                if (status.isNotBlank()) {
                    Text(status, style = MaterialTheme.typography.labelSmall,
                        color = if (statusOk) Color(0xFF2E7D32) else Color(0xFFC62828))
                }
            }
            content()
        }
    }
    fun matches(p: LedgerStore.Post): Boolean {
        if (searchScope == "群聊") return false   // 群聊范围下资源列表不混入（群聊命中单独展示）
        return query.isBlank() || p.text.contains(query, true) || p.link.contains(query, true)
    }

    // v0.7.15 群聊搜索：范围含群聊且关键词非空时，IO 拉云端账本 CHAT 历史（真实数据源，不造假）。
    // ImHub.loadChatHistory 内部 fail-closed（未登录/离线返回空），此处只做内存过滤，不动任何数据。
    LaunchedEffect(query, searchScope) {
        if (query.isNotBlank() && searchScope in setOf("全部", "群聊")) {
            val r = withContext(Dispatchers.IO) { runCatching { ImHub.loadChatHistory(100) } }
            val q = query.trim()
            chatHits = r.getOrDefault(emptyList()).filter { it.text.contains(q, true) }.take(10)
            chatSearchMsg = r.exceptionOrNull()?.let { "群聊历史读取失败（未连接广场？）" } ?: ""
        } else {
            chatHits = emptyList(); chatSearchMsg = ""
        }
    }

    // 新布局：六入口 搜索-网盘-群聊-网站-官池-知源；图中两块（温馨提示+搜索框）并入"搜索"入口；面板铺满屏幕
    val fieldColors = OutlinedTextFieldDefaults.colors(
        focusedContainerColor = BOX_INNER, unfocusedContainerColor = BOX_INNER,
        focusedBorderColor = CRYSTAL_PRIMARY_LIGHT, unfocusedBorderColor = BOX_LINE,
        focusedTextColor = Color(0xFF2F2B3A), unfocusedTextColor = Color(0xFF2F2B3A))
    Column(Modifier.fillMaxSize().padding(horizontal = 14.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)) {

        // 到期/过期提示（常驻顶部，仅特定状态显示）
        if (license.status == LicenseStatus.VALID && license.remainDays in 0..7) {
            Text("${license.planLabel}还剩 ${license.remainDays} 天到期 → 到「权益」页复制设备号续费",
                color = WARN, fontSize = 11.sp,
                modifier = Modifier.fillMaxWidth().clip(RoundedCornerShape(10.dp))
                    .background(WARN.copy(alpha = 0.10f)).padding(horizontal = 12.dp, vertical = 8.dp))
        }
        if (license.status == LicenseStatus.EXPIRED) {
            Text("授权已过期 ${-license.remainDays} 天 → 到「权益」页续费恢复权限",
                color = BAD, fontSize = 11.sp,
                modifier = Modifier.fillMaxWidth().clip(RoundedCornerShape(10.dp))
                    .background(BAD.copy(alpha = 0.10f)).padding(horizontal = 12.dp, vertical = 8.dp))
        }

        // 统一面板：胶囊入口行 + 分割线 + 内容区（weight 铺满剩余屏幕）
        // P0.105+ 背景对齐中台：去 BoxBrush 满铺，露全局 CrystalBgBrush 浅绿底；卡片自身米色小方块
        Column(Modifier.fillMaxWidth().weight(1f)) {
            Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp, vertical = 12.dp),
                horizontalArrangement = Arrangement.spacedBy(3.dp)) {
                subOrder.forEach { t ->
                    val i = subTabs.indexOf(t)   // 业务索引：按原表反查，显示顺序与业务解耦
                    if (i < 0) return@forEach
                    val selected = sub == i
                    Box(Modifier.weight(1f).clip(RoundedCornerShape(999.dp))
                        .background(if (selected) CRYSTAL_PRIMARY else BOX_INNER)
                        .border(1.dp, if (selected) CRYSTAL_PRIMARY else BOX_LINE, RoundedCornerShape(999.dp))
                        .reorderDrag(t, subOrder, { OrderStore.saveHome() }, cellDp = 34, ns = "home")
                        .clickable { sub = i; msg = ""; input = ""; note = ""; query = ""; if (i == 0) noticeTab = 0 }
                        .padding(vertical = 7.dp), contentAlignment = Alignment.Center) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text(subLabel(t), fontSize = 10.5.sp, fontWeight = FontWeight.Bold,
                                color = if (selected) Color.White else Color(0xFF6B6552))
                            // v0.7.13 数据融进入口：资源 tab 带资源总数角标（口径=非需求资源），统计不再单列面板
                            if (t == "资源") {
                                val resCount = posts.count { it.kind != LedgerStore.Kind.DEMAND }
                                if (resCount > 0)
                                    Box(Modifier.padding(start = 3.dp).clip(RoundedCornerShape(999.dp))
                                        .background(if (selected) Color.White.copy(alpha = 0.30f) else BAD.copy(alpha = 0.16f))
                                        .padding(horizontal = 4.dp), contentAlignment = Alignment.Center) {
                                        Text("$resCount", fontSize = 8.5.sp, fontWeight = FontWeight.Bold,
                                            color = if (selected) Color.White else BAD)
                                    }
                            }
                        }
                    }
                }
            }
            Box(Modifier.fillMaxWidth().height(1.dp).background(BOX_LINE))
            Column(Modifier.fillMaxWidth().weight(1f)
                       .then(if (sub == 2) Modifier else Modifier.verticalScroll(rememberScrollState()))
                       .padding(horizontal = 16.dp, vertical = 14.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)) {
                when (sub) {
                    // 0 公告入口：三胶囊 公告｜搜索(居中,固定默认)｜反馈；搜索页只含搜索功能，不含公告/反馈
                    0 -> {
                        // v0.2.40 公告/反馈胶囊改可折叠（同操作说明：默认收起、点开向上出、选中自动收起）
                        Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
                            if (noticeCapsExpanded) {
                                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                    val noticeCaps = listOf("公告", "反馈")
                                    noticeCaps.forEachIndexed { ci, cap ->
                                        val sel = noticeTab == ci
                                        Box(Modifier.weight(1f).clip(RoundedCornerShape(999.dp))
                                            .background(if (sel) CRYSTAL_PRIMARY else BOX_INNER)
                                            .border(1.dp, if (sel) CRYSTAL_PRIMARY else BOX_LINE, RoundedCornerShape(999.dp))
                                            .clickable { noticeTab = ci; noticeCapsExpanded = false }
                                            .padding(vertical = 8.dp), contentAlignment = Alignment.Center) {
                                            Text(cap, fontSize = 12.sp, fontWeight = FontWeight.Bold,
                                                color = if (sel) Color.White else Color(0xFF6B6552))
                                        }
                                    }
                                }
                            }
                            TextButton(onClick = { noticeCapsExpanded = !noticeCapsExpanded }) {
                                Text(if (noticeCapsExpanded) "▾ 收起" else "▸ 公告 / 反馈${if (noticeTab == 1) "（反馈）" else ""}",
                                    fontSize = 11.sp, color = Color(0xFF8B8470))
                            }
                        }
                        when (noticeTab) {
                            // 公告：温馨提示（种子码发布卡已撤，注册走好友邀请码）
                            0 -> Column(Modifier.fillMaxWidth()) {
                                Column(Modifier.fillMaxWidth()) {
                                    Row(verticalAlignment = Alignment.CenterVertically) {
                                        Text("温馨提示", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = Color(0xFF2F2B3A))
                                        Spacer(Modifier.width(7.dp))
                                        Text("全功能速览", fontSize = 9.5.sp, fontWeight = FontWeight.Bold, color = CRYSTAL_PRIMARY,
                                            modifier = Modifier.clip(RoundedCornerShape(999.dp)).background(BOX_LAV).padding(horizontal = 8.dp, vertical = 2.dp))
                                    }
                                    Spacer(Modifier.height(5.dp))
                                    Text("① 能干啥 · 一眼看全", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = CRYSTAL_PRIMARY)
                                    val rules = listOf(
                                        "1" to "搜索 — 在资源 tab 一处找资源与群聊",
                                        "2" to "网盘 — 多盘统一管理，文件和文件夹都在",
                                        "3" to "群聊 — 提建议、提需求，想聊就聊",
                                        "4" to "网站 — 常用网址书签，集中收好",
                                        "5" to "官池 — 官方资源池，好东西直接拿",
                                        "6" to "i安 — 源头资产，按权益慢慢解锁",
                                        "7" to "账号 — 注册后资料换机不丢，邀请码发给好友一起用",
                                        "8" to "权益 — 等级/签到/授权码/线程/密码箱/诊断/找回，全在这一页")
                                    rules.forEach { (n, t) ->
                                        Row(Modifier.padding(vertical = 1.dp), verticalAlignment = Alignment.CenterVertically) {
                                            Box(Modifier.size(15.dp).clip(RoundedCornerShape(50)).background(CRYSTAL_PRIMARY),
                                                contentAlignment = Alignment.Center) {
                                                Text(n, color = Color.White, fontSize = 9.sp, fontWeight = FontWeight.Bold)
                                            }
                                            Spacer(Modifier.width(8.dp))
                                            Text(t, fontSize = 11.5.sp, color = Color(0xFF6B6552))
                                        }
                                    }
                                    Spacer(Modifier.height(6.dp))
                                    Text("② 想解锁更多 · 这样升等级", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = CRYSTAL_PRIMARY)
                                    Text("青铜起步就够玩。想多开点：签到满 7 天，或拿 USER 码 → 黄金；先用 24 小时体验码试试手；要钻石找作者要 DIAMOND 码；星耀是作者专属。到「权益」页复制设备号发给作者，把授权码粘进来点「验证并应用」，立刻生效。",
                                        fontSize = 11.sp, color = Color(0xFF6B6552), lineHeight = 17.sp)
                                    Spacer(Modifier.height(6.dp))
                                    Text("③ 放心用 · 你的地盘你做主", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = CRYSTAL_PRIMARY)
                                    listOf(
                                        "密码本地加密，明文不上云",
                                        "授权码绑设备+到期日，换机要重签，别人拿不走",
                                        "签到积分只加配额、不动功能，规则摆在明处",
                                        "每条资源带类型徽章，失效的会标注，不让你踩坑"
                                    ).forEach { t ->
                                        Text("· $t", fontSize = 11.sp, color = Color(0xFF6B6552), lineHeight = 17.sp)
                                    }
                                }
                            }
                            // 反馈：原反馈通道
                            1 -> FeedbackCard()
                        }
                    }
                    1 -> PoolCard(subLabel("资源"), "统一提交", actions = {
                        // v0.2.41 测活/刷新从表单底部挪到标题行「统一提交」后，同款小胶囊、搜索态常驻
                        val probeLocked = !canProbeNow()
                        Text(if (probeBusy) "测活中 $probeProgress" else if (probeLocked) "🔒 测活" else "测活",
                            style = MaterialTheme.typography.labelSmall,
                            color = if (probeLocked) Color.Gray else CRYSTAL_PRIMARY,
                            modifier = Modifier.clip(RoundedCornerShape(999.dp)).background(BOX_LAV)
                                .clickable(enabled = !probeBusy) {
                                    if (probeLocked) Toast.makeText(ctx,
                                        "🔒「测活」仅星耀或作者号可用，到「权益」页授权码升级", Toast.LENGTH_SHORT).show()
                                    else runProbeAll()
                                }.padding(horizontal = 8.dp, vertical = 2.dp))
                        Spacer(Modifier.width(2.dp))
                        Text("↻ 刷新", style = MaterialTheme.typography.labelSmall, color = CRYSTAL_PRIMARY,
                            modifier = Modifier.clip(RoundedCornerShape(999.dp)).background(BOX_LAV)
                                .clickable(enabled = !probeBusy) {
                                    scope.launch {
                                        val r = withContext(Dispatchers.IO) { runCatching { ledger.loadPosts() } }
                                        if (r.isSuccess) posts = r.getOrThrow()
                                        historyErr = r.exceptionOrNull()?.message ?: ""
                                    }
                                }.padding(horizontal = 8.dp, vertical = 2.dp))
                    }) {
                        // v0.7.66 搜索态：关键词非空切纯结果视图，管理动作整段隐藏，✕ 清空即恢复（状态变量不丢）
                        val searching = query.isNotBlank()
                        // v0.7.15 常驻搜索卡（v15 效果稿）：搜索资源与群聊 + 范围切换，输入即过滤下方列表。
                        OutlinedTextField(value = query, onValueChange = { query = it },
                            placeholder = { Text("搜索资源与群聊", fontSize = 12.sp, color = Color(0xFF9A95A8)) },
                            modifier = Modifier.fillMaxWidth(), singleLine = true, colors = fieldColors,
                            leadingIcon = { Text("搜", color = CRYSTAL_PRIMARY, fontWeight = FontWeight.Bold) },
                            trailingIcon = {
                                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                    Text(searchScope, fontSize = 10.5.sp, color = CRYSTAL_PRIMARY, fontWeight = FontWeight.Bold,
                                        modifier = Modifier.clip(RoundedCornerShape(999.dp)).background(BOX_LAV)
                                            .clickable { searchScope = when (searchScope) { "全部" -> "资源"; "资源" -> "群聊"; else -> "全部" } }
                                            .padding(horizontal = 9.dp, vertical = 4.dp))
                                    if (searching)
                                        Text("✕", fontSize = 12.sp, color = Color.White, fontWeight = FontWeight.Bold,
                                            modifier = Modifier.clip(RoundedCornerShape(999.dp)).background(CRYSTAL_PRIMARY)
                                                .clickable { query = "" }
                                                .padding(horizontal = 7.dp, vertical = 3.dp))
                                }
                            })
                        // v0.7.16 群聊搜索接入资源 tab：范围含群聊且关键词非空，展示云端账本真实命中
                        if (query.isNotBlank() && searchScope in setOf("全部", "群聊")) {
                            Column(Modifier.fillMaxWidth(),
                                verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Text("群聊 · ${chatHits.size} 条", style = MaterialTheme.typography.labelSmall, color = CRYSTAL_PRIMARY)
                                if (chatSearchMsg.isNotBlank()) Text(chatSearchMsg, style = MaterialTheme.typography.bodySmall, color = WARN)
                                else if (chatHits.isEmpty()) Text("无匹配群聊消息（需先进群聊广场连接）", style = MaterialTheme.typography.bodySmall, color = Color(0xFF9A9278))
                                chatHits.forEach { m ->
                                    TextButton(onClick = { sub = 2; msg = "已定位到群聊" }) {
                                        Text("${if (m.self) "我" else m.from.take(8)}：${m.text.take(30)}", style = MaterialTheme.typography.bodySmall)
                                    }
                                }
                            }
                        }
                        if (!searching) {
                        // v0.7.66 搜索态整段隐藏：发布表单 + 测活行
                        // v0.7.17 发布表单收进折叠卡（默认收起），数据区置顶；不碰卡片视觉
                        Button(onClick = { publishOpen = !publishOpen }, modifier = Modifier.fillMaxWidth()) {
                            Text(if (publishOpen) "收起发布表单" else "＋ 发布资源（网盘 / 书签 / 官池）",
                                style = MaterialTheme.typography.labelSmall)
                        }
                        if (publishOpen) {
                        // v0.1.1 提交入口统一：三类型胶囊 + 共用表单；选中实底白字，对齐公告/首页胶囊语言
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            val kindCaps = listOf("网盘", "书签", "官池")
                            kindCaps.forEachIndexed { ki, cap ->
                                val sel = submitKind == ki
                                Box(Modifier.weight(1f).clip(RoundedCornerShape(999.dp))
                                    .background(if (sel) CRYSTAL_PRIMARY else BOX_INNER)
                                    .border(1.dp, if (sel) CRYSTAL_PRIMARY else BOX_LINE, RoundedCornerShape(999.dp))
                                    .clickable { submitKind = ki; msg = ""; input = ""; note = ""
                                        pasteRaw = ""; pasteCode = ""; purifyDetail = ""; purifyHit = false
                                        purifyAlive = null; purifyForLink = ""; showRaw = false }
                                    .padding(vertical = 8.dp), contentAlignment = Alignment.Center) {
                                    Text(cap, fontSize = 12.sp, fontWeight = FontWeight.Bold,
                                        color = if (sel) Color.White else Color(0xFF6B6552))
                                }
                            }
                        }
                        OutlinedTextField(value = input,
                            onValueChange = { v ->
                                input = v
                                // 粘贴整段原文案（含 http + 换行/「标题」/提取码/口令特征）→ 自动净化整理；普通键入长 URL 不打扰
                                val looksLikePaste = v.contains("http") &&
                                    (v.contains("\n") || v.contains("「") || v.contains("提取码") || v.contains("/~"))
                                if (looksLikePaste) {
                                    applyPaste(v)
                                    if (submitKind == 0) runResourcePurify(input)  // 网盘：粘贴后自动跑只读三步
                                }
                                // 链接变了：旧净化结论立即失效（异步净化完成后会重新置位）
                                if (v.trim() != purifyForLink) {
                                    purifyDetail = ""; purifyHit = false; purifyAlive = null
                                }
                            },
                            placeholder = { Text(when (submitKind) {
                                1 -> "https:// 网站地址（可粘贴原文自动整理）"
                                2 -> "https://... 公开发布链接（可粘贴原文自动整理）"
                                else -> "粘贴分享原文自动整理 / 网盘链接"
                            }) }, modifier = Modifier.fillMaxWidth(), maxLines = 3, colors = fieldColors)
                        OutlinedTextField(value = note, onValueChange = { note = it },
                            placeholder = { Text("资源名称（已自动识别，可修改）") }, modifier = Modifier.fillMaxWidth(), maxLines = 2, colors = fieldColors)
                        if (submitKind == 0 && input.isNotBlank())
                            Text("资源指纹：${ResourceFingerprint.describe(input)}", style = MaterialTheme.typography.labelSmall, color = Color(0xFF8B8470))
                        // 净化反馈：提取码 / 三态结论 / 查看原文 / 撤销 / 重新净化
                        if (pasteCode.isNotBlank())
                            Text("提取码：${pasteCode}${if (pasteCode.length == 4) "（4位分离型，提交时拼入链接）" else "（随链接口令，核对用）"}",
                                style = MaterialTheme.typography.labelSmall, color = Color(0xFF8B8470))
                        if (purifyDetail.isNotBlank())
                            Text(purifyDetail, style = MaterialTheme.typography.labelSmall,
                                color = if (purifyHit) BAD else Color(0xFF6B6552))
                        if (pasteRaw.isNotBlank()) {
                            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                                TextButton(onClick = { showRaw = !showRaw }) { Text(if (showRaw) "收起原文" else "查看原文") }
                                TextButton(onClick = {
                                    input = pasteRaw; note = ""; pasteRaw = ""; pasteCode = ""
                                    purifyDetail = ""; purifyHit = false; purifyAlive = null; purifyForLink = ""; msg = "已撤销自动整理"
                                }) { Text("撤销整理") }
                                TextButton(onClick = { runResourcePurify(input) }, enabled = !purifyBusy) {
                                    Text(if (purifyBusy) "净化中…" else "重新净化")
                                }
                            }
                            if (showRaw) Text(pasteRaw, style = MaterialTheme.typography.bodySmall, color = Color(0xFF8B8470))
                        } else if (submitKind == 0 && input.contains("http")) {
                            TextButton(onClick = { runResourcePurify(input) }, enabled = !purifyBusy) {
                                Text(if (purifyBusy) "净化中…" else "净化此链接（测活/引流）")
                            }
                        }
                        val canSubmit = when (submitKind) {
                            2 -> activeRole == Role.AUTHOR
                            else -> exempt || todayCount(if (submitKind == 1) LedgerStore.Kind.OPEN_SITE else LedgerStore.Kind.OPEN_PAN) < quota
                        }
                        Button(onClick = { submitPost() }, modifier = Modifier.fillMaxWidth(), enabled = !busy && canSubmit) {
                            Text(when (submitKind) {
                                1 -> "提交书签（待人工审核）"
                                2 -> "发布到官池"
                                else -> "发布网盘链接（机器去重）"
                            })
                        }
                        if (submitKind == 2 && activeRole != Role.AUTHOR)
                            Text("仅作者可发布到官池", style = MaterialTheme.typography.bodySmall, color = Color(0xFF8B8470))
                        }
                        // v0.2.41 测活/刷新已挪至标题行；此处只留操作结果反馈
                        if (probeMsg.isNotBlank())
                            Text(probeMsg, style = MaterialTheme.typography.bodySmall,
                                color = if (probeMsg.startsWith("测活失败")) Color(0xFFB00020) else Color(0xFF6B6552))
                        } // v0.7.66 !searching 发布表单段结束


                        // 三类数据混排：网盘保留指纹去重取最新，网站/官池原样并入；每条带类型徽章
                        val panDedup = posts.filter { it.kind == LedgerStore.Kind.OPEN_PAN && matches(it) }
                            .groupBy { it.fingerprint.ifBlank { it.link } }.mapNotNull { it.value.maxByOrNull { p -> p.ts } }
                        val others = posts.filter {
                            (it.kind == LedgerStore.Kind.OPEN_SITE || it.kind == LedgerStore.Kind.OFFICIAL) && matches(it)
                        }
                        val merged = (panDedup + others).sortedByDescending { it.ts }
                        // 测活筛选：统计数字可点下钻，口径从旁路留痕派生（不依赖云端schema）
                        fun stateOf(id: String) = probeRecords[id]?.state?.lowercase() ?: ""
                        val abnormal = merged.filter { stateOf(it.id) in setOf("unknown", "dead") }
                        // v0.7.66 搜索态忽略 probeFilter，避免筛选chips隐藏后仍二次过滤致结果空
                        val filtered = if (searching || probeFilter.isBlank()) merged else merged.filter { stateOf(it.id) == probeFilter }
                        val listed = filtered.filter { it.status == LedgerStore.Status.LISTED }
                        val pending = filtered.filter { it.status != LedgerStore.Status.LISTED }
                        val nAlive = merged.count { stateOf(it.id) in setOf("alive", "pass") }
                        val nUnknown = merged.count { stateOf(it.id) == "unknown" }
                        val nDead = merged.count { stateOf(it.id) in setOf("dead", "fail") }
                        if (historyErr.isNotBlank())
                            Text("⚠ 历史读取失败：$historyErr（请确认已登录，资源走账号云同步）",
                                style = MaterialTheme.typography.bodySmall, color = Color(0xFFB00020))
                        if (posts.isEmpty() && query.isBlank() && historyErr.isBlank())
                            Text("云端暂无资源 · 请先登录并发布，或检查网络/账号状态",
                                style = MaterialTheme.typography.bodySmall, color = Color(0xFF8B8470))
                        if (searching && merged.isEmpty() && chatHits.isEmpty() && historyErr.isBlank())
                            Text("无匹配资源与群聊消息", style = MaterialTheme.typography.bodySmall, color = Color(0xFF8B8470))
                        if (!searching) {
                        // v0.7.66 搜索态整段隐藏：状态筛选 chips + 异常复核区
                        // v0.7.13 数据融入：状态筛选 chips 带色点+计数，去「测活」字样与独立面板
                        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            listOf("", "alive", "unknown", "dead").forEach { f ->
                                val (label, cnt, tint) = when (f) {
                                    "" -> Triple("全部", merged.size, CRYSTAL_PRIMARY)
                                    "alive" -> Triple("存活", nAlive, Color(0xFF2E7D32))
                                    "unknown" -> Triple("待复核", nUnknown, WARN)
                                    else -> Triple("失效", nDead, BAD)
                                }
                                val active = probeFilter == f
                                Row(verticalAlignment = Alignment.CenterVertically,
                                    modifier = Modifier.clip(RoundedCornerShape(999.dp))
                                        .background(if (active) tint.copy(alpha = 0.14f) else BOX_INNER)
                                        .border(1.dp, if (active) tint.copy(alpha = 0.5f) else BOX_LINE, RoundedCornerShape(999.dp))
                                        .clickable { probeFilter = if (active && f.isNotBlank()) "" else f }
                                        .padding(horizontal = 9.dp, vertical = 4.dp)) {
                                    Box(Modifier.size(6.dp).clip(RoundedCornerShape(50)).background(tint))
                                    Spacer(Modifier.width(4.dp))
                                    Text("$label $cnt", style = MaterialTheme.typography.labelSmall,
                                        fontWeight = FontWeight.Bold, color = if (active) tint else Color(0xFF6B6552))
                                }
                            }
                        }
                        // 异常置顶：无法判定/失效聚到一处，不用翻 tab；点「打开」人工看真假
                        if (probeFilter.isBlank() && abnormal.isNotEmpty()) {
                            Text("⚠ 测活异常（${abnormal.size}）· 优先复核", style = MaterialTheme.typography.labelMedium, color = WARN)
                            abnormal.take(20).forEach {
                                PostCard(it, showAudit = false, showKind = true, accountAuthor = accountAuthor)
                            }
                        }
                        } // v0.7.66 !searching 筛选+异常段结束
                        Text("已上架（${listed.size}）", style = MaterialTheme.typography.labelLarge, color = Color(0xFF2F2B3A))
                        if (listed.isEmpty()) Text("暂无已上架资源", style = MaterialTheme.typography.bodySmall, color = Color(0xFF8B8470))
                        else listed.take(30).forEach {
                            PostCard(it, showAudit = it.kind == LedgerStore.Kind.OPEN_SITE &&
                                RoleGate.canAuthorizeSite(activeRole ?: Role.GUEST), showKind = true, accountAuthor = accountAuthor)
                        }
                        if (pending.isNotEmpty()) {
                            Text("待处理 / 已失效（${pending.size}）", style = MaterialTheme.typography.labelSmall, color = Color(0xFF8B8470))
                            pending.take(20).forEach {
                                PostCard(it, showAudit = it.kind == LedgerStore.Kind.OPEN_SITE &&
                                    RoleGate.canAuthorizeSite(activeRole ?: Role.GUEST), showKind = true, accountAuthor = accountAuthor)
                            }
                        }
                        // 已归档案：人工复核入口，误判失效可「恢复上架」、确认失效可永久删除。
                        // 常驻显示（即便为空也给出说明），避免"入口找不到"——有标失效/测活踢出的资源才进这里。
                        Text("已归档（${archivedPosts.size}）· 标失效或测活判失效的资源在此，可点「恢复上架」救回",
                            style = MaterialTheme.typography.labelSmall, color = Color(0xFF8B8470))
                        if (archivedPosts.isEmpty())
                            Text("暂无归档。对上方异常卡片点「标失效」后，资源进此区，可随时恢复。",
                                style = MaterialTheme.typography.labelSmall, color = Color(0xFFB0A98F))
                        else archivedPosts.take(20).forEach {
                            PostCard(it, showAudit = false, showKind = true, archived = true, accountAuthor = accountAuthor)
                        }
                    }
                    2 -> {
                        // 群聊铺满整块面板：标题行固定高度，ImLivePanel 用 weight 吃掉剩余空间
                        Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                Text("无限畅聊广场", fontSize = 16.sp, fontWeight = FontWeight.Bold, color = CRYSTAL_PRIMARY)
                                if (chatStatus.isNotBlank()) {
                                    Text(chatStatus, style = MaterialTheme.typography.labelSmall,
                                        color = if (chatReady) Color(0xFF2E7D32) else Color(0xFFC62828))
                                }
                            }
                            ImLivePanel(deviceId, activeRole ?: Role.GUEST, myTier,
                                fill = true, modifier = Modifier.weight(1f),
                                onDemand = { submitDemand(it) },
                                onStatus = { s, ok -> chatStatus = s; chatReady = ok })
                        }
                    }
                    3 -> PoolCard("教程", "App 功能使用指导") {
                        Text("按底部板块找功能，点开即用；带🔒的项目按权益档位解锁。",
                            style = MaterialTheme.typography.bodySmall, color = Color(0xFF6B6552))
                        val guides = listOf(
                            "首页" to "贴链接提交资源、搜资源与群聊、看公告与反馈；本页即功能指导。",
                            "云盘" to "绑定平台账号→浏览/上传/重命名、取直链、打包解压；增量同步钻石+。",
                            "工坊" to "云盘净化全员可用；链接下载/源头采料钻石+、违禁词检测黄金+（🔒见图标）。",
                            "中台" to "只读看板全员可见；需求汇总/发授权码/审计导出等按档位解锁，点开看升级引导。",
                            "权益" to "每日签到+积分、授权码升级、看五档权益一览、设置下载线程（青铜16，仅8/16）。",
                            "SOP" to "钻石+解锁的知识库；当前档位 ${myTier.label}，可到权益页验证升级。"
                        )
                        guides.forEach { (k, v) ->
                            Text("· $k：$v", style = MaterialTheme.typography.bodySmall,
                                color = Color(0xFF6B6552), lineHeight = 19.sp)
                        }
                        Button(onClick = onGoProfile, modifier = Modifier.fillMaxWidth()) { Text("前往权益 · 验证与升级") }
                    }
                }
                if (msg.isNotBlank()) Text(msg, style = MaterialTheme.typography.bodySmall, color = CRYSTAL_PRIMARY)
                // v0.2.40 说明已提到 AppShell 悬浮 HelpFold，本页不再内联
            }
        }
    }
}

// ── 网盘：真绑定状态 + 真列目录 + 真取直链播放 ──────────────────────────────

/**
 * 网盘个人中心弹窗（借鉴竞品信息展示）：昵称/会员/到期/空间 + 新用户注册引导。
 * 数据来自 cmd_account_info，字段拿不到由 Python 标"未知"，不编造。
 */
@Composable
private fun AccountCenterSheet(platform: String, platName: String, onDismiss: () -> Unit) {
    val ctx = LocalContext.current
    var info by remember { mutableStateOf<AccountInfo?>(null) }
    var err by remember { mutableStateOf("") }
    LaunchedEffect(platform) {
        when (val r = AccountInfoRepo.load(platform)) {
            is OpResult.Ok -> info = r.data
            is OpResult.Err -> err = r.reason
            is OpResult.Unknown -> err = r.reason
        }
    }
    Dialog(onDismissRequest = onDismiss) {
        Card(shape = RoundedCornerShape(16.dp), colors = CardDefaults.cardColors(containerColor = Color.White)) {
            Column(Modifier.padding(20.dp), horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Text("👤 $platName 个人中心", style = MaterialTheme.typography.titleMedium,
                    color = CRYSTAL_PRIMARY, fontWeight = FontWeight.Bold)
                if (info != null) {
                    Text("🧑 用户：${info!!.user}", style = MaterialTheme.typography.bodyMedium)
                    Text("👑 会员：${info!!.vip}", style = MaterialTheme.typography.bodyMedium)
                    Text("⏳ 到期：${info!!.expire}", style = MaterialTheme.typography.bodyMedium)
                    Text("💾 已用 / 总量：${info!!.space}", style = MaterialTheme.typography.bodyMedium)
                    val url = info!!.registerUrl
                    if (url.isNotBlank()) {
                        Button(onClick = {
                            try {
                                ctx.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
                            } catch (e: Exception) {
                                Toast.makeText(ctx, "打开失败：${e.message}", Toast.LENGTH_SHORT).show()
                            }
                        }, modifier = Modifier.fillMaxWidth()) {
                            Text("新用户注册（送 1T 空间）")
                        }
                    }
                    Text("仅展示账号公开信息，凭证只存本机。", style = MaterialTheme.typography.labelSmall, color = Color.Gray)
                } else if (err.isNotBlank()) {
                    Text(err, style = MaterialTheme.typography.bodySmall, color = WARN)
                } else {
                    CircularProgressIndicator(color = CRYSTAL_PRIMARY, modifier = Modifier.size(24.dp))
                }
                TextButton(onClick = onDismiss, modifier = Modifier.align(Alignment.End)) { Text("关闭") }
            }
        }
    }
}

@Composable
@OptIn(ExperimentalFoundationApi::class)   // v0.7.0 多选列表项用 combinedClickable（长按进多选）
fun NetDiskScreen(role: Role, deviceId: String) {
    val ctx = LocalContext.current
    var states by remember { mutableStateOf<Map<String, Boolean>>(emptyMap()) }
    // 三态登录面板：点卡片「登录」弹出，扫码/账密/Cookie 统一写 CredentialStore
    var loginTarget by remember { mutableStateOf<String?>(null) }
    // 个人中心弹窗：点已绑定卡片「账号」弹出，读昵称/会员/到期/空间 + 注册引导
    var accountTarget by remember { mutableStateOf<Pair<String, String>?>(null) }
    // 云盘页内搜索：输入即查本地索引（毫秒级）；同步按钮后台增量补索引（20s 上限）
    val cloudIndex = remember { CloudIndexStore.get(ctx) }
    var cloudQuery by remember { mutableStateOf("") }
    var cloudHits by remember { mutableStateOf<List<CloudHit>>(emptyList()) }
    var cloudScanning by remember { mutableStateOf(false) }
    var cloudSyncText by remember { mutableStateOf("") }
    var cloudIndexInfo by remember { mutableStateOf(cloudIndex.summary()) }
    // P0.103 主次重设计：状态明细/操作说明默认折叠，避免顶部一大坨灰字挤占主体
    var diagExpanded by remember { mutableStateOf(false) }
    // P0.104 三胶囊：网盘/索引/同步分屏，主次靠切换解决
    var cloudTab by remember { mutableIntStateOf(0) }  // 0 网盘 1 索引 2 同步
    var current: String? by remember { mutableStateOf(null) }
    var files by remember { mutableStateOf<List<NetFile>>(emptyList()) }
    // 目录导航栈：[(fid, name)]，根目录 fid='0'；空栈=平台选择页
    var dirStack by remember { mutableStateOf<List<Pair<String, String>>>(emptyList()) }
    // v0.7.49：当前目录可读路径（浏览/操作历史统一口径；空栈=根目录）。放在所有写入点之前，避免局部函数前向引用。
    fun dirTrail(): String {
        val p = dirStack.map { it.second }.joinToString("/")
        return if (p.isBlank()) "路径：根目录" else "路径：$p"
    }
    // 方向盘前进栈：回退时压入刚离开的节点，前进时恢复（与 dirStack 配套，供 ▶ 用）
    var forwardStack by remember { mutableStateOf<List<Pair<String, String>>>(emptyList()) }
    var msg by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    // 点文件后的操作选择（预览 / 下载 / 更多：删除·移动）
    var opTarget by remember { mutableStateOf<NetFile?>(null) }
    // 应用内预览（图片/文档）：取到本地文件后全屏渲染，绝不跳外部 App
    var preview by remember { mutableStateOf<PreviewItem?>(null) }
    // 播放（视频/音频）：取链后进独立播放模块 PlayerScreen
    var playing by remember { mutableStateOf<PlayItem?>(null) }
    // 下载进度（side-car state 轮询）
    var dlProg by remember { mutableStateOf<DlProgress?>(null) }
    var pollJob by remember { mutableStateOf<Job?>(null) }
    // 删除二次确认 / 移动目录选择器目标
    var delTarget by remember { mutableStateOf<NetFile?>(null) }
    var moveTarget by remember { mutableStateOf<NetFile?>(null) }
    var moveStack by remember { mutableStateOf<List<Pair<String, String>>>(emptyList()) }
    var moveFiles by remember { mutableStateOf<List<NetFile>>(emptyList()) }
    // 扩展五功能：查看详情 / 重命名 / 分享 / 新建文件夹 / 上传本机文件
    var detailTarget by remember { mutableStateOf<NetFile?>(null) }
    var renameTarget by remember { mutableStateOf<NetFile?>(null) }
    var renameInput by remember { mutableStateOf("") }
    var shareLink by remember { mutableStateOf<String?>(null) }
    var mkdirOpen by remember { mutableStateOf(false) }
    var mkdirInput by remember { mutableStateOf("") }
    // v0.7.0 等级升级引导：点锁定格弹窗说明需哪一级 + 升级路径
    var upgradeFor by remember { mutableStateOf<PanelAction?>(null) }
    // v0.7.0 多选批量：排序后「多选」入口；官方全选 + 手动取消 + 数据驱动批量栏
    var multiMode by remember { mutableStateOf(false) }
    var selected by remember { mutableStateOf<Set<String>>(emptySet()) }
    // v0.4.2：新建父目录作用域——点中的文件夹内新建（DIR 用其 id），否则当前目录
    var mkdirParent by remember { mutableStateOf("0") }
    // v0.4.3 压缩/解压：打包对象 + 格式选择；解压对象
    var archiveTarget by remember { mutableStateOf<NetFile?>(null) }
    var archiveFormat by remember { mutableStateOf("zip") }
    val archiveFormats = listOf("zip", "tar", "tar.gz", "tar.bz2")
    // v0.4.3 排序做全：9 维度 × 双向编码到单一 int（0..17）；维度=mode/2，降序=mode%2==0。
    // 维度序：名称/大小/类型/时间/扩展名/层级/来源平台/ID/随机；目录恒排前、纯本地不联网；跨 tab/进程持久化。
    val sortLabels = listOf("名称", "大小", "类型", "时间", "扩展名", "层级", "来源", "ID", "随机")
    var sortMode by rememberSaveable { mutableIntStateOf(0) }
    val scope = rememberCoroutineScope()
    // v0.4.0：进入云盘页把能力表推给 shim，三端同源；失败不阻断，shim 侧默认 fail-closed
    LaunchedEffect(Unit) {
        withContext(Dispatchers.IO) { CapabilityGate.pushToShim(ctx) }
    }

    // 输入即查本地索引，不联网；命中列表直接在网盘列表页下方显示
    LaunchedEffect(cloudQuery) {
        cloudHits = if (cloudQuery.isBlank()) emptyList()
        else cloudIndex.search(cloudQuery.trim()).map { CloudHit(it.platform, it.file, it.dirStack) }
    }

    /** 后台同步索引：默认只补未扫目录；force=true 全量重扫（发现子目录新增）。
     *  带 20s 总超时 + 有界并发 + 三态错误分类 + 失败域按平台隔离。 */
    suspend fun syncCloudIndex(onProgress: (String) -> Unit, force: Boolean = false): CloudIndexSync.Result {
        val bound = withContext(Dispatchers.IO) { CredentialStore.states() }
        val platforms = bound.filter { (plat, isBound) ->
            isBound && CredentialStore.PLATFORMS.firstOrNull { it.first == plat }?.third == true
        }.keys.toList()
        return CloudIndexSync(cloudIndex).sync(platforms, { Registry.get(it) }, onProgress, force)
    }

    // 刷新钩子：loadDir 在下方定义，用 holder 延迟绑定，避免局部函数前向引用
    var reloadHook: () -> Unit = {}
    fun loadCurrent() = reloadHook()

    /** 重命名：调适配器，成功后刷新当前目录 */
    fun doRename(f: NetFile) {
        val nv = renameInput.trim()
        renameTarget = null; busy = true
        scope.launch {
            val r = withContext(Dispatchers.IO) { Registry.get(current ?: "quark")?.rename(f, nv) }
            busy = false
            when (r) {
                is OpResult.Ok -> { msg = "已重命名：${f.name} → $nv"; loadCurrent() }
                is OpResult.Err -> msg = "重命名失败：${r.reason}"
                is OpResult.Unknown -> msg = "无法判定：${r.reason}"
                null -> msg = "无适配器"
            }
            // v0.7.42：成败/降级/无法判定都记一条（带状态+原因），失败分支不再漏
            withContext(Dispatchers.IO) {
                ActivityLog.attempt(ctx, deviceId, ActivityLog.Act.RENAME, nv, r,
                    fid = f.id, kind = f.kind, platform = current ?: "quark", detail = "${f.name}→$nv · ${dirTrail()}")
            }
        }
    }

    /** 创建分享：返回链接可直接复制 */
    fun doShare(f: NetFile) {
        opTarget = null; busy = true; msg = "创建分享中..."
        scope.launch {
            val r = withContext(Dispatchers.IO) { Registry.get(current ?: "quark")?.share(f) }
            busy = false
            when (r) {
                is OpResult.Ok -> {
                    msg = "分享已创建，正在填入资源表单"
                    // 内联剪贴板写入（copyLocal 定义在后面，局部函数不可前向引用）
                    (ctx.getSystemService(android.content.Context.CLIPBOARD_SERVICE) as? android.content.ClipboardManager)
                        ?.setPrimaryClip(android.content.ClipData.newPlainText("分享链接", r.data))
                    Toast.makeText(ctx, "分享链接已复制", Toast.LENGTH_SHORT).show()
                    // P0.74 统一通道：真身分享成功 → 递送桥 → 自动跳资源页粘贴（新网盘零改）
                    ShareBridge.offer(r.data, "云盘分享", f.name)
                }
                is OpResult.Err -> {
                    msg = if (r.reason.contains("尚未接入真身"))
                        "该网盘创建分享未接入，请用网页端生成链接后「分享到i安」自动导入"
                    else "创建分享失败：${r.reason}"
                }
                is OpResult.Unknown -> msg = "无法判定：${r.reason}"
                null -> msg = "无适配器"
            }
            withContext(Dispatchers.IO) {
                ActivityLog.attempt(ctx, deviceId, ActivityLog.Act.CREATE_SHARE, f.name, r,
                    fid = f.id, kind = f.kind, platform = current ?: "quark", detail = dirTrail())
            }
        }
    }

    /** 新建文件夹：在当前目录下创建，成功后刷新 */
    fun doMkdir() {
        val nv = mkdirInput.trim()
        mkdirOpen = false; busy = true
        scope.launch {
            val r = withContext(Dispatchers.IO) {
                Registry.get(current ?: "quark")?.mkdir(mkdirParent, nv)
            }
            busy = false
            when (r) {
                is OpResult.Ok -> { msg = "已新建文件夹：$nv"; mkdirInput = ""; loadCurrent() }
                is OpResult.Err -> msg = "新建失败：${r.reason}"
                is OpResult.Unknown -> msg = "无法判定：${r.reason}"
                null -> msg = "无适配器"
            }
            withContext(Dispatchers.IO) {
                ActivityLog.attempt(ctx, deviceId, ActivityLog.Act.MKDIR, nv, r,
                    platform = current ?: "quark", detail = dirTrail())
            }
        }
    }

    /** 上传：localPath 为已复制到 app 私有目录的绝对路径 */
    fun doUpload(localPath: String) {
        busy = true; msg = "上传中：${File(localPath).name}"
        scope.launch {
            val r = withContext(Dispatchers.IO) {
                Registry.get(current ?: "quark")?.upload(localPath, dirStack.lastOrNull()?.first ?: "0")
            }
            busy = false
            when (r) {
                is OpResult.Ok -> { msg = "已上传：${r.data.ifBlank { File(localPath).name }}"; loadCurrent() }
                is OpResult.Err -> msg = "上传失败：${r.reason}"
                is OpResult.Unknown -> msg = "无法判定：${r.reason}"
                null -> msg = "无适配器"
            }
            withContext(Dispatchers.IO) {
                ActivityLog.attempt(ctx, deviceId, ActivityLog.Act.UPLOAD, File(localPath).name, r,
                    platform = current ?: "quark", detail = dirTrail())
            }
        }
    }

    // 本机文件选择器：选到 Uri 后复制到 app 私有目录再交给 Python 上传（Chaquopy 可读）
    val pickFile = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        if (uri != null) {
            scope.launch {
                val copied = withContext(Dispatchers.IO) { copyUriToCache(ctx, uri) }
                if (copied == null) msg = "读取本机文件失败，请重试"
                else doUpload(copied)
            }
        }
    }
    fun copyLocal(label: String, value: String) {
        val cm = ctx.getSystemService(android.content.Context.CLIPBOARD_SERVICE) as? android.content.ClipboardManager
        cm?.setPrimaryClip(android.content.ClipData.newPlainText(label, value))
        Toast.makeText(ctx, "$label 已复制", Toast.LENGTH_SHORT).show()
    }

    /** v0.4.0 取直链：走适配器 cmd_pan_dl，成功后复制，失败按三态如实提示 */
    fun doDirectLink(f: NetFile) {
        busy = true; msg = "取直链中..."
        scope.launch {
            val r = withContext(Dispatchers.IO) { Registry.get(current ?: "quark")?.download(f) }
            busy = false
            when (r) {
                is OpResult.Ok -> { copyLocal("直链", r.data); msg = "直链已复制：${r.data.take(60)}" }
                is OpResult.Err -> msg = "取直链失败：${r.reason}"
                is OpResult.Unknown -> msg = "无法判定：${r.reason}"
                null -> msg = "无适配器"
            }
        }
    }

    /** 真分享 URL 判据：与 shim/pan.py 的 pan_parse_share_ex 四类一致，缺一不认。 */
    fun isShareUrl(s: String): Boolean {
        val u = s.trim()
        return listOf("pan.quark.cn/s/", "drive.uc.cn/s/", "pan.xunlei.com/s/", "pan.baidu.com/s/")
            .any { u.contains(it) }
    }
    /** 稳定文件名：按完整 fid 的 SHA-256 命名（截断会碰撞→名字对内容不对）。压缩下载复用同一缓存路径。 */
    fun destOf(f: NetFile): File {
        val h = java.security.MessageDigest.getInstance("SHA-256")
            .digest(f.id.toByteArray(Charsets.UTF_8))
            .joinToString("") { "%02x".format(it) }.take(32)
        return File(ctx.cacheDir, "dl_$h")
    }

    /** v0.4.4 fetch 帧统一解析（根治打包/解压"源文件不存在"误报）：
     *  PythonBridge.call 把 python 的 'ERR|…'/'PAUSE|…'/'ok|…' 一律包成 OpResult.Ok，
     *  只判 is Ok 会把下载失败吞成成功→误入压缩→shim 报"源文件不存在"。
     *  这里按帧内容二次判定，成功还须校验目标文件真实落地（B-02 三态诚实）。
     *  下载/预览/打包/解压共用此单点，新增调用方不得再各自判 is Ok。 */
    fun parseFetchFrame(r: OpResult<String>?, destPath: String): OpResult<String> {
        if (r == null) return OpResult.Err("无当前网盘适配器，无法下载", false)
        return when (r) {
            is OpResult.Err -> r
            is OpResult.Unknown -> r
            is OpResult.Ok -> when {
                r.data.startsWith("ERR|") -> OpResult.Err(r.data.removePrefix("ERR|"), true)
                r.data.startsWith("PAUSE|") -> OpResult.Err("已暂停，请在「历史」里继续", false)
                r.data.startsWith("ok|") -> {
                    val df = File(destPath)
                    if (df.exists() && df.length() > 0L) OpResult.Ok(destPath)
                    else OpResult.Err("下载报完成但文件未落地（$destPath），请重试", true)
                }
                else -> OpResult.Unknown("fetch 帧格式异常: ${r.data.take(80)}")
            }
        }
    }

    /** v0.4.3 链接信息：只对真实分享 URL 解析清单；本机网盘文件无分享上下文，如实告知，不再拿文件名喂 shim 造假错误。 */
    fun doLinkInfo(f: NetFile) {
        // 真分享 URL 才喂 shim；path 是文件名/本地路径时明确告知无上下文（三态：不伪造成功、不伪造错误）
        val shareUrl = f.path.takeIf { isShareUrl(it) }
        if (shareUrl == null) {
            msg = "链接信息：当前项来自「我的网盘」，不是分享链接，无清单可读。需要看某分享的清单，请在资源页打开该分享。"
            return
        }
        busy = true; msg = "读取链接信息..."
        scope.launch {
            val r = withContext(Dispatchers.IO) {
                PythonBridge.call("pan_shim", "cmd_pan_info", shareUrl)
            }
            busy = false
            when (r) {
                is OpResult.Ok -> {
                    val body = r.data.removePrefix("ok|").take(400)
                    msg = if (body.isNotBlank()) "链接信息：${body.replace('\n', '；')}" else "该链接无可读信息"
                }
                is OpResult.Err -> msg = "链接信息读取失败：${r.reason}"
                is OpResult.Unknown -> msg = "无法判定：${r.reason}"
            }
        }
    }
    /** v0.4.3 打包：单文件 fetch→本地压缩→上传回当前目录→刷新。
     *  文件夹无整目录下载 cmd，如实提示不支持，不伪造成功。仅 quark/uc 上传真身可闭环。 */
    fun doArchive(f: NetFile, fmt: String) {
        opTarget = null
        if (f.kind == FileKind.DIR) {
            msg = "打包提示：当前接口不支持整文件夹下载，请对单个文件打包；或先在网盘端压缩后同步进来"
            return
        }
        busy = true; msg = "打包中：${f.name} → $fmt"
        scope.launch {
            val plat = current ?: "quark"
            try {
                val local = withContext(Dispatchers.IO) { destOf(f).absolutePath }
                val fetched = withContext(Dispatchers.IO) { parseFetchFrame(Registry.get(plat)?.fetch(f, local, 16), local) }
                if (fetched !is OpResult.Ok) {
                    busy = false; msg = "打包失败：${when (fetched) { is OpResult.Err -> fetched.reason; is OpResult.Unknown -> fetched.reason; else -> "未知" }}"; return@launch
                }
                val base = f.name.substringBeforeLast('.', f.name)
                val dest = File(ctx.cacheDir, "arc_${System.currentTimeMillis()}_$base.$fmt").absolutePath
                val pathsJson = "[\"$local\"]"
                val packed = withContext(Dispatchers.IO) {
                    PythonBridge.call("pan_shim", "cmd_pan_archive", pathsJson, dest, fmt)
                }
                val packedRes = shimResult(packed)
                if (packedRes !is OpResult.Ok) {
                    busy = false; msg = "打包失败：${when (packedRes) { is OpResult.Err -> packedRes.reason; is OpResult.Unknown -> packedRes.reason; else -> "未知" }}"; return@launch
                }
                busy = false; msg = "已打包，正在上传回网盘…"
                val up = withContext(Dispatchers.IO) {
                    Registry.get(plat)?.upload(dest, dirStack.lastOrNull()?.first ?: "0")
                }
                when (up) {
                    is OpResult.Ok -> { msg = "已完成：${File(dest).name} 已存入当前目录"; loadCurrent() }
                    is OpResult.Err -> msg = "已打包但上传失败：${up.reason}（文件在本机缓存：${File(dest).name}）"
                    is OpResult.Unknown -> msg = "无法判定上传结果：${up.reason}"
                    null -> msg = "无适配器"
                }
            } catch (e: Exception) {
                busy = false; msg = "打包异常：${e.message ?: "未知"}"
            }
        }
    }

    /** v0.4.3 解压：仅 ARCHIVE 文件。fetch→shim extract 到 cache 子目录→逐个 upload 回当前目录→刷新。 */
    fun doExtract(f: NetFile) {
        opTarget = null
        if (f.kind != FileKind.ARCHIVE) {
            msg = "解压提示：仅压缩包（zip/tar/tar.gz/tar.bz2）可解压；7z/rar 暂不支持"
            return
        }
        val low = f.name.lowercase()
        if (low.endsWith(".7z") || low.endsWith(".rar")) {
            msg = "解压提示：7z/rar 需第三方库，当前不支持，请用电脑端解压"
            return
        }
        busy = true; msg = "解压中：${f.name}"
        scope.launch {
            val plat = current ?: "quark"
            try {
                val local = withContext(Dispatchers.IO) { destOf(f).absolutePath }
                val fetched = withContext(Dispatchers.IO) { parseFetchFrame(Registry.get(plat)?.fetch(f, local, 16), local) }
                if (fetched !is OpResult.Ok) {
                    busy = false; msg = "解压失败：${when (fetched) { is OpResult.Err -> fetched.reason; is OpResult.Unknown -> fetched.reason; else -> "未知" }}"; return@launch
                }
                val destDir = File(ctx.cacheDir, "ext_${System.currentTimeMillis()}").apply { mkdirs() }
                val ex = withContext(Dispatchers.IO) {
                    shimResult(PythonBridge.call("pan_shim", "cmd_pan_extract", local, destDir.absolutePath))
                }
                if (ex !is OpResult.Ok) {
                    busy = false; msg = "解压失败：${when (ex) { is OpResult.Err -> ex.reason; is OpResult.Unknown -> ex.reason; else -> "未知" }}"; return@launch
                }
                val files = destDir.listFiles()?.filter { it.isFile } ?: emptyList()
                if (files.isEmpty()) {
                    busy = false; msg = "解压完成但没有可上传的文件"; return@launch
                }
                val parent = dirStack.lastOrNull()?.first ?: "0"
                var okCount = 0
                for (one in files) {
                    val up = withContext(Dispatchers.IO) { Registry.get(plat)?.upload(one.absolutePath, parent) }
                    if (up is OpResult.Ok) okCount++
                }
                busy = false
                msg = if (okCount == files.size) "解压完成：$okCount 个文件已存入当前目录"
                      else "解压完成：成功上传 $okCount/${files.size} 个（部分失败，其余在本机缓存）"
                loadCurrent()
            } catch (e: Exception) {
                busy = false; msg = "解压异常：${e.message ?: "未知"}"
            }
        }
    }

    fun refreshStates() {
        scope.launch { states = withContext(Dispatchers.IO) { CredentialStore.states() } }
    }
    LaunchedEffect(Unit) { refreshStates() }

    /**
     * 一步取链+下载到 app 私有缓存（直链不跨进程，规避 Kotlin Uri.parse 破坏空格/丢鉴权）。
     * 返回值统一：Ok(本地文件绝对路径) / Err(reason) / Unknown(reason)。状态回主线程写。
     */
    /** 轮询 side-car state 文件显示确定进度；下载结束即停。速度按相邻两次 done 差算。 */
    fun startPoll(stateFile: File) {
        pollJob?.cancel()
        var lastDone = 0L
        var lastT = System.currentTimeMillis()
        pollJob = scope.launch(Dispatchers.IO) {
            while (isActive) {
                parseDlState(stateFile)?.let { p ->
                    val now = System.currentTimeMillis()
                    val dt = (now - lastT) / 1000f
                    // 轮询间隔 delay(300)，dt 恒≈0.3；阈值必须严格小于它，否则速度永远算不出来。
                    val speed = if (dt >= 0.2f && p.done > lastDone)
                        "%.1f MB/s".format((p.done - lastDone) / dt / 1048576f) else ""
                    lastDone = p.done; lastT = now
                    dlProg = p.copy(speed = speed)
                }
                delay(300)
            }
        }
    }

    /** silent=true：预览静默落地——不预置 DL 进度、不启下载轮询、不更新 dlProg。
     *  修复"点文件预览却显示 0%·0B/size 像在下载"的观感；下载进度只属于真正的下载动作。 */
    suspend fun fetchLocal(f: NetFile, silent: Boolean = false): OpResult<String> = withContext(Dispatchers.IO) {
        val dest = destOf(f)
        val stateFile = File(dest.absolutePath + ".state")
        if (!silent) {
            // 点下载瞬间预置 DL|0|size：列表已知文件大小，进度条从 0% 立刻显示百分比，
            // 不必干等取链+probe（那几秒 state 文件还不存在，UI 只会不确定转圈）。
            // 续传场景保留已有有效进度（total>0），不重置为 0；引擎随后用真实值覆盖。
            if (f.size > 0 && parseDlState(stateFile)?.let { it.total > 0 } != true) {
                stateFile.writeText("DL|0|${f.size}")
            }
            dlProg = null
            startPoll(stateFile)
        } else {
            // 预览：清掉可能残留的下载进度显示，不启轮询
            pollJob?.cancel()
            dlProg = null
        }
        val chunks = Prefs.chunks(ctx)
        val r = parseFetchFrame(Registry.get(current ?: "quark")?.fetch(f, dest.absolutePath, chunks), dest.absolutePath)
        if (!silent) parseDlState(File(dest.absolutePath + ".state"))?.let { dlProg = it }
        pollJob?.cancel()
        r
    }

    fun loadDir(fid: String) {
        val p = current ?: return
        val supported = CredentialStore.PLATFORMS.firstOrNull { it.first == p }?.third == true
        if (!supported) { msg = "$p：真身适配器尚未接入，暂不可列目录"; return }
        if (states[p] != true) { msg = "$p 未绑定，请在网盘列表点「登录」绑定后再进入"; return }
        dlProg = null   // 切目录清除上次下载进度，避免残留 100% 进度条
        busy = true
        msg = "⟳ 正在刷新 $p …"   // P0.70：即时反馈，点刷新立刻可见变化，不再像「不动」
        scope.launch {
            val r = withContext(Dispatchers.IO) {
                when (val a = Registry.get(p)) {
                    null -> OpResult.Err("无 $p 适配器", false)
                    else -> a.list(fid)
                }
            }
            busy = false
            when (r) {
                is OpResult.Ok -> {
                    files = r.data
                    // 浏览即积累：成功列的目录写入本地索引，供首页搜索秒查（不额外联网）
                    CloudIndexStore.get(ctx).upsertDir(p, fid, r.data, dirStack)
                    msg = if (r.data.isEmpty()) "目录为空" else "共 ${r.data.size} 项"
                }
                is OpResult.Err -> msg = "列目录失败：${r.reason}"
                is OpResult.Unknown -> msg = "无法判定：${r.reason}"
            }
        }
    }
    reloadHook = { loadDir(dirStack.lastOrNull()?.first ?: "0") }

    // 搜索命中跳转：本页内直接进入目标平台与目录，返回时天然回到仍保留关键词的搜索列表
    fun openCloudHit(h: CloudHit) {
        val isDir = h.file.kind == FileKind.DIR
        current = h.platform
        dirStack = if (isDir) h.dirStack + (h.file.id to h.file.name) else h.dirStack
        files = emptyList(); msg = ""
        loadDir(dirStack.lastOrNull()?.first ?: "0")
        msg = if (isDir) "已进入文件夹：${h.file.name}" else "已定位到：${h.file.name}"
    }

    /** v0.7.47：点搜索命中路径里的某一级父目录，直接进入该文件夹。
     *  stack 为该级及以上的 [(fid,name)] 前缀，末项即目标目录本身。 */
    fun openCloudFolder(platform: String, stack: List<Pair<String, String>>) {
        if (stack.isEmpty()) return
        current = platform
        dirStack = stack
        files = emptyList(); msg = ""
        loadDir(stack.last().first)
        msg = "已进入文件夹：${stack.last().second}"
    }

    /** 删除（角色门禁已在 UI 按钮处）：调真身 rm，成功后刷新当前目录 */
    fun doDelete(f: NetFile) {
        delTarget = null; busy = true
        scope.launch {
            val r = withContext(Dispatchers.IO) { Registry.get(current ?: "quark")?.delete(f) }
            busy = false
            when (r) {
                is OpResult.Ok -> {
                    msg = if (r.data) "已删除：${f.name}" else "删除未确认：${f.name}"
                    loadDir(dirStack.lastOrNull()?.first ?: "0")
                }
                is OpResult.Err -> msg = "删除失败：${r.reason}"
                is OpResult.Unknown -> msg = "无法判定：${r.reason}"
                null -> msg = "无 quark 适配器"
            }
            withContext(Dispatchers.IO) {
                ActivityLog.attempt(ctx, deviceId, ActivityLog.Act.DELETE, f.name, r,
                    fid = f.id, kind = f.kind, detail = dirTrail())
            }
        }
    }

    /** 打开移动选择器：从根目录列文件夹 */
    fun openMovePicker(f: NetFile) {
        opTarget = null; moveTarget = f; moveStack = emptyList(); moveFiles = emptyList()
        scope.launch {
            val r = withContext(Dispatchers.IO) { Registry.get(current ?: "quark")?.list("0") }
            if (r is OpResult.Ok) moveFiles = r.data.filter { it.kind == FileKind.DIR }
            else msg = "列目标目录失败：${(r as? OpResult.Err)?.reason ?: "未知"}"
        }
    }

    fun loadMoveDir(fid: String) {
        scope.launch {
            val r = withContext(Dispatchers.IO) { Registry.get(current ?: "quark")?.list(fid) }
            if (r is OpResult.Ok) moveFiles = r.data.filter { it.kind == FileKind.DIR }
            else msg = "列目标目录失败：${(r as? OpResult.Err)?.reason ?: "未知"}"
        }
    }

    /** 执行移动：目标 = 当前选择器栈顶 fid（根目录 '0'） */
    fun doMove() {
        val f = moveTarget ?: return
        val dest = moveStack.lastOrNull()?.first ?: "0"
        busy = true
        scope.launch {
            val r = withContext(Dispatchers.IO) { Registry.get(current ?: "quark")?.move(f, dest) }
            busy = false; moveTarget = null; moveStack = emptyList()
            when (r) {
                is OpResult.Ok -> {
                    msg = if (r.data) "已移动：${f.name}" else "移动未确认：${f.name}"
                    loadDir(dirStack.lastOrNull()?.first ?: "0")
                }
                is OpResult.Err -> msg = "移动失败：${r.reason}"
                is OpResult.Unknown -> msg = "无法判定：${r.reason}"
                null -> msg = "无 quark 适配器"
            }
            withContext(Dispatchers.IO) {
                ActivityLog.attempt(ctx, deviceId, ActivityLog.Act.MOVE, f.name, r,
                    fid = f.id, kind = f.kind, detail = dirTrail())
            }
        }
    }

    /** 预览：视频/音频走流式取链（边下边播，秒开）；图片/PDF 仍需本地文件用 PdfRenderer/Coil。
     *  流式失败自动回退到本地落地播放，不让用户卡在转圈。 */
    fun previewFile(f: NetFile) {
        opTarget = null; busy = true
        msg = "载入中..."
        scope.launch {
            // 图片/PDF/Other：静默落地渲染（不预置进度、不进下载历史、不显示下载百分比）
            val r = fetchLocal(f, silent = true)
            busy = false
            when (r) {
                is OpResult.Ok -> {
                    // 坏文件入口：下载报 ok 但文件缺失/0字节时不喂播放器（否则 ExoPlayer 报
                    // ERROR_CODE_IO_UNSPECIFIED 黑屏），改为明确提示——多半是登录态失效致 CDN 返回错误页。
                    val lf = File(r.data)
                    if (!lf.exists() || lf.length() <= 0L) {
                        msg = "预览失败：下载文件为空或缺失，可能登录态已失效，请到「权益」重新绑定 cookie 后重试"
                    } else {
                    withContext(Dispatchers.IO) {
                        ActivityLog.record(ctx, deviceId, ActivityLog.Act.PREVIEW_OK, HistoryItem(
                            id = "${System.currentTimeMillis()}_${(0..99999).random()}",
                            fid = f.id, name = f.name, kind = f.kind, platform = "quark",
                            ts = System.currentTimeMillis(), localPath = r.data))
                    }
                    preview = PreviewItem(f, r.data)
                    }
                }
                is OpResult.Err -> {
                    msg = "预览失败：${r.reason}"
                    withContext(Dispatchers.IO) { ActivityLog.operation(ctx, deviceId, ActivityLog.Act.PREVIEW_FAIL, f.name, fid = f.id, kind = f.kind, platform = "quark", detail = r.reason) }
                }
                is OpResult.Unknown -> msg = "无法判定：${r.reason}"
            }
        }
    }

    /** 播放：取链成功直接进新播放器；取链失败回退到本地下载后播缓存。 */
    fun playFile(f: NetFile) {
        opTarget = null; busy = true
        msg = "取流中（边下边播）..."
        scope.launch {
            val plat = current ?: "quark"
            // 主路失败自动走备用 UA 通道（抗 23018/412），最大化"点开即播"成功率
            when (val link = withContext(Dispatchers.IO) { StreamLinkRepo.fetchWithFallback(f.id, plat) }) {
                is OpResult.Ok -> {
                    busy = false
                    val prefetch = destOf(f).absolutePath
                    scope.launch(Dispatchers.IO) {
                        Registry.get(plat)?.fetch(f, prefetch, Prefs.chunks(ctx))
                    }
                    withContext(Dispatchers.IO) {
                        ActivityLog.record(ctx, deviceId, ActivityLog.Act.PLAY_OK, HistoryItem(
                            id = "${System.currentTimeMillis()}_${(0..99999).random()}",
                            fid = f.id, name = f.name, kind = f.kind, platform = plat,
                            ts = System.currentTimeMillis(), localPath = prefetch))
                    }
                    playing = PlayItem(name = f.name, streamUrl = link.data.url, ua = link.data.ua,
                        ref = link.data.ref, cookie = link.data.cookie, prefetchLocalPath = prefetch)
                }
                is OpResult.Err -> {
                    msg = "在线取流失败：${link.reason}，转本地下载"
                    withContext(Dispatchers.IO) { ActivityLog.operation(ctx, deviceId, ActivityLog.Act.PLAY_FAIL, f.name, fid = f.id, kind = f.kind, platform = plat, detail = link.reason) }
                    when (val r = fetchLocal(f)) {
                        is OpResult.Ok -> { busy = false; playing = PlayItem(name = f.name, localPath = r.data) }
                        is OpResult.Err -> { busy = false; msg = "播放失败：${r.reason}" }
                        is OpResult.Unknown -> { busy = false; msg = "无法判定：${r.reason}" }
                    }
                }
                is OpResult.Unknown -> {
                    msg = "在线取流无法判定：${link.reason}，转本地下载"
                    withContext(Dispatchers.IO) { ActivityLog.operation(ctx, deviceId, ActivityLog.Act.PLAY_FAIL, f.name, fid = f.id, kind = f.kind, platform = plat, detail = link.reason) }
                    when (val r = fetchLocal(f)) {
                        is OpResult.Ok -> { busy = false; playing = PlayItem(name = f.name, localPath = r.data) }
                        is OpResult.Err -> { busy = false; msg = "播放失败：${r.reason}" }
                        is OpResult.Unknown -> { busy = false; msg = "无法判定：${r.reason}" }
                    }
                }
            }
        }
    }

    /**
     * 点文件统一入口：按格式分派到应用内预览/播放，不再一点就下载。
     * 下载只走水晶面板的「下载」按钮（见 opTarget 弹窗）。
     * - 图片/文档(PDF·DOCX·TXT)：落地后应用内渲染
     * - 视频/音频：流式边下边播（失败回退本地）
     * - 压缩包/其他：应用内无法预览，引导去水晶面板下载
     */
    fun openFile(f: NetFile) {
        when (f.kind) {
            FileKind.IMAGE, FileKind.DOC -> previewFile(f)
            FileKind.VIDEO, FileKind.AUDIO -> playFile(f)
            else -> msg = "「${f.name}」为${f.kind.name}，暂不支持应用内预览；点右侧 ⋯ → 下载后用其他应用打开"
        }
    }

    /**
     * 下载：交给前台 Service 托管（切页面/锁屏不中断）。
     * 同一文件复用历史记录 id，不再每次新建导致一堆重复条目；平台用当前选中的真源。
     */
    fun downloadFile(f: NetFile) {
        opTarget = null
        // 文件夹没有直链，下载必然失败；点文件夹应进入目录而非下载
        if (f.kind == FileKind.DIR) { msg = "文件夹不支持下载，请点进去选择文件"; return }
        msg = "已提交后台下载：${f.name}"
        val plat = current ?: "quark"
        val dest = destOf(f)
        val statePath = dest.absolutePath + ".state"
        val newItem = HistoryItem(
            id = "${System.currentTimeMillis()}_${(0..99999).random()}",
            fid = f.id, name = f.name, kind = f.kind, platform = plat,
            ts = System.currentTimeMillis(), localPath = dest.absolutePath, statePath = statePath,
            reason = "排队中", size = f.size,
            mime = DownloadSupport.mimeOf(f.name, f.kind),
            savedPath = "Download/${f.name}")
        // 用应用级 scope：即使点完立刻切页面，startService 也一定执行，任务不丢
        DownloadSubmitScope.launch {
            // v0.7.51：三条下载路径统一走 ActivityLog.download 门面（去重+act 回填+审计）
            val hid = withContext(Dispatchers.IO) { ActivityLog.download(ctx, "local", newItem) }
            val intent = Intent(ctx, DownloadService::class.java).apply {
                action = DownloadService.ACTION_START
                putExtra(DownloadService.EXTRA_HID, hid)
                putExtra(DownloadService.EXTRA_FID, f.id)
                putExtra(DownloadService.EXTRA_PLATFORM, plat)
                putExtra(DownloadService.EXTRA_DEST, dest.absolutePath)
                putExtra(DownloadService.EXTRA_STATE, statePath)
                putExtra(DownloadService.EXTRA_CHUNKS, Prefs.chunks(ctx))
                putExtra(DownloadService.EXTRA_NAME, f.name)
                putExtra(DownloadService.EXTRA_KIND, f.kind.name)
                putExtra(DownloadService.EXTRA_SIZE, f.size)
            }
            ctx.startForegroundService(intent)
        }
    }

    fun enter(p: String) {
        current = p; files = emptyList(); dirStack = emptyList(); forwardStack = emptyList(); msg = ""
        loadDir("0")
    }

    /** 点文件夹：压栈并进入其 fid 子目录 */
    fun enterDir(f: NetFile) {
        dirStack = dirStack + (f.id to f.name)
        forwardStack = emptyList()   // 新进入子节点清空前进栈
        files = emptyList(); msg = ""
        loadDir(f.id)
        // v0.7.43：浏览目录留痕；同目录 60s 内由 ActivityLog 门面去重，不刷屏
        val trail = dirTrail()
        scope.launch {
            withContext(Dispatchers.IO) {
                ActivityLog.record(ctx, deviceId, ActivityLog.Act.BROWSE_DIR, HistoryItem(
                    id = "${System.currentTimeMillis()}_${(0..99999).random()}",
                    fid = f.id, name = f.name, kind = FileKind.DIR,
                    platform = current ?: "quark", ts = System.currentTimeMillis(), detail = trail))
            }
        }
    }

    /** 返回：有上级目录回上级并弹栈，栈空回平台列表；离开的节点压入前进栈 */
    fun back() {
        if (dirStack.isEmpty()) { current = null; files = emptyList(); forwardStack = emptyList(); msg = ""; return }
        val left = dirStack.last()
        forwardStack = forwardStack + left
        dirStack = dirStack.dropLast(1)
        files = emptyList(); msg = ""
        loadDir(dirStack.lastOrNull()?.first ?: "0")
    }

    /** 前进：恢复刚回退的目录 */
    fun forward() {
        if (forwardStack.isEmpty()) return
        val node = forwardStack.last()
        forwardStack = forwardStack.dropLast(1)
        dirStack = dirStack + node
        files = emptyList(); msg = ""
        loadDir(node.first)
    }

    /** v0.7.0 统一入口：所有功能的唯一分派处（单选格 + 多选批量栏共用），杜绝多处 when(a.id)。
     *  三道闸：等级锁→升级引导 / 能力降级→提示 / 对象层级→提示；全通过才执行。加减功能只改 PanelActions.ALL + 此处一个分支。 */
    fun dispatchAction(a: PanelAction, f: NetFile) {
        if (!PanelActions.unlocked(role, a)) { upgradeFor = a; return }
        val platNow = current ?: "quark"
        val dh = PanelActions.degradeHint(ctx, platNow, a)
        if (dh.isNotBlank()) { msg = dh; return }
        val th = PanelActions.targetHint(a, f.kind == FileKind.DIR)
        if (th.isNotBlank()) { msg = th; return }
        when (a.id) {
            "read" -> when (f.kind) {
                FileKind.VIDEO, FileKind.AUDIO -> playFile(f)
                FileKind.IMAGE, FileKind.DOC -> previewFile(f)
                else -> msg = "「${f.name}」暂不支持应用内阅读，可点「下载」后用其他应用打开"
            }
            "download" -> downloadFile(f)
            "detail" -> detailTarget = f
            "rename" -> { renameInput = f.name; renameTarget = f }
            "share" -> doShare(f)
            "move" -> openMovePicker(f)
            "link" -> doDirectLink(f)
            "info" -> doLinkInfo(f)
            "mkdir" -> {
                // v0.7.46：新建文件夹固定落在「当前所在目录」，与选中项平级；
                // 旧逻辑选中 DIR 时用 f.id 当 parent，会把新文件夹建进选中项内部（与上传口径也不一致）。
                mkdirParent = dirStack.lastOrNull()?.first ?: "0"
                mkdirInput = ""; mkdirOpen = true
            }
            "upload" -> pickFile.launch("*/*")
            "archive" -> { archiveTarget = f; archiveFormat = "zip" }
            "extract" -> doExtract(f)
            "delete" -> delTarget = f
        }
    }

    /** v0.7.0 批量分派：download 逐个提交 Service（无共享 state，安全）；
     *  其余弹窗型操作（move/archive/delete/share）以首个目标触发一次弹窗，避免逐个覆盖 delTarget/moveTarget 等状态。
     *  等级/能力/对象三闸复用 dispatchAction 逻辑，不重复判定。 */
    fun batchDispatch(a: PanelAction, selected: List<NetFile>) {
        if (!PanelActions.unlocked(role, a)) { upgradeFor = a; return }
        val platNow = current ?: "quark"
        val dh = PanelActions.degradeHint(ctx, platNow, a)
        if (dh.isNotBlank()) { msg = dh; return }
        val usable = selected.filter { PanelActions.targetHint(a, it.kind == FileKind.DIR).isBlank() }
        if (usable.isEmpty()) { msg = "所选条目都不支持「${a.label}」（文件夹不可下载/打包）"; return }
        when (a.id) {
            "download" -> {   // 真批量：每个文件独立提交后台服务
                val skipped = selected.size - usable.size
                usable.forEach { downloadFile(it) }
                msg = "已提交 ${usable.size} 个后台下载" + if (skipped > 0) "（跳过 $skipped 个文件夹）" else ""
            }
            else -> {          // 弹窗型：单次触发，提示批量限制（诚实，不假装全处理）
                if (usable.size > 1) msg = "「${a.label}」为单目标操作，已定位到首个：${usable.first().name}（共选 ${usable.size} 项）"
                dispatchAction(a, usable.first())
            }
        }
    }

    // 云盘方向盘：◀ 回上级目录（到平台列表再回上一 tab）、▶ 前进子目录、▲▼ 滚动文件列表
    val platLabel = current ?: "平台"
    NavPadEffect(NavPadHub.Actions(
        label = if (dirStack.isEmpty()) platLabel.take(4) else "L${dirStack.size}",
        up = { AppNav.scrollBy(-420) },
        down = { AppNav.scrollBy(420) },
        back = {
            if (preview != null) preview = null
            else if (playing != null) playing = null
            else if (dirStack.isNotEmpty() || current != null) back()
            else AppNav.back?.invoke()
        },
        forward = { if (preview == null && playing == null) forward() else AppNav.forward?.invoke() },
    ))

    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        if (current == null) {
            // ── P0.104 三胶囊：网盘/索引/同步分屏，参照首页黄底统一面板语言 ──
            // 铺满：父容器 verticalScroll 给无限高度约束，weight 无法铺满；改用屏高减去顶部占用做最小高度
            // 背景对齐中台：去 BoxBrush 满铺，露全局 CrystalBgBrush 浅绿底；宫格自身米色小方块
            val cloudPanelMinH = (LocalConfiguration.current.screenHeightDp - 196).dp.coerceAtLeast(360.dp)
            Column(Modifier.fillMaxWidth().heightIn(min = cloudPanelMinH)) {
                // 胶囊入口行：选中实底白字
                Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp, vertical = 10.dp),
                    horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    val tabs = listOf("网盘", "索引", "同步")
                    tabs.forEachIndexed { idx, label ->
                        val selected = cloudTab == idx
                        Box(Modifier.weight(1f).clip(RoundedCornerShape(999.dp))
                            .background(if (selected) CRYSTAL_PRIMARY else BOX_INNER)
                            .border(1.dp, if (selected) CRYSTAL_PRIMARY else BOX_LINE, RoundedCornerShape(999.dp))
                            .clickable { cloudTab = idx }
                            .padding(vertical = 8.dp), contentAlignment = Alignment.Center) {
                            Text(label, fontSize = 12.sp, fontWeight = FontWeight.Bold,
                                color = if (selected) Color.White else Color(0xFF6B6552))
                        }
                    }
                }
                Box(Modifier.fillMaxWidth().height(1.dp).background(BOX_LINE))
                Column(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 12.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    when (cloudTab) {
                        // 0 网盘：宫格为主体 + 操作说明折叠
                        0 -> {
                            val platOrder = remember(VaultState.hiddenVersion) { OrderStore.read(ctx, "cloud", CredentialStore.PLATFORMS.map { it.first }) }
                            val platList = orderedBy(platOrder, CredentialStore.PLATFORMS, { it.first }, OrderStore.hiddenIds(ctx, "cloud"))
                            platList.chunked(4).forEach { row ->
                                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                                    row.forEach { (id, name, supported) ->
                                        val bound = states[id] == true
                                        PanelCard(Modifier.weight(1f).height(84.dp)
                                            .reorderDrag(id, platOrder, { OrderStore.write(ctx, "cloud", platOrder) }, columns = 4, cellDp = 84, ns = "cloud")
                                            .clickable(enabled = supported) { if (bound) enter(id) else loginTarget = id }) {
                                            CloudPlatformTile(id, name, bound, supported)
                                        }
                                    }
                                    repeat(4 - row.size) { Spacer(Modifier.weight(1f)) }
                                }
                                Spacer(Modifier.height(10.dp))
                            }
                            // v0.2.39 删「更多网盘」占位格；v0.2.40 说明已提到 AppShell 悬浮 HelpFold
                        }
                        // 1 索引：搜索 + 命中结果
                        1 -> {
                            val canSearchCloud = RoleGate.canSearch(role)
                            OutlinedTextField(value = cloudQuery, onValueChange = { cloudQuery = it },
                                placeholder = { Text("搜我的云盘（文件+文件夹，本地索引）", fontSize = 12.sp) },
                                modifier = Modifier.fillMaxWidth(), singleLine = true, enabled = canSearchCloud,
                                leadingIcon = { Text("搜", color = CRYSTAL_PRIMARY, fontWeight = FontWeight.Bold) })
                            
                            if (cloudQuery.isNotBlank()) {
                                Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(PanelTokens.RADIUS_DP.dp)).background(PanelTokens.BG)
                                    .border(1.dp, PanelTokens.STROKE, RoundedCornerShape(PanelTokens.RADIUS_DP.dp)).padding(10.dp),
                                    verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                    val platName = { id: String -> CredentialStore.PLATFORMS.firstOrNull { it.first == id }?.second ?: id }
                                    Text("云盘命中 ${cloudHits.size} 项（文件+文件夹，来自本地索引）",
                                        style = MaterialTheme.typography.labelSmall, color = CRYSTAL_PRIMARY)
                                    if (cloudHits.isEmpty()) Text("索引暂无命中。可先到「同步」补索引，或浏览云盘目录自动积累；确认已绑 cookie。",
                                        style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                                    cloudHits.forEach { h ->
                                        val isDir = h.file.kind == FileKind.DIR
                                        Row(verticalAlignment = Alignment.CenterVertically) {
                                            Text(if (isDir) "📁" else "·",
                                                style = MaterialTheme.typography.bodySmall)
                                            Text("[${platName(h.platform)}] ",
                                                style = MaterialTheme.typography.bodySmall)
                                            // v0.7.47：父目录逐级可点，直接进任意一级文件夹（此前只是文本，进不去）
                                            h.dirStack.forEachIndexed { idx, seg ->
                                                Text(seg.second, style = MaterialTheme.typography.bodySmall,
                                                    color = CRYSTAL_PRIMARY,
                                                    modifier = Modifier.clickable {
                                                        openCloudFolder(h.platform, h.dirStack.take(idx + 1))
                                                    })
                                                Text(" / ", style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                                            }
                                            // 命中项本身：文件→进所在目录，文件夹→进该文件夹
                                            Text(h.file.name, style = MaterialTheme.typography.bodySmall,
                                                color = CRYSTAL_PRIMARY,
                                                modifier = Modifier.clickable { openCloudHit(h) })
                                        }
                                    }
                                }
                            }
                        }
                        // 2 同步：同步按钮 + 一行状态摘要 + 详情折叠
                        2 -> {
                            val canSync = RightsTable.can(role, "增量同步")   // 矩阵：钻石+（体验档按第2列独立取值）
                            // 增量/全量共用同一套同步与复位逻辑，仅 force 入参不同
                            val doSync: (Boolean) -> Unit = { force ->
                                cloudScanning = true
                                cloudSyncText = if (force) "全量重扫中…" else "增量同步中…"
                                cloudIndexInfo = cloudIndex.summary()
                                scope.launch {
                                    try {
                                        val r = syncCloudIndex({ prog -> cloudSyncText = prog }, force)
                                        cloudIndexInfo = cloudIndex.summary()
                                        cloudSyncText = buildString {
                                            append("${if (force) "全量重扫" else "增量同步"}完成：新增 ${r.entries} 项 / ${r.addedDirs} 目录")
                                            if (r.failDirs > 0) append(" · 失败 ${r.failDirs}（${r.reasons.take(3).joinToString("；")}）")
                                            if (r.truncated) append(" · 部分目录超12层未扫完")
                                            if (r.timedOut) append(" · 已到 20 秒上限停止")
                                        }
                                        cloudHits = if (cloudQuery.isBlank()) emptyList()
                                        else cloudIndex.search(cloudQuery.trim()).map { CloudHit(it.platform, it.file, it.dirStack) }
                                    } catch (e: Exception) {
                                        cloudSyncText = "同步异常：${e.message ?: e.javaClass.simpleName}"
                                    } finally {
                                        cloudScanning = false   // 任何路径都复位，杜绝永久"正在同步"
                                    }
                                }
                            }
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                OutlinedButton(onClick = { doSync(false) }, modifier = Modifier.weight(1f),
                                    border = BorderStroke(1.dp, CRYSTAL_PRIMARY),
                                    enabled = canSync && !cloudScanning) {
                                    Text(if (cloudScanning) "同步中…" else if (canSync) "增量同步·20秒" else "🔒增量同步·钻石+")
                                }
                                OutlinedButton(onClick = { doSync(true) }, modifier = Modifier.weight(1f),
                                    border = BorderStroke(1.dp, Color(0xFFB26A4B)),
                                    enabled = canSync && !cloudScanning) {
                                    Text(if (cloudScanning) "同步中…" else if (canSync) "全量重扫·查新增" else "🔒全量重扫·钻石+")
                                }
                            }
                            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                                val brief = cloudIndexInfo.substringBefore(" · 异常：")
                                Text(brief, style = MaterialTheme.typography.labelSmall, color = Color(0xFF8B8470),
                                    modifier = Modifier.weight(1f))
                                TextButton(onClick = { diagExpanded = !diagExpanded }) {
                                    Text(if (diagExpanded) "收起" else "详情", fontSize = 11.sp)
                                }
                            }
                            if (diagExpanded) {
                                Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(PanelTokens.RADIUS_DP.dp)).background(PanelTokens.BG)
                                    .border(1.dp, PanelTokens.STROKE, RoundedCornerShape(PanelTokens.RADIUS_DP.dp)).padding(10.dp),
                                    verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                    if (cloudSyncText.isNotBlank())
                                        Text(cloudSyncText, style = MaterialTheme.typography.labelSmall, color = Color(0xFF8B8470))
                                    val errDetail = cloudIndexInfo.substringAfter(" · 异常：", "")
                                    if (errDetail.isNotBlank())
                                        Text(errDetail.replace("；", "\n"), style = MaterialTheme.typography.labelSmall, color = Color(0xFFB26A4B))
                                }
                            }
                        }
                    }
                }
            }
        } else {
            Text("◀ 方向盘回退 · ▶ 前进", fontSize = 11.sp, color = CRYSTAL_PRIMARY_LIGHT)
            val crumb = if (dirStack.isEmpty()) current ?: "" else dirStack.joinToString(" / ") { it.second }
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Text("$crumb · 文件", style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
                // v0.4.0：新建/上传已收进水晶面板统一网格（能力表按盘显隐），顶部不再散落写入口
            }
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                TextButton(onClick = { loadCurrent() }) { Text("⟳ 刷新", fontSize = 12.sp) }
                TextButton(onClick = { sortMode = (sortMode + 1) % (sortLabels.size * 2) }) {
                    Text("排序：${sortLabels[sortMode / 2]}${if (sortMode % 2 == 0) "↓" else "↑"}", fontSize = 12.sp)
                }
                // v0.7.0 多选入口：排序后切换；进多选默认选当前长按项（官方逻辑），此处进入时清空
                TextButton(onClick = {
                    multiMode = !multiMode
                    selected = emptySet()
                }) { Text(if (multiMode) "☑退出多选" else "☑多选", fontSize = 12.sp) }
                current?.let { p ->
                    val pName = CredentialStore.PLATFORMS.firstOrNull { it.first == p }?.second ?: p
                    TextButton(onClick = { accountTarget = p to pName }) { Text("👤 账号", fontSize = 12.sp) }
                    TextButton(onClick = { loginTarget = p }) { Text("重绑", fontSize = 12.sp) }
                }
            }
            // v0.7.0 多选批量栏：数据驱动 batchables()（下载/移动/分享/删除/打包，去转存留分享）。
            // 官方全选逻辑：默认选长按项→全选全勾→手动取消；选中>1 时单项目操作由 dispatchAction 的对象层级闸拦截。
            if (multiMode) {
                val selFiles = files.filter { it.id in selected }
                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    TextButton(onClick = {
                        selected = if (selected.size == files.size) emptySet() else files.map { it.id }.toSet()
                    }) {
                        Text(if (selected.size == files.size && files.isNotEmpty()) "取消全选" else "全选", fontSize = 12.sp)
                    }
                    Text("已选 ${selected.size}", fontSize = 11.sp, color = CRYSTAL_PRIMARY)
                }
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    PanelActions.batchables().forEach { a ->
                        val locked = !PanelActions.unlocked(role, a)
                        TextButton(onClick = {
                            if (locked) { upgradeFor = a }
                            else if (selFiles.isEmpty()) { msg = "请先勾选文件" }
                            else batchDispatch(a, selFiles)
                        }) {
                            Text("${a.icon}${a.label}${if (locked) "🔒" else ""}", fontSize = 12.sp,
                                color = if (locked) Color(0xFF9A9AB0) else CRYSTAL_PRIMARY)
                        }
                    }
                }
            }
            val p = dlProg
            if (p != null && p.total > 0) {
                LinearProgressIndicator(progress = { p.pct / 100f }, modifier = Modifier.fillMaxWidth())
                val tag = when (p.status) { "PAUSE" -> "（已暂停）"; "DONE" -> "（完成）"; else -> "" }
                Text("${p.pct}%$tag · ${fmtSize(p.done)}/${fmtSize(p.total)}${if (p.speed.isNotBlank()) " · ${p.speed}" else ""}",
                    style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                if (p.diag.isNotBlank())
                    Text(p.diag, style = MaterialTheme.typography.bodySmall, color = WARN)
            }
            if (msg.isNotBlank()) Text(msg, style = MaterialTheme.typography.bodySmall, color = Color.Gray)
            // v0.4.3 排序做全：9 维度 × 双向；目录恒前置、纯本地不联网。
            val dim = sortMode / 2
            val desc = sortMode % 2 == 0
            val timeUnavailable = dim == 3 && files.isNotEmpty() && files.all { it.mtime == 0L }
            // 每维度单独排序，类型安全；时间维度真身无数据源时降级按名称（不伪造）
            val baseSorted: List<NetFile> = if (timeUnavailable) {
                files.sortedBy { it.name.lowercase() }
            } else when (dim) {
                0 -> files.sortedBy { it.name.lowercase() }
                1 -> files.sortedBy { it.size }
                2 -> files.sortedBy { it.kind.ordinal }
                3 -> files.sortedBy { it.mtime }
                4 -> files.sortedBy { it.name.substringAfterLast('.', "").lowercase() }
                5 -> files.sortedBy { it.path.count { c -> c == '/' } }
                6 -> files.sortedBy { it.platform }
                7 -> files.sortedBy { it.id }
                else -> files.sortedBy { it.name.hashCode() }
            }
            val descSorted = if (desc && !timeUnavailable) baseSorted.reversed() else baseSorted
            val sortedFiles = descSorted.sortedBy { it.kind != FileKind.DIR }
            if (timeUnavailable && msg.isBlank()) msg = "排序提示：当前网盘接口不提供修改时间，已按名称代替"
            sortedFiles.forEach { f ->
                val isSel = f.id in selected
                PanelCard(Modifier.fillMaxWidth().combinedClickable(
                    onLongClick = {
                        // 官方逻辑：长按进多选并默认选这一项；已在选择态时长按=勾选
                        if (!multiMode) { multiMode = true; selected = setOf(f.id) }
                        else selected = if (isSel) selected - f.id else selected + f.id
                    },
                    onClick = {
                        if (multiMode) {   // 选择态：单击=勾选/取消，不再进目录/预览
                            selected = if (isSel) selected - f.id else selected + f.id
                        } else {
                            when (f.kind) {
                                FileKind.DIR -> enterDir(f)      // 文件夹：进入子目录
                                else -> openFile(f)              // 文件：预览/播放，下载只走水晶面板
                            }
                        }
                    }
                )) {
                    Row(Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                        if (multiMode) {
                            Text(if (isSel) "☑" else "☐", fontSize = 18.sp, color = CRYSTAL_PRIMARY)
                            Spacer(Modifier.width(8.dp))
                        }
                        Text(if (f.kind == FileKind.DIR) "DIR" else f.kind.name,
                            Modifier.background(MaterialTheme.colorScheme.primaryContainer,
                            MaterialTheme.shapes.small).padding(horizontal = 6.dp, vertical = 3.dp), fontSize = 11.sp)
                        Spacer(Modifier.width(10.dp))
                        Text(f.name, Modifier.weight(1f), maxLines = 1, overflow = TextOverflow.Ellipsis)
                        if (!multiMode) {
                            // v0.4.2：⋯ 恒显示（有任一可见动作即可进面板），逐动作角色门交给 PanelActions.visible
                            Spacer(Modifier.width(6.dp))
                            TextButton(onClick = { opTarget = f }) { Text("⋯", fontWeight = FontWeight.Bold) }
                        }
                    }
                }
            }
        }
    }
    // v0.7.0 水晶玻璃操作面板：全功能可见（可见但打不开），13 格统一渲染；等级/能力/对象三闸在 dispatchAction 统一判定。
    // 增删功能只改 PanelActions.ALL + dispatchAction 一处，本渲染块零改动。
    opTarget?.let { f ->
        val actions = PanelActions.visible()   // 全量 13 项，恒渲染
        Dialog(onDismissRequest = { opTarget = null }, properties = DialogProperties(usePlatformDefaultWidth = false)) {
            Surface(
                Modifier.fillMaxWidth().padding(horizontal = 28.dp)
                    .clip(RoundedCornerShape(26.dp))
                    .background(CRYSTAL_GLASS)
                    .border(1.dp, Color.White, RoundedCornerShape(26.dp)),
                color = Color.Transparent, shape = RoundedCornerShape(26.dp),
                shadowElevation = 18.dp
            ) {
                Column(Modifier.padding(20.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text(f.name, maxLines = 2, overflow = TextOverflow.Ellipsis,
                        style = MaterialTheme.typography.titleMedium, color = CRYSTAL_PRIMARY)
                    Text("全部功能均可见；灰显带🔒=等级不足，点击可查看升级方式",
                        style = MaterialTheme.typography.bodySmall, color = Color(0xFF555570))
                    // 3 列统一网格：全功能同款方格；locked 灰显可点（点了弹升级引导）
                    actions.chunked(3).forEach { row ->
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            row.forEach { a ->
                                Box(Modifier.weight(1f)) {
                                    PanelActionCell(a.icon, a.label, locked = !PanelActions.unlocked(role, a)) {
                                        opTarget = null
                                        dispatchAction(a, f)   // 唯一分派入口
                                    }
                                }
                            }
                        }
                    }
                    TextButton(onClick = { opTarget = null }, Modifier.align(Alignment.CenterHorizontally)) {
                        Text("取消", color = Color.Gray)
                    }
                }
            }
        }
    }
    // v0.7.0 等级升级引导：点锁定格弹窗，说明需哪一级 + 升级路径（可见但打不开 → 刺激升级）
    upgradeFor?.let { a ->
        AlertDialog(
            onDismissRequest = { upgradeFor = null },
            title = { Text("「${a.label}」需要${PanelActions.roleLabel(a.roleNeed)}等级") },
            text = {
                Text("当前等级：${PanelActions.roleLabel(role)}\n\n" +
                    "升级方式：${PanelActions.upgradeHow(a.roleNeed)}\n\n" +
                    "签到/积分只增加配额，不解锁功能门禁；升级需授权码。",
                    style = MaterialTheme.typography.bodySmall)
            },
            confirmButton = { TextButton(onClick = { upgradeFor = null }) { Text("知道了") } }
        )
    }
    // 删除二次确认（防误删；真身删前另落备份清单）
    delTarget?.let { f ->
        AlertDialog(
            onDismissRequest = { delTarget = null },
            title = { Text("确认删除") },
            text = { Text("确认删除「${f.name}」？\n\n真身会在删前落一份备份清单；此操作不可在本 App 内撤销。",
                style = MaterialTheme.typography.bodySmall) },
            confirmButton = { TextButton(onClick = { doDelete(f) }) { Text("确认删除", color = BAD) } },
            dismissButton = { TextButton(onClick = { delTarget = null }) { Text("取消") } }
        )
    }
    // 移动目录选择器：列文件夹 → 进子目录/返回 → 选「移到此处」
    moveTarget?.let { f ->
        AlertDialog(
            onDismissRequest = { moveTarget = null },
            title = { Text("移动「${f.name}」到") },
            text = {
                Column {
                    val crumb = if (moveStack.isEmpty()) "根目录" else moveStack.joinToString(" / ") { it.second }
                    Text("当前位置：$crumb", style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                    Spacer(Modifier.height(6.dp))
                    if (moveStack.isNotEmpty()) {
                        TextButton(onClick = {
                            moveStack = moveStack.dropLast(1)
                            loadMoveDir(moveStack.lastOrNull()?.first ?: "0")
                        }) { Text("‹ 返回上级") }
                    }
                    Column(Modifier.heightIn(max = 260.dp).verticalScroll(rememberScrollState())) {
                        moveFiles.forEach { d ->
                            PanelCard(Modifier.fillMaxWidth().clickable {
                                moveStack = moveStack + (d.id to d.name)
                                loadMoveDir(d.id)
                            }) {
                                Text("📁 ${d.name}", Modifier.padding(10.dp),
                                    style = MaterialTheme.typography.bodySmall)
                            }
                            Spacer(Modifier.height(4.dp))
                        }
                        if (moveFiles.isEmpty()) Text("（暂无子目录）", style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                    }
                }
            },
            confirmButton = { TextButton(onClick = { doMove() }) { Text("移到此处") } },
            dismissButton = { TextButton(onClick = { moveTarget = null; moveStack = emptyList() }) { Text("取消") } }
        )
    }
    // 查看详情：统一走适配器（本地元数据，无额外网络）
    detailTarget?.let { f ->
        var detailText by remember { mutableStateOf("读取中...") }
        LaunchedEffect(f) {
            detailText = when (val r = withContext(Dispatchers.IO) {
                Registry.get(current ?: "quark")?.detail(f)
            }) {
                is OpResult.Ok -> r.data
                is OpResult.Err -> "详情读取失败：${r.reason}"
                is OpResult.Unknown -> "无法判定：${r.reason}"
                null -> "无适配器"
            }
        }
        AlertDialog(
            onDismissRequest = { detailTarget = null },
            title = { Text("查看详情") },
            text = { Text(detailText, style = MaterialTheme.typography.bodyMedium) },
            confirmButton = { TextButton(onClick = { detailTarget = null }) { Text("关闭") } }
        )
    }
    // 重命名
    renameTarget?.let { f ->
        AlertDialog(
            onDismissRequest = { renameTarget = null },
            title = { Text("重命名") },
            text = {
                OutlinedTextField(value = renameInput, onValueChange = { renameInput = it },
                    label = { Text("新名称") }, singleLine = true, modifier = Modifier.fillMaxWidth())
            },
            confirmButton = { TextButton(onClick = { doRename(f) }, enabled = renameInput.trim().isNotBlank()) { Text("确定") } },
            dismissButton = { TextButton(onClick = { renameTarget = null }) { Text("取消") } }
        )
    }
    // 新建文件夹
    if (mkdirOpen) {
        AlertDialog(
            onDismissRequest = { mkdirOpen = false },
            title = { Text("新建文件夹") },
            text = {
                OutlinedTextField(value = mkdirInput, onValueChange = { mkdirInput = it },
                    label = { Text("文件夹名称") }, singleLine = true, modifier = Modifier.fillMaxWidth())
            },
            confirmButton = { TextButton(onClick = { doMkdir() }, enabled = mkdirInput.trim().isNotBlank()) { Text("创建") } },
            dismissButton = { TextButton(onClick = { mkdirOpen = false }) { Text("取消") } }
        )
    }
    // v0.4.3 打包格式选择弹窗
    archiveTarget?.let { target ->
        AlertDialog(
            onDismissRequest = { archiveTarget = null },
            title = { Text("打包 · ${target.name}") },
            text = {
                Column {
                    Text("选择格式（zip 通用 / tar.gz 高压缩 / tar.bz2 更高压缩）：",
                        style = MaterialTheme.typography.bodySmall, color = Color(0xFF555570))
                    Spacer(Modifier.height(6.dp))
                    archiveFormats.forEach { fmt ->
                        TextButton(onClick = { archiveFormat = fmt }, modifier = Modifier.fillMaxWidth()) {
                            Text("${if (fmt == archiveFormat) "● " else "○ "}$fmt",
                                fontWeight = if (fmt == archiveFormat) FontWeight.Bold else FontWeight.Normal,
                                color = if (fmt == archiveFormat) CRYSTAL_PRIMARY else Color.Gray)
                        }
                    }
                    Text("说明：7z/rar 需第三方库暂不支持；打包后自动上传回当前目录。",
                        style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                }
            },
            confirmButton = { TextButton(onClick = { doArchive(target, archiveFormat); archiveTarget = null }) { Text("开始打包") } },
            dismissButton = { TextButton(onClick = { archiveTarget = null }) { Text("取消") } }
        )
    }
    // 分享结果：显示链接 + 复制
    shareLink?.let { link ->
        AlertDialog(
            onDismissRequest = { shareLink = null },
            title = { Text("分享已创建") },
            text = {
                Column {
                    Text("公开永久链接：", style = MaterialTheme.typography.bodySmall)
                    Text(link, style = MaterialTheme.typography.bodySmall, color = CRYSTAL_PRIMARY)
                }
            },
            confirmButton = { TextButton(onClick = { copyLocal("分享链接", link) }) { Text("复制链接") } },
            dismissButton = { TextButton(onClick = { shareLink = null }) { Text("关闭") } }
        )
    }
    // 文档/图片阅读：本地落地后应用内渲染
    preview?.let { InAppViewer(it) { preview = null } }
    // 视频/音频播放：全新播放模块（冻结引擎 + 照搬 OK controller）
    // 方向盘 ▲▼ 切集：在当前目录的视频/音频项里按 name 定位，循环切换
    val playList = files.filter { it.kind == FileKind.VIDEO || it.kind == FileKind.AUDIO }
    val playIdx = playing?.let { p -> playList.indexOfFirst { it.name == p.name } } ?: -1
    playing?.let { p ->
        PlayerScreen(p, onClose = { playing = null },
            onPrev = if (playList.size > 1) {
                { val k = if (playIdx <= 0) playList.lastIndex else playIdx - 1; playFile(playList[k]) }
            } else null,
            onNext = if (playList.size > 1) {
                { val k = if (playIdx < 0 || playIdx >= playList.lastIndex) 0 else playIdx + 1; playFile(playList[k]) }
            } else null,
            posLabel = if (playIdx >= 0) "${playIdx + 1}/${playList.size}" else "播放")
    }
    // 三态登录面板：扫码/账密/Cookie 统一写 CredentialStore；保存后刷新绑定状态
    loginTarget?.let { p ->
        CloudLoginSheet(p, CredentialStore.PLATFORMS.firstOrNull { it.first == p }?.second ?: p,
            onDismiss = { loginTarget = null },
            onSaved = { refreshStates() })
    }
    // 个人中心：昵称/会员/到期/空间 + 新用户注册引导
    accountTarget?.let { (p, n) -> AccountCenterSheet(p, n) { accountTarget = null } }
}

// ── 应用内预览：视频流式边下边播 / 图片·PDF 渲染本地缓存，绝不跳外部 App ────────
private data class PreviewItem(
    val file: NetFile,
    val localPath: String,
)

@Composable
private fun InAppViewer(item: PreviewItem, onClose: () -> Unit) {
    val ctx = LocalContext.current
    val view = LocalView.current
    var immersive by remember { mutableStateOf(false) }
    var themeIdx by remember { mutableIntStateOf(0) }   // 阅读主题：0纸质 1护眼 2夜间
    val pal = READ_PALETTES[themeIdx]
    val scope = rememberCoroutineScope()
    // 进入/退出全屏：隐藏或恢复系统栏（状态栏+手势条），四种预览统一。
    fun applyImmersive(on: Boolean) {
        val window = findActivity(ctx)?.window ?: return
        WindowCompat.setDecorFitsSystemWindows(window, !on)
        WindowCompat.getInsetsController(window, view)?.apply {
            if (on) {
                hide(WindowInsetsCompat.Type.systemBars())
                systemBarsBehavior =
                    WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
            } else show(WindowInsetsCompat.Type.systemBars())
        }
    }
    DisposableEffect(Unit) { onDispose { applyImmersive(false) } }

    Dialog(
        onDismissRequest = onClose,
        properties = DialogProperties(usePlatformDefaultWidth = false)
    ) {
        Surface(Modifier.fillMaxSize(), color = pal.bg) {
            Box(Modifier.fillMaxSize()) {
                // 内容铺满；全屏时标题栏隐藏
                Box(Modifier.fillMaxSize()) {
                    when (item.file.kind) {
                        FileKind.IMAGE -> ImagePreview(localPath = item.localPath)
                        FileKind.DOC -> {
                            val low = item.file.name.lowercase()
                            if (low.endsWith(".pdf")) PdfPreview(localPath = item.localPath, name = item.file.name, pal = pal)
                            else DocTextViewer(localPath = item.localPath, name = item.file.name, pal = pal)
                        }
                        else -> Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                            Text("此格式暂不支持应用内预览：${item.file.kind}", color = pal.text)
                        }
                    }
                }
                // 标题栏：纸质/护眼用浅玻璃条、夜间用紫蓝渐变；全屏时收起
                if (!immersive) {
                    Row(
                        Modifier.fillMaxWidth()
                            .background(pal.barBg)
                            .border(1.dp, CRYSTAL_STROKE)
                            .padding(horizontal = 14.dp, vertical = 10.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(item.file.name, Modifier.weight(1f),
                            color = if (themeIdx == 2) Color.White else pal.barText,
                            maxLines = 1, overflow = TextOverflow.Ellipsis,
                            style = MaterialTheme.typography.titleSmall)
                        Spacer(Modifier.width(6.dp))
                        ViewerGlassButton("${pal.label}◐",
                            { themeIdx = (themeIdx + 1) % READ_PALETTES.size }, pal = pal)
                        Spacer(Modifier.width(6.dp))
                        if (item.file.kind == FileKind.IMAGE || item.file.kind == FileKind.DOC) {
                            ViewerGlassButton("全屏", { immersive = true; applyImmersive(true) }, pal = pal)
                            Spacer(Modifier.width(6.dp))
                        }
                        ViewerGlassButton("关闭 ✕", onClose, pal = pal)
                    }
                } else {
                    Box(
                        Modifier.align(Alignment.TopEnd).padding(10.dp)
                            .clip(RoundedCornerShape(50))
                            .background(pal.barBg)
                            .border(1.dp, CRYSTAL_STROKE, RoundedCornerShape(50))
                            .clickable { immersive = false; applyImmersive(false) }
                            .padding(horizontal = 14.dp, vertical = 8.dp)
                    ) { Text("退出全屏", color = if (themeIdx == 2) Color.White else pal.barText, fontSize = 12.sp) }
                }
            }
        }
    }
}

/** 图片：Coil 加载本地已下载文件 */
@Composable
private fun ImagePreview(localPath: String) {
    val ctx = LocalContext.current
    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
        AsyncImage(
            model = ImageRequest.Builder(ctx).data(File(localPath)).build(),
            contentDescription = null,
            modifier = Modifier.fillMaxSize(), contentScale = ContentScale.Fit
        )
    }
}

/** PDF：本地 PdfRenderer 渲染；WPS 式交互——点左半屏上一页/右半屏下一页（每次一页），
 *  长按弹目录树（pypdf outline，无书签回退页码网格），左右滑动也可切页。 */
@Composable
private fun PdfPreview(localPath: String, name: String, pal: ReadPalette) {
    var renderer by remember { mutableStateOf<PdfRenderer?>(null) }
    var fd by remember { mutableStateOf<ParcelFileDescriptor?>(null) }
    var bitmap by remember { mutableStateOf<Bitmap?>(null) }
    var bgBitmap by remember { mutableStateOf<Bitmap?>(null) }   // 降采样铺底，消除上下死黑
    var page by remember { mutableIntStateOf(0) }
    var pageCount by remember { mutableIntStateOf(0) }
    var err by remember { mutableStateOf("") }
    var loading by remember { mutableStateOf(true) }
    var showToc by remember { mutableStateOf(false) }
    var outline by remember { mutableStateOf<List<OutlineNode>>(emptyList()) }
    var tocLoading by remember { mutableStateOf(false) }

    fun goto(p: Int) { if (p in 0 until pageCount) page = p }

    LaunchedEffect(localPath) {
        withContext(Dispatchers.IO) {
            try {
                val pfd = ParcelFileDescriptor.open(File(localPath), ParcelFileDescriptor.MODE_READ_ONLY)
                val r = PdfRenderer(pfd)
                fd = pfd; renderer = r; pageCount = r.pageCount
                loading = false
            } catch (e: Exception) {
                err = "PDF 打开失败：${e.message}"; loading = false
            }
        }
    }
    LaunchedEffect(renderer, page) {
        val r = renderer ?: return@LaunchedEffect
        withContext(Dispatchers.IO) {
            try {
                val pg = r.openPage(page.coerceIn(0, r.pageCount - 1))
                val bmp = Bitmap.createBitmap(
                    (pg.width * 1.5f).toInt().coerceAtLeast(1),
                    (pg.height * 1.5f).toInt().coerceAtLeast(1),
                    Bitmap.Config.ARGB_8888
                )
                bmp.eraseColor(android.graphics.Color.WHITE)
                pg.render(bmp, null, null, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY)
                pg.close()
                bitmap = bmp
                // 降采样铺底：极小位图放大后天然柔化，充满屏幕消除上下黑边（无需 API31 blur）
                val sw = (bmp.width / 16).coerceAtLeast(1)
                val sh = (bmp.height / 16).coerceAtLeast(1)
                val small = Bitmap.createScaledBitmap(bmp, sw, sh, true)
                bgBitmap?.takeIf { !it.isRecycled && it !== small }?.recycle()
                bgBitmap = small
            } catch (e: Exception) { err = "渲染失败：${e.message}" }
        }
    }
    // 长按/点目录才去读 outline（离线 pypdf），失败静默回退页码网格；状态自增触发
    var wantOutline by remember { mutableIntStateOf(0) }
    LaunchedEffect(wantOutline) {
        if (wantOutline == 0) return@LaunchedEffect
        tocLoading = true
        val r = withContext(Dispatchers.IO) { PdfOutlineRepo.load(localPath) }
        if (r is OpResult.Ok) outline = r.data
        tocLoading = false
    }
    DisposableEffect(Unit) {
        onDispose {
            try { renderer?.close() } catch (_: Exception) {}
            try { fd?.close() } catch (_: Exception) {}
        }
    }
    if (loading) {
        Box(Modifier.fillMaxSize().background(pal.bg), contentAlignment = Alignment.Center) {
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                CircularProgressIndicator(color = pal.text)
                Spacer(Modifier.height(8.dp))
                Text("载入文档中…", color = pal.text)
            }
        }
    } else if (err.isNotBlank()) {
        Box(Modifier.fillMaxSize().background(pal.bg), contentAlignment = Alignment.Center) {
            Text(err, color = pal.text, modifier = Modifier.padding(16.dp))
        }
    } else {
        Box(Modifier.fillMaxSize().background(pal.bg)) {
            // 模糊铺底（降采样放大，天然柔化），填满屏幕消除上下死黑
            bgBitmap?.let { bg ->
                Image(bitmap = bg.asImageBitmap(), contentDescription = null,
                    modifier = Modifier.fillMaxSize(), contentScale = ContentScale.Crop,
                    alpha = 0.45f)
            }
            // 单击左/右半屏翻一页；长按弹目录。tap 与 drag 拆成独立 pointerInput，避免互相阻塞
            Box(
                Modifier.fillMaxSize()
                    .pointerInput(pageCount) {
                        detectTapGestures(
                            onTap = { off -> if (off.x < size.width / 2f) goto(page - 1) else goto(page + 1) },
                            onLongPress = { wantOutline++; showToc = true }
                        )
                    }
                    .pointerInput(pageCount) {
                        detectHorizontalDragGestures { _, drag ->
                            if (drag < -40) goto(page + 1) else if (drag > 40) goto(page - 1)
                        }
                    },
                contentAlignment = Alignment.Center
            ) {
                bitmap?.let { bmp ->
                    Image(
                        bitmap = bmp.asImageBitmap(), contentDescription = null,
                        modifier = Modifier.fillMaxSize(), contentScale = ContentScale.Fit
                    )
                }
            }
            // 底部：页码 + 明确的「目录/选页」按钮（长按之外的确定性入口）
            Row(
                Modifier.align(Alignment.BottomCenter).padding(bottom = 8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text("第 ${page + 1} / $pageCount 页", color = pal.text, fontSize = 13.sp,
                    modifier = Modifier.background(pal.chipBg, MaterialTheme.shapes.small)
                        .border(1.dp, pal.text.copy(alpha = 0.25f), MaterialTheme.shapes.small)
                        .padding(horizontal = 10.dp, vertical = 6.dp))
                Spacer(Modifier.width(8.dp))
                Button(onClick = { wantOutline++; showToc = true },
                    colors = ButtonDefaults.buttonColors(containerColor = pal.chipBg, contentColor = pal.chipText),
                    border = BorderStroke(1.dp, pal.text.copy(alpha = 0.25f))) {
                    Text("目录 / 选页 ☰", fontSize = 13.sp)
                }
            }
        }
    }
    if (showToc) {
        AlertDialog(
            onDismissRequest = { showToc = false },
            title = { Text("目录 · $name") },
            text = {
                Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState())) {
                    if (tocLoading) {
                        Text("读取目录中…", style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                    }
                    if (outline.isNotEmpty()) {
                        outline.forEach { node -> TocRow(node, 0, page) { p -> goto(p); showToc = false } }
                    } else if (!tocLoading) {
                        Text("该文件无书签目录，可按页码跳转：",
                            style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                        // 页码网格兜底：每页一个按钮
                        val per = 6
                        for (start in 0 until pageCount step per) {
                            Row {
                                for (p in start until (start + per).coerceAtMost(pageCount)) {
                                    TextButton(onClick = { goto(p); showToc = false },
                                        modifier = Modifier.weight(1f)) {
                                        Text("${p + 1}", fontSize = 12.sp,
                                            color = if (p == page) OK else Color.Unspecified)
                                    }
                                }
                            }
                        }
                    }
                }
            },
            confirmButton = { TextButton(onClick = { showToc = false }) { Text("关闭") } }
        )
    }
}

/** 目录树递归行：层级缩进，点击跳到该书签页码。 */
@Composable
private fun TocRow(node: OutlineNode, depth: Int, current: Int, onPick: (Int) -> Unit) {
    TextButton(
        onClick = { onPick(node.page) },
        modifier = Modifier.fillMaxWidth().padding(start = (depth * 16).dp)
    ) {
        Text("${if (depth > 0) "└ " else ""}${node.title} · ${node.page + 1}",
            fontSize = 13.sp, color = if (node.page == current) OK else Color.Unspecified,
            modifier = Modifier.weight(1f))
    }
    node.children.forEach { child -> TocRow(child, depth + 1, current, onPick) }
}

/** TXT/DOCX 应用内阅读：Python doc_reader 抽文本分页 + 章节目录；左半屏上一页/右半屏下一页、
 *  左右滑动切页、长按/「目录」按钮弹目录树。复用 TocRow（章节当扁平一级节点）。 */
@Composable
private fun DocTextViewer(localPath: String, name: String, pal: ReadPalette) {
    var pages by remember { mutableStateOf<List<String>>(emptyList()) }
    var toc by remember { mutableStateOf<List<OutlineNode>>(emptyList()) }
    var page by remember { mutableIntStateOf(0) }
    var total by remember { mutableIntStateOf(0) }
    var err by remember { mutableStateOf("") }
    var loading by remember { mutableStateOf(true) }
    var showToc by remember { mutableStateOf(false) }

    fun goto(p: Int) { if (p in pages.indices) page = p }

    LaunchedEffect(localPath) {
        withContext(Dispatchers.IO) {
            // 传原始文件名：缓存文件是无扩展名 dl_<hash>，Python 侧靠 name 判 docx/txt，
            // 否则会把 ZIP 字节当文本读出 PK 乱码。
            when (val r = PythonBridge.call("doc_reader", "read_doc", localPath, name)) {
                is OpResult.Ok -> {
                    if (r.data.startsWith("DOC|")) {
                        try {
                            val raw = String(Base64.decode(r.data.removePrefix("DOC|"), Base64.DEFAULT), Charsets.UTF_8)
                            val o = JSONObject(raw)
                            val arr = o.optJSONArray("pages")
                            pages = (0 until (arr?.length() ?: 0)).map { i -> arr!!.optString(i) }
                            total = o.optInt("total", 0)
                            val ta = o.optJSONArray("toc")
                            toc = (0 until (ta?.length() ?: 0)).map { i ->
                                val n = ta!!.getJSONObject(i)
                                OutlineNode(n.optString("t", "？"), n.optInt("p", 0), emptyList())
                            }
                        } catch (e: Exception) { err = "文档解析失败：${e.message}" }
                    } else err = r.data.removePrefix("ERR|").ifBlank { "文档读取失败" }
                }
                is OpResult.Err -> err = r.reason
                is OpResult.Unknown -> err = r.reason
            }
            loading = false
        }
    }

    if (loading) {
        Box(Modifier.fillMaxSize().background(pal.bg), contentAlignment = Alignment.Center) {
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                CircularProgressIndicator(color = pal.text); Spacer(Modifier.height(8.dp))
                Text("载入文档中…", color = pal.text)
            }
        }
    } else if (err.isNotBlank() || pages.isEmpty()) {
        Box(Modifier.fillMaxSize().background(pal.bg), contentAlignment = Alignment.Center) {
            Text(err.ifBlank { "文档无正文" }, color = pal.text, modifier = Modifier.padding(16.dp))
        }
    } else {
        Box(Modifier.fillMaxSize().background(pal.bg)) {
            Box(
                Modifier.fillMaxSize()
                    .pointerInput(pages.size) {
                        detectTapGestures(
                            onTap = { off -> if (off.x < size.width / 2f) goto(page - 1) else goto(page + 1) },
                            onLongPress = { showToc = true }
                        )
                    }
                    .pointerInput(pages.size) {
                        detectHorizontalDragGestures { _, drag ->
                            if (drag < -40) goto(page + 1) else if (drag > 40) goto(page - 1)
                        }
                    }
                    .padding(horizontal = 24.dp, vertical = 60.dp)
            ) {
                Text(pages.getOrNull(page) ?: "", color = pal.text,
                    fontSize = 17.sp, lineHeight = 30.sp,
                    modifier = Modifier.fillMaxSize().verticalScroll(rememberScrollState()))
            }
            Row(Modifier.align(Alignment.BottomCenter).padding(bottom = 10.dp)
                    .background(pal.chipBg, RoundedCornerShape(20.dp))
                    .border(1.dp, pal.text.copy(alpha = 0.25f), RoundedCornerShape(20.dp))
                    .padding(horizontal = 6.dp, vertical = 2.dp),
                verticalAlignment = Alignment.CenterVertically) {
                TextButton(onClick = { showToc = true }) { Text("目录", color = pal.chipText) }
                Text("${page + 1} / ${pages.size}", color = pal.chipText, fontSize = 12.sp,
                    modifier = Modifier.padding(horizontal = 12.dp))
                Text("共 $total 字", color = pal.sub, fontSize = 11.sp)
            }
        }
    }
    if (showToc) {
        AlertDialog(
            onDismissRequest = { showToc = false },
            title = { Text("目录 · ${name.take(24)}") },
            text = {
                Column(Modifier.verticalScroll(rememberScrollState())) {
                    if (toc.isEmpty()) Text("（无章节标题，左右翻页阅读）",
                        style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                    else toc.forEach { node -> TocRow(node, 0, page) { p -> goto(p); showToc = false } }
                }
            },
            confirmButton = { TextButton(onClick = { showToc = false }) { Text("关闭") } }
        )
    }
}


/** 统一下载启动入口：重新取链 / 登录成功后自动重试 / 普通重试共用同一 Intent 模板 */
private fun launchDownload(ctx: Context, item: HistoryItem, action: String, size: Long) {
    val intent = Intent(ctx, DownloadService::class.java).apply {
        this.action = action
        putExtra(DownloadService.EXTRA_HID, item.id)
        putExtra(DownloadService.EXTRA_FID, item.fid)
        putExtra(DownloadService.EXTRA_PLATFORM, item.platform)
        putExtra(DownloadService.EXTRA_DEST, item.localPath)
        putExtra(DownloadService.EXTRA_STATE, item.statePath)
        putExtra(DownloadService.EXTRA_CHUNKS, Prefs.chunks(ctx))
        putExtra(DownloadService.EXTRA_NAME, item.name)
        putExtra(DownloadService.EXTRA_KIND, item.kind.name)
        putExtra(DownloadService.EXTRA_SIZE, size)
    }
    ctx.startForegroundService(intent)
}

/** 仅鉴权类失败提示重新登录；直链过期（已由 Python 自愈重取链）、限流、文件不存在不误导用户重登 */
private fun isAuthReason(reason: String): Boolean {
    if (reason.isBlank()) return false
    return listOf("Cookie", "cookie", "登录", "鉴权", "绑定", "403", "412").any { reason.contains(it) }
}

/** 打开本机「下载」目录（直达文件管理器，不弹「打开方式」chooser）。
 *  根因取证（v0.7.39）：v0.7.38 用 SAF tree uri + ACTION_VIEW 打不开——
 *  ① tree uri（tree/primary:Download）是授权用，ACTION_VIEW 打开目录只认 document uri（document/primary:Download）；
 *  ② targetSdk 35 包可见性：<queries> 白名单未含目录 intent/DocumentsUI，系统解析不到任何 Activity，三路全落空。
 *  修：改 document uri；Manifest queries 声明目录 mime + 文件管理器包；四级兜底（原生→DocumentsUI→华为文件管理→SAF 目录树）。
 *  绝不再回退 ACTION_VIEW 单文件——那正是 chooser 的根源。 */
private fun openDownloadDir(ctx: Context, mediaUri: String, fileName: String = "") {
    val authority = "com.android.externalstorage.documents"
    // document uri（非 tree uri）：ACTION_VIEW 打开目录只认 document uri
    val dirUri = android.provider.DocumentsContract.buildDocumentUri(authority, "primary:Download")
    val fileUri = if (fileName.isNotBlank())
        android.provider.DocumentsContract.buildDocumentUri(authority, "primary:Download/$fileName") else null

    fun launch(intent: Intent): Boolean = try {
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_GRANT_READ_URI_PERMISSION)
        ctx.startActivity(intent); true
    } catch (e: Exception) { false }

    fun viewDir(pkg: String? = null): Boolean {
        val i = Intent(Intent.ACTION_VIEW).apply {
            setDataAndType(dirUri, "vnd.android.document/directory")
            if (fileUri != null) putExtra(android.provider.DocumentsContract.EXTRA_INITIAL_URI, fileUri)
            if (pkg != null) setPackage(pkg)
        }
        return launch(i)
    }

    var ok = viewDir()
    // 兜底1：显式 DocumentsUI（AOSP/原生 Files）
    if (!ok) ok = viewDir("com.android.documentsui")
    // 兜底2：显式华为/荣耀文件管理（真机 EMUI 常见）
    if (!ok) ok = viewDir("com.huawei.hidisk")
    // 兜底3：SAF 标准目录树（系统组件必可用，直达 Download 根目录）
    if (!ok) ok = launch(Intent(Intent.ACTION_OPEN_DOCUMENT_TREE).apply {
        putExtra(android.provider.DocumentsContract.EXTRA_INITIAL_URI, dirUri)
    })
    if (!ok) Toast.makeText(ctx, "打不开下载目录，请到本机文件管理器看「下载」文件夹", Toast.LENGTH_SHORT).show()
    // 关键：不再回退 ACTION_VIEW 单文件（那正是弹「打开方式」chooser 的元凶）
}

/** 打开方式弹层：打开 / 分享 / 详情（极简命名，分享为并列新增，不动原打开能力）。 */
@Composable
private fun OpenWithSheet(
    item: HistoryItem,
    onClose: () -> Unit,
    onOpenApp: () -> Unit,
    onShare: () -> Unit,
    onDetail: () -> Unit,
) {
    Dialog(onDismissRequest = onClose, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        Surface(
            Modifier.fillMaxWidth().padding(horizontal = 24.dp)
                .clip(RoundedCornerShape(24.dp))
                .background(CRYSTAL_GLASS)
                .border(1.dp, Color.White, RoundedCornerShape(24.dp)),
            color = Color.Transparent, shape = RoundedCornerShape(24.dp), shadowElevation = 16.dp
        ) {
            Column(Modifier.padding(20.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
                Text("打开方式", style = MaterialTheme.typography.titleMedium,
                    color = CRYSTAL_PRIMARY, modifier = Modifier.align(Alignment.CenterHorizontally))
                Text(item.name, style = MaterialTheme.typography.bodySmall, color = Color.Gray,
                    maxLines = 1, overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.align(Alignment.CenterHorizontally))
                // 大图标玻璃卡片：渐变底 + 白描边，视觉统一、点击区更大
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OpenWithCard("📱", "打开", Modifier.weight(1f), onOpenApp)
                    OpenWithCard("📤", "分享", Modifier.weight(1f), onShare)
                    OpenWithCard("ℹ️", "详情", Modifier.weight(1f), onDetail)
                }
                TextButton(onClick = onClose, Modifier.align(Alignment.CenterHorizontally)) {
                    Text("取消", color = Color.Gray)
                }
            }
        }
    }
}

@Composable
private fun OpenWithCard(emoji: String, title: String, modifier: Modifier, onClick: () -> Unit) {
    Box(
        modifier.clip(RoundedCornerShape(18.dp))
            .background(Brush.verticalGradient(listOf(CRYSTAL_BG_TOP, CRYSTAL_BG_BOTTOM)))
            .border(1.dp, Color.White, RoundedCornerShape(18.dp))
            .clickable(onClick = onClick)
            .padding(vertical = 18.dp, horizontal = 8.dp),
        contentAlignment = Alignment.Center
    ) {
        Column(horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(emoji, fontSize = 28.sp)
            Text(title, fontSize = 13.sp, fontWeight = FontWeight.Medium, color = CRYSTAL_PRIMARY)
        }
    }
}

/**
 * 分享已下载文件到系统面板（微信/QQ/微博/钉钉等）。
 * 与「系统应用」打开并列新增、不替换——现有打开能力不丢失。
 * API29+：mediaUri 是 MediaStore content://，直接 ACTION_SEND 授权即可；
 * 低版本：mediaUri 是绝对路径，经 FileProvider 转 content://（file:// 对三方 app 会 FileUriExposedException）。
 */
private fun shareDownloadedFile(ctx: Context, item: HistoryItem) {
    val uri = runCatching {
        val raw = item.mediaUri
        when {
            raw.startsWith("content://") -> Uri.parse(raw)
            raw.isNotBlank() -> {
                val f = File(raw)
                if (f.exists()) androidx.core.content.FileProvider.getUriForFile(
                    ctx, "${ctx.packageName}.fileprovider", f) else null
            }
            else -> null
        }
    }.getOrNull()
    if (uri == null) {
        Toast.makeText(ctx, "文件已不在下载目录，无法分享", Toast.LENGTH_SHORT).show()
        return
    }
    try {
        val send = Intent(Intent.ACTION_SEND).apply {
            type = item.mime.ifBlank { "*/*" }
            putExtra(Intent.EXTRA_STREAM, uri)
            putExtra(Intent.EXTRA_SUBJECT, item.name)
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        }
        ctx.startActivity(Intent.createChooser(send, "分享到"))
    } catch (e: Exception) {
        Toast.makeText(ctx, "分享失败：${e.message}", Toast.LENGTH_SHORT).show()
    }
}

@Composable
private fun DownloadDetail(item: HistoryItem, onClose: () -> Unit, onChanged: () -> Unit,
                           onRelogin: (HistoryItem) -> Unit) {
    var prog by remember { mutableStateOf<HistoryItem>(item) }
    var current by remember { mutableStateOf(parseDlState(File(item.statePath).let { if (it.exists()) it else File("") })) }
    var poll by remember { mutableStateOf<Job?>(null) }
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()

    fun startPoll() {
        poll?.cancel()
        poll = scope.launch(Dispatchers.IO) {
            while (isActive) {
                current = if (item.statePath.isNotBlank()) parseDlState(File(item.statePath)) else null
                delay(500)
            }
        }
    }
    DisposableEffect(Unit) { onDispose { poll?.cancel() } }
    LaunchedEffect(Unit) { startPoll() }

    val p = current
    val done = prog.mediaUri.isNotBlank()
    AlertDialog(
        onDismissRequest = onClose,
        title = { Text(prog.name, maxLines = 2, overflow = TextOverflow.Ellipsis) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                // 大小：历史有 size 用 size，否则从已完成文件实际长度读，不再显示 0B。
                val sizeShow = if (prog.size > 0) prog.size
                    else if (prog.mediaUri.isNotBlank() && prog.localPath.isNotBlank())
                        runCatching { java.io.File(prog.localPath).length() }.getOrDefault(0L) else 0L
                Text("格式：${prog.mime.ifBlank { prog.kind.name }}  ·  大小：${fmtSize(sizeShow)}",
                    style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                val pathText = if (prog.savedPath.isNotBlank()) "存储路径：${prog.savedPath}"
                    else if (prog.mediaUri.isNotBlank()) "存储路径：本机「下载」目录（该记录未保存精确路径）" else ""
                if (pathText.isNotBlank())
                    Text(pathText, style = MaterialTheme.typography.bodySmall, color = Color.Gray,
                        modifier = Modifier.pointerInput(Unit) {
                            detectTapGestures(onLongPress = {
                                val copy = prog.savedPath.ifBlank { prog.mediaUri }
                                if (copy.isNotBlank()) {
                                    val cm = ctx.getSystemService(Context.CLIPBOARD_SERVICE) as? android.content.ClipboardManager
                                    cm?.setPrimaryClip(android.content.ClipData.newPlainText("下载路径", copy))
                                    Toast.makeText(ctx, "路径已复制", Toast.LENGTH_SHORT).show()
                                }
                            })
                        })
                if (done) {
                    Text("已下载完成，保存在本机「下载」目录。", color = OK,
                        style = MaterialTheme.typography.bodySmall)
                } else if (p != null && p.total > 0) {
                    LinearProgressIndicator(progress = { p.pct / 100f }, modifier = Modifier.fillMaxWidth())
                    val tag = when (p.status) { "PAUSE" -> "（已暂停）"; "ERR" -> "（失败）"; else -> "" }
                    Text("${p.pct}%$tag · ${fmtSize(p.done)}/${fmtSize(p.total)}",
                        style = MaterialTheme.typography.bodySmall)
                    if (p.diag.isNotBlank())
                        Text(p.diag, style = MaterialTheme.typography.bodySmall, color = WARN)
                } else {
                    // 无进度/失败态：优先显示历史记录里的真实状态（下载中/失败原因），
                    // 不再一律显示"等待开始…"让人误以为没开始。
                    val r = prog.reason
                    val txt = when {
                        r.isNotBlank() -> r
                        p?.status == "ERR" -> "失败：state 标记 ERR"
                        else -> "等待开始…"
                    }
                    Text(txt, style = MaterialTheme.typography.bodySmall,
                        color = if (txt.contains("失败")) BAD else Color.Gray)
                }
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    if (!done && p?.status != "DONE") {
                        val failed = p?.status == "ERR" || prog.reason.contains("失败")
                        val paused = p?.status == "PAUSE"
                        if (failed) {
                            // 失败态：重新取链（START 每次重新解析直链，配合 Python 自愈）；
                            // 仅鉴权类失败才显示【重新登录】，其余失败重登也没用，不误导用户。
                            TextButton(onClick = {
                                launchDownload(ctx, item, DownloadService.ACTION_START, p?.total ?: 0L)
                                onChanged()
                                onClose()
                            }) { Text("重新取链") }
                            if (isAuthReason(prog.reason)) {
                                TextButton(onClick = { onRelogin(item); onClose() }) {
                                    Text("重新登录", color = WARN)
                                }
                            }
                        } else {
                            // 暂停→继续(RESUME)；进行中→暂停(PAUSE)
                            val action = if (paused) DownloadService.ACTION_RESUME else DownloadService.ACTION_PAUSE
                            val btn = if (paused) "继续下载" else "暂停"
                            TextButton(onClick = {
                                launchDownload(ctx, item, action, p?.total ?: 0L)
                                onChanged()
                                onClose()
                            }) { Text(btn) }
                        }
                    }
                    if (done && prog.mediaUri.isNotBlank()) {
                        // 真跳「下载」目录并高亮定位该文件，不再发 ACTION_VIEW */*（那和「系统应用」同指令）
                        TextButton(onClick = { openDownloadDir(ctx, prog.mediaUri, prog.name) }) {
                            Text("📁 打开所在文件夹", color = CRYSTAL_PRIMARY)
                        }
                    }
                }
            }
        },
        confirmButton = { TextButton(onClick = onClose) { Text("关闭") } },
    )
}

// ── 工坊：真跑四步（解析 / 测活 / 引流 / 转存），到转存为止；预览下载在网盘页 ──
private data class StepResult(val label: String, val state: String, val detail: String, val detailFull: String = "")

/**
 * 四步净化的唯一真源（v0.1.2）：工坊页与「资源」提交卡共用同一内核，避免两套逻辑漂移。
 * on = [解析, 测活, 引流, 转存] 每步独立开关；关闭的步骤不执行、记「跳过」。
 * 三态诚实（B-02）：测活 Err/Unknown 一律记 UNKNOWN，绝不折叠成 FAIL；
 * 引流命中以 ad_scanner 真源判定（scan_text 返回 hit|...）；
 * 转存/测活审计留痕 eventTag 由调用方给（工坊/资源）。
 */
// ── v0.7.92 批量检测：多链接一次验活（只验活，不转存、不扫引流）──
private data class BatchRow(
    val url: String, val platform: String, val state: String,
    val cause: String, val detail: String, val conf: Double, val index: Int,
    // v0.7.94：认得出是哪条分享——名称/文件数/总大小/分享者（取不到就空，不编造）
    val name: String = "", val files: Int = 0, val size: Long = 0, val owner: String = "",
)
private data class BatchOutcome(val rows: List<BatchRow>, val alive: Int, val dead: Int, val unknown: Int)

/** v0.7.95 净化→转存闭环：清单条目。verdict = keep/doubt/exclude；checked 是用户勾选态。
 * v0.7.102：isDir 目录条目（path 以 / 结尾，树形展示+整夹转存）；pendingClean 用户标记「待净化」。 */
private data class CleanItem(
    val path: String, val size: Long, val fid: String,
    val verdict: String, val reason: String, val checked: Boolean,
    val isDir: Boolean = false, val pendingClean: Boolean = false,
    // v0.7.104 P1 台账来源链接：门禁只锁同链接的转存，其它链接的待处置项不再误锁（旧数据无 link=“”）
    val link: String = "",
)

/** 用 Python 侧唯一正则抠链接（与单条 normalize_url 同源），不在 Kotlin 另造一套口径。 */
private suspend fun extractLinks(rawText: String): List<String> = withContext(Dispatchers.IO) {
    val text = when (val ex = PythonBridge.call("probe_alive", "extract_urls", rawText)) {
        is OpResult.Ok -> ex.data
        is OpResult.Err -> ""
        is OpResult.Unknown -> ""
    }
    val arr = runCatching {
        JSONObject(text.takeIf { it.startsWith("{") } ?: "{}").optJSONArray("urls")
    }.getOrNull() ?: return@withContext emptyList()
    val out = ArrayList<String>()
    for (i in 0 until arr.length()) {
        val u = arr.optString(i, "")
        if (u.isNotBlank()) out.add(u)
    }
    out
}

/**
 * 批量真源：每批 3 条串行提交（Python 侧线程池并发），既拿得到 N/M 进度，又不把对方限流打满。
 * 单条失败不打断整批；结果按输入顺序返回。
 */
private suspend fun judgeBatch(
    urls: List<String>,
    onProgress: (Int, Int) -> Unit,
): BatchOutcome = withContext(Dispatchers.IO) {
    val rows = ArrayList<BatchRow>()
    onProgress(0, urls.size)
    urls.chunked(3).forEach { grp ->
        val r = PythonBridge.call("probe_alive", "batch_judge", JSONArray(grp).toString(), "3")
        val body = when (r) {
            is OpResult.Ok -> r.data
            is OpResult.Err -> ""
            is OpResult.Unknown -> ""
        }
        runCatching {
            val rs = JSONObject(body.takeIf { it.startsWith("{") } ?: "{}").optJSONArray("rows")
            if (rs != null) for (i in 0 until rs.length()) {
                val j = rs.optJSONObject(i) ?: continue
                val c = j.optDouble("conf", 0.3)
                rows.add(BatchRow(
                    url = j.optString("url", ""),
                    platform = j.optString("platform", ""),
                    state = j.optString("state", "unknown"),
                    cause = j.optString("cause", ""),
                    detail = j.optString("detail", ""),
                    conf = if (c.isNaN()) 0.3 else c,
                    index = rows.size + 1,
                    name = j.optString("name", ""),
                    files = j.optInt("files", 0),
                    size = j.optLong("size", 0L),
                    owner = j.optString("owner", ""),
                ))
            }
        }
        onProgress(minOf(rows.size, urls.size), urls.size)
        delay(250)   // 批间小憩：批量最容易触发限流，宁可慢一点
    }
    val alive = rows.count { it.state == "alive" }
    val dead = rows.count { it.state == "dead" }
    BatchOutcome(rows.toList(), alive, dead, rows.size - alive - dead)
}

/** v0.7.96 暂存批次：只按 batchId + stageFid 撤销，不按名字猜删。 */
private data class CleanTransfer(
    val ok: Boolean, val batchId: String, val stageFid: String, val stageName: String,
    val fileCount: Int, val totalSize: Long, val renamed: Int, val error: String,
)

private fun parseCleanTransfer(raw: String): CleanTransfer? {
    val o = runCatching { JSONObject(raw.takeIf { it.startsWith("{") } ?: "{}") }.getOrNull() ?: return null
    if (!o.has("batchId") && !o.has("ok")) return null
    return CleanTransfer(
        ok = o.optBoolean("ok"), batchId = o.optString("batchId"),
        stageFid = o.optString("stageFid"), stageName = o.optString("stageName"),
        fileCount = o.optInt("fileCount"), totalSize = o.optLong("totalSize"),
        renamed = o.optInt("renamed"), error = o.optString("error"),
    )
}

private data class PurifyOutcome(
    val share: ShareInfo?,
    val alive: TriState,
    val aliveKnown: Boolean,
    val adHit: Boolean,
    val adDetail: String,
    val steps: List<StepResult>,
    val fileReport: String,
    val logReport: String,
    val transfer: CleanTransfer? = null,
)

private suspend fun runPurify(
    link: String,
    ctx: Context,
    deviceId: String,
    labels: List<String>,
    on: List<Boolean>,
    eventTag: String,
    needFileList: Boolean = true,
): PurifyOutcome = withContext(Dispatchers.IO) {
    val adapter = adapterForLink(link.trim())
    val step = mutableListOf<StepResult>()
    fun add(i: Int, state: String, detail: String, full: String = "") { step.add(StepResult(labels[i], state, detail, full)) }
    var share: ShareInfo? = null
    var alive = TriState.UNKNOWN
    var aliveKnown = false
    var adHit = false
    var adDetail = ""
    var transfer: CleanTransfer? = null

    if (on.getOrNull(0) == true) {
        val parsed = adapter.parseShare(link.trim())
        share = if (parsed is OpResult.Ok) parsed.data else null
        add(0, if (parsed is OpResult.Ok) "完成" else "失败", when (parsed) {
            is OpResult.Ok -> "${parsed.data.platform}/${parsed.data.shareId}"
            is OpResult.Err -> parsed.reason; is OpResult.Unknown -> parsed.reason
        })
    } else add(0, "跳过", "开关已关闭")

    if (on.getOrNull(1) == true) {
        val r = adapter.probeAlive(link.trim())
        if (r is OpResult.Ok) { alive = r.data; aliveKnown = true }
        // 判据全量接线（v0.7.77）：judge_full 出死因/provider/置信度/真出流，进 full 供 UI 人话展示；
        // v0.7.89：改用 judge_deep —— 夸克/UC 分享页再走一次游客真取链，验「真能下载」；
        // 分享页是 HTML 壳，HTTP 200 只能证明页面能开，证明不了能下载（23018/31001 真机实证）。
        val judgeFull = when (val jf = PythonBridge.call("probe_alive", "judge_deep", link.trim())) {
            is OpResult.Ok -> jf.data
            is OpResult.Err -> jf.reason
            is OpResult.Unknown -> jf.reason
        }
        // 三态以 deep 结果为准：能真取链=alive；需登录/超限=unknown；无文件=dead。
        val deepState = runCatching {
            JSONObject(judgeFull.takeIf { it.startsWith("{") } ?: "{}").optString("state")
        }.getOrDefault("")
        if (deepState == "alive") { alive = TriState.PASS; aliveKnown = true }
        else if (deepState == "dead") { alive = TriState.FAIL; aliveKnown = true }
        else if (deepState == "unknown") { alive = TriState.UNKNOWN; aliveKnown = true }
        add(1, if (r is OpResult.Ok) "完成" else "无法判定", alive.name, judgeFull)
        MonitorReporter(ctx).reportSync(link.trim(), alive, deviceId)
        ActivityLog.audit(ctx, deviceId, eventTag, alive.name)
    } else add(1, "跳过", "开关已关闭")

    if (on.getOrNull(2) == true) {
        val target = share?.displayName?.takeIf { it.isNotBlank() } ?: link.trim()
        val scan = PythonBridge.call("ad_scanner", "scan_text", target)
        adDetail = when (scan) {
            is OpResult.Ok -> scan.data; is OpResult.Err -> scan.reason; is OpResult.Unknown -> scan.reason
        }
        adHit = adDetail.startsWith("hit", true)
        val full = when (val rep = PythonBridge.call("ad_scanner", "scan_detail", target)) {
            is OpResult.Ok -> rep.data; is OpResult.Err -> rep.reason; is OpResult.Unknown -> rep.reason
        }
        add(2, "完成", adDetail, full)
    } else add(2, "跳过", "开关已关闭")

    // v0.7.91 登录步骤（全网盘）：只查登录态，不弹窗、不阻塞流程。
    // 已登录=完成（测活能验真下载）；未登录=标注，面板内联贴 cookie 后复验。复用 CredentialStore，不新造凭证通道。
    val idxLogin = labels.indexOf("登录")
    if (idxLogin >= 0) {
        if (on.getOrNull(idxLogin) == true) {
            val plat = platformOfLink(link)
            val pname = CredentialStore.PLATFORMS.firstOrNull { it.first == plat }?.second ?: plat
            val bound = if (plat.isBlank()) false
                        else runCatching { CredentialStore.has(plat) }.getOrDefault(false)
            when {
                plat.isBlank() -> add(idxLogin, "跳过", "该平台无需登录")
                bound -> add(idxLogin, "完成", "$pname 已登录（可验真下载）")
                else -> add(idxLogin, "未登录", "$pname 未登录 · 贴 cookie 可验真下载")
            }
        } else add(idxLogin, "跳过", "开关已关闭")
    }

    // 清单是独立只读步骤；实际文件列表由工坊「读取文件清单」加载后回填状态。
    val idxList = labels.indexOf("清单")
    if (idxList >= 0) {
        if (on.getOrNull(idxList) == true) add(idxList, "待读取", "开启后读取分享文件清单")
        else add(idxList, "跳过", "开关已关闭")
    }

    // 转存索引按 label 定位：兼容新旧步骤列表，不硬编码下标。
    val idxTransfer = labels.indexOf("转存").let { if (it < 0) labels.indexOf("自动转存") else it }
    // v0.7.95 净化→转存闭环：转存前先列清单判定，按「净化后 ∩ 白名单」提交，不再整包搬
    var cleanLine = ""
    var keptN = 0
    var skippedN = 0
    var judgedOk = false
    if (on.getOrNull(idxTransfer) == true) {
        var fidsCsv = ""
        if (share != null) {
            val lsOut = PythonBridge.call("pan_shim", "cmd_pan_share_ls",
                share.url, share.code ?: "", adapter.id)
            if (lsOut is OpResult.Ok) {
                val o = runCatching { JSONObject(lsOut.data) }.getOrNull()
                if (o?.optBoolean("ok") == true) {
                    judgedOk = true
                    val arr = o.optJSONArray("items")
                    val keep = ArrayList<String>()
                    var doubt = 0
                    for (i in 0 until (arr?.length() ?: 0)) {
                        val rowObj = arr!!.getJSONObject(i)
                        val fid = rowObj.optString("fid", "")
                        when (rowObj.optString("verdict", "keep")) {
                            "exclude" -> skippedN++
                            "doubt" -> { doubt++; if (fid.isNotBlank()) keep.add(fid) }
                            else -> if (fid.isNotBlank()) keep.add(fid)
                        }
                    }
                    keptN = keep.size
                    fidsCsv = keep.joinToString(",")
                    cleanLine = "清单 ${keep.size + skippedN} 个：转存 $keptN" +
                        (if (skippedN > 0) "、跳过 $skippedN 个引流/垃圾" else "") +
                        (if (doubt > 0) "（其中 $doubt 个存疑保留）" else "")
                }
            }
        }
        if (!judgedOk && share != null) {
            // 列不了清单的平台（百度/迅雷/未接入）如实说明是整包转，不冒充「已净化」
            cleanLine = "该平台列不了文件清单，整包转存（未做文件级剔除）"
        }
        val saved: OpResult<String> = when {
            share == null -> OpResult.Err("解析未开启或失败，无法转存", true)
            judgedOk && fidsCsv.isBlank() ->
                OpResult.Err("清单里没有可转存的文件（已拦截 $skippedN 个引流/垃圾）", false)
            adapter.id == "quark" || adapter.id == "uc" -> {
                // v0.7.96：独立暂存→回读校验→改名→保存原名映射；失败也带批次号供精确撤销
                val r = PythonBridge.call("transfer_clean", "transfer_clean",
                    share.url, share.code ?: "", adapter.id, fidsCsv)
                val body = (r as? OpResult.Ok)?.data ?: ""
                transfer = parseCleanTransfer(body)
                val t = transfer
                when {
                    r is OpResult.Err -> r
                    r is OpResult.Unknown -> OpResult.Unknown(r.reason)
                    t == null -> OpResult.Err("暂存执行器未返回有效结果", false)
                    t.ok -> OpResult.Ok("已入暂存「${t.stageName}」：${t.fileCount} 个文件" +
                        (if (t.renamed > 0) "、改名 ${t.renamed} 项" else "") + "，可撤销")
                    else -> OpResult.Err(t.error.ifBlank { "暂存执行失败" } +
                        (if (t.batchId.isNotBlank()) "（批次 ${t.batchId}，可撤销）" else ""), false)
                }
            }
            else -> when (val r = PythonBridge.call("pan_shim", "cmd_pan_save_sel",
                        share.url, share.code ?: "", "0", adapter.id, fidsCsv)) {
                is OpResult.Ok -> {
                    val t = r.data
                    if (t.startsWith("ok|")) OpResult.Ok(cleanLine.ifBlank { t.removePrefix("ok|").take(80) })
                    else OpResult.Err(
                        t.removePrefix("ERR|").removePrefix("WEB|").removePrefix("GUIDE|"), false)
                }
                is OpResult.Err -> r
                is OpResult.Unknown -> OpResult.Unknown(r.reason)
            }
        }
        val st = when (saved) {
            is OpResult.Ok -> "完成"
            is OpResult.Unknown -> "无法判定"
            else -> "失败"
        }
        add(idxTransfer, st, when (saved) {
            is OpResult.Ok -> listOf(cleanLine, saved.data).filter { it.isNotBlank() }
                .joinToString(" · ").take(120)
            is OpResult.Err -> saved.reason
            is OpResult.Unknown -> saved.reason
        })
        withContext(Dispatchers.IO) {
            ActivityLog.attempt(ctx, deviceId, ActivityLog.Act.TRANSFER, (share?.displayName ?: link).take(80), saved,
                detail = if (saved is OpResult.Ok) saved.data.take(80) else "")
        }
    } else add(idxTransfer, "跳过", "开关已关闭")

    val fileRep = if (!needFileList) "" else buildString {
        if (judgedOk) {
            // 已走净化清单：不再列网盘根目录（会把用户原有文件混成「处理结果」）
            append("【本次转存】\n")
            append(cleanLine).append("\n")
            append("（按文件名判据只转上述文件；跳过项未转存，不进你的网盘）\n")
        } else {
        append("【处理好的文件 · 转存目录】\n")
        when (val listed = adapter.list("0")) {
            is OpResult.Ok -> {
                val fs = listed.data
                if (fs.isEmpty()) append("（转存目录为空）\n")
                else fs.forEachIndexed { idx, f ->
                    append("${idx + 1}. ${f.name}\n   ${f.kind} · ${fmtSize(f.size)} · ${f.path}\n")
                }
            }
            is OpResult.Err -> append("（拉取转存目录失败：${listed.reason}）\n")
            is OpResult.Unknown -> append("（无法判定：${listed.reason}）\n")
        }
        }
        append("\n【各步状态】\n")
        step.forEachIndexed { idx, sr ->
            append("${idx + 1}. ${sr.label}：${sr.state}")
            if (sr.detail.isNotBlank()) append(" · ${sr.detail}")
            append("\n")
        }
    }
    val logRep = step.firstOrNull { it.label == "引流净化" }?.detailFull?.takeIf { it.isNotBlank() }
        ?: "（未执行引流净化，无处理日志）"
    val finalFileReport = if (transfer != null) {
        "【本次暂存批次】\n${transfer.stageName}\n批次号：${transfer.batchId}\n" +
            "状态：${if (transfer.ok) "已完成校验" else "未完成：${transfer.error}"}\n" +
            "原名→新名映射已保存在本机；撤销只删除本批次目录。\n\n" + fileRep
    } else fileRep
    PurifyOutcome(share, alive, aliveKnown, adHit, adDetail, step, finalFileReport, logRep, transfer)
}

/**
 * 云盘净化结果区（人话版 · v0.7.77）：结论置顶 + 每步人话 + 技术码折叠 + 异常处置按钮。
 * 技术码取自 judge_full 的 detailFull（JSON），解析失败保留原文折叠，不伪造结论。
 */
/**
 * v0.7.90 净化流程「登录」步骤（全网盘）：贴 cookie → 存本机（cred_store 600 权限、不上报）
 * → 自动重跑测活，让「需登录/超限」变成能验真下载。复用 CredentialStore，不新造凭证通道。
 * 平台从链接自动识别，用户不用选。
 */
private fun platformOfLink(link: String): String {
    val l = link.lowercase()
    return when {
        "pan.quark.cn" in l -> "quark"
        "drive.uc.cn" in l -> "uc"
        "pan.baidu.com" in l -> "baidu"
        "pan.xunlei.com" in l -> "xunlei"
        "aliyundrive.com" in l || "alipan.com" in l -> "ali"
        "115.com" in l -> "115"
        "123pan.com" in l || "123684.com" in l || "123912.com" in l -> "123"
        "cloud.189.cn" in l -> "tianyi"
        "caiyun.139.com" in l -> "139"
        "lanzou" in l -> "lanzou"
        "guangyapan.com" in l -> "guangya"
        else -> ""
    }
}

/** v0.7.97 竖排步骤卡：标题、说明、状态与唯一开关同卡，正文按需展开。 */
@Composable
private fun PurifyStepCard(index: Int, name: String, desc: String, on: Boolean, enabled: Boolean,
                           status: String?, detail: String?, detailFull: String? = null,
                           onToggle: () -> Unit, content: @Composable () -> Unit = {}) {
    // v0.7.101 点卡片头部展开/收起详情：用户反馈"点不开看不到每步具体做了啥"。
    // 展开区：状态与摘要分行 + detailFull 全文（测活技术码 JSON / 净化报告，折叠不伪造）。
    var exp by remember { mutableStateOf(false) }
    PanelCard(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(12.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(9.dp),
                modifier = Modifier.fillMaxWidth().clickable(enabled = enabled) { exp = !exp }) {
                Text("${index + 1}", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = CRYSTAL_PRIMARY,
                    modifier = Modifier.background(if (on) CRYSTAL_PRIMARY.copy(alpha = 0.12f) else Color(0xFFEEEAE2), RoundedCornerShape(8.dp)).padding(horizontal = 7.dp, vertical = 4.dp))
                Column(Modifier.weight(1f)) {
                    Text(name, style = MaterialTheme.typography.titleSmall, color = if (on) CRYSTAL_PRIMARY else Color.Gray)
                    Text(desc, fontSize = 10.5.sp, color = Color.Gray)
                }
                Text(if (exp) "▾" else "▸", fontSize = 12.sp, color = Color(0xFF9A9488))
                Switch(checked = on, onCheckedChange = { onToggle() }, enabled = enabled)
            }
            if (on) {
                if (status.isNullOrBlank() && detail.isNullOrBlank()) {
                    Text("已开启 · 待执行（点上方按钮跑流程）", fontSize = 11.sp,
                        color = Color(0xFF9A9488), modifier = Modifier.padding(top = 7.dp))
                } else if (!status.isNullOrBlank() || !detail.isNullOrBlank()) {
                    Text(buildString { if (!status.isNullOrBlank()) append(status); if (!detail.isNullOrBlank()) { if (isNotEmpty()) append(" · "); append(detail) } },
                        fontSize = 11.sp, color = if (status == "无法判定" || status == "失败") BAD else Color(0xFF6B6552),
                        modifier = Modifier.padding(top = 7.dp))
                }
                if (exp && (!detailFull.isNullOrBlank() || !detail.isNullOrBlank())) {
                    Column(Modifier.fillMaxWidth().padding(top = 6.dp)
                        .background(Color(0xFFF7F5F0), RoundedCornerShape(8.dp)).padding(8.dp)) {
                        Text("详情", fontSize = 10.sp, fontWeight = FontWeight.Bold, color = CRYSTAL_PRIMARY)
                        if (!detail.isNullOrBlank()) Text(detail, fontSize = 10.5.sp, color = Color(0xFF6B6552),
                            modifier = Modifier.padding(top = 3.dp))
                        if (!detailFull.isNullOrBlank()) Text(detailFull, fontSize = 9.5.sp,
                            color = Color(0xFF8A8578), lineHeight = 14.sp,
                            modifier = Modifier.padding(top = 4.dp))
                    }
                }
                content()
            }
        }
    }
}

/** v0.7.91 单步胶囊：保留给旧调用，新工坊已改为竖排 PurifyStepCard。 */
@Composable
private fun RowScope.StepChip(text: String, on: Boolean, enabled: Boolean, onClick: () -> Unit) {
    val bg = if (on) CRYSTAL_PRIMARY.copy(alpha = 0.14f) else Color(0xFFEFEDE6)
    val fg = if (on) CRYSTAL_PRIMARY else Color(0xFF9A9488)
    Row(
        Modifier.weight(1f).clip(RoundedCornerShape(999.dp)).background(bg)
            .clickable(enabled = enabled, onClick = onClick).padding(vertical = 7.dp),
        horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically
    ) {
        Text(if (on) "●" else "○", fontSize = 9.sp, color = fg)
        Spacer(Modifier.width(3.dp))
        Text(text, fontSize = 11.5.sp, color = fg,
            fontWeight = if (on) FontWeight.Bold else FontWeight.Normal)
    }
}

/**
 * v0.7.95 文件清单对话框：三档判定 + 勾选转存。
 * 诚实边界写在顶部：只看文件名与大小，docx 正文 / 图片二维码看不到，标黄保留不自动删。
 */
@Composable
private fun PurifyCleanDialog(
    title: String,
    items: List<CleanItem>,
    busy: Boolean,
    onToggle: (Int) -> Unit,
    onCancel: () -> Unit,
    onConfirm: (List<String>) -> Unit,
) {
    val green = Color(0xFF2E7D6B)
    val amber = Color(0xFFB26A00)
    val bad = Color(0xFFC62828)
    val picked = items.filter { it.checked && it.fid.isNotBlank() }
    val exN = items.count { it.verdict == "exclude" }
    AlertDialog(
        onDismissRequest = { if (!busy) onCancel() },
        title = {
            Column {
                Text(if (title.isNotBlank()) title else "文件清单",
                    fontSize = 14.sp, fontWeight = FontWeight.Bold,
                    maxLines = 2, overflow = TextOverflow.Ellipsis)
                Text("共 ${items.size} 个：可转 ${items.size - exN} · 默认剔除 $exN",
                    fontSize = 10.5.sp, color = Color(0xFF6B6552))
            }
        },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text("按文件名判定：命中引流词 / 导航文件 / 0 字节的默认不勾。docx 正文与图片二维码看不到，标黄保留、不自动删。",
                    fontSize = 10.sp, color = Color(0xFF6B6552))
                if (items.isEmpty()) {
                    Text("（没有可列的文件）", fontSize = 12.sp)
                } else {
                    // v0.7.103 同型 ANR 根治：本弹窗也是全铺列表，大清单（千项）measure 卡主线程——改 LazyColumn
                    LazyColumn(Modifier.fillMaxWidth().heightIn(max = 360.dp),
                        verticalArrangement = Arrangement.spacedBy(2.dp)) {
                        items(items.size, key = { i -> items[i].path + "#" + i }) { idx ->
                            val ci = items[idx]
                            val tone = when (ci.verdict) {
                                "exclude" -> bad
                                "doubt" -> amber
                                else -> Color(0xFF2B2B2B)
                            }
                            Row(Modifier.fillMaxWidth().clickable(enabled = !busy) { onToggle(idx) }
                                .padding(vertical = 2.dp), verticalAlignment = Alignment.CenterVertically) {
                                Checkbox(checked = ci.checked, onCheckedChange = { onToggle(idx) }, enabled = !busy)
                                Column(Modifier.weight(1f)) {
                                    Text(ci.path, fontSize = 11.5.sp, color = tone,
                                        maxLines = 2, overflow = TextOverflow.Ellipsis)
                                    if (ci.reason.isNotBlank())
                                        Text(ci.reason, fontSize = 9.5.sp, color = Color(0xFF6B6552))
                                }
                                Text(fmtSize(ci.size), fontSize = 9.5.sp, color = Color(0xFF6B6552))
                            }
                        }
                    }
                }
            }
        },
        confirmButton = {
            TextButton(enabled = !busy && picked.isNotEmpty(), onClick = { onConfirm(picked.map { it.fid }) }) {
                Text(if (busy) "转存中..." else "转存选中的 ${picked.size} 个",
                    color = if (picked.isEmpty()) Color(0xFF9E9E9E) else green)
            }
        },
        dismissButton = {
            TextButton(enabled = !busy, onClick = onCancel) { Text("取消") }
        },
    )
}

/** v0.7.96 暂存结果卡：显示批次与校验结果，撤销只认批次目录 fid。 */
@Composable
private fun CleanTransferCard(t: CleanTransfer, busy: Boolean, onUndo: () -> Unit) {
    val green = Color(0xFF2E7D6B)
    val amber = Color(0xFFB26A00)
    PanelCard(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(if (t.ok) "✓ 已转入独立暂存并校验" else "⚠ 本批未完成，可撤销残留",
                fontSize = 13.sp, fontWeight = FontWeight.Bold, color = if (t.ok) green else amber)
            Text(t.stageName.ifBlank { "暂存目录未确认" }, fontSize = 12.sp, fontWeight = FontWeight.Bold)
            Text("批次 ${t.batchId} · ${t.fileCount} 个文件 · ${fmtSize(t.totalSize)}" +
                (if (t.renamed > 0) " · 已改名 ${t.renamed} 项" else ""),
                fontSize = 10.5.sp, color = Color(0xFF6B6552))
            if (!t.ok && t.error.isNotBlank()) Text(t.error, fontSize = 10.5.sp, color = amber)
            Text("文件在网盘「${t.stageName}」暂存目录；原名→新名映射保存在本机。确认无误后可自行移动整理。",
                fontSize = 10.5.sp, color = Color(0xFF6B6552))
            if (t.stageFid.isNotBlank()) {
                TextButton(onClick = onUndo, enabled = !busy,
                    contentPadding = PaddingValues(horizontal = 8.dp, vertical = 0.dp)) {
                    Text(if (busy) "撤销中..." else "撤销本批（只删此暂存目录）", fontSize = 11.sp, color = BAD)
                }
            }
        }
    }
}

@Composable
// v0.7.104：onLoggedIn 挪到最后一个参数——Kotlin 尾随 lambda 只能绑最后形参，
// 原 platOverride 收尾导致所有尾 lambda 调用点（三处）绑定错位编译崩
private fun PurifyLoginCard(link: String, platOverride: String = "", onLoggedIn: () -> Unit) {
    // 与 PurifyResultBoard 同值（那是函数内局部量，此处独立定义避免作用域外引用）
    val green = Color(0xFF2E7D6B)
    val amber = Color(0xFFB26A00)
    // v0.7.104 P8：未贴链接时由外层选好平台传 platOverride，不再因空链接吞掉登录入口
    val plat = if (platOverride.isNotBlank()) platOverride else platformOfLink(link)
    if (plat.isBlank()) return
    val scope = rememberCoroutineScope()
    var bound by remember(plat) { mutableStateOf(false) }
    var ck by remember(plat) { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var msg by remember { mutableStateOf("") }
    val label = CredentialStore.PLATFORMS.firstOrNull { it.first == plat }?.second ?: plat
    LaunchedEffect(plat) {
        bound = withContext(Dispatchers.IO) { runCatching { CredentialStore.has(plat) }.getOrDefault(false) }
    }
    PanelCard(Modifier.fillMaxWidth().padding(bottom = 6.dp)) {
        Column(Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text(
                (if (bound) "🟢 登录 · $label 已登录" else "🟡 登录 · $label 未登录"),
                fontSize = 12.5.sp, fontWeight = FontWeight.Bold,
                color = if (bound) green else amber)
            Text(if (bound) "换号就在下面重贴，保存后自动复验。"
                 else "贴 cookie 后测活能验「真能下载」，不只是页面能打开；仅存本机、不上报。",
                fontSize = 10.5.sp, color = Color(0xFF6B6552))
            OutlinedTextField(value = ck, onValueChange = { ck = it },
                placeholder = { Text("粘贴 $label cookie（仅存本机，不上报）", fontSize = 11.sp) },
                visualTransformation = PasswordVisualTransformation(),
                modifier = Modifier.fillMaxWidth(), maxLines = 3)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                TextButton(enabled = ck.isNotBlank() && !busy, onClick = {
                    busy = true
                    scope.launch {
                        val r = withContext(Dispatchers.IO) { CredentialStore.save(plat, ck.trim()) }
                        busy = false
                        when (r) {
                            is OpResult.Ok -> {
                                bound = true; ck = ""
                                msg = "已保存（仅本机）。正在复验…"
                                onLoggedIn()
                            }
                            is OpResult.Err -> msg = "保存失败：" + r.reason
                            is OpResult.Unknown -> msg = "保存结果无法判定：" + r.reason
                        }
                    }
                }) { Text(if (busy) "保存中…" else "保存并复验", fontSize = 11.sp) }
                if (bound) {
                    TextButton(enabled = !busy, onClick = {
                        busy = true
                        scope.launch {
                            withContext(Dispatchers.IO) { runCatching { CredentialStore.clear(plat) } }
                            busy = false; bound = false; msg = "已清除 $label 登录态"
                        }
                    }) { Text("清除登录", fontSize = 11.sp, color = BAD) }
                }
            }
            if (msg.isNotBlank()) Text(msg, fontSize = 10.5.sp, color = CRYSTAL_PRIMARY)
        }
    }
}

/** v0.7.92 批量结果区：汇总一行 + 逐条薄行 + 一键复制。批量只验「能不能用」，不代表能转存。 */
@Composable
private fun PurifyBatchBoard(
    out: BatchOutcome?, busy: Boolean, done: Int, total: Int,
    onPurify: (String) -> Unit = {}, onSave: (BatchRow) -> Unit = {},
) {
    val green = Color(0xFF2E7D6B)
    val amber = Color(0xFFB26A00)
    val ctx = LocalContext.current
    if (out == null) {
        if (busy && total > 0) {
            PanelCard(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text("批量验活中… $done/$total（并发 3 条）", fontSize = 13.sp,
                        fontWeight = FontWeight.Bold, color = CRYSTAL_PRIMARY)
                    LinearProgressIndicator(
                        progress = { if (total > 0) done.toFloat() / total else 0f },
                        modifier = Modifier.fillMaxWidth())
                    Text("只验活、不转存；遇到限流会标🟡判不了，别据此删链接", fontSize = 10.5.sp,
                        color = Color(0xFF6B6552))
                }
            }
        }
        return
    }
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        PanelCard(Modifier.fillMaxWidth()) {
            Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text("共 ${out.rows.size} 条：🟢能用 ${out.alive} · 🔴失效 ${out.dead} · 🟡判不了 ${out.unknown}",
                    fontSize = 14.sp, fontWeight = FontWeight.Bold,
                    color = if (out.dead > 0 || out.unknown > 0) amber else green)
                // v0.7.93 把「要登录」和「链接坏了」分开说：否则用户会以为整批失效
                val needLogin = out.rows.count { it.state == "unknown" && it.cause.contains("登录") }
                if (needLogin > 0) {
                    Text("其中 $needLogin 条是「需登录才能验下载」，链接本身没死；在下方贴 cookie 可整批复验",
                        fontSize = 10.5.sp, color = CRYSTAL_PRIMARY)
                }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("只验能不能用，没转存、没扫引流", fontSize = 10.5.sp,
                        color = Color(0xFF6B6552), modifier = Modifier.weight(1f))
                    TextButton(onClick = {
                        val sb = StringBuilder(
                            "批量测活：共 ${out.rows.size} 条，能用 ${out.alive}、失效 ${out.dead}、判不了 ${out.unknown}\n")
                        out.rows.forEach { r ->
                            val mark = when (r.state) { "alive" -> "能用"; "dead" -> "失效"; else -> "判不了" }
                            sb.append("${r.index}. [$mark] ${r.url}")
                            if (r.cause.isNotBlank()) sb.append(" · ${r.cause}")
                            sb.append("\n")
                        }
                        val cm = ctx.getSystemService(Context.CLIPBOARD_SERVICE) as? ClipboardManager
                        cm?.setPrimaryClip(ClipData.newPlainText("批量测活", sb.toString()))
                        Toast.makeText(ctx, "已复制全部结果", Toast.LENGTH_SHORT).show()
                    }, contentPadding = PaddingValues(horizontal = 8.dp, vertical = 0.dp)) {
                        Text("复制", fontSize = 11.5.sp, color = CRYSTAL_PRIMARY)
                    }
                }
            }
        }
        out.rows.forEach { r ->
            val (dot, tone) = when (r.state) {
                "alive" -> "🟢" to green
                "dead" -> "🔴" to BAD
                else -> "🟡" to amber
            }
            val plat = CredentialStore.PLATFORMS.firstOrNull { it.first == r.platform }?.second
                ?: r.platform.ifBlank { "未知平台" }
            val platChar = when {
                plat.startsWith("夸") -> "夸"
                plat.startsWith("UC", true) -> "UC"
                plat.startsWith("百度") -> "百"
                plat.startsWith("迅雷") -> "迅"
                else -> plat.take(1)
            }
            // 认得出是哪条：有名字用名字，拿不到就明说拿不到，不拿分享短码冒充
            val title = r.name.ifBlank { "未取到名称（$plat）" }
            val bits = buildList {
                add(plat)
                if (r.files > 0) add("${r.files} 项")
                if (r.size > 0) add(fmtBytes(r.size))
                if (r.owner.isNotBlank()) add("by ${r.owner}")
                when (r.state) {
                    "alive" -> add("已验证可下载 · 把握 ${(r.conf * 100).toInt()}%")
                    "dead" -> add(r.cause.ifBlank { "已失效" })
                    else -> add(r.cause.ifBlank { "无法判定" })
                }
            }.joinToString(" · ")
            PanelCard(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(11.dp)) {
                    Row(verticalAlignment = Alignment.Top) {
                        Box(Modifier.size(34.dp)
                            .background(Color(0xFFEDE9FB), RoundedCornerShape(9.dp)),
                            contentAlignment = Alignment.Center) {
                            Text(platChar, fontSize = 12.sp, fontWeight = FontWeight.Bold,
                                color = CRYSTAL_PRIMARY)
                        }
                        Spacer(Modifier.width(9.dp))
                        Column(Modifier.weight(1f)) {
                            Row(verticalAlignment = Alignment.Top) {
                                Text(title, fontSize = 13.sp, fontWeight = FontWeight.Bold,
                                    color = Color(0xFF2E3A34), maxLines = 2,
                                    overflow = TextOverflow.Ellipsis,
                                    modifier = Modifier.weight(1f))
                                Spacer(Modifier.width(6.dp))
                                Text("$dot " + when (r.state) {
                                    "alive" -> "能用"; "dead" -> "失效"; else -> "判不了"
                                }, fontSize = 10.5.sp, fontWeight = FontWeight.Bold, color = tone)
                            }
                            // 完整链接（原版 takeLast(16) 只留尾号，认不出哪条）
                            Text(r.url, fontSize = 11.sp, color = Color(0xFF3E6FA8), maxLines = 2,
                                overflow = TextOverflow.Ellipsis,
                                modifier = Modifier.padding(top = 4.dp).clickable {
                                    runCatching {
                                        ctx.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(r.url)))
                                    }
                                })
                            Text(bits, fontSize = 10.5.sp, color = Color(0xFF8A8471), maxLines = 2,
                                overflow = TextOverflow.Ellipsis,
                                modifier = Modifier.padding(top = 4.dp))
                        }
                    }
                    Box(Modifier.fillMaxWidth().padding(vertical = 8.dp)
                        .height(1.dp).background(Color(0xFFEEE7CE)))
                    Row(horizontalArrangement = Arrangement.spacedBy(18.dp)) {
                        BatchAction("净化", !busy) { onPurify(r.url) }
                        BatchAction("转存", !busy) { onSave(r) }
                        BatchAction("复制", true) {
                            val cm = ctx.getSystemService(Context.CLIPBOARD_SERVICE) as? ClipboardManager
                            cm?.setPrimaryClip(ClipData.newPlainText("链接", r.url))
                            Toast.makeText(ctx, "已复制链接", Toast.LENGTH_SHORT).show()
                        }
                        BatchAction("打开", true) {
                            runCatching {
                                ctx.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(r.url)))
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun BatchAction(label: String, enabled: Boolean, onClick: () -> Unit) {
    Text(label, fontSize = 11.5.sp, fontWeight = FontWeight.SemiBold,
        color = if (enabled) CRYSTAL_PRIMARY else Color(0xFFBFB9A6),
        modifier = Modifier.clickable(enabled = enabled) { onClick() })
}

private fun fmtBytes(b: Long): String = when {
    b >= 1073741824L -> "%.1fGB".format(b / 1073741824.0)
    b >= 1048576L -> "%.0fMB".format(b / 1048576.0)
    b >= 1024L -> "%.0fKB".format(b / 1024.0)
    else -> "${b}B"
}

@Composable
private fun PurifyResultBoard(results: List<StepResult>) {
    var expandedStep by remember { mutableStateOf<Int?>(null) }
    if (results.isEmpty()) return
    // 顶部统计按「对用户有意义的态」：测活看判据三态（alive/dead/unknown），不是步骤执行态。
    // 死链时步骤是"完成"（判据成功执行），若按 r.state 统计会误报全绿——这是 v0.7.76 人话版踩过的坑。
    fun attention(r: StepResult, idx: Int): Boolean {
        if (r.state == "跳过") return false
        if (idx == 1) {
            val j = try { JSONObject(r.detailFull.takeIf { it.startsWith("{") } ?: "{}") }
                    catch (e: Exception) { JSONObject() }
            if (j.has("state")) return j.optString("state") != "alive"
        }
        return r.state == "失败" || r.state == "无法判定" || (idx == 2 && r.detail.startsWith("hit", true))
    }
    val badSteps = results.indices.filter { attention(results[it], it) }
    val ran = results.any { it.state != "跳过" && it.state != "待处理" }
    val green = Color(0xFF2E7D6B)
    val amber = Color(0xFFB26A00)
    Column {
        // 一句话结论：先说能不能用，不说状态码
        when {
            !ran -> Text("○ 还没处理", fontSize = 16.sp, fontWeight = FontWeight.Bold, color = Color.Gray)
            badSteps.isEmpty() -> {
                Text("🟢 都正常，不用管", fontSize = 16.sp, fontWeight = FontWeight.Bold, color = green)
                Text("下面的明细只是留痕，没问题", fontSize = 11.sp, color = Color(0xFF6B6552))
            }
            else -> {
                Text("🟡 ${badSteps.size} 步要注意", fontSize = 16.sp, fontWeight = FontWeight.Bold, color = amber)
                Text("往下看每步的「怎么办」，没把握就先别转存", fontSize = 11.sp, color = Color(0xFF6B6552))
            }
        }
        Spacer(Modifier.height(8.dp))
        results.forEachIndexed { idx, r ->
            val judge = try { JSONObject(r.detailFull.takeIf { it.startsWith("{") } ?: "{}") }
                            catch (e: Exception) { JSONObject() }
            val isJudge = idx == 1 && judge.has("state")
            val state = if (isJudge) judge.optString("state") else ""
            val detail = if (isJudge) judge.optString("detail") else r.detail
            val cause = if (isJudge) judge.optString("deathCause") else ""
            val conf = if (isJudge) judge.optDouble("confidence", 0.0) else 0.0
            val expanded = expandedStep == idx
            val head = when {
                r.state == "跳过" -> "⚪ ${r.label} · 没跑（开关关了）"
                isJudge && state == "alive" -> "🟢 ${r.label} · 能用"
                isJudge && state == "dead" -> "🔴 ${r.label} · 失效了"
                isJudge && state == "unknown" -> "🟡 ${r.label} · 判不了"
                r.state == "完成" -> "🟢 ${r.label} · 完成"
                r.state == "失败" -> "🔴 ${r.label} · 失败"
                r.state == "无法判定" -> "🟡 ${r.label} · 判不了"
                else -> "⚪ ${r.label} · ${r.state}"
            }
            val headColor = when {
                head.startsWith("🔴") -> BAD
                head.startsWith("🟡") -> amber
                head.startsWith("🟢") -> green
                else -> Color.Gray
            }
            PanelCard(Modifier.fillMaxWidth().padding(bottom = 6.dp).clickable {
                expandedStep = if (expanded) null else idx
            }) {
                Column(Modifier.padding(10.dp)) {
                    Text(head, fontSize = 12.sp, fontWeight = FontWeight.Bold, color = headColor)
                    if (detail.isNotBlank()) Text(detail, fontSize = 11.sp, color = Color(0xFF6B6552))
                    if (isJudge && cause.isNotBlank() && state != "alive") {
                        Text("原因：$cause · 把握 ${(conf * 100).toInt()}%", fontSize = 10.5.sp, color = amber)
                    }
                    if (expanded) {
                        Spacer(Modifier.height(8.dp))
                        // 处置按钮：按判据分型给下一步，不空喊"反馈"
                        when {
                            isJudge && state == "dead" -> Text("怎么办：链接确实失效了，换个新分享链接重试。",
                                fontSize = 10.5.sp, color = amber)
                            isJudge && state == "unknown" && cause.contains("登录") ->
                                Text("怎么办：先点链接看是否要登录；能打开就手动存，打不开再换链接。",
                                    fontSize = 10.5.sp, color = amber)
                            // v0.7.87：判不了要说清为什么，并按具体网络原因给对应处置，不再一句「网络或服务」笼统带过。
                            isJudge && state == "unknown" && cause.contains("超时") ->
                                Text("怎么办：服务器没在时限内响应（可能网络慢或对方限流）。换个网络或稍后重试；别据此删链接。",
                                    fontSize = 10.5.sp, color = amber)
                            isJudge && state == "unknown" && cause.contains("证书") ->
                                Text("怎么办：TLS/证书校验没通过（可能网络劫持或系统证书问题）。换网络重试；别据此删链接。",
                                    fontSize = 10.5.sp, color = amber)
                            isJudge && state == "unknown" && cause.contains("解析") ->
                                Text("怎么办：域名解析失败（DNS 问题）。检查网络/换 DNS 后重试；别据此删链接。",
                                    fontSize = 10.5.sp, color = amber)
                            isJudge && state == "unknown" && (cause.contains("重置") || cause.contains("拒绝")) ->
                                Text("怎么办：连接被对方断开/拒绝（多为反爬或瞬时故障）。稍后重试或换链接；别据此删链接。",
                                    fontSize = 10.5.sp, color = amber)
                            isJudge && state == "unknown" && (cause.contains("格式不合法") || cause.contains("InvalidURL")) ->
                                Text("怎么办：链接里混进了空格/中文/提取码文字，App 没抠出干净地址。只复制 https 开头那段重试。",
                                    fontSize = 10.5.sp, color = amber)
                            isJudge && state == "unknown" ->
                                Text("怎么办：网络或服务临时判不了，稍后重试；别据此删链接。",
                                    fontSize = 10.5.sp, color = amber)
                            idx == 2 && r.detail.startsWith("hit", true) ->
                                Text("怎么办：内容含引流，清理后再转存；只是自己看可忽略。",
                                    fontSize = 10.5.sp, color = amber)
                        }
                        val tech = if (isJudge) judge.optString("detailFull")
                                   else r.detailFull.takeIf { it.isNotBlank() } ?: r.detail
                        if (tech.isNotBlank()) Text("技术明细：$tech", fontSize = 10.sp, color = Color.Gray)
                    } else if (r.detailFull.isNotBlank()) {
                        Text("点开看技术明细", fontSize = 10.sp, color = CRYSTAL_PRIMARY)
                    }
                }
            }
        }
    }
}

/** 工坊功能名 → 权益真源键（唯一映射：宫格🔒角标与点击门禁共用，杜绝两处口径漂移）。 */
private fun pipelineRightKey(name: String) = when (name) {
    "链接下载" -> "链接下载"
    "违禁词检测" -> "违禁词检测"
    "源头采料" -> "源头采料"
    "i Music" -> "资源搜索"
    else -> "云盘净化"
}

/** 工坊一级宫格：每个图标是一项具体处理功能；首项「云盘净化」点进原四步步骤页。图标可长按拖动重排。 */
@Composable
private fun PipelineGrid(ctx: Context, role: Role, onOpen: (String) -> Unit) {
    val items = listOf("云盘净化", "链接下载", "违禁词检测", "源头采料", "i Music")
    val order = remember(VaultState.hiddenVersion) { OrderStore.read(ctx, "pipeline", items) }
    val list = orderedBy(order, items, { it }, OrderStore.hiddenIds(ctx, "pipeline"))
    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        // v0.2.39 统一入口：去板块大标题与常驻说明，宫格从顶部铺；说明收进底部折叠
        list.chunked(4).forEach { row ->
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                row.forEach { name ->
                    val icon = when (name) {
                        "链接下载" -> "⬇️"
                        "违禁词检测" -> "🛡️"
                        "源头采料" -> "🧭"
                        "i Music" -> "🎵"  // v0.2.47 走矢量 IMusicLogo（下方 customIcon），emoji 仅占位兜底
                        else -> "🧹"
                    }
                    // v0.7.64 工坊上锁标志：无权项图标带🔒角标，但保留原色（不标灰）；点击仍弹升级引导
                    val rk = pipelineRightKey(name)
                    val locked = !RightsTable.can(role, rk)
                    PanelCard(Modifier.weight(1f).height(84.dp)
                        .reorderDrag(name, order, { OrderStore.write(ctx, "pipeline", order) }, columns = 4, cellDp = 84, ns = "pipeline")
                        .clickable(onClick = { onOpen(name) })) {
                        // v0.2.47 方案C：i Music 入口改专属矢量图标（与其他 emoji 宫格区分），其余不变
                        IconTile(icon, if (locked) "$name 🔒" else name, CRYSTAL_PRIMARY, heightDp = 84,
                            customIcon = if (name == "i Music") {{ IMusicLogo(size = 40.dp) }} else null)
                    }
                }
                repeat(4 - row.size) { Spacer(Modifier.weight(1f)) }
            }
        }
        // v0.2.40 说明已提到 AppShell 悬浮 HelpFold，本页不再内联
    }
}

@Composable
fun PipelineScreen(deviceId: String, role: Role, onOpenMusic: () -> Unit) {
    var purifyOpen by remember { mutableStateOf(false) }   // 一级宫格 / 二级云盘净化步骤页
    var linkDownloadOpen by remember { mutableStateOf(false) } // P0 二级「链接下载」技能页（参考实现同源六环）
    var wordCheckOpen by remember { mutableStateOf(false) } // 二级违禁词检测页
    var harvestOpen by remember { mutableStateOf(false) }   // 二级源头采料页
    // v0.2.58：musicOpen 状态提升到 AppShell 顶层（onOpenMusic 回调），本页不再持有——
    // 根因：本页嵌在 AppShell 滚动 Column 内，内部渲染 MusicScreen 拿 infinite 高必崩。
    var link by remember { mutableStateOf("") }
    var results by remember { mutableStateOf<List<StepResult>>(emptyList()) }
    var busy by remember { mutableStateOf(false) }
    var fileReport by remember { mutableStateOf("") }
    var logReport by remember { mutableStateOf("") }
    var showReport by remember { mutableStateOf(false) }
    var reportTab by remember { mutableIntStateOf(0) }
    // v0.7.92 批量检测：贴多条链接自动走批量验活（不走转存/引流）
    var batch by remember { mutableStateOf<BatchOutcome?>(null) }
    var batchDone by remember { mutableIntStateOf(0) }
    var batchTotal by remember { mutableIntStateOf(0) }
    // v0.7.94 单条转存：批量结果里点「转存」要先确认是哪一条，不静默入盘
    var pendingSave by remember { mutableStateOf<BatchRow?>(null) }
    // v0.7.95 净化→转存闭环：文件清单三档判定 + 勾选（默认 exclude 不勾，doubt 保留）
    var cleanItems by remember { mutableStateOf<List<CleanItem>>(emptyList()) }
    var cleanOpen by remember { mutableStateOf(false) }
    var cleanBusy by remember { mutableStateOf(false) }
    var cleanTitle by remember { mutableStateOf("") }
    // v0.7.96 暂存/改名/撤销闭环
    var lastTransfer by remember { mutableStateOf<CleanTransfer?>(null) }
    var undoConfirm by remember { mutableStateOf(false) }
    var undoBusy by remember { mutableStateOf(false) }
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    // v0.7.97 六步竖排：开关只出现在各自卡片，不再另设横排执行步骤。
    // v0.7.102 六步→七步（用户拍板）：清单标记的待净化项先进台账（第6步），清零才能转存（第7步）
    val labels = listOf("解析", "测活", "净化", "登录", "清单", "台账", "转存")
    val stepDescs = listOf("识别平台、分享 ID 与提取码", "验证可用性，说明具体原因", "标记引流内容与建议剔除项", "需要时贴 Cookie，仅保存在本机", "列出文件，勾选本次要转存的内容", "待净化项逐条处置，清零后才能转存", "只转存勾选内容，目录整夹转存保留原层级")
    val stepOn = remember { mutableStateListOf(true, true, true, false, true, true, false) }
    var saveDir by remember { mutableStateOf("0") }
    var saveDirName by remember { mutableStateOf("网盘根目录") }
    var dirPickerOpen by remember { mutableStateOf(false) }
    var dirOptions by remember { mutableStateOf<List<Pair<String, String>>>(emptyList()) }
    var dirBusy by remember { mutableStateOf(false) }
    var dirError by remember { mutableStateOf("") }
    var autoLoadList by remember { mutableStateOf(false) }
    // v0.7.102 净化台账（第6步）：转存时勾选中标了「待净化」的项自动入账，处置清零后第7步解锁。
    // 持久化到 filesDir/purify_ledger.json（本机，不丢不忘）；黑名单库走 shim cmd_blacklist（~/.codebuddy/blacklist.json）。
    val ledger = remember { mutableStateListOf<CleanItem>() }
    var ledgerLoaded = remember { mutableStateOf(false) }
    var renameTarget by remember { mutableStateOf<CleanItem?>(null) }
    var blacklistOpen by remember { mutableStateOf(false) }
    var blacklistItems by remember { mutableStateOf<List<String>>(emptyList()) }
    var mkdirDialogOpen by remember { mutableStateOf(false) }
    var mkdirName by remember { mutableStateOf("") }
    var mkdirBusy by remember { mutableStateOf(false) }
    // v0.7.104 P3 处置确认：「已处理」必须声明处置方式才关账（原来与撤销同码，闭环名不符实）；留痕落 purify_disposed.json。
    var disposeTarget by remember { mutableStateOf<CleanItem?>(null) }
    // v0.7.104 P8 未贴链接时第 4 步登录：先选平台再贴 cookie（原 link.isNotBlank() 条件吞掉入口）
    var loginPick by remember { mutableStateOf("") }

    fun saveLedger() {
        val arr = org.json.JSONArray()
        ledger.forEach { e ->
            arr.put(org.json.JSONObject().put("path", e.path).put("fid", e.fid)
                .put("reason", e.reason).put("link", e.link)
                .put("ts", System.currentTimeMillis()))
        }
        runCatching {
            java.io.File(ctx.filesDir, "purify_ledger.json").writeText(arr.toString())
        }
    }
    fun loadLedger() {
        if (ledgerLoaded.value) return
        ledgerLoaded.value = true
        runCatching {
            val arr = org.json.JSONArray(java.io.File(ctx.filesDir, "purify_ledger.json").takeIf { it.exists() }?.readText() ?: "[]")
            for (i in 0 until arr.length()) {
                val j = arr.getJSONObject(i)
                ledger.add(CleanItem(path = j.optString("path"), size = 0, fid = j.optString("fid"),
                    verdict = "doubt", reason = j.optString("reason"), checked = false,
                    link = j.optString("link")))
            }
        }
    }
    LaunchedEffect(Unit) { loadLedger() }
    fun loadBlacklist() {
        scope.launch {
            val r = withContext(Dispatchers.IO) { PythonBridge.call("pan_shim", "cmd_blacklist", "list") }
            val o = runCatching { org.json.JSONObject((r as? OpResult.Ok)?.data ?: "{}") }.getOrNull()
            val arr = o?.optJSONArray("items")
            blacklistItems = (0 until (arr?.length() ?: 0)).map { arr!!.getString(it) }
        }
    }
    // v0.7.100 登录入口常驻：此前贴 Cookie 卡只在跑完流程且 state=="未登录" 时出现，
    // 用户打开登录开关后看不到任何入口（开关状态又不实时重算）。改为：开关开着 +
    // 已解析出平台 + 未登录 → 直接显示；绑定态随链接/结果变化刷新，贴完 cookie 复验后自动消失。
    // v0.7.101 loginBound 已删：登录卡内自管绑定态检测，外层不再做 has() 预判（原竞态会吞卡）

    // v0.7.104：run(keepBatch) 改名 runPipeline——本地函数「后声明不可被前向引用」，
    // 旧写法 `fun run() { run(false) }` 的 run(false) 落到 stdlib run(block) 推断崩，连锁 8 条编译错
    fun runPipeline(keepBatch: Boolean) {
        if (link.isBlank()) { Toast.makeText(ctx, "请先贴入链接", Toast.LENGTH_SHORT).show(); return }
        if (!stepOn.any { it }) { Toast.makeText(ctx, "至少开启一个步骤", Toast.LENGTH_SHORT).show(); return }
        busy = true
        val on = stepOn.toList() // 快照到普通 List 再进 IO，避免跨线程读 Compose 状态
        // v0.7.104 P6：批量板点「单条净化」进来 keepBatch=true，结果与批量板叠放互不清；常规跑仍清旧批量
        if (!keepBatch) { batch = null; batchDone = 0; batchTotal = 0 }
        cleanItems = emptyList(); cleanTitle = ""; cleanOpen = false
        scope.launch {
            // v0.7.92：先看贴了几条。多条→批量只验活（不转存/不扫引流，批量转存会填满网盘且必被限流）
            val urls = extractLinks(link)
            if (urls.size > 1) {
                results = emptyList()
                batchTotal = urls.size
                batch = judgeBatch(urls) { d, _ -> batchDone = d }
                busy = false
                return@launch
            }
            results = labels.mapIndexed { i, l -> StepResult(l, if (on[i]) "待处理" else "跳过", "") }
            // 转存必须经过清单勾选与目录确认，开始处理只跑只读步骤（台账/转存都不自动执行）。
            val readOnlyOn = on.toMutableList().also {
                if (it.size > 5) it[5] = false
                if (it.size > 6) it[6] = false
            }
            val out = runPurify(link.trim(), ctx, deviceId, labels, readOnlyOn, "工坊测活")
            // v0.7.102 七步重排：管线按 label 产出（台账步不产出），按 labels 对位回填，防错位
            results = labels.map { l ->
                out.steps.firstOrNull { it.label == l }
                    ?: StepResult(l, if (on[labels.indexOf(l)]) "待处理" else "跳过", "")
            }
            fileReport = out.fileReport; logReport = out.logReport
            lastTransfer = out.transfer
            busy = false
            if (on.getOrNull(4) == true && out.share != null) autoLoadList = true
        }
    }

    // v0.7.94 单条转存：只转用户点的那一条，绝不批量（批量入盘会填满网盘且必被限流）
    fun saveOne(r: BatchRow) {
        if (busy) return
        busy = true
        scope.launch {
            val saved = withContext(Dispatchers.IO) {
                val ad = adapterForLink(r.url)
                when (val ps = ad.parseShare(r.url)) {
                    is OpResult.Ok -> {
                        // v0.7.104 P5：批量单条转存先过黑名单——列清单由真身剔除黑名单项，再按顶层 fid 转存；
                        // 列不出清单才走原整包路径（如实提示不经黑名单）
                        val ls = PythonBridge.call("pan_shim", "cmd_pan_share_ls", r.url, ps.data.code ?: "", ad.id)
                        val lsO = runCatching { org.json.JSONObject(((ls as? OpResult.Ok)?.data ?: "").takeIf { it.startsWith("{") } ?: "{}") }.getOrNull()
                        var blkNote = ""
                        var selFids: String? = null
                        if (lsO?.optBoolean("ok") == true) {
                            val bn = lsO.optInt("blocked_n", 0)
                            val arr = lsO.optJSONArray("items")
                            if (bn > 0 && arr != null) {
                                val top = (0 until arr.length()).map { arr.getJSONObject(it) }
                                    .filter { '/' !in it.optString("path", "").trimEnd('/') }
                                    .map { it.optString("fid") }.filter { it.isNotBlank() }
                                if (top.isEmpty()) {
                                    return@withContext OpResult.Err("整包 $bn 项均被黑名单拦截，取消转存", false)
                                }
                                selFids = top.joinToString(",")
                                blkNote = "黑名单拦截 $bn 项已剔除 · "
                            }
                        }
                        when {
                            ad.id == "quark" || ad.id == "uc" -> {
                                // v0.7.100 批量单条转存接目录选择：原硬编码根目录，与六步转存目录不一致
                                val raw = PythonBridge.call("transfer_clean", "transfer_clean",
                                    r.url, ps.data.code ?: "", ad.id, selFids ?: "", saveDir)
                                val t = parseCleanTransfer((raw as? OpResult.Ok)?.data ?: "")
                                if (t != null) lastTransfer = t
                                when {
                                    raw is OpResult.Err -> raw
                                    raw is OpResult.Unknown -> raw
                                    t?.ok == true -> OpResult.Ok(blkNote + "已入暂存并校验：${t.stageName}")
                                    else -> OpResult.Err(t?.error ?: "暂存执行器无有效返回", false)
                                }
                            }
                            selFids != null -> {
                                // v0.7.104 P5：百度有黑名单命中 → 按剔除后顶层 fid 选择转存（保留层级）
                                val raw = PythonBridge.call("pan_shim", "cmd_pan_save_sel", r.url, ps.data.code ?: "", saveDir, ad.id, selFids)
                                val rr = if (raw is OpResult.Ok && raw.data.startsWith("ok|"))
                                    OpResult.Ok(blkNote + "已转存（保留原目录层级）") else raw
                                rr
                            }
                            else -> ad.save(ps.data, saveDir) // 无黑名单命中或清单列不出：原整包路径
                        }
                    }
                    is OpResult.Err -> OpResult.Err("链接解析失败：${ps.reason}", true)
                    is OpResult.Unknown -> OpResult.Err("链接解析无法判定：${ps.reason}", true)
                }
            }
            busy = false
            val msg = when (saved) {
                is OpResult.Ok -> saved.data
                is OpResult.Err -> "转存失败：${saved.reason.take(80)}"
                is OpResult.Unknown -> "无法判定：${saved.reason.take(60)}"
            }
            Toast.makeText(ctx, msg, Toast.LENGTH_LONG).show()
        }
    }

    // v0.7.100 目录读取报错人话化：shim 服务器口径（~/.codebuddy/.baidu_cookie 或设 BAIDU_COOKIE）
    // 漏进 App 弹窗，用户看不懂。缺登录态统一映射成「先去第 4 步贴 Cookie」引导。
    fun humanizeDirError(reason: String): String {
        val m = Regex("缺少 (\\S+?) 登录态").find(reason) ?: return reason
        val pname = CredentialStore.PLATFORMS.firstOrNull { it.first == m.groupValues[1] }?.second
            ?: m.groupValues[1]
        return "${pname}未登录，请先在第 4 步「登录」贴 Cookie（仅保存在本机），再选目录"
    }

    fun loadDirs() {
        if (dirBusy) return
        dirBusy = true; dirError = ""
        scope.launch {
            val ad = adapterForLink(link.trim())
            val r = withContext(Dispatchers.IO) { ad.list("0") }
            dirBusy = false
            dirOptions = when (r) {
                is OpResult.Ok -> listOf("0" to "网盘根目录") + r.data.filter { it.kind == FileKind.DIR }.map { it.id to it.name }
                is OpResult.Err -> { dirError = humanizeDirError(r.reason); emptyList() }
                is OpResult.Unknown -> { dirError = humanizeDirError(r.reason); emptyList() }
            }
        }
    }

    // v0.7.95 列清单：拿分享里每个文件的净化判定，交用户勾选（列不出就如实说，不当空列表）
    fun loadClean() {
        if (busy || cleanBusy) return
        cleanBusy = true
        scope.launch {
            val url = link.trim()
            val ad = adapterForLink(url)
            val code = when (val ps = withContext(Dispatchers.IO) { ad.parseShare(url) }) {
                is OpResult.Ok -> ps.data.code ?: ""
                else -> ""
            }
            val raw = withContext(Dispatchers.IO) {
                PythonBridge.call("pan_shim", "cmd_pan_share_ls", url, code, ad.id)
            }
            cleanBusy = false
            val body = (raw as? OpResult.Ok)?.data ?: ""
            val o = runCatching { JSONObject(body.takeIf { it.startsWith("{") } ?: "{}") }.getOrNull()
            if (o?.optBoolean("ok") != true) {
                cleanItems = emptyList()
                cleanTitle = o?.optString("reason")?.takeIf { it.isNotBlank() }
                    ?: "列不出清单（该平台不支持或分享不可用），不能选择性转存"
                cleanOpen = false
                results = results.mapIndexed { i, sr -> if (i == 4) sr.copy(state = "无法判定", detail = cleanTitle) else sr }
                return@launch
            }
            val arr = o.optJSONArray("items")
            val list = ArrayList<CleanItem>()
            for (i in 0 until (arr?.length() ?: 0)) {
                val j = arr!!.getJSONObject(i)
                val v = j.optString("verdict", "keep")
                list.add(CleanItem(
                    path = j.optString("path", ""),
                    size = j.optLong("size", 0L),
                    fid = j.optString("fid", ""),
                    verdict = v,
                    reason = j.optString("reason", ""),
                    checked = v != "exclude",
                    isDir = j.optString("kind", "file") == "dir",
                ))
            }
            cleanItems = list
            cleanTitle = o.optString("title", "")
            val blkN = o.optInt("blocked_n", 0)
            if (blkN > 0) cleanTitle = ("黑名单拦截 $blkN 项（未出现在下方清单） "
                    + cleanTitle).trim()
            cleanOpen = true
            results = results.mapIndexed { i, sr ->
                if (i == 4) sr.copy(state = "完成", detail = "共 ${list.size} 项 · 已选 ${list.count { it.checked }} 项") else sr
            }
        }
    }

    // 勾选转存：只提交勾中的 fid（真身仍按净化判据取交集，勾也绕不过剔除）
    // v0.7.102 层级保留：勾选归并到顶层条目（勾目录=整夹，子孙不重复传），百度服务端重建原层级
    fun mergeTop(items: List<CleanItem>): List<CleanItem> =
        items.filter { it.fid.isNotBlank() }.filter { cur ->
            items.none { o -> o !== cur && o.path != cur.path && cur.path.startsWith(o.path.removeSuffix("/") + "/") }
        }

    fun savePicked(sel: List<CleanItem>) {
        val top = mergeTop(sel)
        val fids = top.map { it.fid }
        if (fids.isEmpty() || busy) return
        cleanBusy = true
        scope.launch {
            val url = link.trim()
            val ad = adapterForLink(url)
            val code = when (val ps = withContext(Dispatchers.IO) { ad.parseShare(url) }) {
                is OpResult.Ok -> ps.data.code ?: ""
                else -> ""
            }
            val r = withContext(Dispatchers.IO) {
                if (ad.id == "quark" || ad.id == "uc") {
                    PythonBridge.call("transfer_clean", "transfer_clean", url, code, ad.id, fids.joinToString(","), saveDir)
                } else {
                    PythonBridge.call("pan_shim", "cmd_pan_save_sel", url, code, saveDir, ad.id, fids.joinToString(","))
                }
            }
            cleanBusy = false
            val transfer = parseCleanTransfer((r as? OpResult.Ok)?.data ?: "")
            if (transfer != null) lastTransfer = transfer
            val msg = when {
                transfer != null -> if (transfer.ok) "已入暂存并校验：${transfer.stageName}"
                    else "未完成：${transfer.error}（批次 ${transfer.batchId}）"
                r is OpResult.Ok -> if (r.data.startsWith("ok|")) "已转存 ${top.size} 项（保留原目录层级）"
                    else "转存失败：${r.data.take(80)}"
                r is OpResult.Err -> "转存失败：${r.reason.take(80)}"
                r is OpResult.Unknown -> "无法判定：${r.reason.take(60)}"
                else -> "未收到有效执行结果"
            }
            Toast.makeText(ctx, msg, Toast.LENGTH_LONG).show()
            val ok = transfer?.ok == true || (r is OpResult.Ok && r.data.startsWith("ok|"))
            if (ok) {
                // v0.7.102 台账闭环：勾选中标了「待净化」的项自动入账，第6步处置清零后才能下次转存
                // v0.7.104 P1：入账带来源链接，门禁只锁同链接
                val pend = sel.filter { it.pendingClean }
                pend.forEach { e -> if (ledger.none { it.path == e.path }) ledger.add(e.copy(link = link.trim())) }
                if (pend.isNotEmpty()) saveLedger()
            }
            results = results.mapIndexed { i, sr -> when (i) {
                4 -> sr.copy(state = "完成", detail = "本次勾选 ${sel.size} 项 · 提交 ${top.size} 顶层条目")
                6 -> sr.copy(state = if (ok) "完成" else "无法判定", detail = if (ok) "已转存至 $saveDirName" + (if (sel.count { it.pendingClean } > 0) " · ${sel.count { it.pendingClean }} 项入台账" else "") else msg)
                else -> sr
            } }
            if (ok) cleanOpen = false
        }
    }

    // 本地函数不能前向引用：处理完成后由 effect 在 loadClean 定义之后触发清单读取。
    LaunchedEffect(autoLoadList) {
        if (autoLoadList && !busy) { autoLoadList = false; loadClean() }
    }

    if (!purifyOpen && !linkDownloadOpen && !wordCheckOpen && !harvestOpen) {
        PipelineGrid(ctx, role) { name ->
            // v0.7.64 工坊入口全员可见，按矩阵锁定：链接下载/源头采料钻石+、违禁词黄金+、云盘净化全员
            val rk = pipelineRightKey(name)
            if (!RightsTable.can(role, rk)) {
                val nl = RightsTable.minRoleOf(rk)?.let { PanelActions.roleLabel(it) } ?: "对应"
                Toast.makeText(ctx, "🔒「$name」需 $nl 及以上等级，到「权益」页授权码升级", Toast.LENGTH_SHORT).show()
                return@PipelineGrid
            }
            when (name) {
                "链接下载" -> linkDownloadOpen = true
                "违禁词检测" -> wordCheckOpen = true
                "源头采料" -> harvestOpen = true
                "i Music" -> onOpenMusic()   // v0.2.58：提到 AppShell 顶层全屏渲染，脱离滚动 Column
                else -> purifyOpen = true
            }
        }
        return
    }
    if (linkDownloadOpen) {
        LinkDownloadScreen { linkDownloadOpen = false }
        return
    }
    if (wordCheckOpen) {
        WordCheckScreen { wordCheckOpen = false }
        return
    }
    if (harvestOpen) {
        SourceHarvestScreen { harvestOpen = false }
        return
    }
    // v0.2.58：原 `if (musicOpen) { MusicScreen(); return }` 早退块删除——
    // musicOpen 已提升到 AppShell，在本滚动 Column 之外渲染（内部 return 无法解除宿主 infinite 约束）。
    PageNavBack { purifyOpen = false }
    Column(Modifier.padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp)) {
        // 标题行：返回 + 标题 + 右侧小「展示」（原整行巨高按钮降级，不再抢主角）
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text("◀ 返回", fontSize = 12.sp, color = CRYSTAL_PRIMARY,
                modifier = Modifier.clickable { purifyOpen = false })
            Spacer(Modifier.width(10.dp))
            Text("云盘净化", style = MaterialTheme.typography.titleLarge, color = CRYSTAL_PRIMARY)
            Spacer(Modifier.weight(1f))
            if (results.isNotEmpty()) {
                TextButton(onClick = { showReport = true },
                    contentPadding = PaddingValues(horizontal = 8.dp, vertical = 0.dp)) {
                    Text("展示", fontSize = 11.5.sp, color = CRYSTAL_PRIMARY)
                }
            }
        }
        // 分区①：链接 + 处理（一张卡压紧：输入框 1 行起，说明并进占位，去掉重复标题）
        PanelCard(Modifier.fillMaxWidth()) {
            Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedTextField(value = link, onValueChange = { link = it },
                    placeholder = { Text("粘贴链接（多行=批量验活，自动抠干净）", fontSize = 11.5.sp) },
                    modifier = Modifier.fillMaxWidth(), minLines = 1, maxLines = 4,
                    textStyle = MaterialTheme.typography.bodySmall)
                CrystalButton(if (busy) "处理中..." else "开始处理（真）", { runPipeline(false) },
                    Modifier.fillMaxWidth(), enabled = !busy)
            }
        }
        // 分区②：六步竖排，开关与状态只出现一次；不再另设横排执行步骤。
        // v0.7.104 P1：门禁只锁「当前链接」的台账项；其它链接的待处置项只提示不拦（旧数据 link="" 在空链接时算当前）
        val curLedger = ledger.filter { it.link == link.trim() }
        val otherLedgerN = ledger.size - curLedger.size
        labels.indices.forEach { i ->
            val sr = results.getOrNull(i)
            PurifyStepCard(i, labels[i], stepDescs[i], stepOn[i],
                // v0.7.102 台账锁：第 7 步（转存）在台账未清零时开关禁用（用户拍板「清零才能进入第七步」）
                // v0.7.104 P1：只按当前链接的台账算，不再被别的链接残留误锁
                !busy && !(i == 6 && curLedger.isNotEmpty()),
                sr?.state, sr?.detail, sr?.detailFull,
                onToggle = {
                    stepOn[i] = !stepOn[i]
                    // v0.7.101 开关切换清掉上轮"跳过"残留：开关开着却显示"跳过·开关已关闭"误导用户以为开关没生效
                    val cur = results.getOrNull(i)
                    if (cur?.state == "跳过") results = results.toMutableList().also { it[i] = StepResult(labels[i], "", "") }
                }) {
                when (i) {
                    // v0.7.101 登录卡彻底常驻：去掉 loginBound 外层条件（has() 判定竞态会吞卡），
                    // 卡内自带已登录/未登录检测与展示，未登录就贴 Cookie，已登录可清除/换号
                    // v0.7.104 P8：没贴链接也能登录——先选平台再贴 cookie（原 link.isNotBlank() 吞入口）
                    3 -> if (stepOn[3]) {
                        if (link.isNotBlank()) {
                            PurifyLoginCard(link = link) { runPipeline(false) }
                        } else if (loginPick.isNotBlank()) {
                            PurifyLoginCard(link = "", platOverride = loginPick) { runPipeline(false) }
                        } else {
                            Text("先选平台（贴完链接后会自动识别，无需手选）", fontSize = 10.5.sp, color = Color.Gray)
                            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                CredentialStore.PLATFORMS.forEach { p ->
                                    TextButton(onClick = { loginPick = p.first }, enabled = !busy) {
                                        Text(p.second, fontSize = 11.sp)
                                    }
                                }
                            }
                        }
                    }
                    // v0.7.102 净化步：黑名单库入口（命中项在列清单阶段即被拦截，不再出现在清单内）
                    2 -> if (stepOn[2]) {
                        TextButton(onClick = { blacklistOpen = true; loadBlacklist() }, enabled = !busy) {
                            Text("黑名单库 ${blacklistItems.size} 条 · 查看 / 移除", fontSize = 11.sp)
                        }
                    }
                    // v0.7.102 清单树形：目录行折叠展开（默认展开第一层）、勾目录=子孙联动、
                    // 每行五操作（打开/复制/待净化/删除/黑名单）；平铺根因已在真身修（顶层条目整夹转存）
                    4 -> if (sr?.state != "无法判定") {
                        if (cleanItems.isEmpty()) TextButton(onClick = { loadClean() }, enabled = !cleanBusy) {
                            Text(if (cleanBusy) "列清单中..." else "读取文件清单", fontSize = 11.sp)
                        } else {
                            fun segs(p: String) = p.trimEnd('/').split('/').filter { it.isNotBlank() }
                            val expandedDirs = remember { mutableStateMapOf<String, Boolean>() }
                            var menuFor by remember { mutableStateOf<String?>(null) }
                            // 可见性：每级祖先目录都展开才显示；顶层（深度1）默认展开，深层默认折叠
                            fun dirKey(s: List<String>, upto: Int) = s.take(upto + 1).joinToString("/")
                            fun visible(item: CleanItem): Boolean {
                                val s = segs(item.path)
                                val n = s.size - (if (item.isDir) 1 else 0)
                                for (k in 0 until n) {
                                    val key = dirKey(s, k)
                                    if (expandedDirs[key] == false && k < n) return false
                                }
                                return true
                            }
                            fun setSubtree(item: CleanItem, value: Boolean) {
                                val key = if (item.isDir) item.path.trimEnd('/') + "/" else item.path
                                cleanItems = cleanItems.map { ci ->
                                    when {
                                        ci.path == item.path -> ci.copy(checked = value)
                                        item.isDir && ci.path.startsWith(key) -> ci.copy(checked = value)
                                        else -> ci
                                    }
                                }
                            }
                            fun removeSubtree(item: CleanItem) {
                                val key = if (item.isDir) item.path.trimEnd('/') + "/" else item.path
                                cleanItems = cleanItems.filter { ci ->
                                    ci.path != item.path && !(item.isDir && ci.path.startsWith(key))
                                }
                            }
                            // 全选条：全选 / 反选 / 清空 + 已勾计数（用户拍板：默认全选也要能一键清）
                            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                                Text("已选 ${cleanItems.count { it.checked }} / ${cleanItems.size} 项",
                                    fontSize = 11.sp, color = Color.Gray, modifier = Modifier.weight(1f))
                                TextButton(onClick = { cleanItems = cleanItems.map { it.copy(checked = true) } }, enabled = !cleanBusy) { Text("全选", fontSize = 10.5.sp) }
                                TextButton(onClick = { cleanItems = cleanItems.map { it.copy(checked = !it.checked) } }, enabled = !cleanBusy) { Text("反选", fontSize = 10.5.sp) }
                                TextButton(onClick = { cleanItems = cleanItems.map { it.copy(checked = false) } }, enabled = !cleanBusy) { Text("清空", fontSize = 10.5.sp) }
                            }
                            // v0.7.103 ANR 根治：几千项文件全铺 Column+verticalScroll 一次性 measure
                            // （每行 ≈10 个 Compose 节点，2000 项 = 2 万节点卡主线程 4 秒）——
                            // 改 LazyColumn 只组合可见项，measure 与可见数成正比。
                            val visibleItems = cleanItems.filter { visible(it) }
                            LazyColumn(Modifier.fillMaxWidth().heightIn(max = 330.dp),
                                verticalArrangement = Arrangement.spacedBy(1.dp)) {
                                items(visibleItems.size, key = { vi -> visibleItems[vi].path }) { vi ->
                                    val item = visibleItems[vi]
                                    val s = segs(item.path)
                                    val depth = s.size - (if (item.isDir) 1 else 0)
                                    val key = if (item.isDir) dirKey(s, s.size - 1) else item.path
                                    val isExpanded = expandedDirs[key] ?: false
                                    Row(Modifier.fillMaxWidth().padding(start = (depth * 14).dp, top = 2.dp, bottom = 2.dp),
                                        verticalAlignment = Alignment.CenterVertically) {
                                        if (item.isDir) {
                                            Text(if (isExpanded) "▾" else "▸", fontSize = 12.sp, color = Color(0xFF6B6552),
                                                modifier = Modifier.clickable(enabled = !cleanBusy) { expandedDirs[key] = !isExpanded }.padding(horizontal = 4.dp))
                                            Checkbox(checked = item.checked, onCheckedChange = { v -> setSubtree(item, v) }, enabled = !cleanBusy)
                                            Text("📁 ${s.last()}", fontSize = 12.sp, fontWeight = FontWeight.Medium,
                                                modifier = Modifier.weight(1f).clickable(enabled = !cleanBusy) { expandedDirs[key] = !isExpanded },
                                                maxLines = 1, overflow = TextOverflow.Ellipsis)
                                        } else {
                                            Spacer(Modifier.width(20.dp))
                                            Checkbox(checked = item.checked, onCheckedChange = { v ->
                                                cleanItems = cleanItems.map { ci -> if (ci.path == item.path) ci.copy(checked = v) else ci }
                                            }, enabled = !cleanBusy)
                                            Column(Modifier.weight(1f)) {
                                                Text((if (item.pendingClean) "⚠ " else "") + s.last(),
                                                    fontSize = 11.5.sp,
                                                    color = when { item.pendingClean -> Color(0xFFB26A00); item.verdict == "exclude" -> BAD; else -> Color(0xFF2B2B2B) },
                                                    maxLines = 2, overflow = TextOverflow.Ellipsis)
                                                Text("${fmtSize(item.size)} · ${when (item.verdict) { "exclude" -> "建议剔除"; "doubt" -> "待确认"; else -> "正常" }}" +
                                                    (if (item.pendingClean) " · 待净化" else ""),
                                                    fontSize = 9.5.sp, color = Color(0xFF6B6552))
                                            }
                                        }
                                        // 五操作：打开 / 复制 / 待净化 / 删除 / 黑名单
                                        Box {
                                            TextButton(onClick = { menuFor = if (menuFor == item.path) null else item.path },
                                                enabled = !cleanBusy, contentPadding = PaddingValues(horizontal = 6.dp)) { Text("⋯", fontSize = 13.sp) }
                                            DropdownMenu(expanded = menuFor == item.path, onDismissRequest = { menuFor = null }) {
                                                DropdownMenuItem(text = { Text("打开（浏览器分享页预览）") }, onClick = {
                                                    menuFor = null
                                                    runCatching { ctx.startActivity(android.content.Intent(android.content.Intent.ACTION_VIEW, Uri.parse(link))) }
                                                        .onFailure { Toast.makeText(ctx, "打不开浏览器：${it.message}", Toast.LENGTH_SHORT).show() }
                                                })
                                                DropdownMenuItem(text = { Text("复制路径") }, onClick = {
                                                    menuFor = null
                                                    (ctx.getSystemService(android.content.Context.CLIPBOARD_SERVICE) as ClipboardManager)
                                                        .setPrimaryClip(android.content.ClipData.newPlainText("path", item.path.trimEnd('/')))
                                                    Toast.makeText(ctx, "已复制：${item.path.trimEnd('/')}", Toast.LENGTH_SHORT).show()
                                                })
                                                if (!item.isDir) DropdownMenuItem(text = { Text(if (item.pendingClean) "取消待净化" else "标待净化（默认不转存，入台账）") }, onClick = {
                                                    menuFor = null
                                                    // v0.7.104 P4：标待净化默认排除出本次转存（勾选翻转），想转存可手动再勾
                                                    cleanItems = cleanItems.map { ci -> if (ci.path == item.path) ci.copy(pendingClean = !ci.pendingClean, checked = ci.pendingClean) else ci }
                                                })
                                                DropdownMenuItem(text = { Text(if (item.isDir) "删除（整个目录不转存）" else "删除（不转存该文件）") }, onClick = {
                                                    menuFor = null; removeSubtree(item)
                                                })
                                                // v0.7.104 P7：黑名单两类粒度二选一——按文件名（同名全拦）/ 按路径（仅此分享路径，不误杀同名）
                                                DropdownMenuItem(text = { Text("加入黑名单·按文件名（同名全拦）") }, onClick = {
                                                    menuFor = null
                                                    val bn = item.path.trimEnd('/').substringAfterLast('/')
                                                    scope.launch {
                                                        val r = withContext(Dispatchers.IO) { PythonBridge.call("pan_shim", "cmd_blacklist", "add", bn) }
                                                        Toast.makeText(ctx, (r as? OpResult.Ok)?.data?.take(40) ?: "黑名单写入失败", Toast.LENGTH_SHORT).show()
                                                        if (r is OpResult.Ok) removeSubtree(item)
                                                    }
                                                })
                                                DropdownMenuItem(text = { Text("加入黑名单·按路径（仅拦此分享路径）") }, onClick = {
                                                    menuFor = null
                                                    scope.launch {
                                                        val r = withContext(Dispatchers.IO) { PythonBridge.call("pan_shim", "cmd_blacklist", "addp", item.path.trimEnd('/')) }
                                                        Toast.makeText(ctx, (r as? OpResult.Ok)?.data?.take(40) ?: "黑名单写入失败", Toast.LENGTH_SHORT).show()
                                                        if (r is OpResult.Ok) removeSubtree(item)
                                                    }
                                                })
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                    // v0.7.102 第 6 步净化台账：处置清零才能进第 7 步转存（用户拍板的锁）
                    // v0.7.104 P1 分区：只锁当前链接；P3「已处理」必须声明处置方式；P4 仅登记入口
                    5 -> {
                        if (ledger.isEmpty()) {
                            Text("台账空 · 第 7 步「转存」已解锁。清单里标「待净化」的文件转存后会自动进台账。",
                                fontSize = 11.sp, color = Color(0xFF2E7D6B))
                        } else {
                            if (curLedger.isNotEmpty()) {
                                Text("本链接待净化 ${curLedger.size} 项 · 全部处置后才能转存", fontSize = 11.5.sp, color = Color(0xFFB26A00), fontWeight = FontWeight.Medium)
                                Column(Modifier.heightIn(max = 260.dp).verticalScroll(rememberScrollState()),
                                    verticalArrangement = Arrangement.spacedBy(3.dp)) {
                                    curLedger.forEach { e ->
                                        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                                            Column(Modifier.weight(1f)) {
                                                Text(e.path.trimEnd('/').substringAfterLast('/'), fontSize = 11.5.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                                if (e.reason.isNotBlank()) Text(e.reason, fontSize = 9.5.sp, color = Color(0xFF6B6552), maxLines = 1, overflow = TextOverflow.Ellipsis)
                                            }
                                            TextButton(onClick = { renameTarget = e }, enabled = !busy, contentPadding = PaddingValues(horizontal = 4.dp)) { Text("改名", fontSize = 10.5.sp) }
                                            TextButton(onClick = { disposeTarget = e }, enabled = !busy, contentPadding = PaddingValues(horizontal = 4.dp)) { Text("已处理", fontSize = 10.5.sp) }
                                            TextButton(onClick = { ledger.removeAll { it.path == e.path }; saveLedger() }, enabled = !busy, contentPadding = PaddingValues(horizontal = 4.dp)) { Text("移出台账", fontSize = 10.5.sp) }
                                        }
                                    }
                                }
                            }
                            if (otherLedgerN > 0) {
                                Text("其它链接待处置 $otherLedgerN 项 · 不拦本次转存，切回对应链接可处置",
                                    fontSize = 10.5.sp, color = Color(0xFF6B6552))
                            }
                            Text("改名=去水印词等重命名（写入网盘，成功自动关账）；已处理=声明处置方式后关账；移出台账=只销账不处置。纯广告文件建议清单阶段直接删。",
                                fontSize = 9.5.sp, color = Color(0xFF6B6552))
                        }
                        // v0.7.104 P4 仅登记：清单标了待净化但这次不想转存的，直接入台账（不转存）
                        val pendN = cleanItems.count { it.pendingClean }
                        if (pendN > 0) {
                            TextButton(onClick = {
                                val pend = cleanItems.filter { it.pendingClean }
                                pend.forEach { e -> if (ledger.none { it.path == e.path }) ledger.add(e.copy(link = link.trim(), checked = false)) }
                                saveLedger()
                                cleanItems = cleanItems.filter { !it.pendingClean }
                                Toast.makeText(ctx, "已登记 ${pend.size} 项入台账（本次不转存）", Toast.LENGTH_SHORT).show()
                            }, enabled = !busy && !cleanBusy) {
                                Text("仅登记：把清单标待净化 $pendN 项直接入台账（不转存）", fontSize = 11.sp, color = Color(0xFF2E7D6B))
                            }
                        }
                    }
                    6 -> {
                        Text("转存目录", fontSize = 11.sp, color = Color.Gray)
                        Row(Modifier.fillMaxWidth().padding(top = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                            Text(saveDirName, fontSize = 12.sp, modifier = Modifier.weight(1f))
                            TextButton(onClick = { mkdirDialogOpen = true }, enabled = !busy) { Text("新建", fontSize = 11.sp) }
                            TextButton(onClick = { dirPickerOpen = true; loadDirs() }, enabled = !busy) { Text("选择", fontSize = 11.sp) }
                        }
                        Text("每次在所选目录下新建独立批次，完成后可精确撤销。目录整夹转存，保留原分享层级。",
                            fontSize = 10.sp, color = Color.Gray)
                        val picked = cleanItems.filter { it.checked }
                        val topN = mergeTop(picked).size
                        // v0.7.104 P1：转存锁只看当前链接的台账
                        Button(onClick = { savePicked(picked) }, enabled = !cleanBusy && !busy && picked.isNotEmpty() && curLedger.isEmpty(),
                            modifier = Modifier.fillMaxWidth().padding(top = 6.dp)) {
                            Text(if (curLedger.isNotEmpty()) "本链接台账 ${curLedger.size} 项未清零 · 转存锁定（第 6 步处置）"
                                 else if (cleanBusy) "转存中..." else "转存勾选的 ${picked.size} 项（提交 ${topN} 顶层条目）")
                        }
                    }
                }
            }
        }
        // v0.7.92 批量结果（多链接时只出这张，不叠单条四步卡）
        // v0.7.94：每条带名称 + 完整链接，可单条净化/转存（批量本身仍只验活）
        PurifyBatchBoard(batch, busy, batchDone, batchTotal,
            onPurify = { u -> link = u; runPipeline(true) },
            onSave = { r -> pendingSave = r })
        // v0.7.93 批量里出现「需登录」→ 给登录入口，贴 cookie 后整批复验（不是只能单条救）
        val bNeedLogin = batch?.rows?.firstOrNull { it.state == "unknown" && it.cause.contains("登录") }
        if (bNeedLogin != null) {
            PurifyLoginCard(link = bNeedLogin.url) { runPipeline(false) }
        }
        lastTransfer?.let { CleanTransferCard(it, undoBusy) { undoConfirm = true } }
    }
    if (dirPickerOpen) {
        AlertDialog(onDismissRequest = { if (!dirBusy) dirPickerOpen = false },
            title = { Text("选择转存目录") },
            text = {
                Column(Modifier.verticalScroll(rememberScrollState())) {
                    if (dirBusy) Text("读取目录中...")
                    if (dirError.isNotBlank()) Text("无法读取目录：$dirError", color = BAD, fontSize = 12.sp)
                    dirOptions.forEach { (id, name) ->
                        TextButton(onClick = { saveDir = id; saveDirName = name; dirPickerOpen = false },
                            modifier = Modifier.fillMaxWidth()) { Text(name) }
                    }
                    Text(" quark / UC 会在所选目录下新建独立批次；其它平台直接转存勾选文件。",
                        fontSize = 10.sp, color = Color.Gray)
                }
            },
            confirmButton = { TextButton(onClick = { loadDirs() }, enabled = !dirBusy) { Text("刷新目录") } },
            dismissButton = { TextButton(onClick = { dirPickerOpen = false }) { Text("取消") } })
    }
    // v0.7.102 新建目录（第 7 步）：mkdir → 刷新 → 自动选中新目录
    if (mkdirDialogOpen) {
        AlertDialog(onDismissRequest = { if (!mkdirBusy) mkdirDialogOpen = false },
            title = { Text("新建目录（在「$saveDirName」下）") },
            text = {
                OutlinedTextField(value = mkdirName, onValueChange = { mkdirName = it },
                    placeholder = { Text("输入新目录名", fontSize = 12.sp) }, singleLine = true,
                    modifier = Modifier.fillMaxWidth())
            },
            confirmButton = {
                TextButton(enabled = !mkdirBusy && mkdirName.isNotBlank(), onClick = {
                    mkdirBusy = true
                    scope.launch {
                        val ad = adapterForLink(link.trim())
                        val parent = if (ad.id == "baidu" && saveDir == "0") "/" else saveDir
                        val r = withContext(Dispatchers.IO) { PythonBridge.call("pan_shim", "cmd_pan_mkdir", parent, mkdirName.trim(), ad.id) }
                        mkdirBusy = false
                        when (r) {
                            is OpResult.Ok -> if (r.data.startsWith("ok|")) {
                                val newId = if (ad.id == "baidu") (if (parent == "/") "" else parent) + "/" + mkdirName.trim() else r.data.removePrefix("ok|")
                                saveDir = newId.ifBlank { "/" }
                                saveDirName = mkdirName.trim()
                                mkdirName = ""; mkdirDialogOpen = false
                                Toast.makeText(ctx, "已创建并选中：${saveDirName}", Toast.LENGTH_SHORT).show()
                            } else Toast.makeText(ctx, "新建失败：${r.data.take(80)}", Toast.LENGTH_LONG).show()
                            is OpResult.Err -> Toast.makeText(ctx, "新建失败：${r.reason.take(80)}", Toast.LENGTH_LONG).show()
                            is OpResult.Unknown -> Toast.makeText(ctx, "无法判定：${r.reason.take(60)}", Toast.LENGTH_LONG).show()
                        }
                    }
                }) { Text(if (mkdirBusy) "创建中..." else "创建") }
            },
            dismissButton = { TextButton(onClick = { mkdirDialogOpen = false }) { Text("取消") } })
    }
    // v0.7.102 改名处置（第 6 步台账）：百度走 cmd_pan_rename（file_id=网盘完整路径=转存目录+分享内路径）
    if (renameTarget != null) {
        val e = renameTarget!!
        var newName by remember(e.path) { mutableStateOf(e.path.trimEnd('/').substringAfterLast('/')) }
        var renameBusy by remember(e.path) { mutableStateOf(false) }
        AlertDialog(onDismissRequest = { if (!renameBusy) renameTarget = null },
            title = { Text("改名（去水印词等）") },
            text = {
                Column {
                    Text("原路径：${e.path.trimEnd('/')}", fontSize = 10.5.sp, color = Color(0xFF6B6552))
                    OutlinedTextField(value = newName, onValueChange = { newName = it },
                        placeholder = { Text("输入新文件名", fontSize = 12.sp) }, singleLine = true,
                        modifier = Modifier.fillMaxWidth().padding(top = 6.dp))
                }
            },
            confirmButton = {
                TextButton(enabled = !renameBusy && newName.isNotBlank(), onClick = {
                    renameBusy = true
                    scope.launch {
                        val ad = adapterForLink(link.trim())
                        val rel = e.path.trimEnd('/')
                        val diskPath = when {
                            ad.id == "baidu" -> (if (saveDir == "0") "/" else saveDir) + "/" + rel
                            else -> ""
                        }
                        val r = withContext(Dispatchers.IO) {
                            if (diskPath.isNotBlank()) PythonBridge.call("pan_shim", "cmd_pan_rename", diskPath, newName.trim(), ad.id)
                            else OpResult.Err("改名当前仅支持百度（file_id=网盘路径）；其它平台请转存后在网页端改名", false) as OpResult<String>
                        }
                        renameBusy = false
                        when (r) {
                            is OpResult.Ok -> if (r.data.startsWith("ok|")) {
                                ledger.removeAll { it.path == e.path }; saveLedger(); renameTarget = null
                                Toast.makeText(ctx, "已改名并关账", Toast.LENGTH_SHORT).show()
                            } else Toast.makeText(ctx, "改名失败：${r.data.take(80)}", Toast.LENGTH_LONG).show()
                            is OpResult.Err -> Toast.makeText(ctx, "改名失败：${r.reason.take(80)}", Toast.LENGTH_LONG).show()
                            is OpResult.Unknown -> Toast.makeText(ctx, "无法判定：${r.reason.take(60)}", Toast.LENGTH_LONG).show()
                        }
                    }
                }) { Text(if (renameBusy) "改名中..." else "确认改名") }
            },
            dismissButton = { TextButton(onClick = { renameTarget = null }) { Text("取消") } })
    }
    // v0.7.104 P3 处置确认：「已处理」必须三选一声明处置方式才关账，动作留痕落 purify_disposed.json
    //（原「已处理」与「撤销」同码，闭环名不符实）。改名成功走原对话框自动关账，不经此处。
    disposeTarget?.let { e ->
        fun closeDisposed(action: String) {
            ledger.removeAll { it.path == e.path }; saveLedger(); disposeTarget = null
            runCatching {
                val f = java.io.File(ctx.filesDir, "purify_disposed.json")
                val arr = org.json.JSONArray(f.takeIf { it.exists() }?.readText() ?: "[]")
                arr.put(org.json.JSONObject().put("path", e.path).put("action", action)
                    .put("ts", System.currentTimeMillis()))
                f.writeText(arr.toString())
            }
            Toast.makeText(ctx, "已关账（${when (action) { "rename" -> "改名处置"; "delete" -> "网盘已删除"; else -> "确认保留·留痕" }}）",
                Toast.LENGTH_SHORT).show()
        }
        AlertDialog(onDismissRequest = { disposeTarget = null },
            title = { Text("处置确认（已处理）") },
            text = {
                Column {
                    Text(e.path.trimEnd('/').substringAfterLast('/'), fontSize = 12.sp, fontWeight = FontWeight.Medium)
                    Text("声明这项是怎么处置的，再关账：", fontSize = 10.5.sp, color = Color(0xFF6B6552), modifier = Modifier.padding(top = 4.dp))
                }
            },
            confirmButton = {
                Column {
                    TextButton(onClick = { closeDisposed("rename") }) { Text("已改名处置 · 关账", fontSize = 11.5.sp) }
                    TextButton(onClick = { closeDisposed("delete") }) { Text("已在网盘删除 · 关账", fontSize = 11.5.sp) }
                    TextButton(onClick = { closeDisposed("keep") }) { Text("确认保留 · 关账（留痕）", fontSize = 11.5.sp) }
                }
            },
            dismissButton = { TextButton(onClick = { disposeTarget = null }) { Text("取消") } })
    }
    // v0.7.102 黑名单库（第 3 步净化）：查看 / 移除 / 清空；命中项列清单时已被拦截
    if (blacklistOpen) {
        AlertDialog(onDismissRequest = { blacklistOpen = false },
            title = { Text("黑名单库（${blacklistItems.size} 条）") },
            text = {
                Column(Modifier.heightIn(max = 300.dp).verticalScroll(rememberScrollState())) {
                    if (blacklistItems.isEmpty()) Text("（空）列入后，清单阶段命中同名的文件自动拦截，不再出现在清单内", fontSize = 11.sp, color = Color.Gray)
                    blacklistItems.forEach { bn ->
                        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                            Text(bn, fontSize = 12.sp, modifier = Modifier.weight(1f), maxLines = 2, overflow = TextOverflow.Ellipsis)
                            TextButton(onClick = {
                                scope.launch {
                                    withContext(Dispatchers.IO) { PythonBridge.call("pan_shim", "cmd_blacklist", "remove", bn) }
                                    loadBlacklist()
                                }
                            }) { Text("移除", fontSize = 10.5.sp) }
                        }
                    }
                }
            },
            confirmButton = {
                TextButton(onClick = {
                    scope.launch {
                        withContext(Dispatchers.IO) { PythonBridge.call("pan_shim", "cmd_blacklist", "clear") }
                        loadBlacklist()
                    }
                }) { Text("清空") }
            },
            dismissButton = { TextButton(onClick = { blacklistOpen = false }) { Text("关闭") } })
    }
    // v0.7.95 文件清单：三档判定 + 勾选（默认 exclude 不勾，可手动勾回）
    if (cleanOpen) {
        PurifyCleanDialog(
            title = cleanTitle, items = cleanItems, busy = cleanBusy,
            onToggle = { idx ->
                cleanItems = cleanItems.mapIndexed { i, ci ->
                    if (i == idx) ci.copy(checked = !ci.checked) else ci
                }
            },
            onCancel = { if (!cleanBusy) cleanOpen = false },
            onConfirm = { fids -> savePicked(cleanItems.filter { it.fid in fids.toSet() }) },
        )
    }
    // v0.7.94 单条转存确认：把「转哪一条、只转这一条」说清楚，避免误触整批入盘
    pendingSave?.let { r ->
        AlertDialog(
            onDismissRequest = { pendingSave = null },
            title = { Text("转存这一条？") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text(r.name.ifBlank { "未取到名称" }, fontWeight = FontWeight.Bold)
                    Text(r.url, fontSize = 11.5.sp, color = Color(0xFF6B6552))
                    Text("只转这一条，不会把整批存进你的网盘。", fontSize = 11.5.sp,
                        color = Color(0xFF6B6552))
                }
            },
            confirmButton = {
                TextButton(onClick = { val t = r; pendingSave = null; saveOne(t) }) { Text("转存") }
            },
            dismissButton = {
                TextButton(onClick = { pendingSave = null }) { Text("取消") }
            },
        )
    }
    if (undoConfirm) {
        val t = lastTransfer
        AlertDialog(
            onDismissRequest = { if (!undoBusy) undoConfirm = false },
            title = { Text("撤销本批暂存？") },
            text = {
                Text("只删除「${t?.stageName ?: "本批次"}」这个暂存目录（含刚转存的文件）。" +
                    "不会按名字搜索，不会动你网盘里的其它文件。此操作不可恢复。")
            },
            confirmButton = {
                TextButton(enabled = !undoBusy, onClick = {
                    val batchId = t?.batchId ?: ""
                    val plat = t?.let { platformOfLink(link) } ?: ""
                    undoConfirm = false
                    if (batchId.isBlank()) return@TextButton
                    undoBusy = true
                    scope.launch {
                        val raw = withContext(Dispatchers.IO) {
                            PythonBridge.call("transfer_clean", "undo_batch", batchId, plat)
                        }
                        undoBusy = false
                        val o = parseCleanTransfer((raw as? OpResult.Ok)?.data ?: "")
                        val ok = raw is OpResult.Ok && runCatching {
                            JSONObject(raw.data).optBoolean("ok")
                        }.getOrDefault(false)
                        Toast.makeText(ctx, if (ok) "本批暂存已撤销" else "撤销失败：${o?.error ?: (raw as? OpResult.Err)?.reason ?: "未知原因"}",
                            Toast.LENGTH_LONG).show()
                        if (ok) lastTransfer = null
                    }
                }) { Text(if (undoBusy) "撤销中..." else "确认撤销", color = BAD) }
            },
            dismissButton = { TextButton(enabled = !undoBusy, onClick = { undoConfirm = false }) { Text("取消") } },
        )
    }
    if (showReport) {
        AlertDialog(
            onDismissRequest = { showReport = false },
            title = { Text("处理结果") },
            text = {
                Column {
                    TabRow(selectedTabIndex = reportTab) {
                        Tab(selected = reportTab == 0, onClick = { reportTab = 0 }, text = { Text("处理好的文件") })
                        Tab(selected = reportTab == 1, onClick = { reportTab = 1 }, text = { Text("处理日志") })
                    }
                    Spacer(Modifier.height(10.dp))
                    val body = if (reportTab == 0) fileReport else logReport
                    Text(body, style = MaterialTheme.typography.bodySmall,
                        modifier = Modifier.verticalScroll(rememberScrollState()))
                }
            },
            confirmButton = { TextButton(onClick = { showReport = false }) { Text("关闭") } }
        )
    }
}

// ── P0 链接下载技能（参考实现同源六环）：统一入口 + 只搬不造 + 双轨落盘对齐中台 ────────
/** 六环工序卡：E1–E6 对齐标准下载机制；四态 PASS/FAIL/UNKNOWN/READY 不折叠（B-02）。
 *  anchor 是对应源码落点（G0 取证），既是 P2 探针位也是「哪一环红去参考实现哪修」的路标。 */
private data class DlStage(val code: String, val title: String, val anchor: String,
                           val state: String = "READY", val detail: String = "")

/**
 * P0 统一入口二级页：贴任意网盘分享链接 → 自动识别 → 走下载六环（复用 PanDownload.parse/resolve/submit）→
 * 落公共 Download/ + 中台 history_download.jsonl（HistoryBody 零改自动可见）。
 * E4 原生引擎 native（v0.7.26 照搬 so+dex / v0.7.30 接真下载）：create→submit→query→destroy，native 直接写文件；
 * capabilities 真探测三态，下载失败带 cause 不假绿（不再 Python 兜底）。
 */
@Composable
private fun LinkDownloadScreen(onBack: () -> Unit) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    var linkText by remember { mutableStateOf("") }
    var guestMode by remember { mutableStateOf(true) }   // 默认游客（参考实现 __pugs，无需登录）
    var busy by remember { mutableStateOf(false) }
    var submitted by remember { mutableStateOf("") }
    val stageLabels = listOf(
        "E1" to "解析分享", "E2" to "会话/列目录", "E3" to "取链三态",
        "E4" to "下载引擎", "E5" to "落盘校验", "E6" to "中台历史"
    )
    val anchors = listOf(
        "ShareLinkParser.kt:41/87", "ShareResolveRepository.kt:29-30",
        "ShareResolveRepository.kt:45-75", "原生引擎(native create→submit→query)",
        "DownloadSaver.kt:134/152", "HistoryStore('download')"
    )
    var stages by remember {
        mutableStateOf(stageLabels.mapIndexed { i, (c, t) -> DlStage(c, t, anchors[i]) })
    }
    fun setStage(i: Int, state: String, detail: String) {
        stages = stages.toMutableList().also { it[i] = it[i].copy(state = state, detail = detail) }
    }
    fun run() {
        if (linkText.isBlank()) { Toast.makeText(ctx, "请先贴入分享链接", Toast.LENGTH_SHORT).show(); return }
        submitted = ""
        stages = stageLabels.mapIndexed { i, (c, t) -> DlStage(c, t, anchors[i]) }
        busy = true
        val text = linkText.trim()
        val mode = if (guestMode) PanDownload.Mode.GUEST else PanDownload.Mode.LOGIN
        scope.launch {
            // E1 解析（参考实现 ShareLinkParser / 我方 pan_shim.cmd_pan_parse）
            val parsed = withContext(Dispatchers.IO) { PanDownload.parse(text) }
            when (parsed) {
                is OpResult.Ok -> setStage(0, "PASS", "平台=${parsed.data.platform} id=${parsed.data.shareId}")
                is OpResult.Err -> { setStage(0, "FAIL", parsed.reason); busy = false; return@launch }
                is OpResult.Unknown -> { setStage(0, "UNKNOWN", parsed.reason); busy = false; return@launch }
            }
            // E3 取链三态（参考实现游客/登录/转存 / 我方 cmd_pan_resolve）
            val dl = withContext(Dispatchers.IO) { PanDownload.resolve(parsed.data, mode) }
            // E2 会话/列目录：与 E3 同一次 resolve 的串联步骤，按结果反推三态（v0.7.24，不再写死 UNKNOWN）
            val (e2State, e2Detail) = PanDownload.sessionState(dl, mode)
            setStage(1, e2State, e2Detail)
            when (dl) {
                is OpResult.Ok -> setStage(2, "PASS", "模式=${mode.name} size=${dl.data.size}")
                is OpResult.Err -> { setStage(2, "FAIL", dl.reason); busy = false; return@launch }
                is OpResult.Unknown -> { setStage(2, "UNKNOWN", dl.reason); busy = false; return@launch }
            }
            // E4 引擎：按标准重建 so+dex（v0.7.26），v0.7.30 起真下载（create→submit→query→destroy）
            val nativeState = withContext(Dispatchers.IO) { TurboDlNative.init(ctx) }
            setStage(3, nativeState.name,
                "${TurboDlNative.detail()}；真下载走 原生引擎 native（失败三态带 cause，不再 Python 兜底）")
            // E5+E6 落盘 + 中台历史（PanDownload.submit engine=TURBODL → DownloadService → HistoryStore）
            // v0.7.33：文件名取云盘真实名（detail file_name），空才回退 shareId——旧版用 hash 落盘致格式 */*
            val saveName = dl.data.name.ifBlank { parsed.data.shareId }
            val sub = withContext(Dispatchers.IO) {
                PanDownload.submit(ctx, dl.data, saveName, text, PanDownload.Engine.TURBODL)
            }
            when (sub) {
                is OpResult.Ok -> {
                    setStage(4, "PASS", "已入私有 cache，完成由 DownloadService 落公共 Download/")
                    setStage(5, "PASS", "history_download.jsonl id=${sub.data.take(18)}…")
                    submitted = "已提交下载，可在中台「下载历史」查看进度"
                }
                is OpResult.Err -> { setStage(5, "FAIL", sub.reason) }
                is OpResult.Unknown -> { setStage(5, "UNKNOWN", sub.reason) }
            }
            busy = false
        }
    }
    PageNavBack(onBack)
    // MO-12：滚动交 AppShell 外层 pageScroll，内层禁套 verticalScroll（否则 infinity max height 崩溃）
    Column(Modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("链接下载", style = MaterialTheme.typography.titleLarge, color = CRYSTAL_PRIMARY)
        InfoHint("统一入口 · 贴任意网盘分享链接自动识别；下载六环，哪环红去对应源码对应行修")
        PanelCard(Modifier.fillMaxWidth()) {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Text("分享链接", style = MaterialTheme.typography.titleSmall, color = CRYSTAL_PRIMARY)
                OutlinedTextField(value = linkText, onValueChange = { linkText = it },
                    placeholder = { Text("https://pan.quark.cn/s/...") }, modifier = Modifier.fillMaxWidth(),
                    minLines = 2, maxLines = 3)
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Switch(checked = guestMode, onCheckedChange = { guestMode = it }, enabled = !busy)
                    Spacer(Modifier.width(6.dp))
                    Text("游客取链（无需登录，参考实现 __pugs；大文件请关掉走登录态）",
                        style = MaterialTheme.typography.bodySmall)
                }
                CrystalButton(if (busy) "处理中..." else "开始下载（真）", { run() },
                    Modifier.fillMaxWidth(), enabled = !busy)
                if (submitted.isNotBlank()) Text(submitted, color = OK, style = MaterialTheme.typography.bodySmall)
            }
        }
        stages.forEach { s ->
            PanelCard(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(14.dp)) {
                    val c = when (s.state) { "PASS" -> OK; "FAIL" -> BAD; "UNKNOWN" -> WARN; else -> Color.Gray }
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("${s.code} ${s.title}", Modifier.weight(1f), fontWeight = FontWeight.Medium)
                        Text(s.state, color = c, fontSize = 12.sp, fontWeight = FontWeight.Bold)
                    }
                    Text("锚点：${s.anchor}", style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                    if (s.detail.isNotBlank()) Text(s.detail, style = MaterialTheme.typography.bodySmall, color = c)
                }
            }
        }
        InfoHint("文件落公共 Download/ 目录 · 记录落中台下载历史；E4 原生引擎 native 从参考实现重建，真下载走 native，失败三态带 cause")
    }
}

// ── 违禁词检测：一条龙五步（整理→载入词库→分层扫描→命中判定→生成报告）────────
/** 工坊二级页：粘贴文案 → 公开词库分层扫描 → 命中/干净/无法判定三态 → 报告复制。
 *  与云盘净化同构：粘贴即跑、结果绑定「输入 hash + 词库版本」防串、词读自 assets/SP 真源。 */
@Composable
private fun WordCheckScreen(onBack: () -> Unit) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    val platforms = listOf("微信公众号", "小红书", "抖音")
    var platform by remember { mutableStateOf(platforms[0]) }
    var mode by remember { mutableStateOf(0) }   // 0=粘贴文本；1=粘贴链接（抓正文后检测）
    var text by remember { mutableStateOf("") }
    var detectedText by remember { mutableStateOf("") }  // 实际检测正文（文本模式=输入；链接模式=抓到的正文）
    var linkTitle by remember { mutableStateOf("") }
    var fetchNote by remember { mutableStateOf("") }
    var result by remember { mutableStateOf<WordCheckEngine.Result?>(null) }
    var rangeNote by remember { mutableStateOf("词库载入中…") }
    var busy by remember { mutableStateOf(false) }
    var boundKey by remember { mutableStateOf("") }   // 防串：hash|platform|version|mode
    var rules by remember { mutableStateOf<WordCheckEngine.RuleSet?>(null) }
    var fallback by remember { mutableStateOf(true) }

    // 进入页面：后台检查词库更新 + 载入（公开仓免 token；失败用底座，标 fallback）
    LaunchedEffect(Unit) {
        busy = true
        withContext(Dispatchers.IO) { WordCheckClient.checkUpdate(ctx) }
        val (rs, isCache) = withContext(Dispatchers.IO) { WordCheckClient.loadRules(ctx) }
        rules = rs
        fallback = !isCache || WordCheckClient.needsUpdateHint(ctx)
        rangeNote = "词库 v${rs.version} · ${rs.entries.size} 词 · ${if (isCache) "本地缓存" else "包内底座"}${if (fallback) "（未取到最新，非官方全量）" else "（已更新）"}"
        busy = false
    }

    /** 文本模式直接检测；链接模式先抓正文（异步），抓取失败记「无法判定」不伪造结论。 */
    fun recompute(input: String, plat: String, m: Int, rs: WordCheckEngine.RuleSet) {
        val key = "$m|${WordCheckEngine.hash(input)}|$plat|${rs.version}"
        if (key == boundKey) return
        boundKey = key
        result = null
        if (input.isBlank()) { detectedText = ""; fetchNote = ""; return }
        if (m == 0) {
            detectedText = input
            fetchNote = ""
            result = WordCheckEngine.check(input, plat, rs, fallback)
        } else {
            detectedText = ""
            linkTitle = ""
            fetchNote = "正在抓取链接正文…"
            scope.launch {
                val fetched = LinkContentFetcher.fetch(input)
                if (fetched.isSuccess) {
                    val f = fetched.getOrThrow()
                    detectedText = f.text
                    linkTitle = f.title
                    fetchNote = "已抓取正文：${f.title.take(30)} · ${f.text.length} 字"
                    result = WordCheckEngine.check(f.text, plat, rs, fallback)
                } else {
                    val reason = fetched.exceptionOrNull()?.message ?: "未知原因"
                    fetchNote = "无法判定：链接正文抓取失败（$reason）"
                    result = WordCheckEngine.Result(WordCheckEngine.Verdict.UNKNOWN, emptyList(), 0, rs.version, fallback)
                }
            }
        }
    }

    /** 重新检测：清 boundKey 强制重算 */
    fun forceRecompute() {
        rules?.let { boundKey = ""; recompute(text, platform, mode, it) }
            ?: Toast.makeText(ctx, "词库尚未载入完成", Toast.LENGTH_SHORT).show()
    }

    PageNavBack(onBack)
    // 滚动交 AppShell 外层 pageScroll：内层再套 verticalScroll 会拿到 infinity max height 崩溃（MO-12 复发根治）
    Column(Modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text("◀ 返回", fontSize = 12.sp, color = CRYSTAL_PRIMARY, modifier = Modifier.clickable(onClick = onBack))
            Spacer(Modifier.width(10.dp))
            Text("违禁词检测", style = MaterialTheme.typography.titleLarge, color = CRYSTAL_PRIMARY)
        }
        // 输入区
        PanelCard(Modifier.fillMaxWidth()) {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Text("输入方式", style = MaterialTheme.typography.labelSmall, color = Color.Gray)
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    listOf("粘贴文本", "粘贴链接").forEachIndexed { idx, label ->
                        val sel = idx == mode
                        Box(Modifier.clickable {
                            mode = idx; boundKey = ""
                            detectedText = ""; result = null
                            if (idx == 1 && !text.isBlank()) rules?.let { recompute(text, platform, 1, it) }
                        }.clip(RoundedCornerShape(16.dp))
                            .background(if (sel) CRYSTAL_PRIMARY else Color(0xFFEEE9DD))
                            .padding(horizontal = 12.dp, vertical = 6.dp)) {
                            Text(label, fontSize = 12.sp, color = if (sel) Color.White else Color(0xFF6B6552))
                        }
                    }
                }
                OutlinedTextField(value = text, onValueChange = { v ->
                    text = v
                    rules?.let { recompute(v, platform, mode, it) }   // 粘贴即跑：文本直接算；链接抓正文后算
                }, placeholder = { Text(if (mode == 0) "粘贴公众号/小红书/抖音文案，自动去 Markdown 符号"
                                        else "粘贴文章链接（公众号/网页），自动抓正文检测") },
                    modifier = Modifier.fillMaxWidth(), minLines = 3, maxLines = 7)
                if (fetchNote.isNotBlank())
                    Text(fetchNote, style = MaterialTheme.typography.bodySmall,
                        color = if (fetchNote.startsWith("无法判定")) WARN else Color(0xFF6B6552))
                Text("平台（导流/诱导严格度不同）", style = MaterialTheme.typography.labelSmall, color = Color.Gray)
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    platforms.forEach { p ->
                        val sel = p == platform
                        Box(Modifier.clickable {
                            platform = p
                            rules?.let { recompute(text, p, mode, it) }
                        }.clip(RoundedCornerShape(16.dp))
                            .background(if (sel) CRYSTAL_PRIMARY else Color(0xFFEEE9DD))
                            .padding(horizontal = 12.dp, vertical = 6.dp)) {
                            Text(p, fontSize = 12.sp, color = if (sel) Color.White else Color(0xFF6B6552))
                        }
                    }
                }
                CrystalButton("重新检测", { forceRecompute() }, Modifier.fillMaxWidth(), enabled = !busy)
            }
        }
        InfoHint(rangeNote)
        // 五步结果卡
        val steps = listOf(
            "① 整理文案" to if (detectedText.isBlank()) (if (text.isBlank()) "待输入" else "抓取正文中/失败")
                else "${if (mode == 1) "链接正文" else "粘贴文本"} · 去符号后 ${WordCheckEngine.stripMarkdown(detectedText).length} 字",
            "② 载入词库" to if (rules == null) "载入中/失败" else "L1–L4 分层 · ${rules!!.entries.size} 词",
            "③ 分层扫描" to if (result == null) "待扫描" else "极限词/功效/导流/诱导 + 变体还原",
            "④ 命中判定" to when (result?.verdict) {
                WordCheckEngine.Verdict.HIT -> "命中 ${result!!.hits.size} 处"
                WordCheckEngine.Verdict.CLEAN -> "范围内未命中"
                WordCheckEngine.Verdict.UNKNOWN -> "无法判定"
                null -> "待判定"
            },
            "⑤ 生成报告" to if (result == null) "待生成" else "可复制 · 含上下文与改写建议",
        )
        steps.forEachIndexed { idx, (label, detail) ->
            PanelCard(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(14.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(label, Modifier.weight(1f))
                        val stateColor = when {
                            idx == 3 && result?.verdict == WordCheckEngine.Verdict.HIT -> BAD
                            idx == 3 && result?.verdict == WordCheckEngine.Verdict.CLEAN -> OK
                            idx == 3 && result?.verdict == WordCheckEngine.Verdict.UNKNOWN -> WARN
                            idx == 1 && rules == null -> WARN
                            detail.startsWith("待") || detail.contains("载入中") -> Color.Gray
                            else -> OK
                        }
                        Text(if (idx == 3) "完成" else if (detail.startsWith("待") || detail.contains("载入中")) "待处理" else "完成",
                            color = stateColor, fontSize = 13.sp, fontWeight = FontWeight.Medium)
                    }
                    Text(detail, style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                }
            }
        }
        // 命中明细
        result?.let { r ->
            if (r.hits.isNotEmpty()) {
                Text("命中明细（红色为必改）", style = MaterialTheme.typography.titleSmall, color = BAD)
                r.hits.forEach { h ->
                    PanelCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(12.dp)) {
                            Row {
                                Text("[${h.layer}]", color = BAD, fontSize = 13.sp, fontWeight = FontWeight.Bold)
                                Spacer(Modifier.width(6.dp))
                                Text(h.word, fontSize = 14.sp, fontWeight = FontWeight.Bold)
                                if (h.matched != h.word) Text("（原文：${h.matched}）", fontSize = 12.sp, color = Color.Gray)
                            }
                            Text("建议：${h.suggest}", style = MaterialTheme.typography.bodySmall, color = Color(0xFF6B6552))
                            if (h.context.isNotBlank()) Text("上下文：${h.context}", style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                        }
                    }
                }
            }
            if (r.verdict == WordCheckEngine.Verdict.CLEAN)
                InfoHint("公开词库范围内未命中。官方从未公布全量词表，本文本非官方全量结论。")
            if (r.verdict == WordCheckEngine.Verdict.UNKNOWN)
                InfoHint("检测过程异常，无法判定。请重试或检查词库。")
            CrystalButton("复制检测报告", {
                val cm = ctx.getSystemService(Context.CLIPBOARD_SERVICE) as? ClipboardManager
                cm?.setPrimaryClip(ClipData.newPlainText("违禁词检测报告", WordCheckEngine.report(detectedText, r, platform)))
                Toast.makeText(ctx, "报告已复制", Toast.LENGTH_SHORT).show()
            }, Modifier.fillMaxWidth())
        }
    }
}

/** 源头采料二级页：全类目采料流水线。滚动交 AppShell 外层 pageScroll，禁止内层 verticalScroll（MO-12 根治）。 */
@Composable
private fun SourceHarvestScreen(onBack: () -> Unit) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    var rs by remember { mutableStateOf<SourceHarvestEngine.RuleSet?>(null) }
    var ruleNote by remember { mutableStateOf("源清单载入中…") }
    var fallback by remember { mutableStateOf(true) }
    var query by remember { mutableStateOf("") }
    var tab by remember { mutableStateOf("all") }
    var running by remember { mutableStateOf(false) }
    var result by remember { mutableStateOf<SourceHarvestEngine.HarvestResult?>(null) }
    var bound by remember { mutableStateOf("") }
    // 源健康真源：采料写回的 SharedPreferences 台账；未采样标「未采样」，不伪造失效
    var healthTick by remember { mutableStateOf(0) }
    val health = remember(healthTick) { SourceHealthStore.all(ctx) }
    var srcExpanded by remember { mutableStateOf(false) }
    var stepsExpanded by remember { mutableStateOf(false) }   // 五步明细默认折叠，点「详情」才展开
    // 四 tab 抽屉 + 我的源 + 选网盘 + 选类目（教育资源三步）
    var drawer by remember { mutableStateOf("") }   // "" / "src" / "detail" / "pan" / "edu"
    var mySources by remember { mutableStateOf<List<SourceHarvestEngine.SourceConfig>>(emptyList()) }
    var disabledBuiltin by remember { mutableStateOf<Set<String>>(emptySet()) }
    var showAdd by remember { mutableStateOf(false) }
    // 选网盘：默认全选，可取消/恢复；结果按链接域名本地过滤
    val allPans = listOf("夸克" to "quark.cn", "百度" to "baidu.com", "UC" to "uc.cn",
        "115" to "115.com", "迅雷" to "xunlei.com", "阿里" to "alipan.com", "其他" to "__other__")
    var selPans by remember { mutableStateOf<Set<String>>(allPans.map { it.first }.toSet()) }
    // 选类目：教育资源三步（年级→学科→版本）
    var eduGrade by remember { mutableStateOf("") }
    var eduSubject by remember { mutableStateOf("") }
    var eduVersion by remember { mutableStateOf("") }
    var eduKw by remember { mutableStateOf("") }
    fun panOf(link: String): String {
        if (link.isBlank()) return "其他"
        return allPans.firstOrNull { it.second != "__other__" && link.contains(it.second) }?.first ?: "其他"
    }
    fun healthState(id: String): Pair<String, Color> {
        val s = health[id] ?: return "未采样" to Color.Gray
        val now = System.currentTimeMillis()
        if (s.fail > s.ok && now - s.lastFailTs < 24L * 3600 * 1000) return "异常·已降权" to BAD
        if (s.ok == 0) return "未采样" to Color.Gray
        if (now - s.lastOkTs >= 24L * 3600 * 1000) return "久未更新" to WARN
        return "正常·今天" to OK
    }

    // 进入：后台检查源清单更新（公开仓免 token）+ 载入；失败用底座标 fallback
    LaunchedEffect(Unit) {
        withContext(Dispatchers.IO) { SourceHarvestClient.checkUpdate(ctx) }
        val (rules, isCache) = withContext(Dispatchers.IO) { SourceHarvestClient.loadRules(ctx) }
        rs = rules
        fallback = !isCache || SourceHarvestClient.needsUpdateHint(ctx)
        ruleNote = "源清单 v${rules.version} · ${rules.sources.size} 源 / ${rules.categories.size} 类目 · " +
            "${if (isCache) "本地缓存" else "包内底座"}${if (fallback) "（未取到最新）" else "（已更新）"}"
        mySources = withContext(Dispatchers.IO) { MySourcesStore.all(ctx) }
        disabledBuiltin = withContext(Dispatchers.IO) { MySourcesStore.disabledBuiltin(ctx) }
        healthTick++
    }

    fun run(q: String, cat: String) {
        val base = rs ?: run { Toast.makeText(ctx, "源清单尚未载入完成", Toast.LENGTH_SHORT).show(); return }
        // 内置源剔除已停用的 + 合并我的源（同结构 SourceConfig，天然参与搜索/去重/健康台账）
        val builtin = base.sources.filterNot { it.id in disabledBuiltin }
        val enabledMine = mySources.filter { it.enabled }
        val rules = base.copy(sources = builtin + enabledMine)
        val rewritten = SourceHarvestEngine.rewriteQuery(q.trim(), rules.syn)
        val key = "$cat|$rewritten|${rules.version}|${mySources.map { "${it.id}:${it.enabled}" }.hashCode()}|${disabledBuiltin.hashCode()}"
        if (key == bound && result != null) return
        bound = key
        running = true
        result = null
        scope.launch {
            val r = withContext(Dispatchers.IO) { SourceHarvestEngine.harvest(rules, rewritten, cat, ctx) }
            result = r
            running = false
            healthTick++   // 采料写回台账后刷新源状态灯
        }
    }

    // !类目快捷语法：输入 !书/!盘 等命中类目则切 Tab 并剥掉前缀
    fun onQueryChange(v: String) {
        query = v
        val hit = rs?.categories?.firstOrNull { it.shortcut.isNotBlank() && v.trimStart().startsWith(it.shortcut) }
        if (hit != null) {
            tab = hit.id
            query = v.trimStart().removePrefix(hit.shortcut).trimStart()
        }
    }

    // 类目 id → 显示名（函数级，供输入区/流水卡/结果分栏共用）
    fun catName(id: String) = if (id == "all") "全部" else rs?.categories?.firstOrNull { it.id == id }?.name ?: id

    PageNavBack(onBack)
    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text("◀ 返回", fontSize = 12.sp, color = CRYSTAL_PRIMARY, modifier = Modifier.clickable(onClick = onBack))
            Spacer(Modifier.width(10.dp))
            Text("源头采料", style = MaterialTheme.typography.titleLarge, color = CRYSTAL_PRIMARY)
        }
        Text("聚合公开网盘搜索 · 只给链接，不托管不下载", fontSize = 11.sp, color = Color.Gray)

        // 主角：搜索框，常驻，永远在四个抽屉上方
        PanelCard(Modifier.fillMaxWidth()) {
            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                OutlinedTextField(value = query, onValueChange = { onQueryChange(it) },
                    placeholder = { Text("如：五年级数学 / 三体 / 机器学习") },
                    modifier = Modifier.fillMaxWidth(), singleLine = true)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    CrystalButton(if (running) "搜索中…" else "开始采料", { run(query, tab) },
                        Modifier.weight(1f), enabled = !running)
                    CrystalButton("热榜", { onQueryChange(""); run("", "info") },
                        Modifier.weight(0.5f), enabled = !running)
                }
            }
        }

        // 搜索框上方四个抽屉 tab：源清单 / 详情(5步) / 选网盘 / 选类目
        val builtinSrc = rs?.sources ?: emptyList()
        val abnormal = builtinSrc.count { it.id !in disabledBuiltin && healthState(it.id).first.startsWith("异常") }
        val tabItems = listOf(
            "src" to "源清单 ${builtinSrc.size + mySources.size}",
            "detail" to "详情(5步)",
            "pan" to "选网盘 ${selPans.size}/${allPans.size}",
            "edu" to "选类目" + if (eduGrade.isNotBlank() || eduSubject.isNotBlank() || eduVersion.isNotBlank()) " ·已选" else "",
        )
        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            tabItems.forEach { (id, label) ->
                val sel = drawer == id
                Box(Modifier.clickable { drawer = if (sel) "" else id }.clip(RoundedCornerShape(14.dp))
                    .background(if (sel) CRYSTAL_PRIMARY else Color(0xFFEEF0F5))
                    .padding(horizontal = 10.dp, vertical = 6.dp)) {
                    Text(label + if (id == "src" && abnormal > 0) " ⚠$abnormal" else "",
                        fontSize = 11.sp, color = if (sel) Color.White else Color(0xFF6B6552))
                }
            }
        }

        // ── 抽屉① 源清单：内置源（只读可停用）+ 我的源（增删改）──
        if (drawer == "src") {
            PanelCard(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text("内置源（只读，可停用；更新清单不覆盖停用状态）", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = CRYSTAL_PRIMARY)
                    builtinSrc.forEach { s ->
                        val (tag, c) = healthState(s.id)
                        val off = s.id in disabledBuiltin
                        Row(Modifier.fillMaxWidth().clickable {
                            disabledBuiltin = MySourcesStore.toggleBuiltin(ctx, s.id)
                        }.padding(vertical = 3.dp), verticalAlignment = Alignment.CenterVertically) {
                            Box(Modifier.width(8.dp).height(8.dp).clip(RoundedCornerShape(4.dp))
                                .background(if (off) Color.Gray else c))
                            Spacer(Modifier.width(8.dp))
                            Text(if (off) "⊘ " else "● ", fontSize = 11.sp, color = if (off) Color.Gray else OK)
                            Text(s.name, fontSize = 12.sp, modifier = Modifier.weight(1f), maxLines = 1,
                                color = if (off) Color.Gray else Color.Unspecified)
                            Text(if (off) "已停用·点启用" else tag, fontSize = 10.5.sp, color = if (off) Color.Gray else c)
                        }
                    }
                    Spacer(Modifier.height(4.dp))
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("我的源（${mySources.size}）", fontSize = 12.sp, fontWeight = FontWeight.Bold,
                            color = CRYSTAL_PRIMARY, modifier = Modifier.weight(1f))
                        Text("+ 添加源", fontSize = 12.sp, color = CRYSTAL_PRIMARY,
                            modifier = Modifier.clickable { showAdd = true })
                    }
                    if (mySources.isEmpty()) Text("还没有自己的源。点「+ 添加源」粘一个网址，探测能解析才会保存。",
                        fontSize = 11.sp, color = Color.Gray)
                    mySources.forEach { s ->
                        val (tag, c) = healthState(s.id)
                        Row(Modifier.fillMaxWidth().padding(vertical = 3.dp), verticalAlignment = Alignment.CenterVertically) {
                            Box(Modifier.width(8.dp).height(8.dp).clip(RoundedCornerShape(4.dp))
                                .background(if (!s.enabled) Color.Gray else c))
                            Spacer(Modifier.width(8.dp))
                            Text(s.name, fontSize = 12.sp, modifier = Modifier.weight(1f), maxLines = 1,
                                color = if (s.enabled) Color.Unspecified else Color.Gray)
                            Text(if (s.enabled) tag else "已停用", fontSize = 10.5.sp, color = if (s.enabled) c else Color.Gray)
                            Spacer(Modifier.width(6.dp))
                            Text("启/停", fontSize = 10.5.sp, color = CRYSTAL_PRIMARY, modifier = Modifier.clickable {
                                MySourcesStore.toggle(ctx, s.id)
                                mySources = MySourcesStore.all(ctx)
                            })
                            Spacer(Modifier.width(6.dp))
                            Text("删", fontSize = 10.5.sp, color = BAD, modifier = Modifier.clickable {
                                MySourcesStore.remove(ctx, s.id)
                                mySources = MySourcesStore.all(ctx)
                                Toast.makeText(ctx, "已删除「${s.name}」", Toast.LENGTH_SHORT).show()
                            })
                        }
                    }
                }
            }
        }

        // ── 抽屉② 详情(5步)：采料进度/明细，读真字段 ──
        if (drawer == "detail") {
            val targets = builtinSrc.count { s -> s.id !in disabledBuiltin && s.enabled } + mySources.count { it.enabled }
            Text("载入 ${builtinSrc.size + mySources.size} 源 → 筛选 $targets 启用 → 并发拉取 → RRF 融合三层去重 → 结果分栏",
                fontSize = 11.sp, color = Color.Gray)
            result?.let { r0 ->
                val okSrc = r0.perSource.count { it.state == SourceHarvestEngine.State.OK }
                val emptySrc = r0.perSource.count { it.state == SourceHarvestEngine.State.EMPTY }
                Text("上次：${r0.perSource.size} 源响应 · 命中 $okSrc / 无结果 $emptySrc / 无法判定 ${r0.unknownCount} · ${r0.items.size} 条",
                    fontSize = 11.sp, color = OK)
            } ?: Text("还没有采料记录，点「开始采料」跑一次", fontSize = 11.sp, color = Color.Gray)
        }

        // ── 抽屉③ 选网盘：默认全选，可取消/恢复；结果按域名过滤 ──
        if (drawer == "pan") {
            PanelCard(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(12.dp)) {
                    Row {
                        Text("全部网盘", fontSize = 12.sp, color = CRYSTAL_PRIMARY,
                            modifier = Modifier.clickable { selPans = allPans.map { it.first }.toSet() })
                        Spacer(Modifier.width(12.dp))
                        Text("清空", fontSize = 12.sp, color = Color.Gray,
                            modifier = Modifier.clickable { selPans = emptySet() })
                    }
                    Spacer(Modifier.height(6.dp))
                    allPans.forEach { (label, _) ->
                        val on = label in selPans
                        Row(Modifier.fillMaxWidth().clickable {
                            selPans = if (on) selPans - label else selPans + label
                        }.padding(vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                            Box(Modifier.width(18.dp).height(18.dp).clip(RoundedCornerShape(4.dp))
                                .background(if (on) CRYSTAL_PRIMARY else Color(0xFFEEF0F5)),
                                contentAlignment = Alignment.Center) {
                                if (on) Text("✓", fontSize = 12.sp, color = Color.White)
                            }
                            Spacer(Modifier.width(8.dp))
                            Text(label, fontSize = 12.sp)
                        }
                    }
                    Text("结果只显示勾选网盘的链接（本地过滤，不额外请求）", fontSize = 10.sp, color = Color.Gray)
                }
            }
        }

        // ── 抽屉④ 选类目：照教材站三步式（年级→科目→版本）+ 关键词搜索，教材快照本地筛 ──
        if (drawer == "edu") {
            @OptIn(ExperimentalLayoutApi::class)
            PanelCard(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text("教育资源 · 教材快照本地筛（${EduCatalog.load(ctx).size} 条，不联网）",
                        fontSize = 12.sp, fontWeight = FontWeight.Bold, color = CRYSTAL_PRIMARY)
                    @Composable
                    fun stepRow(title: String, opts: List<String>, cur: String, onPick: (String) -> Unit) {
                        Text(title, fontSize = 12.sp, fontWeight = FontWeight.Medium, color = Color(0xFF3B3B3B))
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(7.dp),
                            verticalArrangement = Arrangement.spacedBy(7.dp)) {
                            listOf("").plus(opts).forEach { v ->
                                val sel2 = v == cur
                                Box(Modifier.clickable { onPick(v) }.clip(RoundedCornerShape(10.dp))
                                    .border(1.dp, if (sel2) CRYSTAL_PRIMARY else Color(0xFFE2E5EC), RoundedCornerShape(10.dp))
                                    .background(if (sel2) Color(0xFFF0ECFB) else Color(0xFFFBFBFD))
                                    .padding(horizontal = 12.dp, vertical = 7.dp)) {
                                    Text(if (v.isBlank()) "全部" else v, fontSize = 11.5.sp,
                                        color = if (sel2) CRYSTAL_PRIMARY else Color(0xFF555555))
                                }
                            }
                        }
                    }
                    stepRow("第①步：选择年级", EduCatalog.options(ctx, "grade"), eduGrade) { eduGrade = it }
                    stepRow("第②步：选择科目", EduCatalog.options(ctx, "subject"), eduSubject) { eduSubject = it }
                    stepRow("第③步：选择版本", EduCatalog.options(ctx, "version"), eduVersion) { eduVersion = it }
                    Row(verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(value = eduKw, onValueChange = { eduKw = it },
                            placeholder = { Text("或输入关键词搜索，例：课本", fontSize = 11.5.sp) },
                            modifier = Modifier.weight(1f), singleLine = true,
                            textStyle = androidx.compose.ui.text.TextStyle(fontSize = 12.sp))
                        Button(onClick = { /* 输入即实时筛选，按钮用于收起焦点/显式触发 */ },
                            colors = ButtonDefaults.buttonColors(containerColor = CRYSTAL_PRIMARY),
                            shape = RoundedCornerShape(10.dp)) { Text("搜索", fontSize = 12.sp) }
                    }
                    val eduBooks = remember(eduGrade, eduSubject, eduVersion, eduKw) {
                        EduCatalog.filter(ctx, eduGrade, eduSubject, eduVersion, eduKw)
                    }
                    Text("找到 ${eduBooks.size} 条的资源 · 静态快照链接可能失效，复制后先走云盘净化测活",
                        fontSize = 10.5.sp, color = WARN)
                    eduBooks.take(30).forEach { b ->
                        Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp))
                            .border(1.dp, Color(0xFFE8E8EE), RoundedCornerShape(12.dp))
                            .background(Color(0xFFFBFBFD)).clickable {
                                val cm = ctx.getSystemService(Context.CLIPBOARD_SERVICE) as? ClipboardManager
                                cm?.setPrimaryClip(ClipData.newPlainText("教材链接", b.link))
                                Toast.makeText(ctx, "链接已复制", Toast.LENGTH_SHORT).show()
                            }.padding(horizontal = 12.dp, vertical = 10.dp)) {
                            Text(b.name, fontSize = 12.sp, fontWeight = FontWeight.Medium, maxLines = 2)
                            Spacer(Modifier.height(6.dp))
                            FlowRow(horizontalArrangement = Arrangement.spacedBy(5.dp),
                                verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                listOf(b.grade, b.subject, b.version).filter { it.isNotBlank() }.forEach { tag ->
                                    Box(Modifier.clip(RoundedCornerShape(8.dp)).background(Color(0xFFF0ECFB))
                                        .padding(horizontal = 7.dp, vertical = 3.dp)) {
                                        Text(tag, fontSize = 9.5.sp, color = CRYSTAL_PRIMARY)
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        // 采料中：一行进度
        if (running) {
            PanelCard(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(12.dp)) {
                    Text("正在拉取公开源…", fontSize = 13.sp, fontWeight = FontWeight.Bold, color = CRYSTAL_PRIMARY)
                    Spacer(Modifier.height(6.dp))
                    Box(Modifier.fillMaxWidth().height(4.dp).clip(RoundedCornerShape(2.dp))
                        .background(Color(0xFFEEF0F5)))
                }
            }
        }

        // 结果：直出，按「选网盘」勾选本地过滤，每条标网盘平台
        result?.let { r ->
            val shown = r.items.filter { panOf(it.link) in selPans }
            Text(if (r.items.isEmpty()) "○ 这次没找到，换个词或类目再试"
                 else "找到 ${r.items.size} 条 · 按网盘筛选后显示 ${shown.size} 条",
                 fontSize = 13.sp, fontWeight = FontWeight.Bold, color = CRYSTAL_PRIMARY)
            if (r.unknownCount > 0) Text("${r.unknownCount} 个源无法判定（拉取失败，不代表没资源）",
                fontSize = 11.sp, color = WARN)
            if (shown.isNotEmpty()) {
                val grouped = shown.groupBy { it.category }
                grouped.forEach { (cid, items) ->
                    Text("${catName(cid)}（${items.size}）", style = MaterialTheme.typography.titleSmall, color = CRYSTAL_PRIMARY)
                    items.take(12).forEach { it2 ->
                        PanelCard(Modifier.fillMaxWidth()
                            .clickable {
                                if (it2.link.isNotBlank()) {
                                    val cm = ctx.getSystemService(Context.CLIPBOARD_SERVICE) as? ClipboardManager
                                    cm?.setPrimaryClip(ClipData.newPlainText("采料链接", it2.link))
                                    Toast.makeText(ctx, "链接已复制", Toast.LENGTH_SHORT).show()
                                } else {
                                    val cm = ctx.getSystemService(Context.CLIPBOARD_SERVICE) as? ClipboardManager
                                    cm?.setPrimaryClip(ClipData.newPlainText("采料关键词", it2.title))
                                    Toast.makeText(ctx, "热词已复制", Toast.LENGTH_SHORT).show()
                                }
                            }) {
                            Column(Modifier.padding(12.dp)) {
                                Text(it2.title, fontSize = 14.sp, fontWeight = FontWeight.Medium, maxLines = 2)
                                Row(verticalAlignment = Alignment.CenterVertically) {
                                    Box(Modifier.clip(RoundedCornerShape(8.dp)).background(Color(0xFFEEF0F5))
                                        .padding(horizontal = 6.dp, vertical = 2.dp)) {
                                        Text(panOf(it2.link), fontSize = 10.sp, color = Color(0xFF6B6552))
                                    }
                                    Spacer(Modifier.width(6.dp))
                                    Text("来源：${it2.source}${if (it2.meta.isNotBlank()) " · ${it2.meta}" else ""}",
                                        style = MaterialTheme.typography.bodySmall, color = Color.Gray, maxLines = 1)
                                }
                                if (it2.link.isNotBlank()) Text(it2.link.take(100),
                                    style = MaterialTheme.typography.bodySmall, color = Color(0xFF6B6552), maxLines = 1)
                                Text(if (it2.link.isNotBlank()) "点击复制取链" else "点击复制热词",
                                    style = MaterialTheme.typography.labelSmall, color = CRYSTAL_PRIMARY)
                            }
                        }
                    }
                }
                CrystalButton("复制采料报告", {
                    val cm = ctx.getSystemService(Context.CLIPBOARD_SERVICE) as? ClipboardManager
                    cm?.setPrimaryClip(ClipData.newPlainText("源头采料报告",
                        SourceHarvestEngine.report(r, rs?.categories ?: emptyList(), ctx)))
                    Toast.makeText(ctx, "报告已复制", Toast.LENGTH_SHORT).show()
                }, Modifier.fillMaxWidth())
            }
        }
    }

    // 添加源弹层：粘网址 → 一键探测 → 成功才落库
    if (showAdd) {
        AddSourceDialog(
            categories = rs?.categories?.map { it.id to it.name } ?: listOf("all" to "全部"),
            onDismiss = { showAdd = false },
            onSaved = {
                mySources = MySourcesStore.all(ctx)
                showAdd = false
                drawer = "src"
                Toast.makeText(ctx, "源已添加，点「开始采料」即可搜到", Toast.LENGTH_SHORT).show()
            },
        )
    }
}

/** 添加源：粘网址 → 真实探测（只认能解析出链接的）→ 保存进我的源独立层。探测失败不落库、不伪造。 */
@Composable
private fun AddSourceDialog(
    categories: List<Pair<String, String>>,
    onDismiss: () -> Unit,
    onSaved: () -> Unit,
) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    var name by remember { mutableStateOf("") }
    var url by remember { mutableStateOf("") }
    var cat by remember { mutableStateOf(categories.firstOrNull()?.first ?: "all") }
    var probing by remember { mutableStateOf(false) }
    var probe by remember { mutableStateOf<MySourcesStore.ProbeResult?>(null) }
    Dialog(onDismissRequest = onDismiss) {
        Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp)).background(Color.White).padding(18.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text("添加我的源", style = MaterialTheme.typography.titleMedium, color = CRYSTAL_PRIMARY)
            Text("粘一个网址（支持 {q} 作关键词占位），App 会真实访问一次：能解析出链接才允许保存。",
                fontSize = 11.sp, color = Color.Gray)
            OutlinedTextField(value = name, onValueChange = { name = it }, singleLine = true,
                placeholder = { Text("源名，如：我的教材库") }, modifier = Modifier.fillMaxWidth())
            OutlinedTextField(value = url, onValueChange = { probe = null; url = it }, singleLine = true,
                placeholder = { Text("https://…?q={q}") }, modifier = Modifier.fillMaxWidth())
            Text("类目", fontSize = 11.sp, color = Color.Gray)
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                categories.take(6).forEach { (id, label) ->
                    Box(Modifier.clickable { cat = id }.clip(RoundedCornerShape(12.dp))
                        .background(if (cat == id) CRYSTAL_PRIMARY else Color(0xFFEEF0F5))
                        .padding(horizontal = 9.dp, vertical = 5.dp)) {
                        Text(label, fontSize = 11.sp, color = if (cat == id) Color.White else Color(0xFF6B6552))
                    }
                }
            }
            probe?.let { p ->
                Text((if (p.ok) "✓ " else "✗ ") + p.note, fontSize = 11.sp,
                    color = if (p.ok) OK else BAD)
                if (p.ok && p.sample.isNotBlank()) Text("样例：${p.sample}", fontSize = 10.sp, color = Color.Gray, maxLines = 2)
            }
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                CrystalButton(if (probing) "探测中…" else "一键探测", {
                    if (url.isBlank()) { Toast.makeText(ctx, "先填网址", Toast.LENGTH_SHORT).show() }
                    else scope.launch {
                        probing = true
                        probe = MySourcesStore.probe(ctx, url, name, cat)
                        probing = false
                    }
                }, Modifier.weight(1f), enabled = !probing)
                CrystalButton("取消", onDismiss, Modifier.weight(0.6f))
            }
            CrystalButton("保存我的源", {
                val p = probe
                when {
                    p == null || !p.ok || p.config == null -> Toast.makeText(ctx, "先探测成功才能保存", Toast.LENGTH_SHORT).show()
                    p.config.name.isBlank() -> Toast.makeText(ctx, "给源起个名字", Toast.LENGTH_SHORT).show()
                    else -> {
                        try {
                            MySourcesStore.add(ctx, p.config.copy(name = name.ifBlank { "我的源" }, category = cat))
                            onSaved()
                        } catch (e: Exception) {
                            Toast.makeText(ctx, "保存失败：${e.message}", Toast.LENGTH_SHORT).show()
                        }
                    }
                }
            }, Modifier.fillMaxWidth(), enabled = probe?.ok == true)
        }
    }
}

// ── 中台：真规则（读 assets）+ 真审计 + 真看板；授权码走离线签发说明 ────────
@Composable
fun ConsoleScreen(deviceId: String, role: Role = Role.AUTHOR, accountAuthor: Boolean = false) {
    var open by remember { mutableStateOf<String?>(null) }
    var audit by remember { mutableStateOf("") }
    var stats by remember { mutableStateOf<MonitorReporter.BoardStats?>(null) }
    var rules by remember { mutableStateOf("") }
    var demands by remember { mutableStateOf("拉取中…") }
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    // v0.7.48：历史三卡已搬到权益页 HistoryBoard；中台只保留管理卡与台账
    LaunchedEffect(Unit) {
        scope.launch {
            val a = withContext(Dispatchers.IO) { AuditLog(ctx).recent(20).joinToString("\n") {
                "${java.text.SimpleDateFormat("MM-dd HH:mm", java.util.Locale.getDefault()).format(java.util.Date(it.ts))} ${it.event} ${it.detail}" } }
            audit = a.ifBlank { "（暂无审计记录）" }
            val rv = RuleVault(ctx)
            rules = listOf("alive_rules.json", "ad_keywords.json").joinToString("\n\n") {
                "【$it】\n" + runCatching { rv.read(it) }.getOrDefault("读取失败") }
            val s = withContext(Dispatchers.IO) { MonitorReporter(ctx).fetchBoard() }
            if (s is OpResult.Ok) stats = s.data
            // 需求汇总：群里点「提需求」的消息都落 DEMAND，作者在这里看到别人在找什么资源
            val dm = withContext(Dispatchers.IO) {
                try {
                    LedgerStore(ctx, deviceId, true).loadPosts()
                        .filter { it.kind == LedgerStore.Kind.DEMAND }
                        .sortedByDescending { it.ts }.take(50)
                        .joinToString("\n") { "${fmtShareTs(it.ts)} · ${it.deviceHash.take(6)}：${it.text}" }
                } catch (e: Exception) {
                    "（需求汇总读取失败：${e.message ?: "网络或账本异常"}）"
                }
            }
            demands = dm.ifBlank { "（暂无需求）" }
        }
    }
    val canManage = RoleGate.canSeeConsole(role) || accountAuthor   // 管理卡：本机钻石/作者码 OR 账号作者号
    val items = listOf(
        "发授权码（怎么签）" to "本机设备号：$deviceId\n推荐：到「权益」页「授权码升级」卡，手贴口令在线签（月/季/年/永久），本地验签后复制给对方。\n备用：离线 python3 issue_license.py --device 设备号 --role AUTHOR --plan permanent（私钥只在作者机）。两种码都带角色+套餐+到期+设备号，内置公钥离线验签。",
        "规则设置（测活判据 / 引流词表）" to rules,
        "审计导出（只追加日志）" to audit,
        "监测聚合看板（全站链接）" to (stats?.let { "全站 ${it.total} 条 / 有效 ${it.pass} / 失效 ${it.fail} / 待定 ${it.unknown}\n来源：" + it.countries.entries.sortedByDescending { e -> e.value }.joinToString("、") { "${it.key} ${it.value}" } } ?: "拉取中或网络不可用…"),
        "需求汇总（别人在找的资源）" to demands,
    )
    // v0.2.2：tiles/detailOf/labelOf 声明前置——宫格与详情走整页切换（照搬权益板块，详情从顶部铺开）
    // v0.7.63 路线B统一：中台 9 格恒渲染，每格按 rightKey 独立判定；无权灰显🔒、点开进详情显示升级引导
    val tiles = listOf(
        ConsoleTile("issue", "🔑", "发授权码", Color(0xFFB8860B), rightKey = "发授权码 / 规则设置"),
        ConsoleTile("rules", "📜", "规则设置", Color(0xFF5B7FC7), rightKey = "发授权码 / 规则设置"),
        ConsoleTile("audit", "🧾", "审计导出", Color(0xFF8E6BB5), rightKey = "审计导出 / 签发台账"),
        ConsoleTile("board", "📊", "监测看板", Color(0xFFC66A5B), rightKey = "监测看板"),
        ConsoleTile("cloudmon", "📡", "云盘监测", Color(0xFFC66A5B), rightKey = "监测看板"),
        ConsoleTile("demands", "💡", "需求汇总", Color(0xFF4A9D8E), rightKey = "需求汇总"),
        ConsoleTile("ledger", "📒", "签发台账", Color(0xFF7A7F9A), rightKey = "审计导出 / 签发台账"),
        ConsoleTile("users", "📇", "用户账台", Color(0xFF2E7D6B), rightKey = "用户账台"),
        ConsoleTile("updatepolicy", "⚙️", "更新策略", Color(0xFF9B6BC7), rightKey = "发授权码 / 规则设置"),
        ConsoleTile("issuekey", "🗝", "签发台", Color(0xFF6B8E6B), rightKey = "发授权码 / 规则设置"),
    )
    val consoleOrder = remember(VaultState.hiddenVersion) { OrderStore.read(ctx, "console", tiles.map { it.key }) }
    val tileList = orderedBy(consoleOrder, tiles, { it.key }, OrderStore.hiddenIds(ctx, "console"))
    val detailOf = mapOf(
        "issue" to items[0].second, "rules" to items[1].second, "audit" to items[2].second,
        "board" to items[3].second, "demands" to items[4].second,
        "issuekey" to "签发冷启动口令：填签发口令 + 项目，点生成得到一行；对方整行拿去执行即可开工。票一次性，用过即废。")
    val labelOf = mapOf(
        "issue" to "发授权码", "rules" to "规则设置", "audit" to "审计导出",
        "board" to "监测看板", "cloudmon" to "云盘监测", "demands" to "需求汇总", "ledger" to "签发台账", "users" to "用户账台", "updatepolicy" to "更新策略", "issuekey" to "签发台")

    if (open == null) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            // v0.2.39 统一入口：去角色大标题与常驻说明，宫格从顶部铺；说明收进底部折叠
            tileList.chunked(4).forEach { row ->
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    row.forEach { t ->
                        val tileLocked = t.rightKey.isNotBlank() && !RightsTable.can(role, t.rightKey)
                        PanelCard(Modifier.weight(1f).height(84.dp)
                            .reorderDrag(t.key, consoleOrder, { OrderStore.write(ctx, "console", consoleOrder) }, columns = 4, cellDp = 84, ns = "console")
                            .clickable { open = t.key }) {
                            val badge = if (tileLocked) "🔒" else t.badge
                            IconTile(t.icon, if (badge.isBlank()) t.label else "${t.label} $badge",
                                if (tileLocked) Color.Gray else t.tint, heightDp = 84)
                        }
                    }
                    repeat(4 - row.size) { Spacer(Modifier.weight(1f)) }
                }
                Spacer(Modifier.height(10.dp))
            }
            // v0.2.40 说明已提到 AppShell 悬浮 HelpFold，本页不再内联
        }
        return
    }
    // v0.2.2 二级页返回：系统返回键/底座 ◀ 回中台宫格（与权益板块同款，updateLocked 时隐藏文字返回）
    PageNavBack { open = null }
    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            if (!AppNav.updateLocked) {
                Text("◀ 返回中台", fontSize = 12.sp, color = CRYSTAL_PRIMARY,
                    modifier = Modifier.clickable { open = null })
                Spacer(Modifier.width(10.dp))
            }
            Text(labelOf[open] ?: open!!, style = MaterialTheme.typography.titleLarge, color = CRYSTAL_PRIMARY)
        }
        val cur = open!!
        val curKey = tiles.firstOrNull { it.key == cur }?.rightKey ?: ""
        val curLocked = curKey.isNotBlank() && !RightsTable.can(role, curKey)
        val needLabel = RightsTable.minRoleOf(curKey)?.let { PanelActions.roleLabel(it) } ?: "对应"
        PanelCard(Modifier.fillMaxWidth()) {
            Column(Modifier.padding(14.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(labelOf[cur] ?: cur, Modifier.weight(1f), style = MaterialTheme.typography.titleSmall)
                    // 文档/日志类纯文本：一键复制整页内容（规则/审计/看板/需求/发授权码）——锁定态不给复制
                    if (!curLocked && detailOf.containsKey(cur)) {
                        Text("复制本页", fontSize = 12.sp, color = CRYSTAL_PRIMARY,
                            modifier = Modifier.clickable {
                                val cm = ctx.getSystemService(android.content.Context.CLIPBOARD_SERVICE) as android.content.ClipboardManager
                                cm.setPrimaryClip(android.content.ClipData.newPlainText("中台", "${labelOf[cur] ?: cur}\n${detailOf[cur]}"))
                                Toast.makeText(ctx, "已复制本页", Toast.LENGTH_SHORT).show()
                            })
                        Spacer(Modifier.width(10.dp))
                    }
                }
                Spacer(Modifier.height(8.dp))
                if (curLocked) {
                    Text("🔒 该中台功能需 $needLabel 及以上等级", style = MaterialTheme.typography.bodyMedium, color = BAD)
                    Spacer(Modifier.height(4.dp))
                    Text("到「权益」页「授权码升级」输入对应授权码解锁", style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                } else when (cur) {
                    // v0.1.1：中台「发授权码」给真入口——作者点开直接签发；非作者已被上面 curLocked 门禁拦住显示升级引导
                    "issue" -> SignCard(ctx, deviceId)
                    "ledger" -> SignLedgerBody()
                    "users" -> AccountBoardBody()
                    "cloudmon" -> CloudMonitorBoard(ctx)
                    "updatepolicy" -> AuthorPolicyConsole()
                    "issuekey" -> IssuanceConsole()
                    else -> Text(detailOf[cur] ?: "", style = MaterialTheme.typography.bodySmall)
                }
            }
        }
    }
}

/**
 * v0.7.48：历史三卡（浏览/下载/操作）独立组件，从作者中台搬到权益页。
 * 状态、刷新、下载目录、打开方式、失败重登、清空确认全部在本组件内闭合，
 * 与中台管理卡彻底解耦；新增历史卡只需在 ActivityLog.BUCKETS 加一行，本组件自动覆盖。
 */
@Composable
private fun HistoryBoard(deviceId: String, role: Role, initialKind: String) {
    // v0.7.49：从权益宫格三卡直接进入，open 初始即目标桶，不再经「历史记录」二级三卡宫格
    var open by remember { mutableStateOf<String?>(initialKind) }
    var browseItems by remember { mutableStateOf<List<HistoryItem>>(emptyList()) }
    var dlItems by remember { mutableStateOf<List<HistoryItem>>(emptyList()) }
    var operationItems by remember { mutableStateOf<List<HistoryItem>>(emptyList()) }
    var openDl by remember { mutableStateOf<HistoryItem?>(null) }
    var openWith by remember { mutableStateOf<HistoryItem?>(null) }
    var confirmClear by remember { mutableStateOf<String?>(null) }
    var loginTarget by remember { mutableStateOf<String?>(null) }
    var pendingRetry by remember { mutableStateOf<HistoryItem?>(null) }
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    var dlDirLabel by remember { mutableStateOf(Prefs.downloadDirLabel(ctx)) }
    val pickDlDir = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocumentTree()) { uri ->
        if (uri != null) {
            val flags = Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION
            runCatching { ctx.contentResolver.takePersistableUriPermission(uri, flags) }
            val docId = runCatching { android.provider.DocumentsContract.getTreeDocumentId(uri) }.getOrDefault(null)
            val label = docId?.substringAfter(':', docId)?.trimStart('/')?.ifBlank { null } ?: "自定义目录"
            Prefs.setDownloadDir(ctx, uri.toString(), "Download/$label")
            dlDirLabel = Prefs.downloadDirLabel(ctx)
            Toast.makeText(ctx, "下载目录已设为：$label", Toast.LENGTH_SHORT).show()
        }
    }
    fun refreshHistory() {
        scope.launch {
            val loaded = withContext(Dispatchers.IO) {
                ActivityLog.BUCKETS.associate { b -> b.key to ActivityLog.history(ctx, b.key).all() }
            }
            browseItems = loaded["browse"] ?: emptyList()
            dlItems = loaded["download"] ?: emptyList()
            operationItems = loaded["operation"] ?: emptyList()
        }
    }
    LaunchedEffect(Unit) {
        withContext(Dispatchers.IO) {
            ActivityLog.migrate(ctx)   // 旧预览历史 → 浏览历史，一次性
            ActivityLog.history(ctx, "download").dedupeDownloads()
        }
        refreshHistory()
    }
    DisposableEffect(Unit) {
        val receiver = object : android.content.BroadcastReceiver() {
            override fun onReceive(context: Context, intent: Intent) { refreshHistory() }
        }
        ctx.registerReceiver(receiver, IntentFilter(DownloadService.ACTION_DONE), Context.RECEIVER_NOT_EXPORTED)
        onDispose { runCatching { ctx.unregisterReceiver(receiver) } }
    }

    val labelOf = buildMap { ActivityLog.BUCKETS.forEach { b -> put(b.key, b.label) } }

    @Composable
    fun HistoryBody(kind: String, hTitle: String, list: List<HistoryItem>) {
        if (RoleGate.canClearHistory(role) && list.isNotEmpty()) {
            TextButton(onClick = { confirmClear = kind }) { Text("清空$hTitle", color = BAD, fontSize = 12.sp) }
        }
        if (list.isEmpty()) Text("暂无${hTitle}记录", style = MaterialTheme.typography.bodySmall, color = Color.Gray)
        list.forEach { h ->
            PanelCard(Modifier.fillMaxWidth().clickable {
                if (kind == "download") {
                    if (h.mediaUri.isNotBlank()) openWith = h else openDl = h
                }
            }) {
                Row(Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text(h.name, maxLines = 1, overflow = TextOverflow.Ellipsis,
                            style = MaterialTheme.typography.bodyMedium)
                        val whenTxt = java.text.SimpleDateFormat("MM-dd HH:mm", java.util.Locale.getDefault())
                            .format(java.util.Date(h.ts))
                        val actTxt = if (h.act.isBlank()) "" else "${h.act} · "
                        Text("$actTxt${h.kind.name} · $whenTxt", style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                        if (h.detail.isNotBlank()) {
                            Text(h.detail, style = MaterialTheme.typography.bodySmall,
                                color = Color(0xFF6D5BD0), maxLines = 2, overflow = TextOverflow.Ellipsis)
                        }
                        if (kind == "operation" && h.reason.isNotBlank()) {
                            val okMark = h.reason.startsWith("✓")
                            val badMark = h.reason.startsWith("✗")
                            Text(h.reason, style = MaterialTheme.typography.bodySmall,
                                color = if (okMark) OK else if (badMark) BAD else Color(0xFFB8860B),
                                maxLines = 2, overflow = TextOverflow.Ellipsis)
                        }
                        if (kind == "download") {
                            val p = if (h.statePath.isNotBlank()) parseDlState(File(h.statePath)) else null
                            val done = h.mediaUri.isNotBlank()
                            val st = when {
                                done -> "已完成"
                                p?.status == "PAUSE" -> "已暂停 ${p.pct}%"
                                p?.status == "ERR" -> if (h.reason.isNotBlank()) h.reason else "失败"
                                p != null && p.total > 0 -> "${p.pct}% · ${fmtSize(p.done)}/${fmtSize(p.total)}"
                                h.reason.isNotBlank() -> h.reason
                                else -> "排队中"
                            }
                            val fmtLabel = h.mime.substringAfter('/').uppercase().ifBlank { h.kind.name }
                            val sizeLabel = fmtSize(if (p != null && p.total > 0) p.total else h.size)
                            Text("格式：$fmtLabel  ·  大小：$sizeLabel",
                                style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                            if (!h.mode.isNullOrBlank() || !h.engine.isNullOrBlank()) {
                                val modeLabel = when (h.mode) {
                                    "guest" -> "游客"; "login" -> "登录态"; "transfer" -> "转存"
                                    else -> h.mode.orEmpty()
                                }
                                val engineLabel = if (h.engine == "turbodl") "原生引擎" else "自研"
                                Text("来源：${modeLabel.orEmpty()}  ·  引擎：$engineLabel",
                                    style = MaterialTheme.typography.labelSmall, color = Color(0xFF7A4CE0))
                            }
                            val pct = when { done -> 100; p != null && p.total > 0 -> p.pct; else -> 0 }
                            LinearProgressIndicator(progress = { pct / 100f },
                                modifier = Modifier.fillMaxWidth().padding(vertical = 2.dp))
                            Text(st, style = MaterialTheme.typography.bodySmall,
                                color = if (done) OK else if (st.contains("失败")) BAD else Color.Gray)
                            val pathLabel = h.savedPath
                            if (pathLabel.isNotBlank())
                                Text("路径：$pathLabel", style = MaterialTheme.typography.bodySmall,
                                    color = Color.Gray, maxLines = 1, overflow = TextOverflow.Ellipsis)
                            else if (done)
                                Text("路径：下载目录（旧记录未记录精确位置）",
                                    style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                        }
                    }
                    if (RoleGate.canClearHistory(role)) {
                        TextButton(onClick = {
                            scope.launch {
                                withContext(Dispatchers.IO) { ActivityLog.history(ctx, kind).remove(h.id) }
                                refreshHistory()
                            }
                        }) { Text("删除", color = BAD, fontSize = 12.sp) }
                    }
                }
            }
        }
    }

    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        InfoHint("浏览/下载/操作历史只存本机、不上报；所有角色可查看，删除/清空需钻石及以上授权")
        val cur = open
        if (cur != null) {
            PanelCard(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(14.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(labelOf[cur] ?: cur, Modifier.weight(1f), style = MaterialTheme.typography.titleSmall)
                    }
                    Spacer(Modifier.height(8.dp))
                    when (cur) {
                        "browse" -> HistoryBody("browse", ActivityLog.labelOf("browse"), browseItems)
                        "operation" -> HistoryBody("operation", ActivityLog.labelOf("operation"), operationItems)
                        "download" -> {
                            PanelCard(Modifier.fillMaxWidth()) {
                                Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                    Row(verticalAlignment = Alignment.CenterVertically) {
                                        Text("📁 下载目录", fontSize = 13.sp, fontWeight = FontWeight.Medium,
                                            color = CRYSTAL_PRIMARY, modifier = Modifier.weight(1f))
                                        Text(dlDirLabel, fontSize = 12.sp, color = Color.Gray,
                                            maxLines = 1, overflow = TextOverflow.Ellipsis,
                                            modifier = Modifier.weight(1.4f))
                                    }
                                    Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                                        TextButton(onClick = { pickDlDir.launch(null) }) { Text("选择/新建目录", fontSize = 12.sp) }
                                        if (Prefs.downloadTreeUri(ctx).isNotBlank()) {
                                            TextButton(onClick = {
                                                Prefs.resetDownloadDir(ctx)
                                                dlDirLabel = Prefs.downloadDirLabel(ctx)
                                                Toast.makeText(ctx, "已恢复默认下载目录", Toast.LENGTH_SHORT).show()
                                            }) { Text("恢复默认", fontSize = 12.sp, color = Color.Gray) }
                                        }
                                    }
                                    Text("选中的目录已获持久授权，之后的下载直接存入；新建文件夹用系统面板左上角按钮。",
                                        fontSize = 10.sp, color = Color.Gray)
                                }
                            }
                            Spacer(Modifier.height(8.dp))
                            HistoryBody("download", "下载历史", dlItems)
                        }
                    }
                }
            }
        }
    }
    openWith?.let { h ->
        OpenWithSheet(item = h, onClose = { openWith = null },
            onOpenApp = {
                try {
                    val uri = Uri.parse(h.mediaUri)
                    ctx.startActivity(Intent(Intent.ACTION_VIEW).apply {
                        setDataAndType(uri, h.mime.ifBlank { "*/*" })
                        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                    })
                    scope.launch {
                        withContext(Dispatchers.IO) {
                            ActivityLog.operation(ctx, "local", ActivityLog.Act.OPEN_LOCAL,
                                h.name, fid = h.fid, kind = h.kind, platform = h.platform)
                        }
                        refreshHistory()
                    }
                } catch (e: Exception) { Toast.makeText(ctx, "打开失败：${e.message}", Toast.LENGTH_SHORT).show() }
                openWith = null
            },
            onShare = {
                shareDownloadedFile(ctx, h)
                scope.launch {
                    withContext(Dispatchers.IO) {
                        ActivityLog.operation(ctx, "local", ActivityLog.Act.SHARE_FILE,
                            h.name, fid = h.fid, kind = h.kind, platform = h.platform)
                    }
                    refreshHistory()
                }
                openWith = null
            },
            onDetail = { openWith = null; openDl = h })
    }
    openDl?.let { h ->
        DownloadDetail(item = h, onClose = { openDl = null }, onChanged = { refreshHistory() },
            onRelogin = { failedItem -> pendingRetry = failedItem; loginTarget = failedItem.platform })
    }
    loginTarget?.let { p ->
        CloudLoginSheet(p, CredentialStore.PLATFORMS.firstOrNull { it.first == p }?.second ?: p,
            onDismiss = { loginTarget = null; pendingRetry = null },
            onSaved = {
                val retry = pendingRetry
                loginTarget = null; pendingRetry = null
                if (retry != null) { launchDownload(ctx, retry, DownloadService.ACTION_START, 0L); refreshHistory() }
            })
    }
    if (confirmClear != null) {
        val kind = confirmClear!!
        AlertDialog(
            onDismissRequest = { confirmClear = null },
            title = { Text("清空历史") },
            text = { Text("确认清空全部「${ActivityLog.labelOf(kind)}」？本机记录将被删除，网盘文件不受影响。") },
            confirmButton = {
                TextButton(onClick = {
                    scope.launch {
                        withContext(Dispatchers.IO) { ActivityLog.history(ctx, kind).clear() }
                        confirmClear = null; refreshHistory()
                    }
                }) { Text("清空", color = BAD) }
            },
            dismissButton = { TextButton(onClick = { confirmClear = null }) { Text("取消") } }
        )
    }
    // deviceId 预留：失败重登与跨端对账后续接云端时使用；当前历史全部本机存储
}

/** 签发台账内容：输入口令查云端签发记录（设备/角色/套餐/备注/时间）。外壳由中台展开面板提供。 */
@Composable
private fun SignLedgerBody() {
    var token by remember { mutableStateOf("") }
    var records by remember { mutableStateOf<List<SignClient.Record>>(emptyList()) }
    var msg by remember { mutableStateOf("") }
    val scope = rememberCoroutineScope()
    Column {
        OutlinedTextField(value = token, onValueChange = { token = it },
            label = { Text("签发口令") }, visualTransformation = PasswordVisualTransformation(),
            modifier = Modifier.fillMaxWidth(), singleLine = true)
        Button(onClick = {
            if (token.isBlank()) { msg = "请先输入签发口令" }
            else scope.launch {
                records = withContext(Dispatchers.IO) { SignClient.list(token.trim()) }
                token = "" // 用后即弃
                msg = if (records.isEmpty()) "无记录或口令错误" else "共 ${records.size} 条"
            }
        }, modifier = Modifier.fillMaxWidth()) { Text("查询台账") }
        if (msg.isNotBlank()) Text(msg, style = MaterialTheme.typography.bodySmall, color = Color.Gray)
        records.forEach { r ->
            Text("${java.text.SimpleDateFormat("MM-dd HH:mm", java.util.Locale.getDefault()).format(java.util.Date(r.ts * 1000))} · ${r.device.take(10)} · ${r.role} · ${r.plan} · ${r.caller}",
                style = MaterialTheme.typography.bodySmall)
        }
    }
}

/** 作者签发卡：作者号免口令，账号+hash 自证（服务端查账本 role==AUTHOR），无口令可落盘。 */
@Composable
private fun SignCard(ctx: android.content.Context, selfDevice: String) {
    var device by remember { mutableStateOf("") }
    var role by remember { mutableStateOf("AUTHOR") }
    var plan by remember { mutableStateOf("year") }
    // 体验档固定 trial 套餐（24h），选择体验角色时自动切 plan，防止签出长日期
    val isTrial = role == "TRIAL"
    var caller by remember { mutableStateOf("") }
    var result by remember { mutableStateOf("") }
    var issued by remember { mutableStateOf("") }
    val scope = rememberCoroutineScope()
    val plans = listOf("month" to "月卡", "quarter" to "季卡", "year" to "年卡", "permanent" to "永久卡", "trial" to "体验24h", "builtin" to "曲库解锁码")
    fun copy(text: String, label: String) {
        val cm = ctx.getSystemService(android.content.Context.CLIPBOARD_SERVICE) as? android.content.ClipboardManager
        cm?.setPrimaryClip(android.content.ClipData.newPlainText(label, text))
        Toast.makeText(ctx, "$label 已复制", Toast.LENGTH_SHORT).show()
    }
    PanelCard(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text("签发授权码（作者）", style = MaterialTheme.typography.titleSmall)
            Text("私钥在云端、app 不含密钥；以当前登录作者号签发（账号即凭证，免口令）。",
                style = MaterialTheme.typography.bodySmall, color = Color.Gray)
            OutlinedTextField(value = device, onValueChange = { device = it },
                label = { Text("对方设备号") }, placeholder = { Text("留空=签给自己（$selfDevice）") },
                modifier = Modifier.fillMaxWidth(), singleLine = true)
            Text("等级（签发协议值 → 对应等级）", style = MaterialTheme.typography.bodySmall, color = Color.Gray)
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                listOf("AUTHOR", "DIAMOND", "TRIAL", "USER", "GUEST").forEach { r ->
                    FilterChip(selected = role == r, onClick = {
                        role = r
                        if (r == "TRIAL") plan = "trial"           // 体验自动切 24h
                        else if (plan == "trial") plan = "year"    // 离开体验恢复默认
                    }, label = { Text(when (r) {
                        "AUTHOR" -> "星耀"; "DIAMOND" -> "钻石"
                        "TRIAL" -> "体验"; "USER" -> "黄金"; else -> "青铜"
                    }) })
                }
            }
            Text("协议五档：星耀=作者、钻石=付费授权、体验=24h同钻石权限、黄金=普通授权、青铜=访客；存量码照常验签。",
                style = MaterialTheme.typography.labelSmall, color = Color.Gray)
            Text("套餐", style = MaterialTheme.typography.bodySmall, color = Color.Gray)
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                plans.filter { if (isTrial) it.first == "trial" else it.first != "trial" }
                    .forEach { (k, label) ->
                        FilterChip(selected = plan == k, onClick = { plan = k }, label = { Text(label) })
                    }
            }
            if (isTrial) Text("体验档固定 24h、到期自动回落青铜；同一设备仅可领一次，重复签发会被服务端拒绝。",
                style = MaterialTheme.typography.labelSmall, color = OK)
            OutlinedTextField(value = caller, onValueChange = { caller = it },
                label = { Text("备注（选填，台账里可见）") }, modifier = Modifier.fillMaxWidth(), singleLine = true)
            Button(onClick = {
                val a = AccountStore.account(ctx)
                val h = AccountStore.hash(ctx)
                if (a.isBlank() || h.isBlank()) {
                    Toast.makeText(ctx, "请先登录作者号", Toast.LENGTH_SHORT).show()
                } else scope.launch {
                    val target = device.trim().ifBlank { selfDevice }
                    val note = caller.trim().ifBlank { "app" }
                    val r = withContext(Dispatchers.IO) { SignClient.sign(a, h, target, role, plan, note) }
                    if (r.ok) {
                        val check = LicenseManager(ctx).checkCode(target, r.code)
                        if (check.status == LicenseStatus.VALID) {
                            issued = r.code
                            result = "签发成功 · 本地验签通过（${check.planLabel}）"
                        } else {
                            issued = ""
                            result = "服务端已签出，但本地验签未通过：${check.detail}"
                        }
                    } else {
                        issued = ""
                        result = "签发失败：${r.msg}"
                    }
                }
            }, modifier = Modifier.fillMaxWidth()) { Text("签发并本地验签") }
            if (result.isNotBlank()) Text(result, style = MaterialTheme.typography.bodySmall,
                color = if (issued.isNotBlank()) OK else WARN)
            if (issued.isNotBlank()) {
                OutlinedTextField(value = issued, onValueChange = {}, readOnly = true,
                    label = { Text("授权码（发给对方录入「输入授权码」）") },
                    modifier = Modifier.fillMaxWidth(), maxLines = 3)
                TextButton(onClick = { copy(issued, "授权码") }) { Text("复制授权码") }
            }
        }
    }
}

/** 反馈通道：QQ群 + 公众号（一键直达 + 长按复制兜底），首页搜索板块「温馨提示」下方。 */
@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun FeedbackCard() {
    val ctx = LocalContext.current
    fun copy(label: String, value: String) {
        val cm = ctx.getSystemService(android.content.Context.CLIPBOARD_SERVICE) as? android.content.ClipboardManager
        cm?.setPrimaryClip(android.content.ClipData.newPlainText(label, value))
        Toast.makeText(ctx, "$label 已复制", Toast.LENGTH_SHORT).show()
    }
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text("反馈通道", style = MaterialTheme.typography.titleSmall)
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text("QQ群", style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                    Text("1130862276", style = MaterialTheme.typography.bodyMedium,
                        modifier = Modifier.combinedClickable(
                            onClick = { openQQGroup(ctx) },
                            onLongClick = { copy("QQ群号", "1130862276") }
                        ))
                }
                TextButton(onClick = { openQQGroup(ctx) }) { Text("加群 →") }
            }
            Divider()
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text("公众号", style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                    Text("知源峰汇", style = MaterialTheme.typography.bodyMedium,
                        modifier = Modifier.combinedClickable(
                            onClick = { openOfficial(ctx) },
                            onLongClick = { copy("公众号", "知源峰汇") }
                        ))
                }
                TextButton(onClick = { openOfficial(ctx) }) { Text("去关注 →") }
            }
        Text("问题反馈、续费授权、版本更新都可在此联系", style = MaterialTheme.typography.bodySmall, color = Color.Gray)
    }
}

/** 反馈卡 QQ群直达：装 QQ 走加群卡片，未装回退网页加群页；失败提示长按复制。 */
private fun openQQGroup(ctx: Context) {
    val uin = "1130862276"
    val appScheme = "mqqapi://card/show_pslcard?src_type=internal&version=1&uin=$uin&card_type=group"
    val web = "https://qun.qq.com/join.html?gc=$uin"
    val appIntent = Intent(Intent.ACTION_VIEW, Uri.parse(appScheme)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    val target = if (appIntent.resolveActivity(ctx.packageManager) != null) appIntent
                 else Intent(Intent.ACTION_VIEW, Uri.parse(web)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    try { ctx.startActivity(target) }
    catch (e: Exception) { Toast.makeText(ctx, "无法打开QQ，群号 $uin 可长按复制", Toast.LENGTH_LONG).show() }
}

/** 反馈卡公众号直达：有文章链接先跳文章（顶部可关注），否则拉起微信+复制名称让用户粘贴搜索。 */
private fun openOfficial(ctx: Context) {
    val name = "知源峰汇"
    // 填任一公众号文章链接即改为跳文章（文章顶部可直接关注）；留空走「拉微信+复制名」方案。
    val article = "https://mp.weixin.qq.com/s/3fS7ZWiExK2ZPYSz8cqFkQ"
    val cm = ctx.getSystemService(Context.CLIPBOARD_SERVICE) as? ClipboardManager
    cm?.setPrimaryClip(ClipData.newPlainText("公众号", name))
    if (article.isNotBlank()) {
        val web = Intent(Intent.ACTION_VIEW, Uri.parse(article)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        try { ctx.startActivity(web); return } catch (e: Exception) { /* 回退拉微信 */ }
    }
    val wx = Intent(Intent.ACTION_VIEW, Uri.parse("weixin://")).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    if (wx.resolveActivity(ctx.packageManager) != null) {
        try { ctx.startActivity(wx) } catch (e: Exception) { }
        Toast.makeText(ctx, "已复制「$name」，在微信搜索框粘贴即可关注", Toast.LENGTH_LONG).show()
    } else {
        Toast.makeText(ctx, "已复制「$name」，请到微信搜索关注", Toast.LENGTH_LONG).show()
    }
}

@Composable
private fun RoleFeatureRow(role: String, features: String, how: String) {
    Column {
        Text(role, style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Bold)
        Text(features, style = MaterialTheme.typography.bodySmall, color = Color.Gray)
        Text(how, style = MaterialTheme.typography.bodySmall, color = Color.Gray)
        Spacer(Modifier.height(4.dp))
    }
}

// ── 我的：真绑 cookie（可保存/清除）+ 真同步开关 + 授权码 ────────────────────
/** 权益一级宫格：每块对应一项具体权益，点块进入该项内容。图标可长按拖动重排。 */
@Composable
private fun RightsGrid(ctx: Context, onOpen: (String) -> Unit) {
    // v0.7.49：浏览/下载/操作三卡平铺进宫格，与密码箱等同级；入口 label/icon/色全从 BUCKETS 真源生成（M2）
    val historyEntries = ActivityLog.BUCKETS.associate { it.label to it }
    // v0.7.57 账号系统与每日签到同层：从宫格顶部常驻大卡收成宫格入口，点开才展开账号卡
    val items = listOf("账号系统", "权益速览", "每日签到", "授权码升级", "下载线程") +
        historyEntries.keys.toList() + listOf("密码箱", "诊断中心", "数据找回", "检查更新")
    val icons = mapOf("账号系统" to "👤", "权益速览" to "👑", "每日签到" to "📅", "授权码升级" to "🔑",
        "下载线程" to "⚡", "密码箱" to "🔒", "诊断中心" to "🛠", "数据找回" to "🔄", "检查更新" to "⬆") +
        historyEntries.mapValues { it.value.icon }
    // D：按中台样式给每块配独立色，统一 4 列彩色圆角块
    val tints = mapOf("账号系统" to Color(0xFF6A5ACD), "权益速览" to Color(0xFF8E6BB5), "每日签到" to Color(0xFFB8860B),
        "授权码升级" to Color(0xFF5B7FC7), "下载线程" to Color(0xFF4A9D8E),
        "密码箱" to Color(0xFFC2185B), "诊断中心" to Color(0xFF607D8B), "数据找回" to Color(0xFF2E7D6B),
        "检查更新" to Color(0xFF3F7DB0)) +
        historyEntries.mapValues { Color(it.value.colorArgb) }
    val order = remember(VaultState.hiddenVersion) { OrderStore.read(ctx, "profile", items) }
    val fixed = setOf("密码箱", "诊断中心", "数据找回", "检查更新")   // 不可隐藏入口
    val list = orderedBy(order, items, { it }, OrderStore.hiddenIds(ctx, "profile") - fixed)
    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        // v0.2.39 统一入口：去常驻说明，宫格从顶部铺；说明收进底部折叠
        list.chunked(4).forEach { row ->
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                row.forEach { name ->
                    PanelCard(Modifier.weight(1f).height(84.dp)
                        .reorderDrag(name, order, { OrderStore.write(ctx, "profile", order) }, columns = 4, cellDp = 84,
                            ns = if (name in fixed) null else "profile")
                        .clickable { onOpen(name) }) {
                        IconTile(icons[name] ?: "★", name, tints[name] ?: CRYSTAL_PRIMARY, heightDp = 84)
                    }
                }
                repeat(4 - row.size) { Spacer(Modifier.weight(1f)) }
            }
        }
        // v0.2.40 说明已提到 AppShell 悬浮 HelpFold，本页不再内联
    }
}

@Composable
fun ProfileScreen(role: Role, license: LicenseInfo = LicenseInfo(), deviceId: String = "", onLicense: (String) -> LicenseInfo = { LicenseInfo() }, authorBaseline: Boolean = false, accountRole: String = "", displayRole: Role = role, onTierChanged: (String) -> Unit = {}, onRestoreAuthor: () -> Unit = {}) {
    var rightsOpen by remember { mutableStateOf<String?>(null) }   // null=宫格 / 具体权益名=该项详情
    var code by remember { mutableStateOf("") }
    var states by remember { mutableStateOf<Map<String, Boolean>>(emptyMap()) }
    var sync by remember { mutableStateOf(true) }
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    val mr = remember { MonitorReporter(ctx) }

    fun refresh() { scope.launch { states = withContext(Dispatchers.IO) { CredentialStore.states() } } }
    LaunchedEffect(Unit) { refresh(); sync = mr.optIn }
    fun copyText(label: String, value: String) {
        val cm = ctx.getSystemService(android.content.Context.CLIPBOARD_SERVICE) as? android.content.ClipboardManager
        cm?.setPrimaryClip(android.content.ClipData.newPlainText(label, value))
        Toast.makeText(ctx, "$label 已复制", Toast.LENGTH_SHORT).show()
    }

    if (rightsOpen == null) {
        // v0.7.57：账号系统收成宫格入口（与每日签到同层），不再在宫格顶部常驻大卡
        RightsGrid(ctx) { rightsOpen = it }
        return
    }
    // P0.62 二级页返回：系统返回键/底座 ◀ 回到权益宫格，而非跳中台
    PageNavBack { rightsOpen = null }
    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            if (!AppNav.updateLocked) {
                Text("◀ 返回权益", fontSize = 12.sp, color = CRYSTAL_PRIMARY,
                    modifier = Modifier.clickable { rightsOpen = null })
                Spacer(Modifier.width(10.dp))
            }
            Text(rightsOpen!!, style = MaterialTheme.typography.titleLarge, color = CRYSTAL_PRIMARY)
        }
        InfoHint("网盘能力已接真身 pan.py；授权码离线验签（无服务器）；cookie 只存本机")
        // v0.7.57：账号系统同层入口——点宫格「账号系统」才展开账号卡（三区：身份/等级配额/五档切档+后门）
        if (rightsOpen == "账号系统") AccountCard(deviceId, accountRole = accountRole, displayRole = displayRole,
            authorBaseline = authorBaseline, onTierChanged = onTierChanged,
            onRestoreAuthor = onRestoreAuthor, onNavigate = { rightsOpen = it })
        // v0.1.1：原「当前等级」卡已取消，设备号+复制移入「授权码升级」①配备码区；当前等级状态见「账号系统」卡
        // 签到升级权益卡（方案 v2）：分级/连续/积分/补签卡/兑换
        if (rightsOpen == "每日签到") CheckInCard(role, license, deviceId)
        // 权益密码箱：静默隐藏项的恢复入口（作者免开通、进箱需密码、不强制改密）
        // P0.67：崩溃统一由全局 CrashCapture 捕获并落栈，下次启动弹可复制报告
        if (rightsOpen == "密码箱") VaultScreen(role, license, deviceId)
        // P0.71 全功能通用诊断中心：入口公开，作者免码、其余输码计次
        if (rightsOpen == "诊断中心") DiagCenterScreen(role, license, deviceId)
        // v0.7.49：历史三卡平铺进权益宫格，点哪张直接进对应桶（所有角色可查）
        if (rightsOpen in ActivityLog.BUCKETS.map { it.label })
            HistoryBoard(deviceId, role, ActivityLog.BUCKETS.first { it.label == rightsOpen }.key)
        // 阶段2 数据找回通道：台账上私有仓、端到端加密、换机从仓找回（通用层、人人可用）
        if (rightsOpen == "数据找回") DataRecoveryScreen(ctx, deviceId, RightsTable.can(role, "数据找回"))
        if (rightsOpen == "检查更新") UpdatePanel(role)
        // v0.1.1 授权码升级三区（效果图2）：① 我的配备码 → ② 输入授权码 → ③ 作者签发区（仅作者可见）
        if (rightsOpen == "授权码升级") {
            // ① 我的配备码：原「当前等级」卡的设备号+复制搬入此处
            PanelCard(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("① 我的配备码（本机设备号）", style = MaterialTheme.typography.titleSmall)
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(deviceId, style = MaterialTheme.typography.bodySmall, modifier = Modifier.weight(1f))
                        TextButton(onClick = { copyText("本机设备号", deviceId) }) { Text("复制") }
                    }
                    Text("发给作者，作者用私钥签发对应等级/套餐的授权码", style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                }
            }
            // ② 输入授权码：粘贴作者签发的码，验证升级
            PanelCard(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("② 输入授权码（验证升级）", style = MaterialTheme.typography.titleSmall)
                    OutlinedTextField(value = code, onValueChange = { code = it },
                        placeholder = { Text("粘贴作者签发的授权码") }, modifier = Modifier.fillMaxWidth(),
                        minLines = 2, maxLines = 4)
                    Button(onClick = {
                        if (code.isBlank()) Toast.makeText(ctx, "请先粘贴授权码", Toast.LENGTH_SHORT).show()
                        else scope.launch(Dispatchers.IO) {
                            // 强制联网：未注册账号/设备被封禁，即使码有效也不授权
                            val st = runCatching { AccountClient.deviceState(deviceId) }.getOrNull()
                            withContext(Dispatchers.Main) {
                                when {
                                    st == null || !st.ok -> Toast.makeText(ctx,
                                        "无法连接云端，联网后才能验证授权码", Toast.LENGTH_LONG).show()
                                    st.deviceState?.banned == true -> Toast.makeText(ctx,
                                        "本机/账号已被封禁，无法授权", Toast.LENGTH_LONG).show()
                                    st.deviceState?.registered != true -> Toast.makeText(ctx,
                                        "请先注册账号，注册后才能升级授权", Toast.LENGTH_LONG).show()
                                    else -> {
                                        val info = onLicense(code)
                                        Toast.makeText(ctx, when (info.status) {
                                            LicenseStatus.VALID -> "授权成功：${info.planLabel}，剩余 ${info.remainDays} 天"
                                            LicenseStatus.EXPIRED -> "授权码已过期 ${-info.remainDays} 天"
                                            LicenseStatus.DEVICE_MISMATCH -> "设备不匹配：${info.detail}"
                                            LicenseStatus.INVALID -> "授权码无效：${info.detail}"
                                        }, Toast.LENGTH_LONG).show()
                                        if (info.status == LicenseStatus.VALID) code = ""
                                    }
                                }
                            }
                        }
                    }, modifier = Modifier.fillMaxWidth()) { Text("验证并应用") }
                }
            }
            // ③ 作者签发区：仅作者可见，普通用户不再看到两张卡发懵
            if (RoleGate.canSign(role)) {
                Text("③ 作者签发区（仅作者可见）", style = MaterialTheme.typography.labelLarge, color = OK)
                SignCard(ctx, deviceId)
            }
        }
        // v0.7.63 权益矩阵：唯一真源 RightsTable.ROWS（展示与门禁同源，禁在这里内联复制）
        // 格值 "+"=绿圈开放 "-"=红圈不开放 其余=配额文本原样显示
        if (rightsOpen == "权益速览") PanelCard(Modifier.fillMaxWidth()) {
            val rightsMatrix = RightsTable.ROWS
            val hiCol = when (displayRole) {
                Role.GUEST -> 0
                Role.USER -> 1
                Role.TRIAL -> 2
                Role.DIAMOND -> 3
                Role.AUTHOR -> 4
            }
            Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("等级权益一览（绿●开放 · 红●不开放 · 数字=配额/线程）",
                        style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    Text("复制", fontSize = 11.sp, color = CRYSTAL_PRIMARY, modifier = Modifier.clickable {
                        val cm = ctx.getSystemService(android.content.Context.CLIPBOARD_SERVICE) as android.content.ClipboardManager
                        cm.setPrimaryClip(android.content.ClipData.newPlainText("权益说明",
                            "等级权益一览（绿●开放 红●不开放 数字=配额/线程）\n" +
                            rightsMatrix.joinToString("\n") { row ->
                                row.split("|").let { p ->
                                    if (p[0].startsWith("#")) p[0].removePrefix("#")
                                    else p[0] + "：" + p.drop(1).mapIndexed { i, v ->
                                        listOf("青铜", "黄金", "体验", "钻石", "星耀")[i] + "=" +
                                        (if (v == "+") "开放" else if (v == "-") "不开放" else v)
                                    }.joinToString(" ")
                                }
                            }))
                        Toast.makeText(ctx, "权益说明已复制", Toast.LENGTH_SHORT).show()
                    })
                }
                // 表头：功能 + 五档（当前档位浅黄高亮）
                Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(8.dp))
                    .background(CRYSTAL_PRIMARY.copy(alpha = 0.10f)).padding(horizontal = 4.dp, vertical = 3.dp)) {
                    Text("功能", fontSize = 9.sp, fontWeight = FontWeight.Bold, color = CRYSTAL_PRIMARY,
                        modifier = Modifier.weight(2.2f))
                    listOf("青铜", "黄金", "体验", "钻石", "星耀").forEachIndexed { i, t ->
                        Text(t, fontSize = 9.sp, fontWeight = FontWeight.Bold,
                            color = if (i == hiCol) CRYSTAL_PRIMARY else Color(0xFF2F2B3A),
                            textAlign = TextAlign.Center,
                            modifier = Modifier.weight(0.78f)
                                .background(if (i == hiCol) Color(0xFFFFF7DD) else Color.Transparent))
                    }
                }
                rightsMatrix.forEach { row ->
                    val p = row.split("|")
                    if (p[0].startsWith("#")) {
                        Text(p[0].removePrefix("#"), fontSize = 10.sp, fontWeight = FontWeight.Bold,
                            color = CRYSTAL_PRIMARY,
                            modifier = Modifier.fillMaxWidth().clip(RoundedCornerShape(6.dp))
                                .background(Color(0xFFE6F4EA)).padding(horizontal = 6.dp, vertical = 2.dp))
                    } else {
                        Row(Modifier.fillMaxWidth().padding(horizontal = 4.dp, vertical = 1.dp),
                            verticalAlignment = Alignment.CenterVertically) {
                            Text(p[0], fontSize = 8.5.sp, color = Color(0xFF2F2B3A),
                                modifier = Modifier.weight(2.2f))
                            p.drop(1).forEachIndexed { i, v ->
                                val open = v == "+"
                                val shut = v == "-"
                                Box(Modifier.weight(0.78f).height(20.dp)
                                    .clip(RoundedCornerShape(4.dp))
                                    .background(if (i == hiCol) Color(0xFFFFF7DD) else Color.Transparent),
                                    contentAlignment = Alignment.Center) {
                                    if (open || shut) {
                                        Text("●", fontSize = 11.sp, color = if (open) OK else BAD)
                                    } else {
                                        Text(v, fontSize = 7.5.sp, color = Color.Gray)
                                    }
                                }
                            }
                        }
                    }
                }
                Divider(Modifier.padding(vertical = 2.dp))
                Text("如何升级等级", style = MaterialTheme.typography.labelLarge, color = OK)
                Text("① 青铜→黄金：连签 7 天或 USER 码；② 体验：作者 24h 码（同钻石、到期回落、每设备一次）；③ 黄金→钻石：DIAMOND 码；④ 星耀：仅作者。到「授权码升级」验证即时生效。",
                    style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                Text("口径：绿●=该档开放、红●=不开放、数字=每板块每日配额或线程上限；当前生效档位浅黄高亮。授权码绑设备号+到期，换机需重签；积分只换配额不换功能门禁。",
                    style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                if (authorBaseline) Text("作者切档请到「账号系统」→", fontSize = 10.5.sp, color = BAD)
            }
        }
        // 下载线程档位：青铜锁16(仅8/16)/黄金上限32/体验钻石星耀上限64（与 Prefs/RoleGate 同源）
        if (rightsOpen == "下载线程") PanelCard(Modifier.fillMaxWidth()) {
            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("下载线程档位（并发分片）", style = MaterialTheme.typography.titleSmall)
                Text("档位越高通常越快。青铜默认 16、仅可在 8/16 间切换；黄金上限 32；体验/钻石/星耀可选 8/16/32/64。",
                    style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                val currentChunks = remember { mutableIntStateOf(Prefs.chunks(ctx)) }
                val threadOpts = Prefs.optionsFor(role)
                val threadCap = RoleGate.threadCap(role)
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    threadOpts.forEach { n ->
                        FilterChip(
                            selected = currentChunks.intValue == n,
                            onClick = {
                                if (n > threadCap) {
                                    Toast.makeText(ctx, "当前等级线程上限 $threadCap", Toast.LENGTH_SHORT).show()
                                } else {
                                    Prefs.setChunks(ctx, n)
                                    currentChunks.intValue = n
                                    Toast.makeText(ctx, "下载线程已设为 $n", Toast.LENGTH_SHORT).show()
                                }
                            },
                            label = { Text("$n 线程") },
                            enabled = n <= threadCap,
                        )
                    }
                }
            }
        }
        if (rightsOpen == "下载线程") PanelCard(Modifier.fillMaxWidth()) {
            Row(Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text("云端同步（众包）", style = MaterialTheme.typography.titleSmall)
                    Text("贡献验证结果（本地监测照常，众包看板暂不可用）", style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                }
                Switch(checked = sync, onCheckedChange = {
                    sync = it; mr.optIn = it
                    Toast.makeText(ctx, if (it) "已开启贡献" else "已关闭贡献（本地监测照常）", Toast.LENGTH_SHORT).show()
                })
            }
        }
        Text("v${com.netdisk.app.BuildConfig.APP_VERSION} · 真身版（pan.py + 离线授权 + 众包看板）", style = MaterialTheme.typography.bodySmall, color = Color.Gray)
    }
}

/** 签到升级权益卡（方案 v2）：青铜→黄金→钻石(付费)→星耀(作者)
 *  P0.62 根治归零：读失败抛错→禁止写回覆盖；本地时区算天；每步写 append-only 流水台账。 */
@Composable
private fun CheckInCard(role: Role, license: LicenseInfo, deviceId: String) {
    val ctx = LocalContext.current
    val ledger = remember { LedgerStore(ctx, deviceId, role == Role.AUTHOR) }
    val today = localEpochDay()
    // 读失败保留上次有效状态，绝不折叠成 State() 再写回（那是归零的元凶）
    var state by remember { mutableStateOf<CheckInEngine.State?>(null) }
    var msg by remember { mutableStateOf("") }
    var showLogs by remember { mutableStateOf(false) }
    var logs by remember { mutableStateOf<List<CloudLedger.CheckinLog>>(emptyList()) }
    val scope = rememberCoroutineScope()

    LaunchedEffect(Unit) {
        state = try { ledger.loadCheckIn() } catch (e: Exception) {
            msg = "签到状态读取失败，未写入云端（数据未被覆盖）：${e.message ?: "未知"}"
            null
        }
    }
    // 基线档位跟随授权码角色，但只在本地内存同步，绝不因 role 变化就 saveCheckIn
    val baseTier = Tier.baseOf(role)
    LaunchedEffect(role) { state?.let { state = it.copy(baseTier = baseTier) } }

    val cur = state
    if (cur == null) {
        PanelCard(Modifier.fillMaxWidth()) {
            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("签到升级 · 权益", style = MaterialTheme.typography.titleSmall)
                if (msg.isBlank()) Text("正在读取签到状态…", style = MaterialTheme.typography.bodySmall, color = Color.Gray)
            }
        }
        if (msg.isNotBlank()) Text(msg, style = MaterialTheme.typography.bodySmall, color = WARN)
        return
    }

    val effective = CheckInEngine.effectiveTier(cur, today)
    val signedToday = cur.lastDay == today

    fun logStep(action: String, before: CheckInEngine.State, after: CheckInEngine.State, delta: Int) {
        ledger.appendCheckinLog(action, today, delta, after.streak,
            "连${before.streak}→${after.streak}天 积分${CheckInEngine.pointsText(before.totalHalfPoints)}→${CheckInEngine.pointsText(after.totalHalfPoints)}")
    }

    PanelCard(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("签到升级 · 权益", style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                Surface(color = CRYSTAL_PRIMARY.copy(alpha = 0.14f), shape = RoundedCornerShape(12.dp)) {
                    Text(" ${effective.label} ", color = CRYSTAL_PRIMARY,
                        style = MaterialTheme.typography.labelLarge, modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp))
                }
            }
            Row(horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                Text("连续 ${cur.streak} 天", style = MaterialTheme.typography.bodyMedium)
                Text("积分 ${CheckInEngine.pointsText(cur.totalHalfPoints)}", style = MaterialTheme.typography.bodyMedium)
                Text("补签卡 ${cur.cards}", style = MaterialTheme.typography.bodyMedium)
            }
            Button(onClick = {
                val r = CheckInEngine.checkIn(cur, today)
                msg = r.message
                if (r.ok) {
                    state = r.state; ledger.saveCheckIn(r.state)
                    logStep("签到", cur, r.state, 2)
                }
            }, modifier = Modifier.fillMaxWidth(), enabled = !signedToday) {
                Text(if (signedToday) "今日已签到" else "签到 +1 积分")
            }
            if (cur.cards > 0 && cur.lastDay < today - 1) {
                Button(onClick = {
                    val target = today - 1  // v0.7.62 一次补齐到昨天，补完今天签到即连续
                    val r = CheckInEngine.makeUp(cur, target, today)
                    msg = r.message
                    if (r.ok) {
                        state = r.state; ledger.saveCheckIn(r.state)
                        logStep("补签", cur, r.state, 1)
                    }
                }, modifier = Modifier.fillMaxWidth()) { Text("补签缺口 ${today - 1 - cur.lastDay} 天（保连续 · 每卡 +0.5 积分）") }
            }
            TextButton(onClick = {
                val r = CheckInEngine.exchangeCard(cur)
                msg = r.message
                if (r.ok) {
                    state = r.state; ledger.saveCheckIn(r.state)
                    logStep("兑换补签卡", cur, r.state, -40)
                }
            }) { Text("20 积分兑换 1 张补签卡") }
            TextButton(onClick = {
                showLogs = !showLogs
                if (showLogs) scope.launch {
                    logs = withContext(Dispatchers.IO) { ledger.loadCheckinLogs() }
                }
            }) { Text(if (showLogs) "收起签到台账" else "查看签到台账（可追溯）") }
            if (showLogs) {
                if (logs.isEmpty()) Text("暂无签到记录（或云端读取失败）", style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                else for (l in logs) {
                    val d = java.text.SimpleDateFormat("MM-dd HH:mm", java.util.Locale.getDefault())
                        .format(java.util.Date(l.ts * 1000))
                    Text("$d · ${l.action} · ${l.note}", style = MaterialTheme.typography.bodySmall)
                }
            }
            if (msg.isNotBlank()) Text(msg, style = MaterialTheme.typography.bodySmall,
                color = if (msg.contains("失败")) WARN else CRYSTAL_PRIMARY)
            Text("连续 7 天解锁黄金配额 7 天，满 1 个月转永久；断签归零、临时权益回落。签到/积分只加配额，不加任何功能：搜索、删文件、中台等功能只看授权码。钻石须 DIAMOND 码（签到不可达），星耀仅作者 AUTHOR 码。补签卡可转赠，20 积分换 1 张，一次补齐所有缺口。每次签到记入台账，出问题可查。签到数据存本机、暂不跨设备同步（云账本实例隔离中，诊断中心可见 LEDGER-CLOUD-01）。",
                style = MaterialTheme.typography.labelSmall, color = Color.Gray)
        }
    }
}

/** 密码箱覆盖的命名空间（箱内展示名）。nav 不隐藏（保入口常驻），故不列入。 */
private val VAULT_NS = mapOf(
    "home" to "首页入口", "cloud" to "云盘平台", "pipeline" to "工坊",
    "console" to "中台", "profile" to "权益", "treasure" to "SOP", "cloudstate" to "五态分类",
)

/**
 * 权益密码箱（P0.66）：静默隐藏项的恢复入口。
 * 全员不强制改密：初始密码 DmaxPro908 长期有效，改密/安全问答降为箱内可选入口。
 * 作者默认已开通但进箱同样要输密码。忘记密码：答对安全问答 → 回初始密码（不扣积分）。
 * 全程本地、不碰云端、零费用；积分读写全部走 IO + try-catch，杜绝主线程网络崩溃。
 */
@Composable
private fun VaultScreen(role: Role, license: LicenseInfo, deviceId: String) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    val exempt = VaultStore.isExempt(role)
    val opened = exempt || VaultStore.isOpened(ctx)
    var stage by remember { mutableStateOf(if (opened) "unlock" else "gate") }
    var pwdInput by remember { mutableStateOf("") }
    var newPwd by remember { mutableStateOf("") }
    var newPwd2 by remember { mutableStateOf("") }
    var question by remember { mutableStateOf("") }
    var answer by remember { mutableStateOf("") }
    var ansInput by remember { mutableStateOf("") }
    var msg by remember { mutableStateOf("") }
    var pts by remember { mutableStateOf<String?>(null) }  // v0.7.62 半分显示：存格式化文本
    var hidden by remember(VaultState.hiddenVersion) {
        mutableStateOf(OrderStore.allHidden(ctx, VAULT_NS))
    }
    val ledger = remember { LedgerStore(ctx, deviceId, role == Role.AUTHOR) }

    // 崩溃根治：积分读写全部 IO + try-catch；读取失败保留 null，禁止当 0、禁止写回
    fun refreshPoints() {
        scope.launch(Dispatchers.IO) {
            val v = try { CheckInEngine.pointsText(ledger.loadCheckIn().totalHalfPoints) } catch (e: Exception) { null }
            withContext(Dispatchers.Main) { pts = v }
        }
    }
    // 返回 null 表示成功；失败返回中文原因。全程 IO，不阻塞主线程。
    suspend fun trySpend(costHalf: Int, action: String): String? = withContext(Dispatchers.IO) {
        try {
            val st = ledger.loadCheckIn()
            if (st.totalHalfPoints < costHalf) {
                "积分不足（需 ${costHalf / 2} 积分，现有 ${CheckInEngine.pointsText(st.totalHalfPoints)}）"
            } else {
                val after = st.copy(totalHalfPoints = st.totalHalfPoints - costHalf)
                ledger.saveCheckIn(after)
                ledger.appendCheckinLog(action, localEpochDay(), -costHalf, after.streak,
                    "密码箱$action，剩余 ${CheckInEngine.pointsText(after.totalHalfPoints)} 积分")
                null
            }
        } catch (e: Exception) { "积分读取失败，未扣费：${e.message ?: "未知"}" }
    }
    LaunchedEffect(stage) { if (stage == "gate") refreshPoints() }
    fun refresh() { hidden = OrderStore.allHidden(ctx, VAULT_NS) }

    // 滚动交给 AppShell 外层 Column(verticalScroll(pageScroll))：内层再套 verticalScroll
    // 会因父级无限高度约束触发 IllegalStateException（真机栈已证实），故此处不套。
    Column(Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Text("🔒 权益密码箱", style = MaterialTheme.typography.titleLarge, color = CRYSTAL_PRIMARY)
        Text("各板块长按图标拖到顶部即可隐藏，隐藏项只标记可见性、不删除；在这里凭密码恢复。全程本机存储、不联网。初始密码 DmaxPro908 长期有效，不强制改密。",
            style = MaterialTheme.typography.bodySmall, color = Color.Gray)
        if (exempt) Text("作者默认已开通，进箱同样需输密码（初始 DmaxPro908 或你自设的密码）。",
            style = MaterialTheme.typography.bodySmall, color = OK)

        when (stage) {
            "gate" -> {
                Text("密码箱未开通。开通方式（二选一）：", style = MaterialTheme.typography.titleSmall)
                Text("当前积分：${pts?.toString() ?: "读取失败"}（60 积分 = 120 半分）",
                    style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                Button(onClick = {
                    scope.launch {
                        val err = trySpend(VaultStore.OPEN_COST_HALF, "开通密码箱")
                        if (err == null) {
                            VaultStore.setOpened(ctx); stage = "unlock"
                            msg = "已开通，请输入密码（初始 DmaxPro908 长期有效）"
                        } else msg = err
                    }
                }, modifier = Modifier.fillMaxWidth()) { Text("① 60 积分兑换开通") }
                val diamondOK = license.role == Role.DIAMOND || VaultStore.tierQualifies(Tier.baseOf(role))
                Button(onClick = {
                    if (diamondOK) {
                        VaultStore.setOpened(ctx); stage = "unlock"
                        msg = "钻石等级自动开通，请输入密码（初始 DmaxPro908 长期有效）"
                    } else msg = "需钻石等级（DIAMOND 授权码）方可免费开通"
                }, modifier = Modifier.fillMaxWidth(), enabled = diamondOK) {
                    Text("② 钻石等级免费开通${if (!diamondOK) "（当前未达）" else ""}")
                }
            }
            "unlock" -> {
                OutlinedTextField(value = pwdInput, onValueChange = { pwdInput = it },
                    label = { Text("密码箱密码") }, singleLine = true,
                    visualTransformation = PasswordVisualTransformation(), modifier = Modifier.fillMaxWidth())
                Button(onClick = {
                    if (VaultStore.verifyPwd(ctx, pwdInput)) { pwdInput = ""; stage = "inside" }
                    else msg = "密码错误"
                }, modifier = Modifier.fillMaxWidth()) { Text("进入密码箱") }
                TextButton(onClick = { stage = "reset"; msg = "" }) { Text("忘记密码？用安全问题重置（不扣积分）") }
            }
            "setup" -> {
                Text("修改密码与安全问答（可选 · 不扣积分）：", style = MaterialTheme.typography.titleSmall)
                OutlinedTextField(value = newPwd, onValueChange = { newPwd = it },
                    label = { Text("新密码") }, singleLine = true,
                    visualTransformation = PasswordVisualTransformation(), modifier = Modifier.fillMaxWidth())
                OutlinedTextField(value = newPwd2, onValueChange = { newPwd2 = it },
                    label = { Text("确认新密码") }, singleLine = true,
                    visualTransformation = PasswordVisualTransformation(), modifier = Modifier.fillMaxWidth())
                OutlinedTextField(value = question, onValueChange = { question = it },
                    label = { Text("安全问题（如：我第一台网盘是啥）") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                OutlinedTextField(value = answer, onValueChange = { answer = it },
                    label = { Text("答案（忘记密码时凭它重置）") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                Button(onClick = {
                    when {
                        newPwd.isBlank() || newPwd != newPwd2 -> msg = "两次密码不一致或为空"
                        question.isBlank() || answer.isBlank() -> msg = "安全问答不能为空"
                        else -> {
                            VaultStore.setPwd(ctx, newPwd.trim())
                            VaultStore.setSecurity(ctx, question, answer)
                            newPwd = ""; newPwd2 = ""; answer = ""
                            VaultState.unlocked = true; stage = "inside"
                            msg = "新密码已生效，初始密码 DmaxPro908 仍可继续使用"
                        }
                    }
                }, modifier = Modifier.fillMaxWidth()) { Text("保存（可选）") }
                TextButton(onClick = { stage = "inside"; msg = "" }) { Text("暂不修改，返回箱内") }
            }
            "reset" -> {
                Text("安全问题：${VaultStore.securityQuestion(ctx).ifBlank { "（未设置）" }}",
                    style = MaterialTheme.typography.bodyMedium)
                OutlinedTextField(value = ansInput, onValueChange = { ansInput = it },
                    label = { Text("你的答案") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                Text("答对安全问答即可重置，不扣任何积分。密码回到初始 DmaxPro908（长期有效，可继续用，也可在箱内改成你自己的）。",
                    style = MaterialTheme.typography.labelSmall, color = Color.Gray)
                Button(onClick = {
                    if (!VaultStore.hasSecurity(ctx)) { msg = "尚未设置安全问题，无法重置"; return@Button }
                    if (!VaultStore.verifyAnswer(ctx, ansInput)) { msg = "答案错误"; return@Button }
                    VaultStore.setPwd(ctx, VaultStore.INITIAL_PWD)
                    ansInput = ""; stage = "inside"
                    msg = "重置成功（未扣积分），初始密码 DmaxPro908 已恢复，可继续使用"
                }, modifier = Modifier.fillMaxWidth()) { Text("验证并重置（免积分）") }
                TextButton(onClick = { stage = "unlock"; msg = "" }) { Text("返回") }
            }
            "inside" -> {
                Text("箱内隐藏项（${hidden.size}）：", style = MaterialTheme.typography.titleSmall)
                if (hidden.isEmpty()) Text("暂无隐藏项。长按任意板块图标拖到顶部即可隐藏。",
                    style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                for ((ns, id) in hidden) {
                    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text("${VAULT_NS[ns] ?: ns} · $id", style = MaterialTheme.typography.bodySmall,
                            modifier = Modifier.weight(1f))
                        TextButton(onClick = {
                            OrderStore.restore(ctx, ns, id); refresh()
                            Toast.makeText(ctx, "已恢复到 $id", Toast.LENGTH_SHORT).show()
                        }) { Text("恢复") }
                    }
                }
                TextButton(onClick = { stage = "setup"; question = VaultStore.securityQuestion(ctx); msg = "" }) {
                    Text("修改密码 / 安全问答（可选 · 不扣积分）")
                }
                TextButton(onClick = { VaultState.lock(); stage = "unlock"; msg = "" }) { Text("锁定密码箱") }
            }
        }
        if (msg.isNotBlank()) Text(msg, style = MaterialTheme.typography.bodySmall,
            color = if (msg.contains("失败") || msg.contains("错误") || msg.contains("不足") || msg.contains("未达")) WARN else CRYSTAL_PRIMARY)
    }
}

// ══════════════════════════════════════════════════════════════
// 账号系统 UI（P105）：账号卡 / 注册登录弹层 / 用户账台面板
// 零成本账号密码 + 邀请裂变；复用米色 token（PanelCard/CRYSTAL_PRIMARY）
// ══════════════════════════════════════════════════════════════

/** 账号状态卡：未登录显示登录/注册入口，已登录显示账号+邀请码+复制。挂在权益页顶部。 */
@Composable
fun AccountCard(deviceId: String, onRefresh: () -> Unit = {}, accountRole: String = "",
                displayRole: Role = Role.GUEST, authorBaseline: Boolean = false,
                onTierChanged: (String) -> Unit = {}, onRestoreAuthor: () -> Unit = {},
                onNavigate: (String) -> Unit = {}) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    var acct by remember { mutableStateOf(AccountStore.account(ctx)) }
    var invite by remember { mutableStateOf(AccountStore.inviteCode(ctx)) }
    // 身份显示优先用服务端账本真值（whoami），避免注册时写死 GUEST 的缓存过期误导；空则回落本地会话。
    var role by remember { mutableStateOf(accountRole.ifBlank { AccountStore.session(ctx)?.role ?: "GUEST" }) }
    // whoami 异步回传后刷新身份显示；登出（acct 空）不同步，避免被旧真值改回作者。
    LaunchedEffect(accountRole) { if (acct.isNotBlank() && accountRole.isNotBlank()) role = accountRole }
    var showDlg by remember { mutableStateOf(false) }
    var showInvite by remember { mutableStateOf(false) }
    var msg by remember { mutableStateOf("") }
    PanelCard(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(14.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("👤 账号", fontSize = 14.sp, fontWeight = FontWeight.Bold, color = Color(0xFF2F2B3A))
                Spacer(Modifier.weight(1f))
                Text("换机不丢资料", fontSize = 10.sp, color = CRYSTAL_PRIMARY)
            }
            Spacer(Modifier.height(8.dp))
            if (acct.isBlank()) {
                Text("未登录 · 注册后资料（资源/群聊/签到/角色）跟账号走，换机登录即恢复。",
                    fontSize = 11.5.sp, color = Color.Gray)
                Spacer(Modifier.height(8.dp))
                Button(onClick = { showDlg = true }, modifier = Modifier.fillMaxWidth()) {
                    Text("登录 / 注册账号")
                }
            } else {
                // v0.2.22 重设计：头部（头像+账号名+徽章）→ 邀请码盒+复制 → 邀请好友主按钮+弱化退出 → 当前权益胶囊 → 作者档位区
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.size(42.dp).clip(RoundedCornerShape(13.dp))
                        .background(CRYSTAL_PRIMARY), contentAlignment = Alignment.Center) {
                        Text("👤", fontSize = 20.sp)
                    }
                    Spacer(Modifier.width(11.dp))
                    Text(acct, fontSize = 17.sp, fontWeight = FontWeight.Bold, color = Color(0xFF2F2B3A),
                        maxLines = 1, modifier = Modifier.weight(1f))
                    LevelBadge(displayRole)
                }
                Text("换机不丢资料", fontSize = 11.sp, color = Color(0xFF555570),
                    modifier = Modifier.padding(start = 53.dp, top = 6.dp))
                Spacer(Modifier.height(12.dp))
                Box(Modifier.fillMaxWidth().height(1.dp).background(CRYSTAL_PRIMARY.copy(alpha = 0.13f)))
                Spacer(Modifier.height(12.dp))
                Text("我的邀请码", fontSize = 12.sp, fontWeight = FontWeight.SemiBold, color = Color(0xFF555570))
                Spacer(Modifier.height(7.dp))
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Box(Modifier.weight(1f).clip(RoundedCornerShape(11.dp)).background(Color(0xFFF0EEFA))
                        .padding(horizontal = 13.dp, vertical = 11.dp)) {
                        Text(invite, fontSize = 15.sp, fontWeight = FontWeight.Bold, color = Color(0xFF1A1A2E))
                    }
                    Box(Modifier.clip(RoundedCornerShape(11.dp)).background(Color(0xFFE8E3F8))
                        .clickable {
                            val cm = ctx.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                            cm.setPrimaryClip(ClipData.newPlainText("邀请码", invite))
                            Toast.makeText(ctx, "邀请码已复制", Toast.LENGTH_SHORT).show()
                        }
                        .padding(horizontal = 15.dp, vertical = 13.dp)) {
                        Text("复制", fontSize = 13.sp, fontWeight = FontWeight.Bold, color = CRYSTAL_PRIMARY)
                    }
                }
                Text("点「复制」发给好友即可邀请 · 每码最多邀 50 人", fontSize = 10.5.sp, color = Color(0xFF555570),
                    modifier = Modifier.padding(top = 7.dp))
                Spacer(Modifier.height(12.dp))
                Button(onClick = { showInvite = true }, modifier = Modifier.fillMaxWidth().height(46.dp),
                    shape = RoundedCornerShape(12.dp)) {
                    Text("邀请好友", fontSize = 14.sp, fontWeight = FontWeight.Bold)
                }
                TextButton(onClick = {
                    AccountStore.logout(ctx)
                    acct = ""; invite = ""; role = "GUEST"; msg = "已退出登录"
                    onRefresh()
                }, modifier = Modifier.align(Alignment.CenterHorizontally)) {
                    Text("退出登录", color = Color(0xFF555570), fontSize = 12.sp)
                }
                // v0.7.58 去重：原「② 功能等级·当前生效」（徽章+配额+5项权限清单）删除——与「权益速览」重复。
                // 等级权益唯一真源在「权益速览」；此处只留一行状态 + 跳转指针，两卡不再各说一遍当前等级。
                Spacer(Modifier.height(6.dp))
                Box(Modifier.fillMaxWidth().height(1.dp).background(CRYSTAL_PRIMARY.copy(alpha = 0.13f)))
                Spacer(Modifier.height(12.dp))
                Text("当前权益", fontSize = 12.sp, fontWeight = FontWeight.SemiBold, color = Color(0xFF555570))
                Spacer(Modifier.height(8.dp))
                val curTier = Tier.baseOf(displayRole)
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(7.dp)) {
                    Text("当前身份：", fontSize = 11.sp, color = Color.Gray)
                    LevelBadge(displayRole)
                    Box(Modifier.clip(RoundedCornerShape(7.dp)).background(Color(0xFFE8E3F8))
                        .padding(horizontal = 9.dp, vertical = 4.dp)) {
                        Text(if (authorBaseline) "作者" else curTier.label,
                            fontSize = 11.sp, fontWeight = FontWeight.SemiBold, color = CRYSTAL_PRIMARY)
                    }
                    Box(Modifier.clip(RoundedCornerShape(7.dp)).background(Color(0xFFF0EEFA))
                        .padding(horizontal = 9.dp, vertical = 4.dp)) {
                        Text(if (Tier.isExempt(curTier)) "配额不限" else "${curTier.dailyQuota} 条/板块",
                            fontSize = 11.sp, fontWeight = FontWeight.SemiBold, color = Color(0xFF555570))
                    }
                    Spacer(Modifier.weight(1f))
                    Text("查看权益 →", fontSize = 11.sp, color = CRYSTAL_PRIMARY,
                        modifier = Modifier.clickable { onNavigate("权益速览") })
                }
                // ③ 作者切档区（五档胶囊 + 恢复作者小字后门）：仅作者 baseline 可见，普通用户永不见
                if (authorBaseline) {
                    Spacer(Modifier.height(10.dp))
                    Box(Modifier.fillMaxWidth().height(1.dp).background(BAD.copy(alpha = 0.25f)))
                    Spacer(Modifier.height(8.dp))
                }
                if (authorBaseline) AuthorTierSwitchCard(ctx, onTierChanged, onRestoreAuthor)
                // v0.7.86 源头根治：作者号但切档卡未出现（whoami 单次失败被吞）时，给出失败原因+重试入口。
                // 只在本机账号是作者身份(role==AUTHOR)却未点亮 baseline 时显示，普通用户永不见。
                if (!authorBaseline && role == "AUTHOR") {
                    Spacer(Modifier.height(8.dp))
                    val why = AppNav.whoamiErr.ifBlank { "身份未识别（云端校验未完成）" }
                    Text("作者身份未识别：$why", fontSize = 10.5.sp, color = BAD)
                    TextButton(onClick = { AppNav.retryIdentity?.invoke() }, enabled = !AppNav.whoamiBusy) {
                        Text(if (AppNav.whoamiBusy) "识别中…" else "🔄 重新识别作者身份", fontSize = 11.sp)
                    }
                }
            }
            if (msg.isNotBlank()) Text(msg, fontSize = 11.sp, color = CRYSTAL_PRIMARY)
        }
    }
    if (showDlg) AccountDialog(deviceId, onDismiss = { showDlg = false }, onDone = { m, a, i, r ->
        showDlg = false
        acct = a; invite = i; role = r; msg = m
        onRefresh()
    })
    if (showInvite) InviteCenterDialog(account = AccountStore.account(ctx),
        pwdHash = AccountStore.hash(ctx), onDismiss = { showInvite = false })
}

/** 我的邀请中心：用户自助生成好友码 + 看邀请数据（我邀请的人/各码用量）。凭本地 hash 自证。 */
@Composable
fun InviteCenterDialog(account: String, pwdHash: String, onDismiss: () -> Unit) {
    val ctx = LocalContext.current
    var invites by remember { mutableStateOf<AccountClient.Invites?>(null) }
    var msg by remember { mutableStateOf("加载中…") }
    var busy by remember { mutableStateOf(false) }
    fun refresh() {
        CoroutineScope(Dispatchers.IO).launch {
            val r = AccountClient.myInvites(account, pwdHash)
            invites = r.invites
            msg = if (r.ok && r.invites != null) "已邀 ${r.invites!!.invited} 人 · 剩余 ${r.invites!!.remain} 名额"
                  else "加载失败：${r.msg}"
        }
    }
    LaunchedEffect(Unit) { refresh() }
    AlertDialog(onDismissRequest = onDismiss, title = { Text("🌱 我的邀请") }, text = {
        Column(Modifier.verticalScroll(rememberScrollState())) {
            Text("账号：$account", fontSize = 12.sp, color = Color.Gray)
            if (msg.isNotBlank()) Text(msg, fontSize = 11.5.sp, color = CRYSTAL_PRIMARY)
            Spacer(Modifier.height(8.dp))
            val iv = invites
            if (iv != null) {
                Row(horizontalArrangement = Arrangement.SpaceEvenly, modifier = Modifier.fillMaxWidth()) {
                    Text("已邀 ${iv.invited} 人", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = CRYSTAL_PRIMARY)
                    Text("剩余 ${iv.remain}", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = CRYSTAL_PRIMARY)
                }
                Spacer(Modifier.height(8.dp))
                Text("我的邀请码（点码复制，发给好友）", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = Color(0xFF6B6552))
                iv.codes.forEach { c ->
                    Text("${c.code}　${c.used}/${c.max}", fontSize = 12.sp, color = Color(0xFF8A6A12),
                        modifier = Modifier.padding(vertical = 3.dp).clickable {
                            val cm = ctx.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                            cm.setPrimaryClip(ClipData.newPlainText("邀请码", c.code))
                            Toast.makeText(ctx, "邀请码已复制", Toast.LENGTH_SHORT).show()
                        })
                }
                Button(onClick = {
                    if (busy) return@Button
                    busy = true; msg = "生成中…"
                    CoroutineScope(Dispatchers.IO).launch {
                        val r = AccountClient.inviteSeed(account, pwdHash, 50)
                        busy = false
                        msg = if (r.ok) "新好友码已生成：${r.inviteCode}" else "生成失败：${r.msg}"
                        if (r.ok) refresh()
                    }
                }, modifier = Modifier.fillMaxWidth()) { Text("＋ 生成新种子码（每码 50 人）") }
                if (iv.people.isNotEmpty()) {
                    Spacer(Modifier.height(6.dp))
                    Text("我邀请的人", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = Color(0xFF6B6552))
                    iv.people.forEach { p ->
                        Row(Modifier.fillMaxWidth().padding(vertical = 3.dp), horizontalArrangement = Arrangement.SpaceBetween) {
                            Text(p.account, fontSize = 12.sp, color = Color(0xFF2F2B3A))
                        }
                    }
                } else {
                    Text("还没有邀请到人，把邀请码发给好友吧", fontSize = 11.sp, color = Color.Gray)
                }
            }
        }
    }, confirmButton = { TextButton(onClick = onDismiss) { Text("关闭") } })
}

/** 注册/登录弹层：账号+密码+邀请码；密码本地 PBKDF2 后过网，明文不落盘。 */
@Composable
fun AccountDialog(deviceId: String, onDismiss: () -> Unit, onDone: (String, String, String, String) -> Unit) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    var tab by remember { mutableIntStateOf(0) }   // 默认登录（用户绝大多数是登录；上次默认注册致选错入口）
    var account by remember { mutableStateOf("") }
    var pwd by remember { mutableStateOf("") }
    var invite by remember { mutableStateOf("") }
    var adminToken by remember { mutableStateOf("") }   // 作者口令（可选）：仅作者豁免设备绑定
    var msg by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var step by remember { mutableStateOf("") }   // B块：分步进度文案
    var seedLoading by remember { mutableStateOf(false) }   // A块：一键填种子码加载态
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(if (tab == 0) "账号登录" else "注册账号") },
        text = {
            Column {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    FilterChip(
                        selected = tab == 0,
                        onClick = { tab = 0; msg = ""; step = "" },
                        label = { Text("登 录", fontWeight = if (tab == 0) FontWeight.Bold else FontWeight.Medium) },
                        leadingIcon = { Text("🔑", fontSize = 13.sp) },
                        colors = FilterChipDefaults.filterChipColors(
                            selectedContainerColor = CRYSTAL_PRIMARY,
                            selectedLabelColor = Color.White,
                            selectedLeadingIconColor = Color.White,
                            containerColor = Color(0xFFF3F0FA),
                            labelColor = Color(0xFF6B6552)
                        )
                    )
                    Spacer(Modifier.width(8.dp))
                    FilterChip(
                        selected = tab == 1,
                        onClick = { tab = 1; msg = ""; step = "" },
                        label = { Text("注 册", fontWeight = if (tab == 1) FontWeight.Bold else FontWeight.Medium) },
                        leadingIcon = { Text("✍️", fontSize = 13.sp) },
                        colors = FilterChipDefaults.filterChipColors(
                            selectedContainerColor = CRYSTAL_PRIMARY,
                            selectedLabelColor = Color.White,
                            selectedLeadingIconColor = Color.White,
                            containerColor = Color(0xFFF3F0FA),
                            labelColor = Color(0xFF6B6552)
                        )
                    )
                }
                Spacer(Modifier.height(10.dp))
                OutlinedTextField(value = account, onValueChange = { account = it.trim().lowercase() },
                    label = { Text("账号（3-32位字母数字，自动转小写）") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                OutlinedTextField(value = pwd, onValueChange = { pwd = it },
                    label = { Text("密码") }, singleLine = true,
                    visualTransformation = PasswordVisualTransformation(), modifier = Modifier.fillMaxWidth())
                if (tab == 1) {
                    OutlinedTextField(value = invite, onValueChange = { invite = it.trim().uppercase() },
                        label = { Text("邀请码（种子码/好友邀请码）") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                    TextButton(onClick = {
                        seedLoading = true; msg = ""
                        scope.launch(Dispatchers.IO) {
                            val r = AccountClient.published()
                            withContext(Dispatchers.Main) {
                                seedLoading = false
                                if (r.ok && r.published != null && r.published!!.code.isNotBlank()) {
                                    invite = r.published!!.code
                                    msg = "已填入公开种子码 ${r.published!!.code}，点确定完成注册"
                                } else {
                                    msg = "未取到公开种子码：${r.msg}。请向好友获取邀请码"
                                }
                            }
                        }
                    }, enabled = !seedLoading) {
                        Text(if (seedLoading) "获取中…" else "一键填入公开种子码", fontSize = 11.5.sp)
                    }
                    Text("没有邀请码？点上方一键填入公开种子码，或向好友获取。", fontSize = 10.5.sp, color = Color.Gray)
                    OutlinedTextField(value = adminToken, onValueChange = { adminToken = it },
                        label = { Text("作者口令（可选，仅作者填，豁免设备绑定）") }, singleLine = true,
                        visualTransformation = PasswordVisualTransformation(), modifier = Modifier.fillMaxWidth())
                }
                if (step.isNotBlank()) {
                    Spacer(Modifier.height(4.dp))
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        CircularProgressIndicator(modifier = Modifier.size(14.dp), strokeWidth = 2.dp, color = CRYSTAL_PRIMARY)
                        Spacer(Modifier.width(6.dp))
                        Text(step, fontSize = 11.sp, color = CRYSTAL_PRIMARY)
                    }
                }
                if (msg.isNotBlank()) Text(msg, fontSize = 11.sp,
                    color = if (msg.contains("成功") || msg.contains("欢迎") || msg.contains("已填入")) OK else BAD)
            }
        },
        confirmButton = {
            TextButton(enabled = !busy, onClick = {
                if (account.length < 3 || pwd.length < 4) { msg = "账号≥3位、密码≥4位"; return@TextButton }
                if (tab == 1 && invite.isBlank()) {
                    msg = "请先填入邀请码：点「一键填入公开种子码」，或向好友获取"
                    return@TextButton
                }
                busy = true; msg = ""; step = "① 正在准备…"
                scope.launch(Dispatchers.IO) {
                    suspend fun ui(m: String? = null, s: String? = null) {
                        withContext(Dispatchers.Main) {
                            if (m != null) msg = m
                            if (s != null) step = s
                        }
                    }
                    try {
                        if (tab == 1) {
                            ui(s = "① 正在生成密钥…")
                            val salt = AccountStore.newSalt()
                            val hash = AccountStore.pwdHash(pwd, salt)
                            ui(s = "② 正在提交注册…")
                            val r = AccountClient.register(account, hash, salt, invite, deviceId, adminToken)
                            if (!r.ok) { ui(m = "注册失败：${r.msg}"); return@launch }
                            ui(s = "③ 正在登录…")
                            val lg = AccountClient.login(account, hash)
                            if (lg.ok && lg.me != null) {
                                AccountStore.save(ctx, account, salt, hash, r.inviteCode,
                                    lg.me.role, lg.me.tier)
                                withContext(Dispatchers.Main) {
                                    onDone("注册成功，欢迎 $account！", account, r.inviteCode, lg.me.role)
                                }
                            } else {
                                AccountStore.save(ctx, account, salt, hash, r.inviteCode)
                                withContext(Dispatchers.Main) {
                                    onDone("注册成功，请重新登录", account, r.inviteCode, "GUEST")
                                }
                            }
                        } else {
                            ui(s = "① 正在核对账号…")
                            val saltR = AccountClient.salt(account)
                            if (!saltR.ok || saltR.salt.isBlank()) {
                                val tip = if (saltR.msg.contains("不存在"))
                                    "账号不存在，请确认账号名；没注册过请切到「注册」并填邀请码"
                                else "登录失败：${saltR.msg}"
                                ui(m = tip); return@launch
                            }
                            ui(s = "② 正在验证密码…")
                            val hash = AccountStore.pwdHash(pwd, saltR.salt)
                            ui(s = "③ 正在登录…")
                            val lg = AccountClient.login(account, hash)
                            if (!lg.ok || lg.me == null) { ui(m = "登录失败：${lg.msg}"); return@launch }
                            AccountStore.save(ctx, account, saltR.salt, hash, lg.me.inviteCode,
                                lg.me.role, lg.me.tier)
                            withContext(Dispatchers.Main) {
                                onDone("欢迎回来 $account", account, lg.me.inviteCode, lg.me.role)
                            }
                        }
                    } catch (e: Exception) {
                        ui(m = "网络错误：${e.message ?: "无法连接"}")
                    } finally {
                        withContext(Dispatchers.Main) { busy = false; step = "" }
                    }
                }
            }) { Text(if (busy) "处理中" else "确定") }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text("取消") } }
    )
}

/** 用户账台面板（作者可见）：总用户/今日新增/活跃/等级分布/邀请排行榜/裂变树；作者可生成种子码。
 *  作者号免口令：账号+hash 自证，服务端查 role=AUTHOR。 */
@Composable
fun AccountBoardBody() {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    var board by remember { mutableStateOf<AccountClient.Board?>(null) }
    var msg by remember { mutableStateOf("作者号免口令：以当前登录的作者账号自证") }
    var seedCode by remember { mutableStateOf("") }
    Column {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = {
                msg = "加载中…"
                CoroutineScope(Dispatchers.IO).launch {
                    val r = AccountClient.board(AccountStore.account(ctx), AccountStore.hash(ctx))
                    board = r.board
                    msg = if (r.ok && r.board != null) "共 ${r.board.total} 位用户" else "加载失败：${r.msg}"
                }
            }) { Text("查账台") }
            Button(onClick = {
                CoroutineScope(Dispatchers.IO).launch {
                    val r = AccountClient.seed(AccountStore.account(ctx), AccountStore.hash(ctx), 50)
                    seedCode = r.inviteCode
                    msg = if (r.ok) "邀请码已生成，点码复制发给好友" else "生成失败：${r.msg}"
                }
            }) { Text("生成种子码") }
        }
        if (seedCode.isNotBlank()) {
            Text("种子码：$seedCode（每码最多邀 50 人）", fontSize = 12.sp, color = CRYSTAL_PRIMARY,
                modifier = Modifier.clickable {
                    val cm = ctx.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                    cm.setPrimaryClip(ClipData.newPlainText("种子码", seedCode))
                    Toast.makeText(ctx, "种子码已复制", Toast.LENGTH_SHORT).show()
                })
        }
        Spacer(Modifier.height(6.dp))
        // ── 两种锁：账号锁 + 设备锁（作者号自证）──────────────
        Text("封禁管理（账号锁 / 设备锁）", fontSize = 13.sp, fontWeight = FontWeight.Bold, color = CRYSTAL_PRIMARY)
        var banTarget by remember { mutableStateOf("") }
        var banMsg by remember { mutableStateOf("") }
        OutlinedTextField(value = banTarget, onValueChange = { banTarget = it },
            placeholder = { Text("账号名 或 设备号") }, modifier = Modifier.fillMaxWidth(), singleLine = true)
        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            fun doMod(ttype: String, op: String) {
                scope.launch(Dispatchers.IO) {
                    val r = AccountClient.moderate(AccountStore.account(ctx), AccountStore.hash(ctx),
                        banTarget.trim(), ttype, op)
                    withContext(Dispatchers.Main) {
                        banMsg = if (r.ok) "已${if (op == "ban") "封禁" else "解封"}" else "失败：${r.msg}"
                    }
                }
            }
            Button(onClick = { doMod("account", "ban") }, modifier = Modifier.weight(1f)) { Text("封账号", fontSize = 11.sp) }
            Button(onClick = { doMod("account", "unban") }, modifier = Modifier.weight(1f)) { Text("解账号", fontSize = 11.sp) }
            Button(onClick = { doMod("device", "ban") }, modifier = Modifier.weight(1f)) { Text("封设备", fontSize = 11.sp) }
            Button(onClick = { doMod("device", "unban") }, modifier = Modifier.weight(1f)) { Text("解设备", fontSize = 11.sp) }
        }
        Text(banMsg, fontSize = 11.sp, color = if (banMsg.contains("失败")) BAD else CRYSTAL_PRIMARY)
        board?.let { b ->
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceEvenly) {
                StatChip("总用户", "${b.total}")
                StatChip("今日新增", "${b.today}")
                StatChip("7日活跃", "${b.active7d}")
            }
            Spacer(Modifier.height(8.dp))
            Text("等级分布：${b.roleDist.entries.joinToString(" · ") { "${it.key} ${it.value}" }}",
                fontSize = 11.5.sp, color = Color(0xFF6B6552))
            Text("邀请排行：", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = Color(0xFF2F2B3A))
            if (b.leaderboard.isEmpty()) Text("暂无邀请记录", fontSize = 11.sp, color = Color.Gray)
            b.leaderboard.take(10).forEachIndexed { i, u ->
                Text("${i + 1}. ${u.account} · 邀请 ${u.invited} 人", fontSize = 11.5.sp, color = Color(0xFF6B6552))
            }
        }
        Text(msg, fontSize = 11.sp, color = if (msg.contains("失败")) BAD else CRYSTAL_PRIMARY)
    }
}

@Composable
private fun StatChip(label: String, value: String) {
    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        Text(value, fontSize = 20.sp, fontWeight = FontWeight.Bold, color = CRYSTAL_PRIMARY)
        Text(label, fontSize = 10.sp, color = Color.Gray)
    }
}

/** 云盘监测看板（本地闭环 · 人话版）：先给结论，再看每盘，技术细节折叠；只展示、不参与判活。 */
@Composable
private fun CloudMonitorBoard(ctx: Context) {
    var snap by remember { mutableStateOf(CloudMonitor.current(ctx)) }
    var busy by remember { mutableStateOf(false) }
    var expandedId by remember { mutableStateOf<String?>(null) }
    val scope = rememberCoroutineScope()
    LaunchedEffect(Unit) {
        if (CloudMonitor.shouldRun(ctx)) {
            busy = true
            val s = withContext(Dispatchers.IO) { CloudMonitor.run(ctx) }
            snap = s
            busy = false
        }
    }
    val total = CloudMonitor.BASELINE.size
    val bad = snap.alerts.size
    val ran = snap.lastRun > 0L
    val green = Color(0xFF2E7D6B)
    val amber = Color(0xFFB26A00)
    Column {
        // 一句话结论：先说能不能用，不说状态码
        when {
            !ran -> {
                Text("○ 还没测过", fontSize = 17.sp, fontWeight = FontWeight.Bold, color = Color.Gray)
                Text("进中台会自动测一次，数据只留手机", fontSize = 12.sp, color = Color(0xFF6B6552))
            }
            bad == 0 -> {
                Text("🟢 都正常，不用管", fontSize = 17.sp, fontWeight = FontWeight.Bold, color = green)
                Text("$total 个网盘都能正常访问", fontSize = 12.sp, color = Color(0xFF6B6552))
            }
            else -> {
                Text("🟡 $bad 个要留意", fontSize = 17.sp, fontWeight = FontWeight.Bold, color = amber)
                Text("$bad 个网盘访问有变化，往下看就行", fontSize = 12.sp, color = Color(0xFF6B6552))
            }
        }
        Spacer(Modifier.height(4.dp))
        Text("最近检查 ${CloudMonitor.fmtTs(snap.lastRun)} · 本地闭环，数据不出设备",
            fontSize = 10.sp, color = Color.Gray)
        Spacer(Modifier.height(8.dp))
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceEvenly) {
            StatChip("已监控", "$total")
            StatChip("正常", "${total - bad}")
            StatChip("要处理", "$bad")
        }
        Spacer(Modifier.height(10.dp))
        CloudMonitor.BASELINE.forEach { t ->
            val a = snap.alerts[t.id]
            val r = snap.recs[t.id]
            val expanded = expandedId == t.id
            PanelCard(Modifier.fillMaxWidth().padding(bottom = 8.dp).clickable {
                expandedId = if (expanded) null else t.id
            }) {
                Column(Modifier.padding(10.dp)) {
                    if (a != null) {
                        Text("🟡 ${t.name} · 连续 2 次访问异常", fontSize = 12.5.sp,
                            fontWeight = FontWeight.Bold, color = amber)
                        Text("官方可能改版或限制访问，点开看怎么办", fontSize = 11.sp, color = Color(0xFF6B6552))
                    } else if (r == null) {
                        Text("⚪ ${t.name} · 还没测过", fontSize = 12.5.sp,
                            fontWeight = FontWeight.Bold, color = Color.Gray)
                        Text("点下方「手动检查」开始", fontSize = 11.sp, color = Color(0xFF6B6552))
                    } else {
                        Text("🟢 ${t.name} · 正常", fontSize = 12.5.sp,
                            fontWeight = FontWeight.Bold, color = green)
                        Text("跟上次一样，能正常访问", fontSize = 11.sp, color = Color(0xFF6B6552))
                    }
                    if (expanded) {
                        Spacer(Modifier.height(8.dp))
                        if (a != null) Text("怎么办：先点链接看是否要登录或验证；能打开就忽略，打不开再反馈。",
                            fontSize = 10.5.sp, color = amber)
                        if (r != null) Text("技术细节：${r.human}", fontSize = 10.sp, color = Color.Gray)
                        Text("基准：${t.home}", fontSize = 10.sp, color = Color.Gray)
                    }
                }
            }
        }
        Text(if (busy) "检查中…" else "↻ 手动检查", fontSize = 12.sp, color = CRYSTAL_PRIMARY,
            modifier = Modifier.clickable {
                if (!busy) scope.launch {
                    busy = true
                    val s = withContext(Dispatchers.IO) { CloudMonitor.run(ctx) }
                    snap = s
                    busy = false
                }
            })
        Text("点每盘看技术细节 · 连续 2 次异常才记，单次变化不打扰", fontSize = 10.sp, color = Color.Gray)
    }
}

/** 作者专属测试档位切换：本机作者码门禁（调用方）+ 服务端账本 role==AUTHOR 白名单。
 *  作者号免口令（账号+hash 自证）；五档 bronze/gold/diamond/star/off 全做；
 *  读当前有效等级/配额；网络调用协程化、异常落崩溃栈。 */
@Composable
private fun AuthorTierSwitchCard(ctx: Context, onTierChanged: (String) -> Unit = {}, onRestoreAuthor: () -> Unit = {}) {
    val scope = rememberCoroutineScope()
    var info by remember { mutableStateOf<BoardClient.TierInfo?>(null) }
    var msg by remember { mutableStateOf("以当前登录作者号切档；切档立即影响该账号发布配额/审核") }
    var busy by remember { mutableStateOf(false) }

    suspend fun exec(action: String, cb: () -> BoardClient.TierInfo) {
        busy = true
        val r = runCatching { withContext(Dispatchers.IO) { cb() } }
        r.onSuccess { info = it; msg = "已生效：${it.action.ifBlank { it.tier }} · 有效等级 ${it.tier}"; onTierChanged(it.tier) }
        r.exceptionOrNull()?.let { CrashCapture.record(ctx, "切档$action 异常", it) }
        r.onFailure { msg = "失败：${it.message ?: "无法连接"}" }
        busy = false
    }

    // v0.2.22 重设计：五档改等宽胶囊（选中态渐变紫）、说明/查询居中小字、后门收成「高级 · 恢复作者身份」小字
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text("作者档位测试", style = MaterialTheme.typography.titleSmall, color = CRYSTAL_PRIMARY)
        info?.let {
            Text("账号 ${it.account} · 真实 ${it.realTier} · 当前有效 ${it.tier}" +
                "（${if (it.quota >= 1000000000) "不限" else "${it.quota} 条/板块"}）" +
                if (it.testTier.isNotBlank()) " · 测试态" else "",
                fontSize = 11.sp, color = Color(0xFF6B6552))
        }
        Text("当前登录号：${AccountStore.account(ctx)}（作者号免口令，账号即凭证）",
            fontSize = 11.sp, color = Color(0xFF6B6552))
        Row(horizontalArrangement = Arrangement.spacedBy(7.dp)) {
            val tiers = listOf("bronze" to "青铜", "gold" to "黄金", "trial" to "体验⏱",
                "diamond" to "钻石", "star" to "星耀")
            tiers.forEach { (code, label) ->
                val active = info?.tier?.contains(code, ignoreCase = true) == true
                Box(Modifier.weight(1f).clip(RoundedCornerShape(9.dp))
                    .background(if (active) CRYSTAL_PRIMARY else Color(0xFFF0EEFA))
                    .clickable(enabled = !busy) {
                        scope.launch { exec(label) { BoardClient.setTestTier(ctx, code) } }
                    }
                    .padding(vertical = 10.dp), contentAlignment = Alignment.Center) {
                    Text(label, fontSize = 12.sp, fontWeight = FontWeight.SemiBold,
                        color = if (active) Color.White else Color(0xFF555570))
                }
            }
        }
        Text("切换档位立即影响该账号的发布配额 / 审核权限", fontSize = 11.sp, color = Color(0xFF555570),
            modifier = Modifier.align(Alignment.CenterHorizontally))
        Text(msg, fontSize = 11.sp, color = if (msg.contains("失败")) BAD else CRYSTAL_PRIMARY,
            modifier = Modifier.align(Alignment.CenterHorizontally))
        Text("查当前档位", fontSize = 11.5.sp, color = CRYSTAL_PRIMARY, fontWeight = FontWeight.SemiBold,
            modifier = Modifier.align(Alignment.CenterHorizontally).clickable(enabled = !busy) {
                scope.launch { exec("查询") { BoardClient.whoami(ctx) } }
            })
        // 后门：绕过 tier 联动，清服务端 test_tier 并还原验签 baseline，防作者切青铜自锁
        Text("高级 · 恢复作者身份", fontSize = 11.5.sp, color = Color(0xFF555570),
            modifier = Modifier.align(Alignment.CenterHorizontally).clickable(enabled = !busy) {
                scope.launch {
                    busy = true
                    val r = runCatching { withContext(Dispatchers.IO) { BoardClient.setTestTier(ctx, "off") } }
                    r.onSuccess {
                        info = it; msg = "已恢复作者：当前 ${it.tier}"
                        onTierChanged("STAR"); onRestoreAuthor()
                    }
                    r.onFailure { msg = "恢复失败：${it.message ?: "无法连接"}" }
                    busy = false
                }
            }.padding(top = 4.dp))
    }
}
