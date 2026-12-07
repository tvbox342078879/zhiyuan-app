package com.netdisk.app.control

import android.content.Context

/**
 * 全功能通用诊断 · 判据注册表（P0.71 → v0.2.36 统一入口 JudgeRegistry）。
 * App 启动时各模块把探针 register 进来；诊断时 all() 全遍历汇总。
 * 新功能上架 = 写一个探针 + 一行 register，诊断中心零改动。
 * 漏注册不静默：诊断包对"已声明模块清单"逐一比对，未接入的显式标 ⚠。
 *
 * v0.2.36 起本表是"快诊/深诊/健康分/排序"的单一真源（M1）：
 *  - quickAll() 全量快诊、snapshot() 健康分+统计+严重度排序 —— UI 与诊断包共用同一份口径；
 *  - deepOf() 按模块名查深诊，未注册/不支持返回 skip，不抛异常。
 * 所有遍历带 try/catch 兜底：单个探针异常不影响其余模块（三态诚实 B-02）。
 */
object DiagRegistry {
    private val probes = LinkedHashMap<String, DiagProbe>()
    private val lock = Any()

    /** 快诊汇总快照：UI 快诊总览与诊断包共用，避免两处口径漂移。 */
    data class Snapshot(
        val score: Int,                  // 健康分 0..100
        val pass: Int,
        val fail: Int,
        val skip: Int,
        val rows: List<ProbeResult>,     // 已按严重度排序：FAIL > SKIP > PASS
    )

    fun register(probe: DiagProbe) {
        synchronized(lock) { probes[probe.module] = probe }
    }

    fun all(): List<DiagProbe> = synchronized(lock) { probes.values.toList() }

    fun moduleNames(): List<String> = synchronized(lock) { probes.keys.toList() }

    fun find(module: String): DiagProbe? = synchronized(lock) { probes[module] }

    /** 全量快诊：逐个 probe，单个异常降级为该模块 FAIL，不拖垮整表。 */
    suspend fun quickAll(ctx: Context): List<ProbeResult> = all().map { p ->
        try {
            p.probe(ctx)
        } catch (e: Throwable) {
            ProbeResult.fail(p.module, "${p.module.uppercase()}-PROBE-EX", e.toString().take(120))
        }
    }

    /** 严重度排序：FAIL 优先，SKIP 次之，PASS 垫底；同档保持注册顺序（稳定）。 */
    fun sortBySeverity(list: List<ProbeResult>): List<ProbeResult> {
        val rank = fun(s: ProbeResult.Status) = when (s) {
            ProbeResult.Status.FAIL -> 0
            ProbeResult.Status.SKIP -> 1
            ProbeResult.Status.PASS -> 2
        }
        return list.sortedBy { r -> rank(r.status) }
    }

    /** 健康分：100 - FAIL*15 - SKIP*5，下限 0（SKIP 是"待确认"，轻扣不洗绿）。 */
    fun healthScore(list: List<ProbeResult>): Int {
        val f = list.count { it.status == ProbeResult.Status.FAIL }
        val s = list.count { it.status == ProbeResult.Status.SKIP }
        return (100 - f * 15 - s * 5).coerceAtLeast(0)
    }

    /** 一次遍历出齐：健康分 + 三态统计 + 排序后的行。UI 与诊断包都走这里。 */
    suspend fun snapshot(ctx: Context): Snapshot {
        val rows = sortBySeverity(quickAll(ctx))
        return Snapshot(
            score = healthScore(rows),
            pass = rows.count { it.status == ProbeResult.Status.PASS },
            fail = rows.count { it.status == ProbeResult.Status.FAIL },
            skip = rows.count { it.status == ProbeResult.Status.SKIP },
            rows = rows,
        )
    }

    /** 按模块名查深诊：未注册或不支持（默认 skip）都返回结构化结果，不抛异常。 */
    suspend fun deepOf(ctx: Context, module: String, quick: Boolean = false): DeepResult {
        val p = find(module) ?: return DeepResult.unknown(module, "模块未注册，无法深诊")
        return try {
            p.deep(ctx, quick)
        } catch (e: Throwable) {
            DeepResult.unknown(module, "深诊异常：${e.toString().take(120)}")
        }
    }
}
