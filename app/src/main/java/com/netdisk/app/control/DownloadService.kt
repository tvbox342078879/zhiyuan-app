package com.netdisk.app.control

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.os.Build
import android.os.IBinder
import android.os.PowerManager
import com.netdisk.app.bridge.PythonBridge
import com.netdisk.app.core.FileKind
import com.netdisk.app.core.NetFile
import com.netdisk.app.core.OpResult
import com.netdisk.app.core.Registry
import com.netdisk.app.core.shimResult
import com.netdisk.app.ui.MainActivity
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File

/**
 * 前台下载 Service：把下载任务所有权从 Composable 生命周期剥离。
 * 切页面/退后台不中断；持 PARTIAL_WAKE_LOCK 防锁屏休眠；进度写 side-car state，
 * 完成时落公共「下载」目录、回填历史并发广播让 UI 刷新。
 */
class DownloadService : Service() {
    companion object {
        const val ACTION_START = "com.netdisk.app.dl.START"
        const val ACTION_PAUSE = "com.netdisk.app.dl.PAUSE"
        const val ACTION_RESUME = "com.netdisk.app.dl.RESUME"
        const val ACTION_DONE = "com.netdisk.app.dl.DONE"
        // v0.7.14 P1-1：统一下载面板的直链模式（门面已取链，本服务只执行下载）
        const val ACTION_START_DIRECT = "com.netdisk.app.dl.START_DIRECT"

        const val EXTRA_HID = "hid"
        const val EXTRA_DIRECT_URL = "direct_url"    // 门面取好的直链
        const val EXTRA_HEADERS = "headers"          // JSON 请求头（含游客 __pugs / Referer / UA）
        const val EXTRA_FID = "fid"
        const val EXTRA_PLATFORM = "platform"
        const val EXTRA_DEST = "dest"
        const val EXTRA_STATE = "state"
        const val EXTRA_CHUNKS = "chunks"
        const val EXTRA_NAME = "name"
        const val EXTRA_KIND = "kind"
        const val EXTRA_SIZE = "size"
        const val EXTRA_STATUS = "status"
        const val EXTRA_URI = "uri"
        const val EXTRA_REASON = "reason"
        // v0.7.30 E4 真下载：engine=turbodl 走参考实现 native，python 走现成 dl_engine（默认向后兼容）
        const val EXTRA_ENGINE = "engine"
        const val EXTRA_STABLE_KEY = "stable_key"

        private const val CHANNEL_ID = "netdisk_download"
        private const val NOTI_ID = 1001
    }

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val jobs = mutableMapOf<String, Job>()
    private var wakeLock: PowerManager.WakeLock? = null

