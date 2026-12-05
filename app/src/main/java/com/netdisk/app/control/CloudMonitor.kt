package com.netdisk.app.control

import android.content.Context
import org.json.JSONObject
import com.netdisk.app.bridge.PythonBridge
import com.netdisk.app.core.OpResult

/**
 * 云盘监测（本地闭环 · 不碰云端 · 不改判活）。
 * 内置基准池探七类判据特征，与上次快照 diff，连续 2 次异常才落告警。
 * 数据全在本地 SharedPreferences，不出设备、读失败保留空不写回（沿用签到归零教训）。
 *
 * 基准池 URL 取项目现成公开端点（各盘首页，稳定不失效），非分享链接；
 * dl 字段为下载态基准链接，留空="未配置"（缺项不算变化，符合按盘基线隔离原则）。
 */
object CloudMonitor {
    data class Target(
        val id: String, val name: String, val home: String,
        val dl: String = "", val confirmed: String = "2026-12-03",
    )

    // 6 条基准：项目现成公开端点（CloudLoginSheet.kt / NetDiskLink.kt 同源），人工确认日 2026-12-03
    val BASELINE = listOf(
        Target("quark", "夸克网盘", "https://pan.quark.cn/"),
        Target("baidu", "百度网盘", "https://pan.baidu.com/"),
        Target("ali", "阿里云盘", "https://www.aliyundrive.com/"),
        Target("tianyi", "天翼云盘", "https://cloud.189.cn/"),
        Target("xunlei", "迅雷", "https://pan.xunlei.com/"),
        Target("p115", "115网盘", "https://115.com/"),
    )

    /** 七类特征归一化的判据签名：state|code|location|contentType|isHtml|keywords|downloadState */
    data class Feat(
        val state: String, val code: Int, val location: String, val contentType: String,
        val isHtml: Boolean, val keywords: List<String>, val range206: Boolean,
        val bytes: Int, val downloadState: String,
    ) {
        fun sig(): String = listOf(
            state, code.toString(), location, contentType, isHtml.toString(),
            keywords.sorted().joinToString("+"), downloadState,
        ).joinToString("|")

        fun human(): String = buildString {
            append("状态 $code · $state")
            if (location.isNotBlank()) append(" · 跳转 ${location.take(48)}")
            if (keywords.isNotEmpty()) append(" · 关键词 ${keywords.joinToString("/")}")
            if (range206) append(" · 真出流 $bytes B")
            append(" · 下载态 $downloadState")
        }

        fun kind(): String {
            val k = keywords
            return when {
                "反爬" in k -> "反爬"
                "验证码" in k -> "验证码"
                "登录" in k -> "登录墙"
                "限流" in k -> "限流"
                isHtml && state == "alive" -> "状态语义"
                else -> "路由/跳转"
            }
        }
    }

    data class Rec(val sig: String, val ts: Long, val human: String, val changed: Boolean, val streak: Int)
    data class Alert(val kind: String, val evidence: String, val ts: Long)
    data class Snapshot(val recs: Map<String, Rec>, val alerts: Map<String, Alert>, val lastRun: Long)

    private const val SP = "zhiyuan_cloud_monitor"
    private const val KEY = "state_v1"
    private const val INTERVAL_MS = 3600_000L

    private fun sp(ctx: Context) = ctx.getSharedPreferences(SP, Context.MODE_PRIVATE)

