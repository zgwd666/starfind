package com.appradar.app

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.widget.Toast
import androidx.activity.ComponentActivity
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import androidx.compose.material.icons.filled.CloudDownload
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.*
import androidx.compose.runtime.*
import kotlinx.coroutines.launch
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import coil.compose.AsyncImage
import coil.request.ImageRequest
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** "2026-11-30 14:50" -> "11-30 14:50"，状态栏只展示有信息量的部分 */
private fun shortStamp(s: String): String = if (s.length >= 16) s.substring(5) else s

private val Brand = Color(0xFF6366F1)
private val BrandDeep = Color(0xFF8B5CF6)
private val Bg = Color(0xFFF6F7FB)
private val TextMain = Color(0xFF1E293B)
private val TextSub = Color(0xFF64748B)
private val TextFaint = Color(0xFF94A3B8)

/** 海外应用优先展示英文原名，其余情况展示中文名 */
fun AppItem.displayTitle(): String =
    if (region == "overseas" && originalName.isNotBlank()) originalName else name

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme(colorScheme = lightColorScheme(primary = Brand, background = Bg)) {
                Surface(modifier = Modifier.fillMaxSize(), color = Bg) {
                    StarFindApp()
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun StarFindApp() {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val listState = rememberLazyListState() // 提升列表状态：从详情返回时保留滚动位置
    // 记录上次筛选组合：离树返回时 filterKey 不变，不再重置滚动位置
    var lastFilterKey by remember { mutableStateOf("") }
    // 数据状态：用 mutableState 持有，刷新时重新加载
    var data by remember { mutableStateOf<AppData?>(null) }
    var isRefreshing by remember { mutableStateOf(false) }
    var loadError by remember { mutableStateOf(false) }
    var fromNetwork by remember { mutableStateOf(false) }
    var showSourceDialog by remember { mutableStateOf(false) }
    // 数据源状态标签：本地秒开时立即显示，云端更新后刷新为云端时间
    var dataStatus by remember { mutableStateOf("") }

    /** ① 本地秒开：只读缓存/assets，立即显示，绝不等网络 */
    suspend fun loadLocal() {
        val result = withContext(Dispatchers.IO) {
            try { Repository.loadLocal(context) } catch (e: Exception) { null }
        }
        if (result != null) {
            data = result.first
            fromNetwork = false
            dataStatus = if (result.second)
                "本地缓存 · ${shortStamp(result.first.updatedAt)}"
            else
                "内置数据 · ${shortStamp(result.first.updatedAt)}"
            loadError = false
        } else {
            loadError = true
        }
    }

    /** ② 后台云端更新：多源容灾拉取，成功则替换数据；manual=手动刷新给反馈 */
    suspend fun loadRemote(manual: Boolean = false) {
        if (isRefreshing) return // 防抖：刷新中忽略后续触发，避免并发写缓存
        isRefreshing = true
        val result = withContext(Dispatchers.IO) {
            try { Repository.fetchRemote(context) } catch (e: Exception) { null }
        }
        isRefreshing = false
        if (result != null) {
            data = result.data
            fromNetwork = true
            dataStatus = "云端 · ${shortStamp(result.data.updatedAt)}"
            if (manual) Toast.makeText(context, "✅ 云端数据 ${result.data.updatedAt}", Toast.LENGTH_SHORT).show()
        } else if (manual) {
            Toast.makeText(context, "⚠️ 云端暂不可用，当前显示本地数据", Toast.LENGTH_SHORT).show()
        }
    }

    LaunchedEffect(Unit) {
        loadLocal()                 // 秒开：先显示本地数据
        loadRemote(manual = false)  // 后台静默更新，不打断用户
        UpdateScheduler.schedule(context.applicationContext)
    }

    var region by remember { mutableStateOf("domestic") }
    var period by remember { mutableStateOf("daily") }
    var selectedCategory by remember { mutableStateOf("") }
    var selectedSubcat by remember { mutableStateOf("") }
    var query by remember { mutableStateOf("") }
    var detailApp by remember { mutableStateOf<AppItem?>(null) }
    var currentTab by remember { mutableStateOf(0) } // 0=榜单 1=报告

    // 数据加载后初始化分类
    LaunchedEffect(data) {
        data?.let {
            if (selectedCategory.isEmpty()) selectedCategory = it.categories.firstOrNull()?.id ?: ""
        }
    }

    // 返回键：详情页返回列表，否则退出
    BackHandler(enabled = detailApp != null) {
        detailApp = null
    }

    if (data == null) {
        Box(Modifier.fillMaxSize(), Alignment.Center) {
            if (loadError) {
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Text("数据加载失败", color = TextSub)
                    Spacer(Modifier.height(12.dp))
                    Button(onClick = { scope.launch { loadLocal(); loadRemote(manual = true) } }) { Text("重试") }
                }
            } else {
                CircularProgressIndicator(color = Brand)
            }
        }
        return
    }

    val appData = data!!

    if (detailApp != null) {
        DetailScreen(app = detailApp!!, onBack = { detailApp = null })
        return
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("✦", fontSize = 22.sp, color = Brand)
                        Spacer(Modifier.width(6.dp))
                        Text(appData.appName, fontWeight = FontWeight.Bold, color = TextMain, fontSize = 18.sp)
                    }
                },
                actions = {
                    if (dataStatus.isNotBlank()) {
                        Text(if (isRefreshing) "更新中…" else dataStatus, fontSize = 10.sp,
                            color = if (fromNetwork) Brand else TextFaint,
                            modifier = Modifier.padding(end = 4.dp))
                    }
                    IconButton(onClick = { showSourceDialog = true }) {
                        Icon(Icons.Default.CloudDownload, contentDescription = "数据源", tint = Brand)
                    }
                    IconButton(
                        onClick = { scope.launch { loadRemote(manual = true) } },
                        enabled = !isRefreshing, // 刷新中禁用按钮，杜绝连点并发
                    ) {
                        Icon(Icons.Default.Refresh, contentDescription = "刷新", tint = Brand)
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = Color.White),
            )
        },
        bottomBar = {
            NavigationBar(containerColor = Color.White) {
                NavigationBarItem(
                    selected = currentTab == 0,
                    onClick = { currentTab = 0 },
                    icon = { Text("🏆", fontSize = 18.sp) },
                    label = { Text("榜单") },
                    colors = NavigationBarItemDefaults.colors(selectedIconColor = Brand, indicatorColor = Brand.copy(0.1f)),
                )
                NavigationBarItem(
                    selected = currentTab == 1,
                    onClick = { currentTab = 1 },
                    icon = { Text("📰", fontSize = 18.sp) },
                    label = { Text("报告") },
                    colors = NavigationBarItemDefaults.colors(selectedIconColor = Brand, indicatorColor = Brand.copy(0.1f)),
                )
            }
        },
    ) { padding ->
        if (currentTab == 1) {
            ReportsScreen(
                modifier = Modifier.padding(padding),
                reports = appData.reports, onBackToList = { currentTab = 0 }
            )
        } else {
            LeaderboardContent(
                modifier = Modifier.padding(padding),
                listState = listState,
                lastFilterKey = lastFilterKey,
                onFilterKeyChange = { lastFilterKey = it },
                data = appData, region = region, period = period,
                selectedCategory = selectedCategory, selectedSubcat = selectedSubcat,
                query = query,
                onRegionChange = { region = it; selectedCategory = if (it == "overseas") "overseas" else appData.categories.firstOrNull()?.id ?: ""; selectedSubcat = "" },
                onPeriodChange = { period = it },
                onCategoryChange = { selectedCategory = it },
                onSubcatChange = { selectedSubcat = it },
                onQueryChange = { query = it },
                onAppClick = { detailApp = it },
            )
        }
    }

    // 数据源设置对话框
    if (showSourceDialog) {
        SourceDialog(
            currentUrl = Repository.getRemoteUrl(context),
            onDismiss = { showSourceDialog = false },
            onSave = { url ->
                Repository.setRemoteUrl(context, url)
                showSourceDialog = false
                scope.launch { loadRemote(manual = true) }
            }
        )
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SourceDialog(currentUrl: String, onDismiss: () -> Unit, onSave: (String) -> Unit) {
    var url by remember { mutableStateOf(currentUrl) }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("云端数据源", fontWeight = FontWeight.Bold) },
        text = {
            Column {
                Text("填入 JSON 数据地址（GitHub Pages / raw），APP 将自动拉取最新榜单。留空则使用内置数据。",
                    fontSize = 12.sp, color = TextSub)
                Spacer(Modifier.height(10.dp))
                OutlinedTextField(
                    value = url, onValueChange = { url = it },
                    modifier = Modifier.fillMaxWidth(),
                    placeholder = { Text("https://你的仓库/apps.json", fontSize = 11.sp) },
                    singleLine = true, shape = RoundedCornerShape(10.dp),
                )
                Spacer(Modifier.height(8.dp))
                Text("示例：https://username.github.io/starfind/apps.json",
                    fontSize = 10.sp, color = TextFaint)
            }
        },
        confirmButton = { TextButton(onClick = { onSave(url.trim()) }) { Text("保存并刷新") } },
        dismissButton = { TextButton(onClick = onDismiss) { Text("取消") } },
    )
}

