package com.netdisk.app.core

/**
 * 统一平台底座：7 能力面协议。
 * 编排层 / UI / 流水线只认此协议，不认具体网盘。加网盘 = 写一个实现 + 注册表加一格。
 */
interface PlatformAdapter {
    val id: String
    val displayName: String

    /** 1. 解析分享链接 -> ShareInfo */
    suspend fun parseShare(url: String): OpResult<ShareInfo>

    /** 2. 列目录 -> 文件列表（浏览入口） */
    suspend fun list(dirId: String = "0"): OpResult<List<NetFile>>

    /** 3. 转存分享到当前账号 */
    suspend fun save(share: ShareInfo, targetDir: String = "0"): OpResult<String>

    /** 4. 轮询转存任务 */
    suspend fun poll(taskId: String): OpResult<TaskState>

    /** 5. 取文件流地址（播放/下载用；不落库） */
    suspend fun download(file: NetFile): OpResult<String>

    /** 5b. 一步取链+下载到本地（直链不跨进程，规避鉴权/空格解析失效）；chunks=并发分片档位 */
    suspend fun fetch(file: NetFile, destPath: String, chunks: Int = 16): OpResult<String> =
        OpResult.Err("该平台未实现本地下载", false)

    /** 5c. 只取直链+请求头（流式预览边下边播，不落地整文件） */
    suspend fun streamLink(file: NetFile): OpResult<String> =
        OpResult.Err("该平台未实现流式取链", false)

    /** 6. 删除（受控制权约束，入口在 UI 层按角色隐藏） */
    suspend fun delete(file: NetFile): OpResult<Boolean>

    /** 6b. 移动到目标目录（受控制权约束，UI 目录选择器选目标；非本平台不支持） */
    suspend fun move(file: NetFile, targetDirId: String): OpResult<Boolean> =
        OpResult.Err("该平台未实现移动", false)

    /** 6c. 重命名（受控制权约束，与删除同级）；返回新名称 */
    suspend fun rename(file: NetFile, newName: String): OpResult<String> =
        OpResult.Err("该平台未实现重命名", false)

    /** 6d. 查看详情：统一走适配器，用已列元数据拼详情文本（纯本地，无额外网络） */
    suspend fun detail(file: NetFile): OpResult<String> = OpResult.Ok(buildString {
        append("文件名：${file.name}\n")
        append("类型：${when (file.kind) {
            FileKind.DIR -> "文件夹"
            FileKind.VIDEO -> "视频"; FileKind.AUDIO -> "音频"
            FileKind.IMAGE -> "图片"; FileKind.DOC -> "文档"
            FileKind.ARCHIVE -> "压缩包"; else -> "其他"
        }}\n")
        append("大小：${file.size} 字节\n")
        append("文件 ID：${file.id}\n")
        append("所在目录：${file.dirId}\n")
        append("平台：$displayName（$id）")
    })

    /** 6e. 创建公开永久分享，返回分享链接（受控制权约束） */
    suspend fun share(file: NetFile): OpResult<String> =
        OpResult.Err("该平台未实现分享", false)

    /** 6f. 新建文件夹，返回新目录 fid（受控制权约束） */
    suspend fun mkdir(parentDirId: String, name: String): OpResult<String> =
        OpResult.Err("该平台未实现新建文件夹", false)

    /** 6g. 上传本机文件，localPath 为 App 私有目录绝对路径，返回文件名（受控制权约束） */
    suspend fun upload(localPath: String, parentDirId: String): OpResult<String> =
        OpResult.Err("该平台未实现上传", false)

    /** 7. 测活三态 */
    suspend fun probeAlive(url: String): OpResult<TriState>
}

/**
 * pan_shim 字符串协议归一：Python 侧返回 'ok' / 'ok|xxx' / 'ERR|xxx'，
 * PythonBridge 一律包成 OpResult.Ok，这里把业务失败还原成 Err，成功载荷去掉 ok| 前缀。
 * 三态不折叠：无法识别的返回记 Unknown，不猜成功。
 */
fun shimResult(r: OpResult<String>): OpResult<String> = when (r) {
    is OpResult.Ok -> when {
        r.data.startsWith("ERR|") -> OpResult.Err(r.data.removePrefix("ERR|"), true)
        // v0.7.42：能力表判定 mode=web 的降级指引，不是"返回格式异常/无法判定"。
        // 明确降级为 Err(不可重试=App端重试无意义)，reason 带网页端指引供 UI 与历史卡显示。
        r.data.startsWith("WEB|") -> OpResult.Err(r.data.removePrefix("WEB|"), false)
        r.data.startsWith("ok|") -> OpResult.Ok(r.data.removePrefix("ok|"))
        r.data.equals("ok", true) -> OpResult.Ok("")
        else -> OpResult.Unknown("返回格式异常: ${r.data.take(80)}")
    }
    else -> r
}
