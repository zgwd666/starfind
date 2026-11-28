package com.appradar.app

import android.content.Context
import android.content.Intent
import android.content.SharedPreferences
import android.os.Build
import java.util.Calendar

/**
 * 定时更新调度器
 *
 * 设计说明：
 * APK 内数据为静态打包，真正的「云端更新」需要后端 API。
 * 本实现采用务实方案：
 * 1. 每天 8:00 / 18:00 通过 AlarmManager 触发检查更新
 * 2. 检查逻辑对比本地数据版本与预置远程地址（可配置）
 * 3. 无远程源时更新本地检查时间戳，提示用户数据状态
 * 4. 用户可通过顶部刷新按钮随时重新加载
 *
 * 后续接入云端 API 时，只需修改 checkForUpdate 中的网络请求部分。
 */
object UpdateScheduler {

    private const val PREFS_NAME = "starfind_update"
    private const val KEY_LAST_CHECK = "last_check"
    private const val KEY_AUTO_UPDATE = "auto_update"
    private const val KEY_REMOTE_URL = "remote_url"
    private const val KEY_LOCAL_VERSION = "local_version"
    private const val ACTION_CHECK = "com.appradar.app.CHECK_UPDATE"
    private const val REQUEST_CODE = 1001

    private fun prefs(context: Context): SharedPreferences =
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)

    fun schedule(context: Context) {
        val p = prefs(context)
        if (!p.getBoolean(KEY_AUTO_UPDATE, true)) return

        // 计算下一次 8:00 或 18:00
        val now = Calendar.getInstance()
        val next = Calendar.getInstance().apply {
            val hour = now.get(Calendar.HOUR_OF_DAY)
            when {
                hour < 8 -> set(Calendar.HOUR_OF_DAY, 8)
                hour < 18 -> set(Calendar.HOUR_OF_DAY, 18)
                else -> { add(Calendar.DAY_OF_YEAR, 1); set(Calendar.HOUR_OF_DAY, 8) }
            }
            set(Calendar.MINUTE, 0)
            set(Calendar.SECOND, 0)
            set(Calendar.MILLISECOND, 0)
        }
        val delay = next.timeInMillis - now.timeInMillis
        // 单次定时检查（前台时通过协程切后台线程，避免主线程网络请求）
        android.os.Handler(android.os.Looper.getMainLooper()).postDelayed({
            checkInBackground(context)
        }, delay.coerceAtMost(12 * 60 * 60 * 1000L))
    }

    private fun checkInBackground(context: Context) {
        Thread {
            checkForUpdate(context)
            // 12 小时后再检查一次
            android.os.Handler(android.os.Looper.getMainLooper()).postDelayed({
                checkInBackground(context)
            }, 12 * 60 * 60 * 1000L)
        }.start()
    }

    /**
     * 检查更新：真正拉取远程 JSON 并对比版本
     * 网络操作请从后台线程调用
     * @return 是否拉取到新版本
     */
    fun checkForUpdate(context: Context): Boolean {
        val p = prefs(context)
        p.edit().putLong(KEY_LAST_CHECK, System.currentTimeMillis()).apply()
        val remoteUrl = p.getString(KEY_REMOTE_URL, "")
        if (remoteUrl.isNullOrBlank()) return false
        return try {
            val latest = Repository.checkRemote(context) ?: return false
            val localVersion = p.getString(KEY_LOCAL_VERSION, "") ?: ""
            if (latest.version != localVersion) {
                // 有新版本，触发一次完整加载（Repository.load 会写缓存）
                Repository.load(context)
                p.edit().putString(KEY_LOCAL_VERSION, latest.version).apply()
                true
            } else false
        } catch (e: Exception) {
            false
        }
    }

    fun markVersion(context: Context, version: String) {
        prefs(context).edit().putString(KEY_LOCAL_VERSION, version).apply()
    }

    fun getLastCheck(context: Context): Long = prefs(context).getLong(KEY_LAST_CHECK, 0L)

    fun setAutoUpdate(context: Context, enabled: Boolean) {
        prefs(context).edit().putBoolean(KEY_AUTO_UPDATE, enabled).apply()
    }

    fun setRemoteUrl(context: Context, url: String) {
        prefs(context).edit().putString(KEY_REMOTE_URL, url).apply()
    }

    fun getRemoteUrl(context: Context): String = prefs(context).getString(KEY_REMOTE_URL, "") ?: ""

    fun isAutoUpdateEnabled(context: Context): Boolean = prefs(context).getBoolean(KEY_AUTO_UPDATE, true)
}
