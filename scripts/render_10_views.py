#!/usr/bin/env python3
"""
Reusable 10-Angle Architectural Camera Renderer for Taihoku 1940 (.blend -> 10 PNGs).
Works identically on local CPU (--mode cpu --threads 2) and Colab NVIDIA GPU (--mode gpu).

Angles generated (auto-framed from building mesh bounding box, ignoring ground/plaza meshes):
  01_hero_3q_front.png    — Front-right 3/4 hero eye-level perspective
  02_front_elevation.png  — Direct front facade elevation
  03_side_right.png       — Right flank elevation
  04_rear_3q.png          — Rear-left 3/4 corner view
  05_rear_elevation.png   — Direct rear facade elevation
  06_side_left.png        — Left flank elevation
  07_aerial_front.png     — Elevated 3/4 aerial from front-right
  08_aerial_rear.png      — Elevated 3/4 aerial from rear-left
  09_roof_topdown.png     — Steep top-down roof & ridge/junction plan view
  10_hero_closeup.png     — Tight architectural close-up on main portico/tower/ornament

Usage:
  blender -b model.blend --threads 2 -P scripts/render_10_views.py -- \
    --out-dir "/home/riverlupin/桌面/台北城/鐵道部" --mode cpu --samples 20 --width 1280 --height 720
"""
import argparse
import math
import os
import sys
import time

import bpy
from mathutils import Vector


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--out-dir", required=True)
    p.add_argument("--mode", choices=["cpu", "gpu", "workbench"], default="cpu")
    p.add_argument("--samples", type=int, default=24)
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--height", type=int, default=720)
    p.add_argument("--front-angle-deg", type=float, default=-90.0,
                   help="Azimuth angle (deg) from which the 'front' camera views the building. "
                        "-90 = camera at -Y looking +Y; 0 = camera at +X looking -X; 90 = +Y looking -Y.")
    p.add_argument("--pack-blend", default="", help="Optional path to save a texture-packed .blend copy")
    p.add_argument("--bounds-min", default="", help="Optional manual bbox min 'X,Y,Z' (ignores joined ground skirts)")
    p.add_argument("--bounds-max", default="", help="Optional manual bbox max 'X,Y,Z'")
    p.add_argument("--hero-target", default="", help="Optional custom target 'X,Y,Z' for 10_hero_closeup.png")
    p.add_argument("--hero-dist", type=float, default=0.0, help="Optional custom camera distance (m) for 10_hero_closeup.png")
    return p.parse_args(argv)


def configure_render(mode: str, samples: int, width: int, height: int):
    scene = bpy.context.scene
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    if mode == "workbench":
        scene.render.engine = "BLENDER_WORKBENCH"
        scene.display.shading.light = "STUDIO"
        scene.display.shading.color_type = "MATERIAL"
        scene.display.shading.show_cavity = True
        scene.display.shading.cavity_type = "BOTH"
        scene.display.shading.cavity_ridge_factor = 1.2
        scene.display.shading.cavity_valley_factor = 1.2
        scene.display.shading.show_shadows = True
        return "WORKBENCH"

    scene.render.engine = "CYCLES"
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.03 if mode == "gpu" else 0.06
    scene.cycles.samples = samples
    scene.cycles.max_bounces = 8 if mode == "gpu" else 4
    scene.cycles.diffuse_bounces = 4 if mode == "gpu" else 2
    scene.cycles.glossy_bounces = 4 if mode == "gpu" else 2
    scene.cycles.transmission_bounces = 4 if mode == "gpu" else 2

    backend = "CPU"
    if mode == "gpu":
        prefs = bpy.context.preferences.addons.get("cycles")
        if prefs:
            cprefs = prefs.preferences
            for b in ("OPTIX", "CUDA"):
                try:
                    cprefs.compute_device_type = b
                    cprefs.get_devices()
                    devs = [d for d in cprefs.devices if d.type == b]
                    if devs:
                        for d in cprefs.devices:
                            d.use = (d.type == b)
                        scene.cycles.device = "GPU"
                        backend = b
                        break
                except Exception:
                    continue
        if backend == "CPU":
            scene.cycles.device = "CPU"
    else:
        scene.cycles.device = "CPU"

    avail_den = [i.identifier for i in scene.cycles.bl_rna.properties["denoiser"].enum_items]
    if backend == "OPTIX" and "OPTIX" in avail_den:
        scene.cycles.denoiser = "OPTIX"
        scene.cycles.use_denoising = True
    elif "OPENIMAGEDENOISE" in avail_den:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
        scene.cycles.use_denoising = True
    else:
        scene.cycles.use_denoising = False

    vt_items = [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items]
    scene.view_settings.view_transform = "AgX" if "AgX" in vt_items else "Filmic"
    return backend


def get_building_bounds():
    min_v = Vector((1e9, 1e9, 1e9))
    max_v = Vector((-1e9, -1e9, -1e9))
    count = 0
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH" or obj.hide_render:
            continue
        nl = obj.name.lower()
        if any(k in nl for k in ("ground", "plaza", "road", "asphalt", "sidewalk", "apron", "backdrop")):
            continue
        # Also skip huge flat planes > 160m wide with < 0.6m height
        dims = obj.dimensions
        if max(dims.x, dims.y) > 150.0 and dims.z < 1.0:
            continue
        count += 1
        for corner in obj.bound_box:
            wc = obj.matrix_world @ Vector(corner)
            min_v.x = min(min_v.x, wc.x)
            min_v.y = min(min_v.y, wc.y)
            min_v.z = min(min_v.z, wc.z)
            max_v.x = max(max_v.x, wc.x)
            max_v.y = max(max_v.y, wc.y)
            max_v.z = max(max_v.z, wc.z)
    if count == 0:
        return Vector((0, 0, 6)), Vector((30, 20, 12)), Vector((-15, -10, 0)), Vector((15, 10, 12))
    center = (min_v + max_v) * 0.5
    extent = max_v - min_v
    return center, extent, min_v, max_v


