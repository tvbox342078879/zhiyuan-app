package com.netdisk.app.control

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import com.netdisk.app.bridge.PythonBridge
import com.netdisk.app.core.OpResult
import com.netdisk.app.core.TriState

/**
 * 统一账本层（方案 v2）：三板块帖子 / 签到权益 / 去重指纹 的唯一出入。
 *
 * 后端可插拔：
 * - 当前后端 = LOCAL（SharedPreferences 降级）：功能真跑通、跨启动留存，凭证不依赖。
 * - 云后端 = CloudBase 云数据库：凭证到位后把 MODE 切 CLOUD，接口不变。
 *   云实现经云函数代理（密钥只在云函数环境变量，绝不进 APK）。
 *
 * 降级原因（显式记录，B-10）：历史云凭证无法复原（截图签名过期 / 文本提取为 COS 临时签名、
 * 配对验证签名失败 → 三态"无法判定"），故当前用本地账本保证可用，不假建库。
 */
class LedgerStore(private val ctx: Context, private val deviceId: String = "", private val isAuthor: Boolean = false) {

    enum class Mode { LOCAL, CLOUD }
    companion object {
        // 云数据库账本已部署（CloudBase PG + ledger 云函数），切 CLOUD。
        val MODE: Mode = Mode.CLOUD

        // 签到状态/流水独立后端：PG 实例 Isolated 期间签到必须可用 → 走本机 SP。
        // 签到本就是本机行为（跨设备不同步可接受），从全局 MODE 拆出，避免连带 dedup/posts。
        enum class CheckInMode { LOCAL, CLOUD }
        val CHECKIN_MODE: CheckInMode = CheckInMode.LOCAL

        // 历史数据（资源/群聊帖子）后端：
        // - GIT：客户端手贴 token 直连 GitHub（换机丢 token、写权限泄露，已淘汰）。
        // - CLOUD：CloudBase PG 实例被隔离（Isolated，无 API 可恢复），不可用。
        // - BOARD（当前）：走账号云函数 action=board，复用服务端 GH_PAT，账号+hash 自证，
        //   用户零 token、登录即用、全员共享同一份资源。
        enum class PostBackend { CLOUD, GIT, BOARD }
        val POST_BACKEND: PostBackend = PostBackend.BOARD

        private const val PREF = "ledger_v2"
        private const val K_POSTS = "posts"
        private const val K_CHECKIN = "checkin"
        private const val K_CHECKIN_LOG = "checkin_logs"
        private const val K_DEDUP = "dedup"
        private const val K_PROBE_RESULTS = "probe_results"  // 测活逐条结果旁路（不动云端8字段schema）
    }

    enum class Kind { DEMAND, OFFICIAL, OPEN_SITE, OPEN_PAN }
    enum class Status { SUBMITTED, PURIFIED, PENDING_AUTH, LISTED, REJECTED, INVALID }

    data class Post(
        val id: String,
        val kind: Kind,
        val text: String,
        val link: String,
        val status: Status,
        val deviceHash: String,
        val ts: Long,
        val fingerprint: String = "",
        val owner: String = "",   // 发布者账号（服务端下发的 lower 账号，分享者显示用）
    )

    private fun myHash(): String = deviceHash(deviceId)

    // ── 签到权益状态（JSON 持久化 / 云数据库）────────────────────────────
    /** 读取失败一律抛错，禁止折叠成 CheckInEngine.State()（否则会把真实签到当成 0，
     *  再被 saveCheckIn 写回覆盖 → 用户签到归零）。调用方必须 catch 并停止写回。 */
    class CheckInLoadFailed(reason: String) : RuntimeException(reason)

