#!/usr/bin/env python3
"""
Taihoku 1940 — Poly Haven CC0 PBR Texture Fetcher
Downloads verified CC0 PBR texture sets (Diffuse, Normal GL, Roughness, AO) from
https://api.polyhaven.com into assets_pbr/polyhaven/<slot>/ for Blender Cycles materials.

Usage:
    python3 scripts/fetch_polyhaven_pbr.py [--res 2k] [--out-dir assets_pbr/polyhaven] [--force]
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.request
from pathlib import Path

UA = "Taihoku1940Builder/1.0 (https://github.com/riverlupin/taihoku-1940)"

# Curated verified Poly Haven CC0 texture IDs mapped to Taihoku 1940 architectural material slots
PBR_SLOTS: dict[str, dict[str, str]] = {
    "red_brick": {
        "asset_id": "red_brick",
        "role": "Governor-General Office & Prefectural Hall Tatsuno red brickwork",
    },
    "terracotta_tile_base": {
        "asset_id": "brick_wall_001",
        "role": "Osaka Shosen Beitou 13-groove scratch-tile masonry substrate",
    },
    "granite_ashlar": {
        "asset_id": "granite_tile",
        "role": "1F dry-hung granite plinths, colonnade piers, cast-stone window sills",
    },
    "stucco_plaster": {
        "asset_id": "painted_plaster_wall",
        "role": "Wash-stone / lime plaster cornices, horizontal Tatsuno bands, frieze panels",
    },
    "slate_mansard": {
        "asset_id": "roof_slates_03",
        "role": "Prefectural Hall & Governor-General Mansard slate roof shingles",
    },
    "koa_roof_tiles": {
        "asset_id": "grey_roof_tiles_02",
        "role": "Osaka Shosen Koa-shiki pagoda & corner gable glazed tile courses",
    },
    "copper_patina": {
        "asset_id": "green_metal_rust",
        "role": "Prefectural Hall central copper dome & roof patina",
    },
    "dark_teak": {
        "asset_id": "dark_wood",
        "role": "Double-hung sash window frames, mullions, eaves rafters, entrance doors",
    },
    "aged_bronze": {
        "asset_id": "metal_plate",
        "role": "Roof ridge finials, bronze ornaments, wrought-iron grilles",
    },
}

MAP_KEYS = [
    ("Diffuse", "diffuse"),
    ("nor_gl", "normal"),
    ("Rough", "roughness"),
    ("AO", "ao"),
]


def fetch_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def download_binary(url: str, dest: Path) -> int:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as resp:
        blob = resp.read()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(blob)
    return len(blob)


def pick_url(files_json: dict, map_key: str, res: str) -> tuple[str | None, str]:
    block = files_json.get(map_key, {})
    res_block = block.get(res) or block.get("2k") or block.get("1k")
    if not isinstance(res_block, dict):
        return None, ""
    # Prefer jpg for smaller footprint & fast Blender/Colab transfer, fall back to png
    for fmt in ("jpg", "png"):
        entry = res_block.get(fmt)
        if isinstance(entry, dict) and entry.get("url"):
            return entry["url"], fmt
    return None, ""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--res", default="2k", choices=["1k", "2k", "4k"], help="Texture resolution")
    parser.add_argument("--out-dir", default="assets_pbr/polyhaven", help="Output directory relative to repo root")
    parser.add_argument("--force", action="store_true", help="Re-download existing maps")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    out_root = Path(args.out_dir)
    if not out_root.is_absolute():
        out_root = repo_root / out_root
    out_root.mkdir(parents=True, exist_ok=True)

    manifest: dict[str, dict] = {}
    total_bytes = 0

    for slot, cfg in PBR_SLOTS.items():
        aid = cfg["asset_id"]
        print(f"=== [{slot}] Poly Haven asset: {aid} ({args.res}) ===")
        files_json = fetch_json(f"https://api.polyhaven.com/files/{aid}")
        slot_dir = out_root / slot
        slot_dir.mkdir(parents=True, exist_ok=True)
        maps_record: dict[str, str] = {}

        for api_key, local_stem in MAP_KEYS:
            url, ext = pick_url(files_json, api_key, args.res)
            if not url:
                print(f"  [SKIP] {aid}.{api_key} not available")
                continue
            dest = slot_dir / f"{local_stem}.{ext}"
            if dest.exists() and dest.stat().st_size > 4096 and not args.force:
                nbytes = dest.stat().st_size
                status = "cached"
            else:
                nbytes = download_binary(url, dest)
                status = "downloaded"
                time.sleep(0.15)
            total_bytes += nbytes
            maps_record[local_stem] = str(dest.relative_to(out_root))
            print(f"  [{status:10s}] {slot}/{dest.name} ({nbytes // 1024} KB)")

        manifest[slot] = {
            "asset_id": aid,
            "license": "CC0 1.0 (Poly Haven)",
            "source_url": f"https://polyhaven.com/a/{aid}",
            "role": cfg["role"],
            "resolution": args.res,
            "maps": maps_record,
        }

    manifest_path = out_root / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nDone. Total PBR cache size: {total_bytes / (1024 * 1024):.1f} MB -> {manifest_path}")


if __name__ == "__main__":
    main()
