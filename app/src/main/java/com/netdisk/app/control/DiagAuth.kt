package com.netdisk.app.control

import android.content.Context
import com.netdisk.app.core.Role

/**
 * 全功能通用诊断 · 授权码本地计次（P0.71）。
 * - 码格式 ZD-<次数>-<校验>，如 ZD-3-K7M2；不绑设备、通用码。
 * - 本机存「已兑换清单 + 每码剩余额度」：同码同设备只算一次，重复输不重置/不叠加/用完不复活。
 * - 作者 role==AUTHOR 直达已授权、不计次、无限用；发码不限次。
 * - 全程本地 SharedPreferences，不联网。卸载即清空（本地方案代价：管不到全球总量，已确认接受）。
 */
object DiagAuth {
    private const val PREF = "netdisk_diag_auth"
    private const val K_REDEEMED = "redeemed"     // "码|初始额度" 多行
    private const val K_REMAIN = "remain"         // "码|剩余" 多行

    data class AuthState(val authorized: Boolean, val remain: Int, val isAuthor: Boolean, val code: String?)

    private fun sp(ctx: Context) = ctx.getSharedPreferences(PREF, Context.MODE_PRIVATE)

    private fun loadMap(ctx: Context, key: String): LinkedHashMap<String, Int> {
        val out = LinkedHashMap<String, Int>()
        sp(ctx).getString(key, "").orEmpty().lineSequence().filter { it.isNotBlank() }.forEach { line ->
            val p = line.split('|')
            if (p.size == 2) out[p[0]] = p[1].toIntOrNull() ?: 0
        }
        return out
    }

    private fun saveMap(ctx: Context, key: String, m: Map<String, Int>) {
        sp(ctx).edit().putString(key, m.entries.joinToString("\n") { "${it.key}|${it.value}" }).apply()
    }

    /** 校验码格式 + 校验位，返回面值次数；非法返回 null。 */
    fun parseTimes(raw: String): Int? {
        val p = raw.trim().uppercase().split('-')
        if (p.size != 3 || p[0] != "ZD") return null
        val times = p[1].toIntOrNull() ?: return null
        if (times <= 0 || times > 99) return null
        val expect = checksum(times)
        if (p[2] != expect) return null
        return times
    }

    /** 作者发码：填次数 → 出码 + 校验位。 */
    fun makeCode(times: Int): String = "ZD-${times.coerceIn(1, 99)}-${checksum(times.coerceIn(1, 99))}"

    private fun checksum(times: Int): String {
        // 简单可复现校验：固定盐 + 次数 → base36 取 4 位，防手输错，不做安全签名（码本就是通用配额）
        val seed = (times.toLong() * 1103515245L + 12345L) and 0x7FFFFFFF
        val chars = "0123456789ABCDEFGHJKLMNPQRSTUVWXYZ" // 去掉易混 I/O
        val sb = StringBuilder()
        var v = seed
        repeat(4) { sb.append(chars[(v % chars.length).toInt()]); v /= chars.length }
        return sb.toString()
    }

    /** 当前授权态。作者直达；否则看已兑换清单里剩余额度最大的那个码。 */
    fun state(ctx: Context, role: Role?): AuthState {
        if (role == Role.AUTHOR) return AuthState(true, Int.MAX_VALUE, true, null)
        val remain = loadMap(ctx, K_REMAIN)
        val best = remain.filter { it.value > 0 }.maxByOrNull { it.value }
        return AuthState(best != null, best?.value ?: 0, false, best?.key)
    }

    /**
     * 兑换码：同码同设备只算一次。
     * - 已兑换过 → 不重置、不叠加，直接返回当前余量（含 0，用完不复活）。
     * - 新码 → 按面值初始化额度。
     */
    fun redeem(ctx: Context, raw: String): AuthState {
        val times = parseTimes(raw) ?: return state(ctx, null)
        val code = raw.trim().uppercase()
        val redeemed = loadMap(ctx, K_REDEEMED)
        val remain = loadMap(ctx, K_REMAIN)
        if (!redeemed.containsKey(code)) {
            redeemed[code] = times
            remain[code] = times
            saveMap(ctx, K_REDEEMED, redeemed)
            saveMap(ctx, K_REMAIN, remain)
        }
        return state(ctx, null)
    }

    /** 生成一次诊断包扣 1 次；作者/未授权不扣。返回扣后是否仍有额度。 */
    fun consume(ctx: Context, role: Role?): Boolean {
        if (role == Role.AUTHOR) return true
        val remain = loadMap(ctx, K_REMAIN)
        val code = remain.filter { it.value > 0 }.maxByOrNull { it.value }?.key ?: return false
        remain[code] = (remain[code] ?: 0) - 1
        saveMap(ctx, K_REMAIN, remain)
        return (remain[code] ?: 0) > 0
    }
}
