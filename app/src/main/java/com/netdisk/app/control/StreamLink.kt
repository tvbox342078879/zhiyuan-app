package com.netdisk.app.control

import android.util.Base64
import com.netdisk.app.bridge.PythonBridge
import com.netdisk.app.core.OpResult
import org.json.JSONObject

/** 流式预览取链：只取直链+请求头，交给 Media3 边下边播，不等整文件落地。 */
data class StreamLink(val url: String, val ua: String, val ref: String, val cookie: String)

object StreamLinkRepo {
    fun fetch(fid: String, platform: String, alt: Boolean = false): OpResult<StreamLink> =
        when (val r = PythonBridge.call("pan_shim", "cmd_pan_link", fid, platform, if (alt) "1" else "0")) {
            is OpResult.Ok -> parse(r.data)
            is OpResult.Err -> OpResult.Err(r.reason, r.retryable)
            is OpResult.Unknown -> OpResult.Unknown(r.reason)
        }

    /** 官方式取链兜底：主路（PC UA）失败自动走备用 UA 通道（抗 23018/412），
     *  两路都失败才返回错误。参考 cmd_pan_link 的 alt 通道，最大化"点开即播"成功率。 */
    fun fetchWithFallback(fid: String, platform: String): OpResult<StreamLink> {
        val primary = fetch(fid, platform, alt = false)
        if (primary is OpResult.Ok && primary.data.url.isNotBlank()) return primary
        val alt = fetch(fid, platform, alt = true)
        if (alt is OpResult.Ok && alt.data.url.isNotBlank()) return alt
        // 两路都失败：优先返回带重试标记的错误，让上层转本地下载兜底
        return when (primary) {
            is OpResult.Err -> primary
            is OpResult.Unknown -> primary
            else -> alt
        }
    }

    private fun parse(data: String): OpResult<StreamLink> {
        if (!data.startsWith("LINK|")) {
            return if (data.startsWith("ERR|")) OpResult.Err(data.removePrefix("ERR|"), true)
            else OpResult.Unknown("取链返回格式异常: ${data.take(80)}")
        }
        return runCatching {
            val raw = String(Base64.decode(data.removePrefix("LINK|"), Base64.DEFAULT), Charsets.UTF_8)
            val o = JSONObject(raw)
            OpResult.Ok(StreamLink(
                o.getString("url"), o.optString("ua"),
                o.optString("ref"), o.optString("cookie")))
        }.getOrElse { OpResult.Unknown("取链解码失败: ${it.message}") }
    }
}
