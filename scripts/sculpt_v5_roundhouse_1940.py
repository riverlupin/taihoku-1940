#!/usr/bin/env python3
"""
Taihoku_Roundhouse (1940 臺北機關庫扇形車庫) — Stage 1 Sculptor (v5.0 Lean Pipeline)
19-Stall, 38-Chimney Reinforced-Concrete Roundhouse + 1940 C55/D51 Steam Locomotives
+ 1938 葡萄色2號 Passenger Coaches + 1067 mm Cape-Gauge Radiating Tracks & Turntable.

Usage:
  /home/riverlupin/.local/bin/blender -b --threads 2 --python sculpt_v5_roundhouse_1940.py -- --round 2
"""

import argparse
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

REPO_ROOT = "/home/riverlupin/桌面/taihoku-1940"
OUT_DIR = os.path.join(REPO_ROOT, "outbox/v5_run/roundhouse_rail")
MANIFEST_PATH = os.path.join(REPO_ROOT, "assets_pbr/polyhaven/manifest.json")

# ---------------------------------------------------------------------------
# Helpers: Scene, BMesh, Box UVs, Materials
# ---------------------------------------------------------------------------


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    p = argparse.ArgumentParser()
    p.add_argument("--round", type=int, default=5)
    p.add_argument("--gate", action="store_true", help="Render 6-View Gate + 2 Hero Close-ups in Cycles")
    p.add_argument("--gate-sheet2-only", action="store_true", help="Render only Gate views 05-08 in Cycles")
    p.add_argument("--pack", action="store_true", help="Pack all textures and save final_roundhouse_1940_packed.blend")
    return p.parse_args(argv)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0


def generate_box_uvs(bm, scale=0.25):
    """Box-project UVs onto every loop of a bmesh so PBR textures never turn black."""
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * scale, co.y * scale
            elif ax >= ay and ax >= az:
                u, v = co.y * scale, co.z * scale
            else:
                u, v = co.x * scale, co.z * scale
            loop[uv_layer].uv = (u, v)


def finalize_bmesh(bm, name, mat=None, uv_scale=0.25, collection=None, smooth=False):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    generate_box_uvs(bm, scale=uv_scale)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        for p in mesh.polygons:
            p.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    if collection is None:
        bpy.context.scene.collection.objects.link(obj)
    else:
        collection.objects.link(obj)
    if mat is not None:
        if isinstance(mat, list):
            for m in mat:
                obj.data.materials.append(m)
        else:
            obj.data.materials.append(mat)
    return obj


def add_box_xform(bm, size, matrix, mat_idx=0):
    mat = matrix @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    vset = set(res["verts"])
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.material_index = mat_idx
    return res["verts"]


def add_cyl_xform(bm, r1, r2, depth, segs, matrix, mat_idx=0, cap_ends=True):
    res = bmesh.ops.create_cone(
        bm,
        cap_ends=cap_ends,
        cap_tris=False,
        segments=segs,
        radius1=r1,
        radius2=r2,
        depth=depth,
        matrix=matrix,
    )
    vset = set(res["verts"])
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.material_index = mat_idx
    return res["verts"]


def add_quad_prism(bm, pts_bot, pts_top, mat_idx=0):
    """Build a closed 6-face hexahedron from 4 bottom and 4 top 3D points."""
    vb = [bm.verts.new(Vector(p)) for p in pts_bot]
    vt = [bm.verts.new(Vector(p)) for p in pts_top]
    faces_def = [
        (vb[0], vb[3], vb[2], vb[1]),
        (vt[0], vt[1], vt[2], vt[3]),
        (vb[0], vb[1], vt[1], vt[0]),
        (vb[1], vb[2], vt[2], vt[1]),
        (vb[2], vb[3], vt[3], vt[2]),
        (vb[3], vb[0], vt[0], vt[3]),
    ]
    for fverts in faces_def:
        try:
            f = bm.faces.new(fverts)
            f.material_index = mat_idx
        except ValueError:
            pass


def polar(r, deg, z=0.0):
    rad = math.radians(deg)
    return (r * math.cos(rad), r * math.sin(rad), z)


# ---------------------------------------------------------------------------
# Materials (Calibrated 1940 Linear RGB + sRGB-lifted Workbench preview)
# ---------------------------------------------------------------------------


def lin_to_srgb_preview(rgba):
    return tuple((max(0.0, min(1.0, c)) ** (1.0 / 2.2)) for c in rgba[:3]) + (rgba[3],)


def make_simple_mat(name, color_rgba, roughness=0.7, metallic=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = color_rgba
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    # Lift diffuse_color to sRGB for crisp Workbench viewport readability
    mat.diffuse_color = lin_to_srgb_preview(color_rgba)
    return mat


def bind_pbr_mat(mat, tex_entry, tint_linear, roughness_mult=1.0, metallic=0.0, normal_strength=0.45, uv_scale=(1.0, 1.0, 1.0)):
    """Bind real Poly Haven 2K CC0 PBR maps (albedo/roughness/normal) with linear RGB tint calibration."""
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Metallic"].default_value = metallic

    tex_coord = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = uv_scale
    links.new(tex_coord.outputs["UV"], mapping.inputs["Vector"])

    files = tex_entry["files"]
    albedo_path = os.path.join(REPO_ROOT, files["albedo"])
    rough_path = os.path.join(REPO_ROOT, files["roughness"])
    norm_path = os.path.join(REPO_ROOT, files["normal"])

    # Albedo multiplied/mixed with calibrated 1940 linear tint so tone is historically faithful
    if os.path.exists(albedo_path):
        img_a = bpy.data.images.load(albedo_path, check_existing=True)
        tex_a = nodes.new("ShaderNodeTexImage")
        tex_a.image = img_a
        links.new(mapping.outputs["Vector"], tex_a.inputs["Vector"])

        # Desaturate/normalize texture slightly and multiply by calibrated tint (lifted so texture detail survives)
        mix = nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        # Lift tint slightly when multiplying by mid-value albedo (~0.35-0.55) so surface never goes too dark
        lifted = tuple(min(1.0, c * 1.9) for c in tint_linear[:3]) + (1.0,)
        mix.inputs["B"].default_value = lifted
        links.new(tex_a.outputs["Color"], mix.inputs["A"])
        links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = tint_linear

    # Roughness map scaled by roughness_mult
    if os.path.exists(rough_path):
        img_r = bpy.data.images.load(rough_path, check_existing=True)
        img_r.colorspace_settings.name = "Non-Color"
        tex_r = nodes.new("ShaderNodeTexImage")
        tex_r.image = img_r
        links.new(mapping.outputs["Vector"], tex_r.inputs["Vector"])
        math_r = nodes.new("ShaderNodeMath")
        math_r.operation = "MULTIPLY"
        math_r.use_clamp = True
        math_r.inputs[1].default_value = roughness_mult
        links.new(tex_r.outputs["Color"], math_r.inputs[0])
        links.new(math_r.outputs["Value"], bsdf.inputs["Roughness"])

    # Normal map
    if os.path.exists(norm_path):
        img_n = bpy.data.images.load(norm_path, check_existing=True)
        img_n.colorspace_settings.name = "Non-Color"
        tex_n = nodes.new("ShaderNodeTexImage")
        tex_n.image = img_n
        links.new(mapping.outputs["Vector"], tex_n.inputs["Vector"])
        nmap = nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = normal_strength
        links.new(tex_n.outputs["Color"], nmap.inputs["Color"])
        links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])


def create_materials(round_num=2):
    mats = {}
    mats["concrete"] = make_simple_mat("Concrete_Roundhouse", (0.198, 0.205, 0.195, 1.0), 0.86, 0.0)
    mats["concrete_dark"] = make_simple_mat("Concrete_Pit", (0.11, 0.115, 0.11, 1.0), 0.90, 0.0)
    mats["roof_slate"] = make_simple_mat("Roof_DarkSlate", (0.075, 0.080, 0.085, 1.0), 0.82, 0.05)
    mats["steel_sash"] = make_simple_mat("Steel_Sash_Teal", (0.042, 0.089, 0.084, 1.0), 0.55, 0.45)
    mats["glass_dark"] = make_simple_mat("Window_Glass_Dark", (0.025, 0.038, 0.045, 1.0), 0.12, 0.10)
    mats["chimney_metal"] = make_simple_mat("Chimney_GalvSteel", (0.24, 0.25, 0.24, 1.0), 0.58, 0.55)
    mats["cabin_green"] = make_simple_mat("Cabin_RailGreen", (0.017, 0.068, 0.033, 1.0), 0.65, 0.0)
    mats["iron_dark"] = make_simple_mat("Iron_RivetedDark", (0.032, 0.034, 0.038, 1.0), 0.58, 0.72)
    mats["ballast"] = make_simple_mat("Ballast_Basalt", (0.045, 0.042, 0.038, 1.0), 0.94, 0.0)
    mats["coal_ash"] = make_simple_mat("Yard_CoalAsh", (0.044, 0.041, 0.037, 1.0), 0.95, 0.0)
    mats["yard_dirt"] = make_simple_mat("Yard_CinderEarth", (0.140, 0.120, 0.096, 1.0), 0.95, 0.0)
    mats["pit_oil_concrete"] = make_simple_mat("Concrete_PitOilStained", (0.068, 0.066, 0.061, 1.0), 0.88, 0.0)
    mats["soot_dark"] = make_simple_mat("Roof_SootDark", (0.018, 0.018, 0.019, 1.0), 0.95, 0.0)
    mats["sleeper_wood"] = make_simple_mat("Sleeper_Creosote", (0.044, 0.027, 0.019, 1.0), 0.88, 0.0)
    mats["walkway_wood"] = make_simple_mat("Walkway_Timber", (0.095, 0.068, 0.045, 1.0), 0.86, 0.0)
    mats["rail_steel"] = make_simple_mat("Rail_OiledSteel", (0.270, 0.287, 0.305, 1.0), 0.28, 0.90)
    mats["loco_black"] = make_simple_mat("Loco_SemiGlossBlack", (0.016, 0.018, 0.021, 1.0), 0.40, 0.65)
    mats["loco_matte"] = make_simple_mat("Loco_SmokeboxMatte", (0.024, 0.026, 0.029, 1.0), 0.72, 0.55)
    mats["rod_red"] = make_simple_mat("Rod_CrimsonRed", (0.254, 0.019, 0.015, 1.0), 0.42, 0.15)
    mats["brass"] = make_simple_mat("Brass_Trim", (0.571, 0.361, 0.068, 1.0), 0.30, 0.88)
    mats["white_trim"] = make_simple_mat("Paint_WhiteTrim", (0.68, 0.67, 0.64, 1.0), 0.50, 0.0)
    mats["yellow_safety"] = make_simple_mat("Paint_SafetyYellow", (0.665, 0.371, 0.021, 1.0), 0.42, 0.10)
    mats["signal_red"] = make_simple_mat("Signal_Crimson", (0.392, 0.017, 0.015, 1.0), 0.40, 0.10)
    mats["coach_maroon"] = make_simple_mat("Coach_GrapeNo2", (0.047, 0.023, 0.017, 1.0), 0.48, 0.15)
    mats["coal_black"] = make_simple_mat("Coal_Lump", (0.012, 0.012, 0.014, 1.0), 0.82, 0.05)
    mats["brick_accent"] = make_simple_mat("Brick_Service", (0.18, 0.055, 0.035, 1.0), 0.84, 0.0)
    mats["lamp_glow"] = make_simple_mat("Interior_LampGlow", (0.95, 0.72, 0.38, 1.0), 0.20, 0.0)
    # Subtle warm industrial glow on interior stall lamps so bays have realistic depth
    bsdf_lamp = mats["lamp_glow"].node_tree.nodes.get("Principled BSDF")
    if "Emission Color" in bsdf_lamp.inputs:
        bsdf_lamp.inputs["Emission Color"].default_value = (1.0, 0.76, 0.42, 1.0)
        bsdf_lamp.inputs["Emission Strength"].default_value = 6.0

    # Make glass_dark slightly transmissive in Cycles so daylight filters into the stalls
    if round_num >= 8:
        bsdf_gl = mats["glass_dark"].node_tree.nodes.get("Principled BSDF")
        if "Transmission Weight" in bsdf_gl.inputs:
            bsdf_gl.inputs["Transmission Weight"].default_value = 0.25

    if (round_num == 4 or round_num >= 8) and os.path.exists(MANIFEST_PATH):
        with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
            manifest = json.load(f)
        bind_pbr_mat(mats["concrete"], manifest["washed_stucco"], (0.145, 0.148, 0.142, 1.0), 1.05, 0.0, 0.50, (0.8, 0.8, 0.8))
        bind_pbr_mat(mats["concrete_dark"], manifest["washed_stucco"], (0.110, 0.112, 0.108, 1.0), 1.05, 0.0, 0.50, (1.0, 1.0, 1.0))
        bind_pbr_mat(mats["pit_oil_concrete"], manifest["washed_stucco"], (0.068, 0.066, 0.061, 1.0), 1.10, 0.0, 0.60, (1.1, 1.1, 1.1))
        bind_pbr_mat(mats["roof_slate"], manifest["black_slate"], (0.042, 0.046, 0.052, 1.0), 0.90, 0.08, 0.55, (1.6, 1.6, 1.6))
        bind_pbr_mat(mats["ballast"], manifest["gray_granite"], (0.052, 0.049, 0.045, 1.0), 1.15, 0.0, 0.75, (2.4, 2.4, 2.4))
        bind_pbr_mat(mats["coal_ash"], manifest["gray_granite"], (0.050, 0.047, 0.043, 1.0), 1.20, 0.0, 0.65, (2.0, 2.0, 2.0))
        bind_pbr_mat(mats["yard_dirt"], manifest["gray_granite"], (0.145, 0.125, 0.102, 1.0), 1.22, 0.0, 0.28, (0.7, 0.7, 0.7))
        # Subtle large-scale procedural macro-variation on yard_dirt to eliminate any visible UV tiling in close-ups
        nt_yd = mats["yard_dirt"].node_tree
        bsdf_yd = nt_yd.nodes.get("Principled BSDF")
        if bsdf_yd and bsdf_yd.inputs["Base Color"].is_linked:
            orig_sock = bsdf_yd.inputs["Base Color"].links[0].from_socket
            tc_obj = nt_yd.nodes.new("ShaderNodeTexCoord")
            noise_m = nt_yd.nodes.new("ShaderNodeTexNoise")
            noise_m.inputs["Scale"].default_value = 0.045
            noise_m.inputs["Detail"].default_value = 6.0
            noise_m.inputs["Roughness"].default_value = 0.65
            ramp_m = nt_yd.nodes.new("ShaderNodeValToRGB")
            ramp_m.color_ramp.elements[0].position = 0.25
            ramp_m.color_ramp.elements[0].color = (0.76, 0.72, 0.67, 1.0)
            ramp_m.color_ramp.elements[1].position = 0.78
            ramp_m.color_ramp.elements[1].color = (1.14, 1.10, 1.04, 1.0)
            mix_m = nt_yd.nodes.new("ShaderNodeMix")
            mix_m.data_type = "RGBA"
            mix_m.blend_type = "MULTIPLY"
            mix_m.inputs["Factor"].default_value = 0.85
            nt_yd.links.new(tc_obj.outputs["Object"], noise_m.inputs["Vector"])
            nt_yd.links.new(noise_m.outputs["Fac"], ramp_m.inputs["Fac"])
            nt_yd.links.new(orig_sock, mix_m.inputs["A"])
            nt_yd.links.new(ramp_m.outputs["Color"], mix_m.inputs["B"])
            nt_yd.links.new(mix_m.outputs["Result"], bsdf_yd.inputs["Base Color"])
        bind_pbr_mat(mats["sleeper_wood"], manifest["dark_wood"], (0.08, 0.052, 0.036, 1.0), 1.05, 0.0, 0.55, (1.5, 1.5, 1.5))
        bind_pbr_mat(mats["walkway_wood"], manifest["dark_wood"], (0.14, 0.10, 0.065, 1.0), 1.00, 0.0, 0.45, (1.3, 1.3, 1.3))
        bind_pbr_mat(mats["cabin_green"], manifest["dark_wood"], (0.04, 0.12, 0.065, 1.0), 0.90, 0.0, 0.35, (1.2, 1.2, 1.2))
        bind_pbr_mat(mats["coach_maroon"], manifest["dark_wood"], (0.11, 0.048, 0.036, 1.0), 0.75, 0.15, 0.22, (1.0, 1.0, 1.0))
        bind_pbr_mat(mats["brick_accent"], manifest["red_brick"], (0.30, 0.24, 0.21, 1.0), 1.00, 0.0, 0.65, (1.2, 1.2, 1.2))
        bind_pbr_mat(mats["steel_sash"], manifest["oxidized_copper"], (0.065, 0.13, 0.125, 1.0), 0.85, 0.45, 0.25, (1.2, 1.2, 1.2))
        bind_pbr_mat(mats["chimney_metal"], manifest["black_slate"], (0.16, 0.165, 0.165, 1.0), 0.78, 0.58, 0.25, (1.4, 1.4, 1.4))
        bind_pbr_mat(mats["iron_dark"], manifest["black_slate"], (0.045, 0.048, 0.052, 1.0), 0.75, 0.72, 0.25, (1.4, 1.4, 1.4))
    return mats