    fun loadCheckIn(): CheckInEngine.State {
        if (CHECKIN_MODE == CheckInMode.CLOUD && deviceId.isNotBlank()) {
            return try {
                CloudLedger.loadState(myHash()) ?: CheckInEngine.State()  // 新用户无记录才是真空态
            } catch (e: Exception) {
                throw CheckInLoadFailed(e.message ?: e.javaClass.simpleName)
            }
        }
        val raw = sp().getString(K_CHECKIN, null) ?: return CheckInEngine.State() // 新用户真空态
        // v0.7.62 归零补完：本地分支解析失败同样抛错，禁止 runCatching 折叠成真 0 再写回覆盖
        return try {
            val j = JSONObject(raw)
            CheckInEngine.State(
                baseTier = Tier.valueOf(j.optString("baseTier", Tier.BRONZE.name)),
                unlockedTier = Tier.valueOf(j.optString("unlockedTier", Tier.BRONZE.name)),
                unlockExpireDay = if (j.isNull("unlockExpireDay")) null else j.getLong("unlockExpireDay"),
                streak = j.optInt("streak"),
                lastDay = j.optLong("lastDay", -1),
                totalHalfPoints = j.optInt("totalHalfPoints"),
                cards = j.optInt("cards"),
                cardsIssued = j.optInt("cardsIssued"),
            )
        } catch (e: Exception) {
            throw CheckInLoadFailed(e.message ?: e.javaClass.simpleName)
        }
    }

    fun saveCheckIn(s: CheckInEngine.State) {
        if (CHECKIN_MODE == CheckInMode.CLOUD && deviceId.isNotBlank()) {
            runCatching {
                CloudLedger.call("save_state",
                    "devicehash", myHash(), "tier", s.baseTier.name,
                    "unlockedtier", s.unlockedTier.name,
                    "unlockexpireday", s.unlockExpireDay?.toString() ?: "null",
                    "streak", s.streak.toString(), "halfpoints", s.totalHalfPoints.toString(),
                    "cards", s.cards.toString(), "cardsissued", s.cardsIssued.toString(),
                    "lastday", s.lastDay.toString())
            }
            return
        }
        val j = JSONObject().apply {
            put("baseTier", s.baseTier.name)
            put("unlockedTier", s.unlockedTier.name)
            if (s.unlockExpireDay == null) put("unlockExpireDay", JSONObject.NULL)
            else put("unlockExpireDay", s.unlockExpireDay)
            put("streak", s.streak)
            put("lastDay", s.lastDay)
            put("totalHalfPoints", s.totalHalfPoints)
            put("cards", s.cards)
            put("cardsIssued", s.cardsIssued)
        }
        sp().edit().putString(K_CHECKIN, j.toString()).apply()
    }

    // ── 签到流水台账（append-only，用户自查）─────────────────────────
    /** 签到/补签/兑换后上报一条不可改流水；失败静默（台账不能挡主流程） */
    fun appendCheckinLog(action: String, day: Long, deltaHalf: Int, streakAfter: Int, note: String = "") {
        if (CHECKIN_MODE == CheckInMode.CLOUD) {
            if (deviceId.isNotBlank()) runCatching {
                CloudLedger.logCheckin(myHash(), action, day, deltaHalf, streakAfter, note)
            }
            return
        }
        // 本机流水：JSON 数组 append，只留最近 200 条，防止无限增长
        runCatching {
            val arr = runCatching { JSONArray(sp().getString(K_CHECKIN_LOG, "[]") ?: "[]") }
                .getOrDefault(JSONArray())
            arr.put(JSONObject().apply {
                put("deviceHash", myHash()); put("action", action); put("day", day)
                put("deltaHalf", deltaHalf); put("streakAfter", streakAfter); put("note", note)
                put("ts", System.currentTimeMillis())
            })
            val trimmed = JSONArray()
            for (i in maxOf(0, arr.length() - 200) until arr.length()) trimmed.put(arr.opt(i))
            sp().edit().putString(K_CHECKIN_LOG, trimmed.toString()).apply()
        }
    }

    fun loadCheckinLogs(): List<CloudLedger.CheckinLog> {
        if (CHECKIN_MODE == CheckInMode.CLOUD) {
            if (deviceId.isBlank()) return emptyList()
            return runCatching { CloudLedger.checkinLogs(myHash(), isAuthor) }.getOrDefault(emptyList())
        }
        // 本机流水：本机模式只看本机记录（无跨设备汇总），最新在前
        val raw = sp().getString(K_CHECKIN_LOG, "[]") ?: return emptyList()
        return runCatching {
            val arr = JSONArray(raw)
            (0 until arr.length()).mapNotNull { i ->
                val j = arr.optJSONObject(i) ?: return@mapNotNull null
                CloudLedger.CheckinLog(
                    j.optString("deviceHash"), j.optString("action"), j.optLong("day"),
                    j.optInt("deltaHalf"), j.optInt("streakAfter"), j.optString("note"), j.optLong("ts"))
            }.asReversed()
        }.getOrDefault(emptyList())
    }

