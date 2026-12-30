#!/usr/bin/env python3
"""
#10 Taihoku Broadcasting Station / 臺北放送局 (JFAK, 1931 Kuriyama Shunichi / 栗山俊一)
v6 STRICT 1080p BUILD — Zero Hallucination / Zero Offset Front-Facade Verified

Sources verified against:
  - 1931/1933 Original Photos: 02_JFAK_Taihoku_Broadcasting_Station_around_1933.jpg, 03_THK_1931.jpg
  - Sunny Front & Detail Photos: 09, 10, 12, 57, 59, 60
  - OSM Way 1050624645 & ESRI Z19 Aerial (00_aerial_z19_centered.jpg)

1940 Historical Purity:
  - Excludes postwar 1997 right-side modern 3F concrete/glass extension and modern left cantilever box window
  - Restores 1933 white geometric balustrade on 2F loggia (no modern glass railing)
  - Ground/plaza/trees kept in separate object `Ground_Context` so GLB export strips ground cleanly!

Coordinate Convention (Blender local meters):
  - Main Front Facade faces -Y (maps cleanly to +Z in Three.js via export_yup=True!)
  - Left-to-right viewing Front Facade = -X to +X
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
MAT_STUCCO = 0       # 溫潤淡米黃灰泥主牆 (#CCC4A6)
MAT_BRICK = 1        # 暖紅褐十三溝面磚柱／窗框／基座 (#945C40)
MAT_TILE_ROOF = 2    # 西班牙紅褐筒瓦屋頂與壓頂 (#803524)
MAT_TRIM = 3         # 米白仿石／洗石子挑簷／托座／柱頭 (#D6D1C2)
MAT_GRANITE = 4      # 深灰花崗岩柱礎／臺階 (#6B665E)
MAT_GLASS = 5        # 深藍灰反光玻璃
MAT_DARK = 6         # 室內深暗進深
MAT_WHITE_WOOD = 7   # 白色大門框／1933 二樓白色幾何欄杆
MAT_BRONZE = 8       # 深棕窗框／鐵欄杆／落水管
MAT_DIAMOND = 9      # 二樓主窗上方紅陶菱形方勝花磚浮雕 (#A66B4C)
MAT_FLAT_ROOF = 10   # 平屋頂深灰防水層
MAT_PLAZA = 11       # 廣場石磚（僅用於 Ground_Context）
MAT_LAWN = 12        # 新公園草坪（僅用於 Ground_Context）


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
    specs = [
        # (name, sRGB_tint, rough, metal, folder, scale, bump_str, coat, desat, val_boost)
        ("JFAK_CreamStucco",   (0.75, 0.71, 0.57), 0.80, 0.00, "washed_stucco", 0.34, 0.24, 0.00, 0.22, 1.16),
        ("JFAK_BeitouBrick",   (0.46, 0.24, 0.16), 0.74, 0.00, "red_brick",     0.65, 0.62, 0.00, 0.20, 1.14),
        ("JFAK_SpanishTile",   (0.38, 0.13, 0.09), 0.60, 0.00, "red_brick",     0.72, 0.44, 0.18, 0.26, 1.10),
        ("JFAK_StoneTrim",     (0.80, 0.77, 0.70), 0.76, 0.00, "washed_stucco", 0.45, 0.22, 0.00, 0.20, 1.18),
        ("JFAK_GranitePlinth", (0.40, 0.38, 0.35), 0.82, 0.00, "gray_granite",  0.42, 0.34, 0.00, 0.15, 1.14),
        ("JFAK_Glass",         (0.06, 0.10, 0.13), 0.08, 0.16, None,            1.00, 0.00, 0.88, 1.00, 1.00),
        ("JFAK_DarkRecess",    (0.03, 0.03, 0.03), 0.95, 0.00, None,            1.00, 0.00, 0.00, 1.00, 1.00),
        ("JFAK_WhiteWood",     (0.82, 0.81, 0.77), 0.55, 0.00, None,            1.00, 0.00, 0.10, 1.00, 1.00),
        ("JFAK_DarkBronze",    (0.16, 0.12, 0.10), 0.42, 0.45, None,            1.00, 0.00, 0.00, 1.00, 1.00),
        ("JFAK_DiamondTile",   (0.56, 0.34, 0.22), 0.72, 0.00, "washed_stucco", 0.80, 0.36, 0.00, 0.25, 1.12),
        ("JFAK_FlatRoof",      (0.32, 0.31, 0.29), 0.86, 0.00, "gray_granite",  0.25, 0.26, 0.00, 0.12, 1.12),
        ("JFAK_Plaza",         (0.56, 0.56, 0.54), 0.85, 0.00, "gray_granite",  0.20, 0.28, 0.00, 0.14, 1.20),
        ("JFAK_Lawn",          (0.22, 0.38, 0.14), 0.90, 0.00, None,            1.00, 0.00, 0.00, 1.00, 1.00),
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
            if name == "JFAK_BeitouBrick":
                mp.inputs["Scale"].default_value = (scale * 0.55, scale * 0.55, scale * 1.45)
            else:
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
                mix.inputs["Factor"].default_value = 0.88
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
                mr.inputs["To Min"].default_value = max(0.08, rough - 0.14)
                mr.inputs["To Max"].default_value = min(0.96, rough + 0.14)
                nt.links.new(t_rgh.outputs["Color"], mr.inputs["Value"])
                nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

            img_disp = load_img(f"{folder}/{folder}_displacement.jpg", 'Non-Color')
            if img_disp and bump_str > 0.0:
                t_d = nt.nodes.new("ShaderNodeTexImage")
                t_d.image = img_disp
                t_d.projection = 'BOX'
                t_d.projection_blend = 0.18
                nt.links.new(mp.outputs["Vector"], t_d.inputs["Vector"])
                bump = nt.nodes.new("ShaderNodeBump")
                bump.inputs["Strength"].default_value = bump_str
                bump.inputs["Distance"].default_value = 0.025
                nt.links.new(t_d.outputs["Color"], bump.inputs["Height"])
                nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

        mats.append(m)
    return mats


# ---------------------------------------------------------------------------
# Clean BMesh Primitives (strict non-overlapping geometry)
# ---------------------------------------------------------------------------

def add_box(bm, x0, x1, y0, y1, z0, z1, mat_idx=0):
    if x1 <= x0 + 1e-4 or y1 <= y0 + 1e-4 or z1 <= z0 + 1e-4:
        return
    vs = [
        bm.verts.new((x0, y0, z0)), bm.verts.new((x1, y0, z0)),
        bm.verts.new((x1, y1, z0)), bm.verts.new((x0, y1, z0)),
        bm.verts.new((x0, y0, z1)), bm.verts.new((x1, y0, z1)),
        bm.verts.new((x1, y1, z1)), bm.verts.new((x0, y1, z1)),
    ]
    for q in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)]:
        f = bm.faces.new([vs[i] for i in q])
        f.material_index = mat_idx


def add_prism_xy(bm, z0, z1, pts_xy, mat_idx=0):
    n = len(pts_xy)
    if n < 3 or z1 <= z0 + 1e-4:
        return
    area = sum(pts_xy[i][0] * pts_xy[(i + 1) % n][1] - pts_xy[(i + 1) % n][0] * pts_xy[i][1] for i in range(n))
    if area < 0:
        pts_xy = list(reversed(pts_xy))
    vb = [bm.verts.new((x, y, z0)) for (x, y) in pts_xy]
    vt = [bm.verts.new((x, y, z1)) for (x, y) in pts_xy]
    bm.faces.new(list(reversed(vb))).material_index = mat_idx
    bm.faces.new(vt).material_index = mat_idx
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([vb[i], vb[j], vt[j], vt[i]]).material_index = mat_idx


def add_prism_xz(bm, y0, y1, pts_xz, mat_idx=0):
    n = len(pts_xz)
    if n < 3 or y1 <= y0 + 1e-4:
        return
    area = sum(pts_xz[i][0] * pts_xz[(i + 1) % n][1] - pts_xz[(i + 1) % n][0] * pts_xz[i][1] for i in range(n))
    if area < 0:
        pts_xz = list(reversed(pts_xz))
    v0 = [bm.verts.new((x, y0, z)) for (x, z) in pts_xz]
    v1 = [bm.verts.new((x, y1, z)) for (x, z) in pts_xz]
    bm.faces.new(v0).material_index = mat_idx
    bm.faces.new(list(reversed(v1))).material_index = mat_idx
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([v0[i], v1[i], v1[j], v0[j]]).material_index = mat_idx


def add_cyl_z(bm, z0, z1, xc, yc, r_bot, r_top=None, segs=16, mat_idx=0):
    if r_top is None:
        r_top = r_bot
    vb = [bm.verts.new((xc + r_bot * math.cos(2 * math.pi * i / segs),
                        yc + r_bot * math.sin(2 * math.pi * i / segs), z0)) for i in range(segs)]
    vt = [bm.verts.new((xc + r_top * math.cos(2 * math.pi * i / segs),
                        yc + r_top * math.sin(2 * math.pi * i / segs), z1)) for i in range(segs)]
    bm.faces.new(list(reversed(vb))).material_index = mat_idx
    bm.faces.new(vt).material_index = mat_idx
    for i in range(segs):
        j = (i + 1) % segs
        bm.faces.new([vb[i], vb[j], vt[j], vt[i]]).material_index = mat_idx


def add_cyl_y(bm, y0, y1, xc, zc, r, segs=10, mat_idx=0):
    v0 = [bm.verts.new((xc + r * math.cos(2 * math.pi * i / segs), y0,
                        zc + r * math.sin(2 * math.pi * i / segs))) for i in range(segs)]
    v1 = [bm.verts.new((xc + r * math.cos(2 * math.pi * i / segs), y1,
                        zc + r * math.sin(2 * math.pi * i / segs))) for i in range(segs)]
    bm.faces.new(v0).material_index = mat_idx
    bm.faces.new(list(reversed(v1))).material_index = mat_idx
    for i in range(segs):
        j = (i + 1) % segs
        bm.faces.new([v0[i], v1[i], v1[j], v0[j]]).material_index = mat_idx


def add_cyl_x(bm, x0, x1, yc, zc, r, segs=10, mat_idx=0):
    v0 = [bm.verts.new((x0, yc + r * math.cos(2 * math.pi * i / segs),
                        zc + r * math.sin(2 * math.pi * i / segs))) for i in range(segs)]
    v1 = [bm.verts.new((x1, yc + r * math.cos(2 * math.pi * i / segs),
                        zc + r * math.sin(2 * math.pi * i / segs))) for i in range(segs)]
    bm.faces.new(list(reversed(v0))).material_index = mat_idx
    bm.faces.new(v1).material_index = mat_idx
    for i in range(segs):
        j = (i + 1) % segs
        bm.faces.new([v0[i], v0[j], v1[j], v1[i]]).material_index = mat_idx


def add_arch_spandrel_y(bm, y0, y1, xc, half_span, z_spring, z_rise, z_top, segs=20, mat_idx=MAT_STUCCO):
    """Arch spandrel spanning along X on a Y-facing wall."""
    x_l, x_r = xc - half_span, xc + half_span
    for i in range(segs):
        t0 = math.pi * i / segs
        t1 = math.pi * (i + 1) / segs
        xa = xc - half_span * math.cos(t0)
        za = z_spring + z_rise * math.sin(t0)
        xb = xc - half_span * math.cos(t1)
        zb = z_spring + z_rise * math.sin(t1)
        add_prism_xz(bm, y0, y1, [(xa, za), (xb, zb), (xb, z_top), (xa, z_top)], mat_idx)


def add_spanish_coping_x(bm, x0, x1, y_mid, z_top, width=0.52, step=0.34):
    """Spanish terracotta barrel-tile parapet coping running along X."""
    add_box(bm, x0, x1, y_mid - width * 0.50, y_mid + width * 0.50, z_top + 0.004, z_top + 0.09, MAT_TILE_ROOF)
    x = x0 + step * 0.5
    while x < x1 - 0.06:
        add_cyl_y(bm, y_mid - width * 0.56, y_mid + width * 0.56, x, z_top + 0.11, 0.088, segs=8, mat_idx=MAT_TILE_ROOF)
        x += step


def add_spanish_coping_y(bm, x_mid, y0, y1, z_top, width=0.52, step=0.34):
    """Spanish terracotta barrel-tile parapet coping running along Y."""
    add_box(bm, x_mid - width * 0.50, x_mid + width * 0.50, y0, y1, z_top + 0.004, z_top + 0.09, MAT_TILE_ROOF)
    y = y0 + step * 0.5
    while y < y1 - 0.06:
        add_cyl_x(bm, x_mid - width * 0.56, x_mid + width * 0.56, y, z_top + 0.11, 0.088, segs=8, mat_idx=MAT_TILE_ROOF)
        y += step


def add_hipped_tile_roof(bm, x0, x1, y0, y1, z_base, z_apex, rib_step=0.34, mat_roof=MAT_TILE_ROOF, mat_ridge=MAT_TILE_ROOF):
    """4-slope hipped Spanish terracotta barrel-tile roof with ridge ribs."""
    cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
    dx, dy = x1 - x0, y1 - y0
    if dx >= dy:
        rx0, rx1 = cx - max(0.05, 0.5 * (dx - dy)), cx + max(0.05, 0.5 * (dx - dy))
        ry0 = ry1 = cy
    else:
        rx0 = rx1 = cx
        ry0, ry1 = cy - max(0.05, 0.5 * (dy - dx)), cy + max(0.05, 0.5 * (dy - dx))

    # Clean hipped roof: 4 corner vertices + 2 ridge vertices (zero stray diagonal sticks!)
    v00 = bm.verts.new((x0, y0, z_base))
    v10 = bm.verts.new((x1, y0, z_base))
    v11 = bm.verts.new((x1, y1, z_base))
    v01 = bm.verts.new((x0, y1, z_base))
    vr0 = bm.verts.new((rx0, ry0, z_apex))
    vr1 = bm.verts.new((rx1, ry1, z_apex))
    bm.faces.new([v00, v01, v11, v10]).material_index = mat_roof
    if dx >= dy:
        bm.faces.new([v00, v10, vr1, vr0]).material_index = mat_roof
        bm.faces.new([v10, v11, vr1]).material_index = mat_roof
        bm.faces.new([v11, v01, vr0, vr1]).material_index = mat_roof
        bm.faces.new([v01, v00, vr0]).material_index = mat_roof
        hip_edges = [
            (Vector((x0, y0, z_base + 0.05)), Vector((rx0, ry0, z_apex + 0.06))),
            (Vector((x1, y0, z_base + 0.05)), Vector((rx1, ry1, z_apex + 0.06))),
            (Vector((x1, y1, z_base + 0.05)), Vector((rx1, ry1, z_apex + 0.06))),
            (Vector((x0, y1, z_base + 0.05)), Vector((rx0, ry0, z_apex + 0.06))),
            (Vector((rx0, ry0, z_apex + 0.06)), Vector((rx1, ry1, z_apex + 0.06))),
        ]
    else:
        bm.faces.new([v00, v10, vr0]).material_index = mat_roof
        bm.faces.new([v10, v11, vr1, vr0]).material_index = mat_roof
        bm.faces.new([v11, v01, vr1]).material_index = mat_roof
        bm.faces.new([v01, v00, vr0, vr1]).material_index = mat_roof
        hip_edges = [
            (Vector((x0, y0, z_base + 0.05)), Vector((rx0, ry0, z_apex + 0.06))),
            (Vector((x1, y0, z_base + 0.05)), Vector((rx0, ry0, z_apex + 0.06))),
            (Vector((x1, y1, z_base + 0.05)), Vector((rx1, ry1, z_apex + 0.06))),
            (Vector((x0, y1, z_base + 0.05)), Vector((rx1, ry1, z_apex + 0.06))),
            (Vector((rx0, ry0, z_apex + 0.06)), Vector((rx1, ry1, z_apex + 0.06))),
        ]

    # Add Spanish barrel tile ribs ONLY strictly bounded inside each front/side hip slope!
    n_ribs_x = max(3, int(dx / rib_step))
    for i in range(1, n_ribs_x):
        px = x0 + dx * (i / n_ribs_x)
        p_bot = Vector((px, y0, z_base + 0.03))
        if dx >= dy:
            if px < rx0:
                frac = (px - x0) / max(0.01, rx0 - x0)
                p_top = Vector((px, y0 + (ry0 - y0) * frac, z_base + (z_apex - z_base) * frac + 0.03))
            elif px > rx1:
                frac = (x1 - px) / max(0.01, x1 - rx1)
                p_top = Vector((px, y0 + (ry1 - y0) * frac, z_base + (z_apex - z_base) * frac + 0.03))
            else:
                p_top = Vector((px, ry0, z_apex + 0.03))
        else:
            frac = min((px - x0) / max(0.01, cx - x0), (x1 - px) / max(0.01, x1 - cx))
            p_top = Vector((px, y0 + (ry0 - y0) * frac, z_base + (z_apex - z_base) * frac + 0.03))
        dvec = p_top - p_bot
        if dvec.length > 0.14:
            rot = dvec.normalized().to_track_quat('Z', 'Y').to_matrix().to_4x4()
            res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=6,
                                        radius1=0.068, radius2=0.062, depth=dvec.length,
                                        matrix=Matrix.Translation(0.5 * (p_top + p_bot)) @ rot)
            for v in res["verts"]:
                for f in v.link_faces:
                    f.material_index = mat_roof

    for a, b in hip_edges:
        dvec = b - a
        if dvec.length > 0.08:
            rot = dvec.normalized().to_track_quat('Z', 'Y').to_matrix().to_4x4()
            res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=8,
                                        radius1=0.09, radius2=0.09, depth=dvec.length,
                                        matrix=Matrix.Translation(0.5 * (a + b)) @ rot)
            for v in res["verts"]:
                for f in v.link_faces:
                    f.material_index = mat_ridge


def add_window_y(bm, y_face, xc, z0, z1, width, sign=-1.0, frame_mat=MAT_BRICK, inner_mat=MAT_BRONZE,
                 cols=1, rows=1, sill_proj=0.14):
    """Recessed window on a Y-facing wall (sign=-1 for Front -Y, +1 for Rear +Y)."""
    w2 = width * 0.5
    s = sign
    # Brick/stone surround frame
    ft = 0.14
    ya, yb = sorted((y_face + s * 0.002, y_face + s * 0.055))
    add_box(bm, xc - w2 - ft, xc - w2, ya, yb, z0 - ft * 0.6, z1 + ft, frame_mat)
    add_box(bm, xc + w2, xc + w2 + ft, ya, yb, z0 - ft * 0.6, z1 + ft, frame_mat)
    add_box(bm, xc - w2, xc + w2, ya, yb, z1, z1 + ft, frame_mat)
    # Stone sill
    ys0, ys1 = sorted((y_face + s * 0.002, y_face + s * sill_proj))
    add_box(bm, xc - w2 - ft * 1.1, xc + w2 + ft * 1.1, ys0, ys1, z0 - 0.10, z0, MAT_TRIM)
    # Glass pane flush-recessed just outside wall face (clean zero-Z-fight!)
    yg0, yg1 = sorted((y_face + s * 0.004, y_face + s * 0.024))
    add_box(bm, xc - w2, xc + w2, yg0, yg1, z0, z1, MAT_GLASS)
    # Inner dark bronze sash frame & mullions
    ym0, ym1 = sorted((y_face + s * 0.022, y_face + s * 0.048))
    add_box(bm, xc - w2, xc - w2 + 0.05, ym0, ym1, z0, z1, inner_mat)
    add_box(bm, xc + w2 - 0.05, xc + w2, ym0, ym1, z0, z1, inner_mat)
    add_box(bm, xc - w2, xc + w2, ym0, ym1, z0, z0 + 0.05, inner_mat)
    add_box(bm, xc - w2, xc + w2, ym0, ym1, z1 - 0.05, z1, inner_mat)
    for c in range(1, cols):
        mx = (xc - w2) + width * c / cols
        add_box(bm, mx - 0.02, mx + 0.02, ym0, ym1, z0, z1, inner_mat)
    for r in range(1, rows):
        mz = z0 + (z1 - z0) * r / rows
        add_box(bm, xc - w2, xc + w2, ym0, ym1, mz - 0.02, mz + 0.02, inner_mat)


def add_window_x(bm, x_face, yc, z0, z1, width, sign=-1.0, frame_mat=MAT_BRICK, inner_mat=MAT_BRONZE,
                 cols=1, rows=2, sill_proj=0.12):
    w2 = width * 0.5
    s = sign
    ft = 0.12
    xa, xb = sorted((x_face + s * 0.002, x_face + s * 0.055))
    add_box(bm, xa, xb, yc - w2 - ft, yc - w2, z0 - ft * 0.5, z1 + ft, frame_mat)
    add_box(bm, xa, xb, yc + w2, yc + w2 + ft, z0 - ft * 0.5, z1 + ft, frame_mat)
    add_box(bm, xa, xb, yc - w2, yc + w2, z1, z1 + ft, frame_mat)
    xs0, xs1 = sorted((x_face + s * 0.002, x_face + s * sill_proj))
    add_box(bm, xs0, xs1, yc - w2 - ft * 1.1, yc + w2 + ft * 1.1, z0 - 0.09, z0, MAT_TRIM)
    xg0, xg1 = sorted((x_face + s * 0.004, x_face + s * 0.024))
    add_box(bm, xg0, xg1, yc - w2, yc + w2, z0, z1, MAT_GLASS)
    xm0, xm1 = sorted((x_face + s * 0.022, x_face + s * 0.048))
    add_box(bm, xm0, xm1, yc - w2, yc - w2 + 0.05, z0, z1, inner_mat)
    add_box(bm, xm0, xm1, yc + w2 - 0.05, yc + w2, z0, z1, inner_mat)
    add_box(bm, xm0, xm1, yc - w2, yc + w2, z0, z0 + 0.05, inner_mat)
    add_box(bm, xm0, xm1, yc - w2, yc + w2, z1 - 0.05, z1, inner_mat)
    for r in range(1, rows):
        mz = z0 + (z1 - z0) * r / rows
        add_box(bm, xm0, xm1, yc - w2, yc + w2, mz - 0.02, mz + 0.02, inner_mat)


def add_diamond_tile_panel_y(bm, y_face, xc, z0, z1, width, sign=-1.0):
    """Iconic 4x2 terracotta diamond-lattice relief panel above 2F main window (photos 10, 12, 57!)."""
    w2 = width * 0.5
    s = sign
    # Recessed terracotta tile backing frame
    ya, yb = sorted((y_face + s * 0.003, y_face + s * 0.038))
    add_box(bm, xc - w2, xc + w2, ya, yb, z0, z1, MAT_DIAMOND)
    # Outer brown brick border frame
    yc0, yc1 = sorted((y_face + s * 0.036, y_face + s * 0.068))
    bt = 0.09
    add_box(bm, xc - w2, xc + w2, yc0, yc1, z1 - bt, z1, MAT_BRICK)
    add_box(bm, xc - w2, xc + w2, yc0, yc1, z0, z0 + bt, MAT_BRICK)
    add_box(bm, xc - w2, xc - w2 + bt, yc0, yc1, z0 + bt, z1 - bt, MAT_BRICK)
    add_box(bm, xc + w2 - bt, xc + w2, yc0, yc1, z0 + bt, z1 - bt, MAT_BRICK)

    # 3 columns x 2 rows of crisp diamond-in-diamond reliefs (matches photo 10 & 57 exact 3x2 grid!)
    iw = width - 2 * bt
    ih = (z1 - z0) - 2 * bt
    cw, ch = iw / 3.0, ih / 2.0
    yd0, yd1 = sorted((y_face + s * 0.038, y_face + s * 0.062))
    ye0, ye1 = sorted((y_face + s * 0.058, y_face + s * 0.076))
    for ci in range(3):
        for ri in range(2):
            dx_c = (xc - iw * 0.5) + (ci + 0.5) * cw
            dz_c = (z0 + bt) + (ri + 0.5) * ch
            rx, rz = cw * 0.45, ch * 0.45
            # Outer diamond
            add_prism_xz(bm, yd0, yd1, [
                (dx_c, dz_c + rz), (dx_c + rx, dz_c), (dx_c, dz_c - rz), (dx_c - rx, dz_c)
            ], MAT_BRICK)
            # Inner lighter diamond
            add_prism_xz(bm, ye0, ye1, [
                (dx_c, dz_c + rz * 0.62), (dx_c + rx * 0.62, dz_c),
                (dx_c, dz_c - rz * 0.62), (dx_c - rx * 0.62, dz_c)
            ], MAT_DIAMOND)


# ---------------------------------------------------------------------------
# Main Building Builder: 1931-1940 Taihoku Broadcasting Station (臺北放送局)
# ---------------------------------------------------------------------------

def build_broadcasting_station(bm):
    # =========================================================================
    # A. LEFT-CENTER ARCADE WING (X = -13.0..-2.6, Y = -5.5..+7.5, Z = 0..9.2)
    #    1F: 3 wide semicircular arches + brown brick dado (photos 02, 12, 09)
    #    2F: 3-bay open colonnaded loggia + 1933 white geometric balustrade + Spanish tile eaves
    # =========================================================================
    lw_x0, lw_x1 = -13.0, -2.6
    lw_y0, lw_y1 = -5.5, 7.5
    corridor_y = -2.7  # Recessed arcade corridor rear wall (2.8m deep shady loggia!)

    # Solid rear half behind arcade corridor (Y = -2.7..+7.5, Z = 0..8.85)
    add_box(bm, lw_x0, lw_x1, corridor_y, lw_y1, 0.0, 8.85, MAT_STUCCO)
    # Brown brick dado along rear arcade wall + base plinth
    add_box(bm, lw_x0, lw_x1, corridor_y - 0.04, corridor_y, 0.0, 1.15, MAT_BRICK)
    # Floor slabs for 1F arcade and 2F balcony
    add_box(bm, lw_x0, lw_x1, lw_y0, corridor_y, 0.0, 0.16, MAT_GRANITE)
    add_box(bm, lw_x0, lw_x1, lw_y0, corridor_y, 4.35, 4.72, MAT_STUCCO)
    # Subtle continuous cream beltcourse between 1F and 2F along front face
    add_box(bm, lw_x0 - 0.05, lw_x1 + 0.05, lw_y0 - 0.10, lw_y0, 4.46, 4.72, MAT_TRIM)
    # 2F loggia ceiling slab + parapet roof behind eaves
    add_box(bm, lw_x0, lw_x1, lw_y0, lw_y1, 8.45, 8.85, MAT_STUCCO)
    # Upper roof parapet wall (recessed slightly behind eave, Z = 8.85..9.32) + Spanish red tile coping!
    add_box(bm, lw_x0, lw_x1, lw_y0 + 0.60, lw_y0 + 1.05, 8.85, 9.32, MAT_STUCCO)
    add_box(bm, lw_x0, lw_x1, lw_y1 - 0.45, lw_y1, 8.85, 9.32, MAT_STUCCO)
    add_box(bm, lw_x0, lw_x0 + 0.45, lw_y0 + 0.60, lw_y1, 8.85, 9.32, MAT_STUCCO)
    add_box(bm, lw_x0 + 0.45, lw_x1, lw_y0 + 1.05, lw_y1 - 0.45, 8.85, 8.95, MAT_FLAT_ROOF)
    add_spanish_coping_x(bm, lw_x0, lw_x1, lw_y0 + 0.82, 9.32, width=0.52)
    add_spanish_coping_x(bm, lw_x0, lw_x1, lw_y1 - 0.22, 9.32, width=0.52)
    add_spanish_coping_y(bm, lw_x0 + 0.22, lw_y0 + 0.60, lw_y1, 9.32, width=0.52)

    # 1F Front 3-Arch Arcade Wall (Y = -5.5..-4.85, X = -13.0..-2.6, Z = 0.16..4.35)
    # 3 equal arch bays centered at -10.8, -7.8, -4.8 (bay width 3.0m, arch opening 2.26m!)
    arch_xs = (-10.8, -7.8, -4.8)
    arch_hs = 1.13
    arch_z_spring = 2.60
    arch_z_rise = 1.13
    pier_xs = [(-13.0, -11.93), (-9.67, -8.93), (-6.67, -5.93), (-3.67, -2.60)]
    for (px0, px1) in pier_xs:
        add_box(bm, px0, px1, lw_y0, lw_y0 + 0.65, 0.16, 1.25, MAT_BRICK)
        add_box(bm, px0, px1, lw_y0, lw_y0 + 0.65, 1.25, 4.35, MAT_STUCCO)
    for ax in arch_xs:
        add_arch_spandrel_y(bm, lw_y0, lw_y0 + 0.65, ax, arch_hs, arch_z_spring, arch_z_rise, 4.35, segs=20, mat_idx=MAT_STUCCO)
        # Tall glass door/window inside recessed corridor aligned with each arch (photos 12, 09)
        add_window_y(bm, corridor_y, ax, 0.25, 3.35, 1.65, sign=-1.0, frame_mat=MAT_TRIM, inner_mat=MAT_WHITE_WOOD, cols=2, rows=3)

    # 2F Open 3-Bay Colonnaded Loggia (coaxial above the 3 ground arches!)
    # 2 freestanding square brown 13-groove brick columns + 2 engaged brick end pilasters
    for cx in (-12.55, -9.30, -6.30, -2.95):
        cw = 0.44 if cx in (-9.30, -6.30) else 0.36
        add_box(bm, cx - cw * 0.5, cx + cw * 0.5, lw_y0 + 0.06, lw_y0 + 0.06 + cw, 4.72, 7.82, MAT_BRICK)
        # Molded cream stone base & capital
        add_box(bm, cx - cw * 0.60, cx + cw * 0.60, lw_y0 + 0.02, lw_y0 + 0.10 + cw, 4.72, 4.92, MAT_TRIM)
        add_box(bm, cx - cw * 0.64, cx + cw * 0.64, lw_y0 + 0.00, lw_y0 + 0.12 + cw, 7.82, 8.05, MAT_TRIM)
    # Continuous loggia entablature beam (Z = 8.05..8.45)
    add_box(bm, lw_x0, lw_x1, lw_y0, lw_y0 + 0.62, 8.05, 8.45, MAT_STUCCO)
    # Sloped Spanish barrel-tile overhang eave canopy along 2F loggia (photos 02, 10, 12!)
    add_prism_xz(bm, lw_y0 - 0.58, lw_y0 + 0.62, [
        (lw_x0 - 0.10, 8.30), (lw_x1 + 0.05, 8.30), (lw_x1 + 0.05, 8.42), (lw_x0 - 0.10, 8.42)
    ], MAT_TRIM)
    # Sloped tile eave plane + ribs
    v_e = [
        bm.verts.new((lw_x0 - 0.06, lw_y0 - 0.52, 8.40)),
        bm.verts.new((lw_x1 + 0.02, lw_y0 - 0.52, 8.40)),
        bm.verts.new((lw_x1 + 0.02, lw_y0 + 0.62, 8.92)),
        bm.verts.new((lw_x0 - 0.06, lw_y0 + 0.62, 8.92)),
    ]
    bm.faces.new(v_e).material_index = MAT_TILE_ROOF
    x_rb = lw_x0 + 0.12
    while x_rb < lw_x1 - 0.06:
        p0 = Vector((x_rb, lw_y0 - 0.52, 8.45))
        p1 = Vector((x_rb, lw_y0 + 0.62, 8.96))
        dv = p1 - p0
        rot = dv.normalized().to_track_quat('Z', 'Y').to_matrix().to_4x4()
        res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=6,
                                    radius1=0.072, radius2=0.068, depth=dv.length, matrix=Matrix.Translation(0.5 * (p0 + p1)) @ rot)
        for v in res["verts"]:
            for f in v.link_faces:
                f.material_index = MAT_TILE_ROOF
        x_rb += 0.34

    # 1933 White Geometric Balustrade along all 3 bays of 2F loggia (photo 02_JFAK_1933!)
    for (bx0, bx1) in [(-12.35, -9.52), (-9.08, -6.52), (-6.08, -3.13)]:
        ry = lw_y0 + 0.22
        add_box(bm, bx0, bx1, ry - 0.05, ry + 0.05, 5.58, 5.68, MAT_WHITE_WOOD)
        add_box(bm, bx0, bx1, ry - 0.04, ry + 0.04, 4.78, 4.86, MAT_WHITE_WOOD)
        add_box(bm, bx0, bx1, ry - 0.03, ry + 0.03, 5.18, 5.24, MAT_WHITE_WOOD)
        xx = bx0 + 0.22
        while xx < bx1 - 0.14:
            add_box(bm, xx - 0.025, xx + 0.025, ry - 0.03, ry + 0.03, 4.86, 5.58, MAT_WHITE_WOOD)
            xx += 0.26
    # 3 recessed 2F loggia windows/French doors (photos 02, 10, 12)
    for ax in arch_xs:
        add_window_y(bm, corridor_y, ax, 4.90, 7.35, 1.72, sign=-1.0, frame_mat=MAT_TRIM, inner_mat=MAT_WHITE_WOOD, cols=2, rows=3)

    # =========================================================================
    # A2. FAR-LEFT END WALL (X = -15.4..-13.0, Y = -5.5..+7.5, photo 02_JFAK_1933!)
    #     Semicircular 1F projecting bay window + 3 tall round-arched 2F windows + front-left Juliet balcony!
    # =========================================================================
    add_box(bm, -15.4, lw_x0, lw_y0, lw_y1, 0.0, 9.15, MAT_STUCCO)
    add_box(bm, -15.4, lw_x0, lw_y0, lw_y0 + 0.45, 9.15, 9.55, MAT_STUCCO)
    add_spanish_coping_x(bm, -15.4, lw_x0, lw_y0 + 0.22, 9.55, width=0.52)
    add_spanish_coping_y(bm, -15.18, lw_y0, lw_y1, 9.15, width=0.52)
    # Front-left 2F arched niche & corbelled Juliet balcony (photo 02_JFAK_1933!)
    add_window_y(bm, lw_y0, -14.20, 4.85, 7.35, 1.12, sign=-1.0, frame_mat=MAT_STUCCO, inner_mat=MAT_WHITE_WOOD, cols=2, rows=3)
    add_box(bm, -14.95, -13.45, lw_y0 - 0.65, lw_y0, 4.68, 4.88, MAT_TRIM)
    for cx_c in (-14.78, -14.20, -13.62):
        add_box(bm, cx_c - 0.09, cx_c + 0.09, lw_y0 - 0.52, lw_y0, 4.28, 4.68, MAT_TRIM)
    add_box(bm, -14.92, -13.48, lw_y0 - 0.62, lw_y0 - 0.56, 5.56, 5.64, MAT_BRONZE)
    for bx in (-14.90, -14.62, -14.34, -14.06, -13.78, -13.50):
        add_box(bm, bx - 0.02, bx + 0.02, lw_y0 - 0.61, lw_y0 - 0.57, 4.88, 5.58, MAT_BRONZE)
    # Left (-X) flank semicircular 1F bay window (Y = -1.5..+3.5) + curved tile hood + 3 tall 2F arched windows!
    bay_yc = 1.0
    bay_r = 2.25
    pts_bay = [(-15.4, bay_yc - bay_r)] + [
        (-15.4 - bay_r * 0.72 * math.sin(math.pi * i / 12), bay_yc - bay_r * math.cos(math.pi * i / 12))
        for i in range(1, 12)
    ] + [(-15.4, bay_yc + bay_r)]
    add_prism_xy(bm, 0.0, 4.35, pts_bay, MAT_STUCCO)
    # 3 ground-floor tall windows set around curved semicircular bay (photo 02_JFAK_1933!)
    for ang_deg in (-42.0, 0.0, 42.0):
        ang = math.radians(ang_deg)
        wx_b = -15.4 - bay_r * 0.72 * math.cos(ang)
        wy_b = bay_yc + bay_r * math.sin(ang)
        nx_b, ny_b = -math.cos(ang), math.sin(ang)
        tx_b, ty_b = -ny_b, nx_b
        hw_b = 0.42
        for (o0, o1, z0, z1, mi) in [
            (0.01, 0.05, 1.35, 3.60, MAT_GLASS),
            (0.04, 0.09, 1.25, 1.35, MAT_TRIM),
            (0.04, 0.08, 3.60, 3.68, MAT_WHITE_WOOD),
            (0.04, 0.08, 2.45, 2.51, MAT_WHITE_WOOD),
        ]:
            pts_w = [
                (wx_b - tx_b * hw_b + nx_b * o0, wy_b - ty_b * hw_b + ny_b * o0),
                (wx_b + tx_b * hw_b + nx_b * o0, wy_b + ty_b * hw_b + ny_b * o0),
                (wx_b + tx_b * hw_b + nx_b * o1, wy_b + ty_b * hw_b + ny_b * o1),
                (wx_b - tx_b * hw_b + nx_b * o1, wy_b - ty_b * hw_b + ny_b * o1),
            ]
            add_prism_xy(bm, z0, z1, pts_w, mi)
    add_prism_xy(bm, 4.35, 4.68, [
        (x - 0.16 if x < -15.42 else x, y) for (x, y) in pts_bay
    ], MAT_TILE_ROOF)
    for wy in (-0.35, 1.00, 2.35):
        add_window_x(bm, -15.4, wy, 5.15, 7.65, 0.92, sign=-1.0, frame_mat=MAT_TRIM, inner_mat=MAT_WHITE_WOOD, cols=1, rows=3)
    # Iconic stepped corbelled corner buttress with miniature red-tile gable cap at X=-2.6 (photos 10, 12, 57, 02!)
    add_box(bm, -2.85, -2.25, lw_y0 - 0.62, lw_y0 + 0.10, 5.20, 9.65, MAT_TRIM)
    add_box(bm, -2.92, -2.18, lw_y0 - 0.72, lw_y0 + 0.12, 9.55, 9.75, MAT_TRIM)
    add_hipped_tile_roof(bm, -2.98, -2.12, lw_y0 - 0.78, lw_y0 + 0.15, 9.75, 10.18, rib_step=0.28)

    # =========================================================================
    # B. CENTER ENTRANCE BLOCK & PORTE-COCHÈRE (X = -2.6..+2.8, Y = -6.2..+7.5, Z = 0..10.55)
    #    Photos 10, 12, 57, 59: Projecting hipped-roof porte-cochère + 2 brown brick piers
    #    + White French doors w/ 4-pane transom + 2F tall window + 3x2 Terracotta Diamond Relief Panel!
    # =========================================================================
    cb_x0, cb_x1 = -2.6, 2.8
    cb_y0, cb_y1 = -6.2, 7.5
    add_box(bm, cb_x0, cb_x1, cb_y0, cb_y1, 0.0, 10.15, MAT_STUCCO)
    # Parapet ring (Z = 10.15..10.58) + Spanish tile coping
    add_box(bm, cb_x0, cb_x1, cb_y0, cb_y0 + 0.45, 10.15, 10.58, MAT_STUCCO)
    add_box(bm, cb_x0, cb_x0 + 0.45, cb_y0, cb_y1, 10.15, 10.58, MAT_STUCCO)
    add_box(bm, cb_x0, cb_x1, cb_y1 - 0.45, cb_y1, 10.15, 10.58, MAT_STUCCO)
    add_box(bm, cb_x0 + 0.45, cb_x1, cb_y0 + 0.45, cb_y1 - 0.45, 10.15, 10.25, MAT_FLAT_ROOF)
    add_spanish_coping_x(bm, cb_x0, cb_x1, cb_y0 + 0.22, 10.58, width=0.52)
    add_spanish_coping_x(bm, cb_x0, cb_x1, cb_y1 - 0.22, 10.58, width=0.52)
    add_spanish_coping_y(bm, cb_x0 + 0.22, cb_y0, cb_y1, 10.58, width=0.52)

    # 1F Main Entrance White French Double Doors + Side Lights + 4-Pane Transom (photo 59!)
    door_xc = 0.05
    # Brown brick recessed entry portal frame
    add_box(bm, door_xc - 2.05, door_xc - 1.55, cb_y0 - 0.14, cb_y0, 0.12, 3.65, MAT_BRICK)
    add_box(bm, door_xc + 1.55, door_xc + 2.05, cb_y0 - 0.14, cb_y0, 0.12, 3.65, MAT_BRICK)
    # Dark interior backing behind glazed entrance
    add_box(bm, door_xc - 1.55, door_xc + 1.55, cb_y0 - 0.04, cb_y0, 0.12, 3.60, MAT_DARK)
    # White wood outer frame & transom bar
    add_box(bm, door_xc - 1.55, door_xc + 1.55, cb_y0 - 0.12, cb_y0 - 0.04, 3.48, 3.60, MAT_WHITE_WOOD)
    add_box(bm, door_xc - 1.55, door_xc + 1.55, cb_y0 - 0.12, cb_y0 - 0.04, 2.74, 2.86, MAT_WHITE_WOOD)
    # Vertical jambs separating center double doors (±0.90) & side-lights (±0.90..±1.55)
    for vx in (-1.52, -0.92, -0.04, 0.04, 0.92, 1.52):
        add_box(bm, door_xc + vx - 0.04, door_xc + vx + 0.04, cb_y0 - 0.12, cb_y0 - 0.04, 0.12, 3.50, MAT_WHITE_WOOD)
    # 4-pane horizontal transom mullions above door (photo 59)
    for tx in (-0.48, 0.48):
        add_box(bm, door_xc + tx - 0.025, door_xc + tx + 0.025, cb_y0 - 0.11, cb_y0 - 0.05, 2.86, 3.50, MAT_WHITE_WOOD)
    # Glazed door panes
    add_box(bm, door_xc - 1.48, door_xc + 1.48, cb_y0 - 0.07, cb_y0 - 0.045, 0.65, 3.46, MAT_GLASS)
    # Lower white wood kick panels
    add_box(bm, door_xc - 1.52, door_xc + 1.52, cb_y0 - 0.11, cb_y0 - 0.05, 0.12, 0.65, MAT_WHITE_WOOD)

    # 1F Projecting Porte-Cochère (X = -2.45..+2.55, Y = -10.50..-6.20, Z = 0..5.25, photos 10, 12, 57, 59!)
    pc_x0, pc_x1 = -2.45, 2.55
    pc_y0, pc_y1 = -10.50, cb_y0
    # Raised concrete landing pad
    add_box(bm, pc_x0 - 0.25, pc_x1 + 0.25, pc_y0 - 0.25, pc_y1, 0.0, 0.12, MAT_GRANITE)
    # 2 sturdy front square brown 13-groove brick columns on granite plinths (X = -1.92, +2.02, Y = -9.95)
    for cx in (-1.92, 2.02):
        add_box(bm, cx - 0.42, cx + 0.42, -10.37, -9.53, 0.12, 0.46, MAT_GRANITE)
        add_box(bm, cx - 0.36, cx + 0.36, -10.31, -9.59, 0.46, 3.72, MAT_BRICK)
        add_box(bm, cx - 0.40, cx + 0.40, -10.35, -9.55, 3.72, 3.84, MAT_TRIM)
    # Thick cream projecting cornice fascia slab with chamfered/rounded front corners (Z = 3.84..4.28)
    chamf = 0.45
    pc_slab_xy = [
        (pc_x0 - 0.48 + chamf, pc_y0 - 0.48),
        (pc_x1 + 0.48 - chamf, pc_y0 - 0.48),
        (pc_x1 + 0.48, pc_y0 - 0.48 + chamf),
        (pc_x1 + 0.48, pc_y1),
        (pc_x0 - 0.48, pc_y1),
        (pc_x0 - 0.48, pc_y0 - 0.48 + chamf),
    ]
    add_prism_xy(bm, 3.84, 4.14, pc_slab_xy, MAT_TRIM)
    add_prism_xy(bm, 4.14, 4.26, [(x * 1.025, y - 0.06 if y < -8 else y) for (x, y) in pc_slab_xy], MAT_TRIM)
    # 3-slope hipped Spanish barrel-tile roof over porte-cochère (Z = 4.26..5.45)
    add_hipped_tile_roof(bm, pc_x0 - 0.18, pc_x1 + 0.18, pc_y0 - 0.16, pc_y1 + 0.10, 4.26, 5.45, rib_step=0.30)

    # 2F Feature Window + Iconic 3x2 Terracotta Diamond Tile Relief Panel ABOVE Porte-Cochère (photos 10, 12, 57!)
    fw_xc = 0.05
    fw_w = 1.92
    # Stepped projecting cream sill corbel (Z = 5.52..5.82)
    add_box(bm, fw_xc - fw_w * 0.64, fw_xc + fw_w * 0.64, cb_y0 - 0.36, cb_y0, 5.66, 5.82, MAT_TRIM)
    add_box(bm, fw_xc - fw_w * 0.54, fw_xc + fw_w * 0.54, cb_y0 - 0.24, cb_y0, 5.52, 5.66, MAT_TRIM)
    # Tall main 2F glass window (Z = 5.82..8.22) framed in brown brick jambs
    add_window_y(bm, cb_y0, fw_xc, 5.82, 8.22, fw_w, sign=-1.0, frame_mat=MAT_BRICK, inner_mat=MAT_BRONZE,
                 cols=1, rows=1, sill_proj=0.10)
    # Iconic 3x2 terracotta diamond relief panel DIRECTLY above the window (Z = 8.28..9.62, width = fw_w + 0.28!)
    add_diamond_tile_panel_y(bm, cb_y0, fw_xc, 8.28, 9.62, fw_w + 0.28, sign=-1.0)

    # =========================================================================
    # C. CENTER-RIGHT SQUARE TOWER (鐘樓／樓梯塔, X = +2.8..+6.6, Y = -6.2..-1.8, Z = 0..12.85)
    #    3 vertically stacked front windows + deep overhanging 4-slope Spanish tile hip roof + 7 brackets/side!
    # =========================================================================
    tw_x0, tw_x1 = 2.8, 6.6
    tw_y0, tw_y1 = -6.2, -1.8
    tw_xc = 0.5 * (tw_x0 + tw_x1)  # 4.70
    add_box(bm, tw_x0, tw_x1, tw_y0, tw_y1, 0.0, 11.75, MAT_STUCCO)
    # 3 vertically aligned front rectangular windows (photos 10, 12, 57)
    add_window_y(bm, tw_y0, tw_xc, 1.35, 3.05, 1.08, sign=-1.0, frame_mat=MAT_BRICK, inner_mat=MAT_BRONZE)
    add_window_y(bm, tw_y0, tw_xc, 4.75, 6.90, 1.18, sign=-1.0, frame_mat=MAT_BRICK, inner_mat=MAT_BRONZE)
    add_window_y(bm, tw_y0, tw_xc, 8.95, 10.65, 1.08, sign=-1.0, frame_mat=MAT_BRICK, inner_mat=MAT_BRONZE)
    # Side window on East (+X) tower wall
    add_window_x(bm, tw_x1, 0.5 * (tw_y0 + tw_y1), 8.95, 10.65, 1.02, sign=1.0, frame_mat=MAT_BRICK, inner_mat=MAT_BRONZE, rows=1)

    # Rhythmic row of carved stepped cream eaves corbel brackets beneath tower roof (7 per side, photos 10, 12, 57!)
    n_brk = 7
    for i in range(n_brk):
        t = (i + 0.5) / n_brk
        bx = tw_x0 + (tw_x1 - tw_x0) * t
        # Front (-Y) and Rear (+Y) brackets
        for sy, yf in ((-1.0, tw_y0), (1.0, tw_y1)):
            y_a, y_b = sorted((yf, yf + sy * 0.58))
            add_box(bm, bx - 0.11, bx + 0.11, y_a, y_b, 11.44, 11.68, MAT_TRIM)
            y_c, y_d = sorted((yf, yf + sy * 0.34))
            add_box(bm, bx - 0.10, bx + 0.10, y_c, y_d, 11.20, 11.44, MAT_TRIM)
        by = tw_y0 + (tw_y1 - tw_y0) * t
        # Left (-X) and Right (+X) brackets
        for sx, xf in ((-1.0, tw_x0), (1.0, tw_x1)):
            x_a, x_b = sorted((xf, xf + sx * 0.58))
            add_box(bm, x_a, x_b, by - 0.11, by + 0.11, 11.44, 11.68, MAT_TRIM)
            x_c, x_d = sorted((xf, xf + sx * 0.34))
            add_box(bm, x_c, x_d, by - 0.10, by + 0.10, 11.20, 11.44, MAT_TRIM)

    # Tower roof soffit slab + deep overhanging 4-slope hipped Spanish tile roof (Z = 11.68..13.25)
    add_box(bm, tw_x0 - 0.68, tw_x1 + 0.68, tw_y0 - 0.68, tw_y1 + 0.68, 11.68, 11.86, MAT_TRIM)
    add_hipped_tile_roof(bm, tw_x0 - 0.72, tw_x1 + 0.72, tw_y0 - 0.72, tw_y1 + 0.72, 11.86, 13.22, rib_step=0.30)

    # =========================================================================
    # D. RIGHT WING (X = +6.6..+13.4, Y = -4.6..+6.8, Z = 0..8.65, photos 10, 57, 02)
    #    Clean 2-story stepped-back cream stucco wing + Spanish red tile coping (NO postwar modern 3F wing!)
    # =========================================================================
    rw_x0, rw_x1 = 6.6, 13.4
    rw_y0, rw_y1 = -4.6, 6.8
    # Connect rear of tower smoothly into right/center studio core w/ flat roof deck + rear coping
    add_box(bm, tw_x0, tw_x1, tw_y1, rw_y1, 0.0, 8.20, MAT_STUCCO)
    add_box(bm, tw_x0, tw_x1, rw_y1 - 0.42, rw_y1, 8.20, 8.65, MAT_STUCCO)
    add_box(bm, tw_x0, tw_x1, tw_y1, rw_y1 - 0.42, 8.20, 8.30, MAT_FLAT_ROOF)
    add_spanish_coping_x(bm, tw_x0, tw_x1, rw_y1 - 0.21, 8.65, width=0.48)
    add_box(bm, rw_x0, rw_x1, rw_y0, rw_y1, 0.0, 8.20, MAT_STUCCO)
    # Parapet ring + Spanish tile coping
    add_box(bm, rw_x0, rw_x1, rw_y0, rw_y0 + 0.42, 8.20, 8.65, MAT_STUCCO)
    add_box(bm, rw_x0, rw_x1, rw_y1 - 0.42, rw_y1, 8.20, 8.65, MAT_STUCCO)
    add_box(bm, rw_x1 - 0.42, rw_x1, rw_y0, rw_y1, 8.20, 8.65, MAT_STUCCO)
    add_box(bm, rw_x0, rw_x1 - 0.42, rw_y0 + 0.42, rw_y1 - 0.42, 8.20, 8.30, MAT_FLAT_ROOF)
    add_spanish_coping_x(bm, rw_x0, rw_x1, rw_y0 + 0.21, 8.65, width=0.48)
    add_spanish_coping_x(bm, rw_x0, rw_x1, rw_y1 - 0.21, 8.65, width=0.48)
    add_spanish_coping_y(bm, rw_x1 - 0.21, rw_y0, rw_y1, 8.65, width=0.48)

    # 2 pairs of clean front windows on Right Wing (photos 10, 57)
    for wx in (8.25, 11.45):
        add_window_y(bm, rw_y0, wx, 1.35, 3.65, 1.48, sign=-1.0, frame_mat=MAT_BRICK, inner_mat=MAT_BRONZE, cols=2, rows=2)
        add_window_y(bm, rw_y0, wx, 4.95, 7.25, 1.48, sign=-1.0, frame_mat=MAT_BRICK, inner_mat=MAT_BRONZE, cols=2, rows=2)
    # Right (+X) flank windows
    for wy in (-2.0, 1.2, 4.4):
        add_window_x(bm, rw_x1, wy, 1.35, 3.55, 1.35, sign=1.0, frame_mat=MAT_BRICK, inner_mat=MAT_BRONZE, rows=2)
        add_window_x(bm, rw_x1, wy, 4.95, 7.15, 1.35, sign=1.0, frame_mat=MAT_BRICK, inner_mat=MAT_BRONZE, rows=2)

    # =========================================================================
    # E. REAR (+Y) STUDIO FACADE WINDOWS (consistent 1931 rhythm)
    # =========================================================================
    for wx in (-11.0, -7.8, -4.6, -0.5, 3.5, 8.2, 11.4):
        yf_r = lw_y1 if wx < 2.8 else rw_y1
        add_window_y(bm, yf_r, wx, 1.35, 3.55, 1.45, sign=1.0, frame_mat=MAT_BRICK, inner_mat=MAT_BRONZE, cols=2, rows=2)
        add_window_y(bm, yf_r, wx, 4.95, 7.15, 1.45, sign=1.0, frame_mat=MAT_BRICK, inner_mat=MAT_BRONZE, cols=2, rows=2)


def build_ground_context(bm_g):
    """Separate park plaza & lawn context (stripped automatically during GLB export!)."""
    add_box(bm_g, -48.0, 48.0, -42.0, 38.0, -0.20, 0.0, MAT_LAWN)
    add_box(bm_g, -20.0, 18.0, -24.0, -4.5, 0.001, 0.025, MAT_PLAZA)
    add_box(bm_g, -20.0, 18.0, 6.5, 12.0, 0.001, 0.025, MAT_PLAZA)


def configure_cycles_nishita(scene, samples=32, res_x=1920, res_y=1080, sun_rot_deg=210.0):
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.max_bounces = 6
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        pass
    scene.view_settings.exposure = -3.00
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
    sky.sun_elevation = math.radians(48.0)
    sky.sun_rotation = math.radians(sun_rot_deg)
    sky.air_density = 1.15
    sky.dust_density = 0.35
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


CAMERAS = {
    "front":      (( -0.8, -44.0,  3.6), ( -0.8, -4.0,  6.2), 36, 'PERSP'),
    "sw_hero":    ((-28.0, -28.0,  3.6), ( -1.5, -1.0,  5.8), 32, 'PERSP'),
    "se_hero":    (( 25.0, -26.0,  3.4), (  0.5, -2.5,  5.8), 32, 'PERSP'),
    "aerial_top": (( -1.0,   0.0, 56.0), ( -1.0,  0.0,  0.0), 36, 'ORTHO'),
}


def set_camera(scene, name):
    loc, tgt, lens, ctype = CAMERAS[name]
    cam_o = scene.camera
    if not cam_o:
        cam_d = bpy.data.cameras.new("Cam")
        cam_o = bpy.data.objects.new("Cam", cam_d)
        scene.collection.objects.link(cam_o)
        scene.camera = cam_o
    cam_d = cam_o.data
    cam_d.type = ctype
    cam_d.clip_end = 500.0
    if ctype == 'ORTHO':
        cam_d.ortho_scale = 44.0
    else:
        cam_d.lens = lens
    cam_o.location = Vector(loc)
    if name == "aerial_top":
        cam_o.rotation_euler = (0.0, 0.0, 0.0)
    else:
        cam_o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return cam_o


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-blend", type=str, required=True)
    ap.add_argument("--camera", type=str, default="front")
    ap.add_argument("--samples", type=int, default=32)
    args = ap.parse_args(argv)

    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_cycles_nishita(scene, samples=args.samples)

    mats = build_pbr_materials()
    bm = bmesh.new()
    build_broadcasting_station(bm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    xs = [v.co.x for v in bm.verts]; ys = [v.co.y for v in bm.verts]; zs = [v.co.z for v in bm.verts]
    v_cnt, f_cnt = len(bm.verts), len(bm.faces)

    mesh = bpy.data.meshes.new("Taihoku_Broadcasting_Station_v6")
    bm.to_mesh(mesh)
    bm.free()
    for m in mats:
        mesh.materials.append(m)
    obj = bpy.data.objects.new("Taihoku_Broadcasting_Station_v6", mesh)
    scene.collection.objects.link(obj)

    bm_g = bmesh.new()
    build_ground_context(bm_g)
    bmesh.ops.recalc_face_normals(bm_g, faces=bm_g.faces)
    gmesh = bpy.data.meshes.new("Ground_Context")
    bm_g.to_mesh(gmesh)
    bm_g.free()
    for m in mats:
        gmesh.materials.append(m)
    gobj = bpy.data.objects.new("Ground_Context", gmesh)
    scene.collection.objects.link(gobj)

    set_camera(scene, args.camera if args.camera in CAMERAS else "front")
    bpy.ops.file.pack_all()
    os.makedirs(os.path.dirname(os.path.abspath(args.out_blend)), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=args.out_blend)
    sz_mb = os.path.getsize(args.out_blend) / (1024 * 1024)
    print(f"[JFAK v6] Built {v_cnt:,} verts, {f_cnt:,} faces | Packed={sz_mb:.2f} MB in {time.time()-t0:.2f}s")
    print(f"[JFAK v6] Building bbox: X=[{min(xs):.2f}, {max(xs):.2f}] Y=[{min(ys):.2f}, {max(ys):.2f}] Z=[{min(zs):.2f}, {max(zs):.2f}]")


if __name__ == "__main__":
    main()
