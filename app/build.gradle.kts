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

    // 签名真源（S-02 机制根治，2026-12-08 换私有 key）：私钥出库、落本机 0600 安全目录，
    // 不进版本库——否则任何人 clone 到 keystore 即可用同款私钥重签，壳签名指纹校验形同虚设。
    // 密码运行时从本机 0600 文件读（B-05：不写进版本库/不回显）。
    // fail-closed：私有 key 缺失直接构建失败，严禁回退到公开 debug key。
    signingConfigs {
        getByName("debug") {
            val keyDir = File(System.getProperty("user.home"), ".codebuddy/security/irelease-key")
            val ksFile = File(keyDir, "irelease.jks")
            if (!ksFile.isFile) error("缺私有签名密钥 $ksFile——禁止回退到公开 debug key（C53 壳验签前提）")
            storeFile = ksFile
            storePassword = File(keyDir, "store.pass").readText().trim()
            keyAlias = "irelease"
            keyPassword = File(keyDir, "key.pass").readText().trim()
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
        // C53 壳验签：期望签名指纹编译期从本机私有 key 算，源码不硬编码（换 key 自动同步）。
        // keytool 输出 SHA256: xx:xx... 去冒号转小写即 apksigner 的证书摘要。
        val certFp = providers.exec {
            commandLine("keytool", "-list", "-v", "-keystore",
                File(System.getProperty("user.home"), ".codebuddy/security/irelease-key/irelease.jks").absolutePath,
                "-storepass", File(System.getProperty("user.home"), ".codebuddy/security/irelease-key/store.pass").readText().trim())
        }.standardOutput.asText.get().let { out ->
            Regex("SHA256:\\s*([0-9A-Fa-f:]{40,})").find(out)?.groupValues?.get(1)?.replace(":", "")?.lowercase() ?: ""
        }
        if (certFp.isEmpty()) error("C53 无法从私有 key 读取证书指纹")
        buildConfigField("String", "EXPECTED_CERT_FP", "\"$certFp\"")
        ndk {
            abiFilters += listOf("arm64-v8a", "armeabi-v7a")
        }
    }

    buildTypes {
        release {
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

dependencies {
    implementation(platform("androidx.compose:compose-bom:2024.09.00"))
    implementation("androidx.activity:activity-compose:1.9.2")
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.navigation:navigation-compose:2.7.7")
    // ExoPlayer / Media3 视频音频播放
    implementation("androidx.media3:media3-exoplayer:1.4.1")
    implementation("androidx.media3:media3-exoplayer-hls:1.4.1")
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
