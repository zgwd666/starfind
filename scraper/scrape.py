#!/usr/bin/env python3
"""
星探 StarFind 数据抓取器 v0.2

多源整合:
  国内 -> 小米应用商店(分类榜) + 应用宝(榜单) + 豌豆荚(分类榜)
  外网 -> GitHub Trending(日/周/月) + GitHub Search(年度) + GitHub Topics(扩充)

v0.2 新增:
  - 有道AI翻译海外应用内容为中文
  - 海外应用子分类（关键词规则）
  - 评价体系标签（最爆/最潜/最热/最稳/新秀）
  - 应用数量大幅提升

输出: apps.json
"""
import json
import re
import time
import random
import argparse
import urllib.parse
from datetime import datetime, timezone, timedelta
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
from bs4 import BeautifulSoup

MI_BASE = "https://app.mi.com"
YYB_BASE = "https://sj.qq.com"
WDJ_BASE = "https://www.wandoujia.com"
GH_BASE = "https://github.com"
GH_API = "https://api.github.com"
TRANS_API = "https://aidemo.youdao.com/trans"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"

MI_CATEGORIES = {
    "5": ("实用工具", "🛠", "#3B82F6"), "10": ("效率办公", "⚡", "#8B5CF6"),
    "2": ("聊天社交", "💬", "#10B981"), "27": ("影音视听", "🎬", "#EF4444"),
    "9": ("时尚购物", "🛍", "#F59E0B"), "12": ("学习教育", "📚", "#06B6D4"),
    "23": ("休闲创意", "🎨", "#EC4899"), "11": ("新闻资讯", "📰", "#6366F1"),
}
PERIODS = {
    "daily": ("每日榜", "近24小时热度"), "weekly": ("每周榜", "近7天热度"),
    "monthly": ("每月榜", "近30天热度"), "yearly": ("年度榜", "累计Stars总榜"),
}
# 海外子分类关键词规则（英文描述 -> 中文子分类）
SUBCAT_RULES = [
    ("AI工具", ["ai", "llm", "gpt", "machine learning", "neural", "chatbot", "agent", "diffusion"]),
    ("开发工具", ["developer", "framework", "library", "sdk", "api", "cli", "compiler", "editor", "ide", "debug", "code"]),
    ("效率工具", ["productivity", "note", "task", "todo", "calendar", "workflow", "automation", "download"]),
    ("影音娱乐", ["music", "video", "audio", "player", "streaming", "game", "media", "clipping", "podcast"]),
    ("安全隐私", ["security", "privacy", "encrypt", "vpn", "password", "firewall", "red-team", "pentest"]),
    ("网络工具", ["network", "proxy", "dns", "http", "server", "web", "browser", "crawler"]),
    ("设计创意", ["design", "ui", "image", "photo", "draw", "figma", "icon", "font"]),
    ("实用工具", ["tool", "utility", "file", "backup", "sync", "converter", "manager", "launcher"]),
]
HIGHLIGHT_HINTS = ["支持", "免费", "无广告", "离线", "一键", "智能", "专业", "快速", "安全", "多平台", "同步", "自定义", "高清", "批量", "开源", "跨平台", "open-source", "free", "fast", "lightweight", "support"]

# 翻译缓存
_trans_cache = {}


def fetch(url, retries=2, timeout=15, headers=None, post_data=None):
    h = {"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9"}
    if headers:
        h.update(headers)
    for i in range(retries + 1):
        try:
            if post_data:
                data = urllib.parse.urlencode(post_data).encode()
                req = Request(url, data=data, headers=h)
            else:
                req = Request(url, headers=h)
            with urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", "ignore")
        except (URLError, HTTPError, TimeoutError) as e:
            if i == retries:
                print(f"  [跳过] {url[:55]} -> {str(e)[:40]}")
                return None
            time.sleep(0.8 * (i + 1) + random.random() * 0.4)
    return None


def translate(text):
    """有道AI翻译：英文->中文。失败返回原文。"""
    if not text or not re.search(r"[a-zA-Z]{3}", text):
        return text
    key = text[:200]
    if key in _trans_cache:
        return _trans_cache[key]
    try:
        url = f"{TRANS_API}?q={urllib.parse.quote(text[:300])}&from=en&to=zh-CHS"
        raw = fetch(url, retries=1, timeout=10)
        if raw:
            d = json.loads(raw)
            result = d.get("translation", [""])[0]
            if result:
                _trans_cache[key] = result
                time.sleep(0.12)
                return result
    except Exception:
        pass
    _trans_cache[key] = text
    return text


def subcategory(text):
    """按关键词给海外应用划分子分类"""
    low = (text or "").lower()
    best, best_score = "实用工具", 0
    for cat, kws in SUBCAT_RULES:
        score = sum(1 for kw in kws if kw in low)
        if score > best_score:
            best, best_score = cat, score
    return best


