#!/usr/bin/env python3
"""
星探 StarFind 上线前严格测试套件
覆盖：数据完整性 / 双语文案 / 亮点质量 / 评价体系 / 报告结构 / 构建产物 / 云端同步
用法：python3 tests/strict_test.py
"""
import json
import os
import re
import sys
import zipfile
import subprocess
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "app", "src", "main", "assets", "apps.json")
APK = None
apks = [os.path.join(ROOT, f) for f in os.listdir(ROOT)
        if f.startswith("星探-") and f.endswith(".apk")]
if apks:
    APK = max(apks, key=os.path.getmtime)  # 选最新构建的 APK

PASS, FAIL, WARN = [], [], []

def check(cond, name, detail=""):
    (PASS if cond else FAIL).append((name, detail))
    print(f"{'  ✓' if cond else '  ✗'} {name}" + (f" — {detail}" if detail else ""))

def warn(cond, name, detail=""):
    if not cond:
        WARN.append((name, detail))
        print(f"  ⚠ {name}" + (f" — {detail}" if detail else ""))

print("=" * 60)
print("星探 StarFind 严格测试套件")
print("=" * 60)

d = json.load(open(DATA, encoding="utf-8"))
apps = d["apps"]
overseas = [a for a in apps if a.get("region") == "overseas"]
domestic = [a for a in apps if a.get("region") == "domestic"]

# ========== 1. 数据完整性 ==========
print("\n【1. 数据完整性】")
check(d.get("version") in ("0.6", "0.7", "0.8", "1.0"), "版本号", d.get("version", "缺失"))
check(len(apps) >= 200, "应用数量", f"{len(apps)} 个")
check(len(d.get("categories", [])) > 0, "分类数据", f"{len(d.get('categories', []))} 个")
check(len(d.get("periods", [])) == 4, "四周期数据", f"{len(d.get('periods', []))} 个")

# 必填字段
required = ["id", "name", "core", "categoryId", "category", "downloadUrl", "source", "region", "period", "rank"]
missing = []
for i, a in enumerate(apps):
    for k in required:
        if k not in a or a[k] in (None, ""):
            missing.append(f"#{i}.{k}")
check(not missing, "必填字段完整", f"缺失 {len(missing)}: {missing[:5]}" if missing else "全部完整")

# 同 ID 可跨周期重复（同一应用出现在日/周/月/年榜），但同 ID+周期不可重复
keys = [(a["id"], a.get("period")) for a in apps]
dups = len(keys) - len(set(keys))
check(dups == 0, "应用ID+周期唯一", f"{len(keys)} 组合，重复 {dups}")
# core 必须有实质中文内容（不能只有英文缩写）
thin_core = [a["name"] for a in apps if len(a.get("core", "").strip()) <= 5]
check(not thin_core, "核心功能有实质内容", f"过短 {len(thin_core)}: {thin_core[:5]}" if thin_core else "全部充实")

# domain 合法
bad_url = [a["name"] for a in apps if not str(a.get("downloadUrl", "")).startswith("http")]
check(not bad_url, "下载链接合法", f"异常 {len(bad_url)}" if bad_url else "全部合法")

# ========== 2. 周期与地域 ==========
print("\n【2. 周期与地域】")
periods = Counter(a.get("period") for a in apps)
print(f"    周期分布: {dict(periods)}")
check(all(p in periods for p in ["daily", "weekly", "monthly", "yearly"]), "四周期均有数据")
check(len(overseas) > 0 and len(domestic) > 0, "国内外均有数据", f"国内 {len(domestic)} / 海外 {len(overseas)}")

# 排名合理：采用全局连续排名（如小米96款应用 rank 1-96），只需在 1~总数范围
bad_rank = [a["name"] for a in apps if not isinstance(a.get("rank"), int) or a["rank"] < 1 or a["rank"] > len(apps)]
check(not bad_rank, "排名范围合理", f"异常 {len(bad_rank)}" if bad_rank else f"全部在 1~{len(apps)} 范围")

