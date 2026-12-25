#!/usr/bin/env python3
"""
Taiwan_Railway_Hotel (臺灣鐵道飯店 / 臺灣鐵道旅館, 1908-1945)
Stage 1 Sculptor: Rounds 1-4 (v5.0 Lean Architecture Pipeline)

Coordinate System:
  Main Front Facade (表町通 / 館前路, West in real life) = -Y
  Rear Courtyard & 1F Dining/Kitchen Hall (East in real life) = +Y
  Left Flank (北側 / 忠孝西路, North in real life) = -X
  Right Flank (南側 / 許昌街, South in real life) = +X
  Ground plane = Z = 0.0

Separate Objects:
  - Taiwan_Railway_Hotel : Main architectural mesh
  - Hotel_Perimeter_Gate : Front 4-pier striped gateposts, 3-globe lamps, iron gates & boundary wall
  - Hotel_Garden_Ground  : Presentation ground, curved carriage driveway & lawn (stripped on GLB export)

Usage:
  /home/riverlupin/.local/bin/blender -b --threads 2 --python scripts/sculpt_v5_railway_hotel.py -- --round 1
"""

import argparse
import json
import math
import os
import sys

import bpy
import bmesh
from mathutils import Matrix, Vector

REPO_ROOT = "/home/riverlupin/桌面/taihoku-1940"
OUT_DIR = os.path.join(REPO_ROOT, "outbox/v5_run/railway_hotel")
PBR_MANIFEST = os.path.join(REPO_ROOT, "assets_pbr/polyhaven/manifest.json")

# Material slot indices
MAT_BRICK = 0
MAT_STONE = 1
MAT_STONE_DARK = 2
MAT_SLATE = 3
MAT_DORMER_BRONZE = 4
MAT_IRON = 5
MAT_SASH_CREAM = 6
MAT_GLASS = 7
MAT_FLAG_OLIVE = 8
MAT_GROUND_GRAVEL = 9
MAT_LAWN = 10
MAT_LAMP_GLOW = 11
MAT_TERRACOTTA_FLOOR = 12
MAT_POSTBOX_RED = 13

MAT_NAMES = [
    "Akarenga_Brick_1938",
    "Cream_Stone_Trim",
    "Weathered_Granite_Plinth",
    "Mansard_Slate_Shingles",
    "Dormer_Dark_Bronze",
    "Wrought_Iron_Cresting",
    "Timber_Sash_Cream",
    "Window_Glass_Dark",
    "Hotel_Flag_OliveGold",
    "Driveway_Gravel_Stone",
    "Garden_Lawn_1938",
    "Vintage_Lamp_Globe",
    "Loggia_Terracotta_Tile",
    "Meiji_Postbox_Red",
]

# Calibrated 1938-1940 sRGB -> Linear palette (also used in Workbench preview)
MAT_WORKBENCH_COLORS = {
    MAT_BRICK: (0.38, 0.09, 0.055, 1.0),
    MAT_STONE: (0.78, 0.74, 0.66, 1.0),
    MAT_STONE_DARK: (0.50, 0.48, 0.44, 1.0),
    MAT_SLATE: (0.14, 0.17, 0.20, 1.0),
    MAT_DORMER_BRONZE: (0.18, 0.11, 0.075, 1.0),
    MAT_IRON: (0.08, 0.09, 0.10, 1.0),
    MAT_SASH_CREAM: (0.85, 0.82, 0.74, 1.0),
    MAT_GLASS: (0.08, 0.13, 0.18, 1.0),
    MAT_FLAG_OLIVE: (0.34, 0.42, 0.12, 1.0),
    MAT_GROUND_GRAVEL: (0.48, 0.45, 0.40, 1.0),
    MAT_LAWN: (0.18, 0.26, 0.12, 1.0),
    MAT_LAMP_GLOW: (0.98, 0.94, 0.80, 1.0),
    MAT_TERRACOTTA_FLOOR: (0.45, 0.20, 0.12, 1.0),
    MAT_POSTBOX_RED: (0.55, 0.08, 0.06, 1.0),
}

_IMG_CACHE = {}


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    parser = argparse.ArgumentParser()
    parser.add_argument("--round", type=int, default=1, choices=[1, 2, 3, 4])
    parser.add_argument("--save-blend", action="store_true")
    return parser.parse_args(argv)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _IMG_CACHE.clear()


def generate_box_uvs(bm, scale=0.25):
    """Box-project UVs on every face of a bmesh so zero faces turn black in Cycles."""
    uv_layer = bm.loops.layers.uv.verify()
    bm.faces.ensure_lookup_table()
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


def add_box(bm, x0, x1, y0, y1, z0, z1, mat_idx=0):
    if x1 < x0:
        x0, x1 = x1, x0
    if y1 < y0:
        y0, y1 = y1, y0
    if z1 < z0:
        z0, z1 = z1, z0
    if (x1 - x0) < 1e-5 or (y1 - y0) < 1e-5 or (z1 - z0) < 1e-5:
        return []
    verts = [
        bm.verts.new((x0, y0, z0)),
        bm.verts.new((x1, y0, z0)),
        bm.verts.new((x1, y1, z0)),
        bm.verts.new((x0, y1, z0)),
        bm.verts.new((x0, y0, z1)),
        bm.verts.new((x1, y0, z1)),
        bm.verts.new((x1, y1, z1)),
        bm.verts.new((x0, y1, z1)),
    ]
    face_indices = [
        (0, 3, 2, 1),
        (4, 5, 6, 7),
        (0, 1, 5, 4),
        (2, 3, 7, 6),
        (0, 4, 7, 3),
        (1, 2, 6, 5),
    ]
    faces = []
    for fi in face_indices:
        f = bm.faces.new([verts[i] for i in fi])
        f.material_index = mat_idx
        faces.append(f)
    return faces


def add_cylinder(bm, cx, cy, z0, z1, r0, r1=None, segs=12, mat_idx=0):
    if r1 is None:
        r1 = r0
    if z1 < z0:
        z0, z1 = z1, z0
    bot_v = []
    top_v = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        ca, sa = math.cos(a), math.sin(a)
        bot_v.append(bm.verts.new((cx + r0 * ca, cy + r0 * sa, z0)))
        top_v.append(bm.verts.new((cx + r1 * ca, cy + r1 * sa, z1)))
    for i in range(segs):
        j = (i + 1) % segs
        f = bm.faces.new([bot_v[i], bot_v[j], top_v[j], top_v[i]])
        f.material_index = mat_idx
    if r0 > 1e-4:
        f = bm.faces.new(list(reversed(bot_v)))
        f.material_index = mat_idx
    if r1 > 1e-4:
        f = bm.faces.new(top_v)
        f.material_index = mat_idx


def add_sphere(bm, cx, cy, cz, r, u_segs=10, v_segs=6, mat_idx=0):
    res = bmesh.ops.create_uvsphere(
        bm,
        u_segments=u_segs,
        v_segments=v_segs,
        radius=r,
        matrix=Matrix.Translation((cx, cy, cz)),
    )
    for v in res["verts"]:
        for f in v.link_faces:
            f.material_index = mat_idx


def add_truncated_mansard(bm, x0, x1, y0, y1, z0, z1, inset_x0, inset_x1, inset_y0, inset_y1,
                          mat_slope=MAT_SLATE, mat_deck=MAT_SLATE):
    """Steep truncated French Mansard roof prism with per-edge horizontal inset."""
    b0 = bm.verts.new((x0, y0, z0))
    b1 = bm.verts.new((x1, y0, z0))
    b2 = bm.verts.new((x1, y1, z0))
    b3 = bm.verts.new((x0, y1, z0))

    tx0 = x0 + inset_x0
    tx1 = x1 - inset_x1
    ty0 = y0 + inset_y0
    ty1 = y1 - inset_y1

    t0 = bm.verts.new((tx0, ty0, z1))
    t1 = bm.verts.new((tx1, ty0, z1))
    t2 = bm.verts.new((tx1, ty1, z1))
    t3 = bm.verts.new((tx0, ty1, z1))

    # Bottom cap
    f_bot = bm.faces.new([b0, b3, b2, b1])
    f_bot.material_index = mat_deck
    # Top flat deck
    f_top = bm.faces.new([t0, t1, t2, t3])
    f_top.material_index = mat_deck
    # 4 steep slopes
    for quad in ([b0, b1, t1, t0], [b1, b2, t2, t1], [b2, b3, t3, t2], [b3, b0, t0, t3]):
        f = bm.faces.new(quad)
        f.material_index = mat_slope


def add_hip_roof(bm, x0, x1, y0, y1, z_eave, rx0, rx1, ry, z_ridge, mat_idx=MAT_SLATE):
    add_box(bm, x0, x1, y0, y1, z_eave - 0.16, z_eave, mat_idx=mat_idx)
    v0 = bm.verts.new((x0, y0, z_eave))
    v1 = bm.verts.new((x1, y0, z_eave))
    v2 = bm.verts.new((x1, y1, z_eave))
    v3 = bm.verts.new((x0, y1, z_eave))
    r0 = bm.verts.new((rx0, ry, z_ridge))
    r1 = bm.verts.new((rx1, ry, z_ridge))
    for verts in ([v0, v1, r1, r0], [v2, v3, r0, r1], [v3, v0, r0], [v1, v2, r1]):
        f = bm.faces.new(verts)
        f.material_index = mat_idx


def add_sloped_lean_to(bm, x0, x1, y0, y1, z_outer, z_inner, side_x=-1, mat_idx=MAT_SLATE):
    """Sloped veranda roof leaning outward to -X (side_x=-1) or +X (side_x=+1)."""
    t = 0.14
    if side_x < 0:
        z_x0, z_x1 = z_outer, z_inner
    else:
        z_x0, z_x1 = z_inner, z_outer
    # Top and bottom 8 verts
    b0 = bm.verts.new((x0, y0, z_x0 - t))
    b1 = bm.verts.new((x1, y0, z_x1 - t))
    b2 = bm.verts.new((x1, y1, z_x1 - t))
    b3 = bm.verts.new((x0, y1, z_x0 - t))
    u0 = bm.verts.new((x0, y0, z_x0))
    u1 = bm.verts.new((x1, y0, z_x1))
    u2 = bm.verts.new((x1, y1, z_x1))
    u3 = bm.verts.new((x0, y1, z_x0))
    for q in (
        [b0, b3, b2, b1],
        [u0, u1, u2, u3],
        [b0, b1, u1, u0],
        [b1, b2, u2, u1],
        [b2, b3, u3, u2],
        [b3, b0, u0, u3],
    ):
        f = bm.faces.new(q)
        f.material_index = mat_idx


# ==============================================================================
# ROUND 1: Core Massing (5-Part Front, Open U-Shape 2F/3F, 1F East Dining/Kitchen,
#          Porte-Cochère, N/S Flank Verandas, Steep ~68° Mansard Roofs, Cupola, Chimneys)
# ==============================================================================

