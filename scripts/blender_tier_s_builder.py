#!/usr/bin/env python3
"""
Taihoku 1940 — Tier S Architectural Blender Sculpting & Cycles PBR Baker.

Builds three historically proportioned extant flagship landmarks using instanced
reusable window/column/arch/dormer modules and multi-layer procedural PBR shaders:
  1. osaka_shosen     — 大阪商船株式會社臺北支店 (國家攝影文化中心臺北館, 1937 渡邊節)
  2. prefectural_hall — 臺北州廳 (監察院, 1915 森山松之助)
  3. governor_general — 臺灣總督府 (總統府, 1919 長野宇平治 / 森山松之助)

Compatible with headless Blender 4.0+ and 4.2 LTS on both CPU servers and
Google Colab NVIDIA GPUs (L4 / T4 / A100).

Usage:
  blender --background --python scripts/blender_tier_s_builder.py -- \
    --landmark osaka_shosen --stage workbench --out-dir outbox/tier_s
"""
import argparse
import json
import math
import os
import sys
import time

import bmesh
import bpy
from mathutils import Matrix, Vector


# ---------------------------------------------------------------------------
# CLI & Render Configuration
# ---------------------------------------------------------------------------

def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    parser = argparse.ArgumentParser(description="Taihoku 1940 Tier S Blender Builder & Baker")
    parser.add_argument(
        "--landmark",
        choices=["osaka_shosen", "prefectural_hall", "governor_general", "all"],
        default="osaka_shosen",
        help="Target Tier S landmark to sculpt and render/bake",
    )
    parser.add_argument(
        "--stage",
        choices=["workbench", "cycles_bake"],
        default="workbench",
        help="workbench = fast headless preview (Cycles CPU low samples), cycles_bake = GPU AgX render + PBR bake + GLB",
    )
    parser.add_argument("--resolution", type=int, default=2048, help="Baked PBR map resolution (512/1024/2048)")
    parser.add_argument("--samples", type=int, default=48, help="Cycles samples for cycles_bake stage")
    parser.add_argument("--render-w", type=int, default=1280, help="Hero render width")
    parser.add_argument("--render-h", type=int, default=720, help="Hero render height")
    parser.add_argument("--out-dir", default="outbox/tier_s", help="Output directory")
    parser.add_argument("--pbr-dir", default="", help="Poly Haven CC0 PBR directory (default: <repo>/assets_pbr/polyhaven)")
    parser.add_argument("--ornaments-dir", default="", help="Optional Hunyuan3D ornament GLB directory (default: <repo>/assets_3d/ornaments)")
    return parser.parse_args(argv)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def set_bsdf_input(bsdf, names, value):
    for name in names:
        if name in bsdf.inputs:
            bsdf.inputs[name].default_value = value
            return bsdf.inputs[name]
    return None


def configure_cycles(stage: str, samples: int):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.025 if stage == "cycles_bake" else 0.08

    # Safe denoiser selection across Blender 4.0 / 4.2 CPU & GPU builds
    available_denoisers = [
        item.identifier
        for item in scene.cycles.bl_rna.properties["denoiser"].enum_items
    ]

    if stage == "workbench":
        scene.cycles.device = "CPU"
        scene.cycles.samples = 10
        scene.cycles.max_bounces = 3
        scene.cycles.diffuse_bounces = 2
        scene.cycles.glossy_bounces = 1
        scene.cycles.transmission_bounces = 1
        scene.cycles.use_denoising = False
        active_backend = "CPU_FAST_PREVIEW"
        enabled_devices = ["CPU"]
    else:
        scene.cycles.samples = samples
        scene.cycles.max_bounces = 8
        scene.cycles.diffuse_bounces = 4
        scene.cycles.glossy_bounces = 4
        scene.cycles.transmission_bounces = 4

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

        # Enable denoising only if a valid denoiser backend exists
        if active_backend == "OPTIX" and "OPTIX" in available_denoisers:
            scene.cycles.denoiser = "OPTIX"
            scene.cycles.use_denoising = True
        elif "OPENIMAGEDENOISE" in available_denoisers:
            scene.cycles.denoiser = "OPENIMAGEDENOISE"
            scene.cycles.use_denoising = True
        else:
            scene.cycles.use_denoising = False

    # Color management: AgX when available
    vt_items = [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items]
    scene.view_settings.view_transform = "AgX" if "AgX" in vt_items else "Filmic"
    scene.view_settings.exposure = -0.35 if scene.view_settings.view_transform == "AgX" else -0.8
    return active_backend, enabled_devices


