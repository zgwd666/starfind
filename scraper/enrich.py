#!/usr/bin/env python3
"""
星探 StarFind 数据增强器 v0.4

职责：
1. 重新提炼亮点为「价值主张式」短句（一眼看到核心竞争力）
2. 补全未翻译内容
3. 生成深度报告（日报/周报/月报/年报）——多维度数据分析

用法：
  python3 enrich.py              # 完整增强（翻译+亮点+报告）
  python3 enrich.py --report-only  # 仅重新生成报告（不重复翻译，快）
"""
import json
import re
import sys
import urllib.parse
import urllib.request
import time
from collections import Counter
from datetime import datetime, timezone, timedelta

TRANS = "https://aidemo.youdao.com/trans"

# 中文停用词（用于关键词提取）
STOPWORDS = set("""
一个 一种 一款 这个 那个 可以 支持 使用 应用 功能 提供 用户 通过 以及 并且 但是
基于 能够 帮助 进行 实现 包括 无需 可以 一键 智能 简单 快速 高效 强大 专业 免费
的 了 和 与 及 在 是 把 被 从 为 让 将 对 中 上 下 有 更 最 很 也 都 就 而 或
一个 一些 所有 任意 多个 各种 相应 相关 这些 那些 它 其 你 我 他 她 们
""".split())


def has_cn(s):
    return bool(re.search(r"[\u4e00-\u9fff]", s))


def translate(text):
    if not text or has_cn(text) or not re.search(r"[a-zA-Z]{3}", text):
        return text
    try:
        url = f"{TRANS}?q={urllib.parse.quote(text[:300])}&from=en&to=zh-CHS"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        raw = urllib.request.urlopen(req, timeout=10).read().decode("utf-8", "ignore")
        result = json.loads(raw).get("translation", [""])[0]
        time.sleep(0.12)
        return result or text
    except Exception:
        return text


# ============ 结构化亮点提炼（v0.6）============
# 设计：亮点不是复述描述，而是把事实归类到「技术机制 / 规模数据 / 适用场景 /
# 差异化」四个维度，每条亮点 = 维度标签 + 具体事实（带数字/技术名词），
# 与 core 去重，取消硬截断，让人一眼看到核心技术与含金量。

# 技术/机制维度：识别核心技术，这是"看不到核心技术"的关键补强
TECH_TERMS = [
    (r"语音合成|TTS|文字转语音|智能配音|真人配音|语音识别|ASR", "🎙️ 语音技术"),
    (r"AI|人工智能|大模型|LLM|GPT|Claude|DeepSeek|Agent|智能体|神经网络", "🤖 AI 智能"),
    (r"开源|open.?source|GitHub|MIT|Apache", "🔓 开源项目"),
    (r"跨平台|Windows|Mac|iOS|Android|多端|Linux", "🌐 跨平台"),
    (r"离线|本地运行|无需联网|本机运行|端侧", "📴 本地离线"),
    (r"加密|隐私|端到端|不收集|本地存储", "🔒 隐私安全"),
    (r"自动化|批量|脚本|工作流|workflow|自动更新|定时任务", "⚡ 自动化"),
    (r"webhook|API|接口|插件|SDK|扩展|钩子", "🔌 可扩展"),
    (r"远程|遥控|远控|云同步|跨端控制|远程控制", "☁️ 远程协同"),
    (r"爬虫|抓取|收集|聚合|索引|检索", "🕸️ 数据聚合"),
    (r"OCR|识别|文档精读|翻译|划词", "🔍 智能识别"),
    (r"渲染|剪辑|视频|直播|影视|K歌|配音", "🎬 音视频"),
    (r"漏洞|红队|渗透|bug|调试|安全研究|攻防", "🛡️ 安全研究"),
    (r"区块链|去中心化|web3|NFT", "⛓️ 区块链"),
    (r"数据库|SQL|后台|服务器|自建", "🗄️ 服务端"),
]