    // ── 去重指纹：全局"完全重复"拦截 ─────────────────────────────────
    /** 指纹已存在返回发布者 deviceHash（用于提示"已有人发过"）；否则 null。
     *  CLOUD 下去重由云函数 submit 统一原子处理，这里返回 null 避免二次拦截。 */
    fun findFingerprint(fp: String): String? {
        if (MODE == Mode.CLOUD) return null
        val j = JSONObject(sp().getString(K_DEDUP, "{}"))
        return if (j.has(fp)) j.getString(fp) else null
    }

    /** 写入指纹（作者星耀豁免去重，不写）；CLOUD 下云函数 submit 已写 */
    fun putFingerprint(fp: String, deviceHash: String) {
        if (MODE == Mode.CLOUD) return
        val j = JSONObject(sp().getString(K_DEDUP, "{}"))
        j.put(fp, deviceHash)
        sp().edit().putString(K_DEDUP, j.toString()).apply()
    }

    // ── 三板块帖子 ───────────────────────────────────────────────────
    fun loadPosts(): List<Post> {
        if (POST_BACKEND == PostBackend.BOARD) {
            // 账号云函数通道：全员共享同一份资源，账号即钥匙、零 token。
            // fail-closed：未登录/网络失败抛异常交调用方显示原因，不吞成空历史当真。
            return BoardClient.list()
        }
        if (POST_BACKEND == PostBackend.GIT) {
            // fail-closed：无 token / 网络失败抛异常交调用方，不吞成空历史当真。
            return GitLedger.loadPosts(ctx)
        }
        if (MODE == Mode.CLOUD) return runCatching { CloudLedger.loadPosts() }.getOrDefault(emptyList())
        val raw = sp().getString(K_POSTS, "[]") ?: return emptyList()
        return runCatching {
            val arr = org.json.JSONArray(raw)
            (0 until arr.length()).mapNotNull { i ->
                val j = arr.optJSONObject(i) ?: return@mapNotNull null
                Post(
                    id = j.optString("id"),
                    kind = runCatching { Kind.valueOf(j.optString("kind")) }.getOrDefault(Kind.OPEN_PAN),
                    text = j.optString("text"),
                    link = j.optString("link"),
                    status = runCatching { Status.valueOf(j.optString("status")) }.getOrDefault(Status.SUBMITTED),
                    deviceHash = j.optString("deviceHash"),
                    ts = j.optLong("ts"),
                    fingerprint = j.optString("fingerprint"),
                    owner = j.optString("owner"),
                )
            }
        }.getOrElse { emptyList() }
    }

