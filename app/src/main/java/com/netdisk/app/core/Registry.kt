package com.netdisk.app.core

/** 中央注册表：加网盘只在这里加一格，主流程零改动 */
object Registry {
    private val adapters = linkedMapOf<String, PlatformAdapter>()

    fun register(adapter: PlatformAdapter) {
        adapters[adapter.id] = adapter
    }

    fun get(id: String): PlatformAdapter? = adapters[id]

    fun all(): List<PlatformAdapter> = adapters.values.toList()

    fun ids(): List<String> = adapters.keys.toList()
}