# 场景/人群维度：谁用、用在哪
SCENE_TERMS = [
    (r"中老人|老人|爸妈|长辈|老年|适老", "👴 长辈适老"),
    (r"开发者|程序员|工程师|coding|编程|代码", "👨‍💻 开发者工具"),
    (r"短视频|配音|朗读|宣传|自媒体|创作", "🎧 内容创作"),
    (r"家庭|影音|电视|盒子|电视盒子", "📺 家庭娱乐"),
    (r"学习|教育|宝宝|起名|考试|背单词", "📚 学习教育"),
    (r"办公|工作|效率|报告|方案|文档|会议", "💼 办公效率"),
    (r"游戏|对战|推理|阵营|电竞", "🎮 游戏娱乐"),
    (r"生活|出行|购物|记账|健康|运动", "🏠 生活服务"),
]

# 差异化维度：稀缺属性
UNIQUE_TERMS = [
    (r"免费|无广告|不收费|无需付费", "💰 免费无广告"),
    (r"唯一|集大成者|首创|独家|首个", "⭐ 独一无二"),
    (r"正版|官方授权|授权", "✅ 正版授权"),
    (r"轻量|小巧|极速|省电|不占内存|体积小", "🚀 轻快省资源"),
    (r"无需root|免root|免安装|绿色", "🟢 免折腾"),
]

# 套话开头：提炼事实时剥离
FILLER_PREFIX = [
    r"^(这款软件|这款应用|这款|本软件|本应用|该产品|该应用|该软件|本工具)",
    r"^(它是|它|此软件|此应用|这是)",
    r"^(是|为)(一款|一个|一套)",
    r"^(专注于|致力于|提供了|提供|拥有|具有|采用|集成了|集)",
    r"^(一款|一个|一套)",
]

# 数字规模提取：如 85个技能、681个模式、33,594 stars、上百种声音
NUM_PATTERN = re.compile(
    r"(?:超过|达|逾|近)?\s*[0-9][0-9,]*(?:\.[0-9]+)?[亿万万千]?\+?\s*"
    r"(?:个|种|款|位|项|条|类|名|部|场|家|用户|交易|数据|文件格式)?[^，。；、\s]{0,6}"
    r"|[上百近数]+[亿万万千]?\s*(?:个|种|款|位|项|条|类)"
)


def extract_numbers(text):
    """提取描述中的量化数据（能力规模的最强信号）"""
    found = []
    for m in NUM_PATTERN.findall(text):
        s = m.strip(" ：:·-—+")
        if 1 < len(s) <= 16 and re.search(r"\d|[百千万数]", s):
            found.append(s)
    return found[:3]


def clean_fact(seg, name):
    """把句子清洗成紧凑事实：去应用名/套话、合并空白、控制长度但不硬截断"""
    s = seg.strip()
    if name:
        s = s.replace(name, "")
    # 剥离「XX是一款/XX是/XX为」的主语+系动词句式（如「配音神器是一款专注于…」）
    s = re.sub(r"^.{1,8}?(是一款|是一个|是一套|是|为)(集|专注于|一款|一个)?", "", s)
    for _ in range(4):
        changed = False
        for pat in FILLER_PREFIX:
            new = re.sub(pat, "", s).strip("，, 、：: ")
            if new != s:
                s = new
                changed = True
        if not changed:
            break
    s = " ".join(s.split()).strip("，, 、：: ")
    # 40 字内尽量在语义完整处收尾，不硬加省略号
    if len(s) > 40:
        cut = s[:40]
        pos = max(cut.rfind("，"), cut.rfind("、"), cut.rfind(" "))
        s = cut[:pos] if pos > 18 else cut
    return s


