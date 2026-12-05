package com.netdisk.app.control

import android.content.Context
import android.content.Intent
import com.netdisk.app.bridge.PythonBridge
import com.netdisk.app.core.FileKind
import com.netdisk.app.core.OpResult
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch

/**
 * 统一下载门面（v0.7.14 P0-1）。
 *
 * 设计纪律（B-08 正门入口 / 用户「不要制造通道」）：
 *  - 本文件**只做数据契约 + 薄包装**，不新造 HTTP 层、不新造下载管道、不新造历史存储。
 *  - 嗅探复用 pan_shim/pan.py 现成 parse；取链复用 DL_SPECS 注册表；
 *    下载执行复用现有 DownloadService → Registry.fetch → cmd_pan_fetch；历史复用 HistoryStore。
 *  - 加新网盘 = 在 DL_SPECS 注册一行 + 覆盖度读注册表自动更新，本门面与 UI 主干零改。
 *
 * 三段解耦，只靠三个结构通信：
 *   ParsedShare（嗅探结果） → DirectLink（取链结果） → DownloadResult（执行结果）。
 */
object PanDownload {
    // P0 统一入口：把「取好的直链落到中台历史 + 启动 DownloadService」抽成公共编排，
    // 供首页资源卡与工坊「链接下载」技能共用。执行仍落现有 DownloadService → dl_engine，
    // 本函数只做编排/落历史，不新造引擎、不新造存储（B-08 正门入口）。
    private val SubmitScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    /** 取链模式：对齐标准 ShareResolveRepository 的三条路径。 */
    enum class Mode {
        GUEST,     // 游客取链：分享参数换 __pugs，不传账号 Cookie，夸克 <=50MB
        LOGIN,     // 登录态免转存：账号 Cookie + 分享凭证（stoken/fidToken）
        TRANSFER,  // 转存兜底：先转存临时目录再取直链（全平台通用兜底）
    }

    /** 下载引擎：默认自研 Python（成功率已验证），原生引擎可选加速。 */
    enum class Engine { PYTHON, TURBODL }

    /** 三态（B-02）：PASS / FAIL / UNKNOWN，不折叠。 */
    enum class State { PASS, FAIL, UNKNOWN }

    /** 嗅探结果：平台 / shareId / 提取码 / fileRef。 */
    data class ParsedShare(
        val platform: String,
        val shareId: String,
        val code: String = "",
        val fileRef: String = "",
    )

    /** 取链结果：直链 + 请求头契约 + 模式/引擎标识。 */
    data class DirectLink(
        val url: String,
        val headers: Map<String, String> = emptyMap(),
        val mode: Mode = Mode.LOGIN,
        val size: Long = 0L,
        val name: String = "",  // v0.7.33：云盘真实文件名（detail items[].file_name），空则 UI 回退 shareId
    )

    /** 执行结果：三态 + 来源模式 + 引擎 + 原因。UI/历史只认这个结构。 */
    data class DownloadResult(
        val state: State,
        val mode: Mode,
        val engine: Engine,
        val file: String = "",
        val reason: String = "",
    )

    /**
     * 嗅探：复用 pan_shim.cmd_pan_parse（薄包装 pan.py:pan_parse_share_ex）。
     * 返回 "platform|shareId" 或 "platform|shareId|code"，解析失败返回 Err。
     */
    fun parse(shareText: String): OpResult<ParsedShare> {
        val r = PythonBridge.call("pan_shim", "cmd_pan_parse", shareText)
        return when (r) {
            is OpResult.Ok -> {
                // 三态诚实（B-02）：cmd_pan_parse 认不出/异常时返回 "ERR|..."，必须识别为失败，
                // 否则 platform="ERR" 被包成 Ok → E1 假 PASS、污染下游 E3（真机两图已坐实）。
                // 与 resolve() 的 LINK|/ERR| 判定对称，同一契约同一处理。
                val payload = r.data
                if (payload.startsWith("ERR|")) {
                    OpResult.Err(payload.removePrefix("ERR|").ifBlank { "嗅探失败" }, false)
                } else {
                    val parts = payload.split("|")
                    if (parts.size < 2 || parts[0].isBlank() || parts[1].isBlank()) {
                        OpResult.Unknown("嗅探结果格式异常: ${payload.take(80)}")
                    } else {
                        OpResult.Ok(ParsedShare(
                            platform = parts[0],
                            shareId = parts[1],
                            code = parts.getOrNull(2) ?: "",
                        ))
                    }
                }
            }
            is OpResult.Err -> OpResult.Err(r.reason, r.retryable)
            is OpResult.Unknown -> OpResult.Unknown(r.reason)
        }
    }

