package com.netdisk.app.control

import android.content.Context
import com.netdisk.app.core.OpResult
import dev.turbodl.nativebridge.NativeBridge
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay
import java.io.File
import java.io.FileOutputStream
import java.security.KeyStore
import java.util.Base64

/**
 * E4 原生引擎门面（v0.7.29，按标准重建）。
 *
 * 照搬纪律（用户「直接从参考实现 app 抄，不要又去仓库卡」）：
 *  - so（libturbodl_engine.so / libquickjs.so）从参考实现 APK 原样抽取，放 jniLibs/arm64-v8a，md5 与参考实现一致。
 *  - 不引 dev.turbodl Maven SDK、不拉仓、不反编译 188 类。
 *
 * 加载方案（v0.7.29 根治 JNI ClassLoader 隔离）：
 *  - v0.7.26-28 用 InMemoryDexClassLoader 运行时加载早期引擎 dex，native 类归属 InMemoryDexClassLoader；
 *    so 由主 ClassLoader 的 System.loadLibrary 加载 → JNI 按 ClassLoader 隔离查找不匹配
 *    → UnsatisfiedLinkError（真机 v0.7.28 真因链实证）。
 *  - 正解：bridge 类（dev.turbodl.nativebridge.NativeBridge）1:1 重建编进主 dex（本仓源码），
 *    由主 ClassLoader 加载；so 也是主 ClassLoader 加载 → 同 ClassLoader → JNI 名字查找命中。
 *    so 导出标准 Java_dev_turbodl_nativebridge_NativeBridge_n* 符号（nm -D 实证，无动态注册）。
 *  - nCapabilities() 无参纯 JNI 探针（早期引擎 dex insns=0），验证 so+JNI 全通。
 *
 * 三态（B-02）：availability() 返回 PASS/FAIL/UNKNOWN 三态，不折叠、不假绿。
 *  - PASS：nCapabilities() 返回非空 → so 加载 + JNI 可用。
 *  - FAIL：明确异常（so 缺失/abi 不支持/JNI 查找失败），带 cause 链 + 阶段标记。
 *  - UNKNOWN：未初始化或返回空无法判定。
 */
object TurboDlNative {
    enum class State { PASS, FAIL, UNKNOWN }

    @Volatile
    private var state: State = State.UNKNOWN
    private var detail: String = "未初始化"
    private var caps: String = ""

    /** 初始化：主 dex bridge 类 + 主 ClassLoader so → nCapabilities() 探针。线程安全，重复调用只初始化一次。 */
    @Synchronized
    fun init(ctx: Context): State {
        if (state == State.PASS) return state
        var phase = "loadLibrary"
        return try {
            // 主 dex classLoader 加载 so（jniLibs 提供）；bridge 类同属主 dex → JNI 名字查找命中。
            phase = "loadLibrary"
            try {
                System.loadLibrary("turbodl_engine")
            } catch (se: Throwable) {
                // 已加载会抛 UnsatisfiedLinkError「already loaded」，无害；记录但不中断探针
                if (!se.message.orEmpty().contains("already loaded")) throw se
            }
            phase = "nCapabilities"
            val capsVal = NativeBridge.nCapabilities()
            phase = "parseResult"
            if (!capsVal.isNullOrBlank()) {
                caps = capsVal
                state = State.PASS
                detail = "native 引擎已加载（原生引擎 so + 主 dex bridge），capabilities=${capsVal.take(80)}"
            } else {
                state = State.UNKNOWN
                detail = "so 已加载但 nCapabilities() 返回空，无法判定 native 可用性"
            }
            state
        } catch (e: Throwable) {
            state = State.FAIL
            // B-02 三态诚实 + 「哪一环出错才好修」：展开 cause 链 + 阶段标记，不吞真因。
            detail = "native@${phase}失败：${describe(e)}"
            state
        }
    }