# ---------------------------------------------------------------------------
# 1. Separate Yard Ground Apron (with true circular pit cutout)
# ---------------------------------------------------------------------------


def build_yard_ground_apron(mats):
    """
    Separate 360m x 360m extended yard plane (kept as 'Yard_Ground_Apron' so render_10_views.py ignores it!)
    with true circular pit cutout (R=10.45m), layered with:
      - mat 0: warm compacted earth/cinder depot yard (#686157) across outer 360x360m
      - mat 1: gritty dark coal-ash & basalt ballast (#3B3936) across radial track fan & mainline corridor
      - mat 2: subtle weathered concrete walkway strips around Servicing Shed & depot front
    """
    mat_list = [mats["yard_dirt"], mats["coal_ash"], mats["concrete"]]
    bm = bmesh.new()
    segs = 72
    r_hole = 10.45
    r_fan = 24.5
    r_mid = 62.0
    half_ext = 180.0  # 360m x 360m square outer boundary (ZERO circular pancake edge!)

    # Concentric rings from pit hole (10.45m) -> fan edge (24.5m) -> mid yard (62m) -> 360x360m square boundary
    v_hole = []
    v_fan = []
    v_mid = []
    v_sq = []
    for i in range(segs):
        ang = 2.0 * math.pi * i / segs
        ca, sa = math.cos(ang), math.sin(ang)
        v_hole.append(bm.verts.new((r_hole * ca, r_hole * sa, -0.02)))
        v_fan.append(bm.verts.new((r_fan * ca, r_fan * sa, -0.02)))
        v_mid.append(bm.verts.new((r_mid * ca, r_mid * sa, -0.02)))
        # Project ray onto 360m x 360m square perimeter
        scale_sq = half_ext / max(abs(ca), abs(sa))
        v_sq.append(bm.verts.new((scale_sq * ca, scale_sq * sa, -0.02)))

    for i in range(segs):
        j = (i + 1) % segs
        # Radial track fan ring (R=10.45..24.5m): gritty dark coal-ash & basalt ballast
        bm.faces.new((v_hole[i], v_fan[i], v_fan[j], v_hole[j])).material_index = 1
        # Mid ring & extended 360x360m outer yard: warm compacted earth/cinder
        bm.faces.new((v_fan[i], v_mid[i], v_mid[j], v_fan[j])).material_index = 0
        bm.faces.new((v_mid[i], v_sq[i], v_sq[j], v_mid[j])).material_index = 0

    # Gritty dark coal-ash/ballast corridor strip along the East-West Mainline (Y = -43.5, X = -178..+178)
    add_box_xform(bm, (356.0, 5.2, 0.02), Matrix.Translation((0.0, -43.5, -0.008)), mat_idx=1)
    # Organic circular dark cinder/coal-dust apron under the Coal Stage & Servicing Shed work area
    add_cyl_xform(bm, 9.5, 9.5, 0.018, 24, Matrix.Translation((15.5, -26.5, -0.009)), mat_idx=1)

    # Subtle weathered concrete apron/walkway strips around Servicing Shed & West lifting bay entrance
    M_shed_pad = Matrix.Translation((25.5, -21.5, -0.005)) @ Matrix.Rotation(math.radians(-18.0), 4, "Z")
    add_box_xform(bm, (16.8, 8.8, 0.02), M_shed_pad, mat_idx=2)
    M_west_walk = Matrix.Translation((-33.0, -4.5, -0.005)) @ Matrix.Rotation(math.radians(5.0), 4, "Z")
    add_box_xform(bm, (26.0, 2.2, 0.02), M_west_walk, mat_idx=2)

    return finalize_bmesh(bm, "Yard_Ground_Apron", mat_list, uv_scale=0.06)


# ---------------------------------------------------------------------------
# 2. Sunken Circular Turntable Pit (R=10.4m) + 20m Bridge + Green Cabin
# ---------------------------------------------------------------------------


def build_turntable(mats, round_num=5, bridge_angle_deg=-132.0):
    mat_list = [
        mats["pit_oil_concrete"],  # 0: oil-stained weathered pit concrete (#4A4946)
        mats["concrete"],          # 1: coping rim & curb concrete
        mats["iron_dark"],         # 2: riveted steel girders & pivot
        mats["sleeper_wood"],      # 3: bridge deck sleepers & walkways
        mats["rail_steel"],        # 4: steel rails
        mats["cabin_green"],       # 5: dark-green timber operator cabin
        mats["white_trim"],        # 6: white window frames
        mats["glass_dark"],        # 7: cabin glass
        mats["roof_slate"],        # 8: cabin slate roof
        mats["yellow_safety"],     # 9: yellow safety handrail stripes
    ]
    bm = bmesh.new()
    segs = 64
    r_pit = 10.40
    r_rim_out = 11.35
    z_floor = -1.30

    c_vert = bm.verts.new((0.0, 0.0, z_floor - 0.12))
    ring_floor = [bm.verts.new(polar(r_pit, 360.0 * i / segs, z_floor)) for i in range(segs)]
    for i in range(segs):
        j = (i + 1) % segs
        f = bm.faces.new((c_vert, ring_floor[i], ring_floor[j]))
        f.material_index = 0

    ring_top_in = [bm.verts.new(polar(r_pit, 360.0 * i / segs, 0.07)) for i in range(segs)]
    ring_top_out = [bm.verts.new(polar(r_rim_out, 360.0 * i / segs, 0.07)) for i in range(segs)]
    ring_lip_bot = [bm.verts.new(polar(r_rim_out, 360.0 * i / segs, -0.05)) for i in range(segs)]
    for i in range(segs):
        j = (i + 1) % segs
        bm.faces.new((ring_floor[i], ring_top_in[i], ring_top_in[j], ring_floor[j])).material_index = 0
        bm.faces.new((ring_top_in[i], ring_top_out[i], ring_top_out[j], ring_top_in[j])).material_index = 1
        bm.faces.new((ring_top_out[i], ring_lip_bot[i], ring_lip_bot[j], ring_top_out[j])).material_index = 1

    # 16 radial concrete drainage ribs + inner drainage ring curb on pit floor
    for k in range(16):
        ang_rib = k * 22.5
        M_rib = Matrix.Translation(polar(5.5, ang_rib, z_floor + 0.03)) @ Matrix.Rotation(math.radians(ang_rib), 4, "Z")
        add_box_xform(bm, (7.0, 0.22, 0.08), M_rib, mat_idx=1)

    # Center concrete pivot drum + bolted steel pivot housing + grease cap
    add_cyl_xform(bm, 2.05, 1.85, 0.55, 32, Matrix.Translation((0, 0, z_floor + 0.28)), mat_idx=1)
    add_cyl_xform(bm, 1.15, 0.95, 0.42, 24, Matrix.Translation((0, 0, z_floor + 0.72)), mat_idx=2)
    add_cyl_xform(bm, 1.32, 1.32, 0.10, 24, Matrix.Translation((0, 0, z_floor + 0.56)), mat_idx=2)
    add_cyl_xform(bm, 0.45, 0.38, 0.22, 16, Matrix.Translation((0, 0, z_floor + 1.00)), mat_idx=2)

    # Circular pit ring rail (R = 9.4m) on concrete ring curb + dark steel rail
    r_rail = 9.40
    for i in range(segs):
        a0 = 360.0 * i / segs
        a1 = 360.0 * (i + 1) / segs
        add_quad_prism(
            bm,
            [polar(r_rail - 0.30, a0, z_floor), polar(r_rail + 0.30, a0, z_floor),
             polar(r_rail + 0.30, a1, z_floor), polar(r_rail - 0.30, a1, z_floor)],
            [polar(r_rail - 0.26, a0, z_floor + 0.16), polar(r_rail + 0.26, a0, z_floor + 0.16),
             polar(r_rail + 0.26, a1, z_floor + 0.16), polar(r_rail - 0.26, a1, z_floor + 0.16)],
            mat_idx=1,
        )
        add_quad_prism(
            bm,
            [polar(r_rail - 0.055, a0, z_floor + 0.16), polar(r_rail + 0.055, a0, z_floor + 0.16),
             polar(r_rail + 0.055, a1, z_floor + 0.16), polar(r_rail - 0.055, a1, z_floor + 0.16)],
            [polar(r_rail - 0.055, a0, z_floor + 0.30), polar(r_rail + 0.055, a0, z_floor + 0.30),
             polar(r_rail + 0.055, a1, z_floor + 0.30), polar(r_rail - 0.055, a1, z_floor + 0.30)],
            mat_idx=2,
        )
        # Bright steel railhead top strip
        add_quad_prism(
            bm,
            [polar(r_rail - 0.04, a0, z_floor + 0.30), polar(r_rail + 0.04, a0, z_floor + 0.30),
             polar(r_rail + 0.04, a1, z_floor + 0.30), polar(r_rail - 0.04, a1, z_floor + 0.30)],
            [polar(r_rail - 0.04, a0, z_floor + 0.33), polar(r_rail + 0.04, a0, z_floor + 0.33),
             polar(r_rail + 0.04, a1, z_floor + 0.33), polar(r_rail - 0.04, a1, z_floor + 0.33)],
            mat_idx=4,
        )

    # --- 20.0m x 2.8m Steel Plate-Girder Turntable Bridge ---
    ang = math.radians(bridge_angle_deg)
    M_br = Matrix.Rotation(ang, 4, "Z")

    for side in (-1.0, 1.0):
        add_box_xform(bm, (10.0, 0.16, 1.05), M_br @ Matrix.Translation((0.0, side * 0.82, -0.58)), mat_idx=2)
        for end in (-1.0, 1.0):
            add_box_xform(bm, (5.1, 0.16, 0.72), M_br @ Matrix.Translation((end * 7.45, side * 0.82, -0.42)), mat_idx=2)
        add_box_xform(bm, (20.2, 0.32, 0.08), M_br @ Matrix.Translation((0.0, side * 0.82, -0.06)), mat_idx=2)
        for xi in range(-9, 10, 2):
            add_box_xform(bm, (0.08, 0.26, 0.85), M_br @ Matrix.Translation((xi * 1.0, side * 0.82, -0.50)), mat_idx=2)

    for xi in range(-24, 25):
        add_box_xform(bm, (0.20, 2.80, 0.12), M_br @ Matrix.Translation((xi * 0.41, 0.0, 0.00)), mat_idx=3)

    for side in (-1.0, 1.0):
        add_box_xform(bm, (20.1, 0.62, 0.06), M_br @ Matrix.Translation((0.0, side * 1.15, 0.05)), mat_idx=3)

    half_g = 1.067 / 2.0
    for side in (-1.0, 1.0):
        add_box_xform(bm, (20.3, 0.07, 0.12), M_br @ Matrix.Translation((0.0, side * half_g, 0.10)), mat_idx=4)

    for end in (-1.0, 1.0):
        for side in (-1.0, 1.0):
            add_cyl_xform(
                bm, 0.34, 0.34, 0.14, 16,
                M_br @ Matrix.Translation((end * 9.40, side * 0.95, z_floor + 0.60)) @ Matrix.Rotation(math.pi / 2, 4, "X"),
                mat_idx=2,
            )

    # Yellow/Black striped safety handrails along bridge
    for side in (-1.0, 1.0):
        for xi in range(-10, 11):
            x = xi * 0.98
            if side > 0 and -8.2 <= x <= -4.4:
                continue
            add_box_xform(bm, (0.06, 0.06, 1.05), M_br @ Matrix.Translation((x, side * 1.44, 0.58)), mat_idx=2)
            # Alternating yellow/black top rail segments
            if xi < 10:
                if side > 0 and -8.2 <= (x + 0.49) <= -4.4:
                    continue
                stripe_mat = 9 if (xi % 2 == 0) else 2
                add_box_xform(bm, (0.98, 0.06, 0.08), M_br @ Matrix.Translation((x + 0.49, side * 1.44, 1.08)), mat_idx=stripe_mat)
                add_box_xform(bm, (0.98, 0.05, 0.05), M_br @ Matrix.Translation((x + 0.49, side * 1.44, 0.62)), mat_idx=2)

    # --- Dark-Green Timber Operator Cabin (3.2 x 2.2 x 2.7 m) ---
    cab_cx, cab_cy = -6.4, 2.35
    for bx in (-7.7, -6.4, -5.1):
        add_box_xform(bm, (0.14, 2.2, 0.25), M_br @ Matrix.Translation((bx, 1.95, -0.10)), mat_idx=2)
    add_box_xform(bm, (3.25, 2.25, 0.14), M_br @ Matrix.Translation((cab_cx, cab_cy, 0.08)), mat_idx=3)
    add_box_xform(bm, (3.15, 2.15, 1.05), M_br @ Matrix.Translation((cab_cx, cab_cy, 0.66)), mat_idx=5)
    for sx in (-1.50, 1.50):
        for sy in (-1.00, 1.00):
            add_box_xform(bm, (0.14, 0.14, 1.25), M_br @ Matrix.Translation((cab_cx + sx, cab_cy + sy, 1.78)), mat_idx=5)
    add_box_xform(bm, (2.96, 1.96, 1.10), M_br @ Matrix.Translation((cab_cx, cab_cy, 1.74)), mat_idx=7)
    for sy in (-1.01, 1.01):
        for mx in (-0.75, 0.0, 0.75):
            add_box_xform(bm, (0.06, 0.08, 1.12), M_br @ Matrix.Translation((cab_cx + mx, cab_cy + sy, 1.74)), mat_idx=6)
        add_box_xform(bm, (3.00, 0.08, 0.06), M_br @ Matrix.Translation((cab_cx, cab_cy + sy, 1.20)), mat_idx=6)
        add_box_xform(bm, (3.00, 0.08, 0.06), M_br @ Matrix.Translation((cab_cx, cab_cy + sy, 2.28)), mat_idx=6)
    add_box_xform(bm, (3.20, 2.20, 0.22), M_br @ Matrix.Translation((cab_cx, cab_cy, 2.40)), mat_idx=5)
    for slope_s in (-1.0, 1.0):
        M_roof = (
            M_br
            @ Matrix.Translation((cab_cx, cab_cy + slope_s * 0.62, 2.66))
            @ Matrix.Rotation(slope_s * math.radians(-22.0), 4, "X")
        )
        add_box_xform(bm, (3.60, 1.38, 0.09), M_roof, mat_idx=8)
    for st in range(6):
        add_box_xform(
            bm, (0.75, 0.26, 0.06),
            M_br @ Matrix.Translation((cab_cx + 1.95 + st * 0.14, cab_cy - 0.45, -0.05 - st * 0.20)),
            mat_idx=2,
        )

    return finalize_bmesh(bm, "Turntable_Pit_And_Bridge", mat_list, uv_scale=0.35)


# ---------------------------------------------------------------------------
# 3. 19-Stall 3-Zone Reinforced-Concrete Roundhouse + Grid Sash + 38 Chimneys
# ---------------------------------------------------------------------------