def eval_badges(app):
    """评价体系：根据热度/增长/来源给应用打标签"""
    badges = []
    metric = app.get("metric", "")
    m = re.search(r"([\d,]+)", metric)
    stars_today = int(m.group(1).replace(",", "")) if m else 0
    rank = app.get("rank", 99)
    period = app.get("period", "daily")
    is_cumulative = "⭐" in metric  # 累计stars（Topics/年度）而非日增长
    # 最爆：日增长>=600 或 累计stars>=2万
    if (not is_cumulative and stars_today >= 600) or (is_cumulative and stars_today >= 20000):
        badges.append("🔥最爆")
    # 最热：周/月榜前3（可与最爆叠加）
    if period in ("weekly", "monthly") and rank <= 3:
        badges.append("📈最热")
    # 最潜：新星高增长（无其他标签时）
    if not badges and period == "daily" and not is_cumulative and rank <= 15 and 50 <= stars_today < 600:
        badges.append("🚀最潜")
    # 年度经典
    if period == "yearly" and rank <= 5:
        badges.append("🏆经典")
    # 国内榜单前3
    if app.get("region") == "domestic" and rank <= 3:
        badges.append("⭐优选")
    return badges[:2]


def core_from(text, name):
    if not text:
        return f"{name} — 值得体验的实用应用"
    first = re.split(r"[。；;]", text)[0].strip()
    if len(first) <= 72:
        return first
    cut = first[:72]
    pos = max(cut.rfind("，"), cut.rfind("、"), cut.rfind(" "))
    return (cut[:pos] if pos > 40 else cut) + "…"


def highlights_from(text):
    if not text:
        return ["轻量好用，上手简单"]
    sentences = [s.strip() for s in re.split(r"[。；;！!\n]", text) if len(s.strip()) >= 8]
    if not sentences:
        return [text[:40] + ("…" if len(text) > 40 else "")]
    scored = sorted(((sum(1 for h in HIGHLIGHT_HINTS if h.lower() in s.lower()), s) for s in sentences), key=lambda x: -x[0])
    out = []
    for _, s in scored[:3]:
        clean = " ".join(s.split())
        out.append(clean[:46] + ("…" if len(clean) > 46 else ""))
    return out


def make_app(app_id, name, icon, cat_id, cat_name, core, desc, highlights, url, platform, source_name,
             source_url, region, period, rank, metric="", subcat="", translated=False):
    app = {
        "id": app_id, "name": name, "icon": icon, "iconLetter": name[:1].upper(),
        "categoryId": cat_id, "category": cat_name, "subCategory": subcat,
        "core": core, "description": desc, "highlights": highlights,
        "downloadUrl": url,
        "source": {"platform": platform, "name": source_name, "url": source_url},
        "region": region, "period": period, "rank": rank, "metric": metric,
        "translated": translated,
    }
    app["badges"] = eval_badges(app)
    return app


# ---------- 国内源 ----------

def scrape_xiaomi(per_cat):
    results = []
    for cat_id, (cat_name, emoji, color) in MI_CATEGORIES.items():
        html = fetch(f"{MI_BASE}/category/{cat_id}")
        if not html:
            continue
        soup = BeautifulSoup(html, "html.parser")
        seen = set()
        for li in soup.select("ul.applist li")[:per_cat]:
            a = li.select_one('a[href*="/details?id="]')
            if not a:
                continue
            pkg = a["href"].split("id=")[-1].strip()
            if pkg in seen:
                continue
            seen.add(pkg)
            name = li.select_one("h5").get_text(strip=True) if li.select_one("h5") else ""
            img = li.select_one("img")
            icon = (img.get("data-src") or img.get("src") or "") if img else ""
            detail = fetch(f"{MI_BASE}/details?id={pkg}", retries=1, timeout=10)
            desc = ""
            if detail:
                s2 = BeautifulSoup(detail, "html.parser")
                meta = s2.find("meta", attrs={"name": "description"})
                if meta:
                    desc = re.sub(r"^小米应用商店提供.*?免费下载[,，]", "", meta.get("content", "")).strip()
            results.append(make_app(pkg, name, icon.replace("http://", "https://"), cat_id, cat_name,
                core_from(desc, name), desc or f"{name}是一款{cat_name}类应用。", highlights_from(desc),
                f"{MI_BASE}/details?id={pkg}", "小米应用商店", f"{cat_name}·热门榜",
                f"{MI_BASE}/category/{cat_id}", "domestic", "daily", len(results) + 1))
            time.sleep(0.15 + random.random() * 0.2)
        print(f"  小米/{cat_name}: 累计 {len(results)}")
    return results


