package com.netdisk.app.control

import android.content.Context
import android.os.Build
import com.netdisk.app.core.Role
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/**
 * 全功能通用诊断 · 诊断包汇总（P0.71）。
 * 用户发我的就是这段文本：首行定位模块+触发动作，后接环境/崩溃栈/轨迹/全模块自检/配置。
 * - 遍历 DiagRegistry 所有探针（含以后上架的新功能），只读、脱敏。
 * - 漏注册的声明模块显式标 ⚠，不静默忽略。
 * - suspend + IO：探针可能走网络/文件，绝不阻塞主线程（崩溃根治原则）。
 */
object DiagReport {
    const val VERSION = "P0.71"

    /** 已声明模块清单（用于检测漏注册）——新功能上架在此加一行，漏注册会在包里暴露。 */
    val DECLARED_MODULES = listOf(
        "网盘/阿里", "网盘/百度", "网盘/夸克", "密码箱", "签到账本", "授权码", "知识库SOP", "工坊", "i Music",
        "留痕数据库", "云盘净化"
    )

    suspend fun build(
        ctx: Context,
        role: Role?,
        deviceId: String,
        auth: DiagAuth.AuthState,
        deep: DeepResult? = null,          // v0.2.37：本次会话用户点过的深诊结果，按需附上（不默认全跑）
    ): String = withContext(Dispatchers.IO) {
        val sb = StringBuilder()
        val now = SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.getDefault()).format(Date())
        sb.appendLine("===== i安诊断包 v2 · 全模块快照 · $now =====")

        // 环境
        val net = try {
            val cm = ctx.getSystemService(Context.CONNECTIVITY_SERVICE) as? android.net.ConnectivityManager
            val n = cm?.activeNetworkInfo
            if (n != null && n.isConnected) (if (n.type == android.net.ConnectivityManager.TYPE_WIFI) "WiFi" else "移动数据") else "无网络"
        } catch (_: Throwable) { "无法判定" }
        sb.appendLine("【环境】i安 $VERSION | Android ${Build.VERSION.RELEASE}(SDK ${Build.VERSION.SDK_INT}) | ${Build.MODEL} | 角色 ${role?.name ?: "未知"} | $net")
        sb.appendLine("【授权】" + if (auth.isAuthor) "作者免码（身份直达，不计次）"
            else if (auth.authorized) "授权码 ${auth.code} · 剩余 ${auth.remain} 次"
            else "未授权（仅能复制崩溃栈）")

        // 定位首行：模块 + 触发动作
        sb.appendLine("【定位】所在模块 = ${TraceLog.currentModule} | 页面 = ${TraceLog.currentPage} | 触发动作 = ${TraceLog.currentAction}")

        // 崩溃栈
        val crash = CrashCapture.readLast(ctx)
        if (crash != null) {
            sb.appendLine("【崩溃·最近1次】${crash.tag}")
            crash.stack.lineSequence().take(14).forEach { sb.appendLine("  $it") }
        } else {
            sb.appendLine("【崩溃·最近1次】无记录")
        }

        // 轨迹
        sb.appendLine("【操作轨迹·最近30步·全局跨板块】")
        val steps = TraceLog.recent(ctx)
        if (steps.isEmpty()) sb.appendLine("  （无轨迹）") else steps.takeLast(30).forEach { s ->
            val t = SimpleDateFormat("HH:mm:ss", Locale.getDefault()).format(Date(s.time))
            sb.appendLine("  $t ${s.action} [模块:${s.module}${if (s.page.isNotBlank()) "/${s.page}" else ""}]")
        }

        // 历史证据（v0.2.37）：把四份留痕当"免费数据库"接入——失败原因已埋在 reason 字段，
        // 不用重新埋点。只出脱敏后的 act/reason/平台/数量，不出文件名/fid/device（B-18 可溯源不外泄）。
        sb.appendLine("【历史证据·最近失败操作·脱敏】")
        try {
            val recentFails = mutableListOf<String>()
            for (b in ActivityLog.BUCKETS) {
                ActivityLog.history(ctx, b.key).all().take(8).forEach { h ->
                    if (h.reason.isNotBlank()) {
                        recentFails.add("  [${b.label}] ${h.act.ifBlank { "记录" }} · ${DiagLog.mask(h.reason.take(60))} · ${h.platform}")
                    }
                }
            }
            if (recentFails.isEmpty()) sb.appendLine("  （近期无带失败原因的记录）")
            else recentFails.take(10).forEach { sb.appendLine(it) }
            val auditLines = AuditLog(ctx).recent(5)
            if (auditLines.isNotEmpty()) {
                sb.appendLine("  【审计·最近5条】")
                auditLines.forEach { a ->
                    sb.appendLine("    ${a.event} · ${DiagLog.mask(a.detail.take(60))}")
                }
            }
        } catch (e: Throwable) {
            sb.appendLine("  ⚠ 历史证据读取异常：${DiagLog.mask(e.toString().take(80))}")
        }

        // 深诊·按需（v0.2.37）：只附本次会话用户点过深诊的模块，不默认全跑（避免包生成十几秒）
        if (deep != null) {
            sb.appendLine("【深诊·按需·${deep.module}】")
            sb.appendLine("  状态=${deep.state}/${deep.stateZh} | 置信度=${deep.confidence} | 验到=${deep.deepTier} | 判据=${deep.deepProbe}")
            if (deep.deathCause.isNotBlank()) sb.appendLine("  死因=${DiagLog.mask(deep.deathCause.take(120))}")
            if (deep.suggest.isNotBlank()) sb.appendLine("  建议=${DiagLog.mask(deep.suggest.take(160))}")
            if (deep.raw.isNotBlank()) sb.appendLine("  【原始报告·前1500字】\n${DiagLog.mask(deep.raw.take(1500))}")
        } else {
            sb.appendLine("【深诊·按需】本次未点深诊（快诊总览每行点「深诊›」可补，不默认联网）")
        }

        // 全模块自检：遍历注册表
        sb.appendLine("【全模块自检·注册表遍历】")
        val probes = DiagRegistry.all()
        if (probes.isEmpty()) {
            sb.appendLine("  ⚠ 注册表为空——探针未注册，检查启动装配")
        } else {
            // v0.2.36：诊断包与快诊 UI 共用 DiagRegistry.snapshot 口径（健康分+严重度排序），不各自遍历
            val snap = DiagRegistry.snapshot(ctx)
            sb.appendLine("  【健康分】${snap.score}/100 · ${snap.fail} 紧急 / ${snap.skip} 待确认 / ${snap.pass} 正常")
            snap.rows.forEach { r ->
                sb.appendLine("  [${r.module}] ${r.status.name}" +
                    (if (r.code.isNotBlank()) " ${r.code}" else "") +
                    (if (r.detail.isNotBlank()) " ${r.detail}" else ""))
            }
            // 漏注册检测
            val registered = probes.map { it.module }.toSet()
            val missing = DECLARED_MODULES.filter { declared -> registered.none { it.contains(declared) || declared.contains(it) } }
            missing.forEach { sb.appendLine("  ⚠ $it 未接入诊断（探针未注册）") }
        }

        // 配置快照
        sb.appendLine("【配置】设备号=${DiagLog.mask(deviceId)}（本机标识，非凭证）")
        sb.appendLine("【脱敏】token/密码/授权码/cookie/长串已打码，仅留前4后4")
        sb.appendLine("===== END =====")
        sb.toString()
    }
}
