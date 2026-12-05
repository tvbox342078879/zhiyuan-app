package com.netdisk.app.control.probes

import android.content.Context
import com.netdisk.app.control.DiagAuth
import com.netdisk.app.control.DiagProbe
import com.netdisk.app.control.ProbeResult
import com.netdisk.app.core.Role

/** 授权码探针：只读当前授权态/角色/码校验，验证验签链路。 */
class AuthProbe(private val role: Role?) : DiagProbe {
    override val module = "授权码"
    override suspend fun probe(ctx: Context): ProbeResult = try {
        val st = DiagAuth.state(ctx, role)
        ProbeResult.pass(module, "角色=${role?.name ?: "未知"} · 授权=${st.authorized} · 作者=${st.isAuthor}")
    } catch (e: Throwable) {
        ProbeResult.fail(module, "AUTH-CODE-EX", e.toString().take(80))
    }
}
