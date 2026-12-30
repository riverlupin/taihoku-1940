#!/usr/bin/env python3
"""
#11 Office of the Governor-General of Taiwan / 臺灣總督府 (1919 Nagano Uheiji & Moriyama Matsunosuke)
v6 STRICT 1940 ORIGINAL 1080p BUILD — Zero Hallucination / Zero Offset Front-Facade Verified

Sources verified against:
  - 1934 / Japanese-Era Original Photos:
      02_historic_japanese_era.jpg, 03_historic_1934_17.jpg,
      04_historic_1934_18.jpg, 05_historic_1934_20.jpg, 07_historic_1930s_front.jpg
  - Sunny Front, Tower, Porte-Cochere & Corner Details:
      01_front_full_elevation.jpg, 03_central_tower_closeup.jpg,
      04_central_tower_detail2.jpg, 05_porte_cochere_entrance.jpg, 06_corner_tower_detail.jpg
  - Multi-angle Rear / Courtyard / Birdview / Aerial:
      07_west_rear_gate.jpg, 09_south_judicial_view.jpg,
      06_aerial_courtyard_ROC_Presidential_Building_East_Side_Birdview.jpg.jpg,
      07_aerial_courtyard_中華民國總統府南苑.jpg.jpg, 00_aerial_z19_centered.jpg
  - OSM Way 39239021 (96 pts, 131.6m N-S x 92.9m E-W), 39239022 (North Courtyard), 39239025 (South Courtyard)

1940 Historical Purity:
  - Restores pre-1945 twin hemispherical domes atop the two flanking central turrets
  - Restores pre-1945 3-sided curved Baroque arched pediments on East porte-cochere (NO postwar 總統府 lettering)
  - Excludes postwar ROC flag, banners, security barriers, and tall modern facade-blocking royal palms
  - Exact 7-bay East arcade wings (7 South + 7 North) & 8-bay North/South arcade wings
  - Hollow 日-shaped twin courtyards with cream-white plaster interior facades & 5F red-brick band
  - Ground/plaza/lawn kept in separate object `Ground_Context` so GLB export strips ground cleanly!

Coordinate Convention (Blender local meters -> Three.js export_yup=True):
  - East Main Front Facade faces +X (Ketagalan Blvd / 重慶南路)
  - North Side Facade faces +Y (寶慶路), South Side Facade faces -Y (貴陽街)
  - West Rear Facade faces -X (博愛路)
  - Z = 0 is finished plaza grade
"""

import os
import sys
import math
import time
import argparse
import bpy
import bmesh
from mathutils import Vector, Matrix

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PBR_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "assets_pbr", "polyhaven"))

# Material Slot Indices
MAT_BRICK = 0         # 辰野深紅磚牆 (#8F3426)
MAT_STONE = 1         # 白灰洗石子／花崗岩飾帶、山牆、欄杆、圓柱 (#DCD9CF)
MAT_STONE_WARM = 2    # 車寄淺暖灰花崗石柱與拱門 (#CFCAB9)
MAT_PLINTH = 3        # 地下基座與臺階淺灰花崗岩 (#C4C1B6)
MAT_COPPER = 4        # 氧化銅綠立縫屋頂與角樓攢尖頂 (#699C86)
MAT_COPPER_RIB = 5    # 屋脊／立縫／通氣塔深綠銅飾 (#4F7D69)
MAT_COURTYARD = 6     # 雙中庭內立面米白灰泥 (#DBD7CC)
MAT_MANSARD = 7       # 中央高塔頂部暗褐黑銅曼薩爾帽 (#332E2D)
MAT_WOOD_FRAME = 8    # 深褐紅木／古銅窗框 (#291C18)
MAT_GLASS = 9         # 深藍灰反光窗玻璃
MAT_DARK = 10         # 深廊與拱門陰影暗室
MAT_BRONZE = 11       # 避雷針塔剎／鐵欄杆／三球燈柱
MAT_LAMP = 12         # 三球柱燈乳白玻璃球
MAT_CENTRAL_ROOF = 13 # 中央大禮堂淺灰綠坡頂 (#AEB5A8)
MAT_PLAZA = 14        # 廣場鋪面（僅 Ground_Context）
MAT_LAWN = 15         # 草坪綠帶（僅 Ground_Context）


def srgb_to_lin(rgb):
    def f(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (f(rgb[0]), f(rgb[1]), f(rgb[2]), 1.0)


def load_img(rel_path, colorspace='sRGB'):
    full = os.path.join(PBR_ROOT, rel_path)
    if not os.path.exists(full):
        return None
    img = bpy.data.images.load(full, check_existing=True)
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    return img


def build_pbr_materials():
    # Calibrated for BOTH Cycles AgX 1080p renders AND Three.js ACESFilmic GLB white balance!
    specs = [
        # (name, sRGB_tint, rough, metal, folder, scale, bump_str, coat, desat, val_boost)
        ("GG_TatsunoRedBrick",  (0.58, 0.22, 0.16), 0.78, 0.00, "red_brick",       0.42, 0.42, 0.00, 0.36, 1.32),
        ("GG_WhiteStoneBand",   (0.83, 0.82, 0.79), 0.76, 0.00, "washed_stucco",   0.32, 0.18, 0.00, 0.14, 1.26),
        ("GG_PorticoStone",     (0.77, 0.75, 0.68), 0.76, 0.00, "washed_stucco",   0.30, 0.22, 0.00, 0.18, 1.22),
        ("GG_GranitePlinth",    (0.78, 0.77, 0.74), 0.80, 0.00, "washed_stucco",   0.26, 0.24, 0.00, 0.10, 1.20),
        ("GG_OxidizedCopper",   (0.56, 0.78, 0.65), 0.64, 0.12, "oxidized_copper", 0.20, 0.18, 0.00, 0.42, 2.35),
        ("GG_CopperRib",        (0.44, 0.66, 0.54), 0.60, 0.16, "oxidized_copper", 0.28, 0.20, 0.00, 0.42, 2.05),
        ("GG_CourtyardStucco",  (0.81, 0.80, 0.75), 0.82, 0.00, "washed_stucco",   0.26, 0.16, 0.00, 0.12, 1.22),
        ("GG_TowerMansardDark", (0.28, 0.25, 0.25), 0.62, 0.18, "black_slate",     0.45, 0.28, 0.04, 0.18, 1.22),
        ("GG_DarkWoodFrame",    (0.18, 0.12, 0.10), 0.48, 0.08, "dark_wood",       0.65, 0.16, 0.00, 0.35, 1.10),
        ("GG_WindowGlass",      (0.06, 0.10, 0.13), 0.08, 0.14, None,              1.00, 0.00, 0.85, 1.00, 1.00),
        ("GG_DarkRecess",       (0.03, 0.03, 0.035),0.95, 0.00, None,              1.00, 0.00, 0.00, 1.00, 1.00),
        ("GG_DarkBronze",       (0.18, 0.18, 0.17), 0.42, 0.60, None,              1.00, 0.00, 0.00, 1.00, 1.00),
        ("GG_LampGlobe",        (0.92, 0.90, 0.84), 0.22, 0.00, None,              1.00, 0.00, 0.25, 1.00, 1.00),
        ("GG_CentralHallRoof",  (0.70, 0.74, 0.67), 0.68, 0.08, "oxidized_copper", 0.22, 0.16, 0.00, 0.20, 2.25),
        ("GG_Plaza",            (0.56, 0.56, 0.54), 0.86, 0.00, "gray_granite",    0.14, 0.20, 0.00, 0.10, 1.48),
        ("GG_Lawn",             (0.24, 0.40, 0.16), 0.90, 0.00, None,              1.00, 0.00, 0.00, 1.00, 1.00),
    ]
    mats = []
    for name, srgb_col, rough, metal, folder, scale, bump_str, coat, desat, val_boost in specs:
        m = bpy.data.materials.new(name)
        lin_col = srgb_to_lin(srgb_col)
        m.diffuse_color = lin_col
        m.roughness = rough
        m.metallic = metal
        m.use_nodes = True
        nt = m.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = lin_col
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
        if coat > 0.0 and "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = coat
            bsdf.inputs["Coat Roughness"].default_value = 0.12

        if folder:
            tc = nt.nodes.new("ShaderNodeTexCoord")
            mp = nt.nodes.new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = (scale, scale, scale)
            nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

            img_alb = load_img(f"{folder}/{folder}_albedo.jpg", 'sRGB')
            if img_alb:
                t_alb = nt.nodes.new("ShaderNodeTexImage")
                t_alb.image = img_alb
                t_alb.projection = 'BOX'
                t_alb.projection_blend = 0.18
                nt.links.new(mp.outputs["Vector"], t_alb.inputs["Vector"])

                hsv = nt.nodes.new("ShaderNodeHueSaturation")
                hsv.inputs["Saturation"].default_value = desat
                hsv.inputs["Value"].default_value = val_boost
                nt.links.new(t_alb.outputs["Color"], hsv.inputs["Color"])

                mix = nt.nodes.new("ShaderNodeMix")
                mix.data_type = 'RGBA'
                mix.blend_type = 'MULTIPLY'
                mix.inputs["Factor"].default_value = 0.85
                nt.links.new(hsv.outputs["Color"], mix.inputs["A"])
                mix.inputs["B"].default_value = lin_col
                nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])

            img_rgh = load_img(f"{folder}/{folder}_roughness.jpg", 'Non-Color')
            if img_rgh:
                t_rgh = nt.nodes.new("ShaderNodeTexImage")
                t_rgh.image = img_rgh
                t_rgh.projection = 'BOX'
                t_rgh.projection_blend = 0.18
                nt.links.new(mp.outputs["Vector"], t_rgh.inputs["Vector"])
                mr = nt.nodes.new("ShaderNodeMapRange")
                mr.inputs["To Min"].default_value = max(0.18, rough - 0.14)
                mr.inputs["To Max"].default_value = min(0.96, rough + 0.12)
                nt.links.new(t_rgh.outputs["Color"], mr.inputs["Value"])
                nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

            img_nrm = load_img(f"{folder}/{folder}_normal.jpg", 'Non-Color')
            if img_nrm and bump_str > 0.0:
                t_nrm = nt.nodes.new("ShaderNodeTexImage")
                t_nrm.image = img_nrm
                t_nrm.projection = 'BOX'
                t_nrm.projection_blend = 0.18
                nt.links.new(mp.outputs["Vector"], t_nrm.inputs["Vector"])
                nm = nt.nodes.new("ShaderNodeNormalMap")
                nm.inputs["Strength"].default_value = bump_str
                nt.links.new(t_nrm.outputs["Color"], nm.inputs["Color"])
                nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

        mats.append(m)
    return mats


# =====================================================================
# Low-level BMesh Geometry Primitives (clean outward normals, zero Z-fight)
# =====================================================================

def add_box(bm, x0, x1, y0, y1, z0, z1, mat_idx):
    if x1 <= x0 + 1e-4 or y1 <= y0 + 1e-4 or z1 <= z0 + 1e-4:
        return
    # Pure bm.verts.new + bm.faces.new with exact outward CCW winding (100x faster than bmesh.ops.create_cube!)
    v0 = bm.verts.new((x0, y0, z0))
    v1 = bm.verts.new((x1, y0, z0))
    v2 = bm.verts.new((x1, y1, z0))
    v3 = bm.verts.new((x0, y1, z0))
    v4 = bm.verts.new((x0, y0, z1))
    v5 = bm.verts.new((x1, y0, z1))
    v6 = bm.verts.new((x1, y1, z1))
    v7 = bm.verts.new((x0, y1, z1))
    for q in (
        (v0, v3, v2, v1),  # -Z bottom
        (v4, v5, v6, v7),  # +Z top
        (v0, v1, v5, v4),  # -Y south
        (v1, v2, v6, v5),  # +X east
        (v2, v3, v7, v6),  # +Y north
        (v3, v0, v4, v7),  # -X west
    ):
        f = bm.faces.new(q)
        f.material_index = mat_idx


