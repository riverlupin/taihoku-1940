"""
Taipei Guest House / 臺灣總督官邸 (臺北賓館, 1901 / 1913 Moriyama Matsunosuke Baroque Remodel)
v5 Master Sculpting Script (10-Round Iterative Campaign — NO GPU/Cycles Baking, 0 CU)

Exact OSM Way 1050800283 aligned footprint:
  W = 58.42 m (East-West, X in [-29.2, +29.2])
  D = 41.24 m (North-South, Y in [-20.6, +20.6], South main front = -Y, North garden = +Y)
"""

import os
import sys
import math
import argparse
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import lib_baroque_ornaments as bo

# ---------------------------------------------------------------------------
# Material Palette (1940 Historical Palette verified from 48 exterior/aerial refs)
# ---------------------------------------------------------------------------
MAT_SPECS = [
    ("WashStone_Main",     (0.74, 0.75, 0.72, 1.0), 0.72, 0.0),  # 0: Warm pale-grey granite/wash-stone
    ("WashStone_Ornament", (0.82, 0.83, 0.80, 1.0), 0.64, 0.0),  # 1: Brighter carved Baroque relief & capitals
    ("Plinth_Ashlar",      (0.53, 0.54, 0.52, 1.0), 0.80, 0.0),  # 2: Darker rusticated ashlar basement plinth
    ("Stucco_Veranda",     (0.91, 0.90, 0.87, 1.0), 0.78, 0.0),  # 3: Clean cream-white inner veranda walls
    ("Bronze_Iron",        (0.16, 0.15, 0.14, 1.0), 0.40, 0.68), # 4: Cast-iron cresting, finials, vent grilles
    ("Slate_Mansard",      (0.21, 0.24, 0.28, 1.0), 0.56, 0.08), # 5: Charcoal-blue fish-scale slate Mansard roof
    ("Copper_Patina",      (0.36, 0.53, 0.47, 1.0), 0.44, 0.55), # 6: Oxidized copper-green upper decks & domes
    ("Wood_Mahogany",      (0.31, 0.16, 0.09, 1.0), 0.50, 0.0),  # 7: Dark-brown louvered doors, shutters, pergola
    ("Glass_Dark",         (0.09, 0.13, 0.18, 1.0), 0.10, 0.22), # 8: Deep reflective window glass
    ("Dormer_Bronze",      (0.27, 0.21, 0.18, 1.0), 0.46, 0.35), # 9: Weathered bronze-copper Mansard dormer casings
    ("Terrace_Granite",    (0.65, 0.66, 0.64, 1.0), 0.76, 0.0),  # 10: Granite steps & terrace paving
    ("Recess_Shadow",      (0.05, 0.05, 0.06, 1.0), 0.90, 0.0),  # 11: Deep shadow interior recess
]

Z_PLINTH = 1.05       # Rusticated ashlar basement plinth top
Z_1F_TOP = 6.25       # 1F arcade entablature / 2F floor slab
Z_2F_TOP = 11.45      # 2F main cornice / roof eave
Z_PARAPET = 12.35     # Stone parapet top


def setup_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.light = 'STUDIO'
    scene.display.shading.studio_light = 'outdoor.sl'
    scene.display.shading.color_type = 'MATERIAL'
    scene.display.shading.show_shadows = True
    scene.display.shading.shadow_intensity = 0.55
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = 'BOTH'
    scene.display.shading.cavity_ridge_factor = 0.70
    scene.display.shading.cavity_valley_factor = 0.85
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    if not scene.world:
        scene.world = bpy.data.worlds.new("World")
    scene.world.color = (0.76, 0.84, 0.93)
    return scene


def create_materials():
    mats = []
    for name, col, rough, metal in MAT_SPECS:
        m = bpy.data.materials.new(name)
        m.diffuse_color = col
        m.roughness = rough
        m.metallic = metal
        mats.append(m)
    return mats


# ---------------------------------------------------------------------------
# Low-Level Geometry Primitives
# ---------------------------------------------------------------------------
def add_box(bm, cx, cy, cz, sx, sy, sz, mat_idx=0, rot_z=0.0):
    m = Matrix.Translation((cx, cy, cz))
    if abs(rot_z) > 1e-6:
        m = m @ Euler((0, 0, rot_z), 'XYZ').to_matrix().to_4x4()
    m = m @ Matrix.Diagonal((sx, sy, sz, 1.0))
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    for v in res["verts"]:
        for f in v.link_faces:
            f.material_index = mat_idx


def add_prism_xy(bm, pts_xy, z0, z1, mat_idx=0):
    bot = [bm.verts.new(Vector((x, y, z0))) for x, y in pts_xy]
    top = [bm.verts.new(Vector((x, y, z1))) for x, y in pts_xy]
    try:
        fb = bm.faces.new(list(reversed(bot))); fb.material_index = mat_idx
        ft = bm.faces.new(top); ft.material_index = mat_idx
    except ValueError:
        pass
    n = len(pts_xy)
    for i in range(n):
        inext = (i + 1) % n
        try:
            fs = bm.faces.new((bot[i], bot[inext], top[inext], top[i]))
            fs.material_index = mat_idx
        except ValueError:
            pass


def add_rustication_bands(bm, p0, p1, normal_dir, z0, z1, pitch=0.46, depth=0.055, mat_idx=0):
    """Add crisp horizontal stone rustication courses along a wall segment (signature Guest House texture)."""
    v0 = Vector((p0[0], p0[1], 0.0))
    v1 = Vector((p1[0], p1[1], 0.0))
    dv = v1 - v0
    L = dv.length
    if L < 0.2:
        return
    n = Vector((normal_dir[0], normal_dir[1], 0.0)).normalized()
    ang = math.atan2(dv.y, dv.x)
    mid = (v0 + v1) * 0.5 + n * (depth * 0.5)
    z = z0 + pitch * 0.5
    while z < z1 - 0.10:
        add_box(bm, mid.x, mid.y, z, L, depth, pitch * 0.78, mat_idx=mat_idx, rot_z=ang)
        z += pitch


def add_1f_arcade_run(bm, p_start, p_end, normal_dir, n_bays, wall_thick=0.72,
                      z_bot=Z_PLINTH, z_top=Z_1F_TOP - 0.55,
                      pier_w=0.92, mat_stone=0, mat_orn=1, mat_iron=4):
    """
    Build a true hollow 1F rusticated semicircular stone arcade:
    - Solid rusticated piers with molded impost caps
    - Semicircular arched spandrels (true open arches!)
    - Sculpted radial voussoirs & proud Baroque keystones (via lib_baroque_ornaments)
    - Basement vent grilles directly below each arch bay in the ashlar plinth
    """
    v0 = Vector((p_start[0], p_start[1], 0.0))
    v1 = Vector((p_end[0], p_end[1], 0.0))
    dv = v1 - v0
    L = dv.length
    t_dir = dv.normalized()
    n = Vector((normal_dir[0], normal_dir[1], 0.0)).normalized()
    ang = math.atan2(dv.y, dv.x)
    bay_w = L / n_bays
    arch_span = max(1.0, bay_w - pier_w)
    arch_r = arch_span * 0.5
    z_spring = z_top - arch_r - 0.52
    h_pier = z_spring - z_bot

    # 1. Piers (n_bays + 1)
    for i in range(n_bays + 1):
        pw = pier_w if (0 < i < n_bays) else pier_w * 0.85
        offset = i * bay_w
        if i == 0:
            offset += pw * 0.5
        elif i == n_bays:
            offset -= pw * 0.5
        pc = v0 + t_dir * offset
        add_box(bm, pc.x, pc.y, (z_bot + z_top) * 0.5, pw, wall_thick, z_top - z_bot, mat_stone, rot_z=ang)
        # Rustication courses on pier exterior
        p_a = pc - t_dir * (pw * 0.5) + n * (wall_thick * 0.5)
        p_b = pc + t_dir * (pw * 0.5) + n * (wall_thick * 0.5)
        add_rustication_bands(bm, p_a, p_b, n, z_bot + 0.08, z_spring - 0.12, pitch=0.44, depth=0.06, mat_idx=mat_stone)
        # Molded impost cap at arch springing
        add_box(bm, pc.x, pc.y, z_spring, pw + 0.16, wall_thick + 0.18, 0.22, mat_orn, rot_z=ang)

    # 2. Spandrels, true open arch soffit & radial voussoirs for each bay
    segs = 12
    for b in range(n_bays):
        bc = v0 + t_dir * ((b + 0.5) * bay_w)
        # Build spandrel blocks above arch curve up to z_top
        for s in range(segs):
            a0 = math.pi * s / segs
            a1 = math.pi * (s + 1) / segs
            x0, z0 = -arch_r * math.cos(a0), z_spring + arch_r * math.sin(a0)
            x1, z1 = -arch_r * math.cos(a1), z_spring + arch_r * math.sin(a1)
            # Quad from arch curve up to z_top on front & back faces of arcade wall
            pts_f = [
                bm.verts.new(Vector((bc.x, bc.y, 0.0)) + t_dir * x0 + n * (wall_thick * 0.5) + Vector((0, 0, z0))),
                bm.verts.new(Vector((bc.x, bc.y, 0.0)) + t_dir * x1 + n * (wall_thick * 0.5) + Vector((0, 0, z1))),
                bm.verts.new(Vector((bc.x, bc.y, 0.0)) + t_dir * x1 + n * (wall_thick * 0.5) + Vector((0, 0, z_top))),
                bm.verts.new(Vector((bc.x, bc.y, 0.0)) + t_dir * x0 + n * (wall_thick * 0.5) + Vector((0, 0, z_top))),
            ]
            pts_b = [
                bm.verts.new(Vector((bc.x, bc.y, 0.0)) + t_dir * x0 - n * (wall_thick * 0.5) + Vector((0, 0, z0))),
                bm.verts.new(Vector((bc.x, bc.y, 0.0)) + t_dir * x1 - n * (wall_thick * 0.5) + Vector((0, 0, z1))),
                bm.verts.new(Vector((bc.x, bc.y, 0.0)) + t_dir * x1 - n * (wall_thick * 0.5) + Vector((0, 0, z_top))),
                bm.verts.new(Vector((bc.x, bc.y, 0.0)) + t_dir * x0 - n * (wall_thick * 0.5) + Vector((0, 0, z_top))),
            ]
            try:
                f1 = bm.faces.new(pts_f); f1.material_index = mat_stone
                f2 = bm.faces.new(list(reversed(pts_b))); f2.material_index = mat_stone
                # Arch soffit (underside)
                f3 = bm.faces.new((pts_f[0], pts_b[0], pts_b[1], pts_f[1])); f3.material_index = mat_stone
                # Top edge
                f4 = bm.faces.new((pts_f[3], pts_f[2], pts_b[2], pts_b[3])); f4.material_index = mat_stone
            except ValueError:
                pass

        # Radial rusticated voussoirs & proud keystone on exterior face
        arch_center = Vector((bc.x, bc.y, z_spring)) + n * (wall_thick * 0.5 - 0.02)
        bo.add_arch_voussoirs(bm, arch_center, n, arch_r, thickness=0.26, depth=0.14,
                              n_stones=9, mat_stone=mat_stone, mat_keystone=mat_orn)

        # Basement vent grille in ashlar plinth below each bay
        vc = bc + n * (wall_thick * 0.5 + 0.06)
        add_box(bm, vc.x, vc.y, z_bot * 0.50, 0.95, 0.14, 0.52, mat_idx=11, rot_z=ang)
        add_box(bm, vc.x, vc.y, z_bot * 0.50 + 0.28, 1.08, 0.18, 0.08, mat_idx=mat_stone, rot_z=ang)
        for bar_i in range(-2, 3):
            bp = vc + t_dir * (bar_i * 0.18) + n * 0.05
            add_box(bm, bp.x, bp.y, z_bot * 0.50, 0.035, 0.04, 0.48, mat_idx=mat_iron, rot_z=ang)


