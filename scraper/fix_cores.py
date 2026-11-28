#!/usr/bin/env python3
"""一次性数据文案修复（可重复运行，幂等）。

修复范围：
1. 截断/营销话术堆砌的 core：按 id 提供完整、去营销、无省略号的核心功能描述。
2. Minimind 的英文原文为 README JSON 片段：置空，交由 UI「无原文不显示」处理。
3. Androidutilcode 等短代码（:fire:）与机翻错译（bug=昆虫、code=法典），
   包括 core/description/highlights 三处文案（highlights 会被报告 picks 复制）。
4. 元宝亮点 ASCII 省略号截断、今日头条/极速版 core 雷同、sherlock 误导译名。

用法：python3 scraper/fix_cores.py
"""

import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "app", "src", "main", "assets", "apps.json")

# 核心功能文案：键为应用 id，值为重写后的完整描述（40-70 字优先）
CURATED_CORES = {
    "cn.com.focus.migi": "Migi 是一款时间轴记事应用，可按时间线记录日记、个人事务与读书观影笔记，把日常碎碎念整理成可回顾的个人档案，便于随时查找与复盘。",
    "com.tencent.tmgp.sixrooms": "六间房秀场提供直播、聊天、交友与小视频互动，用户可观看热门直播、发现生活中的有趣片段，并通过视频内容快速认识志趣相投的人。",
    "com.tencent.pcapp.marvis": "Marvis 是操作系统层级的个人 AI 助手，可用自然语言操控电脑，支持多 Agent 协作、跨端远程控制、智能文件处理与定时任务。",
    "com.tencent.KiHan": "《火影忍者》手游正统还原原著剧情与疾风传篇章，玩家可扮演鸣人、佐助等忍者施展忍术连招，并参与 2V2 跨服匹配与格斗大赛。",
    "com.tencent.tmgp.party": "蛋仔派对提供益智、动作、策略、休闲等多种派对玩法，玩家可与好友组队闯关、对抗与休闲娱乐，在轻松画风中体验多人游戏的乐趣。",
    "com.pi.czrxdfirst": "《超自然行动组》是一款多人组队欢乐恐怖游戏，一人探索是恐怖、两人合作是冒险、三人寻宝、四人搞怪，适合和朋友联机体验。",
    "com.happyelements.AndroidAnimal.qq": "开心消消乐是一款国民三消手游，提供 9 大关卡类型、60 余种障碍和 9000 多个关卡，玩家可随时随地进行轻量消除挑战。",
    "air.com.gongfubb.wksz": "《悟空识字》是一款专注汉字启蒙的产品，通过分级识字、趣味练习与复习巩固帮助孩子循序渐进认字，历经多年迭代，已有千万家庭使用。",
    "com.xiaoenai.app": "小恩爱是一款深耕情侣应用 13 年的关系经营工具，提供情侣打卡与专属互动，帮助伴侣记录日常、维系亲密关系。",
    "com.ss.android.article.news": "今日头条是一款智能资讯平台，基于兴趣推荐热点新闻与多元内容，帮助用户快速了解正在发生的事，并提供丰富的图文和视频内容。",
    "com.ss.android.article.lite": "今日头条极速版主打轻量省流量与极速启动，在保留热点资讯和个性化推荐的同时降低流量与存储占用，适合低配机型和网络环境使用。",
    "gh:Blankj/AndroidUtilCode": "Android 开发者常用工具类集合，封装日常开发中的高频功能并配有完整示例与单元测试，帮助开发者快速集成、少写重复代码。",
    "gh:/sherlock-project/sherlock": "Sherlock 是按用户名检索社交网络公开账号的工具，输入一个用户名即可跨多个平台查找并汇总对应的公开资料。",
    "gh:/elementalsouls/Claude-BugHunter": "面向 Claude Code 的漏洞挖掘与红队技能包，内置 85 项技能、16 个斜线命令及 681 种披露报告模式，覆盖 24 类核心漏洞。",
    "gh:/firecrawl/firecrawl": "Firecrawl 为 AI 代理提供知识基础设施，通过单一 API 完成网页搜索、抓取与内容访问，并连接 550 多个数据提供商。",
    "gh:/zhouxiaoka/autoclip": "Autoclip 是开源、本地优先的 AI 视频剪辑工具与 MCP 服务器，可将播客、访谈等长视频自动剪成短视频并生成字幕、封面和文案，零订阅。",
    "gh:/mvanhorn/last30days-skill": "Last30Days 是面向 AI 代理的研究技能，可检索 Reddit、X、YouTube、HN 及网络上的任意主题，并合成有依据的摘要。",
    "gh:/HKUDS/CLI-Anything": "CLI-Anything 通过 CLI-Hub 让软件对 AI 代理原生可用，把常用软件封装成代理可调用的命令行能力，降低自动化接入门槛。",
    "gh:/toeverything/AFFiNE": "AFFiNE 是新一代知识库，将计划、分类与创作整合在同一空间，强调隐私优先、开源可定制，并可随时部署使用。",
    "gh:/google-labs-code/stitch-skills": "Stitch Skills 是配合 Stitch MCP 服务器使用的代理技能库，遵循开放标准，可兼容 Claude Code、Gemini CLI 与 Cursor 等编码代理。",
    "gh:/superdesigndev/treg": "Treg 是面向代理工具的 OpenRouter 客户端，帮助开发者在统一入口接入模型服务，并提供社区交流渠道。",
    "gh:/Imbad0202/academic-research-skills": "面向 Claude Code 的学术研究技能，覆盖从选题研究、论文撰写到同行评审、修改与定稿的完整流程。",
    "gh:/p-e-w/heretic": "Heretic 提供无需训练的语言模型修改方案，可调整审查强度、抑制粗话并减少阿谀奉承等输出行为。",
    "gh:/kajisho5/ffmpeg-skill": "面向编码代理的本地视频编辑技能，提供 42 个 FFmpeg 工具与 MCP 接口，支持剪辑、字幕、音量调节和平台输出，无需云端或 API 密钥。",
    "gh:/milind-soni/OpenMausBot": "OpenMausBot 是开源的 Grok Bot 替代方案，为机器人提供可运行的虚拟机环境，便于在隔离环境中执行任务。",
    "gh:/backnotprop/plannotator": "Plannotator 是让开发者始终参与决策的工作空间，支持规划、代码注释与评审，并将团队反馈一键发送给 AI 代理。",
    "gh:/n8n-io/nod": "nod 是自带计算环境的开源个人代理，可代管发票、为电话做准备并在真实网站上取消试用，执行前会主动征询用户。",
    "gh:/tradermonty/claude-trading-skills": "面向股票投资者与交易员的 Claude Code 技能，涵盖市场分析、技术图表、经济日历、筛选器与交易策略开发。",
    "gh:/dream-num/univer": "Univer 提供可扩展的开源 Office SDK，开发者可将编辑、计算、协作与文件处理能力集成到产品，服务人类用户与 AI 代理。",
    "gh:/a2ui-project/a2ui": "A2UI 是开源生成式 UI 框架，让代理流式传输布局与数据，应用再用 React、Flutter、SwiftUI 等本地组件渲染界面。",
    "gh:/ag-ui-protocol/ag-ui": "AG-UI 是代理与用户交互的开放协议，把 AI 代理能力带入前端应用，统一事件与状态交互方式。",
    "gh:/pingdotgg/t3code": "T3Code 可从任意电脑或手机远程控制 Claude Code 等编码助手，方便随时发起会话、查看输出并推进开发任务。",
    "gh:/heygen-com/hyperframes": "Hyperframes 是开源 AI 视频编辑器，可编辑自有素材或用 Claude Code、Codex 重制视频，通过编写 HTML 渲染 MP4。",
    "gh:/thedotmack/claude-mem": "claude-mem 为 AI 代理提供跨会话持久记忆，自动压缩会话中的工作记录，并在后续会话中注入相关上下文，兼容多种编码代理。",
    "gh:/tashfeenahmed/freellmapi": "FreeLLMapi 聚合 87 家免费 LLM 提供商与 1313 个模型端点，通过统一接口提供路由、自动故障转移与密钥加密能力。",
    "gh:/D4Vinci/Scrapling": "Scrapling 是覆盖从单次请求到全站抓取的网页抓取框架，提供统一接口处理不同规模的数据采集任务。",
    "gh:/AgriciDaniel/claude-seo": "面向 Claude Code 的通用 SEO 技能，包含 26 个子技能和 19 个子代理，覆盖技术 SEO、内容结构、GEO/AEO 与报告生成。",
    "gh:/Jakeschincariol/instagram-agent-skill": "面向 Instagram 运营的 Claude 技能包，提供 13 项账号管理能力，包括互动公式、爆款研究、标题过滤与文案人性化处理。",
    "gh:/CopilotKit/OpenBot": "OpenBot 是开放、自托管的 AI 机器人替代方案，生产就绪且完全可定制，可接入任意代理、模型与工具栈。",
    "gh:pppscn/SmsForwarder": "短信转发器可监听安卓短信、来电与应用通知，并按规则转发到钉钉、企业微信、邮箱、Webhook 等多种渠道，支持远程查看与回复。",
    "gh:kivy/kivy": "Kivy 是用 Python 编写的开源 UI 框架，支持 Windows、Linux、macOS、Android 与 iOS 多平台，便于复用同一套界面代码。",
    "gh:organicmaps/organicmaps": "Organic Maps 是基于 OpenStreetMap 的免费离线地图应用，面向旅行者与徒步骑行用户，无广告、无追踪，也不收集数据。",
    "gh:Shabinder/SpotiFlyer": "SpotiFlyer 是 Kotlin 多平台音乐下载工具，支持 Spotify、Gaana、YouTube Music、Jio Saavn 与 SoundCloud 等来源。",
    "gh:shiaho777/web-to-app": "web-to-app 是 Android 上的网页转应用工具包，可完全在手机上把网站打包成 APK，无需电脑即可完成构建。",
    "gh:youlookwhat/CloudReader": "云阅是一款基于网易云音乐 UI 的 Android 客户端，使用玩 Android API 与 Retrofit2、RxJava2、Room、MVVM 架构开发。",
    "gh:nisrulz/app-privacy-policy-generator": "App Privacy Policy Generator 可为移动应用生成定制的隐私政策与使用条款文档，帮助开发者快速准备合规文本。",
    "gh:EhViewer-NekoInverter/EhViewer": "EhViewer 分支版本，延续原应用阅读体验，不接受功能请求；源码分叉自 NekoInverter 的 GitLab 仓库。",
    "gh:artsy/eigen": "Artsy 移动端应用把艺术世界装进口袋，用户可浏览艺术作品、艺术家与展览信息，跟进关注的内容和收藏。",
    "gh:UnevenSoftware/LeafPic": "LeafPic 是采用 Material Design 的开源画廊应用，无广告且遵循 GPLv3，提供主流图库功能并持续加入实用特性。",
    "gh:plainhub/plain-app": "PlainApp 是开源应用，可通过浏览器安全管理手机中的文件、媒体、联系人、短信与通话记录，桌面端操作简洁直观。",
    "gh:gsantner/markor": "Markor 是 Android 上的文本编辑器，支持 Markdown、ToDo、纯文本与数学内容，同时提供笔记和文件管理功能。",
    "gh:awesome-android-root/awesome-android-root": "awesome-android-root 收录优秀的 Android Root 应用与 Magisk、KernelSu、LSPosed 模块，并提供 Root 入门指南。",
    "gh:czy0729/Bangumi": "Bangumi 是非官方的 bgm.tv 客户端，为 ACG 爱好者提供追番记录与评分，并针对移动端重做界面、加入网页端没有的增强功能。",
    "gh:celzero/rethink-app": "Rethink App 集成 DNS over HTTPS、DNS over Tor 与 DNSCrypt 客户端，并提供 WireGuard 代理、防火墙和连接跟踪能力。",
    "gh:affaan-m/ECC": "ECC 是代理线束性能优化系统，围绕技能、本能、记忆、安全与研究优先开发，适配 Claude Code、Codex、Cursor 等工具。",
    "gh:ohmyzsh/ohmyzsh": "Oh My Zsh 是社区驱动的 zsh 配置框架，拥有 2600 多位贡献者、300 多个插件和 140 多个主题，并内置自动更新工具。",
    "gh:rtk-ai/rtk": "rtk 是面向开发命令的 CLI 代理，可把常见开发命令的 LLM 令牌消耗降低 60% 至 90%，以单个零依赖 Rust 二进制发布。",
    "gh:ayghri/i-have-adhd": "i-have-adhd 是一组编码代理技能，要求代理直接给出答案而非隐藏过程，输出更适合注意力不足用户阅读。",
    "gh:sxyazi/yazi": "yazi 是用 Rust 编写的快速终端文件管理器，基于异步 I/O 设计，提供流畅的大目录浏览与文件操作体验。",
    "gh:ShareX/ShareX": "ShareX 是免费开源的截图与录屏工具，可捕获屏幕任意区域，并把图像、文本及各类文件上传到多种目标服务。",
    "gh:khoj-ai/khoj": "Khoj 是可自托管的 AI 第二大脑，能从网页或个人文档中查找答案，并支持自定义代理、自动化调度与深度研究。",
}

