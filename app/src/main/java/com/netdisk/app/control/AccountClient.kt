package com.netdisk.app.control

import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.runBlocking

/**
 * 账号账本客户端（零成本账号密码 + 邀请裂变）。
 * 服务端 signer action=account；注册/登录/查自己/取盐免 token，seed/账台走账号作者号（role=AUTHOR）。
 * 密码只以 PBKDF2(salt,100000) 的 hash 过网，明文与 salt 管理在 AccountStore。
 */
object AccountClient {
    private const val ENDPOINT = "https://1540733190-ft53p2ehtn.ap-guangzhou.tencentscf.com"

    data class Me(val account: String, val role: String = "GUEST", val tier: String = "BRONZE",
                  val inviter: String = "", val inviteCode: String = "", val created: Long = 0)
    data class Result(val ok: Boolean, val code: Int = 0, val msg: String = "", val me: Me? = null,
                      val inviteCode: String = "", val salt: String = "", val board: Board? = null,
                      val invites: Invites? = null, val published: Published? = null,
                      val deviceState: DeviceState? = null)

    /** 设备门禁状态（云端计时/封禁真源；新用户体验档 24h、到期未注册锁设备）。 */
    data class DeviceState(val registered: Boolean = false, val account: String = "",
                           val banned: Boolean = false, val deviceBanned: Boolean = false,
                           val accountBanned: Boolean = false,
                           val trialStart: Long = 0L, val serverNow: Long = 0L)

    data class UserStat(val account: String, val invited: Int)
    data class Board(val total: Int = 0, val today: Int = 0, val active7d: Int = 0,
                     val tierDist: Map<String, Int> = emptyMap(),
                     val roleDist: Map<String, Int> = emptyMap(),
                     val leaderboard: List<UserStat> = emptyList(),
                     val tree: Map<String, List<String>> = emptyMap())

    // 用户邀请数据（自助邀请 + 邀请看板）
    data class InviteCode(val code: String, val max: Int, val used: Int, val created: Long = 0)
    data class Invitee(val account: String, val created: Long = 0)
    data class Invites(val account: String = "", val codes: List<InviteCode> = emptyList(),
                       val people: List<Invitee> = emptyList(), val invited: Int = 0,
                       val max: Int = 0, val used: Int = 0, val remain: Int = 0)
    data class Published(val code: String = "", val max: Int = 0, val owner: String = "")

    private fun enc(s: String) = URLEncoder.encode(s, "UTF-8")

    private fun get(vararg kv: String): JSONObject {
        val sb = StringBuilder(ENDPOINT).append("?")
        var i = 0
        while (i + 1 < kv.size) {
            if (i > 0) sb.append('&')
            sb.append(enc(kv[i])).append('=').append(enc(kv[i + 1]))
            i += 2
        }
        return runBlocking(Dispatchers.IO) {
            val conn = URL(sb.toString()).openConnection() as HttpURLConnection
            conn.requestMethod = "GET"
            conn.connectTimeout = 8000
            conn.readTimeout = 12000
            try {
                val status = conn.responseCode
                val stream = if (status in 200..299) conn.inputStream else (conn.errorStream ?: conn.inputStream)
                val text = BufferedReader(InputStreamReader(stream, "UTF-8")).use { it.readText() }
                JSONObject(text)
            } finally {
                conn.disconnect()
            }
        }
    }

    /** 统一 POST：参数进 body，hash 等凭据不进 URL（治 GET query 明文泄露）。 */
    private fun post(vararg kv: String): JSONObject {
        val body = JSONObject()
        var i = 0
        while (i + 1 < kv.size) { body.put(kv[i], kv[i + 1]); i += 2 }
        return runBlocking(Dispatchers.IO) {
            val conn = URL(ENDPOINT).openConnection() as HttpURLConnection
            conn.requestMethod = "POST"
            conn.doOutput = true
            conn.setRequestProperty("Content-Type", "application/json; charset=utf-8")
            conn.connectTimeout = 8000
            conn.readTimeout = 12000
            try {
                conn.outputStream.use { it.write(body.toString().toByteArray(Charsets.UTF_8)) }
                val status = conn.responseCode
                val stream = if (status in 200..299) conn.inputStream else (conn.errorStream ?: conn.inputStream)
                val text = BufferedReader(InputStreamReader(stream, "UTF-8")).use { it.readText() }
                JSONObject(text)
            } finally {
                conn.disconnect()
            }
        }
    }