def setup_taipei_lighting(sun_elev_deg=34.0, sun_rot_deg=218.0):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("TaihokuSkyWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "NISHITA"
    sky.sun_disc = True
    sky.sun_size = math.radians(0.65)
    sky.sun_intensity = 1.0
    sky.sun_elevation = math.radians(sun_elev_deg)
    sky.sun_rotation = math.radians(sun_rot_deg)
    sky.altitude = 10.0
    sky.air_density = 1.25
    sky.dust_density = 1.35
    sky.ozone_density = 1.2
    bg.inputs["Strength"].default_value = 0.09
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def add_ground_plaza(size=260.0, mat=None):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=size * 0.5)
    mesh = bpy.data.meshes.new("PlazaGroundMesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Plaza_Ground", mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = (0.0, 0.0, -0.02)
    if mat:
        obj.data.materials.append(mat)
    return obj


# ---------------------------------------------------------------------------
# Procedural Architectural PBR Materials
# ---------------------------------------------------------------------------

def make_masonry_material(name, base_a, base_b, roughness_base=0.72, bump_strength=0.18, scale=8.0, brick_mode=False, flute_mode=False):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    set_bsdf_input(bsdf, ["Specular IOR Level", "Specular"], 0.42)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    nt.links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])

    # Weathering macro noise (subtle rain streaks / tone variance)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.35
    noise.inputs["Detail"].default_value = 5.0
    noise.inputs["Roughness"].default_value = 0.62
    nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])

    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.inputs["A"].default_value = (*base_a, 1.0)
    mix_col.inputs["B"].default_value = (*base_b, 1.0)

    if brick_mode:
        brick = nt.nodes.new("ShaderNodeTexBrick")
        brick.offset = 0.5
        brick.inputs["Scale"].default_value = scale
        brick.inputs["Mortar Size"].default_value = 0.025
        brick.inputs["Mortar Smooth"].default_value = 0.15
        brick.inputs["Brick Width"].default_value = 0.42
        brick.inputs["Row Height"].default_value = 0.14
        brick.inputs["Color1"].default_value = (*base_a, 1.0)
        brick.inputs["Color2"].default_value = (*base_b, 1.0)
        brick.inputs["Mortar"].default_value = (0.76, 0.72, 0.66, 1.0)
        nt.links.new(mapping.outputs["Vector"], brick.inputs["Vector"])

        # Slight macro dirt modulation
        weather_mix = nt.nodes.new("ShaderNodeMix")
        weather_mix.data_type = "RGBA"
        weather_mix.blend_type = "MULTIPLY"
        weather_mix.inputs["Factor"].default_value = 0.22
        nt.links.new(brick.outputs["Color"], weather_mix.inputs["A"])
        nt.links.new(noise.outputs["Fac"], weather_mix.inputs["B"])
        nt.links.new(weather_mix.outputs["Result"], bsdf.inputs["Base Color"])

        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = bump_strength
        bump.inputs["Distance"].default_value = 0.03
        nt.links.new(brick.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    elif flute_mode:
        # 13-groove fluted Beitou tile (十三溝面磚)
        wave = nt.nodes.new("ShaderNodeTexWave")
        wave.wave_type = "BANDS"
        wave.bands_direction = "Z"
        wave.inputs["Scale"].default_value = scale
        wave.inputs["Distortion"].default_value = 0.25
        nt.links.new(mapping.outputs["Vector"], wave.inputs["Vector"])

        nt.links.new(noise.outputs["Fac"], mix_col.inputs["Factor"])
        nt.links.new(mix_col.outputs["Result"], bsdf.inputs["Base Color"])

        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = bump_strength
        bump.inputs["Distance"].default_value = 0.02
        nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    else:
        nt.links.new(noise.outputs["Fac"], mix_col.inputs["Factor"])
        nt.links.new(mix_col.outputs["Result"], bsdf.inputs["Base Color"])

        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = bump_strength
        bump.inputs["Distance"].default_value = 0.025
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    # Roughness variation from macro noise
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value = max(0.05, roughness_base - 0.14)
    mr.inputs["To Max"].default_value = min(0.98, roughness_base + 0.14)
    nt.links.new(noise.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    return mat


def make_simple_pbr(name, color, roughness=0.5, metallic=0.0, spec=0.5):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        set_bsdf_input(bsdf, ["Specular IOR Level", "Specular"], spec)
    return mat


def _find_pbr_map(slot_dir: str, stem: str):
    for ext in ("jpg", "png", "exr"):
        p = os.path.join(slot_dir, f"{stem}.{ext}")
        if os.path.isfile(p):
            return p
    return None


def make_polyhaven_pbr(
    name,
    pbr_dir,
    slot,
    tint_rgb,
    tint_factor=0.55,
    tile_meters=2.4,
    rough_min=0.35,
    rough_max=0.82,
    normal_strength=0.65,
    metallic=0.0,
    spec=0.45,
    flute_scale=0.0,
    flute_strength=0.0,
    fallback_fn=None,
):
    """Build a triplanar-projected CC0 Poly Haven PBR Cycles material with historical tint & micro-detail."""
    slot_dir = os.path.join(pbr_dir, slot) if pbr_dir else ""
    diff_path = _find_pbr_map(slot_dir, "diffuse") if slot_dir else None
    if not diff_path:
        if fallback_fn:
            return fallback_fn()
        return make_simple_pbr(name, tint_rgb, roughness=(rough_min + rough_max) * 0.5, metallic=metallic, spec=spec)

    norm_path = _find_pbr_map(slot_dir, "normal")
    rough_path = _find_pbr_map(slot_dir, "roughness")
    ao_path = _find_pbr_map(slot_dir, "ao")

    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = metallic
    set_bsdf_input(bsdf, ["Specular IOR Level", "Specular"], spec)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    inv = 1.0 / max(0.1, tile_meters)
    mp.inputs["Scale"].default_value = (inv, inv, inv)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    def add_box_img(path, colorspace):
        img = bpy.data.images.load(path, check_existing=True)
        img.colorspace_settings.name = colorspace
        node = nt.nodes.new("ShaderNodeTexImage")
        node.image = img
        node.projection = "BOX"
        node.projection_blend = 0.16
        nt.links.new(mp.outputs["Vector"], node.inputs["Vector"])
        return node

    diff_node = add_box_img(diff_path, "sRGB")
    color_out = diff_node.outputs["Color"]

    # Multiply subtle AO from texture set for deep masonry mortar crevices
    if ao_path:
        ao_node = add_box_img(ao_path, "Non-Color")
        ao_mix = nt.nodes.new("ShaderNodeMix")
        ao_mix.data_type = "RGBA"
        ao_mix.blend_type = "MULTIPLY"
        ao_mix.inputs["Factor"].default_value = 0.42
        nt.links.new(color_out, ao_mix.inputs["A"])
        nt.links.new(ao_node.outputs["Color"], ao_mix.inputs["B"])
        color_out = ao_mix.outputs["Result"]

    # Blend towards historically calibrated Taipei 1940 color while keeping photographic texture luminance
    if tint_factor > 0.0:
        # Desaturate slightly or modulate via COLOR + MULTIPLY hybrid to preserve stone/brick grain
        hsv = nt.nodes.new("ShaderNodeHueSaturation")
        hsv.inputs["Saturation"].default_value = 0.35
        hsv.inputs["Value"].default_value = 1.15
        nt.links.new(color_out, hsv.inputs["Color"])

        tint_mul = nt.nodes.new("ShaderNodeMix")
        tint_mul.data_type = "RGBA"
        tint_mul.blend_type = "MULTIPLY"
        tint_mul.inputs["Factor"].default_value = 1.0
        nt.links.new(hsv.outputs["Color"], tint_mul.inputs["A"])
        tint_mul.inputs["B"].default_value = (*tint_rgb, 1.0)

        tint_blend = nt.nodes.new("ShaderNodeMix")
        tint_blend.data_type = "RGBA"
        tint_blend.blend_type = "MIX"
        tint_blend.inputs["Factor"].default_value = tint_factor
        nt.links.new(color_out, tint_blend.inputs["A"])
        nt.links.new(tint_mul.outputs["Result"], tint_blend.inputs["B"])
        color_out = tint_blend.outputs["Result"]

    # Subtle architectural macro weathering variance across large walls
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.22
    noise.inputs["Detail"].default_value = 4.0
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    w_map = nt.nodes.new("ShaderNodeMapRange")
    w_map.inputs["To Min"].default_value = 0.88
    w_map.inputs["To Max"].default_value = 1.04
    nt.links.new(noise.outputs["Fac"], w_map.inputs["Value"])
    w_mix = nt.nodes.new("ShaderNodeMix")
    w_mix.data_type = "RGBA"
    w_mix.blend_type = "MULTIPLY"
    w_mix.inputs["Factor"].default_value = 0.55
    nt.links.new(color_out, w_mix.inputs["A"])
    nt.links.new(w_map.outputs["Result"], w_mix.inputs["B"])
    nt.links.new(w_mix.outputs["Result"], bsdf.inputs["Base Color"])

    # Roughness map remapped to calibrated architectural range
    if rough_path:
        r_node = add_box_img(rough_path, "Non-Color")
        r_map = nt.nodes.new("ShaderNodeMapRange")
        r_map.inputs["To Min"].default_value = rough_min
        r_map.inputs["To Max"].default_value = rough_max
        nt.links.new(r_node.outputs["Color"], r_map.inputs["Value"])
        nt.links.new(r_map.outputs["Result"], bsdf.inputs["Roughness"])
    else:
        bsdf.inputs["Roughness"].default_value = (rough_min + rough_max) * 0.5

    # Normal map + optional 13-groove scratch-tile micro-fluting bump
    normal_socket = None
    if norm_path:
        n_node = add_box_img(norm_path, "Non-Color")
        n_map = nt.nodes.new("ShaderNodeNormalMap")
        n_map.inputs["Strength"].default_value = normal_strength
        nt.links.new(n_node.outputs["Color"], n_map.inputs["Color"])
        normal_socket = n_map.outputs["Normal"]

    if flute_scale > 0.0 and flute_strength > 0.0:
        wave = nt.nodes.new("ShaderNodeTexWave")
        wave.wave_type = "BANDS"
        wave.bands_direction = "Z"
        wave.inputs["Scale"].default_value = flute_scale
        wave.inputs["Distortion"].default_value = 0.12
        nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = flute_strength
        bump.inputs["Distance"].default_value = 0.012
        nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
        if normal_socket is not None:
            nt.links.new(normal_socket, bump.inputs["Normal"])
        normal_socket = bump.outputs["Normal"]

    if normal_socket is not None:
        nt.links.new(normal_socket, bsdf.inputs["Normal"])

    return mat


def build_material_palette(pbr_dir=""):
    pbr_used = bool(pbr_dir and os.path.isdir(pbr_dir))
    print(f"[PBR] Material palette mode: {'Poly Haven 2K CC0 (' + pbr_dir + ')' if pbr_used else 'Procedural fallback'}", flush=True)
    return {
        "red_brick": make_polyhaven_pbr(
            "Mat_RedBrick_Tatsuno", pbr_dir, "red_brick",
            tint_rgb=(0.55, 0.19, 0.13), tint_factor=0.35, tile_meters=2.4,
            rough_min=0.62, rough_max=0.88, normal_strength=0.75,
            fallback_fn=lambda: make_masonry_material(
                "Mat_RedBrick_Tatsuno", (0.42, 0.14, 0.10), (0.31, 0.10, 0.07),
                roughness_base=0.76, bump_strength=0.22, scale=4.2, brick_mode=True
            ),
        ),
        "beige_tile_13": make_polyhaven_pbr(
            "Mat_BeitouTile_13Groove", pbr_dir, "terracotta_tile_base",
            tint_rgb=(0.76, 0.56, 0.30), tint_factor=0.88, tile_meters=1.65,
            rough_min=0.48, rough_max=0.72, normal_strength=0.55,
            flute_scale=28.0, flute_strength=0.14,
            fallback_fn=lambda: make_masonry_material(
                "Mat_BeitouTile_13Groove", (0.64, 0.48, 0.27), (0.52, 0.38, 0.21),
                roughness_base=0.56, bump_strength=0.16, scale=18.0, flute_mode=True
            ),
        ),
        "frieze_gold_ochre": make_polyhaven_pbr(
            "Mat_Frieze_GoldOchre", pbr_dir, "stucco_plaster",
            tint_rgb=(0.82, 0.67, 0.39), tint_factor=0.85, tile_meters=2.2,
            rough_min=0.58, rough_max=0.78, normal_strength=0.35,
            fallback_fn=lambda: make_simple_pbr("Mat_Frieze_GoldOchre", (0.76, 0.61, 0.35), roughness=0.65),
        ),
        "granite_base": make_polyhaven_pbr(
            "Mat_Granite_Ashlar_1F", pbr_dir, "granite_ashlar",
            tint_rgb=(0.82, 0.77, 0.69), tint_factor=0.82, tile_meters=2.1,
            rough_min=0.52, rough_max=0.76, normal_strength=0.55,
            fallback_fn=lambda: make_masonry_material(
                "Mat_Granite_Ashlar_1F", (0.76, 0.72, 0.65), (0.66, 0.62, 0.56),
                roughness_base=0.64, bump_strength=0.14, scale=2.2
            ),
        ),
        "stone_trim": make_polyhaven_pbr(
            "Mat_WashedStone_Trim", pbr_dir, "stucco_plaster",
            tint_rgb=(0.79, 0.75, 0.67), tint_factor=0.78, tile_meters=2.6,
            rough_min=0.58, rough_max=0.80, normal_strength=0.40,
            fallback_fn=lambda: make_masonry_material(
                "Mat_WashedStone_Trim", (0.79, 0.76, 0.70), (0.68, 0.65, 0.59),
                roughness_base=0.66, bump_strength=0.10, scale=3.0
            ),
        ),
        "koa_glazed_tile": make_polyhaven_pbr(
            "Mat_KoaGlazed_EmeraldTile", pbr_dir, "koa_roof_tiles",
            tint_rgb=(0.07, 0.24, 0.21), tint_factor=0.90, tile_meters=1.8,
            rough_min=0.22, rough_max=0.42, normal_strength=0.70, spec=0.68,
            fallback_fn=lambda: make_simple_pbr("Mat_KoaGlazed_EmeraldTile", (0.06, 0.20, 0.18), roughness=0.30, spec=0.70),
        ),
        "eave_white_cap": make_simple_pbr("Mat_Eave_WhiteCap", (0.86, 0.83, 0.77), roughness=0.46, metallic=0.0, spec=0.55),
        "copper_patina": make_polyhaven_pbr(
            "Mat_CopperPatina_Dome", pbr_dir, "copper_patina",
            tint_rgb=(0.24, 0.45, 0.39), tint_factor=0.68, tile_meters=2.5,
            rough_min=0.36, rough_max=0.60, normal_strength=0.45, metallic=0.35,
            fallback_fn=lambda: make_masonry_material(
                "Mat_CopperPatina_Dome", (0.28, 0.46, 0.40), (0.20, 0.34, 0.30),
                roughness_base=0.46, bump_strength=0.08, scale=4.0
            ),
        ),
        "slate_roof": make_polyhaven_pbr(
            "Mat_Slate_Roof", pbr_dir, "slate_mansard",
            tint_rgb=(0.14, 0.16, 0.19), tint_factor=0.45, tile_meters=2.0,
            rough_min=0.42, rough_max=0.68, normal_strength=0.65,
            fallback_fn=lambda: make_masonry_material(
                "Mat_Slate_Roof", (0.14, 0.15, 0.17), (0.09, 0.10, 0.12),
                roughness_base=0.55, bump_strength=0.16, scale=6.0, flute_mode=True
            ),
        ),
        "dark_wood": make_polyhaven_pbr(
            "Mat_Timber_Frame", pbr_dir, "dark_teak",
            tint_rgb=(0.24, 0.11, 0.06), tint_factor=0.72, tile_meters=1.6,
            rough_min=0.40, rough_max=0.64, normal_strength=0.45,
            fallback_fn=lambda: make_simple_pbr("Mat_Timber_Frame", (0.20, 0.10, 0.05), roughness=0.52, metallic=0.0),
        ),
        "bronze_finial": make_polyhaven_pbr(
            "Mat_Bronze_Finial", pbr_dir, "aged_bronze",
            tint_rgb=(0.24, 0.21, 0.17), tint_factor=0.70, tile_meters=1.2,
            rough_min=0.28, rough_max=0.48, normal_strength=0.35, metallic=0.72,
            fallback_fn=lambda: make_simple_pbr("Mat_Bronze_Finial", (0.24, 0.21, 0.16), roughness=0.36, metallic=0.72),
        ),
        "steel_deco": make_simple_pbr("Mat_Steel_ArtDeco", (0.50, 0.53, 0.56), roughness=0.38, metallic=0.38, spec=0.60),
        "wrought_iron": make_simple_pbr("Mat_Wrought_Iron", (0.08, 0.07, 0.07), roughness=0.44, metallic=0.75, spec=0.60),
        "glass": make_simple_pbr("Mat_Window_Glass", (0.06, 0.11, 0.15), roughness=0.06, metallic=0.22, spec=0.95),
        "dark_interior": make_simple_pbr("Mat_Recess_Dark", (0.035, 0.030, 0.025), roughness=0.94, metallic=0.0),
        "plaza": make_polyhaven_pbr(
            "Mat_Plaza_Stone", pbr_dir, "granite_ashlar",
            tint_rgb=(0.45, 0.44, 0.41), tint_factor=0.60, tile_meters=3.2,
            rough_min=0.78, rough_max=0.94, normal_strength=0.35,
            fallback_fn=lambda: make_masonry_material(
                "Mat_Plaza_Stone", (0.48, 0.46, 0.42), (0.37, 0.35, 0.31),
                roughness_base=0.88, bump_strength=0.12, scale=2.0
            ),
        ),
    }


# ---------------------------------------------------------------------------
# Reusable Geometry Helpers (with Instancing & Bevels)
# ---------------------------------------------------------------------------

def ensure_collection(name):
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def add_box(col, name, center, size, mat=None, bevel_w=0.04, rot_z=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel_w > 0.0:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=min(bevel_w, min(size) * 0.18),
            segments=2,
            affect="EDGES",
            clamp_overlap=True,
        )
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    obj.location = center
    obj.rotation_euler = (0.0, 0.0, rot_z)
    if mat:
        obj.data.materials.append(mat)
    return obj


def add_cylinder(col, name, center, radius_bottom, radius_top, height, segs=24, mat=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segs,
        radius1=radius_bottom,
        radius2=radius_top,
        depth=height,
    )
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    obj.location = center
    if mat:
        obj.data.materials.append(mat)
    return obj


def add_dome(col, name, center, radius, height, segs=28, rings=14, mat=None):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    to_del = [v for v in bm.verts if v.co.z < -0.02]
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context="VERTS")
    for v in bm.verts:
        v.co.x *= radius
        v.co.y *= radius
        v.co.z = max(0.0, v.co.z) * height
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    obj.location = center
    if mat:
        obj.data.materials.append(mat)
    return obj


def add_hip_roof(col, name, center_base, width, depth, ridge_h, inset_x=0.32, inset_y=0.32, mat=None, rot_z=0.0):
    hw, hd = width * 0.5, depth * 0.5
    tw, td = hw * (1.0 - inset_x), hd * (1.0 - inset_y)
    bm = bmesh.new()
    v0 = bm.verts.new((-hw, -hd, 0.0))
    v1 = bm.verts.new((hw, -hd, 0.0))
    v2 = bm.verts.new((hw, hd, 0.0))
    v3 = bm.verts.new((-hw, hd, 0.0))
    v4 = bm.verts.new((-tw, -td, ridge_h))
    v5 = bm.verts.new((tw, -td, ridge_h))
    v6 = bm.verts.new((tw, td, ridge_h))
    v7 = bm.verts.new((-tw, td, ridge_h))
    bm.faces.new((v0, v3, v2, v1))
    bm.faces.new((v0, v1, v5, v4))
    bm.faces.new((v1, v2, v6, v5))
    bm.faces.new((v2, v3, v7, v6))
    bm.faces.new((v3, v0, v4, v7))
    bm.faces.new((v4, v5, v6, v7))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    obj.location = center_base
    obj.rotation_euler = (0.0, 0.0, rot_z)
    if mat:
        obj.data.materials.append(mat)
    return obj


def create_window_module_mesh(name, width, height, depth, mats):
    """Reusable multi-material double-hung sash window mesh (instanced across facades)."""
    bm = bmesh.new()

    def box(cx, cy, cz, sx, sy, sz, mat_idx):
        res = bmesh.ops.create_cube(bm, size=1.0)
        verts = res["verts"]
        bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=verts)
        bmesh.ops.translate(bm, vec=(cx, cy, cz), verts=verts)
        for f in bm.faces:
            if all(v in verts for v in f.verts):
                f.material_index = mat_idx

    # mat_idx: 0=stone surround/sill, 1=timber sash/mullion, 2=reflective glass
    frame_t = min(0.16, width * 0.10)
    # Stone lintel & sill
    box(0, depth * 0.45, height * 0.5 + 0.12, width + 0.36, depth + 0.28, 0.24, 0)
    box(0, depth * 0.55, -height * 0.5 - 0.10, width + 0.40, depth + 0.34, 0.20, 0)
    # Outer vertical jambs
    box(-width * 0.5 + frame_t * 0.5, depth * 0.32, 0, frame_t, depth, height, 0)
    box(width * 0.5 - frame_t * 0.5, depth * 0.32, 0, frame_t, depth, height, 0)
    # Timber double-hung meeting rail + vertical mullion
    box(0, depth * 0.22, 0.02, width - frame_t * 1.4, 0.10, 0.11, 1)
    box(0, depth * 0.22, 0.0, 0.08, 0.10, height - 0.12, 1)
    # Recessed reflective glass pane
    box(0, depth * 0.12, 0, width - frame_t * 1.6, 0.06, height - 0.10, 2)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mats["stone_trim"])
    mesh.materials.append(mats["dark_wood"])
    mesh.materials.append(mats["glass"])
    return mesh


def place_window_row(col, base_name, shared_mesh, points_with_rot):
    for i, (pos, rot_z) in enumerate(points_with_rot):
        obj = bpy.data.objects.new(f"{base_name}_{i:03d}", shared_mesh)
        col.objects.link(obj)
        obj.location = pos
        obj.rotation_euler = (0.0, 0.0, rot_z)


def add_classical_column(col, name, x, y, z_base, height, radius, mat_shaft, mat_trim):
    add_box(col, f"{name}_Plinth", (x, y, z_base + 0.25), (radius * 2.8, radius * 2.8, 0.5), mat_trim, bevel_w=0.03)
    add_cylinder(col, f"{name}_Shaft", (x, y, z_base + 0.5 + (height - 1.0) * 0.5), radius, radius * 0.88, height - 1.0, segs=18, mat=mat_shaft)
    add_box(col, f"{name}_Cap", (x, y, z_base + height - 0.25), (radius * 2.9, radius * 2.9, 0.5), mat_trim, bevel_w=0.04)


