package com.netdisk.app.control

import android.content.Context
import androidx.media3.datasource.DataSource
import androidx.media3.datasource.cache.CacheDataSource
import androidx.media3.datasource.cache.LeastRecentlyUsedCacheEvictor
import androidx.media3.datasource.cache.SimpleCache
import java.io.File

/**
 * B3 磁盘缓存（MASTER §4 B3）：SimpleCache 单例 + CacheDataSource.Factory。
 * 上限 500MB，超限 LRU 淘汰（判据 c）。E3 缓存清理复用同一实例（cacheSpace/removeAll）。
 * 单例：SimpleCache 同目录多实例会锁冲突，必须进程内唯一。
 */
object MediaCache {
    private const val MAX_BYTES = 500L * 1024 * 1024
    private const val DIR = "media_cache"
    @Volatile
    private var instance: SimpleCache? = null

    @Synchronized
    fun get(ctx: Context): SimpleCache {
        instance?.let { return it }
        val dir = File(ctx.applicationContext.cacheDir, DIR).apply { mkdirs() }
        return SimpleCache(dir, LeastRecentlyUsedCacheEvictor(MAX_BYTES)).also { instance = it }
    }

    /**
     * 供 buildPlayer 注入：缓存优先，未命中回落原上游（保留 DefaultHttpDataSource 的 Referer/Cookie header）。
     * @param upstream 原 DefaultDataSource.Factory，header 逻辑不变。
     */
    fun wrap(ctx: Context, upstream: DataSource.Factory): CacheDataSource.Factory =
        CacheDataSource.Factory()
            .setCache(get(ctx))
            .setUpstreamDataSourceFactory(upstream)
}
