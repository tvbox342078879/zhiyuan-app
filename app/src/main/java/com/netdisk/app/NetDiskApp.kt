package com.netdisk.app

import android.app.Application
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import com.netdisk.app.adapters.QuarkAdapter
import com.netdisk.app.adapters.UcAdapter
import com.netdisk.app.adapters.XunleiAdapter
import com.netdisk.app.adapters.BaiduAdapter
import com.netdisk.app.adapters.NetDiskAdapter
import com.netdisk.app.core.Registry
import com.netdisk.app.control.CapabilityGate
import com.netdisk.app.im.ImHub

class NetDiskApp : Application() {
    override fun onCreate() {
        super.onCreate()
        // IM SDK 初始化（用户分享广场实时层；登录延后到进广场时按 userID 签票）
        ImHub.init(this)
        // Chaquopy 运行时必须先用 AndroidPlatform 初始化，否则 Python.getInstance()
        // 落到 GenericPlatform，所有 Python 调用（解析/测活/引流/凭证）抛
        // "Cannot use GenericPlatform"。这是全局唯一初始化点。
        if (!Python.isStarted()) {
            Python.start(AndroidPlatform(this))
        }
        // 注册表：加网盘只加这一行，主流程零改动
        Registry.register(QuarkAdapter())
        Registry.register(UcAdapter())
        Registry.register(XunleiAdapter())
        Registry.register(BaiduAdapter())
        // P0.36 新增 6 家：复用参数化 NetDiskAdapter，只传 id/displayName。
        // 取链走各自 resolver（无登录/JS 参数时返回明确 ERR 指引，不假绿）。
        Registry.register(NetDiskAdapter("123", "123云盘"))
        Registry.register(NetDiskAdapter("115", "115网盘"))
        Registry.register(NetDiskAdapter("139", "移动云盘"))
        Registry.register(NetDiskAdapter("guangya", "光雅"))
        Registry.register(NetDiskAdapter("lanzou", "蓝奏云"))
        Registry.register(NetDiskAdapter("ilanzou", "蓝奏优享"))
        Registry.register(NetDiskAdapter("tianyi", "天翼云盘"))
        Registry.register(NetDiskAdapter("ali", "阿里云盘"))
        // v0.7.100 能力表启动即注入 shim（真根治）：此前只在云盘页 LaunchedEffect 推，
        // 用户直接开工坊页时 shim _CAPABILITIES 为空 → _cap_mode fail-closed 判 web →
        // baidu 转存（能力表明明是 native）被误拦「暂不支持应用内转存」。六步与批量
        // 单条转存两条链路共用此表。失败不阻断启动，云盘页 LaunchedEffect 保留兜底重推。
        runCatching { CapabilityGate.pushToShim(this) }
    }
}