def add_2f_paired_corinthian_run(bm, p_start, p_end, normal_dir, n_bays,
                                 z_floor=Z_1F_TOP, z_entab=Z_2F_TOP - 0.70,
                                 mat_stone=0, mat_orn=1):
    """
    Build the signature 1913 Moriyama Matsunosuke 2F open veranda colonnade:
    - Paired fluted Corinthian columns (with acanthus capitals & corner volutes)
    - Turned stone vase balustrades between each column pair
    - Sculpted Baroque floral/shell frieze cartouche medallion above EVERY column pair
    - Molded stone parapet wall & pier blocks above the 2F cornice
    """
    v0 = Vector((p_start[0], p_start[1], 0.0))
    v1 = Vector((p_end[0], p_end[1], 0.0))
    dv = v1 - v0
    L = dv.length
    t_dir = dv.normalized()
    n = Vector((normal_dir[0], normal_dir[1], 0.0)).normalized()
    ang = math.atan2(dv.y, dv.x)
    bay_w = L / n_bays
    col_h = z_entab - z_floor

    # 1. Paired fluted Corinthian columns + pedestals + frieze cartouches
    pair_sep = 0.62  # center-to-center spacing of each paired column
    for i in range(n_bays + 1):
        offset = i * bay_w
        if i == 0:
            offset += 0.52
        elif i == n_bays:
            offset -= 0.52
        pc = v0 + t_dir * offset
        # Shared stone pedestal die under each column pair
        add_box(bm, pc.x, pc.y, z_floor + 0.48, pair_sep + 0.65, 0.68, 0.96, mat_stone, rot_z=ang)
        add_box(bm, pc.x, pc.y, z_floor + 0.98, pair_sep + 0.78, 0.78, 0.12, mat_orn, rot_z=ang)
        # Left & right fluted Corinthian columns rising from pedestal top
        for side in (-0.5, 0.5):
            cp = pc + t_dir * (side * pair_sep)
            bo.add_corinthian_column(
                bm, (cp.x, cp.y, z_floor + 1.04), col_h - 1.04,
                radius=0.20, fluted=True, mat_stone=mat_stone, mat_ornament=mat_orn
            )
        # Sculpted Baroque floral cartouche medallion on frieze directly above each pair!
        frieze_pt = Vector((pc.x, pc.y, z_entab + 0.34)) + n * 0.38
        bo.add_frieze_cartouche(bm, frieze_pt, n, width=1.18, height=0.56, depth=0.22, mat_ornament=mat_orn)
        # Roof parapet pier block above each column pair
        pp = pc + n * 0.15
        add_box(bm, pp.x, pp.y, Z_2F_TOP + 0.82, 0.92, 0.48, 0.62, mat_stone, rot_z=ang)
        add_box(bm, pp.x, pp.y, Z_2F_TOP + 1.16, 1.04, 0.58, 0.12, mat_orn, rot_z=ang)

    # 2. Turned stone balustrades spanning between column pedestals + parapet coping
    for b in range(n_bays):
        off0 = b * bay_w + (0.52 if b == 0 else 0.0) + (pair_sep * 0.5 + 0.32)
        off1 = (b + 1) * bay_w - (0.52 if b == n_bays - 1 else 0.0) - (pair_sep * 0.5 + 0.32)
        if off1 - off0 > 0.35:
            p_a = v0 + t_dir * off0
            p_b = v0 + t_dir * off1
            bo.add_baluster_run(bm, (p_a.x, p_a.y), (p_b.x, p_b.y), z_floor,
                                height=0.98, spacing=0.25, mat_stone=mat_orn, rail_w=0.26)
            # Low recessed stone parapet wall between parapet piers
            mid = (p_a + p_b) * 0.5 + n * 0.15
            add_box(bm, mid.x, mid.y, Z_2F_TOP + 0.74, off1 - off0 + 0.12, 0.34, 0.44, mat_stone, rot_z=ang)


def add_window_unit(bm, center_pos, normal_dir, width, height, arched=False,
                    louvered=False, n_cols=2, n_rows=3, frame_depth=0.22,
                    mat_stone=0, mat_orn=1, mat_wood=7, mat_glass=8):
    """
    Build a crisp proud-reveal recessed window or French door (ZERO wall burial!):
    - Deep dark recess (+0.03), reflective glass (+0.07), mahogany frame & mullions (+0.11),
      optional wooden louvers, proud molded stone architrave, sill & optional keystone.
    """
    n = Vector((normal_dir[0], normal_dir[1], 0.0)).normalized()
    ang = math.atan2(n.y, n.x)
    rot = Euler((0, 0, ang), 'XYZ')
    xf = Matrix.Translation(Vector(center_pos)) @ rot.to_matrix().to_4x4()

    def lbox(lx, ly, lz, sx, sy, sz, mi):
        m = xf @ Matrix.Translation((lx, ly, lz)) @ Matrix.Diagonal((sx, sy, sz, 1.0))
        res = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
        for v in res["verts"]:
            for f in v.link_faces:
                f.material_index = mi

    hw, hh = width * 0.5, height * 0.5
    # Backing shadow + glass plane
    lbox(0.03, 0.0, 0.0, 0.04, width, height, 11)
    lbox(0.07, 0.0, 0.0, 0.04, width - 0.14, height - 0.14, mat_glass)

    # Outer mahogany frame
    lbox(0.11, -hw + 0.06, 0.0, 0.09, 0.11, height, mat_wood)
    lbox(0.11, +hw - 0.06, 0.0, 0.09, 0.11, height, mat_wood)
    lbox(0.11, 0.0, +hh - 0.06, 0.09, width, 0.11, mat_wood)
    lbox(0.11, 0.0, -hh + 0.06, 0.09, width, 0.11, mat_wood)

    # Mullions or Louvered slats
    if louvered:
        lbox(0.11, 0.0, 0.0, 0.08, 0.08, height - 0.12, mat_wood)
        n_slats = max(6, int(height / 0.18))
        for i in range(n_slats):
            sz = -hh + 0.14 + (i + 0.5) * (height - 0.28) / n_slats
            lbox(0.10, 0.0, sz, 0.06, width - 0.22, 0.06, mat_wood)
    else:
        for c in range(1, n_cols):
            ly = -hw + c * width / n_cols
            lbox(0.11, ly, 0.0, 0.07, 0.055, height - 0.16, mat_wood)
        for r in range(1, n_rows):
            lz = -hh + r * height / n_rows
            lbox(0.11, 0.0, lz, 0.07, width - 0.16, 0.055, mat_wood)

    # Proud stone side jambs, sill & lintel
    lbox(frame_depth * 0.5, -hw - 0.09, 0.0, frame_depth, 0.18, height + 0.12, mat_stone)
    lbox(frame_depth * 0.5, +hw + 0.09, 0.0, frame_depth, 0.18, height + 0.12, mat_stone)
    lbox(frame_depth * 0.65, 0.0, -hh - 0.10, frame_depth * 1.35, width + 0.48, 0.18, mat_orn)
    if arched:
        # True half-disk fanlight + radial stone arch voussoirs
        r = hw
        z_sp = hh - r * 0.15
        segs = 10
        for s in range(segs):
            a0 = math.pi * s / segs
            a1 = math.pi * (s + 1) / segs
            p0 = xf @ Vector((0.08, r * math.cos(a0), z_sp + r * math.sin(a0)))
            p1 = xf @ Vector((0.08, r * math.cos(a1), z_sp + r * math.sin(a1)))
            pc = xf @ Vector((0.08, 0.0, z_sp))
            try:
                f = bm.faces.new((bm.verts.new(pc), bm.verts.new(p0), bm.verts.new(p1)))
                f.material_index = mat_glass
            except ValueError:
                pass
        arch_c = xf @ Vector((0.06, 0.0, z_sp))
        bo.add_arch_voussoirs(bm, arch_c, n, r, thickness=0.22, depth=frame_depth,
                              n_stones=7, mat_stone=mat_stone, mat_keystone=mat_orn)
    else:
        lbox(frame_depth * 0.62, 0.0, +hh + 0.12, frame_depth * 1.25, width + 0.44, 0.22, mat_orn)
        # Central keystone block
        lbox(frame_depth * 0.75, 0.0, +hh + 0.14, frame_depth * 1.45, 0.28, 0.34, mat_orn)


def add_triangular_pediment(bm, center_pos, normal_dir, span_w, apex_h, depth=0.65,
                            mat_stone=0, mat_orn=1, with_relief=True):
    """Build a classical Baroque triangular pediment with deep raking cornices & optional tympanum relief."""
    n = Vector((normal_dir[0], normal_dir[1], 0.0)).normalized()
    ang = math.atan2(n.y, n.x)
    rot = Euler((0, 0, ang), 'XYZ')
    xf = Matrix.Translation(Vector(center_pos)) @ rot.to_matrix().to_4x4()

    hw = span_w * 0.5
    # Tympanum triangular backing prism
    f0 = bm.verts.new(xf @ Vector((depth * 0.45, -hw, 0.0)))
    f1 = bm.verts.new(xf @ Vector((depth * 0.45, +hw, 0.0)))
    f2 = bm.verts.new(xf @ Vector((depth * 0.45,  0.0, apex_h)))
    b0 = bm.verts.new(xf @ Vector((-0.25, -hw, 0.0)))
    b1 = bm.verts.new(xf @ Vector((-0.25, +hw, 0.0)))
    b2 = bm.verts.new(xf @ Vector((-0.25,  0.0, apex_h)))
    try:
        ft = bm.faces.new((f0, f1, f2)); ft.material_index = mat_stone
        bt = bm.faces.new((b0, b2, b1)); bt.material_index = mat_stone
        for (a, b, c, d) in [(f0, f1, b1, b0), (f1, f2, b2, b1), (f2, f0, b0, b2)]:
            fs = bm.faces.new((a, b, c, d)); fs.material_index = mat_stone
    except ValueError:
        pass

    # Horizontal base cornice
    m_base = xf @ Matrix.Translation((depth * 0.55, 0.0, -0.10)) @ Matrix.Diagonal((depth * 1.25, span_w + 0.60, 0.24, 1.0))
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=m_base)
    for v in res["verts"]:
        for f in v.link_faces:
            f.material_index = mat_orn

    # Left & Right raking cornice beams (quaternion-aligned to slope!)
    slope_len = math.hypot(hw + 0.28, apex_h + 0.14)
    for side in (-1.0, 1.0):
        p_eave = xf @ Vector((depth * 0.62, side * (hw + 0.22), -0.05))
        p_apex = xf @ Vector((depth * 0.62, 0.0, apex_h + 0.10))
        mid = (p_eave + p_apex) * 0.5
        d_vec = (p_apex - p_eave).normalized()
        q = d_vec.to_track_quat('X', 'Z')
        m_r = Matrix.Translation(mid) @ q.to_matrix().to_4x4() @ Matrix.Diagonal((slope_len, depth * 1.15, 0.30, 1.0))
        res = bmesh.ops.create_cube(bm, size=1.0, matrix=m_r)
        for v in res["verts"]:
            for f in v.link_faces:
                f.material_index = mat_orn

    if with_relief:
        relief_c = xf @ Vector((depth * 0.48, 0.0, 0.0))
        bo.add_pediment_relief(bm, relief_c, n, span_w * 0.88, apex_h * 0.85, depth=0.32, mat_ornament=mat_orn)


def add_central_grand_dormer(bm, cx, y_face, z_base, mat_dormer=9, mat_wood=7, mat_orn=1):
    """
    Sculpt the monumental central Baroque bronze-copper Mansard dormer (matching photo 74!):
    - Tall dark-wood louvered double shutter window
    - Paired classical dormer pilasters + flanking S-scroll Baroque cheek volutes
    - Curved segmental-arch Baroque hood pediment housing an oval sculpted cartouche medallion
    """
    w, h = 3.10, 4.35
    d = 1.65
    # Main dormer body extending into Mansard roof
    add_box(bm, cx, y_face + d * 0.45, z_base + h * 0.5, w, d, h, mat_dormer)
    # Recessed tall louvered mahogany shutter window on South face
    add_window_unit(bm, (cx, y_face - 0.02, z_base + h * 0.46), (0, -1),
                    width=1.78, height=3.15, arched=False, louvered=True,
                    frame_depth=0.22, mat_stone=mat_dormer, mat_orn=mat_dormer, mat_wood=mat_wood)
    # Paired vertical fluted bronze pilasters flanking the shutter
    for sx in (-1.0, 1.0):
        add_box(bm, cx + sx * 1.18, y_face - 0.14, z_base + h * 0.48, 0.32, 0.28, h * 0.86, mat_dormer)
        add_box(bm, cx + sx * 1.48, y_face - 0.06, z_base + h * 0.48, 0.22, 0.20, h * 0.80, mat_dormer)
        # Flanking Baroque S-scroll cheek volutes
        pts = [
            Vector((cx + sx * 1.55, y_face - 0.08, z_base + 0.25)),
            Vector((cx + sx * 2.15, y_face - 0.08, z_base + 0.55)),
            Vector((cx + sx * 1.95, y_face - 0.08, z_base + 1.65)),
            Vector((cx + sx * 1.68, y_face - 0.08, z_base + 2.85)),
            Vector((cx + sx * 1.50, y_face - 0.08, z_base + 3.65)),
        ]
        bo._add_tube_along_pts(bm, pts, [0.22, 0.20, 0.17, 0.14, 0.11], sides=7, mat_idx=mat_dormer)
    # Molded entablature cornice
    add_box(bm, cx, y_face + d * 0.35, z_base + h + 0.16, w + 0.85, d + 0.55, 0.34, mat_dormer)
    # Curved segmental-arch Baroque crowning hood + central oval cartouche!
    segs = 12
    arch_r = 1.45
    z_arch = z_base + h + 0.22
    for s in range(segs):
        a0 = math.pi * s / segs
        a1 = math.pi * (s + 1) / segs
        p0 = Vector((cx - arch_r * math.cos(a0), y_face - 0.24, z_arch + arch_r * 0.65 * math.sin(a0)))
        p1 = Vector((cx - arch_r * math.cos(a1), y_face - 0.24, z_arch + arch_r * 0.65 * math.sin(a1)))
        bo._add_tube_along_pts(bm, [p0, p1], 0.19, sides=6, mat_idx=mat_dormer)
    # Tympanum fill + proud oval bronze cartouche inside the arched hood
    add_box(bm, cx, y_face + 0.15, z_arch + 0.42, 2.35, 0.68, 0.76, mat_dormer)
    bo.add_frieze_cartouche(bm, (cx, y_face - 0.20, z_arch + 0.38), (0, -1),
                            width=1.25, height=0.72, depth=0.28, mat_ornament=mat_dormer)
    # Top finial sphere
    bo.add_stone_urn(bm, (cx, y_face - 0.10, z_arch + arch_r * 0.68), scale=0.45, mat_stone=mat_dormer)


