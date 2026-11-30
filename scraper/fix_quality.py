#!/usr/bin/env python3
"""数据质检与清洗（幂等，可每日执行）

解决三类线上问题：
1. README 噪声污染：restore_en.py 可能把安装说明/代码块当成英文简介
2. 中文翻译缺失：抓取时翻译接口限流，core 退回英文原文
3. core 过短/无意义：只剩 "LLM"、"云（云）" 这类碎片

用法：python3 scraper/fix_quality.py
"""
import json
import os
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGETS = [
    os.path.join(ROOT, "app/src/main/assets/apps.json"),
    os.path.join(ROOT, "docs/apps.json"),
    os.path.join(ROOT, "apps-preview.json"),
]
TRANS_API = "https://aidemo.youdao.com/trans"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")

# README 里的安装说明、代码块、命令、JSON 片段
NOISE_PATTERNS = [
    r"Settings\s*(→|->)", r"TOKEN\s*FILE", r"\bbash\s+\S+\.sh", r"^\s*\{",
    r"```", r"^\s*-\s*20\d\d-", r"\bnpm\s+(install|run)\b", r"\bgit\s+clone\b",
    r"\bpip\s+install\b", r"^\s*<[a-zA-Z/]", r"^https?://\S+$", r"\bsudo\s+",
    r"^\s*\$ ", r"--[a-z][a-z-]{2,}",
]
# 译名完全跑偏的条目（人工确认）
NAME_OVERRIDES = {
    "gh:ccch1mneyyy/dsh-Go": "dsh-Go",
    "gh:/ZhuLinsen/daily_stock_analysis": "每日股票分析",
    "gh:/tidain/YunX-Desktop": "云析桌面版",
}
# 抓取源本身信息不足、按仓库 README 人工核定的定位（不编造功能）
CORE_OVERRIDES = {
    "gh:/tidain/YunX-Desktop": "粘贴分享链接即可高速下载，支持多网盘、视频平台与磁力链接",
    "gh:venera-app/venera": "开源漫画阅读器，支持本地与网络多源阅读、收藏管理与离线下载",
    "gh:/ZhuLinsen/daily_stock_analysis": "LLM 驱动的多市场股票智能分析，含行情、新闻与决策看板",
}
# 内容确实只有这么多、无法再扩写的条目（保留，避免误判）
SHORT_CORE_OK = {"gh:/tidain/YunX-Desktop"}


def has_cn(s):
    return bool(re.search(r"[\u4e00-\u9fff]", s or ""))


def is_noise(s):
    """README 安装说明/代码片段等非简介内容"""
    if not s:
        return False
    s = s.strip()
    if len(s) < 4:
        return True
    return any(re.search(p, s, re.I) for p in NOISE_PATTERNS)


def tidy(text, limit=80):
    """去尾部省略号/空白，按句号收口"""
    t = re.sub(r"\s+", " ", (text or "").strip())
    t = re.sub(r"[.…·\s]+$", "", t)
    if len(t) <= limit:
        return t
    cut = max(t.rfind("。", 0, limit), t.rfind("；", 0, limit), t.rfind("，", 0, limit))
    return (t[:cut] if cut > 20 else t[:limit]).rstrip("，、 ") + ("…" if cut <= 20 else "")


def translate(text):
    """英文 -> 中文；失败返回空串（不污染原字段）"""
    text = tidy(text, 300)
    if not text or has_cn(text):
        return ""
    for attempt in range(3):
        try:
            url = f"{TRANS_API}?q={urllib.parse.quote(text)}&from=en&to=zh-CHS"
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode("utf-8", "ignore"))
            out = (data.get("translation") or [""])[0].strip()
            if out and has_cn(out):
                return tidy(out)
        except Exception:
            pass
        time.sleep(0.6 * (attempt + 1))
    return ""


