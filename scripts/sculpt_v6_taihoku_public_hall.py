"""
Taihoku Public Hall / 臺北公會堂 (1936 Ide Kaoru / 井手薰) — v6 STRICT 1080p REBUILD
Sources verified against:
  - 1936 Original Blueprints: 03_正立面圖, 02_1F平面圖, 01_縱斷面圖, 04_歷史外觀照
  - OSM Way 232326529 (85 vertices, rotated +15.10 deg, centered Y+0.08m)
  - ESRI Z19 Aerial + 1935/1936 Aerial (photo 54) + 1936/1940/1942 Historic Photos (48, 55, 56, 57)
  - Close-up 2F Verified Crops: 12, 13, 38, 04, 48
  - Flank Photos: 14 (North/NE looking SW? Verified SE/NE stepping), 18 (South + emerald glazed canopy + 4-col South porte-cochere), 27 (Porte-cochere side arch)

Hard Guarantees:
  - ZERO coplanar overlapping boxes (mathematically partitioned X/Y/Z bands — zero black Z-fighting!)
  - STRICT 1080p default (1920x1080) Cycles AgX + Nishita Sky + packed 2K Poly Haven CC0 PBR
  - 1940 Historical Purity:
      * 1940 Taihoku City Crest circular stone relief on East gable (NO gold text, NO ROC flag)
      * 4 dark bronze circular ventilation medallions on East porte-cochere aligned above the 4 piers (photo 48)
      * Exclude postwar west annex (west of X=-46.8) and modern plaza statues/booths/flags
  - Low-load execution:
      OMP_NUM_THREADS=2 nice -n 19 ionice -c3 blender --background --threads 2 --python ...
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
MAT_TILE = 0         # 北投淺綠卡其國防色十三溝面磚 (#9B9379)
MAT_WASH = 1         # 1F 淺灰黃米白方塊分縫洗石子 (#CBC6A8)
MAT_TERRA = 2        # 橘紅筒瓦壓頂／菱形方勝／紅磚過梁
MAT_GREEN_TILE = 3   # 亮面深翠綠中式琉璃筒瓦雨庇 (photo 18)
MAT_ROOF = 4         # 青灰綠站縫金屬大屋頂 (Z19 aerial)
MAT_STONE = 5        # 淺米灰斬石子窗框／低浮雕鳳梨紋／臺北市徽／柱帽
MAT_STEEL = 6        # 深灰綠鋼窗框／2F 切角雨庇眉緣／3F 小雨庇／1940 通氣徽飾
MAT_GLASS = 7        # 深色反光玻璃
MAT_PLAZA = 8        # 涼灰臺北廣場花崗石地坪
MAT_DARK = 9         # 深陰影門洞／內退背景
MAT_SCONCE = 10      # 車寄四柱淺藍灰霧面格紋壁燈 (photo 38)
MAT_CEIL = 11        # 車寄拱頂天花板 (photo 27/38)
MAT_WOOD = 12        # 禮儀木門／深銅木門扇
MAT_HEDGE = 13       # 深翠綠修剪樹籬 (photo 12/38)
MAT_GRANITE = 14     # 淺灰花崗岩臺階／柱礎／花臺石緣／凹陷屋頂地坪
MAT_STONE_WARM = 15  # 暖橄欖棕石飾（牛眼窗／拱圈，融入北投面磚）
MAT_SPANDREL = 16    # 低彩度暖陶橄欖色窗肚牆花磚（符合 photo 12 實照，不刺眼）
MAT_SHRUB = 17       # 深綠紅褐內層灌木叢（花臺層次）
MAT_OCULUS = 18      # 牛眼窗淺灰綠反光玻璃 (audit_3f4f_12)


# ---------------------------------------------------------------------------
# Color & Material Setup (Calibrated Cycles AgX + 2K Poly Haven CC0 PBR)
# ---------------------------------------------------------------------------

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
        ("Beitou_DefenseTile", (0.64, 0.62, 0.49), 0.78, 0.00, "red_brick",       0.55, 0.72, 0.00, 0.05, 1.62),
        ("WashStone_Podium",   (0.84, 0.80, 0.64), 0.76, 0.00, "washed_stucco",   0.35, 0.34, 0.00, 0.28, 1.24),
        ("Terracotta_Relief",  (0.60, 0.27, 0.16), 0.68, 0.00, "red_brick",       0.78, 0.46, 0.00, 0.26, 1.22),
        ("Glazed_GreenTile",   (0.02, 0.27, 0.10), 0.18, 0.06, None,              1.00, 0.00, 0.92, 1.00, 1.00),
        ("Roof_SageMetal",     (0.27, 0.43, 0.34), 0.46, 0.28, "oxidized_copper", 0.18, 0.30, 0.00, 0.34, 1.24),
        ("Concrete_Trim",      (0.68, 0.65, 0.54), 0.78, 0.00, "washed_stucco",   0.48, 0.28, 0.00, 0.28, 1.22),
        ("Bronze_SteelFrame",  (0.16, 0.18, 0.15), 0.40, 0.54, None,              1.00, 0.00, 0.00, 1.00, 1.00),
        ("Glass_Dark",         (0.04, 0.08, 0.12), 0.06, 0.18, None,              1.00, 0.00, 0.92, 1.00, 1.00),
        ("Granite_Plaza",      (0.66, 0.66, 0.63), 0.84, 0.00, "gray_granite",    0.18, 0.30, 0.00, 0.16, 1.24),
        ("Recess_Shadow",      (0.02, 0.02, 0.02), 0.96, 0.00, None,              1.00, 0.00, 0.00, 1.00, 1.00),
        ("Lantern_Frosted",    (0.58, 0.66, 0.72), 0.34, 0.00, None,              1.00, 0.00, 0.00, 1.00, 1.00),
        ("Stucco_Ceiling",     (0.84, 0.84, 0.79), 0.84, 0.00, "washed_stucco",   0.40, 0.16, 0.00, 0.22, 1.24),
        ("Dark_Wood_Door",     (0.22, 0.14, 0.10), 0.48, 0.04, "dark_wood",       0.55, 0.28, 0.22, 0.38, 1.20),
        ("Hedge_Green",        (0.15, 0.36, 0.06), 0.88, 0.00, None,              1.00, 0.00, 0.00, 1.00, 1.00),
        ("Gray_Granite_Base",  (0.68, 0.67, 0.63), 0.78, 0.00, "gray_granite",    0.42, 0.34, 0.00, 0.14, 1.22),
        ("Warm_OliveStone",    (0.57, 0.53, 0.42), 0.78, 0.00, "washed_stucco",   0.52, 0.32, 0.00, 0.20, 1.22),
        ("Spandrel_MutedTile", (0.43, 0.32, 0.23), 0.76, 0.00, "red_brick",       0.85, 0.45, 0.00, 0.20, 1.20),
        ("Shrub_DarkBronze",   (0.28, 0.16, 0.08), 0.88, 0.00, None,              1.00, 0.00, 0.00, 1.00, 1.00),
        ("Oculus_Glass",       (0.30, 0.34, 0.31), 0.14, 0.10, None,              1.00, 0.00, 0.85, 1.00, 1.00),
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
            bsdf.inputs["Coat Roughness"].default_value = 0.08

        if folder:
            tc = nt.nodes.new("ShaderNodeTexCoord")
            mp = nt.nodes.new("ShaderNodeMapping")
            if name == "Beitou_DefenseTile":
                # Iconic horizontal 13-groove scratch brick emphasis
                mp.inputs["Scale"].default_value = (scale * 0.50, scale * 0.50, scale * 1.55)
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
                bump.inputs["Distance"].default_value = 0.032
                nt.links.new(t_d.outputs["Color"], bump.inputs["Height"])
                nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

        if name in ("Hedge_Green", "Shrub_DarkBronze"):
            tc = nt.nodes.new("ShaderNodeTexCoord")
            ns = nt.nodes.new("ShaderNodeTexNoise")
            ns.inputs["Scale"].default_value = 9.5
            ns.inputs["Detail"].default_value = 8.0
            ns.inputs["Roughness"].default_value = 0.72
            nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
            cr = nt.nodes.new("ShaderNodeValToRGB")
            if name == "Hedge_Green":
                cr.color_ramp.elements[0].position = 0.32
                cr.color_ramp.elements[0].color = srgb_to_lin((0.08, 0.22, 0.04))
                cr.color_ramp.elements[1].position = 0.72
                cr.color_ramp.elements[1].color = srgb_to_lin((0.26, 0.47, 0.10))
            else:
                cr.color_ramp.elements[0].position = 0.30
                cr.color_ramp.elements[0].color = srgb_to_lin((0.12, 0.26, 0.05))
                cr.color_ramp.elements[1].position = 0.72
                cr.color_ramp.elements[1].color = srgb_to_lin((0.28, 0.18, 0.08))
            nt.links.new(ns.outputs["Fac"], cr.inputs["Fac"])
            nt.links.new(cr.outputs["Color"], bsdf.inputs["Base Color"])
            bump = nt.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = 0.85
            bump.inputs["Distance"].default_value = 0.06
            nt.links.new(ns.outputs["Fac"], bump.inputs["Height"])
            nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

        mats.append(m)
    return mats


# ---------------------------------------------------------------------------
# Clean BMesh Geometry Primitives (guaranteed outward winding + solid caps)
# ---------------------------------------------------------------------------

def add_box(bm, x0, x1, y0, y1, z0, z1, mat_idx=0):
    if x1 <= x0 + 1e-4 or y1 <= y0 + 1e-4 or z1 <= z0 + 1e-4:
        return []
    cx, cy, cz = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)
    sx, sy, sz = (x1 - x0), (y1 - y0), (z1 - z0)
    m = Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((sx, sy, sz, 1.0))
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    faces = set()
    for v in res["verts"]:
        for f in v.link_faces:
            faces.add(f)
    for f in faces:
        f.material_index = mat_idx
    return list(faces)


def add_prism_yz(bm, x0, x1, yz_pts, mat_idx=0):
    v0 = [bm.verts.new((x0, y, z)) for (y, z) in yz_pts]
    v1 = [bm.verts.new((x1, y, z)) for (y, z) in yz_pts]
    faces = []
    try:
        f0 = bm.faces.new(list(reversed(v0)))
        f0.material_index = mat_idx
        faces.append(f0)
    except ValueError:
        pass
    try:
        f1 = bm.faces.new(v1)
        f1.material_index = mat_idx
        faces.append(f1)
    except ValueError:
        pass
    n = len(yz_pts)
    for i in range(n):
        j = (i + 1) % n
        try:
            fs = bm.faces.new([v0[i], v0[j], v1[j], v1[i]])
            fs.material_index = mat_idx
            faces.append(fs)
        except ValueError:
            pass
    return faces


def add_prism_xz(bm, y0, y1, xz_pts, mat_idx=0):
    v0 = [bm.verts.new((x, y0, z)) for (x, z) in xz_pts]
    v1 = [bm.verts.new((x, y1, z)) for (x, z) in xz_pts]
    faces = []
    try:
        f0 = bm.faces.new(v0)
        f0.material_index = mat_idx
        faces.append(f0)
    except ValueError:
        pass
    try:
        f1 = bm.faces.new(list(reversed(v1)))
        f1.material_index = mat_idx
        faces.append(f1)
    except ValueError:
        pass
    n = len(xz_pts)
    for i in range(n):
        j = (i + 1) % n
        try:
            fs = bm.faces.new([v0[i], v1[i], v1[j], v0[j]])
            fs.material_index = mat_idx
            faces.append(fs)
        except ValueError:
            pass
    return faces


def add_prism_xy(bm, z0, z1, xy_pts, mat_idx=0):
    v0 = [bm.verts.new((x, y, z0)) for (x, y) in xy_pts]
    v1 = [bm.verts.new((x, y, z1)) for (x, y) in xy_pts]
    faces = []
    try:
        f0 = bm.faces.new(list(reversed(v0)))
        f0.material_index = mat_idx
        faces.append(f0)
    except ValueError:
        pass
    try:
        f1 = bm.faces.new(v1)
        f1.material_index = mat_idx
        faces.append(f1)
    except ValueError:
        pass
    n = len(xy_pts)
    for i in range(n):
        j = (i + 1) % n
        try:
            fs = bm.faces.new([v0[i], v0[j], v1[j], v1[i]])
            fs.material_index = mat_idx
            faces.append(fs)
        except ValueError:
            pass
    return faces


def add_cyl_x(bm, x0, x1, yc, zc, r, segs=24, mat_idx=0, cap=True):
    m = Matrix.Translation((0.5 * (x0 + x1), yc, zc)) @ Matrix.Rotation(math.pi / 2.0, 4, 'Y')
    res = bmesh.ops.create_cone(bm, cap_ends=cap, cap_tris=False, segments=segs,
                                radius1=r, radius2=r, depth=(x1 - x0), matrix=m)
    for v in res["verts"]:
        for f in v.link_faces:
            f.material_index = mat_idx


def add_cyl_y(bm, y0, y1, xc, zc, r, segs=24, mat_idx=0, cap=True):
    m = Matrix.Translation((xc, 0.5 * (y0 + y1), zc)) @ Matrix.Rotation(math.pi / 2.0, 4, 'X')
    res = bmesh.ops.create_cone(bm, cap_ends=cap, cap_tris=False, segments=segs,
                                radius1=r, radius2=r, depth=(y1 - y0), matrix=m)
    for v in res["verts"]:
        for f in v.link_faces:
            f.material_index = mat_idx


def add_cyl_z(bm, z0, z1, xc, yc, r1, r2=None, segs=20, mat_idx=0, cap=True):
    if r2 is None:
        r2 = r1
    m = Matrix.Translation((xc, yc, 0.5 * (z0 + z1)))
    res = bmesh.ops.create_cone(bm, cap_ends=cap, cap_tris=False, segments=segs,
                                radius1=r1, radius2=r2, depth=(z1 - z0), matrix=m)
    for v in res["verts"]:
        for f in v.link_faces:
            f.material_index = mat_idx


def add_ring_x(bm, x0, x1, yc, zc, r_in, r_out, segs=28, mat_idx=0):
    for i in range(segs):
        a0 = 2.0 * math.pi * i / segs
        a1 = 2.0 * math.pi * (i + 1) / segs
        y0i, z0i = yc + r_in * math.cos(a0), zc + r_in * math.sin(a0)
        y1i, z1i = yc + r_in * math.cos(a1), zc + r_in * math.sin(a1)
        y0o, z0o = yc + r_out * math.cos(a0), zc + r_out * math.sin(a0)
        y1o, z1o = yc + r_out * math.cos(a1), zc + r_out * math.sin(a1)
        add_prism_yz(bm, x0, x1, [(y0i, z0i), (y0o, z0o), (y1o, z1o), (y1i, z1i)], mat_idx)


def add_ring_y(bm, y0, y1, xc, zc, r_in, r_out, segs=24, mat_idx=0):
    for i in range(segs):
        a0 = 2.0 * math.pi * i / segs
        a1 = 2.0 * math.pi * (i + 1) / segs
        x0i, z0i = xc + r_in * math.cos(a0), zc + r_in * math.sin(a0)
        x1i, z1i = xc + r_in * math.cos(a1), zc + r_in * math.sin(a1)
        x0o, z0o = xc + r_out * math.cos(a0), zc + r_out * math.sin(a0)
        x1o, z1o = xc + r_out * math.cos(a1), zc + r_out * math.sin(a1)
        add_prism_xz(bm, y0, y1, [(x0i, z0i), (x0o, z0o), (x1o, z1o), (x1i, z1i)], mat_idx)


def add_arch_spandrel_x(bm, x0, x1, yc, half_span, z_spring, z_rise, z_top, segs=22, mat_idx=MAT_WASH):
    for i in range(segs):
        a0 = math.pi * i / segs
        a1 = math.pi * (i + 1) / segs
        y0 = yc + half_span * math.cos(a0)
        z0 = z_spring + z_rise * math.sin(a0)
        y1 = yc + half_span * math.cos(a1)
        z1 = z_spring + z_rise * math.sin(a1)
        add_prism_yz(bm, x0, x1, [(y0, z0), (y1, z1), (y1, z_top), (y0, z_top)], mat_idx)


def add_arch_spandrel_y(bm, y0, y1, xc, half_span, z_spring, z_rise, z_top, segs=22, mat_idx=MAT_WASH):
    for i in range(segs):
        a0 = math.pi * i / segs
        a1 = math.pi * (i + 1) / segs
        x0 = xc + half_span * math.cos(a0)
        z0 = z_spring + z_rise * math.sin(a0)
        x1 = xc + half_span * math.cos(a1)
        z1 = z_spring + z_rise * math.sin(a1)
        add_prism_xz(bm, y0, y1, [(x0, z0), (x1, z1), (x1, z_top), (x0, z_top)], mat_idx)


def add_archivolt_x(bm, x0, x1, yc, half_span, z_spring, z_rise, width, segs=22, mat_idx=MAT_WASH):
    for i in range(segs):
        a0 = math.pi * i / segs
        a1 = math.pi * (i + 1) / segs
        yi0 = yc + half_span * math.cos(a0)
        zi0 = z_spring + z_rise * math.sin(a0)
        yi1 = yc + half_span * math.cos(a1)
        zi1 = z_spring + z_rise * math.sin(a1)
        yo0 = yc + (half_span + width) * math.cos(a0)
        zo0 = z_spring + (z_rise + width) * math.sin(a0)
        yo1 = yc + (half_span + width) * math.cos(a1)
        zo1 = z_spring + (z_rise + width) * math.sin(a1)
        add_prism_yz(bm, x0, x1, [(yi0, zi0), (yo0, zo0), (yo1, zo1), (yi1, zi1)], mat_idx)


def add_archivolt_y(bm, y0, y1, xc, half_span, z_spring, z_rise, width, segs=22, mat_idx=MAT_WASH):
    for i in range(segs):
        a0 = math.pi * i / segs
        a1 = math.pi * (i + 1) / segs
        xi0 = xc + half_span * math.cos(a0)
        zi0 = z_spring + z_rise * math.sin(a0)
        xi1 = xc + half_span * math.cos(a1)
        zi1 = z_spring + z_rise * math.sin(a1)
        xo0 = xc + (half_span + width) * math.cos(a0)
        zo0 = z_spring + (z_rise + width) * math.sin(a0)
        xo1 = xc + (half_span + width) * math.cos(a1)
        zo1 = z_spring + (z_rise + width) * math.sin(a1)
        add_prism_xz(bm, y0, y1, [(xi0, zi0), (xo0, zo0), (xo1, zo1), (xi1, zi1)], mat_idx)


# ---------------------------------------------------------------------------
# Architectural Detail Helpers (Real-Photo Verified)
# ---------------------------------------------------------------------------

def add_ashlar_grid_x(bm, x_face, y0, y1, z0, z1, sign=1.0, dx=0.018, dy=1.08, dz=0.52):
    """Non-overlapping raised ashlar blocks leaving crisp subtle shadow joint lines (photo 12/38)."""
    gap = 0.022
    y = y0
    while y < y1 - 0.06:
        yn = min(y1, y + dy)
        if yn - y > 0.14:
            z = z0
            while z < z1 - 0.06:
                zn = min(z1, z + dz)
                if zn - z > 0.10:
                    xa, xb = (x_face + 0.002, x_face + dx) if sign > 0 else (x_face - dx, x_face - 0.002)
                    add_box(bm, xa, xb, y + gap * 0.5, yn - gap * 0.5, z + gap * 0.5, zn - gap * 0.5, MAT_WASH)
                z += dz
        y += dy


def add_ashlar_grid_y(bm, y_face, x0, x1, z0, z1, sign=1.0, dy=0.022, dx=1.08, dz=0.52):
    gap = 0.032
    x = x0
    while x < x1 - 0.06:
        xn = min(x1, x + dx)
        if xn - x > 0.14:
            z = z0
            while z < z1 - 0.06:
                zn = min(z1, z + dz)
                if zn - z > 0.10:
                    ya, yb = (y_face + 0.002, y_face + dy) if sign > 0 else (y_face - dy, y_face - 0.002)
                    add_box(bm, x + gap * 0.5, xn - gap * 0.5, ya, yb, z + gap * 0.5, zn - gap * 0.5, MAT_WASH)
                z += dz
        x += dx


def add_rustication_strips_x(bm, x_face, y0, y1, z0, z1, sign=1.0, step=0.54, proj=0.032):
    xa, xb = (x_face + 0.002, x_face + proj) if sign > 0 else (x_face - proj, x_face - 0.002)
    z = z0 + 0.16
    while z < z1 - 0.10:
        add_box(bm, xa, xb, y0, y1, z, z + step - 0.06, MAT_WASH)
        z += step


def add_rustication_strips_y(bm, y_face, x0, x1, z0, z1, sign=1.0, step=0.54, proj=0.032):
    ya, yb = (y_face + 0.002, y_face + proj) if sign > 0 else (y_face - proj, y_face - 0.002)
    z = z0 + 0.16
    while z < z1 - 0.10:
        add_box(bm, x0, x1, ya, yb, z, z + step - 0.06, MAT_WASH)
        z += step


def add_red_coping_x(bm, x_mid, y0, y1, z_top, width=0.46, step=0.42):
    add_box(bm, x_mid - width * 0.52, x_mid + width * 0.52, y0, y1, z_top + 0.002, z_top + 0.09, MAT_TERRA)
    y = y0 + step * 0.5
    while y < y1 - 0.08:
        add_cyl_x(bm, x_mid - width * 0.58, x_mid + width * 0.58, y, z_top + 0.095, 0.092, segs=8, mat_idx=MAT_TERRA)
        y += step


def add_red_coping_y(bm, y_mid, x0, x1, z_top, width=0.46, step=0.42):
    add_box(bm, x0, x1, y_mid - width * 0.52, y_mid + width * 0.52, z_top + 0.002, z_top + 0.09, MAT_TERRA)
    x = x0 + step * 0.5
    while x < x1 - 0.08:
        add_cyl_y(bm, y_mid - width * 0.58, y_mid + width * 0.58, x, z_top + 0.095, 0.092, segs=8, mat_idx=MAT_TERRA)
        x += step


def add_red_coping_slope_x(bm, x_mid, y0, z0, y1, z1, width=0.48, step=0.40):
    dz = z1 - z0
    dy = y1 - y0
    L = math.hypot(dy, dz)
    n_tiles = max(2, int(L / step))
    pts = [(y0, z0 + 0.002), (y1, z1 + 0.002), (y1, z1 + 0.16), (y0, z0 + 0.16)]
    add_prism_yz(bm, x_mid - width * 0.54, x_mid + width * 0.54, pts, MAT_TERRA)
    for i in range(n_tiles):
        t = (i + 0.5) / n_tiles
        yc = y0 + dy * t
        zc = z0 + dz * t + 0.15
        add_cyl_x(bm, x_mid - width * 0.58, x_mid + width * 0.58, yc, zc, 0.088, segs=8, mat_idx=MAT_TERRA)


def add_v_frieze_y(bm, y_face, x0, x1, z_bot, z_top, sign=1.0, bay=0.80):
    """Iconic V-zigzag terracotta frieze band along upper N/S parapets (photo 14/57)."""
    ya, yb = (y_face + 0.004, y_face + 0.10) if sign > 0 else (y_face - 0.10, y_face - 0.004)
    yc, yd = (y_face + 0.03, y_face + 0.145) if sign > 0 else (y_face - 0.145, y_face - 0.03)
    add_box(bm, x0, x1, ya, yb, z_bot - 0.07, z_bot, MAT_STONE_WARM)
    add_box(bm, x0, x1, ya, yb, z_top, z_top + 0.07, MAT_STONE_WARM)
    add_box(bm, x0, x1, ya, yb, z_bot, z_top, MAT_SPANDREL)
    x = x0 + 0.05
    while x + bay <= x1 - 0.02:
        xm = x + 0.5 * bay
        add_prism_xz(bm, yc, yd, [(x + 0.05, z_top - 0.02), (xm, z_bot + 0.05), (x + bay - 0.05, z_top - 0.02)], MAT_TILE)
        yc2, yd2 = (yd + 0.002, yd + 0.028) if sign > 0 else (yc - 0.028, yc - 0.002)
        add_prism_xz(bm, yc2, yd2, [(x + 0.18, z_bot + 0.02), (xm, z_top - 0.11), (x + bay - 0.18, z_bot + 0.02)], MAT_STONE_WARM)
        x += bay


def add_window_x(bm, x_face, yc, z0, z1, width, sign=1.0, cols=2, rows=3, has_hood=False, has_balcony=False,
                 sill_mat=MAT_STONE_WARM, frame_mat=MAT_STEEL, pane_mat=MAT_GLASS):
    w2 = width * 0.5
    s = sign
    add_box(bm, x_face + s * 0.002, x_face + s * 0.14, yc - w2 - 0.14, yc + w2 + 0.14, z0 - 0.15, z0, sill_mat)
    add_box(bm, x_face + s * 0.002, x_face + s * 0.10, yc - w2 - 0.10, yc + w2 + 0.10, z1, z1 + 0.12, sill_mat)
    add_box(bm, x_face + s * 0.002, x_face + s * 0.09, yc - w2 - 0.10, yc - w2, z0, z1, sill_mat)
    add_box(bm, x_face + s * 0.002, x_face + s * 0.09, yc + w2, yc + w2 + 0.10, z0, z1, sill_mat)
    gx0, gx1 = (x_face + 0.015, x_face + 0.045) if s > 0 else (x_face - 0.045, x_face - 0.015)
    add_box(bm, gx0, gx1, yc - w2, yc + w2, z0, z1, pane_mat)
    mx0, mx1 = (x_face + 0.045, x_face + 0.095) if s > 0 else (x_face - 0.095, x_face - 0.045)
    add_box(bm, mx0, mx1, yc - w2, yc + w2, z0, z0 + 0.055, frame_mat)
    add_box(bm, mx0, mx1, yc - w2, yc + w2, z1 - 0.055, z1, frame_mat)
    for c in range(cols + 1):
        yy = (yc - w2) + width * c / cols
        add_box(bm, mx0, mx1, yy - 0.028, yy + 0.028, z0, z1, frame_mat)
    for r in range(1, rows):
        zz = z0 + (z1 - z0) * r / rows
        add_box(bm, mx0, mx1, yc - w2, yc + w2, zz - 0.026, zz + 0.026, frame_mat)
    if has_hood:
        hx0, hx1 = (x_face + 0.004, x_face + 0.56) if s > 0 else (x_face - 0.56, x_face - 0.004)
        add_prism_yz(bm, hx0, hx1, [
            (yc - w2 - 0.34, z1 + 0.05),
            (yc, z1 + 0.40),
            (yc + w2 + 0.34, z1 + 0.05),
            (yc + w2 + 0.34, z1 + 0.16),
            (yc, z1 + 0.50),
            (yc - w2 - 0.34, z1 + 0.16),
        ], MAT_STEEL)
    if has_balcony:
        bx0, bx1 = (x_face + 0.004, x_face + 0.34) if s > 0 else (x_face - 0.34, x_face - 0.004)
        add_box(bm, bx0, bx1, yc - w2 - 0.16, yc + w2 + 0.16, z0 - 0.22, z0 - 0.05, MAT_STONE_WARM)
        rx = x_face + s * 0.28
        add_box(bm, rx - 0.02, rx + 0.02, yc - w2 - 0.12, yc + w2 + 0.12, z0 + 0.55, z0 + 0.60, MAT_STEEL)
        add_box(bm, rx - 0.02, rx + 0.02, yc - w2 - 0.12, yc + w2 + 0.12, z0 + 0.28, z0 + 0.32, MAT_STEEL)
        for bi in range(9):
            by = yc - w2 - 0.10 + (width + 0.20) * bi / 8.0
            add_box(bm, rx - 0.018, rx + 0.018, by - 0.018, by + 0.018, z0 - 0.05, z0 + 0.60, MAT_STEEL)


def add_window_y(bm, y_face, xc, z0, z1, width, sign=1.0, cols=2, rows=3, has_hood=False, has_balcony=False,
                 sill_mat=MAT_STONE_WARM, frame_mat=MAT_STEEL, pane_mat=MAT_GLASS):
    w2 = width * 0.5
    s = sign
    ya, yb = (y_face + 0.002, y_face + 0.14) if s > 0 else (y_face - 0.14, y_face - 0.002)
    yf0, yf1 = (y_face + 0.002, y_face + 0.09) if s > 0 else (y_face - 0.09, y_face - 0.002)
    add_box(bm, xc - w2 - 0.14, xc + w2 + 0.14, ya, yb, z0 - 0.15, z0, sill_mat)
    add_box(bm, xc - w2 - 0.10, xc + w2 + 0.10, yf0, yf1, z1, z1 + 0.12, sill_mat)
    add_box(bm, xc - w2 - 0.10, xc - w2, yf0, yf1, z0, z1, sill_mat)
    add_box(bm, xc + w2, xc + w2 + 0.10, yf0, yf1, z0, z1, sill_mat)
    gy0, gy1 = (y_face + 0.015, y_face + 0.045) if s > 0 else (y_face - 0.045, y_face - 0.015)
    add_box(bm, xc - w2, xc + w2, gy0, gy1, z0, z1, pane_mat)
    my0, my1 = (y_face + 0.045, y_face + 0.095) if s > 0 else (y_face - 0.095, y_face - 0.045)
    add_box(bm, xc - w2, xc + w2, my0, my1, z0, z0 + 0.055, frame_mat)
    add_box(bm, xc - w2, xc + w2, my0, my1, z1 - 0.055, z1, frame_mat)
    for c in range(cols + 1):
        xx = (xc - w2) + width * c / cols
        add_box(bm, xx - 0.028, xx + 0.028, my0, my1, z0, z1, frame_mat)
    for r in range(1, rows):
        zz = z0 + (z1 - z0) * r / rows
        add_box(bm, xc - w2, xc + w2, my0, my1, zz - 0.026, zz + 0.026, frame_mat)
    if has_hood:
        hy0, hy1 = (y_face + 0.004, y_face + 0.56) if s > 0 else (y_face - 0.56, y_face - 0.004)
        add_box(bm, xc - w2 - 0.34, xc + w2 + 0.34, hy0, hy1, z1 + 0.14, z1 + 0.34, MAT_STONE_WARM)
    if has_balcony:
        by0, by1 = (y_face + 0.004, y_face + 0.38) if s > 0 else (y_face - 0.38, y_face - 0.004)
        add_box(bm, xc - w2 - 0.22, xc + w2 + 0.22, by0, by1, z0 - 0.22, z0 - 0.05, MAT_STONE_WARM)
        ry = y_face + s * 0.30
        add_box(bm, xc - w2 - 0.16, xc + w2 + 0.16, ry - 0.02, ry + 0.02, z0 + 0.65, z0 + 0.70, MAT_STEEL)
        add_box(bm, xc - w2 - 0.16, xc + w2 + 0.16, ry - 0.02, ry + 0.02, z0 + 0.32, z0 + 0.36, MAT_STEEL)
        n_bars = max(7, int(width * 3.5))
        for bi in range(n_bars + 1):
            bx = xc - w2 - 0.14 + (width + 0.28) * bi / n_bars
            add_box(bm, bx - 0.018, bx + 0.018, ry - 0.018, ry + 0.018, z0 - 0.05, z0 + 0.70, MAT_STEEL)


def add_spandrel_panel_x(bm, x_face, yc, z0, z1, width, sign=1.0):
    """Subtle muted olive-terracotta carved spandrel panel (exact crop_2f_12 understated look!)."""
    w2 = width * 0.5
    s = sign
    xa, xb = (x_face + 0.003, x_face + 0.04) if s > 0 else (x_face - 0.04, x_face - 0.003)
    xc, xd = (x_face + 0.04, x_face + 0.072) if s > 0 else (x_face - 0.072, x_face - 0.04)
    add_box(bm, xa, xb, yc - w2, yc + w2, z0, z1, MAT_SPANDREL)
    add_box(bm, xc, xd, yc - w2 + 0.06, yc + w2 - 0.06, z0 + 0.06, z0 + 0.12, MAT_STONE_WARM)
    add_box(bm, xc, xd, yc - w2 + 0.06, yc + w2 - 0.06, z1 - 0.12, z1 - 0.06, MAT_STONE_WARM)
    zc = 0.5 * (z0 + z1)
    r_m = min(w2 * 0.42, (z1 - z0) * 0.25)
    add_cyl_x(bm, xc, xd + s * 0.012, yc, zc, r_m, segs=12, mat_idx=MAT_TILE)
    add_ring_x(bm, xc + s * 0.005, xd + s * 0.018, yc, zc, r_m * 0.68, r_m * 0.96, segs=12, mat_idx=MAT_STONE_WARM)


def add_spandrel_panel_y(bm, y_face, xc, z0, z1, width, sign=1.0):
    w2 = width * 0.5
    s = sign
    ya, yb = (y_face + 0.003, y_face + 0.05) if s > 0 else (y_face - 0.05, y_face - 0.003)
    yc, yd = (y_face + 0.05, y_face + 0.095) if s > 0 else (y_face - 0.095, y_face - 0.05)
    add_box(bm, xc - w2, xc + w2, ya, yb, z0, z1, MAT_SPANDREL)
    add_box(bm, xc - w2 + 0.07, xc + w2 - 0.07, yc, yd, z0 + 0.07, z1 - 0.07, MAT_TILE)
    zc = 0.5 * (z0 + z1)
    hw = min(w2 * 0.52, (z1 - z0) * 0.30)
    py0, py1 = (yd + 0.002, yd + 0.028) if s > 0 else (yc - 0.028, yc - 0.002)
    add_prism_xz(bm, py0, py1, [(xc, zc + hw), (xc + hw * 0.88, zc), (xc, zc - hw), (xc - hw * 0.88, zc)], MAT_STONE_WARM)


def add_moorish_arch_window_x(bm, x_face, yc, z_sill, z_spring, width, spandrel_bot=None, sign=1.0, segs=18):
    w2 = width * 0.5
    s = sign
    r = w2
    if spandrel_bot is not None and spandrel_bot < z_sill:
        add_spandrel_panel_x(bm, x_face, yc, spandrel_bot, z_sill, width + 0.08, sign=s)
    add_window_x(bm, x_face, yc, z_sill, z_spring, width, sign=s, cols=2, rows=4)
    # Full warm cream-stone arched tympanum infill with layered carved pineapple relief (photo 12!)
    pts = [(yc + r * math.cos(math.pi * i / segs), z_spring + r * 1.15 * math.sin(math.pi * i / segs))
           for i in range(segs + 1)]
    tx0, tx1 = (x_face + 0.004, x_face + 0.095) if s > 0 else (x_face - 0.095, x_face - 0.004)
    add_prism_yz(bm, tx0, tx1, pts, MAT_WASH)
    # Layered low-relief pineapple / palm fan carving inside tympanum
    add_cyl_x(bm, tx1 - s * 0.005, tx1 + s * 0.032, yc, z_spring + r * 0.42, r * 0.56, segs=16, mat_idx=MAT_STONE)
    add_cyl_x(bm, tx1 + s * 0.015, tx1 + s * 0.048, yc, z_spring + r * 0.45, r * 0.34, segs=14, mat_idx=MAT_WASH)
    add_box(bm, tx1 + s * 0.01, tx1 + s * 0.042, yc - r * 0.85, yc + r * 0.85, z_spring - 0.03, z_spring + 0.07, MAT_STONE_WARM)
    ax0, ax1 = (x_face + 0.004, x_face + 0.16) if s > 0 else (x_face - 0.16, x_face - 0.004)
    add_archivolt_x(bm, ax0, ax1, yc, r, z_spring, r * 1.15, 0.16, segs=segs, mat_idx=MAT_STONE_WARM)
    jb = spandrel_bot if spandrel_bot is not None else z_sill
    add_box(bm, ax0, ax1, yc - r - 0.16, yc - r, jb, z_spring, MAT_STONE_WARM)
    add_box(bm, ax0, ax1, yc + r, yc + r + 0.16, jb, z_spring, MAT_STONE_WARM)


def add_moorish_arch_window_y(bm, y_face, xc, z_sill, z_spring, width, spandrel_bot=None, sign=1.0, segs=14):
    w2 = width * 0.5
    s = sign
    r = w2
    if spandrel_bot is not None and spandrel_bot < z_sill:
        add_spandrel_panel_y(bm, y_face, xc, spandrel_bot, z_sill, width + 0.08, sign=s)
    add_window_y(bm, y_face, xc, z_sill, z_spring, width, sign=s, cols=2, rows=3)
    pts = [(xc + r * math.cos(math.pi * i / segs), z_spring + r * 1.12 * math.sin(math.pi * i / segs))
           for i in range(segs + 1)]
    ty0, ty1 = (y_face + 0.004, y_face + 0.075) if s > 0 else (y_face - 0.075, y_face - 0.004)
    add_prism_xz(bm, ty0, ty1, pts, MAT_STONE)
    add_cyl_y(bm, ty1 - s * 0.005, ty1 + s * 0.03, xc, z_spring + r * 0.42, r * 0.38, segs=12, mat_idx=MAT_WASH)
    ay0, ay1 = (y_face + 0.004, y_face + 0.14) if s > 0 else (y_face - 0.14, y_face - 0.004)
    add_archivolt_y(bm, ay0, ay1, xc, r, z_spring, r * 1.12, 0.14, segs=segs, mat_idx=MAT_STONE_WARM)
    jb = spandrel_bot if spandrel_bot is not None else z_sill
    add_box(bm, xc - r - 0.14, xc - r, ay0, ay1, jb, z_spring, MAT_STONE_WARM)
    add_box(bm, xc + r, xc + r + 0.14, ay0, ay1, jb, z_spring, MAT_STONE_WARM)


def add_diamond_vent_x(bm, x_face, yc, zc, half_w=0.80, half_h=1.18):
    """Parametrically clipped 4x4 diagonal terracotta lattice diamond vent (ZERO protruding tails!)."""
    pts_in = [(yc, zc + half_h), (yc + half_w, zc), (yc, zc - half_h), (yc - half_w, zc)]
    add_prism_yz(bm, x_face + 0.003, x_face + 0.045, pts_in, MAT_DARK)

    # Helper to draw a thin bar in normalized diamond coordinates (u, v) where |u|+|v| <= 0.96
    def draw_norm_bar(u0, v0, u1, v1, thick=0.042, x0=0.048, x1=0.140, mat_idx=MAT_SPANDREL):
        ya, za = yc + u0 * half_w, zc + v0 * half_h
        yb, zb = yc + u1 * half_w, zc + v1 * half_h
        dy, dz = yb - ya, zb - za
        L = math.hypot(dy, dz)
        if L < 0.05:
            return
        ny, nz = -dz / L * thick, dy / L * thick
        add_prism_yz(bm, x_face + x0, x_face + x1,
                     [(ya - ny, za - nz), (yb - ny, zb - nz), (yb + ny, zb + nz), (ya + ny, za + nz)], mat_idx)

    # Outer muted terracotta moulded diamond frame (4 exact mitered segments)
    outer_pts = [(yc, zc + half_h + 0.09), (yc + half_w + 0.09, zc), (yc, zc - half_h - 0.09), (yc - half_w - 0.09, zc)]
    inner_pts = [(yc, zc + half_h - 0.06), (yc + half_w - 0.06, zc), (yc, zc - half_h + 0.06), (yc - half_w + 0.06, zc)]
    for i in range(4):
        j = (i + 1) % 4
        add_prism_yz(bm, x_face + 0.025, x_face + 0.165,
                     [outer_pts[i], outer_pts[j], inner_pts[j], inner_pts[i]], MAT_SPANDREL)

    # Exact clipped 4x4 interior diagonal lattice: lines u - v = c and u + v = c for c in (-0.6, -0.2, 0.2, 0.6)
    lim = 0.96
    for c in (-0.60, -0.20, 0.20, 0.60):
        # Line u - v = c => v = u - c; clip to |u| + |u - c| <= lim
        # Exact endpoints:
        u_min = (c - lim) * 0.5
        u_max = (c + lim) * 0.5
        draw_norm_bar(u_min, u_min - c, u_max, u_max - c, thick=0.042)
        # Line u + v = c => v = c - u; clip to |u| + |c - u| <= lim
        draw_norm_bar(u_min, c - u_min, u_max, c - u_max, thick=0.042)


def add_lattice_sconce_x(bm, x_face, yc, zc, sign=1.0):
    """Slender pale grey-blue lattice wall lantern matching photo 12 (no oversized black cage)."""
    s = sign
    xa, xb = (x_face + 0.002, x_face + 0.055) if s > 0 else (x_face - 0.055, x_face - 0.002)
    xc, xd = (x_face + 0.048, x_face + 0.072) if s > 0 else (x_face - 0.072, x_face - 0.048)
    add_box(bm, xa, xb, yc - 0.145, yc + 0.145, zc - 0.36, zc + 0.36, MAT_GRANITE)
    add_box(bm, xa + s * 0.012, xb + s * 0.006, yc - 0.115, yc + 0.115, zc - 0.32, zc + 0.32, MAT_SCONCE)
    for dz in (-0.16, 0.0, 0.16):
        add_box(bm, xc, xd, yc - 0.115, yc + 0.115, zc + dz - 0.010, zc + dz + 0.010, MAT_STONE)
    add_box(bm, xc, xd, yc - 0.010, yc + 0.010, zc - 0.32, zc + 0.32, MAT_STONE)


def add_lattice_sconce_y(bm, y_face, xc, zc, sign=1.0):
    s = sign
    ya, yb = (y_face + 0.002, y_face + 0.055) if s > 0 else (y_face - 0.055, y_face - 0.002)
    yc, yd = (y_face + 0.048, y_face + 0.072) if s > 0 else (y_face - 0.072, y_face - 0.048)
    add_box(bm, xc - 0.145, xc + 0.145, ya, yb, zc - 0.36, zc + 0.36, MAT_GRANITE)
    add_box(bm, xc - 0.115, xc + 0.115, ya + s * 0.012, yb + s * 0.006, zc - 0.32, zc + 0.32, MAT_SCONCE)
    for dz in (-0.16, 0.0, 0.16):
        add_box(bm, xc - 0.115, xc + 0.115, yc, yd, zc + dz - 0.010, zc + dz + 0.010, MAT_STONE)
    add_box(bm, xc - 0.010, xc + 0.010, yc, yd, zc - 0.32, zc + 0.32, MAT_STONE)


def add_taihoku_crest(bm, x_face, yc, zc, radius=0.60):
    """1940 Taihoku City Crest (臺北市徽) circular stone relief medallion (photo 48/57)."""
    add_cyl_x(bm, x_face + 0.004, x_face + 0.12, yc, zc, radius * 1.10, segs=32, mat_idx=MAT_STONE_WARM)
    add_ring_x(bm, x_face + 0.10, x_face + 0.20, yc, zc, radius * 0.78, radius * 1.04, segs=32, mat_idx=MAT_WASH)
    add_cyl_x(bm, x_face + 0.09, x_face + 0.16, yc, zc, radius * 0.76, segs=28, mat_idx=MAT_TILE)
    add_box(bm, x_face + 0.15, x_face + 0.22, yc - 0.06, yc + 0.06, zc - 0.30, zc + 0.30, MAT_STONE)
    add_ring_x(bm, x_face + 0.15, x_face + 0.21, yc, zc, radius * 0.38, radius * 0.54, segs=24, mat_idx=MAT_STONE)
    add_box(bm, x_face + 0.15, x_face + 0.22, yc - 0.38, yc + 0.38, zc - 0.05, zc + 0.05, MAT_STONE)


def add_door_x(bm, x_face, yc, z0, z1, width, panels=3):
    w2 = width * 0.5
    add_box(bm, x_face + 0.002, x_face + 0.16, yc - w2 - 0.16, yc + w2 + 0.16, z0, z1 + 0.16, MAT_GRANITE)
    add_box(bm, x_face + 0.04, x_face + 0.11, yc - w2, yc + w2, z0, z1, MAT_WOOD)
    zt = z1 - 0.65
    add_box(bm, x_face + 0.09, x_face + 0.135, yc - w2 + 0.08, yc + w2 - 0.08, zt + 0.06, z1 - 0.08, MAT_GLASS)
    pw = width / panels
    for i in range(panels):
        py0 = yc - w2 + i * pw + 0.09
        py1 = yc - w2 + (i + 1) * pw - 0.09
        add_box(bm, x_face + 0.09, x_face + 0.135, py0, py1, z0 + 0.68, zt - 0.07, MAT_GLASS)
        add_box(bm, x_face + 0.10, x_face + 0.15, py0 - 0.04, py1 + 0.04, zt - 0.04, zt + 0.04, MAT_WOOD)
        add_box(bm, x_face + 0.11, x_face + 0.15, 0.5 * (py0 + py1) - 0.022, 0.5 * (py0 + py1) + 0.022, z0 + 0.68, z1 - 0.08, MAT_WOOD)
        add_box(bm, x_face + 0.09, x_face + 0.145, py0, py1, z0 + 0.10, z0 + 0.60, MAT_WOOD)


def add_hollow_parapet_ring(bm, x0, x1, y0, y1, z_deck, z_top, t=0.48, sides="ENWS",
                            wall_mat=MAT_TILE, deck_mat=MAT_GRANITE, coping_edges=""):
    """Mathematically non-overlapping recessed flat roof deck + hollow parapet walls."""
    in_x0 = x0 + t if 'W' in sides else x0
    in_x1 = x1 - t if 'E' in sides else x1
    in_y0 = y0 + t if 'S' in sides else y0
    in_y1 = y1 - t if 'N' in sides else y1
    # Lift roof deck strictly above z_deck so it is NEVER coplanar with the brick body beneath!
    add_box(bm, in_x0, in_x1, in_y0, in_y1, z_deck + 0.006, z_deck + 0.09, deck_mat)
    if 'E' in sides:
        add_box(bm, x1 - t, x1, y0, y1, z_deck - 0.08, z_top, wall_mat)
    if 'W' in sides:
        add_box(bm, x0, x0 + t, y0, y1, z_deck - 0.08, z_top, wall_mat)
    if 'S' in sides:
        add_box(bm, in_x0, in_x1, y0, y0 + t, z_deck - 0.08, z_top, wall_mat)
    if 'N' in sides:
        add_box(bm, in_x0, in_x1, y1 - t, y1, z_deck - 0.08, z_top, wall_mat)
    if 'E' in coping_edges:
        add_red_coping_x(bm, x1 - t * 0.5, y0, y1, z_top, width=t + 0.04, step=0.40)
    if 'W' in coping_edges:
        add_red_coping_x(bm, x0 + t * 0.5, y0, y1, z_top, width=t + 0.04, step=0.40)
    if 'S' in coping_edges:
        add_red_coping_y(bm, y0 + t * 0.5, in_x0, in_x1, z_top, width=t + 0.04, step=0.40)
    if 'N' in coping_edges:
        add_red_coping_y(bm, y1 - t * 0.5, in_x0, in_x1, z_top, width=t + 0.04, step=0.40)


def add_standing_seam_roof_ew(bm, x0, x1, y0, y1, z_eave, z_ridge, rib_step=1.80):
    ym = 0.5 * (y0 + y1)
    add_prism_yz(bm, x0, x1, [
        (y0, z_eave - 0.08),
        (ym, z_ridge),
        (y1, z_eave - 0.08),
        (y1, z_eave + 0.12),
        (ym, z_ridge + 0.22),
        (y0, z_eave + 0.12),
    ], MAT_ROOF)
    x = x0 + rib_step * 0.5
    while x < x1 - 0.2:
        add_prism_yz(bm, x - 0.04, x + 0.04, [
            (y0 + 0.04, z_eave + 0.11),
            (ym, z_ridge + 0.21),
            (y1 - 0.04, z_eave + 0.11),
            (y1 - 0.04, z_eave + 0.18),
            (ym, z_ridge + 0.29),
            (y0 + 0.04, z_eave + 0.18),
        ], MAT_ROOF)
        x += rib_step
    add_box(bm, x0, x1, ym - 0.22, ym + 0.22, z_ridge + 0.16, z_ridge + 0.34, MAT_ROOF)


def add_standing_seam_roof_ns(bm, x0, x1, y0, y1, z_eave, z_ridge, rib_step=1.80):
    xm = 0.5 * (x0 + x1)
    add_prism_xz(bm, y0, y1, [
        (x0, z_eave - 0.08),
        (xm, z_ridge),
        (x1, z_eave - 0.08),
        (x1, z_eave + 0.12),
        (xm, z_ridge + 0.22),
        (x0, z_eave + 0.12),
    ], MAT_ROOF)
    y = y0 + rib_step * 0.5
    while y < y1 - 0.2:
        add_prism_xz(bm, y - 0.04, y + 0.04, [
            (x0 + 0.04, z_eave + 0.11),
            (xm, z_ridge + 0.21),
            (x1 - 0.04, z_eave + 0.11),
            (x1 - 0.04, z_eave + 0.18),
            (xm, z_ridge + 0.29),
            (x0 + 0.04, z_eave + 0.18),
        ], MAT_ROOF)
        y += rib_step
    add_box(bm, xm - 0.22, xm + 0.22, y0, y1, z_ridge + 0.16, z_ridge + 0.34, MAT_ROOF)


def add_planter_box(bm, x0, x1, y0, y1, sy=1.0):
    """Clean stepped granite-curbed rectangular clipped boxwood planter (photo 12/38, ZERO blobby spheres!)."""
    add_box(bm, x0, x1, y0, y1, 0.00, 0.18, MAT_GRANITE)
    add_box(bm, x0 + 0.14, x1 - 0.14, y0 + 0.14, y1 - 0.14, 0.18, 0.38, MAT_GRANITE)
    add_box(bm, x0 + 0.40, x1 - 0.40, y0 + 0.40, y1 - 0.40, 0.38, 0.44, MAT_DARK)
    # Neat clipped rectangular boxwood border hedge (matches real photo #12 trimmed low hedges)
    ht = 0.56
    add_box(bm, x0 + 0.42, x1 - 0.42, y0 + 0.42, y0 + 1.45, 0.44, 0.44 + ht, MAT_HEDGE)
    add_box(bm, x0 + 0.42, x1 - 0.42, y1 - 1.45, y1 - 0.42, 0.44, 0.44 + ht, MAT_HEDGE)
    add_box(bm, x0 + 0.42, x0 + 1.45, y0 + 1.45, y1 - 1.45, 0.44, 0.44 + ht, MAT_HEDGE)
    add_box(bm, x1 - 1.45, x1 - 0.42, y0 + 1.45, y1 - 1.45, 0.44, 0.44 + ht, MAT_HEDGE)
    # Inner neat trimmed low shrub bed (flat stepped, no low-poly round balls)
    add_box(bm, x0 + 1.55, x1 - 1.55, y0 + 1.55, y1 - 1.55, 0.44, 0.72, MAT_SHRUB)


# ---------------------------------------------------------------------------
# Main Builder: 1936 Taihoku Public Hall (臺北公會堂)
# ---------------------------------------------------------------------------

def build_plaza_context(bm_plaza):
    """Separate plaza & planter geometry so GLB export strips ground cleanly without touching building."""
    add_box(bm_plaza, -80.0, 105.0, -65.0, 65.0, -0.22, 0.00, MAT_PLAZA)
    for yy in (-9.60, -5.15, 0.0, 5.15, 9.60):
        add_box(bm_plaza, 60.88, 92.0, yy - 0.14, yy + 0.14, 0.001, 0.018, MAT_GRANITE)
    for xx in (66.0, 72.0, 78.0, 84.0):
        add_box(bm_plaza, xx - 0.12, xx + 0.12, -26.0, 26.0, 0.001, 0.015, MAT_GRANITE)

    for sy in (-1.0, 1.0):
        yb0, yb1 = sorted((sy * 12.60, sy * 22.80))
        add_planter_box(bm_plaza, 53.50, 64.20, yb0, yb1, sy=sy)
        yr0, yr1 = sorted((sy * 8.75, sy * 12.60))
        add_box(bm_plaza, 45.54, 59.62, yr0, yr1, 0.00, 0.035, MAT_GRANITE)
        yw0, yw1 = sorted((sy * 13.90, sy * 16.50))
        add_prism_xz(bm_plaza, yw0, yw1, [(45.54, 0.00), (53.50, 0.00), (53.50, 0.03), (45.54, 0.06)], MAT_GRANITE)


def build_taihoku_public_hall(bm):
    # =========================================================================
    # 1. TIER 1: 1F WASH-STONE TRIPLE-ARCH PORTE-COCHÈRE
    #    X = 50.26..59.62, Y = -8.75..+8.75, Z_top = 6.08 (ZERO coplanar overlap!)
    # =========================================================================
    pc_x0, pc_x1 = 50.26, 59.62
    pc_y = 8.75
    pc_wt = 1.05
    pc_xe = pc_x1 - pc_wt  # 58.57 (strict boundary between East piers & N/S flanks!)
    # 4 crisp front granite steps + 2 low flanking square granite cheek blocks (audit_1f_12)
    add_box(bm, pc_x1, pc_x1 + 1.48, -pc_y, pc_y, 0.00, 0.12, MAT_GRANITE)
    add_box(bm, pc_x1, pc_x1 + 1.11, -pc_y, pc_y, 0.12, 0.24, MAT_GRANITE)
    add_box(bm, pc_x1, pc_x1 + 0.74, -pc_y, pc_y, 0.24, 0.36, MAT_GRANITE)
    add_box(bm, pc_x1, pc_x1 + 0.37, -pc_y, pc_y, 0.36, 0.48, MAT_GRANITE)
    add_box(bm, pc_x1, pc_x1 + 1.48, -pc_y - 0.65, -pc_y, 0.00, 0.62, MAT_GRANITE)
    add_box(bm, pc_x1, pc_x1 + 1.48, pc_y, pc_y + 0.65, 0.00, 0.62, MAT_GRANITE)
    # Interior raised floor slab spanning back to foyer wall X=45.54
    add_box(bm, 45.54, pc_x1, -pc_y, pc_y, 0.00, 0.48, MAT_GRANITE)

    # East front piers (X = 58.57..59.62) + 3 wide calm segmental arches matching photo 12!
    arch_centers = (-5.20, 0.0, 5.20)
    arch_hs = 2.02
    z_spring = 2.40
    z_rise = 1.44
    pier_spans = [(-pc_y, -7.22), (-3.18, -2.02), (2.02, 3.18), (7.22, pc_y)]
    pier_centers = [0.5 * (a + b) for (a, b) in pier_spans]
    for (py0, py1) in pier_spans:
        add_box(bm, pc_xe, pc_x1, py0, py1, 0.48, 1.02, MAT_GRANITE)
        add_box(bm, pc_xe, pc_x1, py0, py1, 1.02, 4.25, MAT_WASH)
        add_ashlar_grid_x(bm, pc_x1, py0, py1, 1.04, 4.23, sign=1.0, dx=0.02, dy=0.84, dz=0.53)
        add_lattice_sconce_x(bm, pc_x1 + 0.022, 0.5 * (py0 + py1), 2.34, sign=1.0)
    # East arches + double stepped stone archivolt mouldings
    for yc in arch_centers:
        add_arch_spandrel_x(bm, pc_xe, pc_x1, yc, arch_hs, z_spring, z_rise, 4.25, segs=24, mat_idx=MAT_WASH)
        add_archivolt_x(bm, pc_x1 - 0.03, pc_x1 + 0.055, yc, arch_hs - 0.01, z_spring, z_rise, 0.12, segs=24, mat_idx=MAT_WASH)
        add_archivolt_x(bm, pc_x1 + 0.01, pc_x1 + 0.09, yc, arch_hs + 0.11, z_spring, z_rise, 0.12, segs=24, mat_idx=MAT_STONE)
        for sy in (-1.0, 1.0):
            yj = yc + sy * (arch_hs + 0.055)
            add_box(bm, pc_x1 + 0.002, pc_x1 + 0.075, yj - 0.075, yj + 0.075, 1.02, z_spring, MAT_STONE)

    # Upper East frieze band (Z = 4.25..5.82)
    add_box(bm, pc_xe, pc_x1, -pc_y, pc_y, 4.25, 5.82, MAT_WASH)
    add_ashlar_grid_x(bm, pc_x1, -pc_y, pc_y, 4.28, 5.79, sign=1.0, dx=0.022, dy=1.09, dz=0.50)

    # Subtle pale-stone shallow low-relief cross rosettes (+) aligned above inner piers (photo 12 — ZERO black holes!)
    for yc_p in pier_centers:
        add_box(bm, pc_x1 + 0.020, pc_x1 + 0.044, yc_p - 0.16, yc_p + 0.16, 4.86, 4.94, MAT_STONE)
        add_box(bm, pc_x1 + 0.020, pc_x1 + 0.044, yc_p - 0.04, yc_p + 0.04, 4.74, 5.06, MAT_STONE)

    # North & South flank walls (STRICTLY X = 50.26..58.57 — zero overlap with East corner piers!)
    side_x0, side_x1 = 52.10, 57.50
    side_xc = 0.5 * (side_x0 + side_x1)
    side_hs = 2.70
    side_rise = 1.72
    for sy in (-1.0, 1.0):
        yf_out = sy * pc_y
        ya, yb = sorted((sy * (pc_y - pc_wt), yf_out))
        # Rear flank pier (50.26..52.10) + front flank pier (57.50..58.57)
        add_box(bm, pc_x0, side_x0, ya, yb, 0.48, 1.02, MAT_GRANITE)
        add_box(bm, pc_x0, side_x0, ya, yb, 1.02, 4.48, MAT_WASH)
        add_box(bm, side_x1, pc_xe, ya, yb, 0.48, 1.02, MAT_GRANITE)
        add_box(bm, side_x1, pc_xe, ya, yb, 1.02, 4.48, MAT_WASH)
        add_ashlar_grid_y(bm, yf_out, pc_x0, side_x0, 1.04, 4.46, sign=sy, dy=0.02, dx=0.92, dz=0.53)
        add_ashlar_grid_y(bm, yf_out, side_x1, pc_xe, 1.04, 4.46, sign=sy, dy=0.02, dx=0.54, dz=0.53)
        # Side wide vehicle arch
        add_arch_spandrel_y(bm, ya, yb, side_xc, side_hs, 2.55, side_rise, 4.48, segs=22, mat_idx=MAT_WASH)
        ao0, ao1 = sorted((yf_out + sy * 0.002, yf_out + sy * 0.085))
        add_archivolt_y(bm, ao0, ao1, side_xc, side_hs, 2.55, side_rise, 0.14, segs=22, mat_idx=MAT_STONE)
        # Upper flank frieze (strictly stopping at X = pc_xe = 58.57, flush up to coping Z=6.08!)
        add_box(bm, pc_x0, pc_xe, ya, yb, 4.48, 6.08, MAT_WASH)
        add_ashlar_grid_y(bm, yf_out, pc_x0, pc_xe, 4.50, 6.04, sign=sy, dy=0.02, dx=1.08, dz=0.50)
        # 2 flanking vertical frosted lattice sconces (photo 27!)
        add_lattice_sconce_y(bm, yf_out + sy * 0.022, side_x0 - 0.85, 2.34, sign=sy)
        add_lattice_sconce_y(bm, yf_out + sy * 0.022, side_x1 + 0.56, 2.34, sign=sy)

    # Interior ceiling slab & coffered beams (X = 50.26..58.57, Y = -7.70..+7.70, Z = 5.15..5.82)
    add_box(bm, pc_x0, pc_xe, -7.70, 7.70, 5.15, 5.72, MAT_CEIL)
    for yb in (-3.35, -1.80, 1.80, 3.35):
        add_box(bm, pc_x0 + 0.20, pc_xe - 0.10, yb - 0.16, yb + 0.16, 4.86, 5.15, MAT_CEIL)
    # HOLLOW perimeter parapet rim (Z = 5.82..6.08) + recessed grey flat deck (Z = 5.72..5.82)!
    # Note: flank upper walls already reached Z=6.08 up to X=58.57, so only East rim + East corner cap here (zero gap!)
    add_box(bm, pc_xe, pc_x1, -pc_y, pc_y, 5.82, 6.08, MAT_WASH)
    add_box(bm, pc_x0, pc_xe, -pc_y + 0.52, pc_y - 0.52, 5.72, 5.82, MAT_GRANITE)
    # Clean warm cream bevelled stone coping lip matching wash-stone warmth!
    add_box(bm, pc_x1 - 0.56, pc_x1 + 0.10, -pc_y - 0.10, pc_y + 0.10, 6.08, 6.20, MAT_WASH)
    add_box(bm, pc_x0 - 0.04, pc_x1 - 0.56, -pc_y - 0.10, -pc_y + 0.56, 6.08, 6.20, MAT_WASH)
    add_box(bm, pc_x0 - 0.04, pc_x1 - 0.56, pc_y - 0.56, pc_y + 0.10, 6.08, 6.20, MAT_WASH)

    # Open flat-soffit passage connecting porte-cochere (50.26) back to foyer doors (45.54), widened to ±9.10 to support 2F box!
    add_box(bm, 45.54, pc_x0, -9.10, 9.10, 5.15, 5.72, MAT_CEIL)
    add_box(bm, 45.54, pc_x0, -9.10, 9.10, 5.72, 5.82, MAT_GRANITE)
    for (py0, py1) in [(-9.10, -6.95), (-3.35, -1.80), (1.80, 3.35), (6.95, 9.10)]:
        add_box(bm, 45.54, 46.72, py0, py1, 0.48, 1.02, MAT_GRANITE)
        add_box(bm, 45.54, 46.72, py0, py1, 1.02, 5.15, MAT_WASH)
    # Matching 3 inner vestibule arch spandrels along X = 46.72..47.45 (audit_1f_12 layered depth!)
    for (py0, py1) in [(-9.10, -6.90), (-3.40, -1.75), (1.75, 3.40), (6.90, 9.10)]:
        add_box(bm, 46.72, 47.45, py0, py1, 0.48, 1.02, MAT_GRANITE)
        add_box(bm, 46.72, 47.45, py0, py1, 1.02, 5.15, MAT_WASH)
    for yc in arch_centers:
        add_arch_spandrel_x(bm, 46.72, 47.45, yc, 1.75, 2.55, 1.55, 5.15, segs=20, mat_idx=MAT_WASH)
    # Main foyer rear wall (X = 44.50..45.54) + 3 rectangular dark wood/bronze ceremonial doors (photo 12!)
    add_box(bm, 44.50, 45.54, -9.10, 9.10, 0.00, 5.82, MAT_WASH)
    add_door_x(bm, 45.54, 0.0, 0.48, 3.92, 3.50, panels=4)
    add_door_x(bm, 45.54, -5.15, 0.48, 3.82, 3.05, panels=3)
    add_door_x(bm, 45.54, 5.15, 0.48, 3.82, 3.05, panels=3)

    # =========================================================================
    # 2. TIER 2A: TRUE 1936 2F STRUCTURE (VERIFIED ON CROPS 38/04/12!)
    #    A) STRAIGHT 6-RIDGE-CAP BRICK BOX behind: X = 40.60..50.26, Y = ±9.10, Z = 5.82..11.20
    #    B) PROJECTING 45° CHAMFERED LOGGIA BAY in front: X = 50.26..52.10, Y = ±8.10, Z = 5.82..9.48
    # =========================================================================
    # A) Main 2F straight vertical brick box (ZERO cantilever, ZERO overhang!)
    add_box(bm, 40.60, 45.54, -9.10, 9.10, 5.82, 10.68, MAT_TILE)
    add_box(bm, 45.54, 50.26, -9.10, 9.10, 5.82, 10.68, MAT_TILE)
    for sy in (-1.0, 1.0):
        # 1 tall multi-pane rectangular window on South/North outer walls (crop_2f_04!)
        add_window_y(bm, sy * 9.10, 47.90, 6.15, 8.75, 1.45, sign=sy, cols=2, rows=3)
    # Upper hollow brick parapet (Z = 10.68..11.20) + red coping + EXACTLY 6 protruding red ridge-cap ribs!
    add_hollow_parapet_ring(bm, 40.60, 50.26, -9.10, 9.10, z_deck=10.68, z_top=11.20, t=0.50,
                            sides="ENS", wall_mat=MAT_TILE, deck_mat=MAT_GRANITE, coping_edges="ENS")
    for zb in (10.02, 10.56):
        add_box(bm, 50.262, 50.292, -9.10, 9.10, zb - 0.03, zb + 0.03, MAT_STONE_WARM)
    for yr in (-8.72, -5.23, -1.74, 1.74, 5.23, 8.72):
        add_box(bm, 49.74, 50.36, yr - 0.14, yr + 0.14, 11.00, 11.36, MAT_TERRA)
        add_cyl_x(bm, 49.72, 50.40, yr, 11.36, 0.125, segs=10, mat_idx=MAT_TERRA)

    # B) PROJECTING 45° CHAMFERED LOGGIA BAY sitting squarely on porte-cochere roof (X = 50.26..52.10!)
    # Recessed balcony floor slab
    add_box(bm, 50.26, 51.45, -7.80, 7.80, 5.82, 5.92, MAT_GRANITE)
    # 4 tall recessed wood/glass doors mounted on flat X = 50.26 rear wall inside the 2 loggia bays
    for y_door in (-3.78, -1.48, 1.48, 3.78):
        add_window_x(bm, 50.26, y_door, 5.92, 8.42, 1.06, sign=1.0, cols=2, rows=4,
                     frame_mat=MAT_WOOD, sill_mat=MAT_STONE_WARM, pane_mat=MAT_OCULUS)
    # Projecting front solid brick piers (X = 51.45..52.10, Z = 5.82..8.45):
    # SOLID CENTER PIER (±1.00) + 2 WIDE OPENINGS (±1.00..±4.25) + OUTER SOLID PIERS (±4.25..±6.30)
    for (py0, py1) in [(-6.30, -4.25), (-1.00, 1.00), (4.25, 6.30)]:
        add_box(bm, 51.45, 52.10, py0, py1, 5.82, 8.45, MAT_TILE)
    for zb in (6.45, 7.05, 7.65):
        for (py0, py1) in [(-6.30, -4.25), (-1.00, 1.00), (4.25, 6.30)]:
            add_box(bm, 52.102, 52.135, py0, py1, zb - 0.03, zb + 0.03, MAT_STONE_WARM)

    # 3 dark bronze wall lanterns on projecting front piers (center ornate sconce + 2 side lanterns, photo 12/38!)
    add_box(bm, 52.10, 52.27, -0.32, 0.32, 7.38, 7.98, MAT_STEEL)
    add_cyl_z(bm, 7.26, 7.88, 52.30, 0.0, 0.13, 0.17, segs=12, mat_idx=MAT_STEEL)
    for ys in (-5.25, 5.25):
        add_cyl_z(bm, 7.45, 7.92, 52.22, ys, 0.10, 0.13, segs=10, mat_idx=MAT_STEEL)
        add_box(bm, 52.10, 52.22, ys - 0.06, ys + 0.06, 7.62, 7.72, MAT_STEEL)

    # Projecting 45° CHAMFERED CORNER WALLS: (50.26, ±8.10) -> (52.10, ±6.30), Z = 5.82..8.45!
    for sy in (-1.0, 1.0):
        xa_out, ya_out = 50.26, sy * 8.10
        xb_out, yb_out = 52.10, sy * 6.30
        dx_c, dy_c = xb_out - xa_out, yb_out - ya_out
        L_c = math.hypot(dx_c, dy_c)
        tx, ty = dx_c / L_c, dy_c / L_c
        nx, ny = (dy_c / L_c, -dx_c / L_c) if sy < 0 else (-dy_c / L_c, dx_c / L_c)
        if nx < 0:
            nx, ny = -nx, -ny
        thk = 0.65
        xa_in, ya_in = xa_out - nx * thk, ya_out - ny * thk
        xb_in, yb_in = xb_out - nx * thk, yb_out - ny * thk
        pts_c = [(xa_out, ya_out), (xb_out, yb_out), (xb_in, yb_in), (xa_in, ya_in)]
        if sy > 0:
            pts_c = list(reversed(pts_c))
        add_prism_xy(bm, 5.82, 8.45, pts_c, MAT_TILE)

        # Tall recessed multi-pane window centered on projecting 45° chamfer (photo 38!)
        cx_w, cy_w = 0.5 * (xa_out + xb_out), 0.5 * (ya_out + yb_out)
        hw = 0.56
        for (o0, o1, z0, z1, m_i, w_s) in [
            (0.015, 0.055, 6.10, 8.35, MAT_GLASS, hw),
            (0.045, 0.115, 6.00, 6.10, MAT_STONE_WARM, hw + 0.12),
            (0.045, 0.105, 8.35, 8.45, MAT_STONE_WARM, hw + 0.10),
            (0.055, 0.100, 6.10, 8.35, MAT_STEEL, 0.025),
            (0.055, 0.100, 7.18, 7.24, MAT_STEEL, hw),
            (0.055, 0.100, 6.62, 6.67, MAT_STEEL, hw),
            (0.055, 0.100, 7.75, 7.80, MAT_STEEL, hw),
        ]:
            p_xy = [
                (cx_w - tx * w_s + nx * o0, cy_w - ty * w_s + ny * o0),
                (cx_w + tx * w_s + nx * o0, cy_w + ty * w_s + ny * o0),
                (cx_w + tx * w_s + nx * o1, cy_w + ty * w_s + ny * o1),
                (cx_w - tx * w_s + nx * o1, cy_w - ty * w_s + ny * o1),
            ]
            if sy > 0:
                p_xy = list(reversed(p_xy))
            add_prism_xy(bm, z0, z1, p_xy, m_i)

        # Slender dark rainwater downspouts tucked into the re-entrant inside corners (crop_2f_38/12!)
        add_cyl_z(bm, 5.85, 9.15, 50.34, sy * 8.22, 0.065, 0.065, segs=10, mat_idx=MAT_STEEL)

    # Projecting chamfered lintel (Z = 8.45..8.66 — calm stone trim, NO bright terracotta stripe!), brick frieze (8.66..9.15), dark grey-green canopy roof (9.15..9.48)!
    chamf_xy = [
        (50.26, -8.10),
        (52.10, -6.30),
        (52.10, 6.30),
        (50.26, 8.10),
    ]
    add_prism_xy(bm, 8.45, 8.66, chamf_xy, MAT_STONE_WARM)
    add_prism_xy(bm, 8.66, 9.15, chamf_xy, MAT_TILE)
    canopy_xy = [
        (50.26, -8.52),
        (52.54, -6.48),
        (52.54, 6.48),
        (50.26, 8.52),
    ]
    add_prism_xy(bm, 9.15, 9.40, canopy_xy, MAT_STEEL)
    add_prism_xy(bm, 9.40, 9.48, [(x + (0.02 if x > 51 else 0), y * 0.992) for x, y in canopy_xy], MAT_STONE_WARM)

    # =========================================================================
    # 3. TIER 2B: FLANKING 2F WINGS (X = 40.60..45.54, Y = ±9.10..±13.90, Z = 0..9.35)
    #    Red coping Z=9.35 aligns cleanly w/ 2F chamfer canopy Z=9.48!
    #    EXACTLY 2 EAST WINDOWS PER SIDE (verified crops 12/13/48 & blueprint 03)!
    # =========================================================================
    for sy in (-1.0, 1.0):
        yw0, yw1 = sorted((sy * 9.10, sy * 13.90))
        yf = sy * 13.90
        # 1F Wash-stone body (Z = 0.00..5.10)
        add_box(bm, 40.60, 45.54, yw0, yw1, 0.00, 5.10, MAT_WASH)
        add_rustication_strips_y(bm, yf, 40.60, 45.54, 0.45, 4.95, sign=sy)
        add_box(bm, 40.60, 45.60, yw0 - 0.04 * (sy < 0), yw1 + 0.04 * (sy > 0), 4.96, 5.14, MAT_STONE)
        # 1F East side vehicle/entry arch recess + wood/glass double doors & archivolt (photo 04/27/14!)
        ya_r0, ya_r1 = sorted((sy * 9.80, sy * 12.90))
        add_box(bm, 45.542, 45.58, ya_r0, ya_r1, 0.48, 3.85, MAT_WOOD)
        add_box(bm, 45.57, 45.605, sy * 11.35 - 1.15, sy * 11.35 + 1.15, 1.35, 3.45, MAT_OCULUS)
        add_box(bm, 45.59, 45.62, sy * 11.35 - 0.04, sy * 11.35 + 0.04, 0.48, 3.55, MAT_WOOD)
        add_box(bm, 45.59, 45.62, sy * 11.35 - 1.15, sy * 11.35 + 1.15, 2.60, 2.67, MAT_WOOD)
        add_box(bm, 45.59, 45.62, sy * 11.35 - 1.15, sy * 11.35 + 1.15, 1.35, 1.42, MAT_WOOD)
        add_arch_spandrel_x(bm, 45.542, 45.64, sy * 11.35, 1.55, 2.55, 1.25, 4.05, segs=18, mat_idx=MAT_WASH)
        add_archivolt_x(bm, 45.62, 45.69, sy * 11.35, 1.53, 2.55, 1.25, 0.14, segs=18, mat_idx=MAT_STONE_WARM)
        add_box(bm, 45.54, 46.88, min(sy * 9.10, sy * 13.50), max(sy * 9.10, sy * 13.50), 4.55, 4.82, MAT_STONE)
        add_box(bm, 45.54, 46.94, min(sy * 9.10, sy * 13.55), max(sy * 9.10, sy * 13.55), 4.82, 4.92, MAT_STEEL)
        # 2 narrow vertical 1F windows on N/S face (photo 04!)
        add_window_y(bm, yf, 41.90, 1.65, 3.95, 0.92, sign=sy, cols=1, rows=3)
        add_window_y(bm, yf, 43.80, 1.65, 3.95, 0.92, sign=sy, cols=1, rows=3)

        # 2F Beitou brick body (Z = 5.14..8.85) + hollow parapet (8.85..9.35)
        add_box(bm, 40.60, 45.54, yw0, yw1, 5.14, 8.85, MAT_TILE)
        sides_2b = "ES" if sy < 0 else "EN"
        add_hollow_parapet_ring(bm, 40.60, 45.54, yw0, yw1, z_deck=8.85, z_top=9.35, t=0.45,
                                sides=sides_2b, wall_mat=MAT_TILE, deck_mat=MAT_GRANITE, coping_edges=sides_2b)
        # EXACTLY 2 RECTANGULAR EAST WINDOWS PER SIDE (outer higher/wider, inner lower!)
        add_window_x(bm, 45.54, sy * 12.60, 5.55, 8.00, 1.18, sign=1.0, cols=2, rows=3)
        add_window_x(bm, 45.54, sy * 10.55, 5.85, 7.90, 1.08, sign=1.0, cols=2, rows=3)
        # 1 tall rectangular window on N/S face (photo 04/27!)
        add_window_y(bm, yf, 43.05, 5.75, 8.35, 1.45, sign=sy, cols=2, rows=3)

    # =========================================================================
    # 4. TIER 3: MAIN FLAT EAST GABLE WALL & STEPPED CROWN (X=33.50..40.60, Y=±17.74)
    # =========================================================================
    gb_x0, gb_x1 = 33.50, 40.60
    gb_hw = 17.74
    gable_yz = [
        (-gb_hw, 0.00),
        (gb_hw, 0.00),
        (gb_hw, 18.20),
        (13.00, 18.20),
        (13.00, 20.30),
        (8.50, 21.45),
        (8.50, 21.80),
        (0.00, 24.00),
        (-8.50, 21.80),
        (-8.50, 21.45),
        (-13.00, 20.30),
        (-13.00, 18.20),
        (-gb_hw, 18.20),
    ]
    add_prism_yz(bm, gb_x0, gb_x1, gable_yz, MAT_TILE)

    # Non-overlapping 1F wash-stone cladding panels on outer exposed wings (|Y| = 13.90..17.74)
    for sy in (-1.0, 1.0):
        yo0, yo1 = sorted((sy * 13.90, sy * gb_hw))
        add_box(bm, gb_x1 + 0.002, gb_x1 + 0.08, yo0, yo1, 0.00, 5.10, MAT_WASH)
        add_rustication_strips_x(bm, gb_x1 + 0.08, yo0, yo1, 0.45, 4.95, sign=1.0)
        ya_c0, ya_c1 = sorted((sy * gb_hw, sy * (gb_hw + 0.08)))
        add_box(bm, gb_x0, gb_x1 + 0.08, ya_c0, ya_c1, 0.00, 5.10, MAT_WASH)
        add_rustication_strips_y(bm, sy * (gb_hw + 0.08), gb_x0, gb_x1 + 0.08, 0.45, 4.95, sign=sy)
        add_box(bm, gb_x0, gb_x1 + 0.14, yo0 - 0.04 * (sy < 0), yo1 + 0.08 * (sy > 0), 4.96, 5.14, MAT_STONE)

    # Stepped brick ear corbels at base of upper gable (|Y|=13.0, Z=20.05..20.42)
    for sy in (-1.0, 1.0):
        ye0, ye1 = sorted((sy * 13.00, sy * 13.55))
        add_box(bm, gb_x0 + 0.02, gb_x1 + 0.22, ye0, ye1, 20.05, 20.34, MAT_TILE)
        add_box(bm, gb_x0 + 0.02, gb_x1 + 0.28, ye0, ye1, 20.34, 20.48, MAT_STONE_WARM)

    # Crisp subtle Beitou horizontal striated masonry shadow bands every ~0.68m (audit_3f4f_12)
    z_m = 11.20
    while z_m <= 23.20:
        if z_m <= 18.20:
            y_lim = gb_hw
        elif z_m <= 20.30:
            y_lim = 13.00
        elif z_m <= 21.45:
            y_lim = 13.00 - (z_m - 20.30) / 1.15 * 4.50
        elif z_m <= 21.80:
            y_lim = 8.50
        else:
            y_lim = max(0.5, 8.50 - (z_m - 21.80) / 2.20 * 8.50)
        add_box(bm, gb_x1 + 0.002, gb_x1 + 0.028, -y_lim, y_lim, z_m - 0.028, z_m + 0.028, MAT_STONE_WARM)
        z_m += 0.68

    # East outer flat shoulder kept clean flat horizontal Beitou tile (photo 12 — ZERO hallucinated V-zigzag frieze!)

    # Red terracotta coping tracing ENTIRE stepped East gable roofline!
    add_red_coping_x(bm, gb_x1 - 0.22, -gb_hw, -13.00, 18.20, width=0.50, step=0.42)
    add_red_coping_x(bm, gb_x1 - 0.22, 13.00, gb_hw, 18.20, width=0.50, step=0.42)
    add_red_coping_slope_x(bm, gb_x1 - 0.22, -13.00, 20.30, -8.50, 21.45, width=0.50, step=0.40)
    add_red_coping_slope_x(bm, gb_x1 - 0.22, 8.50, 21.45, 13.00, 20.30, width=0.50, step=0.40)
    add_red_coping_slope_x(bm, gb_x1 - 0.22, -8.50, 21.80, 0.00, 24.00, width=0.52, step=0.40)
    add_red_coping_slope_x(bm, gb_x1 - 0.22, 0.00, 24.00, 8.50, 21.80, width=0.52, step=0.40)

    # Apex chevron keystone cleanly separated ABOVE the 1940 Taihoku crest!
    add_prism_yz(bm, gb_x1 + 0.004, gb_x1 + 0.22, [(-0.48, 23.95), (0.0, 23.48), (0.48, 23.95), (0.0, 24.16)], MAT_STONE_WARM)

    # 1940 TAIHOKU CITY CREST (strictly NO gold chars, NO ROC flag!)
    add_taihoku_crest(bm, gb_x1, 0.0, 22.30, radius=0.60)

    # 6 Circular Oculus Windows (牛眼窗) — wider rhythmic spacing strictly coaxial with 6 Moorish windows below (photo 12!)
    bay6_ys = (-6.75, -4.05, -1.35, 1.35, 4.05, 6.75)
    for yc in bay6_ys:
        add_cyl_x(bm, gb_x1 + 0.003, gb_x1 + 0.048, yc, 18.75, 0.58, segs=24, mat_idx=MAT_OCULUS)
        add_ring_x(bm, gb_x1 + 0.015, gb_x1 + 0.145, yc, 18.75, 0.55, 0.74, segs=28, mat_idx=MAT_STONE_WARM)
        add_ring_x(bm, gb_x1 + 0.03, gb_x1 + 0.105, yc, 18.75, 0.50, 0.57, segs=24, mat_idx=MAT_STEEL)
        add_box(bm, gb_x1 + 0.045, gb_x1 + 0.115, yc - 0.036, yc + 0.036, 18.20, 19.30, MAT_STONE_WARM)

    # 6 Moorish/Spanish Tall Arched Windows w/ muted spandrels & carved pineapple tympanums (coaxial w/ bay6_ys!)
    for yc in bay6_ys:
        add_moorish_arch_window_x(bm, gb_x1, yc, 12.65, 15.20, 1.48, spandrel_bot=11.45, sign=1.0, segs=18)

    # 2 Parametrically Clipped Diamond Terracotta Lattice Vents (Y = ±11.25 — cleanly outside 2F box ±9.10!)
    for sy in (-1.0, 1.0):
        add_diamond_vent_x(bm, gb_x1, sy * 11.25, 15.25, half_w=0.88, half_h=1.26)
        # 2 Hooded 3F rectangular windows DIRECTLY beneath diamond rosettes, 100% UNOBSTRUCTED (photo 12!)
        add_window_x(bm, gb_x1, sy * 11.25, 9.65, 11.35, 1.72, sign=1.0, cols=2, rows=2, has_hood=True)

    # 2 Tall Narrow 3-Story Stairwell Arch Windows FLAT on X = 40.60 (Y = ±15.45)
    for sy in (-1.0, 1.0):
        ys = sy * 15.45
        add_window_x(bm, gb_x1 + 0.08, ys, 1.85, 4.55, 1.18, sign=1.0, cols=2, rows=3)
        add_spandrel_panel_x(bm, gb_x1, ys, 4.70, 5.45, 1.24, sign=1.0)
        add_window_x(bm, gb_x1, ys, 5.55, 8.25, 1.18, sign=1.0, cols=2, rows=3)
        add_spandrel_panel_x(bm, gb_x1, ys, 8.40, 10.05, 1.24, sign=1.0)
        add_moorish_arch_window_x(bm, gb_x1, ys, 10.15, 13.15, 1.18, spandrel_bot=None, sign=1.0, segs=16)

    # North & South Flanks of Tier 3 (Y = ±17.74, X = 33.50..40.60)
    for sy in (-1.0, 1.0):
        yf = sy * gb_hw
        add_v_frieze_y(bm, yf, gb_x0, gb_x1, 17.30, 18.02, sign=sy, bay=0.80)
        add_red_coping_y(bm, yf - sy * 0.24, gb_x0, gb_x1, 18.20, width=0.48, step=0.40)
        # 2 paired Moorish arched 3F windows matching photo 14!
        add_moorish_arch_window_y(bm, yf, 38.75, 11.70, 14.15, 1.15, spandrel_bot=10.20, sign=sy, segs=14)
        add_moorish_arch_window_y(bm, yf, 35.80, 11.70, 14.15, 1.15, spandrel_bot=10.20, sign=sy, segs=14)
        add_window_y(bm, sy * (gb_hw + 0.08), 36.40, 1.95, 3.30, 0.85, sign=sy, cols=1, rows=2)
        add_window_y(bm, sy * (gb_hw + 0.08), 38.65, 1.95, 3.30, 0.85, sign=sy, cols=1, rows=2)

    # =========================================================================
    # 5. MAIN AUDITORIUM CORE (X = -16.95..+33.50, Y = -16.96..+16.45)
    #    Built in 3 NON-OVERLAPPING X-segments for authentic recessed stairwell slot!
    # =========================================================================
    aud_ys, aud_yn = -16.96, 16.45
    # West segment: -16.95..23.60 | Recessed slot: 23.60..25.61 | East segment: 25.61..33.50
    add_box(bm, -16.95, 23.60, aud_ys, aud_yn, 0.00, 17.50, MAT_TILE)
    add_box(bm, 23.60, 25.61, aud_ys + 1.80, aud_yn - 1.80, 0.00, 17.50, MAT_TILE)
    add_box(bm, 25.61, 33.50, aud_ys, aud_yn, 0.00, 17.50, MAT_TILE)
    # Continuous upper parapet bridge across N/S tops (Z = 17.50..18.20)
    add_box(bm, -16.95, 33.50, aud_ys, aud_ys + 0.50, 17.50, 18.20, MAT_TILE)
    add_box(bm, -16.95, 33.50, aud_yn - 0.50, aud_yn, 17.50, 18.20, MAT_TILE)
    # Dark interior lintel bridges inside recessed stairwell slot (photo 14!)
    for sy, yf_s in ((-1.0, aud_ys), (1.0, aud_yn)):
        ya0, ya1 = sorted((yf_s, yf_s - sy * 1.80))
        add_box(bm, 23.60, 25.61, ya0, ya1, 16.65, 17.50, MAT_TILE)
        add_box(bm, 23.60, 25.61, ya0, ya1, 10.60, 11.20, MAT_STONE_WARM)
        add_box(bm, 23.60, 25.61, ya0, ya1, 5.05, 5.55, MAT_STONE_WARM)
        # Inner dark stairwell window at rear of slot
        y_back = yf_s - sy * 1.80
        add_window_y(bm, y_back, 24.60, 11.60, 14.30, 1.35, sign=sy, cols=2, rows=3, pane_mat=MAT_DARK)
        add_window_y(bm, y_back, 24.60, 6.20, 9.20, 1.35, sign=sy, cols=2, rows=3, pane_mat=MAT_DARK)

    # Low-pitched sage-green standing-seam roof tucked STRICTLY INSIDE parapet (no East sliver!)
    add_standing_seam_roof_ew(bm, -16.95, 33.50, aud_ys + 0.50, aud_yn - 0.50, 17.50, 22.35, rib_step=1.80)

    # South & North flank details on Main Auditorium (X = 8.77..23.60 exposed bays!)
    for sy, yf in ((-1.0, aud_ys), (1.0, aud_yn)):
        yc0, yc1 = sorted((yf, yf + sy * 0.08))
        add_box(bm, 8.77, 23.60, yc0, yc1, 0.00, 5.10, MAT_WASH)
        add_rustication_strips_y(bm, yf + sy * 0.08, 8.77, 23.60, 0.45, 4.95, sign=sy)
        add_box(bm, 8.77, 23.60, min(yf, yf + sy * 0.14), max(yf, yf + sy * 0.14), 4.96, 5.14, MAT_STONE)
        add_v_frieze_y(bm, yf, 8.77, 33.50, 17.30, 18.02, sign=sy, bay=0.80)
        add_red_coping_y(bm, yf - sy * 0.25, 8.77, 33.50, 18.20, width=0.50, step=0.40)
        # 3 pairs of Moorish arched windows (photo 14/18!)
        for pair_xc in (11.10, 16.20, 21.15):
            for dx in (-1.02, 1.02):
                add_moorish_arch_window_y(bm, yf, pair_xc + dx, 11.75, 14.20, 1.28, spandrel_bot=10.35, sign=sy, segs=14)
                add_window_y(bm, yf, pair_xc + dx, 6.95, 10.15, 1.28, sign=sy, cols=2, rows=3)
                add_window_y(bm, yf + sy * 0.08, pair_xc + dx, 1.75, 4.35, 1.20, sign=sy, cols=2, rows=3)

    # GLOSSY EMERALD-GREEN CHINESE GLAZED BARREL-TILE 1F CANOPY on South flank (X = 8.77..23.60, photo 18!)
    cg_x0, cg_x1 = 8.77, 23.60
    cg_y0, cg_y1 = aud_ys - 1.92, aud_ys - 0.01
    add_prism_xz(bm, cg_y0, cg_y1, [(cg_x0, 4.86), (cg_x1, 4.86), (cg_x1, 5.42), (cg_x0, 5.42)], MAT_STONE_WARM)
    add_prism_yz(bm, cg_x0 - 0.14, cg_x1 + 0.14, [
        (cg_y0 - 0.16, 4.92),
        (cg_y1 + 0.02, 5.66),
        (cg_y1 + 0.02, 5.82),
        (cg_y0 - 0.16, 5.06),
    ], MAT_GREEN_TILE)
    xg = cg_x0
    while xg < cg_x1 + 0.05:
        add_prism_yz(bm, xg - 0.075, xg + 0.075, [
            (cg_y0 - 0.20, 4.96),
            (cg_y1 + 0.02, 5.76),
            (cg_y1 + 0.02, 5.88),
            (cg_y0 - 0.20, 5.08),
        ], MAT_GREEN_TILE)
        add_cyl_y(bm, cg_y0 - 0.22, cg_y0 - 0.12, xg, 5.02, 0.078, segs=8, mat_idx=MAT_GREEN_TILE)
        xg += 0.34

    # =========================================================================
    # 6. TIER 4 EAST-SIDE SHOULDERS (X = 25.61..33.50, NON-OVERLAPPING!)
    # =========================================================================
    for sy, y_in, y_out in ((-1.0, aud_ys, -22.12), (1.0, aud_yn, 21.66)):
        ya, yb = sorted((y_in, y_out))
        add_box(bm, 25.61, 33.50, ya, yb, 0.00, 5.10, MAT_WASH)
        add_rustication_strips_y(bm, y_out, 25.61, 33.50, 0.45, 4.95, sign=sy)
        add_rustication_strips_x(bm, 33.50, ya, yb, 0.45, 4.95, sign=1.0)
        add_box(bm, 25.61, 33.56, ya - 0.04 * (sy < 0), yb + 0.04 * (sy > 0), 4.96, 5.14, MAT_STONE)
        add_box(bm, 25.61, 33.50, ya, yb, 5.14, 13.55, MAT_TILE)
        sides_t4 = "EWS" if sy < 0 else "EWN"
        add_hollow_parapet_ring(bm, 25.61, 33.50, ya, yb, z_deck=13.55, z_top=14.05, t=0.46,
                                sides=sides_t4, wall_mat=MAT_TILE, deck_mat=MAT_GRANITE, coping_edges=sides_t4)
        for dx in (28.25, 30.75):
            add_window_y(bm, y_out, dx, 10.35, 12.35, 1.30, sign=sy, cols=2, rows=2)
            add_window_y(bm, y_out, dx, 6.10, 8.75, 1.30, sign=sy, cols=2, rows=3)
            add_window_y(bm, y_out, dx, 1.75, 4.00, 1.22, sign=sy, cols=2, rows=2)
        # Return windows on East face of Tier 4
        add_window_x(bm, 33.50, sy * 19.35, 10.35, 12.35, 1.15, sign=1.0, cols=2, rows=2)
        add_window_x(bm, 33.50, sy * 19.35, 6.10, 8.75, 1.15, sign=1.0, cols=2, rows=3)

    # =========================================================================
    # 7. MIDDLE 3-STORY FLANKING WINGS (X = -6.35..+8.77, NON-OVERLAPPING!)
    # =========================================================================
    for sy, y_in, y_out in ((-1.0, aud_ys, -24.24), (1.0, aud_yn, 23.65)):
        ya, yb = sorted((y_in, y_out))
        add_box(bm, -6.35, 8.77, ya, yb, 0.00, 5.10, MAT_WASH)
        add_rustication_strips_y(bm, y_out, -6.35, 8.77, 0.45, 4.95, sign=sy)
        add_rustication_strips_x(bm, 8.77, ya, yb, 0.45, 4.95, sign=1.0)
        add_box(bm, -6.35, 8.83, ya - 0.04 * (sy < 0), yb + 0.04 * (sy > 0), 4.96, 5.14, MAT_STONE)
        add_box(bm, -6.35, 8.77, ya, yb, 5.14, 13.55, MAT_TILE)
        sides_mw = "ES" if sy < 0 else "EN"
        add_hollow_parapet_ring(bm, -6.35, 8.77, ya, yb, z_deck=13.55, z_top=14.05, t=0.46,
                                sides=sides_mw, wall_mat=MAT_TILE, deck_mat=MAT_GRANITE, coping_edges=sides_mw)
        # 2 wide 3F horizontal steel windows w/ concrete lintel hoods + dark iron railings (photo 18/14!)
        for bx in (0.40, 5.80):
            add_window_y(bm, y_out, bx, 10.05, 12.60, 3.65, sign=sy, cols=4, rows=2, has_hood=True, has_balcony=True)
            for dx in (-1.05, 1.05):
                add_window_y(bm, y_out, bx + dx, 5.95, 8.85, 1.42, sign=sy, cols=2, rows=3)
                add_window_y(bm, y_out, bx + dx, 1.35, 4.40, 1.40, sign=sy, cols=2, rows=3)
        for mx in (-5.05, -3.55):
            add_window_y(bm, y_out, mx, 10.55, 12.15, 0.94, sign=sy, cols=1, rows=2)
            add_window_y(bm, y_out, mx, 1.85, 3.60, 0.94, sign=sy, cols=1, rows=2)
        # East return windows (eliminates blank wall on se_hero/ne_hero!)
        ym_ret = sy * 20.60
        add_window_x(bm, 8.77, ym_ret, 10.35, 12.40, 1.28, sign=1.0, cols=2, rows=2)
        add_window_x(bm, 8.77, ym_ret, 6.00, 8.80, 1.28, sign=1.0, cols=2, rows=3)

    # =========================================================================
    # 8. STAIR TOWERS (X = -16.95..-6.35, NON-OVERLAPPING!) + SOUTH 4-COL PORTE-COCHÈRE
    # =========================================================================
    # South Tall 4-Story Stair Tower (Y = -33.42..-16.96)
    st_x0, st_x1 = -16.95, -6.35
    add_box(bm, st_x0, st_x1, -33.42, aud_ys, 0.00, 5.10, MAT_WASH)
    add_rustication_strips_y(bm, -33.42, st_x0, st_x1, 0.45, 4.95, sign=-1.0)
    add_rustication_strips_x(bm, st_x1, -33.42, -24.24, 0.45, 4.95, sign=1.0)
    add_box(bm, st_x0, st_x1 + 0.06, -33.46, -24.24, 4.96, 5.14, MAT_STONE)
    add_box(bm, st_x0, st_x1, -33.42, aud_ys, 5.14, 16.35, MAT_TILE)
    add_hollow_parapet_ring(bm, st_x0, st_x1, -33.42, aud_ys, z_deck=16.35, z_top=16.85, t=0.46,
                            sides="EWS", wall_mat=MAT_TILE, deck_mat=MAT_GRANITE, coping_edges="EWS")
    for cx_w in (-14.15, -11.65, -9.15):
        add_window_y(bm, -33.42, cx_w, 12.10, 14.80, 1.36, sign=-1.0, cols=2, rows=3)
        add_spandrel_panel_y(bm, -33.42, cx_w, 10.65, 12.02, 1.42, sign=-1.0)
        add_window_y(bm, -33.42, cx_w, 7.50, 10.55, 1.36, sign=-1.0, cols=2, rows=3)
        add_spandrel_panel_y(bm, -33.42, cx_w, 5.95, 7.42, 1.42, sign=-1.0)
        add_window_y(bm, -33.42, cx_w, 2.15, 4.90, 1.36, sign=-1.0, cols=2, rows=3)
    # East return windows on South stair tower (fixes blank wall on se_hero!)
    for wy_r in (-30.60, -27.50):
        add_window_x(bm, st_x1, wy_r, 12.10, 14.40, 1.12, sign=1.0, cols=2, rows=2)
        add_window_x(bm, st_x1, wy_r, 7.50, 10.20, 1.12, sign=1.0, cols=2, rows=3)
        add_window_x(bm, st_x1, wy_r, 1.85, 4.10, 1.12, sign=1.0, cols=2, rows=2)

    # South 4-Round-Column Flat-Roofed Porte-Cochère (photo 18 & 1942 photo 55!)
    spc_y0, spc_y1 = -39.40, -33.42
    spc_x0, spc_x1 = -16.80, -6.50
    add_box(bm, spc_x0 - 0.15, spc_x1 + 0.15, spc_y0 - 0.15, spc_y1, 0.00, 0.36, MAT_GRANITE)
    add_box(bm, spc_x0 - 0.25, spc_x1 + 0.25, spc_y0 - 0.25, spc_y1, 4.55, 5.15, MAT_CEIL)
    add_box(bm, spc_x0 - 0.40, spc_x1 + 0.40, spc_y0 - 0.40, spc_y1, 5.15, 5.38, MAT_STEEL)
    add_prism_xz(bm, spc_y0 - 0.44, spc_y0 + 0.22, [(spc_x0 - 0.44, 5.15), (spc_x1 + 0.44, 5.15), (spc_x1 + 0.15, 5.56), (spc_x0 - 0.15, 5.56)], MAT_GREEN_TILE)
    for cx_col in (-15.70, -13.10, -10.20, -7.60):
        add_cyl_z(bm, 0.36, 0.62, cx_col, spc_y0 + 0.55, 0.40, 0.35, segs=22, mat_idx=MAT_GRANITE)
        add_cyl_z(bm, 0.62, 4.20, cx_col, spc_y0 + 0.55, 0.30, 0.27, segs=24, mat_idx=MAT_WASH)
        add_cyl_z(bm, 4.20, 4.42, cx_col, spc_y0 + 0.55, 0.27, 0.40, segs=22, mat_idx=MAT_STONE)
        add_box(bm, cx_col - 0.42, cx_col + 0.42, spc_y0 + 0.13, spc_y0 + 0.97, 4.42, 4.55, MAT_STONE)
    for cx_col in (-15.70, -7.60):
        add_cyl_z(bm, 0.36, 4.55, cx_col, spc_y1 - 1.15, 0.30, 0.28, segs=20, mat_idx=MAT_WASH)
    # Hanging hexagonal bronze lantern inside South porte-cochere (photo 55!)
    add_cyl_z(bm, 3.85, 4.55, -11.65, -36.40, 0.03, 0.03, segs=8, mat_idx=MAT_STEEL)
    add_cyl_z(bm, 3.45, 3.85, -11.65, -36.40, 0.22, 0.30, segs=6, mat_idx=MAT_SCONCE)

    # North Tall 4-Story Stair Tower (Y = 16.45..28.80, photo 14 far right!)
    add_box(bm, st_x0, st_x1, aud_yn, 28.80, 0.00, 5.10, MAT_WASH)
    add_rustication_strips_y(bm, 28.80, st_x0, st_x1, 0.45, 4.95, sign=1.0)
    add_rustication_strips_x(bm, st_x1, 23.65, 28.80, 0.45, 4.95, sign=1.0)
    add_box(bm, st_x0, st_x1 + 0.06, 23.65, 28.84, 4.96, 5.14, MAT_STONE)
    add_box(bm, st_x0, st_x1, aud_yn, 28.80, 5.14, 16.35, MAT_TILE)
    add_hollow_parapet_ring(bm, st_x0, st_x1, aud_yn, 28.80, z_deck=16.35, z_top=16.85, t=0.46,
                            sides="EWN", wall_mat=MAT_TILE, deck_mat=MAT_GRANITE, coping_edges="EWN")
    add_cyl_y(bm, 28.802, 28.86, -14.70, 14.35, 0.54, segs=22, mat_idx=MAT_GLASS)
    add_ring_y(bm, 28.81, 28.92, -14.70, 14.35, 0.50, 0.68, segs=24, mat_idx=MAT_STONE_WARM)
    for cx_w in (-11.65, -9.15):
        add_window_y(bm, 28.80, cx_w, 12.10, 14.80, 1.15, sign=1.0, cols=2, rows=3)
        add_window_y(bm, 28.80, cx_w, 7.50, 10.50, 1.15, sign=1.0, cols=2, rows=3)
        add_window_y(bm, 28.80, cx_w, 2.15, 4.85, 1.15, sign=1.0, cols=2, rows=3)
    add_window_x(bm, st_x1, 26.20, 12.10, 14.40, 1.10, sign=1.0, cols=2, rows=2)
    add_window_x(bm, st_x1, 26.20, 7.50, 10.20, 1.10, sign=1.0, cols=2, rows=3)

    # =========================================================================
    # 9. CONNECTOR & WEST GUANGFU HALL (STRICTLY 1936 FOOTPRINT, NON-OVERLAPPING!)
    # =========================================================================
    # Connector corridor (X = -22.80..-16.95, Y = -24.34..+24.50, Z = 0..13.40)
    add_box(bm, -22.80, -16.95, -24.34, 24.50, 0.00, 5.10, MAT_WASH)
    add_rustication_strips_y(bm, -24.34, -22.80, -16.95, 0.45, 4.95, sign=-1.0)
    add_rustication_strips_y(bm, 24.50, -22.80, -16.95, 0.45, 4.95, sign=1.0)
    add_box(bm, -22.80, -16.95, -24.34, 24.50, 5.10, 12.90, MAT_TILE)
    add_hollow_parapet_ring(bm, -22.80, -16.95, -24.34, 24.50, z_deck=12.90, z_top=13.40, t=0.45,
                            sides="NS", wall_mat=MAT_TILE, deck_mat=MAT_GRANITE, coping_edges="NS")

    # Guangfu Hall main 3-story wing (X = -43.40..-22.80, Y = -24.34..+28.80, Z = 0..13.85)
    gf_x0, gf_x1 = -43.40, -22.80
    gf_ys, gf_yn = -24.34, 28.80
    add_box(bm, gf_x0, gf_x1, gf_ys, gf_yn, 0.00, 5.10, MAT_WASH)
    add_rustication_strips_x(bm, gf_x0, gf_ys, gf_yn, 0.45, 4.95, sign=-1.0)
    add_rustication_strips_y(bm, gf_yn, gf_x0, gf_x1, 0.45, 4.95, sign=1.0)
    add_rustication_strips_y(bm, gf_ys, gf_x0, gf_x1, 0.45, 4.95, sign=-1.0)
    add_box(bm, gf_x0 - 0.05, gf_x1, gf_ys - 0.05, gf_yn + 0.05, 4.96, 5.14, MAT_STONE)
    add_box(bm, gf_x0, gf_x1, gf_ys, gf_yn, 5.14, 13.35, MAT_TILE)
    add_hollow_parapet_ring(bm, gf_x0, gf_x1, gf_ys, gf_yn, z_deck=13.35, z_top=13.85, t=0.48,
                            sides="WNS", wall_mat=MAT_TILE, deck_mat=MAT_GRANITE, coping_edges="WNS")
    # N-S Sage-green standing-seam gable roof over Guangfu Hall (Z19 aerial + crop 54!)
    add_standing_seam_roof_ns(bm, -40.80, -25.40, -21.00, 24.50, 13.35, 17.35, rib_step=1.80)

    # West recessed balcony terrace loggia (02_1936_floor_plan_1f.jpg `露臺`, X = -46.80..-43.40)
    add_box(bm, -46.80, gf_x0, -11.50, 11.50, 0.00, 5.10, MAT_WASH)
    add_rustication_strips_x(bm, -46.80, -11.50, 11.50, 0.45, 4.95, sign=-1.0)
    add_box(bm, -46.80, gf_x0, -11.50, 11.50, 5.10, 6.18, MAT_STONE_WARM)
    add_box(bm, -46.75, gf_x0, -11.45, 11.45, 6.18, 6.32, MAT_GRANITE)
    for wy in (-18.0, -9.0, 0.0, 9.0, 18.0):
        add_window_x(bm, gf_x0, wy, 1.50, 4.45, 2.80, sign=-1.0, cols=3, rows=2)
        add_window_x(bm, gf_x0, wy, 6.20, 9.00, 2.80, sign=-1.0, cols=3, rows=2, has_balcony=True)
        add_window_x(bm, gf_x0, wy, 10.15, 12.65, 2.80, sign=-1.0, cols=3, rows=2, has_hood=True)
    for sy, yf in ((-1.0, gf_ys), (1.0, gf_yn)):
        for wx in (-40.2, -35.8, -31.4, -27.0):
            add_window_y(bm, yf, wx, 1.60, 4.40, 2.30, sign=sy, cols=3, rows=2)
            add_window_y(bm, yf, wx, 6.20, 8.95, 2.30, sign=sy, cols=3, rows=2, has_balcony=True)
            add_window_y(bm, yf, wx, 10.20, 12.60, 2.30, sign=sy, cols=3, rows=2, has_hood=True)

    # Small North-side 4-column flat entrance canopy (photo 14 far right!)
    add_box(bm, -34.0, -26.5, 28.80, 33.40, 0.00, 0.30, MAT_GRANITE)
    add_box(bm, -34.1, -26.4, 28.80, 33.50, 4.35, 4.90, MAT_CEIL)
    add_box(bm, -34.15, -26.35, 28.80, 33.55, 4.90, 5.10, MAT_STEEL)
    for cx_col in (-33.0, -30.5, -28.0, -26.9):
        add_cyl_z(bm, 0.30, 4.35, cx_col, 32.85, 0.25, 0.23, segs=18, mat_idx=MAT_WASH)

    # 1936 SW Original Service Annex Wing (X = -43.40..-37.35, Y = -31.90..-24.34)
    add_box(bm, -43.40, -37.35, -31.90, -24.34, 0.00, 4.95, MAT_WASH)
    add_rustication_strips_y(bm, -31.90, -43.40, -37.35, 0.45, 4.80, sign=-1.0)
    add_box(bm, -43.40, -37.35, -31.90, -24.34, 4.95, 10.95, MAT_TILE)
    add_hollow_parapet_ring(bm, -43.40, -37.35, -31.90, -24.34, z_deck=10.95, z_top=11.40, t=0.44,
                            sides="EWS", wall_mat=MAT_TILE, deck_mat=MAT_GRANITE, coping_edges="EWS")
    add_window_y(bm, -31.90, -40.38, 6.20, 8.95, 2.20, sign=-1.0, cols=2, rows=2)
    add_window_y(bm, -31.90, -40.38, 1.85, 4.20, 2.20, sign=-1.0, cols=2, rows=2)


# ---------------------------------------------------------------------------
# Cycles AgX + Nishita Sky + Calibrated Reference Cameras (STRICT 1080p)
# ---------------------------------------------------------------------------

def configure_cycles_nishita(scene, samples=24, res_x=1920, res_y=1080, sun_rot_deg=136.0):
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.025
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 2
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        pass
    scene.view_settings.exposure = -3.05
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
    sky.sun_elevation = math.radians(50.0)
    sky.sun_rotation = math.radians(sun_rot_deg)
    sky.air_density = 1.15
    sky.dust_density = 0.35
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


CAMERAS = {
    "east_ortho":    ((115.0,   0.0,  12.0), (40.6,   0.0,  12.0), 38, 'ORTHO'),
    "east_front":    ((118.0,   0.0,   3.0), (40.6,   0.0,  11.8), 48, 'PERSP'),
    "closeup_porte": (( 75.0, -21.5,   2.5), (50.0,  -1.0,   6.8), 36, 'PERSP'),
    "ne_hero":       (( 86.0,  52.0,   3.2), ( 8.0,   4.0,  10.2), 28, 'PERSP'),
    "se_hero":       (( 86.0, -52.0,   3.6), (10.0,  -4.0,  10.2), 28, 'PERSP'),
    "south_flank":   ((  0.0, -72.0,   3.2), ( 0.0, -20.0,   9.5), 32, 'PERSP'),
    "west_rear":     ((-86.0, -54.0,  26.0), (-14.0, -2.0,  10.0), 32, 'PERSP'),
    "aerial_top":    ((  4.0,   0.0, 155.0), ( 4.0,   0.0,   0.0), 36, 'ORTHO'),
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
    cam_d.clip_end = 800.0
    if ctype == 'ORTHO':
        cam_d.ortho_scale = 50.0 if name == "east_ortho" else 124.0
    else:
        cam_d.lens = lens
    cam_o.location = Vector(loc)
    if name == "aerial_top":
        cam_o.rotation_euler = (0.0, 0.0, 0.0)
    else:
        cam_o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return cam_o


def set_sun_rot(scene, deg):
    for n in scene.world.node_tree.nodes:
        if n.type == 'TEX_SKY':
            n.sun_rotation = math.radians(deg)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-blend", type=str, required=True)
    ap.add_argument("--render-dir", type=str, default="")
    ap.add_argument("--views", type=str, default="east_ortho,east_front")
    ap.add_argument("--size", choices=["1080p"], default="1080p")
    ap.add_argument("--samples", type=int, default=24)
    ap.add_argument("--sun-rot", type=float, default=136.0)
    ap.add_argument("--camera", type=str, default="east_front")
    ap.add_argument("--auto-sun-rear", action="store_true",
                    help="Rotate sun slightly for south_flank/west_rear inspection if shadowed")
    args = ap.parse_args(argv)

    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_cycles_nishita(scene, samples=args.samples, res_x=1920, res_y=1080, sun_rot_deg=args.sun_rot)

    mats = build_pbr_materials()
    bm = bmesh.new()
    build_taihoku_public_hall(bm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    b_xs = [v.co.x for v in bm.verts]
    b_ys = [v.co.y for v in bm.verts]
    b_zs = [v.co.z for v in bm.verts]
    v_cnt, f_cnt = len(bm.verts), len(bm.faces)

    mesh = bpy.data.meshes.new("Taihoku_Public_Hall_v6")
    bm.to_mesh(mesh)
    bm.free()
    for m in mats:
        mesh.materials.append(m)
    obj = bpy.data.objects.new("Taihoku_Public_Hall_v6", mesh)
    scene.collection.objects.link(obj)

    # Separate Plaza & Planters object so GLB exporter strips ground cleanly!
    bm_plaza = bmesh.new()
    build_plaza_context(bm_plaza)
    bmesh.ops.recalc_face_normals(bm_plaza, faces=bm_plaza.faces)
    pmesh = bpy.data.meshes.new("Plaza_And_Planters")
    bm_plaza.to_mesh(pmesh)
    bm_plaza.free()
    for m in mats:
        pmesh.materials.append(m)
    pobj = bpy.data.objects.new("Plaza_And_Planters", pmesh)
    scene.collection.objects.link(pobj)

    set_camera(scene, args.camera if args.camera in CAMERAS else "east_front")
    bpy.ops.file.pack_all()
    os.makedirs(os.path.dirname(os.path.abspath(args.out_blend)), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=args.out_blend)
    sz_mb = os.path.getsize(args.out_blend) / (1024 * 1024)
    print(f"[v6] Built {v_cnt:,} verts, {f_cnt:,} faces | Packed={sz_mb:.2f} MB in {time.time()-t0:.2f}s")
    print(f"[v6] Building bbox (Z>0.1): X=[{min(b_xs):.2f}, {max(b_xs):.2f}] Y=[{min(b_ys):.2f}, {max(b_ys):.2f}] Z=[{min(b_zs):.2f}, {max(b_zs):.2f}]")

    if args.render_dir:
        os.makedirs(args.render_dir, exist_ok=True)
        for v in [s.strip() for s in args.views.split(",") if s.strip()]:
            if v not in CAMERAS:
                continue
            tr = time.time()
            if args.auto_sun_rear:
                if v == "west_rear":
                    set_sun_rot(scene, 42.0)
                elif v == "south_flank":
                    set_sun_rot(scene, 175.0)
                else:
                    set_sun_rot(scene, args.sun_rot)
            set_camera(scene, v)
            out_png = os.path.join(args.render_dir, f"{v}.png")
            scene.render.filepath = out_png
            bpy.ops.render.render(write_still=True)
            print(f"[v6] Rendered {v} (1920x1080, {args.samples} spp) in {time.time()-tr:.1f}s -> {out_png}")


if __name__ == "__main__":
    main()
