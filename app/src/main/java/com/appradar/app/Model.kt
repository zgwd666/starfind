package com.appradar.app

import kotlinx.serialization.Serializable

@Serializable
data class Source(
    val platform: String,
    val name: String,
    val url: String,
)

@Serializable
data class AppItem(
    val id: String,
    val name: String,
    val icon: String = "",
    val iconLetter: String = "",
    val categoryId: String,
    val category: String,
    val subCategory: String = "",
    val core: String,
    val description: String = "",
    // 海外应用英文原文（v0.7 新增）：原名/英文简介/英文描述，中文为翻译
    val originalName: String = "",
    val originalCore: String = "",
    val originalDescription: String = "",
    val highlights: List<String> = emptyList(),
    val downloadUrl: String,
    val source: Source,
    val region: String = "domestic",
    val period: String = "daily",
    val rank: Int = 0,
    val metric: String = "",
    val translated: Boolean = false,
    val badges: List<String> = emptyList(),
)

@Serializable
data class Category(
    val id: String,
    val name: String,
    val emoji: String,
)

@Serializable
data class Period(
    val id: String,
    val name: String,
    val desc: String,
)

@Serializable
data class ReportPick(
    val name: String,
    val core: String,
    val badges: List<String> = emptyList(),
    val source: String = "",
    val rank: Int = 0,
    val subCategory: String = "",
    val highlights: List<String> = emptyList(),
)

@Serializable
data class StatItem(
    val label: String,
    val value: String,
)

@Serializable
data class Takeaway(
    val emoji: String,
    val title: String,
    val desc: String,
)

@Serializable
data class CategoryTrend(
    val name: String,
    val count: Int,
    val pct: Int,
)

@Serializable
data class ReportSection(
    val title: String,
    val subtitle: String = "",
    val picks: List<ReportPick> = emptyList(),
    val insight: String = "",
    val stats: List<StatItem> = emptyList(),
    val takeaways: List<Takeaway> = emptyList(),
    val categoryTrend: List<CategoryTrend> = emptyList(),
    val rising: List<ReportPick> = emptyList(),
)

@Serializable
data class ReportSummary(
    val total: Int = 0,
    val domestic: Int = 0,
    val overseas: Int = 0,
    val sources: Int = 0,
    val categories: Int = 0,
)

@Serializable
data class DataSource(
    val name: String,
    val count: Int,
)

@Serializable
data class Reports(
    val generatedAt: String = "",
    val summary: ReportSummary = ReportSummary(),
    val dataSources: List<DataSource> = emptyList(),
    val globalInsights: List<String> = emptyList(),
    val keywords: List<String> = emptyList(), // 全局高频关键词，报告页展示
    val daily: ReportSection = ReportSection(""),
    val weekly: ReportSection = ReportSection(""),
    val monthly: ReportSection = ReportSection(""),
    val yearly: ReportSection = ReportSection(""),
)

@Serializable
data class AppData(
    val version: String = "0.4",
    val updatedAt: String,
    val appName: String = "星探 StarFind",
    val categories: List<Category>,
    val subcategories: List<String> = emptyList(),
    val periods: List<Period>,
    val apps: List<AppItem>,
    val reports: Reports? = null,
)
