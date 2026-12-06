package com.netdisk.app.control.probes

import android.content.Context
import com.netdisk.app.bridge.PythonBridge
import com.netdisk.app.control.DiagProbe
import com.netdisk.app.control.DeepResult
import com.netdisk.app.control.lx.LxPluginStore
import com.netdisk.app.control.MusicAccess
import com.netdisk.app.control.ProbeResult
import com.netdisk.app.core.OpResult

/**
 * i Music 内置七源探针（v0.2.34）：接入诊断中心，用户一键自检即可看到「为什么内置播不了」。
 *
 * 只读本机（诊断中心定位：不联网、不改数据）：
 *  - 权限三态拆解：作者 / 存量（有码或已登录）/ 已解锁 / 纯新装锁定——lockedReason 给具体原因。
 *  - 源健康台账：经 pan_shim.cmd_music_health 读 Python 内存态，看真机哪些源被熔断（不联网）。
 *  - LX 插件数：启用插件数（插件通道与内置权限独立，便于判「新装用户插件是否被锁」）。
 *
 * 具体的「取链失败死因」由 MusicScreen 在播放失败时写 TraceLog/DiagLog（本探针不跑慢网络），
 * 诊断包【操作轨迹】段自动带出——两段合起来即可自诊，不必用户描述。
 *
 * 三态诚实（B-02）：
 *  - PASS：内置可用（作者/存量/解锁），detail 带权限来源 + 源健康 + 插件数。
 *  - SKIP：纯新装锁定（这是设计如此、非故障），detail 带 lockedReason 解锁指引 + 插件数。
 *  - FAIL：Python 内核不可用 / 门面异常（真阴性，不假绿）。
 */
class MusicProbe : DiagProbe {
    override val module = "i Music"

    override suspend fun probe(ctx: Context): ProbeResult {
        // 权限三态拆解（谁放行的，写清楚，便于判「新装用户」）
        val author = MusicAccess.isAuthor(ctx)
        val legacy = MusicAccess.isLegacy(ctx)
        val unlocked = MusicAccess.hasBuiltinUnlock(ctx)
        val canBuiltin = author || legacy || unlocked
        val source = when {
            author -> "作者号"
            legacy -> "存量豁免(有码/已登录)"
            unlocked -> "内置解锁码"
            else -> "纯新装(锁定)"
        }
        val enabledPlugins = try {
            LxPluginStore.list(ctx).count { it.enabled }
        } catch (_: Throwable) { -1 }
        val pluginDesc = if (enabledPlugins < 0) "插件数=无法判定" else "插件数=$enabledPlugins(已启用)"

        // 源健康台账：纯内存门面，不联网
        val health = when (val r = PythonBridge.call("pan_shim", "cmd_music_health")) {
            is OpResult.Ok -> r.data.removePrefix("OK|").ifBlank { "台账空" }
            is OpResult.Err -> return ProbeResult.fail(module, "MUSIC-HEALTH-ERR", r.reason.take(120))
            is OpResult.Unknown -> return ProbeResult.skip(module, r.reason.take(120))
        }

        val detail = "权限来源=$source | $pluginDesc | 源健康[$health]"
        return if (canBuiltin) {
            ProbeResult.pass(module, detail)
        } else {
            // 锁定是设计如此（SKIP），但要给具体原因——用户据此知道去贴码/登录
            ProbeResult.skip(module, "$detail | 锁定原因=${MusicAccess.lockedReason(ctx)}")
        }
    }

    override fun deepTier(): String = "B"   // 能验到"搜索→取链验活→歌词"这一档，不假称必验到底

    /**
     * v0.2.36 深诊：复用现成 source_doctor 文本门面（P0 零改 Python），出结构化 DeepResult。
     * 只在此处解析文本→字段，判据单一真源仍在 source_doctor，不在 Kotlin 重写。
     * quick=true 只跑搜索；全链含取链验活。联网只读、不写文件（继承门面边界）。
     */
    override suspend fun deep(ctx: Context, quick: Boolean): DeepResult {
        val raw = when (val r = PythonBridge.call("pan_shim", "cmd_music_diagnose", "", "", if (quick) "1" else "0")) {
            is OpResult.Ok -> r.data
            is OpResult.Err -> return DeepResult.unknown(module, "深诊门面失败：${r.reason.take(120)}")
            is OpResult.Unknown -> return DeepResult.unknown(module, "深诊无法判定：${r.reason.take(120)}")
        }
        if (raw.startsWith("ERR|")) return DeepResult.unknown(module, raw.removePrefix("ERR|").take(160), raw = raw)
        // 从报告串提取判据字段（不重写判据，只做展示映射；unknown 不洗绿 B-02）
        val state = when {
            raw.contains("死因") || raw.contains("FAIL") || raw.contains("失效") -> "dead"
            raw.contains("UNKNOWN") || raw.contains("无法判定") -> "unknown"
            else -> "alive"
        }
        val cause = Regex("死因[：:]?\\s*([^\\n，,]{2,40})").find(raw)?.groupValues?.get(1)?.trim() ?: ""
        val conf = if (state == "alive") 0.9 else if (state == "dead") 0.85 else 0.3
        return DeepResult(
            module = module, state = state,
            stateZh = when (state) { "alive" -> "正常"; "dead" -> "失效"; else -> "无法判定" },
            deathCause = cause, confidence = conf,
            detail = if (quick) "快速深诊（仅搜索）" else "全链深诊（搜索→取链验活→歌词）",
            suggest = if (state == "alive") "无需处理" else "按上方死因换线路/贴解锁码/清缓存重试",
            deepTier = deepTier(), deepProbe = "source_doctor",
            raw = raw,
        )
    }
}
