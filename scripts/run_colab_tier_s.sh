#!/usr/bin/env bash
set -euo pipefail

# 《臺北 1940》一鍵啟動 Google Colab GPU Tier S 建築精雕與 Cycles AgX 烘焙
# 用法範例：
#   bash scripts/run_colab_tier_s.sh --landmark osaka_shosen --gpu L4
#   bash scripts/run_colab_tier_s.sh --landmark all --gpu L4 --resolution 2048 --samples 48

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
export PATH="$HOME/.local/bin:$PATH"

LANDMARK="osaka_shosen"
GPU="L4"
STAGE="cycles_bake"
RESOLUTION="2048"
SAMPLES="48"
RENDER_W="1280"
RENDER_H="720"
SKIP_COMPRESS="0"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --landmark) LANDMARK="$2"; shift 2 ;;
    --gpu) GPU="$2"; shift 2 ;;
    --stage) STAGE="$2"; shift 2 ;;
    --resolution) RESOLUTION="$2"; shift 2 ;;
    --samples) SAMPLES="$2"; shift 2 ;;
    --render-w) RENDER_W="$2"; shift 2 ;;
    --render-h) RENDER_H="$2"; shift 2 ;;
    --skip-compress) SKIP_COMPRESS="1"; shift 1 ;;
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

case "$LANDMARK" in
  osaka_shosen|prefectural_hall|governor_general|all) ;;
  *)
    echo "無效的 --landmark 值：$LANDMARK（可用：osaka_shosen / prefectural_hall / governor_general / all）" >&2
    exit 1
    ;;
esac

echo "=== [1/6] 檢查 google-colab-cli 與登入狀態 ==="
if ! command -v colab >/dev/null 2>&1; then
  if ! command -v uv >/dev/null 2>&1; then
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="$HOME/.local/bin:$PATH"
  fi
  echo "正在安裝 google-colab-cli..."
  uv tool install --upgrade google-colab-cli
fi

echo "正在檢查 Google Colab 帳號與 CU 餘額（首次使用會引導完成一次瀏覽器 OAuth 授權）..."
if ! colab usage; then
  echo "[提示] 若授權尚未完成或額度查詢失敗，請先確認 Google 帳號登入狀態。"
fi

STAMP="$(date +%Y%m%d_%H%M%S)"
SESSION="taihoku-${LANDMARK//_/-}-${STAMP: -6}"
OUT_DIR="$REPO_ROOT/outbox/colab_tier_s/${STAMP}_${LANDMARK}"
JOB_FILE="/tmp/colab_job_${SESSION}.json"
mkdir -p "$OUT_DIR" "$REPO_ROOT/public/models/tier_s"

cleanup() {
  local exit_code=$?
  rm -f "$JOB_FILE"
  echo ""
  echo "=== [Cleanup] 正在關閉 Colab VM：$SESSION（確保不浪費 CU） ==="
  colab stop -s "$SESSION" >/dev/null 2>&1 || true
  colab sessions 2>/dev/null || true
  exit "$exit_code"
}
trap cleanup EXIT

echo "=== [2/6] 開啟 Colab GPU 機器（Session=$SESSION, GPU=$GPU） ==="
if ! colab new -s "$SESSION" --gpu "$GPU"; then
  echo "[錯誤] 無法配置 GPU=$GPU（可能帳號額度/配額暫時無法取得）。" >&2
  echo "       可改試：bash scripts/run_colab_tier_s.sh --landmark $LANDMARK --gpu T4" >&2
  exit 2
fi

echo "=== [3/6] 上傳 Blender 精雕腳本與任務設定 ==="
cat >"$JOB_FILE" <<EOF
{
  "landmark": "$LANDMARK",
  "stage": "$STAGE",
  "resolution": $RESOLUTION,
  "samples": $SAMPLES,
  "render_w": $RENDER_W,
  "render_h": $RENDER_H
}
EOF
colab upload -s "$SESSION" "$REPO_ROOT/scripts/blender_tier_s_builder.py" /content/blender_tier_s_builder.py
colab upload -s "$SESSION" "$REPO_ROOT/scripts/fetch_polyhaven_pbr.py" /content/fetch_polyhaven_pbr.py
colab upload -s "$SESSION" "$JOB_FILE" /content/colab_job.json
if [[ -d "$REPO_ROOT/assets_3d/ornaments" ]]; then
  colab exec -s "$SESSION" "mkdir -p /content/ornaments"
  for orn in "$REPO_ROOT/assets_3d/ornaments"/*.glb; do
    [[ -f "$orn" ]] && colab upload -s "$SESSION" "$orn" "/content/ornaments/$(basename "$orn")"
  done
fi

echo "=== [4/6] 在 Colab GPU 上執行 Blender 4.2 LTS 精雕與 Cycles AgX 烘焙 ==="
colab exec -s "$SESSION" -f "$REPO_ROOT/scripts/colab_remote_driver.py"

echo "=== [5/6] 下載渲染圖、PBR 貼圖與 GLB 模型 ==="
ARCHIVE_LOCAL="$OUT_DIR/tier_s_outputs.tar.gz"
colab download -s "$SESSION" /content/tier_s_outputs.tar.gz "$ARCHIVE_LOCAL"
tar -xzf "$ARCHIVE_LOCAL" -C "$OUT_DIR"

echo "=== [6/6] 同步並最佳化網頁版 GLB 至 public/models/tier_s/ 與 manifest.json ==="
find "$OUT_DIR/tier_s_out" -type f \( -name "*_baked.glb" -o -name "*_raw.glb" \) | sort | while read -r glb; do
  base="$(basename "$glb")"
  key="${base%_baked.glb}"
  key="${key%_raw.glb}"
  target="$REPO_ROOT/public/models/tier_s/${key}.glb"
  # 優先使用 _baked.glb；若已有 baked 結果則不被 _raw.glb 覆蓋
  if [[ "$base" == *_raw.glb && -f "$OUT_DIR/tier_s_out/$key/${key}_baked.glb" ]]; then
    continue
  fi
  if [[ "$SKIP_COMPRESS" == "0" && -x "$(command -v npx || true)" ]]; then
    echo "正在最佳化 $base -> public/models/tier_s/${key}.glb ..."
    if ! npx --yes @gltf-transform/cli optimize "$glb" "$target" --texture-compress webp --compress false 2>/dev/null; then
      cp -f "$glb" "$target"
    fi
  else
    cp -f "$glb" "$target"
  fi
  python3 - "$REPO_ROOT/public/models/tier_s/manifest.json" "$key" <<'PY'
import json, sys
from pathlib import Path
mf_path, slug = Path(sys.argv[1]), sys.argv[2]
slug_to_id = {
    "osaka_shosen": "Osaka_Shosen_Taipei",
    "prefectural_hall": "Taihoku_Prefectural_Hall",
    "governor_general": "Governor_General_Office_Tower",
}
lid = slug_to_id.get(slug)
if not lid:
    sys.exit(0)
data = json.loads(mf_path.read_text(encoding="utf-8")) if mf_path.exists() else {"version": 1, "models": []}
models = [m for m in data.get("models", []) if m.get("slug") != slug]
models.append({"landmarkId": lid, "slug": slug, "file": f"{slug}.glb", "enabled": True})
data["models"] = models
mf_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
PY
  echo "  ✔ 已就緒並註冊於 manifest.json：$target ($(du -h "$target" | cut -f1))"
done

echo ""
echo "=========================================================="
echo "完成！成果已下載至：$OUT_DIR/tier_s_out"
echo "網頁模型已存放於：  $REPO_ROOT/public/models/tier_s/"
echo "=========================================================="