    private fun err(root: JSONObject): Result {
        val code = root.optInt("code")
        return Result(false, code, root.optString("msg").ifBlank { "请求失败" })
    }

    fun register(account: String, pwdHash: String, salt: String, invite: String, device: String,
                 adminToken: String = ""): Result = try {
        val kv = mutableListOf("action", "account", "op", "register", "account", account,
            "pwd", pwdHash, "salt", salt, "invite", invite, "device", device)
        if (adminToken.isNotBlank()) { kv.add("token"); kv.add(adminToken) }  // 作者口令：豁免同设备多账号
        val root = get(*kv.toTypedArray())
        if (root.optInt("code") != 200) err(root)
        else Result(true, 200, "ok", inviteCode = root.optJSONObject("data")?.optString("inviteCode") ?: "")
    } catch (e: Exception) {
        Result(false, msg = "网络错误：${e.message ?: "无法连接"}")
    }

    fun login(account: String, pwdHash: String): Result = try {
        val root = get("action", "account", "op", "login", "account", account, "pwd", pwdHash)
        if (root.optInt("code") != 200) err(root)
        else {
            val d = root.optJSONObject("data")
            Result(true, 200, "ok", me = d?.let {
                Me(it.optString("account"), it.optString("role", "GUEST"),
                   it.optString("tier", "BRONZE"), it.optString("inviter"),
                   it.optString("inviteCode"))
            })
        }
    } catch (e: Exception) {
        Result(false, msg = "网络错误：${e.message ?: "无法连接"}")
    }

    /** 取账号 salt（换机登录：本地无 salt 时先取，再本地算 hash） */
    fun salt(account: String): Result = try {
        val root = get("action", "account", "op", "salt", "account", account)
        if (root.optInt("code") != 200) err(root)
        else Result(true, 200, "ok", salt = root.optJSONObject("data")?.optString("salt") ?: "")
    } catch (e: Exception) {
        Result(false, msg = "网络错误：${e.message ?: "无法连接"}")
    }

    /** 作者生成公告种子码：账号+hash 自证（服务端查 role=AUTHOR），owner 用自证账号、不信 caller。 */
    fun seed(account: String, pwdHash: String, max: Int = 50): Result = try {
        val root = post("action", "account", "op", "seed", "account", account,
            "hash", pwdHash, "max", max.toString())
        if (root.optInt("code") != 200) err(root)
        else Result(true, 200, "ok", inviteCode = root.optJSONObject("data")?.optString("code") ?: "")
    } catch (e: Exception) {
        Result(false, msg = "网络错误：${e.message ?: "无法连接"}")
    }

    /** 读取作者发布到公告的种子码（免 token，任何用户可读） */
    fun published(): Result = try {
        val root = get("action", "account", "op", "published")
        if (root.optInt("code") != 200) err(root)
        else {
            val d = root.optJSONObject("data")
            Result(true, 200, "ok", published = d?.let {
                Published(it.optString("code"), it.optInt("max"), it.optString("owner"))
            })
        }
    } catch (e: Exception) {
        Result(false, msg = "网络错误：${e.message ?: "无法连接"}")
    }

    /** 用户自助生成自己的邀请码（好友码，不进公告）；pwd 传本地 hash 自证 */
    fun inviteSeed(account: String, pwdHash: String, max: Int = 50): Result = try {
        val root = get("action", "account", "op", "invite-seed", "account", account,
            "pwd", pwdHash, "max", max.toString())
        if (root.optInt("code") != 200) err(root)
        else Result(true, 200, "ok",
            inviteCode = root.optJSONObject("data")?.optString("code") ?: "")
    } catch (e: Exception) {
        Result(false, msg = "网络错误：${e.message ?: "无法连接"}")
    }

