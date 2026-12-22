#!/usr/bin/env python3
"""
Taihoku 1940 — S-Tier Architectural Blender Sculpting Script
Landmark: Railway_Dept_HQ (臺灣總督府交通局鐵道部廳舍 / 臺博館鐵道部園區, 1918–1920 森山松之助)

Faithfully sculpted from 42 curated Wikimedia Commons reference photos (research/tier_s/railway_dept/):
  - Obtuse ~102° L-plan facing SE toward North Gate (aligned to src/engine/districts/phase2NorthGateRail.ts)
  - Curved 1F red-brick SE entrance portico with central arch, 3D Railway emblem medallion,
    twin 3-column Ionic stone loggias, granite steps, and curved paneled stone balustrade
  - 2F projecting 3-faceted polygonal bay window with sage-green multi-pane sashes & copper hip roof
  - Central English Half-Timbered triangular gable with white stucco infill, dark timber studs, and stone cartouches
  - Twin symmetrical flanking guard towers (衛塔) with arched 1F windows, tall 2F windows, attic half-timbering,
    and low hipped bracketed slate roofs
  - SW & NE 6-bay wings with punched 1F semicircular red-brick arcades, 2F paired-column verandas,
    paneled stone balustrades, ribbed awning eaves, rear courtyard 1F arcade + 2F hinoki clapboard & continuous windows
  - Projecting NE & SW half-timbered gable end pavilions with circular oculus & triple arched balcony windows
  - Pitched natural stone-slate roofs, triple-pane attic dormers, brick chimneys, and ridge finials
  - Real Poly Haven 2K CC0 PBR textures loaded from assets_pbr/polyhaven/manifest.json

Usage:
  # Local lightweight preview (4 cores / 7.6 GiB RAM safe):
  /home/riverlupin/.local/bin/blender --background --threads 2 --python scripts/sculpt_railway_dept.py -- \
      --mode local --out-dir outbox/subsession1_railway_dept/round1

  # Colab GPU AgX 1280x720 + GLB export:
  blender --background --python scripts/sculpt_railway_dept.py -- \
      --mode colab --out-dir outbox/subsession1_railway_dept/colab_renders --export
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


# ---------------------------------------------------------------------------
# CLI Parsing
# ---------------------------------------------------------------------------

def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    p = argparse.ArgumentParser(description="Sculpt Railway_Dept_HQ (Taihoku 1940 Tier S)")
    p.add_argument("--mode", choices=["local", "colab"], default="local")
    p.add_argument("--out-dir", default="outbox/subsession1_railway_dept/round1")
    p.add_argument("--pbr-dir", default="", help="Path to assets_pbr/polyhaven")
    p.add_argument("--samples", type=int, default=0, help="Override Cycles samples")
    p.add_argument("--width", type=int, default=0, help="Override render width")
    p.add_argument("--height", type=int, default=0, help="Override render height")
    p.add_argument("--export", action="store_true", help="Export .blend and .glb")
    p.add_argument("--pack-blend", default="", help="Optional path to save a texture-packed .blend (all PBR images embedded)")
    p.add_argument("--export-glb", default="", help="Optional explicit path to export .glb")
    p.add_argument("--skip-render", action="store_true", help="Build and export/pack without rendering internal 4 angles")
    p.add_argument("--angles", default="all", help="Comma-separated angle indices (e.g. 1,2,3,4) or 'all'")
    return p.parse_args(argv)


# ---------------------------------------------------------------------------
# Scene & Render Setup
# ---------------------------------------------------------------------------

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def set_bsdf_input(bsdf, names, value):
    for n in names:
        if n in bsdf.inputs:
            bsdf.inputs[n].default_value = value
            return bsdf.inputs[n]
    return None


def configure_cycles(mode: str, samples_override: int, width_override: int, height_override: int):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.cycles.use_adaptive_sampling = True

    avail_denoisers = [
        item.identifier for item in scene.cycles.bl_rna.properties["denoiser"].enum_items
    ]

    if mode == "local":
        scene.cycles.device = "CPU"
        scene.cycles.samples = samples_override if samples_override > 0 else 16
        scene.cycles.adaptive_threshold = 0.06
        scene.cycles.max_bounces = 4
        scene.cycles.diffuse_bounces = 2
        scene.cycles.glossy_bounces = 2
        scene.cycles.transmission_bounces = 2
        scene.render.resolution_x = width_override if width_override > 0 else 960
        scene.render.resolution_y = height_override if height_override > 0 else 540
        if "OPENIMAGEDENOISE" in avail_denoisers:
            scene.cycles.denoiser = "OPENIMAGEDENOISE"
            scene.cycles.use_denoising = True
        else:
            scene.cycles.use_denoising = False
        backend = "CPU_LOCAL"
    else:
        scene.cycles.samples = samples_override if samples_override > 0 else 64
        scene.cycles.adaptive_threshold = 0.02
        scene.cycles.max_bounces = 8
        scene.cycles.diffuse_bounces = 4
        scene.cycles.glossy_bounces = 4
        scene.cycles.transmission_bounces = 4
        scene.render.resolution_x = width_override if width_override > 0 else 1280
        scene.render.resolution_y = height_override if height_override > 0 else 720

        backend = "CPU"
        prefs = bpy.context.preferences.addons.get("cycles")
        if prefs:
            cprefs = prefs.preferences
            for b in ("OPTIX", "CUDA"):
                try:
                    cprefs.compute_device_type = b
                    cprefs.get_devices()
                    gpus = [d for d in cprefs.devices if d.type == b]
                    if gpus:
                        for d in cprefs.devices:
                            d.use = (d.type == b)
                        scene.cycles.device = "GPU"
                        backend = f"{b}:{gpus[0].name}"
                        break
                except Exception:
                    continue
        if backend.startswith("OPTIX") and "OPTIX" in avail_denoisers:
            scene.cycles.denoiser = "OPTIX"
            scene.cycles.use_denoising = True
        elif "OPENIMAGEDENOISE" in avail_denoisers:
            scene.cycles.denoiser = "OPENIMAGEDENOISE"
            scene.cycles.use_denoising = True
        else:
            scene.cycles.use_denoising = False

    vt_items = [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items]
    scene.view_settings.view_transform = "AgX" if "AgX" in vt_items else "Filmic"
    if scene.view_settings.view_transform == "AgX":
        try:
            scene.view_settings.look = "AgX - Medium High Contrast"
        except Exception:
            pass
        scene.view_settings.exposure = -0.22
    else:
        scene.view_settings.exposure = -0.60
    return backend


def setup_taipei_lighting(sun_elev_deg=36.0, sun_rot_deg=140.0):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("TaihokuSky")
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
    sky.altitude = 15.0
    sky.air_density = 1.15
    sky.dust_density = 1.10
    sky.ozone_density = 1.25
    bg.inputs["Strength"].default_value = 0.115
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


# ---------------------------------------------------------------------------
# Real Poly Haven 2K PBR Material Library
# ---------------------------------------------------------------------------

def resolve_pbr_slot(pbr_dir: str, slot: str) -> dict[str, str]:
    """Read manifest.json or probe <slot>_albedo.jpg / diffuse.jpg."""
    res = {}
    if not pbr_dir or not os.path.isdir(pbr_dir):
        return res
    manifest_path = os.path.join(pbr_dir, "manifest.json")
    repo_root = str(Path(pbr_dir).resolve().parent.parent)
    if os.path.isfile(manifest_path):
        try:
            data = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
            if slot in data and "files" in data[slot]:
                for k, rel in data[slot]["files"].items():
                    cand1 = os.path.join(repo_root, rel)
                    cand2 = os.path.join(pbr_dir, slot, os.path.basename(rel))
                    if os.path.isfile(cand1):
                        res[k] = cand1
                    elif os.path.isfile(cand2):
                        res[k] = cand2
                if res:
                    return res
        except Exception:
            pass
    slot_dir = os.path.join(pbr_dir, slot)
    if os.path.isdir(slot_dir):
        for key, stems in [
            ("albedo", (f"{slot}_albedo", "diffuse", "albedo")),
            ("normal", (f"{slot}_normal", "normal")),
            ("roughness", (f"{slot}_roughness", "roughness")),
            ("ao", (f"{slot}_ao", "ao")),
        ]:
            for st in stems:
                for ext in ("jpg", "png", "exr"):
                    p = os.path.join(slot_dir, f"{st}.{ext}")
                    if os.path.isfile(p):
                        res[key] = p
                        break
                if key in res:
                    break
    return res


def make_polyhaven_pbr(
    name: str,
    pbr_dir: str,
    slot: str,
    tint_rgb: tuple[float, float, float],
    tint_factor: float = 0.50,
    tile_meters: float = 2.4,
    rough_min: float = 0.40,
    rough_max: float = 0.85,
    normal_strength: float = 0.70,
    metallic: float = 0.0,
    spec: float = 0.45,
    sat_override: float = 0.45,
    val_override: float = 1.10,
):
    files = resolve_pbr_slot(pbr_dir, slot)
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = metallic
    set_bsdf_input(bsdf, ["Specular IOR Level", "Specular"], spec)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if "albedo" not in files:
        print(f"[WARN] PBR slot '{slot}' missing in '{pbr_dir}', using solid fallback for {name}")
        bsdf.inputs["Base Color"].default_value = (*tint_rgb, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.5 * (rough_min + rough_max)
        return mat

    print(f"[PBR] Loaded '{name}' <- {slot} ({os.path.basename(files['albedo'])})")

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    inv = 1.0 / max(0.15, tile_meters)
    mp.inputs["Scale"].default_value = (inv, inv, inv)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    def add_box_img(path, colorspace):
        img = bpy.data.images.load(path, check_existing=True)
        img.colorspace_settings.name = colorspace
        node = nt.nodes.new("ShaderNodeTexImage")
        node.image = img
        node.projection = "BOX"
        node.projection_blend = 0.14
        nt.links.new(mp.outputs["Vector"], node.inputs["Vector"])
        return node

    diff_node = add_box_img(files["albedo"], "sRGB")
    color_out = diff_node.outputs["Color"]

    if "ao" in files:
        ao_node = add_box_img(files["ao"], "Non-Color")
        ao_mix = nt.nodes.new("ShaderNodeMix")
        ao_mix.data_type = "RGBA"
        ao_mix.blend_type = "MULTIPLY"
        ao_mix.inputs["Factor"].default_value = 0.45
        nt.links.new(color_out, ao_mix.inputs["A"])
        nt.links.new(ao_node.outputs["Color"], ao_mix.inputs["B"])
        color_out = ao_mix.outputs["Result"]

    if tint_factor > 0.0:
        hsv = nt.nodes.new("ShaderNodeHueSaturation")
        hsv.inputs["Saturation"].default_value = sat_override
        hsv.inputs["Value"].default_value = val_override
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

    # Macro weathering variance
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.18
    noise.inputs["Detail"].default_value = 4.0
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    w_map = nt.nodes.new("ShaderNodeMapRange")
    w_map.inputs["To Min"].default_value = 0.88
    w_map.inputs["To Max"].default_value = 1.05
    nt.links.new(noise.outputs["Fac"], w_map.inputs["Value"])
    w_mix = nt.nodes.new("ShaderNodeMix")
    w_mix.data_type = "RGBA"
    w_mix.blend_type = "MULTIPLY"
    w_mix.inputs["Factor"].default_value = 0.35
    nt.links.new(color_out, w_mix.inputs["A"])
    nt.links.new(w_map.outputs["Result"], w_mix.inputs["B"])
    nt.links.new(w_mix.outputs["Result"], bsdf.inputs["Base Color"])

    if "roughness" in files:
        r_node = add_box_img(files["roughness"], "Non-Color")
        r_map = nt.nodes.new("ShaderNodeMapRange")
        r_map.inputs["To Min"].default_value = rough_min
        r_map.inputs["To Max"].default_value = rough_max
        nt.links.new(r_node.outputs["Color"], r_map.inputs["Value"])
        nt.links.new(r_map.outputs["Result"], bsdf.inputs["Roughness"])
    else:
        bsdf.inputs["Roughness"].default_value = 0.5 * (rough_min + rough_max)

    if "normal" in files:
        n_node = add_box_img(files["normal"], "Non-Color")
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = normal_strength
        nt.links.new(n_node.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def make_simple_pbr(name, rgb, roughness=0.45, metallic=0.0, spec=0.5, emission_rgb=None, emission_str=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    set_bsdf_input(bsdf, ["Specular IOR Level", "Specular"], spec)
    if emission_rgb and emission_str > 0.0:
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (*emission_rgb, 1.0)
            bsdf.inputs["Emission Strength"].default_value = emission_str
    return mat


def build_material_library(pbr_dir: str) -> dict[str, bpy.types.Material]:
    # Calibrated directly against daylight extant photos: 13_restored_2024_feb.jpg,
    # 15_restored_front_door_portico.jpg, 23_exterior_angle_0197.jpg, 34_detail_1f_arcade.jpg, 37_detail_niche_window.jpg
    return {
        "brick": make_polyhaven_pbr(
            "Rail_RedBrick", pbr_dir, "red_brick",
            tint_rgb=(0.41, 0.080, 0.045), tint_factor=0.89, tile_meters=1.65,
            rough_min=0.58, rough_max=0.88, normal_strength=1.08,
            sat_override=0.35, val_override=1.26,
        ),
        "granite": make_polyhaven_pbr(
            "Rail_WashedGranite", pbr_dir, "gray_granite",
            tint_rgb=(0.82, 0.81, 0.78), tint_factor=0.92, tile_meters=2.0,
            rough_min=0.50, rough_max=0.80, normal_strength=0.45,
            sat_override=0.05, val_override=1.56,
        ),
        "stucco": make_polyhaven_pbr(
            "Rail_WhiteStucco", pbr_dir, "washed_stucco",
            tint_rgb=(0.94, 0.92, 0.88), tint_factor=0.92, tile_meters=2.6,
            rough_min=0.68, rough_max=0.92, normal_strength=0.32,
            sat_override=0.05, val_override=1.35,
        ),
        "dark_wood": make_polyhaven_pbr(
            "Rail_DarkTimber", pbr_dir, "dark_wood",
            tint_rgb=(0.068, 0.040, 0.028), tint_factor=0.90, tile_meters=1.6,
            rough_min=0.45, rough_max=0.72, normal_strength=0.55,
            sat_override=0.30, val_override=0.85,
        ),
        "clapboard": make_polyhaven_pbr(
            "Rail_HinokiClapboard", pbr_dir, "dark_wood",
            tint_rgb=(0.54, 0.31, 0.145), tint_factor=0.88, tile_meters=1.35,
            rough_min=0.50, rough_max=0.78, normal_strength=0.72,
            sat_override=0.35, val_override=1.78,
        ),
        "slate": make_polyhaven_pbr(
            "Rail_SlateRoof", pbr_dir, "black_slate",
            tint_rgb=(0.125, 0.145, 0.175), tint_factor=0.96, tile_meters=1.8,
            rough_min=0.48, rough_max=0.75, normal_strength=1.05,
            sat_override=0.04, val_override=1.18,
        ),
        "copper": make_polyhaven_pbr(
            "Rail_OxidizedCopper", pbr_dir, "oxidized_copper",
            tint_rgb=(0.17, 0.27, 0.23), tint_factor=0.86, tile_meters=1.6,
            rough_min=0.34, rough_max=0.64, normal_strength=0.55,
            metallic=0.45, spec=0.58,
            sat_override=0.25, val_override=1.15,
        ),
        "sage": make_simple_pbr("Rail_SageWood", (0.095, 0.235, 0.195), roughness=0.40, spec=0.48),
        "pale_teal": make_simple_pbr("Rail_PaleTealDoor", (0.243, 0.488, 0.488), roughness=0.38, spec=0.46),
        "glass": make_simple_pbr("Rail_WindowGlass", (0.014, 0.024, 0.032), roughness=0.04, metallic=0.18, spec=0.95),
        "glass_warm": make_simple_pbr(
            "Rail_WarmLobbyGlass", (0.14, 0.11, 0.06), roughness=0.08, spec=0.75,
            emission_rgb=(1.0, 0.76, 0.40), emission_str=0.55,
        ),
        "iron": make_simple_pbr("Rail_DarkIron", (0.08, 0.085, 0.095), roughness=0.36, metallic=0.78, spec=0.62),
        "plaza": make_polyhaven_pbr(
            "Rail_PlazaGround", pbr_dir, "gray_granite",
            tint_rgb=(0.50, 0.50, 0.49), tint_factor=0.90, tile_meters=4.2,
            rough_min=0.68, rough_max=0.92, normal_strength=0.28,
            sat_override=0.05, val_override=1.28,
        ),
    }


# ---------------------------------------------------------------------------
# Geometry Builder Helpers (Clean BMesh Construction)
# ---------------------------------------------------------------------------

class MeshBuilder:
    """Accumulates clean architectural geometry grouped by material slot."""

    def __init__(self, mats: dict[str, bpy.types.Material]):
        self.mats = mats
        self.bms: dict[str, bmesh.types.BMesh] = {k: bmesh.new() for k in mats}

    def bm(self, mat_key: str) -> bmesh.types.BMesh:
        return self.bms[mat_key]

    def add_box(self, mat_key: str, sx: float, sy: float, sz: float, xform: Matrix):
        bm = self.bm(mat_key)
        m = xform @ Matrix.Diagonal((sx, sy, sz, 1.0))
        bmesh.ops.create_cube(bm, size=1.0, matrix=m)

    def add_cyl(self, mat_key: str, r1: float, r2: float, h: float, segs: int, xform: Matrix):
        bm = self.bm(mat_key)
        bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=segs,
            radius1=r1, radius2=r2, depth=h, matrix=xform,
        )

    def add_prism_xy(self, mat_key: str, pts_2d: list[tuple[float, float]], z0: float, z1: float, xform: Matrix):
        """Extrude a 2D polygon in local XY from z0 to z1."""
        bm = self.bm(mat_key)
        bot = [bm.verts.new(xform @ Vector((px, py, z0))) for px, py in pts_2d]
        top = [bm.verts.new(xform @ Vector((px, py, z1))) for px, py in pts_2d]
        n = len(pts_2d)
        try:
            bm.faces.new(list(reversed(bot)))
            bm.faces.new(top)
        except ValueError:
            pass
        for i in range(n):
            j = (i + 1) % n
            try:
                bm.faces.new([bot[i], bot[j], top[j], top[i]])
            except ValueError:
                pass

    def add_prism_xz(self, mat_key: str, pts_xz: list[tuple[float, float]], y0: float, y1: float, xform: Matrix):
        """Extrude a 2D profile in local XZ from y0 to y1 (useful for arched walls & gables)."""
        bm = self.bm(mat_key)
        front = [bm.verts.new(xform @ Vector((px, y0, pz))) for px, pz in pts_xz]
        back = [bm.verts.new(xform @ Vector((px, y1, pz))) for px, pz in pts_xz]
        n = len(pts_xz)
        try:
            bm.faces.new(front)
            bm.faces.new(list(reversed(back)))
        except ValueError:
            pass
        for i in range(n):
            j = (i + 1) % n
            try:
                bm.faces.new([front[i], back[i], back[j], front[j]])
            except ValueError:
                pass

    def add_arch_bay(
        self,
        mat_key: str,
        bay_w: float,
        wall_h: float,
        depth: float,
        arch_w: float,
        spring_z: float,
        xform: Matrix,
        segs: int = 16,
    ):
        """Build a true punched semicircular arch wall bay centered on X=0, Y in [-depth/2, +depth/2], Z in [0, wall_h]."""
        hw = bay_w * 0.5
        r = min(arch_w * 0.5, hw - 0.15)
        y0, y1 = -depth * 0.5, depth * 0.5
        # Left pier
        pier_w = hw - r
        if pier_w > 0.02:
            self.add_box(mat_key, pier_w, depth, spring_z, xform @ Matrix.Translation((-hw + pier_w * 0.5, 0.0, spring_z * 0.5)))
            self.add_box(mat_key, pier_w, depth, spring_z, xform @ Matrix.Translation((hw - pier_w * 0.5, 0.0, spring_z * 0.5)))
        # Spandrel segments above arch curve up to wall_h
        # Split into left and right spandrel strips so every quad is convex and clean!
        for i in range(segs):
            a0 = math.pi * (i / segs)
            a1 = math.pi * ((i + 1) / segs)
            x0_in = -r * math.cos(a0)
            z0_in = spring_z + r * math.sin(a0)
            x1_in = -r * math.cos(a1)
            z1_in = spring_z + r * math.sin(a1)
            # Quad from arch intrados up to wall_h
            pts = [(x0_in, z0_in), (x1_in, z1_in), (x1_in, wall_h), (x0_in, wall_h)]
            self.add_prism_xz(mat_key, pts, y0, y1, xform)
        # Fill left and right outer strips above spring_z
        if pier_w > 0.02:
            top_h = wall_h - spring_z
            if top_h > 0.02:
                self.add_box(mat_key, pier_w, depth, top_h, xform @ Matrix.Translation((-hw + pier_w * 0.5, 0.0, spring_z + top_h * 0.5)))
                self.add_box(mat_key, pier_w, depth, top_h, xform @ Matrix.Translation((hw - pier_w * 0.5, 0.0, spring_z + top_h * 0.5)))

    def add_beam(self, mat_key: str, p0: Vector, p1: Vector, w: float, h: float):
        """Place a clean box beam connecting two 3D points p0 -> p1 (ideal for hip ridges & valley flashings)."""
        dv = p1 - p0
        if dv.length < 1e-4:
            return
        mid = (p0 + p1) * 0.5
        q = dv.normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
        self.add_box(mat_key, w, h, dv.length, Matrix.Translation(mid) @ q)

    def add_quad_sheet(self, mat_key: str, pts: list[Vector], thick: float = 0.24):
        """Extrude a 3D polygon along its face normal by thick (for exact watertight mitered roof planes)."""
        if len(pts) < 3:
            return
        bm = self.bm(mat_key)
        e1 = pts[1] - pts[0]
        e2 = pts[2] - pts[0]
        n = e1.cross(e2)
        if n.length < 1e-6:
            return
        n.normalize()
        # Ensure normal points upward (+Z)
        if n.z < 0:
            n = -n
        top_v = [bm.verts.new(p + n * (thick * 0.5)) for p in pts]
        bot_v = [bm.verts.new(p - n * (thick * 0.5)) for p in pts]
        try:
            bm.faces.new(top_v)
            bm.faces.new(list(reversed(bot_v)))
        except ValueError:
            pass
        k = len(pts)
        for i in range(k):
            j = (i + 1) % k
            try:
                bm.faces.new([bot_v[i], bot_v[j], top_v[j], top_v[i]])
            except ValueError:
                pass

    def add_hipped_roof(
        self,
        mat_key: str,
        w: float,
        d: float,
        h: float,
        ridge_w: float,
        ridge_d: float,
        xform: Matrix,
    ):
        """Frustum/hipped roof centered at X=0, Y=0, base at Z=0, ridge at Z=h."""
        bm = self.bm(mat_key)
        hw, hd = w * 0.5, d * 0.5
        rw, rd = max(0.02, ridge_w * 0.5), max(0.02, ridge_d * 0.5)
        b = [
            bm.verts.new(xform @ Vector((-hw, -hd, 0.0))),
            bm.verts.new(xform @ Vector((hw, -hd, 0.0))),
            bm.verts.new(xform @ Vector((hw, hd, 0.0))),
            bm.verts.new(xform @ Vector((-hw, hd, 0.0))),
        ]
        t = [
            bm.verts.new(xform @ Vector((-rw, -rd, h))),
            bm.verts.new(xform @ Vector((rw, -rd, h))),
            bm.verts.new(xform @ Vector((rw, rd, h))),
            bm.verts.new(xform @ Vector((-rw, rd, h))),
        ]
        bm.faces.new([b[3], b[2], b[1], b[0]])
        bm.faces.new([t[0], t[1], t[2], t[3]])
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new([b[i], b[j], t[j], t[i]])

    def add_gabled_roof(self, mat_key: str, length_x: float, span_y: float, ridge_h: float, xform: Matrix):
        """Gabled roof running along X, span along Y, base at Z=0, ridge at Z=ridge_h."""
        hw = length_x * 0.5
        hd = span_y * 0.5
        pts = [(-hd, 0.0), (hd, 0.0), (0.0, ridge_h)]
        # Rotate profile so extrusion runs along X
        rot = Matrix.Rotation(math.pi * 0.5, 4, "Z")
        self.add_prism_xz(mat_key, pts, -hw, hw, xform @ rot)

    def add_gabled_roof_y(self, mat_key: str, span_x: float, length_y: float, ridge_h: float, xform: Matrix, thick: float = 0.24):
        """True dual-slope pitched roof shell whose ridge runs along local Y (open gable ends so stucco/timber shows!)."""
        hx = span_x * 0.5
        slope_len = math.hypot(hx, ridge_h) + 0.16
        slope_ang = math.atan2(ridge_h, hx)
        for s in (-1, 1):
            mx = s * hx * 0.5
            mz = ridge_h * 0.5 + thick * 0.45
            m = xform @ Matrix.Translation((mx, 0.0, mz)) @ Matrix.Rotation(s * slope_ang, 4, "Y")
            self.add_box(mat_key, slope_len, length_y, thick, m)

    def add_sash_window(
        self,
        w: float,
        h: float,
        xform: Matrix,
        cols: int = 2,
        rows: int = 3,
        frame_mat: str = "sage",
        glass_mat: str = "glass",
        depth: float = 0.22,
    ):
        """Recessed multi-pane sage-green wooden sash window facing local -Y (zero wall bleed-through)."""
        # Dark glass pane sits slightly proud of mounting plane (-0.04) so backing wall never occludes it
        self.add_box(glass_mat, w - 0.08, 0.04, h - 0.08, xform @ Matrix.Translation((0.0, -0.04, 0.0)))
        # Outer frame projects outward to -0.14 for crisp recessed shadow
        t = 0.09
        fy = -0.08
        self.add_box(frame_mat, w, depth * 0.7, t, xform @ Matrix.Translation((0.0, fy, h * 0.5 - t * 0.5)))
        self.add_box(frame_mat, w, depth * 0.7, t, xform @ Matrix.Translation((0.0, fy, -h * 0.5 + t * 0.5)))
        self.add_box(frame_mat, t, depth * 0.7, h, xform @ Matrix.Translation((-w * 0.5 + t * 0.5, fy, 0.0)))
        self.add_box(frame_mat, t, depth * 0.7, h, xform @ Matrix.Translation((w * 0.5 - t * 0.5, fy, 0.0)))
        # Mullions proud of glass
        mt = 0.045
        for c in range(1, cols):
            mx = -w * 0.5 + (w * c / cols)
            self.add_box(frame_mat, mt, 0.08, h - t, xform @ Matrix.Translation((mx, -0.08, 0.0)))
        for r in range(1, rows):
            mz = -h * 0.5 + (h * r / rows)
            self.add_box(frame_mat, w - t, 0.08, mt, xform @ Matrix.Translation((0.0, -0.08, mz)))

    def add_arched_window(self, w: float, h: float, xform: Matrix, frame_mat: str = "sage", glass_mat: str = "glass"):
        """Semicircular arched sage-green window (1F guard tower windows) facing -Y."""
        r = w * 0.5
        rect_h = max(0.3, h - r)
        # Rectangular lower sash
        self.add_sash_window(w, rect_h, xform @ Matrix.Translation((0.0, 0.0, -r * 0.5)), cols=2, rows=2, frame_mat=frame_mat, glass_mat=glass_mat)
        # Semicircular fanlight top
        top_z = rect_h * 0.5 - r * 0.5
        segs = 12
        pts_glass = [(0.0, top_z)]
        for i in range(segs + 1):
            a = math.pi * (i / segs)
            pts_glass.append((-(r - 0.07) * math.cos(a), top_z + (r - 0.07) * math.sin(a)))
        self.add_prism_xz(glass_mat, pts_glass, -0.06, -0.02, xform)
        # Arched sage-green rim segments
        for i in range(segs):
            a0 = math.pi * (i / segs)
            a1 = math.pi * ((i + 1) / segs)
            pts_rim = [
                (-(r - 0.08) * math.cos(a0), top_z + (r - 0.08) * math.sin(a0)),
                (-r * math.cos(a0), top_z + r * math.sin(a0)),
                (-r * math.cos(a1), top_z + r * math.sin(a1)),
                (-(r - 0.08) * math.cos(a1), top_z + (r - 0.08) * math.sin(a1)),
            ]
            self.add_prism_xz(frame_mat, pts_rim, -0.14, -0.02, xform)

    def add_classical_column(self, r: float, h: float, xform: Matrix, mat_key: str = "granite", ionic_volutes: bool = False):
        """Classical Ionic-style column with plinth, torus base, tapered shaft, necking, and optional Ionic volute scrolls."""
        # Square plinth
        self.add_box(mat_key, r * 2.75, r * 2.75, 0.22, xform @ Matrix.Translation((0, 0, 0.11)))
        # Double torus base molding
        self.add_cyl(mat_key, r * 1.32, r * 1.15, 0.10, 14, xform @ Matrix.Translation((0, 0, 0.27)))
        self.add_cyl(mat_key, r * 1.16, r * 1.02, 0.10, 14, xform @ Matrix.Translation((0, 0, 0.36)))
        # Tapered shaft
        shaft_h = max(0.4, h - 0.86)
        self.add_cyl(mat_key, r, r * 0.86, shaft_h, 16, xform @ Matrix.Translation((0, 0, 0.41 + shaft_h * 0.5)))
        # Necking astragal + Ionic capital echinus + abacus
        cap_z = 0.41 + shaft_h
        self.add_cyl(mat_key, r * 0.96, r * 0.96, 0.06, 14, xform @ Matrix.Translation((0, 0, cap_z + 0.03)))
        self.add_cyl(mat_key, r * 0.88, r * 1.28, 0.22, 14, xform @ Matrix.Translation((0, 0, cap_z + 0.17)))
        if ionic_volutes:
            # Twin lateral Ionic volute scrolls flanking the echinus (visible in 37_detail_niche_window.jpg!)
            for vs in (-1, 1):
                self.add_cyl(
                    mat_key, r * 0.48, r * 0.48, r * 1.75, 12,
                    xform @ Matrix.Translation((vs * r * 1.12, 0.0, cap_z + 0.20)) @ Matrix.Rotation(math.pi * 0.5, 4, "X"),
                )
        self.add_box(mat_key, r * 2.75, r * 2.65, 0.16, xform @ Matrix.Translation((0, 0, cap_z + 0.36)))

    def add_cartouche(self, xform: Matrix, scale: float = 1.0):
        """3D Baroque stone cartouche relief medallion (勳章飾) facing -Y."""
        s = scale
        self.add_cyl("granite", 0.36 * s, 0.36 * s, 0.16 * s, 12,
                     xform @ Matrix.Rotation(math.pi * 0.5, 4, "X"))
        self.add_cyl("granite", 0.22 * s, 0.22 * s, 0.22 * s, 12,
                     xform @ Matrix.Rotation(math.pi * 0.5, 4, "X"))
        self.add_box("granite", 0.18 * s, 0.14 * s, 1.45 * s, xform)
        self.add_box("granite", 0.52 * s, 0.12 * s, 0.22 * s, xform @ Matrix.Translation((0, 0, 0.52 * s)))
        self.add_box("granite", 0.42 * s, 0.12 * s, 0.20 * s, xform @ Matrix.Translation((0, 0, -0.52 * s)))

    def finalize_to_collection(self, col_name: str = "Railway_Dept_HQ") -> bpy.types.Object:
        col = bpy.data.collections.new(col_name)
        bpy.context.scene.collection.children.link(col)
        parent = bpy.data.objects.new("Railway_Dept_HQ_Root", None)
        col.objects.link(parent)

        total_verts = 0
        total_faces = 0
        for mat_key, bm in self.bms.items():
            if len(bm.verts) == 0:
                bm.free()
                continue
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            mesh = bpy.data.meshes.new(f"Rail_{mat_key}_Mesh")
            bm.to_mesh(mesh)
            bm.free()
            total_verts += len(mesh.vertices)
            total_faces += len(mesh.polygons)
            obj = bpy.data.objects.new(f"Rail_{mat_key}", mesh)
            obj.data.materials.append(self.mats[mat_key])
            col.objects.link(obj)
            obj.parent = parent
        print(f"[MESH] Finalized Railway_Dept_HQ: {total_verts:,} verts, {total_faces:,} faces")
        return parent


# ---------------------------------------------------------------------------
# Architectural Components of 臺灣總督府交通局鐵道部廳舍
# ---------------------------------------------------------------------------

def build_se_entrance_pavilion(mb: MeshBuilder):
    """
    Grand SE Corner Entrance Pavilion facing -Y:
      - Curved 1F red-brick portico with central semicircular arch, 3D Railway emblem medallion,
        paired 3-column Ionic loggia openings, 5 granite steps, curved paneled stone balustrade
      - 2F projecting 3-faceted polygonal bay window with sage-green sashes & copper hip roof
      - 2F wide English Half-Timbered triangular gable with white stucco panels, dark wood studs,
        and flanking 3D Baroque stone cartouche medallions
      - Twin symmetrical flanking guard towers (衛塔) with low hipped bracketed slate roofs
    """
    plinth_h = 0.85
    f1_top = 5.45
    f2_top = 10.65

    # 1. Core central hall mass behind the curved portico (connects both L-wings seamlessly)
    # Aligned to mitered V-plan (RIDGE_Y0 = 3.2, WING_ANGLE = 0.46 rad)
    mb.add_box("granite", 19.2, 13.2, plinth_h, Matrix.Translation((0.0, 4.35, plinth_h * 0.5)))
    mb.add_box("granite", 19.4, 13.4, 0.14, Matrix.Translation((0.0, 4.35, plinth_h - 0.05)))
    mb.add_box("brick", 18.2, 12.2, f1_top - plinth_h, Matrix.Translation((0.0, 4.1, plinth_h + (f1_top - plinth_h) * 0.5)))
    mb.add_box("granite", 18.6, 12.6, 0.36, Matrix.Translation((0.0, 4.1, f1_top)))
    mb.add_box("stucco", 18.0, 12.0, f2_top - f1_top - 0.15, Matrix.Translation((0.0, 4.1, f1_top + (f2_top - f1_top) * 0.5)))

    # Courtyard Rear Facade of Central Hall (Y = +10.22, facing +Y into north courtyard)
    rear_c_y = 10.22
    for rx in (-3.2, 0.0, 3.2):
        mb.add_sash_window(1.65, 2.55, Matrix.Translation((rx, rear_c_y, plinth_h + 2.15)) @ Matrix.Rotation(math.pi, 4, "Z"), cols=2, rows=3)
        mb.add_box("granite", 1.95, 0.26, 0.20, Matrix.Translation((rx, rear_c_y + 0.04, plinth_h + 0.82)))
        mb.add_box("granite", 2.05, 0.28, 0.24, Matrix.Translation((rx, rear_c_y + 0.05, plinth_h + 3.52)))
        mb.add_sash_window(1.75, 2.65, Matrix.Translation((rx, rear_c_y, f1_top + 2.45)) @ Matrix.Rotation(math.pi, 4, "Z"), cols=2, rows=3)
    # Courtyard central hall 2F dark-wood half-timber vertical studs & horizontal rails
    mb.add_box("dark_wood", 11.4, 0.24, 0.26, Matrix.Translation((0.0, rear_c_y + 0.02, f1_top + 0.28)))
    mb.add_box("dark_wood", 11.4, 0.24, 0.28, Matrix.Translation((0.0, rear_c_y + 0.02, f2_top - 0.12)))
    for rsx in (-4.8, -1.6, 1.6, 4.8):
        mb.add_box("dark_wood", 0.24, 0.22, f2_top - f1_top, Matrix.Translation((rsx, rear_c_y + 0.02, f1_top + (f2_top - f1_top) * 0.5)))
    # Note: Main V-ridge mitered roof is built continuously in build_wing() so central & wing roofs
    # join with ZERO seams, ZERO gaps, and ZERO awkward hipped lump!

    # 2. Curved 1F Red-Brick Entrance Portico (shallow outward bow around Y = -4.6 to -5.5)
    # Authentic curved 4-riser granite steps following the porch arc + flanking granite cheek walls (12, 14, 25!)
    arc_r = 19.5
    arc_center_y = 14.2  # so at angle=0, y = 14.2 - 19.5 = -5.3
    step_segs = 12
    for s in range(4):
        step_h = plinth_h / 4.0
        riser_z = step_h * (4 - s)
        r_step = arc_r + 0.68 + s * 0.36
        for si in range(step_segs):
            a0 = math.radians(-13.8 + 27.6 * (si / step_segs))
            a1 = math.radians(-13.8 + 27.6 * ((si + 1) / step_segs))
            am = 0.5 * (a0 + a1)
            sw = r_step * (a1 - a0) + 0.06
            sx = r_step * math.sin(am)
            sy = arc_center_y - r_step * math.cos(am)
            sxf = Matrix.Translation((sx, sy, riser_z * 0.5)) @ Matrix.Rotation(am, 4, "Z")
            mb.add_box("granite", sw, 0.40, riser_z, sxf)
    for side in (-1, 1):
        # Flanking granite cheek walls angled radially at the ends of the curved steps
        ca = math.radians(side * 14.8)
        r_cw = arc_r + 1.32
        cwx = r_cw * math.sin(ca)
        cwy = arc_center_y - r_cw * math.cos(ca)
        cw_xf = Matrix.Translation((cwx, cwy, 0.0)) @ Matrix.Rotation(ca, 4, "Z")
        mb.add_box("granite", 1.12, 1.78, 0.62, cw_xf @ Matrix.Translation((0.0, 0.0, 0.31)))
        mb.add_box("granite", 1.24, 1.90, 0.10, cw_xf @ Matrix.Translation((0.0, 0.0, 0.66)))

    # Curved granite plinth & parapet under/above the bowed portico
    arc_segs = 16
    for i in range(arc_segs):
        a0 = math.radians(-22.5 + 45.0 * (i / arc_segs))
        a1 = math.radians(-22.5 + 45.0 * ((i + 1) / arc_segs))
        am = 0.5 * (a0 + a1)
        seg_w = arc_r * (a1 - a0) + 0.08
        cx = arc_r * math.sin(am)
        cy = arc_center_y - arc_r * math.cos(am)
        rot = Matrix.Rotation(am, 4, "Z")
        xf = Matrix.Translation((cx, cy, 0.0)) @ rot
        # Plinth with projecting top water-table molding
        mb.add_box("granite", seg_w, 1.38, plinth_h, xf @ Matrix.Translation((0, 0, plinth_h * 0.5)))
        mb.add_box("granite", seg_w + 0.02, 1.48, 0.12, xf @ Matrix.Translation((0, -0.02, plinth_h - 0.04)))
        # Curved brick parapet above portico (Z = 5.45 .. 6.22) + stone coping + thin curved metal handrail
        mb.add_box("brick", seg_w, 0.62, 0.78, xf @ Matrix.Translation((0, -0.15, f1_top + 0.39)))
        mb.add_box("granite", seg_w + 0.04, 0.76, 0.14, xf @ Matrix.Translation((0, -0.15, f1_top + 0.84)))
        mb.add_box("iron", seg_w, 0.05, 0.05, xf @ Matrix.Translation((0, -0.15, f1_top + 1.08)))

    # True 3D Recessed 3-Panel Granite Balustrades ONLY over the two 3-column loggias (matching 15 & 37!)
    for side in (-1, 1):
        ang = math.radians(side * 15.2)
        cx = arc_r * math.sin(ang)
        cy = arc_center_y - arc_r * math.cos(ang)
        bxf = Matrix.Translation((cx, cy, f1_top + 0.04)) @ Matrix.Rotation(ang, 4, "Z")
        # Projecting lower stone cornice ledge under the 3-panel balustrade
        mb.add_box("granite", 4.55, 0.42, 0.18, bxf @ Matrix.Translation((0, -0.44, 0.09)))
        # Solid granite balustrade backing slab
        mb.add_box("granite", 4.35, 0.22, 0.78, bxf @ Matrix.Translation((0, -0.34, 0.55)))
        # Top coping cap
        mb.add_box("granite", 4.48, 0.40, 0.14, bxf @ Matrix.Translation((0, -0.42, 0.94)))
        # 4 vertical stone stiles + top/bottom rails creating 3 deeply recessed nested panels!
        for st_x in (-2.02, -0.68, 0.68, 2.02):
            mb.add_box("granite", 0.26, 0.24, 0.76, bxf @ Matrix.Translation((st_x, -0.46, 0.55)))
        mb.add_box("granite", 4.32, 0.24, 0.14, bxf @ Matrix.Translation((0, -0.46, 0.24)))
        mb.add_box("granite", 4.32, 0.24, 0.14, bxf @ Matrix.Translation((0, -0.46, 0.84)))
        # Inner raised bevel rectangle inside each of the 3 panels for crisp shadow relief
        for px in (-1.35, 0.0, 1.35):
            mb.add_box("granite", 0.78, 0.08, 0.34, bxf @ Matrix.Translation((px, -0.44, 0.54)))

    # Flanking Copper Downspouts with Flared Hopper Heads at Portico-Tower Junctions (15 & 37!)
    for side in (-1, 1):
        ang = math.radians(side * 22.8)
        cx = arc_r * math.sin(ang)
        cy = arc_center_y - arc_r * math.cos(ang)
        dxf = Matrix.Translation((cx, cy, 0.0)) @ Matrix.Rotation(ang, 4, "Z")
        mb.add_cyl("copper", 0.085, 0.085, f1_top + 0.55, 10, dxf @ Matrix.Translation((0, -0.68, (f1_top + 0.55) * 0.5)))
        mb.add_box("copper", 0.34, 0.30, 0.34, dxf @ Matrix.Translation((0, -0.68, f1_top + 0.65)))

    # Central Grand 3-Step Recessed Semicircular Brick Archway (matching 15_restored_front_door_portico.jpg!)
    # Outer ring (width 4.10m), middle stepped ring (width 3.78m), inner ring (width 3.46m)
    mb.add_arch_bay("brick", 6.2, f1_top - plinth_h, 0.44, 4.10, 2.02, Matrix.Translation((0.0, -5.56, plinth_h)), segs=22)
    mb.add_arch_bay("brick", 6.2, f1_top - plinth_h, 0.44, 3.78, 2.02, Matrix.Translation((0.0, -5.18, plinth_h)), segs=22)
    mb.add_arch_bay("brick", 6.2, f1_top - plinth_h, 0.55, 3.46, 2.02, Matrix.Translation((0.0, -4.74, plinth_h)), segs=22)
    # Recessed vaulted vestibule interior + solid granite threshold floor + light-plaster ceiling (14_restored_main_exterior.jpg!)
    mb.add_box("granite", 5.4, 4.4, plinth_h + 0.03, Matrix.Translation((0.0, -3.6, (plinth_h + 0.03) * 0.5)))
    mb.add_box("brick", 6.2, 4.4, 0.36, Matrix.Translation((0.0, -3.0, f1_top - 0.18)))
    mb.add_box("stucco", 4.6, 3.6, 0.14, Matrix.Translation((0.0, -3.6, f1_top - 0.42)))
    # Deep sage-green paneled vestibule side walls + back doorway surround
    for vs in (-1, 1):
        mb.add_box("sage", 0.18, 2.55, 3.85, Matrix.Translation((vs * 1.72, -3.55, plinth_h + 1.92)))
    mb.add_box("sage", 3.6, 0.24, 3.85, Matrix.Translation((0.0, -2.35, plinth_h + 1.92)))
    # Deep dark vestibule opening inside the sage doorway surround
    mb.add_box("dark_wood", 2.25, 0.30, 2.55, Matrix.Translation((0.0, -2.42, plinth_h + 1.28)))
    mb.add_box("glass", 1.95, 0.14, 2.35, Matrix.Translation((0.0, -2.54, plinth_h + 1.20)))
    # Twin warm-lit transom panes above entrance door (visible in 15_restored_front_door_portico.jpg!)
    for tx_off in (-0.52, 0.52):
        mb.add_box("glass_warm", 0.88, 0.12, 0.58, Matrix.Translation((tx_off, -2.54, plinth_h + 2.95)))
    mb.add_box("sage", 2.20, 0.18, 0.10, Matrix.Translation((0.0, -2.56, plinth_h + 2.60)))
    mb.add_box("sage", 0.10, 0.18, 0.68, Matrix.Translation((0.0, -2.56, plinth_h + 2.95)))

    # Sculpted 3D Railway Emblem Medallion (鐵 / rail badge + winged botanical relief + keystone drop!)
    emblem_xf = Matrix.Translation((0.0, -5.88, 5.18))
    # Winged botanical acanthus scroll bars tapering left & right
    mb.add_box("granite", 3.35, 0.18, 0.28, emblem_xf)
    mb.add_box("granite", 2.45, 0.24, 0.46, emblem_xf)
    mb.add_box("granite", 1.55, 0.28, 0.68, emblem_xf)
    # Keystone drop beneath medallion touching the brick archivolt crown
    mb.add_box("granite", 0.44, 0.28, 0.56, emblem_xf @ Matrix.Translation((0.0, 0.0, -0.58)))
    # Beaded circular ring + recessed dark bronze-stone inner disc
    mb.add_cyl("granite", 0.68, 0.68, 0.30, 24, emblem_xf @ Matrix.Rotation(math.pi * 0.5, 4, "X"))
    mb.add_cyl("dark_wood", 0.52, 0.52, 0.33, 24, emblem_xf @ Matrix.Rotation(math.pi * 0.5, 4, "X"))
    # Inner '工' / Railway cross-section emblem lines in raised granite
    mb.add_box("granite", 0.72, 0.36, 0.09, emblem_xf @ Matrix.Translation((0, -0.02, 0.22)))
    mb.add_box("granite", 0.72, 0.36, 0.09, emblem_xf @ Matrix.Translation((0, -0.02, -0.22)))
    mb.add_box("granite", 0.11, 0.36, 0.58, emblem_xf @ Matrix.Translation((0, -0.02, 0.0)))
    mb.add_box("granite", 0.84, 0.36, 0.09, emblem_xf @ Matrix.Translation((0, -0.02, 0.0)))

    # Flanking Twin 3-Column Classical Ionic Stone Loggia Bays (matching 37_detail_niche_window.jpg!)
    for side in (-1, 1):
        ang = math.radians(side * 15.2)
        cx = arc_r * math.sin(ang)
        cy = arc_center_y - arc_r * math.cos(ang)
        xf = Matrix.Translation((cx, cy, plinth_h)) @ Matrix.Rotation(ang, 4, "Z")

        # Solid brick parapet below loggia window sill (H = 0.85m)
        mb.add_box("brick", 4.4, 1.15, 0.85, xf @ Matrix.Translation((0, 0, 0.425)))
        # Projecting molded granite sill
        mb.add_box("granite", 4.25, 1.44, 0.24, xf @ Matrix.Translation((0, -0.08, 0.97)))
        # 3 Ionic stone columns with sculpted volute capitals standing on the sill!
        for col_x in (-1.28, 0.0, 1.28):
            mb.add_classical_column(0.21, 2.58, xf @ Matrix.Translation((col_x, -0.16, 1.09)), ionic_volutes=True)
        # Eared/Stepped Classical Stone Architrave Lintel above the 3 columns (37_detail_niche_window.jpg!)
        mb.add_box("granite", 4.30, 1.46, 0.28, xf @ Matrix.Translation((0, -0.08, 3.81)))
        mb.add_box("granite", 4.65, 1.56, 0.18, xf @ Matrix.Translation((0, -0.12, 4.02)))
        # Eared dog-ear molding blocks at left & right ends of lintel
        for es in (-1, 1):
            mb.add_box("granite", 0.34, 1.50, 0.38, xf @ Matrix.Translation((es * 2.18, -0.10, 3.84)))
        # Brick wall spandrel above lintel up to f1_top
        mb.add_box("brick", 4.45, 1.18, 0.52, xf @ Matrix.Translation((0, 0, 4.30)))
        # Brick corner piers flanking the 3-column opening
        mb.add_box("brick", 0.72, 1.20, f1_top - plinth_h, xf @ Matrix.Translation((-2.15, 0, (f1_top - plinth_h) * 0.5)))
        mb.add_box("brick", 0.72, 1.20, f1_top - plinth_h, xf @ Matrix.Translation((2.15, 0, (f1_top - plinth_h) * 0.5)))
        # Deep open curved loggia corridor behind the triple Ionic columns (12, 14, 25!):
        # Granite corridor floor, light-plaster ceiling, light-plaster inner wall with dark-brick wainscot & recessed sage inner door!
        mb.add_box("granite", 4.8, 3.2, plinth_h + 0.02, xf @ Matrix.Translation((0, 1.45, -plinth_h * 0.5 + 0.01)))
        mb.add_box("brick", 4.8, 3.8, 0.34, xf @ Matrix.Translation((0, 1.9, f1_top - plinth_h - 0.17)))
        mb.add_box("stucco", 4.5, 2.8, 0.12, xf @ Matrix.Translation((0, 1.35, f1_top - plinth_h - 0.38)))
        mb.add_box("stucco", 4.4, 0.20, f1_top - plinth_h - 0.40, xf @ Matrix.Translation((0, 2.38, (f1_top - plinth_h - 0.40) * 0.5)))
        mb.add_box("brick", 4.4, 0.24, 0.95, xf @ Matrix.Translation((0, 2.32, 0.475)))
        mb.add_sash_window(1.35, 2.55, xf @ Matrix.Translation((-side * 0.35, 2.26, 1.85)), cols=2, rows=3)

    # 3. 2F Central Projecting 3-Faceted Polygonal Bay Window (多角形凸窗, matching 15_restored_front_door_portico.jpg!)
    bay_z0 = 5.65
    bay_h = 3.55
    bay_y_base = -2.15
    # Polygonal footprint in XY (centered at X=0, jutting forward to Y=-4.25)
    bay_pts = [
        (-3.75, bay_y_base),
        (-2.68, -4.25),
        (2.68, -4.25),
        (3.75, bay_y_base),
    ]
    mb.add_prism_xy("stucco", bay_pts, bay_z0, bay_z0 + bay_h, Matrix.Identity(4))
    # Dense dark-brown Tudor half-timber frame posts, horizontal rails & upper transom frieze on front face
    front_y = -4.28
    mb.add_box("dark_wood", 5.52, 0.20, 0.22, Matrix.Translation((0, front_y, bay_z0 + 0.11)))
    mb.add_box("dark_wood", 5.52, 0.22, 0.22, Matrix.Translation((0, front_y, bay_z0 + 2.52)))  # transom bar
    mb.add_box("dark_wood", 5.68, 0.28, 0.30, Matrix.Translation((0, front_y - 0.04, bay_z0 + bay_h - 0.10)))  # bay cornice
    # 7 vertical timber mullions creating outer narrow white panels + paired central windows + upper transom grid
    for px in (-2.64, -1.96, -1.42, 0.0, 1.42, 1.96, 2.64):
        mb.add_box("dark_wood", 0.20, 0.20, bay_h, Matrix.Translation((px, front_y, bay_z0 + bay_h * 0.5)))
    # Two tall paired sage-green windows on front face of polygonal bay (2x3 panes each)
    for wx in (-0.71, 0.71):
        mb.add_sash_window(1.16, 2.26, Matrix.Translation((wx, front_y - 0.02, bay_z0 + 1.32)), cols=2, rows=3)
    # Angled side faces of polygonal bay with sage-green windows, timber mullions & upper transom panel
    for side in (-1, 1):
        p0 = Vector((side * 2.68, -4.25, 0))
        p1 = Vector((side * 3.75, bay_y_base, 0))
        mid = (p0 + p1) * 0.5
        dx, dy = p1.x - p0.x, p1.y - p0.y
        flen = math.hypot(dx, dy)
        out_dir = Vector((side * abs(dy), -abs(dx), 0.0)).normalized()
        fang = math.atan2(out_dir.y, out_dir.x) + math.pi * 0.5
        fxf = Matrix.Translation((mid.x, mid.y, bay_z0 + bay_h * 0.5)) @ Matrix.Rotation(fang, 4, "Z")
        mb.add_box("dark_wood", flen + 0.16, 0.20, 0.22, fxf @ Matrix.Translation((0, -0.06, -bay_h * 0.5 + 0.11)))
        mb.add_box("dark_wood", flen + 0.16, 0.22, 0.22, fxf @ Matrix.Translation((0, -0.06, 0.75)))
        mb.add_box("dark_wood", flen + 0.24, 0.28, 0.30, fxf @ Matrix.Translation((0, -0.08, bay_h * 0.5 - 0.10)))
        for sx_off in (-flen * 0.45, -flen * 0.28, flen * 0.28, flen * 0.45):
            mb.add_box("dark_wood", 0.18, 0.20, bay_h, fxf @ Matrix.Translation((sx_off, -0.06, 0.0)))
        mb.add_sash_window(flen * 0.52, 2.22, fxf @ Matrix.Translation((0, -0.08, -0.45)), cols=2, rows=3)

    # Low hipped oxidized-copper roof capping the polygonal bay window + crisp standing-seam ribs!
    bay_roof_pts_bot = [(-4.05, bay_y_base + 0.1), (-2.92, -4.58), (2.92, -4.58), (4.05, bay_y_base + 0.1)]
    bay_roof_pts_top = [(-2.35, bay_y_base + 0.1), (-1.72, -3.22), (1.72, -3.22), (2.35, bay_y_base + 0.1)]
    bm_cop = mb.bm("copper")
    rb = [bm_cop.verts.new(Vector((x, y, bay_z0 + bay_h))) for x, y in bay_roof_pts_bot]
    rt = [bm_cop.verts.new(Vector((x, y, bay_z0 + bay_h + 0.88))) for x, y in bay_roof_pts_top]
    bm_cop.faces.new(rt)
    for i in range(4):
        j = (i + 1) % 4
        bm_cop.faces.new([rb[i], rb[j], rt[j], rt[i]])
    # Standing-seam copper ribs along hip edges & front face
    for idx in range(4):
        p_b = Vector((bay_roof_pts_bot[idx][0], bay_roof_pts_bot[idx][1], bay_z0 + bay_h + 0.02))
        p_t = Vector((bay_roof_pts_top[idx][0], bay_roof_pts_top[idx][1], bay_z0 + bay_h + 0.90))
        dv = p_t - p_b
        mid_r = (p_b + p_t) * 0.5
        q = dv.normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
        mb.add_box("copper", 0.08, 0.08, dv.length, Matrix.Translation(mid_r) @ q)
    for rx_rib in (-1.45, -0.48, 0.48, 1.45):
        p_b = Vector((rx_rib * 1.35, -4.58, bay_z0 + bay_h + 0.02))
        p_t = Vector((rx_rib * 0.88, -3.22, bay_z0 + bay_h + 0.90))
        dv = p_t - p_b
        mid_r = (p_b + p_t) * 0.5
        q = dv.normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
        mb.add_box("copper", 0.055, 0.055, dv.length, Matrix.Translation(mid_r) @ q)
    # Dark copper crest molding along top of bay roof
    mb.add_box("copper", 3.55, 0.16, 0.12, Matrix.Translation((0.0, -3.22, bay_z0 + bay_h + 0.92)))

    # 4. 2F Central Wide English Half-Timbered Triangular Gable (behind bay window, Y = -2.15, matching 15_restored_front_door_portico.jpg!)
    gable_w = 13.8
    gable_base_z = 9.40
    gable_peak_z = 13.65
    gable_pts = [(-gable_w * 0.5, gable_base_z), (gable_w * 0.5, gable_base_z), (0.0, gable_peak_z)]
    mb.add_prism_xz("stucco", gable_pts, -2.25, -1.65, Matrix.Identity(4))
    # White stucco side panels flanking the bay window (Z = 5.65 .. 9.40)
    mb.add_box("stucco", gable_w, 0.60, 3.80, Matrix.Translation((0.0, -1.95, 7.52)))
    # Symmetric vertical dark-brown half-timber studs across the central gable (7 tall panels!)
    for sx in (-6.65, -4.95, -3.55, -2.15, -0.78, 0.78, 2.15, 3.55, 4.95, 6.65):
        top_z = gable_peak_z - (abs(sx) / (gable_w * 0.5)) * (gable_peak_z - gable_base_z)
        h_stud = max(0.4, top_z - 5.65)
        mb.add_box("dark_wood", 0.24, 0.22, h_stud, Matrix.Translation((sx, -2.30, 5.65 + h_stud * 0.5)))
    # Horizontal timber tie-beams + authentic projecting mini-gable hood bar near apex (15_restored_front_door_portico.jpg!)
    mb.add_box("dark_wood", gable_w + 0.2, 0.24, 0.26, Matrix.Translation((0.0, -2.30, 9.55)))
    # Projecting apex mini-hood shelf (Z = 12.45) + 4 projecting timber corbel brackets underneath it!
    mb.add_box("dark_wood", 4.35, 0.56, 0.22, Matrix.Translation((0.0, -2.46, 12.42)))
    mb.add_box("slate", 4.50, 0.62, 0.10, Matrix.Translation((0.0, -2.48, 12.56)))
    mb.add_box("dark_wood", 0.20, 0.22, 1.15, Matrix.Translation((0.0, -2.30, 13.02)))  # center apex king post
    for cbx in (-1.45, -0.52, 0.52, 1.45):
        mb.add_box("dark_wood", 0.16, 0.44, 0.42, Matrix.Translation((cbx, -2.42, 12.16)))
    # Two sculpted Baroque stone cartouche medallions flanking the bay window + arched timber trim under outer panels!
    for side in (-1, 1):
        mb.add_cartouche(Matrix.Translation((side * 5.80, -2.38, 7.95)), scale=1.08)
        # Subtle curved/stepped brick apron under outer stucco panel
        mb.add_box("brick", 1.55, 0.22, 0.55, Matrix.Translation((side * 5.80, -2.26, 5.95)))
        # Recessed brick-nook sage-green balcony door between central gable and guard tower (13 & 15!)
        mb.add_box("brick", 1.45, 0.65, 3.80, Matrix.Translation((side * 7.42, -1.85, 7.52)))
        mb.add_sash_window(0.92, 2.25, Matrix.Translation((side * 7.42, -2.18, 7.15)), cols=1, rows=3)
        mb.add_box("granite", 1.15, 0.26, 0.18, Matrix.Translation((side * 7.42, -2.22, 8.38)))

    # Central gable overhanging dark-timber bargeboards + slate roof behind gable (FIXED SIGN!)
    for side in (-1, 1):
        slope_len = math.hypot(gable_w * 0.5 + 0.55, gable_peak_z - gable_base_z)
        slope_ang = math.atan2(gable_peak_z - gable_base_z, gable_w * 0.5)
        mid_x = side * (gable_w * 0.25 + 0.15)
        mid_z = 0.5 * (gable_base_z + gable_peak_z) + 0.16
        bxf = Matrix.Translation((mid_x, -2.55, mid_z)) @ Matrix.Rotation(side * slope_ang, 4, "Y")
        mb.add_box("dark_wood", slope_len, 0.82, 0.28, bxf)
        mb.add_box("slate", slope_len + 0.18, 0.96, 0.16, bxf @ Matrix.Translation((0, 0, 0.18)))

    # Exposed timber eaves brackets under central gable overhang
    for side in (-1, 1):
        for frac in (0.18, 0.42, 0.66, 0.88):
            bx = side * (gable_w * 0.5 * frac)
            bz = gable_peak_z - frac * (gable_peak_z - gable_base_z) - 0.12
            mb.add_box("dark_wood", 0.16, 0.68, 0.28, Matrix.Translation((bx, -2.52, bz)))

    # Main central gabled roof shell (open gable end so white stucco & half-timbering shine cleanly!)
    # Runs back to Y = +3.5 so it intersects cleanly into the main mitered V-ridge roof!
    mb.add_gabled_roof_y("slate", gable_w + 1.1, 6.2, 4.25, Matrix.Translation((0.0, 0.65, gable_base_z + 0.05)))
    # Copper ridge flashing & finial on central peak
    mb.add_box("copper", 0.30, 6.4, 0.24, Matrix.Translation((0.0, 0.65, gable_base_z + 4.35)))
    mb.add_cyl("copper", 0.10, 0.03, 1.35, 8, Matrix.Translation((0.0, -2.25, gable_base_z + 4.95)))

    # 5. Twin Symmetrical Flanking Guard Towers (左右對稱衛塔, X = ±9.35, Y = -2.45, matching 13 & 23!)
    for side in (-1, 1):
        tx = side * 9.35
        ty = -2.45
        tw = 4.65
        td = 4.65
        # Subtle outward splay (~12°) matching real corner geometry
        t_rot = Matrix.Rotation(side * math.radians(12.0), 4, "Z")
        txf = Matrix.Translation((tx, ty, 0.0)) @ t_rot

        # Granite plinth + projecting beveled water-table cap
        mb.add_box("granite", tw + 0.30, td + 0.30, plinth_h, txf @ Matrix.Translation((0, 0, plinth_h * 0.5)))
        mb.add_box("granite", tw + 0.42, td + 0.42, 0.14, txf @ Matrix.Translation((0, 0, plinth_h - 0.05)))
        # 1F & lower-2F red-brick tower shaft (Z = plinth_h .. 9.65)
        shaft_h = 9.65 - plinth_h
        mb.add_box("brick", tw, td, shaft_h, txf @ Matrix.Translation((0, 0, plinth_h + shaft_h * 0.5)))
        # Projecting red-brick corner piers on front face framing the recessed window bay (13_restored_2024_feb.jpg!)
        for ps in (-1, 1):
            mb.add_box("brick", 0.92, 0.18, shaft_h, txf @ Matrix.Translation((ps * (tw * 0.5 - 0.46), -td * 0.5 - 0.07, plinth_h + shaft_h * 0.5)))

        # 1F Small semicircular arched sage-green window + molded stone sill + WIDE Baroque garland swag cartouche!
        mb.add_box("granite", 1.88, 0.30, 0.20, txf @ Matrix.Translation((0, -td * 0.5 - 0.08, 1.84)))
        mb.add_arched_window(1.42, 1.75, txf @ Matrix.Translation((0, -td * 0.5 - 0.02, 2.82)))
        # Wide horizontal Baroque stone shield + twin draped swag garlands under projecting 2F stone sill (13 & 23!)
        swag_xf = txf @ Matrix.Translation((0, -td * 0.5 - 0.10, 4.46))
        mb.add_cartouche(swag_xf, scale=0.72)
        for gs in (-1, 1):
            mb.add_box("granite", 0.72, 0.18, 0.36, swag_xf @ Matrix.Translation((gs * 0.62, 0.0, 0.14)) @ Matrix.Rotation(gs * math.radians(-18.0), 4, "Y"))
            mb.add_cyl("granite", 0.16, 0.16, 0.20, 10, swag_xf @ Matrix.Translation((gs * 0.94, 0.0, 0.26)) @ Matrix.Rotation(math.pi * 0.5, 4, "X"))
        # Projecting granite sill ledge supporting the 2F tall window frame
        mb.add_box("granite", 2.75, 0.36, 0.22, txf @ Matrix.Translation((0, -td * 0.5 - 0.10, 4.98)))

        # 2F Tall paired vertical sage-green windows + 2-panel white stucco spandrels ABOVE & BELOW (13_restored_2024_feb.jpg!)
        mb.add_box("stucco", 2.42, 0.14, 0.74, txf @ Matrix.Translation((0, -td * 0.5 - 0.02, 5.48)))
        mb.add_box("stucco", 2.42, 0.14, 0.96, txf @ Matrix.Translation((0, -td * 0.5 - 0.02, 9.14)))
        # Dark-timber surround frame
        mb.add_box("dark_wood", 2.58, 0.22, 0.18, txf @ Matrix.Translation((0, -td * 0.5 - 0.06, 9.60)))
        mb.add_box("dark_wood", 2.58, 0.22, 0.18, txf @ Matrix.Translation((0, -td * 0.5 - 0.06, 8.66)))
        mb.add_box("dark_wood", 2.58, 0.22, 0.16, txf @ Matrix.Translation((0, -td * 0.5 - 0.06, 5.86)))
        mb.add_box("dark_wood", 2.58, 0.22, 0.18, txf @ Matrix.Translation((0, -td * 0.5 - 0.06, 5.10)))
        for sx in (-1.20, 0.0, 1.20):
            mb.add_box("dark_wood", 0.18, 0.22, 4.60, txf @ Matrix.Translation((sx, -td * 0.5 - 0.06, 7.34)))
        # Paired tall sage-green windows sitting proudly in front of brick wall (Z = 5.92 .. 8.60)
        for wx in (-0.59, 0.59):
            mb.add_sash_window(0.98, 2.66, txf @ Matrix.Translation((wx, -td * 0.5 - 0.08, 7.26)), cols=2, rows=3)

        # Inner side wall (facing central gable): upper white stucco panels + stone sill ledge (visible in 15_restored_front_door_portico.jpg!)
        in_ang = -side * math.pi * 0.5
        in_xf = txf @ Matrix.Rotation(in_ang, 4, "Z")
        mb.add_box("granite", 2.85, 0.34, 0.20, in_xf @ Matrix.Translation((0, -td * 0.5 - 0.08, 8.20)))
        mb.add_box("stucco", 2.65, 0.14, 1.35, in_xf @ Matrix.Translation((0, -td * 0.5 - 0.02, 8.95)))
        mb.add_box("dark_wood", 2.75, 0.20, 0.16, in_xf @ Matrix.Translation((0, -td * 0.5 - 0.05, 8.30)))
        for isx in (-1.28, 0.0, 1.28):
            mb.add_box("dark_wood", 0.18, 0.20, 1.40, in_xf @ Matrix.Translation((isx, -td * 0.5 - 0.05, 8.95)))

        # Upper Attic Half-Timbered Clerestory Tier (Z = 9.65 .. raking Jerkinhead roof soffit, ZERO gap!)
        # Authentic Clipped-Gable / Jerkinhead (半寄棟切妻) roof profile matching 12, 14, 25 & sat_z19_roof.png!
        ov_x = 0.72
        x_eave = tw * 0.5 + ov_x        # 3.045 m
        y_front_eave = -td * 0.5 - 0.75 # -3.075 m
        y_back_roof = 7.50              # extends straight back seamlessly into main V-roof slope!
        z_eave = 11.75
        z_ridge = 13.65
        slope_r = (z_ridge - z_eave) / x_eave  # 0.6240
        x_clip = 1.05
        z_clip = z_ridge - x_clip * slope_r    # 12.995 m
        y_apex = -1.75

        # Clipped-gable 3F attic stucco wall rising snugly up under the raking Jerkinhead roof!
        hw_in = tw * 0.5 - 0.06
        hd_in = td * 0.5 - 0.06
        z_wall_side = z_ridge - hw_in * slope_r - 0.08  # ~12.16 m
        z_wall_top = z_clip - 0.08                      # ~12.91 m
        attic_pts_xz = [
            (-hw_in, 9.65),
            (hw_in, 9.65),
            (hw_in, z_wall_side),
            (x_clip, z_wall_top),
            (-x_clip, z_wall_top),
            (-hw_in, z_wall_side),
        ]
        mb.add_prism_xz("stucco", attic_pts_xz, -hd_in, hd_in, txf)

        # Front face half-timbering & clerestory windows (rising cleanly to raking eaves!)
        fy_f = -td * 0.5 + 0.02
        mb.add_box("dark_wood", tw, 0.20, 0.22, txf @ Matrix.Translation((0, fy_f, 9.76)))
        mb.add_box("dark_wood", tw - 0.10, 0.20, 0.20, txf @ Matrix.Translation((0, fy_f, 11.98)))
        mb.add_box("dark_wood", x_clip * 2.0 + 0.16, 0.22, 0.22, txf @ Matrix.Translation((0, fy_f, z_wall_top - 0.06)))
        for px in (-2.18, -1.08, 0.0, 1.08, 2.18):
            stud_top = min(z_wall_top, z_ridge - abs(px) * slope_r - 0.06)
            stud_h = max(0.5, stud_top - 9.65)
            mb.add_box("dark_wood", 0.20, 0.20, stud_h, txf @ Matrix.Translation((px, fy_f, 9.65 + stud_h * 0.5)))
        # Raking timber barge plates along front gable slopes
        for rs in (-1, 1):
            p0 = txf @ Vector((rs * hw_in, fy_f, z_wall_side))
            p1 = txf @ Vector((rs * x_clip, fy_f, z_wall_top))
            mb.add_beam("dark_wood", p0, p1, 0.22, 0.22)
        for wx in (-0.54, 0.54):
            mb.add_sash_window(0.86, 1.48, txf @ Matrix.Translation((wx, fy_f - 0.02, 11.12)), cols=2, rows=2)

        # Left & Right flank faces half-timbering & clerestory windows
        for face_ang in (math.pi * 0.5, -math.pi * 0.5):
            fxf = txf @ Matrix.Translation((0, 0, 9.65)) @ Matrix.Rotation(face_ang, 4, "Z")
            fy = -td * 0.5 + 0.02
            flank_h = z_wall_side - 9.65
            mb.add_box("dark_wood", td, 0.20, 0.22, fxf @ Matrix.Translation((0, fy, 0.11)))
            mb.add_box("dark_wood", td, 0.20, 0.22, fxf @ Matrix.Translation((0, fy, flank_h - 0.11)))
            for px in (-2.18, -1.08, 0.0, 1.08, 2.18):
                mb.add_box("dark_wood", 0.20, 0.20, flank_h, fxf @ Matrix.Translation((px, fy, flank_h * 0.5)))
            for wx in (-0.54, 0.54):
                mb.add_sash_window(0.86, 1.32, fxf @ Matrix.Translation((wx, fy - 0.02, 1.42)), cols=2, rows=2)

        # Watertight Clipped-Gable / Jerkinhead Natural Slate Roof Shell (NO pyramidal cap, NO needle spire!)
        p_apex = txf @ Vector((0.0, y_apex, z_ridge))
        p_ridge_back = txf @ Vector((0.0, y_back_roof, z_ridge))
        p_clip_l = txf @ Vector((-x_clip, y_front_eave, z_clip))
        p_clip_r = txf @ Vector((x_clip, y_front_eave, z_clip))
        p_eave_fl = txf @ Vector((-x_eave, y_front_eave, z_eave))
        p_eave_fr = txf @ Vector((x_eave, y_front_eave, z_eave))
        p_eave_bl = txf @ Vector((-x_eave, y_back_roof, z_eave))
        p_eave_br = txf @ Vector((x_eave, y_back_roof, z_eave))

        # Left roof slope (5 coplanar vertices), Right roof slope (5 coplanar vertices), Front clipped hip triangle
        mb.add_quad_sheet("slate", [p_apex, p_ridge_back, p_eave_bl, p_eave_fl, p_clip_l], thick=0.22)
        mb.add_quad_sheet("slate", [p_apex, p_clip_r, p_eave_fr, p_eave_br, p_ridge_back], thick=0.22)
        mb.add_quad_sheet("slate", [p_apex, p_clip_l, p_clip_r], thick=0.22)

        # Light-stucco overhanging soffit underside directly under the front & side roof eaves (14_restored_main_exterior.jpg!)
        soff_dz = Vector((0.0, 0.0, -0.14))
        p_s_fl = txf @ Vector((-x_eave + 0.06, y_front_eave + 0.06, z_eave)) + soff_dz
        p_s_fr = txf @ Vector((x_eave - 0.06, y_front_eave + 0.06, z_eave)) + soff_dz
        p_s_cl = txf @ Vector((-x_clip, y_front_eave + 0.06, z_clip)) + soff_dz
        p_s_cr = txf @ Vector((x_clip, y_front_eave + 0.06, z_clip)) + soff_dz
        p_s_wl = txf @ Vector((-hw_in, -hd_in, z_wall_side + 0.06)) + soff_dz
        p_s_wr = txf @ Vector((hw_in, -hd_in, z_wall_side + 0.06)) + soff_dz
        p_s_wcl = txf @ Vector((-x_clip, -hd_in, z_clip)) + soff_dz
        p_s_wcr = txf @ Vector((x_clip, -hd_in, z_clip)) + soff_dz
        mb.add_quad_sheet("stucco", [p_s_cl, p_s_cr, p_s_wcr, p_s_wcl], thick=0.06)
        mb.add_quad_sheet("stucco", [p_s_fl, p_s_cl, p_s_wcl, p_s_wl], thick=0.06)
        mb.add_quad_sheet("stucco", [p_s_cr, p_s_fr, p_s_wr, p_s_wcr], thick=0.06)
        # Side eave light-stucco soffits
        for rs in (-1, 1):
            p_sf0 = txf @ Vector((rs * (x_eave - 0.06), y_front_eave + 0.06, z_eave)) + soff_dz
            p_sf1 = txf @ Vector((rs * (x_eave - 0.06), hd_in + 0.6, z_eave)) + soff_dz
            p_sw1 = txf @ Vector((rs * hw_in, hd_in + 0.6, z_wall_side + 0.06)) + soff_dz
            p_sw0 = txf @ Vector((rs * hw_in, -hd_in, z_wall_side + 0.06)) + soff_dz
            mb.add_quad_sheet("stucco", [p_sf0, p_sf1, p_sw1, p_sw0], thick=0.06)

        # Dark-wood fascia trim along front clipped edge, front raking edges, and side eaves
        mb.add_beam("dark_wood", p_clip_l + Vector((0, 0, -0.06)), p_clip_r + Vector((0, 0, -0.06)), 0.16, 0.24)
        mb.add_beam("dark_wood", p_eave_fl + Vector((0, 0, -0.06)), p_clip_l + Vector((0, 0, -0.06)), 0.16, 0.24)
        mb.add_beam("dark_wood", p_clip_r + Vector((0, 0, -0.06)), p_eave_fr + Vector((0, 0, -0.06)), 0.16, 0.24)
        mb.add_beam("dark_wood", p_eave_fl + Vector((0, 0, -0.06)), p_eave_bl + Vector((0, 0, -0.06)), 0.16, 0.24)
        mb.add_beam("dark_wood", p_eave_fr + Vector((0, 0, -0.06)), p_eave_br + Vector((0, 0, -0.06)), 0.16, 0.24)

        # Deep stepped dark-wood timber eave brackets underneath the front & side soffits (14_restored_main_exterior.jpg!)
        for bx in (-1.02, -0.34, 0.34, 1.02):
            bz_top = z_clip - 0.22
            # Upper projecting bracket arm + lower stepped knee brace
            mb.add_box("dark_wood", 0.16, 0.76, 0.20, txf @ Matrix.Translation((bx, -td * 0.5 - 0.36, bz_top)))
            mb.add_box("dark_wood", 0.16, 0.42, 0.26, txf @ Matrix.Translation((bx, -td * 0.5 - 0.19, bz_top - 0.22)))
        for rs in (-1, 1):
            for bx_abs in (1.70, 2.30):
                bz_top = z_ridge - bx_abs * slope_r - 0.22
                mb.add_box("dark_wood", 0.16, 0.72, 0.20, txf @ Matrix.Translation((rs * bx_abs, -td * 0.5 - 0.34, bz_top)))
                mb.add_box("dark_wood", 0.16, 0.38, 0.24, txf @ Matrix.Translation((rs * bx_abs, -td * 0.5 - 0.17, bz_top - 0.20)))
            # Side flank eave brackets along Y
            for by in (-2.10, -0.85, 0.45, 1.75):
                mb.add_box("dark_wood", 0.74, 0.16, 0.20, txf @ Matrix.Translation((rs * (tw * 0.5 + 0.35), by, z_eave + 0.08)))
                mb.add_box("dark_wood", 0.40, 0.16, 0.24, txf @ Matrix.Translation((rs * (tw * 0.5 + 0.18), by, z_eave - 0.14)))

        # Copper ridge cap (extending straight back into main V-roof!) & front clipped hip flashings
        mb.add_beam("copper", p_apex + Vector((0, 0, 0.12)), p_ridge_back + Vector((0, 0, 0.12)), 0.22, 0.16)
        mb.add_beam("copper", p_apex + Vector((0, 0, 0.10)), p_clip_l + Vector((0, 0, 0.10)), 0.15, 0.14)
        mb.add_beam("copper", p_apex + Vector((0, 0, 0.10)), p_clip_r + Vector((0, 0, 0.10)), 0.15, 0.14)


def build_wing(mb: MeshBuilder, side: int):
    """
    Build one main L-wing (side = +1 for NE Wing along Yanping N. Rd, side = -1 for SW Wing along Zhongxiao W. Rd).
    Both wing axes originate at (0.0, RIDGE_Y0) and splay by ±0.46 rad (~26.4°, ~127.3° obtuse L-plan),
    matching 41_pre_renovation_2005.jpg & 23_exterior_angle_0197.jpg!
      - 6 authentic semicircular arcade bays per wing (x_local from x_start to x_end)
      - Exact watertight mitered V-ridge roof meeting cleanly at (0.0, RIDGE_Y0, ridge_z)
      - Asymmetric ends: NE wing (+1) has projecting half-timbered gable end pavilion;
        SW wing (-1) terminates in an authentic hipped slate roof + brick end pier!
    """
    ang_abs = 0.46  # ~26.36° -> ~127.3° obtuse L-plan matching aerial photos
    ang = side * ang_abs
    ridge_y0 = 3.20
    x_start = 9.20
    n_bays = 6
    bay_w = 4.85
    wing_len = n_bays * bay_w  # 29.10 m
    x_end = x_start + wing_len  # 38.30 m
    wing_d = 12.6
    plinth_h = 0.85
    rear_plinth_h = 1.05  # Tall 1.05m courtyard granite plinth (34_detail_1f_arcade.jpg!)
    f1_top = 5.45
    f2_top = 10.35

    w_rot = Matrix.Rotation(ang, 4, "Z")
    w_xf = Matrix.Translation((0.0, ridge_y0, 0.0)) @ w_rot

    x_dir = float(side)
    # Center of the 6-bay arcade section along local X
    cx_mid = x_dir * (x_start + wing_len * 0.5)
    # Inner core extends slightly inward to x_local = 5.2 so it bonds seamlessly into central hall
    core_x0 = 5.2
    core_len = x_end - core_x0
    cx_core = x_dir * (core_x0 + core_len * 0.5)

    # 1. Continuous Unbroken Granite Plinth (0.85m front street side, 1.05m rear courtyard side!)
    mb.add_box("granite", core_len + 0.4, wing_d + 0.4, plinth_h, w_xf @ Matrix.Translation((cx_core, 0.0, plinth_h * 0.5)))
    mb.add_box("granite", wing_len + 0.6, wing_d + 0.56, 0.12, w_xf @ Matrix.Translation((cx_mid, 0.0, plinth_h - 0.04)))
    # Stepped tall 1.05m rear courtyard plinth + crisp projecting granite coping lip (34_detail_1f_arcade.jpg!)
    mb.add_box("granite", wing_len + 0.6, 3.10, rear_plinth_h, w_xf @ Matrix.Translation((cx_mid, wing_d * 0.5 - 1.35, rear_plinth_h * 0.5)))
    mb.add_box("granite", wing_len + 0.72, 3.30, 0.12, w_xf @ Matrix.Translation((cx_mid, wing_d * 0.5 - 1.35, rear_plinth_h - 0.04)))

    # 2. Inner Core Structural Building (recessed behind BOTH ~2.2m deep walkable gallery corridors!)
    core_d = wing_d - 5.6  # 7.0m core -> leaves TRUE ~2.2m deep open front & rear walkable gallery corridors!
    mb.add_box("brick", core_len, core_d, f1_top - plinth_h, w_xf @ Matrix.Translation((cx_core, 0.0, plinth_h + (f1_top - plinth_h) * 0.5)))
    mb.add_box("brick", core_len, core_d, f2_top - f1_top, w_xf @ Matrix.Translation((cx_core, 0.0, f1_top + (f2_top - f1_top) * 0.5)))

    # Floor slab separating 1F & 2F + continuous granite stringcourse directly above rear arch crowns (34_detail_1f_arcade.jpg!)
    mb.add_box("granite", wing_len + 0.4, wing_d + 0.42, 0.38, w_xf @ Matrix.Translation((cx_mid, 0.0, f1_top)))
    # Plastered (light stucco) open gallery corridor ceilings on BOTH front & rear 1F arcades!
    mb.add_box("stucco", wing_len + 0.2, 2.55, 0.12, w_xf @ Matrix.Translation((cx_mid, -wing_d * 0.5 + 1.55, f1_top - 0.22)))
    mb.add_box("stucco", wing_len + 0.2, 2.55, 0.12, w_xf @ Matrix.Translation((cx_mid, wing_d * 0.5 - 1.55, f1_top - 0.22)))
    mb.add_box("dark_wood", wing_len + 0.6, wing_d + 0.9, 0.35, w_xf @ Matrix.Translation((cx_mid, 0.0, f2_top)))

    # 3. Street-Facing Front Facade (Y = -wing_d/2):
    #    - 1F: 6 Broad Semicircular Red-Brick Arcade Bays opening into TRUE ~2.2m deep walkable gallery
    #    - 2F: Paneled Granite Balustrade + Paired Classical Stone Columns + Ribbed Awning Eave
    front_y = -wing_d * 0.5 + 0.44
    rear_y = wing_d * 0.5 - 0.44

    for i in range(n_bays):
        bx = x_dir * (x_start + (i + 0.5) * bay_w)
        pier_x = x_dir * (x_start + i * bay_w)
        # 1F Front Broad Semicircular Red-Brick Arch Bay (2-step recessed archivolt, authentic broad proportions!)
        # arch_w=3.32m outer / 3.14m inner, spring_z=1.62m -> crown at 3.28m above plinth, crisp 1.32m brick spandrel!
        mb.add_arch_bay(
            "brick", bay_w + 0.02, f1_top - plinth_h, 0.40,
            3.32, 1.62,
            w_xf @ Matrix.Translation((bx, front_y - 0.22, plinth_h)),
            segs=20,
        )
        mb.add_arch_bay(
            "brick", bay_w + 0.02, f1_top - plinth_h, 0.48,
            3.14, 1.62,
            w_xf @ Matrix.Translation((bx, front_y + 0.20, plinth_h)),
            segs=20,
        )
        # Distinct beveled granite pier base (~0.35m tall) cleanly supporting every front arcade pier (23_exterior_angle_0197.jpg!)
        mb.add_box("granite", 1.58, 1.02, 0.26, w_xf @ Matrix.Translation((pier_x, front_y, plinth_h + 0.13)))
        mb.add_box("granite", 1.52, 0.96, 0.09, w_xf @ Matrix.Translation((pier_x, front_y, plinth_h + 0.305)))
        # Inner 1F recessed sage-green tall multi-pane window/door inside deep shaded gallery + granite sill
        mb.add_sash_window(1.55, 2.55, w_xf @ Matrix.Translation((bx, -core_d * 0.5 - 0.04, plinth_h + 1.92)), cols=2, rows=3)
        mb.add_box("granite", 1.85, 0.26, 0.16, w_xf @ Matrix.Translation((bx, -core_d * 0.5 - 0.08, plinth_h + 0.58)))

        # 2F Front True 3D 3-Panel Recessed Granite Balustrade (matching 23_exterior_angle_0197.jpg!)
        bal_w = bay_w - 0.90
        bal_xf = w_xf @ Matrix.Translation((bx, front_y - 0.02, f1_top + 0.20))
        # Backing stone slab
        mb.add_box("granite", bal_w, 0.20, 0.96, bal_xf @ Matrix.Translation((0, 0.06, 0.48)))
        # Top coping rail + bottom plinth rail
        mb.add_box("granite", bal_w + 0.14, 0.42, 0.16, bal_xf @ Matrix.Translation((0, -0.04, 1.00)))
        mb.add_box("granite", bal_w + 0.06, 0.34, 0.14, bal_xf @ Matrix.Translation((0, -0.04, 0.07)))
        # 4 vertical stone stiles creating 3 deeply recessed rectangular panels!
        for st_idx in range(4):
            st_x = -bal_w * 0.5 + 0.12 + st_idx * ((bal_w - 0.24) / 3.0)
            mb.add_box("granite", 0.22, 0.24, 0.88, bal_xf @ Matrix.Translation((st_x, -0.05, 0.50)))
        # Inner raised shadow bevel inside each of the 3 panels
        for p_idx in range(3):
            p_x = -bal_w * 0.5 + (p_idx + 0.5) * (bal_w / 3.0)
            mb.add_box("granite", (bal_w / 3.0) - 0.42, 0.08, 0.46, bal_xf @ Matrix.Translation((p_x, -0.04, 0.50)))

        # Brick pier at bay boundary + stone cap
        mb.add_box("brick", 0.90, 0.88, 1.15, w_xf @ Matrix.Translation((pier_x, front_y, f1_top + 0.75)))
        mb.add_box("granite", 1.04, 1.00, 0.18, w_xf @ Matrix.Translation((pier_x, front_y, f1_top + 1.38)))
        # Paired (Twin!) Classical Ionic Stone Columns rising from the 2F pier!
        for c_off in (-0.24, 0.24):
            mb.add_classical_column(0.17, 3.25, w_xf @ Matrix.Translation((pier_x + c_off, front_y - 0.04, f1_top + 1.46)), ionic_volutes=True)
        # Street-side copper downspout with plinth elbow at every 2nd pier (23_exterior_angle_0197.jpg!)
        if i in (1, 3, 5):
            dp_x = pier_x + x_dir * 0.48
            mb.add_cyl("copper", 0.065, 0.065, f2_top - plinth_h - 0.15, 8,
                       w_xf @ Matrix.Translation((dp_x, front_y - 0.48, plinth_h + 0.15 + (f2_top - plinth_h - 0.15) * 0.5)))
            mb.add_beam("copper",
                        w_xf @ Vector((dp_x, front_y - 0.48, plinth_h + 0.18)),
                        w_xf @ Vector((dp_x, front_y - 0.68, plinth_h - 0.12)), 0.13, 0.13)
            mb.add_cyl("iron", 0.075, 0.080, plinth_h - 0.10, 8,
                       w_xf @ Matrix.Translation((dp_x, front_y - 0.68, (plinth_h - 0.10) * 0.5)))

        # Inner 2F recessed sage-green French door / window behind colonnade
        mb.add_sash_window(1.65, 2.85, w_xf @ Matrix.Translation((bx, -core_d * 0.5 - 0.05, f1_top + 2.15)), cols=2, rows=4)

        # 1F Rear Courtyard 2-Step Recessed Red-Brick Semicircular Arcade + Beveled Granite Pier Base (34_detail_1f_arcade.jpg!)
        # Tall 1.05m plinth + broad semicircular arches (3.28m / 3.10m, spring_z=1.72m -> crown at 4.41m, crisp 0.85m brick spandrel!)
        mb.add_arch_bay(
            "brick", bay_w + 0.02, f1_top - rear_plinth_h - 0.18, 0.40,
            3.28, 1.72,
            w_xf @ Matrix.Translation((bx, rear_y + 0.22, rear_plinth_h)),
            segs=20,
        )
        mb.add_arch_bay(
            "brick", bay_w + 0.02, f1_top - rear_plinth_h - 0.18, 0.48,
            3.10, 1.72,
            w_xf @ Matrix.Translation((bx, rear_y - 0.20, rear_plinth_h)),
            segs=20,
        )
        # Distinct beveled granite pier base (~0.38m tall) under every rear arcade pier (34_detail_1f_arcade.jpg!)
        mb.add_box("granite", 1.62, 1.02, 0.28, w_xf @ Matrix.Translation((pier_x, rear_y, rear_plinth_h + 0.14)))
        mb.add_box("granite", 1.56, 0.96, 0.10, w_xf @ Matrix.Translation((pier_x, rear_y, rear_plinth_h + 0.33)))
        # Alternating pale-teal (#86B8B8) double paneled doors with upper transoms & sage-green tall windows with granite sills!
        if i % 2 == 0:
            # Pale-teal double paneled door + glazed upper panes + glazed transom (34_detail_1f_arcade.jpg!)
            mb.add_sash_window(1.48, 0.62, w_xf @ Matrix.Translation((bx, core_d * 0.5 + 0.05, rear_plinth_h + 3.02)) @ Matrix.Rotation(math.pi, 4, "Z"), cols=2, rows=1, frame_mat="pale_teal")
            mb.add_sash_window(1.48, 1.48, w_xf @ Matrix.Translation((bx, core_d * 0.5 + 0.05, rear_plinth_h + 1.92)) @ Matrix.Rotation(math.pi, 4, "Z"), cols=2, rows=3, frame_mat="pale_teal")
            mb.add_box("pale_teal", 1.48, 0.14, 1.18, w_xf @ Matrix.Translation((bx, core_d * 0.5 + 0.07, rear_plinth_h + 0.60)))
            mb.add_box("dark_wood", 0.04, 0.16, 2.66, w_xf @ Matrix.Translation((bx, core_d * 0.5 + 0.08, rear_plinth_h + 1.33)))
            mb.add_box("granite", 1.72, 0.22, 0.16, w_xf @ Matrix.Translation((bx, core_d * 0.5 + 0.06, rear_plinth_h + 3.42)))
        else:
            # Sage-green tall multi-pane window + projecting granite sill (34_detail_1f_arcade.jpg!)
            mb.add_sash_window(1.52, 2.38, w_xf @ Matrix.Translation((bx, core_d * 0.5 + 0.05, rear_plinth_h + 2.02)) @ Matrix.Rotation(math.pi, 4, "Z"), cols=2, rows=3, frame_mat="sage")
            mb.add_box("granite", 1.82, 0.28, 0.20, w_xf @ Matrix.Translation((bx, core_d * 0.5 + 0.08, rear_plinth_h + 0.72)))
            mb.add_box("granite", 1.76, 0.22, 0.16, w_xf @ Matrix.Translation((bx, core_d * 0.5 + 0.06, rear_plinth_h + 3.30)))

        # 2F Rear Courtyard TRUE 3D Overlapping Horizontal Hinoki Clapboard (雨淋板, matching 33 & 34!)
        mb.add_box("clapboard", bay_w + 0.02, 0.36, 1.38, w_xf @ Matrix.Translation((bx, rear_y - 0.04, f1_top + 0.88)))
        for plank_i in range(6):
            pz = f1_top + 0.32 + plank_i * 0.21
            pxf = w_xf @ Matrix.Translation((bx, rear_y + 0.18, pz)) @ Matrix.Rotation(math.radians(8.5), 4, "X")
            mb.add_box("clapboard", bay_w + 0.02, 0.06, 0.23, pxf)
        # Upper hinoki fascia band above 2F rear windows + exposed rear wooden rafter tails
        mb.add_box("clapboard", bay_w + 0.02, 0.42, 0.62, w_xf @ Matrix.Translation((bx, rear_y, f2_top - 0.32)))
        for rf_r in (-1.6, 0.0, 1.6):
            mb.add_box("dark_wood", 0.12, 0.65, 0.18, w_xf @ Matrix.Translation((bx + rf_r, rear_y + 0.42, f2_top - 0.10)))
        # Continuous 3-Section Multi-Pane Sage-Green Windows + Distinct Upper Transom Bar (34_detail_1f_arcade.jpg!)
        sub_w = (bay_w - 0.52) / 3.0
        for sw_i in range(3):
            swx = bx + (-1 + sw_i) * (sub_w + 0.08)
            # Lower main 3x2 sash
            mb.add_sash_window(
                sub_w - 0.04, 1.72,
                w_xf @ Matrix.Translation((swx, rear_y + 0.16, f1_top + 2.45)) @ Matrix.Rotation(math.pi, 4, "Z"),
                cols=3, rows=2,
            )
            # Upper 3x1 transom vent sash
            mb.add_sash_window(
                sub_w - 0.04, 0.56,
                w_xf @ Matrix.Translation((swx, rear_y + 0.16, f1_top + 3.68)) @ Matrix.Rotation(math.pi, 4, "Z"),
                cols=3, rows=1,
            )
        # Bold horizontal transom beam + vertical timber bay mullions
        mb.add_box("sage", bay_w - 0.24, 0.18, 0.12, w_xf @ Matrix.Translation((bx, rear_y + 0.22, f1_top + 3.35)))
        mb.add_box("clapboard", 0.20, 0.26, 2.65, w_xf @ Matrix.Translation((pier_x, rear_y + 0.18, f1_top + 2.75)))
        # Copper downspout with flared hopper head + authentic plinth elbow stepping over 1.05m granite plinth (34_detail_1f_arcade.jpg!)
        mb.add_cyl("copper", 0.072, 0.072, f2_top - rear_plinth_h - 0.18, 10,
                   w_xf @ Matrix.Translation((pier_x, rear_y + 0.50, rear_plinth_h + 0.18 + (f2_top - rear_plinth_h - 0.18) * 0.5)))
        mb.add_box("copper", 0.30, 0.26, 0.32, w_xf @ Matrix.Translation((pier_x, rear_y + 0.50, f2_top - 0.18)))
        mb.add_beam("copper",
                    w_xf @ Vector((pier_x, rear_y + 0.50, rear_plinth_h + 0.20)),
                    w_xf @ Vector((pier_x, rear_y + 0.72, rear_plinth_h - 0.14)), 0.14, 0.14)
        mb.add_cyl("iron", 0.082, 0.088, rear_plinth_h - 0.12, 10,
                   w_xf @ Matrix.Translation((pier_x, rear_y + 0.72, (rear_plinth_h - 0.12) * 0.5)))

    # End pier at outer boundary of Bay 5 (x_end) — both front & rear beveled granite pier bases!
    end_pier_x = x_dir * x_end
    mb.add_box("granite", 1.48, 1.12, 0.26, w_xf @ Matrix.Translation((end_pier_x, front_y, plinth_h + 0.13)))
    mb.add_box("granite", 1.42, 1.06, 0.09, w_xf @ Matrix.Translation((end_pier_x, front_y, plinth_h + 0.305)))
    mb.add_box("granite", 1.48, 1.12, 0.28, w_xf @ Matrix.Translation((end_pier_x, rear_y, rear_plinth_h + 0.14)))
    mb.add_box("granite", 1.42, 1.06, 0.10, w_xf @ Matrix.Translation((end_pier_x, rear_y, rear_plinth_h + 0.33)))
    mb.add_box("brick", 1.15, 1.04, f1_top - plinth_h, w_xf @ Matrix.Translation((end_pier_x, front_y, plinth_h + (f1_top - plinth_h) * 0.5)))
    mb.add_box("brick", 1.15, 1.04, f1_top - rear_plinth_h - 0.18, w_xf @ Matrix.Translation((end_pier_x, rear_y, rear_plinth_h + (f1_top - rear_plinth_h - 0.18) * 0.5)))
    mb.add_box("brick", 1.15, 1.10, 1.15, w_xf @ Matrix.Translation((end_pier_x, front_y, f1_top + 0.75)))
    mb.add_box("granite", 1.25, 1.20, 0.18, w_xf @ Matrix.Translation((end_pier_x, front_y, f1_top + 1.38)))
    for c_off in (-0.24, 0.24):
        mb.add_classical_column(0.17, 3.25, w_xf @ Matrix.Translation((end_pier_x + c_off, front_y - 0.04, f1_top + 1.46)), ionic_volutes=True)

    # 4. Street-Facing 2F Sloped Ribbed Standing-Seam Rain-Awning Skirt + Exposed Timber Rafter Tails (23 & 28!)
    awning_xf = w_xf @ Matrix.Translation((cx_mid, -wing_d * 0.5 - 0.55, f2_top - 0.35)) @ Matrix.Rotation(math.radians(-24.0), 4, "X")
    mb.add_box("copper", wing_len + 0.8, 1.55, 0.10, awning_xf)
    # Standing-seam ribs along the copper rain-awning every 0.75m
    n_ribs = int(wing_len / 0.75)
    for r_i in range(n_ribs + 1):
        rx = x_dir * (x_start + r_i * (wing_len / n_ribs))
        r_xf = w_xf @ Matrix.Translation((rx, -wing_d * 0.5 - 0.55, f2_top - 0.30)) @ Matrix.Rotation(math.radians(-24.0), 4, "X")
        mb.add_box("copper", 0.055, 1.58, 0.07, r_xf)
    # Dark wood fascia beam & gutter + exposed wooden rafter tails every 0.95m!
    mb.add_box("dark_wood", wing_len + 0.9, 0.28, 0.42, w_xf @ Matrix.Translation((cx_mid, -wing_d * 0.5 - 0.12, f2_top + 0.05)))
    n_rafters = int(wing_len / 0.95)
    for rf_i in range(n_rafters + 1):
        rfx = x_dir * (x_start + rf_i * (wing_len / n_rafters))
        mb.add_box("dark_wood", 0.12, 0.72, 0.20, w_xf @ Matrix.Translation((rfx, -wing_d * 0.5 - 0.38, f2_top - 0.52)))

    # 5. Exact Watertight Mitered V-Ridge Natural Stone-Slate Wing Roof
    # Both wings meet cleanly at world (0, ridge_y0, ridge_z) with zero clipping or gaps!
    roof_hs = wing_d * 0.5 + 0.95  # 7.25 m half-span
    eave_z = f2_top + 0.10         # 10.45 m
    ridge_z = eave_z + 4.25        # 14.70 m
    tan_a = math.tan(ang_abs)
    t_rear_miter = roof_hs * tan_a  # ~3.59 m (where rear eave meets X = 0)
    # Front eave stops cleanly behind central gable (NEVER pokes through Y = -2.25!)
    # At X = 0, y_local = -4.20 -> world Y = 3.20 - 4.20/0.8961 = -1.49 (0.76m behind stucco gable!)
    y_front_center = -4.20
    z_front_center = ridge_z - (abs(y_front_center) / roof_hs) * (ridge_z - eave_z)
    t_front_miter = abs(y_front_center) * tan_a  # ~2.08 m (where y_local = -4.20 hits X = 0)

    p_r0 = w_xf @ Vector((0.0, 0.0, ridge_z))
    p_rear_m = w_xf @ Vector((x_dir * t_rear_miter, roof_hs, eave_z))
    p_front_m = w_xf @ Vector((x_dir * (-t_front_miter), y_front_center, z_front_center))
    p_front_t = w_xf @ Vector((x_dir * 6.5, -roof_hs, eave_z))

    if side == +1:
        # NE Wing: ridge runs straight into projecting NE half-timbered gable end pavilion
        x_roof_out = x_end + 1.2
        p_r1 = w_xf @ Vector((x_dir * x_roof_out, 0.0, ridge_z))
        p_f1 = w_xf @ Vector((x_dir * x_roof_out, -roof_hs, eave_z))
        p_b1 = w_xf @ Vector((x_dir * x_roof_out, roof_hs, eave_z))
        # Rear roof slope (4-vertex watertight quad)
        mb.add_quad_sheet("slate", [p_r0, p_r1, p_b1, p_rear_m], thick=0.24)
        # Front roof slope (5-vertex coplanar watertight polygon clipped behind central gable!)
        mb.add_quad_sheet("slate", [p_r0, p_front_m, p_front_t, p_f1, p_r1], thick=0.24)
        # Copper ridge cap
        mb.add_box("copper", x_roof_out, 0.30, 0.24, w_xf @ Matrix.Translation((x_dir * x_roof_out * 0.5, 0.0, ridge_z + 0.14)))
        # Central rear miter valley flashing (built once on side == +1!)
        mb.add_beam("copper", p_r0 + Vector((0, 0, 0.12)), p_rear_m + Vector((0, 0, 0.12)), 0.22, 0.14)
        # Rear eave copper gutter along NE wing
        mb.add_beam("copper", p_rear_m + Vector((0, 0, -0.05)), p_b1 + Vector((0, 0, -0.05)), 0.16, 0.16)
    else:
        # SW Wing: authentic HIPPED slate roof at west end (matches 23_exterior_angle_0197.jpg & 41_pre_renovation_2005.jpg!)
        x_eave_out = x_end + 1.35
        x_ridge_out = x_end - 5.20
        p_r1 = w_xf @ Vector((x_dir * x_ridge_out, 0.0, ridge_z))
        p_f1 = w_xf @ Vector((x_dir * x_eave_out, -roof_hs, eave_z))
        p_b1 = w_xf @ Vector((x_dir * x_eave_out, roof_hs, eave_z))
        # Rear roof slope
        mb.add_quad_sheet("slate", [p_r0, p_r1, p_b1, p_rear_m], thick=0.24)
        # Front roof slope
        mb.add_quad_sheet("slate", [p_r0, p_front_m, p_front_t, p_f1, p_r1], thick=0.24)
        # West hip triangular slope closing the SW wing cleanly!
        mb.add_quad_sheet("slate", [p_r1, p_f1, p_b1], thick=0.24)
        # Copper ridge cap + diagonal hip ridge flashings + rear eave gutter + west hip peak lightning-rod finial!
        mb.add_box("copper", x_ridge_out, 0.30, 0.24, w_xf @ Matrix.Translation((x_dir * x_ridge_out * 0.5, 0.0, ridge_z + 0.14)))
        mb.add_beam("copper", p_r1 + Vector((0, 0, 0.12)), p_f1 + Vector((0, 0, 0.12)), 0.18, 0.16)
        mb.add_beam("copper", p_r1 + Vector((0, 0, 0.12)), p_b1 + Vector((0, 0, 0.12)), 0.18, 0.16)
        mb.add_beam("copper", p_rear_m + Vector((0, 0, -0.05)), p_b1 + Vector((0, 0, -0.05)), 0.16, 0.16)
        mb.add_cyl("iron", 0.05, 0.02, 2.15, 8, w_xf @ Matrix.Translation((x_dir * x_ridge_out, 0.0, ridge_z + 1.05)))
        mb.add_box("iron", 0.55, 0.06, 0.06, w_xf @ Matrix.Translation((x_dir * x_ridge_out, 0.0, ridge_z + 1.55)))
        # Solid brick west end wall closing the SW wing cleanly
        mb.add_box("brick", 0.90, wing_d, f1_top - plinth_h, w_xf @ Matrix.Translation((x_dir * (x_end + 0.25), 0.0, plinth_h + (f1_top - plinth_h) * 0.5)))
        mb.add_box("brick", 0.90, wing_d, f2_top - f1_top, w_xf @ Matrix.Translation((x_dir * (x_end + 0.25), 0.0, f1_top + (f2_top - f1_top) * 0.5)))
        mb.add_box("granite", 1.15, wing_d + 0.35, 0.42, w_xf @ Matrix.Translation((x_dir * (x_end + 0.25), 0.0, f1_top)))
        # Side windows on west end wall
        oxf_sw = w_xf @ Matrix.Translation((x_dir * (x_end + 0.72), 0.0, 0.0)) @ Matrix.Rotation(x_dir * math.pi * 0.5, 4, "Z")
        for wy in (-3.2, 3.2):
            mb.add_sash_window(1.55, 2.35, oxf_sw @ Matrix.Translation((wy, 0.0, plinth_h + 2.05)), cols=2, rows=3)
            mb.add_sash_window(1.55, 2.45, oxf_sw @ Matrix.Translation((wy, 0.0, f1_top + 2.25)), cols=2, rows=3)

    # 3 Hipped-Roof Triple-Pane Attic Dormers on Street Side (matching 23_exterior_angle_0197.jpg!)
    for d_pos in (1.28, 3.18, 5.02):
        dx = x_dir * (x_start + d_pos * bay_w)
        dxf = w_xf @ Matrix.Translation((dx, -wing_d * 0.28, f2_top + 2.15))
        mb.add_box("dark_wood", 3.35, 3.15, 1.85, dxf)
        # 3 distinct vertical dormer windows separated by bold dark-wood posts (23_exterior_angle_0197.jpg!)
        for dwx in (-0.96, 0.0, 0.96):
            mb.add_sash_window(0.80, 1.30, dxf @ Matrix.Translation((dwx, -1.58, 0.08)), cols=2, rows=2)
        for dpx in (-1.52, -0.48, 0.48, 1.52):
            mb.add_box("dark_wood", 0.14, 0.20, 1.55, dxf @ Matrix.Translation((dpx, -1.62, 0.06)))
        # Projecting dark-wood dormer cornice + low hipped slate roof + copper ridge flashing
        mb.add_box("dark_wood", 3.68, 3.45, 0.14, dxf @ Matrix.Translation((0, 0.0, 0.88)))
        mb.add_hipped_roof("slate", 3.76, 3.55, 0.88, 1.82, 0.65, dxf @ Matrix.Translation((0, 0.04, 0.94)))
        mb.add_box("copper", 1.88, 0.16, 0.12, dxf @ Matrix.Translation((0, 0.04, 1.84)))

    # 2 Attic Dormers on Courtyard Side (upgraded to match street-side 3-pane divided dormers!)
    for d_pos in (1.8, 4.4):
        dx = x_dir * (x_start + d_pos * bay_w)
        dxf = w_xf @ Matrix.Translation((dx, wing_d * 0.28, f2_top + 2.10)) @ Matrix.Rotation(math.pi, 4, "Z")
        mb.add_box("dark_wood", 3.25, 3.05, 1.80, dxf)
        for dwx in (-0.92, 0.0, 0.92):
            mb.add_sash_window(0.76, 1.24, dxf @ Matrix.Translation((dwx, -1.54, 0.08)), cols=2, rows=2)
        for dpx in (-1.46, -0.46, 0.46, 1.46):
            mb.add_box("dark_wood", 0.14, 0.20, 1.50, dxf @ Matrix.Translation((dpx, -1.58, 0.06)))
        mb.add_box("dark_wood", 3.55, 3.35, 0.14, dxf @ Matrix.Translation((0, 0.0, 0.84)))
        mb.add_hipped_roof("slate", 3.62, 3.45, 0.85, 1.70, 0.60, dxf @ Matrix.Translation((0, 0.04, 0.90)))
        mb.add_box("copper", 1.75, 0.16, 0.12, dxf @ Matrix.Translation((0, 0.04, 1.76)))

    # Red-Brick Chimney Stack with Stone Cap rising cleanly through roof slope
    ch_x = x_dir * (x_start + wing_len * 0.60)
    ch_xf = w_xf @ Matrix.Translation((ch_x, 1.8, f2_top + 3.45))
    mb.add_box("brick", 1.35, 1.15, 3.6, ch_xf)
    mb.add_box("granite", 1.65, 1.45, 0.24, ch_xf @ Matrix.Translation((0, 0, 1.82)))
    mb.add_box("brick", 1.20, 1.00, 0.45, ch_xf @ Matrix.Translation((0, 0, 2.15)))
    mb.add_box("granite", 1.45, 1.25, 0.16, ch_xf @ Matrix.Translation((0, 0, 2.42)))

    # 6. Projecting Half-Timbered Gable End Pavilion — NE WING ONLY (side == +1, sculpted directly from 17_exterior_night_side.jpg!)
    if side != +1:
        return
    end_w = 10.6
    end_d = 14.8  # projects 1.1m proud of wing on both front & rear
    end_x = x_dir * (x_end + end_w * 0.45)
    exf = w_xf @ Matrix.Translation((end_x, -0.35, 0.0))

    # Granite plinth + projecting water-table cap
    mb.add_box("granite", end_w + 0.36, end_d + 0.36, plinth_h, exf @ Matrix.Translation((0, 0, plinth_h * 0.5)))
    mb.add_box("granite", end_w + 0.48, end_d + 0.48, 0.14, exf @ Matrix.Translation((0, 0, plinth_h - 0.05)))
    # 1F Red-Brick End Pavilion Mass + low brick parapet transition above 1F belt (17_exterior_night_side.jpg!)
    mb.add_box("brick", end_w, end_d, f1_top - plinth_h, exf @ Matrix.Translation((0, 0, plinth_h + (f1_top - plinth_h) * 0.5)))
    # 1F Stone Belt & Cornice
    mb.add_box("granite", end_w + 0.38, end_d + 0.38, 0.36, exf @ Matrix.Translation((0, 0, f1_top + 0.10)))
    # 1F Street-side Stone-Trimmed Triple Window with Twin Classical Stone Mullions & Eared Lintel (17_exterior_night_side.jpg!)
    fy1 = -end_d * 0.5
    mb.add_box("granite", 4.50, 0.36, 0.24, exf @ Matrix.Translation((0, fy1 - 0.10, plinth_h + 0.72)))
    # Eared classical stone lintel
    mb.add_box("granite", 4.45, 0.36, 0.28, exf @ Matrix.Translation((0, fy1 - 0.10, plinth_h + 3.50)))
    mb.add_box("granite", 4.82, 0.44, 0.18, exf @ Matrix.Translation((0, fy1 - 0.14, plinth_h + 3.70)))
    for es in (-1, 1):
        mb.add_box("granite", 0.32, 0.38, 0.36, exf @ Matrix.Translation((es * 2.26, fy1 - 0.12, plinth_h + 3.52)))
    # 3 distinct vertical sage windows separated by 2 thick classical granite piers/mullions!
    for wx_i, wx in enumerate((-1.32, 0.0, 1.32)):
        mb.add_sash_window(1.04, 2.52, exf @ Matrix.Translation((wx, fy1 + 0.02, plinth_h + 2.10)), cols=2, rows=3)
    for mx in (-0.66, 0.66):
        mb.add_box("granite", 0.26, 0.34, 2.56, exf @ Matrix.Translation((mx, fy1 - 0.06, plinth_h + 2.10)))
        mb.add_box("granite", 0.34, 0.38, 0.18, exf @ Matrix.Translation((mx, fy1 - 0.08, plinth_h + 3.28)))

    # 2F Half-Timbered End Pavilion Body + Dramatic Street-Facing Triangular Gable!
    mb.add_box("stucco", end_w - 0.15, end_d - 0.15, f2_top - f1_top, exf @ Matrix.Translation((0, 0, f1_top + (f2_top - f1_top) * 0.5)))
    # Front-facing triangular gable wall & cross-gabled slate roof
    g_base = f2_top
    g_peak = f2_top + 4.45
    g_pts = [(-end_w * 0.5, g_base), (end_w * 0.5, g_base), (0.0, g_peak)]
    mb.add_prism_xz("stucco", g_pts, -end_d * 0.5, end_d * 0.5, exf)
    # Cross-gabled slate roof on end pavilion (ridge runs along Y so half-timbered gable + oculus face -Y cleanly!)
    mb.add_gabled_roof_y("slate", end_w + 1.5, end_d + 1.4, 4.55, exf @ Matrix.Translation((0, 0, g_base - 0.05)))
    mb.add_box("copper", 0.30, end_d + 1.5, 0.22, exf @ Matrix.Translation((0, 0, g_base + 4.55)))
    # Dark-timber gable bargeboards + exposed purlin brackets on front & rear of end pavilion
    for y_end_sign in (-1, 1):
        y_barge = y_end_sign * (end_d * 0.5 + 0.35)
        for gside in (-1, 1):
            sl_len = math.hypot(end_w * 0.5 + 0.65, g_peak - g_base)
            sl_ang = math.atan2(g_peak - g_base, end_w * 0.5)
            mx = gside * (end_w * 0.25 + 0.15)
            mz = 0.5 * (g_base + g_peak) + 0.10
            mb.add_box("dark_wood", sl_len, 0.75, 0.26, exf @ Matrix.Translation((mx, y_barge, mz)) @ Matrix.Rotation(gside * sl_ang, 4, "Y"))
            # 3 exposed purlin bracket tails under each bargeboard slope (visible in 17_exterior_night_side.jpg!)
            for pfrac in (0.28, 0.58, 0.88):
                px_b = gside * (end_w * 0.5 * pfrac)
                pz_b = g_peak - pfrac * (g_peak - g_base) - 0.18
                mb.add_box("dark_wood", 0.18, 0.72, 0.28, exf @ Matrix.Translation((px_b, y_barge, pz_b)))

    # Street-facing End Pavilion Half-Timbering + 3 Paneled French Balcony Doors + Arched Header + 4-Key Oculus + Twin Cartouches!
    fy = -end_d * 0.5 - 0.04
    # Low brick/stone apron directly above 1F cornice (Z = f1_top + 0.28 .. f1_top + 0.80)
    mb.add_box("brick", end_w + 0.04, 0.24, 0.55, exf @ Matrix.Translation((0, fy + 0.06, f1_top + 0.55)))
    mb.add_box("granite", end_w + 0.22, 0.34, 0.16, exf @ Matrix.Translation((0, fy + 0.02, f1_top + 0.86)))
    for sx in (-4.95, -3.25, -1.82, 1.82, 3.25, 4.95):
        top_z = g_peak - (abs(sx) / (end_w * 0.5)) * (g_peak - g_base)
        h_s = max(0.5, top_z - (f1_top + 0.90))
        mb.add_box("dark_wood", 0.24, 0.22, h_s, exf @ Matrix.Translation((sx, fy, f1_top + 0.90 + h_s * 0.5)))
    mb.add_box("dark_wood", end_w + 0.1, 0.24, 0.26, exf @ Matrix.Translation((0, fy, f2_top)))
    # Signature arched-top dark-timber header above triple balcony French doors (17_exterior_night_side.jpg!)
    arch_base_z = f1_top + 3.68
    mb.add_box("dark_wood", 3.85, 0.26, 0.22, exf @ Matrix.Translation((0, fy - 0.02, arch_base_z)))
    segs_a = 14
    pts_outer = []
    pts_inner = []
    for i in range(segs_a + 1):
        a = math.pi * (i / segs_a)
        pts_outer.append((-0.96 * math.cos(a), arch_base_z + 0.96 * math.sin(a)))
        pts_inner.append((-0.66 * math.cos(a), arch_base_z + 0.66 * math.sin(a)))
    for i in range(segs_a):
        quad = [pts_inner[i], pts_outer[i], pts_outer[i + 1], pts_inner[i + 1]]
        mb.add_prism_xz("dark_wood", quad, fy - 0.14, fy + 0.06, exf)
    # 3 distinct tall sage-green French balcony doors with solid sage lower panels + glazed upper panes!
    for dx_door in (-1.18, 0.0, 1.18):
        # Upper glazed 2x2 sash
        mb.add_sash_window(0.96, 1.52, exf @ Matrix.Translation((dx_door, fy - 0.02, f1_top + 2.82)), cols=2, rows=2)
        # Solid sage-green paneled lower door leaf
        mb.add_box("sage", 0.96, 0.14, 1.15, exf @ Matrix.Translation((dx_door, fy - 0.05, f1_top + 1.48)))
        mb.add_box("dark_wood", 0.72, 0.16, 0.82, exf @ Matrix.Translation((dx_door, fy - 0.06, f1_top + 1.48)))
        mb.add_box("sage", 0.58, 0.18, 0.68, exf @ Matrix.Translation((dx_door, fy - 0.06, f1_top + 1.48)))
    for dpx in (-1.78, -0.60, 0.60, 1.78):
        mb.add_box("dark_wood", 0.18, 0.24, 2.85, exf @ Matrix.Translation((dpx, fy - 0.04, f1_top + 2.30)))
    # Circular oculus / bullseye window at gable peak with 4-way projecting dark-wood key-blocks (17_exterior_night_side.jpg!)
    oc_z = g_base + 2.15
    oc_xf = exf @ Matrix.Translation((0, fy - 0.06, oc_z)) @ Matrix.Rotation(math.pi * 0.5, 4, "X")
    mb.add_cyl("dark_wood", 0.88, 0.88, 0.24, 24, oc_xf)
    mb.add_cyl("glass", 0.62, 0.62, 0.28, 24, oc_xf)
    # 4 projecting radial key-blocks around oculus + vertical king post
    mb.add_box("dark_wood", 0.24, 0.28, 2.25, exf @ Matrix.Translation((0, fy - 0.05, oc_z + 0.75)))
    mb.add_box("dark_wood", 2.10, 0.28, 0.22, exf @ Matrix.Translation((0, fy - 0.05, oc_z)))
    # Twin Baroque stone cartouche medallions on left & right white panels
    for cs in (-1, 1):
        mb.add_cartouche(exf @ Matrix.Translation((cs * 3.92, fy - 0.08, f1_top + 3.65)), scale=0.95)

    # End-wall half-timbering, horizontal rails & side windows facing outward along X
    out_x = x_dir * (end_w * 0.5 + 0.04)
    oxf = exf @ Matrix.Translation((out_x, 0, 0)) @ Matrix.Rotation(x_dir * math.pi * 0.5, 4, "Z")
    mb.add_box("dark_wood", end_d + 0.1, 0.22, 0.24, oxf @ Matrix.Translation((0, -0.02, f1_top + 0.32)))
    mb.add_box("dark_wood", end_d + 0.1, 0.22, 0.26, oxf @ Matrix.Translation((0, -0.02, f2_top - 0.12)))
    for wy in (-4.2, 0.0, 4.2):
        mb.add_sash_window(1.65, 2.45, oxf @ Matrix.Translation((wy, 0.0, plinth_h + 2.10)), cols=2, rows=3)
        mb.add_box("granite", 1.95, 0.26, 0.20, oxf @ Matrix.Translation((wy, -0.05, plinth_h + 0.80)))
        mb.add_box("granite", 2.05, 0.28, 0.24, oxf @ Matrix.Translation((wy, -0.05, plinth_h + 3.42)))
        mb.add_sash_window(1.65, 2.55, oxf @ Matrix.Translation((wy, 0.0, f1_top + 2.35)), cols=2, rows=3)
    for py in (-6.8, -4.5, -2.2, 0.0, 2.2, 4.5, 6.8):
        mb.add_box("dark_wood", 0.22, 0.20, f2_top - f1_top, oxf @ Matrix.Translation((py, -0.02, f1_top + (f2_top - f1_top) * 0.5)))

    # Rear Courtyard Gable Wall of NE End Pavilion (facing +Y, eliminates blank white plaster slab!)
    ry = end_d * 0.5 + 0.04
    rxf = exf @ Matrix.Translation((0.0, ry, 0.0)) @ Matrix.Rotation(math.pi, 4, "Z")
    # 1F Rear brick windows with projecting granite sills & lintels
    for rwx in (-2.65, 0.0, 2.65):
        mb.add_sash_window(1.55, 2.45, rxf @ Matrix.Translation((rwx, 0.0, plinth_h + 2.15)), cols=2, rows=3)
        mb.add_box("granite", 1.88, 0.28, 0.20, rxf @ Matrix.Translation((rwx, -0.05, plinth_h + 0.85)))
        mb.add_box("granite", 1.98, 0.28, 0.24, rxf @ Matrix.Translation((rwx, -0.05, plinth_h + 3.48)))
    # 2F & Gable Rear Tudor Half-Timbering + horizontal tie-beams + collar beam + recessed sage-green windows
    mb.add_box("dark_wood", end_w + 0.10, 0.24, 0.24, rxf @ Matrix.Translation((0.0, -0.02, f1_top + 0.32)))
    mb.add_box("dark_wood", end_w + 0.10, 0.24, 0.26, rxf @ Matrix.Translation((0.0, -0.02, f2_top)))
    mb.add_box("dark_wood", end_w * 0.52, 0.24, 0.22, rxf @ Matrix.Translation((0.0, -0.02, g_base + 2.25)))
    for rsx in (-4.95, -3.45, -1.75, 0.0, 1.75, 3.45, 4.95):
        top_z = g_peak - (abs(rsx) / (end_w * 0.5)) * (g_peak - g_base)
        h_s = max(0.5, top_z - (f1_top + 0.30))
        mb.add_box("dark_wood", 0.24, 0.22, h_s, rxf @ Matrix.Translation((rsx, -0.02, f1_top + 0.30 + h_s * 0.5)))
    for rwx2 in (-2.60, 0.0, 2.60):
        mb.add_sash_window(1.48, 2.55, rxf @ Matrix.Translation((rwx2, -0.02, f1_top + 2.35)), cols=2, rows=3)
        mb.add_box("granite", 1.72, 0.26, 0.18, rxf @ Matrix.Translation((rwx2, -0.06, f1_top + 1.00)))
    # Small twin attic gable windows on rear face
    for awx in (-0.88, 0.88):
        mb.add_sash_window(0.95, 1.35, rxf @ Matrix.Translation((awx, -0.02, g_base + 1.15)), cols=2, rows=2)


def add_ground_plaza(mats: dict[str, bpy.types.Material]):
    """Non-exported clean ground plaza plane (zero coplanar overlap seams; excluded from GLB)."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=140.0, matrix=Matrix.Translation((0.0, 12.0, -0.02)))
    mesh = bpy.data.meshes.new("PlazaGroundMesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Plaza_Ground", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mats["plaza"])
    return obj


