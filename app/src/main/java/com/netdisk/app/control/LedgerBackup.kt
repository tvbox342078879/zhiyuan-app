package com.netdisk.app.control

import android.content.Context
import android.util.Base64
import com.netdisk.app.core.FileKind
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest

/**
 * 阶段2 数据找回通道：把 app 使用产生的台账聚合 → 端到端加密 → 推私有 GitHub 仓；
 * 换机后从仓拉回 → 解密 → 按时间戳合并。注入 app 侧，token 用户手贴、绝不硬编码。
 *
 * 边界（用户已拍板）：
 * - 上仓（加密后）：签到状态/流水、积分等级、授权额度、拖动顺序、隐藏图标、密码箱状态、
 *   下载历史索引、诊断轨迹/日志/崩溃栈摘要。
 * - 绝不上仓：网盘 cookie/refresh token、链接原文、密码箱密码明文/初始码、安全问答明文
 *   （只存问答回答的 SHA-256，用于换机后校验"我记得答案"而非还原）。
 * - 口令忘了解不开（LedgerCrypto），不设后门；token 随手机丢无所谓，仓+口令在即可找回。
 * - 换机 deviceHash 会变 → 找回时不按当前 hash 找，而是列仓内全部设备目录让用户选。
 */
object LedgerBackup {
    private const val OWNER = "tvbox342078879"
    private const val REPO = "zhiyuan-netdisk-archive"
    private const val BRANCH = "main"
    private const val API = "https://api.github.com"
    private const val FORMAT = 1

    private const val PREF = "netdisk_ledger_backup"
    private const val K_TOKEN = "gh_token"             // MODE_PRIVATE ≙ 0600（Android 应用沙箱）
    private const val K_VERIFIER = "pass_verifier"     // 口令校验串（非口令原文）

    // ── token / 口令校验（本地私有存储，红线：不硬编码、不打印、不进日志）──
    fun saveToken(ctx: Context, token: String) {
        ctx.getSharedPreferences(PREF, Context.MODE_PRIVATE).edit().putString(K_TOKEN, token.trim()).apply()
    }
    fun getToken(ctx: Context): String =
        ctx.getSharedPreferences(PREF, Context.MODE_PRIVATE).getString(K_TOKEN, "") ?: ""
    fun hasToken(ctx: Context): Boolean = getToken(ctx).isNotBlank()
    fun clearToken(ctx: Context) {
        ctx.getSharedPreferences(PREF, Context.MODE_PRIVATE).edit().remove(K_TOKEN).apply()
    }
    fun saveVerifier(ctx: Context, pass: String) {
        ctx.getSharedPreferences(PREF, Context.MODE_PRIVATE).edit()
            .putString(K_VERIFIER, LedgerCrypto.verifier(pass)).apply()
    }
    fun hasVerifier(ctx: Context): Boolean =
        ctx.getSharedPreferences(PREF, Context.MODE_PRIVATE).getString(K_VERIFIER, null) != null
    /** 更换口令时校验通过后清除旧校验串，再走重设；不清会出现内存态已清但重启后又变"已设置"。 */
    fun clearVerifier(ctx: Context) {
        ctx.getSharedPreferences(PREF, Context.MODE_PRIVATE).edit().remove(K_VERIFIER).apply()
    }
    fun verifyPass(ctx: Context, pass: String): Boolean {
        val v = ctx.getSharedPreferences(PREF, Context.MODE_PRIVATE).getString(K_VERIFIER, null) ?: return false
        return LedgerCrypto.verifyVerifier(v, pass)
    }

    /** 不带 token 的公开 API（列目录/读文件用 contents，私有仓需 token，故此函数始终带 token）。 */
    private class HttpResult(val code: Int, val body: String)