# ---------------------------------------------------------------------------
# Forensic Architectural Sculpting Helpers (Tier S v2)
# ---------------------------------------------------------------------------

def add_extruded_poly(col, name, pts_xy, z_bottom, height, mat=None, bevel_w=0.0):
    bm = bmesh.new()
    verts = [bm.verts.new((x, y, z_bottom)) for (x, y) in pts_xy]
    face = bm.faces.new(verts)
    bmesh.ops.recalc_face_normals(bm, faces=[face])
    ret = bmesh.ops.extrude_face_region(bm, geom=[face])
    top_verts = [e for e in ret["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0.0, 0.0, height), verts=top_verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel_w > 0.0:
        bmesh.ops.bevel(
            bm, geom=list(bm.edges), offset=bevel_w, segments=2, affect="EDGES", clamp_overlap=True
        )
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    if mat:
        obj.data.materials.append(mat)
    return obj


def try_import_ornament_mesh(ornaments_dir: str, ornament_id: str, mat=None):
    """If a Colab Hunyuan3D-generated ornament .glb exists, load and return its Mesh datablock."""
    if not ornaments_dir:
        return None
    glb_path = os.path.join(ornaments_dir, f"{ornament_id}.glb")
    if not os.path.isfile(glb_path):
        return None
    before = set(bpy.data.objects)
    try:
        bpy.ops.import_scene.gltf(filepath=glb_path)
    except Exception as exc:
        print(f"[WARN] Could not import ornament {glb_path}: {exc}", flush=True)
        return None
    added = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    if not added:
        return None
    mesh = added[0].data.copy()
    for o in bpy.data.objects:
        if o not in before:
            bpy.data.objects.remove(o, do_unlink=True)
    if mat:
        mesh.materials.clear()
        mesh.materials.append(mat)
    print(f"[ORNAMENT] Loaded Hunyuan3D mesh: {ornament_id}.glb", flush=True)
    return mesh


def create_osaka_sash_bay_mesh(name, width, height, sashes, pane_cols, pane_rows, mats, with_stone_surround=False):
    """
    Forensic 1937 Osaka Shosen multi-unit double-hung mahogany sash window bay.
    Local +Y points OUTWARD from facade; origin sits on outer wall surface at bay center.
    Recesses cleanly backward into -Y with deep jambs, dark interior box, mahogany frames,
    meeting rail, thin muntins, cast-stone splayed sill, and reflective glass.
    """
    bm = bmesh.new()

    def box(cx, cy, cz, sx, sy, sz, mat_idx):
        res = bmesh.ops.create_cube(bm, size=1.0)
        verts = res["verts"]
        bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=verts)
        bmesh.ops.translate(bm, vec=(cx, cy, cz), verts=verts)
        for f in bm.faces:
            if all(v in verts for v in f.verts):
                f.material_index = mat_idx

    # Material indices: 0=stone_trim, 1=dark_wood, 2=glass, 3=dark_interior
    recess = 0.28
    # Dark shadow backing recessed behind glass (eliminates hollow/sticker look)
    box(0.0, -recess + 0.02, 0.0, width - 0.06, 0.04, height - 0.06, 3)
    # Recessed reflective glass plane (slightly ahead of dark interior)
    box(0.0, -recess + 0.09, 0.0, width - 0.10, 0.03, height - 0.10, 2)

    # Outer architectural stone surround / splayed cast-stone sill & head reveal
    sill_w = width + (0.24 if not with_stone_surround else 0.18)
    box(0.0, 0.06, -height * 0.5 - 0.075, sill_w, 0.36, 0.15, 0)
    box(0.0, -0.02, -height * 0.5 - 0.16, sill_w - 0.06, 0.22, 0.05, 0)  # under-sill drip lip
    # Recessed stone/brick reveals at top, left, right
    box(0.0, -recess * 0.45, height * 0.5 + 0.04, width + 0.16, recess + 0.10, 0.09, 0)
    box(-width * 0.5 - 0.05, -recess * 0.45, 0.0, 0.10, recess + 0.08, height + 0.12, 0)
    box(width * 0.5 + 0.05, -recess * 0.45, 0.0, 0.10, recess + 0.08, height + 0.12, 0)

    # Outer perimeter mahogany frame
    outer_f = 0.09
    box(0.0, -0.10, height * 0.5 - outer_f * 0.5, width, 0.14, outer_f, 1)
    box(0.0, -0.10, -height * 0.5 + outer_f * 0.5, width, 0.14, outer_f, 1)
    box(-width * 0.5 + outer_f * 0.5, -0.10, 0.0, outer_f, 0.14, height, 1)
    box(width * 0.5 - outer_f * 0.5, -0.10, 0.0, outer_f, 0.14, height, 1)

    # Thick vertical timber mullions separating the sashes (tripartite = 3 sashes)
    unit_w = width / sashes
    for s in range(1, sashes):
        mx = -width * 0.5 + s * unit_w
        box(mx, -0.08, 0.0, 0.11, 0.16, height - 0.04, 1)

    # Within each sash: double-hung meeting rail + inner sash stiles + crisp muntin grid
    for s in range(sashes):
        cx = -width * 0.5 + (s + 0.5) * unit_w
        uw = unit_w - 0.12
        # Upper & lower sash side stiles
        box(cx - uw * 0.5 + 0.03, -0.13, 0.0, 0.055, 0.08, height - 0.14, 1)
        box(cx + uw * 0.5 - 0.03, -0.13, 0.0, 0.055, 0.08, height - 0.14, 1)
        # Double-hung heavy central meeting rail
        box(cx, -0.11, 0.03, uw, 0.10, 0.085, 1)
        # Vertical muntin(s)
        for c in range(1, pane_cols):
            vx = cx - uw * 0.5 + (c / pane_cols) * uw
            box(vx, -0.14, 0.0, 0.032, 0.055, height - 0.16, 1)
        # Horizontal muntins (e.g. 5 rows matching real photo 2x5 panes)
        for r in range(1, pane_rows):
            rz = -height * 0.5 + (r / pane_rows) * height
            if abs(rz - 0.03) < 0.08:
                continue
            box(cx, -0.14, rz, uw, 0.055, 0.032, 1)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mats["stone_trim"])
    mesh.materials.append(mats["dark_wood"])
    mesh.materials.append(mats["glass"])
    mesh.materials.append(mats["dark_interior"])
    return mesh


def create_frieze_medallion_mesh(name, mat):
    """Sculpted low-relief trefoil/cloud-scroll medallion matching Osaka Shosen cornice frieze."""
    bm = bmesh.new()

    def add_lobe(cx, cy, cz, sx, sy, sz):
        res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        verts = res["verts"]
        bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=verts)
        bmesh.ops.translate(bm, vec=(cx, cy, cz), verts=verts)

    # Central crest + 2 flanking stepped scroll volutes + base plinth bar
    add_lobe(0.0, 0.04, 0.16, 0.24, 0.09, 0.24)
    add_lobe(-0.28, 0.03, 0.04, 0.22, 0.08, 0.18)
    add_lobe(0.28, 0.03, 0.04, 0.22, 0.08, 0.18)
    add_lobe(-0.54, 0.02, -0.06, 0.16, 0.07, 0.12)
    add_lobe(0.54, 0.02, -0.06, 0.16, 0.07, 0.12)
    res = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(1.32, 0.11, 0.09), verts=res["verts"])
    bmesh.ops.translate(bm, vec=(0.0, 0.02, -0.16), verts=res["verts"])

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    mesh.materials.append(mat)
    return mesh


def create_gegyo_pendant_mesh(name, mat):
    """Sculpted traditional Japanese/Koa-shiki carved gable hanging pendant (懸魚)."""
    bm = bmesh.new()

    def part(cx, cy, cz, sx, sy, sz):
        res = bmesh.ops.create_cube(bm, size=1.0)
        v = res["verts"]
        bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=v)
        bmesh.ops.translate(bm, vec=(cx, cy, cz), verts=v)
        bmesh.ops.bevel(bm, geom=[e for e in bm.edges if all(vert in v for vert in e.verts)], offset=0.02, segments=2, clamp_overlap=True)

    # Central heart/drop + upper collar + twin flanking scroll wings
    part(0.0, 0.0, 0.18, 0.28, 0.16, 0.14)
    part(0.0, 0.02, -0.02, 0.22, 0.18, 0.36)
    part(-0.18, 0.0, 0.04, 0.16, 0.14, 0.20)
    part(0.18, 0.0, 0.04, 0.16, 0.14, 0.20)
    res = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.09)
    bmesh.ops.translate(bm, vec=(0.0, 0.07, 0.02), verts=res["verts"])

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    return mesh


