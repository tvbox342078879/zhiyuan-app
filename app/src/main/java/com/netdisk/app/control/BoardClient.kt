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
 * 共享资源板客户端（P1 一套钥匙）。
 *
 * 走账号云函数 signer 的 action=board，与账号系统同一端点、同一把服务端 GH_PAT。
 * 用户零 token：鉴权用本地会话的 account + pwd_hash 自证（与 invite_seed 同口径），
 * 明文密码不落地、hash 只是会话凭据。全员读写同一份私有仓 board/，天然多人共享。
 *
 * 写操作失败抛异常交调用方 fail-closed；list 网络失败也抛，不吞成空历史当真。
 */
object BoardClient {
    private const val ENDPOINT = "https://1540733190-ft53p2ehtn.ap-guangzhou.tencentscf.com"

    class BoardException(val code: Int, message: String) : Exception(message)

    private fun enc(s: String) = URLEncoder.encode(s, "UTF-8")

    /** 只读调用：参数进 GET query（list 无凭据，可缓存/可日志）。返回 data；code!=200 抛 BoardException。 */
    private fun call(vararg kv: String): Any? {
        val sb = StringBuilder(ENDPOINT).append("?action=board")
        var i = 0
        while (i + 1 < kv.size) {
            sb.append('&').append(enc(kv[i])).append('=').append(enc(kv[i + 1]))
            i += 2
        }
        return request("GET", sb.toString(), null)
    }

    /** 写调用：参数进 POST body，hash 等凭据不再出现在 URL（治 GET query 明文泄露）。
     *  服务端 _params 从 event.body 读 JSON，与 query 等价；基础鉴权口径不变。 */
    private fun callPost(vararg kv: String): Any? = callPostAction("board", *kv)

    /** 写调用到非 board 的 action（如 probe）：同样 POST body 传参，hash 不进 URL。 */
    private fun callPostAction(action: String, vararg kv: String): Any? {
        val body = JSONObject()
        var i = 0
        while (i + 1 < kv.size) { body.put(kv[i], kv[i + 1]); i += 2 }
        return request("POST", ENDPOINT + "?action=" + action, body.toString())
    }

    /** 统一 HTTP + 解析；P0.75 耗时埋点不变（finally 记，不吞异常不改返回值）。 */
    private fun request(method: String, url: String, bodyJson: String?): Any? {
        val t0 = System.currentTimeMillis()
        return runBlocking(Dispatchers.IO) {
            val conn = URL(url).openConnection() as HttpURLConnection
            conn.requestMethod = method
            if (bodyJson != null) {
                conn.doOutput = true
                conn.setRequestProperty("Content-Type", "application/json; charset=utf-8")
            }
            conn.connectTimeout = 8000
            conn.readTimeout = 12000
            try {
                if (bodyJson != null) conn.outputStream.use { it.write(bodyJson.toByteArray(Charsets.UTF_8)) }
                val status = conn.responseCode
                val stream = if (status in 200..299) conn.inputStream else (conn.errorStream ?: conn.inputStream)
                val text = BufferedReader(InputStreamReader(stream, "UTF-8")).use { it.readText() }
                val root = JSONObject(text)
                val code = root.optInt("code", -1)
                if (code != 200) throw BoardException(code, root.optString("msg"))
                root.opt("data")
            } finally {
                conn.disconnect()
                CrashCapture.noteSlow("board.$method", System.currentTimeMillis() - t0)
            }
        }
    }

    /** 当前本地会话的账号+hash（写操作鉴权用）。未登录返回 null，调用方引导登录。 */
    private fun self(ctx: android.content.Context): Pair<String, String>? {
        val a = AccountStore.account(ctx)
        val h = AccountStore.hash(ctx)
        return if (a.isBlank() || h.isBlank()) null else a to h
    }

    /** 全员共享资源列表；网络/业务失败抛异常（fail-closed，不吞空）。 */
    fun list(kind: String? = null): List<LedgerStore.Post> {
        val data = if (kind == null) call("op", "list")
                   else call("op", "list", "kind", kind)
        // 修"发布成功却显示已上架(0)"：服务端 index.py:112 返回 {"posts":[...]}（JSONObject），
        // 旧代码强转 JSONArray 失败吞空。兼容两种形态；结构都不符则 fail-closed 抛异常，不静默吞空。
        val arr = when (data) {
            is JSONArray -> data
            is JSONObject -> data.optJSONArray("posts")
                ?: throw BoardException(-1, "资源列表结构异常：缺 posts 字段")
            else -> throw BoardException(-1, "资源列表结构异常：${data?.javaClass?.simpleName ?: "null"}")
        }
        return (0 until arr.length()).mapNotNull { i ->
            val j = arr.optJSONObject(i) ?: return@mapNotNull null
            LedgerStore.Post(
                id = j.optString("id"),
                kind = runCatching { LedgerStore.Kind.valueOf(j.optString("kind")) }
                    .getOrDefault(LedgerStore.Kind.OPEN_PAN),
                text = j.optString("text"),
                link = j.optString("link"),
                status = runCatching { LedgerStore.Status.valueOf(j.optString("status")) }
                    .getOrDefault(LedgerStore.Status.SUBMITTED),
                deviceHash = j.optString("deviceHash"),
                ts = j.optLong("ts"),
                fingerprint = j.optString("fingerprint"),
                owner = j.optString("owner"),
            )
        }
    }

    /** 发布资源。账号+hash 自证；服务端去重冲突抛 BoardException(code=409)。 */
    fun post(ctx: android.content.Context, post: LedgerStore.Post) {
        val (a, h) = self(ctx) ?: throw BoardException(401, "请先登录")
        callPost("op", "post", "account", a, "hash", h,
            "id", post.id, "kind", post.kind.name, "text", post.text,
            "link", post.link, "status", post.status.name,
            "devicehash", post.deviceHash, "ts", post.ts.toString(),
            "fingerprint", post.fingerprint)
    }