    /** 用户看自己的邀请数据（我的码+用量+我邀请的人）；pwd 传本地 hash 自证 */
    fun myInvites(account: String, pwdHash: String): Result = try {
        val root = get("action", "account", "op", "my-invites", "account", account, "pwd", pwdHash)
        if (root.optInt("code") != 200) err(root)
        else {
            val d = root.optJSONObject("data") ?: return Result(true, 200, "ok", invites = Invites())
            val codes = mutableListOf<InviteCode>()
            d.optJSONArray("codes")?.let { arr ->
                for (i in 0 until arr.length()) {
                    val j = arr.optJSONObject(i) ?: continue
                    codes.add(InviteCode(j.optString("code"), j.optInt("max"),
                        j.optInt("used"), j.optLong("created")))
                }
            }
            val people = mutableListOf<Invitee>()
            d.optJSONArray("people")?.let { arr ->
                for (i in 0 until arr.length()) {
                    val j = arr.optJSONObject(i) ?: continue
                    people.add(Invitee(j.optString("account"), j.optLong("created")))
                }
            }
            Result(true, 200, "ok", invites = Invites(d.optString("account"), codes, people,
                d.optInt("invited"), d.optInt("max"), d.optInt("used"), d.optInt("remain")))
        }
    } catch (e: Exception) {
        Result(false, msg = "网络错误：${e.message ?: "无法连接"}")
    }

    /** 作者运营账台：账号+hash 自证（服务端查 role=AUTHOR），hash 走 POST body。 */
    fun board(account: String, pwdHash: String): Result {
      return try {
        val root = post("action", "account", "op", "list-users", "account", account, "hash", pwdHash)
        if (root.optInt("code") != 200) return err(root)
        val d = root.optJSONObject("data") ?: return Result(true, 200, "ok", board = Board())
        val tier = mutableMapOf<String, Int>(); val role = mutableMapOf<String, Int>()
        d.optJSONObject("tierDist")?.let { j -> j.keys().forEach { tier[it] = j.optInt(it) } }
        d.optJSONObject("roleDist")?.let { j -> j.keys().forEach { role[it] = j.optInt(it) } }
        val lb = mutableListOf<UserStat>()
        d.optJSONArray("leaderboard")?.let { arr ->
            for (i in 0 until arr.length()) {
                val j = arr.optJSONObject(i) ?: continue
                lb.add(UserStat(j.optString("account"), j.optInt("invited")))
            }
        }
        val tree = mutableMapOf<String, List<String>>()
        d.optJSONObject("tree")?.let { j -> j.keys().forEach { k ->
            val a = j.optJSONArray(k) ?: return@forEach
            tree[k] = (0 until a.length()).map { a.optString(it) }
        } }
        Result(true, 200, "ok", board = Board(d.optInt("total"), d.optInt("today"),
            d.optInt("active7d"), tier, role, lb, tree))
    } catch (e: Exception) {
        Result(false, msg = "网络错误：${e.message ?: "无法连接"}")
      }
    }

    /** 设备门禁状态：只按设备号查，用户态免鉴权。失败返回 ok=false（三态诚实：无法判定）。 */
    fun deviceState(device: String): Result = try {
        val root = get("action", "device", "op", "state", "device", device)
        if (root.optInt("code") != 200) err(root)
        else {
            val d = root.optJSONObject("data")
            Result(true, 200, "ok", deviceState = d?.let {
                DeviceState(it.optBoolean("registered"), it.optString("account"),
                    it.optBoolean("banned"), it.optBoolean("deviceBanned"),
                    it.optBoolean("accountBanned"), it.optLong("trialStart"), it.optLong("serverNow"))
            })
        }
    } catch (e: Exception) {
        Result(false, msg = "网络错误：${e.message ?: "无法连接"}")
    }

    /** 作者封禁/解封：账号锁 + 设备锁，账号+hash 自证（服务端查 role=AUTHOR）。 */
    fun moderate(account: String, pwdHash: String, target: String, ttype: String, op: String): Result = try {
        val root = post("action", "moderate", "op", op, "account", account, "hash", pwdHash,
            "target", target, "ttype", ttype)
        if (root.optInt("code") != 200) err(root) else Result(true, 200, "ok")
    } catch (e: Exception) {
        Result(false, msg = "网络错误：${e.message ?: "无法连接"}")
    }
}
