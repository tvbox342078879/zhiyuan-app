package com.netdisk.app.control.probes

import android.content.Context
import com.netdisk.app.control.DiagProbe
import com.netdisk.app.control.ProbeResult
import com.whl.quickjs.android.QuickJSLoader
import com.whl.quickjs.wrapper.QuickJSContext
import java.util.concurrent.atomic.AtomicBoolean

/**
 * Step 2 可行性探针：验证 QuickJS 运行时能在知源进程里真实起来并跑通最小脚本。
 *
 * 只验证「引擎能不能起 + 能不能 eval + 能不能拿到返回值 + 能不能回收」，
 * 不加载任何 LX 音源脚本、不接网络、不碰宿主桥——那是 Step 3 的事。
 *
 * 三态诚实（B-02）：
 *  - PASS：so 加载 + context 创建 + eval 断言全命中（真阳性）
 *  - FAIL：明确异常（so 缺失 / abi 不支持 / JNI 失败 / eval 结果不符）（真阴性）
 *  - SKIP：调用时机/环境无法判定（本探针目前每个异常都归类到明确阶段，故用 FAIL 带阶段码）
 */
class QuickJsProbe : DiagProbe {
    override val module = "QuickJS"

    companion object {
        @Volatile
        private var loaderReady = false

        @Synchronized
        private fun ensureLoader() {
            if (loaderReady) return
            QuickJSLoader.init()
            loaderReady = true
        }
    }

    override suspend fun probe(ctx: Context): ProbeResult {
        var js: QuickJSContext? = null
        var phase = "loadLibrary"
        return try {
            phase = "loadLibrary"
            ensureLoader()

            phase = "createContext"
            js = QuickJSContext.create()

            phase = "eval"
            // 最小脚本：算术 + 字符串拼接，覆盖 number/string 两类返回值桥接
            val n = js.evaluate("40 + 2")
            val s = js.evaluate("'lx-' + 'qjs'")
            if (n !is Number || n.toInt() != 42) {
                return ProbeResult.fail(module, "EVAL_NUM_MISMATCH", "算术返回=$n（期望 42）")
            }
            if (s != "lx-qjs") {
                return ProbeResult.fail(module, "EVAL_STR_MISMATCH", "字符串返回=$s（期望 lx-qjs）")
            }

            phase = "destroy"
            js.destroy()
            js = null

            ProbeResult.pass(module, "so加载/建context/eval(42,lx-qjs)/destroy 全通")
        } catch (t: Throwable) {
            ProbeResult.fail(module, "QJS-$phase", "${t.javaClass.simpleName}: ${t.message}".take(160))
        } finally {
            // 异常路径兜底回收，避免 native context 泄漏；正常路径上面已 destroy 置空
            runCatching { js?.destroy() }
        }
    }
}
