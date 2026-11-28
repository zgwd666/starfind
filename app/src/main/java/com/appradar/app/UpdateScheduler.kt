package com.appradar.app

import android.content.Context
import java.util.Calendar
import java.util.concurrent.atomic.AtomicBoolean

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
    // 进程内单例标志：避免旋转屏幕/重复进入页面累积多条定时循环链
    private val scheduled = AtomicBoolean(false)

    private fun prefs(context: Context) =
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)

    /** 距离下一个 8:00 或 18:00 的毫秒数（首检与递归共用，避免漂移） */
    private fun delayToNextSlot(now: Calendar): Long {
        val next = Calendar.getInstance().apply {
            timeInMillis = now.timeInMillis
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
        return next.timeInMillis - now.timeInMillis
    }

    fun schedule(context: Context) {
        val appContext = context.applicationContext // 持有应用上下文，不泄漏 Activity
        if (!prefs(appContext).getBoolean(KEY_AUTO_UPDATE, true)) return
        if (!scheduled.compareAndSet(false, true)) return // 已调度则不重复注册

        val delay = delayToNextSlot(Calendar.getInstance())
        android.os.Handler(android.os.Looper.getMainLooper()).postDelayed({
            checkInBackground(appContext)
        }, delay)
    }

    private fun checkInBackground(context: Context) {
        Thread {
            checkForUpdate(context)
            val delay = delayToNextSlot(Calendar.getInstance())
            android.os.Handler(android.os.Looper.getMainLooper()).postDelayed({
                checkInBackground(context)
            }, delay)
        }.start()
    }

    /** 检查远程是否有新版本；网络操作须从后台线程调用 */
    fun checkForUpdate(context: Context): Boolean {
        val p = prefs(context)
        p.edit().putLong(KEY_LAST_CHECK, System.currentTimeMillis()).apply()
        return try {
            val latest = Repository.checkRemote(context) ?: return false
            val localVersion = p.getString(KEY_LOCAL_VERSION, "") ?: ""
            if (latest.data.version != localVersion) {
                Repository.applyRemote(context, latest) // 复用已下载的原始数据，不二次请求
                p.edit().putString(KEY_LOCAL_VERSION, latest.data.version).apply()
                true
            } else false
        } catch (e: Exception) {
            false
        }
    }
}