    private fun request(method: String, path: String, token: String, body: String? = null): HttpResult {
        val conn = URL(API + path).openConnection() as HttpURLConnection
        conn.requestMethod = method
        conn.connectTimeout = 15000
        conn.readTimeout = 25000
        conn.setRequestProperty("Accept", "application/vnd.github+json")
        conn.setRequestProperty("X-GitHub-Api-Version", "2022-11-28")
        conn.setRequestProperty("User-Agent", "zhiyuan-ledger/1")
        if (token.isNotBlank()) conn.setRequestProperty("Authorization", "Bearer $token")
        if (body != null) {
            conn.doOutput = true
            conn.setRequestProperty("Content-Type", "application/json")
            conn.outputStream.use { it.write(body.toByteArray(Charsets.UTF_8)) }
        }
        val code = conn.responseCode
        val stream = if (code in 200..299) conn.inputStream else conn.errorStream
        val text = BufferedReader(InputStreamReader(stream ?: conn.inputStream, "UTF-8")).use { it.readText() }
        conn.disconnect()
        return HttpResult(code, text)
    }

    // ── 聚合：8 类台账 → JSON（明文，仅在内存；加密在上传前完成）──────────
    fun collect(ctx: Context, deviceId: String, isAuthor: Boolean): JSONObject {
        val root = JSONObject()
        root.put("format", FORMAT)
        root.put("ts", System.currentTimeMillis())
        root.put("deviceHash", sha256(deviceId).take(16))
        val sections = JSONArray()

        // 1 签到状态/积分/等级（含云端状态，读失败不折叠成 0）
        try {
            val st = LedgerStore(ctx, deviceId, isAuthor).loadCheckIn()
            root.put("checkin", JSONObject().apply {
                put("baseTier", st.baseTier.name); put("unlockedTier", st.unlockedTier.name)
                put("unlockExpireDay", st.unlockExpireDay ?: JSONObject.NULL)
                put("streak", st.streak); put("lastDay", st.lastDay)
                put("totalHalfPoints", st.totalHalfPoints); put("cards", st.cards)
                put("cardsIssued", st.cardsIssued)
            })
            sections.put("签到状态/积分/等级")
        } catch (_: Throwable) { sections.put("⚠ 签到状态读取失败（未备份）") }

        // 2 签到流水
        try {
            val logs = LedgerStore(ctx, deviceId, isAuthor).loadCheckinLogs()
            val arr = JSONArray()
            logs.forEach { l ->
                arr.put(JSONObject().apply {
                    put("action", l.action); put("day", l.day); put("deltaHalf", l.deltaHalf)
                    put("streakAfter", l.streakAfter); put("note", l.note); put("ts", l.ts)
                })
            }
            root.put("checkinLogs", arr); sections.put("签到流水(${logs.size}条)")
        } catch (_: Throwable) { sections.put("⚠ 签到流水读取失败（未备份）") }

        // 3 授权额度（诊断授权码 + 剩余次数）
        try {
            val sp = ctx.getSharedPreferences("netdisk_diag_auth", Context.MODE_PRIVATE)
            root.put("diagAuth", JSONObject().apply {
                put("redeemed", sp.getString("redeemed", "") ?: "")
                put("remain", sp.getString("remain", "") ?: "")
            })
            sections.put("诊断授权额度")
        } catch (_: Throwable) {}

        // 4 授权码（LicenseInfo：签发的正式码，只存码原文，验签在客户端本地做）
        try {
            val code = ctx.getSharedPreferences("license", Context.MODE_PRIVATE).getString("code", "") ?: ""
            root.put("licenseCode", code); sections.put("授权码")
        } catch (_: Throwable) {}

        // 5 拖动顺序 + 隐藏图标（8 命名空间原始 key）
        try {
            val order = JSONObject()
            val sp = ctx.getSharedPreferences("netdisk_order_prefs", Context.MODE_PRIVATE)
            sp.all.forEach { (k, v) -> if (v is String) order.put(k, v) }
            root.put("order", order); sections.put("拖动顺序/隐藏图标")
        } catch (_: Throwable) {}

        // 6 密码箱状态：只存开通标志 + 问答回答哈希，绝不存密码/初始码/问答明文
        try {
            val vault = JSONObject()
            vault.put("opened", VaultStore.isOpened(ctx))
            val ans = VaultStore.securityAnswer(ctx)
            vault.put("answerHash", if (ans.isNotBlank()) sha256(ans) else "")
            vault.put("hasSecurity", VaultStore.hasSecurity(ctx))
            root.put("vault", vault); sections.put("密码箱状态(问答哈希,无密码明文)")
        } catch (_: Throwable) {}

        // 7 历史索引（所有 bucket 遍历注册表；去本地缓存路径、mediaUri——换机无效且可能含隐私）
        //    机制化：新增历史卡只需在 ActivityLog.BUCKETS 加一行，备份自动覆盖
        try {
            val histories = JSONObject()
            ActivityLog.BUCKETS.forEach { b ->
                val arr = JSONArray()
                HistoryStore(ctx, b.key).all().forEach { h ->
                    arr.put(JSONObject().apply {
                        put("fid", h.fid); put("name", h.name); put("platform", h.platform)
                        put("kind", h.kind.name); put("ts", h.ts); put("reason", h.reason)
                        put("size", h.size); put("mime", h.mime); put("savedPath", h.savedPath)
                    })
                }
                histories.put(b.key, arr)
            }
            root.put("histories", histories)
            // 兼容老格式：downloadHistory 仍写一份（老版本恢复端可读）
            root.put("downloadHistory", histories.optJSONArray("download") ?: JSONArray())
            val total = ActivityLog.BUCKETS.sumOf { histories.optJSONArray(it.key)?.length() ?: 0 }
            sections.put("历史索引(${total}条/${ActivityLog.BUCKETS.size}卡)")
        } catch (_: Throwable) {}

        // 8 诊断轨迹/日志/崩溃栈摘要（DiagLog/TraceLog 已脱敏；崩溃栈取首行防泄密）
        try {
            val diag = JSONObject()
            val trace = JSONArray()
            TraceLog.recent(ctx).take(30).forEach { s ->
                trace.put(JSONObject().apply {
                    put("t", s.time); put("m", s.module); put("p", s.page); put("a", s.action)
                })
            }
            diag.put("trace", trace)
            val lines = JSONArray(); DiagLog.read(ctx).take(40).forEach { lines.put(it) }
            diag.put("log", lines)
            CrashCapture.readLast(ctx)?.let { c ->
                // 只留栈顶 6 行 + 过一遍脱敏，避免栈里出现路径/凭证
                diag.put("crashHead", DiagLog.mask(c.stack.lineSequence().take(6).joinToString("\n")))
                diag.put("crashTag", c.tag); diag.put("crashTime", c.time)
            }
            root.put("diag", diag); sections.put("诊断轨迹/日志/崩溃摘要")
        } catch (_: Throwable) {}

        root.put("sections", sections)
        return root
    }

