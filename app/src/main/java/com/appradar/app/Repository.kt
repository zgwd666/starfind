package com.appradar.app

import android.content.Context
import kotlinx.serialization.json.Json
import java.io.File
import java.net.HttpURLConnection
import java.net.URL

/**
 * 数据仓库：本地秒开 + 后台云端更新
 *
 * 设计要点（v0.6）：
 * 1. 本地优先：启动时立即从缓存/assets 读出数据，界面秒开，不等待网络。
 * 2. 后台更新：云端拉取在后台进行，成功后替换数据并写缓存。
 * 3. 多源容灾：raw 在国内常不可达，内置 jsdelivr/fastly 镜像自动切换。
 * 4. 用户可在「☁️ 设置」中自定义数据源地址（优先于内置源）。
 */
object Repository {
    private val json = Json { ignoreUnknownKeys = true; isLenient = true }
    private const val CACHE_FILE = "apps_cache.json"
    private const val PREFS = "starfind_update"
    private const val KEY_REMOTE_URL = "remote_url"
    private const val KEY_UPDATED_AT = "remote_updated_at"

    /** 内置镜像源，按国内可达性排序；逐个尝试，成功即止。
     *  注意：不用 @main 分支标签——jsdelivr 对 @main 缓存顽固，推送后长期返回旧数据。
     *  无分支路径走默认分支，缓存随推送正常刷新。 */
    private val DEFAULT_SOURCES = listOf(
        "https://cdn.jsdelivr.net/gh/zgwd666/starfind/docs/apps.json",
        "https://cdn.jsdelivr.net/gh/zgwd666/starfind@main/docs/apps.json",
        "https://raw.githubusercontent.com/zgwd666/starfind/main/docs/apps.json",
    )

    data class RemoteResult(val data: AppData, val host: String, val raw: String)

    private fun prefs(context: Context) =
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

    fun getRemoteUrl(context: Context): String =
        prefs(context).getString(KEY_REMOTE_URL, "") ?: ""

    fun setRemoteUrl(context: Context, url: String) {
        prefs(context).edit().putString(KEY_REMOTE_URL, url).apply()
    }

    /** 云端拉取成功的时间（本地时间毫秒），用于顶部栏展示 */
    fun getRemoteUpdatedAt(context: Context): Long =
        prefs(context).getLong(KEY_UPDATED_AT, 0L)

    /** 候选地址：用户自定义优先，否则内置镜像列表 */
    private fun candidateUrls(context: Context): List<String> {
        val custom = getRemoteUrl(context)
        return if (custom.isNotBlank()) listOf(custom) else DEFAULT_SOURCES
    }

    /**
     * 本地秒开：只读缓存/assets，绝不访问网络。
     * @return Pair<AppData, Boolean> 数据与是否来自本地缓存（false=assets 内置）
     */
    fun loadLocal(context: Context): Pair<AppData, Boolean> {
        val cacheFile = File(context.cacheDir, CACHE_FILE)
        if (cacheFile.exists()) {
            try {
                return json.decodeFromString<AppData>(cacheFile.readText()) to true
            } catch (e: Exception) { /* 缓存损坏，降级 assets */ }
        }
        val raw = context.assets.open("apps.json").bufferedReader().use { it.readText() }
        return json.decodeFromString<AppData>(raw) to false
    }

    /**
     * 后台拉取云端：逐个尝试镜像源，全部失败返回 null。
     * 超时收紧到 6s/8s，避免单个不可达源长时间阻塞。
     */
    fun fetchRemote(context: Context): RemoteResult? {
        for (url in candidateUrls(context)) {
            try {
                val raw = fetch(url, 6000, 8000)
                val data = json.decodeFromString<AppData>(raw)
                cache(context, raw)
                prefs(context).edit().putLong(KEY_UPDATED_AT, System.currentTimeMillis()).apply()
                val host = try { URL(url).host } catch (e: Exception) { "云端" }
                return RemoteResult(data, host, raw)
            } catch (e: Exception) {
                // 换下一个源
            }
        }
        return null
    }

    /** 检查远程是否有更新版本（供定时调度使用，不写缓存） */
    fun checkRemote(context: Context): AppData? {
        for (url in candidateUrls(context)) {
            try {
                return json.decodeFromString(fetch(url, 6000, 8000))
            } catch (e: Exception) { /* 换下一个源 */ }
        }
        return null
    }

    private fun fetch(urlStr: String, connectTimeout: Int, readTimeout: Int): String {
        val conn = URL(urlStr).openConnection() as HttpURLConnection
        conn.apply {
            requestMethod = "GET"
            this.connectTimeout = connectTimeout
            this.readTimeout = readTimeout
            setRequestProperty("User-Agent", "StarFind/0.7")
            setRequestProperty("Accept", "application/json")
        }
        try {
            if (conn.responseCode != HttpURLConnection.HTTP_OK) {
                throw RuntimeException("HTTP ${conn.responseCode}")
            }
            return conn.inputStream.bufferedReader().use { it.readText() }
        } finally {
            conn.disconnect()
        }
    }

    private fun cache(context: Context, raw: String) {
        try {
            File(context.cacheDir, CACHE_FILE).writeText(raw)
        } catch (e: Exception) { /* 缓存写入失败不影响主流程 */ }
    }
}
