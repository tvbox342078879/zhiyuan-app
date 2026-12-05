package com.netdisk.app.control

import android.content.Context
import android.util.Base64
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.runBlocking
import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.net.HttpURLConnection
import java.net.URL

/**
 * 资源/群聊历史的 GitHub 私有仓账本（替代被隔离的 CloudBase PG）。
 *
 * 数据模型：一个设备一个文件 board/<deviceHash>.json，append-only 数组。
 * - 每个设备只写自己的文件 → 多用户天然不打架；同设备多端并发用 contents API 的 sha 乐观锁 + 一次重试。
 * - 读：列 board/ 目录 → 逐文件 GET → base64 解码 → 合并 → 按 ts DESC。
 * - token 复用 LedgerBackup（用户手贴、MODE_PRIVATE，绝不硬编码/打印）。
 *
 * fail-closed：无 token / 网络失败一律抛异常，调用方不得折叠成"空历史当真"。
 */
object GitLedger {
    private const val OWNER = "tvbox342078879"
    private const val REPO = "zhiyuan-netdisk-archive"
    private const val BRANCH = "main"
    private const val API = "https://api.github.com"
    private const val BOARD = "board"

    class NoToken : RuntimeException("未配置 GitHub token（请在「数据恢复」页填写后重试）")
    class Duplicate(message: String) : RuntimeException(message)
    class Failed(message: String) : RuntimeException(message)

    private class Resp(val code: Int, val body: String)

    private fun req(method: String, path: String, token: String, body: String? = null): Resp {
        var conn: HttpURLConnection? = null
        try {
            conn = URL(API + path).openConnection() as HttpURLConnection
            val c = conn!!
            c.requestMethod = method
            c.connectTimeout = 15000
            c.readTimeout = 25000
            c.setRequestProperty("Accept", "application/vnd.github+json")
            c.setRequestProperty("X-GitHub-Api-Version", "2022-11-28")
            c.setRequestProperty("User-Agent", "zhiyuan-ledger/2")
            c.setRequestProperty("Authorization", "Bearer $token")
            if (body != null) {
                c.doOutput = true
                c.setRequestProperty("Content-Type", "application/json")
                c.outputStream.use { it.write(body.toByteArray(Charsets.UTF_8)) }
            }
            val code = c.responseCode
            val stream = if (code in 200..299) c.inputStream else c.errorStream
            val text = try {
                BufferedReader(InputStreamReader(stream ?: c.inputStream, "UTF-8")).use { it.readText() }
            } catch (_: Exception) { "" }
            return Resp(code, text)
        } catch (e: java.io.IOException) {
            // fail-closed：网络失败抛 Failed 交调用方，禁止折叠成"空历史当真"。
            throw Failed("网络失败(${e.javaClass.simpleName})，请检查网络后重试")
        } finally {
            conn?.disconnect()
        }
    }

    private fun token(ctx: Context): String {
        val t = LedgerBackup.getToken(ctx)
        if (t.isBlank()) throw NoToken()
        return t
    }

    private fun fileApi(hash: String) = "/repos/$OWNER/$REPO/contents/$BOARD/$hash.json?ref=$BRANCH"

    private fun parse(p: JSONObject) = LedgerStore.Post(
        id = p.optString("id"),
        kind = runCatching { LedgerStore.Kind.valueOf(p.optString("kind")) }
            .getOrDefault(LedgerStore.Kind.OPEN_PAN),
        text = p.optString("text"),
        link = p.optString("link"),
        status = runCatching { LedgerStore.Status.valueOf(p.optString("status")) }
            .getOrDefault(LedgerStore.Status.SUBMITTED),
        deviceHash = p.optString("deviceHash"),
        ts = p.optLong("ts"),
        fingerprint = p.optString("fingerprint"),
    )

    private fun serialize(p: LedgerStore.Post) = JSONObject().apply {
        put("id", p.id); put("kind", p.kind.name); put("text", p.text)
        put("link", p.link); put("status", p.status.name); put("deviceHash", p.deviceHash)
        put("ts", p.ts); put("fingerprint", p.fingerprint)
    }

    /** 列 board/ 逐文件读 → 合并（IO 线程内调用，不自带 runBlocking）。 */
    private fun readAll(token: String): List<LedgerStore.Post> {
        val dir = req("GET", "/repos/$OWNER/$REPO/contents/$BOARD?ref=$BRANCH", token)
        if (dir.code == 404) return emptyList()   // board/ 尚未建立 = 真空态
        if (dir.code != 200) throw Failed("读取历史失败(HTTP ${dir.code})")
        val files = JSONArray(dir.body)
        val out = mutableListOf<LedgerStore.Post>()
        for (i in 0 until files.length()) {
            val o = files.optJSONObject(i) ?: continue
            if (o.optString("type") != "file" || !o.optString("name").endsWith(".json")) continue
            val f = req("GET", "/repos/$OWNER/$REPO/contents/$BOARD/${o.optString("name")}?ref=$BRANCH", token)
            if (f.code != 200) continue   // 单文件失败跳过，不让整表崩
            val b64 = JSONObject(f.body).optString("content", "").replace("\n", "")
            val arr = JSONArray(String(Base64.decode(b64, Base64.DEFAULT), Charsets.UTF_8))
            for (j in 0 until arr.length()) arr.optJSONObject(j)?.let { out += parse(it) }
        }
        return out.sortedByDescending { it.ts }
    }

