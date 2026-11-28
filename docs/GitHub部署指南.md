# 星探 StarFind — GitHub 部署与云端自动更新指南

> 目标：把项目托管到你的 GitHub，并让 APP 每天 8:00 / 18:00 自动拉取最新榜单数据（无需重新编译安装）。

---

## ✅ 部署状态：已完成（2026-11-28）

| 项目 | 状态 |
|---|---|
| 仓库 | https://github.com/zgwd666/starfind （公开，main 分支） |
| GitHub Pages | https://zgwd666.github.io/starfind/ （已开启，Source: main/docs） |
| 云端数据地址 | https://zgwd666.github.io/starfind/apps.json （APP 首选，GitHub Pages 官方 CDN，推送后自动更新） |
| 备用 raw 地址 | https://raw.githubusercontent.com/zgwd666/starfind/main/docs/apps.json （国内访问偶有波动，仅作兜底） |
| APP 内置数据源 | 已写入 GitHub Pages 地址，安装即用，无需手动配置 |
| GitHub Actions | `.github/workflows/daily-update.yml`，每天 UTC 0:00/10:00（北京时间 8:00/18:00）自动抓取+提交 |

**验证结果**：raw 与 Pages 均返回 HTTP 200，数据版本 1.0 / 216 款应用。

---

## 一、需要你提供的东西（已完成，保留作记录）

当前沙箱环境能访问 GitHub API 和 raw 托管，但**没有登录任何 GitHub 账号**，无法代你创建/推送仓库。需要你提供：

| # | 提供项 | 用途 | 必需 |
|---|---|---|---|
| 1 | **GitHub Personal Access Token (PAT)** | 用于创建仓库、推送代码、开启 Pages | ✅ 必需 |
| 2 | **GitHub 用户名** | 拼接仓库地址和云端数据 URL | ✅ 必需 |
| 3 | **仓库名**（默认 `starfind`） | 托管项目的仓库名 | 可选 |

### 如何生成 Token（2 分钟）

1. 打开 https://github.com/settings/tokens
2. 点击 **Generate new token (classic)**
3. Note 填 `StarFind Deploy`，Expiration 选 `No expiration`（或 90 天）
4. 勾选权限：**`repo`**（完整仓库权限，含 workflow）、**`workflow`**
5. 生成后复制那串 `ghp_xxxx...` 字符串发给我

> 安全说明：Token 只用于本次部署推送，我会写入 GitHub Actions Secrets 或临时环境变量，不会硬编码进源码，也不会保留在你的项目文件里。

---

## 二、我会自动完成的部署步骤

拿到上述信息后，我会：

1. **创建仓库** `https://github.com/{用户名}/starfind`
2. **推送全部源码**（含 `.github/workflows/daily-update.yml`）
3. **开启 GitHub Pages**（Settings → Pages → Source: main / docs 目录）
4. **生成云端数据地址**：`https://{用户名}.github.io/starfind/apps.json`
5. **配置 APP 数据源**：把该地址写进 APP 的「☁️ 数据源」设置（或在源码内置默认值后重新编译）
6. **验证自动更新**：手动触发一次 Actions，确认数据提交与 APP 拉取链路打通

---

## 三、云端更新工作原理

```
GitHub Actions（每天 8:00/18:00 UTC+8）
   ↓ 定时触发
抓取脚本 scrape.py → 生成 apps.json
   ↓ enrich.py 生成深度报告
提交到仓库 docs/apps.json
   ↓ GitHub Pages 发布
https://{用户名}.github.io/starfind/apps.json
   ↓ APP 定时/手动拉取
Repository.load() → 远程优先 → 缓存 → 内置降级
   ↓
APP 显示「☁️云端」标识
```

- **自动更新**：APP 内 `UpdateScheduler` 每 12 小时检查一次远程版本，发现新版本自动拉取
- **手动刷新**：顶部 🔄 按钮随时拉取最新数据
- **离线可用**：无网络或远程失败时，自动降级到本地缓存 / APK 内置数据
- **数据源可配置**：APP 内 ☁️ 按钮可随时更换 JSON 地址（无需重新编译）

---

## 四、两种部署方案对比

| 方案 | 数据地址 | 优点 | 缺点 |
|---|---|---|---|
| **A. GitHub Pages**（推荐） | `https://{用户名}.github.io/starfind/apps.json` | 免费、稳定、无需 token 访问 | 需开启 Pages，首次生效约 1 分钟 |
| **B. raw.githubusercontent.com** | `https://raw.githubusercontent.com/{用户名}/starfind/main/docs/apps.json` | 无需开启 Pages，推送即生效 | 国内访问偶有波动 |

两种方案 APP 都支持，你在 ☁️ 设置里填哪个地址就用哪个。

---

## 五、部署后的验证清单

- [ ] 仓库创建成功，源码完整推送
- [ ] GitHub Actions 首次运行成功（Actions 页可见 ✅）
- [ ] `docs/apps.json` 可通过浏览器访问
- [ ] APP 填入数据源地址后，顶部显示「☁️云端」
- [ ] 刷新按钮提示「已从云端更新」
- [ ] 手动触发 Actions 后，APP 能拉到新版本
