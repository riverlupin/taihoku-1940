#!/usr/bin/env python3
"""
Master S-Tier Blender Sculptor — #4 Land_Bank_Kangyo (日本勸業銀行臺北支店, 1933)
1940 Historical Condition (strictly excluding post-war "臺灣土地銀行" frieze lettering and post-war tall rear white annex).

True Real-World Compass Orientation (Blender Right-Handed Z-Up, verified vs OSM way 253142536 & Z19):
  +X = East   (Total E-W width = 45.80 m; East flank has SE corner secondary portal + 1F carved Mayan gatehouse)
  +Y = North  (Total N-S depth = 36.90 m; U-shaped North rear courtyard recess 13.4 m x 9.5 m!)
  -Y = South  (Long 8-column main facade along 襄陽路 facing Governor-General Museum!)
  -X = West   (Short 4-column facade along 懷寧街; SW 45-deg chamfered corner entrance faces (-X, -Y)!)
  +Z = Up     (Z = 0 ground, parapet crown = 13.65 m, concealed banking-hall pitched roof apex = 16.45 m)

Verified Architectural DNA (33 visually verified exterior/detail/Z19/OSM references):
  1. Massive horizontally banded corner pylons & engaged banded cylindrical corner columns (4 clusters of
     triple recessed horizontal shadow bands!) at SW chamfer, SE corner, and NW corner.
  2. 12 giant tapered, deeply fluted (20 flutes) Egyptian/Mayan freestanding columns (8 South + 4 West)
     tapering gracefully from r=0.72m at base to r=0.56m at top, crowned by sculpted Mayan lotus-and-lion-mask capitals!
  3. Deep open colonnade arcade (3.65m clear depth) with authentic 2-step recessed coffered ceiling panels +
     sculpted circular sunburst rosettes in every single bay (verified in photos 15, 16, 27!).
  4. Inner arcade wall: 1F deeply recessed tall narrow windows w/ signature crimson-red ornate iron grilles (23, 26),
     grand 2F double-height banking-hall multi-pane windows w/ dark bronze-green Mayan lintel plaques (15),
     center South banking portal framed by stepped boss-medallion jambs (09), and frosted Deco wall sconces!
  5. Continuous Mayan/Aztec sculpted entablature & parapet (Z = 9.6 -> 13.65 m):
     - Vertical triglyph-like dentil beam-ends between capitals
     - Clean dressed artificial-stone granite-stucco frieze (zero post-war Chinese letters!)
     - Continuous stepped Mayan Greek-key fret meander frieze punctuated by sculpted Lion-Mask relief blocks
     - Upper vertical dentil slot frieze + rhythmic stepped crenellated Mayan crown finials!
  6. Authentic SW Chamfer & SE East-Portal carved Octagonal Wave-Scroll Stone Emblems (photo 13!), SE pier
     ground-level arched niche (photo 09!), concealed pitched dark banking-hall roof & U-shaped North rear wings!

Low-Memory / Gaming-Safe Usage (NO Colab, NO baking):
  OMP_NUM_THREADS=2 nice -n 19 ionice -c3 blender --background --threads 2 --python scripts/sculpt_v5_land_bank_kangyo.py -- --round 1 --views 6view
"""

import argparse
import gc
import math
import os
import shutil
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

REPO_ROOT = "/home/riverlupin/桌面/taihoku-1940"
OUT_DIR = os.path.join(REPO_ROOT, "outbox", "v5_run", "land_bank_kangyo")
DESKTOP_OUT = "/home/riverlupin/桌面/台北城/日本勸業銀行臺北支店"
PBR_DIR = os.path.join(REPO_ROOT, "assets_pbr", "polyhaven")

# =============================================================================
# VERIFIED ARCHITECTURAL DIMENSIONS (METERS — OSM way 253142536: 45.80m x 36.90m)
# =============================================================================
HALF_W = 22.90       # X in [-22.90, +22.90] (45.80 m E-W)
HALF_D = 18.45       # Y in [-18.45, +18.45] (36.90 m N-S)
CHAMFER = 4.20       # SW 45-degree chamfer bevel cut at (-22.90, -18.45)

ARCADE_D = 3.85      # Deep shaded colonnade arcade depth along South & West
COL_INSET = 0.88     # Freestanding column centerline inset from outer cornice line

# Elevations (Z, ground = 0.0)
Z_FLOOR = 0.22       # Arcade sidewalk deck
Z_1F_WIN0 = 1.25     # 1F red-grille window sill
Z_1F_WIN1 = 3.65     # 1F red-grille window head
Z_2F_WIN0 = 4.65     # 2F tall banking-hall window sill
Z_2F_WIN1 = 8.45     # 2F tall banking-hall window head
Z_COL_TOP = 9.55     # Top of giant Mayan column capitals / arcade soffit
Z_ARCH_TOP = 10.15   # Top of lower dentil beam-end band
Z_FRIEZE_TOP = 11.65 # Top of clean 1940 stone architrave/frieze
Z_MEANDER_TOP = 12.40# Top of Mayan Greek-key fret + lion-mask relief band
Z_DENTIL_TOP = 13.05 # Top of upper vertical dentil slot frieze
Z_PARAPET_TOP = 13.65# Top of Mayan stepped crenellated parapet rim
Z_ROOF_RIDGE = 14.32 # Low concealed dark-grey pitched banking hall roof (hidden behind 13.65m parapet from street!)


# =============================================================================
# LOW-MEMORY SCENE & BMESH HELPERS
# =============================================================================
def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_collection(name, parent=None):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(col)
    return col


def srgb_to_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_to_lin_rgba(h, alpha=1.0):
    h = h.lstrip("#")
    return (
        srgb_to_lin(int(h[0:2], 16) / 255.0),
        srgb_to_lin(int(h[2:4], 16) / 255.0),
        srgb_to_lin(int(h[4:6], 16) / 255.0),
        alpha,
    )


def find_pbr_tex(folder, suffix):
    d = os.path.join(PBR_DIR, folder)
    if not os.path.isdir(d):
        return None
    for fn in sorted(os.listdir(d)):
        if fn.lower().endswith((".jpg", ".png")) and suffix in fn.lower():
            return os.path.join(d, fn)
    return None


def make_material(name, hex_color, roughness=0.80, metallic=0.02, pbr_folder=None, uv_scale=1.0, bump_strength=0.22):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    rgba = hex_to_lin_rgba(hex_color)
    mat.diffuse_color = rgba
    mat.roughness = roughness
    mat.metallic = metallic

    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if pbr_folder:
        diff_p = find_pbr_tex(pbr_folder, "_diff_")
        rough_p = find_pbr_tex(pbr_folder, "_rough_")
        nor_p = find_pbr_tex(pbr_folder, "_nor_")
        if diff_p or rough_p or nor_p:
            tc = nt.nodes.new("ShaderNodeTexCoord")
            mp = nt.nodes.new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = (uv_scale, uv_scale, uv_scale)
            nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
            if diff_p:
                im = bpy.data.images.load(diff_p, check_existing=True)
                tex = nt.nodes.new("ShaderNodeTexImage")
                tex.image = im
                tex.projection = "BOX"
                tex.projection_blend = 0.25
                nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
                mix = nt.nodes.new("ShaderNodeMix")
                mix.data_type = "RGBA"
                mix.blend_type = "MULTIPLY"
                mix.inputs["Factor"].default_value = 0.50
                mix.inputs["A"].default_value = rgba
                nt.links.new(tex.outputs["Color"], mix.inputs["B"])
                nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
            if rough_p:
                im = bpy.data.images.load(rough_p, check_existing=True)
                im.colorspace_settings.name = "Non-Color"
                tex = nt.nodes.new("ShaderNodeTexImage")
                tex.image = im
                tex.projection = "BOX"
                tex.projection_blend = 0.25
                nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
                nt.links.new(tex.outputs["Color"], bsdf.inputs["Roughness"])
            if nor_p:
                im = bpy.data.images.load(nor_p, check_existing=True)
                im.colorspace_settings.name = "Non-Color"
                tex = nt.nodes.new("ShaderNodeTexImage")
                tex.image = im
                tex.projection = "BOX"
                tex.projection_blend = 0.25
                nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
                nmap = nt.nodes.new("ShaderNodeNormalMap")
                nmap.inputs["Strength"].default_value = bump_strength
                nt.links.new(tex.outputs["Color"], nmap.inputs["Color"])
                nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def build_materials():
    # Authentic 1933 Kangyo Bank artificial-granite washed stucco (洗石子仿花崗石) palette verified in 02, 09, 13, 15, 23:
    return {
        "stone_main":    make_material("LBK_StoneMain",    "#C7C2B6", 0.82, 0.02, "gray_granite",  0.16, 0.24),
        "stone_light":   make_material("LBK_StoneLight",   "#D7D2C6", 0.76, 0.02, "washed_stucco", 0.18, 0.20),
        "stone_carved":  make_material("LBK_StoneCarved",  "#B4AEA0", 0.80, 0.03, "gray_granite",  0.22, 0.30),
        "stone_dark":    make_material("LBK_StoneDark",    "#8F897D", 0.86, 0.03, "gray_granite",  0.24, 0.30),
        "bronze_plaque": make_material("LBK_BronzePlaque", "#4A5246", 0.48, 0.35, "oxidized_copper", 0.25, 0.24),
        "crimson_grille":make_material("LBK_CrimsonGrille","#7D1F1D", 0.42, 0.52, None),
        "steel_frame":   make_material("LBK_SteelFrame",   "#2B2A28", 0.46, 0.50, None),
        "glass":         make_material("LBK_Glass",        "#1A2A2D", 0.09, 0.16, None),
        "dark_recess":   make_material("LBK_DarkRecess",   "#131312", 0.96, 0.00, None),
        "roof_slate":    make_material("LBK_RoofSlate",    "#4B4D4F", 0.78, 0.05, "black_slate",   0.18, 0.26),
        "lamp_glass":    make_material("LBK_LampGlass",    "#F0ECE1", 0.20, 0.04, None),
        "paving":        make_material("LBK_Sidewalk",     "#9B978F", 0.88, 0.02, "gray_granite",  0.12, 0.16),
        "asphalt":       make_material("LBK_Road",         "#57585A", 0.92, 0.00, None),
    }


