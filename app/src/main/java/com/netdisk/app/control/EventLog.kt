package com.netdisk.app.control

import android.content.Context
import org.json.JSONObject
import java.io.File
import java.util.concurrent.ArrayBlockingQueue
import java.util.concurrent.Executors

/**
 * M0 观测地基：统一事件流（七字段 + 环形 500 + 本地 JSONL + crash 前 commit）。
 * - 七字段 ts/module/page/action/target/result/durMs（+ extra）。
 * - result ∈ PASS|BLOCK|FAIL|SKIP|UNKNOWN；durMs 必填，测不出写 -1。
 * - C3 三件：① emit 整体 try/catch Throwable（观测绝不把业务搞崩）；
 *   ② 落盘走后台单线程队列，不阻塞调用线程；③ 队列上限 64，满丢最旧，不抛错不堵死。
 * - 与 ActivityLog 三张留痕卡分工不同，不合并。
 */
object EventLog {
    private const val CAPACITY = 500
    private const val QUEUE_CAP = 64
    private const val LOG_FILE = "events.jsonl"

    private val ring = ArrayDeque<JSONObject>()
    private val pending = ArrayBlockingQueue<JSONObject>(QUEUE_CAP)
    private val io = Executors.newSingleThreadExecutor { r -> Thread(r, "eventlog-io") }
    private var dir: File? = null

    /** JVM 退出（含未捕获异常崩溃）前把队列残留 flush 到磁盘，兑现 crash 前 commit。 */
    init {
        try {
            Runtime.getRuntime().addShutdownHook(Thread { flushAll() })
        } catch (_: Throwable) {
        }
    }

    // v2 收口修正(b)：三个属性去掉易变标记——委托/赋值场景标该注解在无 backing field 时是编译硬错误。
    var currentModule: String = "启动"
    var currentPage: String = ""
    var currentAction: String = ""

    data class Event(
        val ts: Long,
        val module: String,
        val page: String,
        val action: String,
        val target: String,
        val result: String,
        val durMs: Long,
        val extra: Map<String, String> = emptyMap()
    )

    /** 写一条事件。整体吞异常；内存环形同步，落盘异步。 */
    /** v2 收口修正(a)：module/page 给默认值，否则 v2 调用点传不全会编译不过。 */
    fun emit(
        module: String = "未知",
        page: String = "",
        action: String,
        target: String = "",
        result: String = "PASS",
        durMs: Long = -1L,
        extra: Map<String, String> = emptyMap(),
        ctx: Context? = null
    ) {
        try {
            if (ctx != null && dir == null) dir = ctx.filesDir
            val ts = System.currentTimeMillis()
            val o = JSONObject().apply {
                put("ts", ts)
                put("module", module)
                put("page", page)
                put("action", action)
                put("target", target)
                put("result", result)
                put("durMs", if (durMs >= 0) durMs else -1L)
                put("extra", JSONObject(extra))
                put("currentModule", currentModule)
                put("currentPage", currentPage)
            }
            synchronized(ring) {
                ring.addLast(o)
                while (ring.size > CAPACITY) ring.removeFirst()
            }
            // 队列满丢最旧：offer 失败即 poll 掉队头再入队，绝不阻塞调用线程、绝不抛错。
            while (!pending.offer(o)) {
                if (pending.poll() == null) break
            }
            io.execute { drainOne() }
        } catch (_: Throwable) {
        }
    }

    /** 后台队列落盘一条；任何异常静默吞掉。 */
    private fun drainOne() {
        try {
            val o = pending.poll() ?: return
            dir?.let { File(it, LOG_FILE).appendText(o.toString() + "\n") }
        } catch (_: Throwable) {
        }
    }

    /** crash/退出前把队列残留一次写净。 */
    private fun flushAll() {
        try {
            dir?.let { d ->
                val sb = StringBuilder()
                while (true) {
                    val o = pending.poll() ?: break
                    sb.append(o.toString()).append('\n')
                }
                if (sb.isNotEmpty()) File(d, LOG_FILE).appendText(sb.toString())
            }
        } catch (_: Throwable) {
        }
    }

    fun context(module: String, page: String) {
        currentModule = module
        currentPage = page
    }

    fun recent(): List<Event> = try {
        synchronized(ring) {
            ring.map { o ->
                Event(
                    o.optLong("ts"), o.optString("module"), o.optString("page"),
                    o.optString("action"), o.optString("target"), o.optString("result"),
                    o.optLong("durMs", -1L), emptyMap()
                )
            }
        }
    } catch (_: Throwable) { emptyList() }

    fun clear() {
        try {
            synchronized(ring) { ring.clear() }
            pending.clear()
            dir?.let { File(it, LOG_FILE).writeText("") }
        } catch (_: Throwable) {
        }
    }
}
