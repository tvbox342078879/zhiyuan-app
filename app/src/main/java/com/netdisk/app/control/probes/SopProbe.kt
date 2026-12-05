package com.netdisk.app.control.probes

import android.content.Context
import com.netdisk.app.control.DiagProbe
import com.netdisk.app.control.ProbeResult
import com.netdisk.app.ui.OrderStore

/**
 * 知识库 SOP 探针：只读——验证宝藏一级 8 板块的拖动/隐藏状态读写是否正常、数据是否完整。
 * 不依赖 TreasureScreen 私有列表，用板块 id 副本比对（副本变更时不影响诊断框架）。
 */
class SopProbe : DiagProbe {
    override val module = "知识库SOP"
    override suspend fun probe(ctx: Context): ProbeResult = try {
        val defaults = listOf("云盘", "账号", "会员", "下载", "授权", "工坊", "规范", "更多")
        val order = OrderStore.read(ctx, NS, defaults)
        val hidden = OrderStore.hiddenIds(ctx, NS)
        val known = defaults.toSet()
        val badHidden = hidden.filter { it !in known }
        if (badHidden.isNotEmpty()) {
            ProbeResult.fail(module, "SOP-DATA-02", "隐藏项含未知id:${badHidden.take(3)}")
        } else {
            ProbeResult.pass(module, "板块=${order.size}/${defaults.size} · 隐藏=${hidden.size}")
        }
    } catch (e: Throwable) {
        ProbeResult.fail(module, "SOP-DATA-EX", e.toString().take(80))
    }

    companion object { private const val NS = "treasure" }
}