    /** 展开异常链：反射/JNI 异常 message 常为空，真因在 cause。 */
    private fun describe(e: Throwable): String {
        val sb = StringBuilder()
        var cur: Throwable? = e
        var depth = 0
        while (cur != null && depth < 4) {
            if (depth > 0) sb.append(" <- ")
            sb.append(cur.javaClass.simpleName).append(':').append(cur.message?.take(100) ?: "无消息")
            if (depth == 0) {
                cur.stackTrace?.firstOrNull()?.let { sb.append('@').append(it.methodName).append(':').append(it.lineNumber) }
            }
            cur = cur.cause
            depth++
        }
        return sb.toString().take(280)
    }

    fun state(): State = state
    fun detail(): String = detail
    fun capabilities(): String = caps

    /**
     * 系统根证书导出为 PEM 文件，返回绝对路径（v0.7.32 修 TLS code=11）。
     * 按参考实现 dex `Ls2/b9.a()` case 9 smali 实证：AndroidCAStore → 仅 system: 别名 →
     * getEncoded → Base64 折 64 字符 → BEGIN/END CERTIFICATE 包裹 → filesDir/native-system-ca.pem。
     * native network[3] 传的是该【文件路径】字节（参考实现 g0.j() 实证），不是 PEM 内容。
     */
    private fun systemCaBundle(ctx: Context): String? {
        return try {
            val ks = KeyStore.getInstance("AndroidCAStore").apply { load(null) }
            val sb = StringBuilder()
            var count = 0
            val aliases = ks.aliases()
            while (aliases.hasMoreElements()) {
                val alias = aliases.nextElement()
                if (!alias.startsWith("system:")) continue
                val cert = ks.getCertificate(alias) ?: continue
                val b64 = Base64.getEncoder().encodeToString(cert.encoded)
                sb.append("-----BEGIN CERTIFICATE-----\n")
                var i = 0
                while (i < b64.length) {
                    sb.append(b64, i, minOf(i + 64, b64.length)).append('\n')
                    i += 64
                }
                sb.append("-----END CERTIFICATE-----\n")
                count++
            }
            if (count == 0) return null
            val out = File(ctx.filesDir, "native-system-ca.pem")
            FileOutputStream(out).use { it.write(sb.toString().toByteArray(Charsets.UTF_8)) }
            out.absolutePath
        } catch (e: Throwable) {
            null
        }
    }