def add_concave_pagoda_roof(col, name, center_xy, z_base, base_w, base_d, height, flare=0.34, rings=10, mat_tile=None, mat_cap=None):
    """
    True concave-flared Orientalist pyramidal roof (寶形造) with curved eaves,
    3D radial barrel-tile courses (筒瓦), white drip end-caps (軒丸瓦),
    4 curved corner hip ridges (降棟), and upturned corner finials (鬼瓦).
    """
    cx, cy = center_xy
    bm = bmesh.new()
    ring_verts = []
    for i in range(rings + 1):
        t = i / rings  # 0 at eave -> 1 at apex
        # Concave upward-swept curve: steeper near top, gentle flared eaves at bottom
        scale = (1.0 - t) ** 0.92
        z_curve = height * (t ** 1.48)
        # Extra slight upward corner lift at the outer eave edge
        eave_lift = flare * ((1.0 - t) ** 3.2)
        hw = max(0.06, base_w * 0.5 * scale)
        hd = max(0.06, base_d * 0.5 * scale)
        z = z_base + z_curve + eave_lift
        v0 = bm.verts.new((cx - hw, cy - hd, z))
        v1 = bm.verts.new((cx + hw, cy - hd, z))
        v2 = bm.verts.new((cx + hw, cy + hd, z))
        v3 = bm.verts.new((cx - hw, cy + hd, z))
        ring_verts.append((v0, v1, v2, v3))

    for i in range(rings):
        a = ring_verts[i]
        b = ring_verts[i + 1]
        for k in range(4):
            kn = (k + 1) % 4
            bm.faces.new((a[k], a[kn], b[kn], b[k]))

    # Cap underside & tiny apex
    bm.faces.new((ring_verts[0][0], ring_verts[0][3], ring_verts[0][2], ring_verts[0][1]))
    bm.faces.new(ring_verts[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Give roof deck thickness via solidify-like skirt rim
    mesh = bpy.data.meshes.new(name + "_DeckMesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name + "_Deck", mesh)
    col.objects.link(obj)
    if mat_tile:
        obj.data.materials.append(mat_tile)

    # Sculpt 3D curved barrel-tile ribs (筒瓦) & white round drip-tile end-caps (軒丸瓦) on all 4 slopes
    bm_ribs = bmesh.new()
    bm_caps = bmesh.new()

    def add_seg_bar(target_bm, p0, p1, radius_w, radius_h):
        d = p1 - p0
        length = d.length
        if length < 1e-4:
            return
        mid = (p0 + p1) * 0.5
        rot = d.normalized().to_track_quat("X", "Z").to_matrix().to_4x4()
        res = bmesh.ops.create_cube(target_bm, size=1.0)
        v = res["verts"]
        bmesh.ops.scale(target_bm, vec=(length + 0.03, radius_w, radius_h), verts=v)
        bmesh.ops.transform(target_bm, matrix=Matrix.Translation(mid) @ rot, verts=v)

    def roof_pt(side, u, t):
        # u in [-1, 1] along side, t in [0, 1] eave -> apex
        scale = (1.0 - t) ** 0.92
        z_curve = height * (t ** 1.48)
        eave_lift = flare * ((1.0 - t) ** 3.2) * (0.35 + 0.65 * (u * u))
        hw = max(0.06, base_w * 0.5 * scale)
        hd = max(0.06, base_d * 0.5 * scale)
        z = z_base + z_curve + eave_lift + 0.05
        if side == 0:   # North (+Y)
            return Vector((cx + u * hw, cy + hd, z))
        elif side == 1: # East (+X)
            return Vector((cx + hw, cy - u * hd, z))
        elif side == 2: # South (-Y)
            return Vector((cx - u * hw, cy - hd, z))
        else:           # West (-X)
            return Vector((cx - hw, cy + u * hd, z))

    # Radial tile ribs along all 4 slopes (15 ribs per side)
    n_ribs = 15
    for side in range(4):
        for r in range(n_ribs):
            u = -0.94 + (r / (n_ribs - 1)) * 1.88
            pts = [roof_pt(side, u, k / 5.0) for k in range(6)]
            for k in range(5):
                add_seg_bar(bm_ribs, pts[k], pts[k + 1], 0.09, 0.09)
            # White semicircular eave drip end-cap (軒丸瓦) at t = 0
            p_eave = pts[0]
            res = bmesh.ops.create_icosphere(bm_caps, subdivisions=1, radius=0.075)
            bmesh.ops.translate(bm_caps, vec=p_eave + Vector((0.0, 0.0, -0.02)), verts=res["verts"])

        # Thick curved corner hip ridge (降棟) along u = +1.0
        hip_pts = [roof_pt(side, 1.0, k / 6.0) + Vector((0, 0, 0.06)) for k in range(7)]
        for k in range(6):
            add_seg_bar(bm_ribs, hip_pts[k], hip_pts[k + 1], 0.22, 0.22)
        # Upturned corner oni-gawara finial (鬼瓦) at eave corner
        p_cor = hip_pts[0]
        res = bmesh.ops.create_cube(bm_ribs, size=1.0)
        bmesh.ops.scale(bm_ribs, vec=(0.28, 0.28, 0.36), verts=res["verts"])
        bmesh.ops.translate(bm_ribs, vec=p_cor + Vector((0.0, 0.0, 0.16)), verts=res["verts"])

    m_ribs = bpy.data.meshes.new(name + "_RibsMesh")
    bm_ribs.to_mesh(m_ribs)
    bm_ribs.free()
    o_ribs = bpy.data.objects.new(name + "_TileRibs", m_ribs)
    col.objects.link(o_ribs)
    if mat_tile:
        o_ribs.data.materials.append(mat_tile)

    m_caps = bpy.data.meshes.new(name + "_CapsMesh")
    bm_caps.to_mesh(m_caps)
    bm_caps.free()
    o_caps = bpy.data.objects.new(name + "_EaveCaps", m_caps)
    col.objects.link(o_caps)
    if mat_cap:
        o_caps.data.materials.append(mat_cap)

    return obj


# ---------------------------------------------------------------------------
# Tier S Landmark 1: 大阪商船株式會社臺北支店 (國家攝影文化中心臺北館, 1937 渡邊節)
# Forensic photo-matched sculpture aligned 1:1 with engine footprint:
#   W = 30.0m (x: -15..+15), D = 21.6m (y: -10.8..+10.8, +Y = North Zhongxiao W. Rd),
#   45° NE Chamfer cut 5.4m x 5.4m facing intersection (+X, +Y).
# ---------------------------------------------------------------------------

def build_osaka_shosen(mats, ornaments_dir=""):
    col = ensure_collection("TierS_Osaka_Shosen")

    hw, hd, cut = 15.0, 10.8, 5.4
    # Main chamfered polygon footprint (CCW)
    outer_poly = [
        (-hw, -hd),
        (hw, -hd),
        (hw, hd - cut),       # (+15.0, +5.4)
        (hw - cut, hd),       # (+9.6, +10.8)
        (-hw, hd),
    ]

    # 1. Walkable 1F Granite Arcade Pavement Slab (z = 0.0..0.14m)
    add_extruded_poly(col, "Osaka_1F_ArcadeFloor", outer_poly, 0.0, 0.14, mats["plaza"], bevel_w=0.02)

    # 2. Recessed 1F Core Wall WITH True Quarter-Round Curved Corner Wall (matching photo 04 & scale model 08!)
    arc_cx, arc_cy, arc_r = 8.15, 3.95, 3.40
    core_poly = [(-hw, -hd), (hw - 3.45, -hd), (hw - 3.45, arc_cy)]
    for i in range(13):
        ang = (i / 12.0) * (math.pi * 0.5)  # 0 (East) -> 90 deg (North)
        core_poly.append((arc_cx + arc_r * math.cos(ang), arc_cy + arc_r * math.sin(ang)))
    core_poly.append((-hw, hd - 3.45))

    # 1F recessed granite plinth skirt (z = 0.14..0.72m) & Beitou ochre tile core wall (z = 0.72..3.82m)
    add_extruded_poly(col, "Osaka_1F_CorePlinth", core_poly, 0.14, 0.58, mats["stone_trim"])
    add_extruded_poly(col, "Osaka_1F_CoreWall", core_poly, 0.72, 3.12, mats["beige_tile_13"])

    # 3. 1F Outer Dry-Hung Ashlar Granite Colonnade Piers + Coffered Arcade Ceiling Beams
    pier_z0, pier_h = 0.14, 3.68
    pier_zc = pier_z0 + pier_h * 0.5
    # North colonnade piers (7 piers matching photo 02)
    north_pier_xs = [-14.48, -10.55, -6.55, -2.55, 1.45, 5.45, 9.35]
    for i, px in enumerate(north_pier_xs):
        add_box(col, f"Osaka_1F_PierN_{i}", (px, 10.30, pier_zc), (0.94, 0.94, pier_h), mats["granite_base"], bevel_w=0.025)
        add_box(col, f"Osaka_1F_PierNBase_{i}", (px, 10.30, 0.30), (1.02, 1.02, 0.32), mats["stone_trim"], bevel_w=0.015)
        # Coffered arcade transverse structural ceiling beam
        add_box(col, f"Osaka_1F_BeamN_{i}", (px, 8.85, 3.65), (0.48, 3.10, 0.36), mats["stone_trim"], bevel_w=0.01)

    # East colonnade piers (5 piers)
    east_pier_ys = [5.15, 1.35, -2.55, -6.45, -10.28]
    for i, py in enumerate(east_pier_ys):
        add_box(col, f"Osaka_1F_PierE_{i}", (14.48, py, pier_zc), (0.94, 0.94, pier_h), mats["granite_base"], bevel_w=0.025)
        add_box(col, f"Osaka_1F_PierEBase_{i}", (14.48, py, 0.30), (1.02, 1.02, 0.32), mats["stone_trim"], bevel_w=0.015)
        add_box(col, f"Osaka_1F_BeamE_{i}", (13.00, py, 3.65), (3.10, 0.48, 0.36), mats["stone_trim"], bevel_w=0.01)

    # Arcade ceiling soffit slab (z = 3.74..3.88m)
    add_extruded_poly(col, "Osaka_1F_ArcadeCeiling", outer_poly, 3.74, 0.14, mats["stone_trim"])

    # Deep 2-Course Ashlar Granite Spandrel Entablature Belt wrapping full chamfered perimeter (z = 3.82..4.82m)
    belt_poly = [
        (-hw - 0.08, -hd - 0.08),
        (hw + 0.08, -hd - 0.08),
        (hw + 0.08, hd - cut + 0.05),
        (hw - cut + 0.05, hd + 0.08),
        (-hw - 0.08, hd + 0.08),
    ]
    add_extruded_poly(col, "Osaka_1F_BeltLower", belt_poly, 3.82, 0.48, mats["granite_base"], bevel_w=0.015)
    add_extruded_poly(col, "Osaka_1F_BeltUpper", belt_poly, 4.32, 0.48, mats["granite_base"], bevel_w=0.015)
    # Crisp projecting cast-stone drip moulding above 1F granite belt (z = 4.80..4.92m)
    drip_poly = [
        (-hw - 0.16, -hd - 0.16),
        (hw + 0.16, -hd - 0.16),
        (hw + 0.16, hd - cut + 0.10),
        (hw - cut + 0.10, hd + 0.16),
        (-hw - 0.16, hd + 0.16),
    ]
    add_extruded_poly(col, "Osaka_1F_BeltDrip", drip_poly, 4.80, 0.12, mats["stone_trim"], bevel_w=0.01)

    # 4. 1F Recessed Main Corner Entrance (Art Deco stepped stone frame + fluted steel + sidelight grilles + steps!)
    ent_x = arc_cx + (arc_r + 0.05) * math.cos(math.pi * 0.25)
    ent_y = arc_cy + (arc_r + 0.05) * math.sin(math.pi * 0.25)
    ent_rot = -math.pi * 0.25  # local +Y faces NE outward

    def add_local_box(parent_pos, rot_z, name, lx, ly, lz, sx, sy, sz, mat, bevel_w=0.01):
        c, s = math.cos(rot_z), math.sin(rot_z)
        wx = parent_pos[0] + lx * c - ly * s
        wy = parent_pos[1] + lx * s + ly * c
        wz = parent_pos[2] + lz
        return add_box(col, name, (wx, wy, wz), (sx, sy, sz), mat, bevel_w=bevel_w, rot_z=rot_z)

    ent_base = (ent_x, ent_y, 0.14)
    # Stepped cast-granite portal surround
    add_local_box(ent_base, ent_rot, "Osaka_MainEnt_Lintel", 0.0, 0.05, 3.12, 3.20, 0.48, 0.56, mats["granite_base"], 0.015)
    add_local_box(ent_base, ent_rot, "Osaka_MainEnt_JambL", -1.42, 0.05, 1.45, 0.38, 0.48, 2.90, mats["granite_base"], 0.015)
    add_local_box(ent_base, ent_rot, "Osaka_MainEnt_JambR", 1.42, 0.05, 1.45, 0.38, 0.48, 2.90, mats["granite_base"], 0.015)
    # Art Deco silver-grey fluted steel portal frame & sidelights
    add_local_box(ent_base, ent_rot, "Osaka_MainEnt_Recess", 0.0, -0.18, 1.42, 2.48, 0.10, 2.80, mats["dark_interior"], 0.0)
    add_local_box(ent_base, ent_rot, "Osaka_MainEnt_Glass", 0.0, -0.06, 1.42, 2.40, 0.04, 2.74, mats["glass"], 0.0)
    add_local_box(ent_base, ent_rot, "Osaka_MainEnt_Transom", 0.0, 0.02, 2.28, 2.50, 0.14, 0.14, mats["steel_deco"], 0.01)
    for sx in (-0.82, 0.82):
        add_local_box(ent_base, ent_rot, f"Osaka_MainEnt_Mullion_{sx:+.2f}", sx, 0.04, 1.40, 0.16, 0.18, 2.78, mats["steel_deco"], 0.015)
    # Geometric Art Deco sidelight vertical iron bars
    for sx in (-1.04, -0.96, 0.96, 1.04):
        add_local_box(ent_base, ent_rot, f"Osaka_MainEnt_Grille_{sx:+.2f}", sx, 0.02, 1.38, 0.03, 0.04, 2.55, mats["steel_deco"], 0.0)
    # 4 granite interior entry steps visible inside doorway
    for st in range(4):
        add_local_box(ent_base, ent_rot, f"Osaka_MainEnt_Step_{st}", 0.0, -0.05 - st * 0.24, 0.08 + st * 0.15, 1.60, 0.28, 0.15, mats["granite_base"], 0.008)

    # 1F Secondary North Entrance (photo 05) + 1F Recessed Arcade Windows with Diamond Wrought-Iron Grilles (photo 02)
    sec_base = (3.45, 7.35, 0.14)
    add_local_box(sec_base, 0.0, "Osaka_NorthEnt_Lintel", 0.0, 0.06, 2.95, 2.45, 0.36, 0.42, mats["granite_base"], 0.015)
    add_local_box(sec_base, 0.0, "Osaka_NorthEnt_JambL", -1.08, 0.06, 1.40, 0.30, 0.36, 2.80, mats["granite_base"], 0.015)
    add_local_box(sec_base, 0.0, "Osaka_NorthEnt_JambR", 1.08, 0.06, 1.40, 0.30, 0.36, 2.80, mats["granite_base"], 0.015)
    add_local_box(sec_base, 0.0, "Osaka_NorthEnt_Back", 0.0, -0.14, 1.38, 1.86, 0.08, 2.74, mats["dark_interior"], 0.0)
    add_local_box(sec_base, 0.0, "Osaka_NorthEnt_Glass", 0.0, -0.04, 1.38, 1.82, 0.04, 2.70, mats["glass"], 0.0)
    add_local_box(sec_base, 0.0, "Osaka_NorthEnt_Transom", 0.0, 0.01, 2.15, 1.88, 0.10, 0.10, mats["steel_deco"], 0.008)

    # 1F Recessed Arcade Windows along North & East inner walls with wrought-iron security lattice
    for idx, wx in enumerate([-12.5, -8.55, -4.55, -0.55]):
        w_w, w_h = 2.65, 1.95
        add_box(col, f"Osaka_1F_WinBackN_{idx}", (wx, 7.22, 2.02), (w_w, 0.08, w_h), mats["dark_interior"], 0.0)
        add_box(col, f"Osaka_1F_WinGlassN_{idx}", (wx, 7.29, 2.02), (w_w - 0.10, 0.04, w_h - 0.10), mats["glass"], 0.0)
        add_box(col, f"Osaka_1F_WinFrameTopN_{idx}", (wx, 7.36, 2.02 + w_h * 0.5), (w_w + 0.12, 0.16, 0.10), mats["dark_wood"], 0.008)
        add_box(col, f"Osaka_1F_WinFrameBotN_{idx}", (wx, 7.38, 2.02 - w_h * 0.5), (w_w + 0.16, 0.22, 0.12), mats["stone_trim"], 0.008)
        # Wrought-iron vertical & horizontal security lattice bars
        for gx in (-0.85, 0.0, 0.85):
            add_box(col, f"Osaka_1F_GrilleVN_{idx}_{gx:+.1f}", (wx + gx, 7.35, 2.02), (0.045, 0.05, w_h - 0.08), mats["wrought_iron"], 0.0)
        for gz in (-0.50, 0.0, 0.50):
            add_box(col, f"Osaka_1F_GrilleHN_{idx}_{gz:+.1f}", (wx, 7.35, 2.02 + gz), (w_w - 0.08, 0.05, 0.045), mats["wrought_iron"], 0.0)

    for idx, wy in enumerate([1.2, -2.6, -6.4]):
        w_w, w_h = 2.45, 1.95
        add_box(col, f"Osaka_1F_WinBackE_{idx}", (11.42, wy, 2.02), (0.08, w_w, w_h), mats["dark_interior"], 0.0)
        add_box(col, f"Osaka_1F_WinGlassE_{idx}", (11.49, wy, 2.02), (0.04, w_w - 0.10, w_h - 0.10), mats["glass"], 0.0)
        add_box(col, f"Osaka_1F_WinSillE_{idx}", (11.58, wy, 2.02 - w_h * 0.5), (0.22, w_w + 0.16, 0.12), mats["stone_trim"], 0.008)
        for gy in (-0.75, 0.0, 0.75):
            add_box(col, f"Osaka_1F_GrilleVE_{idx}_{gy:+.1f}", (11.55, wy + gy, 2.02), (0.05, 0.045, w_h - 0.08), mats["wrought_iron"], 0.0)

    # 5. Main 2F–3F Beitou 13-Groove Ochre Tile Upper Mass (z = 4.92..13.20m)
    add_extruded_poly(col, "Osaka_23F_MainBody", outer_poly, 4.92, 8.28, mats["beige_tile_13"], bevel_w=0.02)

    # Continuous Crisp Horizontal Cast-Stone String Courses across 2F & 3F (exact match to photo 01 & 02!)
    for z_band, h_band, name_b in [
        (5.78, 0.13, "Osaka_Band_2FSill"),
        (8.98, 0.16, "Osaka_Band_2F3FDiv"),
        (9.88, 0.13, "Osaka_Band_3FSill"),
        (13.06, 0.18, "Osaka_Band_3FLintel"),
    ]:
        b_poly = [
            (-hw - 0.09, -hd - 0.09),
            (hw + 0.09, -hd - 0.09),
            (hw + 0.09, hd - cut + 0.06),
            (hw - cut + 0.06, hd + 0.09),
            (-hw - 0.09, hd + 0.09),
        ]
        add_extruded_poly(col, name_b, b_poly, z_band, h_band, mats["stone_trim"])

    # Vertical cast-stone structural division strip separating far-west bay on North facade (photo 02 left!)
    add_box(col, "Osaka_North_WestPilaster", (-12.35, 10.82, 9.05), (0.28, 0.14, 8.25), mats["stone_trim"], bevel_w=0.01)

    # 6. Upper Recessed Decorative Frieze Band + Sculpted Relief Medallions (z = 13.20..14.08m)
    add_extruded_poly(col, "Osaka_3F_FriezeBand", outer_poly, 13.20, 0.88, mats["frieze_gold_ochre"])
    # Projecting moulded cornice beneath glazed tile eaves (z = 14.04..14.24m)
    cornice_poly = [
        (-hw - 0.34, -hd - 0.34),
        (hw + 0.34, -hd - 0.34),
        (hw + 0.34, hd - cut + 0.22),
        (hw - cut + 0.22, hd + 0.34),
        (-hw - 0.34, hd + 0.34),
    ]
    add_extruded_poly(col, "Osaka_Roof_Cornice", cornice_poly, 14.04, 0.20, mats["stone_trim"], bevel_w=0.015)
    # Recessed waterproof dark roof terrace deck (z = 14.20..14.42m)
    add_extruded_poly(col, "Osaka_Roof_Terrace", outer_poly, 14.20, 0.22, mats["slate_roof"])

    # Sculpted Frieze Medallions (唐草／波浪紋浮雕 — auto-uses Hunyuan3D .glb if present!)
    med_mesh = try_import_ornament_mesh(ornaments_dir, "osaka_frieze_medallion", mats["frieze_gold_ochre"])
    if med_mesh is None:
        med_mesh = create_frieze_medallion_mesh("Osaka_FriezeMedallion_Mesh", mats["frieze_gold_ochre"])
    north_bay_xs = [-13.75, -10.30, -6.10, -1.90, 2.30, 6.50]
    for i, bx in enumerate(north_bay_xs):
        o = bpy.data.objects.new(f"Osaka_Medallion_N_{i}", med_mesh)
        col.objects.link(o)
        o.location = (bx, 10.82, 13.62)
        o.rotation_euler = (0.0, 0.0, 0.0)
    east_bay_ys = [2.40, -1.50, -5.40, -9.00]
    for i, by in enumerate(east_bay_ys):
        o = bpy.data.objects.new(f"Osaka_Medallion_E_{i}", med_mesh)
        col.objects.link(o)
        o.location = (15.02, by, 13.62)
        o.rotation_euler = (0.0, 0.0, -math.pi * 0.5)

    # 7. Instanced Forensic Multi-Pane Double-Hung Mahogany Sash Windows (2F & 3F)
    win_tri_n = create_osaka_sash_bay_mesh("Osaka_TriSashN_Mesh", 3.10, 2.42, sashes=3, pane_cols=2, pane_rows=5, mats=mats)
    win_twin_w = create_osaka_sash_bay_mesh("Osaka_TwinSashW_Mesh", 1.55, 2.42, sashes=2, pane_cols=2, pane_rows=5, mats=mats)
    win_tri_e = create_osaka_sash_bay_mesh("Osaka_TriSashE_Mesh", 2.55, 2.42, sashes=3, pane_cols=2, pane_rows=5, mats=mats)
    win_corner = create_osaka_sash_bay_mesh("Osaka_CornerSash_Mesh", 1.24, 2.58, sashes=1, pane_cols=2, pane_rows=5, mats=mats, with_stone_surround=True)

    # North facade (+Y, rot_z = 0 because local +Y faces +Y!)
    tri_pts_n, twin_pts_n, tri_pts_e = [], [], []
    for z_fl in (7.12, 11.22):
        twin_pts_n.append(((-13.75, 10.81, z_fl), 0.0))
        for bx in (-10.30, -6.10, -1.90, 2.30, 6.50):
            tri_pts_n.append(((bx, 10.81, z_fl), 0.0))
        # East facade (+X, local +Y rotated -90° points +X!)
        for by in east_bay_ys:
            tri_pts_e.append(((15.01, by, z_fl), -math.pi * 0.5))
        # Rear South (-Y) & West (-X) consistent elevations so 360° aerials look complete
        for bx in (-10.30, -4.50, 1.30, 7.10, 11.80):
            tri_pts_e.append(((bx, -10.81, z_fl), math.pi))
        for by in (-6.50, -1.50, 3.50, 7.80):
            tri_pts_e.append(((-15.01, by, z_fl), math.pi * 0.5))

    place_window_row(col, "Osaka_WinN_Tri", win_tri_n, tri_pts_n)
    place_window_row(col, "Osaka_WinN_Twin", win_twin_w, twin_pts_n)
    place_window_row(col, "Osaka_WinESW_Tri", win_tri_e, tri_pts_e)

    # 8. Continuous Glazed Emerald-Green Barrel-Tile Eave Skirt + White 軒丸瓦 Drip End-Caps (North & East!)
    def build_eave_tile_run(run_name, p_start, p_end, z_eave, slope_depth=0.95, slope_h=0.58):
        v_dir = Vector((p_end[0] - p_start[0], p_end[1] - p_start[1], 0.0))
        length = v_dir.length
        ang = math.atan2(v_dir.y, v_dir.x)
        # Outward normal to the left/right: for North (+X -> -X) or (-X -> +X), pass explicitly via rotation
        mid = Vector(((p_start[0] + p_end[0]) * 0.5, (p_start[1] + p_end[1]) * 0.5, z_eave))
        bm_e = bmesh.new()
        bm_c = bmesh.new()
        # Main sloped glazed tile skirt (local X along edge, local +Y outward, local +Z up)
        p00 = Vector((-length * 0.5, 0.55, 0.0))
        p10 = Vector((length * 0.5, 0.55, 0.0))
        p11 = Vector((length * 0.5, 0.55 - slope_depth, slope_h))
        p01 = Vector((-length * 0.5, 0.55 - slope_depth, slope_h))
        for zoff in (0.0, -0.10):
            pass
        v0 = bm_e.verts.new(p00); v1 = bm_e.verts.new(p10)
        v2 = bm_e.verts.new(p11); v3 = bm_e.verts.new(p01)
        v4 = bm_e.verts.new(p00 + Vector((0, 0, -0.10))); v5 = bm_e.verts.new(p10 + Vector((0, 0, -0.10)))
        v6 = bm_e.verts.new(p11 + Vector((0, 0, -0.10))); v7 = bm_e.verts.new(p01 + Vector((0, 0, -0.10)))
        bm_e.faces.new((v0, v1, v2, v3))
        bm_e.faces.new((v4, v7, v6, v5))
        bm_e.faces.new((v0, v4, v5, v1))
        bm_e.faces.new((v2, v6, v7, v3))
        # Top ridge roll (棟瓦)
        res_r = bmesh.ops.create_cube(bm_e, size=1.0)
        bmesh.ops.scale(bm_e, vec=(length + 0.12, 0.24, 0.24), verts=res_r["verts"])
        bmesh.ops.translate(bm_e, vec=(0.0, 0.55 - slope_depth, slope_h + 0.08), verts=res_r["verts"])

        # Individual 3D barrel-tile ribs + white semicircular drip end-caps every 0.30m
        n_tiles = max(6, int(length / 0.30))
        pitch_ang = math.atan2(slope_h, slope_depth)
        tile_len = math.hypot(slope_depth, slope_h)
        for t_i in range(n_tiles):
            tx = -length * 0.5 + (t_i + 0.5) * (length / n_tiles)
            # Barrel tile rib
            r_rib = bmesh.ops.create_cube(bm_e, size=1.0)
            bmesh.ops.scale(bm_e, vec=(0.10, tile_len, 0.09), verts=r_rib["verts"])
            bmesh.ops.rotate(bm_e, cent=(0, 0, 0), matrix=Matrix.Rotation(-pitch_ang, 3, "X"), verts=r_rib["verts"])
            bmesh.ops.translate(bm_e, vec=(tx, 0.55 - slope_depth * 0.5, slope_h * 0.5 + 0.05), verts=r_rib["verts"])
            # White semicircular drip-tile end-cap (軒丸瓦)
            r_cap = bmesh.ops.create_icosphere(bm_c, subdivisions=1, radius=0.072)
            bmesh.ops.translate(bm_c, vec=(tx, 0.56, 0.03), verts=r_cap["verts"])

        bmesh.ops.recalc_face_normals(bm_e, faces=bm_e.faces)
        m1 = bpy.data.meshes.new(run_name + "_TileMesh")
        bm_e.to_mesh(m1); bm_e.free()
        o1 = bpy.data.objects.new(run_name + "_Tiles", m1)
        col.objects.link(o1)
        o1.location = mid
        o1.rotation_euler = (0.0, 0.0, ang)
        o1.data.materials.append(mats["koa_glazed_tile"])

        m2 = bpy.data.meshes.new(run_name + "_CapMesh")
        bm_c.to_mesh(m2); bm_c.free()
        o2 = bpy.data.objects.new(run_name + "_Caps", m2)
        col.objects.link(o2)
        o2.location = mid
        o2.rotation_euler = (0.0, 0.0, ang)
        o2.data.materials.append(mats["eave_white_cap"])

    # North eave (+Y outward -> run West-to-East so local +Y points +Y! Wait: atan2(0, +dx)=0 -> local +Y is +Y!)
    build_eave_tile_run("Osaka_Eave_North", (-15.0, 10.8), (9.6, 10.8), 14.22)
    # East eave (+X outward -> run North-to-South: dy < 0 -> ang = -pi/2 -> local +Y points +X!)
    build_eave_tile_run("Osaka_Eave_East", (15.0, 5.4), (15.0, -10.8), 14.22)
    # West & South parapet coping caps
    add_box(col, "Osaka_Parapet_W", (-14.85, 0.0, 14.48), (0.35, 21.6, 0.55), mats["beige_tile_13"], 0.015)
    add_box(col, "Osaka_Parapet_S", (0.0, -10.65, 14.48), (30.0, 0.35, 0.55), mats["beige_tile_13"], 0.015)

    # 9. HERO 45° NE CHAMFERED CORNER FACADE (cx=+12.3, cy=+8.1, width=7.64m, rot_z=-45° => local +Y faces NE!)
    ch_base = (12.3, 8.1, 0.0)
    ch_rot = -math.pi * 0.25

    # 9A. Signature Cantilevered Cast-Stone Box Balcony + 3 Stepped Art Deco Corbel Brackets (photo 01 & 08)
    add_local_box(ch_base, ch_rot, "Osaka_Corner_BalconyBody", 0.0, 0.48, 4.78, 5.25, 0.96, 0.94, mats["granite_base"], 0.025)
    add_local_box(ch_base, ch_rot, "Osaka_Corner_BalconyCap", 0.0, 0.50, 5.30, 5.42, 1.04, 0.14, mats["stone_trim"], 0.015)
    add_local_box(ch_base, ch_rot, "Osaka_Corner_BalconyTrim", 0.0, 0.46, 4.24, 5.05, 0.88, 0.14, mats["stone_trim"], 0.015)
    # 3 stepped corbel brackets underneath balcony
    for idx, bx in enumerate((-1.65, 0.0, 1.65)):
        add_local_box(ch_base, ch_rot, f"Osaka_CorbelTop_{idx}", bx, 0.40, 4.02, 0.42, 0.78, 0.26, mats["stone_trim"], 0.012)
        add_local_box(ch_base, ch_rot, f"Osaka_CorbelBot_{idx}", bx, 0.26, 3.74, 0.34, 0.50, 0.30, mats["stone_trim"], 0.012)

    # 9B. Tall Unified 2F–3F Cream Cast-Stone Vertical Architectural Surround & Recessed Spandrel Panels
    add_local_box(ch_base, ch_rot, "Osaka_Corner_FrameBack", 0.0, 0.06, 9.20, 4.46, 0.18, 8.10, mats["stone_trim"], 0.015)
    add_local_box(ch_base, ch_rot, "Osaka_Corner_PierL", -2.02, 0.14, 9.20, 0.46, 0.24, 8.12, mats["granite_base"], 0.015)
    add_local_box(ch_base, ch_rot, "Osaka_Corner_PierR", 2.02, 0.14, 9.20, 0.46, 0.24, 8.12, mats["granite_base"], 0.015)
    add_local_box(ch_base, ch_rot, "Osaka_Corner_PierMid", 0.0, 0.16, 9.20, 0.64, 0.28, 8.12, mats["granite_base"], 0.015)
    add_local_box(ch_base, ch_rot, "Osaka_Corner_FrameHead", 0.0, 0.16, 13.06, 4.62, 0.30, 0.42, mats["granite_base"], 0.015)
    # 2 recessed carved spandrel panels between 2F & 3F windows
    for idx, sx in enumerate((-1.08, 1.08)):
        add_local_box(ch_base, ch_rot, f"Osaka_Corner_Spandrel_{idx}", sx, 0.13, 9.18, 1.32, 0.14, 1.25, mats["granite_base"], 0.015)
        add_local_box(ch_base, ch_rot, f"Osaka_Corner_SpandrelInset_{idx}", sx, 0.19, 9.18, 0.98, 0.06, 0.92, mats["stone_trim"], 0.01)

    # 4 tall recessed mahogany double-hung windows on the chamfered corner
    corner_wins = []
    c_ch, s_ch = math.cos(ch_rot), math.sin(ch_rot)
    for z_fl in (7.12, 11.22):
        for lx in (-1.08, 1.08):
            ly = 0.18
            wx = ch_base[0] + lx * c_ch - ly * s_ch
            wy = ch_base[1] + lx * s_ch + ly * c_ch
            corner_wins.append(((wx, wy, z_fl), ch_rot))
    place_window_row(col, "Osaka_Corner_Win", win_corner, corner_wins)

    # 9C. Crowning Pitched Koa-shiki Corner Gable (興亞式切妻破風, z = 14.08..16.75m)
    gable_w, gable_h, gable_d = 7.75, 2.38, 2.60
    bm_gw = bmesh.new()
    # Triangular gable tympanum wall (ochre tiles)
    gw_hw = gable_w * 0.5
    p0 = bm_gw.verts.new((-gw_hw, 0.0, 14.08))
    p1 = bm_gw.verts.new((gw_hw, 0.0, 14.08))
    p2 = bm_gw.verts.new((0.0, 0.0, 14.08 + gable_h))
    p3 = bm_gw.verts.new((-gw_hw, -gable_d, 14.08))
    p4 = bm_gw.verts.new((gw_hw, -gable_d, 14.08))
    p5 = bm_gw.verts.new((0.0, -gable_d, 14.08 + gable_h))
    bm_gw.faces.new((p0, p1, p2))
    bm_gw.faces.new((p3, p5, p4))
    bm_gw.faces.new((p0, p2, p5, p3))
    bm_gw.faces.new((p1, p4, p5, p2))
    bm_gw.faces.new((p0, p3, p4, p1))
    bmesh.ops.recalc_face_normals(bm_gw, faces=bm_gw.faces)
    mgw = bpy.data.meshes.new("Osaka_GableWall_Mesh")
    bm_gw.to_mesh(mgw); bm_gw.free()
    ogw = bpy.data.objects.new("Osaka_Corner_GableWall", mgw)
    col.objects.link(ogw)
    ogw.location = ch_base
    ogw.rotation_euler = (0.0, 0.0, ch_rot)
    ogw.data.materials.append(mats["beige_tile_13"])

    # Projecting Pitched Glazed Emerald-Green Gable Roof Slopes + 3D Barrel Tiles + Bargeboards + Oni-gawara
    bm_gr = bmesh.new()
    bm_gc = bmesh.new()
    roof_span = gw_hw + 0.65
    roof_rise = gable_h * (roof_span / gw_hw)
    slope_len = math.hypot(roof_span, roof_rise)
    slope_ang = math.atan2(roof_rise, roof_span)
    roof_y_f, roof_y_b = 0.72, -gable_d - 0.35
    roof_depth = roof_y_f - roof_y_b
    roof_yc = (roof_y_f + roof_y_b) * 0.5

    for side_sign in (-1.0, 1.0):
        # Main sloped glazed roof slab
        res = bmesh.ops.create_cube(bm_gr, size=1.0)
        v = res["verts"]
        bmesh.ops.scale(bm_gr, vec=(slope_len, roof_depth, 0.16), verts=v)
        bmesh.ops.rotate(bm_gr, cent=(0, 0, 0), matrix=Matrix.Rotation(-side_sign * slope_ang, 3, "Y"), verts=v)
        bmesh.ops.translate(
            bm_gr,
            vec=(side_sign * roof_span * 0.5, roof_yc, 14.08 + gable_h - roof_rise * 0.5 + 0.14),
            verts=v,
        )
        # Sculpted glazed tile ribs running down each gable slope
        for ty_i in range(10):
            ty = roof_y_b + 0.22 + (ty_i / 9.0) * (roof_depth - 0.44)
            r_rib = bmesh.ops.create_cube(bm_gr, size=1.0)
            bmesh.ops.scale(bm_gr, vec=(slope_len, 0.10, 0.09), verts=r_rib["verts"])
            bmesh.ops.rotate(bm_gr, cent=(0, 0, 0), matrix=Matrix.Rotation(-side_sign * slope_ang, 3, "Y"), verts=r_rib["verts"])
            bmesh.ops.translate(
                bm_gr,
                vec=(side_sign * roof_span * 0.5, ty, 14.08 + gable_h - roof_rise * 0.5 + 0.24),
                verts=r_rib["verts"],
            )
        # Bargeboard white decorative trim along front edge of gable
        r_bb = bmesh.ops.create_cube(bm_gc, size=1.0)
        bmesh.ops.scale(bm_gc, vec=(slope_len + 0.06, 0.10, 0.14), verts=r_bb["verts"])
        bmesh.ops.rotate(bm_gc, cent=(0, 0, 0), matrix=Matrix.Rotation(-side_sign * slope_ang, 3, "Y"), verts=r_bb["verts"])
        bmesh.ops.translate(
            bm_gc,
            vec=(side_sign * roof_span * 0.5, roof_y_f + 0.02, 14.08 + gable_h - roof_rise * 0.5 + 0.04),
            verts=r_bb["verts"],
        )
        # Lower eave corner upturned oni-gawara finial
        r_oni = bmesh.ops.create_cube(bm_gr, size=1.0)
        bmesh.ops.scale(bm_gr, vec=(0.24, 0.28, 0.34), verts=r_oni["verts"])
        bmesh.ops.translate(bm_gr, vec=(side_sign * roof_span, roof_y_f - 0.12, 14.08 + gable_h - roof_rise + 0.32), verts=r_oni["verts"])

    # Heavy gable apex ridge beam (大棟) & apex oni-gawara ornament
    r_apex = bmesh.ops.create_cube(bm_gr, size=1.0)
    bmesh.ops.scale(bm_gr, vec=(0.30, roof_depth + 0.25, 0.28), verts=r_apex["verts"])
    bmesh.ops.translate(bm_gr, vec=(0.0, roof_yc + 0.05, 14.08 + gable_h + 0.26), verts=r_apex["verts"])
    r_aoni = bmesh.ops.create_cube(bm_gr, size=1.0)
    bmesh.ops.scale(bm_gr, vec=(0.34, 0.26, 0.44), verts=r_aoni["verts"])
    bmesh.ops.translate(bm_gr, vec=(0.0, roof_y_f - 0.06, 14.08 + gable_h + 0.44), verts=r_aoni["verts"])

    mgr = bpy.data.meshes.new("Osaka_GableRoof_Mesh")
    bm_gr.to_mesh(mgr); bm_gr.free()
    ogr = bpy.data.objects.new("Osaka_Corner_GableRoof", mgr)
    col.objects.link(ogr); ogr.location = ch_base; ogr.rotation_euler = (0.0, 0.0, ch_rot)
    ogr.data.materials.append(mats["koa_glazed_tile"])

    mgc = bpy.data.meshes.new("Osaka_GableTrim_Mesh")
    bm_gc.to_mesh(mgc); bm_gc.free()
    ogc = bpy.data.objects.new("Osaka_Corner_GableTrim", mgc)
    col.objects.link(ogc); ogc.location = ch_base; ogc.rotation_euler = (0.0, 0.0, ch_rot)
    ogc.data.materials.append(mats["eave_white_cap"])

    # 3 Sculpted White Hanging Gable Pendants (懸魚 / gegyo — 1 apex + 2 flanking under gable soffit!)
    gegyo_mesh = try_import_ornament_mesh(ornaments_dir, "osaka_gable_gegyo", mats["eave_white_cap"])
    if gegyo_mesh is None:
        gegyo_mesh = create_gegyo_pendant_mesh("Osaka_Gegyo_Mesh", mats["eave_white_cap"])
    for idx, (gx, gy, gz, gscale) in enumerate([
        (0.0, 0.36, 14.08 + gable_h - 0.36, 1.15),
        (-2.25, 0.36, 14.08 + 0.72, 0.92),
        (2.25, 0.36, 14.08 + 0.72, 0.92),
    ]):
        o = bpy.data.objects.new(f"Osaka_Corner_Gegyo_{idx}", gegyo_mesh)
        col.objects.link(o)
        wx = ch_base[0] + gx * c_ch - gy * s_ch
        wy = ch_base[1] + gx * s_ch + gy * c_ch
        o.location = (wx, wy, gz)
        o.rotation_euler = (0.0, 0.0, ch_rot)
        o.scale = (gscale, gscale, gscale)

    # 10. ROOFTOP SQUARE KOA-SHIKI PAGODA TOWER (塔樓・寶形造, centered at x=+8.4, y=+4.8)
    tx, ty = 8.4, 4.8
    # 10A. Lower Pedestal Drum (8.2m x 8.2m, z = 14.30..17.05m) + Recessed Fluted Frieze Frames (photo 08!)
    add_box(col, "Osaka_Tower_Drum", (tx, ty, 15.68), (8.2, 8.2, 2.75), mats["beige_tile_13"], 0.025)
    add_box(col, "Osaka_Tower_DrumCornice", (tx, ty, 17.08), (8.70, 8.70, 0.24), mats["stone_trim"], 0.02)
    # Recessed stone frieze panels with vertical fluted ribs on all 4 drum faces
    for side_ang in (0.0, math.pi * 0.5, math.pi, -math.pi * 0.5):
        c_s, s_s = math.cos(side_ang), math.sin(side_ang)
        add_local_box((tx, ty, 16.45), side_ang, f"Osaka_DrumFrieze_{side_ang:.2f}", 0.0, 4.13, 0.0, 5.40, 0.12, 0.72, mats["stone_trim"], 0.01)
        for fi in range(-6, 7):
            add_local_box((tx, ty, 16.45), side_ang, f"Osaka_DrumFlute_{side_ang:.2f}_{fi}", fi * 0.38, 4.19, 0.0, 0.08, 0.08, 0.54, mats["frieze_gold_ochre"], 0.0)

    # 10B. Upper Belvedere Chamber (6.6m x 6.6m, z = 17.18..19.52m) + 12 Deeply Recessed Square Lattice Windows!
    add_box(col, "Osaka_Tower_Belvedere", (tx, ty, 18.35), (6.6, 6.6, 2.34), mats["frieze_gold_ochre"], 0.02)
    add_box(col, "Osaka_Tower_BelvSill", (tx, ty, 17.72), (6.82, 6.82, 0.14), mats["stone_trim"], 0.01)
    for s_idx, side_ang in enumerate((0.0, math.pi * 0.5, math.pi, -math.pi * 0.5)):
        for w_idx, lx in enumerate((-1.65, 0.0, 1.65)):
            add_local_box((tx, ty, 18.42), side_ang, f"Osaka_BelvWinFrame_{s_idx}_{w_idx}", lx, 3.32, 0.0, 0.92, 0.18, 0.96, mats["dark_wood"], 0.008)
            add_local_box((tx, ty, 18.42), side_ang, f"Osaka_BelvWinBack_{s_idx}_{w_idx}", lx, 3.26, 0.0, 0.76, 0.06, 0.80, mats["dark_interior"], 0.0)
            add_local_box((tx, ty, 18.42), side_ang, f"Osaka_BelvWinGlass_{s_idx}_{w_idx}", lx, 3.30, 0.0, 0.74, 0.04, 0.78, mats["glass"], 0.0)
            add_local_box((tx, ty, 18.42), side_ang, f"Osaka_BelvWinBarV_{s_idx}_{w_idx}", lx, 3.34, 0.0, 0.04, 0.06, 0.78, mats["dark_wood"], 0.0)
            add_local_box((tx, ty, 18.42), side_ang, f"Osaka_BelvWinBarH_{s_idx}_{w_idx}", lx, 3.34, 0.0, 0.78, 0.06, 0.04, mats["dark_wood"], 0.0)

    # 10C. 64 Exposed Sweeping Eave Rafters (垂木 / taruki) + Deep Timber Soffit Ring (EXACT match to photo 01 & 02!)
    add_box(col, "Osaka_Tower_EaveBeam", (tx, ty, 19.38), (7.10, 7.10, 0.24), mats["stone_trim"], 0.015)
    bm_raf = bmesh.new()
    rafter_z = 19.44
    n_raf = 16
    for s_idx, side_ang in enumerate((0.0, math.pi * 0.5, math.pi, -math.pi * 0.5)):
        rot_m = Matrix.Rotation(side_ang, 4, "Z")
        for r_i in range(n_raf):
            rx = -3.65 + (r_i / (n_raf - 1)) * 7.30
            res = bmesh.ops.create_cube(bm_raf, size=1.0)
            v = res["verts"]
            bmesh.ops.scale(bm_raf, vec=(0.11, 1.95, 0.18), verts=v)
            # Slight upward slope toward eaves
            bmesh.ops.rotate(bm_raf, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(8.5), 3, "X"), verts=v)
            bmesh.ops.translate(bm_raf, vec=(rx, 4.18, rafter_z + 0.10), verts=v)
            bmesh.ops.transform(bm_raf, matrix=Matrix.Translation((tx, ty, 0.0)) @ rot_m, verts=v)
        # Diagonal corner hip rafter (隅木)
        res_c = bmesh.ops.create_cube(bm_raf, size=1.0)
        vc = res_c["verts"]
        bmesh.ops.scale(bm_raf, vec=(0.18, 2.55, 0.22), verts=vc)
        bmesh.ops.rotate(bm_raf, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(9.5), 3, "X"), verts=vc)
        bmesh.ops.rotate(bm_raf, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(45.0), 3, "Z"), verts=vc)
        bmesh.ops.translate(bm_raf, vec=(4.05, 4.05, rafter_z + 0.14), verts=vc)
        bmesh.ops.transform(bm_raf, matrix=Matrix.Translation((tx, ty, 0.0)) @ rot_m, verts=vc)

    m_raf = bpy.data.meshes.new("Osaka_Tower_RaftersMesh")
    bm_raf.to_mesh(m_raf); bm_raf.free()
    o_raf = bpy.data.objects.new("Osaka_Tower_Rafters", m_raf)
    col.objects.link(o_raf)
    o_raf.data.materials.append(mats["stone_trim"])

    # 10D. Concave-Flared Pyramidal Glazed Emerald Tile Roof (寶形造, z = 19.62..22.90m)
    add_concave_pagoda_roof(
        col, "Osaka_Tower_PagodaRoof",
        center_xy=(tx, ty),
        z_base=19.62,
        base_w=10.35,
        base_d=10.35,
        height=3.20,
        flare=0.36,
        rings=10,
        mat_tile=mats["koa_glazed_tile"],
        mat_cap=mats["eave_white_cap"],
    )

    # 10E. Multi-Tier Bronze Lotus Pedestal (露盤・伏鉢) & Ringed Finial Spire (相輪・寶珠, z = 22.80..24.95m)
    add_box(col, "Osaka_Finial_Roban", (tx, ty, 22.86), (0.95, 0.95, 0.26), mats["bronze_finial"], 0.03)
    add_cylinder(col, "Osaka_Finial_Fukubachi", (tx, ty, 23.16), 0.46, 0.22, 0.36, segs=16, mat=mats["bronze_finial"])
    add_cylinder(col, "Osaka_Finial_Spire", (tx, ty, 24.10), 0.085, 0.025, 1.68, segs=12, mat=mats["bronze_finial"])
    for ring_z, ring_r in ((23.48, 0.16), (23.72, 0.13), (23.96, 0.11)):
        add_cylinder(col, f"Osaka_Finial_Ring_{ring_z:.2f}", (tx, ty, ring_z), ring_r, ring_r, 0.05, segs=14, mat=mats["bronze_finial"])
    add_dome(col, "Osaka_Finial_Jewel", (tx, ty, 24.84), 0.11, 0.18, segs=12, rings=8, mat=mats["bronze_finial"])

    return col


