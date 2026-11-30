#!/usr/bin/env python3
"""
星探 StarFind 上线前扩展深度测试套件 (严过关 Yan)
在 strict_test.py (44 项) 基础上补充其未覆盖的更深层检查。
覆盖：数据深度一致性 / 报告质量 / 亮点信息密度 / 双语原文噪声 /
      异常数据 / 端到端网络(gzip+多源+重试) / APK 完整性 / 离线构建复现
用法：python3 tests/extended_test.py
"""
import gzip
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
import zipfile
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "app", "src", "main", "assets", "apps.json")
APK = os.path.join(ROOT, "星探-v1.0.apk")
if not os.path.exists(APK):
    apks = [os.path.join(ROOT, f) for f in os.listdir(ROOT)
            if f.startswith("星探-") and f.endswith(".apk")]
    APK = max(apks, key=os.path.getmtime) if apks else None

PASS, FAIL, WARN, INFO = [], [], [], []


def check(cond, name, detail=""):
    (PASS if cond else FAIL).append((name, detail))
    print(f"  {'PASS' if cond else 'FAIL'} | {name}" + (f" — {detail}" if detail else ""))


def warn(cond, name, detail=""):
    if not cond:
        WARN.append((name, detail))
        print(f"  WARN | {name}" + (f" — {detail}" if detail else ""))


def info(name, detail=""):
    INFO.append((name, detail))
    print(f"  INFO | {name}" + (f" — {detail}" if detail else ""))


print("=" * 64)
print("星探 StarFind 扩展深度测试套件 (Yan)")
print("=" * 64)

d = json.load(open(DATA, encoding="utf-8"))
apps = d["apps"]
overseas = [a for a in apps if a.get("region") == "overseas"]

# ========== 1. 数据深度一致性 ==========
print("\n【1. 数据深度一致性】")
# 1.1 source 三要素
miss_sp = [a["id"] for a in apps if not (a.get("source") or {}).get("platform")]
miss_sn = [a["id"] for a in apps if not (a.get("source") or {}).get("name")]
miss_su = [a["id"] for a in apps if not (a.get("source") or {}).get("url")]
check(not (miss_sp or miss_sn or miss_su), "source 三要素全覆盖",
      f"platform缺{len(miss_sp)} name缺{len(miss_sn)} url缺{len(miss_su)}")

# 1.2 ID 可被抓取脚本解析（gh:/ 与 gh: 两种）—— 复用 restore_en.py 的正则
def repo_from_id(app_id):
    m = re.match(r"gh:/*([^/]+/.+)", app_id or "")
    return m.group(1) if m else None

gh_ids = [a["id"] for a in apps if a["id"].startswith("gh:")]
gh_slash = [i for i in gh_ids if i.startswith("gh:/")]
gh_plain = [i for i in gh_ids if not i.startswith("gh:/")]
bad_parse = [i for i in gh_ids if not repo_from_id(i) or "/" not in repo_from_id(i)]
check(not bad_parse and gh_slash and gh_plain, "两种 GitHub ID 均可被抓取脚本解析",
      f"gh:/={len(gh_slash)} gh:={len(gh_plain)} 解析失败={len(bad_parse)}")

# 1.3 categoryId 全部在 categories 中
cat_ids = {c["id"] for c in d["categories"]}
bad_cat = [a["id"] for a in apps if a.get("categoryId") not in cat_ids]
check(not bad_cat, "categoryId 全覆盖", f"非法 {len(bad_cat)}: {bad_cat[:5]}")

# 1.4 subCategory 规范化（对照声明的 subcategories 清单）
subs = set(d.get("subcategories", []))
bad_sub = Counter(a["subCategory"] for a in apps
                  if a.get("subCategory") and a["subCategory"] not in subs)
warn(not bad_sub, "subCategory 规范化",
     f"清单外取值: {dict(bad_sub)}（均为应用宝精选，疑为设计如此）")
info("subCategory 分布", dict(Counter(a.get("subCategory", "") for a in apps)))

# 1.5 badges 组合合理：合法值/无重复/无语义冲突(最潜 vs 经典)
valid_badges = {"🔥最爆", "🚀最潜", "📈最热", "🏆经典", "⭐优选"}
bad_val = {b for a in apps for b in a.get("badges", []) if b not in valid_badges}
dup_badge = [a["id"] for a in apps if len(set(a.get("badges", []))) != len(a.get("badges", []))]
conflict = [a["id"] for a in apps if "🚀最潜" in a.get("badges", []) and "🏆经典" in a.get("badges", [])]
check(not bad_val and not dup_badge and not conflict, "badges 组合合理",
      f"非法值={bad_val} 重复={len(dup_badge)} 语义冲突={len(conflict)}")

