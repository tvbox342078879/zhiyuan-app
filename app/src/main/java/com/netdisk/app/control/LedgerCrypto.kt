package com.netdisk.app.control

import android.util.Base64
import java.security.SecureRandom
import javax.crypto.Cipher
import javax.crypto.SecretKeyFactory
import javax.crypto.spec.GCMParameterSpec
import javax.crypto.spec.PBEKeySpec
import javax.crypto.spec.SecretKeySpec

/**
 * 台账端到端加密（阶段2 找回通道）：用户恢复口令经 PBKDF2 派生密钥，AES/GCM 加密。
 * - 布局：base64( salt[16] + iv[12] + ciphertext+tag )，随机 salt/iv，同一口令每次密文不同。
 * - 私有仓里只有密文；口令忘了解不开（如实告知，不留后门）。
 * - javax.crypto 原生，无第三方依赖；minSdk 24 支持 PBKDF2WithHmacSHA256 / AES/GCM。
 */
object LedgerCrypto {
    private const val ITER = 120_000
    private const val KEY_BITS = 256
    private const val SALT_LEN = 16
    private const val IV_LEN = 12
    private const val TAG_BITS = 128

    private fun derive(pass: CharArray, salt: ByteArray): SecretKeySpec {
        val factory = SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256")
        val spec = PBEKeySpec(pass, salt, ITER, KEY_BITS)
        val key = SecretKeySpec(factory.generateSecret(spec).encoded, "AES")
        spec.clearPassword()
        return key
    }

    fun encrypt(plain: String, pass: String): String {
        val salt = ByteArray(SALT_LEN).also { SecureRandom().nextBytes(it) }
        val iv = ByteArray(IV_LEN).also { SecureRandom().nextBytes(it) }
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, derive(pass.toCharArray(), salt), GCMParameterSpec(TAG_BITS, iv))
        val ct = cipher.doFinal(plain.toByteArray(Charsets.UTF_8))
        val all = ByteArray(salt.size + iv.size + ct.size)
        System.arraycopy(salt, 0, all, 0, salt.size)
        System.arraycopy(iv, 0, all, salt.size, iv.size)
        System.arraycopy(ct, 0, all, salt.size + iv.size, ct.size)
        return Base64.encodeToString(all, Base64.NO_WRAP)
    }

    /** 解密失败（口令错/密文损坏）抛异常，调用方转成提示，不吞成空数据。 */
    fun decrypt(pack: String, pass: String): String {
        val all = Base64.decode(pack.trim(), Base64.DEFAULT)
        require(all.size > SALT_LEN + IV_LEN) { "密文损坏（长度不足）" }
        val salt = all.copyOfRange(0, SALT_LEN)
        val iv = all.copyOfRange(SALT_LEN, SALT_LEN + IV_LEN)
        val ct = all.copyOfRange(SALT_LEN + IV_LEN, all.size)
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE, derive(pass.toCharArray(), salt), GCMParameterSpec(TAG_BITS, iv))
        return String(cipher.doFinal(ct), Charsets.UTF_8)
    }

    fun acceptable(pass: String): Boolean = pass.length >= 6

    /** 密钥校验串：用固定 salt 派生后加密固定串，存本地判断恢复口令是否变更（不存口令原文）。 */
    fun verifier(pass: String): String = encrypt("ZHIYUAN-LEDGER-V1", pass)
    fun verifyVerifier(verifier: String, pass: String): Boolean = try {
        decrypt(verifier, pass) == "ZHIYUAN-LEDGER-V1"
    } catch (_: Throwable) { false }
}