    // ── 上传 / 列设备 / 下载 ────────────────────────────────────
    data class UploadResult(val ok: Boolean, val path: String = "", val message: String = "")

    /** 加密后 PUT 到仓；文件已存在先 GET sha 再带 sha 更新（GitHub contents API 要求）。 */
    suspend fun upload(ctx: Context, deviceId: String, isAuthor: Boolean, pass: String): UploadResult =
        withContext(Dispatchers.IO) {
            try {
                val token = getToken(ctx)
                if (token.isBlank()) return@withContext UploadResult(false, message = "未填写 GitHub token")
                val plain = collect(ctx, deviceId, isAuthor).toString()
                val cipher = LedgerCrypto.encrypt(plain, pass)
                val hash = sha256(deviceId).take(16)
                val path = "devices/$hash/ledger.json.enc"
                val apiPath = "/repos/$OWNER/$REPO/contents/$path?ref=$BRANCH"

                var sha: String? = null
                val existing = request("GET", apiPath, token)
                if (existing.code == 200) {
                    runCatching { JSONObject(existing.body).optString("sha", "").takeIf { it.isNotBlank() } }
                        .getOrNull()?.let { sha = it }
                } else if (existing.code !in listOf(404, 409)) {
                    return@withContext UploadResult(false, message = "检查旧文件失败(HTTP ${existing.code})：${brief(existing.body)}")
                }

                val content = JSONObject().apply {
                    put("message", "ledger backup $hash ${System.currentTimeMillis()}")
                    put("content", Base64.encodeToString(cipher.toByteArray(Charsets.UTF_8), Base64.NO_WRAP))
                    put("branch", BRANCH)
                    if (sha != null) put("sha", sha)
                }.toString()
                val resp = request("PUT", "/repos/$OWNER/$REPO/contents/$path", token, content)
                if (resp.code in 200..299) UploadResult(true, path, "已加密备份到仓")
                else UploadResult(false, message = "上传失败(HTTP ${resp.code})：${brief(resp.body)}")
            } catch (e: Throwable) {
                UploadResult(false, message = "备份异常：${e.message ?: e.javaClass.simpleName}")
            }
        }