class MeshBuilder:
    def __init__(self, name, col, mat):
        self.name = name
        self.col = col
        self.mat = mat
        self.bm = bmesh.new()

    def add_box(self, center, size, rot_z=0.0, rot_euler=None):
        mat = Matrix.Translation(Vector(center))
        if rot_euler is not None:
            mat = mat @ Euler(rot_euler, "XYZ").to_matrix().to_4x4()
        elif rot_z != 0.0:
            mat = mat @ Matrix.Rotation(rot_z, 4, "Z")
        mat = mat @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
        bmesh.ops.create_cube(self.bm, size=1.0, matrix=mat)

    def add_cyl(self, center, r1, r2, h, segs=18, rot_euler=None, cap_ends=True):
        mat = Matrix.Translation(Vector(center))
        if rot_euler is not None:
            mat = mat @ Euler(rot_euler, "XYZ").to_matrix().to_4x4()
        bmesh.ops.create_cone(
            self.bm, cap_ends=cap_ends, cap_tris=False, segments=segs,
            radius1=r1, radius2=r2, depth=h, matrix=mat
        )

    def add_sphere(self, center, rx, ry, rz, u_segs=12, v_segs=8):
        mat = Matrix.Translation(Vector(center)) @ Matrix.Diagonal((rx, ry, rz, 1.0))
        bmesh.ops.create_uvsphere(self.bm, u_segments=u_segs, v_segments=v_segs, radius=1.0, matrix=mat)

    def add_quad(self, p0, p1, p2, p3):
        v = [self.bm.verts.new(Vector(p)) for p in (p0, p1, p2, p3)]
        try:
            self.bm.faces.new(v)
        except ValueError:
            pass

    def add_local_box(self, origin, rot_z, local_pos, size):
        rot = Matrix.Rotation(rot_z, 4, "Z")
        world_p = Vector(origin) + (rot @ Vector(local_pos))
        self.add_box(world_p, size, rot_z=rot_z)

    def finalize(self, smooth=False):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        if smooth and len(mesh.polygons) > 0:
            mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        obj.data.materials.append(self.mat)
        self.col.objects.link(obj)
        return obj


# =============================================================================
# MAYAN / ART-DECO ARCHITECTURAL COMPONENT GENERATORS
# =============================================================================
def add_mayan_fluted_column(M, cx, cy, z0, z1, r_bot=0.72, r_top=0.56, outward_rot_z=0.0):
    """
    Signature 1933 Kangyo Bank Tapered Fluted Egyptian/Mayan Giant Column (verified in 05 & 09!):
      - Subtle stepped stone base ring (direct Egyptian-Mayan ground stance)
      - Strongly tapered shaft (r_bot=0.72 -> r_top=0.56) with 20 sharp continuous vertical flutes!
      - Sculpted Mayan lotus-leaf collar + carved Lion/Beast-Mask front boss capital + stepped abacus!
    """
    h = z1 - z0
    base_h = 0.24
    cap_h = 0.88
    z_shaft0 = z0 + base_h
    z_shaft1 = z1 - cap_h
    shaft_h = z_shaft1 - z_shaft0

    # 1. Subtle low stepped base collar
    M["stone_dark"].add_cyl((cx, cy, z0 + 0.07), r_bot * 1.08, r_bot * 1.05, 0.14, segs=24)
    M["stone_carved"].add_cyl((cx, cy, z0 + 0.19), r_bot * 1.04, r_bot * 1.01, 0.10, segs=24)

    # 2. Strongly tapered inner core shaft + 20 sharp tilted vertical flute arris ribs following exact entasis!
    M["stone_light"].add_cyl((cx, cy, (z_shaft0 + z_shaft1) * 0.5), r_bot * 0.94, r_top * 0.94, shaft_h, segs=20)
    n_flutes = 20
    taper_ang = math.atan2(r_bot - r_top, shaft_h)
    r_mid = (r_bot + r_top) * 0.5 * 0.975
    rib_w = (2.0 * math.pi * r_top / n_flutes) * 0.34
    for i in range(n_flutes):
        ang = (2.0 * math.pi * i) / n_flutes
        rx = cx + r_mid * math.cos(ang)
        ry = cy + r_mid * math.sin(ang)
        # Rotate around Z by ang, then tilt radially INWARD toward +Z by (-taper_ang around local Y)
        m_rot = Matrix.Rotation(ang, 4, "Z") @ Matrix.Rotation(-taper_ang, 4, "Y")
        M["stone_light"].add_box((rx, ry, (z_shaft0 + z_shaft1) * 0.5), (0.06, rib_w, shaft_h - 0.04), rot_euler=m_rot.to_euler("XYZ"))

    # 3. Sculpted Mayan/Art-Deco Capital (banded astragal necking + flared stepped lotus bell + Lion-Mask relief!)
    M["stone_carved"].add_cyl((cx, cy, z_shaft1 + 0.07), r_top * 1.06, r_top * 1.06, 0.12, segs=24)
    M["stone_carved"].add_cyl((cx, cy, z_shaft1 + 0.28), r_top * 1.04, r_top * 1.24, 0.32, segs=20)
    # Stepped Mayan petal-ribs wrapping the capital bell (8 radial carved flares)
    for k in range(8):
        ka = outward_rot_z + k * math.pi * 0.25
        px = cx + r_top * 1.16 * math.cos(ka)
        py = cy + r_top * 1.16 * math.sin(ka)
        M["stone_dark"].add_box((px, py, z_shaft1 + 0.32), (0.18, 0.22, 0.42), rot_z=ka)
    # Square stepped Art-Deco abacus + carved Lion/Beast Mask plaque on the outer street face (clearly visible in 09!)
    ab_w = r_top * 2.52
    M["stone_carved"].add_box((cx, cy, z1 - 0.34), (ab_w * 0.94, ab_w * 0.94, 0.26), rot_z=outward_rot_z)
    M["stone_main"].add_box((cx, cy, z1 - 0.11), (ab_w * 1.06, ab_w * 1.06, 0.22), rot_z=outward_rot_z)
    # Sculpted Lion-Mask front medallion on capital face
    M["stone_dark"].add_local_box((cx, cy, z1 - 0.38), outward_rot_z, (0.0, ab_w * 0.52, 0.0), (0.58, 0.20, 0.52))
    M["stone_carved"].add_local_box((cx, cy, z1 - 0.36), outward_rot_z, (0.0, ab_w * 0.58, 0.0), (0.36, 0.14, 0.36))


