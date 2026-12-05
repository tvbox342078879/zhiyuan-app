package com.netdisk.app.control

import android.content.Context
import com.netdisk.app.core.FileKind
import com.netdisk.app.core.OpResult

/**
 * 统一活动写入门面（v0.7.41）：业务点只调 record/operation/audit，不再直接碰
 * HistoryStore/AuditLog。"事件 → 归档哪张卡 + 是否记审计"的映射集中在本文件的 [Act]，
 * 历史卡集合集中在 [BUCKETS]（UI tile 与备份遍历都从注册表生成）。
 *
 * 以后想加一种历史：① Act 加一项 ② BUCKETS 加一行 —— 业务点、tile、备份自动覆盖。
 */
object ActivityLog {
    /**
     * 事件枚举。
     * - audit：审计事件名（"" = 不记审计）
     * - bucket：用户历史卡 key（"" = 只审计不进卡，如测活）
     */
    enum class Act(val audit: String, val bucket: String) {
        PREVIEW_OK("在线预览", "browse"),
        PREVIEW_FAIL("在线预览失败", "browse"),
        PLAY_OK("在线播放", "browse"),
        PLAY_FAIL("在线播放失败", "browse"),
        OPEN_LOCAL("本地打开", "browse"),
        SHARE_FILE("分享文件", "browse"),
        BROWSE_DIR("查看目录", "browse"),
        DOWNLOAD("下载", "download"),
        TRANSFER("转存", "operation"),
        RENAME("重命名", "operation"),
        DELETE("删除", "operation"),
        MOVE("移动", "operation"),
        MKDIR("新建文件夹", "operation"),
        UPLOAD("上传", "operation"),
        CREATE_SHARE("创建分享", "operation"),
    }

    /** 操作结果四态（三态诚实 + 降级单列）：历史卡与 UI 共用同一组标记/文案。 */
    enum class Outcome(val mark: String, val label: String) {
        OK("✓", "成功"), ERR("✗", "失败"),
        DEGRADED("↗", "需网页端"), UNKNOWN("?", "无法判定"),
    }

    /** 历史卡注册表：UI tile / 备份遍历 / 删除清空都从这里取，新增一张卡只加一行。 */
    data class Bucket(val key: String, val label: String, val icon: String, val colorArgb: Long)

    val BUCKETS = listOf(
        Bucket("browse", "浏览历史", "📋", 0xFF6D5BD0L),
        Bucket("download", "下载历史", "📥", 0xFF3E8E7EL),
        Bucket("operation", "操作历史", "🧾", 0xFF8E6BB5L),
    )

    fun labelOf(key: String): String = BUCKETS.firstOrNull { it.key == key }?.label ?: key
    fun iconOf(key: String): String = BUCKETS.firstOrNull { it.key == key }?.icon ?: "📄"

    /** 唯一写入门面：一次调用分发到审计（全留痕、不可删）与历史卡（可删）。 */
    fun record(
        ctx: Context, deviceId: String, act: Act,
        item: HistoryItem? = null, detail: String = "",
    ) {
        // v0.7.43：同一目录 60s 内只记一条，防止来回翻目录刷屏（节流集中在门面，业务点零改）
        if (act == Act.BROWSE_DIR && item != null) {
            val recent = HistoryStore(ctx, act.bucket).all().firstOrNull()
            if (recent != null && recent.fid == item.fid &&
                System.currentTimeMillis() - recent.ts < 60_000L) return
        }
        if (act.audit.isNotBlank())
            AuditLog(ctx).append(AuditEvent(act.audit, deviceId, detail = detail.ifBlank { item?.name.orEmpty() }))
        if (act.bucket.isNotBlank() && item != null)
            HistoryStore(ctx, act.bucket).add(item.copy(
                act = item.act.ifBlank { act.audit },
                detail = item.detail.ifBlank { detail },
            ))
    }

    /** 操作类便捷写入：重命名/删除/移动/上传等只有名字没有完整文件对象的场景。 */
    fun operation(
        ctx: Context, deviceId: String, act: Act, name: String,
        fid: String = "", kind: FileKind = FileKind.OTHER, platform: String = "", detail: String = "",
    ) {
        record(ctx, deviceId, act, item = HistoryItem(
            id = "${System.currentTimeMillis()}_${(0..99999).random()}",
            fid = fid, name = name, kind = kind, platform = platform,
            ts = System.currentTimeMillis(), act = act.audit, detail = detail,
        ), detail = detail)
    }