    /** 全量历史；无 token / 网络失败抛异常，由调用方决定 fail-closed。 */
    fun loadPosts(ctx: Context): List<LedgerStore.Post> = runBlocking(Dispatchers.IO) {
        readAll(token(ctx))
    }

    /** 提交：写自己的 <deviceHash>.json；sha 乐观锁 + 冲突重试一次。去重遇重复抛 Duplicate。 */
    fun submit(ctx: Context, post: LedgerStore.Post, exempt: Boolean): Boolean = runBlocking(Dispatchers.IO) {
        val tk = token(ctx)
        // 全局指纹去重（与云函数 submit 同语义；作者豁免）
        if (!exempt && post.fingerprint.isNotBlank()) {
            val owner = readAll(tk).firstOrNull { it.fingerprint == post.fingerprint }?.deviceHash
            if (owner == post.deviceHash) throw Duplicate("你已发过同一资源，不能重复发")
            if (owner != null) throw Duplicate("该资源已有人发布，不能重复发")
        }
        repeat(2) { attempt ->
            val cur = req("GET", fileApi(post.deviceHash), tk)
            val mine = mutableListOf<LedgerStore.Post>()
            var sha: String? = null
            if (cur.code == 200) {
                val root = JSONObject(cur.body)
                sha = root.optString("sha").takeIf { it.isNotBlank() }
                val b64 = root.optString("content", "").replace("\n", "")
                val arr = JSONArray(String(Base64.decode(b64, Base64.DEFAULT), Charsets.UTF_8))
                for (i in 0 until arr.length()) arr.optJSONObject(i)?.let { mine += parse(it) }
            } else if (cur.code != 404) {
                throw Failed("检查历史失败(HTTP ${cur.code})")
            }
            val idx = mine.indexOfFirst { it.id == post.id }
            if (idx >= 0) mine[idx] = post else mine.add(post)
            val arr = JSONArray()
            mine.forEach { arr.put(serialize(it)) }
            val body = JSONObject().apply {
                put("message", "post ${post.id} ${System.currentTimeMillis()}")
                put("content", Base64.encodeToString(arr.toString().toByteArray(Charsets.UTF_8), Base64.NO_WRAP))
                put("branch", BRANCH)
                if (sha != null) put("sha", sha)
            }.toString()
            val put = req("PUT", "/repos/$OWNER/$REPO/contents/$BOARD/${post.deviceHash}.json", tk, body)
            if (put.code in 200..299) return@runBlocking true
            if (put.code == 409 && attempt == 0) return@repeat   // sha 过期，重来
            throw Failed("保存失败(HTTP ${put.code})")
        }
        false
    }

    /** 修改某条 post（标失效/删除）：定位到它所在设备文件，IO 内改回。
     *  allowed(target发布者) 决定是否允许操作；作者/发布者本人/持码者由调用方传入判定。 */
    private fun mutate(ctx: Context, id: String, actor: String,
                       allowed: (String) -> Boolean,
                       transform: (LedgerStore.Post) -> LedgerStore.Post?): Boolean = runBlocking(Dispatchers.IO) {
        val tk = token(ctx)
        val target = readAll(tk).firstOrNull { it.id == id } ?: return@runBlocking false
        if (!allowed(target.deviceHash)) return@runBlocking false
        repeat(2) { attempt ->
            val cur = req("GET", fileApi(target.deviceHash), tk)
            if (cur.code != 200) throw Failed("读取历史失败(HTTP ${cur.code})")
            val root = JSONObject(cur.body)
            val sha = root.optString("sha").takeIf { it.isNotBlank() }
            val b64 = root.optString("content", "").replace("\n", "")
            val arr = JSONArray(String(Base64.decode(b64, Base64.DEFAULT), Charsets.UTF_8))
            val out = JSONArray()
            for (i in 0 until arr.length()) {
                val p = arr.optJSONObject(i) ?: continue
                if (p.optString("id") != id) { out.put(p); continue }
                val changed = transform(parse(p)) ?: continue   // null = 删除该条
                out.put(serialize(changed))
            }
            val body = JSONObject().apply {
                put("message", "mutate $id by $actor ${System.currentTimeMillis()}")
                put("content", Base64.encodeToString(out.toString().toByteArray(Charsets.UTF_8), Base64.NO_WRAP))
                put("branch", BRANCH)
                if (sha != null) put("sha", sha)
            }.toString()
            val put = req("PUT", "/repos/$OWNER/$REPO/contents/$BOARD/${target.deviceHash}.json", tk, body)
            if (put.code in 200..299) return@runBlocking true
            if (put.code == 409 && attempt == 0) return@repeat
            throw Failed("更新失败(HTTP ${put.code})")
        }
        false
    }