def add_banded_corner_column(M, cx, cy, z0, z1, r=0.88):
    """
    Signature Horizontally Banded Corner Column flanking SW & SE Corner Entrances (verified in 02, 11, 22!):
      - Massive cylindrical shaft wrapped by 4 rhythmic clusters of triple raised horizontal stone bands!
      - Topped by carved Mayan stepped lotus capital.
    """
    h = z1 - z0
    cap_h = 0.82
    z_top = z1 - cap_h
    M["stone_main"].add_cyl((cx, cy, (z0 + z_top) * 0.5), r, r * 0.94, z_top - z0, segs=24)
    # 4 clusters of triple horizontal grooved stone bands (matching corner pylon bands at exact Z heights!)
    for z_cluster in (1.55, 3.65, 5.75, 7.85):
        for dz in (-0.22, 0.0, +0.22):
            zb = z_cluster + dz
            frac = (zb - z0) / max(0.1, z_top - z0)
            rb = r * (1.0 - 0.06 * frac) + 0.045
            M["stone_carved"].add_cyl((cx, cy, zb), rb, rb, 0.11, segs=24)
    # Heavy base & Mayan banded capital
    M["stone_dark"].add_cyl((cx, cy, z0 + 0.16), r * 1.06, r * 1.04, 0.32, segs=24)
    M["stone_carved"].add_cyl((cx, cy, z_top + 0.24), r * 0.98, r * 1.14, 0.44, segs=24)
    M["stone_main"].add_box((cx, cy, z1 - 0.18), (r * 2.18, r * 2.18, 0.36))


def add_banded_pylon_ribs(M, cx, cy, size_xy, rot_z=0.0):
    """Add the exact matching 4 clusters of triple horizontal stone bands around a massive corner pylon."""
    w, d = size_xy
    for z_cluster in (1.55, 3.65, 5.75, 7.85):
        for dz in (-0.22, 0.0, +0.22):
            M["stone_carved"].add_box((cx, cy, z_cluster + dz), (w + 0.12, d + 0.12, 0.11), rot_z=rot_z)


def add_octagonal_emblem(M, ex, ey, ez, rot_z, scale=1.0):
    """
    Iconic Kangyo Bank Carved Octagonal Wave-Scroll Stone Emblem (verified in close-up photo 13!):
      - Square outer frame with rhythmic projecting dentil teeth all around
      - Inner stepped octagonal plaque
      - Swirling relief wave-scroll / cloud motif inside!
    Local frame: +X = horizontal along wall, +Y = outward normal, +Z = up.
    """
    s = scale
    # Outer dentil border frame (square/tall rectangle)
    fw, fh = 1.68 * s, 2.08 * s
    M["stone_carved"].add_local_box((ex, ey, ez), rot_z, (0.0, 0.06 * s, 0.0), (fw, 0.12 * s, fh))
    # Projecting perimeter dentil blocks around all 4 edges (photo 13!)
    for i in range(-4, 5):
        lx = i * (fw / 9.2)
        M["stone_dark"].add_local_box((ex, ey, ez + fh * 0.49), rot_z, (lx, 0.12 * s, 0.0), (0.11 * s, 0.10 * s, 0.13 * s))
        M["stone_dark"].add_local_box((ex, ey, ez - fh * 0.49), rot_z, (lx, 0.12 * s, 0.0), (0.11 * s, 0.10 * s, 0.13 * s))
    for j in range(-5, 6):
        lz = ez + j * (fh / 11.2)
        M["stone_dark"].add_local_box((ex, ey, lz), rot_z, (-fw * 0.49, 0.12 * s, 0.0), (0.13 * s, 0.10 * s, 0.11 * s))
        M["stone_dark"].add_local_box((ex, ey, lz), rot_z, (+fw * 0.49, 0.12 * s, 0.0), (0.13 * s, 0.10 * s, 0.11 * s))
    # Inner recessed panel + crisp octagonal emblem medallion
    M["stone_main"].add_local_box((ex, ey, ez), rot_z, (0.0, 0.11 * s, 0.0), (fw * 0.80, 0.08 * s, fh * 0.82))
    m_oct = Matrix.Rotation(rot_z, 4, "Z") @ Matrix.Rotation(math.radians(90.0), 4, "X") @ Matrix.Rotation(math.radians(22.5), 4, "Z")
    # Tall stretched octagonal ring (2 overlapping rotated octagons or elongated cylinder)
    M["stone_carved"].add_cyl((ex + (-math.sin(rot_z)) * 0.16 * s, ey + math.cos(rot_z) * 0.16 * s, ez + 0.14 * s), 0.56 * s, 0.56 * s, 0.14 * s, segs=8, rot_euler=m_oct.to_euler("XYZ"))
    M["stone_carved"].add_cyl((ex + (-math.sin(rot_z)) * 0.16 * s, ey + math.cos(rot_z) * 0.16 * s, ez - 0.14 * s), 0.56 * s, 0.56 * s, 0.14 * s, segs=8, rot_euler=m_oct.to_euler("XYZ"))
    # Carved double swirl / figure-8 wave spiral boss inside octagon (photo 13!)
    M["stone_dark"].add_cyl((ex + (-math.sin(rot_z)) * 0.21 * s, ey + math.cos(rot_z) * 0.21 * s, ez + 0.26 * s), 0.26 * s, 0.22 * s, 0.12 * s, segs=12, rot_euler=m_oct.to_euler("XYZ"))
    M["stone_dark"].add_cyl((ex + (-math.sin(rot_z)) * 0.21 * s, ey + math.cos(rot_z) * 0.21 * s, ez - 0.24 * s), 0.24 * s, 0.20 * s, 0.12 * s, segs=12, rot_euler=m_oct.to_euler("XYZ"))


