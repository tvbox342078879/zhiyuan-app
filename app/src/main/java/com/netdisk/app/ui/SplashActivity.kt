package com.netdisk.app.ui

import android.app.AlertDialog
import android.content.Intent
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.widget.ImageView
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import androidx.appcompat.app.AlertDialog
import com.netdisk.app.R
import com.netdisk.app.control.ShellGuard

/**
 * 启动页（开屏）：整图铺满显示 i安 品牌开屏（资料库方案二：粉底白盾 + i安 + 有爱·又安全），约 1.5s 后进入主界面。
 *
 * 设计取舍（B-08/S-11）：
 * - 素材来自资料库品牌包 App启动页Splash-1024x1536.png（方案二，用户已确认），CENTER_CROP 铺满任意屏幕比例；
 * - 纯 View 实现，不引 Compose/新依赖、不碰 MainActivity 的 7931 行业务；
 * - MAIN/LAUNCHER 入口从 MainActivity 迁移到本页，分享 SEND intent-filter 仍留在 MainActivity，
 *   「分享到 i安」直接进主界面、不经过开屏，行为不变；
 * - 返回键可跳过开屏；noHistory + finish 保证栈里只留 MainActivity，返回即退出 App。
 */
class SplashActivity : ComponentActivity() {

    private val handler = Handler(Looper.getMainLooper())
    private val goMain = Runnable {
        // C53 壳验签：签名指纹/版本/dex 任一不符即锁在开屏，不进主界面（fail-closed）。
        val gate = ShellGuard.verifyIntegrity(this@SplashActivity)
        if (!gate.ok) {
            AlertDialog.Builder(this@SplashActivity)
                .setTitle("安全校验未通过")
                .setMessage("应用完整性校验失败（${gate.reason}）。请从官方渠道重新安装，勿使用修改版。")
                .setCancelable(false)
                .setPositiveButton("退出") { _, _ -> finish() }
                .show()
            return@Runnable
        }
        startActivity(Intent(this@SplashActivity, MainActivity::class.java))
        overridePendingTransition(android.R.anim.fade_in, android.R.anim.fade_out)
        finish()
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(ImageView(this).apply {
            setImageResource(R.drawable.ian_splash_bg)
            scaleType = ImageView.ScaleType.CENTER_CROP
            contentDescription = "i安"
        })
        // 返回键跳过开屏：撤掉待跳转回调再退出，避免 finish 后仍拉起主界面
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                handler.removeCallbacks(goMain)
                finish()
            }
        })
        handler.postDelayed(goMain, SPLASH_MS)
    }

    override fun onDestroy() {
        handler.removeCallbacks(goMain)
        super.onDestroy()
    }

    private companion object {
        const val SPLASH_MS = 1500L
    }
}
