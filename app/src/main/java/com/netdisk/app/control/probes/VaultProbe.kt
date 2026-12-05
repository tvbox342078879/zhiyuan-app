package com.netdisk.app.control.probes

import android.content.Context
import com.netdisk.app.control.DiagProbe
import com.netdisk.app.control.ProbeResult
import com.netdisk.app.control.VaultStore
import com.netdisk.app.ui.OrderStore

/** 密码箱探针：只读——能否打开、隐藏项读取。不触发密码校验（避免交互），只验证状态与数据完整。 */
class VaultProbe : DiagProbe {
    override val module = "密码箱"
    override suspend fun probe(ctx: Context): ProbeResult = try {
        val opened = VaultStore.isOpened(ctx)
        // 复用(ui.OrderStore)通过别名避免重复依赖；此处只数隐藏项数量，不读内容
        val hiddenCount = try { com.netdisk.app.ui.OrderStore.allHidden(ctx, NS).size } catch (_: Throwable) { -1 }
        if (hiddenCount < 0) {
            ProbeResult.fail(module, "VAULT-DATA-01", "隐藏项读取异常")
        } else {
            ProbeResult.pass(module, "已开通=$opened · 隐藏项=$hiddenCount")
        }
    } catch (e: Throwable) {
        ProbeResult.fail(module, "VAULT-CRASH", e.toString().take(80))
    }

    companion object {
        // 命名空间须与 MainActivity VAULT_NS 一致（MainActivity.kt:3494）；value 仅占位，allHidden 只用 key
        private val NS = mapOf(
            "home" to "", "cloud" to "", "pipeline" to "", "console" to "",
            "profile" to "", "treasure" to "", "cloudstate" to ""
        )
    }
}