    /** 标失效：作者可标任意；否则仅发布者本人。 */
    fun markInvalid(ctx: Context, id: String, deviceHash: String, author: Boolean): Boolean =
        mutate(ctx, id, deviceHash, { owner -> author || owner == deviceHash }) {
            it.copy(status = LedgerStore.Status.INVALID)
        }

    /** 删除：发布者本人或持有效授权码者（authorized 由 UI 侧 RoleGate 判定后传入）。 */
    fun delete(ctx: Context, id: String, deviceHash: String, authorized: Boolean): Boolean =
        mutate(ctx, id, deviceHash, { owner -> authorized || owner == deviceHash }) { null }

    // ── 群聊历史（kind=CHAT 不在 Post.Kind 枚举，独立目录 board/chat/）──────
    data class ChatMsg(val from: String, val text: String, val ts: Long)

    private fun chatApi(from: String) = "/repos/$OWNER/$REPO/contents/$BOARD/chat/$from.json?ref=$BRANCH"

    /** 追加一条群聊消息到自己 userID 的文件；sha 乐观锁 + 冲突重试。 */
    fun appendChat(ctx: Context, text: String, fromId: String): Boolean = runBlocking(Dispatchers.IO) {
        val tk = token(ctx)
        repeat(2) { attempt ->
            val cur = req("GET", chatApi(fromId), tk)
            val arr = JSONArray()
            var sha: String? = null
            if (cur.code == 200) {
                val root = JSONObject(cur.body)
                sha = root.optString("sha").takeIf { it.isNotBlank() }
                val b64 = root.optString("content", "").replace("\n", "")
                val old = JSONArray(String(Base64.decode(b64, Base64.DEFAULT), Charsets.UTF_8))
                for (i in 0 until old.length()) old.optJSONObject(i)?.let { arr.put(it) }
            } else if (cur.code != 404) {
                throw Failed("读取群聊历史失败(HTTP ${cur.code})")
            }
            arr.put(JSONObject().apply {
                put("from", fromId); put("text", text); put("ts", System.currentTimeMillis())
            })
            val body = JSONObject().apply {
                put("message", "chat $fromId ${System.currentTimeMillis()}")
                put("content", Base64.encodeToString(arr.toString().toByteArray(Charsets.UTF_8), Base64.NO_WRAP))
                put("branch", BRANCH)
                if (sha != null) put("sha", sha)
            }.toString()
            val put = req("PUT", "/repos/$OWNER/$REPO/contents/$BOARD/chat/$fromId.json", tk, body)
            if (put.code in 200..299) return@runBlocking true
            if (put.code == 409 && attempt == 0) return@repeat
            throw Failed("保存群聊失败(HTTP ${put.code})")
        }
        false
    }

    /** 拉全部群聊历史：列 board/chat/ 逐文件读 → 合并 → ts 正序取最近 limit 条。 */
    fun loadChat(ctx: Context, limit: Int): List<ChatMsg> = runBlocking(Dispatchers.IO) {
        val tk = token(ctx)
        val dir = req("GET", "/repos/$OWNER/$REPO/contents/$BOARD/chat?ref=$BRANCH", tk)
        if (dir.code == 404) return@runBlocking emptyList()
        if (dir.code != 200) throw Failed("读取群聊历史失败(HTTP ${dir.code})")
        val files = JSONArray(dir.body)
        val out = mutableListOf<ChatMsg>()
        for (i in 0 until files.length()) {
            val o = files.optJSONObject(i) ?: continue
            if (o.optString("type") != "file" || !o.optString("name").endsWith(".json")) continue
            val f = req("GET", "/repos/$OWNER/$REPO/contents/$BOARD/chat/${o.optString("name")}?ref=$BRANCH", tk)
            if (f.code != 200) continue
            val b64 = JSONObject(f.body).optString("content", "").replace("\n", "")
            val arr = JSONArray(String(Base64.decode(b64, Base64.DEFAULT), Charsets.UTF_8))
            for (j in 0 until arr.length()) {
                val m = arr.optJSONObject(j) ?: continue
                out += ChatMsg(m.optString("from"), m.optString("text"), m.optLong("ts"))
            }
        }
        out.sortedBy { it.ts }.takeLast(limit)
    }
}
