#!/usr/bin/env python3
"""
Taihoku 1940 — Remote Driver executed inside Google Colab GPU VM via `colab exec`.

Reads `/content/colab_job.json`, installs headless Blender 4.2 LTS into `/content/blender`,
runs `/content/blender_tier_s_builder.py` on NVIDIA GPU (OptiX / CUDA), packs outputs into
`/content/tier_s_outputs.tar.gz`, and cleans temporary files to keep VM disk lean.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.request


BLENDER_DIR = "/content/blender"
BLENDER_BIN = os.path.join(BLENDER_DIR, "blender")
JOB_PATH = "/content/colab_job.json"
BUILDER_PATH = "/content/blender_tier_s_builder.py"
WORK_OUT = "/content/tier_s_out"
ARCHIVE_PATH = "/content/tier_s_outputs.tar.gz"


def run_cmd(cmd, check=True):
    print(f"[COLAB] $ {' '.join(cmd)}", flush=True)
    return subprocess.run(cmd, check=check)


def print_gpu_info():
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
            text=True,
        ).strip()
        print(f"[COLAB] GPU Detected: {out}", flush=True)
    except Exception as exc:
        print(f"[COLAB][WARN] nvidia-smi unavailable ({exc}); falling back to CPU.", flush=True)


def resolve_blender_42_url():
    base_url = "https://download.blender.org/release/Blender4.2/"
    fallback = base_url + "blender-4.2.3-linux-x64.tar.xz"
    try:
        with urllib.request.urlopen(base_url, timeout=20) as resp:
            html = resp.read().decode("utf-8", errors="ignore")
        matches = re.findall(r"blender-4\.2\.(\d+)-linux-x64\.tar\.xz", html)
        if matches:
            latest_patch = max(int(m) for m in matches)
            return f"{base_url}blender-4.2.{latest_patch}-linux-x64.tar.xz"
    except Exception as exc:
        print(f"[COLAB][WARN] Could not query Blender index ({exc}); using fallback URL.", flush=True)
    return fallback


def ensure_blender():
    if os.path.isfile(BLENDER_BIN) and os.access(BLENDER_BIN, os.X_OK):
        print(f"[COLAB] Reusing cached Blender at {BLENDER_BIN}", flush=True)
        return

    print("[COLAB] Installing minimal headless runtime libraries...", flush=True)
    run_cmd(["apt-get", "update", "-qq"], check=False)
    run_cmd(
        [
            "apt-get", "install", "-y", "-qq",
            "libxi6", "libxxf86vm1", "libxfixes3", "libxrender1",
            "libgl1", "libxkbcommon0", "libsm6", "xz-utils",
        ],
        check=False,
    )

    url = resolve_blender_42_url()
    tar_path = "/content/blender-4.2-linux-x64.tar.xz"
    print(f"[COLAB] Downloading Blender 4.2 LTS: {url}", flush=True)
    urllib.request.urlretrieve(url, tar_path)

    os.makedirs(BLENDER_DIR, exist_ok=True)
    run_cmd(["tar", "-xJf", tar_path, "--strip-components=1", "-C", BLENDER_DIR])
    os.remove(tar_path)
    run_cmd([BLENDER_BIN, "--version"])


def main():
    print_gpu_info()
    if not os.path.isfile(JOB_PATH):
        raise FileNotFoundError(f"Missing job spec: {JOB_PATH}")
    if not os.path.isfile(BUILDER_PATH):
        raise FileNotFoundError(f"Missing builder script: {BUILDER_PATH}")

    with open(JOB_PATH, "r", encoding="utf-8") as f:
        job = json.load(f)

    ensure_blender()

    pbr_fetcher = "/content/fetch_polyhaven_pbr.py"
    pbr_dir = "/content/assets_pbr/polyhaven"
    if os.path.isfile(pbr_fetcher):
        print("[COLAB] Fetching Poly Haven 2K CC0 PBR textures...", flush=True)
        run_cmd([sys.executable, pbr_fetcher, "--res", "2k", "--out-dir", pbr_dir], check=False)

    if os.path.isdir(WORK_OUT):
        shutil.rmtree(WORK_OUT)
    os.makedirs(WORK_OUT, exist_ok=True)

    cmd = [
        BLENDER_BIN,
        "--background",
        "--python", BUILDER_PATH,
        "--",
        "--landmark", str(job.get("landmark", "osaka_shosen")),
        "--stage", str(job.get("stage", "cycles_bake")),
        "--resolution", str(job.get("resolution", 2048)),
        "--samples", str(job.get("samples", 48)),
        "--render-w", str(job.get("render_w", 1280)),
        "--render-h", str(job.get("render_h", 720)),
        "--pbr-dir", pbr_dir,
        "--ornaments-dir", "/content/ornaments",
        "--out-dir", WORK_OUT,
    ]
    print(f"[COLAB] Starting Tier S job: {json.dumps(job, ensure_ascii=False)}", flush=True)
    run_cmd(cmd)

    if os.path.isfile(ARCHIVE_PATH):
        os.remove(ARCHIVE_PATH)
    print(f"[COLAB] Packing results into {ARCHIVE_PATH}...", flush=True)
    with tarfile.open(ARCHIVE_PATH, "w:gz") as tar:
        tar.add(WORK_OUT, arcname="tier_s_out")

    size_mb = os.path.getsize(ARCHIVE_PATH) / (1024 * 1024)
    shutil.rmtree(WORK_OUT, ignore_errors=True)
    print(f"[COLAB] DONE! Packed archive = {ARCHIVE_PATH} ({size_mb:.2f} MB)", flush=True)


if __name__ == "__main__":
    main()