# ---------------------------------------------------------------------------
# Tier S Landmark 2: 臺北州廳 (監察院)
# ---------------------------------------------------------------------------

def build_prefectural_hall(mats):
    col = ensure_collection("TierS_Prefectural_Hall")
    win_mesh = create_window_module_mesh("PrefHall_Win_Mesh", 1.55, 2.55, 0.36, mats)
    dormer_mesh = create_window_module_mesh("PrefHall_Dormer_Mesh", 1.25, 1.55, 0.45, mats)

    # L-shaped Tatsuno red-brick wings (South-East & South-West meeting at central rotunda)
    for tag, pos, size, rot in [
        ("Wing_E", (14.5, 4.0, 6.2), (34.0, 12.5, 12.4), 0.0),
        ("Wing_N", (-4.0, 16.5, 6.2), (12.5, 34.0, 12.4), 0.0),
    ]:
        add_box(col, f"Pref_{tag}_Base", (pos[0], pos[1], 1.4), (size[0] + 0.6, size[1] + 0.6, 2.8), mats["granite_base"], bevel_w=0.06, rot_z=rot)
        add_box(col, f"Pref_{tag}_Body", pos, size, mats["red_brick"], bevel_w=0.08, rot_z=rot)
        # Tatsuno horizontal white stone bands
        for bz in (4.6, 7.6, 10.6, 12.2):
            add_box(col, f"Pref_{tag}_Band_{bz}", (pos[0], pos[1], bz), (size[0] + 0.75, size[1] + 0.75, 0.38 if bz < 12 else 0.75), mats["stone_trim"], bevel_w=0.03, rot_z=rot)
        # Black slate Mansard roof
        add_hip_roof(col, f"Pref_{tag}_Roof", (pos[0], pos[1], 12.55), size[0] + 1.0, size[1] + 1.0, 3.8, inset_x=0.14, inset_y=0.35 if size[0] > size[1] else 0.14, mat=mats["slate_roof"], rot_z=rot)

    # Grand 45-degree corner entrance rotunda + broken-pediment 6-column portico
    rx, ry = -4.2, 2.8
    add_box(col, "Pref_Rotunda_Base", (rx, ry, 2.2), (17.5, 16.5, 4.4), mats["granite_base"], bevel_w=0.08, rot_z=math.radians(-45))
    add_box(col, "Pref_Rotunda_Body", (rx, ry, 8.2), (16.4, 15.6, 11.4), mats["stone_trim"], bevel_w=0.08, rot_z=math.radians(-45))
    add_box(col, "Pref_Rotunda_Cornice", (rx, ry, 14.1), (17.8, 17.0, 0.9), mats["stone_trim"], bevel_w=0.05, rot_z=math.radians(-45))
    # Recessed grand portal
    add_box(col, "Pref_Portal_Dark", (rx - 5.6, ry - 5.6, 2.8), (4.6, 1.4, 5.2), mats["dark_interior"], bevel_w=0.02, rot_z=math.radians(-45))

    # 6 classical fluted columns across entrance facade
    for i in range(6):
        t = (i - 2.5) * 2.15
        ang = math.radians(-45)
        px = rx - 6.6 + t * math.cos(ang)
        py = ry - 6.6 + t * math.sin(ang)
        add_classical_column(col, f"Pref_Col_{i}", px, py, 0.2, 8.6, 0.44, mats["stone_trim"], mats["stone_trim"])

    # Central Baroque drum + oxidized copper-patina flattened dome + lantern spire
    add_cylinder(col, "Pref_Dome_Drum", (rx, ry, 16.9), 6.2, 6.0, 4.8, segs=32, mat=mats["stone_trim"])
    add_cylinder(col, "Pref_Dome_DrumRing", (rx, ry, 19.45), 6.55, 6.45, 0.65, segs=32, mat=mats["stone_trim"])
    add_dome(col, "Pref_Main_Dome", (rx, ry, 19.6), 6.0, 5.2, segs=32, rings=16, mat=mats["copper_patina"])
    add_cylinder(col, "Pref_Dome_Lantern", (rx, ry, 25.1), 1.35, 1.25, 1.9, segs=16, mat=mats["stone_trim"])
    add_dome(col, "Pref_Dome_Cap", (rx, ry, 26.0), 1.42, 1.4, segs=16, rings=8, mat=mats["copper_patina"])
    add_cylinder(col, "Pref_Dome_Spire", (rx, ry, 28.1), 0.14, 0.03, 1.8, segs=10, mat=mats["copper_patina"])

    # Flanking corner turret domes (雙側小圓頂衛塔)
    for tag, (tx, ty) in [
        ("Turret_E", (31.5, 4.0)),
        ("Turret_N", (-4.0, 33.5)),
    ]:
        add_box(col, f"Pref_{tag}_Base", (tx, ty, 7.2), (6.4, 6.4, 14.4), mats["red_brick"], bevel_w=0.06)
        add_box(col, f"Pref_{tag}_Cornice", (tx, ty, 14.7), (7.1, 7.1, 0.75), mats["stone_trim"], bevel_w=0.04)
        add_cylinder(col, f"Pref_{tag}_Drum", (tx, ty, 16.0), 2.5, 2.4, 2.0, segs=20, mat=mats["stone_trim"])
        add_dome(col, f"Pref_{tag}_Dome", (tx, ty, 16.95), 2.55, 2.9, segs=20, rings=10, mat=mats["copper_patina"])
        add_cylinder(col, f"Pref_{tag}_Spire", (tx, ty, 20.4), 0.10, 0.02, 1.3, segs=8, mat=mats["copper_patina"])

    # Instanced windows & Mansard dormers
    wins = []
    dormers = []
    for z in (5.0, 9.2):
        for x in (4.0, 8.2, 12.4, 16.6, 20.8, 25.0):
            wins.append(((x, -2.35, z), 0.0))
            wins.append(((x, 10.35, z), math.pi))
        for y in (10.0, 14.2, 18.4, 22.6, 26.8):
            wins.append(((-10.35, y, z), -math.pi * 0.5))
            wins.append(((2.35, y, z), math.pi * 0.5))
    for x in (6.1, 12.4, 18.7, 25.0):
        dormers.append(((x, -1.5, 13.7), 0.0))
    for y in (12.1, 18.4, 24.7):
        dormers.append(((-9.5, y, 13.7), -math.pi * 0.5))

    place_window_row(col, "Pref_Win", win_mesh, wins)
    place_window_row(col, "Pref_Dormer", dormer_mesh, dormers)
    return col