def add_arc_window_grid(bm, r_pos, a0, a1, z0, z1, n_cols, n_rows, mat_sash=2, mat_glass=3):
    """Add dark-teal industrial steel-sash grid mullions + glass pane along a curved bay."""
    # Backing glass strip
    add_quad_prism(
        bm,
        [polar(r_pos - 0.05, a0, z0), polar(r_pos + 0.05, a0, z0),
         polar(r_pos + 0.05, a1, z0), polar(r_pos - 0.05, a1, z0)],
        [polar(r_pos - 0.05, a0, z1), polar(r_pos + 0.05, a0, z1),
         polar(r_pos + 0.05, a1, z1), polar(r_pos - 0.05, a1, z1)],
        mat_idx=mat_glass,
    )
    # Horizontal muntins (including top/bottom frames)
    for r in range(n_rows + 1):
        z = z0 + (z1 - z0) * (r / n_rows)
        th = 0.09 if (r == 0 or r == n_rows) else 0.05
        add_quad_prism(
            bm,
            [polar(r_pos - 0.09, a0, z - th * 0.5), polar(r_pos + 0.09, a0, z - th * 0.5),
             polar(r_pos + 0.09, a1, z - th * 0.5), polar(r_pos - 0.09, a1, z - th * 0.5)],
            [polar(r_pos - 0.09, a0, z + th * 0.5), polar(r_pos + 0.09, a0, z + th * 0.5),
             polar(r_pos + 0.09, a1, z + th * 0.5), polar(r_pos - 0.09, a1, z + th * 0.5)],
            mat_idx=mat_sash,
        )
    # Vertical mullions
    for c in range(n_cols + 1):
        ang = a0 + (a1 - a0) * (c / n_cols)
        rad = math.radians(ang)
        tw = 0.09 if (c == 0 or c == n_cols) else 0.05
        M = Matrix.Translation(polar(r_pos, ang, 0.5 * (z0 + z1))) @ Matrix.Rotation(rad, 4, "Z")
        add_box_xform(bm, (0.18, tw, z1 - z0), M, mat_idx=mat_sash)


def add_mushroom_chimney(bm, x, y, z_roof, mat_metal=5, mat_concrete=0, mat_soot=6):
    """
    Authentic Taihoku Roundhouse sturdy mushroom-capped cylindrical smokestack (02, 03, 06):
      - dark weathered soot ring on roof around base (r=0.88m)
      - wider flared concrete roof collar (r1=0.62m -> r2=0.46m, H=0.55m)
      - sturdier cylindrical sheet-metal shaft (r=0.37m, H=2.10m -> total shaft ~2.65m)
      - dark soot collar under cap + 4 sturdy vent struts
      - bold flared conical mushroom rain cap (r=0.78m)
    """
    # Weathered dark soot ring on roof around chimney base
    add_cyl_xform(bm, 0.88, 0.85, 0.03, 18, Matrix.Translation((x, y, z_roof + 0.015)), mat_idx=mat_soot)
    # Wider flared concrete roof collar seated into roof
    add_cyl_xform(bm, 0.62, 0.46, 0.55, 16, Matrix.Translation((x, y, z_roof + 0.25)), mat_idx=mat_concrete)
    # Sturdier cylindrical galvanized sheet-metal shaft (r=0.37m)
    add_cyl_xform(bm, 0.38, 0.365, 2.05, 16, Matrix.Translation((x, y, z_roof + 0.52 + 1.025)), mat_idx=mat_metal)
    # Dark soot collar lip at top of shaft underneath rain cap
    add_cyl_xform(bm, 0.42, 0.42, 0.14, 16, Matrix.Translation((x, y, z_roof + 2.60)), mat_idx=mat_soot)
    # 4 sturdy vertical support struts holding rain cap above open flue gap
    z_strut = z_roof + 2.86
    for k in range(4):
        ang = math.radians(k * 90.0 + 45.0)
        sx = x + 0.35 * math.cos(ang)
        sy = y + 0.35 * math.sin(ang)
        add_box_xform(bm, (0.08, 0.08, 0.44), Matrix.Translation((sx, sy, z_strut)), mat_idx=mat_soot)
    # Bold flared conical mushroom rain cap (r = 0.78m)
    add_cyl_xform(bm, 0.78, 0.10, 0.38, 18, Matrix.Translation((x, y, z_roof + 3.22)), mat_idx=mat_metal)


