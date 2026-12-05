package com.netdisk.app.control

/**
 * 全功能通用诊断 · 探针注册表（P0.71）。
 * App 启动时各模块把探针 register 进来；诊断时 all() 全遍历汇总。
 * 新功能上架 = 写一个探针 + 一行 register，诊断中心零改动。
 * 漏注册不静默：诊断包对"已声明模块清单"逐一比对，未接入的显式标 ⚠。
 */
object DiagRegistry {
    private val probes = LinkedHashMap<String, DiagProbe>()
    private val lock = Any()

    fun register(probe: DiagProbe) {
        synchronized(lock) { probes[probe.module] = probe }
    }

    fun all(): List<DiagProbe> = synchronized(lock) { probes.values.toList() }

    fun moduleNames(): List<String> = synchronized(lock) { probes.keys.toList() }
}
