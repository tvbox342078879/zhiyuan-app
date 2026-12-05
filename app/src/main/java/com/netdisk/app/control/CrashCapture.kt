package com.netdisk.app.control

import android.content.Context
import android.os.Looper
import java.io.PrintWriter
import java.io.StringWriter
import java.text.SimpleDateFormat
import java.util.ArrayDeque
import java.util.Date
import java.util.Locale

/**
 * 真机异常捕获（P0.67 崩溃栈 + P0.75 卡死自检 + 慢操作埋点）：
 * 无 adb/logcat 环境下，App 把「未捕获异常」和「主线程卡死(ANR)」都落盘，
 * 下次启动弹可复制对话框——一次拿到确切栈，杜绝"按推测反复加固打不中"。
 * - 崩溃捕获器只抓 Java 未捕获异常，抓不到 ANR/系统杀；故另起 AnrWatchdog 心跳检测补盲区。
 * - 写盘用 commit()（进程随即/即将终止，apply 异步可能来不及）。
 * - 保留系统原默认 handler：记录完仍按系统默认行为终止 App，不改变闪退语义。
 * - 全程本地 SharedPreferences + 内存环形缓冲，不联网、不上传、零费用。
 */
object CrashCapture {
    private const val PREF = "netdisk_crash_capture"
    private const val K_STACK = "stack"
    private const val K_TIME = "time"
    private const val K_TAG = "tag"
    private const val K_ANR = "isAnr"

    /** @param isAnr true=主线程卡死自检落盘（非 Java 异常）；false=未捕获崩溃。 */
    data class Record(val time: Long, val tag: String, val stack: String, val isAnr: Boolean)

    private fun sp(ctx: Context) = ctx.getSharedPreferences(PREF, Context.MODE_PRIVATE)

    /** 安装捕获器：必须在 Application/Activity 最早调用，只装一次；同时启动 ANR watchdog。 */
    fun install(ctx: Context) {
        val app = ctx.applicationContext
        val previous = Thread.getDefaultUncaughtExceptionHandler()
        if (previous is Handler) return  // 已装
        Thread.setDefaultUncaughtExceptionHandler(Handler(app, previous))
        AnrWatchdog.install(app)          // P0.75 卡死自检：ANR 也能落盘
    }

    private class Handler(
        private val ctx: Context,
        private val previous: Thread.UncaughtExceptionHandler?,
    ) : Thread.UncaughtExceptionHandler {
        override fun uncaughtException(t: Thread, e: Throwable) {
            try {
                save(ctx, "未捕获崩溃 · ${t.name}", e)
            } catch (_: Throwable) {
                // 记录失败也不能影响原崩溃流程
            }
            try {
                previous?.uncaughtException(t, e)
            } catch (_: Throwable) {
            }
        }
    }

    /** 主动记录（供调用点 catch 兜底用），不改变程序流程。 */
    fun record(ctx: Context, tag: String, e: Throwable) {
        try { save(ctx.applicationContext, tag, e) } catch (_: Throwable) {}
    }

    private fun save(ctx: Context, tag: String, e: Throwable) {
        val sw = StringWriter()
        e.printStackTrace(PrintWriter(sw))
        // 栈顶 40 行足够定位；超长截断防 SP 事务过大
        val short = sw.toString().lineSequence().take(40).joinToString("\n")
        val buf = slowSnapshot()
        val body = if (buf.isBlank()) short else "$short\n\n最近慢操作：\n$buf"
        saveRaw(ctx, tag, body.lineSequence().take(70).joinToString("\n"), false)
    }

    /** P0.75 ANR 落盘：主线程栈 + 最近慢操作缓冲，tag 标 [卡死ANR]。 */
    fun recordAnr(ctx: Context, waitedMs: Long) {
        try {
            val main = Looper.getMainLooper().thread
            val sw = StringWriter()
            sw.write("主线程 ${waitedMs}ms 未响应（系统即将判 ANR）\n主线程栈：\n")
            main.stackTrace.take(30).forEach { sw.write("  at $it\n") }
            val buf = slowSnapshot()
            if (buf.isNotBlank()) { sw.write("\n最近慢操作：\n$buf\n") }
            saveRaw(ctx.applicationContext, "[卡死ANR] 主线程${waitedMs}ms无响应", sw.toString(), true)
        } catch (_: Throwable) {
            // ANR 记录失败也不能加重卡死
        }
    }

    private fun saveRaw(ctx: Context, tag: String, stack: String, isAnr: Boolean) {
        sp(ctx).edit()
            .putString(K_STACK, stack)
            .putString(K_TAG, tag)
            .putLong(K_TIME, System.currentTimeMillis())
            .putBoolean(K_ANR, isAnr)
            .commit()
    }

    // ── P0.75 慢操作环形缓冲（内存；≥800ms 才记，最近 12 条）────────────
    private val slowRing = ArrayDeque<String>()

    /** 埋点：某次阻塞调用的耗时。BoardClient/PythonBridge 在网络/Python 调用后调用。 */
    @Synchronized
    fun noteSlow(label: String, ms: Long) {
        if (ms < 800L) return
        val line = "${SimpleDateFormat("HH:mm:ss", Locale.getDefault()).format(Date())} $label ${ms}ms"
        if (slowRing.size >= 12) slowRing.removeFirst()
        slowRing.addLast(line)
    }

    @Synchronized
    private fun slowSnapshot(): String = slowRing.joinToString("\n")

    fun readLast(ctx: Context): Record? {
        val s = sp(ctx).getString(K_STACK, null) ?: return null
        return Record(
            time = sp(ctx).getLong(K_TIME, 0L),
            tag = sp(ctx).getString(K_TAG, "") ?: "",
            stack = s,
            isAnr = sp(ctx).getBoolean(K_ANR, false),
        )
    }

    fun clear(ctx: Context) {
        sp(ctx).edit().remove(K_STACK).remove(K_TAG).remove(K_TIME).remove(K_ANR).commit()
    }
}