def build_roundhouse_shell(mats, round_num=6):
    mat_list = [
        mats["concrete"],       # 0: weathered light-grey concrete
        mats["roof_slate"],     # 1: dark charcoal slate roof
        mats["steel_sash"],     # 2: dark-teal steel-sash mullions
        mats["glass_dark"],     # 3: industrial window glass
        mats["concrete_dark"],  # 4: darker concrete pit floor & shadows
        mats["chimney_metal"],  # 5: weathered galvanized steel
        mats["soot_dark"],      # 6: dark soot collars & roof soot rings
        mats["white_trim"],     # 7: crisp stall number plaque backing
        mats["lamp_glow"],      # 8: warm interior industrial overhead lamp glow
    ]
    bm = bmesh.new()

    def stall_angles(stall_idx):
        a_start = 185.0 - (stall_idx - 1) * 10.0
        a_end = 185.0 - stall_idx * 10.0
        return a_start, a_end, 0.5 * (a_start + a_end)

    # Concrete floor slab + visible locomotive inspection pits + overhead industrial lamps inside all 19 stalls
    for i in range(1, 20):
        a0, a1, amid = stall_angles(i)
        r_in = 20.4 if i <= 3 else 22.9
        r_out = 49.1 if i >= 16 else 46.1
        # Lighter weathered concrete floor slab for realistic interior bounce
        add_quad_prism(
            bm,
            [polar(r_in, a0, -0.05), polar(r_out, a0, -0.05), polar(r_out, a1, -0.05), polar(r_in, a1, -0.05)],
            [polar(r_in, a0, 0.04), polar(r_out, a0, 0.04), polar(r_out, a1, 0.04), polar(r_in, a1, 0.04)],
            mat_idx=0,
        )
        # Locomotive inspection pit (dark recessed pit channel + raised concrete pit curbs between rails)
        rad_m = math.radians(amid)
        r_pit_start = r_in + 1.8
        r_pit_end = r_out - 3.2
        r_pit_mid = 0.5 * (r_pit_start + r_pit_end)
        pit_len = r_pit_end - r_pit_start
        M_pit = Matrix.Translation(polar(r_pit_mid, amid, 0.0)) @ Matrix.Rotation(rad_m, 4, "Z")
        add_box_xform(bm, (pit_len, 0.92, 0.05), M_pit @ Matrix.Translation((0, 0, 0.035)), mat_idx=6)
        for side in (-1.0, 1.0):
            add_box_xform(bm, (pit_len, 0.16, 0.09), M_pit @ Matrix.Translation((0, side * 0.54, 0.06)), mat_idx=4)
        # Subtle warm industrial overhead pendant lamp reflectors inside stalls
        z_lamp = 8.1 if i <= 3 else (5.55 if i <= 15 else 6.4)
        for r_l in (28.5, 37.5):
            lx, ly, _ = polar(r_l, amid, 0.0)
            add_cyl_xform(bm, 0.03, 0.03, 0.55, 6, Matrix.Translation((lx, ly, z_lamp + 0.28)), mat_idx=6)
            add_cyl_xform(bm, 0.34, 0.10, 0.16, 12, Matrix.Translation((lx, ly, z_lamp)), mat_idx=2)
            add_cyl_xform(bm, 0.14, 0.14, 0.10, 10, Matrix.Translation((lx, ly, z_lamp - 0.08)), mat_idx=8)

    # --- ZONE 1: Stalls 1-3 (West Lifting Bay, 185..155 deg) ---
    r_in_1, r_out_1 = 20.5, 46.0
    z_portal_1, z_eave_1, z_parapet_1 = 5.20, 9.20, 9.55

    for k in range(4):
        ang = 185.0 - k * 10.0
        rad = math.radians(ang)
        add_box_xform(bm, (0.65, 0.50, z_eave_1), Matrix.Translation(polar(r_in_1 + 0.25, ang, z_eave_1 * 0.5)) @ Matrix.Rotation(rad, 4, "Z"), mat_idx=0)
        add_box_xform(bm, (0.60, 0.50, z_eave_1), Matrix.Translation(polar(r_out_1 - 0.25, ang, z_eave_1 * 0.5)) @ Matrix.Rotation(rad, 4, "Z"), mat_idx=0)

    for i in range(1, 4):
        a0, a1, amid = stall_angles(i)
        add_quad_prism(
            bm,
            [polar(r_in_1, a0, z_portal_1), polar(r_in_1 + 0.45, a0, z_portal_1),
             polar(r_in_1 + 0.45, a1, z_portal_1), polar(r_in_1, a1, z_portal_1)],
            [polar(r_in_1, a0, 5.55), polar(r_in_1 + 0.45, a0, 5.55),
             polar(r_in_1 + 0.45, a1, 5.55), polar(r_in_1, a1, 5.55)],
            mat_idx=0,
        )
        # Upper clerestory grid transom (10 panes wide x 4 rows high)
        add_arc_window_grid(bm, r_in_1 + 0.20, a0, a1, 5.55, 8.65, n_cols=8, n_rows=4, mat_sash=2, mat_glass=3)
        add_quad_prism(
            bm,
            [polar(r_in_1 - 0.10, a0, 8.65), polar(r_in_1 + 0.45, a0, 8.65),
             polar(r_in_1 + 0.45, a1, 8.65), polar(r_in_1 - 0.10, a1, 8.65)],
            [polar(r_in_1 - 0.10, a0, z_parapet_1), polar(r_in_1 + 0.45, a0, z_parapet_1),
             polar(r_in_1 + 0.45, a1, z_parapet_1), polar(r_in_1 - 0.10, a1, z_parapet_1)],
            mat_idx=0,
        )
        # Flat roof slab (Z = 9.20 -> 9.00)
        add_quad_prism(
            bm,
            [polar(r_in_1, a0, z_eave_1 - 0.30), polar(r_out_1, a0, z_eave_1 - 0.50),
             polar(r_out_1, a1, z_eave_1 - 0.50), polar(r_in_1, a1, z_eave_1 - 0.30)],
            [polar(r_in_1, a0, z_eave_1), polar(r_out_1, a0, z_eave_1 - 0.20),
             polar(r_out_1, a1, z_eave_1 - 0.20), polar(r_in_1, a1, z_eave_1)],
            mat_idx=1,
        )
        # Outer curved wall with multi-pane industrial grid windows
        add_quad_prism(
            bm,
            [polar(r_out_1 - 0.40, a0, 0.0), polar(r_out_1, a0, 0.0),
             polar(r_out_1, a1, 0.0), polar(r_out_1 - 0.40, a1, 0.0)],
            [polar(r_out_1 - 0.40, a0, 1.6), polar(r_out_1, a0, 1.6),
             polar(r_out_1, a1, 1.6), polar(r_out_1 - 0.40, a1, 1.6)],
            mat_idx=0,
        )
        add_arc_window_grid(bm, r_out_1 - 0.20, a0, a1, 1.6, 8.2, n_cols=8, n_rows=6, mat_sash=2, mat_glass=3)
        add_quad_prism(
            bm,
            [polar(r_out_1 - 0.40, a0, 8.2), polar(r_out_1 + 0.08, a0, 8.2),
             polar(r_out_1 + 0.08, a1, 8.2), polar(r_out_1 - 0.40, a1, 8.2)],
            [polar(r_out_1 - 0.40, a0, 9.40), polar(r_out_1 + 0.08, a0, 9.40),
             polar(r_out_1 + 0.08, a1, 9.40), polar(r_out_1 - 0.40, a1, 9.40)],
            mat_idx=0,
        )
        # 2 Mushroom-capped smokestacks per stall (inner R=27.5, outer R=39.5)
        for r_ch in (27.5, 39.5):
            z_r = z_eave_1 - 0.20 * ((r_ch - r_in_1) / (r_out_1 - r_in_1))
            cx, cy, _ = polar(r_ch, amid, 0.0)
            add_mushroom_chimney(bm, cx, cy, z_r)
        # Parapet concrete coping lip & radial roof expansion seam
        add_quad_prism(
            bm,
            [polar(r_in_1 - 0.16, a0, z_parapet_1), polar(r_in_1 + 0.50, a0, z_parapet_1),
             polar(r_in_1 + 0.50, a1, z_parapet_1), polar(r_in_1 - 0.16, a1, z_parapet_1)],
            [polar(r_in_1 - 0.16, a0, z_parapet_1 + 0.10), polar(r_in_1 + 0.50, a0, z_parapet_1 + 0.10),
             polar(r_in_1 + 0.50, a1, z_parapet_1 + 0.10), polar(r_in_1 - 0.16, a1, z_parapet_1 + 0.10)],
            mat_idx=0,
        )
        M_seam = Matrix.Translation(polar(33.25, a0, z_eave_1 - 0.08)) @ Matrix.Rotation(math.radians(a0), 4, "Z")
        add_box_xform(bm, (r_out_1 - r_in_1 - 0.6, 0.12, 0.07), M_seam, mat_idx=6)
        # Crisp stall number plaque (Stalls 1-3)
        M_plq = Matrix.Translation(polar(r_in_1 - 0.04, amid, 5.38)) @ Matrix.Rotation(math.radians(amid), 4, "Z")
        add_box_xform(bm, (0.06, 0.56, 0.30), M_plq, mat_idx=2)
        add_box_xform(bm, (0.07, 0.44, 0.22), M_plq, mat_idx=7)

    # West end wall (185 deg, R=20.5..46.0) with 7 tall multi-pane steel-sash windows
    ang_w = math.radians(185.0)
    for z0, z1 in [(0.0, 1.35), (8.45, z_parapet_1)]:
        M_w = Matrix.Translation(polar(0.5 * (r_in_1 + r_out_1), 185.0, 0.5 * (z0 + z1))) @ Matrix.Rotation(ang_w, 4, "Z")
        add_box_xform(bm, (r_out_1 - r_in_1, 0.42, z1 - z0), M_w, mat_idx=0)
    n_bays_w = 7
    step_r = (r_out_1 - r_in_1) / n_bays_w
    for b in range(n_bays_w + 1):
        rb = r_in_1 + b * step_r
        M_pil = Matrix.Translation(polar(rb, 185.0, 4.90)) @ Matrix.Rotation(ang_w, 4, "Z")
        add_box_xform(bm, (0.52, 0.48, 7.20), M_pil, mat_idx=0)
    for b in range(n_bays_w):
        rb_mid = r_in_1 + (b + 0.5) * step_r
        win_w = step_r - 0.46
        M_gl = Matrix.Translation(polar(rb_mid, 185.0, 4.90)) @ Matrix.Rotation(ang_w, 4, "Z")
        add_box_xform(bm, (win_w, 0.14, 7.10), M_gl, mat_idx=3)
        # Grid mullions inside each of the 7 tall West wall windows
        for c in range(1, 4):
            off_r = -0.5 * win_w + win_w * (c / 4.0)
            M_m = Matrix.Translation(polar(rb_mid + off_r, 185.0, 4.90)) @ Matrix.Rotation(ang_w, 4, "Z")
            add_box_xform(bm, (0.06, 0.22, 7.10), M_m, mat_idx=2)
        for r in range(7):
            zm = 1.35 + 7.10 * (r / 6.0)
            M_m = Matrix.Translation(polar(rb_mid, 185.0, zm)) @ Matrix.Rotation(ang_w, 4, "Z")
            add_box_xform(bm, (win_w, 0.22, 0.07), M_m, mat_idx=2)

    # Divider wall between Zone 1 and Zone 2 (155 deg)
    ang_12 = math.radians(155.0)
    add_box_xform(bm, (r_out_1 - r_in_1, 0.36, 3.70), Matrix.Translation(polar(0.5 * (r_in_1 + r_out_1), 155.0, 7.65)) @ Matrix.Rotation(ang_12, 4, "Z"), mat_idx=0)
    add_box_xform(bm, (2.6, 0.42, 9.50), Matrix.Translation(polar(21.75, 155.0, 4.75)) @ Matrix.Rotation(ang_12, 4, "Z"), mat_idx=0)

    # --- ZONE 2: Stalls 4-15 (Curved Clerestory Arc, 12 stalls, 155..35 deg) ---
    r_in_2, r_out_2 = 23.0, 46.0
    r_cl_in, r_cl_out = 29.0, 39.0
    z_portal_2, z_eave_2, z_cl_top = 5.00, 6.00, 7.80

    for k in range(13):
        ang = 155.0 - k * 10.0
        rad = math.radians(ang)
        add_box_xform(bm, (0.55, 0.45, z_eave_2), Matrix.Translation(polar(r_in_2 + 0.22, ang, z_eave_2 * 0.5)) @ Matrix.Rotation(rad, 4, "Z"), mat_idx=0)
        add_box_xform(bm, (0.55, 0.48, 5.90), Matrix.Translation(polar(r_out_2 - 0.22, ang, 2.95)) @ Matrix.Rotation(rad, 4, "Z"), mat_idx=0)

    for i in range(4, 16):
        a0, a1, amid = stall_angles(i)
        # Inner portal horizontal steel-sash grid transom (Z = 5.00..5.82)
        add_arc_window_grid(bm, r_in_2 + 0.20, a0, a1, z_portal_2, 5.82, n_cols=6, n_rows=2, mat_sash=2, mat_glass=3)
        add_quad_prism(
            bm,
            [polar(r_in_2 - 0.12, a0, 5.82), polar(r_in_2 + 0.42, a0, 5.82),
             polar(r_in_2 + 0.42, a1, 5.82), polar(r_in_2 - 0.12, a1, 5.82)],
            [polar(r_in_2 - 0.12, a0, 6.14), polar(r_in_2 + 0.42, a0, 6.14),
             polar(r_in_2 + 0.42, a1, 6.14), polar(r_in_2 - 0.12, a1, 6.14)],
            mat_idx=0,
        )
        # Inner lower roof deck
        add_quad_prism(
            bm,
            [polar(r_in_2, a0, 5.85), polar(r_cl_in, a0, 6.00),
             polar(r_cl_in, a1, 6.00), polar(r_in_2, a1, 5.85)],
            [polar(r_in_2, a0, 6.05), polar(r_cl_in, a0, 6.20),
             polar(r_cl_in, a1, 6.20), polar(r_in_2, a1, 6.05)],
            mat_idx=1,
        )
        # Clerestory monitor inner & outer multi-pane steel-sash windows
        for rc in (r_cl_in, r_cl_out):
            add_arc_window_grid(bm, rc, a0, a1, 6.15, 7.55, n_cols=8, n_rows=3, mat_sash=2, mat_glass=3)
            add_quad_prism(
                bm,
                [polar(rc - 0.18, a0, 7.55), polar(rc + 0.18, a0, 7.55),
                 polar(rc + 0.18, a1, 7.55), polar(rc - 0.18, a1, 7.55)],
                [polar(rc - 0.18, a0, z_cl_top), polar(rc + 0.18, a0, z_cl_top),
                 polar(rc + 0.18, a1, z_cl_top), polar(rc - 0.18, a1, z_cl_top)],
                mat_idx=0,
            )
        # Clerestory roof slab
        add_quad_prism(
            bm,
            [polar(r_cl_in - 0.25, a0, 7.62), polar(r_cl_out + 0.25, a0, 7.62),
             polar(r_cl_out + 0.25, a1, 7.62), polar(r_cl_in - 0.25, a1, 7.62)],
            [polar(r_cl_in - 0.25, a0, 7.86), polar(r_cl_out + 0.25, a0, 7.86),
             polar(r_cl_out + 0.25, a1, 7.86), polar(r_cl_in - 0.25, a1, 7.86)],
            mat_idx=1,
        )
        # Outer lower roof deck
        add_quad_prism(
            bm,
            [polar(r_cl_out, a0, 5.95), polar(r_out_2 + 0.20, a0, 5.62),
             polar(r_out_2 + 0.20, a1, 5.62), polar(r_cl_out, a1, 5.95)],
            [polar(r_cl_out, a0, 6.15), polar(r_out_2 + 0.20, a0, 5.82),
             polar(r_out_2 + 0.20, a1, 5.82), polar(r_cl_out, a1, 6.15)],
            mat_idx=1,
        )
        # Outer curved concrete wall + multi-pane grid windows
        add_quad_prism(
            bm,
            [polar(r_out_2 - 0.36, a0, 0.0), polar(r_out_2, a0, 0.0),
             polar(r_out_2, a1, 0.0), polar(r_out_2 - 0.36, a1, 0.0)],
            [polar(r_out_2 - 0.36, a0, 1.45), polar(r_out_2, a0, 1.45),
             polar(r_out_2, a1, 1.45), polar(r_out_2 - 0.36, a1, 1.45)],
            mat_idx=0,
        )
        add_arc_window_grid(bm, r_out_2 - 0.18, a0, a1, 1.45, 4.85, n_cols=8, n_rows=4, mat_sash=2, mat_glass=3)
        add_quad_prism(
            bm,
            [polar(r_out_2 - 0.36, a0, 4.85), polar(r_out_2 + 0.08, a0, 4.85),
             polar(r_out_2 + 0.08, a1, 4.85), polar(r_out_2 - 0.36, a1, 4.85)],
            [polar(r_out_2 - 0.36, a0, 5.85), polar(r_out_2 + 0.08, a0, 5.85),
             polar(r_out_2 + 0.08, a1, 5.85), polar(r_out_2 - 0.36, a1, 5.85)],
            mat_idx=0,
        )
        # 2 Mushroom-capped smokestacks per stall (inner on lower deck R=26.6m, outer on clerestory edge R=38.0m)
        cx1, cy1, _ = polar(26.6, amid, 0.0)
        add_mushroom_chimney(bm, cx1, cy1, 6.14)
        cx2, cy2, _ = polar(38.0, amid, 0.0)
        add_mushroom_chimney(bm, cx2, cy2, 7.86)
        # Parapet concrete coping lip & radial roof tar-paper expansion seams
        add_quad_prism(
            bm,
            [polar(r_in_2 - 0.16, a0, 6.14), polar(r_in_2 + 0.46, a0, 6.14),
             polar(r_in_2 + 0.46, a1, 6.14), polar(r_in_2 - 0.16, a1, 6.14)],
            [polar(r_in_2 - 0.16, a0, 6.23), polar(r_in_2 + 0.46, a0, 6.23),
             polar(r_in_2 + 0.46, a1, 6.23), polar(r_in_2 - 0.16, a1, 6.23)],
            mat_idx=0,
        )
        M_seam_cl = Matrix.Translation(polar(34.0, a0, 7.88)) @ Matrix.Rotation(math.radians(a0), 4, "Z")
        add_box_xform(bm, (r_cl_out - r_cl_in + 0.4, 0.11, 0.06), M_seam_cl, mat_idx=6)
        M_seam_lo = Matrix.Translation(polar(26.0, a0, 6.14)) @ Matrix.Rotation(math.radians(a0), 4, "Z")
        add_box_xform(bm, (r_cl_in - r_in_2 - 0.2, 0.11, 0.06), M_seam_lo, mat_idx=6)
        # Crisp stall number plaque (Stalls 4-15) + interior radial truss beam + outer downspout
        if round_num >= 3:
            M_plq = Matrix.Translation(polar(r_in_2 - 0.15, amid, 5.98)) @ Matrix.Rotation(math.radians(amid), 4, "Z")
            add_box_xform(bm, (0.06, 0.56, 0.30), M_plq, mat_idx=2)
            add_box_xform(bm, (0.07, 0.44, 0.22), M_plq, mat_idx=7)
            # Exposed interior radial roof beam between piers
            M_bm = Matrix.Translation(polar(34.5, a0, 5.65)) @ Matrix.Rotation(math.radians(a0), 4, "Z")
            add_box_xform(bm, (22.0, 0.24, 0.38), M_bm, mat_idx=0)
            # Outer rainwater downspout on every 2nd pier
            if i % 2 == 0:
                dx, dy, _ = polar(r_out_2 + 0.14, a0, 0.0)
                add_cyl_xform(bm, 0.06, 0.06, 5.75, 8, Matrix.Translation((dx, dy, 2.88)), mat_idx=5)

    # --- ZONE 3: Stalls 16-19 (East Wide Gabled Hall, 4 stalls, 35..-5 deg) ---
    r_in_3, r_out_3, r_ridge_3 = 23.0, 49.0, 36.0
    z_eave_3, z_ridge_3 = 5.80, 8.65

    for k in range(1, 5):
        ang = 35.0 - k * 10.0
        rad = math.radians(ang)
        add_box_xform(bm, (0.55, 0.45, z_eave_3), Matrix.Translation(polar(r_in_3 + 0.22, ang, z_eave_3 * 0.5)) @ Matrix.Rotation(rad, 4, "Z"), mat_idx=0)
        add_box_xform(bm, (0.55, 0.48, z_eave_3), Matrix.Translation(polar(r_out_3 - 0.22, ang, z_eave_3 * 0.5)) @ Matrix.Rotation(rad, 4, "Z"), mat_idx=0)

    for i in range(16, 20):
        a0, a1, amid = stall_angles(i)
        add_quad_prism(
            bm,
            [polar(r_in_3 - 0.08, a0, 5.00), polar(r_in_3 + 0.42, a0, 5.00),
             polar(r_in_3 + 0.42, a1, 5.00), polar(r_in_3 - 0.08, a1, 5.00)],
            [polar(r_in_3 - 0.08, a0, z_eave_3), polar(r_in_3 + 0.42, a0, z_eave_3),
             polar(r_in_3 + 0.42, a1, z_eave_3), polar(r_in_3 - 0.08, a1, z_eave_3)],
            mat_idx=0,
        )
        # Inner & outer pitched gable roof slopes
        add_quad_prism(
            bm,
            [polar(r_in_3 - 0.35, a0, z_eave_3 - 0.22), polar(r_ridge_3, a0, z_ridge_3 - 0.22),
             polar(r_ridge_3, a1, z_ridge_3 - 0.22), polar(r_in_3 - 0.35, a1, z_eave_3 - 0.22)],
            [polar(r_in_3 - 0.35, a0, z_eave_3), polar(r_ridge_3, a0, z_ridge_3),
             polar(r_ridge_3, a1, z_ridge_3), polar(r_in_3 - 0.35, a1, z_eave_3)],
            mat_idx=1,
        )
        add_quad_prism(
            bm,
            [polar(r_ridge_3, a0, z_ridge_3 - 0.22), polar(r_out_3 + 0.35, a0, z_eave_3 - 0.22),
             polar(r_out_3 + 0.35, a1, z_eave_3 - 0.22), polar(r_ridge_3, a1, z_ridge_3 - 0.22)],
            [polar(r_ridge_3, a0, z_ridge_3), polar(r_out_3 + 0.35, a0, z_eave_3),
             polar(r_out_3 + 0.35, a1, z_eave_3), polar(r_ridge_3, a1, z_ridge_3)],
            mat_idx=1,
        )
        # Outer wall with grid windows
        add_quad_prism(
            bm,
            [polar(r_out_3 - 0.36, a0, 0.0), polar(r_out_3, a0, 0.0),
             polar(r_out_3, a1, 0.0), polar(r_out_3 - 0.36, a1, 0.0)],
            [polar(r_out_3 - 0.36, a0, 1.5), polar(r_out_3, a0, 1.5),
             polar(r_out_3, a1, 1.5), polar(r_out_3 - 0.36, a1, 1.5)],
            mat_idx=0,
        )
        add_arc_window_grid(bm, r_out_3 - 0.18, a0, a1, 1.5, 4.7, n_cols=8, n_rows=4, mat_sash=2, mat_glass=3)
        add_quad_prism(
            bm,
            [polar(r_out_3 - 0.36, a0, 4.7), polar(r_out_3 + 0.08, a0, 4.7),
             polar(r_out_3 + 0.08, a1, 4.7), polar(r_out_3 - 0.36, a1, 4.7)],
            [polar(r_out_3 - 0.36, a0, z_eave_3), polar(r_out_3 + 0.08, a0, z_eave_3),
             polar(r_out_3 + 0.08, a1, z_eave_3), polar(r_out_3 - 0.36, a1, z_eave_3)],
            mat_idx=0,
        )
        # 2 Mushroom-capped smokestacks per stall on pitched gable slopes (inner R=28.0, outer R=41.5)
        for r_ch in (28.0, 41.5):
            t_slope = 1.0 - abs(r_ch - r_ridge_3) / (r_out_3 - r_ridge_3)
            z_r = z_eave_3 + (z_ridge_3 - z_eave_3) * t_slope
            cx, cy, _ = polar(r_ch, amid, 0.0)
            add_mushroom_chimney(bm, cx, cy, z_r)

        # Zone 3 Roof Craft: 3D standing-seam / corrugated roof ribs (~0.55m spacing) + raised ridge cap
        n_ribs = 11  # ~0.55m spacing across each 10-deg bay at mid-radius 36m (~6.28m arc)
        pitch_rad = math.atan2(z_ridge_3 - z_eave_3, r_ridge_3 - r_in_3)
        slope_len_in = math.hypot(r_ridge_3 - (r_in_3 - 0.35), z_ridge_3 - z_eave_3)
        slope_len_out = math.hypot((r_out_3 + 0.35) - r_ridge_3, z_ridge_3 - z_eave_3)
        for rb in range(n_ribs):
            ang_rib = a0 + (a1 - a0) * (rb / float(n_ribs))
            rad_rib = math.radians(ang_rib)
            # Inner slope rib (sloping UP from r_in_3 to r_ridge_3)
            r_mid_in = 0.5 * (r_in_3 - 0.35 + r_ridge_3)
            z_mid_in = 0.5 * (z_eave_3 + z_ridge_3) + 0.04
            M_rin = (
                Matrix.Translation(polar(r_mid_in, ang_rib, z_mid_in))
                @ Matrix.Rotation(rad_rib, 4, "Z")
                @ Matrix.Rotation(-pitch_rad, 4, "Y")
            )
            add_box_xform(bm, (slope_len_in, 0.07, 0.08), M_rin, mat_idx=1)
            # Outer slope rib (sloping DOWN from r_ridge_3 to r_out_3)
            r_mid_out = 0.5 * (r_ridge_3 + r_out_3 + 0.35)
            z_mid_out = 0.5 * (z_ridge_3 + z_eave_3) + 0.04
            M_rout = (
                Matrix.Translation(polar(r_mid_out, ang_rib, z_mid_out))
                @ Matrix.Rotation(rad_rib, 4, "Z")
                @ Matrix.Rotation(pitch_rad, 4, "Y")
            )
            add_box_xform(bm, (slope_len_out, 0.07, 0.08), M_rout, mat_idx=1)
        # Raised ridge cap along R = 36.0
        add_quad_prism(
            bm,
            [polar(r_ridge_3 - 0.24, a0, z_ridge_3 - 0.02), polar(r_ridge_3 + 0.24, a0, z_ridge_3 - 0.02),
             polar(r_ridge_3 + 0.24, a1, z_ridge_3 - 0.02), polar(r_ridge_3 - 0.24, a1, z_ridge_3 - 0.02)],
            [polar(r_ridge_3 - 0.14, a0, z_ridge_3 + 0.16), polar(r_ridge_3 + 0.14, a0, z_ridge_3 + 0.16),
             polar(r_ridge_3 + 0.14, a1, z_ridge_3 + 0.16), polar(r_ridge_3 - 0.14, a1, z_ridge_3 + 0.16)],
            mat_idx=1,
        )
        # Crisp stall number plaque (Stalls 16-19)
        M_plq = Matrix.Translation(polar(r_in_3 - 0.10, amid, 5.42)) @ Matrix.Rotation(math.radians(amid), 4, "Z")
        add_box_xform(bm, (0.06, 0.56, 0.30), M_plq, mat_idx=2)
        add_box_xform(bm, (0.07, 0.44, 0.22), M_plq, mat_idx=7)

    # East Gable End Wall (-5 deg) & West Gable Tympanum (35 deg)
    for end_ang, is_full_wall in [(-5.0, True), (35.0, False)]:
        rad = math.radians(end_ang)
        if is_full_wall:
            M_ew = Matrix.Translation(polar(36.0, end_ang, z_eave_3 * 0.5)) @ Matrix.Rotation(rad, 4, "Z")
            add_box_xform(bm, (r_out_3 - r_in_3, 0.40, z_eave_3), M_ew, mat_idx=0)
            for wr in (27.0, 33.0, 39.0, 45.0):
                M_win = Matrix.Translation(polar(wr, end_ang, 3.0)) @ Matrix.Rotation(rad, 4, "Z")
                add_box_xform(bm, (2.6, 0.46, 2.8), M_win, mat_idx=3)
                add_box_xform(bm, (2.8, 0.43, 3.0), M_win, mat_idx=2)
                for mx in (-0.65, 0.0, 0.65):
                    add_box_xform(bm, (0.06, 0.50, 2.8), Matrix.Translation(polar(wr + mx, end_ang, 3.0)) @ Matrix.Rotation(rad, 4, "Z"), mat_idx=2)
                for mz in (2.3, 3.0, 3.7):
                    add_box_xform(bm, (2.6, 0.50, 0.06), Matrix.Translation(polar(wr, end_ang, mz)) @ Matrix.Rotation(rad, 4, "Z"), mat_idx=2)
        else:
            add_box_xform(bm, (3.1, 0.40, z_eave_3), Matrix.Translation(polar(47.5, end_ang, z_eave_3 * 0.5)) @ Matrix.Rotation(rad, 4, "Z"), mat_idx=0)

        p_in = Vector(polar(r_in_3, end_ang, z_eave_3 - 0.1))
        p_out = Vector(polar(r_out_3, end_ang, z_eave_3 - 0.1))
        p_top = Vector(polar(r_ridge_3, end_ang, z_ridge_3 - 0.08))
        n_tang = Vector((-math.sin(rad), math.cos(rad), 0.0)) * 0.20
        v0 = [bm.verts.new(p - n_tang) for p in (p_in, p_out, p_top)]
        v1 = [bm.verts.new(p + n_tang) for p in (p_in, p_out, p_top)]
        for fverts in [
            (v0[0], v0[1], v0[2]), (v1[2], v1[1], v1[0]),
            (v0[0], v1[0], v1[1], v0[1]), (v0[1], v1[1], v1[2], v0[2]), (v0[2], v1[2], v1[0], v0[0]),
        ]:
            try:
                bm.faces.new(fverts).material_index = 0
            except ValueError:
                pass
        # Gable bargeboard / fascia flashing along both sloped edges
        pitch_g = math.atan2(z_ridge_3 - z_eave_3, r_ridge_3 - r_in_3)
        len_g = math.hypot(r_ridge_3 - (r_in_3 - 0.35), z_ridge_3 - z_eave_3)
        for sgn, r_mid_g in [(-1.0, 0.5 * (r_in_3 - 0.35 + r_ridge_3)), (1.0, 0.5 * (r_ridge_3 + r_out_3 + 0.35))]:
            M_gb = (
                Matrix.Translation(polar(r_mid_g, end_ang, 0.5 * (z_eave_3 + z_ridge_3) + 0.02))
                @ Matrix.Rotation(rad, 4, "Z")
                @ Matrix.Rotation(sgn * pitch_g, 4, "Y")
            )
            add_box_xform(bm, (len_g + 0.15, 0.52, 0.24), M_gb, mat_idx=1)

    return finalize_bmesh(bm, "Taihoku_Roundhouse_Building", mat_list, uv_scale=0.22)