def scrape_yingyongbao(limit):
    """应用宝首页榜单"""
    html = fetch(YYB_BASE)
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    pkgs = []
    for a in soup.select('a[href*="/appdetail/"]'):
        pkg = a["href"].split("/appdetail/")[-1].strip()
        if pkg and pkg not in pkgs:
            pkgs.append(pkg)
    results = []
    for pkg in pkgs[:limit]:
        detail = fetch(f"{YYB_BASE}/appdetail/{pkg}", retries=1, timeout=10)
        if not detail:
            continue
        s2 = BeautifulSoup(detail, "html.parser")
        meta = s2.find("meta", attrs={"name": "description"})
        desc = meta.get("content", "") if meta else ""
        title = s2.title.get_text() if s2.title else ""
        name = title.split("下载")[0].strip() if "下载" in title else title[:20]
        results.append(make_app(pkg, name, "", "appstore", "应用宝精选",
            core_from(desc, name), desc or f"{name} — 应用宝热门应用", highlights_from(desc),
            f"{YYB_BASE}/appdetail/{pkg}", "应用宝", "首页热门榜", YYB_BASE,
            "domestic", "daily", len(results) + 1, subcat="精品推荐"))
        time.sleep(0.15 + random.random() * 0.2)
    print(f"  应用宝: {len(results)}")
    return results


def scrape_wandoujia(limit):
    """豌豆荚分类榜"""
    results = []
    for cat in ["app", "game"]:
        html = fetch(f"{WDJ_BASE}/category/{cat}")
        if not html:
            continue
        soup = BeautifulSoup(html, "html.parser")
        seen = set()
        for card in soup.select("li.card"):
            a = card.select_one("a[href*='/app/']")
            name_el = card.select_one(".name")
            if not a or not name_el:
                continue
            link = a["href"]
            name = name_el.get_text(strip=True)
            if name in seen or name == "****":
                continue
            seen.add(name)
            desc_el = card.select_one(".desc") or card.select_one(".description")
            desc = desc_el.get_text(strip=True) if desc_el else ""
            results.append(make_app(f"wdj:{link}", name, "", "wandoujia", "豌豆荚精选",
                core_from(desc, name), desc or f"{name} — 豌豆荚热门应用", highlights_from(desc),
                link if link.startswith("http") else WDJ_BASE + link, "豌豆荚", f"{'应用' if cat=='app' else '游戏'}热门榜",
                f"{WDJ_BASE}/category/{cat}", "domestic", "daily", len(results) + 1, subcat="精品推荐"))
            if len(results) >= limit:
                break
            time.sleep(0.1)
    print(f"  豌豆荚: {len(results)}")
    return results


# ---------- 外网源 ----------

PERIOD_GH_PARAM = {"daily": "daily", "weekly": "weekly", "monthly": "monthly"}


def gh_trending(period, langs=("kotlin", "java", "python", "typescript")):
    results = []
    seen = set()
    for lang in langs:
        url = f"{GH_BASE}/trending/{lang}?since={PERIOD_GH_PARAM[period]}"
        html = fetch(url)
        if not html:
            continue
        soup = BeautifulSoup(html, "html.parser")
        for art in soup.select("article.Box-row"):
            h = art.select_one("h2 a")
            if not h:
                continue
            path = h.get("href", "").strip()
            if path in seen:
                continue
            seen.add(path)
            desc_el = art.select_one("p")
            desc = desc_el.get_text(" ", strip=True) if desc_el else ""
            today = art.select_one("span.d-inline-block.float-sm-right")
            metric = today.get_text(" ", strip=True) if today else ""
            # 翻译
            cn_name = translate(path.split("/")[-1].replace("-", " ").replace("_", " ").title())
            cn_core = translate(core_from(desc, cn_name))
            cn_desc = translate(desc) if desc else cn_core
            cn_highlights = [translate(h) for h in highlights_from(desc)] + [f"GitHub 开源 · {lang.capitalize()}"]
            results.append(make_app(f"gh:{path}", cn_name, "", "overseas", "海外精选",
                cn_core, cn_desc, cn_highlights, f"{GH_BASE}{path}", "GitHub Trending",
                f"{lang.capitalize()} · {PERIODS[period][0]}", url, "overseas", period, 0,
                metric=metric, subcat=subcategory(desc), translated=True))
        time.sleep(0.3)
    def star_num(s):
        m = re.search(r"([\d,]+)", s or "")
        return int(m.group(1).replace(",", "")) if m else 0
    results.sort(key=lambda x: -star_num(x["metric"]))
    for i, a in enumerate(results[:20], 1):
        a["rank"] = i
    return results[:20]