def value_highlights(app):
    """结构化深度亮点：从描述中提炼技术/场景/差异化事实 + 量化规模。
    每条 = 维度标签 + 具体事实，与 core 去重，至少 2 条、最多 3 条。"""
    desc = app.get("description", "") or ""
    name = app.get("name", "") or ""
    core = app.get("core", "") or ""
    metric = app.get("metric", "") or ""
    subcat = app.get("subCategory", "") or ""
    region = app.get("region", "")
    source_name = (app.get("source", {}) or {}).get("name", "") or ""

    # 从来源名提取 GitHub 编程语言（如「Python · 每日榜」→ Python）
    language = ""
    m = re.match(r"^([A-Za-z][A-Za-z+#.]*)\s*·", source_name)
    if m:
        language = m.group(1)

    text = desc if desc and desc != core else (core or desc)
    if not text and not metric:
        return ["💡 专注核心体验，上手即用", "🎯 解决明确痛点"]

    # 分句：中英文标点，不拆 CamelCase
    segments = [s.strip(" ：:·-—✅🛠️✨") for s in
                re.split(r"[。；;！!\n，,]", text) if len(s.strip()) >= 4]

    core_chars = set(re.sub(r"[\s，。；、：]", "", core))

    candidates = []  # (score, label, fact)
    for seg in segments:
        if re.search(r"应用描述|产品特点|功能介绍|基本信息|版本更新|为您提供.*下载", seg):
            continue
        nums = extract_numbers(seg)
        tech = [lab for pat, lab in TECH_TERMS if re.search(pat, seg, re.I)]
        scene = [lab for pat, lab in SCENE_TERMS if re.search(pat, seg, re.I)]
        unique = [lab for pat, lab in UNIQUE_TERMS if re.search(pat, seg, re.I)]

        seg_chars = set(re.sub(r"[\s，。；、：]", "", seg))
        dup = len(seg_chars & core_chars) / max(len(seg_chars), 1)

        score = 0
        if nums:
            score += 3
        if tech:
            score += 2.5
        if scene:
            score += 1.5
        if unique:
            score += 1.2
        if dup > 0.75:
            score -= 1  # 与 core 高度重合，降权但仍可保留（标签化后是增量）

        # 主标签优先级：技术 > 差异化 > 场景 > 数字
        label = None
        for group in (tech, unique, scene):
            if group:
                label = group[0]
                break
        if label is None and nums:
            label = "📊 硬核数据"

        if label and score > 0:
            fact = clean_fact(seg, name)
            if len(fact) >= 5:
                candidates.append((score, label, fact, nums))

    candidates.sort(key=lambda x: -x[0])

    out = []
    used_labels = set()
    for score, label, fact, nums in candidates:
        if label in used_labels:
            continue
        used_labels.add(label)
        out.append(f"{label} · {fact}")
        if len(out) >= 3:
            break

    # GitHub 语言技术栈补位（硬核技术信息）
    if len(out) < 3 and language and region == "overseas":
        out.append(f"🔧 技术栈 · 基于 {language} 构建，源码开放可查阅")

    # 用量化指标补位（GitHub stars 是最硬核的规模事实）
    if len(out) < 3 and metric:
        m = re.search(r"([\d,]+)", metric)
        if m:
            num = m.group(1)
            if "stars today" in metric.lower():
                out.append(f"🚀 增长势头 · 单日新增 {num} stars，社区热度飙升")
            elif "⭐" in metric:
                out.append(f"🏆 社区认可 · 累计 {num} stars，经开发者长期检验")
            else:
                out.append(f"📈 热度指标 · {metric}")

    # 用子分类补位
    if len(out) < 2 and subcat:
        out.append(f"🎯 精准定位 · 专注{subcat}赛道，需求明确")

    if not out:
        out = [f"✨ 核心能力 · {clean_fact(core, name)}"] if core else ["💡 专注核心体验，上手即用"]

    return out[:3]


def parse_metric(metric):
    """从 metric 提取数值和类型"""
    if not metric:
        return 0, "none"
    m = re.search(r"([\d,]+)", metric)
    num = int(m.group(1).replace(",", "")) if m else 0
    if "stars today" in metric:
        return num, "daily_growth"
    if "⭐" in metric:
        return num, "cumulative"
    return num, "other"


