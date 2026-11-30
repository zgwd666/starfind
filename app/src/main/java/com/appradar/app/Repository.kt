package com.appradar.app

import android.content.Context
import kotlinx.serialization.json.Json
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import java.util.zip.GZIPInputStream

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
    private const val KEY_LOCAL_VERSION = "local_version"
    /** 数据内容指纹：抓取时间。版本号固定 1.0，只有 updatedAt 能真实反映数据是否换新 */
    private const val KEY_DATA_UPDATED = "data_updated_at"

    /** 内置镜像源，按「数据新鲜度 + 国内可达性」排序；逐个尝试，成功即止。
     *  GitHub Pages 为首选：推送后官方 CDN 自动更新，缓存可靠（jsdelivr 的分支/无分支路径
     *  均存在推送后长期返回旧数据的问题，@commit-hash 才强一致但 APP 无法动态感知）。 */
    private val DEFAULT_SOURCES = listOf(
        "https://zgwd666.github.io/starfind/apps.json",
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

    /** 候选地址：用户自定义优先，但内置镜像始终作为兜底（避免自定义源失效就全盘失败） */
    private fun candidateUrls(context: Context): List<String> {
        val custom = getRemoteUrl(context)
        return if (custom.isNotBlank()) {
            (listOf(custom) + DEFAULT_SOURCES).distinct()
        } else DEFAULT_SOURCES
    }

    /**
     * 本地秒开：只读缓存/assets，绝不访问网络。
     * @return Pair<AppData, Boolean> 数据与是否来自本地缓存（false=assets 内置）
     */
    fun loadLocal(context: Context): Pair<AppData, Boolean> {
        val cacheFile = File(context.cacheDir, CACHE_FILE)
        if (cacheFile.exists()) {
            try {
                val data = json.decodeFromString<AppData>(cacheFile.readText())
                prefs(context).edit()
                    .putString(KEY_LOCAL_VERSION, data.version)
                    .putString(KEY_DATA_UPDATED, data.updatedAt)
                    .apply()
                return data to true
            } catch (e: Exception) {
                cacheFile.delete() // 坏缓存立即清除，避免每次启动重复解码失败
            }
        }
        val raw = context.assets.open("apps.json").bufferedReader().use { it.readText() }
        val data = json.decodeFromString<AppData>(raw)
        prefs(context).edit()
            .putString(KEY_LOCAL_VERSION, data.version)
            .putString(KEY_DATA_UPDATED, data.updatedAt)
            .apply()
        return data to false
    }

    /**
     * 后台拉取云端：逐个尝试镜像源，全部失败返回 null。
     * gzip 压缩后数据 278KB→53KB，超时可放宽到 10s/20s 保证读完。
     */
    fun fetchRemote(context: Context): RemoteResult? {
        for (url in candidateUrls(context)) {
            try {
                val raw = fetch(url)
                val data = json.decodeFromString<AppData>(raw)
                val lastUpdated = prefs(context).getString(KEY_DATA_UPDATED, "") ?: ""
                // 以数据生成时间判断是否换新（version 恒为 1.0，不能作为新旧依据）
                val sameData = lastUpdated == data.updatedAt &&
                    File(context.cacheDir, CACHE_FILE).exists()
                // 内容未变且缓存仍在：跳过 320KB 重复写盘，仅刷新检查时间
                if (!sameData) {
                    cache(context, raw)
                    prefs(context).edit()
                        .putString(KEY_LOCAL_VERSION, data.version)
                        .putString(KEY_DATA_UPDATED, data.updatedAt)
                        .apply()
                }
                prefs(context).edit().putLong(KEY_UPDATED_AT, System.currentTimeMillis()).apply()
                val host = try { URL(url).host } catch (e: Exception) { "云端" }
                return RemoteResult(data, host, raw)
            } catch (e: Exception) {
                // 换下一个源
            }
        }
        return null
    }

    /** 检查远程是否有更新版本（供定时调度使用，不写缓存）。
     *  连同原始 JSON 一起返回，调用方确认有新版本时可直接复用，避免二次下载。 */
    fun checkRemote(context: Context): RemoteResult? {
        for (url in candidateUrls(context)) {
            try {
                val raw = fetch(url)
                val data = json.decodeFromString<AppData>(raw)
                val host = try { URL(url).host } catch (e: Exception) { "云端" }
                return RemoteResult(data, host, raw)
            } catch (e: Exception) { /* 换下一个源 */ }
        }
        return null
    }

    /** 把 checkRemote 已下载的原始数据落盘，不重复请求网络；数据未换新则不写盘 */
    fun applyRemote(context: Context, result: RemoteResult) {
        if (prefs(context).getString(KEY_DATA_UPDATED, "") == result.data.updatedAt) return
        cache(context, result.raw)
        prefs(context).edit()
            .putLong(KEY_UPDATED_AT, System.currentTimeMillis())
            .putString(KEY_LOCAL_VERSION, result.data.version)
            .putString(KEY_DATA_UPDATED, result.data.updatedAt)
            .apply()
    }

    /** 拉取单个地址：gzip 压缩传输（体积 278KB→53KB），解压后返回 JSON 文本 */
    private fun fetch(urlStr: String): String {
        val conn = URL(urlStr).openConnection() as HttpURLConnection
        conn.apply {
            requestMethod = "GET"
            connectTimeout = 10000
            readTimeout = 20000
            setRequestProperty("User-Agent", "StarFind/1.0")
            setRequestProperty("Accept", "application/json")
            setRequestProperty("Accept-Encoding", "gzip")  // 关键：启用 gzip，体积降到 1/5
        }
        try {
            if (conn.responseCode != HttpURLConnection.HTTP_OK) {
                throw RuntimeException("HTTP ${conn.responseCode}")
            }
            val encoding = conn.getHeaderField("Content-Encoding")
            val stream = if ("gzip".equals(encoding, ignoreCase = true))
                GZIPInputStream(conn.inputStream)
            else
                conn.inputStream
            return stream.bufferedReader().use { it.readText() }
        } finally {
            conn.disconnect()
        }
    }

    /** 原子写缓存：纯 Java IO，同目录临时文件 rename，minSdk 24 全兼容。
     *  @Synchronized 防止并发刷新交叉写；renameTo 失败时回退直接写。 */
    @Synchronized
    private fun cache(context: Context, raw: String) {
        val target = File(context.cacheDir, CACHE_FILE)
        val tmp = File(context.cacheDir, "$CACHE_FILE.tmp")
        try {
            tmp.writeText(raw)
            if (!tmp.renameTo(target)) {
                target.writeText(raw)
                tmp.delete()
            }
        } catch (e: Exception) { /* 缓存写入失败不影响主流程 */ }
    }
}
