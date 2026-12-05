package com.netdisk.app.control

import android.util.Base64
import com.netdisk.app.bridge.PythonBridge
import com.netdisk.app.core.OpResult
import org.json.JSONArray
import org.json.JSONObject

/** PDF 书签节点：标题 + 0 基页码 + 子节点（WPS 式层级目录）。 */
data class OutlineNode(val title: String, val page: Int, val children: List<OutlineNode>)

object PdfOutlineRepo {
    /** 读本地 PDF 的 outline；无书签/无 pypdf 返回 Ok(空树)，由 UI 回退页码网格。 */
    fun load(localPath: String): OpResult<List<OutlineNode>> =
        when (val r = PythonBridge.call("pdf_outline", "cmd_pdf_outline", localPath)) {
            is OpResult.Ok -> parse(r.data)
            is OpResult.Err -> OpResult.Err(r.reason, r.retryable)
            is OpResult.Unknown -> OpResult.Unknown(r.reason)
        }

    private fun parse(data: String): OpResult<List<OutlineNode>> {
        if (data.startsWith("NONE|") || data == "OUTLINE|" || data == "[]") {
            return OpResult.Ok(emptyList())
        }
        if (!data.startsWith("OUTLINE|")) {
            return OpResult.Err(data.removePrefix("ERR|").ifBlank { "目录返回格式异常" }, true)
        }
        return runCatching {
            val raw = String(Base64.decode(data.removePrefix("OUTLINE|"), Base64.DEFAULT), Charsets.UTF_8)
            OpResult.Ok(parseArray(JSONArray(raw)))
        }.getOrElse { OpResult.Err("目录解码失败：${it.message}", false) }
    }

    private fun parseArray(arr: JSONArray): List<OutlineNode> = (0 until arr.length()).map { i ->
        val o: JSONObject = arr.getJSONObject(i)
        val kids = o.optJSONArray("c")
        OutlineNode(
            title = o.optString("t", "？"),
            page = o.optInt("p", 0),
            children = if (kids != null) parseArray(kids) else emptyList()
        )
    }
}
