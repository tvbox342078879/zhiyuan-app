package com.netdisk.app.im

import android.content.Context
import android.util.Log
import java.util.Collections
import com.tencent.imsdk.v2.V2TIMCallback
import com.tencent.imsdk.v2.V2TIMGroupMemberInfo
import com.tencent.imsdk.v2.V2TIMManager
import com.tencent.imsdk.v2.V2TIMMessage
import com.tencent.imsdk.v2.V2TIMMessageListGetOption
import com.tencent.imsdk.v2.V2TIMSDKConfig
import com.tencent.imsdk.v2.V2TIMSimpleMsgListener
import com.tencent.imsdk.v2.V2TIMValueCallback
import com.netdisk.app.control.GitLedger
import com.netdisk.app.control.ChatClient

/**
 * IM 直播群底座：用户分享广场的实时+身份+禁言层。
 * - 登录：userID 本地生成（设备哈希，纯字母数字），userSig 走云函数（密钥不进 APK）
 * - 群：直播群 AVChatRoom（人数不限、免费），只做实时广播+身份+禁言，不存历史
 * - 历史：v0.7.68 走账号云函数 action=chat（服务端 GH_PAT 读写私有仓 board/chat/，用户零 token）；
 *   降级用本机 token 的 GitLedger。IM 只补实时。
 * - 禁言：中台调云函数 admin 接口（管理员身份在云端，不进 APK）
 */
object ImHub {
    private const val TAG = "ImHub"
    const val GROUP_ID = "share_square_896106"

    data class Msg(val from: String, val text: String, val ts: Long, val self: Boolean)

    // v0.7.67 P1：广场消息应用级真源（单例，进程存活即驻留）。
    // 原 msgs 是 ImLivePanel Composable 内 remember，切 tab 销毁即丢——「刚发的切页就不见」根因。
    private val messageStore = Collections.synchronizedList(mutableListOf<Msg>())
    private const val MAX_MESSAGES = 50
    fun rememberMsg(m: Msg): Boolean = synchronized(messageStore) {
        if (messageStore.any { it.from == m.from && it.text == m.text && kotlin.math.abs(it.ts - m.ts) < 60_000L }) return false
        messageStore.add(m)
        while (messageStore.size > MAX_MESSAGES) messageStore.removeAt(0); true
    }
    fun snapshotMessages(): List<Msg> = synchronized(messageStore) { messageStore.toList() }

    /** 三态结果（B-02）：OK 有数据 / Fail 无法判定带原因，绝不吞成空。 */
    sealed class HistoryResult {
        data class Ok(val msgs: List<Msg>) : HistoryResult()
        data class Fail(val reason: String) : HistoryResult()
    }

    private var initialized = false
    private var loginUser: String = ""
    @Volatile private var loggedIn = false
    private lateinit var appCtx: Context

    /** SDK 初始化，Application.onCreate 调一次 */
    fun init(ctx: Context) {
        if (initialized) return
        appCtx = ctx.applicationContext
        val config = V2TIMSDKConfig().apply { setLogLevel(V2TIMSDKConfig.V2TIM_LOG_NONE) }
        V2TIMManager.getInstance().initSDK(ctx.applicationContext, UserSigClient.SDK_APP_ID, config)
        initialized = true
    }

    /** userID：设备 ANDROID_ID 的 SHA-256 前 24 位（纯小写十六进制，符合 isalnum） */
    fun makeUserID(deviceId: String): String {
        val raw = java.security.MessageDigest.getInstance("SHA-256")
            .digest(deviceId.toByteArray()).joinToString("") { "%02x".format(it) }
        return "u" + raw.take(23) // 1+23=24 位，字母数字
    }

    /**
     * 登录：IO 线程调用。先取签名，再 login。
     * 回调在主线程，切 UI 需自行 post。
     */
    fun login(deviceId: String, cb: (ok: Boolean, msg: String) -> Unit) {
        val uid = makeUserID(deviceId)
        when (V2TIMManager.getInstance().loginStatus) {
            V2TIMManager.V2TIM_STATUS_LOGINED -> { loggedIn = true; loginUser = V2TIMManager.getInstance().loginUser; cb(true, "已登录"); return }
            V2TIMManager.V2TIM_STATUS_LOGINING -> { cb(false, "登录中，请稍候"); return }
        }
        val sig = UserSigClient.fetch(uid)
        if (sig is UserSigClient.Result.Err) { cb(false, sig.msg); return }
        val s = (sig as UserSigClient.Result.Ok).sig
        V2TIMManager.getInstance().login(s.userID, s.userSig, object : V2TIMCallback {
            override fun onSuccess() { loggedIn = true; loginUser = uid; Log.i(TAG, "login ok $uid"); cb(true, "已登录") }
            override fun onError(code: Int, desc: String) {
                loggedIn = false
                val hint = if (code == 6206 || code == 70001) "签名过期，请重进页面重试" else desc
                Log.w(TAG, "login fail $code $desc"); cb(false, "登录失败($code): $hint")
            }
        })
    }

    fun isLoggedIn(): Boolean = loggedIn && V2TIMManager.getInstance().loginStatus == V2TIMManager.V2TIM_STATUS_LOGINED
    fun currentUserID(): String = if (isLoggedIn()) V2TIMManager.getInstance().loginUser ?: loginUser else ""

