#!/usr/bin/env bash
# 星探 StarFind 一键发布脚本
# 用法：./release.sh "v0.8 简短说明"
# 流程：校验版本 → 构建 → 签名验证 → 提交 → 推送 → 验证云端
set -euo pipefail

cd "$(dirname "$0")"
MSG="${1:-chore: 版本更新}"
APK="星探-v$(grep -oP 'versionName = "\K[^"]+' app/build.gradle.kts).apk"
VERSION=$(grep -oP 'versionName = "\K[^"]+' app/build.gradle.kts)
CODE=$(grep -oP 'versionCode = \K\d+' app/build.gradle.kts)

echo "==> 发布版本 v${VERSION} (code ${CODE})"

# 1. 构建
echo "==> 构建 APK..."
gradle assembleDebug --no-daemon --offline -q

# 2. 签名验证
SRC="app/build/outputs/apk/debug/app-debug.apk"
/opt/android-sdk/build-tools/35.0.0/apksigner verify "$SRC"
cp "$SRC" "$APK"
echo "==> 签名验证通过: $APK ($(du -h "$APK" | cut -f1))"

# 3. 校验 APK 内置数据版本（数据版本与 App 版本解耦：1.0.x 均使用 1.0 数据格式）
BUILT_VER=$(unzip -p "$APK" assets/apps.json | python3 -c "import json,sys; print(json.load(sys.stdin)['version'])")
BUILT_TIME=$(unzip -p "$APK" assets/apps.json | python3 -c "import json,sys; print(json.load(sys.stdin).get('updatedAt',''))")
case "$BUILT_VER" in
  1.*) : ;;
  *)
    echo "!! 内置数据版本 $BUILT_VER 异常，请先运行 enrich.py 并同步三份数据"
    exit 1
    ;;
esac
echo "==> 内置数据版本 $BUILT_VER（更新于 $BUILT_TIME）"

# 4. 提交并推送
echo "==> 提交代码..."
git add -A
if git diff --staged --quiet; then
  echo "    无代码改动，跳过提交"
else
  git commit -m "$MSG"
fi
echo "==> 推送到 GitHub..."
push_ok=0
for attempt in 1 2 3; do
  if timeout 45 git push origin main; then
    push_ok=1
    break
  fi
  echo "    推送第 ${attempt} 次失败，重试..."
  sleep 3
done
if [ "$push_ok" -eq 0 ]; then
  echo "!! 推送 3 次均失败（网络波动），代码已 commit 到本地，稍后手动 git push origin main"
  exit 1
fi

# 5. 验证云端（首选 GitHub Pages，带重试应对网络波动）
echo "==> 验证云端数据..."
CLOUD_VER=""
CLOUD_TIME=""
for attempt in 1 2 3; do
  read -r CLOUD_VER CLOUD_TIME < <(curl -s --compressed -m 15 "https://zgwd666.github.io/starfind/apps.json" \
    | python3 -c "import json,sys; d=json.load(sys.stdin); print(d.get('version',''), d.get('updatedAt',''))" 2>/dev/null || true) || true
  [ -n "$CLOUD_VER" ] && break
  echo "    云端验证第 ${attempt} 次失败，重试..."
  sleep 2
done
echo "==> 云端数据: ${CLOUD_VER:-获取失败}（更新于 ${CLOUD_TIME:-未知}）"
if [ -z "$CLOUD_VER" ]; then
  echo "!! 警告: 云端数据暂时不可达，请稍后打开 Pages 确认"
else
  echo "✅ 发布完成: App v${VERSION} 已构建、推送；云端数据 ${CLOUD_TIME} 在线"
fi