    data class RemoteDevice(val path: String, val hash: String, val size: Long)

    /** 列出仓内 devices/ 下所有设备台账（换机后 deviceHash 变了也能看到旧设备）。 */
    suspend fun listDevices(ctx: Context): List<RemoteDevice> = withContext(Dispatchers.IO) {
        try {
            val token = getToken(ctx)
            if (token.isBlank()) return@withContext emptyList()
            val resp = request("GET", "/repos/$OWNER/$REPO/contents/devices?ref=$BRANCH", token)
            if (resp.code != 200) return@withContext emptyList()
            val arr = JSONArray(resp.body)
            (0 until arr.length()).mapNotNull { i ->
                val o = arr.optJSONObject(i) ?: return@mapNotNull null
                if (o.optString("type") != "dir") return@mapNotNull null
                val dir = o.optString("path")
                val ledger = request("GET", "/repos/$OWNER/$REPO/contents/$dir/ledger.json.enc?ref=$BRANCH", token)
                if (ledger.code == 200) {
                    val size = runCatching { JSONObject(ledger.body).optLong("size") }.getOrDefault(0L)
                    RemoteDevice("$dir/ledger.json.enc", o.optString("name"), size)
                } else null
            }
        } catch (_: Throwable) { emptyList() }
    }

    data class DownloadResult(val ok: Boolean, val data: JSONObject? = null, val message: String = "")

    /** 拉取指定设备台账 → 解密 → 解析 JSON。口令错会抛 AEADBadTag → 明确告诉用户口令不对。 */
    suspend fun download(ctx: Context, path: String, pass: String): DownloadResult = withContext(Dispatchers.IO) {
        try {
            val token = getToken(ctx)
            if (token.isBlank()) return@withContext DownloadResult(false, message = "未填写 GitHub token")
            val resp = request("GET", "/repos/$OWNER/$REPO/contents/$path?ref=$BRANCH", token)
            if (resp.code != 200) return@withContext DownloadResult(false, message = "拉取失败(HTTP ${resp.code})")
            val b64 = JSONObject(resp.body).optString("content", "").replace("\n", "")
            val cipher = String(Base64.decode(b64, Base64.DEFAULT), Charsets.UTF_8)
            val plain = LedgerCrypto.decrypt(cipher, pass)
            val data = JSONObject(plain)
            if (data.optInt("format") != FORMAT) return@withContext DownloadResult(false, message = "台账格式版本不兼容")
            DownloadResult(true, data, "解密成功")
        } catch (e: javax.crypto.AEADBadTagException) {
            DownloadResult(false, message = "恢复口令不对（或本机未设过口令）")
        } catch (e: Throwable) {
            DownloadResult(false, message = "解密失败：${e.message ?: e.javaClass.simpleName}")
        }
    }

    // ── 恢复合并（按字段写回；时间戳新的覆盖旧的，冲突项在 UI 展示让用户选）──
    data class RestoreResult(val applied: List<String>, val skipped: List<String>)

