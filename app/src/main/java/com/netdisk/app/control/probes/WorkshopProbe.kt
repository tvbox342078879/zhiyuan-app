package com.netdisk.app.control.probes

import android.content.Context
import com.netdisk.app.control.DiagProbe
import com.netdisk.app.control.ProbeResult
import com.netdisk.app.ui.OrderStore

/** 工坊探针：只读——验证工坊步骤/板块的拖动状态读写正常。 */
class WorkshopProbe : DiagProbe {
    override val module = "工坊"
    override suspend fun probe(ctx: Context): ProbeResult = try {
        val readOk = try { OrderStore.hiddenIds(ctx, NS); true } catch (_: Throwable) { false }
        if (readOk) ProbeResult.pass(module, "步骤状态读取正常") else ProbeResult.fail(module, "WORKSHOP-DATA-01", "状态读取失败")
    } catch (e: Throwable) {
        ProbeResult.fail(module, "WORKSHOP-EX", e.toString().take(80))
    }

    companion object { private const val NS = "pipeline" }
}