def keyword_freq(texts, topn=10):
    """从中文文本提取高频词（jieba 分词，降级为双字滑窗）"""
    counter = Counter()
    try:
        import jieba
        for t in texts:
            if not t:
                continue
            for word in jieba.cut(t):
                word = word.strip()
                if len(word) >= 2 and word not in STOPWORDS and re.search(r"[\u4e00-\u9fff]", word):
                    counter[word] += 1
    except ImportError:
        for t in texts:
            if not t:
                continue
            for seg in re.findall(r"[\u4e00-\u9fff]{2,}", t):
                for i in range(len(seg) - 1):
                    word = seg[i:i + 2]
                    if word not in STOPWORDS:
                        counter[word] += 1
    return counter.most_common(topn)


def make_pick(a, with_highlights=False):
    pick = {
        "name": a["name"],
        "core": a.get("core", "")[:90],
        "badges": a.get("badges", []),
        "source": a["source"]["platform"],
        "rank": a.get("rank", 0),
        "subCategory": a.get("subCategory", ""),
    }
    if with_highlights:
        pick["highlights"] = a.get("highlights", [])[:2]
    return pick


def generate_reports(apps):
    """深度报告：基于真实数据的多维度分析"""
    tz = timezone(timedelta(hours=8))
    now = datetime.now(tz)

    total = len(apps)
    domestic = [a for a in apps if a.get("region") == "domestic"]
    overseas = [a for a in apps if a.get("region") == "overseas"]

    # 数据源分布
    src_count = Counter(a["source"]["platform"] for a in apps)
    data_sources = [{"name": n, "count": c} for n, c in src_count.most_common()]

    # 分类分布（全量）
    cat_count = Counter(a.get("category", "其他") for a in apps)
    top_cats = [{"name": c, "count": n} for c, n in cat_count.most_common(5)]

    # 子分类分布（海外）
    sub_count = Counter(a.get("subCategory", "") for a in overseas if a.get("subCategory"))

    # 标签分布
    badge_count = Counter(b for a in apps for b in a.get("badges", []))

    # 关键词（亮点 + core）
    all_text = [a.get("core", "") + " " + " ".join(a.get("highlights", [])) for a in apps]
    keywords = [w for w, _ in keyword_freq(all_text, 12)]

    # ---- 各周期深度分析 ----
    def build_section(period, title, subtitle):
        pool = [a for a in apps if a.get("period") == period]
        if not pool:
            return {"title": title, "subtitle": subtitle, "insight": "本期暂无数据", "picks": [],
                    "stats": [], "takeaways": [], "categoryTrend": [], "rising": [], "keywords": []}

        dom = sum(1 for a in pool if a.get("region") == "domestic")
        ovs = len(pool) - dom

        # 分类趋势
        pcat = Counter(a.get("category", "其他") for a in pool)
        cat_trend = [{"name": n, "count": c, "pct": round(c * 100 / len(pool))}
                     for n, c in pcat.most_common(5)]

        # 增长冠军（海外 growth / 累计 stars）
        growth = []
        for a in pool:
            num, kind = parse_metric(a.get("metric", ""))
            if kind in ("daily_growth", "cumulative") and num > 0:
                growth.append((num, kind, a))
        growth.sort(key=lambda x: -x[0])

        # 精选：标签优先 + 排名
        ranked = sorted(pool, key=lambda a: (-len(a.get("badges", [])), a.get("rank", 99)))
        picks = [make_pick(a, with_highlights=True) for a in ranked[:6]]
        rising = [make_pick(a) for _, _, a in growth[:4]]

        # 关键指标
        avg_badges = round(sum(len(a.get("badges", [])) for a in pool) / len(pool), 1)
        stats = [
            {"label": "上榜应用", "value": str(len(pool))},
            {"label": "国内 / 海外", "value": f"{dom} / {ovs}"},
            {"label": "覆盖分类", "value": str(len(pcat))},
            {"label": "平均标签", "value": str(avg_badges)},
        ]

        # 看点（有数据支撑）
        takeaways = []
        if cat_trend:
            top = cat_trend[0]
            takeaways.append({"emoji": "📊", "title": f"{top['name']}领跑",
                              "desc": f"占本期 {top['pct']}%，共 {top['count']} 款应用上榜"})
        if growth:
            num, kind, a = growth[0]
            unit = "今日新增 star" if kind == "daily_growth" else "累计 star"
            takeaways.append({"emoji": "🚀", "title": f"增长冠军：{a['name']}",
                              "desc": f"{unit} {num:,}，热度领先"})
        if badge_count:
            top_badge, top_n = badge_count.most_common(1)[0]
            takeaways.append({"emoji": "🏷️", "title": f"{top_badge}最密集",
                              "desc": f"全库 {top_n} 款应用获此标签，占比 {round(top_n * 100 / total)}%"})
        if keywords:
            takeaways.append({"emoji": "💡", "title": "高频关键词",
                              "desc": "、".join(keywords[:5])})

        # 深度洞察（按周期特性定制，嵌入真实数字）
        if period == "daily":
            g_desc = (f"今日增长冠军 {growth[0][2]['name']} 单日新增 {growth[0][0]:,} star"
                      if growth else "国内分类榜构成今日主体")
            insight = (
                f"今日榜单共收录 {len(pool)} 款应用，其中国内 {dom} 款、海外 {ovs} 款。"
                f"{g_desc}。从分类看，{cat_trend[0]['name'] if cat_trend else '综合工具'}最为集中"
                f"（{cat_trend[0]['pct'] if cat_trend else 0}%），反映当下用户对效率与智能化的持续偏好。"
                f"日榜的价值在于「快」——它捕捉的是 24 小时内的爆发式关注，适合发现刚冒头的新工具。"
                f"但热度不等于 longevity，建议结合周榜与月榜交叉判断。"
            )
        elif period == "weekly":
            insight = (
                f"本周榜单 {len(pool)} 款应用，国内 {dom} / 海外 {ovs}。"
                f"周榜过滤掉了日榜的偶然波动，能存活一周的应用往往有真实需求支撑。"
                f"{cat_trend[0]['name'] if cat_trend else '工具'}类占比 {cat_trend[0]['pct'] if cat_trend else 0}% 居首，"
                f"说明这类需求具有高频、刚需特征。观察周榜的关键看「留存」——"
                f"连续多周在榜的应用，生命周期和口碑通常更可靠。"
            )
        elif period == "monthly":
            insight = (
                f"本月长青榜 {len(pool)} 款应用，国内 {dom} / 海外 {ovs}。"
                f"能在一个月维度保持热度的产品，已经过了市场初步验证。"
                f"{cat_trend[0]['name'] if cat_trend else '效率'}类占据 {cat_trend[0]['pct'] if cat_trend else 0}%，"
                f"用户黏性显著。月榜适合用来构建「常驻工具箱」——"
                f"这些应用不是昙花一现的网红，而是能长期提升效率的生产力资产。"
            )
        else:  # yearly
            top_star = growth[0] if growth else None
            star_desc = (f"其中 {top_star[2]['name']} 累计获 {top_star[0]:,} star，"
                         if top_star else "")
            insight = (
                f"年度经典榜 {len(pool)} 款应用，国内 {dom} / 海外 {ovs}。{star_desc}"
                f"经年累月的口碑沉淀，让这批应用成为各自领域的标杆。"
                f"{cat_trend[0]['name'] if cat_trend else '开源'}类占比 {cat_trend[0]['pct'] if cat_trend else 0}%，"
                f"反映出开源生态在开发者工具领域的统治力。"
                f"年榜的意义不在「追新」，而在「识经典」——它们代表了经过时间检验的最佳实践。"
            )

        return {
            "title": title, "subtitle": subtitle, "insight": insight,
            "picks": picks, "stats": stats, "takeaways": takeaways,
            "categoryTrend": cat_trend, "rising": rising,
            "keywords": [w for w, _ in keyword_freq(
                [a.get("core", "") + " " + " ".join(a.get("highlights", [])) for a in pool], 8)],
        }

    # 全局洞察
    global_insights = [
        f"本期共收录 {total} 款应用，覆盖 {len(data_sources)} 个数据源、{len(cat_count)} 个分类，"
        f"其中国内 {len(domestic)} 款、海外 {len(overseas)} 款，地域分布趋于均衡。",
        f"分类格局上，{top_cats[0]['name'] if top_cats else '工具'}类以 {top_cats[0]['count'] if top_cats else 0} 款居首，"
        f"前三大分类合计占比 {round(sum(c['count'] for c in top_cats[:3]) * 100 / total)}%，"
        f"头部集中度较高，效率与智能化是主线。",
        f"海外应用中 {sub_count.most_common(1)[0][0] if sub_count else '开发工具'}类最活跃"
        f"（{sub_count.most_common(1)[0][1] if sub_count else 0} 款），"
        f"AI 与开发工具的开源项目占据海外榜单主力。",
        f"评价体系共产出 {sum(badge_count.values())} 个标签，"
        f"其中 {badge_count.most_common(1)[0][0] if badge_count else '最爆'}最多"
        f"（{badge_count.most_common(1)[0][1] if badge_count else 0} 款），"
        f"高频关键词：{'、'.join(keywords[:6])}。",
    ]

    return {
        "generatedAt": now.strftime("%Y-%m-%d %H:%M"),
        "summary": {
            "total": total, "domestic": len(domestic), "overseas": len(overseas),
            "translated": sum(1 for a in apps if a.get("translated")),
            "sources": len(data_sources), "categories": len(cat_count),
        },
        "topCategories": top_cats,
        "dataSources": data_sources,
        "globalInsights": global_insights,
        "keywords": keywords,
        "daily": build_section("daily", f"{now.strftime('%m月%d日')} 应用日报", "24 小时热度速览"),
        "weekly": build_section("weekly", f"{now.strftime('%Y年')}第{now.isocalendar()[1]}周 应用周报", "一周持续热门"),
        "monthly": build_section("monthly", f"{now.strftime('%Y年%m月')} 应用月报", "月度长青精选"),
        "yearly": build_section("yearly", f"{now.year} 年度应用报告", "年度经典总榜"),
    }


