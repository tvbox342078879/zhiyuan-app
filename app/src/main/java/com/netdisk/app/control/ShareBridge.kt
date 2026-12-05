package com.netdisk.app.control

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.setValue

/**
 * 统一分享通道（P0.74）：任何来源产出的「分享链接 / 分享原文」都从 [offer] 递进来，
 * 由首页「资源」网盘表单统一消费（切到资源 tab + 网盘类型 + 粘贴整理 + 只读净化）。
 *
 * 三个入口共用这一条通道：
 *   1. 云盘真身创建分享成功（Registry.share → OpResult.Ok）
 *   2. 系统分享面板 ACTION_SEND / 网页端复制后分享到本 App
 *   3. 未接真身的网盘（baidu/xunlei）提示走网页端后，粘贴回来的链接
 *
 * 新网盘接入零改本类与 UI：只要它的 share() 返回链接并 [offer]，自动复用整条链路。
 * 携带原文而非只带链接，是为了复用 share_parser.clean 的资源名/提取码识别。
 */
object ShareBridge {
    /** name：被分享文件/资源的名称（源头最准），消费端优先用它填资源名称框；
     *  为空时回退到 share_parser 从原文抽取（兼容系统分享/网页端复制） */
    data class Pending(val raw: String, val name: String, val source: String)

    /** 递增序号：Compose 侧 LaunchedEffect 以它为 key，保证每条分享只消费一次 */
    var seq by mutableIntStateOf(0)
        private set

    @Volatile
    private var pending: Pending? = null

    /** 递送一条待发布内容；name 缺省兼容旧调用（系统分享子标题/网页端复制可为空） */
    fun offer(raw: String, source: String = "分享", name: String = "") {
        val text = raw.trim()
        if (text.isBlank()) return
        pending = Pending(text, name.trim(), source)
        seq++
    }

    /** 取走并清空当前待发布内容（一次性消费，避免重复粘贴） */
    fun take(): Pending? {
        val p = pending
        pending = null
        return p
    }
}
