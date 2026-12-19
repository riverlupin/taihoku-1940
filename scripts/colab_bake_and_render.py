"""
Taihoku 1940 — Headless Blender Cycles GPU (OptiX/CUDA) PBR Baking & Render Worker.
Designed to run inside Google Colab (T4 / L4 / A100) or any remote GPU host,
and supports --dry-run on CPU-only sandboxes for syntax & pipeline verification.

Usage:
  blender --background assets_3d/taihoku_1940_calibrated.blend \
    --python scripts/colab_bake_and_render.py -- \
    --out-dir outbox \
    --pilot-only \
    --resolution 1024 \
    --samples 32
"""
import argparse
import json
import math
import os
import runpy
import sys
import time
import bpy


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    parser = argparse.ArgumentParser(description="Taihoku 1940 Cycles GPU PBR Baker & Renderer")
    parser.add_argument("--input-glb", default="", help="Optional .glb to import instead of opened .blend")
    parser.add_argument("--optimize-script", default="", help="Optional bpy refinement script executed before bake")
    parser.add_argument("--out-dir", default="outbox", help="Output directory for baked PBR maps & renders")
    parser.add_argument("--target-prefix", default="Taihoku_Station", help="Name prefix of landmark object(s) to bake in pilot mode")
    parser.add_argument("--pilot-only", action="store_true", help="Bake 1 pilot landmark + 2 verification renders (0 CU waste gate)")
    parser.add_argument("--resolution", type=int, default=1024, help="Texture bake resolution (1024 for pilot, 2048 for production)")
    parser.add_argument("--samples", type=int, default=32, help="Cycles render/bake samples")
    parser.add_argument("--render-w", type=int, default=1280, help="Render width")
    parser.add_argument("--render-h", type=int, default=720, help="Render height")
    parser.add_argument("--dry-run", action="store_true", help="Validate scene, Cycles config, and hooks without executing GPU bake/render")
    return parser.parse_args(argv)


def configure_cycles_gpu(samples: int):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 4

    prefs = bpy.context.preferences.addons.get("cycles")
    active_backend = "CPU"
    enabled_devices = []

    if prefs:
        cprefs = prefs.preferences
        for backend in ("OPTIX", "CUDA"):
            try:
                cprefs.compute_device_type = backend
                cprefs.get_devices()
                gpu_devs = [d for d in cprefs.devices if d.type == backend]
                if gpu_devs:
                    for d in cprefs.devices:
                        d.use = d.type == backend
                        if d.use:
                            enabled_devices.append(f"{d.type}:{d.name}")
                    scene.cycles.device = "GPU"
                    active_backend = backend
                    break
            except Exception:
                continue

    if active_backend == "CPU":
        scene.cycles.device = "CPU"
        enabled_devices = ["CPU"]

    return active_backend, enabled_devices


def setup_taipei_sun_lighting():
    scene = bpy.context.scene
    world = scene.world or bpy.data.worlds.new("TaihokuWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "NISHITA"
    sky.sun_elevation = math.radians(34.0)
    sky.sun_rotation = math.radians(215.0)
    sky.air_density = 1.25
    sky.dust_density = 1.35
    bg.inputs["Strength"].default_value = 0.45
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def ensure_bake_uv(obj):
    me = obj.data
    if "UVMap_Bake" not in me.uv_layers:
        uv_layer = me.uv_layers.new(name="UVMap_Bake")
        me.uv_layers.active = uv_layer
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.01)
        bpy.ops.object.mode_set(mode="OBJECT")
    else:
        me.uv_layers.active = me.uv_layers["UVMap_Bake"]


def bake_pbr_channel(obj, channel: str, resolution: int, out_path: str):
    scene = bpy.context.scene
    img_name = f"Bake_{obj.name}_{channel}"
    img = bpy.data.images.new(img_name, width=resolution, height=resolution, alpha=False)
    img.colorspace_settings.name = "sRGB" if channel == "ALBEDO" else "Non-Color"

    # Attach temporary Image Texture node as active bake target across all material slots
    temp_nodes = []
    if not obj.data.materials:
        mat = bpy.data.materials.new(name=f"{obj.name}_DefaultMat")
        mat.use_nodes = True
        obj.data.materials.append(mat)

    for mat in obj.data.materials:
        if not mat:
            continue
        mat.use_nodes = True
        nt = mat.node_tree
        tex_node = nt.nodes.new("ShaderNodeTexImage")
        tex_node.image = img
        for n in nt.nodes:
            n.select = False
        tex_node.select = True
        nt.nodes.active = tex_node
        temp_nodes.append((nt, tex_node))

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    scene.render.bake.margin = 12
    scene.render.bake.use_clear = True

    if channel == "ALBEDO":
        scene.render.bake.use_pass_direct = False
        scene.render.bake.use_pass_indirect = False
        scene.render.bake.use_pass_color = True
        bpy.ops.object.bake(type="DIFFUSE")
    elif channel == "ROUGHNESS":
        bpy.ops.object.bake(type="ROUGHNESS")
    elif channel == "NORMAL":
        scene.render.bake.normal_space = "TANGENT"
        scene.render.bake.normal_r = "POS_X"
        scene.render.bake.normal_g = "POS_Y"  # OpenGL Y+ for Three.js!
        scene.render.bake.normal_b = "POS_Z"
        bpy.ops.object.bake(type="NORMAL")
    elif channel == "AO":
        bpy.ops.object.bake(type="AO")

    img.filepath_raw = out_path
    img.file_format = "PNG"
    img.save()

    for nt, node in temp_nodes:
        nt.nodes.remove(node)
    bpy.data.images.remove(img)
    return out_path