def add_oculus_dormer(bm, center_pos, normal_dir, radius=0.68, mat_dormer=9, mat_glass=8):
    """Build a Baroque circular bull's-eye (oculus) Mansard dormer with arched bronze hood."""
    n = Vector((normal_dir[0], normal_dir[1], 0.0)).normalized()
    ang = math.atan2(n.y, n.x)
    rot = Euler((0, 0, ang), 'XYZ')
    xf = Matrix.Translation(Vector(center_pos)) @ rot.to_matrix().to_4x4()
    # Cylindrical bronze casing extending back into roof
    segs = 14
    p0 = xf @ Vector((-0.95, 0.0, 0.0))
    p1 = xf @ Vector((0.28, 0.0, 0.0))
    bo._add_tube_along_pts(bm, [p0, p1], radius + 0.16, sides=segs, mat_idx=mat_dormer, cap=True)
    # Dark glass oculus disk proud on front
    p_g0 = xf @ Vector((0.24, 0.0, 0.0))
    p_g1 = xf @ Vector((0.32, 0.0, 0.0))
    bo._add_tube_along_pts(bm, [p_g0, p_g1], radius * 0.78, sides=segs, mat_idx=mat_glass, cap=True)
    # Molded torus ring around glass
    ring_pts = [xf @ Vector((0.32, radius * 0.92 * math.cos(2 * math.pi * i / segs),
                             radius * 0.92 * math.sin(2 * math.pi * i / segs))) for i in range(segs + 1)]
    bo._add_tube_along_pts(bm, ring_pts, 0.12, sides=6, mat_idx=mat_dormer, cap=False)


def add_mansard_dormer(bm, base_pos, normal_dir, width=1.68, height=2.45,
                       arched_hood=False, mat_dormer=9, mat_wood=7, mat_glass=8):
    """
    Build a detailed French Second-Empire Baroque Mansard dormer (for South 3+3, North 4+1+2, East 2, West 2):
    - Dormer cheek walls extending deep into the Mansard slope
    - Molded pilasters & recessed multi-pane wooden casement window
    - Triangular pediment OR curved segmental Baroque hood with finial sphere
    """
    n = Vector((normal_dir[0], normal_dir[1], 0.0)).normalized()
    ang = math.atan2(n.y, n.x)
    rot = Euler((0, 0, ang), 'XYZ')
    xf = Matrix.Translation(Vector(base_pos)) @ rot.to_matrix().to_4x4()

    def lbox(lx, ly, lz, sx, sy, sz, mi):
        m = xf @ Matrix.Translation((lx, ly, lz)) @ Matrix.Diagonal((sx, sy, sz, 1.0))
        res = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
        for v in res["verts"]:
            for f in v.link_faces:
                f.material_index = mi

    d = 2.25
    # Main dormer box projecting out of Mansard slope
    lbox(-d * 0.42, 0.0, height * 0.5, d, width, height, mat_dormer)
    # Side pilasters
    for sy in (-1.0, 1.0):
        lbox(0.14, sy * (width * 0.44), height * 0.5, 0.24, 0.22, height * 0.92, mat_dormer)
    # Recessed window on front face
    win_c = xf @ Vector((0.12, 0.0, height * 0.48))
    add_window_unit(bm, win_c, n, width=width * 0.62, height=height * 0.74,
                    arched=arched_hood, n_cols=2, n_rows=3, frame_depth=0.14,
                    mat_stone=mat_dormer, mat_orn=mat_dormer, mat_wood=mat_wood, mat_glass=mat_glass)
    # Entablature & roof cap
    lbox(-d * 0.35, 0.0, height + 0.12, d + 0.35, width + 0.38, 0.22, mat_dormer)
    if arched_hood:
        # Curved semicircular Baroque hood pediment
        segs = 10
        r = width * 0.50
        for s in range(segs):
            a0 = math.pi * s / segs
            a1 = math.pi * (s + 1) / segs
            p0 = xf @ Vector((0.20, -r * math.cos(a0), height + 0.18 + r * 0.72 * math.sin(a0)))
            p1 = xf @ Vector((0.20, -r * math.cos(a1), height + 0.18 + r * 0.72 * math.sin(a1)))
            bo._add_tube_along_pts(bm, [p0, p1], 0.14, sides=6, mat_idx=mat_dormer, smooth_spline=False)
        lbox(-d * 0.30, 0.0, height + 0.42, d, width * 0.78, 0.48, mat_dormer)
        bo.add_stone_urn(bm, xf @ Vector((0.12, 0.0, height + 0.22 + r * 0.75)), scale=0.34, mat_stone=mat_dormer)
    else:
        # Classical triangular dormer pediment + pitched ridge roof extending back into Mansard
        ped_c = xf @ Vector((0.14, 0.0, height + 0.20))
        add_triangular_pediment(bm, ped_c, n, span_w=width + 0.36, apex_h=0.72, depth=0.32,
                                mat_stone=mat_dormer, mat_orn=mat_dormer, with_relief=False)
        # Pitched dormer ridge gable back into slope
        hw = (width + 0.22) * 0.5
        v_fl = bm.verts.new(xf @ Vector((0.15, -hw, height + 0.20)))
        v_fr = bm.verts.new(xf @ Vector((0.15, +hw, height + 0.20)))
        v_ft = bm.verts.new(xf @ Vector((0.15,  0.0, height + 0.90)))
        v_bl = bm.verts.new(xf @ Vector((-d * 0.95, -hw, height + 0.20)))
        v_br = bm.verts.new(xf @ Vector((-d * 0.95, +hw, height + 0.20)))
        v_bt = bm.verts.new(xf @ Vector((-d * 0.95,  0.0, height + 0.90)))
        for quad in [(v_fl, v_ft, v_bt, v_bl), (v_ft, v_fr, v_br, v_bt)]:
            try:
                f = bm.faces.new(quad); f.material_index = mat_dormer
            except ValueError:
                pass
        bo.add_stone_urn(bm, xf @ Vector((0.14, 0.0, height + 0.92)), scale=0.28, mat_stone=mat_dormer)


def add_baroque_chimney(bm, cx, cy, z0, height=3.8, w=1.45, d=1.05, mat_stone=0, mat_orn=1, mat_iron=4):
    """Build a tall molded Baroque stone chimney stack with cornice cap & twin terracotta/iron flues."""
    add_box(bm, cx, cy, z0 + height * 0.5, w, d, height, mat_stone)
    # Recessed decorative vertical panels
    add_box(bm, cx, cy, z0 + height * 0.52, w + 0.10, d * 0.55, height * 0.62, mat_orn)
    # Molded necking & overhanging cornice crown
    add_box(bm, cx, cy, z0 + height - 0.42, w + 0.22, d + 0.22, 0.16, mat_orn)
    add_box(bm, cx, cy, z0 + height + 0.08, w + 0.36, d + 0.36, 0.26, mat_orn)
    add_box(bm, cx, cy, z0 + height + 0.26, w + 0.18, d + 0.18, 0.14, mat_stone)
    # Twin chimney flue pots
    for sx in (-0.30, 0.30):
        bo._add_lathe(bm, [(0.16, 0.0), (0.14, 0.35), (0.19, 0.42), (0.12, 0.46)],
                      segments=10, center=Vector((cx + sx * w, cy, z0 + height + 0.30)), mat_idx=mat_iron)


def add_palace_lamp_post(bm, cx, cy, z0=0.0, height=3.85, mat_iron=4, mat_globe=3):
    """Build the classical 5-globe cast-iron Taipei Guest House courtyard streetlamp (seen in 正面圖 & photo 11!)."""
    prof = [
        (0.28, 0.0), (0.28, 0.14), (0.20, 0.28), (0.16, 0.65),
        (0.11, 0.85), (0.085, height * 0.65), (0.12, height * 0.72),
        (0.075, height * 0.78), (0.065, height - 0.30), (0.13, height - 0.18),
    ]
    bo._add_lathe(bm, prof, segments=10, center=Vector((cx, cy, z0)), mat_idx=mat_iron)
    # Central top glass globe
    bo._add_lathe(bm, [(0.02, 0.0), (0.16, 0.08), (0.21, 0.20), (0.16, 0.32), (0.02, 0.38)],
                  segments=10, center=Vector((cx, cy, z0 + height - 0.14)), mat_idx=mat_globe)
    # 4 surrounding curved wrought-iron lamp arms + white glass globes
    for k in range(4):
        a = k * math.pi * 0.5 + math.pi * 0.25
        ca, sa = math.cos(a), math.sin(a)
        arm = [
            Vector((cx + ca * 0.06, cy + sa * 0.06, z0 + height - 0.52)),
            Vector((cx + ca * 0.34, cy + sa * 0.34, z0 + height - 0.56)),
            Vector((cx + ca * 0.44, cy + sa * 0.44, z0 + height - 0.36)),
        ]
        bo._add_tube_along_pts(bm, arm, 0.025, sides=6, mat_idx=mat_iron, smooth_spline=True)
        bo._add_lathe(bm, [(0.02, 0.0), (0.13, 0.06), (0.17, 0.16), (0.13, 0.26), (0.02, 0.31)],
                      segments=8, center=Vector((cx + ca * 0.44, cy + sa * 0.44, z0 + height - 0.34)), mat_idx=mat_globe)


def add_curved_garden_stair(bm, cx, y_top, z_top=1.10, width=3.4, n_steps=6, mat_granite=10, mat_orn=1):
    """Build the sweeping curved stone garden staircase with flared granite curbs & round bollards (photo 22 & 背立面!)."""
    step_d = 0.36
    for i in range(n_steps):
        frac = (i + 1) / n_steps
        w_cur = width + 0.95 * (frac ** 1.4)
        y_cur = y_top + (i + 0.5) * step_d
        z_h = z_top * (1.0 - i / n_steps)
        add_box(bm, cx, y_cur, z_h * 0.5, w_cur, step_d + 0.04, z_h, mat_granite)
    # Flared curved granite cheek curbs & cylindrical stone end bollards on both sides
    for sx in (-1.0, 1.0):
        curb_pts = []
        for i in range(n_steps + 1):
            frac = i / n_steps
            x_c = cx + sx * (width * 0.5 + 0.18 + 0.48 * (frac ** 1.4))
            y_c = y_top + i * step_d
            z_c = z_top * (1.0 - frac) + 0.26
            curb_pts.append(Vector((x_c, y_c, z_c)))
        bo._add_tube_along_pts(bm, curb_pts, 0.18, sides=8, mat_idx=mat_orn, smooth_spline=True)
        # Cylindrical granite foot bollard at base of curb (photo 22 bottom-left!)
        bx = cx + sx * (width * 0.5 + 0.72)
        by = y_top + n_steps * step_d + 0.10
        bo._add_lathe(bm, [(0.34, 0.0), (0.34, 0.46), (0.30, 0.52), (0.02, 0.54)],
                      segments=12, center=Vector((bx, by, 0.0)), mat_idx=mat_orn)


def add_mansard_block(bm, cx, cy, z0, z1, w_bot, d_bot, w_top, d_top,
                      mat_slate=5, mat_copper=6, curve_bulge=0.0, n_steps=6):
    rings = []
    for i in range(n_steps + 1):
        t = i / n_steps
        w = w_bot + (w_top - w_bot) * t + curve_bulge * 1.5 * math.sin(math.pi * t)
        d = d_bot + (d_top - d_bot) * t + curve_bulge * 1.5 * math.sin(math.pi * t)
        z = z0 + (z1 - z0) * t
        hw, hd = w * 0.5, d * 0.5
        ring = [
            bm.verts.new(Vector((cx - hw, cy - hd, z))),
            bm.verts.new(Vector((cx + hw, cy - hd, z))),
            bm.verts.new(Vector((cx + hw, cy + hd, z))),
            bm.verts.new(Vector((cx - hw, cy + hd, z))),
        ]
        rings.append(ring)
    for i in range(n_steps):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(4):
            kn = (k + 1) % 4
            try:
                f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
                f.material_index = mat_slate
            except ValueError:
                pass
    top_r = rings[-1]
    ridge_hw = max(0.25, w_top * 0.36)
    ridge_hd = max(0.25, d_top * 0.36)
    top_cap = [
        bm.verts.new(Vector((cx - ridge_hw, cy - ridge_hd, z1 + 0.35))),
        bm.verts.new(Vector((cx + ridge_hw, cy - ridge_hd, z1 + 0.35))),
        bm.verts.new(Vector((cx + ridge_hw, cy + ridge_hd, z1 + 0.35))),
        bm.verts.new(Vector((cx - ridge_hw, cy + ridge_hd, z1 + 0.35))),
    ]
    for k in range(4):
        kn = (k + 1) % 4
        try:
            f = bm.faces.new((top_r[k], top_r[kn], top_cap[kn], top_cap[k]))
            f.material_index = mat_copper
        except ValueError:
            pass
    try:
        fc = bm.faces.new(top_cap)
        fc.material_index = mat_copper
    except ValueError:
        pass


