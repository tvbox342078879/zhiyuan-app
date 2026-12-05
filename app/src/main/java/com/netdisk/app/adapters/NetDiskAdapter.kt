package com.netdisk.app.adapters

import com.netdisk.app.bridge.PythonBridge
import com.netdisk.app.core.*

/**
 * 参数化网盘适配器：把 QuarkAdapter 已验证的协议适配逻辑抽成基类，
 * 各平台只提供 id/displayName，所有真身调用把 id 作为 platform 参数下传 pan_shim。
 *
 * 与 QuarkAdapter 逻辑逐行一致，仅 platform 由硬编码 "quark" 改为构造参数 id。
 * quark 保留独立实现（已真机验证），本基类服务 uc/xunlei/baidu 三个新接入平台。
 */
open class NetDiskAdapter(
    override val id: String,
    override val displayName: String,
) : PlatformAdapter {

    override suspend fun parseShare(url: String): OpResult<ShareInfo> =
        when (val r = PythonBridge.call("share_parser", "parse", url)) {
            is OpResult.Ok -> {
                val parts = r.data.split("|")
                if (parts.size >= 3) OpResult.Ok(ShareInfo(url, id, parts[0], parts.getOrNull(1), parts.getOrNull(2) ?: ""))
                else OpResult.Unknown("解析返回格式异常: ${r.data.take(80)}")
            }
            is OpResult.Err -> OpResult.Err(r.reason, r.retryable)
            is OpResult.Unknown -> OpResult.Unknown(r.reason)
        }

    override suspend fun list(dirId: String): OpResult<List<NetFile>> =
        when (val r = PythonBridge.call("pan_shim", "cmd_pan_list", dirId, id)) {
            is OpResult.Ok -> when {
                r.data.startsWith("ERR|") -> OpResult.Err(r.data.removePrefix("ERR|"), true)
                // P0.66 取证：空目录带服务端原始响应，真机可见以定位解析字段错误
                r.data.startsWith("DIAG|") -> OpResult.Err("【抓包】" + r.data.removePrefix("DIAG|"), false)
                // P0.67：AUTH| 业务失败此前落 else 被 parseFileList 过滤成「目录为空」，取证断点——补显示
                r.data.startsWith("AUTH|") -> OpResult.Err(r.data.removePrefix("AUTH|"), false)
                else -> OpResult.Ok(parseFileList(r.data))
            }
            is OpResult.Err -> OpResult.Err(r.reason, r.retryable)
            is OpResult.Unknown -> OpResult.Unknown(r.reason)
        }

    override suspend fun save(share: ShareInfo, targetDir: String): OpResult<String> =
        PythonBridge.call("pan_shim", "cmd_pan_save", share.url, share.code ?: "", targetDir, id)

    override suspend fun poll(taskId: String): OpResult<TaskState> =
        when (val r = PythonBridge.call("transfer_poll", "poll", taskId)) {
            is OpResult.Ok -> {
                val p = r.data.split("|")
                OpResult.Ok(TaskState(taskId, parseStatus(p.getOrNull(0)), p.getOrNull(1)?.toFloatOrNull() ?: 0f, p.getOrNull(2) ?: ""))
            }
            is OpResult.Err -> OpResult.Err(r.reason, r.retryable)
            is OpResult.Unknown -> OpResult.Unknown(r.reason)
        }

    override suspend fun download(file: NetFile): OpResult<String> =
        PythonBridge.call("pan_shim", "cmd_pan_dl", file.id, id)

    override suspend fun fetch(file: NetFile, destPath: String, chunks: Int): OpResult<String> =
        PythonBridge.call("pan_shim", "cmd_pan_fetch", file.id, id, destPath, chunks.toString(), file.size.toString(), file.name)

    override suspend fun streamLink(file: NetFile): OpResult<String> =
        PythonBridge.call("pan_shim", "cmd_pan_link", file.id, id)

    override suspend fun delete(file: NetFile): OpResult<Boolean> =
        when (val r = shimResult(PythonBridge.call("pan_shim", "cmd_pan_rm", file.id, id))) {
            is OpResult.Ok -> OpResult.Ok(true)
            is OpResult.Err -> OpResult.Err(r.reason, r.retryable)
            is OpResult.Unknown -> OpResult.Unknown(r.reason)
        }

    override suspend fun move(file: NetFile, targetDirId: String): OpResult<Boolean> =
        when (val r = shimResult(PythonBridge.call("pan_shim", "cmd_pan_mv", file.id, targetDirId, id))) {
            is OpResult.Ok -> OpResult.Ok(true)
            is OpResult.Err -> OpResult.Err(r.reason, r.retryable)
            is OpResult.Unknown -> OpResult.Unknown(r.reason)
        }

    override suspend fun rename(file: NetFile, newName: String): OpResult<String> =
        shimResult(PythonBridge.call("pan_shim", "cmd_pan_rename", file.id, newName, id))

    override suspend fun share(file: NetFile): OpResult<String> =
        shimResult(PythonBridge.call("pan_shim", "cmd_pan_share", file.id, file.name, id, file.path))

    override suspend fun mkdir(parentDirId: String, name: String): OpResult<String> =
        shimResult(PythonBridge.call("pan_shim", "cmd_pan_mkdir", parentDirId, name, id))

    override suspend fun upload(localPath: String, parentDirId: String): OpResult<String> =
        shimResult(PythonBridge.call("pan_shim", "cmd_pan_upload", localPath, parentDirId, id))

    override suspend fun probeAlive(url: String): OpResult<TriState> =
        when (val r = PythonBridge.call("probe_alive", "judge", url)) {
            is OpResult.Ok -> OpResult.Ok(when (r.data.trim().lowercase()) {
                "alive", "pass" -> TriState.PASS
                "dead", "fail" -> TriState.FAIL
                else -> TriState.UNKNOWN
            })
            is OpResult.Err -> OpResult.Err(r.reason, r.retryable)
            is OpResult.Unknown -> OpResult.Unknown(r.reason)
        }

    private fun parseStatus(s: String?): TaskStatus = when (s?.lowercase()) {
        "done" -> TaskStatus.DONE
        "failed" -> TaskStatus.FAILED
        "running" -> TaskStatus.RUNNING
        "canceled" -> TaskStatus.CANCELED
        else -> TaskStatus.PENDING
    }

    private fun parseFileList(raw: String): List<NetFile> = raw.lineSequence().mapNotNull { line ->
        // ERR| 开头是错误，不当成文件列表（三态不折叠）
        if (line.startsWith("ERR|")) return@mapNotNull null
        val f = line.split("\t")
        if (f.size < 5) return@mapNotNull null
        NetFile(f[0], f[1], f[2], f[3].toLongOrNull() ?: 0L, parseKind(f[4]),
            platform = f.getOrNull(5) ?: id)
    }.toList()

    private fun parseKind(s: String): FileKind = when (s.lowercase()) {
        "dir", "folder", "directory" -> FileKind.DIR
        "video", "mp4", "m3u8" -> FileKind.VIDEO
        "audio", "mp3", "m4a" -> FileKind.AUDIO
        "image", "jpg", "png" -> FileKind.IMAGE
        "doc", "pdf", "docx" -> FileKind.DOC
        "zip", "rar", "7z", "archive" -> FileKind.ARCHIVE
        else -> FileKind.OTHER
    }
}
