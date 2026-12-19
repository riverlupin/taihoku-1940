#!/usr/bin/env bash
set -euo pipefail

# 《臺北 1940》本機 Linux (riverlupin) 一鍵初始化腳本
# 用途：把 GitHub 專案同步到桌面、放好兩份交接文件，並安裝 Colab CLI 與網頁 3D 壓縮工具

REPO_URL="https://github.com/riverlupin/taihoku-1940.git"

# 自動偵測中文或英文桌面路徑
if command -v xdg-user-dir >/dev/null 2>&1; then
  DESKTOP_DIR="$(xdg-user-dir DESKTOP)"
elif [ -d "$HOME/桌面" ]; then
  DESKTOP_DIR="$HOME/桌面"
else
  DESKTOP_DIR="$HOME/Desktop"
fi

mkdir -p "$DESKTOP_DIR"
TARGET_DIR="$DESKTOP_DIR/taihoku-1940"

echo "=== [1/5] 桌面路徑偵測：$DESKTOP_DIR ==="

echo "=== [2/5] 同步最新專案至 $TARGET_DIR ==="
if [ -d "$TARGET_DIR/.git" ]; then
  git -C "$TARGET_DIR" pull --ff-only origin main
else
  git clone "$REPO_URL" "$TARGET_DIR"
fi

echo "=== [3/5] 複製考證總檔與 Step 1 / Step 2 指令至桌面 ==="
cp -f "$TARGET_DIR/docs/RESEARCH_DOSSIER_v3.md" "$DESKTOP_DIR/RESEARCH_DOSSIER_v3.md"
cp -f "$TARGET_DIR/docs/STEP1_STEP2_HANDOFF_PROMPTS.md" "$DESKTOP_DIR/STEP1_STEP2_HANDOFF_PROMPTS.md"

echo "=== [4/5] 安裝核心自動化工具 (uv / google-colab-cli / @gltf-transform/cli) ==="
if ! command -v uv >/dev/null 2>&1; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi

if command -v uv >/dev/null 2>&1; then
  echo "正在安裝 google-colab-cli..."
  uv tool install --force "git+https://github.com/googlecolab/google-colab-cli" || \
    echo "[提示] 若安裝 google-colab-cli 失敗，請確認 Python >= 3.10 與網路連線。"
fi

if command -v npm >/dev/null 2>&1; then
  echo "正在安裝 @gltf-transform/cli（3D 模型網頁壓縮工具）..."
  npm install -g @gltf-transform/cli || echo "[提示] 全域安裝需要權限時可改用 npx @gltf-transform/cli"
else
  echo "[提示] 尚未偵測到 npm，請先安裝 Node.js 20+ 後再執行 npm install -g @gltf-transform/cli"
fi

if command -v agy >/dev/null 2>&1; then
  echo "偵測到 Antigravity CLI (agy)，正在掛載 Google Colab 插件..."
  agy plugin install https://github.com/googlecolab/google-colab-cli || true
else
  echo "[提示] 尚未偵測到 agy CLI；可在 Antigravity 內直接安裝 google-colab-cli。"
fi

echo "=== [5/5] 選裝開源 3D 建築與考證軟體提示 ==="
echo "建議依需求自行安裝（皆為免費開源）："
echo "  - Blender (精雕與 Cycles GPU 烘焙): sudo apt install -y blender  （或至 blender.org 下載最新 4.x）"
echo "  - QGIS (1940 歷史地圖與 GPS 對位):   sudo apt install -y qgis"
echo "  - fSpy (老照片反推相機透視與比例):   https://fspy.io/"
echo "  - Material Maker (PBR 材質節點):     https://www.materialmaker.org/"
echo "  - Bonsai / BlenderBIM (建築尺寸表):  Blender 內建 Extensions 搜尋 'Bonsai'"
echo ""
echo "完成！檔案已就緒："
echo "  - 專案資料夾：$TARGET_DIR"
echo "  - 考證總檔：  $DESKTOP_DIR/RESEARCH_DOSSIER_v3.md"
echo "  - 交接指令：  $DESKTOP_DIR/STEP1_STEP2_HANDOFF_PROMPTS.md"
echo "下一步：打開本機 Antigravity，載入 $TARGET_DIR，複製 STEP1_STEP2_HANDOFF_PROMPTS.md 的 Step 1 指令開始！"
