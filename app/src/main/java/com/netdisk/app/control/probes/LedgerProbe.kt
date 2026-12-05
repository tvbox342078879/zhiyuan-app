package com.netdisk.app.control.probes

import android.content.Context
import com.netdisk.app.control.DiagLog
import com.netdisk.app.control.DiagProbe
import com.netdisk.app.control.LedgerStore
import com.netdisk.app.control.ProbeResult

/** 签到账本探针：只读 loadCheckIn，验证云端/本地读是否通、跨零点口径。读失败如实报 FAIL，不当 0。 */
class LedgerProbe(private val deviceId: String, private val isAuthor: Boolean) : DiagProbe {
    override val module = "签到账本"
    override suspend fun probe(ctx: Context): ProbeResult = try {
        val st = LedgerStore(ctx, deviceId, isAuthor).loadCheckIn()
        ProbeResult.pass(module, "连续=${st.streak}天 · 累计半分=${st.totalHalfPoints}")
    } catch (e: Throwable) {
        ProbeResult.fail(module, "LEDGER-CLOUD-01", DiagLog.mask(e.toString()).take(80))
    }
}
