package com.netdisk.app.control

import android.content.Context

/**
 * 全功能通用诊断 · 探针接口（P0.71）。
 * 任何功能模块（含以后上架的新功能）实现本接口并注册进 DiagRegistry，即自动纳入诊断，
 * 诊断中心/诊断包一行不用改。这是"不把界限定死在网盘"的机制保证。
 */
data class ProbeResult(
    val module: String,
    val status: Status,
    val code: String = "",
    val detail: String = "",
) {
    enum class Status { PASS, FAIL, SKIP }

    companion object {
        fun pass(module: String, detail: String = "") = ProbeResult(module, Status.PASS, detail = detail)
        fun fail(module: String, code: String, detail: String = "") = ProbeResult(module, Status.FAIL, code, detail)
        fun skip(module: String, detail: String = "") = ProbeResult(module, Status.SKIP, detail = detail)
    }
}

/** 统一自检探针：只读、不改数据、错误码自解释。suspend 便于跑 IO（网络/文件）。 */
interface DiagProbe {
    val module: String
    suspend fun probe(ctx: Context): ProbeResult
}