# 机翻错译与被误导的译名（按 id 修正，不做批量机翻）
NAME_FIXES = {
    "gh:/sherlock-project/sherlock": "Sherlock 社交账号检索",
    "gh:/elementalsouls/Claude-BugHunter": "Claude 漏洞猎手",
    "gh:/thedotmack/claude-mem": "Claude Mem",
    "gh:/AgriciDaniel/claude-seo": "Claude SEO",
    "gh:/tradermonty/claude-trading-skills": "Claude 交易技巧",
}
DESC_FIXES = {
    "gh:/elementalsouls/Claude-BugHunter": (
        ("用于bug搜索", "用于漏洞挖掘"), ("寻找bug", "寻找漏洞")
    ),
    "gh:/pingdotgg/t3code": (
        ("克劳德代码，法典", "Claude Code 代码管理"), ("克劳德代码", "Claude Code"),
        ("法典", "Claude Code"),
    ),
}
SHORTCODE_RE = re.compile(r":[a-zA-Z][\w+-]*:")
ELLIPSIS_RE = re.compile(r"\s*(?:…{1,}|\.{3,})\s*$")

# 全局机翻清理：按「长词优先」顺序替换，保证重复运行不再变化（幂等）
TRANSLATION_FIXES = (
    ("克劳德昆虫学者", "Claude 漏洞猎手"),
    ("克劳德代码", "Claude Code"),
    ("用于bug搜索", "用于漏洞挖掘"),
    ("bug搜索", "漏洞挖掘"),
    ("克劳德", "Claude"),
)


