package com.netdisk.app.control.lx

import android.content.Context
import android.os.Handler
import android.os.HandlerThread
import android.util.Log
import com.whl.quickjs.android.QuickJSLoader
import com.whl.quickjs.wrapper.JSCallFunction
import com.whl.quickjs.wrapper.QuickJSContext
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.withTimeoutOrNull
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonArray
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.doubleOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put
import okhttp3.Call
import okhttp3.Callback
import okhttp3.OkHttpClient
import okhttp3.Response
import java.io.IOException
import java.util.UUID
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean

/**
 * 落雪桌面版（CommonJS）音源引擎。与手机版 LxScriptEngine 平行，不共用 preload。
 *
 * 桌面宿主 desktop-host.js 要的是另一套 native 回调：
 *   __lx_native_http__(key, optionsJson)  -> 宿主 OkHttp 代发 -> __lx_desktop_http_done__(key, err, json)
 *   __lx_native_done__(requestKey, err, json) <- 取链结果（getMediaSource 的返回）
 *   __lx_native_set_timeout__(id, delay) -> __lx_desktop_timeout__(id)
 *   __lx_uuid__()                         <- crypto.randomUUID
 * 这四项在这里接线；require/module/exports、axios/he adapter 全部在 desktop-host.js 里。
 *
 * 三态（B-02）：安装/取链有明确回包 → Ok/Err；超时、JS 异常、无法解析 → Unknown 由上层折叠。
 * 诚实边界：桌面 QuickJS 回调链无真机可验证，本类只保证编译与协议自测通过，真机需用户配合。
 */
