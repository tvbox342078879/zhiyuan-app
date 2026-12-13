import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
    id("org.jetbrains.kotlin.plugin.serialization")
    id("com.chaquo.python") version "16.0.0"
}

// 版本号唯一真源：version.properties（M1）；改版本只改那里，release_check.py 机检联动
// 用纯文本解析，避免 Gradle Kotlin DSL 脚本环境对 java.util.Properties 的解析限制
val versionProps = rootProject.file("version.properties").readLines()
    .associate { line ->
        val kv = line.trim().split("=", limit = 2)
        kv[0].trim() to (if (kv.size == 2) kv[1].trim() else "")
    }.filterKeys { it.isNotEmpty() && !it.startsWith("#") }

android {
    namespace = "com.netdisk.app"
    compileSdk = 35

    // R-6 整改：签名路径从 local.properties 读（不硬编码本机路径），任何人可 clone 后按
    // signing/local.properties.example 填自己的 key 即可构建；私密钥不进版本库（B-05）。
    // fail-closed：缺 key 仍构建失败，但报错指向 example，不让 clone 者一头雾水。
    // R-11a：先判存在再读——否则 readLines() 抛 FileNotFoundException，clone 者看不到 example 提示。
    val localFile = rootProject.file("local.properties")
    if (!localFile.isFile) error("缺 local.properties——把仓库根的 local.properties.example 复制为 local.properties 后重试（R-11b：example 已统一到仓库根）")
    val localProps = localFile.readLines()
        .associate { line ->
            val kv = line.trim().split("=", limit = 2)
            kv[0].trim() to (if (kv.size == 2) kv[1].trim() else "")
        }
    val exampleHint = "参见仓库根 local.properties.example 配置 irelease.key.dir 与 irelease.cert.fp"
    val keyDirPath = localProps["irelease.key.dir"]
        ?: error("缺 local.properties 项 irelease.key.dir——$exampleHint")

    signingConfigs {
        getByName("debug") {
            val keyDir = File(keyDirPath)
            val ksFile = File(keyDir, "irelease.jks")
            if (!ksFile.isFile) error("缺私有签名密钥 $ksFile——$exampleHint；禁止回退到公开 debug key（C53 壳验签前提）")
            storeFile = ksFile
            storePassword = File(keyDir, "store.pass").readText().trim()
            keyAlias = "irelease"
            // R-7 恢复演练暴露：PKCS12 keystore 不支持 store/key 不同密码（keytool 明确忽略 keypass）。
            // 旧代码把独立 key.pass 传给 keyPassword → packageDebug 报 "final block not properly padded"。
            // 机制根治：PKCS12 下 keyPassword 必须 == storePassword（口令分离指与 jks 文件分离，不是拆两把）。
            keyPassword = storePassword
        }
    }

    defaultConfig {
        applicationId = "com.netdisk.app"
        minSdk = 24
        targetSdk = 35
        versionCode = versionProps["versionCode"]!!.toInt()
        versionName = versionProps["versionName"]!!
        buildConfigField("String", "AUTHOR_ROLE", "\"author\"")
        buildConfigField("String", "APP_VERSION", "\"${versionProps["versionName"]}\"")
        // C53 壳验签：期望签名指纹从 local.properties 读（由 verify/cert_fp.py 独立生成），
        // 构建期不再调 keytool、源码不硬编码；换 key 后重跑脚本更新该值即可。
        val certFp = localProps["irelease.cert.fp"]
            ?: error("缺 local.properties 项 irelease.cert.fp——先跑 python3 verify/cert_fp.py 生成；$exampleHint")
        if (certFp.length < 40) error("irelease.cert.fp 非法（长度 ${certFp.length}）——$exampleHint")
        buildConfigField("String", "EXPECTED_CERT_FP", "\"$certFp\"")
        ndk {
            abiFilters += listOf("arm64-v8a", "armeabi-v7a")
        }
    }

    buildTypes {
        release {
            signingConfig = signingConfigs.getByName("debug")   // 复用 debug 槽的 iAn Release 真钥
            isDebuggable = false
            isMinifyEnabled = false
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlin { compilerOptions { jvmTarget.set(JvmTarget.JVM_17) } }

    buildFeatures {
        compose = true
        buildConfig = true
    }
}

chaquopy {
    defaultConfig {
        version = "3.11"
        buildPython(System.getenv("CHAQ_PYTHON") ?: "/root/.pyenv/versions/3.11.1/bin/python3.11")
        // PDF 书签目录：纯 Python pypdf 离线读 outline（WPS 式长按目录用）
        pip { install("pypdf==3.17.4") }
        // 音乐取链网易云 AES 用 music_shim.py 内置纯 Python 实现，无需 pip 包（Chaquopy 禁编译 C 扩展）
    }
}

// 审计整改(包体收敛)：profileinstaller 传递引入 ProfileInstallReceiver(exported, DUMP 权限)，
// release 包不该有；源码无 ProfileInstaller 引用，exclude 不影响编译。
configurations.all {
    exclude(group = "androidx.profileinstaller", module = "profileinstaller")
}

dependencies {
    implementation(platform("androidx.compose:compose-bom:2024.09.00"))
    implementation("androidx.activity:activity-compose:1.9.2")
    implementation("androidx.compose.ui:ui")
    debugImplementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.navigation:navigation-compose:2.7.7")
    // ExoPlayer / Media3 视频音频播放
    implementation("androidx.media3:media3-exoplayer:1.4.1")
    implementation("androidx.media3:media3-exoplayer-hls:1.4.1")
    // B3 磁盘缓存：SimpleCache/CacheDataSource 在 media3-datasource（由上列传递引入，无需单列）
    implementation("androidx.media3:media3-ui:1.4.1")
    // Coil 图片
    implementation("io.coil-kt:coil-compose:2.6.0")
    // ZXing 二维码：CAS 扫码授权（夸克/UC 官方 App 扫码）本地生成二维码，凭证不出网
    implementation("com.google.zxing:core:3.5.3")
    // 腾讯云 IM SDK（用户分享广场：直播群实时+身份+禁言底座）
    implementation("com.tencent.imsdk:imsdk-plus:9.1.7834")
    // QuickJS 运行时（LX 音源插件 Step 2/3）：com.whl wrapper + 自带 so，
    // 与已有 com.dokar/libquickjs.so 符号不同、文件名不同，可共存。传递依赖 wrapper-java 含 API。
    implementation("wang.harlon.quickjs:wrapper-android:2.4.0")
    // LX 音源插件宿主桥（Step 3）：OkHttp 代发脚本请求（绕 CORS/统一超时）+ kotlinx.serialization 解析协议 JSON
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.7.3")
    debugImplementation("androidx.compose.ui:ui-tooling")
}

// MO-12 机制闸（S-02 从源头修）：嵌套滚动 infinity max height 崩溃防复发。
// check_scroll.py 此前已建但未接构建，靠人记跑 → v0.7.18 新页 LinkDownloadScreen 漏跑复发。
// 接入编译前置：任何 assembleDebug/Release 都先跑，未登记滚动容器直接 fail 构建，不再靠人记。
val checkScroll = tasks.register("checkScroll") {
    group = "verification"
    description = "MO-12：校验所有 verticalScroll/LazyColumn 已登记安全理由，未登记即失败"
    doLast {
        val script = rootProject.file("scripts/check_scroll.py")
        val pb = ProcessBuilder("python3", script.absolutePath)
        pb.redirectOutput(ProcessBuilder.Redirect.INHERIT)
        pb.redirectError(ProcessBuilder.Redirect.INHERIT)
        val code = pb.start().waitFor()
        if (code != 0) {
            throw GradleException(
                "check_scroll.py 报红：存在未登记的滚动容器（MO-12 无限高崩溃风险），先修再编译"
            )
        }
    }
}
tasks.named("preBuild") { dependsOn(checkScroll) }
