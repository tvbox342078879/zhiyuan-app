package com.netdisk.app.adapters

import com.netdisk.app.bridge.PythonBridge
import com.netdisk.app.core.*

/** 夸克网盘适配器：所有真实能力走 PythonBridge 调 pan.py，Kotlin 只做协议适配 */
class QuarkAdapter : PlatformAdapter {
    override val id = "quark"
    override val displayName = "夸克网盘"

    override suspend fun parseShare(url: String): OpResult<ShareInfo> =
        when (val r = PythonBridge.call("share_parser", "parse", url)) {
            is OpResult.Ok -> {
                val parts = r.data.split("|")
                if (parts.size >= 3) OpResult.Ok(ShareInfo(url, "quark", parts[0], parts.getOrNull(1), parts.getOrNull(2) ?: ""))
                else OpResult.Unknown("解析返回格式异常: ${r.data.take(80)}")
            }
            is OpResult.Err -> OpResult.Err(r.reason, r.retryable)
            is OpResult.Unknown -> OpResult.Unknown(r.reason)
        }

    override suspend fun list(dirId: String): OpResult<List<NetFile>> =
        when (val r = PythonBridge.call("pan_shim", "cmd_pan_list", dirId, "quark")) {
            is OpResult.Ok -> OpResult.Ok(parseFileList(r.data))
            is OpResult.Err -> OpResult.Err(r.reason, r.retryable)
            is OpResult.Unknown -> OpResult.Unknown(r.reason)
        }

    override suspend fun save(share: ShareInfo, targetDir: String): OpResult<String> =
        PythonBridge.call("pan_shim", "cmd_pan_save", share.url, share.code ?: "", targetDir, "quark")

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
        PythonBridge.call("pan_shim", "cmd_pan_dl", file.id, "quark")

    /** 一步取链+下载到 app 私有目录，直链不跨进程；chunks=并发档位；返回 'ok|<字节数>'/'PAUSE|..'/ERR|... */
    override suspend fun fetch(file: NetFile, destPath: String, chunks: Int): OpResult<String> =
        PythonBridge.call("pan_shim", "cmd_pan_fetch", file.id, "quark", destPath, chunks.toString(), file.size.toString(), file.name)

    /** 流式预览：只取直链+请求头，返回 LINK|base64(json) */
    override suspend fun streamLink(file: NetFile): OpResult<String> =
        PythonBridge.call("pan_shim", "cmd_pan_link", file.id, "quark")

    override suspend fun delete(file: NetFile): OpResult<Boolean> =
        when (val r = shimResult(PythonBridge.call("pan_shim", "cmd_pan_rm", file.id, "quark"))) {
            is OpResult.Ok -> OpResult.Ok(true)
            is OpResult.Err -> OpResult.Err(r.reason, r.retryable)
            is OpResult.Unknown -> OpResult.Unknown(r.reason)
        }

    override suspend fun move(file: NetFile, targetDirId: String): OpResult<Boolean> =
        when (val r = shimResult(PythonBridge.call("pan_shim", "cmd_pan_mv", file.id, targetDirId, "quark"))) {
            is OpResult.Ok -> OpResult.Ok(true)
            is OpResult.Err -> OpResult.Err(r.reason, r.retryable)
            is OpResult.Unknown -> OpResult.Unknown(r.reason)
        }

    override suspend fun rename(file: NetFile, newName: String): OpResult<String> =
        shimResult(PythonBridge.call("pan_shim", "cmd_pan_rename", file.id, newName, "quark"))

    override suspend fun share(file: NetFile): OpResult<String> =
        shimResult(PythonBridge.call("pan_shim", "cmd_pan_share", file.id, file.name, "quark", file.path))

    override suspend fun mkdir(parentDirId: String, name: String): OpResult<String> =
        shimResult(PythonBridge.call("pan_shim", "cmd_pan_mkdir", parentDirId, name, "quark"))

    override suspend fun upload(localPath: String, parentDirId: String): OpResult<String> =
        shimResult(PythonBridge.call("pan_shim", "cmd_pan_upload", localPath, parentDirId, "quark"))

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

    /** 解析 pan.py 返回的 TSV：id\tname\tpath\tsize\tkind\tplatform(可选) */
    private fun parseFileList(raw: String): List<NetFile> = raw.lineSequence().mapNotNull { line ->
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
