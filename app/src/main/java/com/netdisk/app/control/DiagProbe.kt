package com.netdisk.app.control

import android.content.Context

/**
 * 全功能通用诊断 · 探针接口（P0.71 → v0.2.36 判据底座）。
 * 任何功能模块（含以后上架的新功能）实现本接口并注册进 DiagRegistry，即自动纳入诊断，
 * 诊断中心/诊断包一行不用改。这是"不把界限定死在网盘"的机制保证。
 *
 * v0.2.36 三层判据（对标云盘净化 probe_alive 的 judge / judge_full / judge_deep）：
 *  - probe()：快诊，本机只读、秒级、不联网 —— 一律要实现；
 *  - deep()：深诊，按需联网只读，出结构化 DeepResult —— 默认 skip，需要的模块覆写；
 *  - deepTier()/weight()：验到哪一档 + 算法权重（反哺排序/热榜）—— 默认 none/1.0。
 * 新增方法全部带默认实现，现有 9 个探针零改动照常编译（接口兼容）。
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

/**
 * 深诊结构化结果（v0.2.36，对齐 music_doctor.judge_full / probe_alive.judge_deep 字段）。
 * state 五态 playable/alive/dead/unknown/skip 不折叠（B-02）；unknown 不洗绿，必须带死因。
 * v0.3.0 四态：新增 playable（真出音频字节），bytes/container 为 playable 必填证据。
 * 老版本兼容：stateZh 有值优先展示；读到 playable 但无 stateZh 时回落显示「可用」。
 * deepTier/deepProbe 明说"验到哪一档"，不做"必验到底"的假承诺。
 */
data class DeepResult(
    val module: String,
    val state: String,              // playable / alive / dead / unknown / skip
    val stateZh: String = "",
    val deathCause: String = "",    // 死因分型：反爬412/超时/需登录/DNS...
    val confidence: Double = 0.0,   // 置信度 0..1
    val detail: String = "",
    val suggest: String = "",       // 人话建议：换线路/贴码/更新规则...
    val deepTier: String = "none",  // 验到哪一档 A/B/C
    val deepProbe: String = "",     // 用了哪个深诊判据
    val raw: String = "",           // 原始报告（可复制）
    val bytes: Int = 0,             // P11：playable 必填，真出流字节数
    val container: String = "",     // P11：playable 必填，魔数嗅探容器 flac/mp3/wav...
) {
    companion object {
        /** 默认：该模块不支持/无需深诊。skip 不算失败（设计如此）。 */
        fun skip(module: String, why: String = "该模块无需联网深诊") = DeepResult(
            module = module, state = "skip", stateZh = "无需深诊", detail = why
        )
        /** 无法判定：unknown 不洗绿，必须给原因（B-02）。raw 可选带原始报告。 */
        fun unknown(module: String, why: String, raw: String = "") = DeepResult(
            module = module, state = "unknown", stateZh = "无法判定", detail = why,
            confidence = 0.0, deathCause = why, raw = raw
        )
        /** 可播放（P11）：真出音频字节，bytes/container 必填。 */
        fun playable(module: String, bytes: Int, container: String, detail: String = "") = DeepResult(
            module = module, state = "playable", stateZh = "可播放", detail = detail,
            bytes = bytes, container = container, confidence = 1.0
        )
        /** 老版本读到新 state 的回落显示：playable→可用，其余原样；stateZh 有值优先。 */
        fun displayZh(d: DeepResult): String = d.stateZh.ifBlank {
            when (d.state) { "playable" -> "可用"; "alive" -> "端点存活"; "dead" -> "失效"; "unknown" -> "无法判定"; else -> "无需深诊" }
        }

        /** 四态配色（P11）：可播放绿 / 端点存活黄 / 无法判定灰 / 失效红。 */
        fun stateTone(state: String): String = when (state) {
            "playable" -> "green"; "alive" -> "yellow"; "unknown" -> "gray"; "dead" -> "red"; else -> "gray"
        }
    }
}

/** 统一自检探针：只读、不改数据、错误码自解释。suspend 便于跑 IO（网络/文件）。 */
interface DiagProbe {
    val module: String

    /** 快诊：本机只读、秒级、不联网。所有探针必须实现。 */
    suspend fun probe(ctx: Context): ProbeResult

    /** 深诊：按需联网只读，出结构化结果。默认 skip —— 需要的模块覆写（当前仅 i Music）。
     *  quick=true 只跑搜索（秒级），false 跑全链（含取链验活）。 */
    suspend fun deep(ctx: Context, quick: Boolean = false): DeepResult = DeepResult.skip(module)

    /** 验到哪一档（对标 judge_deep.deepTier）：none/A/B/C。 */
    fun deepTier(): String = "none"

    /** 算法权重（反哺排序/热榜）：1.0 中性，<1 降权，>1 加权。默认不改排序。 */
    fun weight(): Double = 1.0
}