    /** 读快照：解析失败/无数据一律返回空，绝不折叠成"有数据"，且不写回。 */
    fun load(ctx: Context): Snapshot {
        val raw = sp(ctx).getString(KEY, null) ?: return Snapshot(emptyMap(), emptyMap(), 0L)
        return try {
            val root = JSONObject(raw)
            val recs = mutableMapOf<String, Rec>()
            root.optJSONObject("recs")?.let { m ->
                for (k in m.keys()) {
                    val o = m.optJSONObject(k) ?: continue
                    recs[k] = Rec(
                        o.optString("sig"), o.optLong("ts"), o.optString("human"),
                        o.optBoolean("changed"), o.optInt("streak"),
                    )
                }
            }
            val alerts = mutableMapOf<String, Alert>()
            root.optJSONObject("alerts")?.let { m ->
                for (k in m.keys()) {
                    val o = m.optJSONObject(k) ?: continue
                    alerts[k] = Alert(o.optString("kind"), o.optString("evidence"), o.optLong("ts"))
                }
            }
            Snapshot(recs, alerts, root.optLong("lastRun"))
        } catch (_: Exception) {
            Snapshot(emptyMap(), emptyMap(), 0L)
        }
    }

    fun shouldRun(ctx: Context, force: Boolean = false): Boolean =
        force || System.currentTimeMillis() - load(ctx).lastRun > INTERVAL_MS

    /** 跑一轮基准池 + diff + 写回。调用方须在 Dispatchers.IO。 */
    fun run(ctx: Context): Snapshot {
        val prev = load(ctx)
        val now = System.currentTimeMillis()
        val recs = linkedMapOf<String, Rec>()
        val alerts = linkedMapOf<String, Alert>()
        BASELINE.forEach { t ->
            val r = PythonBridge.call("probe_alive", "probe_features", t.home, "0")
            val feat = if (r is OpResult.Ok) parse(r.data) else unknownFeat()
            val sig = feat.sig()
            val old = prev.recs[t.id]
            val changed = old != null && old.sig != sig
            val streak = if (changed) (old?.streak ?: 0) + 1 else 0
            recs[t.id] = Rec(sig, now, feat.human(), changed, streak)
            // 连续 2 次命中才落告警；恢复（sig 回到上次）即 streak 归零、告警自动撤
            if (streak >= 2) alerts[t.id] = Alert(feat.kind(), feat.human(), now)
        }
        val snap = Snapshot(recs, alerts, now)
        save(ctx, snap)
        return snap
    }

    /** 已跑过就只读展示，不重复打网盘。 */
    fun current(ctx: Context): Snapshot = load(ctx)

    private fun save(ctx: Context, snap: Snapshot) {
        try {
            val recs = JSONObject()
            snap.recs.forEach { (k, r) ->
                recs.put(k, JSONObject().put("sig", r.sig).put("ts", r.ts)
                    .put("human", r.human).put("changed", r.changed).put("streak", r.streak))
            }
            val alerts = JSONObject()
            snap.alerts.forEach { (k, a) ->
                alerts.put(k, JSONObject().put("kind", a.kind).put("evidence", a.evidence).put("ts", a.ts))
            }
            val root = JSONObject().put("recs", recs).put("alerts", alerts).put("lastRun", snap.lastRun)
            sp(ctx).edit().putString(KEY, root.toString()).apply()
        } catch (_: Exception) { /* 写失败不影响展示，保留旧快照 */ }
    }

    private fun parse(raw: String): Feat = try {
        val o = JSONObject(raw)
        val kw = mutableListOf<String>()
        o.optJSONArray("keyword")?.let { arr ->
            for (i in 0 until arr.length()) arr.optString(i).takeIf { it.isNotBlank() }?.let { kw.add(it) }
        }
        Feat(
            state = o.optString("state", "unknown"), code = o.optInt("code"),
            location = o.optString("location"), contentType = o.optString("contentType"),
            isHtml = o.optBoolean("isHtml"), keywords = kw,
            range206 = o.optBoolean("range206"), bytes = o.optInt("bytes"),
            downloadState = o.optString("downloadState", "unknown"),
        )
    } catch (_: Exception) {
        unknownFeat()
    }

    private fun unknownFeat() = Feat("unknown", 0, "", "", false, emptyList(), false, 0, "unknown")

    fun fmtTs(ts: Long): String = if (ts <= 0) "未运行" else
        java.text.SimpleDateFormat("MM-dd HH:mm", java.util.Locale.getDefault()).format(java.util.Date(ts))
}
