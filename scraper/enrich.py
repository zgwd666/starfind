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

VALUE_PATTERNS = [
    (r"(免费|无广告|开源|离线)", "💰", 1.5),
    (r"(一键|自动|智能|AI)", "⚡", 1.3),
    (r"(支持[^，。;；]{2,20}|兼容[^，。;；]{2,20})", "🔌", 1.2),
    (r"(快速|极速|轻量|高效|省电)", "🚀", 1.2),
    (r"(安全|隐私|加密|本地)", "🔒", 1.2),
    (r"(多平台|跨平台|同步)", "🌐", 1.1),
]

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


def value_highlights(desc, name, region, old_highlights):
    """价值主张式亮点：短、准、一眼看到竞争力"""
    text = desc or ""
    if not text:
        return ["轻量化设计，专注核心体验", f"{name} — 值得尝试"]

    sentences = [s.strip() for s in re.split(r"[。；;！!\n]", text) if len(s.strip()) >= 6]
    scored = []
    for s in sentences:
        score = 0
        for pattern, emoji, weight in VALUE_PATTERNS:
            if re.search(pattern, s, re.I):
                score += weight
        if re.search(r"\d", s):
            score += 0.3
        scored.append((score, s))

    scored.sort(key=lambda x: -x[0])
    out = []
    for score, s in scored[:3]:
        clean = " ".join(s.split())
        if len(clean) > 24:
            cut = clean[:24]
            pos = cut.rfind("，")
            clean = (cut[:pos] if pos > 10 else cut) + "…"
        out.append(clean)

    if len(out) < 2:
        out.append("专注核心功能，体验流畅")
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
    top_subs = sub_count.most_common(5)

    # 标签分布
    badge_count = Counter(b for a in apps for b in a.get("badges", []))

    # 关键词（亮点 + core）
    all_text = [a.get("core", "") + " " + " ".join(a.get("highlights", [])) for a in apps]
    keywords = [w for w, _ in keyword_freq(all_text, 12)]

    # ---- 各周期深度分析 ----
    def build_section(period, title, subtitle, focus):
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
        "daily": build_section("daily", f"{now.strftime('%m月%d日')} 应用日报", "24 小时热度速览", "daily"),
        "weekly": build_section("weekly", f"{now.strftime('%Y年')}第{now.isocalendar()[1]}周 应用周报", "一周持续热门", "weekly"),
        "monthly": build_section("monthly", f"{now.strftime('%Y年%m月')} 应用月报", "月度长青精选", "monthly"),
        "yearly": build_section("yearly", f"{now.year} 年度应用报告", "年度经典总榜", "yearly"),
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
            a["highlights"] = value_highlights(
                a.get("description", ""), a["name"], a["region"], a["highlights"]
            )

    print("生成深度报告...")
    d["reports"] = generate_reports(d["apps"])
    d["version"] = "0.4"

    json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"✅ 完成: {len(d['apps'])} 应用, 4 份深度报告, {len(d['reports']['globalInsights'])} 条全局洞察")


if __name__ == "__main__":
    main()