    /**
     * E4 真下载（v0.7.30）：按参考实现调用契约 create → submit → query 循环 → destroy。
     * 本函数运行在 IO 协程（由 DownloadService.withContext(Dispatchers.IO) 调用），阻塞式轮询
     * 用 delay（挂起不阻塞线程）；进度写 statePath（DL|done|total）对齐现有通知/历史口径，零改落盘链。
     *
     * 参数落位全部来自 早期引擎 dex 取证报告（/workspace/交付/参考实现native下载JNI取证报告.md §3.1-3.3）：
     *  - checkpoint 目录用 app filesDir 下可写子目录（参考实现真实上下文 filesDir/native-checkpoints）；
     *  - connections=16 / maxPerHost=512 / requestWindow=40MB（参考实现 ve/g0.h() 实证常量）；
     *  - network 传 8 项空数组（defaults，无代理/无鉴权）；httpVersion=0；可选字符串/镜像全部 null；
     *  - 目标路径 = destination（UTF-8），native 直接写文件（Java 层零 FileOutputStream）。
     *
     * 三态（B-02）：COMPLETED(6) 且文件存在 → Ok；FAILED(7)/CANCELLED(8)/异常 → Err 带 cause；
     * 超时无法判定 → Unknown。绝不把 native 失败当成功。
     *
     * @return OpResult<String> "ok|<downloaded>" 对齐 DownloadService 现有 ok| 分支，落盘/历史零改。
     */
    suspend fun download(
        ctx: Context,
        url: String,
        headers: Map<String, String>,
        destPath: String,
        statePath: String,
        sizeHint: Long = 0L,
        stableKey: String = "",
        timeoutMs: Long = 15 * 60 * 1000L,
    ): OpResult<String> {
        val initState = init(ctx)
        if (initState == State.FAIL) return OpResult.Err("native 引擎不可用：${detail()}", false)
        if (initState == State.UNKNOWN) return OpResult.Unknown("native 引擎无法判定：${detail()}")

        val cpDir = File(ctx.filesDir, "native-checkpoints").apply { mkdirs() }
        val headerKeys = headers.keys.map { it.toByteArray(Charsets.UTF_8) }.toTypedArray()
        val headerValues = headers.values.map { it.toByteArray(Charsets.UTF_8) }.toTypedArray()
        // v0.7.32：参考实现 encoded() 8 项全是空串 UTF-8（非 null，§2.3 实证）；index3=caBundle 路径。
        val emptyBytes = ByteArray(0)
        val caPath = systemCaBundle(ctx)
        val net = arrayOf<ByteArray?>(
            emptyBytes, emptyBytes, emptyBytes,
            caPath?.toByteArray(Charsets.UTF_8) ?: emptyBytes,  // index3 = 系统 CA PEM 路径
            emptyBytes, emptyBytes, emptyBytes, emptyBytes,
        )
        val key = (stableKey.ifBlank { url }).toByteArray(Charsets.UTF_8)
        val cooldown = "netdisk".toByteArray(Charsets.UTF_8)  // 缺省 cooldown group

        var handle = 0L
        var phase = "loadLibrary"
        try {
            phase = "nCreate"
            handle = NativeBridge.nCreate(
                cpDir.absolutePath.toByteArray(Charsets.UTF_8), 16, 512, 40 * 1024 * 1024L, 0)
            if (handle <= 0L) return OpResult.Err("native nCreate 返回无效句柄 $handle", false)

            phase = "nSubmit"
            val taskId = NativeBridge.nSubmit(
                handle,
                url.toByteArray(Charsets.UTF_8),
                destPath.toByteArray(Charsets.UTF_8),
                key,
                null,                                   // 第 4 个 String 参数：缺省
                headerKeys, headerValues,
                16,                                     // connections
                40 * 1024 * 1024L,                      // requestWindowBytes
                15_000, 30_000,                         // connect/read timeout（推断：常规值）
                net, 0, 3, 512,                         // network(caBundle@3), httpVersion=0(校验开), retries, maxPerHost
                cooldown,
            )
            if (taskId <= 0L) return OpResult.Err("native nSubmit 返回无效 taskId $taskId", false)

            phase = "nQuery"
            val start = System.currentTimeMillis()
            var lastDone = 0L
            while (true) {
                val snap = NativeBridge.nQuery(handle, taskId)
                    ?: return OpResult.Unknown("native nQuery 返回 null 快照，无法判定进度")
                val c = snap.counters
                if (c.size < 14) return OpResult.Err("native snapshot ABI 不匹配：counters=${c.size}<14", false)
                val state = c[2].toInt()
                lastDone = c[5]
                val total = if (c[4] > 0) c[4] else sizeHint
                // 进度写 side-car，复用 DownloadService 现有通知轮询（DL|done|total）
                runCatching { File(statePath).writeText("DL|$lastDone|$total") }
                when (state) {
                    6 -> {  // COMPLETED
                        val f = File(destPath)
                        if (!f.exists() || f.length() <= 0L)
                            return OpResult.Err("native 报 COMPLETED 但目标文件不存在/空：$destPath", false)
                        return OpResult.Ok("ok|${f.length()}")
                    }
                    7 -> return OpResult.Err(
                        "native 下载失败 code=${c[3]} http=${c[11]} " +
                        "msg=${snap.message ?: "无"} sha=${snap.sha256?.take(16) ?: "无"}", false)
                    8 -> return OpResult.Err("native 任务被取消", true)
                }
                if (System.currentTimeMillis() - start > timeoutMs)
                    return OpResult.Unknown("native 下载超时 ${timeoutMs / 1000}s，最后进度 $lastDone/$total")
                delay(200)
            }
            throw IllegalStateException("native 下载循环意外退出")  // 不可达兜底，满足编译器穷尽返回
        } catch (e: CancellationException) {
            throw e  // 协程取消（暂停/页面退出）正常传播，不当失败
        } catch (e: Throwable) {
            return OpResult.Err("native@${phase}异常：${describe(e)}", true)
        } finally {
            if (handle != 0L) runCatching { NativeBridge.nDestroy(handle) }
        }
    }
}