@Composable
fun LeaderboardContent(
    modifier: Modifier = Modifier,
    listState: LazyListState,
    lastFilterKey: String, onFilterKeyChange: (String) -> Unit,
    data: AppData, region: String, period: String, selectedCategory: String, selectedSubcat: String, query: String,
    onRegionChange: (String) -> Unit, onPeriodChange: (String) -> Unit, onCategoryChange: (String) -> Unit,
    onSubcatChange: (String) -> Unit, onQueryChange: (String) -> Unit, onAppClick: (AppItem) -> Unit,
) {
    // 只保留有数据的筛选维度，避免点到空白分类/周期
    val availablePeriods = data.apps.filter {
        it.region == region && (region == "overseas" || it.categoryId == selectedCategory)
    }.map { it.period }.toSet()
    val showPeriodSelector = region == "overseas" || availablePeriods.size > 1
    val effectivePeriod = if (!showPeriodSelector && availablePeriods.size == 1)
        availablePeriods.first() else period
    val visibleCategories = data.categories.filter { cat ->
        cat.id != "overseas" && data.apps.any { it.region == "domestic" && it.categoryId == cat.id }
    }
    val visibleSubcats = data.subcategories.filter { sub ->
        data.apps.any { it.region == "overseas" && it.subCategory == sub }
    }

    // 仅当筛选条件真正变化时回到顶部；首次组合/详情返回不滚动
    val filterKey = "$region|$period|$selectedCategory|$selectedSubcat|$query"
    LaunchedEffect(filterKey) {
        if (lastFilterKey.isNotEmpty() && filterKey != lastFilterKey) {
            listState.animateScrollToItem(0)
        }
        onFilterKeyChange(filterKey)
    }

    LazyColumn(
        state = listState,
        modifier = modifier.fillMaxSize(),
        contentPadding = PaddingValues(bottom = 24.dp),
    ) {
        item { HeroBanner(data) }

        item {
            OutlinedTextField(
                value = query, onValueChange = onQueryChange,
                modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 6.dp),
                placeholder = { Text("搜索应用名称、功能、亮点…", fontSize = 13.sp) },
                leadingIcon = { Icon(Icons.Default.Search, contentDescription = null, tint = TextFaint) },
                singleLine = true, shape = RoundedCornerShape(14.dp),
                colors = OutlinedTextFieldDefaults.colors(
                    focusedBorderColor = Brand, unfocusedBorderColor = Color(0xFFE2E8F0),
                    focusedContainerColor = Color.White, unfocusedContainerColor = Color.White),
            )
        }

        if (query.isNotBlank()) {
            val results = data.apps.filter {
                it.name.contains(query, true) || it.core.contains(query, true) ||
                it.description.contains(query, true) || it.highlights.any { h -> h.contains(query, true) }
            }
            item { ResultHeader("搜索结果 · ${results.size} 个应用") }
            if (results.isEmpty()) {
                item { EmptyState("没有找到相关应用", "试试更短的关键词，或切换榜单分类") }
            } else {
                items(results, key = { "${it.id}_${it.period}" }) { app -> AppCard(app) { onAppClick(app) } }
            }
        } else {
            item {
                SegmentedControl(
                    options = listOf("domestic" to "🇨🇳 国内榜", "overseas" to "🌍 海外榜"),
                    selected = region, onSelect = onRegionChange,
                )
            }
            if (showPeriodSelector) {
                item {
                    SectionLabel("榜单周期", modifier = Modifier.padding(start = 18.dp, top = 10.dp))
                    LazyRow(
                        modifier = Modifier.padding(vertical = 6.dp),
                        contentPadding = PaddingValues(horizontal = 16.dp),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        items(data.periods) { p ->
                            FilterChip(
                                selected = p.id == effectivePeriod, onClick = { onPeriodChange(p.id) },
                                label = { Text(p.name, fontSize = 12.sp) },
                                colors = FilterChipDefaults.filterChipColors(
                                    selectedContainerColor = Brand, selectedLabelColor = Color.White,
                                    containerColor = Color.White, labelColor = TextSub),
                            )
                        }
                    }
                }
            }
            if (region == "domestic") {
                item {
                    LazyRow(
                        modifier = Modifier.padding(vertical = 4.dp),
                        contentPadding = PaddingValues(horizontal = 16.dp),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        items(visibleCategories) { cat ->
                            FilterChip(
                                selected = cat.id == selectedCategory, onClick = { onCategoryChange(cat.id) },
                                label = { Text("${cat.emoji} ${cat.name}", fontSize = 12.sp) },
                                colors = FilterChipDefaults.filterChipColors(
                                    selectedContainerColor = BrandDeep, selectedLabelColor = Color.White,
                                    containerColor = Color.White, labelColor = TextSub),
                            )
                        }
                    }
                }
            } else {
                item {
                    SectionLabel("海外子分类", modifier = Modifier.padding(start = 18.dp, top = 6.dp))
                    LazyRow(
                        modifier = Modifier.padding(vertical = 4.dp),
                        contentPadding = PaddingValues(horizontal = 16.dp),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        item {
                            FilterChip(
                                selected = selectedSubcat.isEmpty(), onClick = { onSubcatChange("") },
                                label = { Text("全部", fontSize = 12.sp) },
                                colors = FilterChipDefaults.filterChipColors(
                                    selectedContainerColor = BrandDeep, selectedLabelColor = Color.White,
                                    containerColor = Color.White, labelColor = TextSub),
                            )
                        }
                        items(visibleSubcats) { sub ->
                            FilterChip(
                                selected = sub == selectedSubcat, onClick = { onSubcatChange(sub) },
                                label = { Text(sub, fontSize = 12.sp) },
                                colors = FilterChipDefaults.filterChipColors(
                                    selectedContainerColor = BrandDeep, selectedLabelColor = Color.White,
                                    containerColor = Color.White, labelColor = TextSub),
                            )
                        }
                    }
                }
            }
            // 地域 / 周期 / 分类 / 子分类统一过滤，国内旧逻辑不再旁路
            val apps = data.apps.filter { app ->
                app.region == region && app.period == effectivePeriod &&
                    app.categoryId == selectedCategory &&
                    (region != "overseas" || selectedSubcat.isEmpty() || app.subCategory == selectedSubcat)
            }.sortedBy { it.rank }
            val periodObj = data.periods.find { it.id == effectivePeriod }
            val title = if (region == "overseas") "🌍 海外 · ${periodObj?.name ?: ""}" else
                "${data.categories.find { it.id == selectedCategory }?.emoji ?: ""} ${data.categories.find { it.id == selectedCategory }?.name ?: ""} · 热门榜"
            item { ResultHeader("$title · ${apps.size} 款", if (showPeriodSelector) periodObj?.desc else null) }
            if (apps.isEmpty()) {
                item { EmptyState("当前筛选暂无应用", "试试切换分类${if (showPeriodSelector) "或周期" else ""}") }
            } else {
                items(apps, key = { "${it.id}_${it.period}" }) { app -> AppCard(app) { onAppClick(app) } }
            }
        }
    }
}

