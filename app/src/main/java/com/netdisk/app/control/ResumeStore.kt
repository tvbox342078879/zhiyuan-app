package com.netdisk.app.control

import android.content.Context

/**
 * B5 断点续听（MASTER §4 B5）：落 lastTrack(name)+positionMs，进页提示继续、起播 seekTo。
 * 用 SharedPreferences（进程被杀仍可恢复，判据 c）；只存标识与进度，不存 url/cookie/凭证。
 */
object ResumeStore {
    private const val PREF = "resume_pref"
    private const val K_NAME = "last_track"
    private const val K_POS = "position_ms"
    private const val K_ARTIST = "last_artist"

    data class Resume(val name: String, val artist: String, val positionMs: Long)

    fun save(ctx: Context, name: String, artist: String, positionMs: Long) {
        if (name.isBlank() || positionMs < 0L) return
        ctx.getSharedPreferences(PREF, Context.MODE_PRIVATE).edit()
            .putString(K_NAME, name)
            .putString(K_ARTIST, artist)
            .putLong(K_POS, positionMs)
            .apply()
    }

    fun load(ctx: Context): Resume? {
        val sp = ctx.getSharedPreferences(PREF, Context.MODE_PRIVATE)
        val name = sp.getString(K_NAME, "") ?: ""
        return if (name.isBlank()) null
        else Resume(name, sp.getString(K_ARTIST, "") ?: "", sp.getLong(K_POS, 0L))
    }

    fun clear(ctx: Context) {
        ctx.getSharedPreferences(PREF, Context.MODE_PRIVATE).edit().clear().apply()
    }
}