def pack_orm_texture(ao_path: str, rough_path: str, out_path: str):
    """Pack R=AO, G=Roughness, B=Metallic(0) for single-slot glTF/Three.js PBR."""
    try:
        from PIL import Image
        import numpy as np

        ao = np.array(Image.open(ao_path).convert("L"), dtype=np.uint8)
        rough = np.array(Image.open(rough_path).convert("L"), dtype=np.uint8)
        metal = np.zeros_like(ao, dtype=np.uint8)
        orm = np.stack([ao, rough, metal], axis=-1)
        Image.fromarray(orm, mode="RGB").save(out_path)
        return out_path
    except Exception as exc:
        print(f"[WARN] ORM channel packing skipped ({exc})")
        return ""


def render_verification_views(out_dir: str, width: int, height: int):
    scene = bpy.context.scene
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items] else "Filmic"

    cam_data = bpy.data.cameras.new("VerifyCam")
    cam_obj = bpy.data.objects.new("VerifyCam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    rendered = []
    # Note Blender Z-Up coords: Three.js (x, y, z) -> Blender (x, -z, y)
    # 1. Positive-North Aerial Top-Down (matches 1945 US Army Map check!)
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 1400.0
    cam_obj.location = (-120.0, -180.0, 950.0)
    cam_obj.rotation_euler = (0.0, 0.0, 0.0)
    aerial_path = os.path.join(out_dir, "verify_01_aerial_north.png")
    scene.render.filepath = aerial_path
    bpy.ops.render.render(write_still=True)
    rendered.append(aerial_path)

    # 2. Taipei Station Front Plaza Hero Perspective (Three.js (-160, 42, 115) -> Blender (-160, -115, 42))
    cam_data.type = "PERSP"
    cam_data.lens = 35.0
    cam_obj.location = (-160.0, -115.0, 42.0)
    cam_obj.rotation_euler = (math.radians(74.0), 0.0, math.radians(14.0))
    hero_path = os.path.join(out_dir, "verify_02_station_plaza.png")
    scene.render.filepath = hero_path
    bpy.ops.render.render(write_still=True)
    rendered.append(hero_path)
    return rendered


def main():
    t0 = time.time()
    args = parse_args()

    if args.input_glb:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=os.path.abspath(args.input_glb))

    if args.optimize_script and os.path.isfile(args.optimize_script):
        print(f"[HOOK] Executing custom bpy optimization script: {args.optimize_script}")
        runpy.run_path(args.optimize_script, run_name="__main__")

    backend, devices = configure_cycles_gpu(args.samples)
    setup_taipei_sun_lighting()

    pbr_dir = os.path.join(os.path.abspath(args.out_dir), "baked_pbr")
    render_dir = os.path.join(os.path.abspath(args.out_dir), "renders")
    os.makedirs(pbr_dir, exist_ok=True)
    os.makedirs(render_dir, exist_ok=True)

    def matches_prefix(obj, prefix_lower: str) -> bool:
        if not prefix_lower:
            return True
        cur = obj
        while cur is not None:
            if prefix_lower in cur.name.lower():
                return True
            cur = cur.parent
        return False

    mesh_objs = [o for o in bpy.data.objects if o.type == "MESH"]
    prefix_l = args.target_prefix.lower().strip()
    candidates = [o for o in mesh_objs if matches_prefix(o, prefix_l)]
    if not candidates and mesh_objs:
        # Fallback: pick largest architectural mesh by polygon count
        candidates = sorted(mesh_objs, key=lambda o: len(o.data.polygons), reverse=True)[:1]

    targets = candidates[:1] if args.pilot_only else candidates[:12]

    result = {
        "status": "dry_run_ok" if args.dry_run else "completed",
        "blender_version": bpy.app.version_string,
        "cycles_backend": backend,
        "devices": devices,
        "pilot_only": args.pilot_only,
        "resolution": args.resolution,
        "samples": args.samples,
        "target_objects": [o.name for o in targets],
        "baked_maps": [],
        "rendered_images": [],
        "elapsed_sec": 0.0,
    }

    if not args.dry_run:
        for obj in targets:
            ensure_bake_uv(obj)
            prefix = os.path.join(pbr_dir, obj.name.replace(" ", "_"))
            albedo = bake_pbr_channel(obj, "ALBEDO", args.resolution, f"{prefix}_albedo.png")
            rough = bake_pbr_channel(obj, "ROUGHNESS", args.resolution, f"{prefix}_roughness.png")
            normal = bake_pbr_channel(obj, "NORMAL", args.resolution, f"{prefix}_normal.png")
            ao = bake_pbr_channel(obj, "AO", args.resolution, f"{prefix}_ao.png")
            orm = pack_orm_texture(ao, rough, f"{prefix}_orm.png")
            result["baked_maps"].append(
                {
                    "object": obj.name,
                    "albedo": albedo,
                    "roughness": rough,
                    "normal": normal,
                    "ao": ao,
                    "orm": orm,
                }
            )
        result["rendered_images"] = render_verification_views(render_dir, args.render_w, args.render_h)

    result["elapsed_sec"] = round(time.time() - t0, 2)
    status_path = os.path.join(os.path.abspath(args.out_dir), "job_result.json")
    with open(status_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print("COLAB_WORKER_RESULT_START")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print("COLAB_WORKER_RESULT_END")


if __name__ == "__main__":
    main()