# ---------------------------------------------------------------------------
# 4. Water Tower & Servicing Shed
# ---------------------------------------------------------------------------


def build_water_tower(mats):
    mat_list = [mats["concrete"], mats["roof_slate"], mats["iron_dark"]]
    bm = bmesh.new()
    cx, cy = -48.0, 22.0
    add_cyl_xform(bm, 3.20, 3.00, 0.80, 24, Matrix.Translation((cx, cy, 0.40)), mat_idx=0)
    add_cyl_xform(bm, 2.75, 2.70, 15.70, 32, Matrix.Translation((cx, cy, 8.65)), mat_idx=0)
    add_cyl_xform(bm, 2.88, 2.88, 0.35, 32, Matrix.Translation((cx, cy, 16.45)), mat_idx=0)
    add_cyl_xform(bm, 3.15, 0.12, 1.50, 32, Matrix.Translation((cx, cy, 17.35)), mat_idx=1)
    add_cyl_xform(bm, 0.16, 0.16, 0.45, 12, Matrix.Translation((cx, cy, 18.25)), mat_idx=2)
    ang = math.radians(-30.0)
    M_lad = Matrix.Translation((cx, cy, 0.0)) @ Matrix.Rotation(ang, 4, "Z")
    add_cyl_xform(bm, 0.14, 0.14, 15.8, 12, M_lad @ Matrix.Translation((2.92, -0.45, 7.9)), mat_idx=2)
    for ly in (0.15, 0.60):
        add_box_xform(bm, (0.06, 0.06, 16.0), M_lad @ Matrix.Translation((2.95, ly, 8.2)), mat_idx=2)
    for rz in range(1, 45):
        add_box_xform(bm, (0.04, 0.46, 0.04), M_lad @ Matrix.Translation((2.95, 0.375, rz * 0.36)), mat_idx=2)
    # Overhead steam/water piping on steel stanchions from Water Tower (-48, 22) into West Lifting Bay (Stalls 1-2)
    p_wt_start = Vector((cx + 2.4, cy - 1.2, 4.2))
    p_wt_end = Vector((-39.5, 16.2, 4.2))
    dv_p = p_wt_end - p_wt_start
    ang_p = math.atan2(dv_p.y, dv_p.x)
    mid_p = 0.5 * (p_wt_start + p_wt_end)
    M_pipe = Matrix.Translation(mid_p) @ Matrix.Rotation(ang_p, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "Y")
    # Main insulated water supply pipe + parallel smaller steam line
    add_cyl_xform(bm, 0.14, 0.14, dv_p.length, 12, M_pipe, mat_idx=2)
    add_cyl_xform(bm, 0.07, 0.07, dv_p.length, 10, Matrix.Translation(mid_p + Vector((0, 0, -0.32))) @ Matrix.Rotation(ang_p, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "Y"), mat_idx=2)
    # Steel A-frame pipe stanchions along run
    for t_st in (0.30, 0.68):
        pt_s = p_wt_start.lerp(p_wt_end, t_st)
        add_box_xform(bm, (0.14, 0.14, 4.4), Matrix.Translation((pt_s.x, pt_s.y, 2.2)), mat_idx=2)
        add_box_xform(bm, (0.45, 0.45, 0.25), Matrix.Translation((pt_s.x, pt_s.y, 0.125)), mat_idx=0)
    return finalize_bmesh(bm, "Roundhouse_Water_Tower", mat_list, uv_scale=0.25)


def build_servicing_shed(mats):
    mat_list = [mats["concrete"], mats["roof_slate"], mats["steel_sash"], mats["glass_dark"], mats["brick_accent"]]
    bm = bmesh.new()
    M = Matrix.Translation((25.5, -21.5, 0.0)) @ Matrix.Rotation(math.radians(-18.0), 4, "Z")
    add_box_xform(bm, (14.2, 6.2, 0.45), M @ Matrix.Translation((0, 0, 0.225)), mat_idx=4)
    add_box_xform(bm, (14.0, 6.0, 2.85), M @ Matrix.Translation((0, 0, 1.875)), mat_idx=0)
    for sy in (-1.0, 1.0):
        M_r = M @ Matrix.Translation((0, sy * 1.65, 3.85)) @ Matrix.Rotation(sy * math.radians(-22.0), 4, "X")
        add_box_xform(bm, (14.8, 3.65, 0.14), M_r, mat_idx=1)
    for sx in (-6.95, 6.95):
        p0, p1, p2 = M @ Vector((sx, -3.0, 3.25)), M @ Vector((sx, 3.0, 3.25)), M @ Vector((sx, 0.0, 4.42))
        d = M.to_3x3() @ Vector((0.12, 0, 0))
        v0 = [bm.verts.new(p - d) for p in (p0, p1, p2)]
        v1 = [bm.verts.new(p + d) for p in (p0, p1, p2)]
        for fv in [(v0[0], v0[1], v0[2]), (v1[2], v1[1], v1[0]),
                   (v0[0], v1[0], v1[1], v0[1]), (v0[1], v1[1], v1[2], v0[2]), (v0[2], v1[2], v1[0], v0[0])]:
            try:
                bm.faces.new(fv).material_index = 0
            except ValueError:
                pass
    for sy in (-3.02, 3.02):
        for wx in (-4.8, -1.6, 1.6, 4.8):
            add_box_xform(bm, (1.55, 0.10, 1.35), M @ Matrix.Translation((wx, sy, 2.05)), mat_idx=2)
            add_box_xform(bm, (1.38, 0.14, 1.18), M @ Matrix.Translation((wx, sy, 2.05)), mat_idx=3)
    add_box_xform(bm, (0.14, 1.40, 2.25), M @ Matrix.Translation((-7.02, 0.0, 1.55)), mat_idx=2)
    add_box_xform(bm, (0.65, 0.65, 2.40), M @ Matrix.Translation((4.2, 1.4, 4.50)), mat_idx=4)
    return finalize_bmesh(bm, "Yard_Servicing_Shed", mat_list, uv_scale=0.35)


# ---------------------------------------------------------------------------
# 5. Water Crane (給水鶴) & Double-Arm Semaphore Signal (臂木式號誌機)
# ---------------------------------------------------------------------------


def build_yard_signals_and_crane(mats):
    mat_list = [
        mats["iron_dark"],      # 0
        mats["white_trim"],     # 1
        mats["signal_red"],     # 2
        mats["concrete_dark"],  # 3
        mats["yellow_safety"],  # 4
    ]
    bm = bmesh.new()

    # --- 1930s Striped Cast-Iron Water Crane (給水鶴) beside West outbound lead (-122 deg) ---
    # Placed at R=26.2m along -122 deg, offset 2.45m to right/east so swing arm reaches D51 tender!
    rad_wlead = math.radians(-122.0)
    n_perp = Vector((-math.sin(rad_wlead), math.cos(rad_wlead), 0.0))  # pointing ESE (+X, -Y)
    wc_pos = Vector(polar(26.2, -122.0, 0.0)) + n_perp * 2.45
    M_wc = Matrix.Translation(wc_pos) @ Matrix.Rotation(math.radians(148.0), 4, "Z")
    # Concrete base pad & drainage grate
    add_box_xform(bm, (1.6, 1.6, 0.12), M_wc @ Matrix.Translation((0, 0, 0.06)), mat_idx=3)
    # Striped cast-iron column (black/white alternating bands)
    for k in range(8):
        add_cyl_xform(bm, 0.18 - k * 0.005, 0.175 - k * 0.005, 0.48, 16, M_wc @ Matrix.Translation((0, 0, 0.36 + k * 0.48)), mat_idx=(0 if k % 2 == 0 else 1))
    # Top pivot elbow + counterweighted swing arm
    add_cyl_xform(bm, 0.22, 0.22, 0.32, 16, M_wc @ Matrix.Translation((0, 0, 4.25)), mat_idx=0)
    add_cyl_xform(bm, 0.12, 0.11, 2.60, 14, M_wc @ Matrix.Translation((0.95, 0, 4.25)) @ Matrix.Rotation(math.pi / 2, 4, "Y"), mat_idx=0)
    # Counterweight bulb on rear
    add_cyl_xform(bm, 0.24, 0.24, 0.45, 14, M_wc @ Matrix.Translation((-0.65, 0, 4.25)) @ Matrix.Rotation(math.pi / 2, 4, "Y"), mat_idx=0)
    # Vertical canvas/iron spout at end of arm
    add_cyl_xform(bm, 0.11, 0.14, 1.15, 14, M_wc @ Matrix.Translation((2.15, 0, 3.65)), mat_idx=0)
    # Top valve wheel
    add_cyl_xform(bm, 0.28, 0.28, 0.05, 16, M_wc @ Matrix.Translation((0, 0, 4.65)), mat_idx=2)

    # --- Japanese-Era Double-Arm Semaphore Signal (臂木式號誌機) guarding Westbound Mainline Express ---
    sig_pos = Vector((-31.5, -46.3, 0.0))
    M_sg = Matrix.Translation(sig_pos) @ Matrix.Rotation(math.radians(180.0), 4, "Z")
    add_box_xform(bm, (0.90, 0.90, 0.22), M_sg @ Matrix.Translation((0, 0, 0.11)), mat_idx=3)
    # Lower black mast (0..2.8m) & upper white mast (2.8..5.8m)
    add_cyl_xform(bm, 0.11, 0.10, 2.80, 14, M_sg @ Matrix.Translation((0, 0, 1.50)), mat_idx=0)
    add_cyl_xform(bm, 0.10, 0.08, 3.00, 14, M_sg @ Matrix.Translation((0, 0, 4.40)), mat_idx=1)
    # Conical pinnacle finial
    add_cyl_xform(bm, 0.12, 0.01, 0.42, 12, M_sg @ Matrix.Translation((0, 0, 6.10)), mat_idx=0)
    # Double semaphore blades (upper lowered -45 deg CLEAR, lower horizontal 0 deg STOP)
    for zb, tilt_deg in [(5.45, -42.0), (4.25, 0.0)]:
        M_arm = M_sg @ Matrix.Translation((0.12, 0.0, zb)) @ Matrix.Rotation(math.radians(tilt_deg), 4, "X")
        # Red blade + crisp white vertical band
        add_box_xform(bm, (0.04, 1.05, 0.24), M_arm @ Matrix.Translation((0, 0.50, 0)), mat_idx=2)
        add_box_xform(bm, (0.05, 0.14, 0.25), M_arm @ Matrix.Translation((0, 0.72, 0)), mat_idx=1)
        # Spectacle counterweight frame on opposite side
        add_box_xform(bm, (0.05, 0.42, 0.34), M_arm @ Matrix.Translation((0, -0.22, 0)), mat_idx=0)
    # Rear steel access ladder + base counterweight lever
    for ly in (-0.16, 0.16):
        add_box_xform(bm, (0.04, 0.04, 5.20), M_sg @ Matrix.Translation((-0.24, ly, 2.70)), mat_idx=0)
    for rz in range(1, 15):
        add_box_xform(bm, (0.03, 0.32, 0.03), M_sg @ Matrix.Translation((-0.24, 0.0, rz * 0.36)), mat_idx=0)
    add_box_xform(bm, (0.06, 0.65, 0.06), M_sg @ Matrix.Translation((0.20, 0.25, 0.65)), mat_idx=0)
    add_cyl_xform(bm, 0.14, 0.14, 0.10, 12, M_sg @ Matrix.Translation((0.20, 0.58, 0.65)) @ Matrix.Rotation(math.pi / 2, 4, "Y"), mat_idx=0)

    # --- Timber Coal Stage & Coal Heap (SE Apron near Servicing Shed) ---
    M_cs = Matrix.Translation((15.5, -26.5, 0.0)) @ Matrix.Rotation(math.radians(-18.0), 4, "Z")
    # Timber crib retaining walls (7.5m x 4.0m x 1.3m)
    add_box_xform(bm, (7.6, 0.24, 1.35), M_cs @ Matrix.Translation((0.0, 2.0, 0.675)), mat_idx=3)
    add_box_xform(bm, (7.6, 0.24, 1.35), M_cs @ Matrix.Translation((0.0, -2.0, 0.675)), mat_idx=3)
    add_box_xform(bm, (0.24, 4.0, 1.35), M_cs @ Matrix.Translation((-3.7, 0.0, 0.675)), mat_idx=3)
    add_box_xform(bm, (0.24, 4.0, 1.35), M_cs @ Matrix.Translation((3.7, 0.0, 0.675)), mat_idx=3)
    # Vertical timber crib posts
    for px in (-3.6, -1.8, 0.0, 1.8, 3.6):
        for py in (-2.05, 2.05):
            add_box_xform(bm, (0.22, 0.22, 1.65), M_cs @ Matrix.Translation((px, py, 0.825)), mat_idx=0)
    # Lumpy coal heap mound inside bin (using dark iron/coal mat)
    add_cyl_xform(bm, 2.4, 0.9, 1.5, 10, M_cs @ Matrix.Translation((-1.2, 0.0, 1.35)), mat_idx=0)
    add_cyl_xform(bm, 2.1, 0.7, 1.3, 10, M_cs @ Matrix.Translation((1.4, 0.2, 1.25)), mat_idx=0)
    # Small hand-cranked iron coaling jib crane beside bin
    add_cyl_xform(bm, 0.14, 0.12, 3.6, 12, M_cs @ Matrix.Translation((-4.6, -1.5, 1.80)), mat_idx=0)
    add_box_xform(bm, (3.2, 0.14, 0.18), M_cs @ Matrix.Translation((-3.2, -1.5, 3.55)) @ Matrix.Rotation(math.radians(-18.0), 4, "Y"), mat_idx=0)

    # --- Cast-Iron Switch Stands (轉轍器) at West (-44.5, -45.6) & East (+32.5, -45.6) Mainline Turnouts ---
    for sx, sy, s_yaw in [(-44.5, -45.6, 0.0), (32.5, -45.6, 180.0)]:
        M_sw = Matrix.Translation((sx, sy, 0.0)) @ Matrix.Rotation(math.radians(s_yaw), 4, "Z")
        # Concrete tie extension & cast-iron base box
        add_box_xform(bm, (0.65, 0.65, 0.16), M_sw @ Matrix.Translation((0, 0, 0.08)), mat_idx=3)
        add_cyl_xform(bm, 0.22, 0.14, 0.42, 12, M_sw @ Matrix.Translation((0, 0, 0.35)), mat_idx=0)
        # Vertical target mast
        add_cyl_xform(bm, 0.035, 0.035, 1.55, 10, M_sw @ Matrix.Translation((0, 0, 1.15)), mat_idx=0)
        # Red & white target vanes at top
        add_box_xform(bm, (0.42, 0.04, 0.34), M_sw @ Matrix.Translation((0, 0, 1.82)), mat_idx=2)
        add_box_xform(bm, (0.04, 0.42, 0.34), M_sw @ Matrix.Translation((0, 0, 1.82)), mat_idx=1)
        # Weighted throw lever + counterweight disc
        add_box_xform(bm, (0.05, 0.78, 0.05), M_sw @ Matrix.Translation((0.18, 0.28, 0.42)) @ Matrix.Rotation(math.radians(-28.0), 4, "X"), mat_idx=0)
        add_cyl_xform(bm, 0.14, 0.14, 0.10, 12, M_sw @ Matrix.Translation((0.18, 0.60, 0.26)) @ Matrix.Rotation(math.pi / 2, 4, "Y"), mat_idx=1)
        # Rod linking switch stand to track points
        add_cyl_xform(bm, 0.025, 0.025, 2.0, 8, M_sw @ Matrix.Translation((0, 1.0, 0.12)) @ Matrix.Rotation(math.pi / 2, 4, "X"), mat_idx=0)

    return finalize_bmesh(bm, "Yard_Signals_And_WaterCrane", mat_list, uv_scale=0.50)


