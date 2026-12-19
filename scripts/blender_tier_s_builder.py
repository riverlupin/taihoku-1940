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


def build_material_palette():
    return {
        "red_brick": make_masonry_material(
            "Mat_RedBrick_Tatsuno", (0.42, 0.14, 0.10), (0.31, 0.10, 0.07),
            roughness_base=0.76, bump_strength=0.22, scale=4.2, brick_mode=True
        ),
        "beige_tile_13": make_masonry_material(
            "Mat_BeitouTile_13Groove", (0.56, 0.44, 0.28), (0.44, 0.34, 0.21),
            roughness_base=0.58, bump_strength=0.16, scale=14.0, flute_mode=True
        ),
        "granite_base": make_masonry_material(
            "Mat_Granite_Base", (0.58, 0.56, 0.52), (0.44, 0.42, 0.39),
            roughness_base=0.68, bump_strength=0.16, scale=2.0
        ),
        "stone_trim": make_masonry_material(
            "Mat_WashedStone_Trim", (0.79, 0.76, 0.70), (0.68, 0.65, 0.59),
            roughness_base=0.66, bump_strength=0.10, scale=3.0
        ),
        "copper_patina": make_masonry_material(
            "Mat_CopperPatina_Dome", (0.28, 0.46, 0.40), (0.20, 0.34, 0.30),
            roughness_base=0.46, bump_strength=0.08, scale=4.0
        ),
        "slate_roof": make_masonry_material(
            "Mat_Slate_Roof", (0.14, 0.15, 0.17), (0.09, 0.10, 0.12),
            roughness_base=0.55, bump_strength=0.16, scale=6.0, flute_mode=True
        ),
        "dark_wood": make_simple_pbr("Mat_Timber_Frame", (0.18, 0.12, 0.08), roughness=0.62, metallic=0.0),
        "glass": make_simple_pbr("Mat_Window_Glass", (0.08, 0.13, 0.17), roughness=0.07, metallic=0.35, spec=0.9),
        "dark_interior": make_simple_pbr("Mat_Recess_Dark", (0.04, 0.04, 0.05), roughness=0.95, metallic=0.0),
        "plaza": make_masonry_material(
            "Mat_Plaza_Stone", (0.48, 0.46, 0.42), (0.37, 0.35, 0.31),
            roughness_base=0.88, bump_strength=0.12, scale=2.0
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
# Tier S Landmark 1: 大阪商船株式會社臺北支店 (國家攝影文化中心臺北館)
# ---------------------------------------------------------------------------

def build_osaka_shosen(mats):
    col = ensure_collection("TierS_Osaka_Shosen")
    win_mesh = create_window_module_mesh("Osaka_SashWin_Mesh", 1.35, 2.05, 0.34, mats)

    # 1F dry-hung granite arcade base (24m x 18m main wing)
    add_box(col, "Osaka_Base_1F", (0.0, 0.0, 2.2), (24.0, 17.5, 4.4), mats["granite_base"], bevel_w=0.06)
    add_box(col, "Osaka_String_1F", (0.0, 0.0, 4.5), (24.6, 18.1, 0.42), mats["stone_trim"], bevel_w=0.03)

    # 2F-3F Beitou 13-groove fluted terracotta tile upper mass
    add_box(col, "Osaka_Body_23F", (0.0, 0.0, 8.95), (23.6, 17.1, 8.5), mats["beige_tile_13"], bevel_w=0.06)
    # Modernist horizontal stone bands & deep parapet cornice
    add_box(col, "Osaka_Band_2F", (0.0, 0.0, 8.85), (24.15, 17.65, 0.30), mats["stone_trim"], bevel_w=0.02)
    add_box(col, "Osaka_Cornice_Top", (0.0, 0.0, 13.35), (24.9, 18.4, 0.55), mats["stone_trim"], bevel_w=0.04)
    add_box(col, "Osaka_Parapet", (0.0, 0.0, 14.05), (23.8, 17.3, 0.90), mats["beige_tile_13"], bevel_w=0.04)
    add_box(col, "Osaka_Roof_Flat", (0.0, 0.0, 13.65), (22.6, 16.1, 0.25), mats["slate_roof"], bevel_w=0.02)

    # Chamfered corner entrance pavilion (SE hero corner)
    add_box(col, "Osaka_Corner_Base", (-9.4, -6.5, 2.2), (6.4, 6.4, 4.4), mats["granite_base"], bevel_w=0.10, rot_z=math.radians(45))
    add_box(col, "Osaka_Corner_Body", (-9.4, -6.5, 9.4), (6.0, 6.0, 10.2), mats["beige_tile_13"], bevel_w=0.10, rot_z=math.radians(45))
    add_box(col, "Osaka_Corner_Cornice", (-9.4, -6.5, 14.6), (6.8, 6.8, 0.55), mats["stone_trim"], bevel_w=0.04, rot_z=math.radians(45))
    add_box(col, "Osaka_Portal_Recess", (-11.2, -8.3, 1.9), (2.8, 1.2, 3.6), mats["dark_interior"], bevel_w=0.02, rot_z=math.radians(45))

    # Restored Japanese-style hipped-gable corner tower (興亞式四坡尖塔)
    add_box(col, "Osaka_Tower_Shaft", (-9.4, -6.5, 16.1), (4.6, 4.6, 2.8), mats["stone_trim"], bevel_w=0.05, rot_z=math.radians(45))
    add_hip_roof(col, "Osaka_Tower_Roof", (-9.4, -6.5, 17.45), 6.2, 6.2, 2.8, inset_x=0.82, inset_y=0.82, mat=mats["slate_roof"], rot_z=math.radians(45))
    add_cylinder(col, "Osaka_Tower_Finial", (-9.4, -6.5, 20.6), 0.16, 0.04, 1.2, segs=12, mat=mats["copper_patina"])

    # Ground-floor arcade piers along south & north faces
    for x in range(-9, 12, 3):
        add_box(col, f"Osaka_Pier_S_{x}", (x, -8.95, 2.15), (0.72, 0.65, 4.3), mats["granite_base"], bevel_w=0.03)
        add_box(col, f"Osaka_Pier_N_{x}", (x, 8.95, 2.15), (0.72, 0.65, 4.3), mats["granite_base"], bevel_w=0.03)

    # Instanced double-hung sash windows on 2F & 3F
    wins = []
    for z in (6.65, 10.95):
        for x in (-7.2, -4.4, -1.6, 1.2, 4.0, 6.8, 9.6):
            wins.append(((x, -8.62, z), 0.0))
            wins.append(((x, 8.62, z), math.pi))
        for y in (-4.8, -1.6, 1.6, 4.8):
            wins.append(((11.88, y, z), math.pi * 0.5))
            wins.append(((-11.88, y, z), -math.pi * 0.5))
    place_window_row(col, "Osaka_Win", win_mesh, wins)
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
            ("01_hero_3q.png", Vector((center.x - radius * 1.65, center.y - radius * 1.65, max(16.0, extent.z * 0.62))), center + Vector((-2, 2, 4))),
            ("02_front_elev.png", Vector((center.x + radius * 0.25, center.y - radius * 2.10, max(14.0, extent.z * 0.55))), center + Vector((0, 0, 4))),
            ("03_aerial_iso.png", Vector((center.x - radius * 1.45, center.y - radius * 1.45, radius * 1.28)), center + Vector((0, 0, 4))),
        ]
    else:
        shots = [
            ("01_hero_3q.png", Vector((center.x - radius * 1.72, center.y - radius * 1.62, max(12.0, extent.z * 0.62))), center + Vector((-3, -2, 4))),
            ("02_front_elev.png", Vector((center.x, center.y - radius * 2.15, max(10.0, extent.z * 0.52))), center + Vector((0, 0, 4))),
            ("03_aerial_iso.png", Vector((center.x - radius * 1.55, center.y - radius * 1.55, radius * 1.25)), center + Vector((0, 0, 4))),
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


def bake_joined_atlas(col, landmark_key: str, out_dir: str, resolution: int):
    """Duplicate + join building into a single UV-unwrapped mesh and bake ALBEDO/ROUGHNESS/NORMAL/AO."""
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

    # Smart UV Project on a dedicated bake UV layer
    me = joined.data
    uv = me.uv_layers.new(name="UVMap_Bake") if "UVMap_Bake" not in me.uv_layers else me.uv_layers["UVMap_Bake"]
    me.uv_layers.active = uv
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.008)
    bpy.ops.object.mode_set(mode="OBJECT")

    scene = bpy.context.scene
    scene.render.bake.margin = 8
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

    # Optional ORM pack (R=AO, G=Roughness, B=0) if PIL+numpy are installed
    try:
        import numpy as np
        from PIL import Image

        ao_arr = np.array(Image.open(baked_files["ao"]).convert("L"), dtype=np.uint8)
        rough_arr = np.array(Image.open(baked_files["roughness"]).convert("L"), dtype=np.uint8)
        metal_arr = np.zeros_like(ao_arr, dtype=np.uint8)
        orm_path = os.path.join(pbr_dir, f"{landmark_key}_orm.png")
        Image.fromarray(np.stack([ao_arr, rough_arr, metal_arr], axis=-1), mode="RGB").save(orm_path)
        baked_files["orm"] = orm_path
    except Exception:
        pass

    # Replace material on baked atlas with clean glTF Principled BSDF wired to baked maps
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

    nt.links.new(load_tex_node(baked_files["albedo"], "sRGB").outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(load_tex_node(baked_files["roughness"], "Non-Color").outputs["Color"], bsdf.inputs["Roughness"])
    norm_tex = load_tex_node(baked_files["normal"], "Non-Color")
    norm_map = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(norm_tex.outputs["Color"], norm_map.inputs["Color"])
    nt.links.new(norm_map.outputs["Normal"], bsdf.inputs["Normal"])

    joined.data.materials.clear()
    joined.data.materials.append(baked_mat)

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
    setup_taipei_lighting()
    mats = build_material_palette()
    add_ground_plaza(size=300.0, mat=mats["plaza"])

    col = BUILDERS[landmark_key](mats)
    lm_out = os.path.join(os.path.abspath(args.out_dir), landmark_key)
    render_dir = os.path.join(lm_out, "renders")
    os.makedirs(render_dir, exist_ok=True)

    rendered = render_landmark_views(col, render_dir, args.render_w, args.render_h, landmark_key)
    raw_glb = export_raw_glb(col, os.path.join(lm_out, f"{landmark_key}_raw.glb"))

    baked_files = {}
    baked_glb = ""
    if args.stage == "cycles_bake":
        baked_files, baked_glb = bake_joined_atlas(col, landmark_key, lm_out, args.resolution)

    center, extent = get_collection_bounds(col)
    report = {
        "landmark": landmark_key,
        "stage": args.stage,
        "blender_version": bpy.app.version_string,
        "cycles_backend": backend,
        "devices": devices,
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