def main():
    import os
    p = os.path.join(os.path.dirname(__file__), "..", "app", "src", "main", "assets", "apps.json")
    d = json.load(open(p, encoding="utf-8"))
    report_only = "--report-only" in sys.argv

    if not report_only:
        print("补翻与亮点优化...")
        for a in d["apps"]:
            if a["region"] == "overseas":
                if not has_cn(a.get("description", "")):
                    a["description"] = translate(a["description"])
                if not has_cn(a["core"]):
                    a["core"] = translate(a["core"])
                a["highlights"] = [translate(h) for h in a.get("highlights", [])]
            a["highlights"] = value_highlights(a)

    print("生成深度报告...")
    d["reports"] = generate_reports(d["apps"])
    d["version"] = "1.0"

    payload = json.dumps(d, ensure_ascii=False, indent=2)
    with open(p, "w", encoding="utf-8") as f:
        f.write(payload)
    # 同步三份数据，避免本地跑完只有 assets 更新、Pages/preview 仍是旧版
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for rel in ("docs/apps.json", "apps-preview.json"):
        fp = os.path.join(root, rel)
        if os.path.isdir(os.path.dirname(fp)):
            with open(fp, "w", encoding="utf-8") as f:
                f.write(payload)
    print(f"✅ 完成: {len(d['apps'])} 应用, 4 份深度报告, {len(d['reports']['globalInsights'])} 条全局洞察")


if __name__ == "__main__":
    main()