@Composable
fun HeroBanner(data: AppData) {
    val overseas = data.apps.count { it.region == "overseas" }
    val domestic = data.apps.count { it.region == "domestic" }
    Box(
        modifier = Modifier.fillMaxWidth().padding(16.dp).height(112.dp)
            .clip(RoundedCornerShape(18.dp))
            .background(Brush.horizontalGradient(listOf(Brand, BrandDeep))),
        contentAlignment = Alignment.CenterStart,
    ) {
        Column(modifier = Modifier.padding(horizontal = 20.dp)) {
            Text("✦ 发现好应用", color = Color.White, fontSize = 21.sp, fontWeight = FontWeight.Bold)
            Spacer(Modifier.height(5.dp))
            Text("${data.apps.size} 款 · 国内 $domestic / 海外 $overseas · 四周期榜单",
                color = Color.White.copy(0.85f), fontSize = 12.sp)
            Text("多平台整合 · 中文翻译 · 出处透明 · ${data.updatedAt}",
                color = Color.White.copy(0.65f), fontSize = 10.sp, modifier = Modifier.padding(top = 5.dp))
        }
    }
}

@Composable
fun SegmentedControl(options: List<Pair<String, String>>, selected: String, onSelect: (String) -> Unit) {
    Row(
        modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 6.dp)
            .clip(RoundedCornerShape(12.dp)).background(Color(0xFFE8EBF5)).padding(4.dp),
    ) {
        options.forEach { (id, label) ->
            val isSelected = id == selected
            Box(
                modifier = Modifier.weight(1f).clip(RoundedCornerShape(9.dp))
                    .background(if (isSelected) Color.White else Color.Transparent)
                    .clickable { onSelect(id) }.padding(vertical = 9.dp),
                contentAlignment = Alignment.Center,
            ) {
                Text(label, fontSize = 13.sp, fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Normal,
                    color = if (isSelected) Brand else TextSub)
            }
        }
    }
}