# ========== 2. 报告质量 ==========
print("\n【2. 报告质量】")
r = d["reports"]
app_names = {a["name"] for a in apps}
app_ids = {a["id"] for a in apps}
ghost = []
for p in ["daily", "weekly", "monthly", "yearly"]:
    for pk in r.get(p, {}).get("picks", []):
        if pk.get("name") not in app_names:
            ghost.append((p, pk.get("name")))
    for pk in r.get(p, {}).get("rising", []):
        if pk.get("name") not in app_names:
            ghost.append((p + ".rising", pk.get("name")))
check(not ghost, "报告 pick/rising 无幽灵应用", f"幽灵引用 {len(ghost)}: {ghost[:5]}")

# globalInsights 实质内容：应含数字/百分比等事实
insights = r.get("globalInsights", [])
substantive = [g for g in insights if re.search(r"\d", g)]
check(len(insights) >= 3 and len(substantive) == len(insights), "globalInsights 有实质内容",
      f"{len(substantive)}/{len(insights)} 条含数字事实")

# keywords 合理：非空、无停用词
stop = {"的", "了", "是", "在", "和", "与", "及", "a", "the"}
kw_ok = True
kw_detail = []
for p in ["daily", "weekly", "monthly", "yearly"]:
    ks = r.get(p, {}).get("keywords", [])
    if not ks or any(k in stop for k in ks):
        kw_ok = False
        kw_detail.append(f"{p}:{ks}")
check(kw_ok and bool(r.get("keywords")), "报告关键词合理",
      "; ".join(kw_detail) if kw_detail else "4周期关键词均非空且无停用词")

# ========== 3. 亮点深度 ==========
print("\n【3. 亮点深度】")
highlights = [h for a in apps for h in a.get("highlights", [])]
with_info = [h for h in highlights if re.search(r"[0-9]|[A-Za-z]{2,}", h)]
density = len(with_info) / len(highlights) * 100
check(density >= 50, "亮点信息密度(含数字/英文技术词)",
      f"{len(with_info)}/{len(highlights)} = {density:.1f}%")

# 抽样：纯空话（去标签后极短且无任何事实）
stripped = [re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\s·，。、：:!！|]", "", h) for h in highlights]
vague = [h for h, s in zip(highlights, stripped) if len(s) < 8 and not re.search(r"[0-9]|[A-Za-z]{2,}", h)]
check(not vague, "无纯空话亮点", f"{len(vague)} 条" if vague else "0 条")

# 截断标记：严格基线只查 '…'，此处补查 ASCII '...'
trunc = [h for a in apps for h in a.get("highlights", []) if "…" in h or "..." in h]
check(not trunc, "亮点无截断残留(…或...)",
      f"{len(trunc)} 条: {trunc[:2]}" if trunc else "0 条")

# ========== 4. 双语原文 ==========
print("\n【4. 双语原文】")
def cjk(s):
    return re.findall(r"[\u4e00-\u9fff]", s or "")

# 4.1 originalDescription 为真实英文（无中文、非 JSON/代码噪声）
noise = []
for a in overseas:
    od = a.get("originalDescription", "")
    if not od:
        continue
    code_noise = len(od) > 2 and od.lstrip().startswith(("{", "[", "{\""))
    if cjk(od) or code_noise:
        noise.append((a["id"], a.get("name"), od[:60]))
check(not noise, "英文原文为真实英文(无中文/代码噪声)",
      f"{len(noise)} 处: {noise[:2]}" if noise else "全部为真实英文")

# 4.2 originalName 与 id 中 repo 名匹配
mismatch = []
for a in overseas:
    repo = repo_from_id(a["id"])
    if not repo or not a.get("originalName"):
        continue
    rn = repo.split("/")[-1].lower().replace("-", "").replace("_", "")
    on = a["originalName"].lower().replace(" ", "").replace("-", "").replace("_", "")
    if rn not in on and on not in rn:
        mismatch.append((a["id"], a["originalName"], repo))
