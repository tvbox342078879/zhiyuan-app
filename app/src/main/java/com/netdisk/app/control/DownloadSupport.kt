package com.netdisk.app.control

import android.content.ContentValues
import android.content.Context
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import android.webkit.MimeTypeMap
import com.netdisk.app.core.FileKind
import com.netdisk.app.core.OpResult
import java.io.File
import java.util.Locale

/**
 * 下载落盘公共能力：前台 Service 后台保存与 UI 共用，单一真源。
 * API 29+ 走 MediaStore，低版本走 Environment 兼容路径。
 */
object DownloadSupport {
    /**
     * 按真实扩展名取 MIME，不再按 FileKind 一刀切。
     * 旧实现把 FileKind.DOC 全标成 application/pdf，导致 docx/xlsx/pptx/txt 落盘后
     * 被系统当 PDF 打开导致格式错误。这里以文件名为准，解析不到才回退通配 MIME。
     */
    fun mimeOf(name: String, kind: FileKind): String {
        val ext = name.substringAfterLast('.', "").lowercase(Locale.ROOT)
        if (ext.isNotBlank()) {
            MimeTypeMap.getSingleton().getMimeTypeFromExtension(ext)?.let { return it }
        }
        // 扩展名解析不到时按 kind 兜底，但 DOC 不再写死 PDF
        return when (kind) {
            FileKind.VIDEO -> "video/*"
            FileKind.AUDIO -> "audio/*"
            FileKind.IMAGE -> "image/*"
            FileKind.ARCHIVE -> "application/zip"
            else -> "*/*"
        }
    }

    fun saveToDownloads(ctx: Context, localPath: String, name: String, kind: FileKind): OpResult<String> = try {
        val mime = mimeOf(name, kind)
        val src = File(localPath)
        if (!src.exists() || src.length() <= 0) {
            OpResult.Err("本地缓存文件不存在或为空", true)
        } else if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            val cv = ContentValues().apply {
                put(MediaStore.Downloads.DISPLAY_NAME, name)
                put(MediaStore.Downloads.MIME_TYPE, mime)
                put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS)
            }
            val uri = ctx.contentResolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, cv)
                ?: return OpResult.Err("MediaStore 建立下载项失败", true)
            ctx.contentResolver.openOutputStream(uri).use { out ->
                if (out == null) return OpResult.Err("打开下载输出流失败", true)
                src.inputStream().use { inp -> inp.copyTo(out) }
            }
            OpResult.Ok(uri.toString())
        } else {
            @Suppress("DEPRECATION")
            val dest = File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS), name)
            src.copyTo(dest, overwrite = true)
            OpResult.Ok(dest.absolutePath)
        }
    } catch (e: Exception) {
        OpResult.Err(e.message ?: "未知错误", true)
    }

    /** 自定义下载目录：SAF tree uri → 该目录下建文档并写入，返回 document uri。
     *  tree uri 已由 ACTION_OPEN_DOCUMENT_TREE 授予持久读写权限，重启后仍可用。 */
    fun saveToTree(ctx: Context, treeUriStr: String, localPath: String, name: String, kind: FileKind): OpResult<String> = try {
        val src = File(localPath)
        if (!src.exists() || src.length() <= 0) {
            OpResult.Err("本地缓存文件不存在或为空", true)
        } else {
            val treeUri = android.net.Uri.parse(treeUriStr)
            val rootId = android.provider.DocumentsContract.getTreeDocumentId(treeUri)
                ?: return OpResult.Err("自定义目录无效（无法解析 tree id）", true)
            val authority = treeUri.authority ?: return OpResult.Err("自定义目录 authority 为空", true)
            val dirUri = android.provider.DocumentsContract.buildDocumentUri(authority, rootId)
            val mime = mimeOf(name, kind)
            val docUri = android.provider.DocumentsContract.createDocument(
                ctx.contentResolver, dirUri, mime, name)
                ?: return OpResult.Err("在自定义目录创建文件失败", true)
            ctx.contentResolver.openOutputStream(docUri).use { out ->
                if (out == null) return OpResult.Err("打开自定义目录输出流失败", true)
                src.inputStream().use { inp -> inp.copyTo(out) }
            }
            OpResult.Ok(docUri.toString())
        }
    } catch (e: Exception) {
        OpResult.Err(e.message ?: "自定义目录写入失败", true)
    }

    /** SAF document uri → 用户可读绝对路径：解析 documentId（primary:Download/子目录/名）拼出来。
     *  仅处理 externalstorage provider；其它 provider（云盘）返回空串，UI 显示"未记录"。 */
    fun safPathOf(ctx: Context, uriStr: String): String {
        if (!uriStr.startsWith("content://")) return ""
        return try {
            val uri = android.net.Uri.parse(uriStr)
            if (uri.authority != "com.android.externalstorage.documents") return ""
            val docId = android.provider.DocumentsContract.getDocumentId(uri) ?: return ""
            val rel = docId.substringAfter(':', docId).trimStart('/')
            if (rel.isBlank()) return ""
            val storage = docId.substringBefore(':', "primary")
            val base = if (storage == "primary")
                Environment.getExternalStorageDirectory().absolutePath
            else "/storage/$storage"
            "$base/$rel"
        } catch (e: Exception) { "" }
    }

    /**
     * 把 saveToDownloads 的返回值转成用户可读的公共下载路径。
     * API29+ 返回 content:// → 查 MediaStore 的 RELATIVE_PATH+DISPLAY_NAME 拼绝对路径；
     * 低版本返回的就是绝对路径，原样返回。查不到返回空串（UI 显示"未记录"，绝不露私有缓存路径）。
     */
    fun publicPathOf(ctx: Context, uriStr: String): String {
        if (uriStr.isBlank()) return ""
        if (!uriStr.startsWith("content://")) return uriStr
        // 自定义 SAF 目录：document uri 不是 MediaStore.Downloads 项，直接按 documentId 解析
        if (uriStr.contains("/document/")) {
            val p = safPathOf(ctx, uriStr)
            if (p.isNotBlank()) return p
        }
        return try {
            val uri = android.net.Uri.parse(uriStr)
            val proj = arrayOf(MediaStore.Downloads.RELATIVE_PATH, MediaStore.Downloads.DISPLAY_NAME)
            val cur = ctx.contentResolver.query(uri, proj, null, null, null)
            cur?.use { c ->
                if (c.moveToFirst()) {
                    val rel = runCatching { c.getString(c.getColumnIndexOrThrow(MediaStore.Downloads.RELATIVE_PATH)) }
                        .getOrDefault("")
                    val disp = runCatching { c.getString(c.getColumnIndexOrThrow(MediaStore.Downloads.DISPLAY_NAME)) }
                        .getOrDefault("")
                    val base = Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS).absolutePath
                    val sub = rel.removePrefix(Environment.DIRECTORY_DOWNLOADS).trim('/')
                    if (disp.isBlank()) "" else if (sub.isBlank()) "$base/$disp" else "$base/$sub/$disp"
                } else ""
            } ?: ""
        } catch (e: Exception) { "" }
    }
}
