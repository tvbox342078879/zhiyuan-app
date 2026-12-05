package dev.turbodl.nativebridge

/**
 * E4 原生引擎 native 桥接类——按参考实现 APK 的 JNI 符号名 1:1 重建（v0.7.29 探针 / v0.7.30 真下载）。
 *
 * 为什么要重建，而不是运行时加载早期引擎 dex：
 *  - so 导出的是标准按名字查找符号 Java_dev_turbodl_nativebridge_NativeBridge_n*（nm -D 实证，
 *    无 JNI_OnLoad 动态注册）。JNI 按「声明 native 方法的类所属的 ClassLoader」隔离查找已加载的 so。
 *  - v0.7.26-28 用 InMemoryDexClassLoader 加载早期引擎 dex，native 类归属 InMemoryDexClassLoader，
 *    而 System.loadLibrary 的 so 归属 app 主 ClassLoader → UnsatisfiedLinkError（真机实证）。
 *  - 参考实现自身把这些类编进主 dex（proguard-rules.pro:44 keep），本类照搬包名/类名/方法签名进主 dex，
 *    由主 ClassLoader 加载 → 与 so 同 ClassLoader → JNI 名字查找命中。这是参考实现的真实结构。
 *
 * 方法签名来源（v0.7.30）：参考实现 早期引擎 dex method_id 实证，报告
 * `/workspace/交付/参考实现native下载JNI取证报告.md`。18 个 n* 均为 public static native，无重载，
 * 故用 object + @JvmStatic（JNI 第二参 jclass，与 so 的 static 实现一致），短名符号即可命中。
 * 本类只声明真下载最小路径所需 5 个方法：nCapabilities 探针 + nCreate/nSubmit/nQuery/nDestroy。
 */
object NativeBridge {
    /** ()Ljava/lang/String; 能力探针（insns=0）。 */
    @JvmStatic external fun nCapabilities(): String?

    /** ([BIIJI)J checkpointDir(UTF-8), connections, maxPerHost, requestWindowBytes, flag → 引擎句柄。 */
    @JvmStatic external fun nCreate(
        checkpointDir: ByteArray,
        connections: Int,
        maxConnectionsPerHost: Int,
        requestWindowBytes: Long,
        flag: Int,
    ): Long

    /**
     * (J[B[B[B[B[[B[[BIJII[[BIII[B)J → taskId。
     * 参数落位见取证报告 §3.2：handle, url, destination(abs,UTF-8), stableKey, extra(null),
     * headerKeys[[B, headerValues[[B, connections, requestWindow, connectTimeout, readTimeout,
     * network[[B(8 项), httpVersion, retries, maxPerHost, cooldownGroup。
     * 字符串一律 UTF-8（参考实现 Lug/t->B 实证）。
     */
    @JvmStatic external fun nSubmit(
        handle: Long,
        url: ByteArray,
        destination: ByteArray,
        stableKey: ByteArray,
        extra: ByteArray?,
        headerKeys: Array<ByteArray>,
        headerValues: Array<ByteArray>,
        connections: Int,
        requestWindowBytes: Long,
        connectTimeoutMs: Int,
        readTimeoutMs: Int,
        network: Array<ByteArray?>,
        httpVersion: Int,
        retries: Int,
        maxConnectionsPerHost: Int,
        cooldownGroup: ByteArray,
    ): Long

    /** (JJ)NativeSnapshot handle, taskId → 单任务快照。 */
    @JvmStatic external fun nQuery(handle: Long, taskId: Long): NativeSnapshot?

    /** (J)V 销毁引擎。 */
    @JvmStatic external fun nDestroy(handle: Long)
}

/**
 * native 与 Java 的边界对象（参考实现 dev.turbodl.nativebridge.NativeSnapshot 1:1）。
 * 类名 + 字段名 + 构造器签名必须精确：nQuery 的返回类型是 Ldev/turbodl/nativebridge/NativeSnapshot;，
 * native 侧按构造器 ([JLjava/lang/String;Ljava/lang/String;)V NewObject 或按字段名回填。
 * 字段用 @JvmField 保证是 public final 字段（JNI GetFieldID/SetObjectField 可按名命中）。
 *
 * counters ABI（取证报告 §2.1）：[2]state（6=COMPLETED/7=FAILED/8=CANCELLED），
 * [3]errorCode，[4]totalBytes，[5]downloadedBytes，[11]httpStatus，长度 >=14。
 */
class NativeSnapshot(
    @JvmField val counters: LongArray,
    // 引擎构造器 smali 实证（错误码11取证 §2.1）：第2参=sha256、第3参=message，
    // so nQuery 按位置 NewObject（x4=sha256/x5=message）；v0.7.30 曾写反导致 msg 吞真实错误文本。
    @JvmField val sha256: String?,
    @JvmField val message: String?,
)