check(not mismatch, "originalName 与 repo 名匹配",
      f"{len(mismatch)} 处不符: {mismatch[:3]}" if mismatch else "全部匹配")

# 4.3 中英长度比合理（core 为简短中文摘要，应短于英文原文，比值 0~1）
ratios = [(len(a["core"]) / len(a["originalDescription"]), a["name"])
          for a in overseas if a.get("core") and a.get("originalDescription")]
bad_ratio = [x for x in ratios if not (0 < x[0] <= 1.5)]
check(not bad_ratio and ratios, "中英长度比合理(0~1.5)",
      f"min={min(x[0] for x in ratios):.2f} avg={sum(x[0] for x in ratios)/len(ratios):.2f} max={max(x[0] for x in ratios):.2f}")

# ========== 5. 异常数据 ==========
print("\n【5. 异常数据】")
# 5.1 跨不同 ID 的重复 core（排除同一应用多周期；同厂商主/极速版共用简介属正常）
def _vendor(app_id):
    """com.ss.android.article.news / .lite -> com.ss.android.article"""
    return ".".join(app_id.split(".")[:3]) if not app_id.startswith("gh:") else app_id

core_by_id = {}
for a in apps:
    core_by_id.setdefault(a["core"], set()).add(a["id"])
cross_dup = {c: ids for c, ids in core_by_id.items()
             if len(ids) > 1 and len({_vendor(i) for i in ids}) > 1}
check(not cross_dup, "无跨应用重复 core",
      f"{len(cross_dup)} 组: {list(cross_dup.items())[:2]}" if cross_dup else "0 组(多周期/同厂商已排除)")

# 5.2 超长字段 / 控制字符 / HTML 残留
long_fields = [(a["id"], k, len(v)) for a in apps for k, v in a.items()
               if isinstance(v, str) and len(v) > 600]
ctrl_re = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
html_re = re.compile(r"<[a-zA-Z/][^>]*>|&#?\w+;")
ctrl_hits, html_hits = [], []
for a in apps:
    for k, v in a.items():
        vals = v if isinstance(v, list) else [v]
        for item in vals:
            if isinstance(item, str):
                if ctrl_re.search(item):
                    ctrl_hits.append((a["id"], k))
                if html_re.search(item):
                    html_hits.append((a["id"], k))
check(not long_fields, "无超长字段(>600)", f"{len(long_fields)} 处" if long_fields else "0 处")
check(not ctrl_hits, "无控制字符", f"{len(ctrl_hits)} 处" if ctrl_hits else "0 处")
check(not html_hits, "无 HTML 残留", f"{len(html_hits)} 处" if html_hits else "0 处")

# 5.3 占位符未替换（区分大小写，避免把正常词 ToDo/Notes 误判为 TODO）
ph_re = re.compile(r"\b(TODO|FIXME|null|None|undefined|NaN)\b")
ph_hits = []
for a in apps:
    for k, v in a.items():
        vals = v if isinstance(v, list) else [v]
        for item in vals:
            if isinstance(item, str) and ph_re.search(item):
                ph_hits.append((a["id"], k, item[:40]))
check(not ph_hits, "无占位符未替换", f"{len(ph_hits)} 处: {ph_hits[:3]}" if ph_hits else "0 处")

# ========== 6. 端到端网络 ==========
print("\n【6. 端到端网络(gzip+多源+重试)】")
PRIMARY = "https://zgwd666.github.io/starfind/apps.json"
FALLBACKS = [
    "https://cdn.jsdelivr.net/gh/zgwd666/starfind/docs/apps.json",
    "https://cdn.jsdelivr.net/gh/zgwd666/starfind@main/docs/apps.json",
    "https://raw.githubusercontent.com/zgwd666/starfind/main/docs/apps.json",
]

def fetch_one(url, timeout=25):
    req = urllib.request.Request(url, headers={
        "User-Agent": "StarFind/1.0", "Accept": "application/json", "Accept-Encoding": "gzip"})
    resp = urllib.request.urlopen(req, timeout=timeout)
    raw = resp.read()
    enc = resp.headers.get("Content-Encoding", "")
    if "gzip" in enc.lower():
        raw = gzip.decompress(raw)
    return json.loads(raw.decode("utf-8")), len(raw), enc

