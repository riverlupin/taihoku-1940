#!/usr/bin/env python3
"""
Stage 1 Sculptor — Building #2: Taihoku_City_Hall_1940 (臺北市役所 / 行政院中央大樓, 1940 井手薰)
True real-world orientation:
  -Y = South (Grand Front Facade facing Zhongxiao E. Rd, with 4-pier Porte-cochere)
  +Y = North (Rear Facade, central 4F projection, NO open balconies)
  -X = West  (Zhongshan N. Rd side, 2F & 3F recessed colonnade balconies)
  +X = East  (East side, 2F & 3F recessed colonnade balconies)
  +Z = Up    (Z = 0 ground)

Usage:
  /home/riverlupin/.local/bin/blender --background --threads 2 --python scripts/sculpt_v5_executive_yuan.py -- --round 4
"""

import argparse
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

REPO_ROOT = "/home/riverlupin/桌面/taihoku-1940"
OUT_DIR = os.path.join(REPO_ROOT, "outbox", "v5_run", "executive_yuan")
PBR_DIR = os.path.join(REPO_ROOT, "assets_pbr", "polyhaven")

# =============================================================================
# ARCHITECTURAL DIMENSIONS (METERS — VERIFIED AGAINST OSM + HERITAGE SPECS)
# =============================================================================
HALF_W = 45.0          # Total E-W width = 90.0 m (-45 .. +45)
HALF_D = 26.9          # Main body N-S depth = 53.8 m (-26.9 .. +26.9)

WING_EW_THICK = 14.5   # West/East perimeter wing thickness (X: -45..-30.5, +30.5..+45)
WING_S_DEPTH = 14.8    # South wing depth (Y: -26.9..-12.1)
WING_N_DEPTH = 13.5    # North wing depth (Y: +13.4..+26.9)
SPINE_HALF_W = 10.15   # Central Auditorium Spine width = 20.3 m (-10.15..+10.15)
VERANDA_DEPTH = 2.15   # Depth of 2F & 3F recessed colonnade balconies

# Central 4F Entrance Block (South & North)
CENTER_HALF_W = 9.6    # 19.2 m wide
TOWER_INNER_X = 6.0    # Twin flanking 衛塔 piers: X in [-9.6, -6.0] and [+6.0, +9.6]
CENTER_S_PROJ = 1.15   # Projects south to Y = -28.05
CENTER_N_PROJ = 6.45   # North central projection to Y = +33.35 (total N-S = 71.4 m)

# South Porte-cochere (車寄)
PORTE_HALF_W = 6.5     # 13.0 m wide
PORTE_DEPTH = 10.0     # Projects from Y = -28.05 to Y = -38.05

# Corner Pavilions (1-bay solid corner blocks at SW, SE, NW, NE)
CORNER_X_INNER = 40.0  # South/North colonnade ends at |X| = 40.0 (5.0m corner bay)
CORNER_Y_SOUTH = -21.9 # West/East colonnade starts at Y = -21.9 (5.0m corner bay)
CORNER_Y_NORTH = 20.9  # West/East colonnade ends at Y = +20.9 (6.0m corner bay)
CORNER_STEP = 1.15     # Corner pavilion outer face stepped 1.15m behind rounded balcony nose
ROUND_R = 1.15         # Streamline Moderne quarter-circle balcony corner radius

# Elevations (Z)
Z_GROUND = 0.0
Z_PLINTH = 1.10
Z_2F = 4.50
Z_2F_PARAPET = 5.50
Z_PORTE_TOP = 5.55
Z_3F = 8.30
Z_3F_PARAPET = 9.30
Z_3F_SOFFIT = 11.45
Z_WING_ROOF = 11.75
Z_WING_TOP = 12.50
Z_PENTHOUSE_TOP = 14.80
Z_CLERESTORY_TOP = 15.00
Z_STAIR_TOWER_TOP = 15.20
Z_CENTER_4F_TOP = 15.80
Z_TOWER_TOP = 16.50


# =============================================================================
# SCENE & MESH UTILITIES
# =============================================================================
def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_or_create_collection(name, parent=None):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def lin_to_srgb_display(c):
    def f(v):
        return 12.92 * v if v <= 0.0031308 else 1.055 * (v ** (1.0 / 2.4)) - 0.055
    return (min(1.0, f(c[0])), min(1.0, f(c[1])), min(1.0, f(c[2])), 1.0)


def make_simple_mat(name, lin_rgba, rough=0.78, metal=0.0):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.diffuse_color = lin_to_srgb_display(lin_rgba)
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = lin_rgba
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
    return mat


# =============================================================================
# ROUND 4: LOCAL POLY HAVEN 2K PBR SHADER LIBRARY (CALIBRATED TO 1940 PALETTE)
# =============================================================================
_IMG_CACHE = {}


def load_pbr_img(rel_path, colorspace="sRGB"):
    key = (rel_path, colorspace)
    if key in _IMG_CACHE:
        return _IMG_CACHE[key]
    full = os.path.join(PBR_DIR, rel_path)
    if not os.path.isfile(full):
        raise FileNotFoundError(f"Missing Poly Haven texture: {full}")
    img = bpy.data.images.load(full, check_existing=True)
    img.colorspace_settings.name = colorspace
    _IMG_CACHE[key] = img
    return img


def make_uv_tex(nodes, links, coord_out, rel_path, colorspace, loc):
    tex = nodes.new("ShaderNodeTexImage")
    tex.location = loc
    tex.image = load_pbr_img(rel_path, colorspace)
    tex.projection = "FLAT"
    links.new(coord_out, tex.inputs["Vector"])
    return tex


def build_pbr_materials():
    """Build all calibrated 1940 Poly Haven 2K PBR materials using clean metric box-projected UVs."""
    mats = {}

    # -------------------------------------------------------------------------
    # 1. 1940 DEFENSE OLIVE-GREEN 13-GROOVE BEITOU TILE (#666C5B)
    # -------------------------------------------------------------------------
    mat = bpy.data.materials.new("OliveTile_1940")
    mat.use_nodes = True
    mat.diffuse_color = lin_to_srgb_display((0.118, 0.135, 0.088, 1.0))
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial"); out.location = (900, 0)
    bsdf = nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (600, 0)
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nodes.new("ShaderNodeTexCoord"); tc.location = (-900, 0)
    mp = nodes.new("ShaderNodeMapping"); mp.location = (-700, 0)
    # generate_box_uvs uses scale=0.25 (1 UV = 4m), so scale=1.4 -> ~2.85m tile repeat
    mp.inputs["Scale"].default_value = (1.40, 1.40, 1.0)
    links.new(tc.outputs["UV"], mp.inputs["Vector"])

    # Poly Haven washed_stucco micro-grain & normal (UV-aligned tangent space -> zero black artifacts!)
    tex_alb = make_uv_tex(nodes, links, mp.outputs["Vector"], "washed_stucco/washed_stucco_albedo.jpg", "sRGB", (-420, 260))
    tex_rgh = make_uv_tex(nodes, links, mp.outputs["Vector"], "washed_stucco/washed_stucco_roughness.jpg", "Non-Color", (-420, -40))
    tex_nrm = make_uv_tex(nodes, links, mp.outputs["Vector"], "washed_stucco/washed_stucco_normal.jpg", "Non-Color", (-420, -340))

    # Procedural horizontal 13-groove scratch-tile running bond (22.7cm x 6.0cm courses)
    sep = nodes.new("ShaderNodeSeparateXYZ"); sep.location = (-560, 520)
    links.new(tc.outputs["Object"], sep.inputs["Vector"])
    add_xy = nodes.new("ShaderNodeMath"); add_xy.operation = "ADD"; add_xy.location = (-400, 560)
    links.new(sep.outputs["X"], add_xy.inputs[0])
    links.new(sep.outputs["Y"], add_xy.inputs[1])
    comb = nodes.new("ShaderNodeCombineXYZ"); comb.location = (-240, 520)
    links.new(add_xy.outputs["Value"], comb.inputs["X"])
    links.new(sep.outputs["Z"], comb.inputs["Y"])

    brick = nodes.new("ShaderNodeTexBrick"); brick.location = (-40, 520)
    brick.offset = 0.5
    brick.inputs["Scale"].default_value = 3.8
    brick.inputs["Mortar Size"].default_value = 0.015
    brick.inputs["Mortar Smooth"].default_value = 0.25
    brick.inputs["Brick Width"].default_value = 0.88
    brick.inputs["Row Height"].default_value = 0.24
    # Authentic 1940 defense olive-green / khaki-olive tile (#666C5B) calibrated for Nishita + AgX (-3.10 EV)
    brick.inputs["Color1"].default_value = (0.102, 0.124, 0.080, 1.0)
    brick.inputs["Color2"].default_value = (0.130, 0.145, 0.096, 1.0)
    brick.inputs["Mortar"].default_value = (0.075, 0.078, 0.068, 1.0)
    links.new(comb.outputs["Vector"], brick.inputs["Vector"])

    # Subtle weathering variation from Poly Haven stucco albedo (low blend so #666C5B stays accurate)
    mix_alb = nodes.new("ShaderNodeMix"); mix_alb.data_type = "RGBA"; mix_alb.blend_type = "MULTIPLY"; mix_alb.location = (260, 320)
    mix_alb.inputs["Factor"].default_value = 0.20
    links.new(brick.outputs["Color"], mix_alb.inputs[6])
    links.new(tex_alb.outputs["Color"], mix_alb.inputs[7])
    links.new(mix_alb.outputs[2], bsdf.inputs["Base Color"])

    # Roughness mapped to 0.76 .. 0.87 (matte wartime defense ceramic tile)
    mr = nodes.new("ShaderNodeMapRange"); mr.location = (180, -40)
    mr.inputs["To Min"].default_value = 0.76
    mr.inputs["To Max"].default_value = 0.87
    links.new(tex_rgh.outputs["Color"], mr.inputs["Value"])
    links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

    # 13-groove horizontal scratch ribs (fine Z-axis Wave texture, anti-aliased) + tile mortar bump + stucco grain normal
    wave = nodes.new("ShaderNodeTexWave"); wave.location = (-240, -560)
    wave.wave_type = "BANDS"
    wave.bands_direction = "Z"
    wave.wave_profile = "SIN"
    wave.inputs["Scale"].default_value = 26.0
    wave.inputs["Distortion"].default_value = 0.12
    links.new(tc.outputs["Object"], wave.inputs["Vector"])

    mix_h = nodes.new("ShaderNodeMath"); mix_h.operation = "MULTIPLY_ADD"; mix_h.location = (20, -460)
    mix_h.inputs[1].default_value = 0.40
    links.new(wave.outputs["Fac"], mix_h.inputs[0])
    links.new(brick.outputs["Fac"], mix_h.inputs[2])

    nrm_map = nodes.new("ShaderNodeNormalMap"); nrm_map.location = (40, -280)
    nrm_map.inputs["Strength"].default_value = 0.28
    links.new(tex_nrm.outputs["Color"], nrm_map.inputs["Color"])

    bump = nodes.new("ShaderNodeBump"); bump.location = (300, -320)
    bump.inputs["Strength"].default_value = 0.34
    bump.inputs["Distance"].default_value = 0.010
    links.new(mix_h.outputs["Value"], bump.inputs["Height"])
    links.new(nrm_map.outputs["Normal"], bump.inputs["Normal"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mats["olive_tile"] = mat

    # -------------------------------------------------------------------------
    # 2. UV-MAPPED POLY HAVEN 2K TINTED MATERIALS (ZERO BLACK TANGENT ARTIFACTS)
    # -------------------------------------------------------------------------
    def make_polyhaven_tinted(name, folder, tint_lin, scale, r_min, r_max, nrm_str=0.45, metal=0.0):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        m.diffuse_color = lin_to_srgb_display((*tint_lin, 1.0))
        nt2 = m.node_tree
        ns, ls = nt2.nodes, nt2.links
        ns.clear()
        o2 = ns.new("ShaderNodeOutputMaterial"); o2.location = (780, 0)
        b2 = ns.new("ShaderNodeBsdfPrincipled"); b2.location = (480, 0)
        b2.inputs["Metallic"].default_value = metal
        ls.new(b2.outputs["BSDF"], o2.inputs["Surface"])

        tc2 = ns.new("ShaderNodeTexCoord"); tc2.location = (-780, 0)
        mp2 = ns.new("ShaderNodeMapping"); mp2.location = (-580, 0)
        uv_s = scale * 4.0
        mp2.inputs["Scale"].default_value = (uv_s, uv_s, 1.0)
        ls.new(tc2.outputs["UV"], mp2.inputs["Vector"])

        t_a = make_uv_tex(ns, ls, mp2.outputs["Vector"], f"{folder}/{folder}_albedo.jpg", "sRGB", (-300, 260))
        t_ao = make_uv_tex(ns, ls, mp2.outputs["Vector"], f"{folder}/{folder}_ao.jpg", "Non-Color", (-300, 40))
        t_r = make_uv_tex(ns, ls, mp2.outputs["Vector"], f"{folder}/{folder}_roughness.jpg", "Non-Color", (-300, -180))
        t_n = make_uv_tex(ns, ls, mp2.outputs["Vector"], f"{folder}/{folder}_normal.jpg", "Non-Color", (-300, -400))

        # Desaturate source albedo slightly then multiply-tint to exact calibrated 1940 linear target
        hsv = ns.new("ShaderNodeHueSaturation"); hsv.location = (-20, 280)
        hsv.inputs["Saturation"].default_value = 0.25
        hsv.inputs["Value"].default_value = 1.25
        ls.new(t_a.outputs["Color"], hsv.inputs["Color"])

        mix_t = ns.new("ShaderNodeMix"); mix_t.data_type = "RGBA"; mix_t.blend_type = "MULTIPLY"; mix_t.location = (180, 260)
        mix_t.inputs["Factor"].default_value = 0.88
        ls.new(hsv.outputs["Color"], mix_t.inputs[6])
        mix_t.inputs[7].default_value = (*tint_lin, 1.0)

        mix_ao = ns.new("ShaderNodeMix"); mix_ao.data_type = "RGBA"; mix_ao.blend_type = "MULTIPLY"; mix_ao.location = (330, 180)
        mix_ao.inputs["Factor"].default_value = 0.35
        ls.new(mix_t.outputs[2], mix_ao.inputs[6])
        ls.new(t_ao.outputs["Color"], mix_ao.inputs[7])
        ls.new(mix_ao.outputs[2], b2.inputs["Base Color"])

        mr2 = ns.new("ShaderNodeMapRange"); mr2.location = (140, -160)
        mr2.inputs["To Min"].default_value = r_min
        mr2.inputs["To Max"].default_value = r_max
        ls.new(t_r.outputs["Color"], mr2.inputs["Value"])
        ls.new(mr2.outputs["Result"], b2.inputs["Roughness"])

        nm2 = ns.new("ShaderNodeNormalMap"); nm2.location = (160, -380)
        nm2.inputs["Strength"].default_value = nrm_str
        ls.new(t_n.outputs["Color"], nm2.inputs["Color"])
        ls.new(nm2.outputs["Normal"], b2.inputs["Normal"])
        return m

    mats["granite"] = make_polyhaven_tinted("Granite_Plinth", "gray_granite", (0.340, 0.210, 0.165), 0.38, 0.62, 0.74, nrm_str=0.50)
    mats["trim"] = make_polyhaven_tinted("Terrazzo_Trim", "washed_stucco", (0.460, 0.415, 0.330), 0.55, 0.68, 0.78, nrm_str=0.30)
    mats["stucco"] = make_polyhaven_tinted("Courtyard_Stucco", "washed_stucco", (0.390, 0.365, 0.340), 0.32, 0.78, 0.86, nrm_str=0.34)
    mats["roof"] = make_polyhaven_tinted("Flat_Roof", "gray_granite", (0.200, 0.200, 0.192), 0.22, 0.86, 0.94, nrm_str=0.38)
    mats["frame"] = make_polyhaven_tinted("Window_Frame", "dark_wood", (0.038, 0.034, 0.030), 0.85, 0.48, 0.58, nrm_str=0.22, metal=0.15)
    mats["ground"] = make_polyhaven_tinted("Ground_Plaza", "gray_granite", (0.145, 0.145, 0.142), 0.18, 0.84, 0.92, nrm_str=0.28)

    # Reflective architectural dark glass
    mg = bpy.data.materials.new("Window_Glass")
    mg.use_nodes = True
    mg.diffuse_color = (0.16, 0.22, 0.28, 1.0)
    bsdf_g = mg.node_tree.nodes.get("Principled BSDF")
    bsdf_g.inputs["Base Color"].default_value = (0.025, 0.038, 0.052, 1.0)
    bsdf_g.inputs["Roughness"].default_value = 0.08
    bsdf_g.inputs["Metallic"].default_value = 0.28
    bsdf_g.inputs["IOR"].default_value = 1.52
    if "Coat Weight" in bsdf_g.inputs:
        bsdf_g.inputs["Coat Weight"].default_value = 0.65
        bsdf_g.inputs["Coat Roughness"].default_value = 0.04
    mats["glass"] = mg

    # Matte deep shadow material for open pedestrian tunnel interiors (NO fake reflective glass!)
    ms = bpy.data.materials.new("Tunnel_Shadow")
    ms.use_nodes = True
    ms.diffuse_color = (0.04, 0.04, 0.04, 1.0)
    bsdf_s = ms.node_tree.nodes.get("Principled BSDF")
    bsdf_s.inputs["Base Color"].default_value = (0.012, 0.012, 0.014, 1.0)
    bsdf_s.inputs["Roughness"].default_value = 0.96
    bsdf_s.inputs["Metallic"].default_value = 0.0
    mats["tunnel_shadow"] = ms

    return mats


def generate_box_uvs(bm, scale=0.25):
    """Assign clean metric box-projected UVs to every face so Cycles tangent-space NormalMap never renders black."""
    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * scale, co.y * scale
            elif ax >= ay:
                u, v = co.y * scale, co.z * scale
            else:
                u, v = co.x * scale, co.z * scale
            loop[uv_layer].uv = (u, v)


def create_box(name, x0, x1, y0, y1, z0, z1, col, mat=None):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    cx = 0.5 * (x0 + x1)
    cy = 0.5 * (y0 + y1)
    cz = 0.5 * (z0 + z1)
    sx = abs(x1 - x0)
    sy = abs(y1 - y0)
    sz = abs(z1 - z0)
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(cx, cy, cz), verts=bm.verts)
    bm.normal_update()
    generate_box_uvs(bm)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    return obj


def create_cylinder(name, cx, cy, z0, z1, radius, segs, col, mat=None):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    h = z1 - z0
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segs,
        radius1=radius,
        radius2=radius,
        depth=h,
    )
    bmesh.ops.translate(bm, vec=(cx, cy, z0 + 0.5 * h), verts=bm.verts)
    bm.normal_update()
    generate_box_uvs(bm)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    return obj


