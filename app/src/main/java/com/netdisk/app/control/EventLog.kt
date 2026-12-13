package com.netdisk.app.control

import android.content.Context
import org.json.JSONObject
import java.io.File
import java.io.RandomAccessFile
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

    /** A1：进程早期绑定目录（幂等），只做 dir = ctx.filesDir，不读盘、不抛。 */
    fun attach(ctx: Context) {
        try {
            if (dir == null) dir = ctx.filesDir
        } catch (_: Throwable) {
        }
    }

    /**
     * A1（性能收口）：读磁盘 events.jsonl 尾部至多 limit 行——一次 readFully 读入尾部 ≤256KB，
     * 从尾往前数 limit 个换行定位起点，只解码这段（起点落在 '\n' 后，UTF-8 多字节不被切断）。
     * 相比逐字节 seek+read（20万字节≈40万 syscall 秒级），此处 1 次 seek + 1 次 readFully（毫秒级）。
     * dir 为空 / 文件不存在 / 读盘异常 → 空列表，由 recent() 退回纯 ring，绝不抛。
     */
    private fun readDiskTailLines(limit: Int): List<String> {
        val d = dir ?: return emptyList()
        val f = File(d, LOG_FILE)
        if (!f.exists()) return emptyList()
        try {
            RandomAccessFile(f, "r").use { raf ->
                val size = raf.length()
                if (size <= 0L) return emptyList()
                val take = minOf(size, 256L * 1024)
                val buf = ByteArray(take.toInt())
                raf.seek(size - take)
                raf.readFully(buf)
                var start = 0   // 不足 limit 个换行时读全部，与旧版逐字节实现等价
                var newlines = 0
                for (i in buf.indices.reversed()) {
                    if (buf[i] == '\n'.toByte()) {
                        newlines++
                        if (newlines >= limit) {
                            start = i + 1   // 起点落在换行之后，必在字符边界
                            break
                        }
                    }
                }
                val text = String(buf, start, buf.size - start, Charsets.UTF_8)
                return text.lineSequence()
                    .map { it.trim() }
                    .filter { it.startsWith("{") && it.endsWith("}") }
                    .toList()
            }
        } catch (_: Throwable) {
            return emptyList()
        }
    }

    /** A2：把一条 JSON 的 extra 对象逐键 optString 转 Map；解析失败给空 Map，不抛。 */
    private fun toEvent(o: JSONObject): Event {
        val extra = try {
            val jo = o.optJSONObject("extra")
            if (jo == null) emptyMap()
            else {
                val m = HashMap<String, String>()
                val it = jo.keys()
                while (it.hasNext()) {
                    val k = it.next()
                    m[k] = jo.optString(k)
                }
                m
            }
        } catch (_: Throwable) {
            emptyMap()
        }
        return Event(
            o.optLong("ts"), o.optString("module"), o.optString("page"),
            o.optString("action"), o.optString("target"), o.optString("result"),
            o.optLong("durMs", -1L), extra
        )
    }

    /**
     * A1+A2：内存 ring 快照 + 磁盘 events.jsonl 尾部（≤500 行），按 ts 升序合并，
     * 按 (ts, module, action, target) 去重；dir 为空或读盘异常 → 退回纯 ring，try/catch 吞，不抛。
     */
    fun recent(): List<Event> = try {
        val mem = synchronized(ring) { ring.map { toEvent(it) } }
        val disk = readDiskTailLines(CAPACITY).mapNotNull { line ->
            try { toEvent(JSONObject(line)) } catch (_: Throwable) { null }
        }
        val merged = (mem + disk)
            .sortedBy { it.ts }
            .distinctBy { "${it.ts}|${it.module}|${it.action}|${it.target}" }
        merged
    } catch (_: Throwable) {
        try {
            synchronized(ring) { ring.map { toEvent(it) } }
        } catch (_: Throwable) {
            emptyList()
        }
    }

    fun clear() {
        try {
            synchronized(ring) { ring.clear() }
            pending.clear()
            dir?.let { File(it, LOG_FILE).writeText("") }
        } catch (_: Throwable) {
        }
    }
}