def build_depot_micro_details(mats):
    """
    Round 7 Depot Life & Mechanical Micro-Details:
      - Wood-planked depot walkways (渡板) across outbound lead tracks & servicing area
      - Spare C55 1.75m spoked locomotive driving wheelsets beside East workshop (Stall 19)
      - Stacked creosote wooden sleepers (枕木) beside East workshop
    """
    mat_list = [
        mats["walkway_wood"],  # 0: timber plank crossings
        mats["sleeper_wood"],  # 1: stacked creosote sleepers
        mats["loco_black"],    # 2: spare wheel hubs & spokes
        mats["rail_steel"],    # 3: steel wheel tires & short rails
        mats["white_trim"],    # 4: white tire accent ring
    ]
    bm = bmesh.new()

    # 1. Wood-planked depot walkways across West (-122 deg) & East (-72 deg) lead tracks
    for ang_w, r_w, w_len in [(-122.0, 12.2, 2.6), (-72.0, 12.2, 2.6), (-72.0, 22.8, 3.2)]:
        rad = math.radians(ang_w)
        M_wk = Matrix.Translation(polar(r_w, ang_w, 0.0)) @ Matrix.Rotation(rad, 4, "Z")
        for pi in range(-3, 4):
            add_box_xform(bm, (0.28, w_len, 0.08), M_wk @ Matrix.Translation((pi * 0.32, 0.0, 0.13)), mat_idx=0)

    # 2. Spare Locomotive Driving Wheelsets (2 pairs of 1.75m spoked drivers) beside East Workshop (Stall 19, clear of -15 deg spur!)
    M_sp = Matrix.Translation((42.5, -9.5, 0.0)) @ Matrix.Rotation(math.radians(-5.0), 4, "Z")
    # Short display/storage rail pair on timber sleepers
    for side in (-1.0, 1.0):
        add_box_xform(bm, (5.2, 0.07, 0.10), M_sp @ Matrix.Translation((0.0, side * 0.5335, 0.11)), mat_idx=3)
    for ti in range(-3, 4):
        add_box_xform(bm, (0.20, 1.90, 0.09), M_sp @ Matrix.Translation((ti * 0.75, 0.0, 0.05)), mat_idx=1)
    add_spoked_wheel_pair(bm, -1.25, 0.875, M_sp, n_spokes=12, mat_tire=3, mat_hub=2, mat_white=4)
    add_spoked_wheel_pair(bm, 1.25, 0.875, M_sp, n_spokes=12, mat_tire=3, mat_hub=2, mat_white=4)

    # 3. Neatly stacked creosote wooden sleepers (枕木) beside East Workshop & Servicing Shed
    for st_pos, st_yaw in [((47.5, -10.8, 0.0), -8.0), ((34.5, -18.5, 0.0), -18.0)]:
        M_st = Matrix.Translation(st_pos) @ Matrix.Rotation(math.radians(st_yaw), 4, "Z")
        for layer in range(5):
            z_l = 0.08 + layer * 0.15
            rot_90 = (layer % 2 == 1)
            for k in range(5):
                off = -0.85 + k * 0.425
                if rot_90:
                    add_box_xform(bm, (0.22, 2.15, 0.14), M_st @ Matrix.Translation((off, 0.0, z_l)), mat_idx=1)
                else:
                    add_box_xform(bm, (2.15, 0.22, 0.14), M_st @ Matrix.Translation((0.0, off, z_l)), mat_idx=1)

    return finalize_bmesh(bm, "Yard_Depot_MicroDetails", mat_list, uv_scale=0.50)


# ---------------------------------------------------------------------------
# 6. Radiating Tracks (19 Stalls + 2 East Spurs + 2 Outbound Leads)
# ---------------------------------------------------------------------------


def build_tracks(mats, round_num=5):
    mat_list = [mats["ballast"], mats["sleeper_wood"], mats["rail_steel"], mats["iron_dark"]]
    bm = bmesh.new()
    half_g = 1.067 / 2.0

    def add_straight_track(ang_deg, r_start, r_end, sleeper_r_end=None, add_buffer_stop=False):
        rad = math.radians(ang_deg)
        length = r_end - r_start
        rmid = 0.5 * (r_start + r_end)
        M = Matrix.Translation(polar(rmid, ang_deg, 0.0)) @ Matrix.Rotation(rad, 4, "Z")
        add_box_xform(bm, (length, 2.15, 0.10), M @ Matrix.Translation((0, 0, 0.01)), mat_idx=0)
        if round_num >= 3:
            s_end = sleeper_r_end if sleeper_r_end is not None else r_end
            r_cur = r_start + 0.35
            while r_cur < s_end:
                M_tie = Matrix.Translation(polar(r_cur, ang_deg, 0.06)) @ Matrix.Rotation(rad, 4, "Z")
                add_box_xform(bm, (0.20, 1.95, 0.10), M_tie, mat_idx=1)
                r_cur += 0.65
        for side in (-1.0, 1.0):
            add_box_xform(bm, (length, 0.07, 0.11), M @ Matrix.Translation((0, side * half_g, 0.12)), mat_idx=2)
        if add_buffer_stop and round_num >= 3:
            M_buf = Matrix.Translation(polar(r_end - 0.5, ang_deg, 0.0)) @ Matrix.Rotation(rad, 4, "Z")
            add_box_xform(bm, (0.22, 1.85, 0.32), M_buf @ Matrix.Translation((0.0, 0.0, 0.92)), mat_idx=1)
            for side in (-1.0, 1.0):
                add_box_xform(bm, (0.14, 0.12, 1.05), M_buf @ Matrix.Translation((0.0, side * half_g, 0.55)), mat_idx=3)
                add_box_xform(
                    bm, (0.12, 0.10, 1.25),
                    M_buf @ Matrix.Translation((0.42, side * half_g, 0.52)) @ Matrix.Rotation(math.radians(-35.0), 4, "Y"),
                    mat_idx=3,
                )

    def add_line_track(p0, p1, add_sleepers=True):
        """Straight 1067mm track segment between any two 2D points p0=(x0,y0) and p1=(x1,y1)."""
        v0 = Vector((p0[0], p0[1], 0.0))
        v1 = Vector((p1[0], p1[1], 0.0))
        dv = v1 - v0
        length = dv.length
        ang = math.atan2(dv.y, dv.x)
        mid = 0.5 * (v0 + v1)
        M = Matrix.Translation(mid) @ Matrix.Rotation(ang, 4, "Z")
        add_box_xform(bm, (length, 2.35, 0.11), M @ Matrix.Translation((0, 0, 0.015)), mat_idx=0)
        if add_sleepers:
            n_ties = max(2, int(length / 0.65))
            for k in range(n_ties + 1):
                t = k / float(n_ties)
                pt = v0.lerp(v1, t)
                M_tie = Matrix.Translation((pt.x, pt.y, 0.06)) @ Matrix.Rotation(ang, 4, "Z")
                add_box_xform(bm, (0.20, 2.00, 0.10), M_tie, mat_idx=1)
        for side in (-1.0, 1.0):
            add_box_xform(bm, (length, 0.07, 0.11), M @ Matrix.Translation((0, side * half_g, 0.12)), mat_idx=2)

    def add_arc_turnout(cx, cy, radius, ang_start_deg, ang_end_deg, n_segs=24):
        """Curved 1067mm railway turnout track (道岔) with ballast, wooden sleepers & twin steel rails."""
        a0 = math.radians(ang_start_deg)
        a1 = math.radians(ang_end_deg)
        arc_len = abs(a1 - a0) * radius
        # Ballast & twin rails along segments
        for i in range(n_segs):
            t0 = a0 + (a1 - a0) * (i / n_segs)
            t1 = a0 + (a1 - a0) * ((i + 1) / n_segs)
            tm = 0.5 * (t0 + t1)
            seg_len = radius * abs(t1 - t0) + 0.06
            px = cx + radius * math.cos(tm)
            py = cy + radius * math.sin(tm)
            tang = tm + (math.pi * 0.5 if a1 > a0 else -math.pi * 0.5)
            M_seg = Matrix.Translation((px, py, 0.0)) @ Matrix.Rotation(tang, 4, "Z")
            add_box_xform(bm, (seg_len, 2.25, 0.105), M_seg @ Matrix.Translation((0, 0, 0.012)), mat_idx=0)
            for side in (-1.0, 1.0):
                add_box_xform(bm, (seg_len + 0.04, 0.07, 0.11), M_seg @ Matrix.Translation((0, side * half_g, 0.12)), mat_idx=2)
        # Sleepers spaced every 0.65m along arc
        n_ties = max(4, int(arc_len / 0.65))
        for k in range(n_ties + 1):
            tk = a0 + (a1 - a0) * (k / float(n_ties))
            px = cx + radius * math.cos(tk)
            py = cy + radius * math.sin(tk)
            tang = tk + (math.pi * 0.5 if a1 > a0 else -math.pi * 0.5)
            M_tie = Matrix.Translation((px, py, 0.06)) @ Matrix.Rotation(tang, 4, "Z")
            add_box_xform(bm, (0.20, 1.98, 0.10), M_tie, mat_idx=1)

    # 19 Stall tracks
    for i in range(1, 20):
        amid = 180.0 - (i - 1) * 10.0
        r_slab = 20.3 if i <= 3 else 22.8
        add_straight_track(amid, 10.55, 47.5 if i >= 16 else 44.8, sleeper_r_end=r_slab)

    # 2 East outdoor storage spurs with buffer stops
    for ang_spur in (-15.0, -25.0):
        add_straight_track(ang_spur, 10.55, 38.0, sleeper_r_end=37.5, add_buffer_stop=True)

    # West Outbound Lead Track (-122 deg, R=10.55..32.5) + Smooth Curved Turnout (R=33.9m) merging into E-W Mainline at (-45.97, -43.50)
    add_straight_track(-122.0, 10.55, 32.5, sleeper_r_end=32.5)
    # Arc center C_w = (-45.97, -9.60), radius 33.90m, from -32 deg to -90 deg (CW)
    add_arc_turnout(-45.97, -9.60, 33.90, -32.0, -90.0, n_segs=28)

    # East Coaling/Servicing Lead Track (-72 deg, R=10.55..26.0) + Smooth Curved Turnout (R=27.16m) merging into E-W Mainline at (+33.86, -43.50)
    add_straight_track(-72.0, 10.55, 26.0, sleeper_r_end=26.0)
    # Arc center C_e = (33.86, -16.34), radius 27.16m, from -162 deg to -90 deg (CCW)
    add_arc_turnout(33.86, -16.34, 27.16, -162.0, -90.0, n_segs=26)

    # Mainline Departure Track running East-West across foreground yard (Y = -43.50, X = -145..+145)
    add_line_track((-145.0, -43.50), (145.0, -43.50), add_sleepers=True)

    # Switch frog plates & guard rails at both mainline turnouts
    for fx in (-44.2, 32.1):
        add_box_xform(bm, (2.2, 1.35, 0.04), Matrix.Translation((fx, -43.50, 0.11)), mat_idx=3)
        for side in (-1.0, 1.0):
            add_box_xform(bm, (2.6, 0.06, 0.10), Matrix.Translation((fx, -43.50 + side * (half_g - 0.09), 0.125)), mat_idx=3)

    return finalize_bmesh(bm, "Yard_Radiating_Tracks", mat_list, uv_scale=0.30)


# ---------------------------------------------------------------------------
# 7. Detailed 1940 Steam Locomotives (C55 Pacific & D51 Mikado) + 1938 Coach
# ---------------------------------------------------------------------------


def add_spoked_wheel_pair(bm, x_pos, radius, M_root, n_spokes=12, mat_tire=1, mat_hub=0, mat_white=5, half_g=0.5335):
    """Add a pair of 1067 mm spoked/webbed locomotive wheels with bright steel tire rims."""
    z_c = 0.16 + radius
    # Axle
    add_cyl_xform(bm, 0.10, 0.10, half_g * 2.0 + 0.10, 12, M_root @ Matrix.Translation((x_pos, 0, z_c)) @ Matrix.Rotation(math.pi / 2, 4, "X"), mat_idx=mat_hub)
    for side in (-1.0, 1.0):
        y_w = side * (half_g + 0.02)
        M_w = M_root @ Matrix.Translation((x_pos, y_w, z_c)) @ Matrix.Rotation(math.pi / 2, 4, "X")
        # Outer steel tire & inner black wheel rim
        add_cyl_xform(bm, radius, radius, 0.12, 24, M_w, mat_idx=mat_tire)
        add_cyl_xform(bm, radius * 0.88, radius * 0.88, 0.13, 24, M_w, mat_idx=mat_hub)
        # Hub & counterweight crescent
        add_cyl_xform(bm, radius * 0.28, radius * 0.28, 0.16, 14, M_w, mat_idx=mat_hub)
        # Spokes
        for k in range(n_spokes):
            a = 2.0 * math.pi * k / n_spokes
            M_sp = M_root @ Matrix.Translation((x_pos, y_w, z_c)) @ Matrix.Rotation(a, 4, "Y")
            add_box_xform(bm, (radius * 1.72, 0.07, 0.055), M_sp, mat_idx=mat_hub)
        # White outer tire accent ring (iconic C55/D51 detail in 08 & 13)
        add_cyl_xform(bm, radius * 0.96, radius * 0.96, 0.125, 24, M_w, mat_idx=mat_white)
        add_cyl_xform(bm, radius * 0.88, radius * 0.88, 0.132, 24, M_w, mat_idx=mat_hub)