internal class LxDesktopEngine(
    private val appContext: Context,
    private val sourceId: String,
    private val metadata: LxScriptMetadata,
    private val rawScript: String,
    private val client: OkHttpClient,
    private val initTimeoutMs: Long = 30_000,
    private val requestTimeoutMs: Long = 25_000,
) : LxEngine {
    private val json = Json { ignoreUnknownKeys = true }
    private val thread = HandlerThread("LX-D-${metadata.name.take(20)}")
    private val handler: Handler
    private var context: QuickJSContext? = null
    private val closing = AtomicBoolean(false)
    private val initialized = CompletableDeferred<Map<String, LxCapability>>()
    private val pending = ConcurrentHashMap<String, CompletableDeferred<String>>()
    private val httpCalls = ConcurrentHashMap<String, Call>()
    private val timers = ConcurrentHashMap<Int, Boolean>()

    override val isClosed: Boolean get() = closing.get()

    init {
        thread.uncaughtExceptionHandler = Thread.UncaughtExceptionHandler { _, error ->
            initialized.completeExceptionally(IllegalStateException(error.message ?: "桌面脚本线程异常"))
            pending.values.forEach { it.completeExceptionally(error) }
        }
        thread.start()
        handler = Handler(thread.looper)
    }

    suspend fun start(): Map<String, LxCapability> {
        handler.post {
            if (closing.get()) { destroyOnThread(); return@post }
            runCatching { createEnvironment() }.onFailure { error ->
                initialized.completeExceptionally(IllegalStateException(error.readableMessage()))
            }
        }
        return try {
            withTimeoutOrNull(initTimeoutMs) { initialized.await() }
                ?: throw IllegalStateException("桌面脚本初始化超时")
        } catch (error: Throwable) {
            close()
            if (error is CancellationException) throw error
            throw IllegalStateException("桌面脚本初始化失败：${error.readableMessage()}")
        }
    }

    override suspend fun musicUrl(source: String, quality: String?, song: LxSong, variant: Int): String {
        check(initialized.isCompleted && !closing.get()) { "桌面音源脚本尚未就绪" }
        val key = "d_${UUID.randomUUID()}"
        val result = CompletableDeferred<String>()
        pending[key] = result
        val payload = buildJsonObject {
            put("musicItem", LxProtocol.desktopMusicItem(song))
            put("quality", quality ?: "320k")
            put("source", source)
        }.toString()
        handler.post { if (!closing.get()) callJs("__lx_desktop_call__", key, "mediaUrl", payload) }
        return try {
            withTimeoutOrNull(requestTimeoutMs) { result.await() }
                ?: run { close(); throw IllegalStateException("桌面脚本取流超时") }
        } finally {
            pending.remove(key)
        }
    }

    override fun close() {
        if (!closing.compareAndSet(false, true)) return
        if (Thread.currentThread() == thread) destroyOnThread() else handler.post { destroyOnThread() }
    }

    // ---------------------------------------------------------------- 环境装配

    private fun createEnvironment() {
        loadQuickJs()
        val js = QuickJSContext.create()
        context = js
        js.setMemoryLimit(MEMORY_LIMIT_BYTES)
        js.setMaxStackSize(512 * 1024)
        js.setConsole(object : QuickJSContext.Console {
            override fun log(info: String) { Log.d(TAG, "[${metadata.name}] $info") }
            override fun info(info: String) { Log.i(TAG, "[${metadata.name}] $info") }
            override fun warn(info: String) { Log.w(TAG, "[${metadata.name}] $info") }
            override fun error(info: String) { Log.e(TAG, "[${metadata.name}] $info") }
        })
        val global = js.globalObject
        global.setProperty("__lx_native_http__", JSCallFunction { args ->
            val key = args.getOrNull(0) as? String
            val options = args.getOrNull(1) as? String
            if (key != null && options != null) startDesktopHttp(key, options)
            null
        })
        global.setProperty("__lx_native_done__", JSCallFunction { args ->
            handleDone(
                args.getOrNull(0) as? String ?: return@JSCallFunction null,
                args.getOrNull(1) as? String,
                args.getOrNull(2) as? String,
            )
            null
        })
        global.setProperty("__lx_native_set_timeout__", JSCallFunction { args ->
            val id = (args.getOrNull(0) as? Number)?.toInt() ?: return@JSCallFunction null
            val delay = (args.getOrNull(1) as? Number)?.toLong()?.coerceIn(0, 86_400_000L) ?: 0L
            timers[id] = true
            handler.postDelayed({
                if (!closing.get() && timers.remove(id) != null) callJs("__lx_desktop_timeout__", id.toString())
            }, delay)
            null
        })
        global.setProperty("__lx_uuid__", JSCallFunction { UUID.randomUUID().toString() })

        val host = appContext.assets.open("lx/desktop-host.js").bufferedReader(Charsets.UTF_8).use { it.readText() }
        runCatching { js.evaluate(host, "lx-desktop-host.js") }
            .onFailure { throw IllegalStateException("桌面宿主加载失败: ${it.readableMessage()}") }

        // vendor 库随 APK 落盘（v0.2.31 备料），这里注入给宿主注册；缺一即明确失败，不静默降级。
        val axios = appContext.assets.open("lx/vendor/axios.js").bufferedReader(Charsets.UTF_8).use { it.readText() }
        val he = appContext.assets.open("lx/vendor/he.js").bufferedReader(Charsets.UTF_8).use { it.readText() }
        callJsExpect("__lx_desktop_provide_library__", "axios", axios)
        callJsExpect("__lx_desktop_provide_library__", "he", he)

        val meta = buildJsonObject {
            put("name", metadata.name)
            put("source", rawScript)
        }.toString()
        val descriptor = callJsReturn("__lx_desktop_install__", meta)
            ?: throw IllegalStateException("桌面脚本安装没有返回导出表")
        val caps = LxProtocol.parseDesktopCapabilities(descriptor)
        if (!initialized.isCompleted) initialized.complete(caps)
    }

    // ---------------------------------------------------------------- native 回调

    private fun handleDone(key: String, error: String?, response: String?) {
        val pendingCall = pending.remove(key) ?: return   // probe: 前缀等无等待者的调用直接吞掉
        if (!error.isNullOrBlank()) {
            pendingCall.completeExceptionally(IllegalStateException(error))
            return
        }
        val url = runCatching {
            json.parseToJsonElement(response ?: "{}").jsonObject["url"]?.jsonPrimitive?.contentOrNull
        }.getOrNull()
        if (url.isNullOrBlank()) pendingCall.completeExceptionally(IllegalStateException("桌面脚本没有返回播放地址"))
        else pendingCall.complete(url)
    }

    private fun startDesktopHttp(key: String, optionsJson: String) {
        val root = runCatching { json.parseToJsonElement(optionsJson).jsonObject }.getOrNull()
        if (root == null) { postHttpDone(key, "请求参数无法解析", null); return }
        val url = root["url"]?.jsonPrimitive?.contentOrNull.orEmpty()
        val request = try {
            buildLxRequest(url, root)
        } catch (error: Throwable) {
            postHttpDone(key, error.readableMessage(), null); return
        }
        val timeout = root["timeout"]?.jsonPrimitive?.doubleOrNull?.toLong()?.coerceIn(1_000, 60_000) ?: 20_000L
        val call = client.newBuilder().callTimeout(timeout, TimeUnit.MILLISECONDS).build().newCall(request)
        httpCalls[key] = call
        call.enqueue(object : Callback {
            override fun onFailure(c: Call, e: IOException) {
                httpCalls.remove(key)
                postHttpDone(key, if (c.isCanceled()) "请求已取消" else e.message.orEmpty(), null)
            }

            override fun onResponse(c: Call, r: Response) {
                httpCalls.remove(key)
                r.use {
                    try {
                        val bytes = it.body!!.byteStream().readLimited(MAX_RESPONSE_BYTES + 1)
                        if (bytes.size > MAX_RESPONSE_BYTES) throw IOException("响应超过 4 MB 限制")
                        val binary = root["binary"]?.jsonPrimitive?.contentOrNull == "true"
                        val ints = buildJsonArray { bytes.forEach { b -> add(JsonPrimitive(b.toInt() and 0xff)) } }
                        val body = if (binary) ints else {
                            val text = bytes.toString(Charsets.UTF_8)
                            runCatching { json.parseToJsonElement(text) }.getOrDefault(JsonPrimitive(text))
                        }
                        // 形状对齐 desktop-host.js 的 okHttpAdapter：status/statusText/headers/body/bytes
                        val result = buildJsonObject {
                            put("status", it.code)
                            put("statusText", it.message)
                            put("headers", buildJsonObject {
                                it.headers.toMultimap().forEach { (n, vs) -> put(n, vs.joinToString(",")) }
                            })
                            put("body", body)
                            if (binary) put("bytes", ints)
                        }.toString()
                        postHttpDone(key, null, result)
                    } catch (error: Throwable) {
                        postHttpDone(key, error.readableMessage(), null)
                    }
                }
            }
        })
    }

    private fun postHttpDone(key: String, error: String?, response: String?) {
        handler.post {
            if (!closing.get()) callJs("__lx_desktop_http_done__", key, error.orEmpty(), response.orEmpty())
        }
    }

    // ---------------------------------------------------------------- JS 调用

    private fun callJs(action: String, vararg args: String) {
        val js = context ?: return
        try {
            val function = js.globalObject.getJSFunction(action)
                ?: run { Log.w(TAG, "[${metadata.name}] JS 缺少函数 $action"); return }
            try {
                val returned = function.call(*args)
                if (returned is com.whl.quickjs.wrapper.JSObject) returned.release()
            } finally {
                function.release()
            }
        } catch (error: Throwable) {
            Log.w(TAG, "[${metadata.name}] $action: ${error.message}")
            if (!initialized.isCompleted) initialized.completeExceptionally(error)
        }
    }

    /** 有返回值的调用：provide_library / install 必须确认宿主真接住了，缺任一都判失败。 */
    private fun callJsExpect(action: String, vararg args: String) {
        val js = context ?: throw IllegalStateException("QuickJS 上下文不存在")
        val function = js.globalObject.getJSFunction(action)
            ?: throw IllegalStateException("桌面宿主缺少函数 $action（版本不匹配？）")
        try {
            function.call(*args)
        } finally {
            function.release()
        }
    }

    private fun callJsReturn(action: String, vararg args: String): String? {
        val js = context ?: return null
        val function = js.globalObject.getJSFunction(action) ?: return null
        return try {
            function.call(*args) as? String
        } finally {
            function.release()
        }
    }

    private fun destroyOnThread() {
        httpCalls.values.forEach { it.cancel() }
        httpCalls.clear()
        timers.clear()
        val error = IllegalStateException("桌面音源已关闭")
        pending.values.forEach { it.completeExceptionally(error) }
        pending.clear()
        runCatching { context?.destroy() }
        context = null
        thread.quitSafely()
    }

    private companion object {
        const val TAG = "LxDesktopEngine"
        const val MEMORY_LIMIT_BYTES = 32 * 1024 * 1024
        const val MAX_RESPONSE_BYTES = 4 * 1024 * 1024

        @Volatile private var loaderReady = false

        @Synchronized
        fun loadQuickJs() {
            if (loaderReady) return
            QuickJSLoader.init()
            loaderReady = true
        }
    }
}
