package com.netdisk.app.control

import android.content.Context
import java.security.SecureRandom
import javax.crypto.SecretKeyFactory
import javax.crypto.spec.PBEKeySpec

/**
 * 账号本机会话 + 密码工具。
 * 明文密码只存在于注册/登录输入的瞬时内存，落地的是 PBKDF2 hash 与 salt（与服务端 account_store.py 逐字对齐：
 * PBKDF2-HMAC-SHA256(pwd, salt, 100000, 256bit) -> hex）。换机后本机无会话，需登录拉回。
 * 这是零成本方案的固有边界：本地 hash 只是会话凭据，不是角色权威（角色仍靠授权码/服务端）。
 */
object AccountStore {
    private const val PREF = "zhiyuan_account"
    private const val K_ACCOUNT = "account"
    private const val K_SALT = "salt"
    private const val K_HASH = "hash"
    private const val K_INVITE = "invite_code"
    private const val K_ROLE = "role"
    private const val K_TIER = "tier"

    private fun sp(ctx: Context) = ctx.getSharedPreferences(PREF, Context.MODE_PRIVATE)

    data class Session(val account: String, val role: String, val tier: String, val inviteCode: String)

    fun save(ctx: Context, account: String, salt: String, hash: String,
             inviteCode: String, role: String = "GUEST", tier: String = "BRONZE") {
        sp(ctx).edit()
            .putString(K_ACCOUNT, account).putString(K_SALT, salt).putString(K_HASH, hash)
            .putString(K_INVITE, inviteCode).putString(K_ROLE, role).putString(K_TIER, tier)
            .apply()
    }

    fun account(ctx: Context): String = sp(ctx).getString(K_ACCOUNT, "") ?: ""
    fun salt(ctx: Context): String = sp(ctx).getString(K_SALT, "") ?: ""
    fun hash(ctx: Context): String = sp(ctx).getString(K_HASH, "") ?: ""
    fun inviteCode(ctx: Context): String = sp(ctx).getString(K_INVITE, "") ?: ""
    fun isLoggedIn(ctx: Context): Boolean = account(ctx).isNotBlank()

    fun session(ctx: Context): Session? {
        val a = account(ctx)
        if (a.isBlank()) return null
        val p = sp(ctx)
        return Session(a, p.getString(K_ROLE, "GUEST") ?: "GUEST",
            p.getString(K_TIER, "BRONZE") ?: "BRONZE", p.getString(K_INVITE, "") ?: "")
    }

    fun updateProfile(ctx: Context, role: String, tier: String, inviteCode: String? = null) {
        val e = sp(ctx).edit().putString(K_ROLE, role).putString(K_TIER, tier)
        if (inviteCode != null) e.putString(K_INVITE, inviteCode)
        e.apply()
    }

    fun logout(ctx: Context) {
        sp(ctx).edit().remove(K_ACCOUNT).remove(K_SALT).remove(K_HASH)
            .remove(K_INVITE).remove(K_ROLE).remove(K_TIER).apply()
    }

    /** 生成 16 随机字节 salt -> 32 位 hex（32 hex 字符 = 16 字节，对齐服务端 len>=16） */
    fun newSalt(): String {
        val b = ByteArray(16); SecureRandom().nextBytes(b)
        return b.joinToString("") { "%02x".format(it.toInt() and 0xff) }
    }

    /** PBKDF2-HMAC-SHA256 -> 64 位 hex（256bit），与 Python pwd_hash 逐字对齐 */
    fun pwdHash(pwd: String, saltHex: String): String {
        val salt = hexDecode(saltHex)
        val spec = PBEKeySpec(pwd.toCharArray(), salt, 100000, 256)
        val out = SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256").generateSecret(spec).encoded
        return out.joinToString("") { "%02x".format(it.toInt() and 0xff) }
    }

    private fun hexDecode(s: String): ByteArray {
        val out = ByteArray(s.length / 2)
        for (i in out.indices) out[i] = s.substring(i * 2, i * 2 + 2).toInt(16).toByte()
        return out
    }
}