def aim_at(cam_obj, target: Vector):
    direction = target - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def main():
    args = parse_args()
    os.makedirs(args.out_dir, exist_ok=True)

    if args.pack_blend:
        try:
            bpy.ops.file.pack_all()
        except Exception as exc:
            print(f"[WARN] pack_all: {exc}")
        os.makedirs(os.path.dirname(os.path.abspath(args.pack_blend)), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.pack_blend))
        print(f"[PACKED_BLEND] {args.pack_blend}")

    backend = configure_render(args.mode, args.samples, args.width, args.height)
    if args.bounds_min and args.bounds_max:
        min_v = Vector([float(v) for v in args.bounds_min.split(",")])
        max_v = Vector([float(v) for v in args.bounds_max.split(",")])
        center = (min_v + max_v) * 0.5
        extent = max_v - min_v
    else:
        center, extent, min_v, max_v = get_building_bounds()
    horiz = max(extent.x, extent.y, 12.0)
    h = max(extent.z, 8.0)
    r = max(horiz * 0.92, h * 1.45)

    # Ensure we have a clean dedicated camera
    cam_data = bpy.data.cameras.new("Render10Cam")
    cam_data.clip_start = 0.2
    cam_data.clip_end = 2500.0
    cam_obj = bpy.data.objects.new("Render10Cam", cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj

    base_az = math.radians(args.front_angle_deg)

    def pt(az_offset_deg, dist_mul, z_val):
        a = base_az + math.radians(az_offset_deg)
        return Vector((center.x + math.cos(a) * r * dist_mul,
                       center.y + math.sin(a) * r * dist_mul,
                       z_val))

    tgt_mid = Vector((center.x, center.y, min_v.z + h * 0.45))
    tgt_low = Vector((center.x, center.y, min_v.z + h * 0.38))
    tgt_top = Vector((center.x, center.y, min_v.z + h * 0.55))
    # Hero close-up aims at front face center-upper (or custom --hero-target)
    front_dir = Vector((math.cos(base_az), math.sin(base_az), 0.0))
    if args.hero_target:
        tgt_hero = Vector([float(v) for v in args.hero_target.split(",")])
    else:
        tgt_hero = Vector((center.x + front_dir.x * min(extent.x, extent.y) * 0.22,
                           center.y + front_dir.y * min(extent.x, extent.y) * 0.22,
                           min_v.z + h * 0.52))
    if args.hero_dist > 0.0:
        a_hero = base_az + math.radians(-20.0)
        loc_hero = Vector((tgt_hero.x + math.cos(a_hero) * args.hero_dist,
                           tgt_hero.y + math.sin(a_hero) * args.hero_dist,
                           max(5.5, tgt_hero.z + 1.2)))
    else:
        loc_hero = pt(-22, 0.92, max(6.0, h * 0.48))

    shots = [
        ("01_hero_3q_front.png",   pt(+34, 1.42, max(5.5, h * 0.42)), tgt_mid,  35.0),
        ("02_front_elevation.png", pt(0,   1.55, max(5.0, h * 0.40)), tgt_mid,  38.0),
        ("03_side_right.png",      pt(+90, 1.48, max(5.0, h * 0.40)), tgt_mid,  36.0),
        ("04_rear_3q.png",         pt(+145, 1.45, max(6.5, h * 0.48)), tgt_mid, 35.0),
        ("05_rear_elevation.png",  pt(+180, 1.55, max(5.5, h * 0.42)), tgt_mid, 38.0),
        ("06_side_left.png",       pt(-90, 1.48, max(5.0, h * 0.40)), tgt_mid,  36.0),
        ("07_aerial_front.png",    pt(+40, 1.55, max(22.0, horiz * 0.72)), tgt_low, 35.0),
        ("08_aerial_rear.png",     pt(-140, 1.55, max(22.0, horiz * 0.72)), tgt_low, 35.0),
        ("09_roof_topdown.png",    pt(+10, 0.22, max(35.0, horiz * 1.45)), tgt_low, 38.0),
        ("10_hero_closeup.png",    loc_hero, tgt_hero, 44.0),
    ]

    t_all = time.time()
    print(f"[RENDER10] backend={backend} bounds_center={tuple(round(x,2) for x in center)} extent={tuple(round(x,2) for x in extent)}")
    for fname, loc, tgt, lens in shots:
        t0 = time.time()
        cam_obj.location = loc
        cam_data.lens = lens
        aim_at(cam_obj, tgt)
        out_path = os.path.join(args.out_dir, fname)
        bpy.context.scene.render.filepath = out_path
        bpy.ops.render.render(write_still=True)
        print(f"  [OK] {fname} ({time.time() - t0:.1f}s)")
    print(f"[RENDER10_DONE] 10 views saved to {args.out_dir} in {time.time() - t_all:.1f}s")


if __name__ == "__main__":
    main()
