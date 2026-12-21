#!/usr/bin/env bash
# ==============================================================================
# Taihoku 1940 — Local Launcher for Colab Hunyuan3D Ornament Generation
# Uploads cropped architectural ornament images to a Colab L4 session, runs
# scripts/colab_hunyuan3d_ornaments.py, downloads .glb meshes to
# assets_3d/ornaments/, and ALWAYS stops the Colab session on exit (CU guard).
#
# Usage:
#   bash scripts/run_colab_ornaments.sh \
#     --input-dir research/tier_s/ornament_crops \
#     --gpu L4 \
#     --engine hy21_shape
# ==============================================================================
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
INPUT_DIR="$REPO_ROOT/research/tier_s/ornament_crops"
OUT_DIR="$REPO_ROOT/assets_3d/ornaments"
GPU="L4"
ENGINE="hy21_shape"
MAX_FACES=24000
SESSION_NAME="taihoku-ornaments-$(date +%H%M%S)"
SESSION_STARTED=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --input-dir) INPUT_DIR="$2"; shift 2 ;;
    --out-dir)   OUT_DIR="$2"; shift 2 ;;
    --gpu)       GPU="$2"; shift 2 ;;
    --engine)    ENGINE="$2"; shift 2 ;;
    --max-faces) MAX_FACES="$2"; shift 2 ;;
    -h|--help)
      sed -n '2,15p' "$0"
      exit 0 ;;
    *) echo "[ERR] Unknown arg: $1" >&2; exit 1 ;;
  esac
done

command -v colab >/dev/null 2>&1 || {
  echo "[ERR] google-colab-cli ('colab') not installed. Run setup_local_riverlupin_desktop.sh first." >&2
  exit 1
}

if [[ ! -d "$INPUT_DIR" ]]; then
  echo "[ERR] Input crop directory not found: $INPUT_DIR" >&2
  echo "      Place cropped ornament PNG/JPGs inside $INPUT_DIR (filename stem = ornament ID)." >&2
  exit 1
fi

shopt -s nullglob
IMAGES=("$INPUT_DIR"/*.png "$INPUT_DIR"/*.jpg "$INPUT_DIR"/*.jpeg)
shopt -u nullglob
if [[ ${#IMAGES[@]} -eq 0 ]]; then
  echo "[ERR] No PNG/JPG ornament crops found in $INPUT_DIR" >&2
  exit 1
fi

cleanup() {
  if [[ "$SESSION_STARTED" -eq 1 ]]; then
    echo "[CU-GUARD] Stopping Colab session '$SESSION_NAME'..."
    colab stop -s "$SESSION_NAME" || true
    colab sessions || true
  fi
}
trap cleanup EXIT

echo "[1/5] Checking Colab CU balance..."
colab usage || true

echo "[2/5] Starting Colab $GPU session '$SESSION_NAME'..."
colab new -s "$SESSION_NAME" --gpu "$GPU"
SESSION_STARTED=1

echo "[3/5] Building job manifest & uploading ${#IMAGES[@]} ornament crops..."
TMP_JOB="$(mktemp /tmp/ornament_job_XXXXXX.json)"
python3 - "$TMP_JOB" "$ENGINE" "$MAX_FACES" "${IMAGES[@]}" <<'PY'
import json, sys
from pathlib import Path
out_json, engine, max_faces, *imgs = sys.argv[1:]
items = []
for p in imgs:
    pp = Path(p)
    items.append({
        "id": pp.stem,
        "image": f"/content/ornament_inputs/{pp.name}",
        "target_height_m": 1.0,
    })
Path(out_json).write_text(json.dumps({
    "engine": engine,
    "max_faces": int(max_faces),
    "remove_bg": True,
    "items": items,
}, indent=2))
PY

colab exec -s "$SESSION_NAME" "mkdir -p /content/ornament_inputs"
for img in "${IMAGES[@]}"; do
  colab upload -s "$SESSION_NAME" "$img" "/content/ornament_inputs/$(basename "$img")"
done
colab upload -s "$SESSION_NAME" "$TMP_JOB" "/content/ornament_job.json"
rm -f "$TMP_JOB"

echo "[4/5] Running Hunyuan3D ornament generation on Colab $GPU..."
colab exec -s "$SESSION_NAME" -f "$REPO_ROOT/scripts/colab_hunyuan3d_ornaments.py"

echo "[5/5] Downloading generated ornament GLBs to $OUT_DIR..."
mkdir -p "$OUT_DIR"
colab download -s "$SESSION_NAME" "/content/ornaments_out.tar.gz" "$OUT_DIR/ornaments_out.tar.gz"
tar -xzf "$OUT_DIR/ornaments_out.tar.gz" -C "$OUT_DIR"
rm -f "$OUT_DIR/ornaments_out.tar.gz"
ls -lh "$OUT_DIR"
echo "[DONE] Ornaments saved to $OUT_DIR. Blender Tier S builder will auto-instance matching IDs."