def gh_yearly(limit=20):
    url = f"{GH_API}/search/repositories?q=topic:android+topic:app+stars:%3E500&sort=stars&order=desc&per_page={limit}"
    raw = fetch(url, headers={"Accept": "application/vnd.github+json"})
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except Exception:
        return []
    results = []
    for i, repo in enumerate(data.get("items", []), 1):
        desc = repo.get("description") or ""
        cn_name = translate(repo.get("name", "").replace("-", " ").replace("_", " ").title())
        cn_core = translate(core_from(desc, cn_name))
        cn_desc = translate(desc) if desc else cn_core
        metric = f"⭐ {repo.get('stargazers_count', 0):,}"
        results.append(make_app(f"gh:{repo.get('full_name','')}", cn_name, "", "overseas", "海外精选",
            cn_core, cn_desc, [translate(h) for h in highlights_from(desc)] + [metric, f"语言: {repo.get('language') or '多语言'}"],
            repo.get("html_url", ""), "GitHub Search", "年度热门开源应用", url, "overseas", "yearly", i,
            metric=metric, subcat=subcategory(desc), translated=True))
    return results


def gh_topics(limit=15):
    """GitHub Topics 补充更多海外应用"""
    results = []
    for topic in ["android-app", "productivity", "open-source"]:
        url = f"{GH_API}/search/repositories?q=topic:{topic}+stars:%3E200&sort=stars&per_page={limit}"
        raw = fetch(url, headers={"Accept": "application/vnd.github+json"}, retries=1)
        if not raw:
            continue
        try:
            data = json.loads(raw)
        except Exception:
            continue
        for repo in data.get("items", [])[:limit]:
            desc = repo.get("description") or ""
            cn_name = translate(repo.get("name", "").replace("-", " ").replace("_", " ").title())
            cn_core = translate(core_from(desc, cn_name))
            metric = f"⭐ {repo.get('stargazers_count', 0):,}"
            results.append(make_app(f"gh:{repo.get('full_name','')}", cn_name, "", "overseas", "海外精选",
                cn_core, translate(desc) if desc else cn_core,
                [translate(h) for h in highlights_from(desc)] + [metric],
                repo.get("html_url", ""), "GitHub Topics", f"{topic}·精选", url, "overseas", "daily",
                len(results) + 1, metric=metric, subcat=subcategory(desc), translated=True))
        time.sleep(0.5)
    return results[:25]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-cat", type=int, default=12, help="小米每分类抓取数")
    ap.add_argument("--yyb", type=int, default=15)
    ap.add_argument("--wdj", type=int, default=15)
    ap.add_argument("--out", default="../app/src/main/assets/apps.json")
    args = ap.parse_args()

    apps = []
    print("=== 国内源 ===")
    apps += scrape_xiaomi(args.per_cat)
    apps += scrape_yingyongbao(args.yyb)
    apps += scrape_wandoujia(args.wdj)

    print("\n=== 外网源（含翻译） ===")
    for period in ["daily", "weekly", "monthly"]:
        batch = gh_trending(period)
        print(f"  {PERIODS[period][0]}: {len(batch)}")
        apps += batch
        time.sleep(0.3)
    yearly = gh_yearly()
    print(f"  年度榜: {len(yearly)}")
    apps += yearly
    topics = gh_topics()
    print(f"  Topics补充: {len(topics)}")
    apps += topics

    categories = [{"id": cid, "name": n, "emoji": e, "color": c} for cid, (n, e, c) in MI_CATEGORIES.items()]
    categories += [
        {"id": "appstore", "name": "应用宝精选", "emoji": "🐧", "color": "#12B7F5"},
        {"id": "wandoujia", "name": "豌豆荚精选", "emoji": "🫛", "color": "#7CB342"},
        {"id": "overseas", "name": "海外精选", "emoji": "🌍", "color": "#0EA5E9"},
    ]
    subcats = sorted(set(a["subCategory"] for a in apps if a["subCategory"]))
    periods = [{"id": pid, "name": n, "desc": d} for pid, (n, d) in PERIODS.items()]
    tz = timezone(timedelta(hours=8))
    payload = {
        "version": "0.2", "updatedAt": datetime.now(tz).strftime("%Y-%m-%d %H:%M"),
        "appName": "星探 StarFind", "categories": categories,
        "subcategories": subcats, "periods": periods, "apps": apps,
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    domestic = sum(1 for a in apps if a["region"] == "domestic")
    overseas = sum(1 for a in apps if a["region"] == "overseas")
    translated = sum(1 for a in apps if a["translated"])
    print(f"\n✅ 产出 {len(apps)} 应用 (国内{domestic}/外网{overseas}, 翻译{translated}) -> {args.out}")


if __name__ == "__main__":
    main()