def create_extruded_poly(name, pts_2d, z0, z1, col, mat=None):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bot_verts = [bm.verts.new((p[0], p[1], z0)) for p in pts_2d]
    top_verts = [bm.verts.new((p[0], p[1], z1)) for p in pts_2d]
    n = len(pts_2d)
    bm.faces.new(bot_verts[::-1])
    bm.faces.new(top_verts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([bot_verts[i], bot_verts[j], top_verts[j], top_verts[i]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    generate_box_uvs(bm)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    return obj


def create_ribbon_strip(name, outer_pts, inner_pts, z0, z1, col, mat=None):
    pts = list(outer_pts) + list(reversed(inner_pts))
    return create_extruded_poly(name, pts, z0, z1, col, mat)


def arc_pts(cx, cy, r, a0_deg, a1_deg, steps=10):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        ang = math.radians(a0_deg + t * (a1_deg - a0_deg))
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    return pts


def build_parapet_ring(name, x0, x1, y0, y1, z_deck, z_top, thick, col, m_wall, m_trim, m_roof, sides="SNWE", has_deck=True):
    if has_deck:
        create_box(f"{name}_RoofDeck", x0, x1, y0, y1, z_deck - 0.15, z_deck, col, m_roof)
    c0, c1 = z_top, z_top + 0.08
    ov = 0.04
    if "S" in sides:
        create_box(f"{name}_ParS", x0, x1, y0, y0 + thick, z_deck, z_top, col, m_wall)
        create_box(f"{name}_CopS", x0 - ov, x1 + ov, y0 - ov, y0 + thick + ov, c0, c1, col, m_trim)
    if "N" in sides:
        create_box(f"{name}_ParN", x0, x1, y1 - thick, y1, z_deck, z_top, col, m_wall)
        create_box(f"{name}_CopN", x0 - ov, x1 + ov, y1 - thick - ov, y1 + ov, c0, c1, col, m_trim)
    if "W" in sides:
        create_box(f"{name}_ParW", x0, x0 + thick, y0, y1, z_deck, z_top, col, m_wall)
        create_box(f"{name}_CopW", x0 - ov, x0 + thick + ov, y0 - ov, y1 + ov, c0, c1, col, m_trim)
    if "E" in sides:
        create_box(f"{name}_ParE", x1 - thick, x1, y0, y1, z_deck, z_top, col, m_wall)
        create_box(f"{name}_CopE", x1 - thick - ov, x1 + ov, y0 - ov, y1 + ov, c0, c1, col, m_trim)


# =============================================================================
# FAST O(1) BATCHED BMESH FENESTRATION BUILDER
# =============================================================================
class BatchBuilder:
    def __init__(self, col, mats):
        self.col = col
        self.mats = mats
        self.bms = {}

    def _bm(self, mat_key):
        if mat_key not in self.bms:
            self.bms[mat_key] = bmesh.new()
        return self.bms[mat_key]

    def add_box(self, mat_key, x0, x1, y0, y1, z0, z1):
        xa, xb = (x0, x1) if x0 < x1 else (x1, x0)
        ya, yb = (y0, y1) if y0 < y1 else (y1, y0)
        za, zb = (z0, z1) if z0 < z1 else (z1, z0)
        if xb - xa < 1e-4 or yb - ya < 1e-4 or zb - za < 1e-4:
            return
        bm = self._bm(mat_key)
        v0 = bm.verts.new((xa, ya, za))
        v1 = bm.verts.new((xb, ya, za))
        v2 = bm.verts.new((xb, yb, za))
        v3 = bm.verts.new((xa, yb, za))
        v4 = bm.verts.new((xa, ya, zb))
        v5 = bm.verts.new((xb, ya, zb))
        v6 = bm.verts.new((xb, yb, zb))
        v7 = bm.verts.new((xa, yb, zb))
        bm.faces.new((v0, v3, v2, v1))
        bm.faces.new((v4, v5, v6, v7))
        bm.faces.new((v0, v1, v5, v4))
        bm.faces.new((v2, v3, v7, v6))
        bm.faces.new((v0, v4, v7, v3))
        bm.faces.new((v1, v2, v6, v5))

    def add_window_unit(self, axis, coord, normal_sign, u_center, z0, z1, width,
                        cols=2, rows=3, recess=0.22, has_sill=True, is_door=False):
        w2 = 0.5 * width
        u0, u1 = u_center - w2, u_center + w2
        h = z1 - z0
        ft = 0.065
        mt = 0.042

        def box_uv(mat_key, ua, ub, d_out, d_in, za, zb):
            c0 = coord - normal_sign * d_out
            c1 = coord - normal_sign * d_in
            ca, cb = sorted([c0, c1])
            if axis == "Y":
                self.add_box(mat_key, ua, ub, ca, cb, za, zb)
            else:
                self.add_box(mat_key, ca, cb, ua, ub, za, zb)

        box_uv("frame", u0, u1, -0.02, recess, z1 - ft, z1)
        box_uv("frame", u0, u1, -0.02, recess, z0, z0 + ft)
        box_uv("frame", u0, u0 + ft, -0.02, recess, z0, z1)
        box_uv("frame", u1 - ft, u1, -0.02, recess, z0, z1)
        box_uv("glass", u0 + ft * 0.5, u1 - ft * 0.5, recess - 0.05, recess - 0.01, z0 + ft * 0.5, z1 - ft * 0.5)

        for ci in range(1, cols):
            um = u0 + ci * (width / cols)
            box_uv("frame", um - mt * 0.5, um + mt * 0.5, recess - 0.11, recess - 0.03, z0 + ft, z1 - ft)
        for ri in range(1, rows):
            zm = z0 + ri * (h / rows)
            thick_r = mt * 1.4 if (is_door and ri == rows - 1) else mt
            box_uv("frame", u0 + ft, u1 - ft, recess - 0.11, recess - 0.03, zm - thick_r * 0.5, zm + thick_r * 0.5)

        if has_sill:
            box_uv("trim", u0 - 0.08, u1 + 0.08, -0.09, recess * 0.6, z0 - 0.10, z0 + 0.02)

    def add_perforated_wall_band(self, mat_key, axis, coord, normal_sign,
                                 u_start, u_end, z_bot, z_top, thickness, openings):
        c0 = coord
        c1 = coord - normal_sign * thickness
        ca, cb = sorted([c0, c1])

        def put(ua, ub, za, zb):
            if ub - ua < 1e-4 or zb - za < 1e-4:
                return
            if axis == "Y":
                self.add_box(mat_key, ua, ub, ca, cb, za, zb)
            else:
                self.add_box(mat_key, ca, cb, ua, ub, za, zb)

        if not openings:
            put(u_start, u_end, z_bot, z_top)
            return

        ops = sorted(openings, key=lambda o: o[0])
        u_cur = u_start
        for uc, w, oz0, oz1 in ops:
            ou0 = max(u_start, uc - 0.5 * w)
            ou1 = min(u_end, uc + 0.5 * w)
            if ou0 > u_cur + 1e-4:
                put(u_cur, ou0, z_bot, z_top)
            if oz0 > z_bot + 1e-4:
                put(ou0, ou1, z_bot, oz0)
            if z_top > oz1 + 1e-4:
                put(ou0, ou1, oz1, z_top)
            u_cur = ou1
        if u_end > u_cur + 1e-4:
            put(u_cur, u_end, z_bot, z_top)

    def add_porthole(self, axis, coord, normal_sign, u_center, z_center, radius):
        """
        Circular porthole window (圓窗) with projecting cream stone surround ring (-0.12m),
        deep recessed dark circular frame (-0.10..0.00m), cross mullions, and dark reflective glass
        sitting cleanly in front of backing wall (-0.015m) so it is NEVER occluded!
        """
        segs = 24

        def ring_mesh(mat_key, r_in, r_out, d_out, d_in):
            bm = self._bm(mat_key)
            c0 = coord - normal_sign * d_out
            c1 = coord - normal_sign * d_in
            v_in0, v_out0, v_in1, v_out1 = [], [], [], []
            for i in range(segs):
                ang = 2.0 * math.pi * i / segs
                du, dz = math.cos(ang), math.sin(ang)
                for arr, r, c in [
                    (v_in0, r_in, c0), (v_out0, r_out, c0),
                    (v_in1, r_in, c1), (v_out1, r_out, c1),
                ]:
                    u = u_center + r * du
                    z = z_center + r * dz
                    arr.append(bm.verts.new((u, c, z) if axis == "Y" else (c, u, z)))
            for i in range(segs):
                j = (i + 1) % segs
                bm.faces.new([v_in0[i], v_out0[i], v_out0[j], v_in0[j]])
                bm.faces.new([v_out1[i], v_in1[i], v_in1[j], v_out1[j]])
                bm.faces.new([v_out0[i], v_out1[i], v_out1[j], v_out0[j]])
                bm.faces.new([v_in1[i], v_in0[i], v_in0[j], v_in1[j]])

        def disk_mesh(mat_key, r, d_pos):
            bm = self._bm(mat_key)
            c = coord - normal_sign * d_pos
            vs = []
            for i in range(segs):
                ang = 2.0 * math.pi * i / segs
                u = u_center + r * math.cos(ang)
                z = z_center + r * math.sin(ang)
                vs.append(bm.verts.new((u, c, z) if axis == "Y" else (c, u, z)))
            bm.faces.new(vs)

        # Two-stepped molded stone circular surround collar (outer flange + proud inner ring, Photo [19])
        ring_mesh("trim", radius + 0.06, radius + 0.18, -0.07, 0.04)
        ring_mesh("trim", radius, radius + 0.11, -0.14, 0.04)
        # Dark recessed steel circular frame (deep shadow reveal from -0.11 to +0.02)
        ring_mesh("frame", radius - 0.07, radius + 0.01, -0.11, 0.02)
        # Reflective dark circular glass sitting cleanly at -0.02m (proud of wall face, deeply inset inside collar!)
        disk_mesh("glass", radius - 0.05, -0.02)
        # Cross mullions at -0.06..-0.025
        c0 = coord - normal_sign * (-0.06)
        c1 = coord - normal_sign * (-0.025)
        ca, cb = sorted([c0, c1])
        r_m = radius - 0.06
        if axis == "Y":
            self.add_box("frame", u_center - 0.026, u_center + 0.026, ca, cb, z_center - r_m, z_center + r_m)
            self.add_box("frame", u_center - r_m, u_center + r_m, ca, cb, z_center - 0.026, z_center + 0.026)
        else:
            self.add_box("frame", ca, cb, u_center - 0.026, u_center + 0.026, z_center - r_m, z_center + r_m)
            self.add_box("frame", ca, cb, u_center - r_m, u_center + r_m, z_center - 0.026, z_center + 0.026)

    def add_arched_window(self, axis, coord, normal_sign, u_center, z0, z1, width, depth=0.20):
        r = 0.5 * width
        z_spring = z1 - r
        segs = 14

        def arch_outline(r_val, z_bot):
            pts = [(u_center - r_val, z_bot), (u_center + r_val, z_bot)]
            for i in range(segs + 1):
                ang = math.pi * i / segs
                pts.append((u_center + r_val * math.cos(ang), z_spring + r_val * math.sin(ang)))
            return pts

        def build_arch_collar(mat_key, r_in, r_out, zb_in, zb_out, d_out, d_in):
            bm = self._bm(mat_key)
            c0 = coord - normal_sign * d_out
            c1 = coord - normal_sign * d_in
            p_in = arch_outline(r_in, zb_in)
            p_out = arch_outline(r_out, zb_out)
            n = len(p_in)
            vi0, vo0, vi1, vo1 = [], [], [], []
            for k in range(n):
                for arr, p, c in [(vi0, p_in[k], c0), (vo0, p_out[k], c0), (vi1, p_in[k], c1), (vo1, p_out[k], c1)]:
                    arr.append(bm.verts.new((p[0], c, p[1]) if axis == "Y" else (c, p[0], p[1])))
            for i in range(n):
                j = (i + 1) % n
                bm.faces.new([vi0[i], vo0[i], vo0[j], vi0[j]])
                bm.faces.new([vo1[i], vi1[i], vi1[j], vo1[j]])
                bm.faces.new([vo0[i], vo1[i], vo1[j], vo0[j]])
                bm.faces.new([vi1[i], vi0[i], vi0[j], vi1[j]])

        # Molded archivolt surround + subtle stepped crown keystone + projecting sill
        build_arch_collar("trim", r, r + 0.12, z0, z0 - 0.10, -0.09, 0.05)
        build_arch_collar("frame", r - 0.06, r + 0.01, z0 + 0.05, z0, -0.02, depth)

        # Crown keystone & projecting stone sill
        kc0 = coord - normal_sign * (-0.12)
        kc1 = coord - normal_sign * 0.02
        kca, kcb = sorted([kc0, kc1])
        if axis == "Y":
            self.add_box("trim", u_center - 0.11, u_center + 0.11, kca, kcb, z1 - 0.02, z1 + 0.18)
            self.add_box("trim", u_center - r - 0.16, u_center + r + 0.16, kca, kcb, z0 - 0.14, z0)
        else:
            self.add_box("trim", kca, kcb, u_center - 0.11, u_center + 0.11, z1 - 0.02, z1 + 0.18)
            self.add_box("trim", kca, kcb, u_center - r - 0.16, u_center + r + 0.16, z0 - 0.14, z0)

        bm_g = self._bm("glass")
        cg = coord - normal_sign * (depth - 0.04)
        pts_g = arch_outline(r - 0.04, z0 + 0.04)
        vg = [bm_g.verts.new((p[0], cg, p[1]) if axis == "Y" else (cg, p[0], p[1])) for p in pts_g]
        bm_g.faces.new(vg)

        c0 = coord - normal_sign * (depth - 0.10)
        c1 = coord - normal_sign * (depth - 0.03)
        ca, cb = sorted([c0, c1])
        if axis == "Y":
            self.add_box("frame", u_center - 0.025, u_center + 0.025, ca, cb, z0 + 0.05, z1 - 0.05)
            for zm in [z0 + 0.65, z_spring]:
                self.add_box("frame", u_center - r + 0.05, u_center + r - 0.05, ca, cb, zm - 0.025, zm + 0.025)
        else:
            self.add_box("frame", ca, cb, u_center - 0.025, u_center + 0.025, z0 + 0.05, z1 - 0.05)
            for zm in [z0 + 0.65, z_spring]:
                self.add_box("frame", ca, cb, u_center - r + 0.05, u_center + r - 0.05, zm - 0.025, zm + 0.025)

    def add_arched_tunnel_portal(self, axis, coord, normal_sign, u_center, z0, z1, width, depth=1.15):
        """
        True deep shadowed pedestrian arched tunnel passage (Photo [12]) with molded stone archivolt,
        smooth stucco barrel-vault soffit & jambs, stone threshold, and dark shadowed tunnel interior
        (NO glass panes or window mullions!).
        """
        r = 0.5 * width
        z_spring = z1 - r
        segs = 16

        def arch_outline(r_val, z_bot):
            pts = [(u_center - r_val, z_bot), (u_center + r_val, z_bot)]
            for i in range(segs + 1):
                ang = math.pi * i / segs
                pts.append((u_center + r_val * math.cos(ang), z_spring + r_val * math.sin(ang)))
            return pts

        def build_arch_collar(mat_key, r_in, r_out, zb_in, zb_out, d_out, d_in):
            bm = self._bm(mat_key)
            c0 = coord - normal_sign * d_out
            c1 = coord - normal_sign * d_in
            p_in = arch_outline(r_in, zb_in)
            p_out = arch_outline(r_out, zb_out)
            n = len(p_in)
            vi0, vo0, vi1, vo1 = [], [], [], []
            for k in range(n):
                for arr, p, c in [(vi0, p_in[k], c0), (vo0, p_out[k], c0), (vi1, p_in[k], c1), (vo1, p_out[k], c1)]:
                    arr.append(bm.verts.new((p[0], c, p[1]) if axis == "Y" else (c, p[0], p[1])))
            for i in range(n):
                j = (i + 1) % n
                bm.faces.new([vi0[i], vo0[i], vo0[j], vi0[j]])
                bm.faces.new([vo1[i], vi1[i], vi1[j], vo1[j]])
                bm.faces.new([vo0[i], vo1[i], vo1[j], vo0[j]])
                bm.faces.new([vi1[i], vi0[i], vi0[j], vi1[j]])

        # Projecting stone/terrazzo archivolt trim collar around portal opening
        build_arch_collar("trim", r, r + 0.14, z0, z0, -0.08, 0.08)
        # Smooth stucco barrel-vault tunnel liner (deep recessed passage, depth=1.15m)
        build_arch_collar("stucco", r - 0.02, r + 0.12, z0, z0, 0.04, depth)

        # Dark shadowed interior tunnel backplane at full depth (matte, zero reflections)
        bm_s = self._bm("tunnel_shadow")
        cb = coord - normal_sign * (depth - 0.03)
        pts_b = arch_outline(r + 0.02, z0)
        vb = [bm_s.verts.new((p[0], cb, p[1]) if axis == "Y" else (cb, p[0], p[1])) for p in pts_b]
        bm_s.faces.new(vb)

        # Stone threshold / paving floor inside tunnel
        c_f0 = coord - normal_sign * (-0.12)
        c_f1 = coord - normal_sign * depth
        ca, cb_f = sorted([c_f0, c_f1])
        if axis == "Y":
            self.add_box("trim", u_center - r - 0.10, u_center + r + 0.10, ca, cb_f, 0.0, z0 + 0.04)
        else:
            self.add_box("trim", ca, cb_f, u_center - r - 0.10, u_center + r + 0.10, 0.0, z0 + 0.04)

    def commit(self, prefix="Details"):
        for mat_key, bm in self.bms.items():
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bm.normal_update()
            generate_box_uvs(bm)
            mesh = bpy.data.meshes.new(f"{prefix}_{mat_key}")
            bm.to_mesh(mesh)
            bm.free()
            obj = bpy.data.objects.new(f"{prefix}_{mat_key}", mesh)
            self.col.objects.link(obj)
            obj.data.materials.append(self.mats[mat_key])


# =============================================================================
# MAIN ARCHITECTURAL BUILDER
# =============================================================================
def build_south_wing_colonnade(side, sign, col, mats, bb, do_windows):
    m_tile = mats["olive_tile"]
    m_granite = mats["granite"]
    m_trim = mats["trim"]
    m_stucco = mats["stucco"]
    m_roof = mats["roof"]

    x_in = sign * CENTER_HALF_W
    x_out = sign * CORNER_X_INNER
    y_outer = -HALF_D
    y_inner_ver = -HALF_D + VERANDA_DEPTH
    y_courtyard = -HALF_D + WING_S_DEPTH
    r = ROUND_R
    recess = 0.22

    arc_cx = sign * (CORNER_X_INNER - r)
    arc_cy = y_outer + r

    def south_balcony_profile(r_off=0.0):
        rr = max(0.05, r - r_off)
        yo = y_outer + r_off
        if sign < 0:
            return [(x_in, yo)] + arc_pts(arc_cx, arc_cy, rr, 270.0, 180.0, 12)
        return [(x_in, yo)] + arc_pts(arc_cx, arc_cy, rr, 270.0, 360.0, 12)

    outer_1f = south_balcony_profile(0.0)
    poly_1f_plinth = outer_1f + [(x_out, y_courtyard), (x_in, y_courtyard)]
    create_extruded_poly(f"Wing_S_{side}_1F_Plinth", poly_1f_plinth, Z_GROUND, Z_PLINTH, col, m_granite)

    if do_windows:
        outer_1f_back = south_balcony_profile(recess)
        poly_1f_back = outer_1f_back + [(x_out, y_courtyard - recess), (x_in, y_courtyard - recess)]
        create_extruded_poly(f"Wing_S_{side}_1F_Back", poly_1f_back, Z_PLINTH, Z_2F - 0.12, col, m_tile)
        if sign < 0:
            rc_out = arc_pts(arc_cx, arc_cy, r, 270.0, 180.0, 12)
            rc_in = arc_pts(arc_cx, arc_cy, r - recess, 270.0, 180.0, 12)
        else:
            rc_out = arc_pts(arc_cx, arc_cy, r, 270.0, 360.0, 12)
            rc_in = arc_pts(arc_cx, arc_cy, r - recess, 270.0, 360.0, 12)
        create_ribbon_strip(f"Wing_S_{side}_1F_RoundCorner", rc_out, rc_in, Z_PLINTH, Z_2F - 0.12, col, m_tile)
    else:
        create_extruded_poly(f"Wing_S_{side}_1F_Wall", poly_1f_plinth, Z_PLINTH, Z_2F - 0.12, col, m_tile)

    xa, xb = sorted([x_in, x_out])
    y_ver_back = y_inner_ver + (recess if do_windows else 0.0)
    y_ct_back = y_courtyard - (recess if do_windows else 0.0)
    create_box(f"Wing_S_{side}_Core_23F", xa, xb, y_ver_back, y_ct_back, Z_2F - 0.12, Z_WING_ROOF - 0.15, col, m_stucco)

    slab_poly = outer_1f + [(x_out, y_inner_ver), (x_in, y_inner_ver)]
    par_outer = south_balcony_profile(0.0)
    par_inner = south_balcony_profile(0.26)
    cop_outer = south_balcony_profile(-0.04)
    cop_inner = south_balcony_profile(0.30)

    for flr, z_flr, z_par in [("2F", Z_2F, Z_2F_PARAPET), ("3F", Z_3F, Z_3F_PARAPET)]:
        create_extruded_poly(f"Wing_S_{side}_{flr}_Slab", slab_poly, z_flr - 0.15, z_flr + 0.08, col, m_trim)
        create_ribbon_strip(f"Wing_S_{side}_{flr}_DripBand", south_balcony_profile(-0.05), south_balcony_profile(0.05), z_flr - 0.14, z_flr - 0.02, col, m_trim)
        create_ribbon_strip(f"Wing_S_{side}_{flr}_Parapet", par_outer, par_inner, z_flr + 0.08, z_par, col, m_tile)
        create_ribbon_strip(f"Wing_S_{side}_{flr}_Coping", cop_outer, cop_inner, z_par, z_par + 0.10, col, m_trim)

    create_extruded_poly(f"Wing_S_{side}_RoofSoffit", slab_poly, Z_3F_SOFFIT, Z_WING_ROOF - 0.15, col, m_trim)
    create_ribbon_strip(f"Wing_S_{side}_EaveBand", south_balcony_profile(-0.06), south_balcony_profile(0.06), Z_3F_SOFFIT + 0.02, Z_3F_SOFFIT + 0.16, col, m_trim)
    # Non-overlapping South wing roof deck: |X| in [CENTER_HALF_W, CORNER_X_INNER], Y in [-HALF_D+0.34, y_courtyard]
    roof_poly = south_balcony_profile(0.34) + [(x_out, y_courtyard), (x_in, y_courtyard)]
    create_extruded_poly(f"Wing_S_{side}_RoofDeckFull", roof_poly, Z_WING_ROOF - 0.15, Z_WING_ROOF, col, m_roof)
    create_ribbon_strip(f"Wing_S_{side}_RoofParapet_S", par_outer, south_balcony_profile(0.38), Z_WING_ROOF - 0.08, Z_WING_TOP, col, m_tile)
    create_ribbon_strip(f"Wing_S_{side}_RoofCoping_S", cop_outer, south_balcony_profile(0.42), Z_WING_TOP, Z_WING_TOP + 0.09, col, m_trim)
    create_box(f"Wing_S_{side}_RoofPar_N", xa, xb, y_courtyard - 0.38, y_courtyard, Z_WING_ROOF - 0.08, Z_WING_TOP, col, m_stucco)
    create_box(f"Wing_S_{side}_RoofCop_N", xa, xb, y_courtyard - 0.42, y_courtyard + 0.04, Z_WING_TOP, Z_WING_TOP + 0.08, col, m_trim)

    wing_len = CORNER_X_INNER - CENTER_HALF_W
    bay_w = wing_len / 7.0
    col_y = y_outer + 0.24
    for k in range(1, 7):
        cx = sign * (CENTER_HALF_W + k * bay_w)
        for flr, z0, z1 in [("2F", Z_2F_PARAPET + 0.10, Z_3F - 0.15), ("3F", Z_3F_PARAPET + 0.10, Z_3F_SOFFIT)]:
            create_cylinder(f"Col_S_{side}_{flr}_{k}_Base", cx, col_y, z0, z0 + 0.10, 0.27, 16, col, m_trim)
            create_cylinder(f"Col_S_{side}_{flr}_{k}_Shaft", cx, col_y, z0 + 0.10, z1 - 0.14, 0.23, 18, col, m_trim)
            create_cylinder(f"Col_S_{side}_{flr}_{k}_Cap", cx, col_y, z1 - 0.14, z1 - 0.07, 0.27, 16, col, m_trim)
            create_box(f"Col_S_{side}_{flr}_{k}_Abacus", cx - 0.29, cx + 0.29, col_y - 0.29, col_y + 0.29, z1 - 0.07, z1, col, m_trim)
            # Transverse veranda ceiling coffer beam from column capital to inner veranda wall
            bb.add_box("trim", cx - 0.14, cx + 0.14, col_y, y_inner_ver, z1 - 0.16, z1)

    if do_windows:
        u_a, u_b = sorted([x_in, arc_cx])
        win_xs = []
        for b in range(7):
            bx0 = CENTER_HALF_W + b * bay_w
            bx1 = bx0 + bay_w
            if b == 6:
                bx1 = CORNER_X_INNER - r - 0.15
            w_sub = bx1 - bx0
            win_xs.append(sign * (bx0 + 0.28 * w_sub))
            win_xs.append(sign * (bx0 + 0.72 * w_sub))
        win_xs.sort()

        ops_1f = [(ux, 1.24, 1.48, 3.72) for ux in win_xs]
        bb.add_perforated_wall_band("olive_tile", "Y", y_outer, -1.0, u_a, u_b, Z_PLINTH, Z_2F - 0.12, recess, ops_1f)
        for ux, w, z0, z1 in ops_1f:
            bb.add_window_unit("Y", y_outer, -1.0, ux, z0, z1, w, cols=2, rows=3, recess=recess, has_sill=True)

        ops_2f = [(ux, 1.24, 5.10, 7.50) for ux in win_xs]
        ops_3f = [(ux, 1.24, 8.90, 11.10) for ux in win_xs]
        bb.add_perforated_wall_band("stucco", "Y", y_inner_ver, -1.0, xa, xb, Z_2F + 0.08, Z_3F - 0.15, recess, ops_2f)
        bb.add_perforated_wall_band("stucco", "Y", y_inner_ver, -1.0, xa, xb, Z_3F + 0.08, Z_3F_SOFFIT, recess, ops_3f)
        for ops in [ops_2f, ops_3f]:
            for ux, w, z0, z1 in ops:
                bb.add_window_unit("Y", y_inner_ver, -1.0, ux, z0, z1, w, cols=2, rows=3, recess=recess, has_sill=True)

        ct_x0, ct_x1 = sorted([sign * SPINE_HALF_W, sign * (HALF_W - WING_EW_THICK)])
        ct_len = ct_x1 - ct_x0
        ct_xs = [ct_x0 + (i + 0.5) * (ct_len / 5.0) for i in range(5)]
        for z_b, z_t, wz0, wz1 in [
            (Z_GROUND, Z_2F, 1.25, 3.65),
            (Z_2F, Z_3F, 5.15, 7.55),
            (Z_3F, Z_WING_ROOF, 8.95, 11.15),
        ]:
            ops_ct = [(ux, 1.55, wz0, wz1) for ux in ct_xs]
            bb.add_perforated_wall_band("stucco", "Y", y_courtyard, 1.0, ct_x0, ct_x1, z_b, z_t, recess, ops_ct)
            for ux, w, z0, z1 in ops_ct:
                bb.add_window_unit("Y", y_courtyard, 1.0, ux, z0, z1, w, cols=2, rows=3, recess=recess, has_sill=True)
        for zb in [Z_2F - 0.08, Z_3F - 0.08]:
            bb.add_box("trim", ct_x0, ct_x1, y_courtyard - 0.02, y_courtyard + 0.06, zb, zb + 0.16)


def build_ew_flank_colonnade(side, sign, col, mats, bb, do_windows):
    m_tile = mats["olive_tile"]
    m_granite = mats["granite"]
    m_trim = mats["trim"]
    m_stucco = mats["stucco"]
    m_roof = mats["roof"]

    x_outer = sign * HALF_W
    x_inner_ver = sign * (HALF_W - VERANDA_DEPTH)
    x_courtyard = sign * (HALF_W - WING_EW_THICK)
    y_s = CORNER_Y_SOUTH
    y_n = CORNER_Y_NORTH
    r = ROUND_R
    recess = 0.22

    arc_cx = sign * (HALF_W - r)
    arc_cy_s = y_s + r
    arc_cy_n = y_n - r

    def ew_balcony_profile(r_off=0.0):
        rr = max(0.05, r - r_off)
        if sign < 0:
            return arc_pts(arc_cx, arc_cy_s, rr, 270.0, 180.0, 10) + arc_pts(arc_cx, arc_cy_n, rr, 180.0, 90.0, 10)
        return arc_pts(arc_cx, arc_cy_s, rr, 270.0, 360.0, 10) + arc_pts(arc_cx, arc_cy_n, rr, 0.0, 90.0, 10)

    outer_1f = ew_balcony_profile(0.0)
    # Inset courtyard side of 1F plinth & back-core by 1.25m so the 1F arched tunnel passage at Y=0.65 is genuinely open!
    x_ct_tunnel_clear = x_courtyard + sign * (1.25 if do_windows else 0.0)
    poly_1f = outer_1f + [(x_ct_tunnel_clear, y_n), (x_ct_tunnel_clear, y_s)]
    create_extruded_poly(f"Wing_{side}_1F_Plinth", poly_1f, Z_GROUND, Z_PLINTH, col, m_granite)

    if do_windows:
        outer_1f_back = ew_balcony_profile(recess)
        poly_1f_back = outer_1f_back + [(x_ct_tunnel_clear, y_n), (x_ct_tunnel_clear, y_s)]
        create_extruded_poly(f"Wing_{side}_1F_Back", poly_1f_back, Z_PLINTH, Z_2F - 0.12, col, m_tile)
        # Close courtyard-side 1F interior backing for regular windows on either side of tunnel (Y=-12.1..-0.75 & 2.05..13.4)
        xb_a, xb_b = sorted([x_courtyard + sign * recess, x_ct_tunnel_clear])
        create_box(f"Wing_{side}_1F_CtBack_S", xb_a, xb_b, y_s, -0.75, Z_GROUND, Z_2F - 0.12, col, m_stucco)
        create_box(f"Wing_{side}_1F_CtBack_N", xb_a, xb_b, 2.05, y_n, Z_GROUND, Z_2F - 0.12, col, m_stucco)
        if sign < 0:
            s_out, s_in = arc_pts(arc_cx, arc_cy_s, r, 270.0, 180.0, 10), arc_pts(arc_cx, arc_cy_s, r - recess, 270.0, 180.0, 10)
            n_out, n_in = arc_pts(arc_cx, arc_cy_n, r, 180.0, 90.0, 10), arc_pts(arc_cx, arc_cy_n, r - recess, 180.0, 90.0, 10)
        else:
            s_out, s_in = arc_pts(arc_cx, arc_cy_s, r, 270.0, 360.0, 10), arc_pts(arc_cx, arc_cy_s, r - recess, 270.0, 360.0, 10)
            n_out, n_in = arc_pts(arc_cx, arc_cy_n, r, 0.0, 90.0, 10), arc_pts(arc_cx, arc_cy_n, r - recess, 0.0, 90.0, 10)
        create_ribbon_strip(f"Wing_{side}_1F_RoundS", s_out, s_in, Z_PLINTH, Z_2F - 0.12, col, m_tile)
        create_ribbon_strip(f"Wing_{side}_1F_RoundN", n_out, n_in, Z_PLINTH, Z_2F - 0.12, col, m_tile)
    else:
        create_extruded_poly(f"Wing_{side}_1F_Wall", poly_1f, Z_PLINTH, Z_2F - 0.12, col, m_tile)

    x_ver_back = x_inner_ver - sign * (recess if do_windows else 0.0)
    x_ct_back = x_courtyard + sign * (recess if do_windows else 0.0)
    xa, xb = sorted([x_ver_back, x_ct_back])
    create_box(f"Wing_{side}_Core_23F", xa, xb, y_s, y_n, Z_2F - 0.12, Z_WING_ROOF - 0.15, col, m_stucco)

    slab_poly = outer_1f + [(x_inner_ver, y_n), (x_inner_ver, y_s)]
    par_outer = ew_balcony_profile(0.0)
    par_inner = ew_balcony_profile(0.26)
    cop_outer = ew_balcony_profile(-0.04)
    cop_inner = ew_balcony_profile(0.30)

    for flr, z_flr, z_par in [("2F", Z_2F, Z_2F_PARAPET), ("3F", Z_3F, Z_3F_PARAPET)]:
        create_extruded_poly(f"Wing_{side}_{flr}_Slab", slab_poly, z_flr - 0.15, z_flr + 0.08, col, m_trim)
        create_ribbon_strip(f"Wing_{side}_{flr}_DripBand", ew_balcony_profile(-0.05), ew_balcony_profile(0.05), z_flr - 0.14, z_flr - 0.02, col, m_trim)
        create_ribbon_strip(f"Wing_{side}_{flr}_Parapet", par_outer, par_inner, z_flr + 0.08, z_par, col, m_tile)
        create_ribbon_strip(f"Wing_{side}_{flr}_Coping", cop_outer, cop_inner, z_par, z_par + 0.10, col, m_trim)

    create_extruded_poly(f"Wing_{side}_RoofSoffit", slab_poly, Z_3F_SOFFIT, Z_WING_ROOF - 0.15, col, m_trim)
    create_ribbon_strip(f"Wing_{side}_EaveBand", ew_balcony_profile(-0.06), ew_balcony_profile(0.06), Z_3F_SOFFIT + 0.02, Z_3F_SOFFIT + 0.16, col, m_trim)
    # Non-overlapping West/East wing roof deck partitioned cleanly from South/North wings & Corner pavilions:
    # 1) Main courtyard-flanking span: |X| in [30.50, 44.66], Y in [-12.10, +13.40]
    xd0, xd1 = sorted([x_courtyard, sign * (HALF_W - 0.34)])
    create_box(f"Wing_{side}_RoofDeckMid", xd0, xd1, -12.1, 13.4, Z_WING_ROOF - 0.15, Z_WING_ROOF, col, m_roof)
    # 2) Outer veranda strips alongside South & North corners ONLY where |X| > CORNER_X_INNER (40.0..44.66)
    x_c_in = sign * CORNER_X_INNER
    if sign < 0:
        roof_s_strip = arc_pts(arc_cx, arc_cy_s, max(0.05, r - 0.34), 270.0, 180.0, 10) + [(sign * (HALF_W - 0.34), -12.1), (x_c_in, -12.1), (x_c_in, y_s + 0.34)]
        roof_n_strip = [(x_c_in, 13.4), (sign * (HALF_W - 0.34), 13.4)] + arc_pts(arc_cx, arc_cy_n, max(0.05, r - 0.34), 180.0, 90.0, 10) + [(x_c_in, y_n - 0.34)]
    else:
        roof_s_strip = arc_pts(arc_cx, arc_cy_s, max(0.05, r - 0.34), 270.0, 360.0, 10) + [(sign * (HALF_W - 0.34), -12.1), (x_c_in, -12.1), (x_c_in, y_s + 0.34)]
        roof_n_strip = [(x_c_in, 13.4), (sign * (HALF_W - 0.34), 13.4)] + arc_pts(arc_cx, arc_cy_n, max(0.05, r - 0.34), 0.0, 90.0, 10) + [(x_c_in, y_n - 0.34)]
    create_extruded_poly(f"Wing_{side}_RoofDeckStripS", roof_s_strip, Z_WING_ROOF - 0.15, Z_WING_ROOF, col, m_roof)
    create_extruded_poly(f"Wing_{side}_RoofDeckStripN", roof_n_strip, Z_WING_ROOF - 0.15, Z_WING_ROOF, col, m_roof)
    create_ribbon_strip(f"Wing_{side}_RoofParapet_Out", par_outer, ew_balcony_profile(0.38), Z_WING_ROOF - 0.08, Z_WING_TOP, col, m_tile)
    create_ribbon_strip(f"Wing_{side}_RoofCoping_Out", cop_outer, ew_balcony_profile(0.42), Z_WING_TOP, Z_WING_TOP + 0.09, col, m_trim)
    cpx0, cpx1 = sorted([x_courtyard, x_courtyard + sign * 0.38])
    create_box(f"Wing_{side}_RoofPar_In", cpx0, cpx1, -12.1, 13.4, Z_WING_ROOF - 0.08, Z_WING_TOP, col, m_stucco)
    create_box(f"Wing_{side}_RoofCop_In", cpx0 - 0.04, cpx1 + 0.04, -12.1, 13.4, Z_WING_TOP, Z_WING_TOP + 0.08, col, m_trim)

    flank_len = y_n - y_s
    bay_d = flank_len / 8.0
    col_x = x_outer - sign * 0.24
    for k in range(1, 8):
        cy = y_s + k * bay_d
        for flr, z0, z1 in [("2F", Z_2F_PARAPET + 0.10, Z_3F - 0.15), ("3F", Z_3F_PARAPET + 0.10, Z_3F_SOFFIT)]:
            create_cylinder(f"Col_{side}_{flr}_{k}_Base", col_x, cy, z0, z0 + 0.10, 0.27, 16, col, m_trim)
            create_cylinder(f"Col_{side}_{flr}_{k}_Shaft", col_x, cy, z0 + 0.10, z1 - 0.14, 0.23, 18, col, m_trim)
            create_cylinder(f"Col_{side}_{flr}_{k}_Cap", col_x, cy, z1 - 0.14, z1 - 0.07, 0.27, 16, col, m_trim)
            create_box(f"Col_{side}_{flr}_{k}_Abacus", col_x - 0.29, col_x + 0.29, cy - 0.29, cy + 0.29, z1 - 0.07, z1, col, m_trim)
            # Transverse veranda ceiling coffer beam from column capital to inner veranda wall
            bx0, bx1 = sorted([col_x, x_inner_ver])
            bb.add_box("trim", bx0, bx1, cy - 0.14, cy + 0.14, z1 - 0.16, z1)

    if do_windows:
        win_ys = []
        for b in range(8):
            by0 = y_s + b * bay_d
            by1 = by0 + bay_d
            if b == 0:
                by0 = arc_cy_s + 0.15
            if b == 7:
                by1 = arc_cy_n - 0.15
            sub = by1 - by0
            win_ys.append(by0 + 0.28 * sub)
            win_ys.append(by0 + 0.72 * sub)

        ops_1f = [(uy, 1.32, 1.48, 3.72) for uy in win_ys]
        bb.add_perforated_wall_band("olive_tile", "X", x_outer, sign, arc_cy_s, arc_cy_n, Z_PLINTH, Z_2F - 0.12, recess, ops_1f)
        for uy, w, z0, z1 in ops_1f:
            bb.add_window_unit("X", x_outer, sign, uy, z0, z1, w, cols=2, rows=3, recess=recess, has_sill=True)

        ops_2f = [(uy, 1.32, 5.10, 7.50) for uy in win_ys]
        ops_3f = [(uy, 1.32, 8.90, 11.10) for uy in win_ys]
        bb.add_perforated_wall_band("stucco", "X", x_inner_ver, sign, y_s, y_n, Z_2F + 0.08, Z_3F - 0.15, recess, ops_2f)
        bb.add_perforated_wall_band("stucco", "X", x_inner_ver, sign, y_s, y_n, Z_3F + 0.08, Z_3F_SOFFIT, recess, ops_3f)
        for ops in [ops_2f, ops_3f]:
            for uy, w, z0, z1 in ops:
                bb.add_window_unit("X", x_inner_ver, sign, uy, z0, z1, w, cols=2, rows=3, recess=recess, has_sill=True)

        ct_y0, ct_y1 = -12.1, 13.4
        ct_ys = [ct_y0 + (i + 0.5) * ((ct_y1 - ct_y0) / 6.0) for i in range(6)]
        ops_ct_1f = [(ct_ys[i], 1.55, 1.25, 3.65) for i in [0, 1, 4, 5]]
        ops_ct_1f_with_portal = ops_ct_1f + [(0.65, 2.50, 0.08, 3.55)]
        bb.add_perforated_wall_band("stucco", "X", x_courtyard, -sign, ct_y0, ct_y1, Z_GROUND, Z_2F, recess, ops_ct_1f_with_portal)
        for uy, w, z0, z1 in ops_ct_1f:
            bb.add_window_unit("X", x_courtyard, -sign, uy, z0, z1, w, cols=2, rows=3, recess=recess, has_sill=True)
        # True deep shadowed 1F arched pedestrian tunnel portal (Photo [12], NO glass!)
        bb.add_arched_tunnel_portal("X", x_courtyard, -sign, 0.65, 0.08, 3.55, 2.50, depth=1.15)

        for z_b, z_t, wz0, wz1 in [(Z_2F, Z_3F, 5.15, 7.55), (Z_3F, Z_WING_ROOF, 8.95, 11.15)]:
            ops_ct = [(uy, 1.55, wz0, wz1) for uy in ct_ys]
            bb.add_perforated_wall_band("stucco", "X", x_courtyard, -sign, ct_y0, ct_y1, z_b, z_t, recess, ops_ct)
            for uy, w, z0, z1 in ops_ct:
                bb.add_window_unit("X", x_courtyard, -sign, uy, z0, z1, w, cols=2, rows=3, recess=recess, has_sill=True)
        for zb in [Z_2F - 0.08, Z_3F - 0.08]:
            xa_b, xb_b = sorted([x_courtyard + sign * 0.02, x_courtyard - sign * 0.06])
            bb.add_box("trim", xa_b, xb_b, ct_y0, ct_y1, zb, zb + 0.16)


def build_giant_banded_column(name, cx, cy, z0, z1, col, mats):
    """Art Deco horizontally-banded giant column (變體柱) with stepped plinth, deep recessed rings, and 3-tier capital."""
    m_tile = mats["olive_tile"]
    m_trim = mats["trim"]
    cap_h = 0.56
    base_h = 0.34
    shaft_top = z1 - cap_h
    # 2-tier stepped plinth base
    create_box(f"{name}_Plinth1", cx - 0.54, cx + 0.54, cy - 0.54, cy + 0.54, z0, z0 + 0.18, col, m_trim)
    create_box(f"{name}_Plinth2", cx - 0.48, cx + 0.48, cy - 0.48, cy + 0.48, z0 + 0.18, z0 + base_h, col, m_trim)
    # Deep recessed inner core shaft (0.37m half-width -> 0.11m deep shadow grooves between rings!)
    create_box(f"{name}_Core", cx - 0.37, cx + 0.37, cy - 0.37, cy + 0.37, z0 + base_h, shaft_top, col, m_tile)
    n_bands = 11
    h_span = shaft_top - (z0 + base_h)
    step = h_span / n_bands
    for i in range(n_bands):
        bz0 = z0 + base_h + i * step + 0.08
        bz1 = bz0 + step * 0.46
        create_box(f"{name}_Band_{i+1}", cx - 0.48, cx + 0.48, cy - 0.48, cy + 0.48, bz0, bz1, col, m_trim)
    # 3-tier stepped Art Deco capital
    create_box(f"{name}_Cap1", cx - 0.46, cx + 0.46, cy - 0.46, cy + 0.46, shaft_top, shaft_top + 0.16, col, m_trim)
    create_box(f"{name}_Cap2", cx - 0.52, cx + 0.52, cy - 0.52, cy + 0.52, shaft_top + 0.16, shaft_top + 0.34, col, m_trim)
    create_box(f"{name}_Cap3", cx - 0.58, cx + 0.58, cy - 0.58, cy + 0.58, shaft_top + 0.34, z1, col, m_trim)


def build_diamond_spandrel(name, cx, y_face, z_mid, facing_sign, col, mats):
    """3D beveled diamond relief spandrel (菱形壁飾) with molded frame, dark recessed field, and faceted nested lozenge."""
    m_trim = mats["trim"]
    m_tile = mats["olive_tile"]
    y0, y1 = sorted([y_face, y_face + facing_sign * 0.16])
    create_box(f"{name}_Frame", cx - 0.98, cx + 0.98, y0, y1, z_mid - 0.48, z_mid + 0.48, col, m_trim)
    y_in0, y_in1 = sorted([y_face + facing_sign * 0.04, y_face + facing_sign * 0.17])
    create_box(f"{name}_Back", cx - 0.82, cx + 0.82, y_in0, y_in1, z_mid - 0.35, z_mid + 0.35, col, m_tile)

    def add_lozenge(sub_name, dx, dz, d0, d1, top_scale, mat):
        mesh = bpy.data.meshes.new(sub_name)
        bm = bmesh.new()
        dy0 = y_face + facing_sign * d0
        dy1 = y_face + facing_sign * d1
        v_b = [
            bm.verts.new((cx, dy0, z_mid + dz)),
            bm.verts.new((cx + dx, dy0, z_mid)),
            bm.verts.new((cx, dy0, z_mid - dz)),
            bm.verts.new((cx - dx, dy0, z_mid)),
        ]
        v_t = [
            bm.verts.new((cx, dy1, z_mid + dz * top_scale)),
            bm.verts.new((cx + dx * top_scale, dy1, z_mid)),
            bm.verts.new((cx, dy1, z_mid - dz * top_scale)),
            bm.verts.new((cx - dx * top_scale, dy1, z_mid)),
        ]
        bm.faces.new(v_t)
        bm.faces.new(v_b[::-1])
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new([v_b[i], v_b[j], v_t[j], v_t[i]])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.normal_update()
        generate_box_uvs(bm)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(sub_name, mesh)
        col.objects.link(obj)
        obj.data.materials.append(mat)

    add_lozenge(f"{name}_DiamondOuter", 0.72, 0.32, 0.10, 0.25, 0.68, m_trim)
    add_lozenge(f"{name}_DiamondInner", 0.38, 0.17, 0.24, 0.31, 0.45, m_trim)


def build_central_block(side_label, y_front, y_back, facing_sign, has_porte, col, mats, bb, do_windows):
    m_tile = mats["olive_tile"]
    m_granite = mats["granite"]
    m_trim = mats["trim"]
    m_roof = mats["roof"]
    recess = 0.24

    def y_in(d):
        return y_front - facing_sign * d

    y_recess = y_in(1.35)
    y_col = y_in(0.55)
    y_4f = y_in(0.85)

    y_core_front = y_recess - facing_sign * (recess if do_windows else 0.0)
    yb0, yb1 = sorted([y_core_front, y_back])
    if has_porte:
        create_box(f"Center_{side_label}_Core_1F", -CENTER_HALF_W, CENTER_HALF_W, yb0, yb1, Z_GROUND, Z_PORTE_TOP, col, m_granite)
        create_box(f"Center_{side_label}_Core_23F", -TOWER_INNER_X, TOWER_INNER_X, yb0, yb1, Z_PORTE_TOP, Z_WING_TOP, col, m_tile)
    else:
        create_box(f"Center_{side_label}_Core_Plinth", -CENTER_HALF_W, CENTER_HALF_W, yb0, yb1, Z_GROUND, Z_PLINTH, col, m_granite)
        create_box(f"Center_{side_label}_Core_123F", -TOWER_INNER_X, TOWER_INNER_X, yb0, yb1, Z_PLINTH, Z_WING_TOP, col, m_tile)
        # 3 stepped granite treads at North rear entrance (cleanly without porte-cochere)
        for s_i in range(3):
            ex = (2 - s_i) * 0.34
            yn0, yn1 = sorted([y_front, y_front + facing_sign * (1.25 + ex)])
            create_box(f"Center_{side_label}_EntryStep_{s_i+1}", -6.1 - ex * 0.5, 6.1 + ex * 0.5, yn0, yn1, s_i * 0.15, (s_i + 1) * 0.15, col, m_granite)
        yl0, yl1 = sorted([y_recess, y_front + facing_sign * 0.18])
        create_box(f"Center_{side_label}_ColLedge", -TOWER_INNER_X, TOWER_INNER_X, yl0, yl1, Z_2F - 0.15, Z_2F + 0.35, col, m_trim)

    y_4f_back = y_4f - facing_sign * (recess if do_windows else 0.0)
    y4a, y4b = sorted([y_4f_back, y_back])
    create_box(f"Center_{side_label}_4F_Wall", -TOWER_INNER_X, TOWER_INNER_X, y4a, y4b, Z_WING_TOP - 0.1, Z_CENTER_4F_TOP - 0.75, col, m_tile)
    y4ra, y4rb = sorted([y_4f, y_back])
    build_parapet_ring(f"Center_{side_label}_4F_Roof", -TOWER_INNER_X, TOWER_INNER_X, y4ra, y4rb, Z_CENTER_4F_TOP - 0.6, Z_CENTER_4F_TOP, 0.38, col, m_tile, m_trim, m_roof)

    tw_depth = 5.6 if has_porte else (CENTER_N_PROJ + 1.2)
    y_tw_front = y_front - facing_sign * (recess if do_windows else 0.0)
    yt0, yt1 = sorted([y_tw_front, y_in(tw_depth)])
    ytr0, ytr1 = sorted([y_front, y_in(tw_depth)])
    for wside, x0, x1 in [("W", -CENTER_HALF_W, -TOWER_INNER_X), ("E", TOWER_INNER_X, CENTER_HALF_W)]:
        x_sign = -1.0 if wside == "W" else 1.0
        # On North projection, inset outer X face by recess so genuine recessed side-cheek windows sit cleanly
        xm0 = x0 + (recess if (not has_porte and do_windows and wside == "W") else 0.0)
        xm1 = x1 - (recess if (not has_porte and do_windows and wside == "E") else 0.0)
        if has_porte:
            create_box(f"Center_{side_label}_Tower_{wside}_1F", xm0, xm1, yt0, yt1, Z_GROUND, Z_PORTE_TOP, col, m_granite)
            create_box(f"Center_{side_label}_Tower_{wside}_Upper", xm0, xm1, yt0, yt1, Z_PORTE_TOP, Z_TOWER_TOP - 0.70, col, m_tile)
        else:
            create_box(f"Center_{side_label}_Tower_{wside}_Plinth", x0, x1, yt0, yt1, Z_GROUND, Z_PLINTH, col, m_granite)
            create_box(f"Center_{side_label}_Tower_{wside}_Upper", xm0, xm1, yt0, yt1, Z_PLINTH, Z_TOWER_TOP - 0.70, col, m_tile)
            if do_windows:
                x_cheek = x0 if wside == "W" else x1
                y_cheek_u = HALF_D + 0.5 * CENTER_N_PROJ
                for z_b, z_t, wz0, wz1 in [
                    (Z_PLINTH, Z_2F, 1.45, 3.75),
                    (Z_2F, Z_3F, 5.55, 7.80),
                    (Z_3F, Z_WING_TOP, 9.10, 11.30),
                    (Z_WING_TOP, Z_TOWER_TOP - 0.55, 12.85, 14.95),
                ]:
                    bb.add_perforated_wall_band("olive_tile", "X", x_cheek, x_sign, HALF_D, y_front, z_b, z_t, recess, [(y_cheek_u, 1.35, wz0, wz1)])
                    bb.add_window_unit("X", x_cheek, x_sign, y_cheek_u, wz0, wz1, 1.35, cols=2, rows=3, recess=recess, has_sill=True)
        build_parapet_ring(f"Center_{side_label}_Tower_{wside}_Top", x0, x1, ytr0, ytr1, Z_TOWER_TOP - 0.55, Z_TOWER_TOP, 0.36, col, m_tile, m_trim, m_roof)
        yc0, yc1 = sorted([y_front + facing_sign * 0.08, y_in(tw_depth)])
        create_box(f"Center_{side_label}_Tower_{wside}_Band", x0 - 0.06, x1 + 0.06, yc0, yc1, 12.18, 12.42, col, m_trim)
        # Stepped stone cap cornice at Z=15.60..15.80 just below the 16.5m parapet (below z_deck-0.15=15.80!)
        ycap0, ycap1 = sorted([y_front + facing_sign * 0.12, y_in(tw_depth)])
        create_box(f"Center_{side_label}_Tower_{wside}_CapCornice1", x0 - 0.08, x1 + 0.08, ycap0, ycap1, 15.58, 15.69, col, m_trim)
        ycap2_0, ycap2_1 = sorted([y_front + facing_sign * 0.18, y_in(tw_depth)])
        create_box(f"Center_{side_label}_Tower_{wside}_CapCornice2", x0 - 0.14, x1 + 0.14, ycap2_0, ycap2_1, 15.69, 15.80, col, m_trim)
        # Authentic vertical fluted/stepped corner channels framing the 1F-4F window stack
        z_pil_bot = Z_PORTE_TOP if has_porte else Z_PLINTH
        ypil0, ypil1 = sorted([y_front, y_front + facing_sign * 0.12])
        create_box(f"Center_{side_label}_Tower_{wside}_CornerPilL", x0, x0 + 0.52, ypil0, ypil1, z_pil_bot, 15.58, col, m_tile)
        create_box(f"Center_{side_label}_Tower_{wside}_CornerPilR", x1 - 0.52, x1, ypil0, ypil1, z_pil_bot, 15.58, col, m_tile)
        # Subtle inner vertical stepped channel trim strips
        ych0, ych1 = sorted([y_front, y_front + facing_sign * 0.06])
        create_box(f"Center_{side_label}_Tower_{wside}_ChanL", x0 + 0.52, x0 + 0.66, ych0, ych1, z_pil_bot, 15.58, col, m_trim)
        create_box(f"Center_{side_label}_Tower_{wside}_ChanR", x1 - 0.66, x1 - 0.52, ych0, ych1, z_pil_bot, 15.58, col, m_trim)

        if do_windows:
            cx_tw = 0.5 * (x0 + x1)
            m_1f = "granite" if has_porte else "olive_tile"
            z_1f_top = Z_PORTE_TOP if has_porte else Z_2F
            if not has_porte:
                bb.add_perforated_wall_band("granite", "Y", y_front, facing_sign, x0, x1, Z_GROUND, Z_PLINTH, recess, [])
            z_1f_bot = Z_GROUND if has_porte else Z_PLINTH
            bb.add_perforated_wall_band(m_1f, "Y", y_front, facing_sign, x0, x1, z_1f_bot, z_1f_top, recess, [(cx_tw, 1.35, 1.45, 3.75)])
            bb.add_window_unit("Y", y_front, facing_sign, cx_tw, 1.45, 3.75, 1.35, cols=2, rows=3, recess=recess)
            bb.add_perforated_wall_band("olive_tile", "Y", y_front, facing_sign, x0, x1, z_1f_top, Z_3F, recess, [(cx_tw, 1.35, 5.75, 7.85)])
            bb.add_window_unit("Y", y_front, facing_sign, cx_tw, 5.75, 7.85, 1.35, cols=2, rows=3, recess=recess)
            bb.add_perforated_wall_band("olive_tile", "Y", y_front, facing_sign, x0, x1, Z_3F, Z_WING_TOP, recess, [(cx_tw, 1.35, 9.15, 11.35)])
            bb.add_window_unit("Y", y_front, facing_sign, cx_tw, 9.15, 11.35, 1.35, cols=2, rows=3, recess=recess)
            bb.add_perforated_wall_band("olive_tile", "Y", y_front, facing_sign, x0, x1, Z_WING_TOP, Z_TOWER_TOP - 0.55, recess, [(cx_tw, 1.24, 12.85, 15.10)])
            bb.add_arched_window("Y", y_front, facing_sign, cx_tw, 12.85, 15.10, 1.24, depth=recess - 0.02)

    col_z0 = Z_PORTE_TOP if has_porte else (Z_2F + 0.35)
    for idx, cx in enumerate([-2.15, 2.15]):
        build_giant_banded_column(f"Center_{side_label}_GiantCol_{idx+1}", cx, y_col, col_z0, 11.65, col, mats)

    y_beam0, y_beam1 = sorted([y_front + facing_sign * 0.06, y_recess])
    create_box(f"Center_{side_label}_RibBeam_Base", -TOWER_INNER_X, TOWER_INNER_X, y_beam0, y_beam1, 11.65, 12.45, col, m_trim)
    for r_i, rz in enumerate([11.72, 11.98, 12.24]):
        yr0, yr1 = sorted([y_front + facing_sign * 0.06, y_front + facing_sign * 0.20])
        create_box(f"Center_{side_label}_Rib_{r_i+1}", -TOWER_INNER_X, TOWER_INNER_X, yr0, yr1, rz, rz + 0.11, col, m_trim)
    # Crisp top drip cornice capping the ribbed entablature beam
    yc_top0, yc_top1 = sorted([y_front + facing_sign * 0.06, y_front + facing_sign * 0.24])
    create_box(f"Center_{side_label}_RibCap", -TOWER_INNER_X, TOWER_INNER_X, yc_top0, yc_top1, 12.40, 12.50, col, m_trim)

    for sp_i, cx in enumerate([-4.08, 0.0, 4.08]):
        build_diamond_spandrel(f"Center_{side_label}_Spandrel_{sp_i+1}", cx, y_recess, 8.65, facing_sign, col, mats)

    if do_windows:
        m_1f = "granite" if has_porte else "olive_tile"
        ops_1f = [(-4.08, 1.65, 0.50, 3.85), (0.0, 2.50, 0.50, 4.05), (4.08, 1.65, 0.50, 3.85)]
        bb.add_perforated_wall_band(m_1f, "Y", y_recess, facing_sign, -TOWER_INNER_X, TOWER_INNER_X, Z_GROUND, Z_PORTE_TOP if has_porte else Z_2F, recess, ops_1f)
        for ux, w, z0, z1 in ops_1f:
            bb.add_window_unit("Y", y_recess, facing_sign, ux, z0, z1, w, cols=2, rows=4, recess=recess, has_sill=False, is_door=True)

        ops_2f = [(-4.08, 1.85, 5.85, 8.05), (0.0, 2.35, 5.85, 8.05), (4.08, 1.85, 5.85, 8.05)]
        ops_3f = [(-4.08, 1.85, 9.25, 11.30), (0.0, 2.35, 9.25, 11.30), (4.08, 1.85, 9.25, 11.30)]
        bb.add_perforated_wall_band("olive_tile", "Y", y_recess, facing_sign, -TOWER_INNER_X, TOWER_INNER_X, Z_PORTE_TOP if has_porte else Z_2F, 8.65, recess, ops_2f)
        bb.add_perforated_wall_band("olive_tile", "Y", y_recess, facing_sign, -TOWER_INNER_X, TOWER_INNER_X, 8.65, 11.65, recess, ops_3f)
        for ops in [ops_2f, ops_3f]:
            for ux, w, z0, z1 in ops:
                bb.add_window_unit("Y", y_recess, facing_sign, ux, z0, z1, w, cols=3, rows=3, recess=recess, has_sill=True)

        ops_4f = [(-4.08, 2.25, 12.80, 14.95), (0.0, 2.65, 12.80, 14.95), (4.08, 2.25, 12.80, 14.95)]
        bb.add_perforated_wall_band("olive_tile", "Y", y_4f, facing_sign, -TOWER_INNER_X, TOWER_INNER_X, Z_WING_TOP - 0.1, Z_CENTER_4F_TOP - 0.6, recess, ops_4f)
        for ux, w, z0, z1 in ops_4f:
            bb.add_window_unit("Y", y_4f, facing_sign, ux, z0, z1, w, cols=3, rows=2, recess=recess, has_sill=True)


def build_porte_cochere(col, mats):
    m_granite = mats["granite"]
    m_trim = mats["trim"]
    m_roof = mats["roof"]

    y_c_front = -HALF_D - CENTER_S_PROJ
    y_p_front = y_c_front - PORTE_DEPTH

    # Flush E-W automobile drive-through lane (NO steps blocking East/West sides! Matches Photos [1], [2], [6])
    # South front-only pedestrian steps strictly within [-PORTE_HALF_W, +PORTE_HALF_W] (Y < y_p_front)
    for s_i in range(3):
        z0 = s_i * 0.12
        z1 = (s_i + 1) * 0.12
        ex = (2 - s_i) * 0.34
        create_box(
            f"Porte_FrontStep_{s_i+1}",
            -PORTE_HALF_W - 0.08, PORTE_HALF_W + 0.08,
            y_p_front - 0.25 - ex, y_p_front + 1.45,
            z0, z1, col, m_granite
        )

    # Interior vestibule steps behind the E-W drive-through lane leading up to 1F entrance doors
    for s_i in range(4):
        z0 = s_i * 0.12
        z1 = (s_i + 1) * 0.12
        ex = (3 - s_i) * 0.30
        create_box(
            f"Porte_VestibuleStep_{s_i+1}",
            -PORTE_HALF_W, PORTE_HALF_W,
            y_c_front - 1.55 - ex, y_c_front + 0.8,
            z0, z1, col, m_granite
        )

    pier_xs = [-6.5, -2.65, 1.45, 5.3]
    for i, px in enumerate(pier_xs):
        create_box(f"Porte_Pier_{i+1}_Base", px - 0.08, px + 1.28, y_p_front - 0.08, y_p_front + 1.38, 0.36, 0.82, col, m_granite)
        for c_i in range(5):
            cz0 = 0.82 + c_i * 0.672
            cz1 = cz0 + 0.635
            create_box(f"Porte_Pier_{i+1}_Course_{c_i+1}", px, px + 1.20, y_p_front, y_p_front + 1.30, cz0, cz1, col, m_granite)
            if c_i < 4:
                create_box(f"Porte_Pier_{i+1}_Groove_{c_i+1}", px + 0.04, px + 1.16, y_p_front + 0.04, y_p_front + 1.26, cz1, cz0 + 0.672, col, m_granite)
        create_box(f"Porte_Pier_{i+1}_Cap", px - 0.08, px + 1.28, y_p_front - 0.08, y_p_front + 1.38, 4.18, 4.38, col, m_trim)

    for side, px0, px1 in [("W", -6.5, -5.3), ("E", 5.3, 6.5)]:
        create_box(f"Porte_RearPier_{side}", px0, px1, y_c_front - 1.4, y_c_front + 0.2, 0.0, 4.38, col, m_granite)

    # Stop entablature 0.15m below z_deck=5.15 so zero coplanar overlap with Porte_Terrace_RoofDeck
    create_box("Porte_Entablature", -PORTE_HALF_W, PORTE_HALF_W, y_p_front, y_c_front + 0.8, 4.38, 5.00, col, m_granite)
    for bx in [-2.05, 2.05]:
        create_box(f"Porte_SoffitBeamX_{bx:.1f}", bx - 0.22, bx + 0.22, y_p_front + 1.2, y_c_front, 4.18, 4.40, col, m_trim)
    create_box("Porte_SoffitBeamY", -5.4, 5.4, y_p_front + 4.8, y_p_front + 5.25, 4.18, 4.40, col, m_trim)

    # Perimeter granite/terrazzo cornice band (S, W, E only) so it doesn't cover the roof deck!
    create_box("Porte_Cornice_S", -PORTE_HALF_W - 0.14, PORTE_HALF_W + 0.14, y_p_front - 0.14, y_p_front + 0.36, 5.02, 5.18, col, m_trim)
    create_box("Porte_Cornice_W", -PORTE_HALF_W - 0.14, -PORTE_HALF_W + 0.36, y_p_front - 0.14, y_c_front + 0.8, 5.02, 5.18, col, m_trim)
    create_box("Porte_Cornice_E", PORTE_HALF_W - 0.36, PORTE_HALF_W + 0.14, y_p_front - 0.14, y_c_front + 0.8, 5.02, 5.18, col, m_trim)
    build_parapet_ring("Porte_Terrace", -PORTE_HALF_W, PORTE_HALF_W, y_p_front, y_c_front + 0.8, 5.15, Z_PORTE_TOP, 0.36, col, m_granite, m_trim, m_roof, sides="SWE")


def build_building(mats, do_windows=True):
    col = get_or_create_collection("ExecutiveYuan_1940")
    bb = BatchBuilder(col, mats)
    m_tile = mats["olive_tile"]
    m_granite = mats["granite"]
    m_trim = mats["trim"]
    m_stucco = mats["stucco"]
    m_roof = mats["roof"]
    recess = 0.22

    create_box("Ground_Plaza", -95.0, 95.0, -85.0, 85.0, -0.25, 0.0, col, mats["ground"])

    for side, sign in [("W", -1.0), ("E", 1.0)]:
        build_south_wing_colonnade(side, sign, col, mats, bb, do_windows)
    for side, sign in [("W", -1.0), ("E", 1.0)]:
        build_ew_flank_colonnade(side, sign, col, mats, bb, do_windows)

    for side, sign in [("W", -1.0), ("E", 1.0)]:
        cx_out = sign * (HALF_W - CORNER_STEP)
        cx_in = sign * (HALF_W - WING_EW_THICK)
        x0, x1 = sorted([cx_out, cx_in])
        outer_side_char = "W" if sign < 0 else "E"

        ys0, ys1 = -(HALF_D - CORNER_STEP), -HALF_D + WING_S_DEPTH
        create_box(f"Corner_S{side}_Plinth", x0, x1, ys0, ys1, Z_GROUND, Z_PLINTH, col, m_granite)
        xb0 = x0 + (recess if (do_windows and sign < 0) else 0.0)
        xb1 = x1 - (recess if (do_windows and sign > 0) else 0.0)
        ysb0 = ys0 + (recess if do_windows else 0.0)
        create_box(f"Corner_S{side}_Mass", xb0, xb1, ysb0, ys1, Z_PLINTH, Z_WING_ROOF - 0.15, col, m_tile)
        for z_b in [Z_2F - 0.12, Z_3F - 0.12, Z_3F_SOFFIT]:
            create_box(f"Corner_S{side}_Band_{z_b:.1f}", x0 - 0.05, x1 + 0.05, ys0 - 0.05, ys1, z_b, z_b + 0.22, col, m_trim)
        build_parapet_ring(f"Corner_S{side}_Roof", x0, x1, ys0, ys1, Z_WING_ROOF, Z_WING_TOP, 0.38, col, m_tile, m_trim, m_roof, sides="S" + outer_side_char, has_deck=False)
        # Non-overlapping outer SW/SE corner roof square ONLY where |X| in [CORNER_X_INNER, HALF_W-CORNER_STEP] & Y in [ys0, CORNER_Y_SOUTH+0.34]
        csx0, csx1 = sorted([sign * CORNER_X_INNER, cx_out])
        create_box(f"Corner_S{side}_RoofDeckOnly", csx0, csx1, ys0, CORNER_Y_SOUTH + 0.34, Z_WING_ROOF - 0.15, Z_WING_ROOF, col, m_roof)

        if do_windows:
            ux_c = sign * 41.92
            uy_c = -23.82
            sx_a, sx_b = sorted([sign * CORNER_X_INNER, cx_out])
            for z_b, z_t, wz0, wz1 in [
                (Z_PLINTH, Z_2F - 0.12, 1.48, 3.72),
                (Z_2F + 0.10, Z_3F - 0.12, 5.10, 7.50),
                (Z_3F + 0.10, Z_3F_SOFFIT, 8.90, 11.10),
            ]:
                bb.add_perforated_wall_band("olive_tile", "Y", ys0, -1.0, sx_a, sx_b, z_b, z_t, recess, [(ux_c, 1.40, wz0, wz1)])
                bb.add_window_unit("Y", ys0, -1.0, ux_c, wz0, wz1, 1.40, cols=2, rows=3, recess=recess)
                bb.add_perforated_wall_band("olive_tile", "X", cx_out, sign, ys0, CORNER_Y_SOUTH, z_b, z_t, recess, [(uy_c, 1.40, wz0, wz1)])
                bb.add_window_unit("X", cx_out, sign, uy_c, wz0, wz1, 1.40, cols=2, rows=3, recess=recess)

        yn0, yn1 = HALF_D - WING_N_DEPTH, HALF_D
        create_box(f"Corner_N{side}_Plinth", x0, x1, yn0, yn1, Z_GROUND, Z_PLINTH, col, m_granite)
        ynb1 = yn1 - (recess if do_windows else 0.0)
        create_box(f"Corner_N{side}_Mass", xb0, xb1, yn0, ynb1, Z_PLINTH, Z_WING_ROOF - 0.15, col, m_tile)
        for z_b in [Z_2F - 0.12, Z_3F - 0.12, Z_3F_SOFFIT]:
            create_box(f"Corner_N{side}_Band_{z_b:.1f}", x0 - 0.05, x1 + 0.05, yn0, yn1 + 0.05, z_b, z_b + 0.22, col, m_trim)
        build_parapet_ring(f"Corner_N{side}_Roof", x0, x1, yn0, yn1, Z_WING_ROOF, Z_WING_TOP, 0.38, col, m_tile, m_trim, m_roof, sides="N" + outer_side_char, has_deck=False)
        # Non-overlapping outer NW/NE corner roof square ONLY where |X| in [CORNER_X_INNER, HALF_W-CORNER_STEP] & Y in [CORNER_Y_NORTH-0.34, yn1]
        cnx0, cnx1 = sorted([sign * CORNER_X_INNER, cx_out])
        create_box(f"Corner_N{side}_RoofDeckOnly", cnx0, cnx1, CORNER_Y_NORTH - 0.34, yn1, Z_WING_ROOF - 0.15, Z_WING_ROOF, col, m_roof)

        if do_windows:
            ux_c = sign * 41.92
            uy_c = 23.90
            sx_a, sx_b = sorted([sign * CORNER_X_INNER, cx_out])
            for z_b, z_t, wz0, wz1 in [
                (Z_PLINTH, Z_2F - 0.12, 1.48, 3.72),
                (Z_2F + 0.10, Z_3F - 0.12, 5.10, 7.50),
                (Z_3F + 0.10, Z_3F_SOFFIT, 8.90, 11.10),
            ]:
                bb.add_perforated_wall_band("olive_tile", "Y", yn1, 1.0, sx_a, sx_b, z_b, z_t, recess, [(ux_c, 1.40, wz0, wz1)])
                bb.add_window_unit("Y", yn1, 1.0, ux_c, wz0, wz1, 1.40, cols=2, rows=3, recess=recess)
                bb.add_perforated_wall_band("olive_tile", "X", cx_out, sign, CORNER_Y_NORTH, yn1, z_b, z_t, recess, [(uy_c, 1.40, wz0, wz1)])
                bb.add_window_unit("X", cx_out, sign, uy_c, wz0, wz1, 1.40, cols=2, rows=3, recess=recess)

    yn0, yn1 = HALF_D - WING_N_DEPTH, HALF_D
    for side, sign, sx0, sx1 in [("W", -1.0, -CORNER_X_INNER, -CENTER_HALF_W), ("E", 1.0, CENTER_HALF_W, CORNER_X_INNER)]:
        create_box(f"Wing_N_{side}_Plinth", sx0, sx1, yn0, yn1, Z_GROUND, Z_PLINTH, col, m_granite)
        yn_b0 = yn0 + (recess if do_windows else 0.0)
        yn_b1 = yn1 - (recess if do_windows else 0.0)
        create_box(f"Wing_N_{side}_Mass", sx0, sx1, yn_b0, yn_b1, Z_PLINTH, Z_WING_ROOF - 0.15, col, m_tile)
        for z_b in [Z_2F - 0.10, Z_3F - 0.10, Z_3F_SOFFIT]:
            create_box(f"Wing_N_{side}_Band_{z_b:.1f}", sx0, sx1, yn1 - 0.05, yn1 + 0.06, z_b, z_b + 0.18, col, m_trim)
        build_parapet_ring(f"Wing_N_{side}_Roof", sx0, sx1, yn0, yn1, Z_WING_ROOF, Z_WING_TOP, 0.38, col, m_tile, m_trim, m_roof, sides="NS")

        if do_windows:
            w_len = sx1 - sx0
            bay_w = w_len / 7.0
            win_xs = []
            for b in range(7):
                bx0 = sx0 + b * bay_w
                win_xs.append(bx0 + 0.28 * bay_w)
                win_xs.append(bx0 + 0.72 * bay_w)
            for z_b, z_t, wz0, wz1 in [
                (Z_PLINTH, Z_2F - 0.10, 1.48, 3.72),
                (Z_2F + 0.08, Z_3F - 0.10, 5.10, 7.50),
                (Z_3F + 0.08, Z_3F_SOFFIT, 8.90, 11.10),
            ]:
                ops_n = [(ux, 1.24, wz0, wz1) for ux in win_xs]
                bb.add_perforated_wall_band("olive_tile", "Y", yn1, 1.0, sx0, sx1, z_b, z_t, recess, ops_n)
                for ux, w, z0, z1 in ops_n:
                    bb.add_window_unit("Y", yn1, 1.0, ux, z0, z1, w, cols=2, rows=3, recess=recess)

            ct_x0, ct_x1 = sorted([sign * SPINE_HALF_W, sign * (HALF_W - WING_EW_THICK)])
            ct_xs = [ct_x0 + (i + 0.5) * ((ct_x1 - ct_x0) / 5.0) for i in range(5)]
            for z_b, z_t, wz0, wz1 in [
                (Z_GROUND, Z_2F, 1.25, 3.65),
                (Z_2F, Z_3F, 5.15, 7.55),
                (Z_3F, Z_WING_ROOF, 8.95, 11.15),
            ]:
                ops_ct = [(ux, 1.55, wz0, wz1) for ux in ct_xs]
                bb.add_perforated_wall_band("stucco", "Y", yn0, -1.0, ct_x0, ct_x1, z_b, z_t, recess, ops_ct)
                for ux, w, z0, z1 in ops_ct:
                    bb.add_window_unit("Y", yn0, -1.0, ux, z0, z1, w, cols=2, rows=3, recess=recess)
            for zb in [Z_2F - 0.08, Z_3F - 0.08]:
                bb.add_box("trim", ct_x0, ct_x1, yn0 - 0.06, yn0 + 0.02, zb, zb + 0.16)

    sp_x_back = SPINE_HALF_W - (recess if do_windows else 0.0)
    create_box("Central_Spine_Base", -sp_x_back, sp_x_back, -12.1, 13.4, Z_GROUND, Z_WING_ROOF - 0.15, col, m_stucco)
    build_parapet_ring("Central_Spine_Roof", -SPINE_HALF_W, SPINE_HALF_W, -12.1, 13.4, Z_WING_ROOF, Z_WING_TOP, 0.38, col, m_stucco, m_trim, m_roof, sides="WE")

    if do_windows:
        for sign in [-1.0, 1.0]:
            x_sp = sign * SPINE_HALF_W
            for y_seg0, y_seg1, ys_list in [
                (-12.1, -1.65, [-9.4, -4.3]),
                (2.95, 13.4, [5.6, 10.7]),
            ]:
                for z_b, z_t, wz0, wz1 in [
                    (Z_GROUND, Z_2F, 1.25, 3.65),
                    (Z_2F, Z_3F, 5.15, 7.55),
                    (Z_3F, Z_WING_ROOF, 8.95, 11.15),
                ]:
                    ops_sp = [(uy, 1.65, wz0, wz1) for uy in ys_list]
                    bb.add_perforated_wall_band("stucco", "X", x_sp, sign, y_seg0, y_seg1, z_b, z_t, recess, ops_sp)
                    for uy, w, z0, z1 in ops_sp:
                        bb.add_window_unit("X", x_sp, sign, uy, z0, z1, w, cols=2, rows=3, recess=recess)

    cl_x = 7.8
    cl_xb = cl_x - (recess if do_windows else 0.0)
    create_box("Central_Clerestory_Base", -cl_xb, cl_xb, -14.2, 15.2, Z_WING_ROOF, Z_CLERESTORY_TOP - 0.60, col, m_tile)
    build_parapet_ring("Central_Clerestory_Roof", -cl_x, cl_x, -14.2, 15.2, Z_CLERESTORY_TOP - 0.45, Z_CLERESTORY_TOP, 0.34, col, m_tile, m_trim, m_roof)
    # Projecting concrete eave band & continuous ribbon window sill along Auditorium clerestory
    create_box("Central_Clerestory_EaveW", -cl_x - 0.18, -cl_x + 0.04, -14.34, 15.34, Z_CLERESTORY_TOP - 0.56, Z_CLERESTORY_TOP - 0.40, col, m_trim)
    create_box("Central_Clerestory_EaveE", cl_x - 0.04, cl_x + 0.18, -14.34, 15.34, Z_CLERESTORY_TOP - 0.56, Z_CLERESTORY_TOP - 0.40, col, m_trim)
    create_box("Central_Clerestory_SillW", -cl_x - 0.10, -cl_x + 0.04, -14.2, 15.2, 12.78, 12.90, col, m_trim)
    create_box("Central_Clerestory_SillE", cl_x - 0.04, cl_x + 0.10, -14.2, 15.2, 12.78, 12.90, col, m_trim)
    if do_windows:
        cl_ys = [-11.5 + i * 4.7 for i in range(6)]
        ops_cl = [(uy, 3.6, 12.90, 14.20) for uy in cl_ys]
        for sign in [-1.0, 1.0]:
            bb.add_perforated_wall_band("olive_tile", "X", sign * cl_x, sign, -14.2, 15.2, Z_WING_ROOF, Z_CLERESTORY_TOP - 0.45, recess, ops_cl)
            for uy, w, z0, z1 in ops_cl:
                bb.add_window_unit("X", sign * cl_x, sign, uy, z0, z1, w, cols=4, rows=2, recess=recess, has_sill=True)

    for side, sign in [("W", -1.0), ("E", 1.0)]:
        x_face = sign * (SPINE_HALF_W + 2.4)
        tx0, tx1 = sorted([sign * SPINE_HALF_W, x_face])
        create_box(f"Courtyard_{side}_StairTower", tx0, tx1, -1.65, 2.95, Z_GROUND, Z_STAIR_TOWER_TOP - 0.60, col, m_stucco)
        build_parapet_ring(f"Courtyard_{side}_StairRoof", tx0, tx1, -1.65, 2.95, Z_STAIR_TOWER_TOP - 0.45, Z_STAIR_TOWER_TOP, 0.30, col, m_stucco, m_trim, m_roof)
        # Projecting 0.16m concrete cornice/drip-edge below stair tower parapet (cleanly below z_deck-0.15!)
        create_box(f"Courtyard_{side}_StairCornice", tx0 - 0.16, tx1 + 0.16, -1.81, 3.11, Z_STAIR_TOWER_TOP - 0.72, Z_STAIR_TOWER_TOP - 0.60, col, m_trim)
        if do_windows:
            for pz in [2.65, 6.25, 9.85, 13.45]:
                bb.add_porthole("X", x_face, sign, 0.65, pz, 0.56)

    for side, sign in [("W", -1.0), ("E", 1.0)]:
        cx0, cx1 = sorted([sign * (SPINE_HALF_W + 0.1), sign * (HALF_W - WING_EW_THICK - 0.1)])
        create_box(f"Courtyard_{side}_Paving", cx0, cx1, -12.0, 13.3, 0.0, 0.08, col, m_trim)
        px_mid = 0.5 * (cx0 + cx1)
        create_box(f"Courtyard_{side}_PlanterCurb", px_mid - 4.5, px_mid + 4.5, -5.5, 6.8, 0.08, 0.42, col, m_stucco)
        create_box(f"Courtyard_{side}_PlanterSoil", px_mid - 4.1, px_mid + 4.1, -5.1, 6.4, 0.10, 0.34, col, mats["ground"])
        # Courtyard corner rainwater downspouts & roof scupper hopper boxes (4 inner corners per courtyard)
        for dx, dy in [
            (sign * (SPINE_HALF_W + 0.12), -11.98),
            (sign * (SPINE_HALF_W + 0.12), 13.28),
            (sign * (HALF_W - WING_EW_THICK - 0.12), -11.98),
            (sign * (HALF_W - WING_EW_THICK - 0.12), 13.28),
        ]:
            create_cylinder(f"Downspout_{side}_{dx:.1f}_{dy:.1f}", dx, dy, 0.08, Z_WING_ROOF - 0.10, 0.065, 10, col, mats["frame"])
            create_box(f"ScupperBox_{side}_{dx:.1f}_{dy:.1f}", dx - 0.14, dx + 0.14, dy - 0.14, dy + 0.14, Z_WING_ROOF - 0.32, Z_WING_ROOF + 0.05, col, mats["frame"])

    # Roofline maintenance hatches & low gravel drainage curbs on main 3F roof decks
    for side, sign in [("W", -1.0), ("E", 1.0)]:
        hx = sign * 37.2
        create_box(f"Roof_Hatch_{side}_Base", hx - 0.75, hx + 0.75, -1.2, 1.8, Z_WING_ROOF, Z_WING_ROOF + 0.42, col, m_stucco)
        create_box(f"Roof_Hatch_{side}_Lid", hx - 0.82, hx + 0.82, -1.28, 1.88, Z_WING_ROOF + 0.42, Z_WING_ROOF + 0.50, col, m_trim)

    for side, sign in [("W", -1.0), ("E", 1.0)]:
        px0, px1 = sorted([sign * 15.2, sign * 22.8])
        create_box(f"Roof_Penthouse_S{side}", px0, px1, -21.0, -15.2, Z_WING_ROOF, Z_PENTHOUSE_TOP - 0.55, col, m_tile)
        build_parapet_ring(f"Roof_Penthouse_S{side}_Top", px0, px1, -21.0, -15.2, Z_PENTHOUSE_TOP - 0.40, Z_PENTHOUSE_TOP, 0.32, col, m_tile, m_trim, m_roof)
        create_box(f"Roof_Penthouse_S{side}_Cornice", px0 - 0.16, px1 + 0.16, -21.16, -15.04, Z_PENTHOUSE_TOP - 0.67, Z_PENTHOUSE_TOP - 0.55, col, m_trim)
        if do_windows:
            for ux in [sign * 17.3, sign * 20.7]:
                bb.add_porthole("Y", -21.0, -1.0, ux, 13.45, 0.50)

        create_box(f"Roof_Penthouse_N{side}", px0, px1, 16.5, 22.0, Z_WING_ROOF, Z_PENTHOUSE_TOP - 0.55, col, m_tile)
        build_parapet_ring(f"Roof_Penthouse_N{side}_Top", px0, px1, 16.5, 22.0, Z_PENTHOUSE_TOP - 0.40, Z_PENTHOUSE_TOP, 0.32, col, m_tile, m_trim, m_roof)
        create_box(f"Roof_Penthouse_N{side}_Cornice", px0 - 0.16, px1 + 0.16, 16.34, 22.16, Z_PENTHOUSE_TOP - 0.67, Z_PENTHOUSE_TOP - 0.55, col, m_trim)
        if do_windows:
            for ux in [sign * 17.3, sign * 20.7]:
                bb.add_porthole("Y", 22.0, 1.0, ux, 13.45, 0.50)

    build_central_block("S", -HALF_D - CENTER_S_PROJ, -12.1, -1.0, True, col, mats, bb, do_windows)
    build_porte_cochere(col, mats)
    build_central_block("N", HALF_D + CENTER_N_PROJ, 13.4, 1.0, False, col, mats, bb, do_windows)

    if do_windows:
        bb.commit("Fenestration")


# =============================================================================
# CAMERAS & RENDERERS
# =============================================================================
def setup_cameras():
    cam_col = get_or_create_collection("Cameras")
    views = [
        ("01_front_3q_sw.png", Vector((-76.0, -86.0, 22.0)), Vector((-1.0, -12.0, 7.5)), 34.0),
        ("02_front_south.png", Vector((0.0, -122.0, 12.0)), Vector((0.0, -18.0, 7.8)), 34.0),
        ("03_rear_north_3q.png", Vector((74.0, 86.0, 24.0)), Vector((0.0, 8.0, 7.5)), 34.0),
        ("04_aerial_courtyards.png", Vector((-58.0, -64.0, 78.0)), Vector((0.0, -2.0, 6.0)), 32.0),
    ]
    cams = []
    for fname, loc, tgt, lens in views:
        cdata = bpy.data.cameras.new(fname)
        cdata.lens = lens
        cdata.clip_start = 0.2
        cdata.clip_end = 500.0
        cobj = bpy.data.objects.new(fname, cdata)
        cam_col.objects.link(cobj)
        cobj.location = loc
        direction = tgt - loc
        cobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        cams.append((fname, cobj))
    return cams


def render_workbench(cams, round_num):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    shading = scene.display.shading
    shading.light = "STUDIO"
    shading.color_type = "MATERIAL"
    shading.show_shadows = True
    shading.shadow_intensity = 0.50
    shading.show_cavity = True
    shading.cavity_type = "BOTH"
    shading.cavity_ridge_factor = 1.25
    shading.cavity_valley_factor = 1.45

    scene.display.light_direction = Vector((-0.55, -0.60, 0.58)).normalized()

    world = bpy.data.worlds.new("WB_World")
    scene.world = world
    world.color = (0.72, 0.78, 0.86)

    os.makedirs(OUT_DIR, exist_ok=True)
    for fname, cobj in cams:
        scene.camera = cobj
        scene.render.filepath = os.path.join(OUT_DIR, f"r0{round_num}_{fname}")
        bpy.ops.render.render(write_still=True)


def render_cycles(cams, round_num, export_final=False):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 2
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 2

    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    # AgX Color Management calibrated for physical Nishita daylight
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = -3.10

    # Crisp South-West Afternoon Nishita Sunlight (illuminates South -Y & West -X facades!)
    world = bpy.data.worlds.new("Nishita_SW_Afternoon")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld"); out.location = (400, 0)
    bg = nt.nodes.new("ShaderNodeBackground"); bg.location = (180, 0)
    bg.inputs["Strength"].default_value = 1.0
    sky = nt.nodes.new("ShaderNodeTexSky"); sky.location = (-120, 0)
    sky.sky_type = "NISHITA"
    sky.sun_disc = True
    sky.sun_size = math.radians(0.65)
    sky.sun_intensity = 1.0
    sky.sun_elevation = math.radians(34.0)
    # rot = 222 deg -> South-West (-X, -Y) afternoon sunlight raking across South & West facades!
    sky.sun_rotation = math.radians(222.0)
    sky.air_density = 1.15
    sky.dust_density = 0.85
    sky.ozone_density = 1.1
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    os.makedirs(OUT_DIR, exist_ok=True)
    if export_final:
        bpy.ops.file.pack_all()
        blend_path = os.path.join(OUT_DIR, "final_executive_yuan_packed.blend")
        bpy.ops.wm.save_as_mainfile(filepath=blend_path)
        print(f"[PACKED_BLEND_SAVED] {blend_path}")
        glb_path = os.path.join(OUT_DIR, "executive_yuan_final.glb")
        bpy.ops.export_scene.gltf(
            filepath=glb_path,
            export_format="GLB",
            use_selection=False,
            export_apply=True,
            export_cameras=False,
            export_lights=False,
        )
        print(f"[GLB_EXPORTED] {glb_path}")
    else:
        blend_path = os.path.join(OUT_DIR, f"r0{round_num}_executive_yuan.blend")
        bpy.ops.wm.save_as_mainfile(filepath=blend_path)
        print(f"[BLEND_SAVED] {blend_path}")

    for fname, cobj in cams:
        scene.camera = cobj
        scene.render.filepath = os.path.join(OUT_DIR, f"r0{round_num}_{fname}")
        bpy.ops.render.render(write_still=True)


def main():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    parser = argparse.ArgumentParser()
    parser.add_argument("--round", type=int, default=5)
    parser.add_argument("--export-final", action="store_true")
    args = parser.parse_args(argv)

    clear_scene()
    use_cycles = args.round in (4, 8, 9)
    if use_cycles:
        mats = build_pbr_materials()
    else:
        mats = {
            "olive_tile": make_simple_mat("OliveTile_1940", (0.125, 0.140, 0.095, 1.0), 0.80),
            "granite": make_simple_mat("Granite_Plinth", (0.365, 0.223, 0.175, 1.0), 0.68),
            "trim": make_simple_mat("Terrazzo_Trim", (0.480, 0.430, 0.340, 1.0), 0.72),
            "stucco": make_simple_mat("Courtyard_Stucco", (0.410, 0.385, 0.360, 1.0), 0.82),
            "roof": make_simple_mat("Flat_Roof", (0.210, 0.210, 0.200, 1.0), 0.88),
            "frame": make_simple_mat("Window_Frame", (0.038, 0.034, 0.030, 1.0), 0.52),
            "glass": make_simple_mat("Window_Glass", (0.030, 0.048, 0.068, 1.0), 0.12, metal=0.25),
            "ground": make_simple_mat("Ground_Plaza", (0.22, 0.22, 0.21, 1.0), 0.92),
            "tunnel_shadow": make_simple_mat("Tunnel_Shadow", (0.012, 0.012, 0.014, 1.0), 0.96),
        }

    build_building(mats, do_windows=(args.round >= 3))
    cams = setup_cameras()
    if use_cycles:
        render_cycles(cams, args.round, export_final=args.export_final)
    else:
        render_workbench(cams, args.round)
    print(f"[DONE] Round {args.round} complete.")


if __name__ == "__main__":
    main()
