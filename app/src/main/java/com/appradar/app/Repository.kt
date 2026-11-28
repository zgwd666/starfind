package com.appradar.app

import android.content.Context
import kotlinx.serialization.json.Json
import java.io.File
import java.net.HttpURLConnection
import java.net.URL

/**
 * 数据仓库：远程优先 → 本地缓存 → assets 内置 三级降级
 *
 * 云端数据源（GitHub Pages / raw）由 RemoteConfig 配置，未在 APP 内硬编码密钥。
 * 用户可通过「设置数据源」填入自己的 JSON 地址。
 */
object Repository {
    private val json = Json { ignoreUnknownKeys = true; isLenient = true }
    private const val CACHE_FILE = "apps_cache.json"

    /** 从 SharedPreferences 读取用户配置的数据源 URL */
    fun getRemoteUrl(context: Context): String =
        context.getSharedPreferences("starfind_update", Context.MODE_PRIVATE)
            .getString("remote_url", "") ?: ""

    fun setRemoteUrl(context: Context, url: String) {
        context.getSharedPreferences("starfind_update", Context.MODE_PRIVATE)
            .edit().putString("remote_url", url).apply()
    }

    /**
     * 加载数据：优先远程最新，失败则用本地缓存，再失败用 assets
     * @return Pair<AppData, Boolean> 数据与是否来自网络
     */
    fun load(context: Context): Pair<AppData, Boolean> {
        val remoteUrl = getRemoteUrl(context)
        if (remoteUrl.isNotBlank()) {
            try {
                val remote = fetch(remoteUrl)
                val data = json.decodeFromString<AppData>(remote)
                cache(context, remote) // 更新本地缓存
                return data to true
            } catch (e: Exception) {
                // 远程失败，降级
            }
        }
        // 本地缓存
        val cacheFile = File(context.cacheDir, CACHE_FILE)
        if (cacheFile.exists()) {
            try {
                return json.decodeFromString<AppData>(cacheFile.readText()) to false
            } catch (e: Exception) { /* 缓存损坏，继续降级 */ }
        }
        // assets 内置
        val raw = context.assets.open("apps.json").bufferedReader().use { it.readText() }
        return json.decodeFromString<AppData>(raw) to false
    }

    /** 仅加载内置数据（首次或明确重置时用） */
    fun loadBundled(context: Context): AppData {
        val raw = context.assets.open("apps.json").bufferedReader().use { it.readText() }
        return json.decodeFromString(raw)
    }

    /** 检查远程是否有更新版本，返回最新数据（不写缓存） */
    fun checkRemote(context: Context): AppData? {
        val remoteUrl = getRemoteUrl(context)
        if (remoteUrl.isBlank()) return null
        return try {
            json.decodeFromString(fetch(remoteUrl))
        } catch (e: Exception) {
            null
        }
    }

    private fun fetch(urlStr: String): String {
        val conn = URL(urlStr).openConnection() as HttpURLConnection
        conn.apply {
            requestMethod = "GET"
            connectTimeout = 8000
            readTimeout = 12000
            setRequestProperty("User-Agent", "StarFind/0.4")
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