def strip_shortcodes(text: str) -> str:
    """去掉 :fire: 一类未渲染短代码并压缩多余空白。"""
    text = SHORTCODE_RE.sub("", text)
    text = re.sub(r"[ \t]{2,}", " ", text).strip()
    return text


def clean_translation(text: str) -> str:
    """修正产品名机翻：Claude 保留英文，bug 译为漏洞。"""
    for old, new in TRANSLATION_FIXES:
        text = text.replace(old, new)
    return text


def main() -> None:
    with open(DATA, encoding="utf-8") as fh:
        doc = json.load(fh)

    changed_cores = 0
    for app in doc["apps"]:
        app_id = app.get("id", "")

        if app_id in CURATED_CORES:
            app["core"] = CURATED_CORES[app_id]
            changed_cores += 1
        elif "…" in app.get("core", "") or "..." in app.get("core", ""):
            # 兜底：未收录的截断文案，至少去掉尾部的省略号与短代码
            app["core"] = ELLIPSIS_RE.sub("。", strip_shortcodes(app["core"]))

        if app_id in NAME_FIXES:
            app["name"] = NAME_FIXES[app_id]
            app["iconLetter"] = app["name"][0]
        if app_id in DESC_FIXES:
            desc = app.get("description", "")
            for old, new in DESC_FIXES[app_id]:
                desc = desc.replace(old, new)
            app["description"] = desc

        if app_id == "gh:/jingyaogong/minimind":
            # README 代码片段不是英文原文，置空后 UI 自动隐藏
            app["originalDescription"] = ""
            app["originalCore"] = ""

        if app_id == "gh:/sherlock-project/sherlock":
            app["subCategory"] = "实用工具"  # 原「影音娱乐」误导

        if app_id == "gh:Blankj/AndroidUtilCode":
            app["core"] = strip_shortcodes(app["core"])
            app["highlights"] = [
                "🌐 跨平台 · Android 开发者常用工具类集合" if "utils" in h or "fire:" in h else h
                for h in app.get("highlights", [])
            ]

        if app_id == "com.tencent.pcgame.yuanbao":
            app["highlights"] = [
                "💼 办公效率 · 直连腾讯文档，支持导入与导出"
                if h.endswith("支持导入与导出...") else h
                for h in app.get("highlights", [])
            ]

        # 全局清洗 highlights（报告 picks 会复制它）及其余中文字段
        for field in ("name", "core", "description"):
            if isinstance(app.get(field), str):
                app[field] = clean_translation(app[field])
        app["highlights"] = [clean_translation(h) for h in app.get("highlights", [])]

    bad = [a["name"] for a in doc["apps"]
           if "…" in a.get("core", "") or "..." in a.get("core", "")]
    if bad:
        raise SystemExit(f"仍有截断 core: {bad[:5]}")

    with open(DATA, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=2)
    print(f"✅ 修复 {changed_cores} 条 core（{len(doc['apps'])} 应用），并清理原文噪声/错译/截断亮点")


if __name__ == "__main__":
    main()