def add_mayan_entablature_run(M, p0, p1, outward_normal, boss_positions_t=None):
    """
    Continuous Iconic Mayan / Art-Deco Entablature & Crenellated Parapet (Z = 9.55 -> 13.65 m):
      1. Lower vertical beam-end dentil band (Z = 9.55 -> 10.15 m)
      2. Clean 1940 ashlar stone frieze (Z = 10.15 -> 11.65 m, NO post-war letters!)
      3. Continuous stepped Greek-key / Mayan fret meander frieze (Z = 11.65 -> 12.40 m) + Lion-Mask blocks!
      4. Upper vertical dentil slot frieze (Z = 12.40 -> 13.05 m)
      5. Stepped crenellated Mayan parapet crown & vertical relief pilasters (Z = 13.05 -> 13.65 m)
    """
    v0 = Vector((p0[0], p0[1], 0.0))
    v1 = Vector((p1[0], p1[1], 0.0))
    seg = v1 - v0
    L = seg.length
    if L < 0.3:
        return
    u_dir = seg.normalized()
    n_dir = Vector((outward_normal[0], outward_normal[1], 0.0)).normalized()
    rot_z = math.atan2(u_dir.y, u_dir.x)
    mid = (v0 + v1) * 0.5

    def add_strip(mat_key, z_lo, z_hi, out_d, in_d=0.60, extra_l=0.0):
        c = mid + n_dir * ((out_d - in_d) * 0.5)
        M[mat_key].add_box((c.x, c.y, (z_lo + z_hi) * 0.5), (L + extra_l, out_d + in_d, z_hi - z_lo), rot_z=rot_z)

    # Core stone parapet mass
    add_strip("stone_main", Z_COL_TOP, Z_PARAPET_TOP - 0.12, 0.20, 1.05, extra_l=0.10)
    # Subtle ashlar horizontal course seams on clean 1940 frieze
    for zc in (10.65, 11.15):
        add_strip("stone_carved", zc, zc + 0.05, 0.23, 0.20)

    # 1. Lower vertical beam-end dentils along soffit beam (Z = 9.60 -> 10.08 m, super prominent in 09!)
    n_ld = max(4, int(round(L / 0.28)))
    for i in range(n_ld + 1):
        p = v0.lerp(v1, i / n_ld) + n_dir * 0.24
        M["stone_carved"].add_box((p.x, p.y, 9.84), (0.12, 0.14, 0.44), rot_z=rot_z)
    add_strip("stone_light", 10.06, 10.22, 0.30, 0.40, extra_l=0.16)

    # 2. Mayan Greek-Key Fret Meander Frieze (Z = 11.65 -> 12.40 m, verified in 02 & 09!)
    add_strip("stone_dark", 11.62, 11.74, 0.34, 0.35, extra_l=0.22)
    add_strip("stone_dark", 12.34, 12.46, 0.36, 0.35, extra_l=0.26)
    # Rhythmic recessed-and-raised stepped Greek-key meander tiles along entire frieze!
    step_m = 0.68
    n_m = max(3, int(round(L / step_m)))
    for i in range(n_m):
        t = (i + 0.5) / n_m
        mp = v0.lerp(v1, t) + n_dir * 0.28
        # Outer C-bracket + inner hook creating authentic stepped Mayan fret shadow pattern!
        M["stone_carved"].add_box((mp.x, mp.y, 12.22), (step_m * 0.80, 0.14, 0.14), rot_z=rot_z)
        M["stone_carved"].add_box((mp.x, mp.y, 11.86), (step_m * 0.55, 0.14, 0.14), rot_z=rot_z)
        p_l = mp - u_dir * (step_m * 0.34)
        p_r = mp + u_dir * (step_m * 0.26)
        M["stone_carved"].add_box((p_l.x, p_l.y, 12.04), (0.13, 0.14, 0.44), rot_z=rot_z)
        M["stone_carved"].add_box((p_r.x, p_r.y, 12.00), (0.13, 0.14, 0.28), rot_z=rot_z)

    # 3. Upper Vertical Dentil Slot Frieze (Z = 12.46 -> 13.08 m, photo 09!)
    n_ud = max(4, int(round(L / 0.36)))
    for i in range(n_ud + 1):
        p = v0.lerp(v1, i / n_ud) + n_dir * 0.28
        M["stone_carved"].add_box((p.x, p.y, 12.76), (0.14, 0.14, 0.48), rot_z=rot_z)

    # 4. Top Stepped Mayan Parapet Cornice Coping (Z = 13.08 -> 13.65 m)
    add_strip("stone_carved", 13.06, 13.26, 0.38, 0.65, extra_l=0.28)
    add_strip("stone_light",  13.26, 13.52, 0.44, 0.80, extra_l=0.34)

    # 5. Rhythmic Sculpted Lion-Mask Plaques & Stepped Mayan Crenellation Finials above column/bay axes!
    if boss_positions_t is None:
        n_b = max(2, int(round(L / 2.25)))
        boss_positions_t = [i / n_b for i in range(n_b + 1)]
    for t in boss_positions_t:
        bp = v0.lerp(v1, t) + n_dir * 0.38
        # Square framed Mayan Lion-Mask relief boss interrupting meander frieze (Z = 11.65 -> 12.45 m)
        M["stone_dark"].add_box((bp.x, bp.y, 12.04), (0.76, 0.20, 0.78), rot_z=rot_z)
        M["stone_carved"].add_box((bp.x, bp.y + n_dir.y * 0.05, 12.04), (0.48, 0.18, 0.48), rot_z=rot_z)
        # Stepped vertical Mayan crown pilaster rising cleanly through dentils to crenellated parapet top!
        M["stone_carved"].add_box((bp.x, bp.y, 13.08), (0.64, 0.22, 1.12), rot_z=rot_z)
        M["stone_light"].add_box((bp.x, bp.y, 13.64), (0.44, 0.24, 0.28), rot_z=rot_z)


def add_arcade_bay_openings(M, wx, wy, rot_z, is_south_door=False):
    """
    Authentic Inner Arcade Wall Bay (verified in 09, 15, 23, 26!):
      - 1F: Tall deeply recessed window w/ signature CRIMSON-RED ornate iron scrollwork grille (OR grand recessed banking portal!)
      - 2F: Huge double-height multi-pane steel-sash banking hall window + bronze-green Mayan ornamental lintel plaque!
      - Frosted ribbed Deco glass wall sconce on flanking pier!
    Local frame: +X = along wall, +Y = outward toward arcade street, +Z = up.
    """
    if is_south_door:
        # Grand South Banking Entrance Portal (verified in 05 & 09!)
        dw, dh = 2.05, 3.35
        # Granite 3-step entrance threshold
        for st in range(3):
            M["stone_dark"].add_local_box((wx, wy, Z_FLOOR + 0.07 + st * 0.11), rot_z, (0.0, 0.45 - st * 0.16, 0.0), (dw + 0.90, 0.22, 0.12))
        # Stepped Art-Deco portal surround with 4 pairs of circular sculpted boss medallions on jambs (photo 09!)
        M["stone_light"].add_local_box((wx, wy, Z_FLOOR + dh * 0.5 + 0.30), rot_z, (-dw * 0.5 - 0.34, 0.16, 0.0), (0.68, 0.32, dh + 0.60))
        M["stone_light"].add_local_box((wx, wy, Z_FLOOR + dh * 0.5 + 0.30), rot_z, (+dw * 0.5 + 0.34, 0.16, 0.0), (0.68, 0.32, dh + 0.60))
        M["stone_light"].add_local_box((wx, wy, Z_FLOOR + dh + 0.52), rot_z, (0.0, 0.22, 0.0), (dw + 1.56, 0.44, 0.56))
        for jz in (1.05, 1.75, 2.45, 3.15):
            for sgn in (-1.0, 1.0):
                M["stone_carved"].add_local_box((wx, wy, jz), rot_z, (sgn * (dw * 0.5 + 0.34), 0.34, 0.0), (0.20, 0.08, 0.20))
        # Deep shadowed open doorway + bronze double doors
        M["dark_recess"].add_local_box((wx, wy, Z_FLOOR + dh * 0.5 + 0.15), rot_z, (0.0, 0.04, 0.0), (dw, 0.06, dh))
        M["steel_frame"].add_local_box((wx, wy, Z_FLOOR + dh * 0.5 + 0.15), rot_z, (0.0, 0.10, 0.0), (0.10, 0.08, dh))
        M["glass"].add_local_box((wx, wy, Z_FLOOR + dh * 0.5 + 0.15), rot_z, (0.0, 0.08, 0.0), (dw - 0.12, 0.04, dh - 0.12))
    else:
        # 1F Deeply Recessed Tall Window w/ CRIMSON-RED Ornate Iron Grille (verified in 23 & 26!)
        w1, z0, z1 = 1.46, Z_1F_WIN0, Z_1F_WIN1
        h1, zc1 = z1 - z0, (z0 + z1) * 0.5
        # Stepped ashlar stone reveal surround + projecting carved granite sill (photo 23!)
        M["stone_light"].add_local_box((wx, wy, zc1), rot_z, (-w1 * 0.5 - 0.15, 0.14, 0.0), (0.30, 0.28, h1 + 0.16))
        M["stone_light"].add_local_box((wx, wy, zc1), rot_z, (+w1 * 0.5 + 0.15, 0.14, 0.0), (0.30, 0.28, h1 + 0.16))
        M["stone_light"].add_local_box((wx, wy, z1 + 0.12), rot_z, (0.0, 0.16, 0.0), (w1 + 0.64, 0.32, 0.24))
        M["stone_carved"].add_local_box((wx, wy, z0 - 0.12), rot_z, (0.0, 0.24, 0.0), (w1 + 0.58, 0.44, 0.24))
        # Dark glass backing + unmistakable CRIMSON-RED vertical & horizontal scrollwork security bars!
        M["dark_recess"].add_local_box((wx, wy, zc1), rot_z, (0.0, 0.04, 0.0), (w1, 0.04, h1))
        M["glass"].add_local_box((wx, wy, zc1), rot_z, (0.0, 0.08, 0.0), (w1 - 0.08, 0.03, h1 - 0.08))
        # Outer crimson iron perimeter + 5 vertical security bars + 3 horizontal rails + top/bottom filigree dots!
        gy = 0.16
        M["crimson_grille"].add_local_box((wx, wy, zc1), rot_z, (-w1 * 0.47, gy, 0.0), (0.05, 0.05, h1 - 0.04))
        M["crimson_grille"].add_local_box((wx, wy, zc1), rot_z, (+w1 * 0.47, gy, 0.0), (0.05, 0.05, h1 - 0.04))
        for k in range(1, 6):
            lx = -w1 * 0.47 + (w1 * 0.94) * (k / 6.0)
            M["crimson_grille"].add_local_box((wx, wy, zc1), rot_z, (lx, gy, 0.0), (0.035, 0.04, h1 - 0.06))
        for r_frac in (0.18, 0.52, 0.84):
            M["crimson_grille"].add_local_box((wx, wy, z0 + h1 * r_frac), rot_z, (0.0, gy, 0.0), (w1 - 0.06, 0.04, 0.045))

    # Horizontal stone belt cornice separating 1F & 2F across arcade wall (photo 15!)
    M["stone_light"].add_local_box((wx, wy, 4.38), rot_z, (0.0, 0.18, 0.0), (3.42, 0.34, 0.26))

    # 2F Grand Double-Height Steel-Sash Banking-Hall Window (verified in 05, 09, 15!)
    w2, z2a, z2b = 2.08, Z_2F_WIN0, Z_2F_WIN1
    h2, zc2 = z2b - z2a, (z2a + z2b) * 0.5
    M["stone_light"].add_local_box((wx, wy, zc2), rot_z, (-w2 * 0.5 - 0.14, 0.14, 0.0), (0.28, 0.28, h2 + 0.14))
    M["stone_light"].add_local_box((wx, wy, zc2), rot_z, (+w2 * 0.5 + 0.14, 0.14, 0.0), (0.28, 0.28, h2 + 0.14))
    M["dark_recess"].add_local_box((wx, wy, zc2), rot_z, (0.0, 0.04, 0.0), (w2, 0.04, h2))
    M["glass"].add_local_box((wx, wy, zc2), rot_z, (0.0, 0.08, 0.0), (w2 - 0.08, 0.03, h2 - 0.08))
    fy = 0.13
    for lx in (-w2 * 0.48, -w2 * 0.16, +w2 * 0.16, +w2 * 0.48):
        M["steel_frame"].add_local_box((wx, wy, zc2), rot_z, (lx, fy, 0.0), (0.065, 0.08, h2))
    for r in range(5):
        lz = z2a + h2 * (r / 4.0)
        M["steel_frame"].add_local_box((wx, wy, lz), rot_z, (0.0, fy, 0.0), (w2, 0.08, 0.08 if r in (0, 2, 4) else 0.05))
    # Bronze-green Mayan decorative spandrel lintel plaque right above EVERY 2F window (photo 15!)
    M["bronze_plaque"].add_local_box((wx, wy, z2b + 0.34), rot_z, (0.0, 0.14, 0.0), (w2 + 0.04, 0.18, 0.48))
    M["stone_dark"].add_local_box((wx, wy, z2b + 0.34), rot_z, (0.0, 0.22, 0.0), (0.58, 0.10, 0.38))