def add_concave_pyramid_roof(bm, cx, cy, z0, z1, w_base, d_base, mat_copper=6, mat_wood=7, n_steps=8):
    add_box(bm, cx, cy, z0 - 0.14, w_base + 0.40, d_base + 0.40, 0.28, mat_wood)
    rings = []
    for i in range(n_steps):
        t = i / n_steps
        shrink = (1.0 - t) ** 1.62
        w = w_base * shrink
        d = d_base * shrink
        z = z0 + (z1 - z0) * (t ** 0.85)
        hw, hd = w * 0.5, d * 0.5
        ring = [
            bm.verts.new(Vector((cx - hw, cy - hd, z))),
            bm.verts.new(Vector((cx + hw, cy - hd, z))),
            bm.verts.new(Vector((cx + hw, cy + hd, z))),
            bm.verts.new(Vector((cx - hw, cy + hd, z))),
        ]
        rings.append(ring)
    apex = bm.verts.new(Vector((cx, cy, z1)))
    for i in range(n_steps - 1):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(4):
            kn = (k + 1) % 4
            try:
                f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
                f.material_index = mat_copper
            except ValueError:
                pass
    for k in range(4):
        kn = (k + 1) % 4
        try:
            f = bm.faces.new((rings[-1][k], rings[-1][kn], apex))
            f.material_index = mat_copper
        except ValueError:
            pass


