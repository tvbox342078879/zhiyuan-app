package com.netdisk.app.core

/** 三态诚实：判定只输出三态之一，不折叠、不臆测 */
enum class TriState { PASS, FAIL, UNKNOWN }

/** 五级身份：星耀(作者) / 钻石 / 体验(24h同钻石权限) / 黄金 / 青铜(游客)。新增值不影响存量授权码解析。 */
enum class Role { AUTHOR, DIAMOND, TRIAL, USER, GUEST }

/** 授权状态：区分有效/过期/设备不符/无效，避免用户只看到笼统的"授权码无效" */
enum class LicenseStatus { VALID, EXPIRED, DEVICE_MISMATCH, INVALID }

/**
 * 授权详情：角色 + 套餐期限 + 剩余天数。
 * plan = month/quarter/year；custom 表示旧 4 段码（无套餐字段，仍继续验）。
 * remainDays 为负数表示已过期 N 天。
 */
data class LicenseInfo(
    val status: LicenseStatus = LicenseStatus.INVALID,
    val role: Role? = null,
    val plan: String = "custom",
    val planLabel: String = "自定义",
    val expireMs: Long = 0L,
    val remainDays: Int = 0,
    val detail: String = "",
)

enum class FileKind { VIDEO, AUDIO, IMAGE, DOC, ARCHIVE, DIR, OTHER }

data class ShareInfo(
    val url: String,
    val platform: String,
    val shareId: String,
    val code: String? = null,
    val displayName: String = "",
)

data class NetFile(
    val id: String,
    val name: String,
    val path: String,
    val size: Long,
    val kind: FileKind,
    val dirId: String = "0",
    /** 流地址由 download 现取，不落库、不长期缓存 */
    val streamUrl: String? = null,
    /** v0.4.3 排序扩展：mtime=修改时间(epoch ms,0=未知)；platform=来源盘。TSV 第6/7列，缺省容错不破坏旧数据 */
    val mtime: Long = 0L,
    val platform: String = "",
)

data class TaskState(
    val id: String,
    val status: TaskStatus,
    val progress: Float = 0f,
    val message: String = "",
)
enum class TaskStatus { PENDING, RUNNING, DONE, FAILED, CANCELED }

/** 统一操作结果：成功 / 失败(可重试) / 无法判定 */
sealed class OpResult<out T> {
    data class Ok<T>(val data: T) : OpResult<T>()
    data class Err(val reason: String, val retryable: Boolean) : OpResult<Nothing>()
    data class Unknown(val reason: String) : OpResult<Nothing>()
}

data class ScanResult(
    val tri: TriState,
    val hits: List<String> = emptyList(),
    val detail: String = "",
)
