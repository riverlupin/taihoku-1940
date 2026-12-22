#!/usr/bin/env bash
set -euo pipefail

# Reusable Colab GPU 10-View Renderer for a Texture-Packed .blend file
# Usage: bash scripts/colab_render_packed_10.sh <packed.blend> <out_desktop_dir> <front_angle_deg> <session_tag>

BLEND_LOCAL="$1"
OUT_DIR="$2"
FRONT_DEG="${3:--90}"
TAG="${4:-render10}"
EXTRA_ARGS="${5:-}"

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PATH="$HOME/.local/bin:$PATH"
SESSION="taihoku-${TAG}-$(date +%H%M%S)"
TMP_DIR="/tmp/colab_10_${SESSION}"
mkdir -p "$TMP_DIR" "$OUT_DIR"

echo "=== [1/6] Record Start Time & Starting CU ==="
date "+%Y-%m-%d %H:%M:%S %Z"
colab usage || true

cleanup() {
  local rc=$?
  echo ""
  echo "=== [Cleanup] Stopping Colab VM $SESSION (ALWAYS) ==="
  colab stop -s "$SESSION" >/dev/null 2>&1 || true
  sleep 2
  colab sessions 2>/dev/null || true
  colab usage 2>/dev/null || true
  rm -rf "$TMP_DIR"
  exit "$rc"
}
trap cleanup EXIT

echo "=== [2/6] Provision Colab GPU (L4 -> T4 fallback) ==="
GPU_USED="L4"
if ! colab new -s "$SESSION" --gpu L4; then
  echo "[INFO] L4 unavailable, falling back to T4..."
  GPU_USED="T4"
  colab new -s "$SESSION" --gpu T4
fi
echo "[GPU_PROVISIONED] $GPU_USED at $(date '+%Y-%m-%d %H:%M:%S %Z')"

echo "=== [3/6] Chunk & Upload Packed .blend + render_10_views.py ==="
SHA_LOCAL="$(sha256sum "$BLEND_LOCAL" | awk '{print $1}')"
split -b 2m -d -a 3 "$BLEND_LOCAL" "$TMP_DIR/part_"
colab upload -s "$SESSION" "$REPO_ROOT/scripts/render_10_views.py" /content/render_10_views.py
for part in "$TMP_DIR"/part_*; do
  bname="$(basename "$part")"
  colab upload -s "$SESSION" "$part" "/content/$bname" >/dev/null
done
echo "[UPLOAD_DONE] chunks=$(ls "$TMP_DIR"/part_* | wc -l) sha256=$SHA_LOCAL"

echo "=== [4/6] Run Remote Blender 4.2 LTS GPU 10-View Render ==="
cat >"$TMP_DIR/remote_run.py" <<PYEOF
import glob, hashlib, os, re, shutil, subprocess, tarfile, time, urllib.request

t0 = time.time()
print(subprocess.check_output(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"], text=True).strip(), flush=True)

parts = sorted(glob.glob("/content/part_*"))
with open("/content/model.blend", "wb") as out_f:
    for p in parts:
        with open(p, "rb") as pf:
            shutil.copyfileobj(pf, out_f)
        os.remove(p)

h = hashlib.sha256(open("/content/model.blend", "rb").read()).hexdigest()
assert h == "$SHA_LOCAL", f"SHA256 mismatch: {h} != $SHA_LOCAL"
print(f"[REASSEMBLED] /content/model.blend OK (sha256={h[:12]}...)", flush=True)

BLENDER_DIR = "/content/blender"
BLENDER_BIN = os.path.join(BLENDER_DIR, "blender")
if not os.path.isfile(BLENDER_BIN):
    subprocess.run(["apt-get", "update", "-qq"], check=False)
    subprocess.run(["apt-get", "install", "-y", "-qq", "libxi6", "libxxf86vm1", "libxfixes3", "libxrender1", "libgl1", "libxkbcommon0", "libsm6", "xz-utils"], check=False)
    base_url = "https://download.blender.org/release/Blender4.2/"
    url = base_url + "blender-4.2.3-linux-x64.tar.xz"
    try:
        html = urllib.request.urlopen(base_url, timeout=20).read().decode("utf-8", errors="ignore")
        ms = re.findall(r"blender-4\.2\.(\d+)-linux-x64\.tar\.xz", html)
        if ms:
            url = f"{base_url}blender-4.2.{max(int(m) for m in ms)}-linux-x64.tar.xz"
    except Exception:
        pass
    print(f"[BLENDER] Downloading {url}...", flush=True)
    urllib.request.urlretrieve(url, "/content/blender.tar.xz")
    os.makedirs(BLENDER_DIR, exist_ok=True)
    subprocess.run(["tar", "-xJf", "/content/blender.tar.xz", "--strip-components=1", "-C", BLENDER_DIR], check=True)
    os.remove("/content/blender.tar.xz")

out_dir = "/content/out_10"
if os.path.isdir(out_dir):
    shutil.rmtree(out_dir)
os.makedirs(out_dir, exist_ok=True)

import shlex
t_r = time.time()
extra_args = shlex.split("""$EXTRA_ARGS""") if """$EXTRA_ARGS""".strip() else []
subprocess.run([
    BLENDER_BIN, "-b", "/content/model.blend", "-P", "/content/render_10_views.py", "--",
    "--out-dir", out_dir, "--mode", "gpu", "--samples", "64", "--width", "1280", "--height", "720",
    "--front-angle-deg", "$FRONT_DEG", *extra_args
], check=True)
print(f"[RENDER_TIME] {time.time()-t_r:.1f}s (total remote: {time.time()-t0:.1f}s)", flush=True)

with tarfile.open("/content/out_10.tar.gz", "w:gz") as tar:
    for fn in sorted(os.listdir(out_dir)):
        tar.add(os.path.join(out_dir, fn), arcname=fn)
print(f"[ARCHIVE_READY] /content/out_10.tar.gz ({os.path.getsize('/content/out_10.tar.gz')//1024} KB)", flush=True)
PYEOF

colab exec -s "$SESSION" --timeout 600 -f "$TMP_DIR/remote_run.py"

echo "=== [5/6] Download & Extract 10 PNGs to $OUT_DIR ==="
colab download -s "$SESSION" /content/out_10.tar.gz "$TMP_DIR/out_10.tar.gz"
tar -xzf "$TMP_DIR/out_10.tar.gz" -C "$OUT_DIR"
ls -lh "$OUT_DIR"/*.png

echo "=== [6/6] Done! Triggering EXIT trap to stop Colab VM ==="
date "+%Y-%m-%d %H:%M:%S %Z"