def add_cyl_z(bm, cx, cy, z0, z1, r_bot, r_top, segs, mat_idx):
    if z1 <= z0 + 1e-4:
        return
    vb = []
    vt = []
    for i in range(segs):
        th = 2.0 * math.pi * (i / segs)
        c, s = math.cos(th), math.sin(th)
        vb.append(bm.verts.new((cx + r_bot * c, cy + r_bot * s, z0)))
        vt.append(bm.verts.new((cx + r_top * c, cy + r_top * s, z1)))
    for i in range(segs):
        j = (i + 1) % segs
        f = bm.faces.new((vb[i], vb[j], vt[j], vt[i]))
        f.material_index = mat_idx
    f_top = bm.faces.new(vt)
    f_top.material_index = mat_idx
    f_bot = bm.faces.new(list(reversed(vb)))
    f_bot.material_index = mat_idx


def add_dome_z(bm, cx, cy, z0, rx, ry, rz, segs_u, segs_v, mat_idx):
    """Smooth hemispherical or slightly ovoid dome sitting on z0."""
    rings = []
    for iv in range(segs_v):
        phi = (math.pi * 0.5) * (iv / segs_v)
        cp, sp = math.cos(phi), math.sin(phi)
        ring = []
        for iu in range(segs_u):
            th = 2.0 * math.pi * (iu / segs_u)
            ring.append(bm.verts.new((cx + rx * cp * math.cos(th), cy + ry * cp * math.sin(th), z0 + rz * sp)))
        rings.append(ring)
    apex = bm.verts.new((cx, cy, z0 + rz))
    for iv in range(segs_v - 1):
        for iu in range(segs_u):
            iu2 = (iu + 1) % segs_u
            f = bm.faces.new((rings[iv][iu], rings[iv][iu2], rings[iv + 1][iu2], rings[iv + 1][iu]))
            f.material_index = mat_idx
    top_r = rings[-1]
    for iu in range(segs_u):
        iu2 = (iu + 1) % segs_u
        f = bm.faces.new((top_r[iu], top_r[iu2], apex))
        f.material_index = mat_idx


def add_prism_roof(bm, x0, x1, y0, y1, z0, z_ridge, ridge_axis, inset_ends, mat_idx):
    """Clean hipped or pyramidal 4-slope roof (ridge_axis='X' or 'Y')."""
    cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
    dx, dy = x1 - x0, y1 - y0
    b0 = bm.verts.new((x0, y0, z0))
    b1 = bm.verts.new((x1, y0, z0))
    b2 = bm.verts.new((x1, y1, z0))
    b3 = bm.verts.new((x0, y1, z0))
    if ridge_axis == 'P' or (dx <= 2 * inset_ends + 0.2 and dy <= 2 * inset_ends + 0.2):
        b0 = bm.verts.new((x0, y0, z0))
        b1 = bm.verts.new((x1, y0, z0))
        b2 = bm.verts.new((x1, y1, z0))
        b3 = bm.verts.new((x0, y1, z0))
        ap = bm.verts.new((cx, cy, z_ridge))
        for tri in [(b0, b1, ap), (b1, b2, ap), (b2, b3, ap), (b3, b0, ap)]:
            f = bm.faces.new(tri)
            f.material_index = mat_idx
        f_bot = bm.faces.new((b3, b2, b1, b0))
        f_bot.material_index = mat_idx
        return
    if ridge_axis == 'Y':
        r0 = bm.verts.new((cx, y0 + inset_ends, z_ridge))
        r1 = bm.verts.new((cx, y1 - inset_ends, z_ridge))
        faces = [
            (b0, b1, r0),
            (b1, b2, r1, r0),
            (b2, b3, r1),
            (b3, b0, r0, r1),
            (b3, b2, b1, b0),
        ]
    else:
        r0 = bm.verts.new((x0 + inset_ends, cy, z_ridge))
        r1 = bm.verts.new((x1 - inset_ends, cy, z_ridge))
        faces = [
            (b0, b1, r1, r0),
            (b1, b2, r1),
            (b2, b3, r0, r1),
            (b3, b0, r0),
            (b3, b2, b1, b0),
        ]
    for verts in faces:
        f = bm.faces.new(verts)
        f.material_index = mat_idx


def add_extruded_2d_panel(bm, face_dir, u_center, v_anchor, depth_start, depth_end, outer_pts, mat_idx):
    """
    Extrudes a 2D polygon in (u, z) along the normal of a cardinal facade:
      face_dir = '+X' -> world = (d, u_center + u, v_anchor + z)
      face_dir = '-X' -> world = (d, u_center - u, v_anchor + z)
      face_dir = '+Y' -> world = (u_center - u, d, v_anchor + z)
      face_dir = '-Y' -> world = (u_center + u, d, v_anchor + z)
    """
    def to_w(u, z, d):
        if face_dir == '+X':
            return (d, u_center + u, v_anchor + z)
        elif face_dir == '-X':
            return (d, u_center - u, v_anchor + z)
        elif face_dir == '+Y':
            return (u_center - u, d, v_anchor + z)
        else:
            return (u_center + u, d, v_anchor + z)

    # Ensure polygon is CCW in (u, z) so front/back/side faces always wind cleanly outward with ZERO bmesh.ops overhead!
    area2 = 0.0
    n = len(outer_pts)
    for i in range(n):
        u0, z0 = outer_pts[i]
        u1, z1 = outer_pts[(i + 1) % n]
        area2 += u0 * z1 - u1 * z0
    pts = list(outer_pts) if area2 > 0 else list(reversed(outer_pts))

    # Front plane is along +normal of (u x z). Check handedness:
    # For +X: u=+Y, z=+Z => u x z = +X (outward when depth_end > depth_start)
    # For -X: u=-Y, z=+Z => u x z = -X (outward when depth_end < depth_start)
    # For +Y: u=-X, z=+Z => u x z = +Y (outward when depth_end > depth_start)
    # For -Y: u=+X, z=+Z => u x z = -Y (outward when depth_end < depth_start)
    sign = 1.0 if face_dir in ('+X', '+Y') else -1.0
    d_in, d_out = (min(depth_start, depth_end), max(depth_start, depth_end)) if sign > 0 else (max(depth_start, depth_end), min(depth_start, depth_end))

    v_front = [bm.verts.new(to_w(u, z, d_out)) for u, z in pts]
    v_back = [bm.verts.new(to_w(u, z, d_in)) for u, z in pts]
    try:
        f1 = bm.faces.new(v_front)
        f1.material_index = mat_idx
        f2 = bm.faces.new(list(reversed(v_back)))
        f2.material_index = mat_idx
        for i in range(n):
            j = (i + 1) % n
            fs = bm.faces.new((v_front[i], v_back[i], v_back[j], v_front[j]))
            fs.material_index = mat_idx
    except ValueError:
        pass


def add_facade_box(bm, face_dir, u_center, u0, u1, z0, z1, d_inner, d_outer, mat_idx):
    """
    Axis-aligned box expressed in facade-local coordinates (u along facade, z up, d outward from facade plane).
    For '+X': x in [d_inner, d_outer], y in [u_center+u0, u_center+u1]
    For '-X': x in [d_outer, d_inner], y in [u_center-u1, u_center-u0]
    For '+Y': x in [u_center-u1, u_center-u0], y in [d_inner, d_outer]
    For '-Y': x in [u_center+u0, u_center+u1], y in [d_outer, d_inner]
    """
    if face_dir == '+X':
        add_box(bm, min(d_inner, d_outer), max(d_inner, d_outer), u_center + min(u0, u1), u_center + max(u0, u1), z0, z1, mat_idx)
    elif face_dir == '-X':
        add_box(bm, min(d_inner, d_outer), max(d_inner, d_outer), u_center - max(u0, u1), u_center - min(u0, u1), z0, z1, mat_idx)
    elif face_dir == '+Y':
        add_box(bm, u_center - max(u0, u1), u_center - min(u0, u1), min(d_inner, d_outer), max(d_inner, d_outer), z0, z1, mat_idx)
    else:
        add_box(bm, u_center + min(u0, u1), u_center + max(u0, u1), min(d_inner, d_outer), max(d_inner, d_outer), z0, z1, mat_idx)