# ---------------------------------------------------------------------------
# Tier S Landmark 3: 臺灣總督府 (總統府) — 日字形 5F + 60m 中央高塔
# ---------------------------------------------------------------------------

def build_governor_general(mats):
    col = ensure_collection("TierS_Governor_General")
    win_mesh = create_window_module_mesh("Gov_Win_Mesh", 1.85, 2.85, 0.40, mats)

    # Authentic 日-shaped footprint: ~130m wide (Y) x 85m deep (X), 5F ~20m eaves
    eave_h = 20.0
    parts = [
        ("Front_East", (35.5, 0.0, eave_h * 0.5), (14.0, 128.0, eave_h)),
        ("Back_West", (-35.5, 0.0, eave_h * 0.5), (14.0, 128.0, eave_h)),
        ("Side_North", (0.0, 57.0, eave_h * 0.5), (84.0, 14.0, eave_h)),
        ("Side_South", (0.0, -57.0, eave_h * 0.5), (84.0, 14.0, eave_h)),
        ("Center_Cross", (0.0, 0.0, eave_h * 0.5), (60.0, 13.0, eave_h)),
    ]
    for pname, pos, size in parts:
        add_box(col, f"Gov_{pname}_Base", (pos[0], pos[1], 2.0), (size[0] + 0.6, size[1] + 0.6, 4.0), mats["granite_base"], bevel_w=0.06)
        add_box(col, f"Gov_{pname}_Body", pos, size, mats["red_brick"], bevel_w=0.08)
        for bz in (4.2, 8.2, 12.2, 16.2, 19.6):
            add_box(col, f"Gov_{pname}_Band_{bz}", (pos[0], pos[1], bz), (size[0] + 0.8, size[1] + 0.8, 0.45 if bz < 19 else 0.9), mats["stone_trim"], bevel_w=0.03)
        add_hip_roof(col, f"Gov_{pname}_Roof", (pos[0], pos[1], eave_h + 0.1), size[0] + 1.0, size[1] + 1.0, 3.8, inset_x=0.35 if size[0] < size[1] else 0.10, inset_y=0.10 if size[0] < size[1] else 0.35, mat=mats["slate_roof"])

    # 4 corner pavilions with oxidized copper hipped roofs
    for tag, (cx, cy) in [
        ("NE", (36.5, 58.0)), ("SE", (36.5, -58.0)),
        ("NW", (-36.5, 58.0)), ("SW", (-36.5, -58.0)),
    ]:
        add_box(col, f"Gov_Pav_{tag}", (cx, cy, 12.2), (17.5, 17.5, 24.4), mats["red_brick"], bevel_w=0.08)
        add_box(col, f"Gov_Pav_{tag}_Trim", (cx, cy, 24.5), (18.4, 18.4, 1.0), mats["stone_trim"], bevel_w=0.04)
        add_hip_roof(col, f"Gov_Pav_{tag}_Roof", (cx, cy, 25.0), 19.2, 19.2, 5.2, inset_x=0.55, inset_y=0.55, mat=mats["copper_patina"])

    # Grand East carriage porch (車寄)
    add_box(col, "Gov_Porch_Base", (45.2, 0.0, 3.6), (8.2, 22.0, 7.2), mats["stone_trim"], bevel_w=0.06)
    add_box(col, "Gov_Porch_Dark", (47.0, 0.0, 2.5), (4.8, 17.0, 4.8), mats["dark_interior"], bevel_w=0.02)
    add_box(col, "Gov_Porch_Upper", (43.5, 0.0, 14.5), (5.8, 22.0, 14.5), mats["stone_trim"], bevel_w=0.06)
    for i in range(6):
        py = (i - 2.5) * 3.4
        add_classical_column(col, f"Gov_PorchCol_{i}", 48.2, py, 0.0, 7.2, 0.48, mats["stone_trim"], mats["stone_trim"])

    # Stepped 60m Central Tower (中央高塔)
    add_box(col, "Gov_Tower_Stage1", (32.0, 0.0, 26.0), (16.5, 16.5, 14.0), mats["red_brick"], bevel_w=0.08)
    add_box(col, "Gov_Tower_Band1", (32.0, 0.0, 33.2), (17.5, 17.5, 1.0), mats["stone_trim"], bevel_w=0.04)
    add_box(col, "Gov_Tower_Stage2", (32.0, 0.0, 40.2), (12.2, 12.2, 13.0), mats["red_brick"], bevel_w=0.08)
    add_box(col, "Gov_Tower_Band2", (32.0, 0.0, 47.0), (13.3, 13.3, 1.1), mats["stone_trim"], bevel_w=0.04)
    add_box(col, "Gov_Tower_Loggia", (32.0, 0.0, 50.6), (9.4, 9.4, 6.2), mats["stone_trim"], bevel_w=0.06)
    add_hip_roof(col, "Gov_Tower_Spire", (32.0, 0.0, 53.7), 10.6, 10.6, 6.2, inset_x=0.92, inset_y=0.92, mat=mats["copper_patina"])
    add_cylinder(col, "Gov_Tower_Pin", (32.0, 0.0, 60.8), 0.16, 0.03, 2.4, segs=10, mat=mats["copper_patina"])

    # Instanced arched window bays across primary facades
    wins = []
    for z in (6.4, 10.4, 14.4, 17.8):
        for y in range(-44, 48, 6):
            if abs(y) < 12:
                continue
            wins.append(((42.65, y, z), math.pi * 0.5))
            wins.append(((-42.65, y, z), -math.pi * 0.5))
        for x in range(-24, 28, 8):
            wins.append(((x, 64.15, z), math.pi))
            wins.append(((x, -64.15, z), 0.0))
    place_window_row(col, "Gov_Win", win_mesh, wins)
    return col