@Composable
fun SectionLabel(text: String, modifier: Modifier = Modifier) {
    Text(text, fontSize = 12.sp, fontWeight = FontWeight.Medium, color = TextFaint, modifier = modifier)
}

@Composable
fun ResultHeader(title: String, subtitle: String? = null) {
    Column(modifier = Modifier.padding(horizontal = 18.dp, vertical = 8.dp)) {
        Text(title, fontWeight = FontWeight.Bold, fontSize = 15.sp, color = TextMain)
        if (subtitle != null) Text(subtitle, fontSize = 11.sp, color = TextFaint, modifier = Modifier.padding(top = 2.dp))
    }
}

@Composable
fun EmptyState(title: String, hint: String) {
    Column(
        modifier = Modifier.fillMaxWidth().padding(horizontal = 24.dp, vertical = 40.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text("🔎", fontSize = 30.sp)
        Spacer(Modifier.height(10.dp))
        Text(title, fontSize = 14.sp, fontWeight = FontWeight.Bold, color = TextMain)
        Spacer(Modifier.height(6.dp))
        Text(hint, fontSize = 12.sp, color = TextSub)
    }
}

@Composable
fun AppIcon(app: AppItem, size: Int = 48) {
    val context = LocalContext.current
    // 渐变色与请求对象均缓存，避免重组/滚动时逐帧重算
    val (colorA, colorB) = remember(app.name) {
        val hash = app.name.fold(0) { acc, c -> acc * 31 + c.code }
        val hue = (hash and 0x7FFFFFFF) % 360
        Color.hsv(hue.toFloat(), 0.62f, 0.85f) to Color.hsv(((hue + 40) % 360).toFloat(), 0.68f, 0.62f)
    }
    val request = remember(app.icon, app.id, size, context) {
        ImageRequest.Builder(context).apply {
            data(app.icon)
            crossfade(false)
            memoryCacheKey("icon_${app.id}_$size")
            size(size, size)
        }.build()
    }

    if (app.icon.isNotBlank()) {
        var failed by remember(app.icon) { mutableStateOf(false) }
        if (!failed) {
            // 固定尺寸 + 内存缓存，慢速/失败图标快速降级为字母兜底
            AsyncImage(
                model = request,
                contentDescription = app.name,
                modifier = Modifier.size(size.dp).clip(RoundedCornerShape(12.dp)),
                contentScale = ContentScale.Crop,
                onError = { failed = true },  // 网络图标加载失败自动降级
            )
            return
        }
    }
    // 字母兜底 + 个性化渐变
    Box(modifier = Modifier.size(size.dp).clip(RoundedCornerShape(12.dp))
        .background(Brush.linearGradient(listOf(colorA, colorB))), contentAlignment = Alignment.Center) {
        Text(app.iconLetter.ifBlank { app.name.take(1) }, color = Color.White,
            fontSize = (size / 2.2f).sp, fontWeight = FontWeight.Bold)
    }
}

@Composable
fun BadgeRow(badges: List<String>) {
    if (badges.isEmpty()) return
    Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
        badges.forEach { badge ->
            val color = when {
                badge.contains("爆") -> Color(0xFFEF4444)
                badge.contains("潜") -> Color(0xFF8B5CF6)
                badge.contains("热") -> Color(0xFFF59E0B)
                badge.contains("典") -> Color(0xFF10B981)
                else -> Brand
            }
            Box(modifier = Modifier.clip(RoundedCornerShape(6.dp))
                .background(color.copy(0.12f)).padding(horizontal = 6.dp, vertical = 2.dp)) {
                Text(badge, fontSize = 9.sp, color = color, fontWeight = FontWeight.Bold)
            }
        }
    }
}