def add_arcade_coffer_bay(M, cx, cy, w_x, w_y, z_soffit=Z_COL_TOP):
    """2-step recessed coffered stone arcade ceiling w/ sculpted Mayan sunburst rosette (verified in 15, 16, 27!)."""
    # Outer coffer border beams
    bh = 0.28
    M["stone_light"].add_box((cx, cy - w_y * 0.42, z_soffit + bh * 0.5), (w_x, w_y * 0.16, bh))
    M["stone_light"].add_box((cx, cy + w_y * 0.42, z_soffit + bh * 0.5), (w_x, w_y * 0.16, bh))
    M["stone_light"].add_box((cx - w_x * 0.42, cy, z_soffit + bh * 0.5), (w_x * 0.16, w_y, bh))
    M["stone_light"].add_box((cx + w_x * 0.42, cy, z_soffit + bh * 0.5), (w_x * 0.16, w_y, bh))
    # Inner stepped coffer molding frame
    M["stone_carved"].add_box((cx, cy, z_soffit + bh + 0.12), (w_x * 0.72, w_y * 0.72, 0.12))
    # Central Mayan Sunburst Rosette medallion hanging subtly from coffer center!
    M["stone_dark"].add_cyl((cx, cy, z_soffit + bh - 0.04), 0.36, 0.28, 0.14, segs=12)
    M["stone_carved"].add_cyl((cx, cy, z_soffit + bh - 0.12), 0.16, 0.10, 0.10, segs=10)


