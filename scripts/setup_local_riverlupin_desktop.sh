#!/usr/bin/env bash
set -euo pipefail

# 《臺北 1940》本機 Linux (riverlupin) 全自動安裝 ＋ Colab GPU 一鍵啟動腳本
#
# 用法範例：
#   1) 只安裝全部工具並跑本地 0 CU 自我測試：
#      curl -fsSL https://raw.githubusercontent.com/riverlupin/taihoku-1940/main/scripts/setup_local_riverlupin_desktop.sh | bash
#   2) 安裝全部工具後「立刻自動開啟 Colab L4 烘焙單棟大阪商船」：
#      curl -fsSL https://raw.githubusercontent.com/riverlupin/taihoku-1940/main/scripts/setup_local_riverlupin_desktop.sh | bash -s -- --run-colab osaka_shosen --gpu L4
#   3) 安裝全部工具後「立刻自動開啟 Colab L4 烘焙全部 3 棟 Tier S（大阪商船/監察院/總統府）」：
#      curl -fsSL https://raw.githubusercontent.com/riverlupin/taihoku-1940/main/scripts/setup_local_riverlupin_desktop.sh | bash -s -- --run-colab all --gpu L4

REPO_URL="https://github.com/riverlupin/taihoku-1940.git"
RUN_COLAB_TARGET=""
COLAB_GPU="L4"
COLAB_RES="2048"
COLAB_SAMPLES="48"
WITH_APT="0"
SKIP_SELFTEST="0"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --run-colab)
      if [[ $# -ge 2 && ! "$2" =~ ^-- ]]; then
        RUN_COLAB_TARGET="$2"
        shift 2
      else
        RUN_COLAB_TARGET="osaka_shosen"
        shift 1
      fi
      ;;
    --gpu) COLAB_GPU="$2"; shift 2 ;;
    --resolution) COLAB_RES="$2"; shift 2 ;;
    --samples) COLAB_SAMPLES="$2"; shift 2 ;;
    --with-apt) WITH_APT="1"; shift 1 ;;
    --skip-selftest) SKIP_SELFTEST="1"; shift 1 ;;
    -h|--help)
      grep '^#' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      echo "未知參數：$1" >&2
      exit 1
      ;;
  esac
done

export PATH="$HOME/.local/bin:$PATH"

# 自動確保 ~/.local/bin 加入 ~/.bashrc
ensure_local_bin_path() {
  mkdir -p "$HOME/.local/bin"
  if [[ -f "$HOME/.bashrc" ]] && ! grep -q '\.local/bin' "$HOME/.bashrc"; then
    printf '\nexport PATH="$HOME/.local/bin:$PATH"\n' >>"$HOME/.bashrc"
  fi
}
ensure_local_bin_path

# 偵測中文或英文桌面路徑
if command -v xdg-user-dir >/dev/null 2>&1; then
  DESKTOP_DIR="$(xdg-user-dir DESKTOP)"
elif [[ -d "$HOME/桌面" ]]; then
  DESKTOP_DIR="$HOME/桌面"
else
  DESKTOP_DIR="$HOME/Desktop"
fi

mkdir -p "$DESKTOP_DIR"
TARGET_DIR="$DESKTOP_DIR/taihoku-1940"

echo "=========================================================="
echo " 《臺北 1940》全自動環境建置與 Colab GPU 管線初始化"
echo " 桌面路徑：$DESKTOP_DIR"
echo "=========================================================="

echo "=== [1/7] 同步最新 GitHub 專案至 $TARGET_DIR ==="
if [[ -d "$TARGET_DIR/.git" ]]; then
  git -C "$TARGET_DIR" pull --ff-only origin main
else
  git clone "$REPO_URL" "$TARGET_DIR"
fi
chmod +x "$TARGET_DIR/scripts/"*.sh "$TARGET_DIR/scripts/"*.py 2>/dev/null || true

echo "=== [2/7] 安裝網頁端依賴與 @gltf-transform/cli ==="
if command -v npm >/dev/null 2>&1; then
  (cd "$TARGET_DIR" && npm install --no-audit --no-fund)
  (cd "$TARGET_DIR" && npm install --no-save @gltf-transform/cli --no-audit --no-fund) || \
    echo "[提示] @gltf-transform/cli 安裝略過，稍後會改用 npx。"
  (cd "$TARGET_DIR" && npx playwright install chromium) || \
    echo "[提示] Playwright Chromium 安裝略過（非 Colab 必要項目）。"
else
  echo "[警告] 尚未偵測到 Node.js / npm；Colab GPU 烘焙仍可執行，但網頁端壓縮與建置需安裝 Node 20+。"
fi

echo "=== [3/7] 安裝 uv / google-colab-cli / agy 插件 ==="
if ! command -v uv >/dev/null 2>&1; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi

if command -v uv >/dev/null 2>&1; then
  uv tool install --upgrade google-colab-cli || \
    uv tool install --force "git+https://github.com/googlecolab/google-colab-cli"
  echo "  ✔ google-colab-cli 已安裝：$(command -v colab || echo '~/.local/bin/colab')"
fi

if command -v agy >/dev/null 2>&1; then
  agy plugin install https://github.com/googlecolab/google-colab-cli || true
fi