def add_hemispherical_dome(bm, cx, cy, z0, radius, height, mat_copper=6, segs=24, rings_n=10):
    rings = []
    for i in range(rings_n):
        t = i / rings_n
        phi = t * (math.pi * 0.48)
        r = radius * math.cos(phi)
        z = z0 + height * math.sin(phi)
        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            ring.append(bm.verts.new(Vector((cx + r * math.cos(a), cy + r * math.sin(a), z))))
        rings.append(ring)
    apex = bm.verts.new(Vector((cx, cy, z0 + height)))
    for i in range(rings_n - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            try:
                f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                f.material_index = mat_copper
                f.smooth = True
            except ValueError:
                pass
    for s in range(segs):
        sn = (s + 1) % segs
        try:
            f = bm.faces.new((rings[-1][s], rings[-1][sn], apex))
            f.material_index = mat_copper
            f.smooth = True
        except ValueError:
            pass


def build_guest_house(bm):
    """
    R2: Fixed continuous North 7-bay veranda & continuous North Mansard roof +
        Full 1F rusticated semicircular stone arcades, radial voussoirs, keystones,
        horizontal stone rustication courses & basement vent grilles across ALL elevations!
    """
    # Subtle ground terrace pad
    add_box(bm, 0.0, 0.0, -0.10, 78.0, 60.0, 0.20, mat_idx=10)

    # -----------------------------------------------------------------------
    # 1. CENTRAL MAIN PALACE CORE (Recessed on North at y=+8.2 so North 7-bay veranda is 100% open!)
    # -----------------------------------------------------------------------
    # Central South projecting pavilion: x in [-9.0, +6.6], y in [-13.4, +8.2]
    cx_c, w_c = -1.2, 15.6
    add_box(bm, cx_c, -2.6, Z_PLINTH * 0.5, w_c + 0.3, 21.6, Z_PLINTH, 2)
    add_box(bm, cx_c, -2.6, (Z_PLINTH + Z_2F_TOP) * 0.5, w_c, 21.6, Z_2F_TOP - Z_PLINTH, 0)
    # Rustication courses on Central Pavilion South front
    add_rustication_bands(bm, (-9.0, -13.4), (6.6, -13.4), (0, -1), Z_PLINTH + 0.1, Z_2F_TOP - 0.5, pitch=0.45, depth=0.06, mat_idx=0)
    # 1F->2F belt course + 2F main cornice on Central Pavilion
    add_box(bm, cx_c, -13.4, Z_1F_TOP - 0.25, w_c + 0.5, 0.55, 0.55, 1)
    add_box(bm, cx_c, -2.6, Z_2F_TOP + 0.32, w_c + 0.8, 22.2, 0.65, 1)

    # --- R4: CENTRAL PAVILION 1F GRAND DOOR, 2F TRIPLE-BAY BAROQUE BALCONY, PEDIMENT & DORMERS ---
    # 1F Grand Ceremonial Entrance Doorway inside Porte-Cochère + Granite Front Steps
    add_window_unit(bm, (cx_c, -13.42, Z_PLINTH + 2.25), (0, -1), width=2.85, height=4.15,
                    arched=True, louvered=False, n_cols=2, n_rows=4, frame_depth=0.28,
                    mat_stone=0, mat_orn=1, mat_wood=7, mat_glass=8)
    for step_i in range(5):
        sw = 6.2 + step_i * 0.35
        sy_pos = -20.75 - step_i * 0.34
        sz_top = Z_PLINTH * (1.0 - step_i / 5.0)
        add_box(bm, cx_c, sy_pos, sz_top * 0.5, sw, 0.38, sz_top, 10)

    # Flanking 1F & 2F windows on Central Pavilion outer bays (x = cx_c ± 5.75)
    for sx in (-1.0, 1.0):
        wx = cx_c + sx * 5.75
        add_window_unit(bm, (wx, -13.42, Z_PLINTH + 2.35), (0, -1), width=1.45, height=2.95,
                        arched=True, n_cols=2, n_rows=3, frame_depth=0.22)
        add_window_unit(bm, (wx, -13.42, Z_1F_TOP + 2.45), (0, -1), width=1.55, height=3.10,
                        arched=False, n_cols=2, n_rows=3, frame_depth=0.24)
        # Small attic mezzanine window flanking central pediment base (seen clearly in photo 74!)
        add_window_unit(bm, (wx, -13.42, Z_2F_TOP + 0.92), (0, -1), width=1.10, height=0.82,
                        arched=False, n_cols=2, n_rows=1, frame_depth=0.16)

    # 2F Central Triple-Bay Baroque Composition behind Porte-Cochère Terrace:
    # Central semicircular arched French doorway + 2 side windows + 2 pairs of fluted Corinthian columns!
    add_window_unit(bm, (cx_c, -13.42, Z_1F_TOP + 2.35), (0, -1), width=1.85, height=3.65,
                    arched=True, louvered=True, frame_depth=0.24)
    for sx in (-1.0, 1.0):
        add_window_unit(bm, (cx_c + sx * 2.55, -13.42, Z_1F_TOP + 2.25), (0, -1), width=1.05, height=3.20,
                        arched=False, louvered=True, frame_depth=0.20)
        # Paired fluted Corinthian columns flanking the central arch
        for dx_c in (-0.32, 0.32):
            bo.add_corinthian_column(
                bm, (cx_c + sx * 1.48 + dx_c, -13.72, Z_1F_TOP + 0.25),
                Z_2F_TOP - Z_1F_TOP - 0.75, radius=0.21, fluted=True, mat_stone=0, mat_ornament=1
            )
        # Outer paired pilasters framing the triple bay
        bo.add_corinthian_column(
            bm, (cx_c + sx * 3.65, -13.65, Z_1F_TOP + 0.25),
            Z_2F_TOP - Z_1F_TOP - 0.75, radius=0.22, fluted=True, mat_stone=0, mat_ornament=1
        )
        # Carved Baroque frieze garlands above the paired columns
        bo.add_frieze_cartouche(bm, (cx_c + sx * 1.48, -13.78, Z_2F_TOP - 0.18), (0, -1),
                                width=1.35, height=0.58, depth=0.24, mat_ornament=1)

    # Grand Sculpted Classical Triangular Pediment crowning the Central Pavilion!
    add_triangular_pediment(bm, (cx_c, -13.55, Z_2F_TOP + 0.65), (0, -1),
                            span_w=9.4, apex_h=2.45, depth=0.72, mat_stone=0, mat_orn=1, with_relief=True)

    # 4 Carved Baroque Stone Urn Finials on parapet corner pedestals flanking the central pediment
    for ux in (cx_c - 7.35, cx_c - 4.75, cx_c + 4.75, cx_c + 7.35):
        add_box(bm, ux, -13.45, Z_2F_TOP + 1.05, 0.92, 0.92, 0.85, 0)
        bo.add_stone_urn(bm, (ux, -13.45, Z_2F_TOP + 1.48), scale=0.88, mat_stone=1)

    # South Central Porte-Cochère (車寄: x in [-5.0, +2.6], y in [-20.6, -13.4])
    cx_p, cy_p, w_p, d_p = -1.2, -17.0, 7.6, 7.2
    add_box(bm, cx_p, cy_p, Z_PLINTH * 0.5, w_p + 0.25, d_p + 0.25, Z_PLINTH, 2)
    for sx in (-1, 1):
        for sy in (-1, 1):
            px = cx_p + sx * (w_p * 0.5 - 0.55)
            py = cy_p + sy * (d_p * 0.5 - 0.55)
            add_box(bm, px, py, (Z_PLINTH + Z_1F_TOP) * 0.5, 1.12, 1.12, Z_1F_TOP - Z_PLINTH, 0)
            # Horizontal rustication bands on corner piers
            add_rustication_bands(bm, (px - 0.56, py - 0.56), (px + 0.56, py - 0.56), (0, -1),
                                  Z_PLINTH + 0.15, Z_1F_TOP - 0.9, pitch=0.44, depth=0.06, mat_idx=0)
    # Paired smooth Tuscan columns (2 front + 2 inner)
    for sx in (-1, 1):
        bo.add_tuscan_column(bm, (cx_p + sx * 2.05, cy_p - d_p * 0.5 + 0.58, Z_PLINTH),
                             Z_1F_TOP - Z_PLINTH - 0.85, radius=0.31, mat_stone=1)
        bo.add_tuscan_column(bm, (cx_p + sx * 2.05, cy_p + d_p * 0.5 - 1.35, Z_PLINTH),
                             Z_1F_TOP - Z_PLINTH - 0.85, radius=0.28, mat_stone=1)
    # Porte-cochère entablature with classical triglyphs!
    add_box(bm, cx_p, cy_p, Z_1F_TOP - 0.42, w_p + 0.55, d_p + 0.55, 0.86, 0)
    add_box(bm, cx_p, cy_p, Z_1F_TOP + 0.14, w_p + 0.85, d_p + 0.85, 0.28, 1)
    for tx in (-3.2, -1.9, -0.6, 0.7, 2.0):
        for bar in (-0.11, 0.0, 0.11):
            add_box(bm, cx_p + tx + bar, cy_p - d_p * 0.5 - 0.30, Z_1F_TOP - 0.42, 0.06, 0.08, 0.42, 1)
    bo.add_baluster_run(bm, (cx_p - w_p * 0.46, cy_p - d_p * 0.48),
                        (cx_p + w_p * 0.46, cy_p - d_p * 0.48), Z_1F_TOP + 0.28, height=0.95, mat_stone=1)
    bo.add_baluster_run(bm, (cx_p - w_p * 0.48, cy_p - d_p * 0.46),
                        (cx_p - w_p * 0.48, cy_p + d_p * 0.46), Z_1F_TOP + 0.28, height=0.95, mat_stone=1)
    bo.add_baluster_run(bm, (cx_p + w_p * 0.48, cy_p - d_p * 0.46),
                        (cx_p + w_p * 0.48, cy_p + d_p * 0.46), Z_1F_TOP + 0.28, height=0.95, mat_stone=1)

    # -----------------------------------------------------------------------
    # 2. WEST-CENTER & EAST-CENTER VERANDA WINGS + CONTINUOUS NORTH 7-BAY VERANDA
    # -----------------------------------------------------------------------
    # Inner white stucco core spanning x in [-22.6, +19.5], y in [-7.8, +8.2]
    add_box(bm, -1.55, 0.2, Z_PLINTH * 0.5, 42.1, 16.0, Z_PLINTH, 2)
    add_box(bm, -1.55, 0.2, (Z_PLINTH + Z_2F_TOP) * 0.5, 42.1, 16.0, Z_2F_TOP - Z_PLINTH, 3)

    # West-Center South Veranda (x in [-22.6, -9.0], y in [-11.0, -7.8]) — 4 open bays per 1913 blueprint!
    add_box(bm, -15.8, -9.4, Z_PLINTH * 0.5, 13.6, 3.4, Z_PLINTH, 2)
    add_box(bm, -15.8, -9.4, Z_1F_TOP - 0.28, 13.8, 3.6, 0.56, 0)
    add_box(bm, -15.8, -9.4, Z_2F_TOP - 0.35, 13.8, 3.6, 0.70, 0)
    add_box(bm, -15.8, -9.4, Z_2F_TOP + 0.30, 14.0, 3.9, 0.55, 1)
    add_1f_arcade_run(bm, (-22.6, -10.75), (-9.0, -10.75), (0, -1), n_bays=4, pier_w=0.82)
    add_2f_paired_corinthian_run(bm, (-22.6, -10.75), (-9.0, -10.75), (0, -1), n_bays=4)
    # R9: Recessed inner white-stucco veranda French doors & windows (4 bays, 1F & 2F!)
    for bi in range(4):
        bx = -22.6 + (bi + 0.5) * (13.6 / 4.0)
        add_window_unit(bm, (bx, -7.82, Z_PLINTH + 2.25), (0, -1), width=1.45, height=3.45,
                        arched=True, louvered=True, frame_depth=0.16)
        add_window_unit(bm, (bx, -7.82, Z_1F_TOP + 2.25), (0, -1), width=1.45, height=3.35,
                        arched=False, louvered=True, frame_depth=0.16)

    # East-Center South Veranda (x in [+6.6, +19.5], y in [-11.6, -7.8]) — 4 open bays per 1913 blueprint!
    add_box(bm, 13.05, -9.7, Z_PLINTH * 0.5, 12.9, 4.0, Z_PLINTH, 2)
    add_box(bm, 13.05, -9.7, Z_1F_TOP - 0.28, 13.1, 4.2, 0.56, 0)
    add_box(bm, 13.05, -9.7, Z_2F_TOP - 0.35, 13.1, 4.2, 0.70, 0)
    add_box(bm, 13.05, -9.7, Z_2F_TOP + 0.30, 13.3, 4.5, 0.55, 1)
    add_1f_arcade_run(bm, (6.6, -11.35), (19.5, -11.35), (0, -1), n_bays=4, pier_w=0.82)
    add_2f_paired_corinthian_run(bm, (6.6, -11.35), (19.5, -11.35), (0, -1), n_bays=4)
    # R9: Recessed inner veranda French doors & windows (4 bays, 1F & 2F!)
    for bi in range(4):
        bx = 6.6 + (bi + 0.5) * (12.9 / 4.0)
        add_window_unit(bm, (bx, -7.82, Z_PLINTH + 2.25), (0, -1), width=1.45, height=3.45,
                        arched=True, louvered=True, frame_depth=0.16)
        add_window_unit(bm, (bx, -7.82, Z_1F_TOP + 2.25), (0, -1), width=1.45, height=3.35,
                        arched=False, louvered=True, frame_depth=0.16)

    # CONTINUOUS NORTH 7-BAY OPEN VERANDA (x in [-15.1, +10.9], y in [+8.2, +11.6])!
    add_box(bm, -2.1, 9.9, Z_PLINTH * 0.5, 26.2, 3.6, Z_PLINTH, 2)
    add_box(bm, -2.1, 9.9, Z_1F_TOP - 0.28, 26.4, 3.8, 0.56, 0)
    add_box(bm, -2.1, 9.9, Z_2F_TOP - 0.35, 26.4, 3.8, 0.70, 0)
    add_box(bm, -2.1, 9.9, Z_2F_TOP + 0.30, 26.8, 4.1, 0.55, 1)
    add_1f_arcade_run(bm, (10.9, 11.35), (-15.1, 11.35), (0, 1), n_bays=7, pier_w=0.88)
    add_2f_paired_corinthian_run(bm, (10.9, 11.35), (-15.1, 11.35), (0, 1), n_bays=7)
    # R9: Recessed inner North veranda mahogany French doors & arched windows (7 bays, 1F & 2F, matching photo 22!)
    for bi in range(7):
        bx = -15.1 + (bi + 0.5) * (26.0 / 7.0)
        add_window_unit(bm, (bx, 8.22, Z_PLINTH + 2.25), (0, 1), width=1.50, height=3.55,
                        arched=True, louvered=True, frame_depth=0.16)
        add_window_unit(bm, (bx, 8.22, Z_1F_TOP + 2.25), (0, 1), width=1.48, height=3.40,
                        arched=(bi in (2, 3, 4)), louvered=True, frame_depth=0.16)

    # -----------------------------------------------------------------------
    # 3. SW CORNER HEMISPHERICAL DOME PAVILION (R6 — matching photos 75 & 79!)
    # -----------------------------------------------------------------------
    sw_cx, sw_cy, sw_w, sw_d = -25.8, -7.1, 6.4, 10.4
    add_box(bm, sw_cx, sw_cy, Z_PLINTH * 0.5, sw_w + 0.3, sw_d + 0.3, Z_PLINTH, 2)
    add_box(bm, sw_cx, sw_cy, (Z_PLINTH + Z_2F_TOP) * 0.5, sw_w, sw_d, Z_2F_TOP - Z_PLINTH, 0)
    add_rustication_bands(bm, (-29.0, -12.3), (-22.6, -12.3), (0, -1), Z_PLINTH + 0.1, Z_2F_TOP - 0.4, pitch=0.45, depth=0.06, mat_idx=0)
    add_rustication_bands(bm, (-29.0, -1.9), (-29.0, -12.3), (-1, 0), Z_PLINTH + 0.1, Z_2F_TOP - 0.4, pitch=0.45, depth=0.06, mat_idx=0)
    add_box(bm, sw_cx, sw_cy, Z_1F_TOP - 0.25, sw_w + 0.45, sw_d + 0.45, 0.48, 1)
    add_box(bm, sw_cx, sw_cy, Z_2F_TOP + 0.42, sw_w + 0.75, sw_d + 0.75, 0.85, 1)

    # R6a: SW Pavilion South Face — 1F arched window, 2F Juliet balcony + pilasters + triangular pediment, roofline semicircular oculus dormer!
    add_window_unit(bm, (sw_cx, -12.32, Z_PLINTH + 2.35), (0, -1), width=1.65, height=3.00,
                    arched=True, n_cols=2, n_rows=3, frame_depth=0.22)
    add_box(bm, sw_cx, -12.36, Z_PLINTH * 0.50, 1.15, 0.14, 0.54, mat_idx=11)
    # 2F tall window + cantilevered Juliet balcony with turned balusters
    add_window_unit(bm, (sw_cx, -12.32, Z_1F_TOP + 2.35), (0, -1), width=1.85, height=3.20,
                    arched=False, n_cols=2, n_rows=3, frame_depth=0.24)
    add_box(bm, sw_cx, -12.70, Z_1F_TOP + 0.08, 3.30, 0.85, 0.24, 1)
    bo.add_baluster_run(bm, (sw_cx - 1.50, -13.02), (sw_cx + 1.50, -13.02), Z_1F_TOP + 0.20, height=0.88, mat_stone=1)
    # Paired fluted pilasters + triangular pediment over 2F SW window
    for sx in (-1.0, 1.0):
        bo.add_corinthian_column(bm, (sw_cx + sx * 1.48, -12.50, Z_1F_TOP + 0.20),
                                 Z_2F_TOP - Z_1F_TOP - 0.75, radius=0.19, fluted=True, mat_stone=0, mat_ornament=1)
    add_triangular_pediment(bm, (sw_cx, -12.42, Z_2F_TOP - 0.45), (0, -1),
                            span_w=3.85, apex_h=1.05, depth=0.45, with_relief=True)

    # Semicircular Baroque Roofline Oculus Pediment Dormer fronting the SW Dome (exact match to photo 75 & 79!)
    z_oc_base = Z_2F_TOP + 0.85
    add_box(bm, sw_cx, -11.95, z_oc_base + 0.78, 3.65, 1.25, 1.55, 0)
    # Curved semicircular stone arch hood crowning the oculus dormer
    oc_segs = 14
    for s in range(oc_segs):
        a0 = math.pi * s / oc_segs
        a1 = math.pi * (s + 1) / oc_segs
        p0 = Vector((sw_cx - 1.65 * math.cos(a0), -12.58, z_oc_base + 1.10 + 1.45 * math.sin(a0)))
        p1 = Vector((sw_cx - 1.65 * math.cos(a1), -12.58, z_oc_base + 1.10 + 1.45 * math.sin(a1)))
        bo._add_tube_along_pts(bm, [p0, p1], 0.24, sides=8, mat_idx=1, smooth_spline=False)
    add_oculus_dormer(bm, (sw_cx, -12.48, z_oc_base + 1.18), (0, -1), radius=0.68, mat_dormer=1, mat_glass=8)

    # R6b + R7: SW Pavilion West Face — tall 2F pedimented window + West-facing semicircular oculus dormer (per 左側面 blueprint!)
    add_window_unit(bm, (-29.02, sw_cy - 1.2, Z_PLINTH + 2.35), (-1, 0), width=1.60, height=3.00,
                    arched=True, n_cols=2, n_rows=3, frame_depth=0.22)
    add_window_unit(bm, (-29.02, sw_cy - 1.2, Z_1F_TOP + 2.40), (-1, 0), width=1.65, height=3.10,
                    arched=False, n_cols=2, n_rows=3, frame_depth=0.22)
    add_triangular_pediment(bm, (-29.10, sw_cy - 1.2, Z_2F_TOP - 0.45), (-1, 0),
                            span_w=3.40, apex_h=0.92, depth=0.40, with_relief=False)
    add_box(bm, -29.08, sw_cy - 1.2, Z_PLINTH * 0.50, 0.14, 1.10, 0.54, mat_idx=11)
    # West-facing semicircular oculus dormer fronting SW Dome (matching 左側面 blueprint!)
    add_box(bm, -28.60, sw_cy - 1.2, z_oc_base + 0.78, 1.25, 3.45, 1.55, 0)
    for s in range(oc_segs):
        a0 = math.pi * s / oc_segs
        a1 = math.pi * (s + 1) / oc_segs
        p0 = Vector((-29.22, (sw_cy - 1.2) - 1.55 * math.cos(a0), z_oc_base + 1.10 + 1.38 * math.sin(a0)))
        p1 = Vector((-29.22, (sw_cy - 1.2) - 1.55 * math.cos(a1), z_oc_base + 1.10 + 1.38 * math.sin(a1)))
        bo._add_tube_along_pts(bm, [p0, p1], 0.22, sides=8, mat_idx=1, smooth_spline=False)
    add_oculus_dormer(bm, (-29.12, sw_cy - 1.2, z_oc_base + 1.18), (-1, 0), radius=0.64, mat_dormer=1, mat_glass=8)

    # SW Hemispherical Oxidized-Copper Dome + Circular Drum + 8 Radial Standing-Seam Ribs + Lantern Spire
    dome_cx, dome_cy, dome_z0, dome_r, dome_h = sw_cx, sw_cy - 1.1, Z_2F_TOP + 0.85, 3.05, 3.65
    bo._add_lathe(bm, [(dome_r + 0.16, 0.0), (dome_r + 0.16, 0.42), (dome_r + 0.04, 0.52)],
                  segments=24, center=Vector((dome_cx, dome_cy, dome_z0)), mat_idx=1)
    add_hemispherical_dome(bm, dome_cx, dome_cy, dome_z0 + 0.35, radius=dome_r, height=dome_h, mat_copper=6)
    for rk in range(8):
        ang_r = 2.0 * math.pi * rk / 8.0
        rib_pts = []
        for ri in range(8):
            phi = (ri / 7.0) * (math.pi * 0.48)
            rr = (dome_r + 0.05) * math.cos(phi)
            rz = dome_z0 + 0.35 + (dome_h + 0.05) * math.sin(phi)
            rib_pts.append(Vector((dome_cx + rr * math.cos(ang_r), dome_cy + rr * math.sin(ang_r), rz)))
        bo._add_tube_along_pts(bm, rib_pts, 0.065, sides=6, mat_idx=6, smooth_spline=False)
    bo.add_stone_urn(bm, (dome_cx, dome_cy, dome_z0 + dome_h + 0.25), scale=0.72, mat_stone=4)
    bo.add_finial_spire(bm, (dome_cx, dome_cy, dome_z0 + dome_h + 0.95), height=2.55, mat_metal=4)

    # -----------------------------------------------------------------------
    # 4. SE CORNER CHAMFERED 3-STORY SUNROOM PAVILION (R5 — matching photos 11 & 77!)
    # -----------------------------------------------------------------------
    se_cx, se_cy, se_w, se_d, ch = 24.35, -7.15, 9.7, 12.3, 1.65
    hx, hy = se_w * 0.5, se_d * 0.5
    se_poly = [
        (se_cx - hx + ch, se_cy - hy),
        (se_cx + hx - ch, se_cy - hy),
        (se_cx + hx,      se_cy - hy + ch),
        (se_cx + hx,      se_cy + hy - ch),
        (se_cx + hx - ch, se_cy + hy),
        (se_cx - hx + ch, se_cy + hy),
        (se_cx - hx,      se_cy + hy - ch),
        (se_cx - hx,      se_cy - hy + ch),
    ]
    add_prism_xy(bm, se_poly, 0.0, Z_PLINTH, mat_idx=2)
    add_prism_xy(bm, se_poly, Z_PLINTH, Z_2F_TOP, mat_idx=0)
    # Rustication courses on SE pavilion exterior faces
    for idx_e in range(len(se_poly)):
        p_a = se_poly[idx_e]
        p_b = se_poly[(idx_e + 1) % len(se_poly)]
        edge = Vector((p_b[0] - p_a[0], p_b[1] - p_a[1], 0.0))
        out_n = Vector((edge.y, -edge.x, 0.0)).normalized()
        if out_n.x > -0.2 or out_n.y < 0.2:
            add_rustication_bands(bm, p_a, p_b, out_n, Z_PLINTH + 0.1, Z_2F_TOP - 0.4, pitch=0.45, depth=0.055, mat_idx=0)
    se_poly_belt = [(se_cx + (x - se_cx) * 1.04, se_cy + (y - se_cy) * 1.035) for x, y in se_poly]
    add_prism_xy(bm, se_poly_belt, Z_1F_TOP - 0.45, Z_1F_TOP, mat_idx=1)
    se_poly_corn = [(se_cx + (x - se_cx) * 1.07, se_cy + (y - se_cy) * 1.055) for x, y in se_poly]
    add_prism_xy(bm, se_poly_corn, Z_2F_TOP, Z_2F_TOP + 0.82, mat_idx=1)

    # R5a: 1F & 2F Windows on SE Pavilion (South, SE Chamfer, East faces) + miniature 1F pediments + basement vents
    # South face (y = se_cy - hy = -13.30)
    add_window_unit(bm, (se_cx, se_cy - hy - 0.02, Z_PLINTH + 2.35), (0, -1), width=1.45, height=2.90,
                    arched=False, n_cols=2, n_rows=3, frame_depth=0.22)
    add_triangular_pediment(bm, (se_cx, se_cy - hy - 0.10, Z_PLINTH + 3.98), (0, -1),
                            span_w=2.05, apex_h=0.58, depth=0.35, with_relief=False)
    add_window_unit(bm, (se_cx, se_cy - hy - 0.02, Z_1F_TOP + 2.40), (0, -1), width=1.45, height=2.95,
                    arched=False, n_cols=2, n_rows=3, frame_depth=0.22)
    # East face (x = se_cx + hx = +29.20, 2 bays matching photo 11!)
    for wy in (se_cy - 2.35, se_cy + 2.35):
        add_window_unit(bm, (se_cx + hx + 0.02, wy, Z_PLINTH + 2.35), (1, 0), width=1.42, height=2.90,
                        arched=False, n_cols=2, n_rows=3, frame_depth=0.22)
        add_triangular_pediment(bm, (se_cx + hx + 0.10, wy, Z_PLINTH + 3.98), (1, 0),
                                span_w=2.00, apex_h=0.56, depth=0.34, with_relief=False)
        add_window_unit(bm, (se_cx + hx + 0.02, wy, Z_1F_TOP + 2.40), (1, 0), width=1.42, height=2.95,
                        arched=False, n_cols=2, n_rows=3, frame_depth=0.22)
        # Basement vent grille
        add_box(bm, se_cx + hx + 0.08, wy, Z_PLINTH * 0.50, 0.14, 1.05, 0.54, mat_idx=11)
    # SE Chamfer face (normal = (+0.707, -0.707))
    ch_mid_x = se_cx + hx - ch * 0.5
    ch_mid_y = se_cy - hy + ch * 0.5
    add_window_unit(bm, (ch_mid_x + 0.02, ch_mid_y - 0.02, Z_PLINTH + 2.35), (0.707, -0.707),
                    width=1.05, height=2.65, arched=False, n_cols=2, n_rows=3, frame_depth=0.20)
    add_window_unit(bm, (ch_mid_x + 0.02, ch_mid_y - 0.02, Z_1F_TOP + 2.40), (0.707, -0.707),
                    width=1.05, height=2.70, arched=False, n_cols=2, n_rows=3, frame_depth=0.20)

    # R5b: Sculpted Baroque S-Scroll Corbel Brackets supporting the cantilevered 2F->3F cornice!
    # 4 proud corbels along the East face (exact count from photo 11!)
    for cy_b in (se_cy - 3.95, se_cy - 1.32, se_cy + 1.32, se_cy + 3.95):
        bo.add_baroque_corbel(bm, (se_cx + hx + 0.02, cy_b, Z_2F_TOP + 0.05), (1, 0),
                              height=1.45, depth=0.72, width=0.42, mat_ornament=1)
    # 3 proud corbels along the South face + 1 on SE chamfer
    for cx_b in (se_cx - 2.35, se_cx, se_cx + 2.35):
        bo.add_baroque_corbel(bm, (cx_b, se_cy - hy - 0.02, Z_2F_TOP + 0.05), (0, -1),
                              height=1.45, depth=0.72, width=0.42, mat_ornament=1)
    bo.add_baroque_corbel(bm, (ch_mid_x, ch_mid_y, Z_2F_TOP + 0.05), (0.707, -0.707),
                          height=1.45, depth=0.68, width=0.40, mat_ornament=1)

    # R5c: 3F Square Sunroom Pavilion (3 tall arched windows + 4 fluted pilasters per face!)
    z3_bot = Z_2F_TOP + 0.82
    z3_top = 16.25
    sr_w, sr_d = 6.6, 7.0
    add_box(bm, se_cx, se_cy, (z3_bot + z3_top) * 0.5, sr_w, sr_d, z3_top - z3_bot, 0)
    # 3F cornice band
    add_box(bm, se_cx, se_cy, z3_top - 0.22, sr_w + 0.45, sr_d + 0.45, 0.44, 1)
    # 3 arched windows + 4 pilasters on East, South, North, West faces
    for face_dir, fx, fy, is_ew in [
        ((1, 0),  se_cx + sr_w * 0.5, se_cy, True),
        ((-1, 0), se_cx - sr_w * 0.5, se_cy, True),
        ((0, -1), se_cx, se_cy - sr_d * 0.5, False),
        ((0, 1),  se_cx, se_cy + sr_d * 0.5, False),
    ]:
        span = sr_d if is_ew else sr_w
        for wi in (-1, 0, 1):
            off = wi * (span * 0.29)
            wx = fx + (0.0 if is_ew else off) + face_dir[0] * 0.02
            wy = fy + (off if is_ew else 0.0) + face_dir[1] * 0.02
            add_window_unit(bm, (wx, wy, z3_bot + 1.85), face_dir,
                            width=1.30, height=2.55, arched=True, n_cols=2, n_rows=3, frame_depth=0.20)
        for pi in (-1.5, -0.5, 0.5, 1.5):
            off = pi * (span * 0.29)
            px = fx + (0.0 if is_ew else off) + face_dir[0] * 0.14
            py = fy + (off if is_ew else 0.0) + face_dir[1] * 0.14
            add_box(bm, px, py, (z3_bot + z3_top - 0.40) * 0.5, 0.28, 0.28, z3_top - z3_bot - 0.45, 1)
            add_box(bm, px, py, z3_top - 0.52, 0.40, 0.40, 0.22, 1)

    # R5d: Dual Cantilevered Dark-Timber Pergola Trellises (South & North terraces of 3F Sunroom, photo 11 & 77!)
    for sy_p in (-1.0, 1.0):
        perg_y = se_cy + sy_p * (sr_d * 0.5 + 1.15)
        # 3 supporting classical pergola columns along the outer parapet edge
        for px_o in (-2.6, 0.0, 2.6):
            bo.add_tuscan_column(bm, (se_cx + px_o, perg_y + sy_p * 0.65, z3_bot),
                                 z3_top - z3_bot - 0.85, radius=0.15, mat_stone=1)
        # Heavy timber longitudinal tie beams
        add_box(bm, se_cx, perg_y + sy_p * 0.65, z3_top - 0.72, 6.4, 0.24, 0.26, 7)
        add_box(bm, se_cx, perg_y - sy_p * 0.30, z3_top - 0.72, 6.4, 0.24, 0.26, 7)
        # 9 transverse projecting dark-timber pergola rafters with overhanging scroll tails!
        for ri in range(9):
            rx = se_cx - 3.0 + ri * 0.75
            add_box(bm, rx, perg_y + sy_p * 0.20, z3_top - 0.48, 0.14, 2.85, 0.18, 7)
        # Longitudinal top purlin laths
        for ly_o in (-0.45, 0.15, 0.75, 1.25):
            add_box(bm, se_cx, perg_y + sy_p * ly_o, z3_top - 0.34, 6.7, 0.09, 0.09, 7)

    # R7: Steeper, more gracefully swept concave oxidized-copper pagoda roof per 1913 blueprint (右側面 & 背立面)!
    z_se_apex = 20.45
    add_concave_pyramid_roof(bm, se_cx, se_cy, z3_top, z_se_apex, 8.9, 9.3, mat_copper=6, mat_wood=7, n_steps=10)
    # 4 crisp oxidized-copper hip ridge ribs along the 4 diagonal concave hips!
    for sx_h in (-1.0, 1.0):
        for sy_h in (-1.0, 1.0):
            hip_pts = []
            for hi in range(10):
                t = hi / 9.0
                shrink = (1.0 - t) ** 1.62
                hip_pts.append(Vector((
                    se_cx + sx_h * 4.45 * shrink,
                    se_cy + sy_h * 4.65 * shrink,
                    z3_top + (z_se_apex - z3_top) * (t ** 0.85) + 0.08
                )))
            bo._add_tube_along_pts(bm, hip_pts, 0.095, sides=6, mat_idx=6, smooth_spline=False)
    bo.add_finial_spire(bm, (se_cx, se_cy, z_se_apex), height=2.75, mat_metal=4)

    # -----------------------------------------------------------------------
    # 5. EAST 4-BAY GALLERY WING (x in [+10.9, +25.5], y in [-1.0, +15.0])
    # -----------------------------------------------------------------------
    ew_cx, ew_cy, ew_w, ew_d = 18.2, 7.0, 14.6, 16.0
    add_box(bm, ew_cx, ew_cy, Z_PLINTH * 0.5, ew_w + 0.2, ew_d + 0.2, Z_PLINTH, 2)
    # R10 seam fix: inner East Wing stucco box spans x in [10.9, 22.1], y in [-0.5, 13.5] cleanly!
    add_box(bm, 16.5, 6.5, (Z_PLINTH + Z_2F_TOP) * 0.5, 11.2, 14.0, Z_2F_TOP - Z_PLINTH, 3)
    add_box(bm, ew_cx, ew_cy, Z_1F_TOP - 0.28, ew_w + 0.2, ew_d + 0.2, 0.56, 0)
    add_box(bm, ew_cx, ew_cy, Z_2F_TOP - 0.35, ew_w + 0.2, ew_d + 0.2, 0.70, 0)
    add_box(bm, ew_cx, ew_cy, Z_2F_TOP + 0.30, ew_w + 0.6, ew_d + 0.6, 0.58, 1)
    # 4-bay open 1F East arcade + 2F paired Corinthian veranda (matching photo 11!)
    add_1f_arcade_run(bm, (25.15, -1.0), (25.15, 14.8), (1, 0), n_bays=4, pier_w=0.92)
    add_2f_paired_corinthian_run(bm, (25.15, -1.0), (25.15, 14.8), (1, 0), n_bays=4)
    # R9+R10: Recessed inner East veranda doors/windows + 1940 symmetric granite entrance steps (NO modern steel ramp!)
    for bi in range(4):
        by = 0.6 + bi * 3.85
        add_window_unit(bm, (22.12, by, Z_PLINTH + 2.25), (1, 0), width=1.42, height=3.45,
                        arched=False, louvered=True, frame_depth=0.16)
        add_window_unit(bm, (22.12, by, Z_1F_TOP + 2.25), (1, 0), width=1.42, height=3.35,
                        arched=False, louvered=True, frame_depth=0.16)
    # 1940 East side granite ceremonial steps at Bay 3 (y=+8.9)
    for step_i in range(5):
        sw = 3.2 + step_i * 0.16
        sx_pos = 25.65 + step_i * 0.34
        sz_top = Z_PLINTH * (1.0 - step_i / 5.0)
        add_box(bm, sx_pos, 8.9, sz_top * 0.5, 0.36, sw, sz_top, 10)
    # 3-bay North end of East Wing + cleanly seated inner North windows (zero corner overhang!)
    add_1f_arcade_run(bm, (25.15, 14.7), (11.2, 14.7), (0, 1), n_bays=3, pier_w=0.92)
    add_2f_paired_corinthian_run(bm, (25.15, 14.7), (11.2, 14.7), (0, 1), n_bays=3)
    for bx in (13.1, 16.5, 19.9):
        add_window_unit(bm, (bx, 13.52, Z_PLINTH + 2.25), (0, 1), width=1.42, height=3.40,
                        arched=False, louvered=True, frame_depth=0.16)
        add_window_unit(bm, (bx, 13.52, Z_1F_TOP + 2.25), (0, 1), width=1.42, height=3.30,
                        arched=False, louvered=True, frame_depth=0.16)

    # -----------------------------------------------------------------------
    # 6. WEST WING OPEN COLONNADE + NW PAVILION + SUKIYA CONNECTOR (R7 — per 1913 左側面 blueprint!)
    # -----------------------------------------------------------------------
    ww_cx, ww_cy, ww_w, ww_d = -22.05, 7.35, 13.9, 18.5
    add_box(bm, ww_cx, ww_cy, Z_PLINTH * 0.5, ww_w + 0.2, ww_d + 0.2, Z_PLINTH, 2)
    # Recessed inner white-stucco West wall (3.2m back from West open colonnade x=-29.0 -> inner wall at x=-25.8!)
    add_box(bm, -20.45, ww_cy, (Z_PLINTH + Z_2F_TOP) * 0.5, 10.7, ww_d, Z_2F_TOP - Z_PLINTH, 3)
    # Solid North end & East return of NW Pavilion (x in [-25.8, -15.1], y=+16.6)
    add_rustication_bands(bm, (-15.1, 16.6), (-25.8, 16.6), (0, 1), Z_PLINTH + 0.1, Z_2F_TOP - 0.4, pitch=0.45, depth=0.055, mat_idx=0)
    add_rustication_bands(bm, (-15.1, 11.6), (-15.1, 16.6), (1, 0), Z_PLINTH + 0.1, Z_2F_TOP - 0.4, pitch=0.45, depth=0.055, mat_idx=0)
    # West Veranda slabs & entablature spanning y in [-1.9, +16.6]
    add_box(bm, ww_cx, ww_cy, Z_1F_TOP - 0.28, ww_w + 0.3, ww_d + 0.3, 0.56, 0)
    add_box(bm, ww_cx, ww_cy, Z_2F_TOP - 0.35, ww_w + 0.3, ww_d + 0.3, 0.70, 0)
    add_box(bm, ww_cx, ww_cy, Z_2F_TOP + 0.32, ww_w + 0.65, ww_d + 0.65, 0.65, 1)

    # AUTHENTIC WEST FLANK 4-BAY 1F ARCHED + 2F PAIRED CORINTHIAN VERANDA (y in [-1.9, +16.2], x = -28.65, per 左側面 blueprint!)
    add_1f_arcade_run(bm, (-28.65, 16.2), (-28.65, -1.9), (-1, 0), n_bays=4, pier_w=0.92)
    add_2f_paired_corinthian_run(bm, (-28.65, 16.2), (-28.65, -1.9), (-1, 0), n_bays=4)

    # 1F Rusticated Sukiya Connector Gallery (和館連絡廊 — seen in BOTH 左側面 blueprint & photo 79 left!)
    # Projects West from x=-29.0 to x=-34.5 along y in [-4.5, +4.2], height = 1F cornice (Z_1F_TOP)
    sk_cx, sk_cy, sk_w, sk_d = -31.75, -0.15, 5.6, 8.6
    add_box(bm, sk_cx, sk_cy, Z_PLINTH * 0.5, sk_w + 0.2, sk_d + 0.2, Z_PLINTH, 2)
    add_box(bm, sk_cx, sk_cy, (Z_PLINTH + Z_1F_TOP) * 0.5, sk_w, sk_d, Z_1F_TOP - Z_PLINTH, 0)
    add_rustication_bands(bm, (-34.55, -4.45), (-28.95, -4.45), (0, -1), Z_PLINTH + 0.1, Z_1F_TOP - 0.5, pitch=0.44, depth=0.055, mat_idx=0)
    add_rustication_bands(bm, (-34.55, 4.15), (-34.55, -4.45), (-1, 0), Z_PLINTH + 0.1, Z_1F_TOP - 0.5, pitch=0.44, depth=0.055, mat_idx=0)
    add_box(bm, sk_cx, sk_cy, Z_1F_TOP + 0.15, sk_w + 0.45, sk_d + 0.45, 0.36, 1)
    # South face of Sukiya Connector: arched mahogany doorway + circular oculus window (exact match to photo 79!)
    add_window_unit(bm, (-31.1, -4.47, Z_PLINTH + 2.05), (0, -1), width=1.65, height=3.65,
                    arched=True, n_cols=2, n_rows=3, frame_depth=0.22)
    add_oculus_dormer(bm, (-33.3, -4.47, Z_PLINTH + 3.45), (0, -1), radius=0.52, mat_dormer=1, mat_glass=8)
    # West face of Sukiya Connector: arched doorway + arched window (exact match to 左側面 blueprint!)
    add_window_unit(bm, (-34.57, 1.35, Z_PLINTH + 2.30), (-1, 0), width=1.45, height=2.90,
                    arched=True, n_cols=2, n_rows=3, frame_depth=0.20)
    add_window_unit(bm, (-34.57, -1.65, Z_PLINTH + 2.05), (-1, 0), width=1.45, height=3.40,
                    arched=True, n_cols=2, n_rows=3, frame_depth=0.20)

    # NW Semicircular Bay Rotunda (R6 — matching photos 22 & 61!)
    rot_cx, rot_cy, rot_r = -20.3, 16.6, 3.85
    rot_pts = [(rot_cx + rot_r * math.cos(math.pi * i / 18),
                rot_cy + rot_r * math.sin(math.pi * i / 18)) for i in range(19)]
    add_prism_xy(bm, rot_pts, 0.0, Z_PLINTH, mat_idx=2)
    add_prism_xy(bm, rot_pts, Z_PLINTH, Z_1F_TOP, mat_idx=0)
    # 5 radiating 1F semicircular arched windows + pilasters around the semicircular rotunda wall!
    for wi in range(5):
        a_w = math.pi * (0.14 + wi * 0.18)
        n_w = (math.cos(a_w), math.sin(a_w))
        wx = rot_cx + (rot_r + 0.02) * n_w[0]
        wy = rot_cy + (rot_r + 0.02) * n_w[1]
        add_window_unit(bm, (wx, wy, Z_PLINTH + 2.35), n_w, width=1.18, height=2.95,
                        arched=True, n_cols=2, n_rows=3, frame_depth=0.20)
    for pi in range(6):
        a_p = math.pi * (0.05 + pi * 0.18)
        px = rot_cx + (rot_r + 0.08) * math.cos(a_p)
        py = rot_cy + (rot_r + 0.08) * math.sin(a_p)
        add_box(bm, px, py, (Z_PLINTH + Z_1F_TOP) * 0.5, 0.38, 0.38, Z_1F_TOP - Z_PLINTH, 1, rot_z=a_p)

    # 2F Curved Semicircular Balustraded Balcony!
    rot_pts_slab = [(rot_cx + (rot_r + 0.30) * math.cos(math.pi * i / 18),
                     rot_cy + (rot_r + 0.30) * math.sin(math.pi * i / 18)) for i in range(19)]
    add_prism_xy(bm, rot_pts_slab, Z_1F_TOP, Z_1F_TOP + 0.32, mat_idx=1)
    # Curved stone balustrade segments + 4 pedestals along the semicircle
    bal_r = rot_r + 0.12
    n_arc = 12
    for bi in range(n_arc):
        a0 = math.pi * bi / n_arc
        a1 = math.pi * (bi + 1) / n_arc
        p_a = (rot_cx + bal_r * math.cos(a0), rot_cy + bal_r * math.sin(a0))
        p_b = (rot_cx + bal_r * math.cos(a1), rot_cy + bal_r * math.sin(a1))
        bo.add_baluster_run(bm, p_a, p_b, Z_1F_TOP + 0.32, height=0.92, spacing=0.26, mat_stone=1, rail_w=0.24)
    for pj in (0, 4, 8, 12):
        aj = math.pi * pj / 12.0
        add_box(bm, rot_cx + bal_r * math.cos(aj), rot_cy + bal_r * math.sin(aj),
                Z_1F_TOP + 0.80, 0.42, 0.42, 0.96, 1, rot_z=aj)

    # 2F NW Pavilion North Facade behind Semicircular Balcony: 3 arched French doors + pilasters + triangular pediment!
    for dx_nw in (-2.05, 0.0, 2.05):
        add_window_unit(bm, (rot_cx + dx_nw, 16.62, Z_1F_TOP + 2.40), (0, 1),
                        width=1.28, height=3.20, arched=True, louvered=True, frame_depth=0.22)
    for px_nw in (-3.15, -1.02, 1.02, 3.15):
        bo.add_corinthian_column(bm, (rot_cx + px_nw, 16.82, Z_1F_TOP + 0.32),
                                 Z_2F_TOP - Z_1F_TOP - 0.75, radius=0.19, fluted=True, mat_stone=0, mat_ornament=1)
    add_triangular_pediment(bm, (rot_cx, 16.75, Z_2F_TOP + 0.45), (0, 1),
                            span_w=7.6, apex_h=1.95, depth=0.60, with_relief=True)

    # East return wall of NW Pavilion (facing North veranda — clearly visible in photo 22!)
    add_window_unit(bm, (-15.08, 14.0, Z_PLINTH + 2.35), (1, 0), width=1.42, height=2.95,
                    arched=False, n_cols=2, n_rows=3, frame_depth=0.20)
    add_window_unit(bm, (-15.08, 14.0, Z_1F_TOP + 2.40), (1, 0), width=1.42, height=3.00,
                    arched=False, n_cols=2, n_rows=3, frame_depth=0.20)

    # West Wing recessed inner wall windows (inside West 4-bay open veranda, x = -25.82!)
    for wy_w in (0.4, 4.9, 9.4, 13.9):
        add_window_unit(bm, (-25.82, wy_w, Z_PLINTH + 2.35), (-1, 0), width=1.42, height=3.15,
                        arched=True, louvered=True, frame_depth=0.18)
        add_window_unit(bm, (-25.82, wy_w, Z_1F_TOP + 2.40), (-1, 0), width=1.42, height=3.20,
                        arched=False, louvered=True, frame_depth=0.18)

    # North Elevated Stone Garden Terrace + Turned Balustrades + Curved Grand Staircases (R9 — matching photo 22 & 背立面!)
    add_box(bm, -1.95, 13.5, 0.55, 26.4, 4.2, 1.10, mat_idx=10)
    add_box(bm, -1.95, 15.62, 1.06, 26.6, 0.36, 0.16, mat_idx=1)
    # Terrace stone balustrade broken symmetrically at the central grand curved staircase (x in [-4.0, +0.2])!
    bo.add_baluster_run(bm, (-14.7, 15.48), (-4.25, 15.48), 1.10, height=0.94, spacing=0.28, mat_stone=1, rail_w=0.28)
    bo.add_baluster_run(bm, (0.45, 15.48), (10.7, 15.48), 1.10, height=0.94, spacing=0.28, mat_stone=1, rail_w=0.28)
    # Heavy carved granite balustrade piers flanking the central curved staircase & terrace ends
    for px_t in (-14.9, -9.5, -4.10, 0.30, 5.6, 10.9):
        add_box(bm, px_t, 15.48, 1.62, 0.68, 0.68, 1.08, 1)
        add_box(bm, px_t, 15.48, 2.20, 0.80, 0.80, 0.14, 1)
    # Sweeping curved grand stone garden staircase descending to North garden (photo 22 & 背立面!)
    add_curved_garden_stair(bm, -1.90, 15.60, z_top=1.10, width=3.8, n_steps=6)

    # R9: Classical 5-Globe Cast-Iron Palace Streetlamps (exact positions from 正面圖 & photo 11!)
    for lx, ly in [(-18.2, -13.5), (-11.2, -13.5), (9.2, -14.0), (16.4, -14.0), (27.6, 5.8)]:
        add_palace_lamp_post(bm, lx, ly, z0=0.0, height=3.85)

    # -----------------------------------------------------------------------
    # 7. CONTINUOUS FRENCH SECOND-EMPIRE MANSARD ROOFS (Fixed per R1 critique!)
    # -----------------------------------------------------------------------
    # 7a. Central Grand 3-Part Mansard Dome (seamless bell-curve shoulders + ornate central finial spire per 正面圖!)
    add_mansard_block(bm, -1.2, -5.0, Z_2F_TOP + 0.62, 19.65, 9.8, 13.8, 4.8, 8.4,
                      mat_slate=5, mat_copper=6, curve_bulge=0.06, n_steps=8)
    for sx in (-1, 1):
        add_mansard_block(bm, -1.2 + sx * 4.9, -5.0, Z_2F_TOP + 0.62, 17.35, 6.2, 13.0, 2.8, 8.4,
                          mat_slate=5, mat_copper=6, curve_bulge=0.34, n_steps=8)
        # Circular bronze oculus dormer on each curved Mansard shoulder (photo 74 & 正面圖!)
        add_oculus_dormer(bm, (-1.2 + sx * 4.65, -11.65, 15.20), (0, -1), radius=0.62, mat_dormer=9, mat_glass=8)
    # Giant Central Baroque Dormer rising right behind the sculpted triangular pediment!
    add_central_grand_dormer(bm, -1.2, -11.35, 14.35, mat_dormer=9, mat_wood=7, mat_orn=1)
    bo.add_roof_cresting(bm, (-3.6, -9.2), (1.2, -9.2), 20.00, height=0.65, mat_metal=4)
    bo.add_roof_cresting(bm, (-3.6, -0.8), (1.2, -0.8), 20.00, height=0.65, mat_metal=4)
    bo.add_finial_spire(bm, (-1.2, -9.2, 20.00), height=2.75, mat_metal=4)

    # 7b. CONTINUOUS North-Central & South-Wing Mansard Roofs (extended to y=-7.8 so 3+3 South dormers sit per 正面圖!)
    add_mansard_block(bm, -1.6, 1.8, Z_2F_TOP + 0.55, 16.65, 43.2, 18.8, 37.8, 12.6,
                      mat_slate=5, mat_copper=6, curve_bulge=0.0)
    # 7c. NW Projecting Pavilion Steep Mansard Roof
    add_mansard_block(bm, -21.8, 10.2, Z_2F_TOP + 0.60, 17.75, 13.4, 12.6, 7.6, 6.8,
                      mat_slate=5, mat_copper=6, curve_bulge=0.0)
    # 7d. West Wing South-North Connector Mansard (tucked cleanly back to y=-6.6 so far-left South dormer is 100% crisp!)
    add_mansard_block(bm, -22.2, 0.4, Z_2F_TOP + 0.55, 16.65, 12.4, 14.0, 7.4, 8.6,
                      mat_slate=5, mat_copper=6, curve_bulge=0.0)
    # 7e. East Wing Inner Mansard (set back cleanly behind flat East veranda terrace — ZERO modern AC units!)
    add_mansard_block(bm, 16.2, 6.8, Z_2F_TOP + 0.58, 16.65, 11.4, 15.6, 6.8, 10.4,
                      mat_slate=5, mat_copper=6, curve_bulge=0.0)

    # -----------------------------------------------------------------------
    # 8. R8: COMPLETE 1913 BLUEPRINT ROOFSCAPE (18 DORMERS, CHIMNEYS, CUPOLA, CRESTING & SPIRES!)
    # -----------------------------------------------------------------------
    z_dorm = Z_2F_TOP + 1.05
    # 8a. SOUTH WINGS: 3+3 = 6 Baroque Pedimented Mansard Dormers (exact 正面圖 & Lego model!)
    for sx_w in (-19.6, -15.8, -12.0):
        add_mansard_dormer(bm, (sx_w, -6.95, z_dorm), (0, -1), width=1.68, height=2.55, arched_hood=False)
    for sx_e in (9.6, 13.3, 17.0):
        add_mansard_dormer(bm, (sx_e, -6.95, z_dorm), (0, -1), width=1.68, height=2.55, arched_hood=False)

    # 8b. NORTH REAR SLOPE (背立面): 4 Central Pedimented Dormers + 2 Flanking Oculus Dormers!
    for nx_d in (-7.2, -3.6, 0.0, 3.6):
        add_mansard_dormer(bm, (nx_d, 10.45, z_dorm), (0, 1), width=1.72, height=2.60, arched_hood=False)
    for nx_oc in (-11.6, 7.8):
        add_oculus_dormer(bm, (nx_oc, 10.25, z_dorm + 1.35), (0, 1), radius=0.60, mat_dormer=9, mat_glass=8)

    # 8c. EAST WING NORTH RETURN (1 dormer) & EAST FLANK (右側面: 2 dormers)
    add_mansard_dormer(bm, (16.5, 13.90, z_dorm), (0, 1), width=1.72, height=2.55, arched_hood=False)
    for ey_d in (2.6, 8.4):
        add_mansard_dormer(bm, (21.15, ey_d, z_dorm), (1, 0), width=1.68, height=2.50, arched_hood=False)

    # 8d. NW PAVILION (背立面 right & photo 22): 1 Grand Arched North Dormer + 1 East-Facing Dormer
    add_mansard_dormer(bm, (-20.3, 15.65, z_dorm + 0.55), (0, 1), width=2.05, height=2.95, arched_hood=True)
    add_mansard_dormer(bm, (-15.75, 11.4, z_dorm + 0.35), (1, 0), width=1.65, height=2.45, arched_hood=False)

    # 8e. WEST FLANK (左側面: 3 dormers along West Mansard slope)
    for wy_d in (-1.8, 3.2, 8.6):
        add_mansard_dormer(bm, (-27.55, wy_d, z_dorm), (-1, 0), width=1.65, height=2.50, arched_hood=False)

    # 8f. CENTRAL ROOFTOP SKYLIGHT CUPOLA (seen in 背立面 top center & Z19 aerial!)
    cup_cx, cup_cy, cup_z = -1.6, 3.2, 17.00
    add_box(bm, cup_cx, cup_cy, cup_z + 0.55, 7.8, 4.4, 1.10, 6)
    add_box(bm, cup_cx, cup_cy, cup_z + 0.55, 7.9, 3.8, 0.58, 8)
    add_box(bm, cup_cx, cup_cy, cup_z + 0.55, 7.2, 4.5, 0.58, 8)
    add_mansard_block(bm, cup_cx, cup_cy, cup_z + 1.10, cup_z + 2.05, 8.3, 4.9, 3.6, 1.6,
                      mat_slate=6, mat_copper=6, n_steps=3)
    bo.add_finial_spire(bm, (cup_cx, cup_cy, cup_z + 2.40), height=2.15, mat_metal=4)

    # 8g. TALL MOLDED BAROQUE STONE CHIMNEYS (exact positions from 右側面, 左側面, 背立面 & photo 11!)
    add_baroque_chimney(bm, 18.8, -3.6, 14.5, height=4.4, w=1.55, d=1.15)  # Behind SE sunroom (右側面!)
    add_baroque_chimney(bm, 19.6, 10.6, 14.5, height=4.2, w=1.45, d=1.05)  # East wing north (photo 11!)
    add_baroque_chimney(bm, -25.4, 5.2, 14.5, height=4.3, w=1.45, d=1.05)  # West wing (左側面!)
    add_baroque_chimney(bm, -10.8, 6.4, 14.5, height=4.1, w=1.35, d=1.05)  # North-West inner (背立面!)
    add_baroque_chimney(bm, 7.4, 6.4, 14.5, height=4.1, w=1.35, d=1.05)    # North-East inner (背立面!)

    # 8h. CONTINUOUS CAST-IRON FRENCH MANSARD RIDGE CRESTING & FINIAL SPIRES (正面圖 & 背立面!)
    # South wing ridge cresting (left & right of central dome)
    bo.add_roof_cresting(bm, (-20.2, -4.5), (-7.8, -4.5), 17.00, height=0.58, mat_metal=4)
    bo.add_roof_cresting(bm, (5.4, -4.5), (17.2, -4.5), 17.00, height=0.58, mat_metal=4)
    # Continuous North ridge cresting
    bo.add_roof_cresting(bm, (-17.5, 8.1), (15.5, 8.1), 17.00, height=0.58, mat_metal=4)
    # East & West wing ridge cresting
    bo.add_roof_cresting(bm, (19.6, 1.6), (19.6, 12.0), 17.00, height=0.56, mat_metal=4)
    bo.add_roof_cresting(bm, (-25.8, -5.2), (-25.8, 13.6), 17.00, height=0.56, mat_metal=4)
    # NW pavilion top cresting + spire
    bo.add_roof_cresting(bm, (-25.4, 13.6), (-18.0, 13.6), 18.10, height=0.58, mat_metal=4)
    bo.add_finial_spire(bm, (-21.8, 13.6, 18.10), height=2.25, mat_metal=4)
    # Wing hip corner lightning spires (matching 正面圖 & 背立面!)
    for sp_xy in [(-18.5, -4.5), (14.8, -4.5), (17.0, 12.0), (-25.6, 1.6)]:
        bo.add_finial_spire(bm, (sp_xy[0], sp_xy[1], 17.00), height=2.10, mat_metal=4)

    # R10: Crisp oxidized-copper Mansard hip ridge roll moldings on central dome & NW pavilion
    for (p0, p1) in [
        (Vector((-6.1, -11.9, Z_2F_TOP + 0.72)), Vector((-3.6, -9.2, 19.65))),
        (Vector((3.7, -11.9, Z_2F_TOP + 0.72)),  Vector((1.2, -9.2, 19.65))),
        (Vector((-6.1, 1.9, Z_2F_TOP + 0.72)),   Vector((-3.6, -0.8, 19.65))),
        (Vector((3.7, 1.9, Z_2F_TOP + 0.72)),    Vector((1.2, -0.8, 19.65))),
        (Vector((-28.5, 16.5, Z_2F_TOP + 0.70)), Vector((-25.6, 13.6, 17.75))),
        (Vector((-15.1, 16.5, Z_2F_TOP + 0.70)), Vector((-18.0, 13.6, 17.75))),
        (Vector((21.9, 14.6, Z_2F_TOP + 0.68)),  Vector((19.6, 12.0, 16.65))),
    ]:
        bo._add_tube_along_pts(bm, [p0, p1], 0.11, sides=6, mat_idx=6, smooth_spline=False)

    # R10: Porte-Cochère curved carriage drive flanking granite curbs (matching photo 01 & 正面圖!)
    for sx in (-1.0, 1.0):
        curb_pts = [
            Vector((cx_p + sx * 3.8, -20.8, 0.22)),
            Vector((cx_p + sx * 4.4, -22.2, 0.18)),
            Vector((cx_p + sx * 6.8, -23.1, 0.15)),
            Vector((cx_p + sx * 12.0, -23.5, 0.14)),
        ]
        bo._add_tube_along_pts(bm, curb_pts, 0.16, sides=6, mat_idx=1, smooth_spline=True)


def render_views(scene, out_dir, prefix, full_10=False):
    os.makedirs(out_dir, exist_ok=True)
    cam_data = bpy.data.cameras.new("Cam")
    cam_obj = bpy.data.objects.new("Cam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    cam_data.clip_end = 500.0

    views = [
        ("01_south_front",     (-1.0, -74.0, 14.5), (-1.0, -4.0, 9.0), 36),
        ("02_se_hero",         (52.0, -50.0, 18.0), (1.0, -2.0, 8.8),  36),
        ("03_sw_hero",         (-52.0, -48.0, 17.5),(-2.0, -2.0, 8.8), 36),
        ("04_north_garden",    (-3.0, 68.0, 15.5),  (-3.0, 4.0, 8.5),  36),
        ("05_east_flank",      (56.0, 3.0, 13.0),   (16.0, 2.0, 8.5),  38),
        ("06_aerial_top",      (0.0, -4.0, 98.0),   (0.0, 0.0, 6.0),   45),
    ]
    if full_10:
        views.extend([
            ("07_west_flank",      (-56.0, 4.0, 14.0),  (-16.0, 2.0, 8.5), 38),
            ("08_ne_birdeye",      (48.0, 50.0, 28.0),  (0.0, 2.0, 8.0),   36),
            ("09_closeup_porte",   (-1.2, -39.0, 12.2), (-1.2, -12.0, 12.2), 40),
            ("10_closeup_se_tower",(42.0, -24.0, 13.5), (24.0, -7.0, 12.2), 40),
        ])

    paths = []
    for name, loc, tgt, lens in views:
        cam_data.lens = lens
        cam_obj.location = Vector(loc)
        direction = Vector(tgt) - Vector(loc)
        cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        out_p = os.path.join(out_dir, f"{prefix}_{name}.png")
        scene.render.filepath = out_p
        bpy.ops.render.render(write_still=True)
        paths.append(out_p)
    return paths


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--round", type=int, default=2)
    parser.add_argument("--full10", action="store_true")
    parser.add_argument("--save-blend", type=str, default="")
    parser.add_argument("--out-dir", type=str, default="outbox/v5_run/taipei_guest_house")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])

    scene = setup_scene()
    mats = create_materials()

    bm = bmesh.new()
    build_guest_house(bm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Taipei_Guest_House_1940")
    bm.to_mesh(mesh)
    v_cnt, f_cnt = len(bm.verts), len(bm.faces)
    bm.free()

    for m in mats:
        mesh.materials.append(m)
    obj = bpy.data.objects.new("Taipei_Guest_House_1940", mesh)
    scene.collection.objects.link(obj)

    print(f"[R{args.round}] Built Taipei_Guest_House_1940: {v_cnt:,} verts, {f_cnt:,} faces")

    if args.save_blend:
        os.makedirs(os.path.dirname(args.save_blend), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=args.save_blend)
        print(f"Saved master blend: {args.save_blend}")

    prefix = f"r{args.round:02d}"
    paths = render_views(scene, args.out_dir, prefix, full_10=args.full10)
    print(f"Rendered {len(paths)} views in {args.out_dir} ({prefix})")


if __name__ == "__main__":
    main()
