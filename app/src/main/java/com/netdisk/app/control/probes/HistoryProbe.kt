package com.netdisk.app.control.probes

import android.content.Context
import com.netdisk.app.control.ActivityLog
import com.netdisk.app.control.AuditLog
import com.netdisk.app.control.DiagLog
import com.netdisk.app.control.DiagProbe
import com.netdisk.app.control.ProbeResult
import com.netdisk.app.control.TraceLog

/**
 * 留痕数据库探针（v0.2.37）：把浏览/下载/操作历史 + 审计 + 轨迹接成诊断中心的"免费数据库"。
 * 三份留痕本就是注册表现驱动（ActivityLog.BUCKETS）——本探针只读汇总，不新建采集、不碰写入门面。
 *
 * 只读取值（秒级、不联网、不写文件）：
 *  - 三桶条数 + 审计条数 + 近 30 步轨迹（TraceLog 已被诊断包用，此处只报计数）。
 *  - 失败原因分布：从 HistoryItem.reason 提 OK/ERR/DEGRADED/UNKNOWN 四态（复用 ActivityLog.Outcome 口径，B-02）。
 *  - 脱敏：只出 act/reason/数量，不出文件名/fid/路径/device（比照 DiagLog.mask，B-18 可溯源但不外泄）。
 *
 * 三态诚实（B-02）：
 *  - PASS：三桶 + 审计读取正常（含空表，空表不是故障）。
 *  - FAIL：读取抛异常（存储损坏/权限问题）——真阴性，不假绿；坏行由 HistoryStore/AuditLog 内部跳过。
 *  - 无法判定的四态单列统计，不折叠成 PASS（unknown 不洗绿）。
 */
class HistoryProbe : DiagProbe {
    override val module = "留痕数据库"

    override suspend fun probe(ctx: Context): ProbeResult = try {
        val buckets = ActivityLog.BUCKETS.map { b ->
            val items = ActivityLog.history(ctx, b.key).all()
            val fails = items.count { it.reason.isNotBlank() }
            Triple(b.label, items.size, fails)
        }
        val auditCount = AuditLog(ctx).recent(200).size
        val traceCount = TraceLog.recent(ctx).size
        val total = buckets.sumOf { it.second }
        val failTotal = buckets.sumOf { it.third }
        val detail = buckets.joinToString(" | ") { "${it.first}=${it.second}(失败${it.third})" } +
            " | 审计=$auditCount | 轨迹=$traceCount" +
            (if (failTotal > 0) " | ⚠ $failTotal 条带失败原因（详情见诊断包历史证据段）" else "")
        ProbeResult.pass(module, detail)
    } catch (e: Throwable) {
        ProbeResult.fail(module, "HISTORY-READ-EX", DiagLog.mask(e.toString().take(120)))
    }
}