# ---------------------------------------------------------------------------
# Camera Framing, Rendering, PBR Baking & GLB Export
# ---------------------------------------------------------------------------

def get_collection_bounds(col):
    min_v = Vector((1e9, 1e9, 1e9))
    max_v = Vector((-1e9, -1e9, -1e9))
    for obj in col.objects:
        if obj.type != "MESH":
            continue
        for corner in obj.bound_box:
            wc = obj.matrix_world @ Vector(corner)
            min_v.x = min(min_v.x, wc.x)
            min_v.y = min(min_v.y, wc.y)
            min_v.z = min(min_v.z, wc.z)
            max_v.x = max(max_v.x, wc.x)
            max_v.y = max(max_v.y, wc.y)
            max_v.z = max(max_v.z, wc.z)
    center = (min_v + max_v) * 0.5
    extent = max_v - min_v
    return center, extent


def aim_camera_at(cam_obj, target: Vector):
    direction = target - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def render_landmark_views(col, out_dir: str, width: int, height: int, landmark_key: str):
    scene = bpy.context.scene
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.image_settings.file_format = "PNG"

    os.makedirs(out_dir, exist_ok=True)
    center, extent = get_collection_bounds(col)
    radius = max(extent.x, extent.y, extent.z) * 0.85

    cam_data = bpy.data.cameras.new("VerifyCam")
    cam_data.lens = 35.0
    cam_data.clip_end = 1500.0
    cam_obj = bpy.data.objects.new("VerifyCam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    # Landmark-specific hero angles tailored to architectural showcase sides (full silhouette uncropped)
    if landmark_key == "governor_general":
        shots = [
            ("01_hero_3q.png", Vector((center.x + radius * 1.48, center.y - radius * 1.10, max(28.0, extent.z * 0.62))), center + Vector((8, 0, 8))),
            ("02_front_elev.png", Vector((center.x + radius * 1.85, center.y, max(24.0, extent.z * 0.50))), center + Vector((10, 0, 8))),
            ("03_aerial_iso.png", Vector((center.x + radius * 1.35, center.y - radius * 1.25, radius * 1.12)), center + Vector((0, 0, 4))),
        ]
    elif landmark_key == "prefectural_hall":
        shots = [
            ("01_hero_3q.png", Vector((center.x - radius * 2.05, center.y - radius * 2.05, max(20.0, extent.z * 0.72))), center + Vector((-1, 2, 5))),
            ("02_front_elev.png", Vector((center.x + radius * 0.20, center.y - radius * 2.40, max(16.0, extent.z * 0.62))), center + Vector((0, 0, 5))),
            ("03_aerial_iso.png", Vector((center.x - radius * 1.75, center.y - radius * 1.75, radius * 1.50)), center + Vector((0, 0, 4))),
        ]
    else:
        # Osaka Shosen: NE chamfered hero corner (+X, +Y) matching real photo 01 & North elevation matching photo 02
        shots = [
            ("01_hero_3q.png", Vector((28.0, 29.0, 9.2)), Vector((2.8, 1.5, 9.6))),
            ("02_front_elev.png", Vector((-1.5, 43.0, 8.8)), Vector((-1.5, 8.0, 10.2))),
            ("03_aerial_iso.png", Vector((30.0, 28.0, 29.0)), Vector((2.5, 1.0, 8.8))),
            ("04_closeup_corner.png", Vector((24.5, 20.5, 12.0)), Vector((10.5, 6.8, 12.6))),
        ]

    rendered = []
    for fname, loc, tgt in shots:
        cam_obj.location = loc
        aim_camera_at(cam_obj, tgt)
        out_path = os.path.join(out_dir, fname)
        scene.render.filepath = out_path
        bpy.ops.render.render(write_still=True)
        rendered.append(out_path)
    return rendered


def export_raw_glb(col, out_path: str):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in col.objects:
        if obj.type == "MESH":
            obj.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        use_selection=True,
        export_format="GLB",
        export_apply=True,
        export_normals=True,
        export_texcoords=True,
        export_materials="EXPORT",
    )
    return out_path