    /**
     * 操作类统一入口（v0.7.42）：成败/降级/无法判定都记一条，带状态标记 + 原因。
     * 业务点把适配器的 OpResult 原样传入，状态由本门面三态归一——以后加操作点
     * 只需一个 attempt 调用，失败分支自动留痕，不再只在 Ok 分支记导致操作历史常年为 0。
     */
    fun attempt(
        ctx: Context, deviceId: String, act: Act, name: String,
        result: OpResult<*>?,
        fid: String = "", kind: FileKind = FileKind.OTHER, platform: String = "", detail: String = "",
    ) {
        val outcome: Outcome
        val reason: String
        when (result) {
            is OpResult.Ok -> {
                // v0.7.54：Ok(false)=适配器把失败压成"成功壳+失败值"，绝不记成功（三态诚实）。
                // 正常成功载荷 Ok(true)/Ok("")/Ok(非空) 照记 OK。
                if (result.data == false) { outcome = Outcome.ERR; reason = "操作未确认（适配器返回失败值）" }
                else { outcome = Outcome.OK; reason = "" }
            }
            is OpResult.Err -> {
                // 网页端指引按「降级」单列，不是失败也不是无法判定
                if (result.reason.contains("网页端")) { outcome = Outcome.DEGRADED; reason = result.reason }
                else { outcome = Outcome.ERR; reason = result.reason }
            }
            is OpResult.Unknown -> { outcome = Outcome.UNKNOWN; reason = result.reason }
            null -> { outcome = Outcome.UNKNOWN; reason = "无适配器" }
        }
        val status = outcome.mark + " " + outcome.label
        val shown = if (reason.isBlank()) status else "$status：$reason"
        if (act.audit.isNotBlank())
            AuditLog(ctx).append(AuditEvent(act.audit, deviceId, detail = detail.ifBlank { name } + " · $shown"))
        if (act.bucket.isNotBlank())
            HistoryStore(ctx, act.bucket).add(HistoryItem(
                id = "${System.currentTimeMillis()}_${(0..99999).random()}",
                fid = fid, name = name, kind = kind, platform = platform,
                ts = System.currentTimeMillis(), reason = shown,
                act = act.audit, detail = detail,
            ))
    }

    /**
     * 下载统一门面（v0.7.51）：三条下载路径（网盘文件 / 首页统一下载 / 工坊链接下载）全走这里，
     * 封装「同文件去重（复用 id）+ act 回填 + 审计 + 写 download 桶」。
     * 根治 PanDownload.submit 直写 HistoryStore 导致下载记录无 act/无审计的漏接。
     * @return 实际写入/复用的历史 id（供 DownloadService 回填状态）
     */
    fun download(ctx: Context, deviceId: String, item: HistoryItem): String {
        val store = history(ctx, "download")
        val exist = store.findByFile(item)
        val hid = if (exist != null) {
            // 复用旧 id：刷成新下载信息（路径/大小/模式/引擎），act 与 detail 必回填
            store.update(exist.id) {
                item.copy(id = exist.id,
                    act = item.act.ifBlank { Act.DOWNLOAD.audit },
                    detail = item.detail.ifBlank { item.name })
            }
            exist.id
        } else {
            val filled = item.copy(
                act = item.act.ifBlank { Act.DOWNLOAD.audit },
                detail = item.detail.ifBlank { item.name })
            store.add(filled)
            filled.id
        }
        if (Act.DOWNLOAD.audit.isNotBlank())
            AuditLog(ctx).append(AuditEvent(Act.DOWNLOAD.audit, deviceId, detail = item.name))
        return hid
    }

    /** 动态事件名审计（工坊测活等 tag 由调用方给），不进历史卡。 */
    fun audit(ctx: Context, deviceId: String, event: String, detail: String) {
        AuditLog(ctx).append(AuditEvent(event, deviceId, detail = detail))
    }

    /** 历史卡统一入口：读/删/清/更新都从这里拿 store。 */
    fun history(ctx: Context, bucket: String): HistoryStore = HistoryStore(ctx, bucket)

    /** 一次性迁移：旧「预览历史」history_preview.jsonl 并入 browse（v0.7.41）。 */
    fun migrate(ctx: Context) {
        val old = java.io.File(ctx.filesDir, "history_preview.jsonl")
        val new = java.io.File(ctx.filesDir, "history_browse.jsonl")
        if (!old.exists()) return
        if (!new.exists()) { old.renameTo(new); return }
        new.appendText(old.readText())
        old.delete()
    }
}