def add_arch_spandrel(bm, face_dir, u_center, half_w, arch_r, z_spring, z_top, d_inner, d_outer, mat_idx, segs=12):
    """Builds a real hollow semicircular arch spandrel (left + right curved halves) with zero fake box blocking."""
    sign = 1.0 if face_dir in ('+X', '+Y') else -1.0
    # Left half spandrel: theta from pi to pi/2
    pts_l = [(-half_w, z_top), (-half_w, z_spring)]
    for i in range(segs // 2 + 1):
        th = math.pi - (math.pi * 0.5) * (i / (segs // 2))
        pts_l.append((arch_r * math.cos(th), z_spring + arch_r * math.sin(th)))
    pts_l.append((0.0, z_top))
    add_extruded_2d_panel(bm, face_dir, u_center, 0.0, d_inner, d_outer, pts_l, mat_idx)

    # Right half spandrel: theta from pi/2 to 0
    pts_r = [(0.0, z_top)]
    for i in range(segs // 2 + 1):
        th = (math.pi * 0.5) * (1.0 - i / (segs // 2))
        pts_r.append((arch_r * math.cos(th), z_spring + arch_r * math.sin(th)))
    pts_r.extend([(half_w, z_spring), (half_w, z_top)])
    add_extruded_2d_panel(bm, face_dir, u_center, 0.0, d_inner, d_outer, pts_r, mat_idx)

    # Molded white stone arch ring (archivolt) around the semicircle
    r_in = arch_r
    r_out = arch_r + 0.34
    d_ring_in = d_outer - 0.14 * sign
    d_ring_out = d_outer + 0.16 * sign
    for i in range(segs):
        t0 = math.pi * (1.0 - i / segs)
        t1 = math.pi * (1.0 - (i + 1) / segs)
        quad = [
            (r_in * math.cos(t0), z_spring + r_in * math.sin(t0)),
            (r_in * math.cos(t1), z_spring + r_in * math.sin(t1)),
            (r_out * math.cos(t1), z_spring + r_out * math.sin(t1)),
            (r_out * math.cos(t0), z_spring + r_out * math.sin(t0)),
        ]
        add_extruded_2d_panel(bm, face_dir, u_center, 0.0, d_ring_in, d_ring_out, quad, MAT_STONE)
    # Prominent stone keystone at crown
    add_facade_box(bm, face_dir, u_center, -0.32, 0.32, z_spring + arch_r - 0.10, z_spring + arch_r + 0.62,
                   d_outer - 0.08 * sign, d_outer + 0.28 * sign, MAT_STONE)


def add_oculus(bm, face_dir, u_center, z_center, r_outer, r_inner, d_wall, mat_ring=MAT_STONE, segs=16):
    """Circular bull's-eye stone window (牛眼窗) with 4-point keystones & crossed dark muntins."""
    sign = 1.0 if face_dir in ('+X', '+Y') else -1.0
    # Circular recessed glass disc
    disc_pts = [(r_inner * math.cos(2 * math.pi * i / segs), z_center + r_inner * math.sin(2 * math.pi * i / segs)) for i in range(segs)]
    add_extruded_2d_panel(bm, face_dir, u_center, 0.0, d_wall - 0.10 * sign, d_wall + 0.06 * sign, disc_pts, MAT_GLASS)
    # Stone ring segments
    for i in range(segs):
        a0 = 2 * math.pi * i / segs
        a1 = 2 * math.pi * (i + 1) / segs
        quad = [
            (r_inner * math.cos(a0), z_center + r_inner * math.sin(a0)),
            (r_inner * math.cos(a1), z_center + r_inner * math.sin(a1)),
            (r_outer * math.cos(a1), z_center + r_outer * math.sin(a1)),
            (r_outer * math.cos(a0), z_center + r_outer * math.sin(a0)),
        ]
        add_extruded_2d_panel(bm, face_dir, u_center, 0.0, d_wall - 0.05 * sign, d_wall + 0.28 * sign, quad, mat_ring)
    # 4 cardinal keystones (N/S/E/W)
    kw = r_outer * 0.24
    kh = r_outer * 0.30
    add_facade_box(bm, face_dir, u_center, -kw, kw, z_center + r_inner - 0.05, z_center + r_outer + kh * 0.6, d_wall, d_wall + 0.36 * sign, mat_ring)
    add_facade_box(bm, face_dir, u_center, -kw, kw, z_center - r_outer - kh * 0.6, z_center - r_inner + 0.05, d_wall, d_wall + 0.36 * sign, mat_ring)
    add_facade_box(bm, face_dir, u_center, -r_outer - kh * 0.5, -r_inner + 0.05, z_center - kw, z_center + kw, d_wall, d_wall + 0.36 * sign, mat_ring)
    add_facade_box(bm, face_dir, u_center, r_inner - 0.05, r_outer + kh * 0.5, z_center - kw, z_center + kw, d_wall, d_wall + 0.36 * sign, mat_ring)
    # Crossed muntin bars
    add_facade_box(bm, face_dir, u_center, -0.05, 0.05, z_center - r_inner, z_center + r_inner, d_wall + 0.04 * sign, d_wall + 0.14 * sign, MAT_WOOD_FRAME)
    add_facade_box(bm, face_dir, u_center, -r_inner, r_inner, z_center - 0.05, z_center + 0.05, d_wall + 0.04 * sign, d_wall + 0.14 * sign, MAT_WOOD_FRAME)


def add_mullioned_window(bm, face_dir, u_center, w, z0, z1, d_wall, cols=2, rows=3, sill=True, lintel=True):
    """Recessed architectural window with dark wood frame, mullions, glass, and optional white stone sill/lintel."""
    sign = 1.0 if face_dir in ('+X', '+Y') else -1.0
    hw = w * 0.5
    # Deep shadow backing + glass
    add_facade_box(bm, face_dir, u_center, -hw, hw, z0, z1, d_wall - 0.34 * sign, d_wall - 0.08 * sign, MAT_DARK)
    add_facade_box(bm, face_dir, u_center, -hw + 0.06, hw - 0.06, z0 + 0.06, z1 - 0.06, d_wall - 0.14 * sign, d_wall - 0.02 * sign, MAT_GLASS)
    # Outer dark frame
    ft = 0.09
    add_facade_box(bm, face_dir, u_center, -hw, -hw + ft, z0, z1, d_wall - 0.18 * sign, d_wall + 0.04 * sign, MAT_WOOD_FRAME)
    add_facade_box(bm, face_dir, u_center, hw - ft, hw, z0, z1, d_wall - 0.18 * sign, d_wall + 0.04 * sign, MAT_WOOD_FRAME)
    add_facade_box(bm, face_dir, u_center, -hw, hw, z0, z0 + ft, d_wall - 0.18 * sign, d_wall + 0.04 * sign, MAT_WOOD_FRAME)
    add_facade_box(bm, face_dir, u_center, -hw, hw, z1 - ft, z1, d_wall - 0.18 * sign, d_wall + 0.04 * sign, MAT_WOOD_FRAME)
    for c in range(1, cols):
        uc = -hw + w * (c / cols)
        add_facade_box(bm, face_dir, u_center, uc - 0.04, uc + 0.04, z0, z1, d_wall - 0.10 * sign, d_wall + 0.03 * sign, MAT_WOOD_FRAME)
    for r in range(1, rows):
        zr = z0 + (z1 - z0) * (r / rows)
        add_facade_box(bm, face_dir, u_center, -hw, hw, zr - 0.035, zr + 0.035, d_wall - 0.10 * sign, d_wall + 0.03 * sign, MAT_WOOD_FRAME)
    if sill:
        add_facade_box(bm, face_dir, u_center, -hw - 0.14, hw + 0.14, z0 - 0.18, z0 + 0.02, d_wall - 0.05 * sign, d_wall + 0.22 * sign, MAT_STONE)
    if lintel:
        add_facade_box(bm, face_dir, u_center, -hw - 0.12, hw + 0.12, z1, z1 + 0.26, d_wall - 0.05 * sign, d_wall + 0.18 * sign, MAT_STONE)


def add_balustrade_run(bm, face_dir, u0, u1, z0, z1, d_center, thickness=0.32, spacing=0.52, mat_idx=MAT_STONE):
    """Classical stone balustrade with bottom rail, top coping rail, and spaced balusters."""
    u_mid = 0.5 * (u0 + u1)
    hw = 0.5 * abs(u1 - u0)
    ht = 0.5 * thickness
    add_facade_box(bm, face_dir, u_mid, -hw, hw, z0, z0 + 0.16, d_center - ht, d_center + ht, mat_idx)
    add_facade_box(bm, face_dir, u_mid, -hw, hw, z1 - 0.18, z1, d_center - ht * 1.15, d_center + ht * 1.15, mat_idx)
    n = max(2, int((abs(u1 - u0) - 0.2) / spacing))
    for i in range(n):
        t = (i + 0.5) / n
        u = -hw + 0.12 + (2 * hw - 0.24) * t
        add_facade_box(bm, face_dir, u_mid, u - 0.08, u + 0.08, z0 + 0.16, z1 - 0.18, d_center - ht * 0.65, d_center + ht * 0.65, mat_idx)


def add_roof_lantern(bm, cx, cy, z_base):
    """Authentic square oxidized-copper roof ventilator lantern (銅圓頂通氣小塔)."""
    add_box(bm, cx - 1.30, cx + 1.30, cy - 1.30, cy + 1.30, z_base, z_base + 1.50, MAT_COPPER)
    # Dark louver vents on 4 sides
    add_box(bm, cx - 1.35, cx + 1.35, cy - 0.80, cy + 0.80, z_base + 0.35, z_base + 1.12, MAT_DARK)
    add_box(bm, cx - 0.80, cx + 0.80, cy - 1.35, cy + 1.35, z_base + 0.35, z_base + 1.12, MAT_DARK)
    # Cornice + copper cupola dome + small spike
    add_box(bm, cx - 1.48, cx + 1.48, cy - 1.48, cy + 1.48, z_base + 1.50, z_base + 1.76, MAT_COPPER_RIB)
    add_dome_z(bm, cx, cy, z_base + 1.76, 1.26, 1.26, 1.30, 14, 6, MAT_COPPER)
    add_cyl_z(bm, cx, cy, z_base + 3.02, z_base + 4.10, 0.07, 0.02, 6, MAT_BRONZE)


# =====================================================================
# Reusable Arcade Wing Builder (East 7-bay Wings & North/South 8-bay Wings)
# =====================================================================

def build_arcade_wing(bm, face_dir, u_start, u_end, d_outer, wing_depth, num_bays, add_lanterns=True):
    """
    Builds one complete 5-story Tatsuno perimeter wing facing `face_dir`:
      - White rusticated granite plinth (Z=0..3.4) with `num_bays` basement windows
      - 2F-3F deep shadowed loggia (Z=3.4..13.4) with red-brick piers & white balustrades
      - 4F `num_bays` semicircular arches (Z=13.4..18.8) with white archivolts & keystones
      - 4F projecting white cornice & roof balustrade (Z=18.8..20.6)
      - Recessed 5F red-brick attic with `num_bays * 2` twin rectangular windows (Z=20.6..23.8)
      - Oxidized copper green pitched roof (Z=23.8..28.0) + standing seam ribs + 2 copper lanterns
    """
    sign = 1.0 if face_dir in ('+X', '+Y') else -1.0
    d_inner = d_outer - sign * wing_depth
    d_gal_back = d_outer - sign * 2.85   # 2.85m deep shadowed loggia!
    total_len = u_end - u_start
    bay_w = total_len / num_bays
    u_mid = 0.5 * (u_start + u_end)
    half_len = 0.5 * total_len

    # 1. Inner structural wing body (behind the 2.85m deep loggia all the way to the courtyard wall!)
    # Outer rear courtyard facade clad in cream-white plaster (1F-4F) + red brick 5F attic!
    add_facade_box(bm, face_dir, u_mid, -half_len, half_len, 0.0, 20.6, d_inner, d_gal_back, MAT_COURTYARD)
    # Dark interior backing on the gallery side so arcades read with crisp architectural shadow
    add_facade_box(bm, face_dir, u_mid, -half_len, half_len, 3.4, 18.8, d_gal_back - sign * 0.15, d_gal_back + sign * 0.08, MAT_COURTYARD)
    # Floor slabs inside the loggia at 2F, 3F, 4F, and 4F ceiling
    for z_sl in (3.4, 8.4, 13.4, 18.8):
        add_facade_box(bm, face_dir, u_mid, -half_len, half_len, z_sl - 0.36, z_sl, d_gal_back, d_outer - sign * 0.20, MAT_STONE)

    # 2. White rusticated granite ground basement plinth (Z=0..3.4) + cornice band
    add_facade_box(bm, face_dir, u_mid, -half_len, half_len, 0.0, 3.2, d_gal_back, d_outer + sign * 0.22, MAT_PLINTH)
    add_facade_box(bm, face_dir, u_mid, -half_len, half_len, 3.2, 3.65, d_gal_back, d_outer + sign * 0.42, MAT_STONE)

    # 3. Continuous 4F Main Entablature Cornice (Z=18.8..19.7) + Roof Balustrade (Z=19.7..20.75)
    add_facade_box(bm, face_dir, u_mid, -half_len, half_len, 18.6, 19.25, d_gal_back, d_outer + sign * 0.48, MAT_STONE)
    add_facade_box(bm, face_dir, u_mid, -half_len, half_len, 19.25, 19.75, d_gal_back, d_outer + sign * 0.78, MAT_STONE)
    # Continuous 2F->3F and 3F->4F horizontal white stone stringcourses across gallery edge
    add_facade_box(bm, face_dir, u_mid, -half_len, half_len, 13.10, 13.65, d_outer - sign * 0.80, d_outer + sign * 0.32, MAT_STONE)

    # 4. Build each of the exact `num_bays` bays
    pier_w = 1.08
    arch_r = (bay_w - pier_w) * 0.50
    for i in range(num_bays + 1):
        u_p = u_start + i * bay_w
        pw = pier_w * (0.65 if (i == 0 or i == num_bays) else 1.0)
        hp = pw * 0.5
        # Continuous 2F-3F red-brick pier with white base & white capital ONLY (matching `01` & `05_historic_1934_20.jpg`!)
        add_facade_box(bm, face_dir, u_p, -hp, hp, 3.65, 4.18, d_outer - sign * 0.95, d_outer + sign * 0.16, MAT_STONE)
        add_facade_box(bm, face_dir, u_p, -hp, hp, 4.18, 12.60, d_outer - sign * 0.95, d_outer + sign * 0.12, MAT_BRICK)
        add_facade_box(bm, face_dir, u_p, -hp - 0.08, hp + 0.08, 12.60, 13.15, d_outer - sign * 0.98, d_outer + sign * 0.24, MAT_STONE)
        # 4F white stone vertical fluted pier / bracket between semicircular arches
        add_facade_box(bm, face_dir, u_p, -hp * 0.94, hp * 0.94, 13.65, 18.60, d_outer - sign * 0.88, d_outer + sign * 0.26, MAT_STONE)
        # Roof balustrade square stone pedestal aligned directly above pier
        add_facade_box(bm, face_dir, u_p, -0.36, 0.36, 19.75, 20.85, d_outer - sign * 0.36, d_outer + sign * 0.34, MAT_STONE)

    for i in range(num_bays):
        u_bay = u_start + (i + 0.5) * bay_w
        clear_hw = (bay_w - pier_w) * 0.5
        # Basement segmental window on plinth
        add_mullioned_window(bm, face_dir, u_bay, min(2.1, clear_hw * 1.3), 0.75, 2.55, d_outer + sign * 0.22, cols=3, rows=2, sill=True, lintel=True)
        # 2F & 3F balustrades across gallery opening
        add_balustrade_run(bm, face_dir, u_bay - clear_hw, u_bay + clear_hw, 3.65, 4.75, d_outer - sign * 0.30, 0.28, 0.45)
        add_balustrade_run(bm, face_dir, u_bay - clear_hw, u_bay + clear_hw, 8.40, 9.50, d_outer - sign * 0.30, 0.28, 0.45)
        # 2F & 3F tall French windows on the deeply recessed gallery back wall
        add_mullioned_window(bm, face_dir, u_bay, min(1.55, clear_hw * 0.95), 3.85, 7.60, d_gal_back + sign * 0.08, cols=2, rows=3, sill=False, lintel=True)
        add_mullioned_window(bm, face_dir, u_bay, min(1.55, clear_hw * 0.95), 8.65, 12.40, d_gal_back + sign * 0.08, cols=2, rows=3, sill=False, lintel=True)
        # 4F balustrade + recessed back window + TRUE HOLLOW WHITE-STONE SEMICIRCULAR ARCH (matching `01` & `05`!)
        add_balustrade_run(bm, face_dir, u_bay - clear_hw, u_bay + clear_hw, 13.65, 14.70, d_outer - sign * 0.30, 0.28, 0.45)
        add_mullioned_window(bm, face_dir, u_bay, min(1.60, clear_hw * 0.95), 13.90, 17.55, d_gal_back + sign * 0.08, cols=2, rows=3, sill=False, lintel=True)
        add_arch_spandrel(bm, face_dir, u_bay, bay_w * 0.50, arch_r, 16.05, 18.60, d_outer - sign * 0.85, d_outer + sign * 0.08, MAT_STONE, segs=14)
        # Roof parapet balustrade between pier pedestals
        add_balustrade_run(bm, face_dir, u_bay - clear_hw + 0.10, u_bay + clear_hw - 0.10, 19.75, 20.72, d_outer - sign * 0.02, 0.28, 0.44)

    # 5. Recessed 5F Red-Brick Attic Story (set back 1.85m, with EXACTLY 2 twin windows per bay!)
    d_attic_out = d_outer - sign * 1.85
    add_facade_box(bm, face_dir, u_mid, -half_len, half_len, 20.6, 23.85, d_inner, d_attic_out, MAT_BRICK)
    # 5F white stone horizontal trim & top cornice
    add_facade_box(bm, face_dir, u_mid, -half_len, half_len, 22.85, 23.18, d_inner - sign * 0.12, d_attic_out + sign * 0.14, MAT_STONE)
    add_facade_box(bm, face_dir, u_mid, -half_len, half_len, 23.62, 24.05, d_inner - sign * 0.20, d_attic_out + sign * 0.28, MAT_STONE)
    for i in range(num_bays):
        u_bay = u_start + (i + 0.5) * bay_w
        # Dividing brick/stone pilaster at bay edges
        if i > 0:
            u_div = u_start + i * bay_w
            add_facade_box(bm, face_dir, u_div, -0.26, 0.26, 20.6, 23.85, d_attic_out - sign * 0.1, d_attic_out + sign * 0.18, MAT_STONE)
        # Twin rectangular attic windows matching 1934 photo `05_historic_1934_20.jpg`
        off = bay_w * 0.21
        add_mullioned_window(bm, face_dir, u_bay - off, 1.02, 21.15, 22.72, d_attic_out, cols=2, rows=2, sill=True, lintel=True)
        add_mullioned_window(bm, face_dir, u_bay + off, 1.02, 21.15, 22.72, d_attic_out, cols=2, rows=2, sill=True, lintel=True)

    # 6. Inner Courtyard Rear Facade Windows (cream-white 1F-4F + 5F brick band, facing opposite `face_dir`)
    opp = {'+X': '-X', '-X': '+X', '+Y': '-Y', '-Y': '+Y'}[face_dir]
    for i in range(num_bays):
        u_bay = u_start + (i + 0.5) * bay_w
        for z0, z1 in ((1.0, 2.7), (4.4, 7.3), (9.2, 12.1), (14.2, 17.1), (21.1, 22.8)):
            add_mullioned_window(bm, opp, u_bay, 1.65, z0, z1, d_inner, cols=2, rows=2, sill=True, lintel=True)
    # Courtyard white stringcourses
    for z_band in (3.4, 8.4, 13.4, 18.8, 20.5):
        add_facade_box(bm, opp, u_mid, -half_len, half_len, z_band - 0.18, z_band + 0.18, d_inner, d_inner - sign * 0.22, MAT_STONE)

    # 7. Oxidized-Copper Green Pitched Roof (Z=24.0..28.1) + Standing Seam Ribs + 2 Roof Lanterns!
    if face_dir in ('+X', '-X'):
        rx0, rx1 = min(d_inner, d_attic_out) - 0.3, max(d_inner, d_attic_out) + 0.3
        ry0, ry1 = u_start, u_end
        add_prism_roof(bm, rx0, rx1, ry0, ry1, 24.0, 28.1, 'Y', 1.6, MAT_COPPER)
        rcx = 0.5 * (rx0 + rx1)
        # Ridge cap
        add_box(bm, rcx - 0.26, rcx + 0.26, ry0 + 1.5, ry1 - 1.5, 27.95, 28.42, MAT_COPPER_RIB)
        # Subtle standing seam ribs every 3.5m
        n_ribs = max(4, int((ry1 - ry0) / 3.8))
        for k in range(1, n_ribs):
            yk = ry0 + (ry1 - ry0) * (k / n_ribs)
            add_box(bm, rx0 + 0.2, rx1 - 0.2, yk - 0.06, yk + 0.06, 24.05, 24.30, MAT_COPPER_RIB)
        if add_lanterns:
            for frac in (0.30, 0.70):
                add_roof_lantern(bm, rcx, ry0 + (ry1 - ry0) * frac, 27.45)
    else:
        rx0, rx1 = -u_end, -u_start
        if face_dir == '-Y':
            rx0, rx1 = u_start, u_end
        ry0, ry1 = min(d_inner, d_attic_out) - 0.3, max(d_inner, d_attic_out) + 0.3
        add_prism_roof(bm, rx0, rx1, ry0, ry1, 24.0, 28.1, 'X', 1.6, MAT_COPPER)
        rcy = 0.5 * (ry0 + ry1)
        add_box(bm, rx0 + 1.5, rx1 - 1.5, rcy - 0.26, rcy + 0.26, 27.95, 28.42, MAT_COPPER_RIB)
        if add_lanterns:
            for frac in (0.30, 0.70):
                add_roof_lantern(bm, rx0 + (rx1 - rx0) * frac, rcy, 27.45)


# =====================================================================
# Grand Corner Pavilion Builder (NE, SE, NW, SW — all 4 identical iconic massing)
# =====================================================================

def build_corner_pavilion(bm, sx, sy):
    """
    sx = +1 (East) or -1 (West), sy = +1 (North) or -1 (South).
    Matches `06_corner_tower_detail.jpg` and `22_Corner_towers...jpg`:
      - 16.4m x 16.4m corner block centered at (cx, cy) = (sx * 32.8, sy * 56.8)
      - Bold Tatsuno red brick + white stone horizontal bands
      - Grand triangular stone pediments with 3-part semicircular Diocletian arched window on BOTH outer faces
      - Ground-level small corner portico on East outer faces (SE & NE)
      - Upper stepped attic drum with circular oculi + crenellated white stone parapets
      - Oxidized-copper green 4-slope pyramidal roof + bronze finial (peak Z = 33.4m)
    """
    cx = sx * 32.8
    cy = sy * 56.8
    hw = 8.2  # 16.4m square
    x0, x1 = cx - hw, cx + hw
    y0, y1 = cy - hw, cy + hw

    # 1. White granite plinth (Z=0..3.6)
    add_box(bm, x0 - 0.25, x1 + 0.25, y0 - 0.25, y1 + 0.25, 0.0, 3.25, MAT_PLINTH)
    add_box(bm, x0 - 0.42, x1 + 0.42, y0 - 0.42, y1 + 0.42, 3.25, 3.72, MAT_STONE)

    # 2. Main red-brick pavilion core (Z=3.72..21.2)
    add_box(bm, x0, x1, y0, y1, 3.72, 21.2, MAT_BRICK)

    # 3. Bold Tatsuno horizontal white stone bands across the outer corner piers (kept clear of central windows!)
    band_zs = [4.9, 6.2, 7.5, 8.8, 10.6, 12.1, 13.6, 15.2, 16.8, 18.6]
    for bz in band_zs:
        bh = 0.42 if bz in (8.8, 13.6, 18.6) else 0.32
        add_box(bm, x0 - 0.14, x1 + 0.14, y0 - 0.14, y1 + 0.14, bz, bz + bh, MAT_STONE)

    # Bold 4F entablature cornice
    add_box(bm, x0 - 0.55, x1 + 0.55, y0 - 0.55, y1 + 0.55, 19.2, 20.1, MAT_STONE)
    add_box(bm, x0 - 0.68, x1 + 0.68, y0 - 0.68, y1 + 0.68, 20.1, 20.75, MAT_STONE)

    # 4. Sculpt the TWO outward cardinal faces of this corner pavilion (East/West + North/South)
    ew_dir = '+X' if sx > 0 else '-X'
    ns_dir = '+Y' if sy > 0 else '-Y'
    ew_wall = x1 if sx > 0 else x0
    ns_wall = y1 if sy > 0 else y0

    for fdir, u_cen, d_wall in ((ew_dir, cy, ew_wall), (ns_dir, cx, ns_wall)):
        sign = 1.0 if fdir in ('+X', '+Y') else -1.0
        # Slight central projection bay (8.6m wide)
        add_facade_box(bm, fdir, u_cen, -4.3, 4.3, 3.7, 20.7, d_wall - sign * 0.2, d_wall + sign * 0.55, MAT_BRICK)
        # Put white Tatsuno stripes ONLY on the left & right flanking piers (NEVER cutting through central windows!)
        for bz in band_zs:
            bh = 0.42 if bz in (8.8, 13.6, 18.6) else 0.30
            if bz in (8.8, 13.6, 18.6) or bz < 8.4:
                add_facade_box(bm, fdir, u_cen, -4.38, 4.38, bz, bz + bh, d_wall, d_wall + sign * 0.66, MAT_STONE)
            else:
                add_facade_box(bm, fdir, u_cen, -4.38, -2.05, bz, bz + bh, d_wall, d_wall + sign * 0.66, MAT_STONE)
                add_facade_box(bm, fdir, u_cen, 2.05, 4.38, bz, bz + bh, d_wall, d_wall + sign * 0.66, MAT_STONE)

        # 2F & 3F wide tripartite central windows + narrow side windows (matching `06_corner_tower_detail.jpg`)
        d_proj = d_wall + sign * 0.55
        add_mullioned_window(bm, fdir, u_cen, 3.7, 9.25, 12.95, d_proj + sign * 0.08, cols=4, rows=3, sill=True, lintel=True)
        add_mullioned_window(bm, fdir, u_cen, 3.7, 14.20, 17.85, d_proj + sign * 0.08, cols=4, rows=3, sill=True, lintel=True)
        # Flanking narrow windows (clear of stripes!)
        for su in (-5.9, 5.9):
            add_mullioned_window(bm, fdir, u_cen + su, 1.35, 9.3, 12.5, d_wall + sign * 0.16, cols=2, rows=2, sill=True, lintel=True)
            add_mullioned_window(bm, fdir, u_cen + su, 1.35, 14.4, 17.4, d_wall + sign * 0.16, cols=2, rows=2, sill=True, lintel=True)

        # Grand 4F-5F White Stone Triangular Pediment + Semicircular Diocletian Arched Window!
        # White stone pedestal block under pediment + paired fluted console brackets flanking window
        add_facade_box(bm, fdir, u_cen, -4.55, 4.55, 18.5, 22.0, d_wall, d_wall + sign * 0.78, MAT_STONE)
        for bu in (-3.85, -3.15, 3.15, 3.85):
            add_facade_box(bm, fdir, u_cen, bu - 0.22, bu + 0.22, 19.6, 21.8, d_wall + sign * 0.65, d_wall + sign * 1.05, MAT_STONE)
        # Triangular stone gable tympanum (Z=22.0..25.6)
        tri_pts = [(-4.85, 21.85), (4.85, 21.85), (0.0, 25.65)]
        add_extruded_2d_panel(bm, fdir, u_cen, 0.0, d_wall + sign * 0.10, d_wall + sign * 0.85, tri_pts, MAT_STONE)
        # Thick raking cornice bars on left & right pediment slopes
        rake_l = [(-5.15, 21.75), (0.0, 25.95), (0.0, 25.35), (-4.55, 21.65)]
        rake_r = [(5.15, 21.75), (4.55, 21.65), (0.0, 25.35), (0.0, 25.95)]
        add_extruded_2d_panel(bm, fdir, u_cen, 0.0, d_wall + sign * 0.50, d_wall + sign * 1.12, rake_l, MAT_STONE)
        add_extruded_2d_panel(bm, fdir, u_cen, 0.0, d_wall + sign * 0.50, d_wall + sign * 1.12, rake_r, MAT_STONE)
        # Semicircular Diocletian dark-mullioned window inset inside pediment (crisp dark backing + glass)!
        r_dio = 2.15
        z_dio = 21.0
        dio_pts = [(-r_dio, z_dio)] + [
            (r_dio * math.cos(math.pi * (1.0 - k / 12)), z_dio + r_dio * math.sin(math.pi * (1.0 - k / 12)))
            for k in range(13)
        ] + [(r_dio, z_dio)]
        add_extruded_2d_panel(bm, fdir, u_cen, 0.0, d_wall + sign * 0.78, d_wall + sign * 0.94, dio_pts, MAT_DARK)
        dio_glass = [(-r_dio * 0.92, z_dio + 0.06)] + [
            (r_dio * 0.92 * math.cos(math.pi * (1.0 - k / 12)), z_dio + 0.06 + r_dio * 0.92 * math.sin(math.pi * (1.0 - k / 12)))
            for k in range(13)
        ] + [(r_dio * 0.92, z_dio + 0.06)]
        add_extruded_2d_panel(bm, fdir, u_cen, 0.0, d_wall + sign * 0.88, d_wall + sign * 0.97, dio_glass, MAT_GLASS)
        # Two vertical white mullions dividing Diocletian window into 3 parts + dark crossbars + top keystone
        for mu in (-0.82, 0.82):
            add_facade_box(bm, fdir, u_cen, mu - 0.12, mu + 0.12, z_dio, z_dio + 1.95, d_wall + sign * 0.82, d_wall + sign * 1.02, MAT_STONE)
        add_facade_box(bm, fdir, u_cen, -r_dio * 0.9, r_dio * 0.9, z_dio + 0.92, z_dio + 1.02, d_wall + sign * 0.88, d_wall + sign * 1.01, MAT_WOOD_FRAME)
        add_facade_box(bm, fdir, u_cen, -0.32, 0.32, z_dio + r_dio - 0.1, z_dio + r_dio + 0.78, d_wall + sign * 0.76, d_wall + sign * 1.16, MAT_STONE)

    # Small ground-level columned side entrance portico on East face of SE & NE corner pavilions
    if sx > 0:
        px0, px1 = x1, x1 + 3.4
        py0, py1 = cy - 4.0, cy + 4.0
        add_box(bm, px0, px1 + 0.4, py0 - 0.3, py1 + 0.3, 0.0, 0.65, MAT_PLINTH)
        add_box(bm, px0, px1 + 0.3, py0 - 0.2, py1 + 0.2, 6.2, 7.1, MAT_PORTICO_STONE if False else MAT_STONE_WARM)
        add_box(bm, px0 + 0.1, px1 + 0.1, py0, py1, 7.1, 7.8, MAT_STONE)
        for py in (cy - 3.3, cy - 1.6, cy + 1.6, cy + 3.3):
            add_cyl_z(bm, px1 - 0.35, py, 0.65, 6.2, 0.32, 0.28, 12, MAT_STONE_WARM)
        # Dark recessed doorway behind side portico
        add_box(bm, x1 - 0.2, x1 + 0.35, cy - 1.8, cy + 1.8, 0.65, 5.2, MAT_DARK)

    # 5. Stepped Upper Attic Story & Crenellated Corner Tower Drum (Z=21.2..28.8)
    # First attic tier (14.4m square, red brick + heavy stone battlements)
    add_box(bm, cx - 7.3, cx + 7.3, cy - 7.3, cy + 7.3, 20.8, 25.0, MAT_BRICK)
    add_box(bm, cx - 7.55, cx + 7.55, cy - 7.55, cy + 7.55, 24.4, 25.4, MAT_STONE)
    # Corner stone parapet blocks (crenellations)
    for dx_c in (-6.6, 6.6):
        for dy_c in (-6.6, 6.6):
            add_box(bm, cx + dx_c - 1.0, cx + dx_c + 1.0, cy + dy_c - 1.0, cy + dy_c + 1.0, 25.2, 26.5, MAT_STONE)

    # Second upper drum (11.6m square, Z=25.0..28.8) with circular stone oculi on all 4 faces!
    add_box(bm, cx - 5.8, cx + 5.8, cy - 5.8, cy + 5.8, 25.0, 28.4, MAT_BRICK)
    add_box(bm, cx - 6.15, cx + 6.15, cy - 6.15, cy + 6.15, 28.0, 29.15, MAT_STONE)
    # Crenellated white stone parapet blocks around pyramidal roof base
    for dx_c in (-5.2, 0.0, 5.2):
        for dy_c in (-5.2, 5.2):
            add_box(bm, cx + dx_c - 0.9, cx + dx_c + 0.9, cy + dy_c - 0.85, cy + dy_c + 0.85, 29.15, 30.15, MAT_STONE)
    for dy_c in (-2.6, 2.6):
        for dx_c in (-5.2, 5.2):
            add_box(bm, cx + dx_c - 0.85, cx + dx_c + 0.85, cy + dy_c - 0.75, cy + dy_c + 0.75, 29.15, 30.15, MAT_STONE)
    # Circular oculi on the upper drum (direct world u_center!)
    add_oculus(bm, '+X', cy, 26.7, 1.15, 0.72, cx + 5.8)
    add_oculus(bm, '-X', cy, 26.7, 1.15, 0.72, cx - 5.8)
    add_oculus(bm, '+Y', cx, 26.7, 1.15, 0.72, cy + 5.8)
    add_oculus(bm, '-Y', cx, 26.7, 1.15, 0.72, cy - 5.8)

    # 6. Oxidized-Copper Green 4-Slope Pyramidal Roof + Finial (Z=29.0..33.4)
    add_prism_roof(bm, cx - 5.4, cx + 5.4, cy - 5.4, cy + 5.4, 29.0, 33.4, 'P', 0.0, MAT_COPPER)
    add_box(bm, cx - 0.45, cx + 0.45, cy - 0.45, cy + 0.45, 33.15, 33.85, MAT_COPPER_RIB)
    add_cyl_z(bm, cx, cy, 33.85, 35.6, 0.07, 0.02, 6, MAT_BRONZE)


# =====================================================================
# Central East Front Complex: Porte-Cochere + Twin Domed Turrets + 60m Tower!
# =====================================================================

def build_central_front_and_tower(bm):
    # 1. Central Entrance Hall Core (recessed behind loggia at X=+20.0..+36.8, capped with pale grey-green roof deck!)
    add_box(bm, 20.0, 36.8, -15.2, 15.2, 0.0, 23.8, MAT_BRICK)
    add_box(bm, 19.9, 36.9, -15.3, 15.3, 23.8, 24.18, MAT_CENTRAL_ROOF)
    add_box(bm, 20.0, 38.8, -15.2, 15.2, 0.0, 3.6, MAT_PLINTH)

    # 2. Central 3-Bay White-Stone Recessed Loggia (back wall at X=36.8..37.2, piers at X=38.6..39.9!)
    add_box(bm, 36.6, 37.2, -7.2, 7.2, 3.6, 20.8, MAT_COURTYARD)
    # Recessed balcony slabs & balustrades across the 3 grand central bays (Y = -4.6, 0.0, +4.6)
    add_box(bm, 36.8, 39.8, -7.2, 7.2, 18.8, 20.6, MAT_STONE)
    add_box(bm, 36.8, 39.5, -7.2, 7.2, 13.1, 13.8, MAT_STONE)
    add_box(bm, 36.8, 39.4, -7.2, 7.2, 8.2, 8.7, MAT_STONE)
    for by in (-4.6, 0.0, 4.6):
        bw = 2.9 if by == 0.0 else 2.2
        add_balustrade_run(bm, '+X', by - bw * 0.48, by + bw * 0.48, 13.8, 14.9, 39.2, 0.28, 0.42)
        add_balustrade_run(bm, '+X', by - bw * 0.48, by + bw * 0.48, 8.7, 9.7, 39.2, 0.28, 0.42)
        add_mullioned_window(bm, '+X', by, bw * 0.78, 14.2, 18.1, 37.25, cols=2, rows=3, sill=True, lintel=True)
        add_mullioned_window(bm, '+X', by, bw * 0.78, 9.1, 12.6, 37.25, cols=2, rows=3, sill=True, lintel=True)

    # Tall white stone columns/pilasters framing the 3 central bays
    for py in (-6.5, -2.5, 2.5, 6.5):
        add_box(bm, 38.6, 39.9, py - 0.58, py + 0.58, 3.6, 20.4, MAT_STONE)
        add_box(bm, 38.6, 40.2, py - 0.70, py + 0.70, 18.8, 20.6, MAT_STONE)

    # 4F Central Pediment + Large Semicircular Lunette Window + Flanking Twin Circular Oculi!
    add_box(bm, 36.8, 39.7, -7.4, 7.4, 20.4, 24.4, MAT_BRICK)
    add_box(bm, 37.0, 39.95, -7.4, 7.4, 20.2, 21.1, MAT_STONE)
    # Central semicircular arch pediment (Y=-3.2..+3.2, Z=21.1..25.6)
    ped_pts = [(-3.3, 21.1), (3.3, 21.1), (3.3, 23.9), (0.0, 25.8), (-3.3, 23.9)]
    add_extruded_2d_panel(bm, '+X', 0.0, 0.0, 38.8, 40.15, ped_pts, MAT_STONE)
    # Large semicircular dark lunette window inside central pediment
    r_lun = 2.05
    lun_pts = [(-r_lun, 21.4)] + [
        (r_lun * math.cos(math.pi * (1.0 - k / 12)), 21.4 + r_lun * math.sin(math.pi * (1.0 - k / 12)))
        for k in range(13)
    ] + [(r_lun, 21.4)]
    add_extruded_2d_panel(bm, '+X', 0.0, 0.0, 39.8, 40.22, lun_pts, MAT_GLASS)
    for mu in (-0.85, 0.85):
        add_box(bm, 40.05, 40.28, mu - 0.07, mu + 0.07, 21.4, 23.25, MAT_WOOD_FRAME)
    add_box(bm, 40.05, 40.28, -r_lun, r_lun, 22.35, 22.48, MAT_WOOD_FRAME)
    # Flanking twin circular oculi (Y = -5.25 and +5.25) matching `03_central_tower_closeup.jpg`!
    add_oculus(bm, '+X', -5.25, 22.8, 1.38, 0.85, 39.72)
    add_oculus(bm, '+X', +5.25, 22.8, 1.38, 0.85, 39.72)

    # 3. TWO FLANKING CENTRAL SQUARE TURRETS WITH ORIGINAL 1940 HEMISPHERICAL DOMES!
    # Located at Y = -11.2 and Y = +11.2, width = 8.0m (Y = ±7.2 .. ±15.2), projecting slightly proud (+X to 40.5)
    for sy in (-1.0, 1.0):
        ty = sy * 11.2
        tx0, tx1 = 32.8, 40.55
        ty0, ty1 = ty - 4.0, ty + 4.0
        add_box(bm, tx0, tx1 + 0.2, ty0 - 0.2, ty1 + 0.2, 0.0, 3.6, MAT_PLINTH)
        add_box(bm, tx0, tx1, ty0, ty1, 3.6, 26.8, MAT_BRICK)
        # Bold Tatsuno horizontal white stone stripes (broken cleanly around centered East windows!)
        for bz in (4.8, 6.0, 7.2, 8.6, 10.4, 11.9, 13.4, 15.2, 16.8, 18.6, 20.6, 22.4, 24.0):
            bh = 0.44 if bz in (8.6, 13.4, 18.6, 20.6) else 0.30
            if bz in (8.6, 13.4, 18.6, 20.6, 24.0):
                add_box(bm, tx0 - 0.12, tx1 + 0.14, ty0 - 0.14, ty1 + 0.14, bz, bz + bh, MAT_STONE)
            else:
                # Left & right corner piers only on East face; full on N/S/W sides
                add_box(bm, tx0 - 0.12, tx1 - 0.25, ty0 - 0.14, ty1 + 0.14, bz, bz + bh, MAT_STONE)
                add_box(bm, tx1 - 0.3, tx1 + 0.14, ty0 - 0.14, ty - 1.32, bz, bz + bh, MAT_STONE)
                add_box(bm, tx1 - 0.3, tx1 + 0.14, ty + 1.32, ty1 + 0.14, bz, bz + bh, MAT_STONE)
        # Bold cornices at 4F & turret crown
        add_box(bm, tx0 - 0.35, tx1 + 0.48, ty0 - 0.42, ty1 + 0.42, 19.2, 20.4, MAT_STONE)
        add_box(bm, tx0 - 0.42, tx1 + 0.52, ty0 - 0.46, ty1 + 0.46, 24.6, 25.4, MAT_STONE)
        add_box(bm, tx0 - 0.48, tx1 + 0.56, ty0 - 0.50, ty1 + 0.50, 26.4, 27.3, MAT_STONE)
        # Vertical stack of centered windows on East face of turret
        add_mullioned_window(bm, '+X', ty, 2.35, 4.3, 7.8, tx1 + 0.08, cols=2, rows=3, sill=True, lintel=True)
        add_mullioned_window(bm, '+X', ty, 2.35, 9.2, 12.7, tx1 + 0.08, cols=2, rows=3, sill=True, lintel=True)
        add_mullioned_window(bm, '+X', ty, 2.35, 14.2, 17.8, tx1 + 0.08, cols=2, rows=3, sill=True, lintel=True)
        add_mullioned_window(bm, '+X', ty, 2.20, 21.2, 23.8, tx1 + 0.08, cols=2, rows=2, sill=True, lintel=True)
        # Attic triple-slit stone loggia near turret top (Z=25.4..26.4)
        for du in (-1.4, 0.0, 1.4):
            add_box(bm, tx1 - 0.3, tx1 + 0.12, ty + du - 0.32, ty + du + 0.32, 25.4, 26.4, MAT_DARK)
        # 1940 ORIGINAL HEMISPHERICAL DOME (verified in 1934 `03`/`05` & 1945 `09`!)
        tcx = 0.5 * (tx0 + tx1)
        add_cyl_z(bm, tcx, ty, 27.3, 28.05, 3.05, 3.05, 20, MAT_STONE)
        add_dome_z(bm, tcx, ty, 28.05, 2.95, 2.95, 2.85, 20, 10, MAT_STONE)
        add_cyl_z(bm, tcx, ty, 30.85, 31.65, 0.22, 0.06, 10, MAT_BRONZE)

    # 4. GRAND EAST PORTE-COCHERE (X=+39.0..+48.8, Y=-7.8..+7.8, Z=0..12.6)
    # 1940 ORIGINAL 3-SIDED BAROQUE ARCHED PEDIMENTS + CLUSTERED IONIC COLUMNS + GRANITE STEPS!
    px0, px1 = 38.8, 48.6
    py0, py1 = -7.8, 7.8
    # Elevated granite platform & side carriage ramp curbs (Z=0..2.35)
    add_box(bm, px0, px1 + 0.6, py0 - 0.6, py1 + 0.6, 0.0, 2.35, MAT_PLINTH)
    # Wide 12-step monumental granite front staircase (X=+48.6..+53.6)
    for st in range(12):
        sz0 = st * (2.35 / 12.0)
        sz1 = (st + 1) * (2.35 / 12.0)
        sx_end = 53.6 - st * 0.38
        sy_hw = 10.6 - st * 0.22
        add_box(bm, 48.6, sx_end, -sy_hw, sy_hw, sz0, sz1, MAT_PLINTH)
    # Low flanking granite parapet balustrades left & right of stairs
    for sy_side in (-1.0, 1.0):
        add_box(bm, 47.0, 50.6, sy_side * 8.4 - 1.6, sy_side * 8.4 + 1.6, 0.0, 2.85, MAT_STONE_WARM)
        # Vintage 3-globe bronze street lamps (2 on each side matching `05_porte_cochere_entrance.jpg`!)
        for lx, ly in ((49.6, sy_side * 7.6), (48.2, sy_side * 10.2)):
            add_cyl_z(bm, lx, ly, 2.35, 5.15, 0.14, 0.08, 8, MAT_BRONZE)
            for gy in (-0.34, 0.0, 0.34):
                gz = 5.38 if gy == 0.0 else 5.20
                add_dome_z(bm, lx, ly + gy, gz - 0.16, 0.16, 0.16, 0.32, 10, 6, MAT_LAMP)

    # Hollow Porte-Cochere Interior Vault & Recessed Grand Entrance Doorway
    add_box(bm, px0 - 0.4, px0 + 0.45, -3.4, 3.4, 2.35, 8.8, MAT_DARK)
    add_box(bm, px0, px1, py0, py1, 10.2, 11.4, MAT_STONE_WARM)  # Ceiling & entablature slab
    add_box(bm, px0 - 0.3, px1 + 0.55, py0 - 0.55, py1 + 0.55, 11.2, 12.15, MAT_STONE_WARM)  # Bold cornice

    # East Front Arch Wall (X=+46.8..+48.4) with central grand arch + 2 narrow side arched windows
    add_box(bm, 46.8, 48.3, -7.6, -2.55, 2.35, 10.4, MAT_STONE_WARM)
    add_box(bm, 46.8, 48.3, 2.55, 7.6, 2.35, 10.4, MAT_STONE_WARM)
    add_arch_spandrel(bm, '+X', 0.0, 2.65, 2.55, 7.1, 10.4, 46.8, 48.35, MAT_STONE_WARM, segs=16)
    # 2 narrow arched side windows flanking East grand arch (`05_porte_cochere_entrance.jpg`)
    for sy_w in (-5.65, 5.65):
        add_box(bm, 46.7, 48.42, sy_w - 0.55, sy_w + 0.55, 4.3, 8.2, MAT_DARK)
        add_box(bm, 47.4, 48.38, sy_w - 0.48, sy_w + 0.48, 4.4, 8.1, MAT_GLASS)

    # North & South Side Drive-Through Arches (Y=±6.4..±7.8, direct world X=43.7!)
    for fdir, y_in, y_out in (('+Y', 6.4, 7.8), ('-Y', -6.4, -7.8)):
        u_mid_pc = 43.7
        add_facade_box(bm, fdir, u_mid_pc, -4.9, -2.4, 2.35, 10.4, y_in, y_out, MAT_STONE_WARM)
        add_facade_box(bm, fdir, u_mid_pc, 2.4, 4.9, 2.35, 10.4, y_in, y_out, MAT_STONE_WARM)
        add_arch_spandrel(bm, fdir, u_mid_pc, 2.55, 2.42, 7.0, 10.4, y_in, y_out, MAT_STONE_WARM, segs=14)

    # Clustered Ionic Round Stone Columns framing East, North, and South arches!
    col_coords = [
        # East front paired inner & outer columns (8 columns total on East face!)
        (48.65, -7.25), (48.65, -6.15), (48.65, -3.55), (48.65, -2.55),
        (48.65,  2.55), (48.65,  3.55), (48.65,  6.15), (48.65,  7.25),
        # Side carriage arch paired columns (North & South)
        (47.4, -7.95), (40.2, -7.95), (47.4, 7.95), (40.2, 7.95),
    ]
    for cx_c, cy_c in col_coords:
        add_box(bm, cx_c - 0.56, cx_c + 0.56, cy_c - 0.56, cy_c + 0.56, 2.35, 3.35, MAT_STONE_WARM)
        add_cyl_z(bm, cx_c, cy_c, 3.35, 9.75, 0.42, 0.37, 14, MAT_STONE_WARM)
        # Ionic volute capital block
        add_box(bm, cx_c - 0.54, cx_c + 0.54, cy_c - 0.54, cy_c + 0.54, 9.75, 10.35, MAT_STONE_WARM)

    # 1940 ORIGINAL 3-SIDED CURVED BAROQUE ARCHED PEDIMENTS ON PORTE-COCHERE (`03_historic_1934_17.jpg`)!
    # Direct world u_center: East Y=0.0, North & South X=+43.7 (strictly flush!)
    for fdir, u_c, d_in, d_out, hw_p in (
        ('+X', 0.0, 47.2, 48.95, 3.85),
        ('+Y', 43.7, 6.5, 7.80, 3.35),
        ('-Y', 43.7, -6.5, -7.80, 3.35),
    ):
        pts_ped = [(-hw_p, 12.1)]
        for k in range(15):
            th = math.pi * (1.0 - k / 14)
            pts_ped.append((hw_p * math.cos(th), 12.1 + 2.20 * math.sin(th)))
        pts_ped.append((hw_p, 12.1))
        add_extruded_2d_panel(bm, fdir, u_c, 0.0, d_in, d_out, pts_ped, MAT_STONE_WARM)
        # Carved Baroque cartouche cresting medallion in pediment center
        add_oculus(bm, fdir, u_c, 13.0, 0.80, 0.38, d_out - (0.04 if fdir in ('+X', '+Y') else -0.04), MAT_STONE, segs=12)

    # =====================================================================
    # 5. MONUMENTAL 60-METER 11-STORY CENTRAL RED-BRICK TOWER (X=+30.5, Y=0.0)
    # =====================================================================
    tx, ty = 30.5, 0.0
    thw = 4.95  # Authentic slender 9.9m x 9.9m square tower shaft matching `01` & `03_central_tower_closeup.jpg`!

    # Tower Base Transition Pedestal (Z=23.8..28.8) with 3 narrow arched windows clearly visible above pediment!
    add_box(bm, tx - 5.5, tx + 5.5, ty - 5.5, ty + 5.5, 23.8, 28.8, MAT_BRICK)
    for bz in (25.4, 26.6, 27.8):
        add_box(bm, tx - 5.65, tx + 5.65, ty - 5.65, ty + 5.65, bz, bz + 0.32, MAT_STONE)
    add_box(bm, tx + 4.8, tx + 5.65, ty - 2.6, ty + 2.6, 25.4, 28.4, MAT_STONE)
    for du in (-1.55, 0.0, 1.55):
        add_mullioned_window(bm, '+X', du, 0.86, 25.8, 28.0, tx + 5.65, cols=1, rows=2, sill=True, lintel=True)

    # Main Red-Brick Shaft (Z=28.8..44.6)
    add_box(bm, tx - thw, tx + thw, ty - thw, ty + thw, 28.8, 44.6, MAT_BRICK)
    # Subtle projecting vertical corner brick pilasters on all 4 corners
    for sx_p in (-1.0, 1.0):
        for sy_p in (-1.0, 1.0):
            add_box(bm, tx + sx_p * (thw - 0.85) - 0.85, tx + sx_p * (thw - 0.85) + 0.85,
                    ty + sy_p * (thw - 0.85) - 0.85, ty + sy_p * (thw - 0.85) + 0.85, 28.8, 44.6, MAT_BRICK)
    # Vertical window stack on ALL 4 faces (matching `03_central_tower_closeup.jpg` & `04_central_tower_detail2.jpg`)
    for fdir, u_c, d_w in (
        ('+X', ty, tx + thw), ('-X', ty, tx - thw),
        ('+Y', tx, ty + thw), ('-Y', tx, ty - thw),
    ):
        sign = 1.0 if fdir in ('+X', '+Y') else -1.0
        # 2 tall centered mullioned windows (lower & upper) with crisp white stone surrounds
        add_mullioned_window(bm, fdir, u_c, 1.72, 31.2, 35.1, d_w + sign * 0.05, cols=2, rows=3, sill=True, lintel=True)
        add_mullioned_window(bm, fdir, u_c, 1.72, 36.9, 40.8, d_w + sign * 0.05, cols=2, rows=3, sill=True, lintel=True)
        # White stone panel near top of shaft housing TWIN SMALL SQUARE WINDOWS (雙小方窗)
        add_facade_box(bm, fdir, u_c, -1.55, 1.55, 41.8, 44.5, d_w - sign * 0.1, d_w + sign * 0.16, MAT_STONE)
        add_mullioned_window(bm, fdir, u_c - 0.62, 0.80, 42.55, 43.90, d_w + sign * 0.18, cols=1, rows=1, sill=False, lintel=False)
        add_mullioned_window(bm, fdir, u_c + 0.62, 0.80, 42.55, 43.90, d_w + sign * 0.18, cols=1, rows=1, sill=False, lintel=False)

    # Heavy Cantilevered Baroque White Stone Corbel Cornice (Z=44.4..45.8) + Scrolled Corner Brackets
    add_box(bm, tx - 5.45, tx + 5.45, ty - 5.45, ty + 5.45, 44.4, 45.05, MAT_STONE)
    add_box(bm, tx - 6.05, tx + 6.05, ty - 6.05, ty + 6.05, 45.05, 45.85, MAT_STONE)
    for sx_b in (-1.0, 1.0):
        for sy_b in (-1.0, 1.0):
            add_box(bm, tx + sx_b * 5.0 - 0.85, tx + sx_b * 5.0 + 0.85,
                    ty + sy_b * 5.0 - 0.85, ty + sy_b * 5.0 + 0.85, 43.3, 45.1, MAT_STONE)

    # Oculus Tier (Z=45.85..48.4) — Circular Stone Oculus + Flanking Triple-Bracket Triglyphs on ALL 4 Faces!
    add_box(bm, tx - 5.25, tx + 5.25, ty - 5.25, ty + 5.25, 45.85, 48.4, MAT_BRICK)
    # Tatsuno stripes ONLY on the 4 corner piers (clear of central oculus!)
    for sx_c in (-1.0, 1.0):
        for sy_c in (-1.0, 1.0):
            for bz in (46.3, 47.15, 47.95):
                add_box(bm, tx + sx_c * 4.55 - 0.85, tx + sx_c * 4.55 + 0.85,
                        ty + sy_c * 4.55 - 0.85, ty + sy_c * 4.55 + 0.85, bz, bz + 0.30, MAT_STONE)
    add_box(bm, tx - 5.85, tx + 5.85, ty - 5.85, ty + 5.85, 48.05, 48.75, MAT_STONE)
    for fdir, u_c, d_w in (
        ('+X', ty, tx + 5.25), ('-X', ty, tx - 5.25),
        ('+Y', tx, ty + 5.25), ('-Y', tx, ty - 5.25),
    ):
        sign = 1.0 if fdir in ('+X', '+Y') else -1.0
        add_oculus(bm, fdir, u_c, 47.0, 1.25, 0.75, d_w + sign * 0.14)
        for bu in (-2.25, 2.25):
            add_facade_box(bm, fdir, u_c, bu - 0.65, bu + 0.65, 45.85, 48.2, d_w, d_w + sign * 0.56, MAT_STONE)

    # Upper Arched Belfry Observation Tier (Z=48.75..53.8) — Paired Banded Columns + CLEAN Arch Opening (NO bars across arch!)
    add_box(bm, tx - 5.15, tx + 5.15, ty - 5.15, ty + 5.15, 48.75, 53.75, MAT_BRICK)
    # Tatsuno red/white stripes STRICTLY on the 4 corner piers (matching `04_central_tower_detail2.jpg`!)
    for sx_c in (-1.0, 1.0):
        for sy_c in (-1.0, 1.0):
            for bz in (49.45, 50.4, 51.35, 52.3, 53.15):
                add_box(bm, tx + sx_c * 4.45 - 0.86, tx + sx_c * 4.45 + 0.86,
                        ty + sy_c * 4.45 - 0.86, ty + sy_c * 4.45 + 0.86, bz, bz + 0.34, MAT_STONE)
    add_box(bm, tx - 5.65, tx + 5.65, ty - 5.65, ty + 5.65, 53.45, 54.15, MAT_STONE)

    for fdir, u_c, d_w in (
        ('+X', ty, tx + 5.15), ('-X', ty, tx - 5.15),
        ('+Y', tx, ty + 5.15), ('-Y', tx, ty - 5.15),
    ):
        sign = 1.0 if fdir in ('+X', '+Y') else -1.0
        # Recessed tall arched belfry window (clean dark mullions & glass, zero stripes crossing it!)
        add_facade_box(bm, fdir, u_c, -1.18, 1.18, 49.0, 52.7, d_w - sign * 0.55, d_w + sign * 0.08, MAT_DARK)
        add_mullioned_window(bm, fdir, u_c, 2.05, 49.1, 52.5, d_w + sign * 0.08, cols=3, rows=4, sill=True, lintel=False)
        # Paired banded/rusticated columns left & right of belfry arch (matching `04_central_tower_detail2.jpg`!)
        for cu in (-2.55, -1.65, 1.65, 2.55):
            add_facade_box(bm, fdir, u_c, cu - 0.30, cu + 0.30, 48.75, 52.95, d_w, d_w + sign * 0.78, MAT_STONE)
            for rz in (49.45, 50.45, 51.45):
                add_facade_box(bm, fdir, u_c, cu - 0.40, cu + 0.40, rz, rz + 0.32, d_w + sign * 0.05, d_w + sign * 0.92, MAT_STONE)
        # Bold curved semicircular stone hood pediment over the belfry arch!
        hood_pts = [(-2.35, 52.6)] + [
            (2.35 * math.cos(math.pi * (1.0 - k / 12)), 52.6 + 1.50 * math.sin(math.pi * (1.0 - k / 12)))
            for k in range(13)
        ] + [(2.35, 52.6)]
        add_extruded_2d_panel(bm, fdir, u_c, 0.0, d_w, d_w + sign * 1.02, hood_pts, MAT_STONE)

    # Tapering Dark Mansard Bonnet + 8 Stone Piers + Graceful Pyramidal Roof Cap + 1940 Bronze Finial!
    # Tapered 4-slope frustum for dark mansard bonnet (Z=54.15..56.35)
    add_prism_roof(bm, tx - 4.75, tx + 4.75, ty - 4.75, ty + 4.75, 54.15, 59.8, 'P', 0.0, MAT_MANSARD)
    # 8 sculpted stone piers around mansard base
    for sx_p in (-1.0, 1.0):
        for off_p in (-2.05, 2.05):
            add_box(bm, tx + sx_p * 4.55 - 0.48, tx + sx_p * 4.55 + 0.48,
                    ty + off_p - 0.48, ty + off_p + 0.48, 54.15, 56.35, MAT_STONE)
            add_box(bm, tx + off_p - 0.48, tx + off_p + 0.48,
                    ty + sx_p * 4.55 - 0.48, ty + sx_p * 4.55 + 0.48, 54.15, 56.35, MAT_STONE)
    # Crisp light grey-green pyramidal top cap (Z=56.05..59.45, clean taper matching `04_central_tower_detail2.jpg`!)
    add_prism_roof(bm, tx - 4.15, tx + 4.15, ty - 4.15, ty + 4.15, 56.05, 59.45, 'P', 0.0, MAT_CENTRAL_ROOF)
    # Sculpted finial urn base + slender bronze lightning-rod spire with small circular ring (Z=59.4..63.2, NO FLAG!)
    add_cyl_z(bm, tx, ty, 59.35, 60.15, 0.52, 0.22, 12, MAT_BRONZE)
    add_cyl_z(bm, tx, ty, 60.15, 63.25, 0.11, 0.03, 8, MAT_BRONZE)
    add_cyl_z(bm, tx, ty, 62.15, 62.35, 0.46, 0.46, 12, MAT_BRONZE)


# =====================================================================
# West Rear Wing (博愛路) + Semicircular 4-Column Ionic Portico + Central Spine
# =====================================================================

def build_west_wing_and_central_spine(bm):
    # 1. West Rear Flanking Wings (North: Y=+12.0..+48.6, South: Y=-48.6..-12.0; X=-41.0..-21.0)
    # Built with the same crisp Tatsuno architectural discipline (6 bays per wing, matching `09_south_judicial_view.jpg`)
    build_arcade_wing(bm, '-X', -48.6, -12.0, -41.0, 20.0, num_bays=6, add_lanterns=False)
    build_arcade_wing(bm, '-X', 12.0, 48.6, -41.0, 20.0, num_bays=6, add_lanterns=False)

    # 2. Central West Rear Pavilion (X=-41.8..-21.0, Y=-12.0..+12.0) — topped by oxidized-copper green pyramidal roof!
    add_box(bm, -41.6, -21.0, -12.2, 12.2, 0.0, 3.6, MAT_PLINTH)
    add_box(bm, -41.4, -21.0, -12.0, 12.0, 3.6, 25.0, MAT_BRICK)
    # Tatsuno horizontal stone bands kept cleanly behind window glass plane (-41.52) on non-floor levels
    for bz in (5.0, 6.4, 8.2, 10.2, 15.1, 20.1, 23.9):
        bh = 0.44 if bz in (8.2, 15.1, 20.1, 23.9) else 0.30
        add_box(bm, -41.56, -20.8, -12.2, 12.2, bz, bz + bh, MAT_STONE)
    add_box(bm, -42.0, -20.8, -12.5, 12.5, 24.4, 25.5, MAT_STONE)
    # West facade upper tall windows proud of brick/stripe face (`07_west_rear_gate.jpg`)
    for wy in (-8.2, -3.6, 0.0, 3.6, 8.2):
        w_w = 2.6 if wy == 0.0 else 1.85
        add_mullioned_window(bm, '-X', wy, w_w, 10.9, 14.7, -41.58, cols=3, rows=3, sill=True, lintel=True)
        add_mullioned_window(bm, '-X', wy, w_w, 15.9, 19.6, -41.58, cols=3, rows=3, sill=True, lintel=True)
        add_mullioned_window(bm, '-X', wy, w_w * 0.85, 21.1, 23.5, -41.58, cols=2, rows=2, sill=True, lintel=True)
    # Green copper 4-slope pyramidal roof on West Central Pavilion (visible in `00_aerial_z19_centered.jpg` & `09_south_judicial_view.jpg`!)
    add_prism_roof(bm, -41.0, -22.2, -11.4, 11.4, 25.4, 31.8, 'P', 0.0, MAT_COPPER)
    add_box(bm, -32.2, -31.0, -0.6, 0.6, 31.6, 32.3, MAT_COPPER_RIB)

    # 3. ICONIC SEMICIRCULAR 4-COLUMN IONIC WEST PORTICO (`07_west_rear_gate.jpg`)!
    # Projects west from X = -41.4 to X = -47.2, Y = -6.2..+6.2
    cx_wp, cy_wp = -41.4, 0.0
    r_wp = 5.6
    # Semicircular stone step plinth + entablature roof + stone balustrade!
    segs = 20
    # Build semicircular slab for floor (Z=0..0.7) and roof entablature (Z=7.8..9.2)
    for z_a, z_b, rr, mat in ((0.0, 0.72, r_wp + 0.55, MAT_PLINTH), (7.8, 9.15, r_wp + 0.35, MAT_STONE), (9.15, 9.55, r_wp + 0.55, MAT_STONE)):
        pts_top = [bm.verts.new((cx_wp, cy_wp, z_b))]
        pts_bot = [bm.verts.new((cx_wp, cy_wp, z_a))]
        for k in range(segs + 1):
            th = math.pi * 0.5 + math.pi * (k / segs)  # +Y through -X to -Y
            px = cx_wp + rr * math.cos(th)
            py = cy_wp + rr * math.sin(th)
            pts_top.append(bm.verts.new((px, py, z_b)))
            pts_bot.append(bm.verts.new((px, py, z_a)))
        for k in range(1, segs + 1):
            ft = bm.faces.new((pts_top[0], pts_top[k], pts_top[k + 1]))
            ft.material_index = mat
            fb = bm.faces.new((pts_bot[0], pts_bot[k + 1], pts_bot[k]))
            fb.material_index = mat
            fs = bm.faces.new((pts_bot[k], pts_bot[k + 1], pts_top[k + 1], pts_top[k]))
            fs.material_index = mat
    # 4 Grand Ionic Columns around the semicircle + 2 wall pilasters (`07_west_rear_gate.jpg`)
    for ang_deg in (116, 152, 208, 244):
        th = math.radians(ang_deg)
        px = cx_wp + (r_wp - 0.35) * math.cos(th)
        py = cy_wp + (r_wp - 0.35) * math.sin(th)
        add_box(bm, px - 0.62, px + 0.62, py - 0.62, py + 0.62, 0.72, 1.85, MAT_PLINTH)
        add_cyl_z(bm, px, py, 1.85, 7.35, 0.44, 0.38, 16, MAT_STONE)
        add_box(bm, px - 0.58, px + 0.58, py - 0.58, py + 0.58, 7.35, 7.85, MAT_STONE)
    # Curved top stone balustrade posts around semicircular portico roof
    for k in range(15):
        th = math.pi * 0.56 + math.pi * 0.88 * (k / 14)
        px = cx_wp + (r_wp + 0.12) * math.cos(th)
        py = cy_wp + (r_wp + 0.12) * math.sin(th)
        add_cyl_z(bm, px, py, 9.55, 10.65, 0.12, 0.12, 6, MAT_STONE)
    # Recessed 3 arched portals on the West entrance wall behind portico
    for dy_d, dw_d, dh_d in ((0.0, 2.5, 5.8), (-3.1, 1.4, 4.8), (3.1, 1.4, 4.8)):
        add_box(bm, -41.7, -41.2, dy_d - dw_d * 0.5, dy_d + dw_d * 0.5, 0.72, 0.72 + dh_d, MAT_DARK)

    # 4. CENTRAL EAST-WEST SPINE DIVIDING NORTH & SOUTH COURTYARDS (X=-21.0..+20.0, Y=-12.0..+12.0)
    # Matches `00_aerial_z19_centered.jpg` & `07_aerial_courtyard_中華民國總統府南苑.jpg.jpg`!
    # Cream-white classical courtyard walls + pale grey-green vaulted hall & pitched auditorium roofs
    add_box(bm, -21.0, 20.5, -12.0, 12.0, 0.0, 20.6, MAT_COURTYARD)
    # Courtyard-facing arched windows along both North (+Y=12.0) & South (-Y=-12.0) faces of central spine
    for ix in range(8):
        wx = -17.5 + ix * 5.0
        for z0, z1 in ((1.2, 3.0), (4.6, 7.6), (9.4, 12.4), (14.4, 17.6)):
            add_mullioned_window(bm, '+Y', wx, 2.0, z0, z1, 12.0, cols=2, rows=2, sill=True, lintel=True)
            add_mullioned_window(bm, '-Y', wx, 2.0, z0, z1, -12.0, cols=2, rows=2, sill=True, lintel=True)
    # East section of spine: Grand Rotunda / Skylight Hall (X=+1.0..+20.0) with pale vaulted mansard roof
    add_box(bm, 1.0, 20.0, -11.4, 11.4, 20.6, 23.4, MAT_STONE)
    add_prism_roof(bm, 1.2, 19.8, -11.0, 11.0, 23.4, 28.4, 'X', 4.5, MAT_CENTRAL_ROOF)
    # West section of spine: Main Assembly Hall / Auditorium (X=-21.0..+1.0) with pale hipped roof
    add_box(bm, -21.0, 1.0, -10.8, 10.8, 20.6, 23.0, MAT_COURTYARD)
    add_prism_roof(bm, -20.8, 0.8, -10.5, 10.5, 23.0, 27.6, 'X', 3.6, MAT_CENTRAL_ROOF)


# =====================================================================
# Ground Context (Separate Object — Stripped Cleanly on GLB Bake!)
# =====================================================================

def build_ground_context(mats):
    bm = bmesh.new()
    # Clean 1940 gravel/paved plaza surrounding building + Twin Green Courtyards (北苑/南苑)
    add_box(bm, -85.0, 105.0, -95.0, 95.0, -0.40, 0.0, MAT_PLAZA)
    # North & South inner courtyard lawn gardens
    add_box(bm, -18.5, 17.5, 14.5, 43.5, 0.0, 0.08, MAT_LAWN)
    add_box(bm, -18.5, 17.5, -43.5, -14.5, 0.0, 0.08, MAT_LAWN)
    # Neat low 1940 front lawn beds left & right of main entrance drive (NO tall palms blocking facade!)
    add_box(bm, 43.5, 58.0, 14.5, 62.0, 0.0, 0.10, MAT_LAWN)
    add_box(bm, 43.5, 58.0, -62.0, -14.5, 0.0, 0.10, MAT_LAWN)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("Ground_Context_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Ground_Context", mesh)
    for m in mats:
        obj.data.materials.append(m)
    bpy.context.collection.objects.link(obj)
    return obj


# =====================================================================
# Scene, Nishita Sun Sky & Multi-Angle 1080p Cameras
# =====================================================================

def setup_scene_and_cameras():
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 32
    sc.cycles.use_denoising = True
    sc.render.resolution_x = 1920
    sc.render.resolution_y = 1080
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = 'AgX'
    try:
        sc.view_settings.look = 'AgX - Punchy'
    except Exception:
        sc.view_settings.look = 'None'
    sc.view_settings.exposure = -0.35

    # Physical Nishita Sky (crisp bright morning ESE sun hitting the East Front Facade +X directly!)
    world = bpy.data.worlds.new("Taihoku_1940_World")
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.72
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = 'NISHITA'
    sky.sun_disc = True
    sky.sun_elevation = math.radians(38.0)
    sky.sun_rotation = math.radians(-62.0)  # Bright morning ESE sunlight illuminating East Front (+X) & South Side (-Y)!
    sky.air_density = 1.15
    sky.dust_density = 0.9
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Camera definitions (matches key real photos 1:1 with full 60m spire headroom!)
    cam_defs = {
        # Straight-on East Front Elevation (matches `01_front_full_elevation.jpg`)
        "Cam_East_Front":  ((176.0,   0.0,  18.0), ( 22.0,  0.0, 26.5), 31.5),
        # SE 3/4 Hero View (matches `02_historic_japanese_era.jpg` & `01_historic_sotokufu.jpg`)
        "Cam_SE_Hero":     ((134.0, -104.0, 18.0), ( 14.0,  2.0, 24.0), 30.0),
        # NE Elevated Birdview (matches `09_south_judicial_view.jpg` & `04_historic_1934_18.jpg`)
        "Cam_NE_Birdview": ((124.0, 118.0,  62.0), (  2.0,  0.0, 18.0), 32.0),
        # Front Center & 60m Tower + 1940 Twin Domes + Baroque Porte-Cochere Closeup (`03_historic_1934_17.jpg`)
        "Cam_Center_Close":((102.0, -26.0,  19.0), ( 32.0,  0.0, 29.0), 35.0),
        # West Rear Facade & Semicircular 4-Column Portico (`07_west_rear_gate.jpg`)
        "Cam_West_Rear":   ((-132.0, -48.0, 22.0), (-26.0,  0.0, 18.0), 34.0),
        # Aerial Top-Down Roof & 日-Shaped Double Courtyard (`00_aerial_z19_centered.jpg`, full 4 corners framed!)
        "Cam_Aerial_Top":  ((  4.0,   0.0, 298.0), (  4.0,  0.0, 12.0), 36.0),
    }
    cams = {}
    for name, (loc, tgt, lens) in cam_defs.items():
        cd = bpy.data.cameras.new(name)
        cd.lens = lens
        cd.clip_start = 0.5
        cd.clip_end = 1500.0
        co = bpy.data.objects.new(name, cd)
        co.location = Vector(loc)
        direction = Vector(tgt) - Vector(loc)
        co.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        bpy.context.collection.objects.link(co)
        cams[name] = co
    sc.camera = cams["Cam_East_Front"]
    return cams


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-blend", required=True)
    parser.add_argument("--cam", default="Cam_East_Front")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])

    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_pbr_materials()

    bm = bmesh.new()

    # 1. East Main Front Arcade Wings: EXACTLY 7 bays South + 7 bays North (verified in 1934 `03` & `05`!)
    build_arcade_wing(bm, '+X', -48.6, -15.2, 39.0, 19.0, num_bays=7, add_lanterns=True)
    build_arcade_wing(bm, '+X',  15.2,  48.6, 39.0, 19.0, num_bays=7, add_lanterns=True)

    # 2. North (寶慶路) & South (貴陽街) Side Arcade Wings: EXACTLY 8 bays each (verified in `04` & `09`!)
    build_arcade_wing(bm, '+Y', -24.6, 24.6, 65.0, 19.0, num_bays=8, add_lanterns=True)
    build_arcade_wing(bm, '-Y', -24.6, 24.6, -65.0, 19.0, num_bays=8, add_lanterns=True)

    # 3. Four Grand Corner Pavilions (NE, SE, NW, SW) with triangular Diocletian pediments & green pyramidal roofs
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            build_corner_pavilion(bm, sx, sy)

    # 4. Central East Front Entrance Complex (Baroque Porte-Cochere + Twin 1940 Domed Turrets + 60m Tower)
    build_central_front_and_tower(bm)

    # 5. West Rear Wing (博愛路) + Semicircular 4-Column Ionic Portico + Central Spine dividing North/South Courtyards
    build_west_wing_and_central_spine(bm)

    # Normals already outward from create_cube/create_cone and per-shell recalc on custom roofs/panels!
    mesh = bpy.data.meshes.new("Taihoku_Governor_General_1940_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Taihoku_Governor_General_1940", mesh)
    for m in mats:
        obj.data.materials.append(m)
    bpy.context.collection.objects.link(obj)

    # Separate Ground Context object (stripped automatically during GLB export)
    build_ground_context(mats)

    cams = setup_scene_and_cameras()
    if args.cam in cams:
        bpy.context.scene.camera = cams[args.cam]

    # Pack all 2K PBR textures so RTX 2060 OptiX worker renders with 100% fidelity
    bpy.ops.file.pack_all()

    out_dir = os.path.dirname(os.path.abspath(args.out_blend))
    os.makedirs(out_dir, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=args.out_blend)

    v_cnt = len(mesh.vertices)
    f_cnt = len(mesh.polygons)
    print(f"BUILT #11 Governor-General (1940): {v_cnt} verts, {f_cnt} polys in {time.time()-t0:.2f}s -> {args.out_blend}")


if __name__ == "__main__":
    main()
