# 星探 StarFind v0.5

> 国内外热门应用分类榜单 APP，Kotlin + Jetpack Compose 开发，支持云端自动更新。

## 🌐 云端部署（已完成）

- **仓库**：https://github.com/zgwd666/starfind
- **云端数据**：https://zgwd666.github.io/starfind/apps.json（APP 已内置，安装即用）
- **自动更新**：GitHub Actions 每天北京时间 8:00 / 18:00 自动抓取并提交
- APP 顶部 ☁️ 按钮可手动修改数据源地址

## 功能特性

- 🏆 **分类榜单**：国内（小米/应用宝）+ 海外（GitHub Trending/Search/Topics），216 款应用
- 📅 **四周期**：日榜 / 周榜 / 月榜 / 年榜，海外为真实独立数据
- 🏷️ **评价体系**：🔥最爆 / 🚀最潜 / 📈最热 / 🏆经典 / ⭐优选
- 🌍 **中文翻译**：海外应用名称/功能/描述/亮点全部译为中文，保留原文
- 📰 **深度报告**：数据总览、数据源构成、核心发现、高频关键词、周期洞察、本期看点、分类分布、精选应用、增长黑马
- 🔍 **搜索**：名称/功能/描述/亮点全文匹配
- ☁️ **云端更新**：远程优先 → 本地缓存 → 内置数据三级降级，每天 8:00/18:00 自动检查，手动刷新

## 安装

```bash
adb install -r 星探-v0.4.apk
```

## 项目结构

```
AppRadar/
├── app/src/main/
│   ├── java/com/appradar/app/
│   │   ├── MainActivity.kt       # UI：榜单/详情/报告/数据源设置
│   │   ├── Model.kt              # 数据模型（含深度报告结构）
│   │   ├── Repository.kt         # 三级降级数据仓库
│   │   └── UpdateScheduler.kt    # 定时更新调度
│   └── assets/apps.json          # 内置榜单数据
├── scraper/
│   ├── scrape.py                 # 多源抓取脚本
│   └── enrich.py                 # 亮点优化 + 深度报告生成
├── .github/workflows/
│   └── daily-update.yml          # 每天自动抓取+提交
├── docs/
│   ├── 技术方案.md
│   └── GitHub部署指南.md          # ← 云端部署所需材料
└── 星探-v0.4.apk
```

## 数据更新

### 本地重新生成

```bash
cd scraper
python3 scrape.py --per-cat 12 --yyb 15 --wdj 15   # 抓取（约 7 分钟，含翻译）
cd ..
python3 scraper/enrich.py --report-only             # 仅重新生成报告（快）
# 重新编译 APK 使内置数据生效
```

### 云端自动更新（已部署）

部署详情见 [docs/GitHub部署指南.md](docs/GitHub部署指南.md)。APP 已内置云端地址，安装后自动拉取最新数据；无网络时降级到本地缓存/内置数据。

## 编译

```bash
export JAVA_HOME=/root/.sdkman/candidates/java/current
export ANDROID_HOME=/opt/android-sdk
gradle assembleDebug --no-daemon
```

产物：`app/build/outputs/apk/debug/app-debug.apk`

## 已知限制

- 国内周/月/年榜复用日榜数据（海外四周期为独立真实数据）
- 机器翻译偶有生硬直译，原文保留在详情页
- 豌豆荚页面结构变化，当前抓到 0 条
- 云端更新需用户提供 GitHub 凭证完成首次部署
