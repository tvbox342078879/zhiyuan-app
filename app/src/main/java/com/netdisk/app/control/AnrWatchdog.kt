package com.netdisk.app.control

import android.content.Context
import android.os.Handler
import android.os.Looper
import java.util.concurrent.atomic.AtomicInteger

/**
 * P0.75 主线程卡死（ANR）自检 watchdog。
 *
 * 背景：CrashCapture 的 uncaughtException 只抓 Java 未捕获异常，抓不到 ANR/系统杀
 * （正是这次"发布闪退却无栈"的盲区）。本类用心跳法补上：后台守护线程每隔 TICK_MS
 * 往主线程投一个"心跳+1"，若主线程在阈值内没处理（被阻塞），即判卡死，抓主线程栈
 * + 最近慢操作埋点落盘（CrashCapture.recordAnr），下次启动可查。
 *
 * 阈值取 2s×2=4s，早于系统 ANR 的 5s 杀进程窗口，尽量在被杀前落盘；连续两次
 * 心跳未响应才报，避免主线程偶发抖动误报。只抓 Java 层主线程栈；native/binder
 * 层卡死栈可能只剩框架帧，靠慢操作埋点补语义（诚实边界）。
 */
object AnrWatchdog {
    private const val TICK_MS = 2000L
    private const val THRESHOLD = 2
    private val heartbeat = AtomicInteger(0)
    private var started = false

    @Synchronized
    fun install(ctx: Context) {
        if (started) return
        started = true
        val app = ctx.applicationContext
        val main = Handler(Looper.getMainLooper())
        Thread {
            var silent = 0
            while (true) {
                val expect = heartbeat.get()
                main.post { heartbeat.incrementAndGet() }   // 主线程处理消息则心跳推进
                try {
                    Thread.sleep(TICK_MS)
                } catch (_: InterruptedException) {
                    return@Thread
                }
                silent = if (heartbeat.get() > expect) 0 else silent + 1
                if (silent >= THRESHOLD) {
                    CrashCapture.recordAnr(app, (silent * TICK_MS / 1000).toInt() * 1000L)
                    silent = 0  // 已记录，恢复心跳后重新计数；持续卡死会刷新同一条记录
                }
            }
        }.apply { name = "anr-watchdog"; isDaemon = true }.start()
    }
}