def build_core_massing_r1(bm, round_num=1):
    # --- 1. Plinth & Masonry Story Bands (Z=0.0..10.7 wings, 11.8 central) ---
    # Central Projecting Pavilion: X -7.6..+7.6, Y -21.0..-2.0, eave Z=11.8
    add_box(bm, -7.75, 7.75, -21.15, -1.85, 0.0, 1.15, MAT_STONE_DARK)
    add_box(bm, -7.60, 7.60, -21.00, -2.00, 1.15, 11.10, MAT_BRICK)
    # Stone stringcourses & eave entablature on Central Pavilion
    add_box(bm, -7.80, 7.80, -21.20, -1.80, 5.35, 5.75, MAT_STONE)
    add_box(bm, -7.85, 7.85, -21.25, -1.75, 10.65, 11.80, MAT_STONE)
    add_box(bm, -8.10, 8.10, -21.50, -1.55, 11.55, 11.90, MAT_STONE)

    # Left (-X) & Right (+X) Recessed 2-Bay Loggia Wings: X ±7.6..±16.4, Y -15.3..-2.0, eave Z=10.7
    # Note: In Round 2 we carve the deep open arched loggia (Y -15.3..-13.1), so here the
    # solid core starts at Y=-13.1 and in R1 we place the loggia front arcade piers/floors.
    for sx in (-1, 1):
        xa, xb = (7.60, 16.40) if sx > 0 else (-16.40, -7.60)
        # Main rear body behind loggia (Y -13.1..-2.0)
        add_box(bm, xa, xb, -13.20, -1.85, 0.0, 1.15, MAT_STONE_DARK)
        add_box(bm, xa, xb, -13.10, -2.00, 1.15, 10.00, MAT_BRICK)
        # Loggia floor slabs (1F terrace at Z=0..0.95, 2F slab at Z=5.15..5.60, cornice Z=9.85..10.70)
        add_box(bm, xa, xb, -15.40, -13.05, 0.0, 0.95, MAT_STONE_DARK)
        add_box(bm, xa, xb, -15.35, -13.05, 0.95, 1.05, MAT_TERRACOTTA_FLOOR)
        add_box(bm, xa, xb, -15.40, -13.05, 5.15, 5.60, MAT_STONE)
        add_box(bm, xa, xb, -15.45, -1.85, 9.85, 10.70, MAT_STONE)
        add_box(bm, xa, xb, -15.70, -1.65, 10.48, 10.78, MAT_STONE)
        # Loggia 1F & 2F piers (3 piers: inner against central, mid pier, outer against corner pav)
        mid_x = sx * 12.00
        for px in (sx * 7.85, mid_x, sx * 16.15):
            pw = 0.42 if abs(px - mid_x) < 0.1 else 0.36
            add_box(bm, px - pw, px + pw, -15.35, -14.70, 0.95, 5.20, MAT_BRICK)
            add_box(bm, px - pw, px + pw, -15.35, -14.70, 5.60, 9.85, MAT_BRICK)
        # Spandrel lintels above loggia bays (arches refined in R2)
        add_box(bm, xa, xb, -15.35, -14.70, 4.45, 5.20, MAT_BRICK)
        add_box(bm, xa, xb, -15.35, -14.70, 9.10, 9.85, MAT_BRICK)

    # NW (-X) & SW (+X) Corner Pavilions (Y -17.7..-6.7, X ±16.4..±22.9)
    # + Open U-Arms extending East to Y=+17.7 (X ±9.8..±22.9)
    for sx in (-1, 1):
        # Corner Pavilion front block
        cx0, cx1 = (16.40, 22.90) if sx > 0 else (-22.90, -16.40)
        add_box(bm, cx0 - 0.12, cx1 + 0.12, -17.85, -6.55, 0.0, 1.15, MAT_STONE_DARK)
        add_box(bm, cx0, cx1, -17.70, -6.70, 1.15, 10.00, MAT_BRICK)
        add_box(bm, cx0 - 0.18, cx1 + 0.18, -17.90, -6.50, 5.35, 5.70, MAT_STONE)
        add_box(bm, cx0 - 0.20, cx1 + 0.20, -17.92, -6.50, 9.85, 10.70, MAT_STONE)
        add_box(bm, cx0 - 0.40, cx1 + 0.40, -18.12, -6.40, 10.48, 10.78, MAT_STONE)

        # U-Arm block (Y -6.7..+17.7, X ±9.8..±22.9) — strictly OPEN U-shape facing +Y!
        ux0, ux1 = (9.80, 22.90) if sx > 0 else (-22.90, -9.80)
        add_box(bm, ux0 - 0.12, ux1 + 0.12, -6.75, 17.85, 0.0, 1.15, MAT_STONE_DARK)
        add_box(bm, ux0, ux1, -6.70, 17.70, 1.15, 10.00, MAT_BRICK)
        add_box(bm, ux0 - 0.16, ux1 + 0.16, -6.75, 17.90, 5.35, 5.70, MAT_STONE)
        add_box(bm, ux0 - 0.18, ux1 + 0.18, -6.75, 17.92, 9.85, 10.70, MAT_STONE)
        add_box(bm, ux0 - 0.38, ux1 + 0.38, -6.75, 18.12, 10.48, 10.78, MAT_STONE)

    # --- 2. 1F Rear (+Y) Closing Dining Hall (大食堂 75坪) & Kitchen Annex (炊事場 90坪) ---
    # Strictly 1-story so 2F/3F remain an OPEN U-shape!
    add_box(bm, -17.75, 17.75, 17.65, 30.85, 0.0, 0.95, MAT_STONE_DARK)
    add_box(bm, -17.60, 17.60, 17.70, 30.70, 0.95, 5.10, MAT_BRICK)
    add_box(bm, -17.85, 17.85, 17.60, 30.95, 5.10, 5.45, MAT_STONE)
    add_hip_roof(bm, -18.10, 18.10, 17.40, 31.20, 5.45, -12.50, 12.50, 24.20, 8.45, MAT_SLATE)

    # Kitchen Annex (+Y/-X extension, Y 30.7..36.5, X -17.6..-2.0)
    add_box(bm, -17.70, -1.90, 30.65, 36.60, 0.0, 0.80, MAT_STONE_DARK)
    add_box(bm, -17.60, -2.00, 30.70, 36.50, 0.80, 4.35, MAT_BRICK)
    add_box(bm, -17.80, -1.80, 30.65, 36.70, 4.35, 4.65, MAT_STONE)
    add_hip_roof(bm, -18.00, -1.60, 30.50, 36.90, 4.65, -14.00, -5.60, 33.60, 6.85, MAT_SLATE)
    # Kitchen service chimney
    add_box(bm, -5.20, -4.10, 34.40, 35.50, 4.60, 9.60, MAT_BRICK)
    add_box(bm, -5.32, -3.98, 34.28, 35.62, 9.35, 9.75, MAT_STONE)

    # --- 3. 1F Projecting Porte-Cochère (車寄, X -3.4..+3.4, Y -25.8..-21.0, Z=5.4) ---
    # 4 rusticated corner piers (front 2 + rear 2 against central pavilion)
    for px in (-2.85, 2.85):
        for py in (-25.25, -21.55):
            add_box(bm, px - 0.60, px + 0.60, py - 0.60, py + 0.60, 0.0, 0.90, MAT_STONE_DARK)
            add_box(bm, px - 0.55, px + 0.55, py - 0.55, py + 0.55, 0.90, 4.85, MAT_STONE)
    # Upper entablature & deck slab (Z=4.65..5.45)
    add_box(bm, -3.55, 3.55, -25.95, -20.95, 4.55, 5.45, MAT_STONE)
    add_box(bm, -3.72, 3.72, -26.12, -20.95, 5.20, 5.52, MAT_STONE)
    # Floor & front steps
    add_box(bm, -3.35, 3.35, -25.80, -21.00, 0.0, 0.35, MAT_STONE_DARK)
    for st in range(3):
        add_box(bm, -2.20, 2.20, -26.45 + st * 0.25, -25.80, 0.0, 0.12 * (st + 1), MAT_STONE)
    # 2F terrace parapet/balustrade frame (solid base + top rail; balusters added in R2)
    add_box(bm, -3.55, 3.55, -25.95, -25.60, 5.45, 6.45, MAT_STONE)
    add_box(bm, -3.55, -3.20, -25.95, -21.00, 5.45, 6.45, MAT_STONE)
    add_box(bm, 3.20, 3.55, -25.95, -21.00, 5.45, 6.45, MAT_STONE)
    # Central triangular pediment on Porte-Cochère front (Z=6.45..7.55)
    v_fl = bm.verts.new((-1.90, -25.98, 6.45))
    v_fr = bm.verts.new((1.90, -25.98, 6.45))
    v_ft = bm.verts.new((0.0, -25.98, 7.55))
    v_bl = bm.verts.new((-1.90, -25.55, 6.45))
    v_br = bm.verts.new((1.90, -25.55, 6.45))
    v_bt = bm.verts.new((0.0, -25.55, 7.55))
    for q in (
        [v_fl, v_fr, v_ft],
        [v_br, v_bl, v_bt],
        [v_fl, v_ft, v_bt, v_bl],
        [v_ft, v_fr, v_br, v_bt],
        [v_fl, v_bl, v_br, v_fr],
    ):
        f = bm.faces.new(q)
        f.material_index = MAT_STONE

    # --- 4. Left (-X, North) & Right (+X, South) 2-Story Flank Verandas (3.15 m deep) ---
    # Runs Y = -16.5..+17.7 (9 bays of 3.80 m each), X = ±22.9..±26.05
    n_bays = 9
    y_start, y_end = -16.50, 17.70
    bay_len = (y_end - y_start) / n_bays
    for sx in (-1, 1):
        vx_in = sx * 22.90
        vx_out = sx * 26.05
        x0, x1 = (vx_in, vx_out) if sx > 0 else (vx_out, vx_in)
        # 1F veranda plinth & terracotta floor
        add_box(bm, x0, x1, y_start - 0.15, y_end + 0.15, 0.0, 0.65, MAT_STONE_DARK)
        add_box(bm, x0, x1, y_start, y_end, 0.65, 0.72, MAT_TERRACOTTA_FLOOR)
        # 1F outer arcade piers (10 piers for 9 bays)
        px0 = sx * 25.40
        px1 = sx * 26.05
        if px0 > px1:
            px0, px1 = px1, px0
        for i in range(n_bays + 1):
            py = y_start + i * bay_len
            pw = 0.46 if (i == 0 or i == n_bays) else 0.36
            add_box(bm, px0, px1, py - pw, py + pw, 0.65, 5.15, MAT_BRICK)
        # 1F arcade spandrel wall above arches (Z=4.35..5.15)
        add_box(bm, px0, px1, y_start - 0.45, y_end + 0.45, 4.35, 5.15, MAT_BRICK)
        # 2F veranda floor slab & stone cornice band
        add_box(bm, x0, x1, y_start - 0.50, y_end + 0.50, 5.15, 5.60, MAT_STONE)
        # 2F colonnade posts (slender cream timber/iron colonnettes)
        cx = sx * 25.78
        for i in range(n_bays + 1):
            py = y_start + i * bay_len
            add_cylinder(bm, cx, py, 5.60, 9.40, 0.11, 0.10, segs=10, mat_idx=MAT_SASH_CREAM)
        # 2F veranda continuous top fascia beam & sloped veranda roof
        add_box(bm, sx * 25.60, sx * 26.05, y_start - 0.45, y_end + 0.45, 9.25, 9.55, MAT_SASH_CREAM)
        add_sloped_lean_to(
            bm,
            sx * 22.85,
            sx * 26.55,
            y_start - 0.65,
            y_end + 0.65,
            z_outer=9.45,
            z_inner=10.35,
            side_x=sx,
            mat_idx=MAT_SLATE,
        )
        # Central flank stone steps (at bay 5, Y = +0.6 m)
        sy_mid = y_start + 4.5 * bay_len
        for st in range(4):
            sx_o = sx * (26.05 + (4 - st) * 0.28)
            sx_i = sx * 26.05
            add_box(bm, min(sx_i, sx_o), max(sx_i, sx_o), sy_mid - 1.55, sy_mid + 1.55,
                    0.0, 0.17 * (st + 1), MAT_STONE)

    # --- 5. Steep ~68° Truncated French Mansard Roofs ---
    # 5a. Central Projecting Pavilion Mansard (Z=11.8..17.1, height 5.3 m, inset 2.15 m -> 67.9°)
    add_truncated_mansard(
        bm, -7.85, 7.85, -21.25, -1.75, 11.80, 17.10,
        inset_x0=2.15, inset_x1=2.15, inset_y0=2.15, inset_y1=2.15,
        mat_slope=MAT_SLATE, mat_deck=MAT_SLATE,
    )
    # 5b. Recessed 2-Bay Loggia Wings Mansards (Z=10.7..14.8, height 4.1 m, inset 1.65 m -> 68.1°)
    for sx in (-1, 1):
        xa, xb = (6.80, 16.65) if sx > 0 else (-16.65, -6.80)
        ix0 = 0.0 if sx > 0 else 0.0
        ix1 = 0.0 if sx < 0 else 0.0
        add_truncated_mansard(
            bm, xa, xb, -15.55, -1.80, 10.70, 14.80,
            inset_x0=ix0, inset_x1=ix1, inset_y0=1.65, inset_y1=1.65,
            mat_slope=MAT_SLATE, mat_deck=MAT_SLATE,
        )
    # 5c. NW & SW Corner Pavilions Mansards (Y -17.95..-6.50, X ±16.2..±23.15, Z=10.7..14.8)
    for sx in (-1, 1):
        cx0, cx1 = (16.20, 23.15) if sx > 0 else (-23.15, -16.20)
        add_truncated_mansard(
            bm, cx0, cx1, -17.95, -6.40, 10.70, 14.80,
            inset_x0=(1.65 if sx < 0 else 1.50),
            inset_x1=(1.65 if sx > 0 else 1.50),
            inset_y0=1.65,
            inset_y1=0.0,
            mat_slope=MAT_SLATE,
            mat_deck=MAT_SLATE,
        )
    # 5d. North (-X) & South (+X) U-Arm Mansards (Y -6.70..+17.95, X ±9.60..±23.15, Z=10.7..14.8)
    for sx in (-1, 1):
        ux0, ux1 = (9.60, 23.15) if sx > 0 else (-23.15, -9.60)
        add_truncated_mansard(
            bm, ux0, ux1, -6.75, 17.95, 10.70, 14.80,
            inset_x0=1.65,
            inset_x1=1.65,
            inset_y0=0.0,
            inset_y1=1.65,
            mat_slope=MAT_SLATE,
            mat_deck=MAT_SLATE,
        )

    # --- 6. Square Louvered Cupola Lantern on North (-X) Wing Mansard Ridge (top Z=17.0) ---
    cup_x, cup_y = -16.35, 3.50
    add_box(bm, cup_x - 1.25, cup_x + 1.25, cup_y - 1.25, cup_y + 1.25, 14.70, 15.10, MAT_STONE)
    add_box(bm, cup_x - 1.15, cup_x + 1.15, cup_y - 1.15, cup_y + 1.15, 15.10, 16.15, MAT_DORMER_BRONZE)
    add_box(bm, cup_x - 1.32, cup_x + 1.32, cup_y - 1.32, cup_y + 1.32, 16.10, 16.28, MAT_STONE)
    # Pyramidal cap Z=16.28..17.05
    c0 = bm.verts.new((cup_x - 1.30, cup_y - 1.30, 16.28))
    c1 = bm.verts.new((cup_x + 1.30, cup_y - 1.30, 16.28))
    c2 = bm.verts.new((cup_x + 1.30, cup_y + 1.30, 16.28))
    c3 = bm.verts.new((cup_x - 1.30, cup_y + 1.30, 16.28))
    ct = bm.verts.new((cup_x, cup_y, 17.05))
    for tri in ([c0, c1, ct], [c1, c2, ct], [c2, c3, ct], [c3, c0, ct]):
        f = bm.faces.new(tri)
        f.material_index = MAT_SLATE
    add_cylinder(bm, cup_x, cup_y, 17.05, 17.85, 0.05, 0.02, segs=8, mat_idx=MAT_IRON)

    # --- 7. Red-and-White Striped Chimneys (NW & SW outer back corners + 2 rear U-arm stacks) ---
    chimney_specs = [
        (-21.35, -10.20, 10.70, 17.55, 0.62),
        (21.35, -10.20, 10.70, 17.55, 0.62),
        (-11.40, 12.20, 10.70, 16.80, 0.55),
        (11.40, 12.20, 10.70, 16.80, 0.55),
    ]
    for cx, cy, cz0, cz1, hw in chimney_specs:
        add_box(bm, cx - hw, cx + hw, cy - hw, cy + hw, cz0, cz1, MAT_BRICK)
        # White horizontal stone bands on chimneys (exact 39 look)
        for zb in (cz1 - 2.6, cz1 - 1.7, cz1 - 0.8):
            add_box(bm, cx - hw - 0.04, cx + hw + 0.04, cy - hw - 0.04, cy + hw + 0.04,
                    zb, zb + 0.24, MAT_STONE)
        # Stepped stone cap
        add_box(bm, cx - hw - 0.14, cx + hw + 0.14, cy - hw - 0.14, cy + hw + 0.14,
                cz1 - 0.18, cz1 + 0.16, MAT_STONE)
        add_box(bm, cx - hw * 0.72, cx + hw * 0.72, cy - hw * 0.72, cy + hw * 0.72,
                cz1 + 0.16, cz1 + 0.45, MAT_STONE_DARK)


