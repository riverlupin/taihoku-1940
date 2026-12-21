#!/usr/bin/env python3
"""
Taihoku 1940 — Colab GPU Hunyuan3D Architectural Ornament Generator
Runs INSIDE Google Colab (L4 22.5GB or A100 40GB/80GB) via `colab exec -f`.

Converts cropped reference photos of high-detail architectural ornaments
(e.g., Prefectural Hall pediment cartouche, Corinthian capital, oeil-de-boeuf frame,
Osaka Shosen gable gegyo/finial, Governor-General scroll bracket) into clean,
decimated, unit-normalized `.glb` meshes ready for instancing in Blender.

Verified upstream APIs (checked against Tencent-Hunyuan README):
  - Default mode: Hunyuan3D-2.1 SHAPE-ONLY (`tencent/Hunyuan3D-2.1`, ~10 GB VRAM)
    -> Fits comfortably on Colab L4 (22.5 GB) without compiling custom CUDA rasterizers
       or hitting the known low-VRAM CPU offload bug. Blender assigns matching Poly Haven
       CC0 PBR stone/copper/terracotta materials and bakes them into the building atlas.
  - Optional `--with-paint`: uses `tencent/Hunyuan3D-2` (~16 GB VRAM on L4) or
    `tencent/Hunyuan3D-2.1` (~29 GB VRAM, requires A100).

Job spec read from `/content/ornament_job.json`:
{
  "engine": "hy21_shape",        // "hy21_shape" (recommended on L4) | "hy2_shape" | "hy2_full"
  "max_faces": 24000,
  "items": [
    {"id": "prefectural_cartouche", "image": "/content/ornament_inputs/cartouche.png", "target_height_m": 1.6},
    {"id": "corinthian_capital",    "image": "/content/ornament_inputs/capital.png",   "target_height_m": 0.75}
  ]
}
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tarfile
import time
from pathlib import Path

JOB_PATH = Path("/content/ornament_job.json")
OUT_DIR = Path("/content/ornaments_out")
TAR_PATH = Path("/content/ornaments_out.tar.gz")


def run(cmd: list[str], cwd: str | None = None) -> None:
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=cwd, check=True)


def check_gpu() -> dict:
    import torch
    if not torch.cuda.is_available():
        raise RuntimeError("No CUDA GPU detected in Colab runtime. Start session with `--gpu L4` or `--gpu A100`.")
    name = torch.cuda.get_device_name(0)
    vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)
    print(f"[GPU] {name} ({vram_gb:.1f} GB VRAM)", flush=True)
    return {"name": name, "vram_gb": round(vram_gb, 2)}


def ensure_repo(engine: str) -> Path:
    if engine.startswith("hy21"):
        repo_dir = Path("/content/Hunyuan3D-2.1")
        repo_url = "https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1.git"
    else:
        repo_dir = Path("/content/Hunyuan3D-2")
        repo_url = "https://github.com/Tencent-Hunyuan/Hunyuan3D-2.git"

    if not repo_dir.exists():
        run(["git", "clone", "--depth", "1", repo_url, str(repo_dir)])

    # Install lightweight shape dependencies (avoids heavy texture rasterizer builds unless requested)
    pkgs = [
        "diffusers>=0.30.0",
        "transformers>=4.44.0",
        "accelerate",
        "einops",
        "omegaconf",
        "trimesh",
        "pymeshlab",
        "rembg",
        "onnxruntime-gpu",
        "huggingface_hub",
        "safetensors",
        "pillow",
        "scipy",
    ]
    run([sys.executable, "-m", "pip", "install", "-q", *pkgs])
    return repo_dir


def preprocess_image(img_path: Path, work_dir: Path, remove_bg: bool = True) -> Path:
    from PIL import Image
    img = Image.open(img_path).convert("RGBA")
    if remove_bg:
        from rembg import remove
        img = remove(img)
    # Center-crop to tight alpha bbox with 10% padding on square canvas
    bbox = img.getbbox()
    if bbox:
        img = img.crop(bbox)
    side = int(max(img.size) * 1.15)
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    canvas.paste(img, ((side - img.width) // 2, (side - img.height) // 2), img)
    out = work_dir / f"{img_path.stem}_clean.png"
    canvas.save(out)
    return out


def normalize_and_decimate(mesh, max_faces: int, target_height_m: float):
    import numpy as np
    import trimesh

    if isinstance(mesh, trimesh.Scene):
        mesh = trimesh.util.concatenate(tuple(mesh.geometry.values()))

    # Decimate if overly dense for web/Blender instancing
    if max_faces > 0 and len(mesh.faces) > max_faces:
        try:
            mesh = mesh.simplify_quadric_decimation(face_count=max_faces)
        except Exception as exc:
            print(f"  [WARN] Quadric decimation skipped ({exc}); keeping {len(mesh.faces)} faces")

    # Center XY at origin, rest bottom at Y=0 (glTF Y-up) and scale height to target_height_m
    bounds = mesh.bounds
    extents = bounds[1] - bounds[0]
    height = float(extents[1]) if extents[1] > 1e-5 else 1.0
    scale = target_height_m / height
    mesh.apply_scale(scale)
    bounds2 = mesh.bounds
    cx = 0.5 * (bounds2[0][0] + bounds2[1][0])
    cz = 0.5 * (bounds2[0][2] + bounds2[1][2])
    min_y = bounds2[0][1]
    mesh.apply_translation(np.array([-cx, -min_y, -cz]))
    return mesh


def main() -> None:
    if not JOB_PATH.exists():
        raise FileNotFoundError(f"Missing {JOB_PATH}. Upload job spec before running.")

    job = json.loads(JOB_PATH.read_text(encoding="utf-8"))
    engine = job.get("engine", "hy21_shape")
    max_faces = int(job.get("max_faces", 24000))
    remove_bg = bool(job.get("remove_bg", True))
    items = job.get("items", [])
    if not items:
        raise ValueError("No ornament items specified in /content/ornament_job.json")

    gpu_info = check_gpu()
    if engine == "hy21_full" and gpu_info["vram_gb"] < 32:
        raise RuntimeError(
            f"Hunyuan3D-2.1 full PBR paint requires ~29GB VRAM; detected {gpu_info['vram_gb']}GB. "
            "Use engine='hy21_shape' (10GB, recommended) or engine='hy2_full' (16GB) on L4."
        )

    repo_dir = ensure_repo(engine)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    prep_dir = OUT_DIR / "_prep"
    prep_dir.mkdir(exist_ok=True)

    # Load verified pipeline per official Tencent-Hunyuan README
    if engine.startswith("hy21"):
        sys.path.insert(0, str(repo_dir / "hy3dshape"))
        from hy3dshape.pipelines import Hunyuan3DDiTFlowMatchingPipeline
        shape_pipe = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained("tencent/Hunyuan3D-2.1")
        paint_pipe = None
    else:
        sys.path.insert(0, str(repo_dir))
        from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline
        shape_pipe = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained("tencent/Hunyuan3D-2")
        paint_pipe = None
        if engine == "hy2_full":
            from hy3dgen.texgen import Hunyuan3DPaintPipeline
            paint_pipe = Hunyuan3DPaintPipeline.from_pretrained("tencent/Hunyuan3D-2")

    report = {"engine": engine, "gpu": gpu_info, "outputs": []}

    for item in items:
        oid = item["id"]
        src_img = Path(item["image"])
        target_h = float(item.get("target_height_m", 1.0))
        if not src_img.exists():
            print(f"[SKIP] Missing input image: {src_img}", flush=True)
            continue

        t0 = time.time()
        clean_img = preprocess_image(src_img, prep_dir, remove_bg=remove_bg)
        print(f"[GEN] {oid} from {src_img.name} (target_h={target_h}m)...", flush=True)
        mesh = shape_pipe(image=str(clean_img))[0]
        if paint_pipe is not None:
            mesh = paint_pipe(mesh, image=str(clean_img))

        mesh = normalize_and_decimate(mesh, max_faces=max_faces, target_height_m=target_h)
        glb_path = OUT_DIR / f"{oid}.glb"
        mesh.export(str(glb_path))
        dt = round(time.time() - t0, 1)
        rec = {
            "id": oid,
            "glb": glb_path.name,
            "faces": len(mesh.faces),
            "verts": len(mesh.vertices),
            "size_kb": round(glb_path.stat().st_size / 1024, 1),
            "seconds": dt,
        }
        report["outputs"].append(rec)
        print(f"[OK]  {oid}.glb ({rec['faces']} faces, {rec['size_kb']} KB, {dt}s)", flush=True)

    (OUT_DIR / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    with tarfile.open(TAR_PATH, "w:gz") as tf:
        for f in sorted(OUT_DIR.glob("*")):
            if f.is_file():
                tf.add(f, arcname=f.name)
    print(f"[PACKED] {TAR_PATH} ({TAR_PATH.stat().st_size / 1024:.1f} KB)", flush=True)


if __name__ == "__main__":
    main()