    /**
     * 取链：复用 pan_shim 的模式化取链入口（内部走 DL_SPECS 注册表，不改算法）。
     * mode=guest 时服务端下发 __pugs，pan_shim 会把 guestCookie 一并放进 headers。
     */
    fun resolve(share: ParsedShare, mode: Mode, fileRef: String = ""): OpResult<DirectLink> {
        val modeArg = when (mode) {
            Mode.GUEST -> "guest"
            Mode.LOGIN -> "login"
            Mode.TRANSFER -> "transfer"
        }
        val r = PythonBridge.call(
            "pan_shim", "cmd_pan_resolve",
            share.shareId, share.platform, modeArg, fileRef, share.code,
        )
        return when (r) {
            is OpResult.Ok -> {
                // 契约：LINK|<base64(json{url,headers,mode,size})> 或 ERR|...
                val payload = r.data
                if (payload.startsWith("LINK|")) {
                    runCatching { decodeLink(payload.removePrefix("LINK|"), mode) }
                        .getOrElse { OpResult.Unknown("取链结果解析失败: ${it.message}") }
                } else {
                    OpResult.Err(payload.removePrefix("ERR|").ifBlank { "取链失败" }, true)
                }
            }
            is OpResult.Err -> OpResult.Err(r.reason, r.retryable)
            is OpResult.Unknown -> OpResult.Unknown(r.reason)
        }
    }

    /**
     * E2 会话/列目录三态（v0.7.24）：E2 与 E3 是**同一次 resolve** 的串联步骤
     * （pan_shim.py:3758 stoken → :3782 detail 列目录 → :3811 download），故从 resolve 结果
     * 反推 E2，不另发网络、不改 Python 契约（B-08 正门，B-02 三态诚实）。
     *
     * 判定依据（确定性，非猜）：走到 download 步必已过 stoken+detail → 会话层 PASS；
     * 会话层各步的 ERR 前缀是 pan_shim.py 硬编码：
     *   stoken 失败 :3767/3772/3773、detail 失败 :3794/3796、未找到文件 :3809。
     * 注意 31001/require login 可能出现在 **download 步**（真机截图即此），
     * 必须先判 download 前置 PASS，不能拿 31001 误判会话层 FAIL。
     *
     * @return Pair(state, detail)  state ∈ PASS/FAIL/UNKNOWN
     */
    fun sessionState(dl: OpResult<DirectLink>, mode: Mode): Pair<String, String> {
        val anchor = "会话层见 pan_shim.py:3758-3805（stoken+detail）"
        return when (dl) {
            is OpResult.Ok -> "PASS" to "会话层通过（stoken+detail 列目录已成功，E3 才拿到直链）；$anchor"
            is OpResult.Err -> {
                val r = dl.reason
                when {
                    // 会话层失败：stoken / detail 步的硬编码前缀（pan_shim.py:3767/3772/3773/3794/3796/3809）。
                    // 用精确前缀白名单，不用 contains("31001")——31001 在 download 步也出现（:3837），
                    // 那里会话层已过，误判 FAIL 会把 E2 假红（真机截图正是 download 步 31001）。
                    r.startsWith("游客取链 stoken 失败") || r.startsWith("游客 stoken 失败") ||
                            r.startsWith("该分享需登录夸克网盘后才能下载") ||
                            r.startsWith("游客取链 detail 请求失败") ||
                            r.startsWith("游客取链 detail 业务失败") ||
                            r.startsWith("游客取链未找到可下载文件") ->
                        "FAIL" to "会话层失败：${r.take(120)}；$anchor"
                    // download 步及其后失败（:3828/:3832/:3835/:3837/:3839/:3842/:3845/:3848）——
                    // 能走到 download 步，必已过 stoken+detail（:3811 在 :3758/:3782 之后）→ 会话层 PASS。
                    // 31001 在此出现（:3837 需登录后下载）会话层已过，与会话层 :3772 前缀不同，不会误判。
                    r.startsWith("游客取链 download 请求失败") || r.startsWith("游客取链响应非 JSON") ||
                            r.startsWith("该文件超出游客可获取大小上限") || r.startsWith("该分享需登录后下载") ||
                            r.startsWith("游客取链失败 code=") || r.startsWith("游客取链未返回直链") ||
                            r.startsWith("游客取链 download_url 为空") || r.startsWith("文件大小 ") ->
                        "PASS" to "会话层通过（已过 stoken+detail、定位到 fid，失败在 download 步）；$anchor"
                    // 其余（平台不支持 :3753 / 异常 :3855 / 打包 / 登录态无会话层）无法判定 → 三态诚实，不猜
                    else ->
                        "UNKNOWN" to "会话层无法判定：${r.take(100)}；$anchor"
                }
            }
            is OpResult.Unknown -> "UNKNOWN" to "会话层无法判定：${dl.reason.take(100)}；$anchor"
        }
    }