    /** 提交或状态更新（按 id 覆盖）。完全重复且非作者 → 返回 false */
    fun submit(post: Post, exempt: Boolean = false, onDuplicate: ((String) -> Unit)? = null): Boolean {
        if (POST_BACKEND == PostBackend.BOARD) {
            return try {
                BoardClient.post(ctx, post)
                true
            } catch (e: BoardClient.BoardException) {
                if (e.code == 409) onDuplicate?.invoke(e.message ?: "该资源已有人发布")
                else onDuplicate?.invoke(e.message ?: "提交失败：请登录")
                false
            } catch (e: Exception) {
                val detail = e.message?.takeIf { it.isNotBlank() } ?: e.javaClass.simpleName
                onDuplicate?.invoke("提交未成功（$detail），请重试"); false
            }
        }
        if (POST_BACKEND == PostBackend.GIT) {
            return try {
                GitLedger.submit(ctx, post, exempt)
                true
            } catch (e: GitLedger.Duplicate) {
                onDuplicate?.invoke(e.message ?: "该资源已有人发布"); false
            } catch (e: GitLedger.NoToken) {
                onDuplicate?.invoke(e.message ?: "未配置同步"); false
            } catch (e: Exception) {
                val detail = e.message?.takeIf { it.isNotBlank() } ?: e.javaClass.simpleName
                onDuplicate?.invoke("提交未成功（$detail），请重试"); false
            }
        }
        if (MODE == Mode.CLOUD) {
            return try {
                CloudLedger.submit(post, exempt)
                true
            } catch (e: CloudLedger.CloudException) {
                if (e.code == 2) { onDuplicate?.invoke(e.message ?: "该资源已有人发布"); false }
                else { onDuplicate?.invoke("提交失败：${e.message}"); false }
            } catch (e: Exception) {
                val detail = e.message?.takeIf { it.isNotBlank() } ?: e.javaClass.simpleName
                onDuplicate?.invoke("提交未成功（$detail），请重试"); false
            }
        }
        val posts = loadPosts().toMutableList()
        if (post.fingerprint.isNotBlank() && !exempt) {
            val owner = findFingerprint(post.fingerprint)
            if (owner != null && owner != post.deviceHash) {
                onDuplicate?.invoke("该资源已有人发布，不能重复发")
                return false
            }
            if (owner == post.deviceHash) {
                onDuplicate?.invoke("你已发过同一资源，不能重复发")
                return false
            }
        }
        val idx = posts.indexOfFirst { it.id == post.id }
        if (idx >= 0) posts[idx] = post else posts.add(post)
        persistPosts(posts)
        if (post.fingerprint.isNotBlank() && !exempt) putFingerprint(post.fingerprint, post.deviceHash)
        return true
    }

    /** 标记资源失效（任何登录用户可标，修掉旧权限不一致） */
    fun markInvalid(id: String): Boolean {
        if (POST_BACKEND == PostBackend.BOARD) {
            return runCatching { BoardClient.reportInvalid(ctx, id); true }.getOrDefault(false)
        }
        if (POST_BACKEND == PostBackend.GIT) {
            return runCatching { GitLedger.markInvalid(ctx, id, myHash(), isAuthor) }.getOrDefault(false)
        }
        if (MODE == Mode.CLOUD) {
            return runCatching {
                CloudLedger.markInvalid(id, myHash(), isAuthor)
                true
            }.getOrDefault(false)
        }
        val posts = loadPosts().toMutableList()
        val idx = posts.indexOfFirst { it.id == id }
        if (idx < 0) return false
        posts[idx] = posts[idx].copy(status = Status.INVALID)
        persistPosts(posts)
        return true
    }

    /** 批量标记失效（一键测活的 FAIL 列表一次提交）。BOARD 走批量接口，其余后端逐条。 */
    fun markInvalidBatch(ids: List<String>): Boolean {
        if (ids.isEmpty()) return true
        if (POST_BACKEND == PostBackend.BOARD) {
            return runCatching { BoardClient.reportInvalidBatch(ctx, ids); true }.getOrDefault(false)
        }
        return ids.all { markInvalid(it) }
    }

    /** 一键测活结果统计：三态不折叠。 */
    data class ProbeSummary(val total: Int, val alive: Int, val dead: Int, val unknown: Int, val reported: Int)

    /** 单条测活留痕（旁路 SP，不动云端 8 字段 schema）。 */
    data class ProbeRecord(
        val state: String,       // alive / dead / unknown
        val detail: String,      // 中文死因：需登录/反爬412/超时/页面提示失效...
        val provider: String,    // pan / web / tail
        val stateZh: String,
        val ts: Long = System.currentTimeMillis())

    /** 读逐条测活留痕：key→ProbeRecord。读失败返回空表（不抛，纯展示旁路）。 */
    fun loadProbeRecords(): Map<String, ProbeRecord> {
        val raw = sp().getString(K_PROBE_RESULTS, null) ?: return emptyMap()
        return runCatching {
            val obj = JSONObject(raw)
            val out = mutableMapOf<String, ProbeRecord>()
            for (k in obj.keys()) {
                val j = obj.optJSONObject(k) ?: continue
                out[k] = ProbeRecord(
                    j.optString("state"), j.optString("detail"),
                    j.optString("provider"), j.optString("stateZh"), j.optLong("ts"))
            }
            out
        }.getOrDefault(emptyMap())
    }