    override fun onCreate() {
        super.onCreate()
        createChannel()
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_START, ACTION_RESUME, ACTION_START_DIRECT -> {
                val hid = intent.getStringExtra(EXTRA_HID) ?: return START_NOT_STICKY
                // 同一下载重复起要拦；但「继续下载」时旧 job 可能仍 active（暂停走的是
                // Python 侧标志，job 外层协程还没退出），此时直接 return 会让点"继续"没反应。
                // 续传：先取消旧 job 再起新的，state/part 都保留，dl_engine 从断点接。
                val old = jobs[hid]
                if (old?.isActive == true) {
                    if (intent.action == ACTION_RESUME) old.cancel() else return START_STICKY
                }
                startFront()
                acquireWake()
                val job = scope.launch { runDownload(intent) }
                jobs[hid] = job
            }
            ACTION_PAUSE -> {
                val state = intent.getStringExtra(EXTRA_STATE) ?: return START_STICKY
                PythonBridge.call("pan_shim", "cmd_pan_pause", state, "1")
                updateNoti("下载已暂停", 0)
            }
        }
        return START_STICKY
    }

    private suspend fun runDownload(i: Intent) {
        val hid = i.getStringExtra(EXTRA_HID) ?: return
        val fid = i.getStringExtra(EXTRA_FID) ?: ""
        val plat = i.getStringExtra(EXTRA_PLATFORM) ?: "quark"
        val dest = i.getStringExtra(EXTRA_DEST) ?: ""
        val statePath = i.getStringExtra(EXTRA_STATE) ?: (dest + ".state")
        val chunks = i.getIntExtra(EXTRA_CHUNKS, 16)
        val name = i.getStringExtra(EXTRA_NAME) ?: "文件"
        val kind = runCatching { FileKind.valueOf(i.getStringExtra(EXTRA_KIND) ?: "OTHER") }
            .getOrDefault(FileKind.OTHER)
        val size = i.getLongExtra(EXTRA_SIZE, 0L)
        val sf = File(statePath)

        // 开始即标记"下载中"：失败/卡住时用户不再看到"等待开始"的假象
        ActivityLog.history(applicationContext, "download").update(hid) { it.copy(reason = "下载中") }
        // 续传前必须先清暂停标志：残留 PAUSE 会让分片一进来就退出（全局字典按 state 索引）
        PythonBridge.call("pan_shim", "cmd_pan_pause", statePath, "0")
        // 预置 state（续传保留已有有效进度）
        val st = parseState(sf)
        if (size > 0 && (st == null || st.second <= 0L)) sf.writeText("DL|0|$size")

        // 通知进度轮询（节流 800ms）
        val poll = scope.launch {
            while (isActive) {
                val p = parseState(sf)
                if (p != null && p.second > 0) {
                    val pct = (p.first * 100 / p.second).toInt().coerceIn(0, 100)
                    updateNoti("下载中 · $name", pct)
                }
                delay(800)
            }
        }
        // 下载真身：直链模式走门面取好的 url+headers（游客 __pugs 等），否则复用适配器 Registry。
        // 两条路最终都落同一个 dl_engine，不新造引擎；同步阻塞放在 IO 协程。
        val directUrl = i.getStringExtra(EXTRA_DIRECT_URL).orEmpty()
        val headersJson = i.getStringExtra(EXTRA_HEADERS).orEmpty()
        val engine = i.getStringExtra(EXTRA_ENGINE) ?: "python"
        val stableKey = i.getStringExtra(EXTRA_STABLE_KEY).orEmpty()
        val result = try {
            if (directUrl.startsWith("http")) {
                if (engine == "turbodl") {
                    // v0.7.30 E4 真下载：参考实现 native create→submit→query→destroy，native 直接写 dest。
                    // headers JSON → Map 传给 native（游客 __pugs/Referer/UA 一并带上）。
                    val headers = mutableMapOf<String, String>()
                    runCatching {
                        val jo = org.json.JSONObject(headersJson)
                        jo.keys().forEach { k -> headers[k] = jo.optString(k) }
                    }
                    withContext(Dispatchers.IO) {
                        TurboDlNative.download(applicationContext, directUrl, headers,
                            dest, statePath, size, stableKey)
                    }
                } else {
                    // 直链模式：门面已取链，执行层只下载（复用 cmd_pan_fetch_direct → dl_engine）
                    withContext(Dispatchers.IO) {
                        shimResult(PythonBridge.call(
                            "pan_shim", "cmd_pan_fetch_direct",
                            directUrl, dest, headersJson, size.toString(), name))
                    }
                }
            } else {
                val f = NetFile(id = fid, name = name, path = "", size = size, kind = kind)
                withContext(Dispatchers.IO) { Registry.get(plat)?.fetch(f, dest, chunks) }
            }
        } catch (e: Exception) {
            OpResult.Err("下载异常: ${e.message}", true)
        }
        poll.cancel()

        var status = "FAIL"
        var uri = ""
        var reason = ""
        when (result) {
            is OpResult.Ok -> when {
                result.data.startsWith("ok|") -> {
                    val saved = withContext(Dispatchers.IO) {
                        val tree = Prefs.downloadTreeUri(applicationContext)
                        if (tree.isBlank())
                            DownloadSupport.saveToDownloads(applicationContext, dest, name, kind)
                        else
                            DownloadSupport.saveToTree(applicationContext, tree, dest, name, kind)
                    }
                    when (saved) {
                        is OpResult.Ok -> { status = "DONE"; uri = saved.data }
                        else -> { status = "FAIL"; reason = "保存到下载目录失败：${(saved as? OpResult.Err)?.reason ?: "未知"}" }
                    }
                }
                result.data.startsWith("PAUSE|") -> status = "PAUSE"
                result.data.startsWith("ERR|") -> {
                    status = "FAIL"; reason = result.data.removePrefix("ERR|")
                }
                else -> { status = "FAIL"; reason = "fetch 返回格式异常" }
            }
            is OpResult.Err -> { status = "FAIL"; reason = result.reason }
            is OpResult.Unknown -> { status = "FAIL"; reason = "无法判定：${result.reason}" }
            null -> { status = "FAIL"; reason = "无 $plat 适配器" }
        }
        if (status == "FAIL") sf.writeText("ERR|0|$size")

        // 回填历史：成功写 uri；失败/暂停写可读原因。用户点开详情能看到真实状态，不再是黑盒。
        val shownReason = when (status) {
            "DONE" -> "已完成"
            "PAUSE" -> "已暂停"
            else -> "失败：$reason"
        }
        // 回填真实公共下载路径与真实大小：完成态从 MediaStore 查绝对路径+文件实际长度，
        // 不再让详情写死 "Download/名字"、大小显示 0B。查不到则留空，UI 显示"未记录"不露私有缓存。
        val realPath = if (status == "DONE") DownloadSupport.publicPathOf(applicationContext, uri) else ""
        val realSize = if (status == "DONE") runCatching { java.io.File(dest).length() }.getOrDefault(0L) else 0L
        ActivityLog.history(applicationContext, "download").update(hid) {
            it.copy(mediaUri = uri, reason = shownReason,
                savedPath = realPath, size = if (realSize > 0) realSize else it.size)
        }
        sendBroadcast(Intent(ACTION_DONE).setPackage(packageName).apply {
            putExtra(EXTRA_HID, hid)
            putExtra(EXTRA_STATUS, status)
            putExtra(EXTRA_URI, uri)
            putExtra(EXTRA_REASON, reason)
            putExtra(EXTRA_NAME, name)
        })

        jobs.remove(hid)
        when (status) {
            "DONE" -> updateNoti("下载完成 · $name", 100)
            "PAUSE" -> updateNoti("已暂停 · $name", 0)
            else -> updateNoti("下载失败 · $name", 0)
        }
        if (jobs.none { it.value.isActive }) {
            releaseWake()
            stopForeground(false)
        }
    }

    private fun parseState(f: File): Pair<Long, Long>? = try {
        if (!f.exists()) null else {
            val p = f.readText().trim().split("|")
            if (p.size >= 3) (p[1].toLongOrNull() ?: 0L) to (p[2].toLongOrNull() ?: 0L) else null
        }
    } catch (_: Exception) { null }

    @Synchronized
    private fun acquireWake() {
        if (wakeLock?.isHeld == true) return
        val pm = getSystemService(Context.POWER_SERVICE) as PowerManager
        wakeLock = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "netdisk:download").apply {
            setReferenceCounted(false)
            acquire(60 * 60 * 1000L)   // 1 小时硬上限，异常时系统兜底释放
        }
    }

    @Synchronized
    private fun releaseWake() {
        wakeLock?.let { if (it.isHeld) it.release() }
        wakeLock = null
    }

    private fun createChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val nm = getSystemService(NotificationManager::class.java)
            if (nm.getNotificationChannel(CHANNEL_ID) == null) {
                val ch = NotificationChannel(CHANNEL_ID, "后台下载", NotificationManager.IMPORTANCE_LOW)
                ch.description = "网盘文件后台下载进度"
                nm.createNotificationChannel(ch)
            }
        }
    }

    private fun startFront() {
        startForeground(NOTI_ID, buildNoti("准备下载", 0))
    }

    private fun updateNoti(text: String, pct: Int) {
        getSystemService(NotificationManager::class.java).notify(NOTI_ID, buildNoti(text, pct))
    }

    private fun buildNoti(text: String, pct: Int): Notification {
        val pi = PendingIntent.getActivity(
            this, 0, Intent(this, MainActivity::class.java),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
        val b = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            Notification.Builder(this, CHANNEL_ID)
        } else {
            @Suppress("DEPRECATION") Notification.Builder(this)
        }
        b.setSmallIcon(android.R.drawable.stat_sys_download)
            .setContentTitle("知源后台下载")
            .setContentText(text)
            .setOnlyAlertOnce(true)
            .setContentIntent(pi)
            .setOngoing(pct in 0..99)
        if (pct in 0..100) b.setProgress(100, pct, false)
        return b.build()
    }

    override fun onDestroy() {
        jobs.values.forEach { it.cancel() }
        jobs.clear()
        releaseWake()
        scope.cancel()
        super.onDestroy()
    }
}
