package com.netdisk.app.control

import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.runBlocking

/**
 * 云数据库账本 HTTP 客户端。
 * 走账本云函数（函数 URL），密钥只在云函数环境变量，APK 内只有 URL + 公开 token。
 * 注意：SCF 触发器把 query 参数名全转小写，故所有键名用小写。
 */
object CloudLedger {
    private const val ENDPOINT = "https://1540733190-d8dzrvzdfh.ap-guangzhou.tencentscf.com"
    private const val TOKEN = "ndledger2026x7k9"

    /** 调用云函数，返回 data 字段（JSONObject / JSONArray / null）；失败抛异常 */
    fun call(action: String, vararg kv: String): Any? {
        val sb = StringBuilder(ENDPOINT)
        sb.append("?token=").append(enc(TOKEN)).append("&action=").append(enc(action))
        var i = 0
        while (i + 1 < kv.size) {
            sb.append('&').append(enc(kv[i])).append('=').append(enc(kv[i + 1]))
            i += 2
        }
        val url = sb.toString()
        // 机制修复：网络 I/O 强制落到 IO 线程。调用方（Compose onClick / LaunchedEffect）
        // 在主线程同步调用，若直接在主线程 openConnection 会抛 NetworkOnMainThreadException
        // （message 为 null），被上层 catch 成"未知错误"、loadPosts 被吞成空列表。
        // runBlocking(IO) 让请求在线程池执行，主线程阻塞等待但不再崩，覆盖所有调用点。
        return runBlocking(Dispatchers.IO) {
            var lastErr: Exception? = null
            repeat(2) { attempt ->
                val conn = URL(url).openConnection() as HttpURLConnection
                conn.requestMethod = "GET"
                conn.connectTimeout = 15000
                conn.readTimeout = 20000
                try {
                    val status = conn.responseCode
                    val stream = if (status in 200..299) conn.inputStream else conn.errorStream
                    val text = BufferedReader(InputStreamReader(stream ?: conn.inputStream, "UTF-8")).use { it.readText() }
                    val root = JSONObject(text)
                    val code = root.optInt("code", -1)
                    if (code == 0) { lastErr = null; return@runBlocking root.opt("data") }
                    // 业务异常（code=2 去重等）不重试，直接抛给调用方转成提示
                    throw CloudException(code, root.optString("msg"))
                } catch (e: CloudException) {
                    throw e
                } catch (e: Exception) {
                    lastErr = e
                    if (attempt == 0) Thread.sleep(300)
                } finally {
                    conn.disconnect()
                }
            }
            throw lastErr ?: RuntimeException("网络请求失败")
        }
    }

    private fun enc(s: String) = URLEncoder.encode(s, "UTF-8")

    class CloudException(val code: Int, message: String) : Exception(message)

    // ── 用户/签到 ──────────────────────────────────────────────
    fun loadState(deviceHash: String): CheckInEngine.State? {
        val d = call("user", "devicehash", deviceHash) as? JSONObject ?: return null
        return CheckInEngine.State(
            baseTier = runCatching { Tier.valueOf(d.optString("tier", "BRONZE")) }.getOrDefault(Tier.BRONZE),
            unlockedTier = runCatching { Tier.valueOf(d.optString("unlocked_tier", "BRONZE")) }.getOrDefault(Tier.BRONZE),
            unlockExpireDay = if (d.isNull("unlock_expire_day")) null else d.getLong("unlock_expire_day"),
            streak = d.optInt("streak"),
            lastDay = if (d.isNull("last_day")) -1 else d.getLong("last_day"),
            totalHalfPoints = d.optInt("half_points"),
            cards = d.optInt("cards"),
            cardsIssued = d.optInt("cards_issued"),
        )
    }

    fun checkIn(deviceHash: String, baseTier: String): CheckInEngine.State? {
        val d = call("checkin", "devicehash", deviceHash, "basetier", baseTier) as? JSONObject ?: return null
        return stateFrom(d)
    }

    fun makeUp(deviceHash: String, baseTier: String): CheckInEngine.State? {
        val d = call("makeup", "devicehash", deviceHash, "basetier", baseTier) as? JSONObject ?: return null
        return stateFrom(d)
    }