# =============================================================================
# MAIN BUILDING ASSEMBLY (ALL 4 ELEVATIONS + U-COURTYARD + CONCEALED ROOF)
# =============================================================================
def build_land_bank_kangyo_master():
    clear_scene()
    mats = build_materials()
    col = get_collection("Land_Bank_Kangyo_1940")
    M = {k: MeshBuilder(f"LBK_{k}", col, mat) for k, mat in mats.items()}

    # -------------------------------------------------------------------------
    # 1. GROUND BASE & STREET SIDEWALK DECK (襄陽路 South, 懷寧街 West)
    # -------------------------------------------------------------------------
    M["asphalt"].add_box((0.0, 0.0, -0.05), (86.0, 74.0, 0.10))
    M["paving"].add_box((0.0, 0.0, Z_FLOOR * 0.5), (HALF_W * 2.0 + 3.2, HALF_D * 2.0 + 3.2, Z_FLOOR))

    # -------------------------------------------------------------------------
    # 2. CORE BANKING HALL BODY (SET BACK BEHIND SOUTH & WEST OPEN ARCADES!)
    # -------------------------------------------------------------------------
    # South inner arcade wall at Y = -HALF_D + ARCADE_D = -14.60 m
    # West inner arcade wall at X = -HALF_W + ARCADE_D = -19.05 m
    # East main wall at X = +HALF_W - 0.15 = +22.75 m (except SE secondary porch recess)
    # North U-shaped rear wings per OSM way 253142536:
    #   Main South Banking Hall block: X in [-19.05, +22.75], Y in [-14.60, +9.00]
    #   North-West Rear Wing:          X in [-22.80, -5.80], Y in [+9.00, +18.45]
    #   North-East Rear Wing:          X in [+7.60, +22.75], Y in [+9.00, +18.45]
    #   -> Leaving an exact 13.40 m x 9.45 m North Rear Courtyard Recess!
    y_in_s = -HALF_D + ARCADE_D    # -14.60
    x_in_w = -HALF_W + ARCADE_D    # -19.05
    # Core masonry height stops cleanly at Z = 12.40 m (below the concealed pitched roof springing at 12.50 m so ZERO clipping!)
    hall_h = 12.40 - Z_FLOOR
    hall_cz = Z_FLOOR + hall_h * 0.5

    # Main banking hall core — split cleanly so SE East secondary portal (X > +19.8, Y < -12.6) is a TRUE deep alcove!
    # West+Center main block: X in [-19.05, +19.80], Y in [-14.60, +9.00]
    M["stone_main"].add_box(((x_in_w + 19.80) * 0.5, (y_in_s + 9.00) * 0.5, hall_cz), (19.80 - x_in_w, 9.00 - y_in_s, hall_h))
    # East flank block north of SE portal: X in [+19.80, +22.75], Y in [-12.60, +9.00]
    M["stone_main"].add_box(((19.80 + 22.75) * 0.5, (-12.60 + 9.00) * 0.5, hall_cz), (22.75 - 19.80, 9.00 - (-12.60), hall_h))
    # North banking-hall rear parapet wall rim (closing top edge cleanly at Z = 13.35 m)
    M["stone_light"].add_box((0.0, 8.85, 12.92), (42.8, 0.45, 0.95))
    # North-West Rear Wing (extends to West street line X = -22.85, Y in [+9.0, +18.45])
    nw_h = 12.70 - Z_FLOOR
    M["stone_main"].add_box(((-HALF_W + -5.80) * 0.5, (9.00 + HALF_D) * 0.5, Z_FLOOR + nw_h * 0.5), (HALF_W - 5.80, HALF_D - 9.00, nw_h))
    # NW Wing perimeter parapet walls enclosing its pitched roof (zero clipping!)
    M["stone_light"].add_box(((-HALF_W + -5.80) * 0.5, HALF_D - 0.22, 13.02), (HALF_W - 5.80, 0.44, 0.72))
    M["stone_light"].add_box((-5.98, (9.00 + HALF_D) * 0.5, 13.02), (0.44, HALF_D - 9.00, 0.72))
    # North-East Rear Wing (X in [+7.60, +22.75], Y in [+9.0, +18.45])
    M["stone_main"].add_box(((7.60 + HALF_W) * 0.5, (9.00 + HALF_D) * 0.5, Z_FLOOR + nw_h * 0.5), (HALF_W - 7.60 - 0.15, HALF_D - 9.00, nw_h))
    M["stone_light"].add_box(((7.60 + HALF_W) * 0.5, HALF_D - 0.22, 13.02), (HALF_W - 7.60, 0.44, 0.72))
    M["stone_light"].add_box((7.82, (9.00 + HALF_D) * 0.5, 13.02), (0.44, HALF_D - 9.00, 0.72))
    M["stone_light"].add_box((HALF_W - 0.22, (9.00 + HALF_D) * 0.5, 13.02), (0.44, HALF_D - 9.00, 0.72))

    # Arcade Ceiling Roof Deck over South & West Colonnades — starts at Z_COL_TOP + 0.42 (9.97 m) so ALL 2-step coffered panels & sunburst rosettes show cleanly!
    deck_z0, deck_z1 = Z_COL_TOP + 0.42, 12.45
    M["stone_main"].add_box((1.8, -HALF_D + ARCADE_D * 0.5 + 0.25, (deck_z0 + deck_z1) * 0.5), (HALF_W * 2.0 - 5.6, ARCADE_D - 0.1, deck_z1 - deck_z0))
    M["stone_main"].add_box((-HALF_W + ARCADE_D * 0.5 + 0.25, 1.8, (deck_z0 + deck_z1) * 0.5), (ARCADE_D - 0.1, HALF_D * 2.0 - 5.6, deck_z1 - deck_z0))

    # -------------------------------------------------------------------------
    # 3. THREE MASSIVE HORIZONTALLY BANDED CORNER PYLONS (SW, SE, NW!)
    # -------------------------------------------------------------------------
    # A. SW CHAMFERED CORNER ENTRANCE PYLONS & CONTINUOUS WALK-THROUGH ARCADE (verified in 11 & 22!)
    sw_rot = math.radians(135.0)  # Local +Y points (-0.707, -0.707) = South-West!
    # South cheek pier of SW corner (X in [-19.15, -16.65], Y in [-18.45, -16.65])
    M["stone_main"].add_box((-17.90, -17.55, Z_FLOOR + (Z_COL_TOP - Z_FLOOR) * 0.5), (2.50, 1.80, Z_COL_TOP - Z_FLOOR))
    add_banded_pylon_ribs(M, -17.90, -17.55, (2.50, 1.80))
    add_banded_corner_column(M, -19.20, -17.58, Z_FLOOR, Z_COL_TOP, r=0.88)
    # Tiny signature ground-level arched niche in SW South pylon (verified right behind Xiangyang Rd sign in 22!)
    M["dark_recess"].add_box((-17.75, -18.47, 1.05), (0.68, 0.12, 1.65))
    M["stone_carved"].add_box((-17.75, -18.48, 1.96), (1.02, 0.20, 0.36))

    # West cheek pier of SW corner (X in [-22.90, -21.10], Y in [-14.95, -12.45])
    M["stone_main"].add_box((-22.00, -13.70, Z_FLOOR + (Z_COL_TOP - Z_FLOOR) * 0.5), (1.80, 2.50, Z_COL_TOP - Z_FLOOR))
    add_banded_pylon_ribs(M, -22.00, -13.70, (1.80, 2.50))
    add_banded_corner_column(M, -22.02, -15.00, Z_FLOOR, Z_COL_TOP, r=0.88)
    # Matching tiny ground-level arched niche in SW West pylon (verified in 22!)
    M["dark_recess"].add_box((-22.92, -13.55, 1.05), (0.12, 0.68, 1.65))
    M["stone_carved"].add_box((-22.93, -13.55, 1.96), (0.20, 1.02, 0.36))

    # Deep shadowed SW chamfered walk-through corner vestibule (cleanly tucked ceiling slab + recessed corner pier!)
    M["stone_main"].add_box((-19.70, -15.35, (deck_z0 + deck_z1) * 0.5), (5.20, 1.60, deck_z1 - deck_z0), rot_z=sw_rot)
    M["stone_main"].add_box((-17.55, -13.20, Z_FLOOR + (Z_COL_TOP - Z_FLOOR) * 0.5), (4.80, 1.40, Z_COL_TOP - Z_FLOOR), rot_z=sw_rot)
    # Subtle corner vestibule recessed doorway & Deco wall lantern inside deep shadow (photo 11 & 22!)
    M["dark_recess"].add_local_box((-18.08, -13.73, 2.15), sw_rot, (0.0, 0.25, 0.0), (1.85, 0.12, 3.80))
    M["lamp_glass"].add_sphere((-18.38, -14.03, 4.95), 0.15, 0.15, 0.22, 10, 8)
    # Iconic SW Chamfer Octagonal Stone Emblem seated CLEANLY on the 1940 architrave BELOW the continuous Mayan fret meander!
    add_octagonal_emblem(M, -20.96, -16.51, 10.76, sw_rot, scale=0.84)

    # B. SE MASSIVE BANDED CORNER PYLON + GROUND ARCHED NICHE + DEEP EAST SECONDARY PORTAL (verified in 02 & 09!)
    # Massive South-facing banded pylon wall: X in [+15.65, +22.45], Y in [-18.45, -14.60]
    se_cx, se_cy = 19.05, -16.52
    M["stone_main"].add_box((se_cx, se_cy, Z_FLOOR + (Z_COL_TOP - Z_FLOOR) * 0.5), (6.80, 3.85, Z_COL_TOP - Z_FLOOR))
    add_banded_pylon_ribs(M, se_cx, se_cy, (6.80, 3.85))
    # Giant banded cylindrical corner column right at SE corner (+22.30, -17.58) (photo 02!)
    add_banded_corner_column(M, 22.30, -17.58, Z_FLOOR, Z_COL_TOP, r=0.92)
    # Small signature ground-level arched niche/doorway in SE pylon South face (seen behind cyclist in photo 09!)
    M["dark_recess"].add_box((18.75, -18.48, 1.12), (0.82, 0.14, 1.80))
    M["stone_carved"].add_box((18.75, -18.49, 2.10), (1.24, 0.22, 0.42))
    M["stone_carved"].add_box((18.75, -18.50, 3.65), (0.62, 0.14, 0.85))  # small wave plaque above niche (photo 09!)

    # Deep Shadowed East Secondary Corner Portal behind SE corner column (2nd banded column at Y = -13.10 + Octagonal Emblem above! Photo 02 & 15!)
    add_banded_corner_column(M, 22.30, -13.15, Z_FLOOR, Z_COL_TOP, r=0.88)
    M["stone_main"].add_box((21.35, -15.35, (deck_z0 + deck_z1) * 0.5), (2.70, 5.20, deck_z1 - deck_z0))
    M["dark_recess"].add_box((19.86, -15.35, 2.25), (0.14, 2.10, 4.00))
    # East Portal Octagonal Emblem seated cleanly on East architrave below continuous Mayan fret meander (Z = 10.68 m!)
    add_octagonal_emblem(M, 23.08, -15.35, 10.68, -math.pi * 0.5, scale=0.78)
    # Low 1F Carved Mayan Stone Side Gatehouse / Wall projecting East (+X, verified in photo 02 & 15_mitsui!)
    M["stone_main"].add_box((22.95, -9.80, 2.25), (1.20, 4.80, 4.50))
    M["stone_light"].add_box((22.95, -9.80, 4.55), (1.42, 5.05, 0.34))
    add_octagonal_emblem(M, 23.56, -10.85, 2.95, -math.pi * 0.5, scale=0.72)
    M["dark_recess"].add_box((23.56, -8.35, 1.55), (0.14, 1.65, 2.80))

    # C. NW MASSIVE BANDED CORNER PYLON (North end of West 懷寧街 facade, Y in [+7.25, +18.45], verified in 22!)
    nw_cx, nw_cy = -21.00, 12.85
    M["stone_main"].add_box((nw_cx, nw_cy, Z_FLOOR + (Z_COL_TOP - Z_FLOOR) * 0.5), (3.80, 11.20, Z_COL_TOP - Z_FLOOR))
    add_banded_pylon_ribs(M, nw_cx, nw_cy, (3.80, 11.20))
    add_banded_corner_column(M, -22.02, 7.35, Z_FLOOR, Z_COL_TOP, r=0.84)

    # -------------------------------------------------------------------------
    # 4. SOUTH FACADE (-Y, 襄陽路): 8 GIANT TAPERED FLUTED COLUMNS + 9 BAYS + COFFERS!
    # -------------------------------------------------------------------------
    # Span between SW pylon (-16.65) and SE pylon (+15.65) = 32.30 m -> 9 bays of 3.589 m!
    s_x0, s_x1 = -16.65, +15.65
    n_s_bays = 9
    s_bay_w = (s_x1 - s_x0) / n_s_bays  # 3.589 m
    col_y_s = -HALF_D + COL_INSET       # -17.57 m
    for k in range(1, n_s_bays):
        cx = s_x0 + k * s_bay_w
        add_mayan_fluted_column(M, cx, col_y_s, Z_FLOOR, Z_COL_TOP, r_bot=0.72, r_top=0.56, outward_rot_z=math.pi)
    for i in range(n_s_bays):
        bx = s_x0 + (i + 0.5) * s_bay_w
        add_arcade_bay_openings(M, bx, y_in_s - 0.02, rot_z=math.pi, is_south_door=(i == 4))
        add_arcade_coffer_bay(M, bx, (col_y_s + y_in_s) * 0.5, s_bay_w - 0.15, ARCADE_D - 0.65)
        # Deco wall sconce lamp on inner arcade pilaster between bays (photo 15!)
        if i < n_s_bays - 1:
            px = s_x0 + (i + 1) * s_bay_w
            M["stone_light"].add_box((px, y_in_s - 0.10, Z_FLOOR + (Z_COL_TOP - Z_FLOOR) * 0.5), (0.48, 0.22, Z_COL_TOP - Z_FLOOR))
            M["lamp_glass"].add_sphere((px, y_in_s - 0.34, 4.15), 0.12, 0.12, 0.18, 10, 8)

    # -------------------------------------------------------------------------
    # 5. WEST FACADE (-X, 懷寧街): 4 GIANT TAPERED FLUTED COLUMNS + 5 BAYS + COFFERS!
    # -------------------------------------------------------------------------
    w_y0, w_y1 = -12.45, +7.25
    n_w_bays = 5
    w_bay_w = (w_y1 - w_y0) / n_w_bays  # 3.94 m!

    col_x_w = -HALF_W + COL_INSET       # -22.02 m
    for k in range(1, n_w_bays):
        cy = w_y0 + k * w_bay_w
        add_mayan_fluted_column(M, col_x_w, cy, Z_FLOOR, Z_COL_TOP, r_bot=0.72, r_top=0.56, outward_rot_z=math.pi * 0.5)
    for i in range(n_w_bays):
        by = w_y0 + (i + 0.5) * w_bay_w
        add_arcade_bay_openings(M, x_in_w - 0.02, by, rot_z=math.pi * 0.5, is_south_door=False)
        add_arcade_coffer_bay(M, (col_x_w + x_in_w) * 0.5, by, ARCADE_D - 0.65, w_bay_w - 0.15)
        if i < n_w_bays - 1:
            py = w_y0 + (i + 1) * w_bay_w
            M["stone_light"].add_box((x_in_w - 0.10, py, Z_FLOOR + (Z_COL_TOP - Z_FLOOR) * 0.5), (0.22, 0.48, Z_COL_TOP - Z_FLOOR))
            M["lamp_glass"].add_sphere((x_in_w - 0.34, py, 4.15), 0.12, 0.12, 0.18, 10, 8)

    # -------------------------------------------------------------------------
    # 6. CONTINUOUS MAYAN / ART-DECO ENTABLATURE & CRENELLATED PARAPET (ALL STREET FACES!)
    # -------------------------------------------------------------------------
    # South face (X = +22.90 -> -18.70, normal = (0, -1))
    s_boss_t = [i / 18.0 for i in range(19)]
    add_mayan_entablature_run(M, (+HALF_W, -HALF_D), (-HALF_W + CHAMFER, -HALF_D), (0, -1), boss_positions_t=s_boss_t)
    # SW 45-deg Chamfer face ((-18.70, -18.45) -> (-22.90, -14.25), normal = (-0.707, -0.707))
    add_mayan_entablature_run(M, (-HALF_W + CHAMFER, -HALF_D), (-HALF_W, -HALF_D + CHAMFER), (-0.707, -0.707), boss_positions_t=[0.0, 0.33, 0.67, 1.0])
    # West face ((-22.90, -14.25) -> (-22.90, +18.45), normal = (-1, 0))
    w_boss_t = [i / 14.0 for i in range(15)]
    add_mayan_entablature_run(M, (-HALF_W, -HALF_D + CHAMFER), (-HALF_W, +HALF_D), (-1, 0), boss_positions_t=w_boss_t)
    # East front flank face ((+22.90, -18.45) -> (+22.90, +9.00), normal = (+1, 0)) — verified in photo 02!
    add_mayan_entablature_run(M, (+HALF_W, +9.00), (+HALF_W, -HALF_D), (1, 0), boss_positions_t=[i / 10.0 for i in range(11)])

    # -------------------------------------------------------------------------
    # 7. EAST FLANK WINDOWS & NORTH REAR U-COURTYARD WINDOWS (CLEAN 1940 SECONDARY FACADES!)
    # -------------------------------------------------------------------------
    # East facade (+X = 22.80, north of SE corner portal: Y in [-6.5, +16.5])
    for wy in (-4.8, -0.8, +3.2, +7.2, +11.6, +15.6):
        rot_e = -math.pi * 0.5
        # 1F & 2F tall multi-pane steel windows w/ clean granite surrounds
        for (za, zb, rows) in [(1.45, 3.85, 3), (5.05, 8.35, 4)]:
            M["stone_light"].add_local_box((22.82, wy, (za + zb) * 0.5), rot_e, (0.0, 0.09, 0.0), (2.25, 0.18, zb - za + 0.24))
            M["dark_recess"].add_local_box((22.82, wy, (za + zb) * 0.5), rot_e, (0.0, 0.14, 0.0), (1.82, 0.05, zb - za))
            M["glass"].add_local_box((22.82, wy, (za + zb) * 0.5), rot_e, (0.0, 0.17, 0.0), (1.74, 0.03, zb - za - 0.08))
            for lx in (-0.84, -0.28, +0.28, +0.84):
                M["steel_frame"].add_local_box((22.82, wy, (za + zb) * 0.5), rot_e, (lx, 0.19, 0.0), (0.05, 0.06, zb - za))
            for r in range(rows + 1):
                M["steel_frame"].add_local_box((22.82, wy, za + (zb - za) * (r / rows)), rot_e, (0.0, 0.19, 0.0), (1.76, 0.06, 0.05))

    # North Rear Facades (+Y = 18.48 on NW & NE wings + +Y = 9.02 inside U-courtyard!)
    def add_rear_win(wx, wy, rot_z):
        for (za, zb, rows) in [(1.50, 3.80, 3), (5.20, 8.20, 4), (9.40, 11.40, 2)]:
            M["stone_light"].add_local_box((wx, wy, (za + zb) * 0.5), rot_z, (0.0, 0.08, 0.0), (2.10, 0.16, zb - za + 0.22))
            M["dark_recess"].add_local_box((wx, wy, (za + zb) * 0.5), rot_z, (0.0, 0.13, 0.0), (1.72, 0.05, zb - za))
            M["glass"].add_local_box((wx, wy, (za + zb) * 0.5), rot_z, (0.0, 0.16, 0.0), (1.64, 0.03, zb - za - 0.08))
            for lx in (-0.78, 0.0, +0.78):
                M["steel_frame"].add_local_box((wx, wy, (za + zb) * 0.5), rot_z, (lx, 0.18, 0.0), (0.05, 0.05, zb - za))
            for r in range(rows + 1):
                M["steel_frame"].add_local_box((wx, wy, za + (zb - za) * (r / rows)), rot_z, (0.0, 0.18, 0.0), (1.68, 0.05, 0.05))

    for wx in (-19.2, -15.2, -11.2, -8.0):
        add_rear_win(wx, HALF_D + 0.02, 0.0)
    for wx in (10.4, 14.4, 18.4):
        add_rear_win(wx, HALF_D + 0.02, 0.0)
    for wx in (-2.4, +1.0, +4.4):
        add_rear_win(wx, 9.02, 0.0)

    # -------------------------------------------------------------------------
    # 8. CONCEALED MAIN BANKING-HALL PITCHED ROOF & NW WING PITCHED ROOF (VERIFIED ON Z19!)
    # -------------------------------------------------------------------------
    # Unobstructed dark charcoal-grey hipped/pitched roof rising cleanly ABOVE the Z=12.40m core slab,
    # tucked safely INSIDE the 13.65m Mayan parapet so ZERO roof peeks out at street eye-level (and ZERO SW corner poke)!
    rx0, rx1 = -20.80, +21.60
    ry0, ry1 = -15.80, +8.55
    ry_mid = (ry0 + ry1) * 0.5
    rz0, rz1 = 12.48, Z_ROOF_RIDGE
    M["roof_slate"].add_quad((rx0, ry0, rz0), (rx1, ry0, rz0), (rx1 - 2.2, ry_mid, rz1), (rx0 + 2.2, ry_mid, rz1))
    M["roof_slate"].add_quad((rx1, ry1, rz0), (rx0, ry1, rz0), (rx0 + 2.2, ry_mid, rz1), (rx1 - 2.2, ry_mid, rz1))
    M["roof_slate"].add_quad((rx0, ry1, rz0), (rx0, ry0, rz0), (rx0 + 2.2, ry_mid, rz1), (rx0 + 2.2, ry_mid, rz1))
    M["roof_slate"].add_quad((rx1, ry0, rz0), (rx1, ry1, rz0), (rx1 - 2.2, ry_mid, rz1), (rx1 - 2.2, ry_mid, rz1))
    # Subtle low concealed ridge skylight cap (stays invisible from street eye-level!)
    M["stone_dark"].add_box((0.4, ry_mid, rz1 + 0.12), (34.0, 2.00, 0.24))

    # NW Rear Wing Low Pitched Roof (cleanly inside NW parapet walls — matches Z19 aerial left of courtyard!)
    nwx0, nwx1 = -22.20, -6.20
    nwy0, nwy1 = +9.10, +18.00
    nwx_m = (nwx0 + nwx1) * 0.5
    nwz0, nwz1 = 12.72, 13.95
    M["stone_dark"].add_quad((nwx0, nwy0, nwz0), (nwx0, nwy1, nwz0), (nwx_m, nwy1 - 1.4, nwz1), (nwx_m, nwy0 + 1.4, nwz1))
    M["stone_dark"].add_quad((nwx1, nwy1, nwz0), (nwx1, nwy0, nwz0), (nwx_m, nwy0 + 1.4, nwz1), (nwx_m, nwy1 - 1.4, nwz1))
    M["stone_dark"].add_quad((nwx0, nwy1, nwz0), (nwx1, nwy1, nwz0), (nwx_m, nwy1 - 1.4, nwz1), (nwx_m, nwy1 - 1.4, nwz1))
    M["stone_dark"].add_quad((nwx1, nwy0, nwz0), (nwx0, nwy0, nwz0), (nwx_m, nwy0 + 1.4, nwz1), (nwx_m, nwy0 + 1.4, nwz1))

    # NE Rear Wing Flat Roof Slab w/ Parapet Rim (Z19 aerial right of courtyard — clean 1940, no modern AC!)
    M["roof_slate"].add_box(((8.05 + 22.45) * 0.5, (9.10 + 18.00) * 0.5, 12.74), (14.4, 8.9, 0.16))

    objs = []
    total_verts = 0
    total_faces = 0
    smooth_keys = {"lamp_glass"}
    for key, builder in M.items():
        if len(builder.bm.verts) == 0:
            builder.bm.free()
            continue
        obj = builder.finalize(smooth=(key in smooth_keys))
        total_verts += len(obj.data.vertices)
        total_faces += len(obj.data.polygons)
        objs.append(obj)

    print(f"[Sculpt] Built Land_Bank_Kangyo_1940: {len(objs)} mesh groups, {total_verts:,} verts, {total_faces:,} faces")
    return objs


