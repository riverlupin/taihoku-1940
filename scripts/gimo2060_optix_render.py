"""
GimoCenter RTX 2060 6GB OptiX Cycles AgX Render Worker (v5.3 Handoff)
Run on Windows GimoCenter:
  F:\Taihoku1940_GPU_Worker\blender-4.2.23-windows-x64\blender.exe --background <master.blend> \
      --python gimo2060_optix_render.py -- --out-dir ./renders_2060 --samples 64 --res 1280x720
"""

import os
import sys
import math
import argparse
import bpy
from mathutils import Vector


def configure_optix_agx(scene, samples=64, res_x=1280, res_y=720):
    scene.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.get_devices()
    gpu_found = False
    for dev in prefs.devices:
        if dev.type in ('OPTIX', 'CUDA'):
            dev.use = True
            gpu_found = True
        else:
            dev.use = False
    scene.cycles.device = 'GPU' if gpu_found else 'CPU'
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 4
    scene.cycles.use_tiling = True
    scene.cycles.tile_size = 512  # Safe for 6GB VRAM RTX 2060

    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'

    # AgX Color Management
    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        scene.view_settings.look = 'None'
    scene.view_settings.exposure = 0.0

    # Physical Nishita Sky (1940 Taipei clear afternoon sun)
    if not scene.world:
        scene.world = bpy.data.worlds.new("TaihokuSky")
    scene.world.use_nodes = True
    nt = scene.world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.85
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = 'NISHITA'
    sky.sun_disc = True
    sky.sun_elevation = math.radians(38.0)
    sky.sun_rotation = math.radians(215.0)
    sky.air_density = 1.15
    sky.dust_density = 1.10
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Convert viewport diffuse_color materials into Principled BSDF for Cycles
    for mat in bpy.data.materials:
        mat.use_nodes = True
        mnt = mat.node_tree
        bsdf = mnt.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = mat.diffuse_color
            bsdf.inputs["Roughness"].default_value = mat.roughness
            bsdf.inputs["Metallic"].default_value = mat.metallic
            if "Glass" in mat.name:
                bsdf.inputs["Roughness"].default_value = 0.08
                if "IOR" in bsdf.inputs:
                    bsdf.inputs["IOR"].default_value = 1.52


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default="./renders_2060")
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--res", default="1280x720")
    args = ap.parse_args(argv)

    rx, ry = [int(x) for x in args.res.lower().split("x")]
    scene = bpy.context.scene
    configure_optix_agx(scene, samples=args.samples, res_x=rx, res_y=ry)

    os.makedirs(args.out_dir, exist_ok=True)
    cam = scene.camera
    if cam is None:
        cam_d = bpy.data.cameras.new("Cam2060")
        cam = bpy.data.objects.new("Cam2060", cam_d)
        scene.collection.objects.link(cam)
        scene.camera = cam
    cam.data.clip_end = 500.0

    # Auto-frame bounding box of all mesh objects for universal 4-view + hero close-up
    pts = []
    for o in bpy.data.objects:
        if o.type == 'MESH':
            for corner in o.bound_box:
                pts.append(o.matrix_world @ Vector(corner))
    if not pts:
        print("No mesh objects found!")
        return
    min_x = min(p.x for p in pts); max_x = max(p.x for p in pts)
    min_y = min(p.y for p in pts); max_y = max(p.y for p in pts)
    min_z = min(p.z for p in pts); max_z = max(p.z for p in pts)
    cx, cy, cz = (min_x + max_x) * 0.5, (min_y + max_y) * 0.5, (max(0.0, min_z) + max_z) * 0.44
    span = max(max_x - min_x, max_y - min_y)

    shots = [
        ("01_south_front",  (cx, cy - span * 1.18, cz + span * 0.14), (cx, cy, cz), 36),
        ("02_se_hero",      (cx + span * 0.85, cy - span * 0.85, cz + span * 0.24), (cx, cy, cz), 36),
        ("03_sw_hero",      (cx - span * 0.85, cy - span * 0.85, cz + span * 0.24), (cx, cy, cz), 36),
        ("04_north_rear",   (cx, cy + span * 1.15, cz + span * 0.16), (cx, cy, cz), 36),
        ("05_aerial_obliq", (cx + span * 0.78, cy + span * 0.78, cz + span * 0.52), (cx, cy, cz), 36),
    ]
    for name, loc, tgt, lens in shots:
        cam.data.lens = lens
        cam.location = Vector(loc)
        cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = os.path.join(args.out_dir, f"2060_optix_{name}.png")
        bpy.ops.render.render(write_still=True)
    print(f"GimoCenter RTX 2060 OptiX batch complete -> {args.out_dir}")


if __name__ == "__main__":
    main()