    /** 写逐条测活留痕（整表覆盖）。 */
    fun saveProbeRecords(records: Map<String, ProbeRecord>) {
        val obj = JSONObject()
        records.forEach { (id, r) ->
            obj.put(id, JSONObject().apply {
                put("state", r.state); put("detail", r.detail)
                put("provider", r.provider); put("stateZh", r.stateZh); put("ts", r.ts)
            })
        }
        sp().edit().putString(K_PROBE_RESULTS, obj.toString()).apply()
    }

    /**
     * 人工复核：点开链接确认是假失效/假无法判定后，就地把测活记录改为存活。
     * 只改旁路 SP（不动云端资源、不占配额），异常角标随即消失、不再计入异常分组；写审计可复查。
     */
    fun confirmAlive(id: String) {
        val cur = loadProbeRecords().toMutableMap()
        val old = cur[id]
        cur[id] = ProbeRecord("alive", "人工复核：链接可正常打开", old?.provider ?: "manual", "存活🟢(人工确认)")
        saveProbeRecords(cur)
        runCatching {
            AuditLog(ctx).append(AuditEvent(
                event = "复核确认正常", device = deviceId,
                detail = "id=$id 原判定=${old?.state ?: "?"}/${old?.detail ?: "?"} -> alive(人工)"))
        }
    }

    /**
     * 一键测活：判据走端侧 probe_alive.py（与工坊「云盘净化」单一真源，M1/M2）。
     * v0.2.42 判据对齐——旧版走云端 probe_engine.py：百度分享页是 HTML 壳，含登录 marker
     * 即 UNKNOWN「需登录」，而百度早已支持 shorturlinfo 免登录快检（-9 存在/-21 取消/140 无效），
     * 导致同一链接工坊能判活、分享胶囊却报"需登录"。改用端侧 batch_judge：
     *   - 百度走免登录快检（贴 cookie 再升验码）、夸克/UC 走游客真取链、其余诚实标注；
     *   - 三态不折叠，UNKNOWN 保留、绝不折叠成死链；
     *   - 端侧判据异常 fail-closed：全判 UNKNOWN 且不改任何资源（绝不因判活失败误删）。
     * 逐条结果写旁路 SP（卡片角标/异常分组读它，不动云端8字段）；FAIL 批量上报归档。
     */
    suspend fun probeAll(onProgress: ((done: Int, total: Int) -> Unit)? = null): ProbeSummary =
        withContext(Dispatchers.IO) {
            val posts = loadPosts()
            val records = mutableMapOf<String, ProbeRecord>()
            // 端侧判据：批量跑（内部百度独立快检池 + 其余并发），行按 url 对应。
            // 端侧 batch_judge 单批上限 30（_BATCH_MAX），资源超 30 必须分批，否则第 31 条起
            // 没有 row 会被误判 unknown。任一批失败 → fail-closed 全判 unknown，绝不误删。
            var judgeOk = posts.isEmpty()
            val rows = mutableListOf<JSONObject>()
            if (posts.isNotEmpty()) {
                for (batch in posts.map { it.link }.chunked(30)) {
                    val links = JSONArray().apply { batch.forEach { put(it) } }
                    val r = PythonBridge.call("probe_alive", "batch_judge", links.toString(), "3")
                    val arr = (r as? OpResult.Ok)?.let { JSONObject(it.data).optJSONArray("rows") }
                    if (arr == null) { judgeOk = false; break }   // 端侧判据不可用/结构异常
                    rows += (0 until arr.length()).mapNotNull { arr.optJSONObject(it) }
                }
            }
            val byLink = if (judgeOk) rows.associateBy { it.optString("url") } else emptyMap()
            val deadIds = mutableListOf<String>()
            var alive = 0; var unknown = 0
            posts.forEachIndexed { i, p ->
                val st: String; val detail: String; val provider: String; val zh: String
                val row = byLink[p.link]
                if (judgeOk && row != null) {
                    st = row.optString("state").ifBlank { "unknown" }
                    detail = listOf(row.optString("detail"), row.optString("cause"))
                        .firstOrNull { it.isNotBlank() } ?: "判活结果缺失"
                    provider = row.optString("platform").ifBlank { "unknown" }
                    zh = when (st.lowercase()) {
                        "alive", "pass" -> "能用"
                        "dead", "fail" -> "已失效"
                        else -> "无法判定"
                    }
                } else {
                    st = "unknown"; detail = "判活服务不可用"; provider = "unknown"; zh = "无法判定"
                }
                records[p.id] = ProbeRecord(st, detail, provider, zh)
                when (st.lowercase()) {
                    "alive", "pass" -> alive++
                    "dead", "fail" -> deadIds.add(p.id)
                    else -> unknown++
                }
                if (onProgress != null) withContext(Dispatchers.Main) { onProgress(i + 1, posts.size) }
            }
            saveProbeRecords(records)
            val reported = if (deadIds.isNotEmpty() && markInvalidBatch(deadIds)) deadIds.size else 0
            // C3 留痕：谁(设备)、何时、判了几条、三态分布、上报数、逐条死因，可复查可证伪
            runCatching {
                AuditLog(ctx).append(AuditEvent(
                    event = "统一测活", device = deviceId,
                    detail = "judge=端侧probe_alive.batch_judge; total=${posts.size} alive=$alive dead=${deadIds.size} unknown=$unknown reported=$reported; " +
                        records.entries.joinToString("|") { "${it.key}:${it.value.state}/${it.value.detail}" }))
            }
            ProbeSummary(posts.size, alive, deadIds.size, unknown, reported)
        }

