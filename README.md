# 星探 StarFind v1.0

> 国内外热门应用分类榜单 APP，Kotlin + Jetpack Compose 开发，支持云端自动更新。

## 🚀 v1.0 正式版（逻辑收口 / 品牌图标 / 体验打磨）

- **筛选逻辑修复**：周期/分类/地区/搜索统一过滤，标题数量与列表实际条数一致；国内仅日榜时自动隐藏周期选择器，不再出现"点了没反应"
- **空态体验**：空分类自动隐藏（豌豆荚 0 条）；搜索与筛选无结果时显示明确引导文案，不再是空白页
- **列表体验**：列表项加稳定 key；从详情返回**保留滚动位置**，仅切换筛选时回到顶部
- **性能**：图标渐变色与图片请求用 remember 缓存，滚动不再逐帧重算；抽取 displayTitle 消除重复逻辑
- **定时校准**：每次精确落在北京 8:00 / 18:00，不再漂移到 20:00
- **缓存健康**：版本状态正确初始化，坏缓存自动清除，同版本不重复写盘
- **全新品牌图标**：宝石切割面四角星芒（左白右浅紫）+ 135° 靛蓝紫渐变 + 点缀星，适配 adaptive icon 全密度（mdpi→xxxhdpi），48dp 小尺寸仍清晰

## 🛡️ v0.8 改动（上线前质量攻坚）

- **稳定性**：修复定时器强引用 Activity 导致的内存泄漏与循环累积（改传 applicationContext + 原子标志去重）；修复连点刷新并发写损坏缓存（防抖 + 同步原子写）；刷新点校准为北京 8:00/18:00；下载跳转加 resolveActivity 兜底防崩溃；`allowBackup=false`
- **兼容性**：移除 `java.nio.file.Files`（Android API 26+），改纯 Java IO 原子写，minSdk 24 全兼容，杜绝 Android 7.x 上的 NoClassDefFoundError
- **内容质量**：重写 69 条被截断/营销化的 core（省略号 26%→0）；清除机翻错译（克劳德代码→Claude Code 等）；亮点与 core 重复率 12%→8.7%；Minimind 英文原文噪声置空
- **工程保障**：新增 `tests/strict_test.py`（44 项）+ `tests/extended_test.py`（30 项）双层测试；workflow 加 concurrency 防并发推送冲突；文档数字按实测校正
- **零回归**：三方独立评估（架构/QA/产品）→ 修复 → 两轮回归，最终 44+30 项全绿

## ⚡ v0.7 改动（海外应用英文原文 / 中文翻译分行展示）

- **英文原文保留**：海外应用新增 `originalName`/`originalCore`/`originalDescription` 字段，通过 jsdelivr 抓取 GitHub README 恢复英文原名与简介（实测有效覆盖 92/105，已清除 Minimind 的 README JSON 噪声）
- **双语展示**：列表与详情页标题以英文原名为准、中文译名次之；核心功能/详细介绍区「英文原文在前，中文翻译另起一行」
- **云端数据同步**：修复 v0.6 未推送导致云端仍显示 v0.5 的问题（需推送后生效）

## ⚡ v0.6 改动（启动秒开 / 多源容灾 / 深度亮点）

- **启动秒开**：改为「本地缓存优先 + 后台异步更新」双阶段加载，打开不再长时间转圈
- **多源容灾**：内置 jsdelivr / fastly / raw 三个镜像自动切换，解决 raw 在国内不可达导致的「本地刷新」
- **深度亮点**：亮点重构为结构化提炼——技术栈 / 量化规模 / 适用场景 / 差异化四维标签，直接看到核心技术与含金量（上线核查实测 core 省略号 26%、亮点与 core 重复 12%；现已修复至 0% / 8.7%）
- **刷新反馈**：明确显示「云端·更新时间」或「本地缓存」状态，手动刷新给出成功/失败提示
- **图标优化**：固定尺寸 + 内存缓存 key，滚动不重复请求，慢图快速降级

## 🌐 云端部署（已完成）

- **仓库**：https://github.com/zgwd666/starfind
- **云端数据**：https://zgwd666.github.io/starfind/apps.json（GitHub Pages 官方 CDN，推送后自动更新、缓存可靠）
- **备用镜像**：jsdelivr（无分支 / @main）→ raw，APP 自动轮询容灾
- **自动更新**：GitHub Actions 每天北京时间 8:00 / 18:00 自动抓取并提交
- APP 顶部 ☁️ 按钮可手动修改数据源地址（留空则自动轮询内置镜像）

## 功能特性

- 🏆 **分类榜单**：国内（小米/应用宝）+ 海外（GitHub Trending/Search/Topics），216 款应用
- 📅 **四周期**：日榜 / 周榜 / 月榜 / 年榜，海外为真实独立数据
- 🏷️ **评价体系**：🔥最爆 / 🚀最潜 / 📈最热 / 🏆经典 / ⭐优选
- 🌍 **中文翻译**：海外应用名称/功能/描述/亮点全部译为中文，保留原文
- 📰 **深度报告**：数据总览、数据源构成、核心发现、高频关键词、周期洞察、本期看点、分类分布、精选应用、增长黑马
- 🔍 **搜索**：名称/功能/描述/亮点全文匹配
- ☁️ **云端更新**：本地秒开 + 后台异步更新，三镜像自动容灾，每天 8:00/18:00 自动检查，手动刷新有明确反馈

## 安装

```bash
adb install -r 星探-v1.0.apk
```

## 项目结构

```
AppRadar/
├── app/src/main/
│   ├── java/com/appradar/app/
│   │   ├── MainActivity.kt       # UI：榜单/详情/报告/数据源设置
│   │   ├── Model.kt              # 数据模型（含深度报告结构）
│   │   ├── Repository.kt         # 本地秒开 + 多源容灾数据仓库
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
└── 星探-v1.0.apk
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
