package com.netdisk.app.control.probes

import android.content.Context
import com.netdisk.app.control.DiagProbe
import com.netdisk.app.control.ProbeResult
import com.netdisk.app.control.lx.LxPluginRepo
import com.netdisk.app.core.OpResult

/**
 * Step 3 探针：验证 LX 引擎能真实加载脚本 → 跑 init 能力表 → 回收。
 * 用内置最小脚本（不依赖外网），真机可复现；取链需真实音源脚本，属 Step 4 调度层验证。
 * 三态（B-02）：PASS=init 能力表非空且含 kg；FAIL=明确异常；Unknown=无法判定。
 */
class LxPluginProbe : DiagProbe {
    override val module = "LX插件"

    override suspend fun probe(ctx: Context): ProbeResult {
        // 最小合法 LX 手机脚本：头元数据 + lx.send(inited) 声明酷狗取链能力。
        // 手机版 lx 对象没有 lx.init（preload 452-535 行实证），init 走 lx.send(EVENT_NAMES.inited)。
        val script = """
            /*
             * @name __probe_min
             * @version 1.0.0
             */
            lx.send(lx.EVENT_NAMES.inited, { sources: { kg: { type:'music', actions:['musicUrl'], qualitys:['128k','320k'] } } })
        """.trimIndent()
        return try {
            when (val opened = LxPluginRepo.open(ctx, "__probe", script)) {
                is OpResult.Ok -> {
                    val h = opened.data
                    val ok = h.capabilities.containsKey("kg") && h.capabilities["kg"]!!.actions.contains("musicUrl")
                    h.close()
                    if (ok) {
                        ProbeResult.pass(module, "脚本加载/init 能力表(kg:musicUrl)/destroy 全通")
                    } else {
                        ProbeResult.fail(module, "LX-CAPS", "能力表缺 kg/musicUrl：${h.capabilities.keys}")
                    }
                }
                is OpResult.Err -> ProbeResult.fail(module, "LX-OPEN-ERR", opened.reason.take(120))
                is OpResult.Unknown -> ProbeResult.skip(module, opened.reason.take(120))
            }
        } catch (t: Throwable) {
            ProbeResult.fail(module, "LX-EX", "${t.javaClass.simpleName}: ${t.message}".take(120))
        }
    }
}