@Composable
fun AppCard(app: AppItem, onClick: () -> Unit) {
    Card(
        modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 5.dp).clickable(onClick = onClick),
        shape = RoundedCornerShape(14.dp),
        colors = CardDefaults.cardColors(containerColor = Color.White),
        elevation = CardDefaults.cardElevation(defaultElevation = 1.dp),
    ) {
        Row(modifier = Modifier.padding(13.dp), verticalAlignment = Alignment.Top) {
            Box(modifier = Modifier.width(26.dp).padding(top = 6.dp), contentAlignment = Alignment.Center) {
                Text("#${app.rank}", fontSize = 12.sp, fontWeight = FontWeight.Bold,
                    color = if (app.rank <= 3) Color(0xFFF59E0B) else TextFaint)
            }
            AppIcon(app)
            Spacer(Modifier.width(11.dp))
            Column(modifier = Modifier.weight(1f)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    // 海外应用：英文原名为主，中文译名次之；国内应用：中文名
                    Text(app.displayTitle(), fontWeight = FontWeight.Bold, fontSize = 14.sp, color = TextMain,
                        modifier = Modifier.weight(1f), maxLines = 1, overflow = TextOverflow.Ellipsis)
                    if (app.region == "overseas") Text("🌍", fontSize = 11.sp)
                }
                if (app.region == "overseas" && app.originalName.isNotBlank() && app.originalName != app.name) {
                    Text(app.name, fontSize = 11.sp, color = BrandDeep, maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
                Spacer(Modifier.height(3.dp))
                Text(app.core, fontSize = 12.sp, color = TextSub, maxLines = 2,
                    overflow = TextOverflow.Ellipsis, lineHeight = 17.sp)
                Spacer(Modifier.height(5.dp))
                BadgeRow(app.badges)
                Spacer(Modifier.height(5.dp))
                // 亮点完整展示（最多3条）
                app.highlights.take(3).forEach { h ->
                    Row(modifier = Modifier.padding(top = 2.dp)) {
                        Text("•", fontSize = 11.sp, color = Brand, modifier = Modifier.padding(end = 4.dp))
                        Text(h, fontSize = 11.sp, color = Color(0xFF475569), maxLines = 2,
                            overflow = TextOverflow.Ellipsis, lineHeight = 16.sp)
                    }
                }
                Spacer(Modifier.height(6.dp))
                Text("📌 ${app.source.platform} · ${app.source.name}${if (app.subCategory.isNotBlank()) " · ${app.subCategory}" else ""}",
                    fontSize = 10.sp, color = TextFaint)
                if (app.metric.isNotBlank()) Text("📈 ${app.metric}", fontSize = 10.sp, color = Brand, modifier = Modifier.padding(top = 2.dp))
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DetailScreen(app: AppItem, onBack: () -> Unit) {
    val context = LocalContext.current
    // 详情页也拦截返回键
    BackHandler { onBack() }
    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("应用详情", fontSize = 16.sp) },
                navigationIcon = { TextButton(onClick = onBack) { Text("← 返回", color = Brand) } },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = Color.White),
            )
        },
    ) { padding ->
        LazyColumn(modifier = Modifier.fillMaxSize().padding(padding), contentPadding = PaddingValues(16.dp)) {
            item {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    AppIcon(app, 72)
                    Spacer(Modifier.width(14.dp))
                    Column(modifier = Modifier.weight(1f)) {
                        Text(app.displayTitle(), fontSize = 19.sp, fontWeight = FontWeight.Bold, color = TextMain)
                        if (app.region == "overseas" && app.originalName.isNotBlank() && app.originalName != app.name) {
                            Text("中文：${app.name}", fontSize = 12.sp, color = BrandDeep)
                        }
                        Spacer(Modifier.height(5.dp))
                        Text("分类：${app.category}${if (app.subCategory.isNotBlank()) " · ${app.subCategory}" else ""}", fontSize = 12.sp, color = Brand)
                        Text("榜单排名：#${app.rank}${if (app.metric.isNotBlank()) " · ${app.metric}" else ""}", fontSize = 11.sp, color = TextFaint)
                        if (app.translated) Text("中文为翻译，英文为原文", fontSize = 10.sp, color = BrandDeep)
                    }
                }
                Spacer(Modifier.height(12.dp))
                BadgeRow(app.badges)
                Spacer(Modifier.height(16.dp))
            }
            item {
                Card(modifier = Modifier.fillMaxWidth(), colors = CardDefaults.cardColors(containerColor = Color(0xFFF0FDF4)), shape = RoundedCornerShape(12.dp)) {
                    Column(modifier = Modifier.padding(14.dp)) {
                        Text("📌 榜单出处", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = Color(0xFF166534))
                        Spacer(Modifier.height(4.dp))
                        Text("${app.source.platform} · ${app.source.name}", fontSize = 13.sp, color = Color(0xFF166534))
                        Text(app.source.url, fontSize = 10.sp, color = Color(0xFF4ADE80), maxLines = 1, overflow = TextOverflow.Ellipsis)
                    }
                }
                Spacer(Modifier.height(16.dp))
            }
            item { SectionTitle("🎯 核心功能") }
            item {
                Card(modifier = Modifier.fillMaxWidth(), colors = CardDefaults.cardColors(containerColor = Color.White), shape = RoundedCornerShape(14.dp)) {
                    Column(modifier = Modifier.padding(15.dp)) {
                        // 海外应用：英文原文在前，中文翻译另起一行
                        if (app.region == "overseas" && app.originalCore.isNotBlank()) {
                            Text(app.originalCore, fontSize = 13.sp, lineHeight = 20.sp, color = Color(0xFF64748B))
                            Spacer(Modifier.height(8.dp))
                            Text("中文翻译：${app.core}", fontSize = 14.sp, lineHeight = 22.sp, color = Color(0xFF334155))
                        } else {
                            Text(app.core, fontSize = 14.sp, lineHeight = 22.sp, color = Color(0xFF334155))
                        }
                    }
                }
                Spacer(Modifier.height(14.dp))
            }
            if (app.description.isNotBlank() && app.description != app.core) {
                item { SectionTitle("📖 详细介绍") }
                item {
                    Card(modifier = Modifier.fillMaxWidth(), colors = CardDefaults.cardColors(containerColor = Color.White), shape = RoundedCornerShape(14.dp)) {
                        Column(modifier = Modifier.padding(15.dp)) {
                            if (app.region == "overseas" && app.originalDescription.isNotBlank()) {
                                Text(app.originalDescription, fontSize = 12.sp, lineHeight = 19.sp, color = Color(0xFF94A3B8))
                                Spacer(Modifier.height(8.dp))
                                Text("中文翻译：${app.description}", fontSize = 13.sp, lineHeight = 21.sp, color = Color(0xFF475569))
                            } else {
                                Text(app.description, fontSize = 13.sp, lineHeight = 21.sp, color = Color(0xFF475569))
                            }
                        }
                    }
                    Spacer(Modifier.height(14.dp))
                }
            }
            item { SectionTitle("✨ 核心竞争力") }
            items(app.highlights) { h ->
                Card(modifier = Modifier.fillMaxWidth().padding(vertical = 3.dp), colors = CardDefaults.cardColors(containerColor = Color.White), shape = RoundedCornerShape(12.dp)) {
                    Row(modifier = Modifier.padding(13.dp)) {
                        Text("✓", color = Color(0xFF10B981), fontWeight = FontWeight.Bold, fontSize = 13.sp)
                        Spacer(Modifier.width(9.dp))
                        Text(h, fontSize = 12.sp, color = Color(0xFF334155), lineHeight = 19.sp)
                    }
                }
            }
            item {
                Spacer(Modifier.height(20.dp))
                Button(onClick = {
                    val intent = Intent(Intent.ACTION_VIEW, Uri.parse(app.downloadUrl))
                    if (intent.resolveActivity(context.packageManager) != null) {
                        context.startActivity(intent)
                    } else {
                        Toast.makeText(context, "未找到可用浏览器", Toast.LENGTH_SHORT).show()
                    }
                },
                    modifier = Modifier.fillMaxWidth().height(48.dp), shape = RoundedCornerShape(14.dp)) {
                    Text(if (app.region == "overseas") "前往 GitHub 查看项目" else "前往应用商店下载", fontSize = 14.sp, fontWeight = FontWeight.Bold)
                }
                Spacer(Modifier.height(10.dp))
                Text("本应用仅展示公开信息，不托管 APK 或代码。", fontSize = 10.sp, color = TextFaint, modifier = Modifier.fillMaxWidth())
            }
        }
    }
}