    /** 加入直播群（自由加入，无需审批）。joinOK 记录真实入群结果，供「已连接」诚实判定。 */
    @Volatile private var joinOK = false
    fun joinedGroup(): Boolean = joinOK && isLoggedIn()
    fun joinGroup(cb: (Boolean, String) -> Unit) {
        if (!isLoggedIn()) { cb(false, "未登录"); return }
        V2TIMManager.getInstance().joinGroup(GROUP_ID, "资源分享广场", object : V2TIMCallback {
            override fun onSuccess() { joinOK = true; cb(true, "已进入广场") }
            override fun onError(code: Int, desc: String) {
                joinOK = code == 10013
                if (joinOK) cb(true, "已在广场") else cb(false, "进群失败($code): $desc")
            }
        })
    }

    /** 发一条文本消息到直播群 */
    fun sendText(text: String, cb: (Boolean, String) -> Unit) {
        if (!isLoggedIn()) { cb(false, "未登录"); return }
        V2TIMManager.getInstance().sendGroupTextMessage(text, GROUP_ID, 0, object : V2TIMValueCallback<V2TIMMessage> {
                override fun onSuccess(msg: V2TIMMessage?) { cb(true, "已发送") }
                override fun onError(code: Int, desc: String) { cb(false, "发送失败($code): $desc") }
            })
    }

    /** 监听群消息：onMsg 在主线程回调 */
    fun listen(onMsg: (Msg) -> Unit): V2TIMSimpleMsgListener {
        val l = object : V2TIMSimpleMsgListener() {
            override fun onRecvGroupTextMessage(msgID: String?, groupID: String?, sender: V2TIMGroupMemberInfo?, text: String?) {
                if (groupID != GROUP_ID || text.isNullOrBlank()) return
                val sid = sender?.userID ?: ""
                onMsg(Msg(sid, text, System.currentTimeMillis(), sid == currentUserID()))
            }
        }
        V2TIMManager.getInstance().addSimpleMsgListener(l)
        return l
    }

    fun unlisten(l: V2TIMSimpleMsgListener) = V2TIMManager.getInstance().removeSimpleMsgListener(l)

    /** 拉群历史——直播群不存历史，仅返回本地缓存；分享历史以 ShareBoard 账本为准 */
    fun fetchCached(onList: (List<Msg>) -> Unit) {
        if (!isLoggedIn()) { onList(emptyList()); return }
        val opt = V2TIMMessageListGetOption().apply {
            setGetType(V2TIMMessageListGetOption.V2TIM_GET_LOCAL_OLDER_MSG)
            setGroupID(GROUP_ID)
            setCount(50)
        }
        V2TIMManager.getMessageManager().getHistoryMessageList(opt, object : V2TIMValueCallback<List<V2TIMMessage>> {
            override fun onSuccess(list: List<V2TIMMessage>?) {
                val out = (list ?: emptyList()).mapNotNull { m ->
                    val txt = m.textElem?.text ?: return@mapNotNull null
                    Msg(m.sender ?: "", txt, m.timestamp * 1000L, m.isSelf)
                }
                onList(out)
            }
            override fun onError(code: Int, desc: String) { onList(emptyList()) }
        })
    }

    /**
     * v0.7.68 广场历史改走云函数（零 token）：服务端持 GH_PAT 读写同一个私有仓 board/chat/，
     * 用户不再需要本机 GitHub token——根治「没配 token 就看不到历史」。IM 实时层不动。
     * 保留 GitLedger 作降级兜底：云函数不可用时，配过 token 的设备仍能读写。
     */
    /** 持久化三态：Saved / Unsaved 带原因，不假绿。 */
    sealed class PersistResult {
        object Saved : PersistResult()
        data class Unsaved(val reason: String) : PersistResult()
    }
    fun persistChatResult(text: String, fromId: String): PersistResult {
        // 主路：云函数零 token
        try {
            ChatClient.append(appCtx, fromId, text, System.currentTimeMillis())
            return PersistResult.Saved
        } catch (e: ChatClient.ChatException) {
            if (e.code != 401) Log.w(TAG, "云端保存失败 ${e.code}: ${e.message}")
            // 401=未登录，不降级（降级也要 token）；其余网络/业务错误尝试本地 token 兜底
        } catch (e: Exception) {
            Log.w(TAG, "云端保存异常 ${e.javaClass.simpleName}")
        }
        // 降级：本机 token（若配过）
        return try {
            if (GitLedger.appendChat(appCtx, text, fromId)) PersistResult.Saved
            else PersistResult.Unsaved("云端与账本均未保存，消息仅本机可见")
        } catch (e: Exception) {
            PersistResult.Unsaved("保存失败（${e.javaClass.simpleName}），消息仅本机可见")
        }
    }
    fun persistChat(text: String, fromId: String): Boolean = persistChatResult(text, fromId) is PersistResult.Saved

    /** 历史三态：主路云函数零 token；失败降级本机 token；都不行返回 Fail 带原因。 */
    fun loadChatHistoryResult(limit: Int = 100): HistoryResult {
        val triples = try {
            ChatClient.list(limit).map { Triple(it.from, it.text, it.ts) }
        } catch (e: Exception) {
            Log.w(TAG, "云端历史失败 ${e.javaClass.simpleName}，尝试账本降级")
            try {
                GitLedger.loadChat(appCtx, limit).map { Triple(it.from, it.text, it.ts) }
            } catch (e2: Exception) {
                return HistoryResult.Fail("历史读取失败（云端:${e.javaClass.simpleName}/账本:${e2.javaClass.simpleName}）")
            }
        }
        val me = currentUserID()
        return HistoryResult.Ok(triples.map { Msg(it.first, it.second, it.third, it.first == me) })
    }
    /** 旧签名保留（搜索页 runCatching 依赖）：失败仍空，但内部已走三态。 */
    fun loadChatHistory(limit: Int = 100): List<Msg> = when (val r = loadChatHistoryResult(limit)) {
        is HistoryResult.Ok -> r.msgs
        is HistoryResult.Fail -> emptyList()
    }
}