    /** 已归档列表（人工复核入口）。 */
    fun archived(): List<Post> =
        if (POST_BACKEND == PostBackend.BOARD)
            runCatching { BoardClient.archived() }.getOrDefault(emptyList())
        else emptyList()

    /** 人工复核回滚：误判失效从归档移回上架（owner/作者校验在服务端）。 */
    fun restore(id: String): Boolean {
        val ok = if (POST_BACKEND == PostBackend.BOARD)
            runCatching { BoardClient.restore(ctx, id); true }.getOrDefault(false)
        else false
        // 复核留痕：谁把哪条判为假失效并恢复，可复查
        runCatching {
            AuditLog(ctx).append(AuditEvent(
                event = "复核恢复", device = deviceId,
                detail = "id=$id result=$ok"))
        }
        return ok
    }

    /** 删除资源（发布者本人 / 持有效授权码者）。授权码原文从本地偏好读取交服务端验签；
     *  authorized 仅作兼容参数（服务端不再采信客户端声明），无码的 GUEST 按钮本就不显示。 */
    fun delete(id: String, authorized: Boolean = false): Boolean {
        if (POST_BACKEND == PostBackend.BOARD) {
            return runCatching { BoardClient.remove(ctx, id); true }.getOrDefault(false)
        }
        if (POST_BACKEND == PostBackend.GIT) {
            // authorized 由 UI 侧 RoleGate 已判（作者可删任意/发布者本人），GitLedger 内再比对 owner 兜底
            return runCatching { GitLedger.delete(ctx, id, myHash(), authorized) }.getOrDefault(false)
        }
        if (MODE == Mode.CLOUD) {
            return runCatching {
                val code = ctx.getSharedPreferences("license", Context.MODE_PRIVATE)
                    .getString("code", null) ?: ""
                CloudLedger.delete(id, myHash(), code)
                true
            }.getOrDefault(false)
        }
        val posts = loadPosts().toMutableList()
        val removed = posts.removeAll { it.id == id }
        if (removed) persistPosts(posts)
        return removed
    }

    private fun persistPosts(posts: List<Post>) {
        val arr = org.json.JSONArray()
        posts.forEach { p ->
            arr.put(JSONObject().apply {
                put("id", p.id); put("kind", p.kind.name); put("text", p.text)
                put("link", p.link); put("status", p.status.name); put("deviceHash", p.deviceHash)
                put("ts", p.ts); put("fingerprint", p.fingerprint)
            })
        }
        sp().edit().putString(K_POSTS, arr.toString()).apply()
    }

    private fun sp() = ctx.getSharedPreferences(PREF, Context.MODE_PRIVATE)

    // 设备哈希沿用旧算法（跨版本识别同一用户）
    fun deviceHash(deviceId: String): String =
        java.security.MessageDigest.getInstance("SHA-256")
            .digest(deviceId.toByteArray()).joinToString("") { "%02x".format(it) }.take(16)
}