@Composable
fun SectionTitle(text: String) {
    Text(text, fontSize = 15.sp, fontWeight = FontWeight.Bold, color = TextMain, modifier = Modifier.padding(bottom = 8.dp))
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ReportsScreen(modifier: Modifier = Modifier, reports: Reports?, onBackToList: () -> Unit) {
    BackHandler { onBackToList() }
    if (reports == null) {
        Box(modifier.fillMaxSize(), Alignment.Center) { Text("暂无报告数据", color = TextSub) }
        return
    }
    var selectedReport by remember { mutableStateOf("daily") }
    val sections = listOf(
        "daily" to reports.daily, "weekly" to reports.weekly,
        "monthly" to reports.monthly, "yearly" to reports.yearly,
    )
    val current = sections.find { it.first == selectedReport }?.second ?: reports.daily

    LazyColumn(modifier = modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 24.dp)) {
        // 顶部 Hero
        item {
            Box(
                modifier = Modifier.fillMaxWidth().padding(16.dp)
                    .clip(RoundedCornerShape(18.dp))
                    .background(Brush.horizontalGradient(listOf(Brand, BrandDeep)))
                    .padding(20.dp),
            ) {
                Column {
                    Text("📰 应用洞察报告", color = Color.White, fontSize = 20.sp, fontWeight = FontWeight.Bold)
                    Spacer(Modifier.height(6.dp))
                    Text("基于 ${reports.summary.total} 款应用 · ${reports.summary.sources} 个数据源深度分析",
                        color = Color.White.copy(0.9f), fontSize = 12.sp)
                    Text("更新于 ${reports.generatedAt}", color = Color.White.copy(0.7f), fontSize = 10.sp, modifier = Modifier.padding(top = 4.dp))
                }
            }
        }

        // === 全局洞察（数据总览）===
        item { ReportSectionTitle("🌐 数据总览", "本期榜单的整体画像") }
        item {
            Row(modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                SummaryCard("总应用", "${reports.summary.total}", Modifier.weight(1f))
                SummaryCard("国内", "${reports.summary.domestic}", Modifier.weight(1f))
                SummaryCard("海外", "${reports.summary.overseas}", Modifier.weight(1f))
                SummaryCard("分类", "${reports.summary.categories}", Modifier.weight(1f))
            }
        }

        // 数据源构成
        if (reports.dataSources.isNotEmpty()) {
            item {
                ReportCard {
                    Text("📡 数据源构成", fontSize = 14.sp, fontWeight = FontWeight.Bold, color = TextMain)
                    Spacer(Modifier.height(10.dp))
                    reports.dataSources.forEach { src ->
                        val pct = if (reports.summary.total > 0) src.count * 100 / reports.summary.total else 0
                        Column(modifier = Modifier.padding(vertical = 3.dp)) {
                            Row(modifier = Modifier.fillMaxWidth()) {
                                Text(src.name, fontSize = 12.sp, color = TextSub, modifier = Modifier.weight(1f))
                                Text("${src.count} 款 · ${pct}%", fontSize = 11.sp, color = Brand, fontWeight = FontWeight.Bold)
                            }
                            Spacer(Modifier.height(3.dp))
                            Box(modifier = Modifier.fillMaxWidth().height(5.dp).clip(RoundedCornerShape(3.dp)).background(Color(0xFFE8EBF5))) {
                                Box(modifier = Modifier.fillMaxWidth(pct / 100f).height(5.dp).clip(RoundedCornerShape(3.dp)).background(Brand))
                            }
                        }
                    }
                }
            }
        }

        // 全局洞察文字
        if (reports.globalInsights.isNotEmpty()) {
            item {
                ReportCard {
                    Text("💡 核心发现", fontSize = 14.sp, fontWeight = FontWeight.Bold, color = TextMain)
                    Spacer(Modifier.height(10.dp))
                    reports.globalInsights.forEachIndexed { idx, text ->
                        Row(modifier = Modifier.padding(vertical = 5.dp)) {
                            Text("${idx + 1}.", fontSize = 12.sp, color = Brand, fontWeight = FontWeight.Bold)
                            Spacer(Modifier.width(6.dp))
                            Text(text, fontSize = 12.sp, color = Color(0xFF475569), lineHeight = 19.sp)
                        }
                    }
                }
            }
        }

        // 高频关键词
        if (reports.keywords.isNotEmpty()) {
            item {
                ReportCard {
                    Text("🔑 高频关键词", fontSize = 14.sp, fontWeight = FontWeight.Bold, color = TextMain)
                    Spacer(Modifier.height(10.dp))
                    FlowRowSimple(items = reports.keywords.take(10)) { kw ->
                        Text(kw, fontSize = 11.sp, color = Brand,
                            modifier = Modifier.clip(RoundedCornerShape(14.dp)).background(Brand.copy(0.1f)).padding(horizontal = 10.dp, vertical = 5.dp))
                    }
                }
            }
        }

        // === 报告类型切换 ===
        item {
            SectionLabel("周期报告", modifier = Modifier.padding(start = 18.dp, top = 18.dp))
            LazyRow(
                modifier = Modifier.padding(vertical = 8.dp),
                contentPadding = PaddingValues(horizontal = 16.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                items(listOf("daily" to "日报", "weekly" to "周报", "monthly" to "月报", "yearly" to "年报")) { (id, label) ->
                    FilterChip(
                        selected = id == selectedReport, onClick = { selectedReport = id },
                        label = { Text(label, fontSize = 12.sp) },
                        colors = FilterChipDefaults.filterChipColors(
                            selectedContainerColor = Brand, selectedLabelColor = Color.White,
                            containerColor = Color.White, labelColor = TextSub),
                    )
                }
            }
        }

        // 周期标题 + 深度洞察
        item {
            ReportCard {
                Text(current.title, fontSize = 17.sp, fontWeight = FontWeight.Bold, color = TextMain)
                Spacer(Modifier.height(4.dp))
                Text(current.subtitle, fontSize = 12.sp, color = TextSub)
                Spacer(Modifier.height(12.dp))
                Text(current.insight, fontSize = 13.sp, color = Color(0xFF334155), lineHeight = 21.sp)
            }
        }

        // 关键指标
        if (current.stats.isNotEmpty()) {
            item {
                Row(modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 4.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    current.stats.forEach { st -> SummaryCard(st.label, st.value, Modifier.weight(1f)) }
                }
            }
        }

        // 本期看点
        if (current.takeaways.isNotEmpty()) {
            item { ReportSectionTitle("📌 本期看点", "数据驱动的关键发现") }
            items(current.takeaways) { t ->
                Card(modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 3.dp), colors = CardDefaults.cardColors(containerColor = Color.White), shape = RoundedCornerShape(12.dp)) {
                    Row(modifier = Modifier.padding(13.dp)) {
                        Text(t.emoji, fontSize = 18.sp)
                        Spacer(Modifier.width(10.dp))
                        Column {
                            Text(t.title, fontSize = 13.sp, fontWeight = FontWeight.Bold, color = TextMain)
                            Spacer(Modifier.height(3.dp))
                            Text(t.desc, fontSize = 12.sp, color = TextSub, lineHeight = 18.sp)
                        }
                    }
                }
            }
        }

        // 分类趋势
        if (current.categoryTrend.isNotEmpty()) {
            item {
                ReportCard {
                    Text("📊 分类分布", fontSize = 14.sp, fontWeight = FontWeight.Bold, color = TextMain)
                    Spacer(Modifier.height(10.dp))
                    current.categoryTrend.forEach { cat ->
                        Column(modifier = Modifier.padding(vertical = 3.dp)) {
                            Row(modifier = Modifier.fillMaxWidth()) {
                                Text(cat.name, fontSize = 12.sp, color = TextSub, modifier = Modifier.weight(1f))
                                Text("${cat.count} 款 · ${cat.pct}%", fontSize = 11.sp, color = BrandDeep, fontWeight = FontWeight.Bold)
                            }
                            Spacer(Modifier.height(3.dp))
                            Box(modifier = Modifier.fillMaxWidth().height(5.dp).clip(RoundedCornerShape(3.dp)).background(Color(0xFFE8EBF5))) {
                                Box(modifier = Modifier.fillMaxWidth(cat.pct / 100f).height(5.dp).clip(RoundedCornerShape(3.dp)).background(BrandDeep))
                            }
                        }
                    }
                }
            }
        }

        // 精选应用
        item { ReportSectionTitle("🏅 本期精选", "综合热度与评价的优质应用") }
        items(current.picks) { pick -> ReportPickCard(pick) }

        // 黑马 / 增长冠军
        if (current.rising.isNotEmpty()) {
            item { ReportSectionTitle("🚀 增长黑马", "热度快速攀升的应用") }
            items(current.rising) { pick -> ReportPickCard(pick) }
        }
    }
}

