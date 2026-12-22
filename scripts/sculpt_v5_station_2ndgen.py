#!/usr/bin/env python3
"""
Taihoku_Station_2ndGen (第二代臺北車站 / 臺北停車場, 1901-1940)
Option B: Full ~80 m 1939 Station Complex (Stage 1 Sculptor: Rounds 1-4)

Coordinate System:
  South Front (站前廣場) = -Y
  North Rear (月台・鐵軌側) = +Y
  East (6-monitor Arrival Hall + Footbridge) = +X
  West (West 1F Annex) = -X
  Ground plane = Z = 0.0, core centered at X = 0, Y = 0.

Usage:
  /home/riverlupin/.local/bin/blender -b --threads 2 --python scripts/sculpt_v5_station_2ndgen.py -- --round 1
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
OUT_DIR = os.path.join(REPO_ROOT, "outbox/v5_run/station_2ndgen")
PBR_MANIFEST = os.path.join(REPO_ROOT, "assets_pbr/polyhaven/manifest.json")

# Material slot indices (consistent across all objects)
MAT_BRICK = 0
MAT_STONE = 1
MAT_STONE_WEATHERED = 2
MAT_ROOF_TILE = 3
MAT_IRON = 4
MAT_WOOD_DARK = 5
MAT_WOOD_CREAM = 6
MAT_GALV_ROOF = 7
MAT_GLASS = 8
MAT_GROUND_PLAZA = 9
MAT_BALLAST = 10
MAT_PLATFORM = 11
MAT_CLOCK_FACE = 12
MAT_LANTERN_GLOW = 13
MAT_SIGN_BOARD = 14
MAT_RAIL_STEEL = 15
MAT_SIGN_BUS = 16
MAT_SIGN_PLATFORM = 17

MAT_NAMES = [
    "RedBrick_1938",
    "WhiteStone_Trim",
    "Stone_Weathered",
    "KawaraTile_Dark",
    "WroughtIron_Dark",
    "Timber_Dark",
    "Timber_Cream",
    "Galvanized_Sheet",
    "Window_Glass",
    "Plaza_Paving",
    "Track_Ballast",
    "Platform_Concrete",
    "Clock_Face",
    "Lantern_Globe",
    "Sign_Board",
    "Rail_Steel",
    "Sign_Bus_1938",
    "Sign_Platform_Taihoku",
]

# Calibrated 1938 sRGB -> Linear palette (used for Workbench viewport & Cycles fallback/tint)
MAT_WORKBENCH_COLORS = {
    MAT_BRICK: (0.42, 0.12, 0.08, 1.0),
    MAT_STONE: (0.76, 0.72, 0.65, 1.0),
    MAT_STONE_WEATHERED: (0.62, 0.59, 0.53, 1.0),
    MAT_ROOF_TILE: (0.12, 0.13, 0.15, 1.0),
    MAT_IRON: (0.09, 0.10, 0.11, 1.0),
    MAT_WOOD_DARK: (0.16, 0.12, 0.10, 1.0),
    MAT_WOOD_CREAM: (0.72, 0.69, 0.62, 1.0),
    MAT_GALV_ROOF: (0.62, 0.65, 0.68, 1.0),
    MAT_GLASS: (0.10, 0.16, 0.22, 1.0),
    MAT_GROUND_PLAZA: (0.50, 0.48, 0.44, 1.0),
    MAT_BALLAST: (0.26, 0.24, 0.22, 1.0),
    MAT_PLATFORM: (0.44, 0.42, 0.39, 1.0),
    MAT_CLOCK_FACE: (0.94, 0.92, 0.87, 1.0),
    MAT_LANTERN_GLOW: (0.96, 0.92, 0.78, 1.0),
    MAT_SIGN_BOARD: (0.10, 0.11, 0.13, 1.0),
    MAT_RAIL_STEEL: (0.38, 0.36, 0.34, 1.0),
    MAT_SIGN_BUS: (0.10, 0.12, 0.15, 1.0),
    MAT_SIGN_PLATFORM: (0.88, 0.86, 0.80, 1.0),
}


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    parser = argparse.ArgumentParser()
    parser.add_argument("--round", type=int, default=5, choices=[1, 2, 3, 4, 5, 6, 7, 8, 9])
    parser.add_argument("--save-blend", action="store_true")
    parser.add_argument("--gate", action="store_true", help="Render 6-view Pre-Colab Gate + 2 closeups in Cycles")
    parser.add_argument("--export-final", action="store_true", help="Pack all textures and export final_station_2ndgen_packed.blend")
    return parser.parse_args(argv)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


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
        (0, 3, 2, 1),  # bottom
        (4, 5, 6, 7),  # top
        (0, 1, 5, 4),  # south (-Y)
        (2, 3, 7, 6),  # north (+Y)
        (0, 4, 7, 3),  # west (-X)
        (1, 2, 6, 5),  # east (+X)
    ]
    faces = []
    for fi in face_indices:
        f = bm.faces.new([verts[i] for i in fi])
        f.material_index = mat_idx
        faces.append(f)
    return faces


def add_hip_roof(bm, x0, x1, y0, y1, z_eave, rx0, rx1, ry, z_ridge, mat_idx=MAT_ROOF_TILE,
                 thickness=0.18, add_kawara_ribs=False, rib_spacing=0.32,
                 add_mune_ridges=False, skip_south_x=None, skip_north_x=None):
    """
    4-slope hipped roof (廡殿頂) with E-W ridge from (rx0, ry, z_ridge) to (rx1, ry, z_ridge).
    Optionally builds bold multi-layered stepped 棟瓦 ridge/hip rolls, 鬼瓦 end caps,
    and dense parallel 3D 棧瓦 pantile ribs (瓦隴) clipped cleanly to all 4 hip slopes!
    """
    # Eave fascia thickness base
    add_box(bm, x0, x1, y0, y1, z_eave - thickness, z_eave, mat_idx=mat_idx)
    v0 = bm.verts.new((x0, y0, z_eave))
    v1 = bm.verts.new((x1, y0, z_eave))
    v2 = bm.verts.new((x1, y1, z_eave))
    v3 = bm.verts.new((x0, y1, z_eave))
    r0 = bm.verts.new((rx0, ry, z_ridge))
    r1 = bm.verts.new((rx1, ry, z_ridge))
    faces = [
        bm.faces.new((v0, v1, r1, r0)),  # South slope
        bm.faces.new((v1, v2, r1)),      # East hip
        bm.faces.new((v2, v3, r0, r1)),  # North slope
        bm.faces.new((v3, v0, r0)),      # West hip
        bm.faces.new((v0, v3, v2, v1)),  # Bottom soffit
    ]
    for f in faces:
        f.material_index = mat_idx

    dz = z_ridge - z_eave

    if add_mune_ridges:
        # Bold multi-layered stepped 棟瓦 main ridge (2 stacked courses + cylindrical crown roll)
        add_box(bm, rx0 - 0.14, rx1 + 0.14, ry - 0.14, ry + 0.14, z_ridge - 0.04, z_ridge + 0.12, mat_idx=mat_idx)
        add_box(bm, rx0 - 0.12, rx1 + 0.12, ry - 0.10, ry + 0.10, z_ridge + 0.12, z_ridge + 0.21, mat_idx=mat_idx)
        add_beam(bm, (rx0 - 0.14, ry, z_ridge + 0.22), (rx1 + 0.14, ry, z_ridge + 0.22), radius=0.095, segs=8, mat_idx=mat_idx)
        # 鬼瓦 (Onigawara) sculpted ridge end caps at rx0 and rx1
        for rx_end in (rx0, rx1):
            add_box(bm, rx_end - 0.13, rx_end + 0.13, ry - 0.18, ry + 0.18, z_ridge + 0.02, z_ridge + 0.36, mat_idx=mat_idx)
            add_box(bm, rx_end - 0.10, rx_end + 0.10, ry - 0.22, ry + 0.22, z_ridge + 0.24, z_ridge + 0.38, mat_idx=mat_idx)
        # Bold 4 hip tile rolls (隅棟瓦) + corner 鬼瓦 finials at eaves
        for hx, hy, rx_h in ((x0, y0, rx0), (x1, y0, rx1), (x1, y1, rx1), (x0, y1, rx0)):
            add_beam(bm, (rx_h, ry, z_ridge + 0.10), (hx, hy, z_eave + 0.10), radius=0.115, segs=6, mat_idx=mat_idx)
            add_beam(bm, (rx_h, ry, z_ridge + 0.02), (hx, hy, z_eave + 0.02), radius=0.135, segs=6, mat_idx=mat_idx)
            # Corner 鬼瓦 end cap
            add_box(bm, hx - 0.14, hx + 0.14, hy - 0.14, hy + 0.14, z_eave + 0.02, z_eave + 0.28, mat_idx=mat_idx)

    if add_kawara_ribs and rib_spacing > 0.1:
        # 1. South & North slopes: strictly parallel North-South ribs clipped cleanly to hip lines
        x_cur = x0 + rib_spacing * 0.65
        while x_cur < x1 - rib_spacing * 0.5:
            if x_cur < rx0:
                t = (rx0 - x_cur) / max(0.01, (rx0 - x0))
            elif x_cur > rx1:
                t = (x_cur - rx1) / max(0.01, (x1 - rx1))
            else:
                t = 0.0
            y_top_s = ry - t * (ry - y0)
            y_top_n = ry + t * (y1 - ry)
            z_top = z_ridge - t * dz
            # South slope rib
            skip_s = (skip_south_x is not None and skip_south_x[0] <= x_cur <= skip_south_x[1])
            if not skip_s and (y_top_s - y0) > 0.35:
                add_beam(bm, (x_cur, y_top_s, z_top + 0.025), (x_cur, y0 + 0.04, z_eave + 0.025),
                         radius=0.034, segs=4, mat_idx=mat_idx)
            # North slope rib
            skip_n = (skip_north_x is not None and skip_north_x[0] <= x_cur <= skip_north_x[1])
            if not skip_n and (y1 - y_top_n) > 0.35:
                add_beam(bm, (x_cur, y_top_n, z_top + 0.025), (x_cur, y1 - 0.04, z_eave + 0.025),
                         radius=0.034, segs=4, mat_idx=mat_idx)
            x_cur += rib_spacing

        # 2. West & East hip triangles: strictly parallel East-West ribs clipped cleanly to hip lines
        y_cur = y0 + rib_spacing * 0.65
        while y_cur < y1 - rib_spacing * 0.5:
            if y_cur < ry:
                t = (ry - y_cur) / max(0.01, (ry - y0))
            else:
                t = (y_cur - ry) / max(0.01, (y1 - ry))
            z_top = z_ridge - t * dz
            # West hip triangle (if non-degenerate)
            if (rx0 - x0) > 0.4:
                x_top_w = rx0 - t * (rx0 - x0)
                if (x_top_w - x0) > 0.35:
                    add_beam(bm, (x_top_w, y_cur, z_top + 0.025), (x0 + 0.04, y_cur, z_eave + 0.025),
                             radius=0.034, segs=4, mat_idx=mat_idx)
            # East hip triangle (if non-degenerate)
            if (x1 - rx1) > 0.4:
                x_top_e = rx1 + t * (x1 - rx1)
                if (x1 - x_top_e) > 0.35:
                    add_beam(bm, (x_top_e, y_cur, z_top + 0.025), (x1 - 0.04, y_cur, z_eave + 0.025),
                             radius=0.034, segs=4, mat_idx=mat_idx)
            y_cur += rib_spacing

    return faces


def add_gable_roof(bm, x0, x1, y0, y1, z_eave, z_ridge, ridge_axis='X', mat_roof=MAT_ROOF_TILE, mat_gable=None, eave_thick=0.12):
    """Gabled roof running along X (gables at x0, x1) or Y (gables at y0, y1)."""
    if mat_gable is None:
        mat_gable = mat_roof
    if eave_thick > 0:
        add_box(bm, x0, x1, y0, y1, z_eave - eave_thick, z_eave, mat_idx=mat_roof)
    v0 = bm.verts.new((x0, y0, z_eave))
    v1 = bm.verts.new((x1, y0, z_eave))
    v2 = bm.verts.new((x1, y1, z_eave))
    v3 = bm.verts.new((x0, y1, z_eave))
    if ridge_axis == 'X':
        ym = 0.5 * (y0 + y1)
        r0 = bm.verts.new((x0, ym, z_ridge))
        r1 = bm.verts.new((x1, ym, z_ridge))
        f_s = bm.faces.new((v0, v1, r1, r0))
        f_n = bm.faces.new((v2, v3, r0, r1))
        f_w = bm.faces.new((v3, v0, r0))
        f_e = bm.faces.new((v1, v2, r1))
        f_b = bm.faces.new((v0, v3, v2, v1))
        for f in (f_s, f_n, f_b):
            f.material_index = mat_roof
        for f in (f_w, f_e):
            f.material_index = mat_gable
    else:
        xm = 0.5 * (x0 + x1)
        r0 = bm.verts.new((xm, y0, z_ridge))
        r1 = bm.verts.new((xm, y1, z_ridge))
        f_w = bm.faces.new((v3, v0, r0, r1))
        f_e = bm.faces.new((v1, v2, r1, r0))
        f_s = bm.faces.new((v0, v1, r0))
        f_n = bm.faces.new((v2, v3, r1))
        f_b = bm.faces.new((v0, v3, v2, v1))
        for f in (f_w, f_e, f_b):
            f.material_index = mat_roof
        for f in (f_s, f_n):
            f.material_index = mat_gable


def add_sloped_slab(bm, x0, x1, y0, y1, z_y0, z_y1, thickness=0.14, mat_idx=MAT_ROOF_TILE):
    """Sloped canopy roof sloping from (y0, z_y0) to (y1, z_y1)."""
    vb = [
        bm.verts.new((x0, y0, z_y0 - thickness)),
        bm.verts.new((x1, y0, z_y0 - thickness)),
        bm.verts.new((x1, y1, z_y1 - thickness)),
        bm.verts.new((x0, y1, z_y1 - thickness)),
    ]
    vt = [
        bm.verts.new((x0, y0, z_y0)),
        bm.verts.new((x1, y0, z_y0)),
        bm.verts.new((x1, y1, z_y1)),
        bm.verts.new((x0, y1, z_y1)),
    ]
    faces = [
        bm.faces.new((vb[0], vb[3], vb[2], vb[1])),
        bm.faces.new((vt[0], vt[1], vt[2], vt[3])),
        bm.faces.new((vb[0], vb[1], vt[1], vt[0])),
        bm.faces.new((vb[2], vb[3], vt[3], vt[2])),
        bm.faces.new((vb[0], vt[0], vt[3], vb[3])),
        bm.faces.new((vb[1], vb[2], vt[2], vt[1])),
    ]
    for f in faces:
        f.material_index = mat_idx


def add_sloped_slab_x(bm, x0, x1, y0, y1, z_x0, z_x1, thickness=0.14, mat_idx=MAT_ROOF_TILE):
    """Sloped roof sloping along X from (x0, z_x0) to (x1, z_x1)."""
    vb = [
        bm.verts.new((x0, y0, z_x0 - thickness)),
        bm.verts.new((x1, y0, z_x1 - thickness)),
        bm.verts.new((x1, y1, z_x1 - thickness)),
        bm.verts.new((x0, y1, z_x0 - thickness)),
    ]
    vt = [
        bm.verts.new((x0, y0, z_x0)),
        bm.verts.new((x1, y0, z_x1)),
        bm.verts.new((x1, y1, z_x1)),
        bm.verts.new((x0, y1, z_x0)),
    ]
    faces = [
        bm.faces.new((vb[0], vb[3], vb[2], vb[1])),
        bm.faces.new((vt[0], vt[1], vt[2], vt[3])),
        bm.faces.new((vb[0], vb[1], vt[1], vt[0])),
        bm.faces.new((vb[2], vb[3], vt[3], vt[2])),
        bm.faces.new((vb[0], vt[0], vt[3], vb[3])),
        bm.faces.new((vb[1], vb[2], vt[2], vt[1])),
    ]
    for f in faces:
        f.material_index = mat_idx


def add_beam(bm, p0, p1, radius=0.06, segs=6, mat_idx=MAT_WOOD_CREAM):
    """Cylindrical/prismatic strut from p0 to p1."""
    v0 = Vector(p0)
    v1 = Vector(p1)
    dv = v1 - v0
    length = dv.length
    if length < 1e-5:
        return
    z_axis = dv.normalized()
    up = Vector((0, 0, 1)) if abs(z_axis.z) < 0.95 else Vector((1, 0, 0))
    x_axis = up.cross(z_axis).normalized()
    y_axis = z_axis.cross(x_axis).normalized()
    ring0, ring1 = [], []
    for i in range(segs):
        ang = 2.0 * math.pi * i / segs
        off = (x_axis * math.cos(ang) + y_axis * math.sin(ang)) * radius
        ring0.append(bm.verts.new(v0 + off))
        ring1.append(bm.verts.new(v1 + off))
    for i in range(segs):
        j = (i + 1) % segs
        f = bm.faces.new((ring0[i], ring0[j], ring1[j], ring1[i]))
        f.material_index = mat_idx
    f0 = bm.faces.new(list(reversed(ring0)))
    f1 = bm.faces.new(ring1)
    f0.material_index = mat_idx
    f1.material_index = mat_idx


def add_cylinder_z(bm, cx, cy, z0, z1, radius, segs=12, mat_idx=MAT_WOOD_CREAM):
    add_beam(bm, (cx, cy, z0), (cx, cy, z1), radius=radius, segs=segs, mat_idx=mat_idx)


def add_cylinder_y(bm, cx, y0, y1, cz, radius, segs=20, mat_idx=MAT_CLOCK_FACE):
    add_beam(bm, (cx, y0, cz), (cx, y1, cz), radius=radius, segs=segs, mat_idx=mat_idx)


def add_arch_opening_y(bm, cx, y_face, z_sill, z_spring, z_crown, width, depth, normal_dir=-1,
                       mat_frame=MAT_WOOD_CREAM, mat_glass=MAT_GLASS, mat_stone=MAT_STONE,
                       mat_brick=MAT_BRICK, fanlight=False, voussoirs=True, segs=12):
    """
    Carve/project a detailed arched window recessed against a wall facing +/-Y (normal_dir = -1 for South, +1 for North).
    Uses proud surround + deep recessed glass plane so zero Z-fighting occurs.
    """
    hw = width * 0.5
    d = normal_dir  # outward normal sign along Y
    y_out = y_face + d * 0.095
    y_glass = y_face + d * 0.040
    y_mull = y_face + d * 0.072

    # Sill projecting outward
    add_box(bm, cx - hw - 0.14, cx + hw + 0.14, y_face, y_face + d * 0.18, z_sill - 0.14, z_sill, mat_idx=mat_stone)

    # Dark recessed glass backing (rectangular lower + arched upper polygon)
    add_box(bm, cx - hw + 0.04, cx + hw - 0.04, y_face - d * 0.02, y_glass, z_sill, z_spring, mat_idx=mat_glass)
    # Arch glass fan
    arch_h = max(0.05, z_crown - z_spring)
    center_v = bm.verts.new((cx, y_glass, z_spring))
    ring_v = []
    for i in range(segs + 1):
        ang = math.pi * i / segs
        px = cx + hw * math.cos(ang) * 0.96
        pz = z_spring + arch_h * math.sin(ang) * 0.96
        ring_v.append(bm.verts.new((px, y_glass, pz)))
    for i in range(segs):
        verts = (center_v, ring_v[i], ring_v[i + 1]) if d < 0 else (center_v, ring_v[i + 1], ring_v[i])
        f = bm.faces.new(verts)
        f.material_index = mat_glass

    # Outer timber jambs
    add_box(bm, cx - hw, cx - hw + 0.09, y_face, y_out, z_sill, z_spring, mat_idx=mat_frame)
    add_box(bm, cx + hw - 0.09, cx + hw, y_face, y_out, z_sill, z_spring, mat_idx=mat_frame)
    # Transom bar at springing line
    add_box(bm, cx - hw + 0.04, cx + hw - 0.04, y_face, y_mull + d * 0.02, z_spring - 0.05, z_spring + 0.05, mat_idx=mat_frame)
    # Center vertical mullion + horizontal muntins
    add_box(bm, cx - 0.035, cx + 0.035, y_face, y_mull, z_sill, z_spring, mat_idx=mat_frame)
    mid_z = 0.5 * (z_sill + z_spring)
    add_box(bm, cx - hw + 0.04, cx + hw - 0.04, y_face, y_mull, mid_z - 0.025, mid_z + 0.025, mat_idx=mat_frame)
    if width > 1.5:
        for sx in (-0.5 * hw, 0.5 * hw):
            add_box(bm, cx + sx - 0.025, cx + sx + 0.025, y_face, y_mull, z_sill, z_spring, mat_idx=mat_frame)

    # Radial fanlight mullions in semicircle
    if fanlight:
        for k in (1, 2, 3):
            ang = math.pi * k / 4.0
            px = cx + (hw - 0.06) * math.cos(ang)
            pz = z_spring + (arch_h - 0.06) * math.sin(ang)
            add_beam(bm, (cx, y_mull, z_spring), (px, y_mull, pz), radius=0.028, segs=6, mat_idx=mat_frame)
        # Inner semicircular sub-ring
        for i in range(segs):
            a0 = math.pi * i / segs
            a1 = math.pi * (i + 1) / segs
            p0 = (cx + hw * 0.45 * math.cos(a0), y_mull, z_spring + arch_h * 0.45 * math.sin(a0))
            p1 = (cx + hw * 0.45 * math.cos(a1), y_mull, z_spring + arch_h * 0.45 * math.sin(a1))
            add_beam(bm, p0, p1, radius=0.022, segs=6, mat_idx=mat_frame)

    # Alternating brick/stone arch voussoirs around the arch curve
    if voussoirs:
        n_v = 9 if width > 1.8 else 7
        for i in range(n_v):
            a0 = math.pi * i / n_v
            a1 = math.pi * (i + 1) / n_v
            am = 0.5 * (a0 + a1)
            is_key = (i == n_v // 2)
            v_mat = mat_stone if (i % 2 == 0 or is_key) else mat_brick
            r_in_x, r_in_z = hw, arch_h
            r_out_x = hw + (0.34 if is_key else 0.24)
            r_out_z = arch_h + (0.34 if is_key else 0.24)
            y_v = y_face + d * (0.14 if is_key else 0.10)
            p_in0 = (cx + r_in_x * math.cos(a0), z_spring + r_in_z * math.sin(a0))
            p_in1 = (cx + r_in_x * math.cos(a1), z_spring + r_in_z * math.sin(a1))
            p_out0 = (cx + r_out_x * math.cos(a0), z_spring + r_out_z * math.sin(a0))
            p_out1 = (cx + r_out_x * math.cos(a1), z_spring + r_out_z * math.sin(a1))
            # Build 3D voussoir wedge
            vb = [
                bm.verts.new((p_in0[0], y_face, p_in0[1])),
                bm.verts.new((p_out0[0], y_face, p_out0[1])),
                bm.verts.new((p_out1[0], y_face, p_out1[1])),
                bm.verts.new((p_in1[0], y_face, p_in1[1])),
            ]
            vf = [
                bm.verts.new((p_in0[0], y_v, p_in0[1])),
                bm.verts.new((p_out0[0], y_v, p_out0[1])),
                bm.verts.new((p_out1[0], y_v, p_out1[1])),
                bm.verts.new((p_in1[0], y_v, p_in1[1])),
            ]
            for quad in (
                (vf[0], vf[1], vf[2], vf[3]),
                (vb[0], vb[3], vb[2], vb[1]),
                (vb[0], vf[0], vf[3], vb[3]),
                (vb[1], vb[2], vf[2], vf[1]),
                (vb[0], vb[1], vf[1], vf[0]),
                (vb[3], vf[3], vf[2], vb[2]),
            ):
                f = bm.faces.new(quad)
                f.material_index = v_mat


def add_arch_opening_x(bm, x_face, cy, z_sill, z_spring, z_crown, width, normal_dir=1,
                       mat_frame=MAT_WOOD_CREAM, mat_glass=MAT_GLASS, mat_stone=MAT_STONE,
                       mat_brick=MAT_BRICK, segs=10):
    """Arched window on an East (+1) or West (-1) facing wall."""
    hw = width * 0.5
    d = normal_dir
    x_out = x_face + d * 0.08
    x_glass = x_face + d * 0.02
    x_mull = x_face + d * 0.055

    add_box(bm, x_face, x_face + d * 0.16, cy - hw - 0.12, cy + hw + 0.12, z_sill - 0.13, z_sill, mat_idx=mat_stone)
    add_box(bm, x_face - d * 0.02, x_glass, cy - hw + 0.04, cy + hw - 0.04, z_sill, z_spring, mat_idx=mat_glass)
    arch_h = max(0.05, z_crown - z_spring)
    center_v = bm.verts.new((x_glass, cy, z_spring))
    ring_v = []
    for i in range(segs + 1):
        ang = math.pi * i / segs
        py = cy + hw * math.cos(ang) * 0.96
        pz = z_spring + arch_h * math.sin(ang) * 0.96
        ring_v.append(bm.verts.new((x_glass, py, pz)))
    for i in range(segs):
        verts = (center_v, ring_v[i], ring_v[i + 1]) if d > 0 else (center_v, ring_v[i + 1], ring_v[i])
        f = bm.faces.new(verts)
        f.material_index = mat_glass

    add_box(bm, x_face, x_out, cy - hw, cy - hw + 0.08, z_sill, z_spring, mat_idx=mat_frame)
    add_box(bm, x_face, x_out, cy + hw - 0.08, cy + hw, z_sill, z_spring, mat_idx=mat_frame)
    add_box(bm, x_face, x_mull + d * 0.02, cy - hw + 0.04, cy + hw - 0.04, z_spring - 0.04, z_spring + 0.04, mat_idx=mat_frame)
    add_box(bm, x_face, x_mull, cy - 0.03, cy + 0.03, z_sill, z_spring, mat_idx=mat_frame)
    mid_z = 0.5 * (z_sill + z_spring)
    add_box(bm, x_face, x_mull, cy - hw + 0.04, cy + hw - 0.04, mid_z - 0.025, mid_z + 0.025, mat_idx=mat_frame)

    # Simple stone/brick arch lintel voussoirs
    n_v = 7
    for i in range(n_v):
        a0 = math.pi * i / n_v
        a1 = math.pi * (i + 1) / n_v
        is_key = (i == n_v // 2)
        v_mat = mat_stone if (i % 2 == 0 or is_key) else mat_brick
        r_out_y = hw + (0.28 if is_key else 0.20)
        r_out_z = arch_h + (0.28 if is_key else 0.20)
        x_v = x_face + d * (0.12 if is_key else 0.08)
        p_in0 = (cy + hw * math.cos(a0), z_spring + arch_h * math.sin(a0))
        p_in1 = (cy + hw * math.cos(a1), z_spring + arch_h * math.sin(a1))
        p_out0 = (cy + r_out_y * math.cos(a0), z_spring + r_out_z * math.sin(a0))
        p_out1 = (cy + r_out_y * math.cos(a1), z_spring + r_out_z * math.sin(a1))
        vb = [bm.verts.new((x_face, p[0], p[1])) for p in (p_in0, p_out0, p_out1, p_in1)]
        vf = [bm.verts.new((x_v, p[0], p[1])) for p in (p_in0, p_out0, p_out1, p_in1)]
        for quad in (
            (vf[0], vf[1], vf[2], vf[3]),
            (vb[0], vb[3], vb[2], vb[1]),
            (vb[0], vf[0], vf[3], vb[3]),
            (vb[1], vb[2], vf[2], vf[1]),
            (vb[0], vb[1], vf[1], vf[0]),
            (vb[3], vf[3], vf[2], vb[2]),
        ):
            f = bm.faces.new(quad)
            f.material_index = v_mat


def add_true_arch_spandrel_y(bm, cx, y0, y1, z_spring, z_top, span, rise, mat_idx=MAT_BRICK, segs=12):
    """Build real solid arch spandrel wall above an open passage (e.g. Porte-cochère South arch)."""
    hw = span * 0.5
    for i in range(segs):
        a0 = math.pi * i / segs
        a1 = math.pi * (i + 1) / segs
        x0 = cx + hw * math.cos(a0)
        x1 = cx + hw * math.cos(a1)
        za0 = z_spring + rise * math.sin(a0)
        za1 = z_spring + rise * math.sin(a1)
        # Spandrel trapezoid from arch curve up to z_top
        v_s = [
            bm.verts.new((x0, y0, za0)),
            bm.verts.new((x1, y0, za1)),
            bm.verts.new((x1, y0, z_top)),
            bm.verts.new((x0, y0, z_top)),
        ]
        v_n = [
            bm.verts.new((x0, y1, za0)),
            bm.verts.new((x1, y1, za1)),
            bm.verts.new((x1, y1, z_top)),
            bm.verts.new((x0, y1, z_top)),
        ]
        for quad in (
            (v_s[0], v_s[1], v_s[2], v_s[3]),
            (v_n[0], v_n[3], v_n[2], v_n[1]),
            (v_s[0], v_n[0], v_n[1], v_s[1]),  # arch soffit
            (v_s[2], v_n[2], v_n[3], v_s[3]),  # top
        ):
            f = bm.faces.new(quad)
            f.material_index = mat_idx


def add_true_arch_spandrel_x(bm, x0, x1, cy, z_spring, z_top, span, rise, mat_idx=MAT_BRICK, segs=10):
    """Build real solid arch spandrel wall above an open passage along E/W face."""
    hw = span * 0.5
    for i in range(segs):
        a0 = math.pi * i / segs
        a1 = math.pi * (i + 1) / segs
        y0 = cy + hw * math.cos(a0)
        y1 = cy + hw * math.cos(a1)
        za0 = z_spring + rise * math.sin(a0)
        za1 = z_spring + rise * math.sin(a1)
        v_w = [
            bm.verts.new((x0, y0, za0)),
            bm.verts.new((x0, y1, za1)),
            bm.verts.new((x0, y1, z_top)),
            bm.verts.new((x0, y0, z_top)),
        ]
        v_e = [
            bm.verts.new((x1, y0, za0)),
            bm.verts.new((x1, y1, za1)),
            bm.verts.new((x1, y1, z_top)),
            bm.verts.new((x1, y0, z_top)),
        ]
        for quad in (
            (v_w[0], v_w[1], v_w[2], v_w[3]),
            (v_e[0], v_e[3], v_e[2], v_e[1]),
            (v_w[0], v_e[0], v_e[1], v_w[1]),  # arch soffit
            (v_w[2], v_e[2], v_e[3], v_w[3]),
        ):
            f = bm.faces.new(quad)
            f.material_index = mat_idx


def add_balustrade_run_x(bm, x0, x1, y_center, z_base, height=0.85, n_balusters=10, mat_idx=MAT_STONE_WEATHERED):
    """Classical stone balustrade running along X."""
    add_box(bm, x0, x1, y_center - 0.14, y_center + 0.14, z_base, z_base + 0.14, mat_idx=mat_idx)
    add_box(bm, x0, x1, y_center - 0.16, y_center + 0.16, z_base + height - 0.13, z_base + height, mat_idx=mat_idx)
    span = x1 - x0
    for i in range(n_balusters):
        bx = x0 + span * (i + 0.5) / n_balusters
        add_box(bm, bx - 0.055, bx + 0.055, y_center - 0.06, y_center + 0.06, z_base + 0.14, z_base + height - 0.13, mat_idx=mat_idx)
        add_box(bm, bx - 0.075, bx + 0.075, y_center - 0.075, y_center + 0.075, z_base + 0.34, z_base + 0.52, mat_idx=mat_idx)


def add_balustrade_run_y(bm, x_center, y0, y1, z_base, height=0.85, n_balusters=10, mat_idx=MAT_STONE_WEATHERED):
    """Classical stone balustrade running along Y."""
    add_box(bm, x_center - 0.14, x_center + 0.14, y0, y1, z_base, z_base + 0.14, mat_idx=mat_idx)
    add_box(bm, x_center - 0.16, x_center + 0.16, y0, y1, z_base + height - 0.13, z_base + height, mat_idx=mat_idx)
    span = y1 - y0
    for i in range(n_balusters):
        by = y0 + span * (i + 0.5) / n_balusters
        add_box(bm, x_center - 0.06, x_center + 0.06, by - 0.055, by + 0.055, z_base + 0.14, z_base + height - 0.13, mat_idx=mat_idx)
        add_box(bm, x_center - 0.075, x_center + 0.075, by - 0.075, by + 0.075, z_base + 0.34, z_base + 0.52, mat_idx=mat_idx)


def add_dormer_y(bm, cx, y_front, z_base, width=2.3, height=1.18, depth=2.8, facing=-1, louvered=True):
    """Substantial dark-roofed Meiji gable dormer facing -Y (South) or +Y (North) matching 01 & 21."""
    hw = width * 0.5
    y_back = y_front - facing * depth
    y0, y1 = min(y_front, y_back), max(y_front, y_back)
    # Main dormer cheek box (brick/stone base with dark timber/stone pilasters)
    add_box(bm, cx - hw, cx + hw, y0, y1, z_base - 0.45, z_base + height, mat_idx=MAT_STONE_WEATHERED)
    # Flanking front pilasters
    add_box(bm, cx - hw - 0.04, cx - hw + 0.22, y_front - facing * 0.08, y_front + facing * 0.06, z_base, z_base + height, mat_idx=MAT_STONE)
    add_box(bm, cx + hw - 0.22, cx + hw + 0.04, y_front - facing * 0.08, y_front + facing * 0.06, z_base, z_base + height, mat_idx=MAT_STONE)
    # Molded stone cornice beneath dark gable roof
    add_box(bm, cx - hw - 0.14, cx + hw + 0.14, y0 - 0.06, y1 + 0.06, z_base + height - 0.12, z_base + height, mat_idx=MAT_STONE)
    # Recessed dark louvered/framed panel on front face
    y_p = y_front + facing * 0.025
    add_box(bm, cx - hw + 0.24, cx + hw - 0.24, y_front - facing * 0.015, y_p, z_base + 0.14, z_base + height - 0.15, mat_idx=MAT_SIGN_BOARD)
    if louvered:
        for k in range(5):
            lz = z_base + 0.20 + k * ((height - 0.40) / 5.0)
            add_box(bm, cx - hw + 0.27, cx + hw - 0.27, y_front, y_front + facing * 0.055, lz, lz + 0.036, mat_idx=MAT_WOOD_DARK)
    # Dark tiled overhanging gable roof + dark tympanum + bold ridge roll (matches 21!)
    z_apex = z_base + height + 0.72
    add_gable_roof(bm, cx - hw - 0.22, cx + hw + 0.22, y0 - 0.18, y1 + 0.18, z_base + height, z_apex,
                   ridge_axis='Y', mat_roof=MAT_ROOF_TILE, mat_gable=MAT_ROOF_TILE, eave_thick=0.09)
    # Dark overhanging gable raking bargeboards + ridge tile roll
    add_beam(bm, (cx, y0 - 0.20, z_apex + 0.04), (cx, y1 + 0.20, z_apex + 0.04), radius=0.075, segs=6, mat_idx=MAT_ROOF_TILE)
    add_beam(bm, (cx - hw - 0.24, y_front + facing * 0.18, z_base + height - 0.02), (cx, y_front + facing * 0.18, z_apex + 0.02), radius=0.065, segs=6, mat_idx=MAT_ROOF_TILE)
    add_beam(bm, (cx + hw + 0.24, y_front + facing * 0.18, z_base + height - 0.02), (cx, y_front + facing * 0.18, z_apex + 0.02), radius=0.065, segs=6, mat_idx=MAT_ROOF_TILE)


def add_dormer_x(bm, x_front, cy, z_base, width=2.2, height=1.12, depth=2.6, facing=1, louvered=True):
    """Substantial dark-roofed Meiji gable dormer facing +X (East) or -X (West) matching 21."""
    hw = width * 0.5
    x_back = x_front - facing * depth
    x0, x1 = min(x_front, x_back), max(x_front, x_back)
    add_box(bm, x0, x1, cy - hw, cy + hw, z_base - 0.45, z_base + height, mat_idx=MAT_STONE_WEATHERED)
    add_box(bm, x_front - facing * 0.08, x_front + facing * 0.06, cy - hw - 0.04, cy - hw + 0.22, z_base, z_base + height, mat_idx=MAT_STONE)
    add_box(bm, x_front - facing * 0.08, x_front + facing * 0.06, cy + hw - 0.22, cy + hw + 0.04, z_base, z_base + height, mat_idx=MAT_STONE)
    add_box(bm, x0 - 0.06, x1 + 0.06, cy - hw - 0.14, cy + hw + 0.14, z_base + height - 0.12, z_base + height, mat_idx=MAT_STONE)
    x_p = x_front + facing * 0.025
    add_box(bm, x_front - facing * 0.015, x_p, cy - hw + 0.24, cy + hw - 0.24, z_base + 0.14, z_base + height - 0.15, mat_idx=MAT_SIGN_BOARD)
    if louvered:
        for k in range(5):
            lz = z_base + 0.20 + k * ((height - 0.40) / 5.0)
            add_box(bm, x_front, x_front + facing * 0.055, cy - hw + 0.27, cy + hw - 0.27, lz, lz + 0.036, mat_idx=MAT_WOOD_DARK)
    z_apex = z_base + height + 0.68
    add_gable_roof(bm, x0 - 0.18, x1 + 0.18, cy - hw - 0.22, cy + hw + 0.22, z_base + height, z_apex,
                   ridge_axis='X', mat_roof=MAT_ROOF_TILE, mat_gable=MAT_ROOF_TILE, eave_thick=0.09)
    add_beam(bm, (x0 - 0.20, cy, z_apex + 0.04), (x1 + 0.20, cy, z_apex + 0.04), radius=0.075, segs=6, mat_idx=MAT_ROOF_TILE)
    add_beam(bm, (x_front + facing * 0.18, cy - hw - 0.24, z_base + height - 0.02), (x_front + facing * 0.18, cy, z_apex + 0.02), radius=0.065, segs=6, mat_idx=MAT_ROOF_TILE)
    add_beam(bm, (x_front + facing * 0.18, cy + hw + 0.24, z_base + height - 0.02), (x_front + facing * 0.18, cy, z_apex + 0.02), radius=0.065, segs=6, mat_idx=MAT_ROOF_TILE)


def add_side_cupola(bm, cx, cy, z_base):
    """Graceful concave swept pyramidal spire cupola (起翹四角攢尖頂 小方亭通氣塔) on East/West 2F hip slopes (21, 16, 03)."""
    # Deeply rooted dark louvered square shaft
    add_box(bm, cx - 0.60, cx + 0.60, cy - 0.60, cy + 0.60, z_base - 0.95, z_base + 0.68, mat_idx=MAT_WOOD_DARK)
    # Recessed dark louver panels on all 4 faces
    add_box(bm, cx - 0.63, cx + 0.63, cy - 0.44, cy + 0.44, z_base + 0.08, z_base + 0.56, mat_idx=MAT_SIGN_BOARD)
    add_box(bm, cx - 0.44, cx + 0.44, cy - 0.63, cy + 0.63, z_base + 0.08, z_base + 0.56, mat_idx=MAT_SIGN_BOARD)
    # Subtle corner trim posts & eave cornice
    for dx in (-0.56, 0.56):
        for dy in (-0.56, 0.56):
            add_box(bm, cx + dx - 0.07, cx + dx + 0.07, cy + dy - 0.07, cy + dy + 0.07, z_base - 0.10, z_base + 0.72, mat_idx=MAT_WOOD_DARK)
    # 3-tier concave swooping flared pyramidal spire cap (起翹四角攢尖頂)
    # Tier 1: wide flared eaves
    add_hip_roof(bm, cx - 1.02, cx + 1.02, cy - 1.02, cy + 1.02, z_base + 0.72, cx - 0.52, cx + 0.52, cy, z_base + 1.04, mat_idx=MAT_ROOF_TILE, thickness=0.07)
    # Tier 2: steeper concave mid-sweep
    add_hip_roof(bm, cx - 0.54, cx + 0.54, cy - 0.54, cy + 0.54, z_base + 1.03, cx - 0.18, cx + 0.18, cy, z_base + 1.48, mat_idx=MAT_ROOF_TILE, thickness=0.04)
    # Tier 3: sharp concave spire peak
    add_hip_roof(bm, cx - 0.20, cx + 0.20, cy - 0.20, cy + 0.20, z_base + 1.46, cx - 0.015, cx + 0.015, cy, z_base + 2.02, mat_idx=MAT_ROOF_TILE, thickness=0.02)
    # Upturned hip corner ribs + slender needle finial
    for sx in (-1, 1):
        for sy in (-1, 1):
            add_beam(bm, (cx + sx * 0.52, cy + sy * 0.52, z_base + 1.05), (cx + sx * 1.04, cy + sy * 1.04, z_base + 0.76), radius=0.032, segs=5, mat_idx=MAT_ROOF_TILE)
            add_beam(bm, (cx + sx * 0.18, cy + sy * 0.18, z_base + 1.49), (cx + sx * 0.52, cy + sy * 0.52, z_base + 1.05), radius=0.028, segs=5, mat_idx=MAT_ROOF_TILE)
    add_cylinder_z(bm, cx, cy, z_base + 1.98, z_base + 2.48, 0.028, segs=8, mat_idx=MAT_IRON)


def build_core_massing_r1(bm, round_num=1):
    """Full Option B macro massing (Round 1) + refined roofs/monitors/veranda wrap (Round 2+)."""
    # ------------------------------------------------------------------
    # 0. Ground Plaza, Rail Yard Ballast & Platforms (Extended Horizon — zero void!)
    # ------------------------------------------------------------------
    add_box(bm, -165.0, 185.0, -130.0, 6.5, -0.25, 0.0, mat_idx=MAT_GROUND_PLAZA)
    add_box(bm, -165.0, 185.0, 6.5, 150.0, -0.25, 0.02, mat_idx=MAT_BALLAST)
    # Subtle station-plaza perimeter curb lines (macadam forecourt apron)
    add_box(bm, -68.0, 78.0, -24.2, -23.8, 0.0, 0.06, mat_idx=MAT_STONE_WEATHERED)
    add_box(bm, -95.0, 105.0, -52.3, -51.8, 0.0, 0.08, mat_idx=MAT_STONE_WEATHERED)

    # Platform 1 (Side Platform, Y: +6.5..+12.5, X: -36..+58, Z=0.75 — extends cleanly past Footbridge South stair!)
    add_box(bm, -36.0, 58.0, 6.5, 12.5, 0.0, 0.75, mat_idx=MAT_PLATFORM)
    add_box(bm, -36.0, 58.0, 12.25, 12.55, 0.65, 0.78, mat_idx=MAT_STONE_WEATHERED)
    add_box(bm, 57.7, 58.05, 6.5, 12.55, 0.65, 0.78, mat_idx=MAT_STONE_WEATHERED)

    # Platform 2 (Island Platform, Y: +21.5..+28.5, X: -34..+62, Z=0.75 — extends cleanly 6.5 m past Footbridge East stair!)
    add_box(bm, -34.0, 62.0, 21.5, 28.5, 0.0, 0.75, mat_idx=MAT_PLATFORM)
    add_box(bm, -34.0, 62.0, 21.45, 21.75, 0.65, 0.78, mat_idx=MAT_STONE_WEATHERED)
    add_box(bm, -34.0, 62.0, 28.25, 28.55, 0.65, 0.78, mat_idx=MAT_STONE_WEATHERED)
    add_box(bm, 61.7, 62.05, 21.45, 28.55, 0.65, 0.78, mat_idx=MAT_STONE_WEATHERED)

    # 2 Main Tracks (Y=14.8, Y=19.2) + Rear Tamsui Track (Y=31.5) + 2 Yard Siding Tracks (Y=38.0, Y=44.5)
    for ty in (14.8, 19.2, 31.5, 38.0, 44.5):
        add_box(bm, -95.0, 115.0, ty - 1.35, ty + 1.35, 0.02, 0.16, mat_idx=MAT_BALLAST)
        for dy in (-0.5335, 0.5335):
            add_box(bm, -95.0, 115.0, ty + dy - 0.04, ty + dy + 0.04, 0.18, 0.30, mat_idx=MAT_RAIL_STEEL)

    # ------------------------------------------------------------------
    # 1. Central 2F Pavilion (15.0 m W x 17.5 m D, Eave Z=9.6, Ridge Z=11.9)
    # ------------------------------------------------------------------
    add_box(bm, -7.6, 7.6, -8.85, 8.85, 0.0, 0.70, mat_idx=MAT_STONE_WEATHERED)
    add_box(bm, -7.5, 7.5, -8.75, 8.75, 0.70, 9.55, mat_idx=MAT_BRICK)
    add_box(bm, -7.75, 7.75, -9.00, 9.00, 9.25, 9.58, mat_idx=MAT_STONE)
    add_box(bm, -7.65, 7.65, -8.88, 8.88, 5.25, 5.55, mat_idx=MAT_STONE)

    # South 2F Central 3-Bay Projecting Risalit (6.6 m W, 0.5 m proud)
    add_box(bm, -3.3, 3.3, -9.25, -8.75, 5.50, 9.55, mat_idx=MAT_BRICK)
    add_box(bm, -3.48, 3.48, -9.42, -8.75, 9.25, 9.60, mat_idx=MAT_STONE)

    # South Projecting Gable Roof Spur (切妻突出屋頂, apex Z=11.42 m, real tiled slopes + 棟瓦 ridge intersecting steep South hip!)
    add_gable_roof(bm, -3.68, 3.68, -9.62, -4.15, 9.60, 11.42, ridge_axis='Y', mat_roof=MAT_ROOF_TILE, mat_gable=MAT_STONE_WEATHERED, eave_thick=0.14)
    # Bold horizontal 棟瓦 ridge roll + front 鬼瓦 cap on South gable spur
    add_beam(bm, (0.0, -9.66, 11.48), (0.0, -4.15, 11.48), radius=0.11, segs=8, mat_idx=MAT_ROOF_TILE)
    add_box(bm, -0.14, 0.14, -9.72, -9.52, 11.34, 11.66, mat_idx=MAT_ROOF_TILE)
    # 3D 棧瓦 tile ribs running down the East & West slopes of the South gable spur
    for gy in (-9.30, -8.90, -8.50, -8.10, -7.70, -7.30, -6.90, -6.50, -6.10, -5.70, -5.30, -4.90):
        add_beam(bm, (0.0, gy, 11.44), (-3.65, gy, 9.62), radius=0.030, segs=4, mat_idx=MAT_ROOF_TILE)
        add_beam(bm, (0.0, gy, 11.44), (3.65, gy, 9.62), radius=0.030, segs=4, mat_idx=MAT_ROOF_TILE)

    # Central 2F STEEP ~35° Meiji Hipped Roof (廡殿頂, eave Z=9.58 -> Ridge Z=13.15 m, bold 棟瓦 + dense 3D 棧瓦 ribs!)
    add_hip_roof(bm, -8.10, 8.10, -9.35, 9.35, 9.58, -4.10, 4.10, 0.0, 13.15,
                 mat_idx=MAT_ROOF_TILE, thickness=0.20,
                 add_kawara_ribs=True, rib_spacing=0.30, add_mune_ridges=True,
                 skip_south_x=(-3.55, 3.55))

    # Projecting South 1F Porte-Cochère (車寄: 7.4 m W x 5.5 m D, deck Z=5.5 m)
    for px0, px1 in ((-3.7, -1.9), (1.9, 3.7)):
        for py0, py1 in ((-14.25, -12.65), (-10.25, -8.75)):
            add_box(bm, px0 - 0.08, px1 + 0.08, py0 - 0.08, py1 + 0.08, 0.0, 0.70, mat_idx=MAT_STONE_WEATHERED)
            add_box(bm, px0, px1, py0, py1, 0.70, 4.40, mat_idx=MAT_BRICK)
    if round_num == 1:
        add_box(bm, -3.7, 3.7, -14.25, -8.75, 4.40, 5.25, mat_idx=MAT_BRICK)
        add_box(bm, -3.88, 3.88, -14.42, -8.75, 5.25, 5.55, mat_idx=MAT_STONE)
        add_box(bm, -3.72, 3.72, -14.25, -13.95, 5.55, 6.40, mat_idx=MAT_STONE_WEATHERED)
        add_box(bm, -3.72, -3.42, -14.25, -8.75, 5.55, 6.40, mat_idx=MAT_STONE_WEATHERED)
        add_box(bm, 3.42, 3.72, -14.25, -8.75, 5.55, 6.40, mat_idx=MAT_STONE_WEATHERED)
    else:
        # True open carriage arches (South span 3.8 m, springing 3.25 -> crown 4.40; E/W side spans 2.4 m, springing 2.90 -> crown 3.85)
        # Upper ceiling slab & entablature above arches
        add_box(bm, -3.7, 3.7, -14.25, -8.75, 4.45, 5.25, mat_idx=MAT_BRICK)
        add_box(bm, -3.90, 3.90, -14.45, -8.75, 5.25, 5.55, mat_idx=MAT_STONE)
        # South arch spandrel (real curved soffit!)
        add_true_arch_spandrel_y(bm, 0.0, -14.25, -12.65, 3.25, 4.45, span=3.80, rise=1.15, mat_idx=MAT_BRICK, segs=14)
        # East & West side arch spandrels (real curved soffit!)
        add_true_arch_spandrel_x(bm, -3.7, -1.9, -11.45, 2.90, 4.45, span=2.40, rise=0.95, mat_idx=MAT_BRICK, segs=12)
        add_true_arch_spandrel_x(bm, 1.9, 3.7, -11.45, 2.90, 4.45, span=2.40, rise=0.95, mat_idx=MAT_BRICK, segs=12)
        # Stone impost caps on piers
        for px0, px1 in ((-3.76, -1.84), (1.84, 3.76)):
            for py0, py1 in ((-14.32, -12.58), (-10.32, -8.75)):
                add_box(bm, px0, px1, py0, py1, 3.12, 3.28, mat_idx=MAT_STONE)
        # 3-Bay Stone Balustrade atop Porte-cochère (Z=5.55..6.45)
        # 4 Stone Pedestals on South edge + 2 rear pedestals
        for px in (-3.55, -1.18, 1.18, 3.55):
            add_box(bm, px - 0.24, px + 0.24, -14.34, -13.86, 5.55, 6.50, mat_idx=MAT_STONE_WEATHERED)
            add_box(bm, px - 0.28, px + 0.28, -14.38, -13.82, 6.46, 6.56, mat_idx=MAT_STONE)
        for px in (-3.55, 3.55):
            add_box(bm, px - 0.24, px + 0.24, -9.25, -8.75, 5.55, 6.50, mat_idx=MAT_STONE_WEATHERED)
        # Solid center stone die panel (X: -0.94..+0.94)
        add_box(bm, -0.96, 0.96, -14.26, -13.94, 5.55, 6.45, mat_idx=MAT_STONE_WEATHERED)
        add_box(bm, -0.78, 0.78, -14.30, -14.24, 5.72, 6.26, mat_idx=MAT_STONE)
        # Flanking open classical balusters on South & E/W sides
        add_balustrade_run_x(bm, -3.32, -1.40, -14.10, 5.55, height=0.88, n_balusters=6, mat_idx=MAT_STONE_WEATHERED)
        add_balustrade_run_x(bm, 1.40, 3.32, -14.10, 5.55, height=0.88, n_balusters=6, mat_idx=MAT_STONE_WEATHERED)
        add_balustrade_run_y(bm, -3.55, -13.86, -9.25, 5.55, height=0.88, n_balusters=11, mat_idx=MAT_STONE_WEATHERED)
        add_balustrade_run_y(bm, 3.55, -13.86, -9.25, 5.55, height=0.88, n_balusters=11, mat_idx=MAT_STONE_WEATHERED)

    # ------------------------------------------------------------------
    # 2. Symmetrical West & East 1F Wings (1-STORY ONLY! 10 m W x 13 m D)
    # ------------------------------------------------------------------
    for side in (-1, 1):
        wx0 = side * 7.5
        wx1 = side * 17.5
        x0, x1 = min(wx0, wx1), max(wx0, wx1)
        add_box(bm, x0 - 0.08, x1 + 0.08, -6.62, 6.52, 0.0, 0.65, mat_idx=MAT_STONE_WEATHERED)
        add_box(bm, x0, x1, -6.55, 6.45, 0.65, 5.05, mat_idx=MAT_BRICK)
        add_box(bm, x0 - 0.12, x1 + 0.12, -6.68, 6.58, 4.82, 5.08, mat_idx=MAT_STONE)

        if side == -1:
            # STEEP ~35° Meiji 1F Wing Hipped Roof (eave Z=5.05 -> Ridge Z=8.40 m, aligns with 2F arch springline in 01!)
            add_hip_roof(bm, -17.98, -7.45, -7.02, 6.92, 5.05, -13.10, -7.45, -0.05, 8.40,
                         mat_idx=MAT_ROOF_TILE, thickness=0.16,
                         add_kawara_ribs=True, rib_spacing=0.30, add_mune_ridges=True,
                         skip_south_x=(-13.55, -11.05))
        else:
            add_hip_roof(bm, 7.45, 17.98, -7.02, 6.92, 5.05, 7.45, 13.10, -0.05, 8.40,
                         mat_idx=MAT_ROOF_TILE, thickness=0.16,
                         add_kawara_ribs=True, rib_spacing=0.30, add_mune_ridges=True,
                         skip_south_x=(11.05, 13.55))

        # Continuous 1F Front Veranda Canopy (庇, Y: -9.95..-6.55, Z: 3.75..4.55)
        vx0 = x0 - (0.55 if side == -1 else 0.0)
        vx1 = x1 + (0.55 if side == 1 else 0.0)
        add_sloped_slab(bm, vx0, vx1, -9.95, -6.55, 3.75, 4.55, thickness=0.12, mat_idx=MAT_ROOF_TILE)
        for i in range(4):
            px = x0 + 1.0 + i * 2.85
            add_box(bm, px - 0.09, px + 0.09, -9.80, -9.62, 0.0, 3.72, mat_idx=MAT_WOOD_CREAM)

    # ------------------------------------------------------------------
    # 3. East Arrival / Baggage Hall (X: +17.5..+44.5, Lower Recessed Roof Z=6.30 + 6 Sleek Low-Slung Skylight Monitors)
    # ------------------------------------------------------------------
    add_box(bm, 17.5, 44.5, -6.15, 6.95, 0.0, 0.58, mat_idx=MAT_STONE_WEATHERED)
    add_box(bm, 17.5, 44.5, -6.15, 6.95, 0.58, 4.48, mat_idx=MAT_BRICK)
    add_box(bm, 17.5, 44.65, -6.25, 7.05, 4.30, 4.52, mat_idx=MAT_STONE)
    # Subordinate lower recessed hipped roof: ridge Z=6.30 m (full 2.1 m below East 1F wing ridge 8.40 m, matching 05 & 12!)
    add_hip_roof(bm, 17.4, 45.0, -6.65, 7.35, 4.50, 18.4, 42.6, 0.35, 6.30,
                 mat_idx=MAT_ROOF_TILE, thickness=0.15,
                 add_kawara_ribs=True, rib_spacing=0.45, add_mune_ridges=True)

    # 6 Sleek, Narrow, Low-Slung Transverse Clerestory Skylight Monitors (0.95 m wide x 0.68 m tall, central upper ridge only)
    mon_eave = 6.62
    mon_ridge = 6.92
    for i in range(6):
        mx = 20.5 + i * 4.05
        # Narrow clerestory curb well recessed from both eaves (Y: -2.15..+2.85)
        add_box(bm, mx - 0.46, mx + 0.46, -2.15, 2.85, 5.45, mon_eave, mat_idx=MAT_WOOD_CREAM)
        # Dark glass clerestory bands along East & West monitor cheeks
        add_box(bm, mx - 0.49, mx - 0.45, -1.95, 2.65, 6.18, mon_eave - 0.06, mat_idx=MAT_GLASS)
        add_box(bm, mx + 0.45, mx + 0.49, -1.95, 2.65, 6.18, mon_eave - 0.06, mat_idx=MAT_GLASS)
        for my_m in (-1.2, -0.2, 0.8, 1.8):
            add_box(bm, mx - 0.50, mx - 0.44, my_m - 0.025, my_m + 0.025, 6.16, mon_eave - 0.05, mat_idx=MAT_WOOD_DARK)
            add_box(bm, mx + 0.44, mx + 0.50, my_m - 0.025, my_m + 0.025, 6.16, mon_eave - 0.05, mat_idx=MAT_WOOD_DARK)
        # Sleek low-pitched dark gable skylight cap
        add_gable_roof(bm, mx - 0.56, mx + 0.56, -2.28, 2.98, mon_eave, mon_ridge, ridge_axis='Y',
                       mat_roof=MAT_ROOF_TILE, mat_gable=MAT_ROOF_TILE, eave_thick=0.05)

    # Long East Covered Arrival Veranda (局營バス, X: +18.0..+45.0, Y: -9.95..-6.15, low eave 3.75 -> 4.38)
    add_sloped_slab(bm, 18.0, 45.0, -9.95, -6.15, 3.75, 4.38, thickness=0.12, mat_idx=MAT_ROOF_TILE)
    for i in range(9):
        px = 19.2 + i * 3.15
        add_box(bm, px - 0.09, px + 0.09, -9.80, -9.62, 0.0, 3.72, mat_idx=MAT_WOOD_CREAM)

    # ------------------------------------------------------------------
    # 4. West 1F Annex (X: -35.5..-17.5, Gabled Timber/Brick Parcel Wing)
    # ------------------------------------------------------------------
    add_box(bm, -35.5, -17.5, -5.55, 4.95, 0.0, 0.55, mat_idx=MAT_STONE_WEATHERED)
    add_box(bm, -35.5, -17.5, -5.55, 4.95, 0.55, 4.20, mat_idx=MAT_BRICK)
    add_gable_roof(bm, -35.9, -17.4, -5.95, 5.35, 4.20, 6.35, ridge_axis='X', mat_roof=MAT_ROOF_TILE, mat_gable=MAT_WOOD_CREAM, eave_thick=0.12)
    add_sloped_slab(bm, -27.5, -18.0, -8.85, -5.55, 3.45, 4.10, thickness=0.11, mat_idx=MAT_ROOF_TILE)
    for i in range(4):
        px = -26.8 + i * 2.85
        add_box(bm, px - 0.08, px + 0.08, -8.70, -8.54, 0.0, 3.42, mat_idx=MAT_WOOD_CREAM)
    # West Annex Front Fence: individual vertical timber pickets + rails + gate posts (26)
    if round_num < 6:
        add_box(bm, -35.5, -27.5, -8.65, -8.50, 0.0, 1.25, mat_idx=MAT_WOOD_DARK)
    else:
        # Horizontal top & bottom timber rails
        add_box(bm, -35.5, -27.5, -8.62, -8.54, 0.24, 0.33, mat_idx=MAT_WOOD_DARK)
        add_box(bm, -35.5, -27.5, -8.62, -8.54, 0.96, 1.05, mat_idx=MAT_WOOD_DARK)
        # Gate / fence posts every 2.0 m with pyramidal caps
        for gx in (-35.5, -33.5, -31.5, -29.5, -27.5):
            add_box(bm, gx - 0.075, gx + 0.075, -8.66, -8.50, 0.0, 1.38, mat_idx=MAT_WOOD_DARK)
            add_box(bm, gx - 0.095, gx + 0.095, -8.68, -8.48, 1.36, 1.44, mat_idx=MAT_STONE_WEATHERED)
        # Individual spaced vertical timber pickets
        px_f = -35.32
        while px_f <= -27.68:
            add_box(bm, px_f - 0.032, px_f + 0.032, -8.65, -8.59, 0.06, 1.24, mat_idx=MAT_WOOD_DARK)
            px_f += 0.175

    # ------------------------------------------------------------------
    # 5. Platform 1 & Platform 2 Canopies
    # ------------------------------------------------------------------
    # Platform 1 Canopy (dark Kawara tile, X: -36..+43.2 meeting Footbridge cleanly)
    add_sloped_slab(bm, -36.0, 43.2, 6.5, 12.2, 5.05, 4.18, thickness=0.14, mat_idx=MAT_ROOF_TILE)
    for i in range(17):
        px = -34.0 + i * 4.75
        add_box(bm, px - 0.11, px + 0.11, 9.7, 9.92, 0.75, 4.48, mat_idx=MAT_WOOD_DARK)

    # Platform 2 Canopy (bright weathered galvanized corrugated metal, X: -34..+42.8)
    add_gable_roof(bm, -34.0, 42.8, 22.0, 28.0, 4.10, 5.30, ridge_axis='X', mat_roof=MAT_GALV_ROOF, mat_gable=MAT_GALV_ROOF, eave_thick=0.10)
    for i in range(16):
        px = -32.0 + i * 4.85
        add_box(bm, px - 0.11, px + 0.11, 24.88, 25.12, 0.75, 4.15, mat_idx=MAT_WOOD_DARK)

    # ------------------------------------------------------------------
    # 6. East-End Covered Truss Footbridge (跨線天橋, X: +43.0..+46.5, Y: +8.2..+35.5)
    # ------------------------------------------------------------------
    add_box(bm, 43.0, 46.5, 8.2, 35.5, 5.20, 5.45, mat_idx=MAT_IRON)
    add_box(bm, 43.0, 43.22, 8.2, 35.5, 5.45, 6.60, mat_idx=MAT_WOOD_DARK)
    add_box(bm, 46.28, 46.5, 8.2, 35.5, 5.45, 6.60, mat_idx=MAT_WOOD_DARK)
    add_box(bm, 43.05, 43.18, 8.4, 35.3, 6.60, 7.60, mat_idx=MAT_GLASS)
    add_box(bm, 46.32, 46.45, 8.4, 35.3, 6.60, 7.60, mat_idx=MAT_GLASS)
    add_gable_roof(bm, 42.65, 46.85, 7.9, 35.8, 7.65, 8.45, ridge_axis='Y', mat_roof=MAT_ROOF_TILE, mat_gable=MAT_WOOD_DARK, eave_thick=0.10)

    for by in (9.5, 25.0, 34.8):
        add_box(bm, 43.10, 43.35, by - 0.14, by + 0.14, 0.0, 5.25, mat_idx=MAT_IRON)
        add_box(bm, 46.15, 46.40, by - 0.14, by + 0.14, 0.0, 5.25, mat_idx=MAT_IRON)
        add_box(bm, 43.10, 46.40, by - 0.12, by + 0.12, 4.85, 5.20, mat_idx=MAT_IRON)

    # South Landing Tower on Platform 1 (X: 43.0..46.5, Y: 8.2..11.2, grounded on Platform 1 Z=0.75)
    add_box(bm, 43.0, 46.5, 8.2, 11.2, 0.75, 5.25, mat_idx=MAT_WOOD_DARK)

    # Roofed Descent Staircase from Footbridge South End onto Platform 1 (X: 46.4..55.0, Y: 8.4..10.9 — 100% squarely on Platform 1!)
    add_sloped_slab_x(bm, 46.4, 55.0, 8.4, 10.9, 5.35, 0.88, thickness=0.45, mat_idx=MAT_WOOD_DARK)
    for sy0, sy1 in ((8.4, 8.58), (10.72, 10.9)):
        add_sloped_slab_x(bm, 46.4, 55.0, sy0, sy1, 7.30, 2.85, thickness=1.95, mat_idx=MAT_WOOD_DARK)
    add_sloped_slab_x(bm, 46.3, 55.3, 8.15, 11.15, 7.52, 3.08, thickness=0.14, mat_idx=MAT_ROOF_TILE)
    # Clean grounded landing threshold on Platform 1
    add_box(bm, 54.8, 55.2, 8.4, 8.62, 0.75, 2.95, mat_idx=MAT_WOOD_DARK)
    add_box(bm, 54.8, 55.2, 10.68, 10.9, 0.75, 2.95, mat_idx=MAT_WOOD_DARK)

    # Roofed Descent Staircase from Footbridge onto Platform 2 (X: 46.4..55.2, Y: 23.7..26.3 — 100% squarely on Platform 2 deck X:-34..+62!)
    add_sloped_slab_x(bm, 46.4, 55.2, 23.7, 26.3, 5.35, 0.88, thickness=0.45, mat_idx=MAT_WOOD_DARK)
    for sy0, sy1 in ((23.7, 23.88), (26.12, 26.3)):
        add_sloped_slab_x(bm, 46.4, 55.2, sy0, sy1, 7.30, 2.85, thickness=1.95, mat_idx=MAT_WOOD_DARK)
    add_sloped_slab_x(bm, 46.3, 55.5, 23.4, 26.6, 7.52, 3.08, thickness=0.14, mat_idx=MAT_ROOF_TILE)
    # Grounded entry portal posts on Platform 2 deck (Z=0.75)
    add_box(bm, 55.0, 55.4, 23.7, 23.92, 0.75, 2.95, mat_idx=MAT_WOOD_DARK)
    add_box(bm, 55.0, 55.4, 26.08, 26.3, 0.75, 2.95, mat_idx=MAT_WOOD_DARK)


def build_facades_and_carvings_r2(bm):
    """Round 2: Exact 5-bay South & North 2F facades, clock, dormers, cupolas, East Hall rear arches & Footbridge details."""
    # ------------------------------------------------------------------
    # 1. Central 2F South Front Facade (5 Bays + Pediment Clock + 2F Balustrades)
    # ------------------------------------------------------------------
    # 4 rusticated brick/stone pilasters on South 2F central risalit (Y=-9.25)
    for px in (-3.02, -1.24, 1.24, 3.02):
        add_box(bm, px - 0.24, px + 0.24, -9.42, -9.22, 5.55, 9.25, mat_idx=MAT_BRICK)
        # Base & classical capital
        add_box(bm, px - 0.28, px + 0.28, -9.46, -9.22, 5.55, 5.82, mat_idx=MAT_STONE)
        add_box(bm, px - 0.28, px + 0.28, -9.48, -9.22, 8.95, 9.26, mat_idx=MAT_STONE)
        # Alternating horizontal white stone pilaster bands
        for bz in (6.20, 6.95, 7.70, 8.45):
            add_box(bm, px - 0.26, px + 0.26, -9.45, -9.22, bz, bz + 0.26, mat_idx=MAT_STONE)

    # 3 South Risalit Segmental-Arched Windows (wider center + 2 narrower flanking)
    add_arch_opening_y(bm, 0.0, -9.25, 6.18, 8.18, 8.55, width=1.80, depth=0.14, normal_dir=-1, fanlight=False, voussoirs=True)
    add_arch_opening_y(bm, -2.13, -9.25, 6.22, 8.15, 8.48, width=1.18, depth=0.14, normal_dir=-1, fanlight=False, voussoirs=True)
    add_arch_opening_y(bm, 2.13, -9.25, 6.22, 8.15, 8.48, width=1.18, depth=0.14, normal_dir=-1, fanlight=False, voussoirs=True)

    # Triangular Pediment Molding & 1930s Circular White-Dial Station Clock (03, 21)
    # Raking cornice beams framing the projecting gable spur (apex Z=11.42)
    add_beam(bm, (-3.72, -9.64, 9.58), (0.0, -9.64, 11.44), radius=0.13, segs=6, mat_idx=MAT_STONE)
    add_beam(bm, (3.72, -9.64, 9.58), (0.0, -9.64, 11.44), radius=0.13, segs=6, mat_idx=MAT_STONE)
    # Circular clock bezel + white dial + hands (center X=0, Y=-9.66, Z=10.30)
    add_cylinder_y(bm, 0.0, -9.72, -9.56, 10.30, radius=0.58, segs=24, mat_idx=MAT_IRON)
    add_cylinder_y(bm, 0.0, -9.75, -9.60, 10.30, radius=0.50, segs=24, mat_idx=MAT_CLOCK_FACE)
    # Clock hands (set to ~10:10 iconic pose)
    add_beam(bm, (0.0, -9.77, 10.30), (-0.22, -9.77, 10.50), radius=0.025, segs=6, mat_idx=MAT_IRON)
    add_beam(bm, (0.0, -9.77, 10.30), (0.32, -9.77, 10.48), radius=0.020, segs=6, mat_idx=MAT_IRON)
    # 12 hour tick marks
    for h in range(12):
        ang = 2.0 * math.pi * h / 12.0
        tx0, tz0 = 0.37 * math.sin(ang), 10.30 + 0.37 * math.cos(ang)
        tx1, tz1 = 0.45 * math.sin(ang), 10.30 + 0.45 * math.cos(ang)
        add_beam(bm, (tx0, -9.765, tz0), (tx1, -9.765, tz1), radius=0.015, segs=4, mat_idx=MAT_IRON)

    # Flanking Left & Right 2F Wide Semicircular Venetian Arch Windows + 2F Parapet Balustrades (03)
    for sx in (-5.40, 5.40):
        add_arch_opening_y(bm, sx, -8.75, 6.20, 7.45, 8.70, width=2.50, depth=0.16, normal_dir=-1, fanlight=True, voussoirs=True)
    add_balustrade_run_x(bm, -7.50, -3.55, -8.90, 5.52, height=0.82, n_balusters=10, mat_idx=MAT_STONE_WEATHERED)
    add_balustrade_run_x(bm, 3.55, 7.50, -8.90, 5.52, height=0.82, n_balusters=10, mat_idx=MAT_STONE_WEATHERED)

    # ------------------------------------------------------------------
    # 2. Central 2F North Rear Facade (16, 17 — STRAIGHT EAVES, ZERO PEDIMENT!)
    # ------------------------------------------------------------------
    # 4 banded pilasters + 3 center windows + 2 flanking Venetian arch windows at Y = +8.75
    for px in (-3.02, -1.24, 1.24, 3.02):
        add_box(bm, px - 0.24, px + 0.24, 8.72, 8.94, 5.55, 9.25, mat_idx=MAT_BRICK)
        add_box(bm, px - 0.28, px + 0.28, 8.72, 8.98, 5.55, 5.82, mat_idx=MAT_STONE)
        add_box(bm, px - 0.28, px + 0.28, 8.72, 8.98, 8.95, 9.26, mat_idx=MAT_STONE)
        for bz in (6.20, 6.95, 7.70, 8.45):
            add_box(bm, px - 0.26, px + 0.26, 8.72, 8.96, bz, bz + 0.26, mat_idx=MAT_STONE)

    add_arch_opening_y(bm, 0.0, 8.75, 6.18, 8.18, 8.55, width=1.80, depth=0.14, normal_dir=1, fanlight=False, voussoirs=True)
    add_arch_opening_y(bm, -2.13, 8.75, 6.22, 8.15, 8.48, width=1.18, depth=0.14, normal_dir=1, fanlight=False, voussoirs=True)
    add_arch_opening_y(bm, 2.13, 8.75, 6.22, 8.15, 8.48, width=1.18, depth=0.14, normal_dir=1, fanlight=False, voussoirs=True)
    for sx in (-5.40, 5.40):
        add_arch_opening_y(bm, sx, 8.75, 6.20, 7.45, 8.70, width=2.50, depth=0.16, normal_dir=1, fanlight=True, voussoirs=True)

    # 2 Small Dark-Roofed Triangular-Gabled Roof Vents/Dormers on steep North Hip Slope (16, 17)
    for vx in (-2.05, 2.05):
        add_dormer_y(bm, vx, 5.45, 11.05, width=1.40, height=0.76, depth=2.3, facing=1, louvered=True)

    # ------------------------------------------------------------------
    # 3. Central 2F East & West Side Walls (2 windows/side + Concave Spire Side Cupolas)
    # ------------------------------------------------------------------
    for side in (-1, 1):
        xf = side * 7.50
        for wy in (-3.25, 3.25):
            add_arch_opening_x(bm, xf, wy, 6.20, 8.10, 8.55, width=1.55, normal_dir=side)
        # Concave swept pyramidal spire cupola (起翹四角攢尖頂 小方亭通氣塔) centered mid-slope (21, 16, 03)
        add_side_cupola(bm, side * 6.05, 0.0, 11.20)

    # ------------------------------------------------------------------
    # 4. West & East 1F Wings: All 4 Substantial Dark-Roofed Gable Dormers (01, 03, 21) + 1F Windows
    # ------------------------------------------------------------------
    for side in (-1, 1):
        # South-facing wing dormer sitting low near eave on steep 35° tile slope (01, 03, 21)
        add_dormer_y(bm, side * 12.30, -5.55, 5.45, width=2.40, height=1.15, depth=3.0, facing=-1, louvered=True)
        # Outer East/West-facing wing dormer sitting low near outer hip eave (21)
        add_dormer_x(bm, side * 16.35, -0.05, 5.45, width=2.20, height=1.08, depth=2.7, facing=side, louvered=True)
        # 3 bays of 1F South windows/doors behind front veranda
        for k in range(3):
            wx = side * (9.55 + k * 2.85)
            add_arch_opening_y(bm, wx, -6.55, 1.05, 3.05, 3.40, width=1.55, depth=0.14, normal_dir=-1, fanlight=False, voussoirs=True)
        # 1F North rear horizontal clapboard siding & windows behind Platform 1 (18)
        x0, x1 = (min(side * 7.5, side * 17.5), max(side * 7.5, side * 17.5))
        for cz in range(10):
            z_b = 1.0 + cz * 0.34
            add_box(bm, x0 + 0.1, x1 - 0.1, 6.45, 6.53, z_b, z_b + 0.14, mat_idx=MAT_WOOD_CREAM)
        for k in range(3):
            wx = side * (9.55 + k * 2.85)
            add_box(bm, wx - 0.70, wx + 0.70, 6.48, 6.57, 1.65, 3.20, mat_idx=MAT_GLASS)
            add_box(bm, wx - 0.76, wx + 0.76, 6.48, 6.60, 1.58, 1.68, mat_idx=MAT_WOOD_CREAM)
            add_box(bm, wx - 0.76, wx + 0.76, 6.48, 6.60, 3.18, 3.28, mat_idx=MAT_WOOD_CREAM)

    # ------------------------------------------------------------------
    # 5. East Arrival Hall Trackside Rear Arches (22) & South Exits + West Annex Gable Window (26)
    # ------------------------------------------------------------------
    # 7 arched/colonnaded trackside bays on North wall of East Arrival Hall (Y=+6.95)
    for i in range(7):
        ax = 19.6 + i * 3.75
        add_arch_opening_y(bm, ax, 6.95, 0.85, 3.15, 3.95, width=2.35, depth=0.16, normal_dir=1, fanlight=False, voussoirs=True)
    # South wall doors/windows under East Covered Arrival Veranda (Y=-6.15)
    for i in range(7):
        ax = 19.6 + i * 3.75
        add_arch_opening_y(bm, ax, -6.15, 0.80, 2.85, 3.25, width=1.80, depth=0.14, normal_dir=-1, fanlight=False, voussoirs=False)

    # West 1F Annex: Gabled West end horizontal window (26) + South parcel windows
    add_box(bm, -35.62, -35.48, -1.65, 1.05, 1.85, 3.10, mat_idx=MAT_GLASS)
    add_box(bm, -35.68, -35.48, -1.75, 1.15, 1.75, 1.88, mat_idx=MAT_WOOD_CREAM)
    add_box(bm, -35.68, -35.48, -1.75, 1.15, 3.08, 3.20, mat_idx=MAT_WOOD_CREAM)
    for my in (-0.85, 0.25):
        add_box(bm, -35.66, -35.48, my - 0.04, my + 0.04, 1.85, 3.10, mat_idx=MAT_WOOD_CREAM)
    for i in range(5):
        wx = -33.2 + i * 3.30
        add_box(bm, wx - 0.68, wx + 0.68, -5.63, -5.53, 1.35, 2.95, mat_idx=MAT_GLASS)
        add_box(bm, wx - 0.74, wx + 0.74, -5.67, -5.53, 1.28, 1.38, mat_idx=MAT_WOOD_CREAM)
        add_box(bm, wx - 0.74, wx + 0.74, -5.67, -5.53, 2.93, 3.03, mat_idx=MAT_WOOD_CREAM)

    # ------------------------------------------------------------------
    # 6. Footbridge Clerestory Mullions, Pratt Truss Bracing & Staircase Clerestory
    # ------------------------------------------------------------------
    # Vertical window mullions every 1.4 m along both sides of footbridge clerestory
    y_cur = 8.6
    while y_cur <= 35.1:
        add_box(bm, 42.96, 43.24, y_cur - 0.05, y_cur + 0.05, 6.58, 7.62, mat_idx=MAT_WOOD_CREAM)
        add_box(bm, 46.26, 46.54, y_cur - 0.05, y_cur + 0.05, 6.58, 7.62, mat_idx=MAT_WOOD_CREAM)
        y_cur += 1.45
    # Pratt steel-truss diagonal struts under bridge deck & on trestle bents
    for by in (9.5, 25.0, 34.8):
        add_beam(bm, (43.22, by, 1.2), (46.28, by, 4.95), radius=0.055, segs=6, mat_idx=MAT_IRON)
        add_beam(bm, (46.28, by, 1.2), (43.22, by, 4.95), radius=0.055, segs=6, mat_idx=MAT_IRON)
    # Staircase clerestory strip windows on North & South faces of Platform 1 & Platform 2 stairs
    for sy0, sy1 in ((8.36, 8.46), (10.84, 10.94)):
        add_sloped_slab_x(bm, 46.8, 54.4, sy0, sy1, 7.20, 2.82, thickness=0.72, mat_idx=MAT_GLASS)
    for sy0, sy1 in ((23.66, 23.76), (26.24, 26.34)):
        add_sloped_slab_x(bm, 46.8, 54.6, sy0, sy1, 7.20, 2.82, thickness=0.72, mat_idx=MAT_GLASS)


def add_eyebrow_vent_south(bm, cx, cy, z_base):
    """Semicircular metal/slate eyebrow roof vent on South 2F hip slope flanking pediment (03, 15)."""
    r = 0.44
    segs = 12
    # Deep dark recessed backing + curved metal/slate hood returning cleanly into roof slope
    c_f = bm.verts.new((cx, cy + 0.04, z_base))
    ring_in, ring_f, ring_b = [], [], []
    for i in range(segs + 1):
        ang = math.pi * i / segs
        px = cx + r * math.cos(ang)
        pz = z_base + r * 0.74 * math.sin(ang)
        ring_in.append(bm.verts.new((cx + (r - 0.05) * math.cos(ang), cy + 0.04, z_base + (r - 0.05) * 0.74 * math.sin(ang))))
        ring_f.append(bm.verts.new((px, cy, pz)))
        ring_b.append(bm.verts.new((px, cy + 1.05, pz + 0.24)))
    for i in range(segs):
        f1 = bm.faces.new((c_f, ring_in[i], ring_in[i + 1]))
        f1.material_index = MAT_SIGN_BOARD
        # Thick outer metal/slate bezel rim
        f_rim = bm.faces.new((ring_in[i], ring_f[i], ring_f[i + 1], ring_in[i + 1]))
        f_rim.material_index = MAT_IRON
        # Curved slate/metal hood returning into roof
        f2 = bm.faces.new((ring_f[i], ring_b[i], ring_b[i + 1], ring_f[i + 1]))
        f2.material_index = MAT_ROOF_TILE
    # Dark iron semicircular louver slats inside vent opening
    for k in (1, 2, 3):
        frac = k / 4.2
        lz = z_base + r * 0.74 * frac
        half_w = r * 0.90 * math.sqrt(max(0.05, 1.0 - frac * frac))
        add_box(bm, cx - half_w, cx + half_w, cy - 0.01, cy + 0.05, lz - 0.018, lz + 0.018, mat_idx=MAT_IRON)


def add_finial(bm, cx, cy, z_base, total_h=1.95):
    """Slender Meiji wrought-iron lightning-rod finial with ornamental ball & cross-scrolls."""
    # Decorative base collar & sphere
    add_cylinder_z(bm, cx, cy, z_base, z_base + 0.25, 0.11, segs=8, mat_idx=MAT_IRON)
    add_box(bm, cx - 0.12, cx + 0.12, cy - 0.12, cy + 0.12, z_base + 0.25, z_base + 0.46, mat_idx=MAT_IRON)
    # Main tapered lightning rod shaft
    add_cylinder_z(bm, cx, cy, z_base + 0.25, z_base + total_h, 0.032, segs=8, mat_idx=MAT_IRON)
    # Ornamental cross-scrolls at mid-height
    zc = z_base + total_h * 0.48
    add_beam(bm, (cx - 0.28, cy, zc), (cx + 0.28, cy, zc), radius=0.022, segs=6, mat_idx=MAT_IRON)
    add_beam(bm, (cx, cy - 0.28, zc), (cx, cy + 0.28, zc), radius=0.022, segs=6, mat_idx=MAT_IRON)
    for dx in (-0.22, 0.22):
        add_beam(bm, (cx, cy, zc - 0.22), (cx + dx, cy, zc), radius=0.018, segs=5, mat_idx=MAT_IRON)
        add_beam(bm, (cx, cy, zc + 0.20), (cx + dx, cy, zc), radius=0.018, segs=5, mat_idx=MAT_IRON)


def add_globe_lantern(bm, cx, cy, z_globe, bracket_from):
    """Hanging white glass globe lantern on wrought-iron bracket (03, 15)."""
    add_beam(bm, bracket_from, (cx, cy, z_globe + 0.26), radius=0.025, segs=6, mat_idx=MAT_IRON)
    add_cylinder_z(bm, cx, cy, z_globe + 0.16, z_globe + 0.28, 0.09, segs=10, mat_idx=MAT_IRON)
    # Approximated spherical globe (octahedral/UV-sphere via bmesh.ops)
    ret = bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=8, radius=0.19,
                                    matrix=Matrix.Translation((cx, cy, z_globe)))
    for v in ret["verts"]:
        for f in v.link_faces:
            f.material_index = MAT_LANTERN_GLOW


def add_y_brace_x(bm, px, py, z_top, span=0.58, drop=0.68, mat_idx=MAT_WOOD_CREAM):
    """Pair of diagonal Y-braces flanking a veranda/platform post along X."""
    add_beam(bm, (px, py, z_top - drop), (px - span, py, z_top), radius=0.042, segs=6, mat_idx=mat_idx)
    add_beam(bm, (px, py, z_top - drop), (px + span, py, z_top), radius=0.042, segs=6, mat_idx=mat_idx)


def add_y_brace_y(bm, px, py, z_top, span=0.72, drop=0.78, mat_idx=MAT_WOOD_DARK):
    """Pair of diagonal Y-braces supporting a platform canopy transversely along Y."""
    add_beam(bm, (px, py, z_top - drop), (px, py - span, z_top), radius=0.048, segs=6, mat_idx=mat_idx)
    add_beam(bm, (px, py, z_top - drop), (px, py + span, z_top), radius=0.048, segs=6, mat_idx=mat_idx)


def add_scalloped_valance_x(bm, x0, x1, y_pos, z_top, tooth_w=0.32, tooth_h=0.22, mat_idx=MAT_WOOD_CREAM):
    """White serrated/scalloped timber veranda fascia valance (花邊木飾, 03, 08, 22)."""
    # Continuous upper fascia board
    add_box(bm, x0, x1, y_pos - 0.03, y_pos + 0.03, z_top - 0.14, z_top, mat_idx=mat_idx)
    # Periodic pendant teeth
    x_cur = x0 + 0.08
    while x_cur + tooth_w * 0.6 <= x1:
        add_box(bm, x_cur, x_cur + tooth_w * 0.55, y_pos - 0.025, y_pos + 0.025, z_top - 0.14 - tooth_h, z_top - 0.14, mat_idx=mat_idx)
        x_cur += tooth_w


def build_meiji_polish_r3(bm):
    """Round 3: Rusticated stone bands & quoins, tile ridges (棟瓦), iron cresting & 4 finials, eyebrow vents, lanterns, Y-braces, valance, sleepers & benches."""
    # ------------------------------------------------------------------
    # 1. Rusticated White Stone Bands on Porte-Cochère Piers & Arch Voussoirs (03, 15)
    # ------------------------------------------------------------------
    # 5-course stone (0.32 m) alternating with 6-course brick (0.45 m) on all 4 piers
    for px0, px1 in ((-3.7, -1.9), (1.9, 3.7)):
        for py0, py1 in ((-14.25, -12.65), (-10.25, -8.75)):
            for bz in (1.12, 1.88, 2.64, 3.65):
                add_box(bm, px0 - 0.045, px1 + 0.045, py0 - 0.045, py1 + 0.045, bz, bz + 0.28, mat_idx=MAT_STONE)

    # Alternating stone/brick arch voussoirs + projecting keystone on Porte-cochère South Arch
    n_v = 11
    for i in range(n_v):
        a0 = math.pi * i / n_v
        a1 = math.pi * (i + 1) / n_v
        is_key = (i == n_v // 2)
        v_mat = MAT_STONE if (i % 2 == 0 or is_key) else MAT_BRICK
        rx_in, rz_in = 1.90, 1.15
        rx_out = rx_in + (0.42 if is_key else 0.30)
        rz_out = rz_in + (0.42 if is_key else 0.30)
        y_v = -14.25 - (0.14 if is_key else 0.08)
        p_in0 = (rx_in * math.cos(a0), 3.25 + rz_in * math.sin(a0))
        p_in1 = (rx_in * math.cos(a1), 3.25 + rz_in * math.sin(a1))
        p_out0 = (rx_out * math.cos(a0), 3.25 + rz_out * math.sin(a0))
        p_out1 = (rx_out * math.cos(a1), 3.25 + rz_out * math.sin(a1))
        vb = [bm.verts.new((p[0], -14.25, p[1])) for p in (p_in0, p_out0, p_out1, p_in1)]
        vf = [bm.verts.new((p[0], y_v, p[1])) for p in (p_in0, p_out0, p_out1, p_in1)]
        for quad in (
            (vf[0], vf[1], vf[2], vf[3]),
            (vb[0], vb[3], vb[2], vb[1]),
            (vb[0], vf[0], vf[3], vb[3]),
            (vb[1], vb[2], vf[2], vf[1]),
            (vb[0], vb[1], vf[1], vf[0]),
            (vb[3], vf[3], vf[2], vb[2]),
        ):
            f = bm.faces.new(quad)
            f.material_index = v_mat

    # Horizontal white stone bands & corner quoins on Central 2F Pavilion & 1F Wings
    for bz in (1.45, 2.45, 3.45, 4.45):
        # 1F Wings horizontal white stone bands (recessed behind window glazing at -6.59)
        add_box(bm, -17.55, -7.45, -6.575, 6.475, bz, bz + 0.16, mat_idx=MAT_STONE)
        add_box(bm, 7.45, 17.55, -6.575, 6.475, bz, bz + 0.16, mat_idx=MAT_STONE)
    # 1F Central Pavilion South entry arch (inside porte-cochère) & flanking 1F arched windows
    add_arch_opening_y(bm, 0.0, -8.75, 0.10, 3.15, 3.95, width=2.40, depth=0.16, normal_dir=-1, fanlight=True, voussoirs=True)
    for sx in (-5.40, 5.40):
        add_arch_opening_y(bm, sx, -8.75, 1.05, 3.10, 3.70, width=1.80, depth=0.14, normal_dir=-1, fanlight=False, voussoirs=True)
    for idx_q, bz in enumerate((6.15, 7.05, 7.95, 8.75)):
        # Central 2F corner quoins (all 4 corners) — STRICTLY NON-OVERLAPPING L-BLOCKS (zero coplanar black!)
        qlen = 0.78 if (idx_q % 2 == 0) else 0.52
        for sx in (-1, 1):
            for sy in (-1, 1):
                cx = sx * 7.50
                cy = sy * 8.75
                # Arm A (along X, includes outer corner square)
                add_box(bm, cx - sx * qlen, cx + sx * 0.065, cy - sy * 0.42, cy + sy * 0.065, bz, bz + 0.34, mat_idx=MAT_STONE)
                # Arm B (along Y, strictly offset +0.004 m inward from Arm A — zero coplanar overlap!)
                add_box(bm, cx - sx * 0.42, cx + sx * 0.065, cy - sy * qlen, cy - sy * 0.424, bz, bz + 0.34, mat_idx=MAT_STONE)

    # ------------------------------------------------------------------
    # 2. Ornate Wrought-Iron Ridge Cresting, 4 Tall Finials & 2 Eyebrow Vents (matched to steep 35° roofs!)
    # ------------------------------------------------------------------
    # Ornate Wrought-Iron Ridge Cresting atop steep Central 2F ridge (Z = 13.38..14.15 m along X:-4.05..+4.05)
    add_beam(bm, (-4.05, 0.0, 13.52), (4.05, 0.0, 13.52), radius=0.025, segs=6, mat_idx=MAT_IRON)
    add_beam(bm, (-4.05, 0.0, 13.88), (4.05, 0.0, 13.88), radius=0.025, segs=6, mat_idx=MAT_IRON)
    n_p = 26
    for i in range(n_p + 1):
        px = -3.95 + 7.90 * i / n_p
        h_top = 14.16 if (i % 2 == 0) else 14.00
        add_cylinder_z(bm, px, 0.0, 13.36, h_top, 0.018, segs=6, mat_idx=MAT_IRON)
        if i % 2 == 0:
            add_beam(bm, (px - 0.08, 0.0, 14.06), (px + 0.08, 0.0, 14.06), radius=0.014, segs=4, mat_idx=MAT_IRON)

    # 4 Tall Wrought-Iron Lightning-Rod Finials (2 on 2F Pavilion Z=13.35..15.35 + 2 on 1F Wings Z=8.60..10.45)
    add_finial(bm, -4.10, 0.0, 13.35, total_h=2.05)
    add_finial(bm, 4.10, 0.0, 13.35, total_h=2.05)
    add_finial(bm, -13.10, -0.05, 8.60, total_h=1.90)
    add_finial(bm, 13.10, -0.05, 8.60, total_h=1.90)

    # 2 Semicircular Eyebrow Roof Vents on steep South 2F Hip Slope (proud of 35° slope, dark metal/slate clad)
    add_eyebrow_vent_south(bm, -4.75, -5.25, 11.20)
    add_eyebrow_vent_south(bm, 4.75, -5.25, 11.20)

    # ------------------------------------------------------------------
    # 3. 3 Hanging White Globe Lanterns on Porte-Cochère (03, 15)
    # ------------------------------------------------------------------
    add_globe_lantern(bm, 0.0, -14.52, 4.48, (0.0, -14.22, 4.82))
    add_globe_lantern(bm, -3.96, -11.45, 4.02, (-3.68, -11.45, 4.35))
    add_globe_lantern(bm, 3.96, -11.45, 4.02, (3.68, -11.45, 4.35))

    # ------------------------------------------------------------------
    # 4. Continuous 1F Veranda Y-Braces, Scalloped Valance & 「スバ營局 →」 Sign (03, 08, 19)
    # ------------------------------------------------------------------
    # Y-braces on West & East 1F Wing veranda posts
    for side in (-1, 1):
        x0 = min(side * 7.5, side * 17.5)
        for i in range(4):
            px = x0 + 1.0 + i * 2.85
            add_y_brace_x(bm, px, -9.71, 3.68, span=0.58, drop=0.68, mat_idx=MAT_WOOD_CREAM)
    # Y-braces on East Covered Arrival Veranda posts (局營バス)
    for i in range(9):
        px = 19.2 + i * 3.15
        add_y_brace_x(bm, px, -9.71, 3.68, span=0.62, drop=0.68, mat_idx=MAT_WOOD_CREAM)
    # Y-braces on West Connecting Veranda posts
    for i in range(4):
        px = -26.8 + i * 2.85
        add_y_brace_x(bm, px, -8.62, 3.38, span=0.52, drop=0.62, mat_idx=MAT_WOOD_CREAM)

    # Scalloped timber valance along South front verandas & Platform 1 trackside canopy (refined 0.16 m historic cutwork)
    add_scalloped_valance_x(bm, -18.05, -7.45, -9.95, 3.74, tooth_w=0.16, tooth_h=0.11, mat_idx=MAT_WOOD_CREAM)
    add_scalloped_valance_x(bm, 7.45, 45.00, -9.95, 3.74, tooth_w=0.16, tooth_h=0.11, mat_idx=MAT_WOOD_CREAM)
    add_scalloped_valance_x(bm, -36.0, 43.2, 12.20, 4.16, tooth_w=0.20, tooth_h=0.13, mat_idx=MAT_WOOD_CREAM)

    # Hanging 「スバ營局 →」 Sign under East 1F Wing Veranda (03)
    add_box(bm, 10.15, 11.75, -9.76, -9.66, 2.75, 3.32, mat_idx=MAT_SIGN_BOARD)
    add_box(bm, 10.10, 11.80, -9.78, -9.64, 3.30, 3.36, mat_idx=MAT_WOOD_CREAM)
    add_box(bm, 10.10, 11.80, -9.78, -9.64, 2.71, 2.77, mat_idx=MAT_WOOD_CREAM)
    add_cylinder_z(bm, 10.35, -9.71, 3.35, 3.72, 0.018, segs=6, mat_idx=MAT_IRON)
    add_cylinder_z(bm, 11.55, -9.71, 3.35, 3.72, 0.018, segs=6, mat_idx=MAT_IRON)

    # ------------------------------------------------------------------
    # 5. Platform Y-Braces, Benches, Wooden Track Sleepers & West Picket Fence Posts
    # ------------------------------------------------------------------
    # Platform 1 Y-braces (aligned with 17 posts)
    for i in range(17):
        px = -34.0 + i * 4.75
        add_y_brace_y(bm, px, 9.81, 4.46, span=0.82, drop=0.85, mat_idx=MAT_WOOD_DARK)
    for i in range(16):
        px = -32.0 + i * 4.85
        add_y_brace_y(bm, px, 25.00, 4.12, span=0.95, drop=0.85, mat_idx=MAT_WOOD_DARK)

    # Wooden Railway Sleepers along all 5 tracks (every 1.0 m across yard)
    x_s = -90.0
    while x_s <= 110.0:
        for ty in (14.8, 19.2, 31.5, 38.0, 44.5):
            add_box(bm, x_s - 0.11, x_s + 0.11, ty - 0.95, ty + 0.95, 0.12, 0.20, mat_idx=MAT_WOOD_DARK)
        x_s += 1.00

    # Platform Wooden Benches on Platform 1 & Platform 2
    for bx in (-22.0, -6.0, 10.0, 26.0):
        # Platform 1 bench
        add_box(bm, bx - 1.1, bx + 1.1, 8.2, 8.75, 1.18, 1.24, mat_idx=MAT_WOOD_DARK)
        add_box(bm, bx - 1.1, bx + 1.1, 8.15, 8.22, 1.24, 1.65, mat_idx=MAT_WOOD_DARK)
        add_box(bm, bx - 0.95, bx - 0.85, 8.25, 8.70, 0.75, 1.18, mat_idx=MAT_IRON)
        add_box(bm, bx + 0.85, bx + 0.95, 8.25, 8.70, 0.75, 1.18, mat_idx=MAT_IRON)
        # Platform 2 double-sided bench
        add_box(bm, bx - 1.2, bx + 1.2, 24.45, 25.55, 1.18, 1.24, mat_idx=MAT_WOOD_DARK)
        add_box(bm, bx - 1.2, bx + 1.2, 24.96, 25.04, 1.24, 1.68, mat_idx=MAT_WOOD_DARK)
        add_box(bm, bx - 1.0, bx - 0.90, 24.55, 25.45, 0.75, 1.18, mat_idx=MAT_IRON)
        add_box(bm, bx + 0.90, bx + 1.0, 24.55, 25.45, 0.75, 1.18, mat_idx=MAT_IRON)


def build_stage2_craftsmanship_r6(bm):
    """Round 6 (P1): 2F classical eaves brackets, pediment scroll relief, SW/SE veranda corner wraps, rainwater downspouts, finer 棧瓦 ribs, and platform hanging nameboards."""
    # ------------------------------------------------------------------
    # 1. Central 2F Repeating Classical Eaves Brackets (出簷托架, 03, 15)
    # ------------------------------------------------------------------
    # South & North faces (skip central risalit on South)
    bx = -7.20
    while bx <= 7.21:
        # North face brackets (full width)
        add_box(bm, bx - 0.06, bx + 0.06, 8.74, 8.98, 9.04, 9.26, mat_idx=MAT_STONE)
        add_box(bm, bx - 0.05, bx + 0.05, 8.74, 8.90, 8.94, 9.04, mat_idx=MAT_STONE)
        # South face brackets (flanking risalit)
        if abs(bx) > 3.55:
            add_box(bm, bx - 0.06, bx + 0.06, -8.98, -8.74, 9.04, 9.26, mat_idx=MAT_STONE)
            add_box(bm, bx - 0.05, bx + 0.05, -8.90, -8.74, 8.94, 9.04, mat_idx=MAT_STONE)
        else:
            # Risalit cornice brackets (Y = -9.42..-9.24)
            add_box(bm, bx - 0.055, bx + 0.055, -9.42, -9.24, 9.06, 9.26, mat_idx=MAT_STONE)
        bx += 0.60
    # East & West 2F faces brackets
    by = -8.40
    while by <= 8.41:
        for sx in (-1, 1):
            x0 = sx * 7.50
            x1 = sx * 7.74
            add_box(bm, min(x0, x1), max(x0, x1), by - 0.06, by + 0.06, 9.04, 9.26, mat_idx=MAT_STONE)
        by += 0.65

    # ------------------------------------------------------------------
    # 2. South Pediment Neoclassical Relief Scrolls Flanking Clock & Crisp Bezel (03, 15, 21)
    # ------------------------------------------------------------------
    # Bolder stepped outer clock bezel ring + center boss aligned with projecting gable spur (Y=-9.66, Z=10.30)
    add_cylinder_y(bm, 0.0, -9.74, -9.58, 10.30, radius=0.63, segs=24, mat_idx=MAT_STONE)
    add_cylinder_y(bm, 0.0, -9.76, -9.62, 10.30, radius=0.56, segs=24, mat_idx=MAT_IRON)
    add_cylinder_y(bm, 0.0, -9.775, -9.68, 10.30, radius=0.49, segs=24, mat_idx=MAT_CLOCK_FACE)
    add_cylinder_y(bm, 0.0, -9.795, -9.76, 10.30, radius=0.055, segs=12, mat_idx=MAT_IRON)
    # Re-project bolder clock hands cleanly in front of dial at Y=-9.788
    add_beam(bm, (0.0, -9.788, 10.30), (-0.24, -9.788, 10.51), radius=0.032, segs=6, mat_idx=MAT_IRON)
    add_beam(bm, (0.0, -9.788, 10.30), (0.34, -9.788, 10.48), radius=0.025, segs=6, mat_idx=MAT_IRON)
    for h in range(12):
        ang = 2.0 * math.pi * h / 12.0
        r_in = 0.34 if (h % 3 == 0) else 0.37
        rad = 0.022 if (h % 3 == 0) else 0.015
        tx0, tz0 = r_in * math.sin(ang), 10.30 + r_in * math.cos(ang)
        tx1, tz1 = 0.45 * math.sin(ang), 10.30 + 0.45 * math.cos(ang)
        add_beam(bm, (tx0, -9.785, tz0), (tx1, -9.785, tz1), radius=rad, segs=4, mat_idx=MAT_IRON)

    # Symmetric neoclassical scroll/garland reliefs flanking the clock inside tympanum
    for side in (-1, 1):
        add_beam(bm, (side * 0.68, -9.66, 10.02), (side * 2.05, -9.66, 9.84), radius=0.055, segs=6, mat_idx=MAT_STONE)
        add_beam(bm, (side * 0.72, -9.66, 10.30), (side * 1.40, -9.66, 10.18), radius=0.048, segs=6, mat_idx=MAT_STONE)
        add_cylinder_y(bm, side * 0.98, -9.70, -9.61, 10.05, radius=0.14, segs=12, mat_idx=MAT_STONE)
        add_cylinder_y(bm, side * 1.52, -9.70, -9.61, 9.94, radius=0.11, segs=12, mat_idx=MAT_STONE)
        add_cylinder_y(bm, side * 2.00, -9.69, -9.61, 9.84, radius=0.08, segs=10, mat_idx=MAT_STONE)

    # ------------------------------------------------------------------
    # 3. Veranda SW & SE Corner Wraps (21)
    # ------------------------------------------------------------------
    # SW Corner wrap at West end of West 1F Wing (X: -18.05..-17.50)
    add_box(bm, -18.00, -17.82, -9.80, -9.62, 0.0, 3.72, mat_idx=MAT_WOOD_CREAM)
    add_y_brace_x(bm, -17.91, -9.71, 3.68, span=0.45, drop=0.62, mat_idx=MAT_WOOD_CREAM)
    add_beam(bm, (-17.91, -9.71, 3.06), (-17.91, -9.15, 3.68), radius=0.04, segs=6, mat_idx=MAT_WOOD_CREAM)
    # Return hipped eave fascia & valance on SW corner West edge
    add_box(bm, -18.08, -18.00, -9.95, -6.55, 3.62, 3.76, mat_idx=MAT_WOOD_CREAM)

    # SE Corner wrap at East end of East Arrival Hall Veranda (X: 44.50..45.05)
    add_box(bm, 44.78, 44.96, -9.80, -9.62, 0.0, 3.72, mat_idx=MAT_WOOD_CREAM)
    add_beam(bm, (44.87, -9.71, 3.06), (44.32, -9.71, 3.68), radius=0.04, segs=6, mat_idx=MAT_WOOD_CREAM)
    add_beam(bm, (44.87, -9.71, 3.06), (44.87, -9.15, 3.68), radius=0.04, segs=6, mat_idx=MAT_WOOD_CREAM)
    add_box(bm, 44.96, 45.04, -9.95, -6.45, 3.62, 3.76, mat_idx=MAT_WOOD_CREAM)

    # ------------------------------------------------------------------
    # 4. Rainwater Downspouts (雨水管) at Key Brick Corners
    # ------------------------------------------------------------------
    # Central 2F Pavilion 4 corners (Z = 0.0..9.35)
    for sx in (-1, 1):
        for sy in (-1, 1):
            dx = sx * 7.58
            dy = sy * 8.82
            add_cylinder_z(bm, dx, dy, 0.15, 9.30, 0.048, segs=8, mat_idx=MAT_IRON)
            # Top collector hopper box
            add_box(bm, dx - 0.11, dx + 0.11, dy - 0.11, dy + 0.11, 9.08, 9.34, mat_idx=MAT_IRON)
            # Wall strap collars
            for hz in (2.2, 4.8, 7.2):
                add_box(bm, dx - 0.07, dx + 0.07, dy - 0.07, dy + 0.07, hz, hz + 0.08, mat_idx=MAT_IRON)
            # Bottom shoe elbow
            add_beam(bm, (dx, dy, 0.22), (dx + sx * 0.16, dy + sy * 0.16, 0.04), radius=0.048, segs=6, mat_idx=MAT_IRON)
    # 1F Wing outer corners & East Hall East corners (Z = 0.0..4.85)
    for dx, dy in ((-17.56, -6.60), (-17.56, 6.50), (17.56, -6.60), (44.58, -6.50), (44.58, 7.00)):
        add_cylinder_z(bm, dx, dy, 0.12, 4.82, 0.042, segs=8, mat_idx=MAT_IRON)
        add_box(bm, dx - 0.09, dx + 0.09, dy - 0.09, dy + 0.09, 4.66, 4.88, mat_idx=MAT_IRON)

    # (Note: Dense parallel 3D 棧瓦 tile ribs on all 4 hip slopes of Central 2F, 1F Wings & East Hall are now built directly inside add_hip_roof!)

    # ------------------------------------------------------------------
    # 6. Platform 1 & Platform 2 Hanging Station Nameboard Frames (臺北)
    # ------------------------------------------------------------------
    for px in (-8.0, 16.0):
        # Platform 1 hanging nameboard (Y=11.35, Z=3.15..3.72)
        add_box(bm, px - 0.66, px + 0.66, 11.31, 11.39, 3.15, 3.72, mat_idx=MAT_IRON)
        add_cylinder_z(bm, px - 0.48, 11.35, 3.72, 4.28, 0.016, segs=6, mat_idx=MAT_IRON)
        add_cylinder_z(bm, px + 0.48, 11.35, 3.72, 4.28, 0.016, segs=6, mat_idx=MAT_IRON)
        # Platform 2 hanging nameboard (Y=25.00, Z=3.05..3.62)
        add_box(bm, px - 0.66, px + 0.66, 24.96, 25.04, 3.05, 3.62, mat_idx=MAT_IRON)
        add_cylinder_z(bm, px - 0.48, 25.00, 3.62, 4.18, 0.016, segs=6, mat_idx=MAT_IRON)
        add_cylinder_z(bm, px + 0.48, 25.00, 3.62, 4.18, 0.016, segs=6, mat_idx=MAT_IRON)


def create_textured_sign_mesh(name, quads_spec, mat, collection):
    """
    Create a crisp UV-mapped 0..1 quad mesh object for vintage signage (スバ營局 → & 臺北).
    quads_spec: list of (x0, x1, y_pos, z0, z1, normal_y) where normal_y = -1 (South) or +1 (North).
    """
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    for x0, x1, y_pos, z0, z1, ny in quads_spec:
        if ny < 0:
            # Facing South (-Y): left is x0 (u=0), right is x1 (u=1)
            v0 = bm.verts.new((x0, y_pos, z0))
            v1 = bm.verts.new((x1, y_pos, z0))
            v2 = bm.verts.new((x1, y_pos, z1))
            v3 = bm.verts.new((x0, y_pos, z1))
            f = bm.faces.new((v0, v1, v2, v3))
        else:
            # Facing North (+Y): left is x1 (u=0), right is x0 (u=1)
            v0 = bm.verts.new((x1, y_pos, z0))
            v1 = bm.verts.new((x0, y_pos, z0))
            v2 = bm.verts.new((x0, y_pos, z1))
            v3 = bm.verts.new((x1, y_pos, z1))
            f = bm.faces.new((v0, v1, v2, v3))
        uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
        for loop, uv in zip(f.loops, uvs):
            loop[uv_layer].uv = uv
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    collection.objects.link(obj)
    return obj


def _load_image_cached(rel_path, colorspace="sRGB"):
    full_p = os.path.join(REPO_ROOT, rel_path)
    if not os.path.isfile(full_p):
        return None
    name = os.path.basename(full_p)
    img = bpy.data.images.get(name)
    if img is None:
        img = bpy.data.images.load(full_p)
    img.colorspace_settings.name = colorspace
    return img


def _build_pbr_nodes(mat, pbr_entry, tint_rgb, tint_fac=0.55, uv_scale=1.0,
                     rough_mult=1.0, metallic=0.0, normal_str=0.65,
                     blend_mode="MIX", hsv_sat=1.0, hsv_val=1.0,
                     wave_scale=0.0, wave_str=0.0):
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

    # Albedo + historical 1938 HSV & MULTIPLY/MIX calibration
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

        # Multiply AO if available
        ao_img = _load_image_cached(files["ao"], "Non-Color") if "ao" in files else None
        if ao_img:
            tex_ao = nt.nodes.new("ShaderNodeTexImage")
            tex_ao.image = ao_img
            nt.links.new(mapping.outputs["Vector"], tex_ao.inputs["Vector"])
            mix_ao = nt.nodes.new("ShaderNodeMix")
            mix_ao.data_type = "RGBA"
            mix_ao.blend_type = "MULTIPLY"
            mix_ao.inputs["Factor"].default_value = 0.50
            nt.links.new(mix_c.outputs["Result"], mix_ao.inputs["A"])
            nt.links.new(tex_ao.outputs["Color"], mix_ao.inputs["B"])
            nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])
        else:
            nt.links.new(mix_c.outputs["Result"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (tint_rgb[0], tint_rgb[1], tint_rgb[2], 1.0)

    # Roughness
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

    # Normal Map + optional procedural Wave Bump (for 棧瓦 vertical tile ribs & corrugated galvanized metal)
    norm_img = _load_image_cached(files["normal"], "Non-Color") if "normal" in files else None
    last_norm_out = None
    if norm_img and normal_str > 0.0:
        tex_n = nt.nodes.new("ShaderNodeTexImage")
        tex_n.image = norm_img
        nt.links.new(mapping.outputs["Vector"], tex_n.inputs["Vector"])
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = normal_str
        nt.links.new(tex_n.outputs["Color"], nmap.inputs["Color"])
        last_norm_out = nmap.outputs["Normal"]

    if wave_scale > 0.0 and wave_str > 0.0:
        wave = nt.nodes.new("ShaderNodeTexWave")
        wave.wave_type = "BANDS"
        wave.bands_direction = "X"
        wave.wave_profile = "SIN"
        wave.inputs["Scale"].default_value = wave_scale
        wave.inputs["Distortion"].default_value = 0.0
        nt.links.new(tex_coord.outputs["Object"], wave.inputs["Vector"])
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = wave_str
        bump.inputs["Distance"].default_value = 0.04
        nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
        if last_norm_out is not None:
            nt.links.new(last_norm_out, bump.inputs["Normal"])
        last_norm_out = bump.outputs["Normal"]

    if last_norm_out is not None:
        nt.links.new(last_norm_out, bsdf.inputs["Normal"])


def _build_sign_material(mat, rel_img_path, fallback_rgb):
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Roughness"].default_value = 0.45
    img = _load_image_cached(rel_img_path, "sRGB")
    if img:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        tex.extension = "CLIP"
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (fallback_rgb[0], fallback_rgb[1], fallback_rgb[2], 1.0)


def setup_materials(use_pbr=False):
    mats = []
    pbr_data = {}
    if use_pbr and os.path.isfile(PBR_MANIFEST):
        with open(PBR_MANIFEST, "r", encoding="utf-8") as f:
            pbr_data = json.load(f)

    # Calibrated 1938 Linear RGB + MULTIPLY/HSV specs
    # tuple: (pbr_key, tint_rgb, tint_fac, uv_scale, rough_mult, metallic, normal_str, blend_mode, hsv_sat, hsv_val, wave_scale, wave_str)
    pbr_specs = {
        MAT_BRICK: ("red_brick", (0.48, 0.145, 0.095), 0.82, 1.35, 1.05, 0.0, 0.72, "MULTIPLY", 1.12, 0.62, 0.0, 0.0),
        MAT_STONE: ("washed_stucco", (0.58, 0.54, 0.47), 0.68, 0.90, 0.95, 0.0, 0.40, "MIX", 0.35, 0.85, 0.0, 0.0),
        MAT_STONE_WEATHERED: ("gray_granite", (0.44, 0.41, 0.36), 0.62, 1.10, 1.00, 0.0, 0.45, "MIX", 0.30, 0.80, 0.0, 0.0),
        MAT_ROOF_TILE: ("black_slate", (0.14, 0.155, 0.175), 0.88, 1.85, 0.82, 0.06, 0.80, "MULTIPLY", 0.15, 0.34, 18.0, 0.35),
        MAT_IRON: (None, (0.022, 0.025, 0.029), 1.0, 1.0, 0.58, 0.78, 0.0, "MIX", 1.0, 1.0, 0.0, 0.0),
        MAT_WOOD_DARK: ("dark_wood", (0.16, 0.12, 0.10), 0.80, 1.20, 0.95, 0.0, 0.50, "MULTIPLY", 0.38, 0.34, 0.0, 0.0),
        MAT_WOOD_CREAM: ("washed_stucco", (0.48, 0.44, 0.37), 0.74, 1.0, 0.88, 0.0, 0.22, "MIX", 0.25, 0.78, 0.0, 0.0),
        MAT_GALV_ROOF: ("gray_granite", (0.20, 0.22, 0.24), 0.75, 1.50, 0.62, 0.35, 0.22, "MIX", 0.08, 0.90, 26.0, 0.22),
        MAT_GLASS: (None, (0.018, 0.034, 0.050), 1.0, 1.0, 0.12, 0.0, 0.0, "MIX", 1.0, 1.0, 0.0, 0.0),
        MAT_GROUND_PLAZA: ("gray_granite", (0.22, 0.21, 0.19), 0.60, 0.40, 1.10, 0.0, 0.45, "MIX", 0.25, 0.78, 0.0, 0.0),
        MAT_BALLAST: ("gray_granite", (0.085, 0.080, 0.075), 0.65, 1.50, 1.20, 0.0, 0.85, "MULTIPLY", 0.20, 0.55, 0.0, 0.0),
        MAT_PLATFORM: ("washed_stucco", (0.24, 0.23, 0.21), 0.58, 0.65, 1.10, 0.0, 0.45, "MIX", 0.20, 0.76, 0.0, 0.0),
        MAT_CLOCK_FACE: (None, (0.82, 0.79, 0.72), 1.0, 1.0, 0.45, 0.0, 0.0, "MIX", 1.0, 1.0, 0.0, 0.0),
        MAT_LANTERN_GLOW: (None, (0.95, 0.90, 0.72), 1.0, 1.0, 0.25, 0.0, 0.0, "MIX", 1.0, 1.0, 0.0, 0.0),
        MAT_SIGN_BOARD: (None, (0.018, 0.022, 0.028), 1.0, 1.0, 0.55, 0.0, 0.0, "MIX", 1.0, 1.0, 0.0, 0.0),
        MAT_RAIL_STEEL: (None, (0.16, 0.15, 0.14), 1.0, 1.0, 0.46, 0.85, 0.0, "MIX", 1.0, 1.0, 0.0, 0.0),
    }

    for idx, name in enumerate(MAT_NAMES):
        mat = bpy.data.materials.new(name=name)
        mat.diffuse_color = MAT_WORKBENCH_COLORS[idx]
        mat.use_nodes = True
        if use_pbr:
            if idx == MAT_SIGN_BUS:
                _build_sign_material(mat, "outbox/v5_run/station_2ndgen/textures/sign_bus_1938.png", (0.03, 0.04, 0.05))
            elif idx == MAT_SIGN_PLATFORM:
                _build_sign_material(mat, "outbox/v5_run/station_2ndgen/textures/sign_platform_taihoku.png", (0.75, 0.72, 0.65))
            else:
                pbr_key, rgb, tfac, uvs, rmult, met, nstr, bmode, hsat, hval, wsc, wstr = pbr_specs[idx]
                _build_pbr_nodes(mat, pbr_data.get(pbr_key) if pbr_key else None,
                                 rgb, tint_fac=tfac, uv_scale=uvs,
                                 rough_mult=rmult, metallic=met, normal_str=nstr,
                                 blend_mode=bmode, hsv_sat=hsat, hsv_val=hval,
                                 wave_scale=wsc, wave_str=wstr)
                if idx == MAT_LANTERN_GLOW:
                    bsdf = mat.node_tree.nodes.get("Principled BSDF")
                    if bsdf:
                        bsdf.inputs["Emission Color"].default_value = (1.0, 0.90, 0.68, 1.0)
                        bsdf.inputs["Emission Strength"].default_value = 1.2
                elif idx == MAT_GLASS:
                    bsdf = mat.node_tree.nodes.get("Principled BSDF")
                    if bsdf:
                        bsdf.inputs["IOR"].default_value = 1.52
                        bsdf.inputs["Specular IOR Level"].default_value = 0.85
        else:
            bsdf = mat.node_tree.nodes.get("Principled BSDF")
            if bsdf:
                bsdf.inputs["Base Color"].default_value = MAT_WORKBENCH_COLORS[idx]
                bsdf.inputs["Roughness"].default_value = 0.75
        mats.append(mat)
    return mats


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

    # Calibrated Physical Nishita Sky for 1938 subtropical Taipei daylight (no overexposure!)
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
    sky.sun_elevation = math.radians(36.0)
    sky.sun_rotation = math.radians(218.0)
    sky.air_density = 1.25
    sky.dust_density = 1.35
    bg.inputs["Strength"].default_value = 0.075
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Color management
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = -0.20


def create_camera(name, loc, target, lens=35.0, ortho_scale=None):
    cam_data = bpy.data.cameras.new(name)
    if ortho_scale is not None:
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = ortho_scale
    else:
        cam_data.lens = lens
    cam_data.clip_start = 0.2
    cam_data.clip_end = 600.0
    cam_obj = bpy.data.objects.new(name, cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    cam_obj.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    up_axis = "Y"
    if abs(direction.normalized().z) > 0.99:
        # Top-down ortho: North (+Y) is up on screen
        cam_obj.rotation_euler = (0.0, 0.0, 0.0)
    else:
        cam_obj.rotation_euler = direction.to_track_quat("-Z", up_axis).to_euler()
    return cam_obj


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
    scene.world.color = (0.76, 0.80, 0.85)


def render_4_views(scene, round_num):
    os.makedirs(OUT_DIR, exist_ok=True)
    if round_num == 7:
        # Round 7 dedicated closeup seam-verification cameras (Workbench + Cavity)
        views = [
            ("r7_01_close_pediment_quoins.png", (-12.5, -22.5, 10.2), (-1.5, -7.5, 8.2), 45.0),
            ("r7_02_close_west_fence_wrap.png", (-28.0, -24.0, 6.0), (-25.5, -5.0, 2.8), 38.0),
            ("r7_03_close_east_monitors_se.png", (52.0, -24.0, 12.5), (31.0, -1.0, 4.8), 36.0),
            ("r7_04_close_footbridge_stairs.png", (70.0, 18.0, 14.0), (49.0, 18.0, 3.2), 36.0),
        ]
    elif round_num in (4, 8, 9):
        views = [
            (f"r{round_num}_01_south_front.png", (1.0, -48.0, 9.5), (1.0, 0.0, 5.4), 35.0),
            (f"r{round_num}_02_sw_core_close.png", (-24.0, -28.0, 9.2), (0.0, -4.0, 5.8), 38.0),
            (f"r{round_num}_03_north_rear.png", (38.0, 54.0, 15.5), (10.0, 8.0, 5.0), 30.0),
            (f"r{round_num}_04_aerial.png", (68.0, -56.0, 48.0), (10.0, 8.0, 3.5), 32.0),
        ]
    else:
        views = [
            (f"r{round_num}_01_south_front.png", (1.5, -50.0, 9.5), (1.5, 0.0, 5.3), 35.0),
            (f"r{round_num}_02_sw_hero.png", (-28.0, -32.0, 10.5), (2.0, -2.0, 5.4), 36.0),
            (f"r{round_num}_03_north_rear.png", (38.0, 54.0, 15.5), (10.0, 8.0, 5.0), 30.0),
            (f"r{round_num}_04_aerial.png", (66.0, -60.0, 52.0), (8.0, 8.0, 3.5), 30.0),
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


def render_gate_views(scene):
    """Mandatory Pre-Colab 6-View Historical Cross-Check Gate + 2 Closeups (Cycles CPU 16 spp)."""
    os.makedirs(OUT_DIR, exist_ok=True)
    gate_views = [
        ("gate_01_south_front_ortho.png", (0.0, -56.0, 6.2), (0.0, 0.0, 5.4), 42.0, None),
        ("gate_02_east_side.png", (64.0, -34.0, 12.5), (18.0, 0.0, 4.8), 32.0, None),
        ("gate_03_west_side.png", (-54.0, -32.0, 11.5), (-8.0, 0.0, 4.8), 32.0, None),
        ("gate_04_north_rear_trackside.png", (34.0, 52.0, 14.5), (10.0, 10.0, 4.5), 30.0, None),
        ("gate_05_aerial_3q.png", (74.0, -48.0, 46.0), (12.0, 10.0, 3.0), 34.0, None),
        ("gate_06_top_down_roof.png", (10.0, 10.0, 120.0), (10.0, 10.0, 0.0), 35.0, 112.0),
        ("gate_07_close_portecochere.png", (-11.0, -24.0, 6.8), (2.2, -8.5, 5.8), 42.0, None),
        ("gate_08_close_north_footbridge.png", (64.0, 42.0, 15.0), (38.0, 16.0, 3.8), 34.0, None),
    ]
    out_paths = []
    for fname, loc, tgt, lens, ortho_sc in gate_views:
        cam = create_camera(fname, loc, tgt, lens=lens, ortho_scale=ortho_sc)
        scene.camera = cam
        out_p = os.path.join(OUT_DIR, fname)
        scene.render.filepath = out_p
        bpy.ops.render.render(write_still=True)
        out_paths.append(out_p)
    return out_paths


def main():
    args = parse_args()
    clear_scene()
    scene = bpy.context.scene

    mats = setup_materials(use_pbr=(args.round in (4, 8, 9) or args.gate or args.export_final))

    bm = bmesh.new()
    build_core_massing_r1(bm, round_num=args.round)
    if args.round >= 2:
        build_facades_and_carvings_r2(bm)
    if args.round >= 3:
        build_meiji_polish_r3(bm)
    if args.round >= 6:
        build_stage2_craftsmanship_r6(bm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    generate_box_uvs(bm, scale=0.25)

    mesh = bpy.data.meshes.new("Taihoku_Station_2ndGen_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Taihoku_Station_2ndGen", mesh)
    scene.collection.objects.link(obj)
    for m in mats:
        obj.data.materials.append(m)

    if args.round >= 6:
        # Dedicated UV-mapped vintage signage quads (スバ營局 → & 臺北)
        create_textured_sign_mesh(
            "Sign_Bus_1938_Face",
            [
                (10.18, 11.72, -9.772, 2.77, 3.30, -1),
                (10.18, 11.72, -9.648, 2.77, 3.30, 1),
            ],
            mats[MAT_SIGN_BUS],
            scene.collection,
        )
        plat_quads = []
        for px in (-8.0, 16.0):
            plat_quads.append((px - 0.62, px + 0.62, 11.298, 3.18, 3.69, -1))
            plat_quads.append((px - 0.62, px + 0.62, 11.402, 3.18, 3.69, 1))
            plat_quads.append((px - 0.62, px + 0.62, 24.948, 3.08, 3.59, -1))
            plat_quads.append((px - 0.62, px + 0.62, 25.052, 3.08, 3.59, 1))
        create_textured_sign_mesh(
            "Sign_Platform_Taihoku_Faces",
            plat_quads,
            mats[MAT_SIGN_PLATFORM],
            scene.collection,
        )

    if args.round in (4, 8, 9) or args.gate:
        setup_cycles_render(scene)
    else:
        setup_workbench_render(scene)

    if args.save_blend:
        os.makedirs(OUT_DIR, exist_ok=True)
        blend_p = os.path.join(OUT_DIR, f"station_2ndgen_r{args.round}.blend")
        bpy.ops.wm.save_as_mainfile(filepath=blend_p)
        print(f"[SAVED] {blend_p}")

    if args.export_final:
        os.makedirs(OUT_DIR, exist_ok=True)
        bpy.ops.file.pack_all()
        packed_imgs = [img.name for img in bpy.data.images if img.packed_file]
        final_p = os.path.join(OUT_DIR, "final_station_2ndgen_packed.blend")
        bpy.ops.wm.save_as_mainfile(filepath=final_p)
        print(f"[FINAL_PACKED_EXPORT] {final_p}")
        print(f"[PACKED_IMAGE_COUNT] {len(packed_imgs)} -> {packed_imgs}")

    if args.gate:
        render_gate_views(scene)
    elif not args.export_final:
        render_4_views(scene, args.round)


if __name__ == "__main__":
    main()