def setup_camera_and_render(out_dir, round_idx, views_subset="6view"):
    scene = bpy.context.scene
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 2

    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.studio_light = "outdoor.sl"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_shadows = True
    scene.display.shading.shadow_intensity = 0.52
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = "BOTH"
    scene.display.shading.cavity_ridge_factor = 0.70
    scene.display.shading.cavity_valley_factor = 0.88
    scene.display.light_direction = Vector((-0.48, -0.55, 0.68)).normalized()
    scene.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new("SkyWorld")
    scene.world = world
    world.color = (0.76, 0.82, 0.89)

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 35.0
    cam_d.clip_end = 1000.0
    cam_o = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    def aim(pos, target, lens=35.0, ortho_scale=None):
        cam_o.location = Vector(pos)
        direction = Vector(target) - Vector(pos)
        cam_o.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        if ortho_scale is not None:
            cam_d.type = "ORTHO"
            cam_d.ortho_scale = ortho_scale
        else:
            cam_d.type = "PERSP"
            cam_d.lens = lens

    views = [
        ("01_sw_chamfer_hero",      (-46.0, -44.0, 9.0),  (-4.0, -4.0, 7.2),  32.0, None),
        ("02_south_colonnade_main", (2.0, -52.0, 7.5),    (0.0, -14.0, 7.2),  34.0, None),
        ("03_se_corner_east_flank", (46.0, -42.0, 9.0),   (6.0, -6.0, 7.0),   34.0, None),
        ("04_west_huaining_facade", (-50.0, 4.0, 8.5),    (-16.0, -2.0, 7.0), 34.0, None),
        ("05_north_rear_courtyard", (24.0, 50.0, 18.0),   (0.0, 4.0, 6.5),    34.0, None),
        ("06_top_down_roof_z19",    (0.0, 0.0, 110.0),    (0.0, 0.0, 0.0),    35.0, 76.0),
    ]
    if views_subset == "10view":
        views.extend([
            ("07_closeup_sw_emblem",     (-31.0, -29.0, 8.0),  (-19.5, -16.0, 9.2), 38.0, None),
            ("08_closeup_south_portal",  (-1.0, -30.0, 5.5),   (-0.5, -15.5, 6.8),  38.0, None),
            ("09_closeup_arcade_coffer", (-16.0, -16.6, 2.4),  (4.0, -16.2, 7.2),   26.0, None),
            ("10_aerial_oblique_sw",     (-52.0, -48.0, 34.0), (0.0, 0.0, 6.0),     35.0, None),
        ])

    os.makedirs(out_dir, exist_ok=True)
    saved = []
    for name, pos, tgt, lens, ortho in views:
        aim(pos, tgt, lens, ortho)
        fp = os.path.join(out_dir, f"r{round_idx}_{name}.png")
        scene.render.filepath = fp
        bpy.ops.render.render(write_still=True)
        saved.append(fp)
    return saved


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, default=1)
    ap.add_argument("--views", choices=["6view", "10view"], default="6view")
    ap.add_argument("--save-desktop", action="store_true")
    args = ap.parse_args(argv)

    os.makedirs(OUT_DIR, exist_ok=True)
    build_land_bank_kangyo_master()

    blend_path = os.path.join(OUT_DIR, "land_bank_kangyo_master.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"[Sculpt] Saved master .blend -> {blend_path}")

    render_dir = os.path.join(OUT_DIR, f"round_{args.round}")
    saved = setup_camera_and_render(render_dir, args.round, views_subset=args.views)
    print(f"[Sculpt] Rendered {len(saved)} views to {render_dir}")

    if args.save_desktop:
        os.makedirs(DESKTOP_OUT, exist_ok=True)
        for fp in saved:
            shutil.copy2(fp, os.path.join(DESKTOP_OUT, os.path.basename(fp)))
        print(f"[Sculpt] Copied {len(saved)} views to {DESKTOP_OUT}")
    gc.collect()


if __name__ == "__main__":
    main()