def build_steam_locomotive(name, loco_type, location, yaw_deg, mats):
    """
    Parametric 1940 Japanese-era BLACK STEAM LOCOMOTIVE builder (ZERO DIESELS!).
    Local frame: +X = forward nose, -X = tender rear, Z = 0 at ground (railhead at Z = 0.16m).
    Supports 'C55' (4-6-2 Pacific, 20.38m, 1.75m webbed spoked drivers)
    and 'D51' (2-8-2 Mikado, 19.72m, 1.40m Boxpok drivers + long slug dome).
    """
    mat_list = [
        mats["loco_black"],    # 0: semi-gloss black boiler, cab, tender
        mats["rail_steel"],    # 1: oiled steel rods & wheel tires
        mats["loco_matte"],    # 2: matte graphite smokebox & stack
        mats["rod_red"],       # 3: crimson-red rod fluting
        mats["brass"],         # 4: brass headlamp, bands, C551/D51 plates
        mats["white_trim"],    # 5: crisp white smoke-deflector & tire trim
        mats["coal_black"],    # 6: lumpy heaped tender coal
        mats["glass_dark"],    # 7: cab windows
    ]
    bm = bmesh.new()
    M_root = Matrix.Translation(Vector(location)) @ Matrix.Rotation(math.radians(yaw_deg), 4, "Z")

    is_d51 = (loco_type == "D51")
    z_rail = 0.16
    r_drv = 0.70 if is_d51 else 0.875  # D51: 1.40m dia; C55: 1.75m dia
    z_boiler = 2.50 if is_d51 else 2.40
    r_boiler = 0.81 if is_d51 else 0.775
    half_g = 0.5335

    # Local X coordinates (centered around 0: nose at +9.8m, tender rear at -10.2m)
    x_front_beam = 9.65
    x_smoke_front = 8.45
    x_cab_front = 0.35
    x_cab_rear = -1.75
    x_tender_front = -2.25
    x_tender_rear = -9.65

    # --- Main Steel Frame & Running Boards ---
    add_box_xform(bm, (11.5, 1.15, 0.55), M_root @ Matrix.Translation((3.8, 0.0, z_rail + 0.95)), mat_idx=0)
    # Front pilot beam + slanted cowcatcher + coupler
    add_box_xform(bm, (0.45, 2.55, 0.45), M_root @ Matrix.Translation((x_front_beam, 0.0, z_rail + 0.78)), mat_idx=0)
    add_box_xform(bm, (0.55, 0.35, 0.32), M_root @ Matrix.Translation((x_front_beam + 0.35, 0.0, z_rail + 0.72)), mat_idx=2)
    # Cowcatcher bars
    for cy in (-0.85, -0.55, -0.25, 0.25, 0.55, 0.85):
        M_cc = M_root @ Matrix.Translation((x_front_beam + 0.12, cy, z_rail + 0.35)) @ Matrix.Rotation(math.radians(24.0), 4, "Y")
        add_box_xform(bm, (0.06, 0.06, 0.62), M_cc, mat_idx=0)
    add_box_xform(bm, (0.12, 1.90, 0.08), M_root @ Matrix.Translation((x_front_beam + 0.25, 0.0, z_rail + 0.14)), mat_idx=0)
    # Side running boards with white trim stripe (08)
    for side in (-1.0, 1.0):
        add_box_xform(bm, (8.6, 0.48, 0.08), M_root @ Matrix.Translation((4.4, side * 1.15, z_rail + 1.85)), mat_idx=0)
        add_box_xform(bm, (8.6, 0.05, 0.09), M_root @ Matrix.Translation((4.4, side * 1.39, z_rail + 1.85)), mat_idx=5)

    # --- Cylindrical Boiler + Matte Smokebox ---
    # Smokebox (front 2.4m)
    add_cyl_xform(
        bm, r_boiler * 1.01, r_boiler * 1.01, 2.40, 24,
        M_root @ Matrix.Translation((x_smoke_front - 1.20, 0.0, z_boiler)) @ Matrix.Rotation(math.pi / 2, 4, "Y"),
        mat_idx=2,
    )
    # Domed smokebox door + brass locking dart + front number plate
    add_cyl_xform(
        bm, r_boiler * 0.86, r_boiler * 0.72, 0.26, 20,
        M_root @ Matrix.Translation((x_smoke_front + 0.12, 0.0, z_boiler)) @ Matrix.Rotation(math.pi / 2, 4, "Y"),
        mat_idx=2,
    )
    add_box_xform(bm, (0.08, 0.55, 0.22), M_root @ Matrix.Translation((x_smoke_front + 0.26, 0.0, z_boiler + 0.38)), mat_idx=4)
    # Top-mounted cylindrical brass/black headlamp
    add_cyl_xform(
        bm, 0.21, 0.21, 0.46, 16,
        M_root @ Matrix.Translation((x_smoke_front - 0.15, 0.0, z_boiler + r_boiler + 0.22)) @ Matrix.Rotation(math.pi / 2, 4, "Y"),
        mat_idx=0,
    )
    add_cyl_xform(
        bm, 0.18, 0.18, 0.08, 16,
        M_root @ Matrix.Translation((x_smoke_front + 0.10, 0.0, z_boiler + r_boiler + 0.22)) @ Matrix.Rotation(math.pi / 2, 4, "Y"),
        mat_idx=4,
    )
    # Main boiler barrel (from smokebox to cab)
    boiler_len = (x_smoke_front - 2.40) - x_cab_front
    add_cyl_xform(
        bm, r_boiler, r_boiler, boiler_len, 24,
        M_root @ Matrix.Translation((x_cab_front + boiler_len * 0.5, 0.0, z_boiler)) @ Matrix.Rotation(math.pi / 2, 4, "Y"),
        mat_idx=0,
    )
    # Boiler bands
    for bx in (1.4, 2.8, 4.2, 5.6):
        add_cyl_xform(
            bm, r_boiler + 0.02, r_boiler + 0.02, 0.07, 24,
            M_root @ Matrix.Translation((bx, 0.0, z_boiler)) @ Matrix.Rotation(math.pi / 2, 4, "Y"),
            mat_idx=4,
        )
    # Smokestack
    add_cyl_xform(bm, 0.24, 0.27, 0.85, 16, M_root @ Matrix.Translation((x_smoke_front - 0.95, 0.0, z_boiler + r_boiler + 0.32)), mat_idx=2)
    add_cyl_xform(bm, 0.30, 0.28, 0.09, 16, M_root @ Matrix.Translation((x_smoke_front - 0.95, 0.0, z_boiler + r_boiler + 0.74)), mat_idx=3)

    # Steam & Sand Dome (D51: iconic long continuous "slug" dome; C55: single streamlined dome)
    if is_d51:
        add_box_xform(bm, (3.20, 0.92, 0.62), M_root @ Matrix.Translation((4.5, 0.0, z_boiler + r_boiler + 0.24)), mat_idx=0)
        add_cyl_xform(
            bm, 0.46, 0.46, 3.20, 16,
            M_root @ Matrix.Translation((4.5, 0.0, z_boiler + r_boiler + 0.50)) @ Matrix.Rotation(math.pi / 2, 4, "Y"),
            mat_idx=0,
        )
    else:
        add_cyl_xform(bm, 0.48, 0.44, 0.68, 18, M_root @ Matrix.Translation((4.4, 0.0, z_boiler + r_boiler + 0.24)), mat_idx=0)
        add_cyl_xform(bm, 0.44, 0.15, 0.22, 18, M_root @ Matrix.Translation((4.4, 0.0, z_boiler + r_boiler + 0.68)), mat_idx=0)

    # Rectangular Smoke Deflectors (除煙板) with crisp white edge trim (08)
    for side in (-1.0, 1.0):
        add_box_xform(bm, (2.25, 0.07, 1.75), M_root @ Matrix.Translation((x_smoke_front - 0.85, side * 1.28, z_boiler + 0.22)), mat_idx=0)
        # White top & front edge trim
        add_box_xform(bm, (2.27, 0.09, 0.06), M_root @ Matrix.Translation((x_smoke_front - 0.85, side * 1.28, z_boiler + 1.10)), mat_idx=5)
        add_box_xform(bm, (0.06, 0.09, 1.76), M_root @ Matrix.Translation((x_smoke_front + 0.28, side * 1.28, z_boiler + 0.22)), mat_idx=5)

    # Side air reservoirs, longitudinal boiler handrails on stanchions & sandbox drop pipes
    for side in (-1.0, 1.0):
        add_cyl_xform(
            bm, 0.22, 0.22, 2.20, 14,
            M_root @ Matrix.Translation((3.6, side * 1.02, z_rail + 1.55)) @ Matrix.Rotation(math.pi / 2, 4, "Y"),
            mat_idx=0,
        )
        add_cyl_xform(
            bm, 0.045, 0.045, 6.20, 8,
            M_root @ Matrix.Translation((3.8, side * 0.90, z_boiler - 0.15)) @ Matrix.Rotation(math.pi / 2, 4, "Y"),
            mat_idx=1,
        )
        # Crisp boiler-side handrail + stanchions along full boiler length
        add_cyl_xform(
            bm, 0.022, 0.022, 7.60, 8,
            M_root @ Matrix.Translation((4.4, side * (r_boiler + 0.12), z_boiler + 0.36)) @ Matrix.Rotation(math.pi / 2, 4, "Y"),
            mat_idx=1,
        )
        for hx in (1.0, 2.6, 4.2, 5.8, 7.4):
            add_cyl_xform(
                bm, 0.018, 0.018, 0.16, 6,
                M_root @ Matrix.Translation((hx, side * (r_boiler + 0.05), z_boiler + 0.36)) @ Matrix.Rotation(math.pi / 2, 4, "X"),
                mat_idx=1,
            )
        # Sandbox drop pipes descending from steam/sand dome to driving wheels
        for sx_off, s_tilt in [(-0.35, -18.0), (0.35, 18.0)]:
            M_sb = (
                M_root
                @ Matrix.Translation((4.4 + sx_off, side * (r_boiler + 0.06), z_boiler - 0.05))
                @ Matrix.Rotation(math.radians(s_tilt), 4, "Y")
            )
            add_cyl_xform(bm, 0.024, 0.024, 1.65, 8, M_sb, mat_idx=1)

    # --- Undercarriage: Pilot Wheels, Driving Wheels, Cylinders, Red-Fluted Rods, Trailing Wheel ---
    if is_d51:
        # 2-8-2 Mikado: 1 pilot + 4 drivers (1.40m) + 1 trailing
        add_spoked_wheel_pair(bm, 8.35, 0.43, M_root, n_spokes=8, mat_tire=1, mat_hub=0, mat_white=5)
        drv_xs = [6.35, 4.80, 3.25, 1.70]
    else:
        # 4-6-2 Pacific: 2 pilot + 3 drivers (1.75m) + 1 trailing
        add_spoked_wheel_pair(bm, 8.80, 0.43, M_root, n_spokes=8, mat_tire=1, mat_hub=0, mat_white=5)
        add_spoked_wheel_pair(bm, 7.60, 0.43, M_root, n_spokes=8, mat_tire=1, mat_hub=0, mat_white=5)
        drv_xs = [5.65, 3.75, 1.85]

    for dx in drv_xs:
        add_spoked_wheel_pair(bm, dx, r_drv, M_root, n_spokes=12, mat_tire=1, mat_hub=0, mat_white=5)
    # Trailing wheel under cab
    add_spoked_wheel_pair(bm, -0.45, 0.48, M_root, n_spokes=8, mat_tire=1, mat_hub=0, mat_white=5)

    # Front Steam Cylinders + Oiled Steel Connecting Rods with Crimson-Red Fluting (13)
    cyl_x = 7.45 if is_d51 else 7.20
    rod_len = drv_xs[0] - drv_xs[-1] + 0.35
    rod_mid = 0.5 * (drv_xs[0] + drv_xs[-1])
    for side in (-1.0, 1.0):
        # Steam cylinder block
        add_cyl_xform(
            bm, 0.38, 0.38, 1.15, 16,
            M_root @ Matrix.Translation((cyl_x, side * 1.02, z_rail + r_drv)) @ Matrix.Rotation(math.pi / 2, 4, "Y"),
            mat_idx=0,
        )
        # Main coupling rod (steel + crimson red fluting)
        add_box_xform(bm, (rod_len, 0.06, 0.14), M_root @ Matrix.Translation((rod_mid, side * 0.72, z_rail + r_drv - 0.18)), mat_idx=1)
        add_box_xform(bm, (rod_len - 0.20, 0.08, 0.07), M_root @ Matrix.Translation((rod_mid, side * 0.72, z_rail + r_drv - 0.18)), mat_idx=3)
        # Main driving rod from cylinder to middle driver + Walschaerts slidebar & eccentric valve gear
        add_box_xform(bm, (cyl_x - drv_xs[1], 0.06, 0.12), M_root @ Matrix.Translation((0.5 * (cyl_x + drv_xs[1]), side * 0.84, z_rail + r_drv - 0.05)), mat_idx=1)
        add_box_xform(bm, (cyl_x - drv_xs[1] - 0.25, 0.08, 0.06), M_root @ Matrix.Translation((0.5 * (cyl_x + drv_xs[1]), side * 0.84, z_rail + r_drv - 0.05)), mat_idx=3)
        add_box_xform(bm, (1.45, 0.06, 0.07), M_root @ Matrix.Translation((cyl_x - 1.05, side * 0.90, z_rail + r_drv + 0.18)), mat_idx=1)
        # Walschaerts return crank + combination lever
        add_box_xform(bm, (0.10, 0.06, 0.52), M_root @ Matrix.Translation((drv_xs[1] - 0.12, side * 0.92, z_rail + r_drv + 0.05)) @ Matrix.Rotation(math.radians(22.0), 4, "Y"), mat_idx=1)
        add_box_xform(bm, (0.08, 0.05, 0.72), M_root @ Matrix.Translation((cyl_x - 0.55, side * 0.95, z_rail + r_drv + 0.12)) @ Matrix.Rotation(math.radians(-12.0), 4, "Y"), mat_idx=1)
        # Front buffer beam upright handrails (08) & hanging air brake hose
        add_cyl_xform(bm, 0.025, 0.025, 0.95, 8, M_root @ Matrix.Translation((x_front_beam - 0.05, side * 1.18, z_rail + 1.42)), mat_idx=5)
        add_cyl_xform(bm, 0.026, 0.026, 0.42, 8, M_root @ Matrix.Translation((x_front_beam + 0.22, side * 0.42, z_rail + 0.44)), mat_idx=2)
    # Brass steam whistle & twin safety valves atop firebox
    add_cyl_xform(bm, 0.06, 0.06, 0.36, 10, M_root @ Matrix.Translation((1.6, 0.18, z_boiler + r_boiler + 0.18)), mat_idx=4)
    add_cyl_xform(bm, 0.05, 0.05, 0.28, 10, M_root @ Matrix.Translation((1.3, -0.18, z_boiler + r_boiler + 0.14)), mat_idx=4)

    # --- Enclosed Steel Cab + Brass Number Plates ---
    cab_cx = 0.5 * (x_cab_front + x_cab_rear)
    cab_len = x_cab_front - x_cab_rear
    add_box_xform(bm, (cab_len, 2.74, 2.25), M_root @ Matrix.Translation((cab_cx, 0.0, z_rail + 2.38)), mat_idx=0)
    # Recessed cab side windows + brass number plates below
    for side in (-1.0, 1.0):
        add_box_xform(bm, (1.35, 0.08, 0.78), M_root @ Matrix.Translation((cab_cx, side * 1.36, z_rail + 2.85)), mat_idx=7)
        add_box_xform(bm, (0.62, 0.06, 0.24), M_root @ Matrix.Translation((cab_cx, side * 1.38, z_rail + 2.10)), mat_idx=4)
    # Arched cab roof + ventilator
    add_box_xform(bm, (cab_len + 0.35, 2.84, 0.18), M_root @ Matrix.Translation((cab_cx - 0.08, 0.0, z_rail + 3.56)), mat_idx=0)
    add_box_xform(bm, (0.75, 0.90, 0.16), M_root @ Matrix.Translation((cab_cx, 0.0, z_rail + 3.72)), mat_idx=2)

    # --- Welded 2-Bogie Coal Tender (12-17 / 8-20) Heaped with Lumpy Coal ---
    t_cx = 0.5 * (x_tender_front + x_tender_rear)
    t_len = x_tender_front - x_tender_rear
    # Underframe
    add_box_xform(bm, (t_len + 0.3, 2.55, 0.36), M_root @ Matrix.Translation((t_cx, 0.0, z_rail + 0.92)), mat_idx=0)
    # Tender body walls
    add_box_xform(bm, (t_len, 2.66, 1.72), M_root @ Matrix.Translation((t_cx, 0.0, z_rail + 1.96)), mat_idx=0)
    # Heaped coal mound on top of tender
    add_box_xform(bm, (t_len * 0.72, 2.10, 0.48), M_root @ Matrix.Translation((t_cx + 0.45, 0.0, z_rail + 2.95)), mat_idx=6)
    add_cyl_xform(bm, 0.85, 0.45, 0.45, 10, M_root @ Matrix.Translation((t_cx + 0.8, 0.15, z_rail + 3.15)), mat_idx=6)
    add_cyl_xform(bm, 0.75, 0.35, 0.38, 10, M_root @ Matrix.Translation((t_cx - 0.4, -0.15, z_rail + 3.12)), mat_idx=6)
    # Twin 2-axle tender bogies (4 wheelsets) + rear coupler & ladder
    add_box_xform(bm, (0.45, 0.34, 0.30), M_root @ Matrix.Translation((x_tender_rear - 0.25, 0.0, z_rail + 0.72)), mat_idx=2)
    for ly in (-0.22, 0.22):
        add_box_xform(bm, (0.04, 0.04, 1.85), M_root @ Matrix.Translation((x_tender_rear - 0.08, ly + 0.75, z_rail + 1.90)), mat_idx=1)
    for bx in (x_tender_front - 1.45, x_tender_rear + 1.45):
        for side in (-1.0, 1.0):
            add_box_xform(bm, (2.15, 0.18, 0.42), M_root @ Matrix.Translation((bx, side * 0.86, z_rail + 0.56)), mat_idx=0)
        add_spoked_wheel_pair(bm, bx + 0.72, 0.43, M_root, n_spokes=8, mat_tire=1, mat_hub=0, mat_white=5)
        add_spoked_wheel_pair(bm, bx - 0.72, 0.43, M_root, n_spokes=8, mat_tire=1, mat_hub=0, mat_white=5)

    return finalize_bmesh(bm, name, mat_list, uv_scale=0.60)


