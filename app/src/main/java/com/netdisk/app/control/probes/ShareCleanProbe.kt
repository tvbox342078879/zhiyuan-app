package com.netdisk.app.control.probes

import android.content.Context
import com.netdisk.app.bridge.PythonBridge
import com.netdisk.app.control.DiagLog
import com.netdisk.app.control.DiagProbe
import com.netdisk.app.control.ProbeResult
import com.netdisk.app.core.OpResult

/**
 * 云盘净化判据探针（v0.2.37）：把"云盘净化"三件套（share_clean/probe_alive/transfer_clean）
 * 的判据健康度接进诊断中心——这是 i Music 判据的原型来源，之前一直没进诊断（NetDiskProbe 只读 cookie）。
 *
 * 只读汇总（不联网、不写文件、不触发转存/删除）：
 *  - 调 pan_shim.cmd_share_clean_check 跑 share_clean.selftest 判据向量，出 'OK|n/n'。
 *  - 判据单一真源在 Python share_clean，Kotlin 不重写判据，只映射门面返回。
 *
 * 三态诚实（B-02）：
 *  - PASS：判据自检全过（OK|n/n）。
 *  - FAIL：判据自检不过 / 门面异常（真阴性，判据坏了必须暴露）。
 *  - detail 带 n/n，用户据此知"净化判据是好的，问题在别处"。
 */
class ShareCleanProbe : DiagProbe {
    override val module = "云盘净化"

    override suspend fun probe(ctx: Context): ProbeResult = try {
        when (val r = PythonBridge.call("pan_shim", "cmd_share_clean_check")) {
            is OpResult.Ok -> {
                val v = r.data.trim()
                if (v.startsWith("OK|")) {
                    ProbeResult.pass(module, "判据自检 ${v.removePrefix("OK|")} · 文件名净化三档正常")
                } else {
                    ProbeResult.fail(module, "SHARE-CLEAN-SELFTEST", DiagLog.mask(v.take(120)))
                }
            }
            is OpResult.Err -> ProbeResult.fail(module, "SHARE-CLEAN-ERR", DiagLog.mask(r.reason.take(120)))
            is OpResult.Unknown -> ProbeResult.skip(module, DiagLog.mask(r.reason.take(120)))
        }
    } catch (e: Throwable) {
        ProbeResult.fail(module, "SHARE-CLEAN-EX", DiagLog.mask(e.toString().take(120)))
    }
}
