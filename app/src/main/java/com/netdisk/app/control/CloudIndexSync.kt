package com.netdisk.app.control

import com.netdisk.app.core.OpResult
import com.netdisk.app.core.PlatformAdapter
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import java.util.Collections
import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.atomic.AtomicInteger

/**
 * 云盘增量索引同步器（根治实时全盘递归卡死）。
 * - 全局超时（默认 20s）：到点即停，不再 400×30s 无底洞；
 * - 有界并发（默认 4）：BFS 逐层推进，目录访问上限按平台分摊；
 * - 增量：已成功列过的目录（store.isScanned）跳过，只在绑定变化时 clearPlatform 全量重扫，
 *   或 force=true 主动全量重扫（用于发现已扫目录里的新增文件）；
 * - 三态：Err 记失败原因、Unknown 记无法判定，绝不把失败当空目录塞进索引；
 * - 失败域按平台独立：一家失败不再把别家标成未完成/不刷新最后同步时间；
 * - 状态复位在调用方 try/finally，这里只返回统计，不写 UI 状态。
 */
class CloudIndexSync(
    private val store: CloudIndexStore.Impl,
    private val timeoutMs: Long = 20_000L,
    private val concurrency: Int = 4,
    private val maxVisits: Int = 400,
) {
    data class Result(
        val addedDirs: Int = 0,
        val entries: Int = 0,
        val failDirs: Int = 0,
        val timedOut: Boolean = false,
        val reasons: List<String> = emptyList(),
        val platforms: List<String> = emptyList(),
        val truncated: Boolean = false,   // 有平台达到 12 层上限，仍有子目录未扫
        val fullRescan: Boolean = false,  // 本次是否为强制全量重扫
    )

    /** 增量同步已绑定且支持列目录的平台；onProgress 每完成一个目录回调一次（IO 线程）。
     *  force=true：忽略已扫标记、先清该平台旧索引再全量重扫（发现子目录新增文件）。 */
    suspend fun sync(
        platforms: List<String>,
        adapterOf: (String) -> PlatformAdapter?,
        onProgress: (String) -> Unit = {},
        force: Boolean = false,
    ): Result = withContext(Dispatchers.IO) {
        val before = store.total()
        val added = AtomicInteger(0)
        val failed = AtomicInteger(0)
        val reasons = Collections.synchronizedList(mutableListOf<String>())
        val depthCapped = AtomicBoolean(false)
        var timedOut = false
        // 额度按平台分摊，避免 platforms 列表靠前的平台吃光 400、后面的饿死
        val perPlatformVisits = (maxVisits / platforms.size.coerceAtLeast(1)).coerceAtLeast(20)

        val job = withTimeoutOrNull(timeoutMs) {
            coroutineScope {
                platforms.map { plat ->
                    async {
                        val adapter = adapterOf(plat) ?: return@async
                        if (force) {
                            store.clearPlatform(plat)   // 全量：只清本平台，不碰别家
                            onProgress("$plat 全量重扫：已清空旧索引")
                        }
                        // v0.7.47：frontier 携带完整父链 (fid, 父链)。此前父链只存一层且
                        // 名字错取首个条目的 path，导致搜索命中点进父目录跳错/名字乱。
                        // 根 fid="0" 父链为空；每下一层 = 父链 + (当前fid, 当前目录名)。
                        var frontier: List<Pair<String, List<Pair<String, String>>>> = listOf("0" to emptyList())
                        var depth = 0
                        val failedHere = AtomicInteger(0)   // 失败按平台独立计数
                        val visitsHere = AtomicInteger(0)    // 该平台目录访问额度（跨层累加）
                        while (frontier.isNotEmpty() && depth < 12) {
                            ensureActive()
                            val next = mutableListOf<Pair<String, List<Pair<String, String>>>>()
                            // 受控并发：每层最多 concurrency 个目录同时列
                            frontier.chunked(concurrency).forEach { batch ->
                                ensureActive()
                                val layer = batch.map { (fid, chain) ->
                                    async {
                                        if (!force && store.isScanned(plat, fid)) return@async emptyList()
                                        if (visitsHere.incrementAndGet() > perPlatformVisits) return@async emptyList()
                                        when (val r = adapter.list(fid)) {
                                            is OpResult.Ok -> {
                                                added.incrementAndGet()
                                                val subDirs = r.data.filter { it.kind == com.netdisk.app.core.FileKind.DIR }
                                                // chain 是「从根到 fid（含自身）」的父链；根 fid="0" 时为空。
                                                // r.data 里的条目父链正是 chain（不含它们自身）。
                                                store.upsertDir(plat, fid, r.data, chain)
                                                onProgress("$plat 目录 +${r.data.size}")
                                                // 子目录入队：父链 = chain + (子目录fid, 子目录自身name)
                                                subDirs.map { d -> d.id to (chain + (d.id to d.name)) }
                                            }
                                            is OpResult.Err -> {
                                                failedHere.incrementAndGet()
                                                failed.incrementAndGet()
                                                val why = "$plat:$fid ${r.reason.take(40)}"
                                                reasons += why
                                                store.markMeta(plat, complete = false, error = r.reason.take(40))
                                                onProgress("$plat 目录失败：${r.reason.take(24)}")
                                                emptyList()
                                            }
                                            is OpResult.Unknown -> {
                                                failedHere.incrementAndGet()
                                                failed.incrementAndGet()
                                                val why = "$plat:$fid 无法判定:${r.reason.take(40)}"
                                                reasons += why
                                                store.markMeta(plat, complete = false, error = "无法判定:${r.reason.take(30)}")
                                                onProgress("$plat 目录无法判定")
                                                emptyList()
                                            }
                                        }
                                    }
                                }.awaitAll()
                                layer.forEach { next.addAll(it) }
                            }
                            frontier = next.distinctBy { it.first }
                            // 12 层上限仍有子目录 → 标记截断，UI 提示而非静默
                            if (frontier.isNotEmpty() && depth == 11) depthCapped.set(true)
                            depth++
                        }
                        // 每平台用自己的失败数判定 complete，成功即清 error
                        store.markMeta(plat, complete = failedHere.get() == 0)
                    }
                }.awaitAll()
            }
        }
        if (job == null) timedOut = true
        Result(
            addedDirs = added.get(),
            entries = store.total() - before,
            failDirs = failed.get(),
            timedOut = timedOut,
            reasons = reasons.take(8),
            platforms = platforms,
            truncated = depthCapped.get(),
            fullRescan = force,
        )
    }
}