    /** 标失效：任何登录用户可标（修掉旧权限不一致）。 */
    fun reportInvalid(ctx: android.content.Context, id: String) {
        val (a, h) = self(ctx) ?: throw BoardException(401, "请先登录")
        callPost("op", "report_invalid", "account", a, "hash", h, "id", id)
    }

    /** 批量标失效（一键测活：FAIL 的 id 一次提交，服务端移出列表进归档）。 */
    fun reportInvalidBatch(ctx: android.content.Context, ids: List<String>) {
        if (ids.isEmpty()) return
        val (a, h) = self(ctx) ?: throw BoardException(401, "请先登录")
        callPost("op", "report_invalid_batch", "account", a, "hash", h, "ids", ids.joinToString(","))
    }

    /** 删除：作者本人或发布者本人（服务端按 owner 判定）。 */
    fun remove(ctx: android.content.Context, id: String) {
        val (a, h) = self(ctx) ?: throw BoardException(401, "请先登录")
        callPost("op", "remove", "account", a, "hash", h, "id", id)
    }

    /** 统一判活：端侧只传 id+link，判据在云端 probe_engine 注册表（新增网盘/判据/分类端侧零发版）。
     *  返回逐条三态结果（含中文死因），账号+hash 自证；网络/业务失败抛异常交调用方 fail-closed。 */
    fun probe(ctx: android.content.Context, items: List<Pair<String, String>>): List<ProbeResult> {
        if (items.isEmpty()) return emptyList()
        val (a, h) = self(ctx) ?: throw BoardException(401, "请先登录")
        val arr = org.json.JSONArray()
        items.forEach { (id, link) ->
            arr.put(JSONObject().apply { put("id", id); put("link", link) })
        }
        val data = callPostAction("probe", "account", a, "hash", h, "items", arr.toString())
        val results = (data as? JSONObject)?.optJSONArray("results")
            ?: throw BoardException(-1, "判活结果结构异常：缺 results 字段")
        return (0 until results.length()).mapNotNull { i ->
            val j = results.optJSONObject(i) ?: return@mapNotNull null
            ProbeResult(
                id = j.optString("id"),
                state = j.optString("state"),
                detail = j.optString("detail"),
                provider = j.optString("provider"),
                stateZh = j.optString("stateZh"))
        }
    }

    /** 已归档列表：人工复核入口（list 不读归档）。 */
    fun archived(): List<LedgerStore.Post> {
        val data = call("op", "archived")
        val arr = when (data) {
            is JSONArray -> data
            is JSONObject -> data.optJSONArray("posts")
                ?: throw BoardException(-1, "归档列表结构异常：缺 posts 字段")
            else -> throw BoardException(-1, "归档列表结构异常：${data?.javaClass?.simpleName ?: "null"}")
        }
        return (0 until arr.length()).mapNotNull { i ->
            val j = arr.optJSONObject(i) ?: return@mapNotNull null
            LedgerStore.Post(
                id = j.optString("id"),
                kind = runCatching { LedgerStore.Kind.valueOf(j.optString("kind")) }
                    .getOrDefault(LedgerStore.Kind.OPEN_PAN),
                text = j.optString("text"), link = j.optString("link"),
                status = runCatching { LedgerStore.Status.valueOf(j.optString("status")) }
                    .getOrDefault(LedgerStore.Status.INVALID),
                deviceHash = j.optString("deviceHash"), ts = j.optLong("ts"),
                fingerprint = j.optString("fingerprint"))
        }
    }

    /** 人工复核回滚：误判失效从归档移回上架；owner/作者校验在服务端。 */
    fun restore(ctx: android.content.Context, id: String) {
        val (a, h) = self(ctx) ?: throw BoardException(401, "请先登录")
        callPost("op", "restore", "account", a, "hash", h, "id", id)
    }

    data class ProbeResult(
        val id: String, val state: String, val detail: String,
        val provider: String, val stateZh: String)

    /** 作者切档面板读当前有效等级/配额；账号+hash 自证（只读）。 */
    fun whoami(ctx: android.content.Context): TierInfo {
        val (a, h) = self(ctx) ?: throw BoardException(401, "请先登录")
        val d = callPost("op", "whoami", "account", a, "hash", h) as? JSONObject
            ?: throw BoardException(-1, "等级信息结构异常")
        return TierInfo(
            account = d.optString("account"), role = d.optString("role"),
            realTier = d.optString("realTier"), testTier = d.optString("testTier"),
            tier = d.optString("tier"), quota = d.optInt("quota"),
            exempt = d.optBoolean("exempt"))
    }

    /** 作者切档：五档 bronze/gold/diamond/star/off。账号+hash 自证，服务端查账本 role==AUTHOR；
     *  口令已下线。非作者服务端返回 403。 */
    fun setTestTier(ctx: android.content.Context, tier: String): TierInfo {
        val (a, h) = self(ctx) ?: throw BoardException(401, "请先登录")
        val d = callPost("op", "set_test_tier", "account", a, "hash", h,
            "tier", tier) as? JSONObject
            ?: throw BoardException(-1, "切档返回结构异常")
        return TierInfo(
            account = d.optString("account"), role = d.optString("role"),
            realTier = d.optString("realTier"), testTier = d.optString("testTier"),
            tier = d.optString("tier"), quota = d.optInt("quota"),
            exempt = d.optBoolean("exempt"), action = d.optString("action"))
    }

    data class TierInfo(
        val account: String, val role: String, val realTier: String,
        val testTier: String, val tier: String, val quota: Int,
        val exempt: Boolean, val action: String = "")
}