# ========== 3. 亮点质量 ==========
print("\n【3. 亮点质量】")
highlights = [h for a in apps for h in a.get("highlights", [])]
check(len(highlights) >= len(apps) * 1.9, "亮点数量", f"{len(highlights)} 条，平均每应用 {len(highlights)/len(apps):.1f}")
ellipsis = [h for h in highlights if "…" in h]
check(len(ellipsis) == 0, "无截断省略号", f"{len(ellipsis)} 条含省略号" if ellipsis else "0 条")
dup_core = [h for a in apps for h in a.get("highlights", []) if a.get("core", "")[:10] and a["core"][:10] in h]
check(len(dup_core) / len(highlights) < 0.2, "亮点与核心功能去重", f"重复率 {len(dup_core)/len(highlights)*100:.1f}%")
tech_labels = ("🎙️", "🤖", "🔓", "🌐", "📴", "🔒", "⚡", "🔌", "☁️", "🕸️", "🔍", "🎬", "🛡️", "⛓️", "🗄️", "🔧", "📊", "💰", "👴", "👨‍💻", "📚", "💼", "🎮", "🏠", "⭐", "✅", "🚀", "🟢", "✨", "💡", "🎯", "🏆", "📈", "📺", "🎧")
with_label = [h for h in highlights if any(h.startswith(t) for t in tech_labels)]
check(len(with_label) / len(highlights) > 0.9, "亮点结构化标签", f"{len(with_label)/len(highlights)*100:.1f}% 带维度标签（含兜底）")
# 严格：至少 65% 是实质维度标签（非兜底）
substantive = [h for h in highlights if any(h.startswith(t) for t in tech_labels if t not in ("✨", "💡", "🎯"))]
check(len(substantive) / len(highlights) > 0.65, "亮点实质标签", f"{len(substantive)/len(highlights)*100:.1f}% 带实质维度标签")

# ========== 4. 双语原文（海外） ==========
print("\n【4. 双语原文（海外应用）】")
with_orig_name = [a for a in overseas if a.get("originalName")]
with_orig_desc = [a for a in overseas if a.get("originalDescription")]
check(len(with_orig_name) == len(overseas), "海外原名覆盖", f"{len(with_orig_name)}/{len(overseas)}")
check(len(with_orig_desc) / len(overseas) > 0.85, "海外英文简介覆盖", f"{len(with_orig_desc)}/{len(overseas)} ({len(with_orig_desc)/len(overseas)*100:.0f}%)")
check(all(a.get("translated") for a in overseas), "海外翻译标记", f"{sum(1 for a in overseas if a.get('translated'))}/{len(overseas)}")
# 中文不得为空
empty_cn = [a["name"] for a in overseas if not a.get("core") or not re.search(r"[\u4e00-\u9fff]", a["core"])]
check(not empty_cn, "中文翻译非空", f"异常 {len(empty_cn)}" if empty_cn else "全部有中文")
# 英文简介应为英文（按累计字母数判断，避免"Supports ARM64"这类短单词误判）
bad_en = [a["name"] for a in overseas if a.get("originalDescription")
          and sum(c.isalpha() and ord(c) < 128 for c in a["originalDescription"]) < 15]
check(not bad_en, "英文简介为英文", f"异常 {len(bad_en)}" if bad_en else "全部为英文")

# ========== 5. 评价体系 ==========
print("\n【5. 评价体系】")
badges = [b for a in apps for b in a.get("badges", [])]
valid_badges = {"🔥最爆", "🚀最潜", "📈最热", "🏆经典", "⭐优选"}
invalid = set(badges) - valid_badges
check(not invalid, "标签值合法", f"非法: {invalid}" if invalid else f"全部合法: {dict(Counter(badges))}")