def bake_joined_atlas(col, landmark_key: str, out_dir: str, resolution: int, glass_mat=None):
    """
    Duplicate + join building into a UV-unwrapped mesh and bake ALBEDO/ROUGHNESS/NORMAL/AO.
    Preserves crisp reflective window glass on a dedicated material slot and bakes subtle Cycles
    AO contact shadows into the exported web Albedo for realistic WebGL depth.
    """
    pbr_dir = os.path.join(out_dir, "baked_pbr")
    os.makedirs(pbr_dir, exist_ok=True)

    bpy.ops.object.select_all(action="DESELECT")
    dup_objs = []
    for obj in col.objects:
        if obj.type != "MESH":
            continue
        dup = obj.copy()
        dup.data = obj.data.copy()
        bpy.context.scene.collection.objects.link(dup)
        dup_objs.append(dup)

    if not dup_objs:
        return {}, ""

    bpy.ops.object.select_all(action="DESELECT")
    for d in dup_objs:
        d.select_set(True)
    bpy.context.view_layer.objects.active = dup_objs[0]
    bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    joined.name = f"{landmark_key}_BakedAtlas"

    # Record which polygons belong to reflective glass BEFORE replacing materials
    glass_slot_indices = {
        idx for idx, m in enumerate(joined.data.materials)
        if m and ("Glass" in m.name or "glass" in m.name)
    }
    glass_poly_flags = [p.material_index in glass_slot_indices for p in joined.data.polygons]

    # Smart UV Project on a dedicated bake UV layer
    me = joined.data
    uv = me.uv_layers.new(name="UVMap_Bake") if "UVMap_Bake" not in me.uv_layers else me.uv_layers["UVMap_Bake"]
    me.uv_layers.active = uv
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.004)
    bpy.ops.object.mode_set(mode="OBJECT")

    scene = bpy.context.scene
    scene.render.bake.margin = 4
    scene.render.bake.use_clear = True

    def run_bake(channel):
        img = bpy.data.images.new(f"Bake_{landmark_key}_{channel}", width=resolution, height=resolution, alpha=False)
        img.colorspace_settings.name = "sRGB" if channel == "ALBEDO" else "Non-Color"
        temp_nodes = []
        for mat in joined.data.materials:
            if not mat:
                continue
            mat.use_nodes = True
            nt = mat.node_tree
            tn = nt.nodes.new("ShaderNodeTexImage")
            tn.image = img
            for n in nt.nodes:
                n.select = False
            tn.select = True
            nt.nodes.active = tn
            temp_nodes.append((nt, tn))

        bpy.ops.object.select_all(action="DESELECT")
        joined.select_set(True)
        bpy.context.view_layer.objects.active = joined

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
            scene.render.bake.normal_g = "POS_Y"
            scene.render.bake.normal_b = "POS_Z"
            bpy.ops.object.bake(type="NORMAL")
        elif channel == "AO":
            bpy.ops.object.bake(type="AO")

        out_path = os.path.join(pbr_dir, f"{landmark_key}_{channel.lower()}.png")
        img.filepath_raw = out_path
        img.file_format = "PNG"
        img.save()

        for nt, tn in temp_nodes:
            nt.nodes.remove(tn)
        bpy.data.images.remove(img)
        return out_path

    baked_files = {
        "albedo": run_bake("ALBEDO"),
        "roughness": run_bake("ROUGHNESS"),
        "normal": run_bake("NORMAL"),
        "ao": run_bake("AO"),
    }

    web_albedo_path = baked_files["albedo"]
    # Pack ORM + bake subtle Cycles AO contact shadows (45%) into web Albedo for rich Three.js depth
    try:
        import numpy as np
        from PIL import Image

        alb_arr = np.array(Image.open(baked_files["albedo"]).convert("RGB"), dtype=np.float32)
        ao_arr = np.array(Image.open(baked_files["ao"]).convert("L"), dtype=np.uint8)
        rough_arr = np.array(Image.open(baked_files["roughness"]).convert("L"), dtype=np.uint8)
        metal_arr = np.zeros_like(ao_arr, dtype=np.uint8)
        orm_path = os.path.join(pbr_dir, f"{landmark_key}_orm.png")
        Image.fromarray(np.stack([ao_arr, rough_arr, metal_arr], axis=-1), mode="RGB").save(orm_path)
        baked_files["orm"] = orm_path

        ao_factor = (0.58 + 0.42 * (ao_arr.astype(np.float32) / 255.0))[:, :, None]
        alb_ao = np.clip(alb_arr * ao_factor, 0, 255).astype(np.uint8)
        alb_ao_path = os.path.join(pbr_dir, f"{landmark_key}_albedo_ao.png")
        Image.fromarray(alb_ao, mode="RGB").save(alb_ao_path)
        baked_files["albedo_ao"] = alb_ao_path
        web_albedo_path = alb_ao_path
    except Exception:
        pass

    # Replace material on baked atlas with clean glTF Principled BSDF wired to baked maps (+ dedicated glass slot)
    baked_mat = bpy.data.materials.new(name=f"Mat_{landmark_key}_Baked")
    baked_mat.use_nodes = True
    nt = baked_mat.node_tree
    nt.nodes.clear()
    out_node = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])

    def load_tex_node(path, colorspace):
        img = bpy.data.images.load(path, check_existing=True)
        img.colorspace_settings.name = colorspace
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = img
        return n

    nt.links.new(load_tex_node(web_albedo_path, "sRGB").outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(load_tex_node(baked_files["roughness"], "Non-Color").outputs["Color"], bsdf.inputs["Roughness"])
    norm_tex = load_tex_node(baked_files["normal"], "Non-Color")
    norm_map = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(norm_tex.outputs["Color"], norm_map.inputs["Color"])
    nt.links.new(norm_map.outputs["Normal"], bsdf.inputs["Normal"])

    joined.data.materials.clear()
    joined.data.materials.append(baked_mat)
    if glass_mat is not None and any(glass_poly_flags):
        joined.data.materials.append(glass_mat)
        for p, is_gl in zip(joined.data.polygons, glass_poly_flags):
            p.material_index = 1 if is_gl else 0
    else:
        for p in joined.data.polygons:
            p.material_index = 0

    baked_glb = os.path.join(out_dir, f"{landmark_key}_baked.glb")
    bpy.ops.object.select_all(action="DESELECT")
    joined.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=baked_glb,
        use_selection=True,
        export_format="GLB",
        export_apply=True,
        export_normals=True,
        export_texcoords=True,
        export_materials="EXPORT",
    )

    bpy.data.objects.remove(joined, do_unlink=True)
    return baked_files, baked_glb


BUILDERS = {
    "osaka_shosen": build_osaka_shosen,
    "prefectural_hall": build_prefectural_hall,
    "governor_general": build_governor_general,
}


def run_single(landmark_key: str, args):
    t0 = time.time()
    clear_scene()
    backend, devices = configure_cycles(args.stage, args.samples)
    # Aim Taipei afternoon sunlight onto the landmark's hero facade for crisp architectural relief shadows
    if landmark_key == "osaka_shosen":
        setup_taipei_lighting(sun_elev_deg=35.0, sun_rot_deg=155.0)
    else:
        setup_taipei_lighting(sun_elev_deg=34.0, sun_rot_deg=218.0)

    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    pbr_dir = args.pbr_dir or os.path.join(repo_root, "assets_pbr", "polyhaven")
    ornaments_dir = args.ornaments_dir or os.path.join(repo_root, "assets_3d", "ornaments")

    mats = build_material_palette(pbr_dir=pbr_dir)
    add_ground_plaza(size=300.0, mat=mats["plaza"])

    if landmark_key == "osaka_shosen":
        col = build_osaka_shosen(mats, ornaments_dir=ornaments_dir)
    else:
        col = BUILDERS[landmark_key](mats)

    lm_out = os.path.join(os.path.abspath(args.out_dir), landmark_key)
    render_dir = os.path.join(lm_out, "renders")
    os.makedirs(render_dir, exist_ok=True)

    rendered = render_landmark_views(col, render_dir, args.render_w, args.render_h, landmark_key)
    raw_glb = export_raw_glb(col, os.path.join(lm_out, f"{landmark_key}_raw.glb"))

    baked_files = {}
    baked_glb = ""
    if args.stage == "cycles_bake":
        baked_files, baked_glb = bake_joined_atlas(col, landmark_key, lm_out, args.resolution, glass_mat=mats["glass"])

    center, extent = get_collection_bounds(col)
    report = {
        "landmark": landmark_key,
        "stage": args.stage,
        "blender_version": bpy.app.version_string,
        "cycles_backend": backend,
        "devices": devices,
        "pbr_source": pbr_dir if os.path.isdir(pbr_dir) else "procedural",
        "samples": args.samples if args.stage == "cycles_bake" else 10,
        "resolution": args.resolution if args.stage == "cycles_bake" else 0,
        "mesh_objects": sum(1 for o in col.objects if o.type == "MESH"),
        "dimensions_m": [round(extent.x, 2), round(extent.y, 2), round(extent.z, 2)],
        "rendered_images": rendered,
        "raw_glb": raw_glb,
        "baked_glb": baked_glb,
        "baked_pbr": baked_files,
        "elapsed_sec": round(time.time() - t0, 2),
    }
    with open(os.path.join(lm_out, "report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(f"[TIER_S_DONE] {landmark_key} ({args.stage}) -> {report['elapsed_sec']}s | backend={backend}")
    return report


def main():
    args = parse_args()
    targets = list(BUILDERS.keys()) if args.landmark == "all" else [args.landmark]
    results = [run_single(key, args) for key in targets]
    summary_path = os.path.join(os.path.abspath(args.out_dir), "summary.json")
    os.makedirs(os.path.dirname(summary_path), exist_ok=True)
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print("TIER_S_SUMMARY_START")
    print(json.dumps(results, ensure_ascii=False, indent=2))
    print("TIER_S_SUMMARY_END")


if __name__ == "__main__":
    main()
