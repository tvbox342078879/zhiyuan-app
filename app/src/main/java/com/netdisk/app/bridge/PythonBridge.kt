package com.netdisk.app.bridge

import com.chaquo.python.Python
import com.netdisk.app.control.CrashCapture
import com.netdisk.app.core.OpResult

/**
 * Chaquopy 桥接：把现成 Python 能力（pan.py / 测活 / 引流 / share-parser）塞进 apk 本地跑。
 * 业务能力不重写，Kotlin 侧只做编排。
 */
object PythonBridge {
    private val py by lazy { Python.getInstance() }

    /** 调用 python 模块函数，返回字符串结果；异常转化为 OpResult */
    fun call(module: String, func: String, vararg args: String): OpResult<String> {
        // P0.75 慢操作埋点：Python 调用耗时记入环形缓冲，ANR 时随主线程栈一起落盘定位卡点。
        val t0 = System.currentTimeMillis()
        return try {
            val obj = py.getModule(module)
            val ret = obj.callAttr(func, *args)
            OpResult.Ok(ret?.toString() ?: "")
        } catch (e: Exception) {
            OpResult.Err("py.$module.$func 执行异常: ${e.message}", retryable = true)
        } finally {
            CrashCapture.noteSlow("py.$module.$func", System.currentTimeMillis() - t0)
        }
    }
}