# ========== 6. 报告结构 ==========
print("\n【6. 报告结构】")
r = d.get("reports")
check(r is not None, "报告数据存在")
if r:
    check(all(k in r for k in ["daily", "weekly", "monthly", "yearly"]), "四份周期报告")
    check(len(r.get("globalInsights", [])) >= 3, "全局洞察", f"{len(r.get('globalInsights', []))} 条")
    check(len(r.get("dataSources", [])) > 0, "数据源构成")
    for p in ["daily", "weekly", "monthly", "yearly"]:
        sec = r.get(p, {})
        check(bool(sec.get("insight")) and len(sec.get("picks", [])) > 0, f"{p} 报告内容",
              f"insight {'有' if sec.get('insight') else '无'}, picks {len(sec.get('picks', []))}")

# ========== 7. 构建产物 ==========
print("\n【7. 构建产物】")
check(APK is not None, "APK 存在", os.path.basename(APK) if APK else "未找到")
if APK:
    check(os.path.getsize(APK) > 10 * 1024 * 1024, "APK 体积", f"{os.path.getsize(APK)/1024/1024:.1f} MB")
    # 签名验证
    signer = "/opt/android-sdk/build-tools/35.0.0/apksigner"
    if os.path.exists(signer):
        ret = subprocess.run([signer, "verify", APK], capture_output=True)
        check(ret.returncode == 0, "APK 签名有效")
    # 内置数据一致性
    with zipfile.ZipFile(APK) as z:
        apk_data = json.loads(z.read("assets/apps.json"))
        check(apk_data.get("version") == d.get("version"), "APK 内置数据版本一致", apk_data.get("version"))
        check(len(apk_data.get("apps", [])) == len(apps), "APK 内置应用数一致")
    # 版本号
    gradle = open(os.path.join(ROOT, "app", "build.gradle.kts")).read()
    vn = re.search(r'versionName = "([^"]+)"', gradle)
    vc = re.search(r'versionCode = (\d+)', gradle)
    check(bool(vn and vc), "Gradle 版本号", f"v{vn.group(1) if vn else '?'} code {vc.group(1) if vc else '?'}")
    # App 版本与数据版本解耦：1.0.x 修复版共用 1.0 数据格式
    data_ver = str(d.get("version"))
    compatible = bool(vn) and (vn.group(1) == data_ver or vn.group(1).startswith(data_ver + "."))
    check(compatible, "版本名与数据版本兼容",
          f"gradle {vn.group(1) if vn else '?'} vs data {data_ver}")

# ========== 8. 源码一致性 ==========
print("\n【8. 源码一致性】")
# 三份数据文件一致
for p in ["docs/apps.json", "apps-preview.json"]:
    fp = os.path.join(ROOT, p)
    if os.path.exists(fp):
        other = json.load(open(fp, encoding="utf-8"))
        check(other == d, f"{p} 与 assets 一致")
# workflow 包含 restore_en
wf = open(os.path.join(ROOT, ".github", "workflows", "daily-update.yml")).read()
check("restore_en.py" in wf, "workflow 含英文恢复步骤")
check("apps-preview.json" in wf, "workflow 同步 preview 数据")
# Repository 首选 GitHub Pages（数据新鲜度最好），且避开 @main 作为首选
repo = open(os.path.join(ROOT, "app", "src", "main", "java", "com", "appradar", "app", "Repository.kt")).read()
first_url = re.search(r"DEFAULT_SOURCES = listOf\(\s*\"([^\"]+)\"", repo)
check(first_url and "github.io" in first_url.group(1), "默认源为 GitHub Pages", first_url.group(1) if first_url else "未找到")
check("Accept-Encoding" in repo and "gzip" in repo, "启用 gzip 压缩传输")
check("GZIPInputStream" in repo, "gzip 解压处理")

# ========== 汇总 ==========
print("\n" + "=" * 60)
print(f"结果: {len(PASS)} 通过 / {len(FAIL)} 失败 / {len(WARN)} 警告")
if FAIL:
    print("\n失败项:")
    for name, detail in FAIL:
        print(f"  ✗ {name}: {detail}")
if WARN:
    print("\n警告项:")
    for name, detail in WARN:
        print(f"  ⚠ {name}: {detail}")
print("=" * 60)
sys.exit(1 if FAIL else 0)