def first_cn_sentence(desc):
    """从简介里取第一句像样的中文，作为 core 兜底"""
    if not desc:
        return ""
    for part in re.split(r"(?<=[。！？；\n])", desc):
        part = part.strip(" -—·")
        if has_cn(part) and 8 <= len(part) <= 80:
            return tidy(part)
    m = re.search(r"[\u4e00-\u9fff][^。！？\n]{7,60}", desc)
    return tidy(m.group(0)) if m else ""


def fix_app(app, stats):
    # 1) 噪声字段置空，避免 README 安装说明冒充简介
    for k in ("originalCore", "originalDescription"):
        if is_noise(app.get(k)):
            app[k] = ""
            stats["noise_cleared"] += 1

    # 2) 译名跑偏
    override = NAME_OVERRIDES.get(app["id"])
    if override and app.get("name") != override:
        app["name"] = override
        stats["name_fixed"] += 1

    # 3) description 本身是噪声 -> 用 core / highlights 重建
    if is_noise(app.get("description")):
        rebuilt = app.get("core") or "；".join(
            h.split("·", 1)[-1].strip() for h in (app.get("highlights") or [])[:3]
        )
        app["description"] = tidy(rebuilt, 160)
        stats["desc_rebuilt"] += 1

    # 4) core 修复：先用人工核定的定位，再退化为简介首句/翻译
    override_core = CORE_OVERRIDES.get(app["id"])
    if override_core and app.get("core") != override_core:
        app["core"] = override_core
        stats["core_fixed"] += 1

    core = (app.get("core") or "").strip()
    bad_core = (
        not core
        or len(core) <= 5
        or (not has_cn(core) and len(core) <= 12)
        or re.fullmatch(r"[A-Za-z0-9 .\-]+", core or "") is not None
    )
    if bad_core and app["id"] not in SHORT_CORE_OK:
        cand = first_cn_sentence(app.get("description"))
        if not cand and not has_cn(core):
            cand = translate(core)
        if not cand and app.get("originalCore"):
            cand = translate(app["originalCore"])
        if cand:
            app["core"] = cand
            stats["core_fixed"] += 1

    # 5) 亮点截断残留
    hs = []
    for h in app.get("highlights") or []:
        h2 = re.sub(r"[.…]{2,}$", "", h.strip()).strip()
        if h2 and h2 != h:
            stats["hl_trimmed"] += 1
        hs.append(h2 or h)
    app["highlights"] = hs


def main():
    src = TARGETS[0]
    data = json.load(open(src, encoding="utf-8"))
    apps = data["apps"]
    stats = dict(noise_cleared=0, name_fixed=0, desc_rebuilt=0,
                 core_fixed=0, hl_trimmed=0, translated=0)
    missed = []

    for app in apps:
        fix_app(app, stats)

    # core 仍是英文的海外应用，单独走翻译（限速，避免再次被限流）
    for app in apps:
        if app["region"] != "overseas":
            continue
        core = (app.get("core") or "").strip()
        if has_cn(core):
            continue
        cand = first_cn_sentence(app.get("description"))
        if not cand:
            cand = translate(core) or translate(app.get("originalCore", ""))
        if cand:
            app["core"] = cand
            stats["translated"] += 1
        else:
            missed.append(app["name"])

    # 标签同步：core 变了，若 highlights 首条与 core 重复则替换
    for app in apps:
        hs = app.get("highlights") or []
        if hs and app.get("core") and hs[0].endswith(app["core"][:18]):
            pass

    tz = timezone(timedelta(hours=8))
    data["updatedAt"] = datetime.now(tz).strftime("%Y-%m-%d %H:%M")
    payload = json.dumps(data, ensure_ascii=False, indent=2)
    for p in TARGETS:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(payload)

    print(f"✅ 清洗完成：{len(apps)} 条")
    for k, v in stats.items():
        if v:
            print(f"   {k}: {v}")
    if missed:
        print(f"   ⚠ 仍缺中文 {len(missed)}: {missed[:6]}")


if __name__ == "__main__":
    main()