def add_curved_arch_band(bm, cx, cy, z_spring, rx, rz, depth, axis="Y",
                         segs=10, mat_spandrel=MAT_BRICK, mat_v1=MAT_STONE, mat_v2=MAT_BRICK,
                         ring_thick=0.30, fill_top_z=None, keystone=True):
    """
    Build a true curved semicircular/segmental arch opening with alternating voussoirs
    and optional spandrel infill up to fill_top_z.
    axis='Y': arch faces -Y/+Y (span along X, depth along Y centered at cy)
    axis='X': arch faces -X/+X (span along Y, depth along X centered at cx)
    """
    hd = depth * 0.5
    for i in range(segs):
        a0 = math.pi * i / segs
        a1 = math.pi * (i + 1) / segs
        ca0, sa0 = math.cos(a0), math.sin(a0)
        ca1, sa1 = math.cos(a1), math.sin(a1)
        is_mid = (i == segs // 2 or (segs % 2 == 0 and i in (segs // 2 - 1, segs // 2)))
        rt = ring_thick * (1.28 if (keystone and i == segs // 2) else 1.0)
        mat_v = mat_v1 if (i % 2 == 0) else mat_v2
        if keystone and i == segs // 2:
            mat_v = mat_v1

        p_in0 = (rx * ca0, rz * sa0)
        p_in1 = (rx * ca1, rz * sa1)
        p_out0 = ((rx + rt) * ca0, (rz + rt) * sa0)
        p_out1 = ((rx + rt) * ca1, (rz + rt) * sa1)

        if axis == "Y":
            v0 = bm.verts.new((cx + p_in0[0], cy - hd, z_spring + p_in0[1]))
            v1 = bm.verts.new((cx + p_in1[0], cy - hd, z_spring + p_in1[1]))
            v2 = bm.verts.new((cx + p_out1[0], cy - hd, z_spring + p_out1[1]))
            v3 = bm.verts.new((cx + p_out0[0], cy - hd, z_spring + p_out0[1]))
            v4 = bm.verts.new((cx + p_in0[0], cy + hd, z_spring + p_in0[1]))
            v5 = bm.verts.new((cx + p_in1[0], cy + hd, z_spring + p_in1[1]))
            v6 = bm.verts.new((cx + p_out1[0], cy + hd, z_spring + p_out1[1]))
            v7 = bm.verts.new((cx + p_out0[0], cy + hd, z_spring + p_out0[1]))
        else:
            v0 = bm.verts.new((cx - hd, cy + p_in0[0], z_spring + p_in0[1]))
            v1 = bm.verts.new((cx - hd, cy + p_in1[0], z_spring + p_in1[1]))
            v2 = bm.verts.new((cx - hd, cy + p_out1[0], z_spring + p_out1[1]))
            v3 = bm.verts.new((cx - hd, cy + p_out0[0], z_spring + p_out0[1]))
            v4 = bm.verts.new((cx + hd, cy + p_in0[0], z_spring + p_in0[1]))
            v5 = bm.verts.new((cx + hd, cy + p_in1[0], z_spring + p_in1[1]))
            v6 = bm.verts.new((cx + hd, cy + p_out1[0], z_spring + p_out1[1]))
            v7 = bm.verts.new((cx + hd, cy + p_out0[0], z_spring + p_out0[1]))

        for q in (
            [v0, v1, v2, v3],
            [v5, v4, v7, v6],
            [v0, v4, v5, v1],
            [v2, v6, v7, v3],
            [v0, v3, v7, v4],
            [v1, v5, v6, v2],
        ):
            f = bm.faces.new(q)
            f.material_index = mat_v

        # Spandrel infill from arch extrados up to fill_top_z
        if fill_top_z is not None:
            z_t0 = max(z_spring + p_out0[1], fill_top_z)
            z_t1 = max(z_spring + p_out1[1], fill_top_z)
            hd_s = hd * 0.88
            if axis == "Y":
                s0 = bm.verts.new((cx + p_out0[0], cy - hd_s, z_spring + p_out0[1]))
                s1 = bm.verts.new((cx + p_out1[0], cy - hd_s, z_spring + p_out1[1]))
                s2 = bm.verts.new((cx + p_out1[0], cy - hd_s, z_t1))
                s3 = bm.verts.new((cx + p_out0[0], cy - hd_s, z_t0))
                s4 = bm.verts.new((cx + p_out0[0], cy + hd_s, z_spring + p_out0[1]))
                s5 = bm.verts.new((cx + p_out1[0], cy + hd_s, z_spring + p_out1[1]))
                s6 = bm.verts.new((cx + p_out1[0], cy + hd_s, z_t1))
                s7 = bm.verts.new((cx + p_out0[0], cy + hd_s, z_t0))
            else:
                s0 = bm.verts.new((cx - hd_s, cy + p_out0[0], z_spring + p_out0[1]))
                s1 = bm.verts.new((cx - hd_s, cy + p_out1[0], z_spring + p_out1[1]))
                s2 = bm.verts.new((cx - hd_s, cy + p_out1[0], z_t1))
                s3 = bm.verts.new((cx - hd_s, cy + p_out0[0], z_t0))
                s4 = bm.verts.new((cx + hd_s, cy + p_out0[0], z_spring + p_out0[1]))
                s5 = bm.verts.new((cx + hd_s, cy + p_out1[0], z_spring + p_out1[1]))
                s6 = bm.verts.new((cx + hd_s, cy + p_out1[0], z_t1))
                s7 = bm.verts.new((cx + hd_s, cy + p_out0[0], z_t0))
            for q in ([s0, s1, s2, s3], [s5, s4, s7, s6], [s2, s6, s7, s3]):
                f = bm.faces.new(q)
                f.material_index = mat_spandrel


def add_openwork_balustrade(bm, p0, p1, z0, z1, axis="X", mat_idx=MAT_SASH_CREAM):
    """Delicate Meiji white openwork railing with rails & rhythmic vertical balusters."""
    t = 0.08
    if axis == "X":
        # Span along X from p0=(x0,y) to p1=(x1,y)
        x0, y = p0
        x1, _ = p1
        if x1 < x0:
            x0, x1 = x1, x0
        add_box(bm, x0, x1, y - t, y + t, z0, z0 + 0.10, mat_idx)
        add_box(bm, x0, x1, y - t, y + t, z1 - 0.10, z1, mat_idx)
        add_box(bm, x0, x1, y - t * 0.6, y + t * 0.6, 0.5 * (z0 + z1) - 0.03, 0.5 * (z0 + z1) + 0.03, mat_idx)
        n = max(4, int((x1 - x0) / 0.24))
        for i in range(n + 1):
            bx = x0 + (x1 - x0) * i / n
            add_box(bm, bx - 0.03, bx + 0.03, y - 0.04, y + 0.04, z0 + 0.08, z1 - 0.08, mat_idx)
    else:
        # Span along Y from p0=(x,y0) to p1=(x,y1)
        x, y0 = p0
        _, y1 = p1
        if y1 < y0:
            y0, y1 = y1, y0
        add_box(bm, x - t, x + t, y0, y1, z0, z0 + 0.10, mat_idx)
        add_box(bm, x - t, x + t, y0, y1, z1 - 0.10, z1, mat_idx)
        add_box(bm, x - t * 0.6, x + t * 0.6, y0, y1, 0.5 * (z0 + z1) - 0.03, 0.5 * (z0 + z1) + 0.03, mat_idx)
        n = max(4, int((y1 - y0) / 0.24))
        for i in range(n + 1):
            by = y0 + (y1 - y0) * i / n
            add_box(bm, x - 0.04, x + 0.04, by - 0.03, by + 0.03, z0 + 0.08, z1 - 0.08, mat_idx)


def add_facade_window(bm, cx, cy, z0, z1, w, normal_dir="-Y",
                      arched=True, fanlight_hood=False, n_cols=2, n_rows=4,
                      sill_mat=MAT_STONE, hood_mat=MAT_STONE):
    """
    Crisp recessed dark glass + cream-white Meiji multi-pane lattice sash + stone sill + arched hood.
    normal_dir in ('-Y', '+Y', '-X', '+X').
    """
    hw = w * 0.5
    s = 1.0 if normal_dir in ("+Y", "+X") else -1.0
    is_y = normal_dir in ("-Y", "+Y")

    def place_box(u0, u1, d0, d1, zb0, zb1, m):
        # u: horizontal along facade, d: outward along normal (positive = proud of wall)
        if is_y:
            y0, y1 = cy + s * d0, cy + s * d1
            add_box(bm, cx + u0, cx + u1, min(y0, y1), max(y0, y1), zb0, zb1, m)
        else:
            x0, x1 = cx + s * d0, cx + s * d1
            add_box(bm, min(x0, x1), max(x0, x1), cy + u0, cy + u1, zb0, zb1, m)

    # Dark glass pane (slightly proud of solid wall face so never z-fights)
    place_box(-hw, hw, 0.02, 0.08, z0 + 0.08, z1 - 0.08, MAT_GLASS)
    # Outer cream timber frame
    ft = 0.09
    place_box(-hw - 0.04, -hw + ft, 0.02, 0.16, z0, z1, MAT_SASH_CREAM)
    place_box(hw - ft, hw + 0.04, 0.02, 0.16, z0, z1, MAT_SASH_CREAM)
    place_box(-hw - 0.04, hw + 0.04, 0.02, 0.16, z0, z0 + ft, MAT_SASH_CREAM)
    place_box(-hw - 0.04, hw + 0.04, 0.02, 0.16, z1 - ft, z1, MAT_SASH_CREAM)
    # Interior white muntins
    for ci in range(1, n_cols):
        ux = -hw + w * ci / n_cols
        place_box(ux - 0.03, ux + 0.03, 0.06, 0.14, z0 + ft, z1 - ft, MAT_SASH_CREAM)
    for ri in range(1, n_rows):
        uz = z0 + (z1 - z0) * ri / n_rows
        place_box(-hw + ft, hw - ft, 0.06, 0.14, uz - 0.025, uz + 0.025, MAT_SASH_CREAM)

    # Projecting cream stone sill
    place_box(-hw - 0.16, hw + 0.16, 0.0, 0.28, z0 - 0.18, z0 + 0.02, sill_mat)

    if arched:
        # Curved arched stone hood / eyebrow with keystone
        r_arch = hw + 0.06
        z_sp = z1 - r_arch * 0.42
        if is_y:
            add_curved_arch_band(
                bm, cx, cy + s * 0.14, z_sp, r_arch, r_arch * 0.55, 0.24,
                axis="Y", segs=8, mat_v1=hood_mat, mat_v2=hood_mat,
                ring_thick=0.18, fill_top_z=None, keystone=True,
            )
        else:
            add_curved_arch_band(
                bm, cx + s * 0.14, cy, z_sp, r_arch, r_arch * 0.55, 0.24,
                axis="X", segs=8, mat_v1=hood_mat, mat_v2=hood_mat,
                ring_thick=0.18, fill_top_z=None, keystone=True,
            )
    if fanlight_hood:
        # Projecting horizontal cornice bar + semicircular sunburst fanlight hood (37!)
        place_box(-hw - 0.22, hw + 0.22, 0.0, 0.30, z1 + 0.02, z1 + 0.18, MAT_STONE)
        r_fan = hw * 0.82
        if is_y:
            add_curved_arch_band(
                bm, cx, cy + s * 0.16, z1 + 0.16, r_fan, r_fan * 0.85, 0.24,
                axis="Y", segs=8, mat_v1=MAT_STONE, mat_v2=MAT_STONE,
                ring_thick=0.16, fill_top_z=None, keystone=True,
            )
            # Radiating sunburst ribs inside fanlight
            for ri in range(5):
                ang = math.pi * (ri + 1) / 6.0
                ex = cx + r_fan * math.cos(ang)
                ez = z1 + 0.16 + r_fan * 0.82 * math.sin(ang)
                add_box(bm, min(cx, ex) - 0.03, max(cx, ex) + 0.03,
                        cy + s * 0.06, cy + s * 0.16,
                        min(z1 + 0.16, ez), max(z1 + 0.16, ez) + 0.03, MAT_SASH_CREAM)


def add_tripartite_window(bm, cx, cy, z0, z1, normal_dir="-Y", segmental_voussoirs=False, fanlight_hood=False):
    """Corner Pavilion / Central 2F signature 3-part Venetian window (narrow-wide-narrow, 37!)."""
    # Central wide sash (1.50 m) + 2 flanking narrow sashes (0.78 m)
    add_facade_window(bm, cx, cy, z0, z1, 1.48, normal_dir=normal_dir,
                      arched=False, fanlight_hood=fanlight_hood, n_cols=3, n_rows=4)
    for sx in (-1, 1):
        ox = cx + sx * 1.24 if normal_dir in ("-Y", "+Y") else cx
        oy = cy + sx * 1.24 if normal_dir in ("-X", "+X") else cy
        add_facade_window(bm, ox, oy, z0 + 0.05, z1 - 0.08, 0.74, normal_dir=normal_dir,
                          arched=False, fanlight_hood=False, n_cols=2, n_rows=4)
    if segmental_voussoirs and normal_dir in ("-Y", "+Y"):
        s = 1.0 if normal_dir == "+Y" else -1.0
        add_curved_arch_band(
            bm, cx, cy + s * 0.14, z1 - 0.45, 1.75, 0.62, 0.24,
            axis="Y", segs=10, mat_v1=MAT_STONE, mat_v2=MAT_BRICK,
            ring_thick=0.28, fill_top_z=None, keystone=True,
        )


def add_mansard_dormer(bm, cx, cy, z_base, w, h, depth, normal_dir="-Y",
                       style="triangular", n_windows=1, scroll_volutes=False):
    """
    Dark bronze-brown (#4A3628) Meiji Baroque Mansard dormer:
      style = 'triangular' | 'fan_shell' | 'grand_baroque'
    """
    hw = w * 0.5
    s = 1.0 if normal_dir in ("+Y", "+X") else -1.0
    is_y = normal_dir in ("-Y", "+Y")

    def pbox(u0, u1, d0, d1, zb0, zb1, m):
        # d=0 is front face of dormer, d<0 goes back into Mansard roof
        if is_y:
            y0, y1 = cy + s * d0, cy + s * d1
            add_box(bm, cx + u0, cx + u1, min(y0, y1), max(y0, y1), zb0, zb1, m)
        else:
            x0, x1 = cx + s * d0, cx + s * d1
            add_box(bm, min(x0, x1), max(x0, x1), cy + u0, cy + u1, zb0, zb1, m)

    # Main dark bronze dormer box extending deep into Mansard slope (no gaps!)
    pbox(-hw, hw, -depth, 0.0, z_base, z_base + h, MAT_DORMER_BRONZE)
    # Molded base plinth & projecting cornice entablature
    pbox(-hw - 0.14, hw + 0.14, -depth * 0.7, 0.14, z_base, z_base + 0.22, MAT_DORMER_BRONZE)
    pbox(-hw - 0.18, hw + 0.18, -depth * 0.9, 0.22, z_base + h - 0.18, z_base + h + 0.06, MAT_DORMER_BRONZE)
    # Corner pilasters
    pbox(-hw - 0.06, -hw + 0.18, -0.05, 0.14, z_base + 0.18, z_base + h - 0.14, MAT_DORMER_BRONZE)
    pbox(hw - 0.18, hw + 0.06, -0.05, 0.14, z_base + 0.18, z_base + h - 0.14, MAT_DORMER_BRONZE)

    # White-mullioned window(s) on dormer face
    if n_windows == 2:
        for sx in (-1, 1):
            wu = sx * (hw * 0.44)
            ww = hw * 0.66
            pbox(wu - ww * 0.5, wu + ww * 0.5, -0.02, 0.06, z_base + 0.30, z_base + h - 0.35, MAT_GLASS)
            # Cream sash frame & mullions
            pbox(wu - ww * 0.5, wu + ww * 0.5, 0.02, 0.12, z_base + 0.30, z_base + 0.38, MAT_SASH_CREAM)
            pbox(wu - ww * 0.5, wu + ww * 0.5, 0.02, 0.12, z_base + h - 0.43, z_base + h - 0.35, MAT_SASH_CREAM)
            pbox(wu - ww * 0.5, wu - ww * 0.5 + 0.08, 0.02, 0.12, z_base + 0.30, z_base + h - 0.35, MAT_SASH_CREAM)
            pbox(wu + ww * 0.5 - 0.08, wu + ww * 0.5, 0.02, 0.12, z_base + 0.30, z_base + h - 0.35, MAT_SASH_CREAM)
            pbox(wu - 0.03, wu + 0.03, 0.04, 0.11, z_base + 0.35, z_base + h - 0.40, MAT_SASH_CREAM)
            for ri in (1, 2, 3):
                rz = z_base + 0.30 + (h - 0.65) * ri / 4.0
                pbox(wu - ww * 0.48, wu + ww * 0.48, 0.04, 0.11, rz - 0.025, rz + 0.025, MAT_SASH_CREAM)
        # Central pier between twin windows
        pbox(-0.14, 0.14, -0.02, 0.16, z_base + 0.20, z_base + h - 0.15, MAT_DORMER_BRONZE)
    else:
        ww = w * 0.62
        pbox(-ww * 0.5, ww * 0.5, -0.02, 0.06, z_base + 0.28, z_base + h - 0.30, MAT_GLASS)
        pbox(-ww * 0.5, ww * 0.5, 0.02, 0.12, z_base + 0.28, z_base + 0.36, MAT_SASH_CREAM)
        pbox(-ww * 0.5, ww * 0.5, 0.02, 0.12, z_base + h - 0.38, z_base + h - 0.30, MAT_SASH_CREAM)
        pbox(-ww * 0.5, -ww * 0.5 + 0.07, 0.02, 0.12, z_base + 0.28, z_base + h - 0.30, MAT_SASH_CREAM)
        pbox(ww * 0.5 - 0.07, ww * 0.5, 0.02, 0.12, z_base + 0.28, z_base + h - 0.30, MAT_SASH_CREAM)
        n_c = 3 if w >= 2.3 else 2
        for ci in range(1, n_c):
            ux = -ww * 0.5 + ww * ci / n_c
            pbox(ux - 0.025, ux + 0.025, 0.04, 0.11, z_base + 0.34, z_base + h - 0.36, MAT_SASH_CREAM)
        for ri in (1, 2):
            rz = z_base + 0.28 + (h - 0.58) * ri / 3.0
            pbox(-ww * 0.48, ww * 0.48, 0.04, 0.11, rz - 0.025, rz + 0.025, MAT_SASH_CREAM)

    # Ornate scrolled cheek volutes on Baroque dormers (37!)
    if scroll_volutes:
        for sv in (-1, 1):
            pbox(sv * (hw + 0.02), sv * (hw + 0.62), -0.45, 0.12, z_base + 0.18, z_base + 0.95, MAT_DORMER_BRONZE)
            pbox(sv * (hw + 0.02), sv * (hw + 0.42), -0.40, 0.14, z_base + 0.95, z_base + 1.55, MAT_DORMER_BRONZE)
            pbox(sv * (hw + 0.46), sv * (hw + 0.78), -0.35, 0.16, z_base + 0.18, z_base + 0.60, MAT_DORMER_BRONZE)

    # Pediment crown
    zp = z_base + h + 0.06
    if style == "triangular":
        ph = min(0.95, w * 0.36)
        # Triangular prism pediment
        if is_y:
            v0 = bm.verts.new((cx - hw - 0.16, cy + s * 0.20, zp))
            v1 = bm.verts.new((cx + hw + 0.16, cy + s * 0.20, zp))
            v2 = bm.verts.new((cx, cy + s * 0.20, zp + ph))
            v3 = bm.verts.new((cx - hw - 0.16, cy - s * depth, zp))
            v4 = bm.verts.new((cx + hw + 0.16, cy - s * depth, zp))
            v5 = bm.verts.new((cx, cy - s * depth, zp + ph))
        else:
            v0 = bm.verts.new((cx + s * 0.20, cy - hw - 0.16, zp))
            v1 = bm.verts.new((cx + s * 0.20, cy + hw + 0.16, zp))
            v2 = bm.verts.new((cx + s * 0.20, cy, zp + ph))
            v3 = bm.verts.new((cx - s * depth, cy - hw - 0.16, zp))
            v4 = bm.verts.new((cx - s * depth, cy + hw + 0.16, zp))
            v5 = bm.verts.new((cx - s * depth, cy, zp + ph))
        for q in ([v0, v1, v2], [v4, v3, v5], [v0, v2, v5, v3], [v2, v1, v4, v5], [v0, v3, v4, v1]):
            f = bm.faces.new(q)
            f.material_index = MAT_DORMER_BRONZE
    elif style == "fan_shell":
        # Curved semicircular fan-shell Baroque pediment (NW/SW Corner Pavilions, 37!)
        r_sh = hw * 0.82
        segs = 10
        pts_f = []
        pts_b = []
        for i in range(segs + 1):
            ang = math.pi * i / segs
            u = r_sh * math.cos(ang)
            z = zp + r_sh * 0.78 * math.sin(ang)
            if is_y:
                pts_f.append(bm.verts.new((cx + u, cy + s * 0.18, z)))
                pts_b.append(bm.verts.new((cx + u, cy - s * depth * 0.85, z)))
            else:
                pts_f.append(bm.verts.new((cx + s * 0.18, cy + u, z)))
                pts_b.append(bm.verts.new((cx - s * depth * 0.85, cy + u, z)))
        f_front = bm.faces.new(pts_f)
        f_front.material_index = MAT_DORMER_BRONZE
        f_back = bm.faces.new(list(reversed(pts_b)))
        f_back.material_index = MAT_DORMER_BRONZE
        for i in range(segs):
            f = bm.faces.new([pts_f[i], pts_f[i + 1], pts_b[i + 1], pts_b[i]])
            f.material_index = MAT_DORMER_BRONZE
    elif style == "grand_baroque":
        # Central monumental dormer: upper attic + circular oculus + triangular pediment (37, 40!)
        attic_w = w * 0.56
        pbox(-attic_w * 0.5, attic_w * 0.5, -depth * 0.9, 0.18, zp, zp + 0.95, MAT_DORMER_BRONZE)
        # Circular oculus inside attic
        add_bullseye_oculus(bm, cx, cy + s * 0.20, zp + 0.48, 0.36, normal_dir=normal_dir)
        # Triangular pediment crowning the attic
        zp2 = zp + 0.95
        ph2 = 0.88
        v0 = bm.verts.new((cx - attic_w * 0.62, cy + s * 0.24, zp2))
        v1 = bm.verts.new((cx + attic_w * 0.62, cy + s * 0.24, zp2))
        v2 = bm.verts.new((cx, cy + s * 0.24, zp2 + ph2))
        v3 = bm.verts.new((cx - attic_w * 0.62, cy - s * depth * 0.9, zp2))
        v4 = bm.verts.new((cx + attic_w * 0.62, cy - s * depth * 0.9, zp2))
        v5 = bm.verts.new((cx, cy - s * depth * 0.9, zp2 + ph2))
        for q in ([v0, v1, v2], [v4, v3, v5], [v0, v2, v5, v3], [v2, v1, v4, v5], [v0, v3, v4, v1]):
            f = bm.faces.new(q)
            f.material_index = MAT_DORMER_BRONZE


def add_bullseye_oculus(bm, cx, cy, cz, r, normal_dir="-Y"):
    """Circular bull's-eye oculus (牛眼窗) with dark bronze rim & white cross mullions (37!)."""
    s = 1.0 if normal_dir in ("+Y", "+X") else -1.0
    is_y = normal_dir in ("-Y", "+Y")
    segs = 14
    r_out = r + 0.14
    # Outer dark bronze rim ring
    for i in range(segs):
        a0 = 2.0 * math.pi * i / segs
        a1 = 2.0 * math.pi * (i + 1) / segs
        ca0, sa0 = math.cos(a0), math.sin(a0)
        ca1, sa1 = math.cos(a1), math.sin(a1)
        if is_y:
            v0 = bm.verts.new((cx + r * ca0, cy, cz + r * sa0))
            v1 = bm.verts.new((cx + r * ca1, cy, cz + r * sa1))
            v2 = bm.verts.new((cx + r_out * ca1, cy, cz + r_out * sa1))
            v3 = bm.verts.new((cx + r_out * ca0, cy, cz + r_out * sa0))
            v4 = bm.verts.new((cx + r * ca0, cy - s * 0.85, cz + r * sa0))
            v5 = bm.verts.new((cx + r * ca1, cy - s * 0.85, cz + r * sa1))
            v6 = bm.verts.new((cx + r_out * ca1, cy - s * 0.85, cz + r_out * sa1))
            v7 = bm.verts.new((cx + r_out * ca0, cy - s * 0.85, cz + r_out * sa0))
        else:
            v0 = bm.verts.new((cx, cy + r * ca0, cz + r * sa0))
            v1 = bm.verts.new((cx, cy + r * ca1, cz + r * sa1))
            v2 = bm.verts.new((cx, cy + r_out * ca1, cz + r_out * sa1))
            v3 = bm.verts.new((cx, cy + r_out * ca0, cz + r_out * sa0))
            v4 = bm.verts.new((cx - s * 0.85, cy + r * ca0, cz + r * sa0))
            v5 = bm.verts.new((cx - s * 0.85, cy + r * ca1, cz + r * sa1))
            v6 = bm.verts.new((cx - s * 0.85, cy + r_out * ca1, cz + r_out * sa1))
            v7 = bm.verts.new((cx - s * 0.85, cy + r_out * ca0, cz + r_out * sa0))
        for q in ([v0, v1, v2, v3], [v2, v6, v7, v3], [v0, v4, v5, v1]):
            f = bm.faces.new(q)
            f.material_index = MAT_DORMER_BRONZE
    # Glass disc + white cross mullions
    if is_y:
        add_box(bm, cx - r * 0.92, cx + r * 0.92, min(cy - s * 0.14, cy - s * 0.04),
                max(cy - s * 0.14, cy - s * 0.04), cz - r * 0.92, cz + r * 0.92, MAT_GLASS)
        add_box(bm, cx - r, cx + r, min(cy, cy - s * 0.08), max(cy, cy - s * 0.08),
                cz - 0.04, cz + 0.04, MAT_SASH_CREAM)
        add_box(bm, cx - 0.04, cx + 0.04, min(cy, cy - s * 0.08), max(cy, cy - s * 0.08),
                cz - r, cz + r, MAT_SASH_CREAM)


# ==============================================================================
# ROUND 2: Exact Openings, Loggia Arches, Tripartite Windows, Porte-Cochère Arches,
#          Flank 9-Bay Banded Arcades & 2F Colonnade, and ALL 3F Baroque Dormers
# ==============================================================================

def build_facades_and_carvings_r2(bm):
    # --- 1. Porte-Cochère Arches, Coffered Soffit, Hanging Lamp & 2F Balustrade (37, 40) ---
    # Front (-Y) wide semicircular arch with alternating red/white voussoirs
    add_curved_arch_band(
        bm, 0.0, -25.25, 2.55, 2.25, 1.95, 1.15,
        axis="Y", segs=12, mat_spandrel=MAT_STONE, mat_v1=MAT_STONE, mat_v2=MAT_BRICK,
        ring_thick=0.38, fill_top_z=4.60, keystone=True,
    )
    # Left (-X) & Right (+X) side pass-through carriage arches
    for sx in (-1, 1):
        add_curved_arch_band(
            bm, sx * 2.85, -23.40, 2.55, 1.40, 1.45, 1.15,
            axis="X", segs=10, mat_spandrel=MAT_STONE, mat_v1=MAT_STONE, mat_v2=MAT_BRICK,
            ring_thick=0.34, fill_top_z=4.60, keystone=True,
        )
    # Banded horizontal rustication grooves on Porte-Cochère piers
    for px in (-2.85, 2.85):
        for py in (-25.25, -21.55):
            for zb in (1.35, 2.05, 2.75, 3.45, 4.15):
                add_box(bm, px - 0.61, px + 0.61, py - 0.61, py + 0.61, zb, zb + 0.24, MAT_BRICK)
    # Coffered soffit ceiling ribs & hanging vintage globe lamp inside Porte-Cochère
    for cx_r in (-1.4, 0.0, 1.4):
        add_box(bm, cx_r - 0.12, cx_r + 0.12, -25.10, -21.20, 4.42, 4.58, MAT_STONE)
    add_cylinder(bm, 0.0, -23.40, 4.05, 4.55, 0.03, 0.03, segs=8, mat_idx=MAT_IRON)
    add_sphere(bm, 0.0, -23.40, 3.88, 0.22, mat_idx=MAT_LAMP_GLOW)
    # Corner stone urns/finials on Porte-Cochère 2F terrace
    for ux in (-3.38, 3.38):
        for uy in (-25.78, -21.25):
            add_box(bm, ux - 0.26, ux + 0.26, uy - 0.26, uy + 0.26, 6.45, 6.80, MAT_STONE)
            add_sphere(bm, ux, uy, 7.02, 0.22, mat_idx=MAT_STONE)

    # --- 2. Central Projecting Pavilion Front (-Y) & Cheek Windows (37, 40) ---
    # 1F Central entrance doorway behind Porte-Cochère
    add_facade_window(bm, 0.0, -21.00, 0.95, 4.25, 2.20, normal_dir="-Y", arched=True, n_cols=3, n_rows=4)
    # 1F flanking arched windows (X = ±5.30)
    for sx in (-1, 1):
        add_facade_window(bm, sx * 5.30, -21.00, 1.65, 4.45, 1.55, normal_dir="-Y", arched=True, n_cols=3, n_rows=4)
        # 2F flanking arched windows (X = ±5.30)
        add_facade_window(bm, sx * 5.30, -21.00, 6.20, 9.35, 1.55, normal_dir="-Y", arched=True, n_cols=3, n_rows=4)
        # Central Pavilion side cheeks (-X/+X facing into recessed loggias, Y=-18.8)
        add_facade_window(bm, sx * 7.60, -18.80, 1.65, 4.45, 1.20, normal_dir=("+X" if sx > 0 else "-X"), arched=True, n_cols=2, n_rows=4)
        add_facade_window(bm, sx * 7.60, -18.80, 6.20, 9.35, 1.20, normal_dir=("+X" if sx > 0 else "-X"), arched=True, n_cols=2, n_rows=4)
    # 2F Central tripartite arched French doorway with semicircular sunburst fanlight hood
    add_tripartite_window(bm, 0.0, -21.00, 5.95, 9.45, normal_dir="-Y", segmental_voussoirs=False, fanlight_hood=True)

    # --- 3. Left & Right Recessed 2-Bay Loggia Wings (-Y, 37, 40) ---
    for sx in (-1, 1):
        for bx in (sx * 9.95, sx * 14.05):
            # 1F broad segmental brick-and-stone banded arch
            add_curved_arch_band(
                bm, bx, -15.02, 3.65, 1.68, 0.85, 0.68,
                axis="Y", segs=10, mat_spandrel=MAT_BRICK, mat_v1=MAT_STONE, mat_v2=MAT_BRICK,
                ring_thick=0.30, fill_top_z=4.55, keystone=True,
            )
            # 2F tall semicircular brick-and-stone banded arch
            add_curved_arch_band(
                bm, bx, -15.02, 7.65, 1.68, 1.55, 0.68,
                axis="Y", segs=12, mat_spandrel=MAT_BRICK, mat_v1=MAT_STONE, mat_v2=MAT_BRICK,
                ring_thick=0.32, fill_top_z=9.25, keystone=True,
            )
            # 2F delicate white openwork balustrade in each arch bay
            add_openwork_balustrade(bm, (bx - 1.68, -15.10), (bx + 1.68, -15.10), 5.60, 6.58, axis="X")
            # Recessed back-wall windows/doors inside the deep loggia (Y=-13.10)
            add_facade_window(bm, bx, -13.10, 1.25, 4.05, 1.55, normal_dir="-Y", arched=False, n_cols=3, n_rows=4)
            add_facade_window(bm, bx, -13.10, 5.95, 8.95, 1.55, normal_dir="-Y", arched=True, n_cols=3, n_rows=4)
        # Banded white stone rings on loggia piers (exact 37 banded pilasters!)
        for px in (sx * 7.85, sx * 12.00, sx * 16.15):
            pw = 0.46 if abs(px - sx * 12.0) < 0.1 else 0.40
            for zb in (1.50, 2.25, 3.00, 3.75, 6.15, 6.95, 7.75, 8.55):
                add_box(bm, px - pw, px + pw, -15.42, -14.66, zb, zb + 0.24, MAT_STONE)

    # --- 4. NW & SW Corner Pavilions Front (-Y) Tripartite Windows (37, 40) ---
    for sx in (-1, 1):
        cx = sx * 19.65
        # 1F segmental-arched tripartite Venetian window w/ alternating voussoirs
        add_tripartite_window(bm, cx, -17.70, 1.70, 4.35, normal_dir="-Y", segmental_voussoirs=True, fanlight_hood=False)
        # 2F tripartite window w/ semicircular sunburst fanlight hood
        add_tripartite_window(bm, cx, -17.70, 6.20, 8.85, normal_dir="-Y", segmental_voussoirs=False, fanlight_hood=True)

    # --- 5. Left (-X, North) & Right (+X, South) Flank 9-Bay Banded Arcades & 2F Verandas (39!) ---
    n_bays = 9
    y_start, y_end = -16.50, 17.70
    bay_len = (y_end - y_start) / n_bays
    for sx in (-1, 1):
        px_mid = sx * 25.72
        ndir = "+X" if sx > 0 else "-X"
        # Banded white stone courses on all 10 1F arcade piers
        for i in range(n_bays + 1):
            py = y_start + i * bay_len
            pw = 0.50 if (i == 0 or i == n_bays) else 0.40
            for zb in (1.10, 1.78, 2.46, 3.14, 3.82):
                add_box(bm, sx * 25.36, sx * 26.10, py - pw, py + pw, zb, zb + 0.22, MAT_STONE)
        # 9 semicircular banded arches + inner wall arched windows + 2F colonnade & balustrade
        for i in range(n_bays):
            by = y_start + (i + 0.5) * bay_len
            # 1F outer semicircular banded arch
            add_curved_arch_band(
                bm, px_mid, by, 3.05, 1.52, 1.32, 0.68,
                axis="X", segs=10, mat_spandrel=MAT_BRICK, mat_v1=MAT_STONE, mat_v2=MAT_BRICK,
                ring_thick=0.28, fill_top_z=4.42, keystone=True,
            )
            # 1F inner wall arched window/door
            add_facade_window(bm, sx * 22.90, by, 1.30, 4.15, 1.45, normal_dir=ndir, arched=True, n_cols=2, n_rows=4)
            # 2F inner wall arched window
            add_facade_window(bm, sx * 22.90, by, 6.00, 8.75, 1.45, normal_dir=ndir, arched=True, n_cols=2, n_rows=4)
            # 2F continuous white openwork balustrade
            add_openwork_balustrade(bm, (sx * 25.82, y_start + i * bay_len + 0.12),
                                    (sx * 25.82, y_start + (i + 1) * bay_len - 0.12), 5.60, 6.55, axis="Y")
            # 2F decorative curved eaves brackets at top of colonnettes (exact 39 look!)
            add_box(bm, sx * 25.70, sx * 25.88, y_start + i * bay_len + 0.10, y_start + i * bay_len + 0.65,
                    8.75, 9.25, MAT_SASH_CREAM)
            add_box(bm, sx * 25.70, sx * 25.88, y_start + (i + 1) * bay_len - 0.65, y_start + (i + 1) * bay_len - 0.10,
                    8.75, 9.25, MAT_SASH_CREAM)

        # Front (-Y) & Rear (+Y) veranda end arches (1F) & end railings (2F, matches 37 far left!)
        for ey, es in ((y_start, -1), (y_end, 1)):
            add_curved_arch_band(
                bm, sx * 24.48, ey, 3.05, 1.15, 1.25, 0.55,
                axis="Y", segs=8, mat_spandrel=MAT_BRICK, mat_v1=MAT_STONE, mat_v2=MAT_BRICK,
                ring_thick=0.25, fill_top_z=4.42, keystone=True,
            )
            add_openwork_balustrade(bm, (sx * 23.05, ey), (sx * 25.80, ey), 5.60, 6.55, axis="X")

    # --- 6. Courtyard & East Rear Windows (Open U-Courtyard + 1F Dining/Kitchen Hall) ---
    # Inner courtyard walls of N & S U-arms (X = ±9.8, Y = +1.0..+15.0)
    for sx in (-1, 1):
        ndir = "-X" if sx > 0 else "+X"
        for wy in (1.5, 5.5, 9.5, 13.5):
            add_facade_window(bm, sx * 9.80, wy, 1.60, 4.30, 1.40, normal_dir=ndir, arched=True, n_cols=2, n_rows=3)
            add_facade_window(bm, sx * 9.80, wy, 6.10, 8.80, 1.40, normal_dir=ndir, arched=True, n_cols=2, n_rows=3)
        # East U-arm end faces (Y = +17.7, X = ±13.4, ±19.0)
        for wx in (sx * 13.40, sx * 19.00):
            add_facade_window(bm, wx, 17.70, 6.10, 8.80, 1.50, normal_dir="+Y", arched=True, n_cols=2, n_rows=3)
    # Courtyard Central Rear Wall (Y = -2.0, X = -6.0, 0.0, +6.0)
    for wx in (-5.5, 0.0, 5.5):
        add_facade_window(bm, wx, -2.00, 1.60, 4.30, 1.60, normal_dir="+Y", arched=True, n_cols=3, n_rows=3)
        add_facade_window(bm, wx, -2.00, 6.10, 8.90, 1.60, normal_dir="+Y", arched=True, n_cols=3, n_rows=3)
    # 1F Dining Hall (+Y face at Y=30.7, -X/+X faces at X=±17.6)
    for wx in (-12.5, -7.5, -2.5, 2.5, 7.5, 12.5):
        if wx > -1.5:  # avoid Kitchen annex overlap on -X
            add_facade_window(bm, wx, 30.70, 1.55, 4.35, 1.75, normal_dir="+Y", arched=True, n_cols=3, n_rows=3)
    for sx in (-1, 1):
        for wy in (20.8, 24.2, 27.6):
            add_facade_window(bm, sx * 17.60, wy, 1.55, 4.35, 1.65, normal_dir=("+X" if sx > 0 else "-X"), arched=True, n_cols=2, n_rows=3)
    # 3 small roof dormers on 1F Dining Hall hipped roof
    for dx in (-7.0, 0.0, 7.0):
        add_mansard_dormer(bm, dx, 29.00, 6.15, 1.35, 1.15, 2.40, normal_dir="+Y", style="triangular")
        add_mansard_dormer(bm, dx, 19.40, 6.15, 1.35, 1.15, 2.40, normal_dir="-Y", style="triangular")
    # Kitchen Annex (+Y/-X extension) service windows so rear brick walls are never blank
    for wx in (-14.2, -9.8, -5.4):
        add_facade_window(bm, wx, 36.50, 1.45, 3.65, 1.35, normal_dir="+Y", arched=True, n_cols=2, n_rows=3)
    add_facade_window(bm, -2.00, 33.60, 1.45, 3.65, 1.40, normal_dir="+X", arched=True, n_cols=2, n_rows=3)
    add_facade_window(bm, -17.60, 33.60, 1.45, 3.65, 1.40, normal_dir="-X", arched=True, n_cols=2, n_rows=3)

    # --- 7. ALL 3F MANSARD BAROQUE DORMERS & BULL'S-EYE OCULI (37, 39, 40) ---
    # 7a. Central Pavilion Front (-Y): 1 monumental 2-window Baroque dormer + 2 bull's-eye oculi
    add_mansard_dormer(
        bm, 0.0, -20.85, 11.80, 4.30, 2.75, 2.60,
        normal_dir="-Y", style="grand_baroque", n_windows=2, scroll_volutes=True,
    )
    for sx in (-1, 1):
        # Bull's-eye oculus flanking the grand dormer (Y follows ~68° Mansard slope at Z=15.05)
        # Slope at Z=15.05: t=(15.05-11.8)/5.3 = 0.613 -> Y = -21.25 + 2.15*0.613 = -19.93
        add_bullseye_oculus(bm, sx * 4.55, -20.00, 15.05, 0.56, normal_dir="-Y")
        # Small side-facing cheek dormer tucked on Central Mansard side slopes (37!)
        add_mansard_dormer(
            bm, sx * 7.45, -17.30, 11.80, 1.65, 2.05, 2.10,
            normal_dir=("+X" if sx > 0 else "-X"), style="triangular", n_windows=1,
        )

    # 7b. Left & Right Recessed 2-Bay Loggia Wings: 2 + 2 triangular dormers (-Y)
    for sx in (-1, 1):
        for dx in (sx * 10.00, sx * 14.00):
            add_mansard_dormer(
                bm, dx, -15.20, 10.70, 1.85, 2.25, 2.20,
                normal_dir="-Y", style="triangular", n_windows=1,
            )

    # 7c. NW & SW Corner Pavilions: 1 + 1 Grand Curved Fan-Shell Baroque Dormer (-Y)
    #     + 1 + 1 Curved Fan-Shell Side Dormer facing -X/+X (37, 39, 40!)
    for sx in (-1, 1):
        add_mansard_dormer(
            bm, sx * 19.65, -17.60, 10.70, 2.55, 2.45, 2.40,
            normal_dir="-Y", style="fan_shell", n_windows=1, scroll_volutes=True,
        )
        add_mansard_dormer(
            bm, sx * 22.80, -14.20, 10.70, 2.25, 2.35, 2.30,
            normal_dir=("+X" if sx > 0 else "-X"), style="fan_shell", n_windows=1, scroll_volutes=True,
        )

    # 7d. North (-X) & South (+X) Flanks: 6 + 6 Graduated Triangular Dormers (exact 39 rhythm!)
    flank_dormer_specs = [
        (-6.80, 2.55, 2.35),   # Widest 3-pane closest to NW/SW chimney
        (-2.20, 2.15, 2.25),
        (2.40, 2.05, 2.20),
        (7.00, 1.95, 2.15),
        (11.20, 1.75, 2.05),
        (14.80, 1.60, 2.00),   # Narrowest toward East rear
    ]
    for sx in (-1, 1):
        ndir = "+X" if sx > 0 else "-X"
        for dy, dw, dh in flank_dormer_specs:
            add_mansard_dormer(
                bm, sx * 22.80, dy, 10.70, dw, dh, 2.30,
                normal_dir=ndir, style="triangular", n_windows=1,
            )

    # 7e. East (+Y) U-Arm Mansard Ends: 2 + 2 Triangular Dormers facing +Y (#17, #18)
    for sx in (-1, 1):
        for dx in (sx * 13.40, sx * 19.00):
            add_mansard_dormer(
                bm, dx, 17.60, 10.70, 1.90, 2.20, 2.20,
                normal_dir="+Y", style="triangular", n_windows=1,
            )


# ==============================================================================
# ROUND 3: Meiji / German Renaissance Polish — Corner Quoins, Circular-Ring OOOOO
#          Frieze, Lacy Ring-and-Spear Iron Roof Cresting + Starburst Finials,
#          Central Flagpole + Olive-Gold Banner, and Separate Hotel_Perimeter_Gate
# ==============================================================================

def add_corner_quoins(bm, cx, cy, z0, z1, sx_dir, sy_dir, n_courses=10, mat_idx=MAT_STONE):
    """
    Alternating long-and-short rusticated cream-white stone corner quoins wrapping an exterior corner.
    sx_dir in (-1, +1): direction INTO the wall along X from corner (cx, cy)
    sy_dir in (-1, +1): direction INTO the wall along Y from corner (cx, cy)
    """
    h_total = z1 - z0
    step = h_total / n_courses
    qh = step * 0.56
    proud = 0.08
    for i in range(n_courses):
        zb = z0 + i * step
        lx = 0.72 if (i % 2 == 0) else 0.44
        ly = 0.44 if (i % 2 == 0) else 0.72
        # X-arm of quoin
        x0 = cx - sx_dir * proud
        x1 = cx + sx_dir * lx
        y0 = cy - sy_dir * proud
        y1 = cy + sy_dir * 0.24
        add_box(bm, min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1), zb, zb + qh, mat_idx)
        # Y-arm of quoin
        x2 = cx - sx_dir * proud
        x3 = cx + sx_dir * 0.24
        y2 = cy - sy_dir * proud
        y3 = cy + sy_dir * ly
        add_box(bm, min(x2, x3), max(x2, x3), min(y2, y3), max(y2, y3), zb, zb + qh, mat_idx)


def add_ring_frieze_panel(bm, x0, x1, y_face, z0, z1, normal_dir="-Y", n_rings=5):
    """Distinctive Taiwan Railway Hotel circular-ring 'OOOOO' frieze molding inside white entablature (37!)."""
    s = 1.0 if normal_dir == "+Y" else -1.0
    # Dark brick recessed backing panel proud of stone band
    y_back0 = y_face + s * 0.02
    y_back1 = y_face + s * 0.09
    add_box(bm, x0, x1, min(y_back0, y_back1), max(y_back0, y_back1), z0, z1, MAT_BRICK)
    # Cream-white circular rings (8-sided hollow rings) inside the panel
    span = x1 - x0
    r_out = min((z1 - z0) * 0.44, (span / max(1, n_rings)) * 0.42)
    r_in = r_out * 0.62
    zc = 0.5 * (z0 + z1)
    y_f = y_face + s * 0.07
    y_b = y_face + s * 0.14
    segs = 8
    for k in range(n_rings):
        xc = x0 + span * (k + 0.5) / n_rings
        for i in range(segs):
            a0 = 2.0 * math.pi * i / segs
            a1 = 2.0 * math.pi * (i + 1) / segs
            ca0, sa0 = math.cos(a0), math.sin(a0)
            ca1, sa1 = math.cos(a1), math.sin(a1)
            v0 = bm.verts.new((xc + r_in * ca0, y_f, zc + r_in * sa0))
            v1 = bm.verts.new((xc + r_in * ca1, y_f, zc + r_in * sa1))
            v2 = bm.verts.new((xc + r_out * ca1, y_f, zc + r_out * sa1))
            v3 = bm.verts.new((xc + r_out * ca0, y_f, zc + r_out * sa0))
            v4 = bm.verts.new((xc + r_in * ca0, y_b, zc + r_in * sa0))
            v5 = bm.verts.new((xc + r_in * ca1, y_b, zc + r_in * sa1))
            v6 = bm.verts.new((xc + r_out * ca1, y_b, zc + r_out * sa1))
            v7 = bm.verts.new((xc + r_out * ca0, y_b, zc + r_out * sa0))
            for q in ([v0, v1, v2, v3], [v5, v4, v7, v6], [v2, v6, v7, v3], [v0, v4, v5, v1]):
                f = bm.faces.new(q)
                f.material_index = MAT_STONE


def add_iron_cresting_run(bm, p0, p1, z0, h=0.88, add_corner_finials=False):
    """Lacy wrought-iron ring-and-spear French Mansard roof cresting (37, 39, 40!)."""
    x0, y0 = p0
    x1, y1 = p1
    dx, dy = x1 - x0, y1 - y0
    length = math.hypot(dx, dy)
    if length < 0.2:
        return
    ux, uy = dx / length, dy / length
    px, py = -uy * 0.03, ux * 0.03  # half thickness perpendicular

    def rail(zr, ht=0.05):
        v0 = bm.verts.new((x0 - px, y0 - py, zr))
        v1 = bm.verts.new((x1 - px, y1 - py, zr))
        v2 = bm.verts.new((x1 + px, y1 + py, zr))
        v3 = bm.verts.new((x0 + px, y0 + py, zr))
        u0 = bm.verts.new((x0 - px, y0 - py, zr + ht))
        u1 = bm.verts.new((x1 - px, y1 - py, zr + ht))
        u2 = bm.verts.new((x1 + px, y1 + py, zr + ht))
        u3 = bm.verts.new((x0 + px, y0 + py, zr + ht))
        for q in ([v0, v1, u1, u0], [v2, v3, u3, u2], [u0, u1, u2, u3], [v0, v3, v2, v1]):
            f = bm.faces.new(q)
            f.material_index = MAT_IRON

    # Bottom, mid, and top horizontal iron rails
    rail(z0 + 0.04, 0.05)
    rail(z0 + h * 0.56, 0.045)
    rail(z0 + h * 0.80, 0.045)

    # Rhythmic spear pickets & circular iron rings
    spacing = 0.42
    n = max(2, int(length / spacing))
    for i in range(n + 1):
        t = i / n
        cx = x0 + dx * t
        cy = y0 + dy * t
        # Vertical spear picket
        add_box(bm, cx - 0.025, cx + 0.025, cy - 0.025, cy + 0.025, z0, z0 + h * 0.92, MAT_IRON)
        # Spear tip finial
        add_cylinder(bm, cx, cy, z0 + h * 0.90, z0 + h * 1.08, 0.045, 0.005, segs=5, mat_idx=MAT_IRON)
        # Decorative ring diamond between pickets
        if i < n:
            mx = x0 + dx * (i + 0.5) / n
            my = y0 + dy * (i + 0.5) / n
            add_box(bm, mx - 0.05, mx + 0.05, my - 0.05, my + 0.05,
                    z0 + h * 0.24, z0 + h * 0.48, MAT_IRON)

    if add_corner_finials:
        for fx, fy in ((x0, y0), (x1, y1)):
            add_cylinder(bm, fx, fy, z0, z0 + h * 1.48, 0.06, 0.02, segs=6, mat_idx=MAT_IRON)
            add_sphere(bm, fx, fy, z0 + h * 1.42, 0.14, u_segs=6, v_segs=4, mat_idx=MAT_IRON)


def build_meiji_polish_r3(bm):
    # --- 1. Alternating Cream-White Rusticated Corner Quoins (9-10 courses, 37, 39, 40) ---
    # Central Pavilion front corners (X=±7.6, Y=-21.0, Z=1.20..10.60)
    add_corner_quoins(bm, -7.60, -21.00, 1.20, 5.30, +1, +1, n_courses=5)
    add_corner_quoins(bm, -7.60, -21.00, 5.75, 10.60, +1, +1, n_courses=6)
    add_corner_quoins(bm, +7.60, -21.00, 1.20, 5.30, -1, +1, n_courses=5)
    add_corner_quoins(bm, +7.60, -21.00, 5.75, 10.60, -1, +1, n_courses=6)
    # NW & SW Corner Pavilion front corners (X=±22.9 & ±16.4, Y=-17.7, Z=1.20..9.80)
    for sx in (-1, 1):
        add_corner_quoins(bm, sx * 22.90, -17.70, 1.20, 5.30, -sx, +1, n_courses=5)
        add_corner_quoins(bm, sx * 22.90, -17.70, 5.75, 9.80, -sx, +1, n_courses=5)
        add_corner_quoins(bm, sx * 16.40, -17.70, 1.20, 5.30, sx, +1, n_courses=5)
        add_corner_quoins(bm, sx * 16.40, -17.70, 5.75, 9.80, sx, +1, n_courses=5)
        # East U-arm outer & courtyard corners (Y=+17.7, X=±22.9 & ±9.8)
        add_corner_quoins(bm, sx * 22.90, 17.70, 1.20, 5.30, -sx, -1, n_courses=5)
        add_corner_quoins(bm, sx * 22.90, 17.70, 5.75, 9.80, -sx, -1, n_courses=5)
        add_corner_quoins(bm, sx * 9.80, 17.70, 1.20, 5.30, sx, -1, n_courses=5)
        add_corner_quoins(bm, sx * 9.80, 17.70, 5.75, 9.80, sx, -1, n_courses=5)

    # --- 2. Signature Circular-Ring 'OOOOO' Frieze Panels (37, 40!) ---
    # Central Pavilion entablature (Y=-21.25, Z=10.82..11.42): 3 rings left, 5 center, 3 right!
    add_ring_frieze_panel(bm, -2.35, 2.35, -21.25, 10.85, 11.42, normal_dir="-Y", n_rings=5)
    add_ring_frieze_panel(bm, -6.10, -3.55, -21.25, 10.85, 11.42, normal_dir="-Y", n_rings=3)
    add_ring_frieze_panel(bm, 3.55, 6.10, -21.25, 10.85, 11.42, normal_dir="-Y", n_rings=3)
    # NW & SW Corner Pavilions entablature (Y=-17.92, Z=10.00..10.42): 3 rings centered!
    for sx in (-1, 1):
        xc = sx * 19.65
        add_ring_frieze_panel(bm, xc - 1.35, xc + 1.35, -17.92, 10.00, 10.42, normal_dir="-Y", n_rings=3)
        # Recessed loggia wing entablatures (Y=-15.45, Z=10.02..10.38): 6 small rings per bay!
        for bx in (sx * 9.95, sx * 14.05):
            add_ring_frieze_panel(bm, bx - 1.55, bx + 1.55, -15.45, 10.02, 10.38, normal_dir="-Y", n_rings=6)
    # Porte-Cochère 2F parapet frieze rings flanking central pediment (Y=-25.95, Z=5.72..6.22)
    add_ring_frieze_panel(bm, -3.15, -1.75, -25.95, 5.72, 6.22, normal_dir="-Y", n_rings=3)
    add_ring_frieze_panel(bm, 1.75, 3.15, -25.95, 5.72, 6.22, normal_dir="-Y", n_rings=3)

    # --- 3. Ornate Wrought-Iron Ring-and-Spear Mansard Roof Cresting + Corner Finials (37, 39, 40) ---
    # Central Pavilion Mansard top deck (X -5.70..+5.70, Y -19.10..-3.90, Z=17.10)
    z_c = 17.10
    add_iron_cresting_run(bm, (-5.65, -19.05), (5.65, -19.05), z_c, h=0.95, add_corner_finials=True)
    add_iron_cresting_run(bm, (-5.65, -3.95), (5.65, -3.95), z_c, h=0.95, add_corner_finials=True)
    add_iron_cresting_run(bm, (-5.65, -19.05), (-5.65, -3.95), z_c, h=0.95, add_corner_finials=False)
    add_iron_cresting_run(bm, (5.65, -19.05), (5.65, -3.95), z_c, h=0.95, add_corner_finials=False)

    # Wing & Corner Pavilion Mansard decks (Z=14.80)
    z_w = 14.80
    for sx in (-1, 1):
        # Recessed loggia wing front cresting
        add_iron_cresting_run(bm, (sx * 7.80, -13.90), (sx * 16.50, -13.90), z_w, h=0.82, add_corner_finials=False)
        # NW/SW Corner Pavilion front cresting + starburst corner finials
        add_iron_cresting_run(bm, (sx * 17.75, -16.25), (sx * 21.45, -16.25), z_w, h=0.86, add_corner_finials=True)
        # Outer flank ridge cresting (full length Y=-16.25..+16.25)
        add_iron_cresting_run(bm, (sx * 21.45, -16.25), (sx * 21.45, 16.25), z_w, h=0.84, add_corner_finials=True)
        # East U-arm end cresting (Y=+16.25, X=±11.30..±21.45)
        add_iron_cresting_run(bm, (sx * 11.30, 16.25), (sx * 21.45, 16.25), z_w, h=0.84, add_corner_finials=True)
        # Courtyard inner U-arm ridge cresting (X=±11.30, Y=-3.50..+16.25)
        add_iron_cresting_run(bm, (sx * 11.30, -3.50), (sx * 11.30, 16.25), z_w, h=0.80, add_corner_finials=False)

    # --- 4. Tall Central Flagpole + Olive-Gold TAIWAN RAILWAY HOTEL Banner (36, 40!) ---
    fx, fy = 0.0, -12.50
    add_cylinder(bm, fx, fy, 17.05, 17.45, 0.24, 0.16, segs=10, mat_idx=MAT_STONE)
    add_cylinder(bm, fx, fy, 17.45, 24.45, 0.09, 0.04, segs=10, mat_idx=MAT_SASH_CREAM)
    add_sphere(bm, fx, fy, 24.55, 0.14, mat_idx=MAT_FLAG_OLIVE)
    # Gently waving olive-gold rectangular banner (2.7 m x 1.5 m)
    flag_segs = 8
    f_len = 2.75
    f_h = 1.55
    z_ft = 24.15
    z_fb = z_ft - f_h
    prev_b = None
    prev_t = None
    for i in range(flag_segs + 1):
        t = i / flag_segs
        px = fx + 0.08 + f_len * t
        py = fy + 0.22 * math.sin(t * math.pi * 1.6)
        pz_drop = -0.18 * (t ** 1.3)
        vb = bm.verts.new((px, py, z_fb + pz_drop))
        vt = bm.verts.new((px, py, z_ft + pz_drop))
        if prev_b is not None:
            f = bm.faces.new([prev_b, vb, vt, prev_t])
            f.material_index = MAT_FLAG_OLIVE
        prev_b, prev_t = vb, vt


def add_striped_gatepost(bm, cx, cy, w, h, lamp_style="sphere"):
    """Iconic red-and-white striped Meiji brick gatepost (#02, #07, #28, 36)."""
    hw = w * 0.5
    # Granite base plinth
    add_box(bm, cx - hw - 0.12, cx + hw + 0.12, cy - hw - 0.12, cy + hw + 0.12, 0.0, 0.58, MAT_STONE_DARK)
    # Brick shaft
    add_box(bm, cx - hw, cx + hw, cy - hw, cy + hw, 0.58, h - 0.35, MAT_BRICK)
    # Alternating cream-white stone horizontal bands
    zb = 0.95
    while zb < h - 0.55:
        add_box(bm, cx - hw - 0.04, cx + hw + 0.04, cy - hw - 0.04, cy + hw + 0.04, zb, zb + 0.22, MAT_STONE)
        zb += 0.56
    # Molded stone cornice cap
    add_box(bm, cx - hw - 0.14, cx + hw + 0.14, cy - hw - 0.14, cy + hw + 0.14, h - 0.35, h - 0.12, MAT_STONE)
    add_box(bm, cx - hw - 0.06, cx + hw + 0.06, cy - hw - 0.06, cy + hw + 0.06, h - 0.12, h, MAT_STONE)

    if lamp_style == "3globe":
        # Ornate 3-globe vintage street lamp (#02, #28)
        add_cylinder(bm, cx, cy, h, h + 1.15, 0.11, 0.06, segs=8, mat_idx=MAT_IRON)
        add_sphere(bm, cx, cy, h + 1.38, 0.25, mat_idx=MAT_LAMP_GLOW)
        # Left & right scrolled lamp arms + side globes
        for sa in (-1, 1):
            add_box(bm, cx + sa * 0.06, cx + sa * 0.58, cy - 0.04, cy + 0.04, h + 0.72, h + 0.80, MAT_IRON)
            add_cylinder(bm, cx + sa * 0.56, cy, h + 0.78, h + 0.95, 0.05, 0.04, segs=6, mat_idx=MAT_IRON)
            add_sphere(bm, cx + sa * 0.56, cy, h + 1.12, 0.20, mat_idx=MAT_LAMP_GLOW)
    elif lamp_style == "sphere":
        add_cylinder(bm, cx, cy, h, h + 0.22, 0.22, 0.16, segs=10, mat_idx=MAT_STONE)
        add_sphere(bm, cx, cy, h + 0.48, 0.30, mat_idx=MAT_STONE)


def add_boundary_wall_segment(bm, p0, p1):
    """Low red-brick & white-stone banded wall (Z=0..1.25) topped with wrought-iron railings (1.25..2.25)."""
    x0, y0 = p0
    x1, y1 = p1
    dx, dy = x1 - x0, y1 - y0
    length = math.hypot(dx, dy)
    if length < 0.2:
        return
    ux, uy = dx / length, dy / length
    px, py = -uy, ux

    def wall_strip(z0, z1, half_t, mat_idx):
        v0 = bm.verts.new((x0 - px * half_t, y0 - py * half_t, z0))
        v1 = bm.verts.new((x1 - px * half_t, y1 - py * half_t, z0))
        v2 = bm.verts.new((x1 + px * half_t, y1 + py * half_t, z0))
        v3 = bm.verts.new((x0 + px * half_t, y0 + py * half_t, z0))
        u0 = bm.verts.new((x0 - px * half_t, y0 - py * half_t, z1))
        u1 = bm.verts.new((x1 - px * half_t, y1 - py * half_t, z1))
        u2 = bm.verts.new((x1 + px * half_t, y1 + py * half_t, z1))
        u3 = bm.verts.new((x0 + px * half_t, y0 + py * half_t, z1))
        for q in ([v0, v1, u1, u0], [v2, v3, u3, u2], [u0, u1, u2, u3], [v0, v3, v2, v1]):
            f = bm.faces.new(q)
            f.material_index = mat_idx

    wall_strip(0.0, 0.35, 0.24, MAT_STONE_DARK)
    wall_strip(0.35, 1.12, 0.20, MAT_BRICK)
    wall_strip(1.12, 1.28, 0.25, MAT_STONE)
    # Iron railing top & bottom rails + vertical spears
    wall_strip(1.36, 1.42, 0.035, MAT_IRON)
    wall_strip(2.08, 2.14, 0.035, MAT_IRON)
    n_p = max(2, int(length / 0.26))
    for i in range(1, n_p):
        t = i / n_p
        rx = x0 + dx * t
        ry = y0 + dy * t
        add_box(bm, rx - 0.02, rx + 0.02, ry - 0.02, ry + 0.02, 1.28, 2.28, MAT_IRON)


def build_perimeter_gate_r3(bm):
    """Separate object Hotel_Perimeter_Gate: 4 striped gateposts, 3-globe lamps, iron gates, curved corner wall & postbox."""
    y_gate = -34.50
    # 1. Signature 4 red-and-white striped front gateposts
    for sx in (-1, 1):
        add_striped_gatepost(bm, sx * 3.80, y_gate, 1.05, 3.75, lamp_style="3globe")
        add_striped_gatepost(bm, sx * 9.60, y_gate, 0.92, 3.25, lamp_style="sphere")
        # Open wrought-iron double carriage gate leaf (pure iron grille, no brick base!)
        gx0, gy0 = sx * 3.25, y_gate + 0.15
        gx1, gy1 = sx * 1.45, y_gate + 2.35
        g_len = math.hypot(gx1 - gx0, gy1 - gy0)
        for zr in (0.20, 1.25, 2.25):
            n_r = 12
            for k in range(n_r):
                t0, t1 = k / n_r, (k + 1) / n_r
                ax, ay = gx0 + (gx1 - gx0) * t0, gy0 + (gy1 - gy0) * t0
                bx, by = gx0 + (gx1 - gx0) * t1, gy0 + (gy1 - gy0) * t1
                add_box(bm, min(ax, bx) - 0.03, max(ax, bx) + 0.03,
                        min(ay, by) - 0.03, max(ay, by) + 0.03, zr, zr + 0.06, MAT_IRON)
        n_sp = max(6, int(g_len / 0.22))
        for k in range(n_sp + 1):
            t = k / n_sp
            px_g = gx0 + (gx1 - gx0) * t
            py_g = gy0 + (gy1 - gy0) * t
            add_box(bm, px_g - 0.022, px_g + 0.022, py_g - 0.022, py_g + 0.022, 0.15, 2.48, MAT_IRON)
        # Side pedestrian iron grille between inner & outer gatepost (X=±4.35..±9.10)
        add_boundary_wall_segment(bm, (sx * 4.35, y_gate), (sx * 9.10, y_gate))

        # Front boundary wall from outer gatepost (X=±9.6) to curved corner start (X=±27.0)
        pier_xs = [sx * 15.40, sx * 21.20, sx * 27.00]
        prev_x = sx * 9.60
        for px in pier_xs:
            add_boundary_wall_segment(bm, (prev_x, y_gate), (px, y_gate))
            add_striped_gatepost(bm, px, y_gate, 0.72, 2.55, lamp_style="sphere")
            prev_x = px

        # Curved NW & SW street corner boundary wall (#07!) curving from (sx*27, -34.5) to (sx*31.5, -29.5)
        c_segs = 5
        cx_c, cy_c = sx * 27.0, -29.5
        rx_c, ry_c = 4.5, 5.0
        prev_pt = (sx * 27.0, y_gate)
        for ci in range(1, c_segs + 1):
            ang = -math.pi * 0.5 + (math.pi * 0.5) * (ci / c_segs)
            pt = (cx_c + sx * rx_c * math.cos(ang), cy_c + ry_c * math.sin(ang))
            add_boundary_wall_segment(bm, prev_pt, pt)
            prev_pt = pt
        add_striped_gatepost(bm, sx * 31.50, -29.50, 0.72, 2.55, lamp_style="sphere")

        # Side flank boundary wall returning along North (-X, Zhongxiao W. Rd) & South (+X)
        flank_ys = [-22.0, -14.5, -7.0, 0.5, 8.0, 15.5]
        prev_y = -29.50
        for fy in flank_ys:
            add_boundary_wall_segment(bm, (sx * 31.50, prev_y), (sx * 31.50, fy))
            add_striped_gatepost(bm, sx * 31.50, fy, 0.68, 2.45, lamp_style="sphere")
            prev_y = fy

    # Iconic Meiji Red Cylindrical Pillar Postbox outside North gatepost (#03, #30!)
    pb_x, pb_y = -5.45, y_gate - 1.15
    add_cylinder(bm, pb_x, pb_y, 0.0, 0.22, 0.30, 0.28, segs=12, mat_idx=MAT_STONE_DARK)
    add_cylinder(bm, pb_x, pb_y, 0.22, 1.32, 0.23, 0.23, segs=12, mat_idx=MAT_POSTBOX_RED)
    add_cylinder(bm, pb_x, pb_y, 1.32, 1.48, 0.27, 0.16, segs=12, mat_idx=MAT_POSTBOX_RED)
    add_sphere(bm, pb_x, pb_y, 1.52, 0.11, mat_idx=MAT_POSTBOX_RED)


def build_ground_and_driveway(bm):
    """Separate object Hotel_Garden_Ground: lawn, gravel forecourt, smooth curved carriage drive & courtyard."""
    # Extended presentation ground slab (Z=-0.20..0.0)
    add_box(bm, -48.0, 48.0, -46.0, 48.0, -0.20, 0.0, MAT_LAWN)
    # Gravel forecourt & street apron (Y=-46..-33.5)
    add_box(bm, -48.0, 48.0, -46.0, -33.5, -0.02, 0.02, MAT_GROUND_GRAVEL)
    # Courtyard paving (X -9.8..+9.8, Y -2.0..+17.7)
    add_box(bm, -9.85, 9.85, -2.05, 17.75, 0.0, 0.06, MAT_GROUND_GRAVEL)
    # Side paths around verandas & rear
    add_box(bm, -30.5, 30.5, -27.5, 39.0, 0.0, 0.03, MAT_GROUND_GRAVEL)
    # Front lawn islands inside curved driveway
    add_box(bm, -25.5, -8.5, -32.8, -28.0, 0.02, 0.07, MAT_LAWN)
    add_box(bm, 8.5, 25.5, -32.8, -28.0, 0.02, 0.07, MAT_LAWN)

    # Smooth continuous extruded curved white-stone carriage driveway & outer curb (38, 39, 40!)
    segs = 28
    for sx in (-1, 1):
        pts_in = []
        pts_out = []
        pts_curb_in = []
        pts_curb_out = []
        for i in range(segs + 1):
            t = i / segs
            x = sx * (3.40 + 20.50 * t)
            y_in = -25.80 - 3.60 * (t ** 1.35)
            y_out = y_in - 4.20
            pts_in.append((x, y_in))
            pts_out.append((x, y_out))
            pts_curb_in.append((x, y_out + 0.16))
            pts_curb_out.append((x, y_out - 0.20))

        for i in range(segs):
            # Roadway strip
            v0 = bm.verts.new((pts_in[i][0], pts_in[i][1], 0.05))
            v1 = bm.verts.new((pts_in[i + 1][0], pts_in[i + 1][1], 0.05))
            v2 = bm.verts.new((pts_out[i + 1][0], pts_out[i + 1][1], 0.05))
            v3 = bm.verts.new((pts_out[i][0], pts_out[i][1], 0.05))
            f = bm.faces.new([v0, v1, v2, v3] if sx > 0 else [v1, v0, v3, v2])
            f.material_index = MAT_STONE

            # Smooth extruded curved outer stone curb (no stair-stepping!)
            b0 = bm.verts.new((pts_curb_in[i][0], pts_curb_in[i][1], 0.03))
            b1 = bm.verts.new((pts_curb_in[i + 1][0], pts_curb_in[i + 1][1], 0.03))
            b2 = bm.verts.new((pts_curb_out[i + 1][0], pts_curb_out[i + 1][1], 0.03))
            b3 = bm.verts.new((pts_curb_out[i][0], pts_curb_out[i][1], 0.03))
            u0 = bm.verts.new((pts_curb_in[i][0], pts_curb_in[i][1], 0.44))
            u1 = bm.verts.new((pts_curb_in[i + 1][0], pts_curb_in[i + 1][1], 0.44))
            u2 = bm.verts.new((pts_curb_out[i + 1][0], pts_curb_out[i + 1][1], 0.44))
            u3 = bm.verts.new((pts_curb_out[i][0], pts_curb_out[i][1], 0.44))
            for q in ([u0, u1, u2, u3], [b0, b1, u1, u0], [b2, b3, u3, u2]):
                f = bm.faces.new(q if sx > 0 else list(reversed(q)))
                f.material_index = MAT_STONE
        # End volute/bollard caps at X=±23.9
        add_cylinder(bm, sx * 23.90, -33.60, 0.03, 0.55, 0.42, 0.36, segs=12, mat_idx=MAT_STONE)
        add_sphere(bm, sx * 23.90, -33.60, 0.68, 0.24, mat_idx=MAT_STONE)


# ==============================================================================
# MATERIALS & RENDERING (Workbench for R1-R3, Cycles 16 spp + Poly Haven PBR for R4)
# ==============================================================================

def _load_image_cached(rel_path, colorspace="sRGB"):
    abs_path = os.path.join(REPO_ROOT, rel_path)
    if not os.path.isfile(abs_path):
        return None
    key = (abs_path, colorspace)
    if key in _IMG_CACHE:
        return _IMG_CACHE[key]
    img = bpy.data.images.load(abs_path, check_existing=True)
    img.colorspace_settings.name = colorspace
    _IMG_CACHE[key] = img
    return img


def _build_pbr_nodes(mat, pbr_entry, tint_rgb, tint_fac=0.60, uv_scale=1.0,
                     rough_mult=1.0, metallic=0.0, normal_str=0.60,
                     blend_mode="MIX", hsv_sat=1.0, hsv_val=1.0):
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Metallic"].default_value = metallic

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (uv_scale, uv_scale, uv_scale)
    nt.links.new(tex_coord.outputs["UV"], mapping.inputs["Vector"])

    files = pbr_entry.get("files", {}) if pbr_entry else {}
    albedo_img = _load_image_cached(files["albedo"], "sRGB") if "albedo" in files else None
    if albedo_img:
        tex_alb = nt.nodes.new("ShaderNodeTexImage")
        tex_alb.image = albedo_img
        nt.links.new(mapping.outputs["Vector"], tex_alb.inputs["Vector"])

        hsv = nt.nodes.new("ShaderNodeHueSaturation")
        hsv.inputs["Saturation"].default_value = hsv_sat
        hsv.inputs["Value"].default_value = hsv_val
        nt.links.new(tex_alb.outputs["Color"], hsv.inputs["Color"])

        mix_c = nt.nodes.new("ShaderNodeMix")
        mix_c.data_type = "RGBA"
        mix_c.blend_type = blend_mode
        mix_c.inputs["Factor"].default_value = tint_fac
        mix_c.inputs["B"].default_value = (tint_rgb[0], tint_rgb[1], tint_rgb[2], 1.0)
        nt.links.new(hsv.outputs["Color"], mix_c.inputs["A"])

        ao_img = _load_image_cached(files["ao"], "Non-Color") if "ao" in files else None
        if ao_img:
            tex_ao = nt.nodes.new("ShaderNodeTexImage")
            tex_ao.image = ao_img
            nt.links.new(mapping.outputs["Vector"], tex_ao.inputs["Vector"])
            mix_ao = nt.nodes.new("ShaderNodeMix")
            mix_ao.data_type = "RGBA"
            mix_ao.blend_type = "MULTIPLY"
            mix_ao.inputs["Factor"].default_value = 0.48
            nt.links.new(mix_c.outputs["Result"], mix_ao.inputs["A"])
            nt.links.new(tex_ao.outputs["Color"], mix_ao.inputs["B"])
            nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])
        else:
            nt.links.new(mix_c.outputs["Result"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (tint_rgb[0], tint_rgb[1], tint_rgb[2], 1.0)

    rough_img = _load_image_cached(files["roughness"], "Non-Color") if "roughness" in files else None
    if rough_img:
        tex_r = nt.nodes.new("ShaderNodeTexImage")
        tex_r.image = rough_img
        nt.links.new(mapping.outputs["Vector"], tex_r.inputs["Vector"])
        math_r = nt.nodes.new("ShaderNodeMath")
        math_r.operation = "MULTIPLY"
        math_r.use_clamp = True
        math_r.inputs[1].default_value = rough_mult
        nt.links.new(tex_r.outputs["Color"], math_r.inputs[0])
        nt.links.new(math_r.outputs["Value"], bsdf.inputs["Roughness"])
    else:
        bsdf.inputs["Roughness"].default_value = min(1.0, max(0.05, 0.72 * rough_mult))

    norm_img = _load_image_cached(files["normal"], "Non-Color") if "normal" in files else None
    if norm_img and normal_str > 0.0:
        tex_n = nt.nodes.new("ShaderNodeTexImage")
        tex_n.image = norm_img
        nt.links.new(mapping.outputs["Vector"], tex_n.inputs["Vector"])
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = normal_str
        nt.links.new(tex_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])


def setup_materials(use_pbr=False):
    mats = []
    pbr_data = {}
    if use_pbr and os.path.isfile(PBR_MANIFEST):
        with open(PBR_MANIFEST, "r", encoding="utf-8") as f:
            pbr_data = json.load(f)

    # Calibrated 1938-1940 Linear RGB specs
    pbr_specs = {
        MAT_BRICK: ("red_brick", (0.44, 0.105, 0.060), 0.80, 1.45, 1.02, 0.0, 0.72, "MULTIPLY", 1.15, 0.65),
        MAT_STONE: ("washed_stucco", (0.64, 0.60, 0.51), 0.70, 0.90, 0.95, 0.0, 0.35, "MIX", 0.30, 0.88),
        MAT_STONE_DARK: ("gray_granite", (0.38, 0.36, 0.32), 0.65, 1.10, 1.02, 0.0, 0.45, "MIX", 0.25, 0.78),
        MAT_SLATE: ("black_slate", (0.14, 0.18, 0.21), 0.82, 2.20, 0.85, 0.10, 0.78, "MULTIPLY", 0.22, 0.42),
        MAT_DORMER_BRONZE: ("dark_wood", (0.16, 0.095, 0.060), 0.82, 1.40, 0.88, 0.08, 0.55, "MULTIPLY", 0.48, 0.40),
        MAT_IRON: (None, (0.026, 0.031, 0.036), 1.0, 1.0, 0.50, 0.75, 0.0, "MIX", 1.0, 1.0),
        MAT_SASH_CREAM: ("washed_stucco", (0.74, 0.70, 0.58), 0.78, 1.0, 0.80, 0.0, 0.18, "MIX", 0.22, 0.90),
        MAT_GLASS: (None, (0.016, 0.032, 0.048), 1.0, 1.0, 0.10, 0.0, 0.0, "MIX", 1.0, 1.0),
        MAT_FLAG_OLIVE: (None, (0.20, 0.26, 0.04), 1.0, 1.0, 0.85, 0.0, 0.0, "MIX", 1.0, 1.0),
        MAT_GROUND_GRAVEL: ("gray_granite", (0.34, 0.32, 0.28), 0.62, 0.45, 1.10, 0.0, 0.45, "MIX", 0.25, 0.80),
        MAT_LAWN: ("washed_stucco", (0.11, 0.18, 0.06), 0.85, 0.35, 1.15, 0.0, 0.40, "MIX", 0.50, 0.65),
        MAT_LAMP_GLOW: (None, (0.96, 0.92, 0.76), 1.0, 1.0, 0.22, 0.0, 0.0, "MIX", 1.0, 1.0),
        MAT_TERRACOTTA_FLOOR: ("red_brick", (0.38, 0.16, 0.09), 0.75, 1.20, 0.95, 0.0, 0.40, "MULTIPLY", 0.80, 0.70),
        MAT_POSTBOX_RED: (None, (0.45, 0.03, 0.02), 1.0, 1.0, 0.42, 0.15, 0.0, "MIX", 1.0, 1.0),
    }

    for idx, name in enumerate(MAT_NAMES):
        mat = bpy.data.materials.new(name=name)
        mat.diffuse_color = MAT_WORKBENCH_COLORS[idx]
        mat.use_nodes = True
        if use_pbr:
            pbr_key, rgb, tfac, uvs, rmult, met, nstr, bmode, hsat, hval = pbr_specs[idx]
            _build_pbr_nodes(
                mat,
                pbr_data.get(pbr_key) if pbr_key else None,
                rgb,
                tint_fac=tfac,
                uv_scale=uvs,
                rough_mult=rmult,
                metallic=met,
                normal_str=nstr,
                blend_mode=bmode,
                hsv_sat=hsat,
                hsv_val=hval,
            )
            bsdf = mat.node_tree.nodes.get("Principled BSDF")
            if bsdf and idx == MAT_LAMP_GLOW:
                bsdf.inputs["Emission Color"].default_value = (1.0, 0.92, 0.72, 1.0)
                bsdf.inputs["Emission Strength"].default_value = 1.4
            elif bsdf and idx == MAT_GLASS:
                bsdf.inputs["IOR"].default_value = 1.52
                bsdf.inputs["Specular IOR Level"].default_value = 0.85
        else:
            bsdf = mat.node_tree.nodes.get("Principled BSDF")
            if bsdf:
                bsdf.inputs["Base Color"].default_value = MAT_WORKBENCH_COLORS[idx]
                bsdf.inputs["Roughness"].default_value = 0.75
        mats.append(mat)
    return mats


def setup_workbench_render(scene):
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.studio_light = "Default"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = "BOTH"
    scene.display.shading.cavity_ridge_factor = 1.0
    scene.display.shading.cavity_valley_factor = 1.0
    scene.display.shading.show_shadows = True
    scene.display.shading.shadow_intensity = 0.45
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.world = bpy.data.worlds.new("WorkbenchWorld")
    scene.world.color = (0.76, 0.80, 0.86)


def setup_cycles_render(scene):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.05
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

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
    sky.sun_elevation = math.radians(38.0)
    sky.sun_rotation = math.radians(220.0)
    sky.air_density = 1.25
    sky.dust_density = 1.30
    bg.inputs["Strength"].default_value = 0.072
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = -0.18


def create_camera(name, loc, target, lens=35.0):
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens
    cam_data.clip_start = 0.2
    cam_data.clip_end = 600.0
    cam_obj = bpy.data.objects.new(name, cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    cam_obj.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return cam_obj


def render_4_views(scene, round_num):
    os.makedirs(OUT_DIR, exist_ok=True)
    views = [
        # 1. NW 3/4 Hero (matching 36 & 39!)
        (f"r{round_num}_01_nw_hero.png", (-58.0, -56.0, 15.0), (-4.0, -4.0, 7.8), 34.0),
        # 2. Direct West Front (matching 40!)
        (f"r{round_num}_02_west_front.png", (0.0, -82.0, 13.5), (0.0, -14.0, 9.8), 35.0),
        # 3. East Rear Open U-Courtyard + 1F Dining Hall
        (f"r{round_num}_03_east_rear_u.png", (44.0, 62.0, 26.0), (0.0, 12.0, 5.5), 32.0),
        # 4. High Aerial 3/4 Overview
        (f"r{round_num}_04_aerial.png", (-62.0, -64.0, 54.0), (0.0, 2.0, 5.0), 32.0),
    ]
    out_paths = []
    for fname, loc, tgt, lens in views:
        cam = create_camera(fname, loc, tgt, lens)
        scene.camera = cam
        out_p = os.path.join(OUT_DIR, fname)
        scene.render.filepath = out_p
        bpy.ops.render.render(write_still=True)
        out_paths.append(out_p)
    return out_paths


def finalize_mesh(bm, name, mats, collection):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    generate_box_uvs(bm, scale=0.25)
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    for m in mats:
        obj.data.materials.append(m)
    return obj


def main():
    args = parse_args()
    clear_scene()
    scene = bpy.context.scene
    mats = setup_materials(use_pbr=(args.round == 4))

    # 1. Main Hotel Object
    bm_hotel = bmesh.new()
    build_core_massing_r1(bm_hotel, round_num=args.round)
    if args.round >= 2:
        build_facades_and_carvings_r2(bm_hotel)
    if args.round >= 3:
        build_meiji_polish_r3(bm_hotel)
    finalize_mesh(bm_hotel, "Taiwan_Railway_Hotel", mats, scene.collection)

    # 2. Iconic Front 4-Pier Striped Gateposts & Boundary Wall (separate object)
    if args.round >= 3:
        bm_gate = bmesh.new()
        build_perimeter_gate_r3(bm_gate)
        finalize_mesh(bm_gate, "Hotel_Perimeter_Gate", mats, scene.collection)

    # 3. Ground & Curved Carriage Driveway (separate object)
    bm_ground = bmesh.new()
    build_ground_and_driveway(bm_ground)
    finalize_mesh(bm_ground, "Hotel_Garden_Ground", mats, scene.collection)

    if args.round == 4:
        setup_cycles_render(scene)
    else:
        setup_workbench_render(scene)

    if args.save_blend:
        os.makedirs(OUT_DIR, exist_ok=True)
        blend_p = os.path.join(OUT_DIR, f"railway_hotel_r{args.round}.blend")
        bpy.ops.wm.save_as_mainfile(filepath=blend_p)
        print(f"[SAVED] {blend_p}")

    render_4_views(scene, args.round)


if __name__ == "__main__":
    main()
