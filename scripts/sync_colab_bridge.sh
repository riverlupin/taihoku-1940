#!/usr/bin/env bash
# Antigravity <-> Google Drive <-> Google Colab GPU Bridge Sync Helper
# Uses Antigravity's pre-authenticated `gdrive` CLI (no extra OAuth needed!).
#
# Usage:
#   ./scripts/sync_colab_bridge.sh push <DRIVE_BRIDGE_FOLDER_ID>
#   ./scripts/sync_colab_bridge.sh status <DRIVE_BRIDGE_FOLDER_ID>
#   ./scripts/sync_colab_bridge.sh pull <DRIVE_BRIDGE_FOLDER_ID>

set -euo pipefail

CMD="${1:-help}"
FOLDER_ID="${2:-}"
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [[ "$CMD" == "help" || -z "$FOLDER_ID" ]]; then
  echo "Usage:"
  echo "  $0 push   <DRIVE_BRIDGE_FOLDER_ID>   # Upload calibrated .glb/.blend, bpy scripts, colab_gpu_worker.ipynb & trigger_job.json"
  echo "  $0 status <DRIVE_BRIDGE_FOLDER_ID>   # Inspect Google Drive bridge folder & download job_result.json if present"
  echo "  $0 pull   <DRIVE_BRIDGE_FOLDER_ID>   # List & pull baked PBR textures / rendered PNGs from Drive outbox"
  exit 0
fi

case "$CMD" in
  push)
    echo "[1/4] Checking Google Drive authentication..."
    gdrive auth status
    echo "[2/4] Generating trigger_job.json (Pilot-First 0 CU Waste defaults)..."
    mkdir -p "$PROJECT_DIR/assets_3d"
    cat > "$PROJECT_DIR/assets_3d/trigger_job.json" <<EOF
{
  "job_id": "taihoku_1940_$(date -u +%Y%m%dT%H%M%SZ)",
  "input_file": "taihoku_1940_calibrated.blend",
  "optimize_script": "",
  "pilot_only": true,
  "resolution": 1024,
  "samples": 32,
  "run_comfy_texture_upscale": false
}
EOF
    echo "[3/4] Uploading Colab Notebook (registered as Colab MIME type) & worker script..."
    gdrive mutate upload "$PROJECT_DIR/colab_gpu_worker.ipynb" \
      --mime-type "application/vnd.google.colaboratory" \
      --parent "$FOLDER_ID"
    gdrive mutate upload "$PROJECT_DIR/scripts/colab_bake_and_render.py" --parent "$FOLDER_ID"
    gdrive mutate upload "$PROJECT_DIR/assets_3d/trigger_job.json" --parent "$FOLDER_ID"
    echo "[4/4] Uploading calibrated 3D scene (.blend)..."
    if [[ -f "$PROJECT_DIR/assets_3d/taihoku_1940_calibrated.blend" ]]; then
      gdrive mutate upload "$PROJECT_DIR/assets_3d/taihoku_1940_calibrated.blend" --parent "$FOLDER_ID"
    elif [[ -f "$PROJECT_DIR/assets_3d/taihoku_1940_calibrated.glb" ]]; then
      gdrive mutate upload "$PROJECT_DIR/assets_3d/taihoku_1940_calibrated.glb" --parent "$FOLDER_ID"
    else
      echo "ERROR: Run 'npx tsx scripts/audit_xyz_and_export_glb.ts --export-glb assets_3d/taihoku_1940_calibrated.glb' first!" >&2
      exit 1
    fi
    echo "Done! Open colab_gpu_worker.ipynb in Google Colab (T4/L4/A100 GPU runtime) and click 'Run all'."
    ;;

  status)
    echo "Listing Google Drive bridge folder ($FOLDER_ID):"
    gdrive readonly ls "$FOLDER_ID" --max 50
    echo ""
    echo "Searching for job_result.json..."
    gdrive readonly search --parent-id "$FOLDER_ID" --name-contains "job_result.json"
    ;;

  pull)
    mkdir -p "$PROJECT_DIR/assets_3d/colab_outbox"
    echo "Searching outbox PNG / JSON artifacts inside folder tree..."
    gdrive readonly tree "$FOLDER_ID"
    echo ""
    echo "To download a specific baked map or render by FILE_ID:"
    echo "  gdrive readonly download <FILE_ID> --out $PROJECT_DIR/assets_3d/colab_outbox/<filename>"
    ;;

  *)
    echo "Unknown command: $CMD" >&2
    exit 1
    ;;
esac