# ---------------------------------------------------------------------------
# Camera Rig & Multi-Angle Rendering
# ---------------------------------------------------------------------------

def render_angles(out_dir: Path, angles_arg: str):
    scene = bpy.context.scene
    cam_data = bpy.data.cameras.new("RenderCam")
    cam_data.clip_start = 0.2
    cam_data.clip_end = 500.0
    cam_obj = bpy.data.objects.new("RenderCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    # 4 diagnostic architectural views matching our real reference photos
    views = [
        # 1. Hero SE Corner Front Elevation (matches 13_restored_2024_feb.jpg & 15_restored_front_door_portico.jpg)
        ("01_hero_se.png", Vector((0.0, -40.0, 6.2)), Vector((0.0, 2.0, 7.0)), 32.0),
        # 2. East/NE Wing & End Pavilion 3/4 Street View (matches 17_exterior_night_side.jpg & 28_exterior_2019_tbb.jpg)
        ("02_east_wing_ne.png", Vector((52.0, -24.0, 6.8)), Vector((24.0, 12.0, 6.8)), 30.0),
        # 3. North Courtyard Rear Facade (matches 34_detail_1f_arcade.jpg & 38_courtyard_north_rear.jpg)
        ("03_rear_courtyard.png", Vector((12.0, 48.0, 8.5)), Vector((0.0, 12.0, 6.2)), 30.0),
        # 4. Elevated Aerial 3/4 Roof Plan (matches 41_pre_renovation_2005.jpg — full L-plan unclipped!)
        ("04_aerial_3q.png", Vector((-48.0, -56.0, 44.0)), Vector((2.0, 12.0, 5.0)), 28.0),
    ]

    wanted = None
    if angles_arg.strip().lower() != "all":
        wanted = {int(x.strip()) for x in angles_arg.split(",") if x.strip().isdigit()}

    out_dir.mkdir(parents=True, exist_ok=True)
    rendered = []
    for idx, (fname, loc, target, lens) in enumerate(views, start=1):
        if wanted is not None and idx not in wanted:
            continue
        cam_obj.location = loc
        direction = target - loc
        cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        cam_data.lens = lens
        out_path = str(out_dir / fname)
        scene.render.filepath = out_path
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        dt = time.time() - t0
        print(f"[RENDER] {fname} ({scene.render.resolution_x}x{scene.render.resolution_y}, {scene.cycles.samples} spp) in {dt:.1f}s")
        rendered.append(out_path)
    return rendered


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    t_start = time.time()
    args = parse_args()
    clear_scene()

    repo_root = Path(__file__).resolve().parent.parent
    pbr_dir = args.pbr_dir or str(repo_root / "assets_pbr" / "polyhaven")
    out_dir = Path(args.out_dir)
    if not out_dir.is_absolute():
        out_dir = repo_root / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    backend = configure_cycles(args.mode, args.samples, args.width, args.height)
    print(f"[INIT] Mode={args.mode} Backend={backend} PBR={pbr_dir}")

    setup_taipei_lighting(sun_elev_deg=36.0, sun_rot_deg=140.0)
    mats = build_material_library(pbr_dir)

    mb = MeshBuilder(mats)
    build_se_entrance_pavilion(mb)
    build_wing(mb, side=+1)  # NE Wing along Yanping N. Rd
    build_wing(mb, side=-1)  # SW Wing along Zhongxiao W. Rd
    root = mb.finalize_to_collection("Railway_Dept_HQ")

    plaza = add_ground_plaza(mats)

    if not args.skip_render:
        render_angles(out_dir, args.angles)

    if args.pack_blend:
        bpy.ops.file.pack_all()
        packed_imgs = sum(1 for img in bpy.data.images if img.packed_file is not None)
        total_imgs = len(bpy.data.images)
        pack_path = Path(args.pack_blend)
        if not pack_path.is_absolute():
            pack_path = repo_root / pack_path
        pack_path.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(pack_path))
        print(f"[PACK_VERIFY] Packed {packed_imgs}/{total_imgs} PBR images -> {pack_path}")

    if args.export or args.export_glb:
        if args.export:
            bpy.ops.file.pack_all()
            blend_path = str(out_dir / "Railway_Dept_HQ.blend")
            bpy.ops.wm.save_as_mainfile(filepath=blend_path)
            print(f"[EXPORT] Saved {blend_path}")

        # Export GLB without ground plaza so it drops straight into Three.js scene
        plaza.hide_viewport = True
        plaza.hide_render = True
        bpy.ops.object.select_all(action="DESELECT")
        for obj in bpy.data.collections["Railway_Dept_HQ"].objects:
            obj.select_set(True)
        if args.export_glb:
            glb_p = Path(args.export_glb)
            if not glb_p.is_absolute():
                glb_p = repo_root / glb_p
            glb_p.parent.mkdir(parents=True, exist_ok=True)
            glb_path = str(glb_p)
        else:
            glb_path = str(out_dir / "Railway_Dept_HQ.glb")
        bpy.ops.export_scene.gltf(
            filepath=glb_path,
            export_format="GLB",
            use_selection=True,
            export_yup=True,
            export_apply=True,
            export_materials="EXPORT",
            export_image_format="JPEG",
        )
        print(f"[EXPORT] Saved {glb_path}")

    print(f"[DONE] Total elapsed: {time.time() - t_start:.1f}s")


if __name__ == "__main__":
    main()