@Composable
fun ReportCard(content: @Composable ColumnScope.() -> Unit) {
    Card(modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 5.dp),
        colors = CardDefaults.cardColors(containerColor = Color.White), shape = RoundedCornerShape(14.dp)) {
        Column(modifier = Modifier.padding(15.dp), content = content)
    }
}

@Composable
fun ReportSectionTitle(title: String, subtitle: String) {
    Column(modifier = Modifier.padding(horizontal = 18.dp, vertical = 8.dp)) {
        Text(title, fontSize = 15.sp, fontWeight = FontWeight.Bold, color = TextMain)
        Text(subtitle, fontSize = 11.sp, color = TextFaint, modifier = Modifier.padding(top = 2.dp))
    }
}

@Composable
fun ReportPickCard(pick: ReportPick) {
    Card(modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 4.dp),
        colors = CardDefaults.cardColors(containerColor = Color.White), shape = RoundedCornerShape(12.dp)) {
        Column(modifier = Modifier.padding(14.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("#${pick.rank}", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = Color(0xFFF59E0B))
                Spacer(Modifier.width(8.dp))
                Text(pick.name, fontSize = 14.sp, fontWeight = FontWeight.Bold, color = TextMain, modifier = Modifier.weight(1f))
                BadgeRow(pick.badges)
            }
            Spacer(Modifier.height(6.dp))
            Text(pick.core, fontSize = 12.sp, color = TextSub, lineHeight = 18.sp)
            if (pick.highlights.isNotEmpty()) {
                Spacer(Modifier.height(5.dp))
                pick.highlights.forEach { h ->
                    Text("  · $h", fontSize = 11.sp, color = Color(0xFF10B981), lineHeight = 17.sp)
                }
            }
            Spacer(Modifier.height(6.dp))
            Text("来源：${pick.source}${if (pick.subCategory.isNotBlank()) " · ${pick.subCategory}" else ""}",
                fontSize = 10.sp, color = TextFaint)
        }
    }
}

@Composable
fun FlowRowSimple(items: List<String>, content: @Composable (String) -> Unit) {
    // 简化流式布局：每行最多 5 个标签
    items.chunked(5).forEach { rowItems ->
        Row(modifier = Modifier.padding(vertical = 3.dp), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            rowItems.forEach { content(it) }
        }
    }
}

@Composable
fun SummaryCard(label: String, value: String, modifier: Modifier = Modifier) {
    Card(modifier = modifier, colors = CardDefaults.cardColors(containerColor = Color.White), shape = RoundedCornerShape(12.dp)) {
        Column(modifier = Modifier.padding(10.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Text(value, fontSize = 17.sp, fontWeight = FontWeight.Bold, color = Brand)
            Text(label, fontSize = 10.sp, color = TextSub, maxLines = 1)
        }
    }
}
