package com.netdisk.app.control

import android.content.Context
import com.netdisk.app.core.LicenseInfo
import com.netdisk.app.core.LicenseStatus
import com.netdisk.app.core.Role
import java.security.KeyFactory
import java.security.PublicKey
import java.security.Signature
import java.security.spec.X509EncodedKeySpec
import java.util.Base64

/**
 * 授权码离线验签（无服务器）：
 * 旧码 = base64(设备ID|到期日|角色|签名)
 * 新码 = base64(设备ID|到期日|角色|套餐|签名)，套餐 month/quarter/year
 * app 内置公钥验签；按段数分流，4 段旧码继续生效。
 * 换设备/过期即锁；吊销=不续码。
 */
class LicenseManager(private val ctx: Context) {
    companion object {
        // 作者公钥（EC P-256 / X.509 DER Base64）——真身已烧录。
        // 私钥离线留存 /workspace/交付/author_private.pem（0600），签发工具 issue_license.py。
        // 换机迁移：备份该私钥 + 本公钥保持一致；重签码即可改角色/到期/设备。
        const val AUTHOR_PUBLIC_KEY_B64 =
            "MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAE31sERy3IYHq3j7LRA0ZQC4lZ74eO/xEBdIJwhvzT+SKbx5qvBrWAolFmETsrbaMUC7iXGzZUc1dyD0VMSgHW+w=="
        private const val PREF = "license"
        private const val K_CODE = "code"
    }

    private val publicKey: PublicKey by lazy {
        val bytes = Base64.getDecoder().decode(AUTHOR_PUBLIC_KEY_B64)
        KeyFactory.getInstance("EC").generatePublic(X509EncodedKeySpec(bytes))
    }

    /** 验指定的码（不落盘）：区分有效/过期/设备不符/无效；4 段旧码兼容。 */
    fun checkCode(deviceId: String, raw: String): LicenseInfo {
        if (raw.isBlank()) return LicenseInfo(detail = "未输入授权码")
        val parts = try {
            String(Base64.getDecoder().decode(raw.trim())).split("|")
        } catch (_: Exception) {
            return LicenseInfo(detail = "授权码格式错误")
        }
        if (parts.size != 4 && parts.size != 5) return LicenseInfo(detail = "授权码格式错误")
        val dev = parts[0]
        val expire = parts[1]
        val roleStr = parts[2]
        val plan = if (parts.size == 5) parts[3] else "custom"
        val sig = parts[parts.size - 1]
        val signed = if (parts.size == 5) "$dev|$expire|$roleStr|$plan" else "$dev|$expire|$roleStr"
        val ok = try {
            Signature.getInstance("SHA256withECDSA").run {
                initVerify(publicKey); update(signed.toByteArray())
                verify(Base64.getDecoder().decode(sig))
            }
        } catch (_: Exception) { false }
        if (!ok) return LicenseInfo(detail = "授权码签名无效")
        if (dev != deviceId) return LicenseInfo(LicenseStatus.DEVICE_MISMATCH, detail = "此码绑定设备 $dev")
        val exp = expire.toLongOrNull() ?: return LicenseInfo(detail = "授权码到期时间错误")
        val role = runCatching { Role.valueOf(roleStr) }.getOrNull()
            ?: return LicenseInfo(detail = "授权码角色无效")
        val label = labelOf(plan)
        val remain = ((exp - System.currentTimeMillis()) / 86400000).toInt()
        if (remain < 0) return LicenseInfo(
            LicenseStatus.EXPIRED, role, plan, label, exp, remain, "已过期 ${-remain} 天")
        return LicenseInfo(LicenseStatus.VALID, role, plan, label, exp, remain)
    }

    private fun labelOf(plan: String) = when (plan) {
        "month" -> "月卡"; "quarter" -> "季卡"; "year" -> "年卡"; "permanent" -> "永久卡"; "trial" -> "体验卡(24h)"; "builtin" -> "曲库解锁码"; else -> "自定义"
    }

    /** 当前已保存码的完整状态（供 UI 显示套餐/剩余天数/过期原因）。 */
    fun currentInfo(deviceId: String): LicenseInfo = checkCode(deviceId, loadCode() ?: "")

    /** 保留旧签名：仅有效码返回角色，Prefs / 主界面旧调用点零改动。 */
    fun verify(deviceId: String): Role? =
        currentInfo(deviceId).takeIf { it.status == LicenseStatus.VALID }?.role

    fun saveCode(code: String) =
        ctx.getSharedPreferences(PREF, Context.MODE_PRIVATE).edit().putString(K_CODE, code).apply()

    private fun loadCode(): String? =
        ctx.getSharedPreferences(PREF, Context.MODE_PRIVATE).getString(K_CODE, null)

    /** 是否存在任意已存授权码（含过期）——存量用户豁免门禁的判据之一。 */
    fun hasAnyCode(): Boolean = !loadCode().isNullOrBlank()
}