def build_coach_1938(name, location, yaw_deg, mats):
    """
    1930s-1940s Taiwan Government Railway Passenger Coach (16.54m L x 2.74m W x 3.75m H)
    in authentic deep maroon-brown (葡萄色2號 #3D2A24), arched roof w/ torpedo vents,
    11 recessed vertical windows per side, open-end vestibules, 2-axle bogies & truss underframe.
    """
    mat_list = [
        mats["coach_maroon"],  # 0: 葡萄色2號 body
        mats["roof_slate"],    # 1: charcoal arched roof
        mats["loco_black"],    # 2: underframe, bogies, stanchions
        mats["glass_dark"],    # 3: recessed window glass
        mats["brass"],         # 4: subtle gold class trim stripe
        mats["rail_steel"],    # 5: steel wheels
    ]
    bm = bmesh.new()
    M_root = Matrix.Translation(Vector(location)) @ Matrix.Rotation(math.radians(yaw_deg), 4, "Z")

    z_rail = 0.16
    body_len = 14.20   # enclosed saloon
    total_len = 16.54  # including open-end vestibule platforms

    # Steel underframe + truss rod structure
    add_box_xform(bm, (total_len, 2.58, 0.30), M_root @ Matrix.Translation((0.0, 0.0, z_rail + 0.92)), mat_idx=2)
    for side in (-1.0, 1.0):
        add_box_xform(bm, (8.5, 0.08, 0.08), M_root @ Matrix.Translation((0.0, side * 1.05, z_rail + 0.48)), mat_idx=2)
        for qx in (-3.2, 3.2):
            add_box_xform(bm, (0.08, 0.08, 0.42), M_root @ Matrix.Translation((qx, side * 1.05, z_rail + 0.68)), mat_idx=2)

    # Main 葡萄色2號 coach body
    add_box_xform(bm, (body_len, 2.74, 2.02), M_root @ Matrix.Translation((0.0, 0.0, z_rail + 2.06)), mat_idx=0)
    # Subtle gold belt stripe along both sides
    for side in (-1.0, 1.0):
        add_box_xform(bm, (body_len + 0.02, 0.04, 0.06), M_root @ Matrix.Translation((0.0, side * 1.375, z_rail + 1.88)), mat_idx=4)

    # 11 recessed vertical sash windows per side
    for k in range(11):
        wx = -6.0 + k * 1.20
        for side in (-1.0, 1.0):
            add_box_xform(bm, (0.82, 0.08, 0.96), M_root @ Matrix.Translation((wx, side * 1.35, z_rail + 2.42)), mat_idx=3)

    # Open-end vestibule platforms (iron railings & boarding steps)
    for end in (-1.0, 1.0):
        vx = end * (body_len * 0.5 + 0.58)
        for side in (-1.0, 1.0):
            # Corner roof stanchions
            add_cyl_xform(bm, 0.035, 0.035, 2.05, 8, M_root @ Matrix.Translation((end * (total_len * 0.5 - 0.12), side * 1.24, z_rail + 2.08)), mat_idx=2)
            # Boarding steps
            add_box_xform(bm, (0.85, 0.28, 0.06), M_root @ Matrix.Translation((vx, side * 1.32, z_rail + 0.58)), mat_idx=2)
            add_box_xform(bm, (0.85, 0.28, 0.06), M_root @ Matrix.Translation((vx, side * 1.32, z_rail + 0.34)), mat_idx=2)
        # End safety railing bar
        add_box_xform(bm, (0.06, 2.48, 0.08), M_root @ Matrix.Translation((end * (total_len * 0.5 - 0.12), 0.0, z_rail + 1.82)), mat_idx=2)

    # Arched charcoal-gray roof spanning full length + row of torpedo roof ventilators
    add_box_xform(bm, (total_len + 0.15, 2.82, 0.24), M_root @ Matrix.Translation((0.0, 0.0, z_rail + 3.16)), mat_idx=1)
    add_box_xform(bm, (total_len + 0.10, 2.30, 0.20), M_root @ Matrix.Translation((0.0, 0.0, z_rail + 3.36)), mat_idx=1)
    add_box_xform(bm, (total_len + 0.05, 1.45, 0.14), M_root @ Matrix.Translation((0.0, 0.0, z_rail + 3.50)), mat_idx=1)
    for vx in (-5.4, -3.2, -1.0, 1.0, 3.2, 5.4):
        for side in (-0.58, 0.58):
            add_cyl_xform(bm, 0.12, 0.12, 0.18, 10, M_root @ Matrix.Translation((vx, side, z_rail + 3.56)), mat_idx=2)

    # Twin 2-axle bogies
    for bx in (-5.4, 5.4):
        for side in (-1.0, 1.0):
            add_box_xform(bm, (2.25, 0.18, 0.42), M_root @ Matrix.Translation((bx, side * 0.86, z_rail + 0.56)), mat_idx=2)
        add_spoked_wheel_pair(bm, bx + 0.76, 0.43, M_root, n_spokes=8, mat_tire=5, mat_hub=2, mat_white=5)
        add_spoked_wheel_pair(bm, bx - 0.76, 0.43, M_root, n_spokes=8, mat_tire=5, mat_hub=2, mat_white=5)

    return finalize_bmesh(bm, name, mat_list, uv_scale=0.55)


def populate_1940_rolling_stock(mats):
    """
    Lively 1940 Steam-Only Depot Scene (ZERO DIESELS, ZERO PASSENGER COACHES ON TURNTABLE RIM!):
      - Hero C551 Express Steam Locomotive centered RIGHT ON THE TURNTABLE BRIDGE (-132 deg)
      - Standalone D51 Steam Locomotive on the West Outbound Lead (-122 deg, R=22.0m) taking water beside Water Crane
      - 4 additional steam locomotives (C55 / D51) parked inside & peeking nose-out of Stalls 2, 6, 11, 17
      - C55 + 2-car 葡萄色2號 1938 Express Train cleanly on the East-West Mainline Departure Track (Y = -43.50), heading West (-X)
    """
    # 1. Hero C551 on Turntable Bridge (-132 deg for optimal 3/4 showcase of drivers, crimson rods & green cabin)
    build_steam_locomotive("Hero_Loco_C551_Turntable", "C55", (0.0, 0.0, 0.0), -132.0, mats)

    # 2. Standalone D51 on West Outbound Lead Track (-122 deg) taking water / waiting to enter turntable
    build_steam_locomotive("Yard_Loco_D51_WaterCrane", "D51", polar(23.2, -122.0, 0.0), 58.0, mats)

    # 3. 4 Steam Locomotives peeking nose-out of Stalls 2, 6, 11, 17 (facing turntable = amid + 180 deg)
    stall_placements = [
        (2, "C55", 30.2, "Loco_C55_Stall02"),
        (6, "D51", 32.0, "Loco_D51_Stall06"),
        (11, "C55", 32.2, "Loco_C55_Stall11"),
        (17, "D51", 32.8, "Loco_D51_Stall17"),
    ]
    for st_idx, ltype, r_center, lname in stall_placements:
        amid = 180.0 - (st_idx - 1) * 10.0
        loc = polar(r_center, amid, 0.0)
        build_steam_locomotive(lname, ltype, loc, amid + 180.0, mats)

    # 4. Departing 1940 Express Train cleanly on Mainline Departure Track (Y = -43.50, heading West 180 deg)
    y_main = -43.50
    build_steam_locomotive("Consist_Loco_C55_Mainline", "C55", (-16.0, y_main, 0.0), 180.0, mats)
    build_coach_1938("Consist_Coach1_GrapeNo2", (2.8, y_main, 0.0), 180.0, mats)
    build_coach_1938("Consist_Coach2_GrapeNo2", (20.0, y_main, 0.0), 180.0, mats)


# ---------------------------------------------------------------------------
# Camera & Rendering Setup
# ---------------------------------------------------------------------------


def setup_workbench_render():
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.studio_light = "studio.sl"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = "BOTH"
    scene.display.shading.cavity_ridge_factor = 1.2
    scene.display.shading.cavity_valley_factor = 1.2
    scene.display.shading.show_shadows = True
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"


def aim_camera(cam, loc, target, lens=35.0):
    cam.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    cam.data.clip_start = 0.2
    cam.data.clip_end = 500.0


def render_4_views(prefix, round_num=2):
    os.makedirs(OUT_DIR, exist_ok=True)
    cam_data = bpy.data.cameras.new("RenderCam")
    cam = bpy.data.objects.new("RenderCam", cam_data)
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam

    views = [
        ("v1_front34", (-48.0, -76.0, 24.0), (4.0, 2.0, 4.0), 30.0),
        ("v2_front", (-4.0, -78.0, 15.0), (0.0, 12.0, 5.0), 28.0),
        ("v3_aerial", (58.0, -68.0, 62.0), (-2.0, 14.0, 3.0), 30.0),
        ("v4_rear34", (-58.0, 62.0, 26.0), (0.0, 16.0, 5.0), 30.0),
    ]
    if sheet2_only:
        gate_views = gate_views[4:]
    out_paths = []
    for tag, loc, tgt, lens in views:
        aim_camera(cam, loc, tgt, lens=lens)
        out_path = os.path.join(OUT_DIR, f"{prefix}_{tag}.png")
        bpy.context.scene.render.filepath = out_path
        bpy.ops.render.render(write_still=True)
        out_paths.append(out_path)
    return out_paths


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def render_gate_8_views(sheet2_only=False):
    """
    Mandatory Pre-Colab 6-View Historical Cross-Check Gate + 2 Hero Close-ups (Cycles CPU 16 spp):
      - gate_01_front_apron.png         (Front across turntable pit into 19-stall crescent — vs 03, 06)
      - gate_02_east_side.png           (East gabled hall Stalls 16-19 + yard spurs + mainline — vs 02)
      - gate_03_west_side.png           (West taller lifting bay Stalls 1-3 + concrete water tower — vs 02, 06)
      - gate_04_rear_arc.png            (Rear curved outer arc wall + 38 chimneys + industrial windows — vs 02, 06)
      - gate_05_aerial_1930_angle.png   (High Aerial matching exact 1930 photo 02_slot1_aerial_1930_roundhouse_tight.jpg)
      - gate_06_top_down_plan.png       (Strict Top-Down Orthographic Plan verifying 19 stalls, 38 chimneys, pit, turnout & mainline)
      - gate_07_close_c55_turntable.png (Tight Close-up on Hero C551 + green turntable cabin + spoked wheels/crimson rods)
      - gate_08_close_train_signal.png  (Close-up on mainline C55 + 葡萄色2號 coaches + striped water crane + semaphore signal)
    """
    os.makedirs(OUT_DIR, exist_ok=True)
    cam_data = bpy.data.cameras.new("GateCam")
    cam = bpy.data.objects.new("GateCam", cam_data)
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam

    gate_views = [
        ("gate_01_front_apron", (-4.0, -76.0, 14.5), (0.0, 12.0, 4.8), 28.0, False, 0.0),
        ("gate_02_east_side", (82.0, -48.0, 18.0), (14.0, 2.0, 4.0), 30.0, False, 0.0),
        ("gate_03_west_side", (-84.0, -32.0, 17.0), (-20.0, 12.0, 5.5), 30.0, False, 0.0),
        ("gate_04_rear_arc", (-46.0, 74.0, 23.0), (2.0, 16.0, 5.0), 30.0, False, 0.0),
        ("gate_05_aerial_1930_angle", (66.0, -48.0, 54.0), (-6.0, 14.0, 3.5), 30.0, False, 0.0),
        ("gate_06_top_down_plan", (0.0, 2.0, 170.0), (0.0, 2.0, 0.0), 35.0, True, 185.0),
        ("gate_07_close_c55_turntable", (10.5, -18.5, 4.0), (-0.5, 0.5, 2.0), 38.0, False, 0.0),
        ("gate_08_close_train_signal", (-43.5, -62.0, 5.2), (-12.5, -40.5, 2.5), 34.0, False, 0.0),
    ]
    if sheet2_only:
        gate_views = gate_views[4:]
    out_paths = []
    for tag, loc, tgt, lens, is_ortho, ortho_scale in gate_views:
        if is_ortho:
            cam.data.type = "ORTHO"
            cam.data.ortho_scale = ortho_scale
            cam.location = Vector(loc)
            cam.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
            cam.data.clip_start = 0.5
            cam.data.clip_end = 500.0
        else:
            cam.data.type = "PERSP"
            aim_camera(cam, loc, tgt, lens=lens)
        out_path = os.path.join(OUT_DIR, f"{tag}.png")
        bpy.context.scene.render.filepath = out_path
        bpy.ops.render.render(write_still=True)
        out_paths.append(out_path)
    return out_paths


def setup_cycles_render():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 2
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    # Calibrated 1940 subtropical Taihoku daylight via Nishita Sky (AgX, controlled exposure)
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -1.8

    world = bpy.data.worlds.new("Taihoku_1940_World")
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
    sky.sun_intensity = 0.85
    sky.sun_elevation = math.radians(34.0)
    sky.sun_rotation = math.radians(140.0)
    sky.air_density = 1.3
    sky.dust_density = 1.6
    bg.inputs["Strength"].default_value = 0.65
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def main():
    args = parse_args()
    clear_scene()
    mats = create_materials(args.round)

    build_yard_ground_apron(mats)
    build_turntable(mats, round_num=args.round, bridge_angle_deg=-132.0)
    build_roundhouse_shell(mats, round_num=args.round)
    build_water_tower(mats)
    build_servicing_shed(mats)
    build_yard_signals_and_crane(mats)
    build_depot_micro_details(mats)
    build_tracks(mats, round_num=args.round)
    populate_1940_rolling_stock(mats)

    use_cycles = (args.round == 4 or args.round >= 8 or args.gate or args.gate_sheet2_only)
    if use_cycles:
        setup_cycles_render()
    else:
        setup_workbench_render()

    os.makedirs(OUT_DIR, exist_ok=True)
    if args.pack:
        bpy.ops.file.pack_all()
        packed_count = len([img for img in bpy.data.images if img.packed_file])
        apron_exists = "Yard_Ground_Apron" in bpy.data.objects
        packed_path = os.path.join(OUT_DIR, "final_roundhouse_1940_packed.blend")
        bpy.ops.wm.save_as_mainfile(filepath=packed_path)
        print(f"[PACKED_BLEND] {packed_path} | packed_images={packed_count} | Yard_Ground_Apron_separate={apron_exists}")
    elif args.round in (4, 8, 9):
        blend_path = os.path.join(OUT_DIR, f"roundhouse_1940_r{args.round}.blend")
        bpy.ops.wm.save_as_mainfile(filepath=blend_path)
        print(f"[SAVED] {blend_path}")

    if args.gate or args.gate_sheet2_only:
        render_gate_8_views(sheet2_only=args.gate_sheet2_only)
        print("[DONE] Gate views complete.")
    else:
        render_4_views(f"r{args.round}", round_num=args.round)
        print(f"[DONE] Round {args.round} complete.")


if __name__ == "__main__":
    main()
