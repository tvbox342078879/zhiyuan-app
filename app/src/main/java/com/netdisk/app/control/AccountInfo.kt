package com.netdisk.app.control

import com.netdisk.app.bridge.PythonBridge
import com.netdisk.app.core.OpResult

/**
 * 网盘账号信息门面：调 pan_shim.cmd_account_info 读当前绑定账号的昵称/会员/到期/空间。
 * 字段由 Python 侧尽力解析，拿不到标"未知"——绝不伪造数字（B-02 三态诚实）。
 */
data class AccountInfo(
    val user: String,
    val vip: String,
    val expire: String,
    val space: String,
    val registerUrl: String,
)

object AccountInfoRepo {
    suspend fun load(platform: String): OpResult<AccountInfo> =
        when (val r = PythonBridge.call("pan_shim", "cmd_account_info", platform)) {
            is OpResult.Ok -> {
                val lines = r.data.lineSequence().map { it.trim() }.toList()
                if (lines.size < 4 || r.data.startsWith("ERR|")) {
                    OpResult.Err(r.data.removePrefix("ERR|").ifBlank { "账号信息格式异常" }, false)
                } else {
                    OpResult.Ok(AccountInfo(
                        user = lines.getOrNull(0) ?: "未知",
                        vip = lines.getOrNull(1) ?: "未知",
                        expire = lines.getOrNull(2) ?: "未知",
                        space = lines.getOrNull(3) ?: "未知",
                        registerUrl = lines.getOrNull(4) ?: "",
                    ))
                }
            }
            is OpResult.Err -> r
            is OpResult.Unknown -> r
        }
}