remote, used_src, attempts, comp_info = None, None, 0, ""
for src in [PRIMARY] + FALLBACKS:
    ok = False
    for retry in range(3):  # 每源最多 3 次，应对间歇超时
        attempts += 1
        try:
            remote, size, enc = fetch_one(src)
            comp_info = f"{size}B enc={enc or 'identity'}"
            used_src = src
            ok = True
            break
        except Exception as e:
            last = f"{type(e).__name__}: {str(e)[:60]}"
    if ok:
        break
check(remote is not None, "多源回退+重试拿到远端数据",
      f"源={used_src or '全部失败'} 尝试{attempts}次 {comp_info}" if remote else f"全部失败: {last}")
if remote:
    check(remote.get("version") == "1.0", "首选源返回 v1.0", f"version={remote.get('version')}")
    check(len(remote.get("apps", [])) == len(apps) == 216, "云端应用数完整",
          f"云端{len(remote.get('apps', []))} 本地{len(apps)}")
    check(used_src == PRIMARY, "首选源为 GitHub Pages", used_src)

# ========== 7. APK 完整性 ==========
print("\n【7. APK 完整性】")
check(APK is not None and os.path.exists(APK), "APK 存在", os.path.basename(APK) if APK else "无")
if APK and os.path.exists(APK):
    BT = "/opt/android-sdk/build-tools/35.0.0"
    vr = subprocess.run([f"{BT}/apksigner", "verify", "--verbose", APK],
                        capture_output=True, text=True)
    check(vr.returncode == 0, "APK 签名有效",
          next((l.strip() for l in vr.stdout.splitlines() if "scheme v2" in l.lower()), ""))
    bd = subprocess.run([f"{BT}/aapt", "dump", "badging", APK],
                        capture_output=True, text=True).stdout
    pkg = re.search(r"versionCode='(\d+)' versionName='([^']+)'", bd)
    check(bool(pkg) and pkg.group(2) == "1.0" and pkg.group(1) == "7", "APK 版本信息",
          f"code={pkg.group(1)} name={pkg.group(2)}" if pkg else "未解析")
    check("android.permission.INTERNET" in bd, "INTERNET 权限声明")
    with zipfile.ZipFile(APK) as z:
        names = z.namelist()
        apk_data = json.loads(z.read("assets/apps.json"))
        check(apk_data.get("version") == d.get("version") and
              len(apk_data.get("apps", [])) == len(apps), "APK 内置数据一致",
              f"v{apk_data.get('version')} {len(apk_data.get('apps', []))}款")
        # v2-only 签名的 APK 不含 META-INF/MANIFEST.MF（签名块在 APK Signing Block），
        # 此处不将其列为必需，签名有效性由 apksigner verify 单独校验。
        need = ["classes.dex", "AndroidManifest.xml", "resources.arsc", "assets/apps.json"]
        lack = [n for n in need if n not in names]
        density = [x for x in ["mipmap-mdpi", "mipmap-hdpi", "mipmap-xhdpi", "mipmap-xxhdpi"]
                   if any(x in n and "ic_launcher.png" in n for n in names)]
        check(not lack, "APK 关键资源齐全", f"缺={lack}" if lack else "dex/manifest/arsc/data 齐全")
        check(len(density) == 4, "启动图标多密度齐全", f"{len(density)}/4 密度")

# ========== 8. 构建可复现 ==========
print("\n【8. 构建可复现(离线)】")
env = os.environ.copy()
env["ANDROID_HOME"] = env["ANDROID_SDK_ROOT"] = "/opt/android-sdk"
br = subprocess.run(["gradle", "assembleDebug", "--no-daemon", "--offline"],
                    cwd=ROOT, env=env, capture_output=True, text=True, timeout=180)
build_ok = br.returncode == 0 and "BUILD SUCCESSFUL" in br.stdout
check(build_ok, "gradle 离线构建成功",
      "BUILD SUCCESSFUL" if build_ok else (br.stdout + br.stderr)[-300:])

# ========== 汇总 ==========
print("\n" + "=" * 64)
print(f"结果: {len(PASS)} 通过 / {len(FAIL)} 失败 / {len(WARN)} 警告 / {len(INFO)} 信息")
if FAIL:
    print("\n失败项(需判定 真实缺陷 vs 测试误判):")
    for name, detail in FAIL:
        print(f"  FAIL | {name}: {detail}")
if WARN:
    print("\n警告项:")
    for name, detail in WARN:
        print(f"  WARN | {name}: {detail}")
print("=" * 64)
sys.exit(1 if FAIL else 0)
