package com.netdisk.app.control.lx

/**
 * 音源脚本引擎统一接口。手机版（LX 事件协议 / user-api-preload.js）与桌面版
 * （CommonJS / desktop-host.js 的 getMediaSource）各实现一份，调度层只认这个接口。
 *
 * 两条链的 native 回调不同，但对外取链形状一致：给 source/quality/song，回一个 http(s) 直链。
 * 坏链换源与验活在 LxPluginRepo.bestUrlFor 统一做（v0.2.31 起与 i Music 曲库共用判据）。
 */
interface LxEngine {
    val isClosed: Boolean
    suspend fun musicUrl(source: String, quality: String?, song: LxSong, variant: Int = 0): String
    fun close()
}
