package com.netdisk.app.control

import android.content.Context
import org.json.JSONObject

/**
 * 源头采料·源健康度台账（借鉴 Jackett/Prowlarr 能力探测 + TTL）。
 * 每源记录成功/失败次数与上次成功时间；连续失败自动降权，长时间未成功不误判为失效（TTL 重置）。
 * 存 SharedPreferences，不写版本库、不回显明文（B-05）。
 */
object SourceHealthStore {
    private const val SP = "zhiyuan_harvest_health"
    private const val KEY_STATS = "stats"
    private const val KEY_CAP = "capabilities" // 能力探测缓存：sourceId -> {"ok":bool,"ts":long}
    private const val TTL_MS = 24L * 3600 * 1000 // 24 小时未成功视为陈旧，降权系数重置
    private const val DEFAULT_CAP_TTL = 2100 // 能力探测 TTL（秒），可被源配置覆盖

    data class Stat(val ok: Int, val fail: Int, val lastOkTs: Long, val lastFailTs: Long, val latencyMs: Long = 0L)

    private fun sp(ctx: Context) = ctx.getSharedPreferences(SP, Context.MODE_PRIVATE)

    private fun readAll(ctx: Context): MutableMap<String, Stat> {
        val raw = sp(ctx).getString(KEY_STATS, null) ?: return mutableMapOf()
        val out = mutableMapOf<String, Stat>()
        try {
            val root = JSONObject(raw)
            for (k in root.keys()) {
                val o = root.optJSONObject(k) ?: continue
                out[k] = Stat(
                    ok = o.optInt("ok"), fail = o.optInt("fail"),
                    lastOkTs = o.optLong("lastOkTs"), lastFailTs = o.optLong("lastFailTs"),
                    latencyMs = o.optLong("latencyMs"),
                )
            }
        } catch (_: Exception) { }
        return out
    }

    fun all(ctx: Context): Map<String, Stat> = readAll(ctx)

    /** 降权系数 = 失败系数 × 耗时系数（Jackett/Prowlarr 按耗时/命中数判健康）。 */
    fun factor(ctx: Context, sourceId: String): Double {
        val s = readAll(ctx)[sourceId] ?: return 1.0
        val streak = (s.fail - s.ok).coerceAtLeast(0)
        val failFactor = if (streak == 0 || System.currentTimeMillis() - s.lastOkTs < TTL_MS) 1.0
        else maxOf(0.2, Math.pow(0.85, streak.toDouble()))
        // 耗时系数：30s 线性降到 0.5 下限；0ms/未采样按 1.0
        val latencyFactor = if (s.latencyMs <= 0) 1.0
        else maxOf(0.5, 1.0 - s.latencyMs / 30_000.0)
        return failFactor * latencyFactor
    }

    /** 能力探测缓存：TTL 内返回上次可达性(true可达/false不可达)，过期或无缓存返回 null。 */
    fun capability(ctx: Context, sourceId: String, ttlSec: Int = DEFAULT_CAP_TTL): Boolean? {
        val raw = sp(ctx).getString(KEY_CAP, null) ?: return null
        val o = try { JSONObject(raw).optJSONObject(sourceId) ?: return null } catch (_: Exception) { return null }
        val ts = o.optLong("ts")
        if (System.currentTimeMillis() - ts > ttlSec * 1000L) return null
        return o.optBoolean("ok")
    }

    /** 采料写回时同步刷新能力探测缓存（ok = 非 UNKNOWN，即源可达）。 */
    private fun saveCapability(ctx: Context, results: List<SourceHarvestEngine.SourceResult>, now: Long) {
        val raw = sp(ctx).getString(KEY_CAP, null)
        val root = try { JSONObject(raw ?: "{}") } catch (_: Exception) { JSONObject() }
        results.forEach { r ->
            root.put(r.sourceId, JSONObject().put("ok", r.state != SourceHarvestEngine.State.UNKNOWN)
                .put("ts", now))
        }
        sp(ctx).edit().putString(KEY_CAP, root.toString()).apply()
    }

    /** 采料结束后按三态写回：OK 记成功，UNKNOWN 记失败，EMPTY 不动（源可达但无料不算失败）。 */
    fun record(ctx: Context, results: List<SourceHarvestEngine.SourceResult>, now: Long = System.currentTimeMillis()) {
        val stats = readAll(ctx)
        results.forEach { r ->
            val old = stats[r.sourceId] ?: Stat(0, 0, 0L, 0L)
            val latency = if (r.latencyMs > 0) r.latencyMs else old.latencyMs
            stats[r.sourceId] = when (r.state) {
                SourceHarvestEngine.State.OK -> old.copy(ok = old.ok + 1, lastOkTs = now, latencyMs = latency)
                SourceHarvestEngine.State.UNKNOWN -> old.copy(fail = old.fail + 1, lastFailTs = now, latencyMs = latency)
                SourceHarvestEngine.State.EMPTY -> old.copy(latencyMs = latency)
            }
        }
        val root = JSONObject()
        stats.forEach { (id, s) ->
            val o = JSONObject().put("ok", s.ok).put("fail", s.fail)
                .put("lastOkTs", s.lastOkTs).put("lastFailTs", s.lastFailTs)
                .put("latencyMs", s.latencyMs)
            root.put(id, o)
        }
        sp(ctx).edit().putString(KEY_STATS, root.toString()).apply()
        saveCapability(ctx, results, now)
    }

    /** 报告用：某源健康摘要。 */
    fun summary(ctx: Context, sourceId: String): String {
        val s = readAll(ctx)[sourceId] ?: return "未采样"
        return "成功${s.ok}/失败${s.fail} · ${s.latencyMs}ms · 系数${String.format("%.2f", factor(ctx, sourceId))}"
    }

    fun reset(ctx: Context) = sp(ctx).edit().remove(KEY_STATS).remove(KEY_CAP).apply()
}
