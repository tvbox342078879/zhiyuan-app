package com.netdisk.app.ui

import android.content.Intent
import android.graphics.Color
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.util.TypedValue
import android.view.Gravity
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import com.netdisk.app.R

/**
 * 启动页（开屏）：打开 App 先显示 i安 品牌 logo + 标语，约 1.5s 后进入主界面让它可见。
 *
 * 设计取舍（B-08/S-11）：
 * - 纯 View 实现，不引 Compose/新依赖、不碰 MainActivity 的 7931 行业务；
 * - MAIN/LAUNCHER 入口从 MainActivity 迁移到本页，分享 SEND intent-filter 仍留在 MainActivity，
 *   「分享到 i安」直接进主界面、不经过开屏，行为不变；
 * - 返回键可跳过开屏；noHistory + finish 保证栈里只留 MainActivity，返回即退出 App。
 */
class SplashActivity : ComponentActivity() {

    private val handler = Handler(Looper.getMainLooper())
    private val goMain = Runnable {
        startActivity(Intent(this@SplashActivity, MainActivity::class.java))
        overridePendingTransition(android.R.anim.fade_in, android.R.anim.fade_out)
        finish()
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(buildSplashView())
        // 返回键跳过开屏：撤掉待跳转回调再退出，避免 finish 后仍拉起主界面
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                handler.removeCallbacks(goMain)
                finish()
            }
        })
        handler.postDelayed(goMain, SPLASH_MS)
    }

    private fun buildSplashView(): LinearLayout {
        fun px(dp: Float) = TypedValue.applyDimension(
            TypedValue.COMPLEX_UNIT_DIP, dp, resources.displayMetrics
        ).toInt()
        return LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            setBackgroundColor(Color.WHITE)
            addView(ImageView(context).apply {
                setImageResource(R.drawable.ian_splash_logo)
                adjustViewBounds = true
                contentDescription = "i安"
            }, LinearLayout.LayoutParams(px(220f), px(220f)))
            addView(TextView(context).apply {
                text = "i安"
                setTextSize(TypedValue.COMPLEX_UNIT_DIP, 30f)
                setTextColor(Color.rgb(232, 85, 47))
                gravity = Gravity.CENTER
                setPadding(0, px(16f), 0, 0)
            }, LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT
            ))
            addView(TextView(context).apply {
                text = "有爱 · 更安全"
                setTextSize(TypedValue.COMPLEX_UNIT_DIP, 15f)
                setTextColor(Color.rgb(120, 120, 120))
                gravity = Gravity.CENTER
                setPadding(0, px(8f), 0, 0)
            }, LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT
            ))
        }
    }

    override fun onDestroy() {
        handler.removeCallbacks(goMain)
        super.onDestroy()
    }

    private companion object {
        const val SPLASH_MS = 1500L
    }
}