echo "=== [4/7] 自動檢查／免 sudo 安裝 Blender 4.2 LTS ==="
install_blender_42() {
  local base_url="https://download.blender.org/release/Blender4.2/"
  local dl_url=""
  if command -v python3 >/dev/null 2>&1; then
    dl_url="$(python3 - <<'PY'
import re, urllib.request
base = "https://download.blender.org/release/Blender4.2/"
try:
    html = urllib.request.urlopen(base, timeout=20).read().decode("utf-8", "ignore")
    m = re.findall(r"blender-4\.2\.(\d+)-linux-x64\.tar\.xz", html)
    if m:
        print(f"{base}blender-4.2.{max(int(x) for x in m)}-linux-x64.tar.xz")
        raise SystemExit(0)
except Exception:
    pass
print(f"{base}blender-4.2.3-linux-x64.tar.xz")
PY
)"
  else
    dl_url="${base_url}blender-4.2.3-linux-x64.tar.xz"
  fi
  local tmp_tar="/tmp/blender-4.2-linux-x64.tar.xz"
  local install_dir="$HOME/.local/opt/blender-4.2"
  echo "正在下載 Blender 4.2 LTS：$dl_url"
  curl -fsSL "$dl_url" -o "$tmp_tar"
  rm -rf "$install_dir"
  mkdir -p "$install_dir"
  tar -xJf "$tmp_tar" --strip-components=1 -C "$install_dir"
  rm -f "$tmp_tar"
  ln -sf "$install_dir/blender" "$HOME/.local/bin/blender"
  echo "  ✔ Blender 4.2 LTS 已安裝至 $HOME/.local/bin/blender"
}

NEED_BLENDER=1
if command -v blender >/dev/null 2>&1; then
  BVER="$(blender --version 2>/dev/null | head -n1 | grep -oE '[0-9]+\.[0-9]+' | head -n1 || echo '0.0')"
  MAJOR="${BVER%%.*}"
  if [[ "$MAJOR" -ge 4 ]]; then
    NEED_BLENDER=0
    echo "  ✔ 偵測到可用 Blender：$BVER ($(command -v blender))"
  fi
fi
if [[ "$NEED_BLENDER" == "1" ]]; then
  install_blender_42 || echo "[警告] 自動下載 Blender 失敗，可稍後執行 sudo apt install -y blender"
fi

echo "=== [5/7] 自動掛載 mcp-for-blender 外掛（讓 AI 直接操控 Blender） ==="
if command -v uvx >/dev/null 2>&1 && command -v blender >/dev/null 2>&1; then
  uvx mcp-for-blender install-addon || echo "[提示] mcp-for-blender 外掛安裝略過（不影響 Colab 自動烘焙）。"
fi

if [[ "$WITH_APT" == "1" ]]; then
  echo "=== [選裝] 安裝 QGIS 地圖對位軟體 ==="
  sudo apt-get update -qq && sudo apt-get install -y -qq qgis || true
fi

echo "=== [6/7] 複製交接文件與桌面一鍵啟動器 ==="
cp -f "$TARGET_DIR/docs/RESEARCH_DOSSIER_v3.md" "$DESKTOP_DIR/RESEARCH_DOSSIER_v3.md"
cp -f "$TARGET_DIR/docs/STEP1_STEP2_HANDOFF_PROMPTS.md" "$DESKTOP_DIR/STEP1_STEP2_HANDOFF_PROMPTS.md"

LAUNCHER="$DESKTOP_DIR/啟動_臺北1940_Colab烘焙.sh"
cat >"$LAUNCHER" <<EOF
#!/usr/bin/env bash
set -euo pipefail
TARGET="\${1:-osaka_shosen}"
GPU="\${2:-L4}"
exec bash "$TARGET_DIR/scripts/run_colab_tier_s.sh" --landmark "\$TARGET" --gpu "\$GPU" --resolution 2048 --samples 48
EOF
chmod +x "$LAUNCHER"

if [[ "$SKIP_SELFTEST" == "0" ]] && command -v blender >/dev/null 2>&1; then
  echo "=== [7/7] 本機 0 CU 自我測試（生成大阪商船預覽與 GLB） ==="
  blender --background --python "$TARGET_DIR/scripts/blender_tier_s_builder.py" -- \
    --landmark osaka_shosen \
    --stage workbench \
    --render-w 640 \
    --render-h 360 \
    --out-dir "$TARGET_DIR/outbox/local_selfcheck"
  echo "  ✔ 本機自我測試通過：$TARGET_DIR/outbox/local_selfcheck/osaka_shosen/renders/"
fi

echo ""
echo "=========================================================="
echo " ✔ 全部工具安裝與桌面捷徑就緒！"
echo "   - 專案資料夾：    $TARGET_DIR"
echo "   - 考證總檔：      $DESKTOP_DIR/RESEARCH_DOSSIER_v3.md"
echo "   - 指令手冊：      $DESKTOP_DIR/STEP1_STEP2_HANDOFF_PROMPTS.md"
echo "   - 一鍵啟動器：    $LAUNCHER"
echo "=========================================================="

if [[ -n "$RUN_COLAB_TARGET" ]]; then
  echo ""
  echo ">>> 正在依參數立即啟動 Google Colab GPU ($COLAB_GPU) 烘焙：$RUN_COLAB_TARGET <<<"
  exec bash "$TARGET_DIR/scripts/run_colab_tier_s.sh" \
    --landmark "$RUN_COLAB_TARGET" \
    --gpu "$COLAB_GPU" \
    --resolution "$COLAB_RES" \
    --samples "$COLAB_SAMPLES"
fi

echo "手動啟動 Colab GPU（隨時可跑，執行完自動關機省 CU）："
echo "  單棟試跑（推薦）：bash \"$LAUNCHER\" osaka_shosen L4"
echo "  3 棟全跑：        bash \"$LAUNCHER\" all L4"