    private fun decodeLink(b64: String, mode: Mode): OpResult<DirectLink> {
        val json = String(android.util.Base64.decode(b64, android.util.Base64.DEFAULT), Charsets.UTF_8)
        val o = org.json.JSONObject(json)
        val url = o.optString("url")
        if (url.isBlank()) return OpResult.Err("取链返回空 url", true)
        val headers = mutableMapOf<String, String>()
        o.optJSONObject("headers")?.let { h ->
            h.keys().forEach { k -> headers[k] = h.optString(k) }
        }
        return OpResult.Ok(DirectLink(
            url = url,
            headers = headers,
            mode = mode,
            size = o.optLong("size", 0L),
            name = o.optString("name", ""),
        ))
    }

    /** 覆盖度：读注册表，返回已注册平台列表（UI 覆盖度标注从这自动生成）。 */
    fun coverage(): OpResult<List<String>> {
        val r = PythonBridge.call("pan_shim", "cmd_pan_coverage")
        return when (r) {
            is OpResult.Ok -> OpResult.Ok(if (r.data.isBlank()) emptyList()
                                          else r.data.split(",").filter { it.isNotBlank() })
            is OpResult.Err -> OpResult.Err(r.reason, r.retryable)
            is OpResult.Unknown -> OpResult.Unknown(r.reason)
        }
    }

    /**
     * P0 统一编排：把门面取好的直链落到中台下载历史 + 启动 DownloadService。
     *
     * 与首页 downloadDirect 同构（同去重口径、同 HistoryStore、同 ACTION_START_DIRECT）；
     * 差别仅在接收 Context 作为顶层公共入口，工坊「链接下载」技能与首页共用这一份。
     * 文件落私有 cache → 完成由 DownloadService 复制公共 Download/，记录落 history_download.jsonl，
     * UI 中台 HistoryBody 读同一历史，零改动。
     *
     * @return 下载历史 id；失败/异常返回 OpResult 由调用方按三态展示。
     */
    fun submit(
        ctx: Context, link: DirectLink, name: String, linkText: String,
        engine: Engine = Engine.PYTHON,
    ): OpResult<String> {
        val plat = link.mode.name.lowercase()
        val h = java.security.MessageDigest.getInstance("SHA-256")
            .digest(linkText.toByteArray(Charsets.UTF_8)).joinToString("") { "%02x".format(it) }.take(32)
        val dest = java.io.File(ctx.cacheDir, "dl_$h")
        val statePath = dest.absolutePath + ".state"
        val newItem = HistoryItem(
            id = "${System.currentTimeMillis()}_${(0..99999).random()}",
            fid = linkText, name = name, kind = FileKind.OTHER, platform = plat,
            ts = System.currentTimeMillis(), localPath = dest.absolutePath, statePath = statePath,
            reason = "排队中", size = link.size,
            mime = DownloadSupport.mimeOf(name, FileKind.OTHER),
            savedPath = "Download/$name",
            mode = link.mode.name.lowercase(),
            engine = engine.name.lowercase(),  // v0.7.30：工坊链接下载传 TURBODL，首页默认 PYTHON
        )
        // v0.7.51：统一走 ActivityLog.download 门面（去重+act 回填+审计），根治直写缺 act/审计漏点
        val hid = try {
            ActivityLog.download(ctx, plat, newItem)
        } catch (e: Exception) {
            return OpResult.Err("写入下载历史失败: ${e.message}", false)
        }
        val headersJson = org.json.JSONObject().apply { link.headers.forEach { (k, v) -> put(k, v) } }.toString()
        SubmitScope.launch {
            val intent = Intent(ctx, DownloadService::class.java).apply {
                action = DownloadService.ACTION_START_DIRECT
                putExtra(DownloadService.EXTRA_HID, hid)
                putExtra(DownloadService.EXTRA_FID, linkText)
                putExtra(DownloadService.EXTRA_PLATFORM, plat)
                putExtra(DownloadService.EXTRA_DEST, dest.absolutePath)
                putExtra(DownloadService.EXTRA_STATE, statePath)
                putExtra(DownloadService.EXTRA_NAME, name)
                putExtra(DownloadService.EXTRA_SIZE, link.size)
                putExtra(DownloadService.EXTRA_DIRECT_URL, link.url)
                putExtra(DownloadService.EXTRA_HEADERS, headersJson)
                putExtra(DownloadService.EXTRA_ENGINE, engine.name.lowercase())
                putExtra(DownloadService.EXTRA_STABLE_KEY, linkText)
            }
            ctx.startForegroundService(intent)
        }
        return OpResult.Ok(hid)
    }
}
