#!/usr/bin/env python3
"""
恢复海外应用的英文原文（原名 + 英文简介）

数据源：jsdelivr CDN（国内可达）代理 GitHub 仓库 README.md
- 英文原名：从 id "gh:/owner/repo" 提取 repo 名（保留原样，如 Firecrawl）
- 英文简介：从 README.md 标题后的第一段实质英文描述提取

用法：
  python3 restore_en.py              # 抓取并写回 apps.json
  python3 restore_en.py --dry-run    # 只预览前 10 个，不写文件
"""
import json
import os
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "app", "src", "main", "assets", "apps.json")
JSDELIVR = "https://cdn.jsdelivr.net/gh/{repo}@{branch}/README.md"

# README 中要跳过的噪声行
NOISE_PREFIX = re.compile(
    r"^\s*(#|\[!\[|<img|<div|</div|<p|</p|<a|</a|<br|<h[1-6]|!\[|\[|-{3,}|\*{3,}|>"
    r"|English|中文|Français|Deutsch|Español|日本語|한국어| Português|Русский"
    r"|badge|shields\.io|img\.shields|travis|codecov|license|npm|pip install)", re.I
)


def fetch_readme(repo):
    """通过 jsdelivr 抓 README，依次尝试 main/master 分支（短超时）"""
    for branch in ("main", "master"):
        url = JSDELIVR.format(repo=repo, branch=branch)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            raw = urllib.request.urlopen(req, timeout=6).read().decode("utf-8", "ignore")
            if len(raw) > 100:
                return raw
        except Exception:
            continue
    return ""


def extract_en_desc(readme, app_name_cn):
    """从 README 提取描述性英文段落（20-300 字符），跳过 badge/banner 噪声"""
    lines = readme.split("\n")
    candidates = []
    # 描述性信号词：命中越多越可能是真正的简介
    desc_signals = re.compile(
        r"\b(is a|are a|is an|provides|enables|allows|helps|lets you|built for|"
        r"open.source|alternative|toolkit|framework|library|application|app for|"
        r"designed to|powered by|supports|automatically|seamlessly)\b", re.I
    )
    for line in lines:
        line = line.strip()
        if not line or len(line) < 25:
            continue
        # 跳过 HTML 标签占主导的行（<td、src=、align=、<img 残骸等）
        if re.search(r"<[a-z]+|\bsrc\s*=|\balign\s*=|\bwidth\s*=|\bvalign\s*=|\bhref\s*=", line, re.I):
            continue
        # 跳过 markdown 表格行/分隔行（| xxx | 或 ---|---）
        if line.startswith("|") or re.match(r"^\|?\s*:?-{3,}", line):
            continue
        if NOISE_PREFIX.match(line):
            continue
        # 去掉 markdown 标记
        clean = re.sub(r"[#*`>\[\]()_]", " ", line)
        clean = re.sub(r"<[^>]+>", " ", clean)
        clean = re.sub(r"https?://\S+", "", clean)  # 去 URL
        clean = re.sub(r"\s+", " ", clean).strip()
        # 必须是英文为主（字母占比高），且不含大量中文
        letters = sum(c.isalpha() and ord(c) < 128 for c in clean)
        cn = sum("\u4e00" <= c <= "\u9fff" for c in clean)
        if letters < 25 or cn > 3:
            continue
        # 跳过纯链接/纯代码块/安装命令
        if clean.startswith(("pip ", "npm ", "http", "docker ", "git ")) or clean.count("http") > 2:
            continue
        # 计算描述性得分
        signal_count = len(desc_signals.findall(clean))
        if signal_count == 0 and len(clean) < 50:
            continue
        candidates.append((signal_count, clean))
        if len(candidates) >= 12:
            break
    if not candidates:
        return ""
    # 优先选描述性信号多的，其次长度适中（40-250）
    def score(item):
        sig, s = item
        length_bonus = 2 if 40 <= len(s) <= 250 else 0
        return sig * 3 + length_bonus + min(len(s) / 100, 2)
    candidates.sort(key=score, reverse=True)
    desc = candidates[0][1]
    if len(desc) > 300:
        desc = desc[:300].rsplit(" ", 1)[0] + "…"
    return desc


def repo_from_id(app_id):
    """兼容 gh:/owner/repo 与 gh:owner/repo 两种格式 -> owner/repo"""
    m = re.match(r"gh:/*([^/]+/.+)", app_id or "")
    return m.group(1) if m else ""


def original_name(app_id, current_name):
    """从 id 恢复英文原名；已经是英文的保持不动"""
    repo = repo_from_id(app_id)
    if not repo:
        return current_name
    name = repo.split("/")[-1]
    # 已经是英文名（Firecrawl/minimind）直接用；中文译名则替换为 repo 名
    if re.search(r"[\u4e00-\u9fff]", current_name):
        # repo 名转成可读形式：kebab-case -> 保留原样（GitHub 项目名通常小写带连字符）
        return name
    return current_name


def main():
    dry_run = "--dry-run" in sys.argv
    d = json.load(open(DATA_PATH, encoding="utf-8"))
    overseas = [a for a in d["apps"] if a.get("region") == "overseas"]

    # 并发抓取所有 README（限流 12 线程），避免串行等待
    limit = 10 if dry_run else len(overseas)
    subset = overseas[:limit]
    repos = [repo_from_id(a.get("id", "")) for a in subset]
    readme_map = {}
    with ThreadPoolExecutor(max_workers=12) as pool:
        futures = {}
        for a, repo in zip(subset, repos):
            if repo:
                futures[pool.submit(fetch_readme, repo)] = repo
        for fut in as_completed(futures):
            readme_map[futures[fut]] = fut.result()

    stats = {"name": 0, "desc": 0, "fail": 0}
    for i, a in enumerate(subset):
        repo = repos[i]
        # ① 恢复英文原名
        en_name = original_name(a.get("id", ""), a["name"])
        a["originalName"] = en_name
        if en_name != a["name"]:
            stats["name"] += 1

        # ② 恢复英文简介（从并发抓取结果）
        readme = readme_map.get(repo, "")
        en_desc = extract_en_desc(readme, a["name"]) if readme else ""

        a["originalDescription"] = en_desc
        a["originalCore"] = en_desc[:120] if en_desc else ""
        if en_desc:
            stats["desc"] += 1
        else:
            stats["fail"] += 1

        if dry_run:
            print(f"【{a['name']}】 -> {en_name}")
            print(f"  英文简介: {en_desc[:150] or '(未获取)'}")
            print()

    print(f"处理 {len(overseas)} 个海外应用：恢复原名 {stats['name']}，英文简介 {stats['desc']}，失败 {stats['fail']}")

    if not dry_run:
        json.dump(d, open(DATA_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print(f"✅ 已写回 {DATA_PATH}")


if __name__ == "__main__":
    main()
