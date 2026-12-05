package com.netdisk.app.control

import com.netdisk.app.bridge.PythonBridge
import com.netdisk.app.core.OpResult

/**
 * 网盘凭证仓库（Kotlin 门面）：真写 cookie 到 app 私有目录 ~/.codebuddy/，
 * 真身 pan.py 的 _load_pan_cookie 直接读同一路径。cookie 绝不上报、绝不出网。
 */
object CredentialStore {
    /** {id -> 平台显示名}；115 真身暂无实现，标 unsupported */
    val PLATFORMS = listOf(
        Triple("quark", "夸克网盘", true),
        Triple("baidu", "百度网盘", true),
        Triple("xunlei", "迅雷网盘", true),
        Triple("uc", "UC 网盘", true),
        // P0.37 新增 6 家：开放登录（账密 WebView + Cookie 兜底），可点可登录可验证。
        // CAS 扫码暂不支持（cmd_cas_begin 对这 6 家明确报 ERR）；登录面板默认落 Cookie tab。
        Triple("123", "123云盘", true),
        Triple("115", "115网盘", true),
        Triple("139", "移动云盘", true),
        Triple("guangya", "光雅", true),
        Triple("lanzou", "蓝奏云", true),
        Triple("ilanzou", "蓝奏优享", true),
        // P0.39 新增：天翼云盘（电信 189）、阿里云盘——公开实现 取证可函数级还原，
        // 取链需各自登录 token；开放登录入口（账密 WebView + Cookie 兜底），无凭证时明确提示。
        Triple("tianyi", "天翼云盘", true),
        Triple("ali", "阿里云盘", true),
    )

    suspend fun save(platform: String, cookie: String): OpResult<String> =
        map(PythonBridge.call("cred_store", "save", platform, cookie))

    suspend fun has(platform: String): Boolean =
        when (val r = PythonBridge.call("cred_store", "has", platform)) {
            is OpResult.Ok -> r.data.trim() == "yes"
            else -> false
        }

    suspend fun clear(platform: String): OpResult<String> =
        map(PythonBridge.call("cred_store", "clear", platform))

    /** 返回 [(id, 已绑定)]，用于列表状态回显 */
    suspend fun states(): Map<String, Boolean> {
        val out = mutableMapOf<String, Boolean>()
        when (val r = PythonBridge.call("cred_store", "list_all")) {
            is OpResult.Ok -> r.data.lineSequence().forEach { line ->
                val p = line.split("|")
                if (p.size == 2) out[p[0]] = p[1] == "yes"
            }
            else -> Unit
        }
        return out
    }

    private fun map(r: OpResult<String>): OpResult<String> = when (r) {
        is OpResult.Ok -> if (r.data.startsWith("ERR|")) OpResult.Err(r.data.removePrefix("ERR|"), false) else r
        else -> r
    }
}