    suspend fun restore(ctx: Context, data: JSONObject): RestoreResult = withContext(Dispatchers.IO) {
        val applied = mutableListOf<String>()
        val skipped = mutableListOf<String>()
        // 1 签到状态：直接写本地 SP（loadCheckIn 云端优先，会把本地当缓存；写本地保证离线可恢复）
        try {
            data.optJSONObject("checkin")?.let { c ->
                val sp = ctx.getSharedPreferences("ledger_v2", Context.MODE_PRIVATE)
                val j = JSONObject().apply {
                    put("baseTier", c.optString("baseTier", "BRONZE"))
                    put("unlockedTier", c.optString("unlockedTier", "BRONZE"))
                    put("unlockExpireDay", if (c.isNull("unlockExpireDay")) JSONObject.NULL else c.optLong("unlockExpireDay"))
                    put("streak", c.optInt("streak")); put("lastDay", c.optLong("lastDay", -1))
                    put("totalHalfPoints", c.optInt("totalHalfPoints")); put("cards", c.optInt("cards"))
                    put("cardsIssued", c.optInt("cardsIssued"))
                }
                sp.edit().putString("checkin", j.toString()).apply()
                applied += "签到状态/积分/等级"
            }
        } catch (e: Throwable) { skipped += "签到状态(${e.javaClass.simpleName})" }

        // 2 授权额度
        try {
            data.optJSONObject("diagAuth")?.let { a ->
                ctx.getSharedPreferences("netdisk_diag_auth", Context.MODE_PRIVATE).edit()
                    .putString("redeemed", a.optString("redeemed"))
                    .putString("remain", a.optString("remain")).apply()
                applied += "诊断授权额度"
            }
        } catch (_: Throwable) {}

        // 3 授权码
        try {
            data.optString("licenseCode", "").takeIf { it.isNotBlank() }?.let { code ->
                ctx.getSharedPreferences("license", Context.MODE_PRIVATE).edit().putString("code", code).apply()
                applied += "授权码"
            }
        } catch (_: Throwable) {}

        // 4 拖动顺序/隐藏图标
        try {
            data.optJSONObject("order")?.let { o ->
                val sp = ctx.getSharedPreferences("netdisk_order_prefs", Context.MODE_PRIVATE)
                val ed = sp.edit()
                o.keys().forEach { k -> if (o.opt(k) is String) ed.putString(k, o.optString(k)) }
                ed.apply(); com.netdisk.app.ui.VaultState.bump()
                applied += "拖动顺序/隐藏图标"
            }
        } catch (_: Throwable) {}

        // 5 密码箱：恢复开通标志；问答哈希仅用于提示"需重设密码"，不还原明文
        try {
            data.optJSONObject("vault")?.let { v ->
                if (v.optBoolean("opened", false)) VaultStore.setOpened(ctx)
                applied += "密码箱开通态（密码需重设）"
            }
        } catch (_: Throwable) {}

        // 6 历史索引：遍历所有 bucket（新格式 histories）+ 兼容老 downloadHistory 字段；
        //    按 (platform,fid) 合并，跳过本地缓存路径
        try {
            val histories = data.optJSONObject("histories")
            val legacy = data.optJSONArray("downloadHistory")
            var totalAdded = 0
            ActivityLog.BUCKETS.forEach { b ->
                val arr = histories?.optJSONArray(b.key)
                    ?: if (b.key == "download") legacy else null
                    ?: return@forEach
                val store = HistoryStore(ctx, b.key)
                val existing = store.all().map { it.platform to it.fid }.toSet()
                var added = 0
                for (i in 0 until arr.length()) {
                    val o = arr.optJSONObject(i) ?: continue
                    val pf = o.optString("platform") to o.optString("fid")
                    if (pf in existing) continue
                    // 只写索引字段；localPath/statePath/mediaUri 留空（换机无效）
                    store.add(HistoryItem(
                        id = "restore_${System.currentTimeMillis()}_${b.key}_$i",
                        fid = pf.second, name = o.optString("name"),
                        kind = runCatching { FileKind.valueOf(o.optString("kind", "OTHER")) }
                            .getOrDefault(FileKind.OTHER),
                        platform = pf.first, ts = o.optLong("ts"),
                        reason = o.optString("reason"), size = o.optLong("size"),
                        mime = o.optString("mime"), savedPath = o.optString("savedPath"),
                    ))
                    added++
                }
                if (added > 0) { totalAdded += added; applied += "${b.label}(+$added)" }
            }
            if (totalAdded == 0) applied += "历史索引(无新增)"
        } catch (e: Throwable) { skipped += "历史索引(${e.javaClass.simpleName})" }

        RestoreResult(applied, skipped)
    }

    private fun sha256(s: String): String =
        MessageDigest.getInstance("SHA-256").digest(s.toByteArray()).joinToString("") { "%02x".format(it) }

    /** 错误体只留一行前 120 字，防止 token/路径从网络错误里回显。 */
    private fun brief(body: String): String = body.lineSequence().firstOrNull().orEmpty().take(120)
}