    fun exchange(deviceHash: String, baseTier: String): CheckInEngine.State? {
        val d = call("exchange", "devicehash", deviceHash, "basetier", baseTier) as? JSONObject ?: return null
        return stateFrom(d)
    }

    // ── 签到流水台账（append-only，用户自查）─────────────────────────
    /** 签到/补签/兑换成功后显式上报一条不可改流水 */
    fun logCheckin(deviceHash: String, action: String, day: Long, deltaHalf: Int,
                   streakAfter: Int, note: String = "") {
        call("log_checkin", "devicehash", deviceHash, "logaction", action,
            "day", day.toString(), "deltahalf", deltaHalf.toString(),
            "streakafter", streakAfter.toString(), "note", note)
    }

    data class CheckinLog(val deviceHash: String, val action: String, val day: Long,
                          val deltaHalf: Int, val streakAfter: Int, val note: String, val ts: Long)

    /** 查签到流水：查自己；作者 author=true 查全部 */
    fun checkinLogs(deviceHash: String, author: Boolean = false): List<CheckinLog> {
        val args = mutableListOf("devicehash", deviceHash)
        if (author) args += listOf("author", "1")
        val arr = call("checkin_logs", *args.toTypedArray()) as? JSONArray ?: return emptyList()
        return (0 until arr.length()).mapNotNull { i ->
            val j = arr.optJSONObject(i) ?: return@mapNotNull null
            CheckinLog(
                j.optString("device_hash"), j.optString("action"), j.optLong("day"),
                j.optInt("delta_half"), j.optInt("streak_after"), j.optString("note"), j.optLong("ts"))
        }
    }

    private fun stateFrom(d: JSONObject) = CheckInEngine.State(
        baseTier = runCatching { Tier.valueOf(d.optString("tier", "BRONZE")) }.getOrDefault(Tier.BRONZE),
        unlockedTier = runCatching { Tier.valueOf(d.optString("unlocked_tier", "BRONZE")) }.getOrDefault(Tier.BRONZE),
        unlockExpireDay = if (d.isNull("unlock_expire_day")) null else d.getLong("unlock_expire_day"),
        streak = d.optInt("streak"),
        lastDay = if (d.isNull("last_day")) -1 else d.getLong("last_day"),
        totalHalfPoints = d.optInt("half_points"),
        cards = d.optInt("cards"),
        cardsIssued = d.optInt("cards_issued"),
    )

    // ── 帖子 ──────────────────────────────────────────────────
    fun loadPosts(kind: String? = null): List<LedgerStore.Post> {
        val arr = call("posts", *(if (kind != null) arrayOf("kind", kind) else emptyArray())) as? JSONArray
            ?: return emptyList()
        return (0 until arr.length()).mapNotNull { i ->
            val j = arr.optJSONObject(i) ?: return@mapNotNull null
            LedgerStore.Post(
                id = j.optString("id"),
                kind = runCatching { LedgerStore.Kind.valueOf(j.optString("kind")) }.getOrDefault(LedgerStore.Kind.OPEN_PAN),
                text = j.optString("text"),
                link = j.optString("link"),
                status = runCatching { LedgerStore.Status.valueOf(j.optString("status")) }.getOrDefault(LedgerStore.Status.SUBMITTED),
                deviceHash = j.optString("device_hash"),
                ts = j.optLong("ts"),
                fingerprint = j.optString("fingerprint"),
            )
        }
    }

    /** 提交成功 true；去重拦截抛 CloudException(code=2, msg) */
    fun submit(post: LedgerStore.Post, exempt: Boolean) {
        call("submit",
            "id", post.id, "kind", post.kind.name, "text", post.text, "link", post.link,
            "status", post.status.name, "devicehash", post.deviceHash,
            "fingerprint", post.fingerprint, "exempt", exempt.toString())
    }

    fun markInvalid(id: String, deviceHash: String, author: Boolean) {
        call("mark_invalid", "id", id, "devicehash", deviceHash, "author", author.toString())
    }

    /** 删除资源：携带授权码原文交服务端验签（发布者本人可不带码） */
    fun delete(id: String, deviceHash: String, licenseCode: String) {
        call("delete", "id", id, "devicehash", deviceHash, "licensecode", licenseCode)
    }

    fun transfer(from: String, to: String, n: Int) {
        call("transfer", "from", from, "to", to, "n", n.toString())
    }
}
