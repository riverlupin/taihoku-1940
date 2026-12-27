#!/usr/bin/env python3
"""
Master S-Tier Blender Sculptor — #3 Governor_General_Museum (臺灣總督府博物館, 1915 野村一郎・荒木榮一)
1940 Historical Condition (strictly excluding 1949 bronze oxen, 2000s NE glass elevator, and post-war architrave lettering).

True Real-World Compass Orientation (Blender Right-Handed Z-Up):
  +X = East   (Total E-W width = 90.8 m, matching OSM way 1050624691 = 90.99 m)
  +Y = North  (North Main Entrance Portico facing 表町通 axis, Y = +15.8 m + steps to +19.6 m)
  -Y = South  (South Park Rear facing 臺北新公園, open 2-story 6-bay Doric veranda colonnades!)
  +Z = Up     (Z = 0 ground, Pantheon oxidized-copper dome apex ~27.8 m, finial ~29.3 m)

Verified Architectural DNA (34 visually verified archival/aerial/OSM references):
  1. Giant Greek-Doric columns standing directly on stylobate (no Attic base torus), with smooth
     lower 32% drum + 20-flute upper 68% shaft + astragal necking + echinus + square abacus!
  2. North & South Hexastyle (6-column) central porticos w/ continuous Doric triglyph-and-metope
     entablature, Baroque carved oval cartouche + acanthus scrollwork on North pediment, and
     circular wreath medallion + festoons on South pediment!
  3. North Gallery Wings: 6 deeply recessed 1F/2F dark-muntin window bays per wing separated by
     5 engaged smooth-lower/fluted-upper Doric half-columns, over rusticated stone plinth w/ cellar vents.
  4. South Gallery Wings (verified in 1930s archival photos 12 & 13!): OPEN 2-story deep recessed
     veranda colonnade (5 freestanding giant Doric columns -> 6 open shadow bays per wing) with
     carved stone balustrades at BOTH 1F floor and 2F balcony slab levels!
  5. East & West Projecting End Pavilions: 4-column tetrastyle pediments North & South, projecting
     central pedimented bay + paired tall narrow corner windows on East & West outer flanks, crowned
     by authentic 4-tier stepped ziggurat standing-seam oxidized-copper roofs inside stone parapets!
  6. Central Attic Pylons (w/ carved cylindrical corner scroll pilasters), stepped Square Clerestory
     Drum with 3 recessed square attic windows on ALL 4 faces, 4 cardinal stone cartouche blocks at
     the dome collar, and smooth Hemispherical Roman Pantheon Verdigris-Copper Dome (16 standing-seam
     vertical ribs + 6 concentric stepped horizontal scale rings + skylight oculus cap + finial).

Low-Memory / Gaming-Safe Usage (NO Colab, NO baking):
  OMP_NUM_THREADS=2 nice -n 19 ionice -c3 blender --background --threads 2 --python scripts/sculpt_v5_governor_museum.py -- --round 1 --engine workbench --views 6view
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
OUT_DIR = os.path.join(REPO_ROOT, "outbox", "v5_run", "governor_museum")
DESKTOP_OUT = "/home/riverlupin/桌面/台北城/臺灣總督府博物館"
PBR_DIR = os.path.join(REPO_ROOT, "assets_pbr", "polyhaven")

# =============================================================================
# VERIFIED ARCHITECTURAL DIMENSIONS (METERS — OSM 90.99m x 32.05m + Z19 + 1930s)
# =============================================================================
# X-axis stations (Symmetric E-W, total span [-45.4, +45.4] = 90.8 m)
CTR_HALF_W = 11.50          # Central pavilion rusticated body: X in [-11.5, +11.5] (23.0 m)
PORTICO_HALF_W = 9.70       # 6-column portico span: X in [-9.7, +9.7] (19.4 m)
WING_X0 = 11.50             # Gallery wing inner junction
WING_X1 = 31.60             # Gallery wing outer junction (L = 20.10 m = 6 bays x 3.35 m)
END_X0 = 31.60              # End pavilion inner edge
END_X1 = 44.60              # End pavilion main outer wall (W = 13.00 m)
END_PROJ_X = 45.45          # End pavilion projecting E/W outer pedimented bay

# Y-axis stations (+Y = North Main Front, -Y = South Park Veranda)
CTR_BODY_Y = 13.35          # Central pavilion solid ashlar side wall extent Y in [-13.35, +13.35]
PORTICO_COL_Y = 15.15       # Centerline of 6-column North/South portico shafts
PORTICO_EDGE_Y = 15.95      # Outer edge of portico stylobate / pediment fascia
WING_HALF_D = 8.20          # Gallery wings: Y in [-8.20, +8.20] (16.40 m deep)
END_HALF_D = 10.80          # End pavilions: Y in [-10.80, +10.80] (21.60 m deep)

# Z elevations (meters, Z = 0.0 ground)
Z_PLINTH = 1.95             # Raised rusticated granite basement plinth (w/ cellar vent windows)
Z_1F_FLOOR = 2.00           # Stylobate / 1F main deck
Z_2F_SLAB = 6.75            # Mid-height 2F gallery slab (South veranda 2F balustrade level)
Z_WING_COL_TOP = 11.25      # Top of wing engaged & veranda Doric columns
Z_WING_ARCH_TOP = 12.10     # Top of wing architrave
Z_WING_FRIEZE_TOP = 12.90   # Top of wing Doric triglyph/metope frieze
Z_WING_CORNICE = 13.45      # Wing cornice top
Z_WING_RIDGE = 15.65        # Wing copper gable roof ridge

Z_CTR_COL_TOP = 11.75       # Top of giant central hexastyle portico columns (slightly grander!)
Z_CTR_ARCH_TOP = 12.65      # Central architrave top
Z_CTR_FRIEZE_TOP = 13.55    # Central triglyph frieze top
Z_CTR_CORNICE = 14.15       # Central cornice / pediment horizontal bed
Z_CTR_PED_APEX = 18.05      # North & South central triangular pediment apex (verified vs museum_ntm.jpg!)

Z_ATTIC_TOP = 17.65         # Central attic parapet & carved corner pylons
Z_DRUM_SQ_BASE = 17.20      # Square clerestory drum base
Z_DRUM_SQ_TOP = 21.30       # Square clerestory drum cornice (calibrated to 1939 front axis photo 16!)
Z_DRUM_RING_BASE = 21.30    # Sloped copper shoulder + cylindrical dome drum base
Z_DOME_SPRING = 22.70       # Hemispherical Pantheon copper dome springline
DOME_R = 6.95               # Dome outer radius (diameter ~13.9 m, verified on Z19!)
DOME_H = 5.15               # Slightly flattened classical Pantheon dome height -> crown ~27.85 m
Z_LANTERN_TOP = 28.50       # Circular oculus skylight cap
Z_FINIAL_TOP = 29.85        # Slender copper finial spire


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
    r = srgb_to_lin(int(h[0:2], 16) / 255.0)
    g = srgb_to_lin(int(h[2:4], 16) / 255.0)
    b = srgb_to_lin(int(h[4:6], 16) / 255.0)
    return (r, g, b, alpha)


def find_pbr_tex(folder, suffix):
    d = os.path.join(PBR_DIR, folder)
    if not os.path.isdir(d):
        return None
    for fn in sorted(os.listdir(d)):
        if fn.lower().endswith((".jpg", ".png")) and suffix in fn.lower():
            return os.path.join(d, fn)
    return None


def make_material(name, hex_color, roughness=0.78, metallic=0.02, pbr_folder=None, uv_scale=1.0, bump_strength=0.20):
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
    # Verified color palette from museum_ntm.jpg, 18_aerial, 23, 24, 26, 27:
    # Warm cream-buff sandstone/washed-stucco classical masonry + weathered grey granite plinth +
    # pale verdigris oxidized-copper dome & standing-seam roofs + deep bronze-brown wood sashes!
    return {
        "stone_main":   make_material("GGM_StoneMain",   "#DED6C3", 0.80, 0.02, "washed_stucco", 0.14, 0.22),
        "stone_trim":   make_material("GGM_StoneTrim",   "#ECE5D5", 0.72, 0.02, "washed_stucco", 0.16, 0.18),
        "stone_carved": make_material("GGM_StoneCarved", "#CFC5B0", 0.76, 0.02, "washed_stucco", 0.22, 0.28),
        "stone_col":    make_material("GGM_StoneColumn", "#E4DCCB", 0.74, 0.02, "washed_stucco", 0.18, 0.16),
        "plinth_stone": make_material("GGM_PlinthStone", "#9F9A8F", 0.86, 0.02, "gray_granite",  0.22, 0.30),
        "steps_granite":make_material("GGM_StepsGranite","#73706B", 0.84, 0.02, "gray_granite",  0.25, 0.28),
        "copper_dome":  make_material("GGM_CopperDome",  "#6E9687", 0.44, 0.28, "oxidized_copper", 0.18, 0.18),
        "copper_rib":   make_material("GGM_CopperRib",   "#4B6B5F", 0.40, 0.34, "oxidized_copper", 0.22, 0.16),
        "copper_roof":  make_material("GGM_CopperRoof",  "#628376", 0.48, 0.26, "oxidized_copper", 0.15, 0.20),
        "wood_dark":    make_material("GGM_WoodDark",    "#261B15", 0.56, 0.05, "dark_wood",     0.40, 0.16),
        "glass":        make_material("GGM_Glass",       "#152432", 0.08, 0.18, None),
        "dark_recess":  make_material("GGM_DarkRecess",  "#121110", 0.96, 0.00, None),
        "iron_lamp":    make_material("GGM_IronLamp",    "#1F2225", 0.42, 0.72, None),
        "lamp_globe":   make_material("GGM_LampGlobe",   "#F6F1E5", 0.18, 0.05, None),
        "paving":       make_material("GGM_PlazaPaving", "#AAA69D", 0.88, 0.02, "gray_granite",  0.10, 0.18),
        "lawn":         make_material("GGM_ParkLawn",    "#556B45", 0.94, 0.00, None),
    }


class MeshBuilder:
    def __init__(self, name, col, mat):
        self.name = name
        self.col = col
        self.mat = mat
        self.bm = bmesh.new()

    def _xform(self, geom, mat4):
        bmesh.ops.transform(self.bm, matrix=mat4, verts=geom["verts"])

    def add_box(self, center, size, rot_z=0.0, rot_euler=None):
        mat = Matrix.Translation(Vector(center))
        if rot_euler is not None:
            mat = mat @ Euler(rot_euler, "XYZ").to_matrix().to_4x4()
        elif rot_z != 0.0:
            mat = mat @ Matrix.Rotation(rot_z, 4, "Z")
        mat = mat @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
        bmesh.ops.create_cube(self.bm, size=1.0, matrix=mat)

    def add_cyl(self, center, r1, r2, h, segs=16, rot_euler=None, cap_ends=True):
        mat = Matrix.Translation(Vector(center))
        if rot_euler is not None:
            mat = mat @ Euler(rot_euler, "XYZ").to_matrix().to_4x4()
        bmesh.ops.create_cone(
            self.bm, cap_ends=cap_ends, cap_tris=False, segments=segs,
            radius1=r1, radius2=r2, depth=h, matrix=mat
        )

    def add_sphere(self, center, rx, ry, rz, u_segs=16, v_segs=10):
        mat = Matrix.Translation(Vector(center)) @ Matrix.Diagonal((rx, ry, rz, 1.0))
        bmesh.ops.create_uvsphere(self.bm, u_segments=u_segs, v_segments=v_segs, radius=1.0, matrix=mat)

    def add_prism(self, pts_2d, z0, z1):
        """Extrude a 2D CCW/CW polygon in XY from z0 to z1."""
        vs0 = [self.bm.verts.new((x, y, z0)) for (x, y) in pts_2d]
        vs1 = [self.bm.verts.new((x, y, z1)) for (x, y) in pts_2d]
        n = len(pts_2d)
        try:
            self.bm.faces.new(vs0[::-1])
            self.bm.faces.new(vs1)
        except ValueError:
            pass
        for i in range(n):
            j = (i + 1) % n
            try:
                self.bm.faces.new([vs0[i], vs0[j], vs1[j], vs1[i]])
            except ValueError:
                pass

    def add_quad(self, p0, p1, p2, p3):
        v = [self.bm.verts.new(Vector(p)) for p in (p0, p1, p2, p3)]
        try:
            self.bm.faces.new(v)
        except ValueError:
            pass

    def add_tri(self, p0, p1, p2):
        v = [self.bm.verts.new(Vector(p)) for p in (p0, p1, p2)]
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
# ARCHITECTURAL COMPONENT GENERATORS
# =============================================================================
def add_doric_column(M, cx, cy, z0, z1, r_bot=0.58, r_top=0.49, half_dir=None):
    """
    Authentic Governor-General Museum Greek-Doric Column (verified in close-ups 23, 26, 27!):
      - Stands DIRECTLY on stylobate (no Attic base torus!).
      - Lower 32% of shaft: SMOOTH unfluted cylindrical protective drum + crisp transition astragal ring.
      - Upper 68% of shaft: 20 crisp shallow Doric flutes (modeled as alternating convex/concave ribs!).
      - Capital: triple necking rings (annulets) + curved flared Doric echinus + thick square abacus!
    If half_dir is given (e.g. +1 for +Y engaged half-column), shifts slightly into wall cleanly.
    """
    h = z1 - z0
    cap_h = r_bot * 1.15
    abacus_h = cap_h * 0.44
    echinus_h = cap_h * 0.44
    neck_h = cap_h * 0.12
    shaft_h = h - cap_h
    z_split = z0 + shaft_h * 0.315  # Verified smooth lower ~31.5% drum!
    r_split = r_bot + (r_top - r_bot) * 0.28

    # 1. Lower smooth unfluted drum (slight subtle taper)
    M["stone_col"].add_cyl((cx, cy, (z0 + z_split) * 0.5), r_bot * 1.01, r_split * 1.01, z_split - z0, segs=24)
    # Subtle masonry joint seam rings on smooth lower drum
    M["stone_trim"].add_cyl((cx, cy, z0 + 0.04), r_bot * 1.03, r_bot * 1.02, 0.08, segs=24)
    M["stone_trim"].add_cyl((cx, cy, z_split), r_split * 1.025, r_split * 1.025, 0.07, segs=24)

    # 2. Upper fluted shaft (core cylinder + 20 sharp Doric arris ridges around circumference!)
    z_neck = z1 - cap_h
    upper_h = z_neck - z_split
    M["stone_col"].add_cyl((cx, cy, (z_split + z_neck) * 0.5), r_split * 0.945, r_top * 0.945, upper_h, segs=20)
    # 20 vertical Doric arris ribs (subtle proud ridges creating crisp vertical flute shadows in Workbench & Cycles!)
    n_flutes = 20
    rib_w = (2.0 * math.pi * r_top / n_flutes) * 0.32
    for i in range(n_flutes):
        ang = (2.0 * math.pi * i) / n_flutes
        # If engaged half-column on +Y or -Y wall, only add flutes on exposed side to save polys!
        if half_dir == "+Y" and math.sin(ang) < -0.15:
            continue
        if half_dir == "-Y" and math.sin(ang) > 0.15:
            continue
        if half_dir == "+X" and math.cos(ang) < -0.15:
            continue
        if half_dir == "-X" and math.cos(ang) > 0.15:
            continue
        rm = (r_split + r_top) * 0.5 * 0.975
        rx = cx + rm * math.cos(ang)
        ry = cy + rm * math.sin(ang)
        # Slight inward tilt following column entasis taper
        M["stone_col"].add_box((rx, ry, (z_split + z_neck) * 0.5), (0.045, rib_w, upper_h - 0.08), rot_z=ang)

    # 3. Necking astragal / annulet rings
    M["stone_trim"].add_cyl((cx, cy, z_neck + neck_h * 0.35), r_top * 1.04, r_top * 1.04, neck_h * 0.45, segs=20)
    M["stone_trim"].add_cyl((cx, cy, z_neck + neck_h * 0.85), r_top * 1.07, r_top * 1.09, neck_h * 0.45, segs=20)

    # 4. Flared Doric Echinus (2-step smooth flare for crisp curved profile)
    z_ech0 = z_neck + neck_h
    z_ech1 = z_ech0 + echinus_h * 0.5
    z_ech2 = z_ech0 + echinus_h
    r_ech_mid = r_top * 1.24
    r_ech_top = r_bot * 1.32
    M["stone_trim"].add_cyl((cx, cy, (z_ech0 + z_ech1) * 0.5), r_top * 1.07, r_ech_mid, echinus_h * 0.5, segs=24)
    M["stone_trim"].add_cyl((cx, cy, (z_ech1 + z_ech2) * 0.5), r_ech_mid, r_ech_top, echinus_h * 0.5, segs=24)

    # 5. Thick Square Doric Abacus
    ab_w = r_bot * 2.58
    M["stone_trim"].add_box((cx, cy, z1 - abacus_h * 0.5), (ab_w, ab_w, abacus_h))


def add_doric_entablature_run(M, p0, p1, outward_normal, z_arch0, z_arch1, z_frieze1, z_corn1, triglyph_step=1.68):
    """
    Build a continuous horizontal Greek-Doric entablature along line segment p0->p1 facing outward_normal (unit XY vec):
      - Smooth Architrave + proud Taenia band
      - Triglyph (3 vertical carved bars + Regula/Guttae) & recessed Metope frieze
      - Projecting Mutule soffit + multi-stepped Cornice
    """
    v0 = Vector((p0[0], p0[1], 0.0))
    v1 = Vector((p1[0], p1[1], 0.0))
    seg = v1 - v0
    length = seg.length
    if length < 0.2:
        return
    u_dir = seg.normalized()
    n_dir = Vector((outward_normal[0], outward_normal[1], 0.0)).normalized()
    rot_z = math.atan2(u_dir.y, u_dir.x)
    mid = (v0 + v1) * 0.5

    def place_run(mat_key, z_lo, z_hi, depth_out, depth_in=0.25, extra_len=0.0):
        tot_d = depth_out + depth_in
        off_n = (depth_out - depth_in) * 0.5
        c = mid + n_dir * off_n
        M[mat_key].add_box((c.x, c.y, (z_lo + z_hi) * 0.5), (length + extra_len, tot_d, z_hi - z_lo), rot_z=rot_z)

    # Smooth Architrave
    place_run("stone_trim", z_arch0, z_arch1 - 0.12, 0.24, 0.40)
    # Proud Taenia fillet band at top of architrave
    place_run("stone_trim", z_arch1 - 0.12, z_arch1, 0.34, 0.35, extra_len=0.14)

    # Frieze backing (metopes)
    place_run("stone_main", z_arch1, z_frieze1, 0.22, 0.40)

    # Triglyphs + Guttae drops along frieze!
    n_trig = max(2, int(round(length / triglyph_step)))
    fh = z_frieze1 - z_arch1
    for i in range(n_trig + 1):
        t = i / n_trig
        tp = v0.lerp(v1, t)
        # Main triglyph tablet
        tc = tp + n_dir * 0.27
        M["stone_trim"].add_box((tc.x, tc.y, (z_arch1 + z_frieze1) * 0.5), (0.48, 0.10, fh - 0.04), rot_z=rot_z)
        # 3 raised vertical glyph bars (creating 2 deep vertical channels)
        for bx in (-0.17, 0.0, 0.17):
            bc = tp + u_dir * bx + n_dir * 0.33
            M["stone_carved"].add_box((bc.x, bc.y, (z_arch1 + z_frieze1) * 0.5), (0.09, 0.06, fh - 0.10), rot_z=rot_z)
        # Regula + guttae bar just below taenia
        gc_p = tp + n_dir * 0.32
        M["stone_carved"].add_box((gc_p.x, gc_p.y, z_arch1 - 0.17), (0.50, 0.08, 0.08), rot_z=rot_z)

    # Multi-stepped projecting Cornice (bed mold + mutule dentils + corona overhang + cyma crown)
    ch = z_corn1 - z_frieze1
    place_run("stone_trim", z_frieze1, z_frieze1 + ch * 0.24, 0.38, 0.35, extra_len=0.22)
    # Dentil / mutule blocks under corona
    n_mut = max(4, int(round(length / 0.55)))
    for i in range(n_mut + 1):
        mp = v0.lerp(v1, i / n_mut) + n_dir * 0.46
        M["stone_carved"].add_box((mp.x, mp.y, z_frieze1 + ch * 0.34), (0.26, 0.26, ch * 0.16), rot_z=rot_z)
    # Main projecting Corona slab
    place_run("stone_trim", z_frieze1 + ch * 0.40, z_frieze1 + ch * 0.78, 0.78, 0.35, extra_len=0.80)
    # Top Cyma drip lip
    place_run("stone_trim", z_frieze1 + ch * 0.78, z_corn1, 0.90, 0.35, extra_len=0.96)


def add_classical_pediment(M, cx, cy, rot_z, width, depth, z_base, z_apex, style="baroque_north"):
    """
    Build a richly molded classical triangular pediment with recessed tympanum, raking cornice,
    mutule blocks, acroterion crown, and high-relief sculptural Baroque cartouche or circular wreath!
    Local frame: +X = along pediment width, +Y = outward front face, +Z = up.
    """
    hw = width * 0.5
    hd = depth * 0.5
    rot = Matrix.Rotation(rot_z, 4, "Z")
    origin = Vector((cx, cy, 0.0))

    def to_w(lx, ly, lz):
        return origin + (rot @ Vector((lx, ly, lz)))

    # 1. Triangular solid backing gable prism (recessed behind raking cornice)
    # Build via front & back triangular faces + sloped top sides
    def build_tri_prism(mat_key, half_w, y_back, y_front, zb, za):
        p_bl = to_w(-half_w, y_back, zb)
        p_br = to_w(+half_w, y_back, zb)
        p_bt = to_w(0.0, y_back, za)
        p_fl = to_w(-half_w, y_front, zb)
        p_fr = to_w(+half_w, y_front, zb)
        p_ft = to_w(0.0, y_front, za)
        M[mat_key].add_tri(p_fl, p_fr, p_ft)
        M[mat_key].add_tri(p_br, p_bl, p_bt)
        M[mat_key].add_quad(p_bl, p_fl, p_ft, p_bt)
        M[mat_key].add_quad(p_fr, p_br, p_bt, p_ft)
        M[mat_key].add_quad(p_bl, p_br, p_fr, p_fl)

    # Inner recessed tympanum body — extends full height right up under raking cornice so ZERO air gap from side/rear!
    build_tri_prism("stone_main", hw + 0.12, -hd, hd * 0.50, z_base, z_apex + 0.22)

    # 2. Horizontal base sill of pediment
    M["stone_trim"].add_local_box((cx, cy, z_base + 0.14), rot_z, (0.0, hd * 0.48, 0.0), (width + 0.65, depth * 0.55, 0.28))

    # 3. Sloped raking cornice beams (left & right slopes, crisp multi-tier classical ^ gable!)
    # NOTE: Right-handed rotation around local +Y by (+slope_ang) tilts +X DOWN (from apex to +hw corner)!
    slope_dx = hw + 0.58
    slope_dz = (z_apex - z_base) + 0.20
    slope_len = math.hypot(slope_dx, slope_dz)
    slope_ang = math.atan2(slope_dz, slope_dx)

    for sgn in (-1.0, 1.0):
        # Midpoint along slope from apex (0, z_apex) down to corner (sgn * slope_dx, z_base)
        mx = sgn * (slope_dx * 0.5)
        mz = z_base + slope_dz * 0.5 + 0.06
        m_rot = Matrix.Rotation(rot_z, 4, "Z") @ Matrix.Rotation(sgn * slope_ang, 4, "Y")
        eul = m_rot.to_euler("XYZ")
        # Raking lower bed + corona overhang + top cyma drip edge (extending cleanly back to -hd so solid in side profile!)
        for off_y, off_z, thick_z, d_y in [
            (0.08,      0.00, 0.24, depth * 1.12),
            (hd * 0.36, 0.20, 0.26, depth * 1.16),
            (hd * 0.44, 0.39, 0.16, depth * 1.24),
        ]:
            p = to_w(mx, off_y, mz + off_z)
            M["stone_trim"].add_box(p, (slope_len + 0.16, d_y, thick_z), rot_euler=eul)

        # Raking dentil / mutule blocks tucked crisply under raking corona
        n_d = max(5, int(slope_len / 0.52))
        for k in range(1, n_d):
            t = k / n_d
            dx = sgn * slope_dx * (1.0 - t)
            dz = z_base + slope_dz * t - 0.06
            dp = to_w(dx, hd * 0.56, dz)
            M["stone_carved"].add_box(dp, (0.20, 0.24, 0.14), rot_euler=eul)

    # Peak ridge cap block (acroterion apex molding cleanly joining left & right raking cornices!)
    M["stone_trim"].add_local_box((cx, cy, z_apex + 0.40), rot_z, (0.0, hd * 0.32, 0.0), (0.96, depth * 1.20, 0.34))

    # 4. Sculptural Tympanum High-Relief Ornament (verified in museum_ntm.jpg & 12_museum_1930!)
    tymp_y = hd * 0.52
    tymp_h = (z_apex - z_base) - 0.55
    zc = z_base + 0.24 + tymp_h * 0.46
    if style == "baroque_north":
        # Grand Baroque Shield Cartouche + intertwined sweeping S-curve acanthus ribbons & rosettes (museum_ntm.jpg!)
        # Layered sculpted shield cartouche in center
        M["stone_carved"].add_local_box((cx, cy, zc + 0.04), rot_z, (0.0, tymp_y + 0.08, 0.0), (1.72, 0.24, tymp_h * 0.72))
        M["stone_trim"].add_local_box((cx, cy, zc + 0.04), rot_z, (0.0, tymp_y + 0.15, 0.0), (1.16, 0.18, tymp_h * 0.60))
        M["stone_carved"].add_local_box((cx, cy, zc + 0.04), rot_z, (0.0, tymp_y + 0.22, 0.0), (0.82, 0.12, tymp_h * 0.46))
        # Scrolled baroque crown crest & side ear-volutes embracing the shield
        M["stone_carved"].add_sphere(to_w(0.0, tymp_y + 0.16, zc + tymp_h * 0.39), 0.48, 0.22, 0.30, 12, 8)
        M["stone_carved"].add_sphere(to_w(0.0, tymp_y + 0.14, zc - tymp_h * 0.37), 0.34, 0.18, 0.22, 10, 6)
        for sgn in (-1.0, 1.0):
            # Embracing S-volute scrolls hugging shield left & right
            for (lx, lz, sx, sz, tilt) in [
                (1.12, zc + 0.35, 0.58, 0.24, -0.55),
                (1.26, zc - 0.05, 0.44, 0.52, +0.25),
                (1.15, zc - 0.48, 0.54, 0.22, +0.45),
                # Sweeping diagonal acanthus vine & ribbon tendrils radiating smoothly to pediment corners!
                (2.05, z_base + 1.38, 1.05, 0.24, +0.34),
                (2.20, z_base + 0.78, 1.15, 0.22, -0.20),
                (3.15, z_base + 1.15, 1.10, 0.22, +0.30),
                (3.35, z_base + 0.64, 1.20, 0.20, -0.15),
                (4.35, z_base + 0.92, 1.05, 0.20, +0.28),
                (4.60, z_base + 0.54, 1.15, 0.18, -0.12),
                (5.65, z_base + 0.68, 1.00, 0.18, +0.25),
                (6.05, z_base + 0.44, 0.95, 0.16, -0.08),
                (7.05, z_base + 0.46, 0.85, 0.15, +0.18),
            ]:
                m_r = Matrix.Rotation(rot_z, 4, "Z") @ Matrix.Rotation(sgn * tilt, 4, "Y")
                M["stone_carved"].add_box(to_w(sgn * lx, tymp_y + 0.10, lz), (sx, 0.20, sz), rot_euler=m_r.to_euler("XYZ"))
            # Carved circular floral rosettes punctuating the vine scrolls (museum_ntm.jpg!)
            m_cyl = Matrix.Rotation(rot_z, 4, "Z") @ Matrix.Rotation(math.radians(90.0), 4, "X")
            for (rx, rz, rad) in [
                (1.85, z_base + 1.10, 0.34),
                (2.95, z_base + 0.88, 0.30),
                (4.15, z_base + 0.72, 0.26),
                (5.35, z_base + 0.56, 0.22),
                (6.55, z_base + 0.44, 0.18),
            ]:
                M["stone_trim"].add_cyl(to_w(sgn * rx, tymp_y + 0.15, rz), rad, rad * 0.85, 0.16, segs=12, rot_euler=m_cyl.to_euler("XYZ"))
    elif style == "wreath_south":
        # Circular laurel wreath medallion + sweeping draped festoon ribbons (12_museum_1930_10_south_terminus.jpg!)
        r_med = min(0.96, tymp_h * 0.34)
        m_rot = Matrix.Rotation(rot_z, 4, "Z") @ Matrix.Rotation(math.radians(90.0), 4, "X")
        M["stone_carved"].add_cyl(to_w(0.0, tymp_y + 0.10, zc), r_med * 1.18, r_med * 1.18, 0.24, segs=22, rot_euler=m_rot.to_euler("XYZ"))
        M["stone_main"].add_cyl(to_w(0.0, tymp_y + 0.15, zc), r_med * 0.72, r_med * 0.72, 0.22, segs=18, rot_euler=m_rot.to_euler("XYZ"))
        for sgn in (-1.0, 1.0):
            # Draped catenary festoon ribbons instead of spheres!
            for (lx, lz, sx, sz, tilt) in [
                (2.15, z_base + 1.25, 1.25, 0.22, +0.32),
                (3.45, z_base + 0.90, 1.35, 0.20, +0.26),
                (4.80, z_base + 0.64, 1.25, 0.18, +0.20),
                (6.15, z_base + 0.46, 1.10, 0.16, +0.14),
            ]:
                m_r = Matrix.Rotation(rot_z, 4, "Z") @ Matrix.Rotation(sgn * tilt, 4, "Y")
                M["stone_carved"].add_box(to_w(sgn * lx, tymp_y + 0.10, lz), (sx, 0.18, sz), rot_euler=m_r.to_euler("XYZ"))
            for (rx, rz, rad) in [(2.65, z_base + 0.96, 0.28), (4.15, z_base + 0.72, 0.24), (5.55, z_base + 0.52, 0.20)]:
                M["stone_trim"].add_cyl(to_w(sgn * rx, tymp_y + 0.14, rz), rad, rad * 0.85, 0.14, segs=12, rot_euler=m_rot.to_euler("XYZ"))
    else:
        # Compact circular oculus/medallion relief + flanking ribbon strips for End Pavilion pediments
        r_med = min(0.68, tymp_h * 0.34)
        m_rot = Matrix.Rotation(rot_z, 4, "Z") @ Matrix.Rotation(math.radians(90.0), 4, "X")
        M["stone_carved"].add_cyl(to_w(0.0, tymp_y + 0.08, zc), r_med * 1.15, r_med * 1.15, 0.20, segs=16, rot_euler=m_rot.to_euler("XYZ"))
        M["stone_main"].add_cyl(to_w(0.0, tymp_y + 0.12, zc), r_med * 0.68, r_med * 0.68, 0.18, segs=16, rot_euler=m_rot.to_euler("XYZ"))
        for sgn in (-1.0, 1.0):
            m_r = Matrix.Rotation(rot_z, 4, "Z") @ Matrix.Rotation(sgn * 0.22, 4, "Y")
            M["stone_carved"].add_box(to_w(sgn * (r_med + 1.15), tymp_y + 0.08, z_base + 0.68), (1.35, 0.14, 0.18), rot_euler=m_r.to_euler("XYZ"))


def add_recessed_window(M, wx, wy, z0, z1, width, rot_z, cols=3, rows=4, recess=0.28, add_sill=True):
    """
    Crisp 3D recessed multi-pane dark-frame classical window (guaranteed PROUD of backing wall, framed
    by proud 3D stone reveals/jambs/lintel/sill so it is NEVER buried behind wall masonry!).
    Local frame: +X = width, +Y = outward normal from wall face (wx, wy), +Z = up.
    """
    h = z1 - z0
    zc = (z0 + z1) * 0.5
    # Proud 3D stone reveal surround boxing the window opening (casts true architectural depth shadows!)
    reveal_d = max(0.18, min(0.28, recess))
    jamb_w = 0.16
    M["stone_trim"].add_local_box((wx, wy, zc), rot_z, (-width * 0.5 - jamb_w * 0.5, reveal_d * 0.5, 0.0), (jamb_w, reveal_d, h + 0.10))
    M["stone_trim"].add_local_box((wx, wy, zc), rot_z, (+width * 0.5 + jamb_w * 0.5, reveal_d * 0.5, 0.0), (jamb_w, reveal_d, h + 0.10))
    M["stone_trim"].add_local_box((wx, wy, z1 + 0.09), rot_z, (0.0, reveal_d * 0.55, 0.0), (width + jamb_w * 2.0 + 0.12, reveal_d + 0.06, 0.18))
    if add_sill:
        M["stone_trim"].add_local_box((wx, wy, z0 - 0.09), rot_z, (0.0, reveal_d * 0.62, 0.0), (width + jamb_w * 2.0 + 0.18, reveal_d + 0.12, 0.18))
    else:
        M["stone_trim"].add_local_box((wx, wy, z0 - 0.04), rot_z, (0.0, reveal_d * 0.45, 0.0), (width + jamb_w * 2.0, reveal_d, 0.08))

    # Dark shadow backing proud of wall face (local_y = +0.03), then reflective glass (+0.07), then dark muntin frame (+0.11)!
    M["dark_recess"].add_local_box((wx, wy, zc), rot_z, (0.0, 0.03, 0.0), (width, 0.04, h))
    M["glass"].add_local_box((wx, wy, zc), rot_z, (0.0, 0.07, 0.0), (width - 0.08, 0.03, h - 0.08))
    # Perimeter dark-wood outer frame proud of glass
    ft = 0.095
    fy = 0.11
    M["wood_dark"].add_local_box((wx, wy, zc), rot_z, (-width * 0.5 + ft * 0.5, fy, 0.0), (ft, 0.09, h))
    M["wood_dark"].add_local_box((wx, wy, zc), rot_z, (+width * 0.5 - ft * 0.5, fy, 0.0), (ft, 0.09, h))
    M["wood_dark"].add_local_box((wx, wy, z1 - ft * 0.5), rot_z, (0.0, fy, 0.0), (width, 0.09, ft))
    M["wood_dark"].add_local_box((wx, wy, z0 + ft * 0.5), rot_z, (0.0, fy, 0.0), (width, 0.09, ft))
    # Interior muntin grid bars
    for c in range(1, cols):
        lx = -width * 0.5 + width * (c / cols)
        M["wood_dark"].add_local_box((wx, wy, zc), rot_z, (lx, fy + 0.02, 0.0), (0.048, 0.06, h - 0.08))
    for r in range(1, rows):
        lz = z0 + h * (r / rows)
        thick = 0.085 if (rows >= 4 and r == rows // 2) else 0.048
        M["wood_dark"].add_local_box((wx, wy, lz), rot_z, (0.0, fy + 0.02, 0.0), (width - 0.08, 0.06, thick))


def add_stone_balustrade(M, p0, p1, z0, height=1.02, spacing=0.34):
    """Open carved classical stone balustrade with bottom rail, turned balusters, and molded top handrail."""
    v0 = Vector((p0[0], p0[1], 0.0))
    v1 = Vector((p1[0], p1[1], 0.0))
    seg = v1 - v0
    L = seg.length
    if L < 0.3:
        return
    rot_z = math.atan2(seg.y, seg.x)
    mid = (v0 + v1) * 0.5
    M["stone_trim"].add_box((mid.x, mid.y, z0 + 0.10), (L, 0.26, 0.20), rot_z=rot_z)
    M["stone_trim"].add_box((mid.x, mid.y, z0 + height - 0.09), (L + 0.04, 0.32, 0.18), rot_z=rot_z)
    n_bal = max(2, int(L / spacing) - 1)
    bh = height - 0.38
    zb = z0 + 0.20 + bh * 0.5
    for i in range(1, n_bal + 1):
        bp = v0.lerp(v1, i / (n_bal + 1))
        M["stone_carved"].add_cyl((bp.x, bp.y, zb - bh * 0.18), 0.055, 0.082, bh * 0.52, segs=8)
        M["stone_carved"].add_cyl((bp.x, bp.y, zb + bh * 0.24), 0.082, 0.052, bh * 0.44, segs=8)


def add_ashlar_joints(M, cx, cy, z0, z1, width, depth, rot_z=0.0, course_h=0.68):
    """Subtle horizontal rusticated ashlar masonry courses (adds crisp architectural shadow lines!)."""
    n_courses = int((z1 - z0) / course_h)
    for k in range(1, n_courses):
        z = z0 + k * course_h
        M["stone_carved"].add_box((cx, cy, z), (width + 0.06, depth + 0.06, 0.05), rot_z=rot_z)


def add_three_globe_lamp(M, lx, ly, z0):
    """Iconic 1915 Cast-Iron 3-Globe Entrance Streetlamp flanking North Portico Stairs (photo 16, 23, 26!)."""
    # Fluted stone pedestal on staircase cheek
    M["steps_granite"].add_box((lx, ly, z0 + 0.42), (0.86, 0.86, 0.84))
    M["stone_trim"].add_box((lx, ly, z0 + 0.88), (0.96, 0.96, 0.12))
    # Ornate dark cast-iron column base + shaft
    zb = z0 + 0.94
    M["iron_lamp"].add_cyl((lx, ly, zb + 0.18), 0.28, 0.16, 0.36, segs=12)
    M["iron_lamp"].add_cyl((lx, ly, zb + 0.95), 0.11, 0.08, 1.35, segs=10)
    M["iron_lamp"].add_cyl((lx, ly, zb + 1.66), 0.18, 0.12, 0.14, segs=12)
    # 3 radiating curved arms + white frosted glass globes
    z_arm = zb + 1.72
    for k in range(3):
        ang = math.radians(k * 120.0 + 30.0)
        ax = lx + 0.36 * math.cos(ang)
        ay = ly + 0.36 * math.sin(ang)
        M["iron_lamp"].add_box(((lx + ax) * 0.5, (ly + ay) * 0.5, z_arm), (0.38, 0.06, 0.06), rot_z=ang)
        M["iron_lamp"].add_cyl((ax, ay, z_arm + 0.06), 0.09, 0.06, 0.10, segs=10)
        M["lamp_globe"].add_sphere((ax, ay, z_arm + 0.24), 0.16, 0.16, 0.17, 12, 8)
    # Central finial spike
    M["iron_lamp"].add_cyl((lx, ly, z_arm + 0.20), 0.06, 0.015, 0.38, segs=8)


# =============================================================================
# 1. CENTRAL PAVILION, NORTH & SOUTH HEXASTYLE PORTICOS, ATTIC & PANTHEON DOME
# =============================================================================
def build_central_pavilion_and_dome(M):
    # A. Central Basement Plinth & Core Masonry Block
    M["plinth_stone"].add_box((0.0, 0.0, Z_PLINTH * 0.5), (CTR_HALF_W * 2.0 + 0.30, CTR_BODY_Y * 2.0 + 0.25, Z_PLINTH))
    # Portico stylobate slabs projecting North (+Y) & South (-Y)
    for sgn in (1.0, -1.0):
        M["plinth_stone"].add_box((0.0, sgn * 14.55, Z_PLINTH * 0.5), (PORTICO_HALF_W * 2.0 + 0.90, 2.85, Z_PLINTH))
        # Upper stylobate cap step
        M["stone_trim"].add_box((0.0, sgn * 14.55, Z_PLINTH + 0.06), (PORTICO_HALF_W * 2.0 + 1.05, 2.98, 0.12))

    # Main recessed central stone body behind the porticos (leaves deep 2.7 m shadowed vestibules N & S!)
    M["stone_main"].add_box((0.0, 0.0, (Z_1F_FLOOR + Z_CTR_CORNICE) * 0.5), (CTR_HALF_W * 2.0, 24.40, Z_CTR_CORNICE - Z_1F_FLOOR))

    # Solid Rusticated Side Cheek-Piers framing the North & South porticos (verified in 23 & 26!)
    # Notice in 23 & 26: the central block has heavy ashlar piers at X in [±9.55, ±11.55], Y in [±11.4, ±13.45]
    # with tall narrow vertical 1F & 2F flank windows on East & West faces!
    for sx in (-1.0, 1.0):
        px = sx * 10.55
        M["stone_main"].add_box((px, 0.0, (Z_1F_FLOOR + Z_CTR_CORNICE) * 0.5), (2.05, CTR_BODY_Y * 2.0, Z_CTR_CORNICE - Z_1F_FLOOR))
        add_ashlar_joints(M, px, 0.0, Z_1F_FLOOR + 0.4, Z_CTR_COL_TOP, 2.05, CTR_BODY_Y * 2.0, course_h=0.62)
        # Flank windows on projecting central pavilion East (+X) & West (-X) faces (23 & 26!)
        rot_flank = -math.pi * 0.5 if sx > 0 else math.pi * 0.5
        for sy in (1.0, -1.0):
            wy = sy * 10.75
            # 1F tall narrow flank window + 2F flank window
            add_recessed_window(M, sx * 11.61, wy, 2.85, 5.85, 1.25, rot_flank, cols=2, rows=4, recess=0.26)
            add_recessed_window(M, sx * 11.61, wy, 7.65, 10.35, 1.25, rot_flank, cols=2, rows=3, recess=0.26)

    # B. North (+Y) & South (-Y) 6-Column Hexastyle Giant Doric Porticos
    col_xs = [-9.35 + i * (18.70 / 5.0) for i in range(6)]
    for sgn in (1.0, -1.0):
        cy_col = sgn * PORTICO_COL_Y
        rot_front = 0.0 if sgn > 0 else math.pi
        for cx in col_xs:
            add_doric_column(M, cx, cy_col, Z_1F_FLOOR, Z_CTR_COL_TOP, r_bot=0.64, r_top=0.54)

        # Engaged anta pilasters on the inner corners of the solid cheek-piers behind outer columns
        for sx in (-1.0, 1.0):
            M["stone_trim"].add_box((sx * 9.55, sgn * 13.35, (Z_1F_FLOOR + Z_CTR_COL_TOP) * 0.5), (1.28, 0.52, Z_CTR_COL_TOP - Z_1F_FLOOR))
            M["stone_trim"].add_box((sx * 9.55, sgn * 13.35, Z_CTR_COL_TOP - 0.35), (1.52, 0.72, 0.52))

        # Deep Portico Vestibule Coffered Ceiling Slab & Recessed Front Wall Openings (3 doors + 2 side windows on 1F, 5 windows on 2F!)
        wall_y = sgn * 12.23
        # Horizontal ashlar joints on vestibule wall (recessed cleanly behind window frames)
        add_ashlar_joints(M, 0.0, sgn * 12.10, Z_1F_FLOOR + 0.5, Z_CTR_COL_TOP, 18.8, 0.20, course_h=0.65)
        bay_xs = [(col_xs[i] + col_xs[i + 1]) * 0.5 for i in range(5)]
        for bi, bx in enumerate(bay_xs):
            if bi in (1, 2, 3):
                # 3 Grand Deep Entrance Doors (double dark wood & glass doors + carved classical portal lintel & consoles!)
                add_recessed_window(M, bx, wall_y, Z_1F_FLOOR + 0.05, 5.75, 2.05, rot_front, cols=2, rows=4, recess=0.45, add_sill=False)
                M["stone_trim"].add_box((bx, wall_y + sgn * 0.18, 6.02), (2.68, 0.48, 0.38))
                M["stone_trim"].add_box((bx, wall_y + sgn * 0.24, 6.26), (2.86, 0.56, 0.14))
                for csx in (-1.16, 1.16):
                    M["stone_carved"].add_box((bx + csx, wall_y + sgn * 0.18, 5.56), (0.24, 0.38, 0.62))
            else:
                # Outer 2 bays: tall 1F vestibule windows
                add_recessed_window(M, bx, wall_y, 2.75, 5.75, 1.72, rot_front, cols=3, rows=4, recess=0.35)
            # 2F tall multi-pane vestibule windows (all 5 bays!)
            add_recessed_window(M, bx, wall_y, 7.55, 10.60, 1.78, rot_front, cols=3, rows=4, recess=0.35)

        # Portico Entablature (Front + East/West returns back to central block!)
        ent_y = sgn * (PORTICO_COL_Y + 0.48)
        if sgn > 0:
            add_doric_entablature_run(M, (-PORTICO_HALF_W - 0.35, ent_y), (+PORTICO_HALF_W + 0.35, ent_y), (0, 1), Z_CTR_COL_TOP, Z_CTR_ARCH_TOP, Z_CTR_FRIEZE_TOP, Z_CTR_CORNICE, triglyph_step=1.87)
            add_doric_entablature_run(M, (+PORTICO_HALF_W + 0.35, ent_y), (+PORTICO_HALF_W + 0.35, 13.15), (1, 0), Z_CTR_COL_TOP, Z_CTR_ARCH_TOP, Z_CTR_FRIEZE_TOP, Z_CTR_CORNICE, triglyph_step=1.60)
            add_doric_entablature_run(M, (-PORTICO_HALF_W - 0.35, 13.15), (-PORTICO_HALF_W - 0.35, ent_y), (-1, 0), Z_CTR_COL_TOP, Z_CTR_ARCH_TOP, Z_CTR_FRIEZE_TOP, Z_CTR_CORNICE, triglyph_step=1.60)
        else:
            add_doric_entablature_run(M, (+PORTICO_HALF_W + 0.35, ent_y), (-PORTICO_HALF_W - 0.35, ent_y), (0, -1), Z_CTR_COL_TOP, Z_CTR_ARCH_TOP, Z_CTR_FRIEZE_TOP, Z_CTR_CORNICE, triglyph_step=1.87)
            add_doric_entablature_run(M, (-PORTICO_HALF_W - 0.35, ent_y), (-PORTICO_HALF_W - 0.35, -13.15), (-1, 0), Z_CTR_COL_TOP, Z_CTR_ARCH_TOP, Z_CTR_FRIEZE_TOP, Z_CTR_CORNICE, triglyph_step=1.60)
            add_doric_entablature_run(M, (+PORTICO_HALF_W + 0.35, -13.15), (+PORTICO_HALF_W + 0.35, ent_y), (1, 0), Z_CTR_COL_TOP, Z_CTR_ARCH_TOP, Z_CTR_FRIEZE_TOP, Z_CTR_CORNICE, triglyph_step=1.60)

        # Portico Ceiling Deck
        M["stone_main"].add_box((0.0, sgn * 14.0, Z_CTR_COL_TOP + 0.85), (PORTICO_HALF_W * 2.0 + 0.4, 3.6, 1.70))

        # Classical Sculpted Pediment (North = Baroque Shield & Acanthus; South = Circular Wreath & Festoons!)
        add_classical_pediment(
            M, 0.0, sgn * (PORTICO_COL_Y + 0.25), rot_front,
            width=PORTICO_HALF_W * 2.0 + 0.70, depth=1.65,
            z_base=Z_CTR_CORNICE, z_apex=Z_CTR_PED_APEX,
            style="baroque_north" if sgn > 0 else "wreath_south"
        )

        # Copper standing-seam gable roof running cleanly back from pediment to central attic (ZERO overlap w/ apron!)
        g_hw = PORTICO_HALF_W + 0.10
        g_h = Z_CTR_PED_APEX - Z_CTR_CORNICE - 0.14
        g_y0 = sgn * 12.95
        g_y1 = sgn * (PORTICO_COL_Y - 0.15)
        ya, yb = min(g_y0, g_y1), max(g_y0, g_y1)
        p_tl = (-g_hw, ya, Z_CTR_CORNICE + 0.15)
        p_tr = (+g_hw, ya, Z_CTR_CORNICE + 0.15)
        p_fl = (-g_hw, yb, Z_CTR_CORNICE + 0.15)
        p_fr = (+g_hw, yb, Z_CTR_CORNICE + 0.15)
        p_ra = (0.0, ya, Z_CTR_CORNICE + g_h)
        p_rb = (0.0, yb, Z_CTR_CORNICE + g_h)
        M["copper_roof"].add_quad(p_tl, p_fl, p_rb, p_ra)
        M["copper_roof"].add_quad(p_fr, p_tr, p_ra, p_rb)
        M["copper_rib"].add_box((0.0, (ya + yb) * 0.5, Z_CTR_CORNICE + g_h + 0.05), (0.28, yb - ya, 0.18))

    # Central Pavilion East/West side entablature segments (from Y = -13.35 to +13.35)
    add_doric_entablature_run(M, (CTR_HALF_W, -CTR_BODY_Y), (CTR_HALF_W, +CTR_BODY_Y), (1, 0), Z_CTR_COL_TOP, Z_CTR_ARCH_TOP, Z_CTR_FRIEZE_TOP, Z_CTR_CORNICE, triglyph_step=1.78)
    add_doric_entablature_run(M, (-CTR_HALF_W, +CTR_BODY_Y), (-CTR_HALF_W, -CTR_BODY_Y), (-1, 0), Z_CTR_COL_TOP, Z_CTR_ARCH_TOP, Z_CTR_FRIEZE_TOP, Z_CTR_CORNICE, triglyph_step=1.78)

    # C. Grand North Main Entrance Staircase + Twin 3-Globe Cast-Iron Lamps (16, 23, 26!)
    n_steps = 11
    step_run = 0.34
    step_rise = Z_PLINTH / n_steps
    for s in range(n_steps):
        sy = PORTICO_EDGE_Y + 0.15 + s * step_run
        sh = Z_PLINTH - s * step_rise
        M["steps_granite"].add_box((0.0, sy, sh * 0.5), (18.80, step_run + 0.04, sh))
    # Stepped granite cheek-walls flanking staircase outer ends (verified in 23 & 26!)
    for sx in (-1.0, 1.0):
        for tier in range(3):
            ty = PORTICO_EDGE_Y + 0.65 + tier * 1.10
            th = Z_PLINTH - tier * 0.48
            M["steps_granite"].add_box((sx * 10.15, ty, th * 0.5), (1.75, 1.15, th))
    # Twin iconic cast-iron 3-globe entrance lamps on staircase pedestals (X = ±5.35 m, verified in 16 & 23!)
    for sx in (-1.0, 1.0):
        add_three_globe_lamp(M, sx * 5.25, PORTICO_EDGE_Y + 1.85, 0.68)

    # South Park Rear Staircase (simpler wide steps down to New Park lawn)
    for s in range(9):
        sy = -(PORTICO_EDGE_Y + 0.15 + s * 0.34)
        sh = Z_PLINTH - s * (Z_PLINTH / 9.0)
        M["steps_granite"].add_box((0.0, sy, sh * 0.5), (16.40, 0.38, sh))

    # D. Central Attic Parapet Walls, Carved Corner Pylons & Full Sloped Copper Central Roof Apron (verified in 18_aerial!)
    # Solid lower central roof deck (inset slightly below copper apron so green copper cladding shows cleanly all around!)
    M["stone_main"].add_box((0.0, 0.0, (Z_CTR_CORNICE + 16.05) * 0.5), (CTR_HALF_W * 2.0 - 0.4, CTR_BODY_Y * 2.0 - 0.8, 16.05 - Z_CTR_CORNICE))

    # Full 4-sided sloped standing-seam oxidized-copper apron wrapping around the central clerestory drum (matches 18_aerial!)
    # North & South pitched copper gable aprons behind the N & S porticos (X in [-9.8, +9.8], Y from ±8.8 out to ±14.8)
    for sy in (-1.0, 1.0):
        ya = sy * 8.65
        yb = sy * 14.55
        y_lo, y_hi = min(ya, yb), max(ya, yb)
        # Main sloped copper roof deck between parapet & square drum
        M["copper_roof"].add_quad((-10.5, y_lo, 16.05), (+10.5, y_lo, 16.05), (+10.5, y_hi, 16.05), (-10.5, y_hi, 16.05))
        # Pitched copper standing-seam ridges sloping down from square drum (z=17.45) to outer attic eaves (z=16.08)
        z_in, z_out = 17.52, 16.08
        if sy > 0:
            M["copper_roof"].add_quad((-10.4, 8.85, z_in), (+10.4, 8.85, z_in), (+10.4, 13.05, z_out), (-10.4, 13.05, z_out))
        else:
            M["copper_roof"].add_quad((+10.4, -8.85, z_in), (-10.4, -8.85, z_in), (-10.4, -13.05, z_out), (+10.4, -13.05, z_out))
        # Standing-seam copper ribs along N/S sloped apron + rhythmic stone parapet buttresses (clearly visible in 18_aerial!)
        apron_len = math.hypot(4.20, z_in - z_out)
        apron_ang = math.atan2(z_in - z_out, 4.20)
        for rx in range(-9, 10, 2):
            M["copper_rib"].add_box((rx, sy * 10.95, (z_in + z_out) * 0.5 + 0.04), (0.07, apron_len, 0.09), rot_euler=(-sy * apron_ang, 0.0, 0.0))
        for bx in (-6.0, -3.0, 0.0, 3.0, 6.0):
            M["stone_trim"].add_box((bx, sy * 12.65, 16.85), (0.55, 0.85, 0.72))

    # East & West sloped copper lean-to roof aprons flanking the central square drum (18_aerial!)
    for sx in (-1.0, 1.0):
        z_in, z_out = 17.52, 16.08
        if sx > 0:
            M["copper_roof"].add_quad((8.85, -10.8, z_in), (8.85, +10.8, z_in), (10.95, +10.8, z_out), (10.95, -10.8, z_out))
        else:
            M["copper_roof"].add_quad((-8.85, +10.8, z_in), (-8.85, -10.8, z_in), (-10.95, -10.8, z_out), (-10.95, +10.8, z_out))
        ew_len = math.hypot(2.10, z_in - z_out)
        ew_ang = math.atan2(z_in - z_out, 2.10)
        for ry in range(-9, 10, 2):
            M["copper_rib"].add_box((sx * 9.90, ry, (z_in + z_out) * 0.5 + 0.04), (ew_len, 0.07, 0.09), rot_euler=(0.0, sx * ew_ang, 0.0))

    # 4 corner raised attic pylons with recessed rectangular tablets & vertical cylindrical stone scroll rolls!
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            px = sx * 9.35
            py = sy * 11.45
            M["stone_main"].add_box((px, py, (Z_CTR_CORNICE + Z_ATTIC_TOP) * 0.5), (4.20, 3.60, Z_ATTIC_TOP - Z_CTR_CORNICE))
            M["stone_trim"].add_box((px, py, Z_ATTIC_TOP + 0.16), (4.55, 3.95, 0.32))
            M["stone_trim"].add_box((px, py + sy * 1.78, Z_CTR_CORNICE + 1.72), (2.75, 0.18, 2.10))
            M["stone_main"].add_box((px, py + sy * 1.82, Z_CTR_CORNICE + 1.72), (2.30, 0.14, 1.62))
            # Iconic vertical carved cylindrical stone scroll/fasces roll on outer corner! (seen clearly in 23 & 26!)
            rx = sx * 10.95
            ry = py + sy * 1.76
            M["stone_carved"].add_cyl((rx, ry, Z_CTR_CORNICE + 1.80), 0.34, 0.34, 2.40, segs=14)
            M["stone_trim"].add_cyl((rx, ry, Z_CTR_CORNICE + 1.80), 0.39, 0.39, 0.22, segs=14)
            M["stone_trim"].add_cyl((rx, ry, Z_CTR_CORNICE + 2.78), 0.39, 0.39, 0.24, segs=14)
            M["stone_trim"].add_cyl((rx, ry, Z_CTR_CORNICE + 0.82), 0.39, 0.39, 0.24, segs=14)
    # East & West attic parapet walls connecting N & S corner pylons (cleanly framing E/W copper aprons!)
    for sx in (-1.0, 1.0):
        M["stone_main"].add_box((sx * 11.15, 0.0, Z_CTR_CORNICE + 1.35), (0.82, 19.6, 2.70))
        M["stone_trim"].add_box((sx * 11.15, 0.0, Z_CTR_CORNICE + 2.76), (1.02, 20.0, 0.24))

    # E. Stepped Square Clerestory Drum (with 3 Square Attic Windows on ALL 4 Faces — calibrated to 15, 16, 18!)
    sq_w1 = 18.20
    M["stone_main"].add_box((0.0, 0.0, 18.05), (sq_w1, sq_w1, 1.90))
    M["stone_trim"].add_box((0.0, 0.0, 19.02), (sq_w1 + 0.55, sq_w1 + 0.55, 0.26))
    sq_w2 = 16.40
    M["stone_main"].add_box((0.0, 0.0, 20.16), (sq_w2, sq_w2, 2.25))
    add_ashlar_joints(M, 0.0, 0.0, 19.2, 21.1, sq_w2, sq_w2, course_h=0.56)
    M["stone_trim"].add_box((0.0, 0.0, 21.28), (sq_w2 + 0.78, sq_w2 + 0.78, 0.34))
    M["stone_trim"].add_box((0.0, 0.0, 21.50), (sq_w2 + 0.96, sq_w2 + 0.96, 0.16))

    # 3 recessed dark square attic windows on each of the 4 faces (+Y, -Y, +X, -X)
    attic_offs = [-4.35, 0.0, +4.35]
    hw2 = sq_w2 * 0.5 + 0.04
    for off in attic_offs:
        add_recessed_window(M, off, +hw2, 19.50, 20.78, 1.28, 0.0, cols=2, rows=2, recess=0.22)
        add_recessed_window(M, off, -hw2, 19.50, 20.78, 1.28, math.pi, cols=2, rows=2, recess=0.22)
        add_recessed_window(M, +hw2, off, 19.50, 20.78, 1.28, -math.pi * 0.5, cols=2, rows=2, recess=0.22)
        add_recessed_window(M, -hw2, off, 19.50, 20.78, 1.28, math.pi * 0.5, cols=2, rows=2, recess=0.22)

    # Sloped oxidized-copper roof shoulder bridging square drum to circular dome base (18_aerial!)
    M["copper_roof"].add_cyl((0.0, 0.0, 21.78), sq_w2 * 0.60, DOME_R + 0.55, 0.65, segs=4, rot_euler=(0, 0, math.radians(45)))

    # F. Circular Stepped Collar Drum + 4 Cardinal Carved Stone Keystone Cartouches (15, 16, 18!)
    M["stone_trim"].add_cyl((0.0, 0.0, 21.98), DOME_R + 0.58, DOME_R + 0.45, 0.78, segs=48)
    M["copper_rib"].add_cyl((0.0, 0.0, 22.50), DOME_R + 0.36, DOME_R + 0.22, 0.48, segs=48)
    for k in range(4):
        ang = k * math.pi * 0.5
        bx = (DOME_R + 0.32) * math.cos(ang)
        by = (DOME_R + 0.32) * math.sin(ang)
        M["stone_carved"].add_box((bx, by, 22.45), (0.62, 1.38, 1.18), rot_z=ang)
        M["stone_trim"].add_box((bx, by, 23.03), (0.72, 1.54, 0.16), rot_z=ang)

    # G. SMOOTH HEMISPHERICAL ROMAN PANTHEON VERDIGRIS-COPPER DOME (16 vertical ribs + 6 horizontal rings!)
    n_rings = 14
    n_segs = 32
    dome_rings = []
    for i in range(n_rings + 1):
        # Latitude from 0 (equator/springline) to 78 deg (top oculus ring)
        phi = (i / n_rings) * math.radians(78.0)
        r = DOME_R * math.cos(phi)
        z = Z_DOME_SPRING + DOME_H * math.sin(phi)
        ring_v = []
        for j in range(n_segs):
            th = (2.0 * math.pi * j) / n_segs
            ring_v.append(M["copper_dome"].bm.verts.new((r * math.cos(th), r * math.sin(th), z)))
        dome_rings.append(ring_v)
    for i in range(n_rings):
        r0, r1 = dome_rings[i], dome_rings[i + 1]
        for j in range(n_segs):
            jn = (j + 1) % n_segs
            try:
                M["copper_dome"].bm.faces.new([r0[j], r0[jn], r1[jn], r1[j]])
            except ValueError:
                pass

    # 16 smooth tangent vertical standing-seam copper ribs (curved piecewise-aligned to dome tangent — ZERO spikes!)
    n_vribs = 16
    rib_steps = 10
    for k in range(n_vribs):
        th = (2.0 * math.pi * k) / n_vribs
        ct, st = math.cos(th), math.sin(th)
        for s in range(rib_steps):
            phi0 = (s / rib_steps) * math.radians(77.0)
            phi1 = ((s + 1) / rib_steps) * math.radians(77.0)
            r0 = (DOME_R + 0.08) * math.cos(phi0)
            z0 = Z_DOME_SPRING + (DOME_H + 0.06) * math.sin(phi0)
            r1 = (DOME_R + 0.08) * math.cos(phi1)
            z1 = Z_DOME_SPRING + (DOME_H + 0.06) * math.sin(phi1)
            p0 = Vector((r0 * ct, r0 * st, z0))
            p1 = Vector((r1 * ct, r1 * st, z1))
            mid = (p0 + p1) * 0.5
            seg_len = (p1 - p0).length
            # Tangent elevation angle in radial plane
            dr = r1 - r0
            dz = z1 - z0
            pitch = math.atan2(-dr, dz)  # tilts inward toward Z axis
            m_rot = Matrix.Rotation(th, 4, "Z") @ Matrix.Rotation(-pitch, 4, "Y")
            M["copper_rib"].add_box(mid, (0.14, 0.16, seg_len + 0.04), rot_euler=m_rot.to_euler("XYZ"))

    # 6 concentric horizontal stepped scale bands around Pantheon dome (verified in 15, 16, 18, museum_ntm!)
    for hr in range(1, 7):
        phi = math.radians(hr * 11.5)
        r_band = (DOME_R + 0.07) * math.cos(phi)
        z_band = Z_DOME_SPRING + (DOME_H + 0.05) * math.sin(phi)
        M["copper_rib"].add_cyl((0.0, 0.0, z_band), r_band + 0.04, r_band - 0.04, 0.11, segs=32)

    # Top Oculus Skylight Cap + Slender Copper Finial Spire
    r_oc = DOME_R * math.cos(math.radians(78.0))
    z_oc = Z_DOME_SPRING + DOME_H * math.sin(math.radians(78.0))
    M["copper_rib"].add_cyl((0.0, 0.0, z_oc + 0.18), r_oc + 0.16, r_oc + 0.08, 0.42, segs=24)
    M["copper_dome"].add_sphere((0.0, 0.0, z_oc + 0.36), r_oc + 0.02, r_oc + 0.02, 0.46, 20, 8)
    M["copper_rib"].add_cyl((0.0, 0.0, z_oc + 0.88), 0.14, 0.04, 0.52, segs=10)
    M["iron_lamp"].add_cyl((0.0, 0.0, z_oc + 1.48), 0.04, 0.015, 0.92, segs=8)


# =============================================================================
# 2. SYMMETRICAL EAST & WEST GALLERY WINGS (NORTH 6-BAY FACADE + SOUTH OPEN 2F COLONNADE!)
# =============================================================================
def build_gallery_wings(M):
    wing_len = WING_X1 - WING_X0  # 20.10 m = 6 bays x 3.35 m
    n_bays = 6
    bay_w = wing_len / n_bays     # 3.35 m

    for sgn_x in (-1.0, 1.0):
        x_in = sgn_x * WING_X0
        x_out = sgn_x * WING_X1
        xa, xb = min(x_in, x_out), max(x_in, x_out)
        xm = (xa + xb) * 0.5

        # A. Raised Granite Basement Plinth (with cellar vent windows under EVERY bay North & South!)
        M["plinth_stone"].add_box((xm, 0.0, Z_PLINTH * 0.5), (wing_len + 0.25, WING_HALF_D * 2.0 + 0.20, Z_PLINTH))
        M["stone_trim"].add_box((xm, 0.0, Z_PLINTH + 0.08), (wing_len + 0.25, WING_HALF_D * 2.0 + 0.36, 0.16))

        # B. Wing Core Masonry Wall:
        #   North face at Y = +WING_HALF_D (+8.20 m) — flush enclosed gallery wall with engaged Doric half-columns!
        #   South face RECESSED inward to Y = -5.45 m — leaving a DEEP 2.75 m OPEN 2-STORY VERANDA LOGGIA on South (-Y)!
        core_y0 = -5.45
        core_y1 = +WING_HALF_D - 0.10
        core_cy = (core_y0 + core_y1) * 0.5
        core_d = core_y1 - core_y0
        M["stone_main"].add_box((xm, core_cy, (Z_1F_FLOOR + Z_WING_CORNICE) * 0.5), (wing_len + 0.2, core_d, Z_WING_CORNICE - Z_1F_FLOOR))
        add_ashlar_joints(M, xm, core_y1 - 0.08, Z_1F_FLOOR + 0.5, Z_WING_COL_TOP, wing_len, 0.16, course_h=0.66)

        # South Veranda 2F Balcony Floor Slab + Veranda Coffered Ceiling Slab
        ver_y0 = -WING_HALF_D + 0.15
        ver_y1 = core_y0
        ver_cy = (ver_y0 + ver_y1) * 0.5
        ver_d = ver_y1 - ver_y0 + 0.35
        # 2F balcony slab spanning between columns and inner wall (photo 12!)
        M["stone_trim"].add_box((xm, ver_cy, Z_2F_SLAB), (wing_len + 0.1, ver_d, 0.36))
        # Veranda ceiling / upper beam supporting entablature
        M["stone_main"].add_box((xm, ver_cy, (Z_WING_COL_TOP + Z_WING_CORNICE) * 0.5), (wing_len + 0.1, ver_d + 0.25, Z_WING_CORNICE - Z_WING_COL_TOP))

        # C. Bay-by-Bay North Engaged Columns + Windows AND South Open Veranda Colonnade + Balustrades!
        for i in range(n_bays):
            bx = xa + (i + 0.5) * bay_w
            # Basement cellar grille vents on BOTH North & South plinth faces!
            add_recessed_window(M, bx, +WING_HALF_D + 0.12, 0.45, 1.38, 1.15, 0.0, cols=3, rows=2, recess=0.18, add_sill=False)
            add_recessed_window(M, bx, -WING_HALF_D - 0.12, 0.45, 1.38, 1.15, math.pi, cols=3, rows=2, recess=0.18, add_sill=False)

            # NORTH FACADE (+Y): Deeply recessed 1F tall & 2F gallery windows (verified in 24 & 27!)
            add_recessed_window(M, bx, +WING_HALF_D - 0.05, 2.75, 5.85, 1.65, 0.0, cols=3, rows=4, recess=0.24)
            add_recessed_window(M, bx, +WING_HALF_D - 0.05, 7.55, 10.25, 1.65, 0.0, cols=3, rows=3, recess=0.24)
            # Subtle spandrel stone molding panel between 1F & 2F windows
            M["stone_carved"].add_box((bx, +WING_HALF_D - 0.03, 6.72), (1.72, 0.10, 0.92))

            # SOUTH FACADE (-Y): Inner recessed loggia windows behind the 2-story open colonnade (photo 12!)
            add_recessed_window(M, bx, core_y0 - 0.03, 2.55, 5.75, 1.68, math.pi, cols=3, rows=4, recess=0.24)
            add_recessed_window(M, bx, core_y0 - 0.03, 7.45, 10.25, 1.68, math.pi, cols=3, rows=3, recess=0.24)

            # SOUTH 1F & 2F OPEN STONE BALUSTRADES spanning between every column bay (photo 12!)
            col_left = xa + i * bay_w
            col_right = xa + (i + 1) * bay_w
            bal_y = -WING_HALF_D + 0.52
            add_stone_balustrade(M, (col_left + 0.56, bal_y), (col_right - 0.56, bal_y), Z_1F_FLOOR, height=0.96, spacing=0.32)
            add_stone_balustrade(M, (col_left + 0.56, bal_y), (col_right - 0.56, bal_y), Z_2F_SLAB + 0.18, height=0.96, spacing=0.32)

        # 5 Intermediate Giant Doric Columns per wing (North = Engaged Half-Columns; South = Freestanding Giant Veranda Columns!)
        for k in range(1, n_bays):
            cx = xa + k * bay_w
            # North engaged smooth-lower/fluted-upper Doric half-column (24 & 27!)
            add_doric_column(M, cx, +WING_HALF_D + 0.04, Z_1F_FLOOR, Z_WING_COL_TOP, r_bot=0.52, r_top=0.44, half_dir="+Y")
            # South freestanding giant 2-story Doric veranda column (12_museum_1930!)
            add_doric_column(M, cx, -WING_HALF_D + 0.52, Z_1F_FLOOR, Z_WING_COL_TOP, r_bot=0.54, r_top=0.46)

        # Engaged corner anta pilasters at inner & outer junctions of each wing
        for end_x in (xa + 0.22, xb - 0.22):
            M["stone_trim"].add_box((end_x, +WING_HALF_D + 0.02, (Z_1F_FLOOR + Z_WING_COL_TOP) * 0.5), (0.68, 0.44, Z_WING_COL_TOP - Z_1F_FLOOR))
            M["stone_trim"].add_box((end_x, -WING_HALF_D + 0.52, (Z_1F_FLOOR + Z_WING_COL_TOP) * 0.5), (0.72, 0.92, Z_WING_COL_TOP - Z_1F_FLOOR))

        # D. Continuous Doric Triglyph Entablature North & South
        add_doric_entablature_run(M, (xa, +WING_HALF_D - 0.05), (xb, +WING_HALF_D - 0.05), (0, 1), Z_WING_COL_TOP, Z_WING_ARCH_TOP, Z_WING_FRIEZE_TOP, Z_WING_CORNICE, triglyph_step=1.675)
        add_doric_entablature_run(M, (xb, -WING_HALF_D + 0.05), (xa, -WING_HALF_D + 0.05), (0, -1), Z_WING_COL_TOP, Z_WING_ARCH_TOP, Z_WING_FRIEZE_TOP, Z_WING_CORNICE, triglyph_step=1.675)

        # E. Standing-Seam Oxidized Verdigris-Copper Gable Roof (18_aerial & 00_aerial_z19!)
        rf_hw = WING_HALF_D - 0.35
        rf_z0 = Z_WING_CORNICE + 0.08
        rf_z1 = Z_WING_RIDGE
        # North & South low stone roof parapet curbs
        for sy in (-1.0, 1.0):
            M["stone_trim"].add_box((xm, sy * (WING_HALF_D - 0.15), Z_WING_CORNICE + 0.26), (wing_len + 0.1, 0.48, 0.52))
        # Sloped copper planes
        M["copper_roof"].add_quad((xa - 0.2, +rf_hw, rf_z0), (xb + 0.2, +rf_hw, rf_z0), (xb + 0.2, 0.0, rf_z1), (xa - 0.2, 0.0, rf_z1))
        M["copper_roof"].add_quad((xb + 0.2, -rf_hw, rf_z0), (xa - 0.2, -rf_hw, rf_z0), (xa - 0.2, 0.0, rf_z1), (xb + 0.2, 0.0, rf_z1))
        # Ridge beam cap
        M["copper_rib"].add_box((xm, 0.0, rf_z1 + 0.06), (wing_len + 0.3, 0.26, 0.18))
        # Crisp standing-seam roof batten ribs running N-S FLUSH on both pitched copper slopes! (verified in 16 & 18!)
        # NOTE: Right-handed rotation around +X by (-sy * slope_a) tilts +Y DOWN toward +rf_hw eaves!
        slope_l = math.hypot(rf_hw, rf_z1 - rf_z0)
        slope_a = math.atan2(rf_z1 - rf_z0, rf_hw)
        n_ribs = 18
        for r in range(1, n_ribs):
            rx = xa + wing_len * (r / n_ribs)
            for sy in (-1.0, 1.0):
                M["copper_rib"].add_box(
                    (rx, sy * rf_hw * 0.5, (rf_z0 + rf_z1) * 0.5 + 0.04),
                    (0.06, slope_l - 0.15, 0.08),
                    rot_euler=(-sy * slope_a, 0.0, 0.0)
                )


# =============================================================================
# 3. EAST & WEST PROJECTING END PAVILIONS (TETRASTYLE PEDIMENTS + 4-TIER STEPPED COPPER ROOF!)
# =============================================================================
def build_end_pavilions(M):
    pav_w = END_X1 - END_X0  # 13.00 m
    pav_d = END_HALF_D * 2.0  # 21.60 m

    for sgn_x in (-1.0, 1.0):
        x_in = sgn_x * END_X0
        x_out = sgn_x * END_X1
        xa, xb = min(x_in, x_out), max(x_in, x_out)
        cx = (xa + xb) * 0.5

        # A. Raised Granite Plinth (full pavilion footprint + E/W projection)
        M["plinth_stone"].add_box((cx, 0.0, Z_PLINTH * 0.5), (pav_w + 0.30, pav_d + 0.25, Z_PLINTH))
        M["stone_trim"].add_box((cx, 0.0, Z_PLINTH + 0.08), (pav_w + 0.44, pav_d + 0.42, 0.16))
        # E/W outer projecting pediment bay plinth
        M["plinth_stone"].add_box((sgn_x * (END_X1 + 0.42), 0.0, Z_PLINTH * 0.5), (0.95, 11.40, Z_PLINTH))

        # B. Main Stone Pavilion Body (recessed behind North & South tetrastyle portico lines!)
        M["stone_main"].add_box((cx, 0.0, (Z_1F_FLOOR + Z_WING_CORNICE) * 0.5), (pav_w, 18.20, Z_WING_CORNICE - Z_1F_FLOOR))
        # Rusticated solid corner piers at all 4 corners of the End Pavilion (visible in 12!)
        for sx_loc in (-1.0, 1.0):
            for sy_loc in (-1.0, 1.0):
                M["stone_main"].add_box(
                    (cx + sx_loc * (pav_w * 0.5 - 1.15), sy_loc * (END_HALF_D - 1.45), (Z_1F_FLOOR + Z_WING_CORNICE) * 0.5),
                    (2.30, 2.90, Z_WING_CORNICE - Z_1F_FLOOR)
                )
        add_ashlar_joints(M, cx, 0.0, Z_1F_FLOOR + 0.5, Z_WING_COL_TOP, pav_w, 18.20, course_h=0.66)

        # C. North (+Y) & South (-Y) 4-Column Tetrastyle Porticos + Triangular Pediments (12 & 18!)
        col_offs = [-4.65, -1.55, +1.55, +4.65]
        for sgn_y in (1.0, -1.0):
            rot_f = 0.0 if sgn_y > 0 else math.pi
            col_y = sgn_y * (END_HALF_D - 0.65)
            # 4 giant Doric columns across N & S faces
            for co in col_offs:
                add_doric_column(M, cx + co, col_y, Z_1F_FLOOR, Z_WING_COL_TOP, r_bot=0.56, r_top=0.47)

            # Recessed portico wall behind the 4 columns (3 tall window bays on 1F & 2F + cellar vents!)
            w_y = sgn_y * 9.15
            for b_off in (-3.10, 0.0, +3.10):
                add_recessed_window(M, cx + b_off, sgn_y * (END_HALF_D + 0.14), 0.45, 1.38, 1.15, rot_f, cols=3, rows=2, recess=0.18, add_sill=False)
                add_recessed_window(M, cx + b_off, w_y, 2.65, 5.85, 1.68, rot_f, cols=3, rows=4, recess=0.24)
                add_recessed_window(M, cx + b_off, w_y, 7.55, 10.25, 1.68, rot_f, cols=3, rows=3, recess=0.24)
                # South End Pavilion also has stone balustrades at 1F floor between columns (12_museum_1930!)
                if sgn_y < 0:
                    add_stone_balustrade(M, (cx + b_off - 0.96, col_y), (cx + b_off + 0.96, col_y), Z_1F_FLOOR, height=0.94, spacing=0.32)

            # Portico upper beam + Doric triglyph entablature + Triangular Pediment
            M["stone_main"].add_box((cx, sgn_y * (END_HALF_D - 1.10), (Z_WING_COL_TOP + Z_WING_CORNICE) * 0.5), (pav_w, 2.20, Z_WING_CORNICE - Z_WING_COL_TOP))
            if sgn_y > 0:
                add_doric_entablature_run(M, (xa - 0.10, +END_HALF_D), (xb + 0.10, +END_HALF_D), (0, 1), Z_WING_COL_TOP, Z_WING_ARCH_TOP, Z_WING_FRIEZE_TOP, Z_WING_CORNICE, triglyph_step=1.55)
            else:
                add_doric_entablature_run(M, (xb + 0.10, -END_HALF_D), (xa - 0.10, -END_HALF_D), (0, -1), Z_WING_COL_TOP, Z_WING_ARCH_TOP, Z_WING_FRIEZE_TOP, Z_WING_CORNICE, triglyph_step=1.55)

            add_classical_pediment(
                M, cx, sgn_y * (END_HALF_D - 0.10), rot_f,
                width=pav_w + 0.45, depth=1.85,
                z_base=Z_WING_CORNICE, z_apex=Z_WING_CORNICE + 2.55,
                style="end_pavilion"
            )
            # Solid pitched copper roof return connecting N/S end-pavilion pediment cleanly into stone parapet (ZERO gap!)
            g_hw_e = pav_w * 0.5 - 0.15
            g_y_in = sgn_y * 9.55
            g_y_out = sgn_y * (END_HALF_D - 0.45)
            ya_e, yb_e = min(g_y_in, g_y_out), max(g_y_in, g_y_out)
            M["copper_roof"].add_quad((cx - g_hw_e, ya_e, Z_WING_CORNICE + 0.12), (cx - g_hw_e, yb_e, Z_WING_CORNICE + 0.12), (cx, yb_e, Z_WING_CORNICE + 2.55), (cx, ya_e, Z_WING_CORNICE + 2.55))
            M["copper_roof"].add_quad((cx + g_hw_e, yb_e, Z_WING_CORNICE + 0.12), (cx + g_hw_e, ya_e, Z_WING_CORNICE + 0.12), (cx, ya_e, Z_WING_CORNICE + 2.55), (cx, yb_e, Z_WING_CORNICE + 2.55))

        # D. East (+X) / West (-X) Outer End Flank Facade (verified in 12_museum_1930 right edge!)
        # Projecting piers + deep recessed central bay w/ 2 giant Doric columns + flanking narrow corner twin slit windows!
        rot_outer = -math.pi * 0.5 if sgn_x > 0 else math.pi * 0.5
        # Flanking projecting stone cheek-piers at Y in [±3.1, ±4.9] leaving deep shadowed central bay between them (photo 12!)
        for sy_p in (-1.0, 1.0):
            M["stone_main"].add_box((sgn_x * (END_X1 + 0.42), sy_p * 4.05, (Z_1F_FLOOR + Z_WING_CORNICE) * 0.5), (0.95, 1.80, Z_WING_CORNICE - Z_1F_FLOOR))
        # Upper beam over recessed central E/W bay
        M["stone_main"].add_box((sgn_x * (END_X1 + 0.42), 0.0, (Z_WING_COL_TOP + Z_WING_CORNICE) * 0.5), (0.95, 9.80, Z_WING_CORNICE - Z_WING_COL_TOP))
        # 2 giant Doric columns standing in front of deep recessed center bay on outer E/W flank
        for cy_c in (-2.05, +2.05):
            add_doric_column(M, sgn_x * (END_PROJ_X - 0.42), cy_c, Z_1F_FLOOR, Z_WING_COL_TOP, r_bot=0.50, r_top=0.42)
        # Deep recessed central tall windows set back cleanly on END_X1 plane (0.85 m shadow depth behind columns!)
        for wy_c in (-0.82, +0.82):
            add_recessed_window(M, sgn_x * (END_X1 + 0.04), wy_c, 2.65, 5.85, 1.08, rot_outer, cols=2, rows=4, recess=0.24)
            add_recessed_window(M, sgn_x * (END_X1 + 0.04), wy_c, 7.55, 10.25, 1.08, rot_outer, cols=2, rows=3, recess=0.24)
        # Flanking narrow vertical twin slit windows on the solid rusticated corner bays (clearly visible in 12!)
        for sy_corner in (-1.0, 1.0):
            for dy_slit in (-0.78, +0.78):
                wy_s = sy_corner * 7.65 + dy_slit
                add_recessed_window(M, sgn_x * 44.65, wy_s, 2.75, 5.85, 0.88, rot_outer, cols=2, rows=4, recess=0.22)
                add_recessed_window(M, sgn_x * 44.65, wy_s, 7.55, 10.25, 0.88, rot_outer, cols=2, rows=3, recess=0.22)
            add_recessed_window(M, sgn_x * 44.78, sy_corner * 7.65, 0.45, 1.38, 1.45, rot_outer, cols=3, rows=2, recess=0.18, add_sill=False)

        # Outer flank entablature + smaller triangular classical pediment!
        if sgn_x > 0:
            add_doric_entablature_run(M, (END_X1, -END_HALF_D), (END_X1, +END_HALF_D), (1, 0), Z_WING_COL_TOP, Z_WING_ARCH_TOP, Z_WING_FRIEZE_TOP, Z_WING_CORNICE, triglyph_step=1.65)
            add_doric_entablature_run(M, (END_PROJ_X, -4.90), (END_PROJ_X, +4.90), (1, 0), Z_WING_COL_TOP, Z_WING_ARCH_TOP, Z_WING_FRIEZE_TOP, Z_WING_CORNICE, triglyph_step=1.60)
        else:
            add_doric_entablature_run(M, (-END_X1, +END_HALF_D), (-END_X1, -END_HALF_D), (-1, 0), Z_WING_COL_TOP, Z_WING_ARCH_TOP, Z_WING_FRIEZE_TOP, Z_WING_CORNICE, triglyph_step=1.65)
            add_doric_entablature_run(M, (-END_PROJ_X, +4.90), (-END_PROJ_X, -4.90), (-1, 0), Z_WING_COL_TOP, Z_WING_ARCH_TOP, Z_WING_FRIEZE_TOP, Z_WING_CORNICE, triglyph_step=1.60)

        add_classical_pediment(
            M, sgn_x * (END_PROJ_X - 0.10), 0.0, rot_outer,
            width=10.20, depth=1.65,
            z_base=Z_WING_CORNICE, z_apex=Z_WING_CORNICE + 2.25,
            style="end_pavilion"
        )

        # Inner E/W pavilion side faces projecting past the gallery wings (Y in [±8.2, ±10.8])
        for sy_p in (-1.0, 1.0):
            inner_x = sgn_x * END_X0
            if sgn_x > 0:
                add_doric_entablature_run(M, (inner_x, sy_p * END_HALF_D), (inner_x, sy_p * WING_HALF_D), (-1, 0), Z_WING_COL_TOP, Z_WING_ARCH_TOP, Z_WING_FRIEZE_TOP, Z_WING_CORNICE, triglyph_step=1.30)
            else:
                add_doric_entablature_run(M, (inner_x, sy_p * WING_HALF_D), (inner_x, sy_p * END_HALF_D), (1, 0), Z_WING_COL_TOP, Z_WING_ARCH_TOP, Z_WING_FRIEZE_TOP, Z_WING_CORNICE, triglyph_step=1.30)

        # E. Authentic Classical Stone Parapet Wall + 4-Tier Stepped Ziggurat Copper Roof (verified in 18_aerial & Z19!)
        z_par_top = Z_WING_CORNICE + 1.45
        # Solid stone attic parapet bounding the stepped copper roof
        M["stone_main"].add_box((cx, 0.0, (Z_WING_CORNICE + z_par_top) * 0.5), (pav_w - 0.15, 19.60, z_par_top - Z_WING_CORNICE))
        M["stone_trim"].add_box((cx, 0.0, z_par_top + 0.14), (pav_w + 0.25, 20.00, 0.28))
        # Recessed parapet panels on outer/inner flanks
        M["stone_trim"].add_box((cx, 0.0, z_par_top + 0.28), (pav_w - 1.4, 18.20, 0.14))

        # 4-tier stepped oxidized-copper ziggurat roof rising from z_par_top to ~17.55 m (matches photo 18 & Z19!)
        # Plus corner stepped stone acroterion piers at all 4 corners of the parapet (visible in 18_aerial!)
        for sx_c in (-1.0, 1.0):
            for sy_c in (-1.0, 1.0):
                M["stone_trim"].add_box((cx + sx_c * (pav_w * 0.5 - 0.65), sy_c * 9.35, z_par_top + 0.35), (1.35, 1.35, 0.70))
        tiers = [
            (pav_w - 1.55, 17.80, z_par_top + 0.05, z_par_top + 0.72),
            (pav_w - 3.35, 15.10, z_par_top + 0.72, z_par_top + 1.38),
            (pav_w - 5.15, 12.40, z_par_top + 1.38, z_par_top + 2.02),
            (pav_w - 6.95, 9.70,  z_par_top + 2.02, z_par_top + 2.60),
        ]
        for tw, td, tz0, tz1 in tiers:
            M["copper_roof"].add_box((cx, 0.0, (tz0 + tz1) * 0.5), (tw, td, tz1 - tz0))
            M["copper_rib"].add_box((cx, 0.0, tz1), (tw + 0.12, td + 0.12, 0.08))
            # Standing-seam batten grid lines across each tier (verified in 18_aerial!)
            for ry in range(-int(td // 2) + 1, int(td // 2), 2):
                M["copper_rib"].add_box((cx, ry, tz1 + 0.04), (tw + 0.04, 0.06, 0.07))
            for rx_off in range(-int(tw // 2) + 1, int(tw // 2), 2):
                M["copper_rib"].add_box((cx + rx_off, 0.0, tz1 + 0.04), (0.06, td + 0.04, 0.07))
        # Central raised ridge / skylight cap atop ziggurat
        M["copper_rib"].add_box((cx, 0.0, z_par_top + 2.86), (3.40, 6.20, 0.44))
        M["copper_dome"].add_box((cx, 0.0, z_par_top + 3.12), (2.95, 5.75, 0.14))


# =============================================================================
# 4. 1940 SITE CONTEXT (FORECOURT PLAZA, TWIN STONE GATE PIERS FROM 1939 PHOTO, PARK LAWN)
# =============================================================================
def build_1940_site_context(M):
    # Seamless continuous park ground plane (zero white gaps at building edges!)
    M["lawn"].add_box((0.0, 0.0, -0.04), (132.0, 88.0, 0.08))
    # Clean North forecourt plaza & South New Park gravel axis (strictly NO 1949 bronze oxen, NO glass elevator!)
    M["paving"].add_box((0.0, +26.5, 0.04), (56.0, 28.0, 0.08))
    M["paving"].add_box((0.0, -28.0, 0.04), (16.5, 25.0, 0.08))

    # Twin classical carved stone entrance gate piers along North axis (verified in 16_museum_1939_front_axis.jpg!)
    for sx in (-1.0, 1.0):
        gx = sx * 9.80
        gy = 31.50
        M["plinth_stone"].add_box((gx, gy, 0.45), (1.95, 1.95, 0.90))
        M["stone_main"].add_box((gx, gy, 1.95), (1.58, 1.58, 2.20))
        add_ashlar_joints(M, gx, gy, 1.0, 3.0, 1.58, 1.58, course_h=0.52)
        M["stone_carved"].add_box((gx, gy + 0.78, 2.35), (0.85, 0.14, 0.85))
        M["stone_trim"].add_box((gx, gy, 3.22), (1.88, 1.88, 0.34))
        M["stone_trim"].add_box((gx, gy, 3.55), (1.32, 1.32, 0.34))


# =============================================================================
# FULL ASSEMBLY & LOW-MEMORY WORKBENCH MULTI-VIEW RENDERER
# =============================================================================
def build_governor_museum_master():
    clear_scene()
    mats = build_materials()
    col = get_collection("Governor_General_Museum_1940")
    M = {k: MeshBuilder(f"GGM_{k}", col, mat) for k, mat in mats.items()}

    build_central_pavilion_and_dome(M)
    build_gallery_wings(M)
    build_end_pavilions(M)
    build_1940_site_context(M)

    objs = []
    total_verts = 0
    total_faces = 0
    smooth_keys = {"copper_dome", "lamp_globe"}
    for key, builder in M.items():
        if len(builder.bm.verts) == 0:
            builder.bm.free()
            continue
        obj = builder.finalize(smooth=(key in smooth_keys))
        total_verts += len(obj.data.vertices)
        total_faces += len(obj.data.polygons)
        objs.append(obj)

    print(f"[Sculpt] Built Governor_General_Museum_1940: {len(objs)} mesh groups, {total_verts:,} verts, {total_faces:,} faces")
    return objs


def setup_camera_and_render(out_dir, round_idx, engine="workbench", views_subset="6view"):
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
    scene.display.shading.shadow_intensity = 0.50
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = "BOTH"
    scene.display.shading.cavity_ridge_factor = 0.65
    scene.display.shading.cavity_valley_factor = 0.85
    scene.display.light_direction = Vector((-0.50, 0.55, 0.68)).normalized()
    scene.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new("SkyWorld")
    scene.world = world
    world.color = (0.75, 0.81, 0.88)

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
        ("01_north_front_axis",     (0.0, 62.0, 9.5),    (0.0, 0.0, 12.5),  34.0, None),
        ("02_nw_threequarter_hero", (-52.0, 52.0, 18.0), (0.0, 0.0, 10.5),  35.0, None),
        ("03_south_park_rear_1930", (42.0, -58.0, 11.0), (-2.0, 0.0, 11.0), 34.0, None),
        ("04_east_flank_pavilion",  (76.0, -14.0, 14.0), (26.0, 0.0, 9.5),  38.0, None),
        ("05_aerial_oblique_north", (0.0, 74.0, 48.0),   (0.0, -2.0, 8.0),  34.0, None),
        ("06_top_down_roof_z19",    (0.0, 0.0, 140.0),   (0.0, 0.0, 0.0),   35.0, 106.0),
    ]
    if views_subset == "10view":
        views.extend([
            ("07_closeup_north_portico", (-14.0, 32.0, 6.5),  (0.0, 13.0, 11.5),  34.0, None),
            ("08_closeup_pantheon_dome", (-26.0, 28.0, 21.0), (0.0, 0.0, 21.5),   42.0, None),
            ("09_closeup_south_veranda", (26.0, -34.0, 7.5),  (20.0, -6.0, 8.5),  38.0, None),
            ("10_sw_park_full_wide",     (-56.0, -54.0, 16.0),(0.0, 0.0, 10.5),   35.0, None),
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
    ap.add_argument("--engine", choices=["workbench"], default="workbench")
    ap.add_argument("--views", choices=["6view", "10view"], default="6view")
    ap.add_argument("--save-desktop", action="store_true")
    args = ap.parse_args(argv)

    os.makedirs(OUT_DIR, exist_ok=True)
    build_governor_museum_master()

    blend_path = os.path.join(OUT_DIR, "governor_museum_master.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"[Sculpt] Saved master .blend -> {blend_path}")

    render_dir = os.path.join(OUT_DIR, f"round_{args.round}")
    saved = setup_camera_and_render(render_dir, args.round, engine=args.engine, views_subset=args.views)
    print(f"[Sculpt] Rendered {len(saved)} views to {render_dir}")

    if args.save_desktop:
        os.makedirs(DESKTOP_OUT, exist_ok=True)
        for fp in saved:
            shutil.copy2(fp, os.path.join(DESKTOP_OUT, os.path.basename(fp)))
        print(f"[Sculpt] Copied {len(saved)} views to {DESKTOP_OUT}")
    gc.collect()


if __name__ == "__main__":
    main()
