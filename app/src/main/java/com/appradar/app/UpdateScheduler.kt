package com.appradar.app

import android.content.Context
import java.util.Calendar

/**
 * 定时更新调度器
 *
 * App 在前台时，按 8:00 / 18:00 两个时间点触发远程数据版本检查。
 * 网络操作在后台线程执行，避免阻塞主线程。
 */
object UpdateScheduler {
    private const val PREFS_NAME = "starfind_update"
    private const val KEY_LAST_CHECK = "last_check"
    private const val KEY_LOCAL_VERSION = "local_version"
    private const val KEY_AUTO_UPDATE = "auto_update"

    private fun prefs(context: Context) =
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)

    fun schedule(context: Context) {
        if (!prefs(context).getBoolean(KEY_AUTO_UPDATE, true)) return

        val now = Calendar.getInstance()
        val hour = now.get(Calendar.HOUR_OF_DAY)
        val next = Calendar.getInstance().apply {
            when {
                hour < 8 -> set(Calendar.HOUR_OF_DAY, 8)
                hour < 18 -> set(Calendar.HOUR_OF_DAY, 18)
                else -> { add(Calendar.DAY_OF_YEAR, 1); set(Calendar.HOUR_OF_DAY, 8) }
            }
            set(Calendar.MINUTE, 0)
            set(Calendar.SECOND, 0)
            set(Calendar.MILLISECOND, 0)
        }
        val delay = (next.timeInMillis - now.timeInMillis).coerceAtMost(12 * 60 * 60 * 1000L)
        android.os.Handler(android.os.Looper.getMainLooper()).postDelayed({
            checkInBackground(context)
        }, delay)
    }

    private fun checkInBackground(context: Context) {
        Thread {
            checkForUpdate(context)
            android.os.Handler(android.os.Looper.getMainLooper()).postDelayed({
                checkInBackground(context)
            }, 12 * 60 * 60 * 1000L)
        }.start()
    }

    /** 检查远程是否有新版本；网络操作须从后台线程调用 */
    fun checkForUpdate(context: Context): Boolean {
        val p = prefs(context)
        p.edit().putLong(KEY_LAST_CHECK, System.currentTimeMillis()).apply()
        return try {
            val latest = Repository.checkRemote(context) ?: return false
            val localVersion = p.getString(KEY_LOCAL_VERSION, "") ?: ""
            if (latest.version != localVersion) {
                Repository.fetchRemote(context) // 拉取并写入缓存（多源容灾）
                p.edit().putString(KEY_LOCAL_VERSION, latest.version).apply()
                true
            } else false
        } catch (e: Exception) {
            false
        }
    }
}
