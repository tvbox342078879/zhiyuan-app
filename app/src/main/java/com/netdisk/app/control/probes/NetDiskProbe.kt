package com.netdisk.app.control.probes

import android.content.Context
import com.netdisk.app.control.CredentialStore
import com.netdisk.app.control.DiagProbe
import com.netdisk.app.control.ProbeResult

/**
 * 网盘探针：只读本机 cookie 登录态（cred_store list_all，纯本地不联网、不取链不下载）。
 * 治"沙箱跑通真机没跑通"——先看真机哪些平台有登录态；取链/下载需用户交互登录态，放诊断包由作者判断。
 * 逐家出状态，不因某家失败中断。
 */
class NetDiskProbe : DiagProbe {
    override val module = "网盘"
    override suspend fun probe(ctx: Context): ProbeResult = try {
        val states = CredentialStore.states()
        val bound = states.filter { it.value }.keys
        val total = CredentialStore.PLATFORMS.size
        ProbeResult.pass(module, "已登录=${bound.size}/$total [${bound.take(6).joinToString(",")}]")
    } catch (e: Throwable) {
        ProbeResult.fail(module, "PAN-CRED-EX", e.toString().take(80))
    }
}
