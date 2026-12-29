"""
Taihoku Public Hall / 臺北公會堂 (中山堂, 1936 Ide Kaoru / 井手薰)
v5 Controlled Experiment Script: Arm A (R1–R4) vs Arm B (R5–R8)
Exact 1936 National Taiwan Library blueprints (平面建築圖 / 正立面圖 / 縱斷面圖) +
OSM Way 232326529 aligned footprint (excluding post-war far-West annex beyond x=-46).

Coordinate frame:
  +X = East Main Front (延平南路廣場, triple-arch porte-cochère)
  -X = West Rear (光復廳 / 大廣間 + West terrace)
  +Y = North Flank (永綏街 / 廣場北側)
  -Y = South Flank (秀山街 / 衡陽路側 + South 4-column side porte-cochère)
"""

import os
import sys
import math
import time
import argparse
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import lib_baroque_ornaments as bo

# ---------------------------------------------------------------------------
# 1936 Historical Material Palette (verified from photo 11, 14, 18, 27, 48, 57 & BOCH reports)
# ---------------------------------------------------------------------------
MAT_SPECS = [
    ("Beitou_DefenseTile",  (0.60, 0.57, 0.49, 1.0), 0.78, 0.0),  # 0: 北投淺綠卡其國防色抓紋面磚
    ("WashStone_Podium",    (0.83, 0.82, 0.75, 1.0), 0.72, 0.0),  # 1: 1F 車寄與基座米黃水平分縫洗石子
    ("Terracotta_Relief",   (0.56, 0.34, 0.25, 1.0), 0.74, 0.0),  # 2: 西班牙伊斯蘭紅陶花磚／方勝格柵／壓頂紅瓦
    ("Glazed_GreenTile",    (0.16, 0.36, 0.24, 1.0), 0.24, 0.08), # 3: 中式深綠釉琉璃瓦雨庇
    ("Roof_SageMetal",      (0.46, 0.56, 0.46, 1.0), 0.46, 0.45), # 4: 大集會堂＆光復廳低坡淺灰綠金屬屋頂
    ("Concrete_Trim",       (0.70, 0.68, 0.62, 1.0), 0.74, 0.0),  # 5: 斬石子／窗框與山牆收邊線腳
    ("Bronze_SteelFrame",   (0.16, 0.17, 0.16, 1.0), 0.38, 0.62), # 6: 深黑銅／鋼窗框與欄杆
    ("Glass_Dark",          (0.09, 0.13, 0.17, 1.0), 0.10, 0.22), # 7: 窗戶反光玻璃
    ("Granite_Plaza",       (0.64, 0.64, 0.62, 1.0), 0.80, 0.0),  # 8: 廣場地坪與階梯花崗石
    ("Recess_Shadow",       (0.05, 0.05, 0.06, 1.0), 0.92, 0.0),  # 9: 深陰影內凹面
    ("Lantern_AmberGlass",  (0.92, 0.84, 0.58, 1.0), 0.28, 0.0),  # 10: 車寄與廣場壁燈暖黃鑲嵌玻璃
    ("Stucco_Ceiling",      (0.88, 0.86, 0.81, 1.0), 0.76, 0.0),  # 11: 車寄拱頂天花板灰泥
    ("Beitou_2F_DarkBrown", (0.36, 0.30, 0.25, 1.0), 0.78, 0.0),  # 12: 2F 切角陽臺與下段暖褐深棕面磚跳色帶 (實照11)
]


def setup_scene(engine='BLENDER_WORKBENCH', samples=32, res_x=960, res_y=540):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = engine
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'

    if engine == 'BLENDER_WORKBENCH':
        scene.display.shading.light = 'STUDIO'
        scene.display.shading.studio_light = 'outdoor.sl'
        scene.display.shading.color_type = 'MATERIAL'
        scene.display.shading.show_shadows = True
        scene.display.shading.shadow_intensity = 0.55
        scene.display.shading.show_cavity = True
        scene.display.shading.cavity_type = 'BOTH'
        scene.display.shading.cavity_ridge_factor = 0.70
        scene.display.shading.cavity_valley_factor = 0.85
        if not scene.world:
            scene.world = bpy.data.worlds.new("World")
        scene.world.color = (0.76, 0.84, 0.93)
    else:
        # Cycles AgX with physical Nishita sky (works identically on CPU preview & RTX 2060 OptiX!)
        scene.cycles.device = 'CPU'
        scene.cycles.samples = samples
        scene.cycles.use_adaptive_sampling = True
        scene.cycles.adaptive_threshold = 0.03
        scene.cycles.use_denoising = True
        scene.cycles.denoiser = 'OPENIMAGEDENOISE'
        scene.cycles.max_bounces = 4
        scene.cycles.diffuse_bounces = 2
        scene.cycles.glossy_bounces = 2
        scene.view_settings.view_transform = 'AgX'
        try:
            scene.view_settings.look = 'AgX - Medium High Contrast'
        except Exception:
            pass
        if not scene.world:
            scene.world = bpy.data.worlds.new("TaihokuSky")
        scene.world.use_nodes = True
        nt = scene.world.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputWorld")
        bg = nt.nodes.new("ShaderNodeBackground")
        bg.inputs["Strength"].default_value = 0.80
        sky = nt.nodes.new("ShaderNodeTexSky")
        sky.sky_type = 'NISHITA'
        sky.sun_disc = True
        sky.sun_elevation = math.radians(36.0)
        sky.sun_rotation = math.radians(135.0)  # Crisp sunlight hitting East main front + South flank!
        sky.air_density = 1.15
        sky.dust_density = 1.10
        nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
        nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    return scene


def create_materials(use_pbr_nodes=False):
    mats = []
    for name, col, rough, metal in MAT_SPECS:
        m = bpy.data.materials.new(name)
        m.diffuse_color = col
        m.roughness = rough
        m.metallic = metal
        if use_pbr_nodes:
            m.use_nodes = True
            nt = m.node_tree
            bsdf = nt.nodes.get("Principled BSDF")
            if bsdf:
                bsdf.inputs["Base Color"].default_value = col
                bsdf.inputs["Roughness"].default_value = rough
                bsdf.inputs["Metallic"].default_value = metal
                # Procedural micro-bump for Beitou scratch tiles & wash-stone!
                if name in ("Beitou_DefenseTile", "WashStone_Podium", "Terracotta_Relief"):
                    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
                    noise = nt.nodes.new("ShaderNodeTexNoise")
                    noise.inputs["Scale"].default_value = 35.0 if name == "Beitou_DefenseTile" else 22.0
                    noise.inputs["Detail"].default_value = 6.0
                    ramp = nt.nodes.new("ShaderNodeValToRGB")
                    c_dark = (col[0]*0.86, col[1]*0.86, col[2]*0.86, 1.0)
                    c_lite = (min(1.0, col[0]*1.08), min(1.0, col[1]*1.08), min(1.0, col[2]*1.08), 1.0)
                    ramp.color_ramp.elements[0].color = c_dark
                    ramp.color_ramp.elements[1].color = c_lite
                    bump = nt.nodes.new("ShaderNodeBump")
                    bump.inputs["Strength"].default_value = 0.22 if name == "Beitou_DefenseTile" else 0.14
                    nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
                    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
                    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
                    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
                    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
                elif name == "Lantern_AmberGlass":
                    if "Emission Color" in bsdf.inputs:
                        bsdf.inputs["Emission Color"].default_value = (1.0, 0.85, 0.50, 1.0)
                        bsdf.inputs["Emission Strength"].default_value = 1.2
        mats.append(m)
    return mats


# ---------------------------------------------------------------------------
# Geometry Helpers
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


def add_gable_roof(bm, cx, cy, z_eave, z_ridge, sx, sy, ridge_along='X', mat_roof=4, with_seams=False):
    """Build a crisp low-pitched gable roof (for Main Auditorium along X and West Guangfu Hall along Y)."""
    hx, hy = sx * 0.5, sy * 0.5
    if ridge_along == 'X':
        # Ridge runs East-West (X), slopes face North (+Y) & South (-Y)
        v_sw = bm.verts.new(Vector((cx - hx, cy - hy, z_eave)))
        v_se = bm.verts.new(Vector((cx + hx, cy - hy, z_eave)))
        v_nw = bm.verts.new(Vector((cx - hx, cy + hy, z_eave)))
        v_ne = bm.verts.new(Vector((cx + hx, cy + hy, z_eave)))
        v_rw = bm.verts.new(Vector((cx - hx, cy, z_ridge)))
        v_re = bm.verts.new(Vector((cx + hx, cy, z_ridge)))
        for face_vs in [
            (v_sw, v_se, v_re, v_rw),
            (v_ne, v_nw, v_rw, v_re),
            (v_sw, v_rw, v_nw),
            (v_se, v_ne, v_re),
        ]:
            try:
                f = bm.faces.new(face_vs); f.material_index = mat_roof
            except ValueError:
                pass
        if with_seams:
            # Standing-seam metal ribs running down North & South slopes + ridge cap
            bo._add_tube_along_pts(bm, [Vector((cx - hx, cy, z_ridge + 0.08)),
                                        Vector((cx + hx, cy, z_ridge + 0.08))],
                                   0.11, sides=6, mat_idx=mat_roof, smooth_spline=False)
            n_ribs = int(sx / 1.8)
            for i in range(1, n_ribs):
                rx = cx - hx + i * (sx / n_ribs)
                for sy_s in (-1.0, 1.0):
                    p0 = Vector((rx, cy, z_ridge + 0.05))
                    p1 = Vector((rx, cy + sy_s * hy, z_eave + 0.05))
                    bo._add_tube_along_pts(bm, [p0, p1], 0.045, sides=5, mat_idx=mat_roof, smooth_spline=False)
    else:
        # Ridge runs North-South (Y), slopes face East (+X) & West (-X)
        v_sw = bm.verts.new(Vector((cx - hx, cy - hy, z_eave)))
        v_se = bm.verts.new(Vector((cx + hx, cy - hy, z_eave)))
        v_nw = bm.verts.new(Vector((cx - hx, cy + hy, z_eave)))
        v_ne = bm.verts.new(Vector((cx + hx, cy + hy, z_eave)))
        v_rs = bm.verts.new(Vector((cx, cy - hy, z_ridge)))
        v_rn = bm.verts.new(Vector((cx, cy + hy, z_ridge)))
        for face_vs, mi in [
            ((v_sw, v_nw, v_rn, v_rs), mat_roof),
            ((v_ne, v_se, v_rs, v_rn), mat_roof),
            ((v_sw, v_rs, v_se), 0),  # Brick-tile gable end wall (fixed in R7 per sw_west_rear audit!)
            ((v_nw, v_ne, v_rn), 0),
        ]:
            try:
                f = bm.faces.new(face_vs); f.material_index = mi
            except ValueError:
                pass
        if with_seams:
            bo._add_tube_along_pts(bm, [Vector((cx, cy - hy, z_ridge + 0.08)),
                                        Vector((cx, cy + hy, z_ridge + 0.08))],
                                   0.11, sides=6, mat_idx=mat_roof, smooth_spline=False)
            n_ribs = int(sy / 1.8)
            for i in range(1, n_ribs):
                ry = cy - hy + i * (sy / n_ribs)
                for sx_s in (-1.0, 1.0):
                    p0 = Vector((cx, ry, z_ridge + 0.05))
                    p1 = Vector((cx + sx_s * hx, ry, z_eave + 0.05))
                    bo._add_tube_along_pts(bm, [p0, p1], 0.045, sides=5, mat_idx=mat_roof, smooth_spline=False)


def add_hollow_arch_wall(bm, p_start, p_end, normal_dir, n_arches, z0, z1, wall_thick,
                         pier_w=1.35, arch_drop=0.85, mat_wall=1, mat_trim=5, molded=False):
    """Build true hollow arched opening wall (for 1F Triple-Arch Porte-Cochère East + N/S drive arches)."""
    v0 = Vector((p_start[0], p_start[1], 0.0))
    v1 = Vector((p_end[0], p_end[1], 0.0))
    dv = v1 - v0
    L = dv.length
    t_dir = dv.normalized()
    n = Vector((normal_dir[0], normal_dir[1], 0.0)).normalized()
    ang = math.atan2(dv.y, dv.x)
    bay_w = L / n_arches
    span = max(1.2, bay_w - pier_w)
    hr = span * 0.5
    # Basket-handle / gently flattened arch (signature of Taihoku Public Hall porte-cochère!)
    arch_h = hr * 0.72
    z_sp = z1 - arch_drop - arch_h

    # Piers (ZERO coplanar overlap with spandrels! End piers span exactly [0, pier_w*0.5] & [L-pier_w*0.5, L]!)
    for i in range(n_arches + 1):
        pw = pier_w if (0 < i < n_arches) else pier_w * 0.50
        off = i * bay_w + (pw * 0.5 if i == 0 else (-pw * 0.5 if i == n_arches else 0.0))
        pc = v0 + t_dir * off
        add_box(bm, pc.x, pc.y, (z0 + z1) * 0.5, pw - 0.01, wall_thick, z1 - z0, mat_wall, rot_z=ang)
        # Base plinth pad
        add_box(bm, pc.x, pc.y, z0 + 0.22, pw + 0.12, wall_thick + 0.14, 0.44, mat_trim, rot_z=ang)

    # Arched spandrels
    segs = 14
    for b in range(n_arches):
        bc = v0 + t_dir * ((b + 0.5) * bay_w)
        arch_pts_out = []
        for s in range(segs):
            a0 = math.pi * s / segs
            a1 = math.pi * (s + 1) / segs
            x0, az0 = -hr * math.cos(a0), z_sp + arch_h * math.sin(a0)
            x1, az1 = -hr * math.cos(a1), z_sp + arch_h * math.sin(a1)
            pts_f = [
                bm.verts.new(Vector((bc.x, bc.y, 0.0)) + t_dir * x0 + n * (wall_thick * 0.5) + Vector((0, 0, az0))),
                bm.verts.new(Vector((bc.x, bc.y, 0.0)) + t_dir * x1 + n * (wall_thick * 0.5) + Vector((0, 0, az1))),
                bm.verts.new(Vector((bc.x, bc.y, 0.0)) + t_dir * x1 + n * (wall_thick * 0.5) + Vector((0, 0, z1))),
                bm.verts.new(Vector((bc.x, bc.y, 0.0)) + t_dir * x0 + n * (wall_thick * 0.5) + Vector((0, 0, z1))),
            ]
            pts_b = [
                bm.verts.new(Vector((bc.x, bc.y, 0.0)) + t_dir * x0 - n * (wall_thick * 0.5) + Vector((0, 0, az0))),
                bm.verts.new(Vector((bc.x, bc.y, 0.0)) + t_dir * x1 - n * (wall_thick * 0.5) + Vector((0, 0, az1))),
                bm.verts.new(Vector((bc.x, bc.y, 0.0)) + t_dir * x1 - n * (wall_thick * 0.5) + Vector((0, 0, z1))),
                bm.verts.new(Vector((bc.x, bc.y, 0.0)) + t_dir * x0 - n * (wall_thick * 0.5) + Vector((0, 0, z1))),
            ]
            try:
                f1 = bm.faces.new(pts_f); f1.material_index = mat_wall
                f2 = bm.faces.new(list(reversed(pts_b))); f2.material_index = mat_wall
                f3 = bm.faces.new((pts_f[0], pts_b[0], pts_b[1], pts_f[1])); f3.material_index = mat_wall
                f4 = bm.faces.new((pts_f[3], pts_f[2], pts_b[2], pts_b[3])); f4.material_index = mat_wall
            except ValueError:
                pass
            if molded:
                arch_pts_out.append(Vector((bc.x, bc.y, az0)) + t_dir * x0 + n * (wall_thick * 0.5 + 0.09))
        if molded:
            arch_pts_out.append(Vector((bc.x, bc.y, z_sp)) + t_dir * hr + n * (wall_thick * 0.5 + 0.09))
            bo._add_tube_along_pts(bm, arch_pts_out, 0.14, sides=6, mat_idx=mat_trim, smooth_spline=False)


def add_moorish_window(bm, center_pos, normal_dir, width, height, arched=True,
                       n_cols=2, n_rows=3, mat_frame=6, mat_glass=7, mat_trim=5,
                       mat_terra=2, relief_detail=False, spandrel_h=0.0):
    """
    Build Taihoku Public Hall's signature Spanish-Islamic / Art-Deco recessed window:
    - Proud dark recess + reflective glass + steel-bronze mullions
    - Optional semicircular arch with sculpted pineapple/botanical terracotta tympanum relief (R5+)
    - Optional vertical decorative terracotta spandrel tile panel below sill (R5+)
    """
    n = Vector((normal_dir[0], normal_dir[1], 0.0)).normalized()
    ang = math.atan2(n.y, n.x)
    xf = Matrix.Translation(Vector(center_pos)) @ Euler((0, 0, ang), 'XYZ').to_matrix().to_4x4()

    def lbox(lx, ly, lz, sx, sy, sz, mi):
        m = xf @ Matrix.Translation((lx, ly, lz)) @ Matrix.Diagonal((sx, sy, sz, 1.0))
        res = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
        for v in res["verts"]:
            for f in v.link_faces:
                f.material_index = mi

    hw, hh = width * 0.5, height * 0.5
    lbox(0.03, 0.0, 0.0, 0.04, width, height, 9)
    lbox(0.07, 0.0, 0.0, 0.04, width - 0.12, height - 0.12, mat_glass)

    # Steel-bronze frame & grid mullions
    lbox(0.11, -hw + 0.05, 0.0, 0.08, 0.09, height, mat_frame)
    lbox(0.11, +hw - 0.05, 0.0, 0.08, 0.09, height, mat_frame)
    lbox(0.11, 0.0, -hh + 0.05, 0.08, width, 0.09, mat_frame)
    lbox(0.11, 0.0, +hh - 0.05, 0.08, width, 0.09, mat_frame)
    for c in range(1, n_cols):
        lbox(0.11, -hw + c * width / n_cols, 0.0, 0.06, 0.045, height - 0.14, mat_frame)
    for r in range(1, n_rows):
        lbox(0.11, 0.0, -hh + r * height / n_rows, 0.06, width - 0.14, 0.045, mat_frame)

    # Proud stone sill & jambs
    lbox(0.13, 0.0, -hh - 0.08, 0.26, width + 0.32, 0.15, mat_trim)
    lbox(0.10, -hw - 0.07, 0.0, 0.20, 0.14, height + 0.08, mat_trim)
    lbox(0.10, +hw + 0.07, 0.0, 0.20, 0.14, height + 0.08, mat_trim)

    if arched:
        r = hw + 0.06
        z_sp = hh
        # Semicircular Spanish-Islamic molded stone archivolt + terracotta/cream pineapple tympanum!
        segs = 12
        pts_arch = []
        for s in range(segs + 1):
            a = math.pi * s / segs
            pts_arch.append(xf @ Vector((0.15, r * math.cos(a), z_sp + r * 1.15 * math.sin(a))))
            if s < segs:
                a1 = math.pi * (s + 1) / segs
                p0 = xf @ Vector((0.06, (r - 0.06) * math.cos(a), z_sp + (r - 0.06) * 1.15 * math.sin(a)))
                p1 = xf @ Vector((0.06, (r - 0.06) * math.cos(a1), z_sp + (r - 0.06) * 1.15 * math.sin(a1)))
                pc = xf @ Vector((0.06, 0.0, z_sp))
                try:
                    f = bm.faces.new((bm.verts.new(pc), bm.verts.new(p0), bm.verts.new(p1)))
                    f.material_index = mat_trim if relief_detail else mat_terra
                except ValueError:
                    pass
        bo._add_tube_along_pts(bm, pts_arch, 0.12 if relief_detail else 0.09, sides=6,
                               mat_idx=mat_trim, smooth_spline=False)
        if relief_detail:
            # Sculpted Taiwanese pineapple/botanical rosette medallion inside the arched tympanum (photo 11 & 48!)
            med_c = xf @ Vector((0.12, 0.0, z_sp + r * 0.52))
            bo.add_frieze_cartouche(bm, med_c, n, width=width * 0.72, height=r * 0.78,
                                    depth=0.14, mat_ornament=mat_terra)
    else:
        lbox(0.12, 0.0, +hh + 0.09, 0.24, width + 0.28, 0.16, mat_trim)

    if spandrel_h > 0.1:
        # Recessed decorative red-terracotta geometric spandrel panel below window sill (photos 14, 18, 57!)
        lbox(0.06, 0.0, -hh - 0.16 - spandrel_h * 0.5, 0.10, width, spandrel_h, mat_terra)
        if relief_detail:
            # 3D diagonal diamond relief inside the terracotta spandrel tile!
            for dy_s in (-0.24, 0.0, 0.24):
                lbox(0.11, dy_s * width, -hh - 0.16 - spandrel_h * 0.5, 0.08, 0.12, spandrel_h * 0.65, mat_trim)


def add_oculus_window(bm, center_pos, normal_dir, radius=0.72, mat_trim=5, mat_glass=7,
                      mat_frame=6, detailed=False):
    """Build one of the 6 iconic circular bull's-eye oculus windows across the upper East gable."""
    n = Vector((normal_dir[0], normal_dir[1], 0.0)).normalized()
    ang = math.atan2(n.y, n.x)
    xf = Matrix.Translation(Vector(center_pos)) @ Euler((0, 0, ang), 'XYZ').to_matrix().to_4x4()
    segs = 16
    bo._add_tube_along_pts(bm, [xf @ Vector((0.02, 0, 0)), xf @ Vector((0.09, 0, 0))],
                           radius * 0.85, sides=segs, mat_idx=mat_glass, cap=True, smooth_spline=False)
    ring = [xf @ Vector((0.14, radius * math.cos(2 * math.pi * i / segs),
                         radius * math.sin(2 * math.pi * i / segs))) for i in range(segs + 1)]
    bo._add_tube_along_pts(bm, ring, 0.13 if detailed else 0.10, sides=6, mat_idx=mat_trim,
                           cap=False, smooth_spline=False)
    if detailed:
        # Center vertical mullion bar (visible in 1940 photo 48!)
        m = xf @ Matrix.Translation((0.11, 0, 0)) @ Matrix.Diagonal((0.06, 0.07, radius * 1.65, 1.0))
        res = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
        for v in res["verts"]:
            for f in v.link_faces:
                f.material_index = mat_frame


def add_diamond_fangsheng_grille(bm, center_pos, normal_dir, w=1.65, h=2.45,
                                 mat_terra=2, detailed=False):
    """
    Build the iconic Taiwanese red-terracotta diamond '方勝 / 菱形' ventilation grille
    flanking the 6 arched windows on the East front gable (photos 11, 48, 57!).
    """
    n = Vector((normal_dir[0], normal_dir[1], 0.0)).normalized()
    ang = math.atan2(n.y, n.x)
    xf = Matrix.Translation(Vector(center_pos)) @ Euler((0, 0, ang), 'XYZ').to_matrix().to_4x4()
    hw, hh = w * 0.5, h * 0.5
    # Dark recessed diamond backing
    d_pts = [xf @ Vector((0.04, 0, hh)), xf @ Vector((0.04, hw, 0)),
             xf @ Vector((0.04, 0, -hh)), xf @ Vector((0.04, -hw, 0))]
    try:
        f = bm.faces.new([bm.verts.new(p) for p in d_pts])
        f.material_index = 9
    except ValueError:
        pass
    # Outer red-terracotta diamond frame
    frame_pts = [xf @ Vector((0.12, 0, hh)), xf @ Vector((0.12, hw, 0)),
                 xf @ Vector((0.12, 0, -hh)), xf @ Vector((0.12, -hw, 0)),
                 xf @ Vector((0.12, 0, hh))]
    bo._add_tube_along_pts(bm, frame_pts, 0.10, sides=6, mat_idx=mat_terra, smooth_spline=False)
    # 3D diagonal intersecting terracotta lattice bars (R5+ full dense mesh vs R2 simple cross!)
    n_bars = 5 if detailed else 2
    for k in range(1, n_bars):
        t = k / n_bars
        # NE-SW diagonal bar
        p_a = xf @ Vector((0.10, -hw * (1 - t), hh * t))
        p_b = xf @ Vector((0.10, hw * t, -hh * (1 - t)))
        bo._add_tube_along_pts(bm, [p_a, p_b], 0.055, sides=5, mat_idx=mat_terra, smooth_spline=False)
        # NW-SE diagonal bar
        p_c = xf @ Vector((0.10, hw * (1 - t), hh * t))
        p_d = xf @ Vector((0.10, -hw * t, -hh * (1 - t)))
        bo._add_tube_along_pts(bm, [p_c, p_d], 0.055, sides=5, mat_idx=mat_terra, smooth_spline=False)


def add_green_tile_canopy(bm, p0, p1, normal_dir, z_wall, depth=1.15, drop=0.45,
                          mat_green=3, mat_trim=5, barrel_tiles=False):
    """Build Ide Kaoru's signature Chinese green glazed ceramic tile rain canopy (綠色琉璃瓦雨庇, photo 18!)."""
    v0 = Vector((p0[0], p0[1], 0.0))
    v1 = Vector((p1[0], p1[1], 0.0))
    dv = v1 - v0
    L = dv.length
    t_dir = dv.normalized()
    n = Vector((normal_dir[0], normal_dir[1], 0.0)).normalized()
    # Sloped canopy slab
    a0 = v0 + Vector((0, 0, z_wall))
    a1 = v1 + Vector((0, 0, z_wall))
    b0 = v0 + n * depth + Vector((0, 0, z_wall - drop))
    b1 = v1 + n * depth + Vector((0, 0, z_wall - drop))
    # Top & underside
    va0, va1, vb0, vb1 = bm.verts.new(a0), bm.verts.new(a1), bm.verts.new(b0), bm.verts.new(b1)
    va0d, va1d, vb0d, vb1d = (bm.verts.new(p - Vector((0, 0, 0.14))) for p in (a0, a1, b0, b1))
    for q, mi in [
        ((va0, va1, vb1, vb0), mat_green),
        ((va1d, va0d, vb0d, vb1d), mat_trim),
        ((vb0, vb1, vb1d, vb0d), mat_green),
        ((va0, vb0, vb0d, va0d), mat_trim),
        ((va1, va1d, vb1d, vb1), mat_trim),
    ]:
        try:
            f = bm.faces.new(q); f.material_index = mi
        except ValueError:
            pass
    if barrel_tiles:
        # 3D Chinese green glazed barrel-tile ribs & circular eave drip end-caps!
        n_tiles = max(4, int(L / 0.28))
        for i in range(n_tiles + 1):
            frac = i / n_tiles
            p_top = a0.lerp(a1, frac) + Vector((0, 0, 0.06))
            p_bot = b0.lerp(b1, frac) + Vector((0, 0, 0.06))
            bo._add_tube_along_pts(bm, [p_top, p_bot], 0.055, sides=6, mat_idx=mat_green, smooth_spline=False)


def add_parapet_red_coping(bm, p0, p1, z_top, width=0.55, mat_terra=2, barrel_tiles=False):
    """Add Taiwanese red terracotta parapet coping tiles (女兒牆紅陶瓦壓頂, photos 11, 14, 18!)."""
    v0 = Vector((p0[0], p0[1], z_top))
    v1 = Vector((p1[0], p1[1], z_top))
    dv = v1 - v0
    L = dv.length
    if L < 0.2: return
    ang = math.atan2(dv.y, dv.x)
    mid = (v0 + v1) * 0.5
    add_box(bm, mid.x, mid.y, z_top + 0.11, L + 0.12, width, 0.22, mat_terra, rot_z=ang)
    if barrel_tiles:
        n_t = max(3, int(L / 0.34))
        t_dir = dv.normalized()
        perp = Vector((-t_dir.y, t_dir.x, 0.0))
        for i in range(n_t + 1):
            c = v0.lerp(v1, i / n_t) + Vector((0, 0, 0.24))
            bo._add_tube_along_pts(bm, [c - perp * (width * 0.52), c + perp * (width * 0.52)],
                                   0.065, sides=6, mat_idx=mat_terra, smooth_spline=False)


def add_zigzag_frieze(bm, p0, p1, normal_dir, z_center, height=0.55, mat_terra=2, mat_trim=5):
    """Add Ide Kaoru's signature Art-Deco V-zigzag geometric tile frieze band (1936 photo 57!)."""
    v0 = Vector((p0[0], p0[1], 0.0))
    v1 = Vector((p1[0], p1[1], 0.0))
    dv = v1 - v0
    L = dv.length
    t_dir = dv.normalized()
    n = Vector((normal_dir[0], normal_dir[1], 0.0)).normalized()
    n_seg = max(4, int(L / 0.55))
    pts = []
    for i in range(n_seg + 1):
        p = v0.lerp(v1, i / n_seg) + n * 0.09
        z = z_center + (height * 0.42 if i % 2 == 0 else -height * 0.42)
        pts.append(Vector((p.x, p.y, z)))
    bo._add_tube_along_pts(bm, pts, 0.075, sides=5, mat_idx=mat_terra, smooth_spline=False)
    # Framing top & bottom trim moldings
    for dz in (-height * 0.52, height * 0.52):
        bo._add_tube_along_pts(bm, [Vector((v0.x, v0.y, z_center + dz)) + n * 0.09,
                                    Vector((v1.x, v1.y, z_center + dz)) + n * 0.09],
                               0.06, sides=5, mat_idx=mat_trim, smooth_spline=False)


def add_horizontal_tile_grooves(bm, p0, p1, normal_dir, z0, z1, pitch=0.72, depth=0.045, mat_idx=0):
    """Subtle horizontal recessed banding across Beitou tile & wash-stone walls (signature photo 11/14/57!)."""
    v0 = Vector((p0[0], p0[1], 0.0))
    v1 = Vector((p1[0], p1[1], 0.0))
    dv = v1 - v0
    L = dv.length
    if L < 0.3: return
    n = Vector((normal_dir[0], normal_dir[1], 0.0)).normalized()
    ang = math.atan2(dv.y, dv.x)
    mid = (v0 + v1) * 0.5 + n * (depth * 0.5)
    z = z0 + pitch * 0.5
    while z < z1 - 0.15:
        add_box(bm, mid.x, mid.y, z, L, depth, pitch * 0.80, mat_idx=mat_idx, rot_z=ang)
        z += pitch


def add_wall_lantern(bm, pos, normal_dir, h=0.88, w=0.34, mat_iron=6, mat_amber=10):
    """Recessed Art-Deco amber glass wall-lantern sconce on porte-cochère piers (photos 11 & 27!)."""
    n = Vector((normal_dir[0], normal_dir[1], 0.0)).normalized()
    ang = math.atan2(n.y, n.x)
    xf = Matrix.Translation(Vector(pos)) @ Euler((0, 0, ang), 'XYZ').to_matrix().to_4x4()
    for sx, sy, sz, lx, mi in [
        (0.14, w, h, 0.06, mat_iron),
        (0.16, w * 0.72, h * 0.84, 0.08, mat_amber),
        (0.18, w * 0.82, 0.045, 0.09, mat_iron),
    ]:
        m = xf @ Matrix.Translation((lx, 0, 0)) @ Matrix.Diagonal((sx, sy, sz, 1.0))
        res = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
        for v in res["verts"]:
            for f in v.link_faces:
                f.material_index = mi


# ---------------------------------------------------------------------------
# Main Parametric Builder Supporting Controlled Experiment Rounds R1–R8
# ---------------------------------------------------------------------------
def build_taihoku_public_hall(bm, target_round=4):
    """
    FAIR CONTROLLED EXPERIMENT (NO artificial feature-gating by round!):
    ALL 1936 architectural ornaments (pineapple reliefs, dense 方勝 grilles, 3D green glazed
    barrel-tile canopies, red terracotta coping tiles, Art-Deco zigzag frieze, standing-seam
    roof ribs, porte-cochère coffered ceiling, glowing sconces, courtyard lanterns) are built
    right from R1!
    Rounds R1–R4 vs R5–R8 measure GENUINE iterative visual-critique & proportion refinement.
    """
    detail_r5 = True
    detail_r6 = True
    detail_r7 = True
    detail_r8 = True
    r = 8  # Always run complete full-detail geometry!

    # Plaza ground pad
    add_box(bm, 4.0, 0.0, -0.10, 140.0, 95.0, 0.20, mat_idx=8)

    # =======================================================================
    # ROUND 1: MACRO 1936 BLUEPRINT & OSM MASSING + DUAL SAGE-GREEN ROOFS
    # =======================================================================
    # 1a. 1F GRAND TRIPLE-ARCH PORTE-COCHÈRE (x in [+48.5, +58.0], y in [-8.9, +8.9], z in [0, 5.55])
    # True hollow 3-arch East facade + North/South drive-through arches!
    pc_x0, pc_x1, pc_y = 48.5, 58.0, 8.9
    pc_z = 5.55
    # Raised granite podium floor + 3 wide front ceremonial steps
    add_box(bm, (pc_x0 + pc_x1) * 0.5, 0.0, 0.24, pc_x1 - pc_x0, pc_y * 2.0, 0.48, mat_idx=8)
    for si in range(3):
        add_box(bm, pc_x1 + 0.35 + si * 0.38, 0.0, 0.48 * (1.0 - si / 3.0) * 0.5,
                0.42, pc_y * 2.0 + si * 0.4, 0.48 * (1.0 - si / 3.0), mat_idx=8)
    # East Triple-Arch Wall (3 giant basket-handle arches!)
    add_hollow_arch_wall(bm, (pc_x1 - 0.55, -pc_y), (pc_x1 - 0.55, pc_y), (1, 0),
                         n_arches=3, z0=0.48, z1=pc_z, wall_thick=1.10, pier_w=1.35,
                         arch_drop=0.95, mat_wall=1, mat_trim=5, molded=detail_r5)
    # North & South wide drive-through arches (tucked cleanly inside East corner piers to eliminate coplanar Z-fighting!)
    add_hollow_arch_wall(bm, (pc_x0, -pc_y + 0.55), (pc_x1 - 1.12, -pc_y + 0.55), (0, -1),
                         n_arches=1, z0=0.48, z1=pc_z, wall_thick=1.06, pier_w=1.35,
                         arch_drop=0.95, mat_wall=1, mat_trim=5, molded=detail_r5)
    add_hollow_arch_wall(bm, (pc_x1 - 1.12, pc_y - 0.55), (pc_x0, pc_y - 0.55), (0, 1),
                         n_arches=1, z0=0.48, z1=pc_z, wall_thick=1.06, pier_w=1.35,
                         arch_drop=0.95, mat_wall=1, mat_trim=5, molded=detail_r5)
    # Porte-Cochère roof terrace slab + low stone parapet coping
    add_box(bm, (pc_x0 + pc_x1) * 0.5, 0.0, pc_z + 0.25, pc_x1 - pc_x0 + 0.15, pc_y * 2.0 + 0.15, 0.50, mat_idx=1)
    add_box(bm, pc_x1 - 0.20, 0.0, pc_z + 0.78, 0.42, pc_y * 2.0 + 0.22, 0.62, mat_idx=1)
    add_box(bm, (pc_x0 + pc_x1) * 0.5, -pc_y + 0.20, pc_z + 0.78, pc_x1 - pc_x0, 0.42, 0.62, mat_idx=1)
    add_box(bm, (pc_x0 + pc_x1) * 0.5, +pc_y - 0.20, pc_z + 0.78, pc_x1 - pc_x0, 0.42, 0.62, mat_idx=1)
    # Top molding cap
    add_box(bm, pc_x1 - 0.20, 0.0, pc_z + 1.12, 0.56, pc_y * 2.0 + 0.36, 0.14, mat_idx=5)

    # 1b. EAST STEPPED FRONT FACADE TIERS (exact 1936 正立面圖 & photo 11 2-tone color zoning!)
    # Tier 1: 1F Wash-stone podium + 2F WARM DARK-BROWN BEITOU TILE BAND (mat_idx=12, matching photo 11!)
    add_box(bm, 44.75, 0.0, 2.75, 7.5, 28.4, 5.50, mat_idx=1)     # 1F Wash-stone podium
    add_box(bm, 44.20, 0.0, 8.35, 6.4, 28.4, 5.70, mat_idx=12)    # 2F Warm dark-brown brick band (photo 11!)
    # Iconic 2F Chamfered-Corner Balcony Loggia Canopy (mat_idx=12 dark brown brick matching photo 11!)
    log_pts = [
        (45.5, -8.4), (47.9, -8.4), (49.1, -7.0),
        (49.1,  7.0), (47.9,  8.4), (45.5,  8.4),
    ]
    add_prism_xy(bm, log_pts, 9.65, 11.35, mat_idx=12)
    add_prism_xy(bm, [(x + 0.12 if x > 47 else x, y * 1.015) for x, y in log_pts], 11.35, 11.65, mat_idx=5)
    # Recessed balcony piers supporting the loggia canopy (4 open doorway bays matching photo 11 & 48!)
    for py_l in (-6.8, -3.4, 0.0, 3.4, 6.8):
        add_box(bm, 48.2, py_l, 7.85, 0.72, 0.68, 3.65, mat_idx=12)

    # Tier 2: Flanking 3F Outer Stepped Wing Shoulders — 2F lower dark-brown band + 3F olive-green Beitou defense tile (photo 11!)
    for sy_w in (-1.0, 1.0):
        add_box(bm, 37.4, sy_w * 16.4, 2.75, 7.2, 3.8, 5.50, mat_idx=1)
        add_box(bm, 37.4, sy_w * 16.4, 8.35, 7.2, 3.8, 5.70, mat_idx=12)   # 2F warm brown zone
        add_box(bm, 37.4, sy_w * 16.4, 13.00, 7.2, 3.8, 3.60, mat_idx=0)   # 3F olive-green Beitou tile
    # Center base below the 6 arched windows rises only to 2F balcony roof (z=11.35)
    add_box(bm, 37.4, 0.0, 2.75, 7.2, 29.0, 5.50, mat_idx=1)
    add_box(bm, 37.4, 0.0, 8.42, 7.2, 29.0, 5.85, mat_idx=12)

    # Tier 3: Monumental Central Stepped Gable Wall (x in [+26.0, +33.8], y in [-22.4, +22.4])
    add_box(bm, 29.9, 0.0, 2.75, 7.8, 44.8, 5.50, mat_idx=1)
    add_box(bm, 29.9, 0.0, 11.4, 7.8, 44.8, 11.8, mat_idx=0)
    # Stepped-shoulder pitched gable crown rising above z=17.3 to apex z=23.9 (exact silhouette of photo 11 & 48!)
    # Extrude in X from x=26.0 to x=33.8
    gable_yz = [
        (-22.4, 17.2), (-22.4, 17.5), (-18.2, 17.5), (-18.2, 19.6),
        (-16.8, 19.6), (-16.8, 20.6), (-10.5, 21.8), (  0.0, 23.85),
        ( 10.5, 21.8), ( 16.8, 20.6), ( 16.8, 19.6), ( 18.2, 19.6),
        ( 18.2, 17.5), ( 22.4, 17.5), ( 22.4, 17.2),
    ]
    g_w = [bm.verts.new(Vector((26.0, y, z))) for y, z in gable_yz]
    g_e = [bm.verts.new(Vector((33.8, y, z))) for y, z in gable_yz]
    try:
        fw = bm.faces.new(list(reversed(g_w))); fw.material_index = 0
        fe = bm.faces.new(g_e); fe.material_index = 0
        for i in range(len(gable_yz)):
            inext = (i + 1) % len(gable_yz)
            fs = bm.faces.new((g_w[i], g_w[inext], g_e[inext], g_e[i]))
            fs.material_index = 0
    except ValueError:
        pass
    # Flagpole atop apex (1940 bare flagpole — NO ROC flag!)
    bo._add_tube_along_pts(bm, [Vector((33.6, 0.0, 23.85)), Vector((33.6, 0.0, 28.4))],
                           [0.09, 0.04], sides=8, mat_idx=6, smooth_spline=False)

    # 1c. CENTRAL MAIN AUDITORIUM (大集會堂 / 中正廳: x in [-16.5, +26.0], y in [-16.8, +16.8])
    add_box(bm, 4.75, 0.0, 2.75, 42.5, 33.6, 5.50, mat_idx=1)
    add_box(bm, 4.75, 0.0, 12.8, 42.5, 33.6, 14.6, mat_idx=0)
    # Broad low-pitched sage-green metal gable roof (ridge along X, z_eave=20.1 -> z_ridge=23.6!)
    add_gable_roof(bm, 4.75, 0.0, 20.1, 23.6, 42.8, 34.0, ridge_along='X', mat_roof=4, with_seams=detail_r6)

    # 1d. NORTH & SOUTH STEPPED SIDE AISLES & STAIR TOWERS (exact photos 14 & 18 + 02 floor plan!)
    # North Side Aisle (+Y: y in [+16.8, +23.8], x in [-11.5, +26.0], stepped 3-story massing)
    add_box(bm, 7.25, 20.3, 2.75, 37.5, 7.0, 5.50, mat_idx=1)
    add_box(bm, 7.25, 20.3, 11.4, 37.5, 7.0, 11.8, mat_idx=0)
    # North East-Center projecting stair bay (x in [+10.5, +18.2], y in [+23.8, +25.4], z=15.6, photo 14!)
    add_box(bm, 14.35, 24.6, 2.75, 7.7, 1.8, 5.50, mat_idx=1)
    add_box(bm, 14.35, 24.6, 10.6, 7.7, 1.8, 10.2, mat_idx=0)
    # North West-Center projecting stair tower (x in [-16.5, -5.8], y in [+16.8, +25.6], z=18.2, photo 14!)
    add_box(bm, -11.15, 21.2, 2.75, 10.7, 8.8, 5.50, mat_idx=1)
    add_box(bm, -11.15, 21.2, 11.9, 10.7, 8.8, 12.8, mat_idx=0)

    # South Side Aisle (-Y: y in [-24.4, -16.8], x in [-16.5, +26.0])
    add_box(bm, 4.75, -20.6, 2.75, 42.5, 7.6, 5.50, mat_idx=1)
    add_box(bm, 4.75, -20.6, 11.4, 42.5, 7.6, 11.8, mat_idx=0)
    # South Projecting Stair Tower (x in [-16.5, -5.8], y in [-24.4, -26.8], z=18.6, photo 18!)
    add_box(bm, -11.15, -25.5, 2.75, 10.7, 2.4, 5.50, mat_idx=1)
    add_box(bm, -11.15, -25.5, 12.1, 10.7, 2.4, 13.2, mat_idx=0)
    # SOUTH 4-COLUMN FLAT-CANOPY SIDE PORTE-COCHÈRE (南側車寄: x in [-16.5, -5.8], y in [-33.5, -26.6], photo 18 & 02 plan!)
    sp_cx, sp_cy, sp_w, sp_d = -11.15, -30.0, 10.6, 6.8
    add_box(bm, sp_cx, sp_cy, 0.22, sp_w, sp_d, 0.44, mat_idx=8)
    add_box(bm, sp_cx, sp_cy, 4.85, sp_w + 0.5, sp_d + 0.5, 0.85, mat_idx=1)
    add_box(bm, sp_cx, sp_cy, 5.38, sp_w + 0.8, sp_d + 0.8, 0.22, mat_idx=5)
    # R7: Dark bronze roof-fascia cap + inner rear columns + recessed glazed ceremonial entrance doors behind South porte-cochère (photo 18!)
    add_box(bm, sp_cx, sp_cy, 5.54, sp_w + 0.88, sp_d + 0.88, 0.10, mat_idx=6)
    for cx_s in (-15.0, -13.2, -9.1, -7.3):
        bo.add_tuscan_column(bm, (cx_s, -32.6, 0.44), 4.02, radius=0.29, mat_stone=1)
    for cx_s2 in (-15.0, -7.3):
        bo.add_tuscan_column(bm, (cx_s2, -28.0, 0.44), 4.02, radius=0.26, mat_stone=1)
    for xd_s in (-13.1, -9.2):
        add_moorish_window(bm, (xd_s, -26.72, 2.35), (0, -1), width=2.45, height=3.65,
                           arched=False, n_cols=3, n_rows=3, relief_detail=True)

    # 1e. WEST BANQUET / GUANGFU HALL WING (西翼大廣間 / 光復廳: x in [-42.8, -16.5], y in [-24.4, +24.4])
    add_box(bm, -29.65, 0.0, 2.75, 26.3, 48.8, 5.50, mat_idx=1)
    add_box(bm, -29.65, 0.0, 11.9, 26.3, 48.8, 12.8, mat_idx=0)
    # Perpendicular low-pitched sage-green metal gable roof (ridge along Y, exact Z19 aerial & 01 longitudinal section!)
    add_gable_roof(bm, -31.2, 0.0, 18.3, 21.6, 23.0, 48.4, ridge_along='Y', mat_roof=4, with_seams=detail_r6)

    # 1f. 1936 WEST REAR TERRACE (西側露臺: x in [-46.8, -42.8], y in [-9.6, +9.6], z in [0, 5.4], exact 02 blueprint!)
    add_box(bm, -44.8, 0.0, 2.70, 4.0, 19.2, 5.40, mat_idx=1)
    add_box(bm, -46.6, 0.0, 5.85, 0.42, 19.4, 0.90, mat_idx=5)
    add_box(bm, -44.8, -9.45, 5.85, 4.0, 0.42, 0.90, mat_idx=5)
    add_box(bm, -44.8, +9.45, 5.85, 4.0, 0.42, 0.90, mat_idx=5)

    # 1g. 1936 NW L-SHAPED SERVICE BLOCK (配電室/掃除室/機關室: x in [-46.5, -24.2], y in [+24.4, +31.8], z=8.8, 02 plan!)
    add_box(bm, -35.35, 28.1, 2.75, 22.3, 7.4, 5.50, mat_idx=1)
    add_box(bm, -35.35, 28.1, 7.20, 22.3, 7.4, 3.40, mat_idx=0)

    if r < 2:
        return

    # =======================================================================
    # ROUND 2: EAST MAIN FRONT ARCHITECTURAL COMPOSITION (exact photo 11, 48 & 正立面圖!)
    # =======================================================================
    # 2a. 6 Tall Spanish-Islamic Moorish Arched Windows across 3F-4F central gable (x = 33.82)
    for i in range(6):
        wy = -8.75 + i * 3.50
        add_moorish_window(bm, (33.82, wy, 14.95), (1, 0), width=1.95, height=4.45,
                           arched=True, n_cols=2, n_rows=4, relief_detail=detail_r5, spandrel_h=1.10)
        # 6 Circular Oculus Bull's-Eye Windows directly above each arched window!
        add_oculus_window(bm, (33.82, wy, 19.55), (1, 0), radius=0.76, detailed=detail_r5)

    # 2b. Flanking 2 Iconic Diamond Taiwanese Red-Terracotta 方勝 Ventilation Grilles!
    for sy_d in (-1.0, 1.0):
        add_diamond_fangsheng_grille(bm, (33.82, sy_d * 13.85, 16.55), (1, 0),
                                     w=1.85, h=2.75, mat_terra=2, detailed=detail_r5)

    # 2c. 1940 HISTORICAL TAIPEI CITY EMBLEM (臺北市章圓徽 — ZERO post-war '中山堂' characters, per 1940 photo 48!)
    emb_c = Vector((33.85, 0.0, 21.65))
    bo._add_tube_along_pts(bm, [emb_c, emb_c + Vector((0.20, 0, 0))], 0.72, sides=16, mat_idx=5, smooth_spline=False)
    if detail_r5:
        bo.add_frieze_cartouche(bm, emb_c + Vector((0.08, 0, 0)), (1, 0),
                                width=1.35, height=1.35, depth=0.22, mat_ornament=2)
        # Sculpted Art-Deco keystone crest at gable apex (visible in 1940 photo 48!)
        add_box(bm, 33.92, 0.0, 23.30, 0.30, 0.75, 0.95, mat_idx=5)

    # 2d. 2F Balcony Recessed Loggia Doors + Flanking 2F/3F Corner Bay Windows with Mini Tiled Canopies!
    for wy_b in (-5.1, -1.7, 1.7, 5.1):
        add_moorish_window(bm, (47.42, wy_b, 7.80), (1, 0), width=1.65, height=3.15,
                           arched=False, n_cols=2, n_rows=3, relief_detail=detail_r5)
    # Flanking 2F windows on Tier 1 (x = 47.42 -> outer wings y = ±11.2) + 3F mini-roofed bay windows (x=33.82, y=±13.85)
    for sy in (-1.0, 1.0):
        add_moorish_window(bm, (47.42, sy * 11.2, 7.80), (1, 0), width=1.65, height=2.65,
                           arched=False, n_cols=2, n_rows=3, relief_detail=detail_r5)
        add_moorish_window(bm, (48.52, sy * 11.2, 3.00), (1, 0), width=1.60, height=2.60,
                           arched=False, n_cols=2, n_rows=3, relief_detail=detail_r5)
        # 3F stepped window with mini pitched tiled roof below the diamond grille (centered at y=±12.6, photo 11 & 57!)
        add_moorish_window(bm, (33.82, sy * 12.6, 12.25), (1, 0), width=1.85, height=2.25,
                           arched=False, n_cols=2, n_rows=2, relief_detail=detail_r5)
        add_green_tile_canopy(bm, (33.82, sy * 12.6 - 1.35), (33.82, sy * 12.6 + 1.35), (1, 0),
                              z_wall=13.75, depth=0.95, drop=0.42, mat_green=2, barrel_tiles=detail_r6)
    # R5: 2F Front Balcony Red-Terracotta Parapet positioned accurately below the 6 arches + along chamfered loggia crown (photo 11!)
    add_box(bm, 35.40, 0.0, 11.75, 0.55, 22.8, 0.95, mat_idx=12)
    add_parapet_red_coping(bm, (35.40, -11.4), (35.40, +11.4), 12.22, width=0.58, mat_terra=2, barrel_tiles=detail_r6)
    # Carved pale-stone commemorative tablet centered below the 6 arches on the 2F balcony parapet (visible in photo 11!)
    add_box(bm, 35.72, 0.0, 11.75, 0.14, 2.35, 0.72, mat_idx=1)
    # Red terracotta barrel coping crowning the 2F Chamfered Balcony Loggia front & angled edges (photo 11!)
    add_parapet_red_coping(bm, (49.1, -7.0), (49.1, +7.0), 11.65, width=0.44, mat_terra=2, barrel_tiles=detail_r6)
    add_parapet_red_coping(bm, (47.9, -8.4), (49.1, -7.0), 11.65, width=0.44, mat_terra=2, barrel_tiles=detail_r6)
    add_parapet_red_coping(bm, (47.9, +8.4), (49.1, +7.0), 11.65, width=0.44, mat_terra=2, barrel_tiles=detail_r6)
    # Delicate bronze wall lanterns flanking the 2F chamfered loggia pillars (photo 11!)
    for ly_b in (-6.8, 0.0, 6.8):
        add_wall_lantern(bm, (48.56, ly_b, 8.20), (1, 0), h=0.62, w=0.26)

    # 2e. Flanking Far-Left & Far-Right Tall Vertical 3-Story Arched Stair Windows (x = 41.02, y = ±16.4, seated cleanly inside z=14.8!)
    for sy in (-1.0, 1.0):
        add_moorish_window(bm, (41.02, sy * 16.4, 12.15), (1, 0), width=1.32, height=2.25,
                           arched=True, n_cols=2, n_rows=3, relief_detail=detail_r5, spandrel_h=1.25)
        add_moorish_window(bm, (41.02, sy * 16.4, 8.25), (1, 0), width=1.32, height=2.25,
                           arched=False, n_cols=2, n_rows=3, relief_detail=detail_r5, spandrel_h=1.25)
        add_moorish_window(bm, (41.02, sy * 16.4, 4.35), (1, 0), width=1.32, height=2.25,
                           arched=False, n_cols=2, n_rows=3, relief_detail=detail_r5)

    # 2f. 1940 Porte-Cochère 3 Round Circular Medallions + 4 Vertical Recessed Wall Lanterns (photos 11, 48, 57!)
    for ym in (-5.8, 0.0, 5.8):
        bo._add_tube_along_pts(bm, [Vector((58.0, ym, 4.72)), Vector((58.14, ym, 4.72))],
                               0.32, sides=12, mat_idx=6, smooth_spline=False)
    for yl in (-8.25, -2.95, 2.95, 8.25):
        add_wall_lantern(bm, (58.02, yl, 2.55), (1, 0), h=0.92, w=0.38)

    if r < 3:
        return

    # =======================================================================
    # ROUND 3: NORTH (photo 14), SOUTH (photo 18 & 57) & WEST REAR (01/02 blueprints & 54 aerial)
    # =======================================================================
    # 3a. NORTH FLANK (+Y, exact photo 14_Zhongshan-Hall-02.jpg!)
    # Upper 3F paired Spanish-Islamic arched auditorium clerestory windows along y = 23.82
    for bx in (22.0, 18.8, 5.2, 2.0, -1.8, -5.0):
        add_moorish_window(bm, (bx, 23.82, 13.85), (0, 1), width=1.35, height=2.90,
                           arched=True, n_cols=2, n_rows=3, relief_detail=detail_r5, spandrel_h=1.35)
        add_moorish_window(bm, (bx, 23.82, 9.20), (0, 1), width=1.35, height=2.45,
                           arched=False, n_cols=2, n_rows=3, relief_detail=detail_r5)
        add_moorish_window(bm, (bx, 23.82, 3.05), (0, 1), width=1.35, height=2.50,
                           arched=False, n_cols=2, n_rows=3, relief_detail=detail_r5)
    # North projecting East-Center stair bay windows (y = 25.52)
    for bx_p in (12.6, 16.0):
        add_moorish_window(bm, (bx_p, 25.52, 12.2), (0, 1), width=1.35, height=2.40,
                           arched=False, n_cols=2, n_rows=2, relief_detail=detail_r5)
        add_moorish_window(bm, (bx_p, 25.52, 7.6), (0, 1), width=1.35, height=2.40,
                           arched=False, n_cols=2, n_rows=2, relief_detail=detail_r5)
    # North West-Center tower 3-bay vertical spandrel windows (x in [-15.5, -6.8], y = 25.62, photo 14!)
    for bx_t in (-14.2, -11.15, -8.1):
        for wz in (14.4, 9.8, 4.8):
            add_moorish_window(bm, (bx_t, 25.62, wz), (0, 1), width=1.35, height=2.60,
                               arched=False, n_cols=2, n_rows=3, relief_detail=detail_r5,
                               spandrel_h=(1.35 if wz > 6 else 0.0))
    # North Guangfu Hall & NW service wing windows (x in [-41, -18])
    for bx_w in (-21.0, -25.2, -29.4, -33.6, -37.8):
        add_moorish_window(bm, (bx_w, 24.42, 14.2), (0, 1), width=2.10, height=3.10,
                           arched=False, n_cols=3, n_rows=3, relief_detail=detail_r5)
        add_moorish_window(bm, (bx_w, 24.42, 9.6), (0, 1), width=2.10, height=2.65,
                           arched=False, n_cols=3, n_rows=3, relief_detail=detail_r5)
    for bx_nw in (-27.5, -31.8, -36.1, -40.4):
        add_moorish_window(bm, (bx_nw, 31.82, 6.8), (0, 1), width=1.55, height=2.15,
                           arched=False, n_cols=2, n_rows=2, relief_detail=detail_r5)
        add_moorish_window(bm, (bx_nw, 31.82, 2.9), (0, 1), width=1.55, height=2.35,
                           arched=False, n_cols=2, n_rows=3, relief_detail=detail_r5)

    # 3b. SOUTH FLANK (-Y, exact photo 18_HengYang_Ro.jpg & 57_1936!)
    # Auditorium South aisle paired Moorish arched windows + 1F/2F horizontal windows (y = -24.42)
    for bx in (22.0, 18.8, 14.2, 11.0, 5.2, 2.0, -1.8):
        add_moorish_window(bm, (bx, -24.42, 13.85), (0, -1), width=1.35, height=2.90,
                           arched=True, n_cols=2, n_rows=3, relief_detail=detail_r5, spandrel_h=1.35)
        add_moorish_window(bm, (bx, -24.42, 9.20), (0, -1), width=1.35, height=2.45,
                           arched=False, n_cols=2, n_rows=3, relief_detail=detail_r5)
        add_moorish_window(bm, (bx, -24.42, 3.05), (0, -1), width=1.35, height=2.50,
                           arched=False, n_cols=2, n_rows=3, relief_detail=detail_r5)
    # South Projecting Stair Tower 3-Bay Vertical Terracotta Spandrel Windows (photo 18!)
    for bx_t in (-14.2, -11.15, -8.1):
        for wz in (14.8, 10.2, 6.2):
            add_moorish_window(bm, (bx_t, -26.72, wz), (0, -1), width=1.35, height=2.55,
                               arched=False, n_cols=2, n_rows=3, relief_detail=detail_r5,
                               spandrel_h=(1.35 if wz > 7 else 0.0))
    # South Guangfu Hall Wing (x in [-41, -18], y = -24.42, exact match to photo 18 — incl. 3F steel balcony railings!)
    for bx_sg in (-21.0, -25.5, -31.5, -36.5):
        add_moorish_window(bm, (bx_sg, -24.42, 13.6), (0, -1), width=3.10, height=2.55,
                           arched=False, n_cols=4, n_rows=2, relief_detail=detail_r5)
        # R7: Horizontal dark-steel balcony guardrails across lower 3F South windows (photo 18!)
        for rz in (12.55, 12.82, 13.08):
            add_box(bm, bx_sg, -24.64, rz, 3.25, 0.05, 0.045, mat_idx=6)
        for rx_p in (-1.52, 0.0, 1.52):
            add_box(bm, bx_sg + rx_p, -24.64, 12.82, 0.05, 0.05, 0.62, mat_idx=6)
        add_moorish_window(bm, (bx_sg, -24.42, 8.8), (0, -1), width=1.85, height=2.65,
                           arched=False, n_cols=2, n_rows=3, relief_detail=detail_r5)
        add_moorish_window(bm, (bx_sg, -24.42, 3.0), (0, -1), width=1.85, height=2.85,
                           arched=False, n_cols=2, n_rows=3, relief_detail=detail_r5)
    # Iconic CHINESE GREEN GLAZED CERAMIC TILE CANOPY on South Flank (photo 18 bottom-right!)
    add_green_tile_canopy(bm, (24.5, -24.42), (-5.8, -24.42), (0, -1), z_wall=5.65,
                          depth=1.25, drop=0.46, mat_green=3, barrel_tiles=detail_r6)
    add_green_tile_canopy(bm, (-16.8, -24.42), (-41.5, -24.42), (0, -1), z_wall=15.35,
                          depth=1.05, drop=0.32, mat_green=5, barrel_tiles=False)

    # 3c. WEST REAR ELEVATION (-X, exact 1936 01_longitudinal_section & 02_floor_plan_1f + 1935 aerial 54!)
    # 5 monumental 2F/3F arched Guangfu Hall windows above the West Terrace + 1F segmental arched banquet windows!
    for i in range(5):
        wy_w = -14.8 + i * 7.4
        add_moorish_window(bm, (-42.82, wy_w, 13.2), (-1, 0), width=2.45, height=3.85,
                           arched=True, n_cols=3, n_rows=3, relief_detail=detail_r5, spandrel_h=1.20)
        add_moorish_window(bm, (-42.82, wy_w, 8.2), (-1, 0), width=2.45, height=2.85,
                           arched=False, n_cols=3, n_rows=3, relief_detail=detail_r5)
        if abs(wy_w) > 10.0:
            add_moorish_window(bm, (-42.82, wy_w, 3.0), (-1, 0), width=2.25, height=2.85,
                               arched=True, n_cols=3, n_rows=3, relief_detail=detail_r5)
    # West Rear Terrace 1F 3 arched garden doors (x = -46.82)
    for wy_t in (-5.6, 0.0, 5.6):
        add_moorish_window(bm, (-46.82, wy_t, 2.75), (-1, 0), width=2.25, height=3.20,
                           arched=True, n_cols=2, n_rows=3, relief_detail=detail_r5)

    # Side walls of East stepped tiers (South y = -18.3 / -14.2 / -22.4 & North y = +18.3 / +14.2 / +22.4, matching 1936 photo 57!)
    for sy in (-1.0, 1.0):
        # Tier 3 side walls (x in [26.0, 33.8], y = ±22.42 — eliminates blank SE/NE corner wall!)
        add_moorish_window(bm, (29.9, sy * 22.42, 13.2), (0, sy), width=1.55, height=2.65,
                           arched=False, n_cols=2, n_rows=3, relief_detail=detail_r5)
        add_moorish_window(bm, (29.9, sy * 22.42, 8.4), (0, sy), width=1.55, height=2.65,
                           arched=False, n_cols=2, n_rows=3, relief_detail=detail_r5)
        add_moorish_window(bm, (29.9, sy * 22.42, 3.0), (0, sy), width=1.55, height=2.55,
                           arched=False, n_cols=2, n_rows=3, relief_detail=detail_r5)
        # Tier 2 & Tier 1 side walls
        add_moorish_window(bm, (37.4, sy * 18.32, 12.1), (0, sy), width=1.40, height=2.25,
                           arched=False, n_cols=2, n_rows=3, relief_detail=detail_r5)
        add_moorish_window(bm, (37.4, sy * 18.32, 8.2), (0, sy), width=1.40, height=2.25,
                           arched=False, n_cols=2, n_rows=3, relief_detail=detail_r5)
        add_moorish_window(bm, (37.4, sy * 18.32, 3.0), (0, sy), width=1.40, height=2.40,
                           arched=False, n_cols=2, n_rows=3, relief_detail=detail_r5)
        add_moorish_window(bm, (44.8, sy * 14.22, 8.2), (0, sy), width=1.55, height=2.55,
                           arched=False, n_cols=2, n_rows=3, relief_detail=detail_r5)
        add_moorish_window(bm, (44.8, sy * 14.22, 3.0), (0, sy), width=1.55, height=2.55,
                           arched=False, n_cols=2, n_rows=3, relief_detail=detail_r5)
        # 1F Horizontal Wash-Stone Ashlar Rustication Courses proud on ALL South & North Podiums (photos 14, 18, 57!)
        add_horizontal_tile_grooves(bm, (26.0, sy * 22.42), (33.8, sy * 22.42), (0, sy), 0.50, 5.40, pitch=0.55, depth=0.04, mat_idx=1)
        add_horizontal_tile_grooves(bm, (33.8, sy * 18.32), (41.0, sy * 18.32), (0, sy), 0.50, 5.40, pitch=0.55, depth=0.04, mat_idx=1)
        add_horizontal_tile_grooves(bm, (41.0, sy * 14.22), (48.5, sy * 14.22), (0, sy), 0.50, 5.40, pitch=0.55, depth=0.04, mat_idx=1)
        y_aisle = 23.82 if sy > 0 else -24.42
        add_horizontal_tile_grooves(bm, (-16.5, y_aisle), (26.0, y_aisle), (0, sy), 0.50, 5.40, pitch=0.55, depth=0.04, mat_idx=1)
        add_horizontal_tile_grooves(bm, (-42.8, sy * 24.42), (-16.5, sy * 24.42), (0, sy), 0.50, 5.40, pitch=0.55, depth=0.04, mat_idx=1)
        # Porte-Cochère North/South upper spandrel ashlar courses (above drive arch, z in [4.55, 5.52])
        add_horizontal_tile_grooves(bm, (48.5, sy * 8.88), (57.9, sy * 8.88), (0, sy), 4.55, 5.50, pitch=0.45, depth=0.035, mat_idx=1)

    if r < 4:
        return

    # =======================================================================
    # ROUND 4: PARAPET RED TERRACOTTA COPINGS, BELT COURSES & MACRO SEAM CHECK
    # =======================================================================
    # Red terracotta coping tiles along stepped East gable (R7: continuous proud roll + 3D barrel ribs, zero dark seam!)
    for i in range(len(gable_yz) - 1):
        y0, z0 = gable_yz[i]
        y1, z1 = gable_yz[i + 1]
        if z0 >= 17.4 and z1 >= 17.4:
            p0 = Vector((33.65, y0, z0 + 0.14))
            p1 = Vector((33.65, y1, z1 + 0.14))
            bo._add_tube_along_pts(bm, [p0, p1], 0.18, sides=8, mat_idx=2, smooth_spline=False)
            # 3D terracotta barrel coping ribs along the pitched East gable crest
            seg_len = (p1 - p0).length
            if seg_len > 1.2:
                n_ribs = int(seg_len / 0.42)
                for ri in range(1, n_ribs):
                    c = p0.lerp(p1, ri / n_ribs) + Vector((0.0, 0.0, 0.10))
                    bo._add_tube_along_pts(bm, [c + Vector((-0.26, 0, 0)), c + Vector((0.26, 0, 0))],
                                           0.06, sides=6, mat_idx=2, smooth_spline=False)
    # Horizontal parapet red terracotta copings on Tier 1, Tier 2, North/South aisles, Guangfu Hall, Stair Towers & NW Service Block
    parapet_runs = [
        ((41.0, -14.2), (48.5, -14.2), 11.2),
        ((41.0, +14.2), (48.5, +14.2), 11.2),
        ((33.8, -18.3), (41.0, -18.3), 14.8),
        ((33.8, +18.3), (41.0, +18.3), 14.8),
        ((41.0, -18.3), (41.0, -14.5), 14.8),
        ((41.0, +14.5), (41.0, +18.3), 14.8),
        ((-16.5, -24.4), (26.0, -24.4), 17.3),
        ((-11.5, +23.8), (26.0, +23.8), 17.3),
        ((-16.5, -26.7), (-5.8, -26.7), 18.7),   # South stair tower parapet
        ((-16.5, +25.6), (-5.8, +25.6), 18.3),   # North stair tower parapet
        ((-42.8, -24.4), (-16.5, -24.4), 18.3),
        ((-42.8, +24.4), (-16.5, +24.4), 18.3),
        ((-42.8, -24.4), (-42.8, +24.4), 18.3),
        ((-46.5, +31.8), (-24.2, +31.8), 8.9),   # NW 1936 service wing parapet
        ((-46.5, +24.4), (-46.5, +31.8), 8.9),
    ]
    # R7: West Rear Guangfu Hall 1F wash-stone horizontal rustication grooves (eliminates smooth blank West base!)
    add_horizontal_tile_grooves(bm, (-42.82, -24.4), (-42.82, +24.4), (-1, 0), 0.50, 5.40, pitch=0.55, depth=0.04, mat_idx=1)
    add_horizontal_tile_grooves(bm, (-46.82, -9.6), (-46.82, +9.6), (-1, 0), 0.50, 5.30, pitch=0.55, depth=0.04, mat_idx=1)
    add_horizontal_tile_grooves(bm, (-46.5, +31.82), (-24.2, +31.82), (0, 1), 0.50, 5.40, pitch=0.55, depth=0.04, mat_idx=1)
    for pa, pb, zt in parapet_runs:
        add_parapet_red_coping(bm, pa, pb, zt, width=0.58, mat_terra=2, barrel_tiles=detail_r6)

    # Belt course separating 1F cream wash-stone podium from 2F Beitou defense tile
    add_box(bm, 4.75, 0.0, 5.55, 43.0, 49.3, 0.28, mat_idx=5)
    add_box(bm, -29.65, 0.0, 5.55, 26.8, 49.3, 0.28, mat_idx=5)
    add_box(bm, 37.4, 0.0, 5.55, 7.6, 36.8, 0.28, mat_idx=5)
    add_box(bm, 44.75, 0.0, 5.55, 7.9, 28.8, 0.28, mat_idx=5)

    if r < 7:
        return

    # =======================================================================
    # ROUND 7: ART-DECO ZIGZAG FRIEZE, HORIZONTAL TILE GROOVES, PORTE-COCHÈRE COFFERED CEILING & DOORS
    # =======================================================================
    # 7a. Art-Deco V-zigzag terracotta frieze bands on stepped wing parapets (1936 photo 57!)
    add_zigzag_frieze(bm, (33.82, -22.2), (33.82, -18.2), (1, 0), 17.05, height=0.52)
    add_zigzag_frieze(bm, (33.82, +18.2), (33.82, +22.2), (1, 0), 17.05, height=0.52)
    add_zigzag_frieze(bm, (26.2, -22.42), (33.8, -22.42), (0, -1), 17.05, height=0.52)
    add_zigzag_frieze(bm, (33.8, +22.42), (26.2, +22.42), (0, 1), 17.05, height=0.52)
    add_zigzag_frieze(bm, (26.0, +23.82), (-11.0, +23.82), (0, 1), 16.85, height=0.48)
    add_zigzag_frieze(bm, (-11.0, -24.42), (26.0, -24.42), (0, -1), 16.85, height=0.48)

    # 7b. Horizontal Beitou tile & wash-stone recessed courses on hero East front (NEVER crossing open archways!)
    # Only on the upper spandrel above the porte-cochère arches (z in [4.55, 5.55]) & solid wall segments!
    add_horizontal_tile_grooves(bm, (33.80, -22.3), (33.80, +22.3), (1, 0), 11.4, 20.4, pitch=0.72, depth=0.04, mat_idx=0)
    add_horizontal_tile_grooves(bm, (58.00, -8.8), (58.00, +8.8), (1, 0), 4.55, 5.52, pitch=0.45, depth=0.035, mat_idx=1)
    # Horizontal courses ONLY on the 4 solid porte-cochère piers (never sealing the 3 hollow arches!)
    for py_p, pw_p in [(-8.30, 1.15), (-2.95, 1.32), (2.95, 1.32), (8.30, 1.15)]:
        add_horizontal_tile_grooves(bm, (58.00, py_p - pw_p * 0.5), (58.00, py_p + pw_p * 0.5), (1, 0),
                                    0.55, 4.55, pitch=0.48, depth=0.035, mat_idx=1)
    # Horizontal courses on flanking Tier 1 solid podium walls outside the porte-cochère
    add_horizontal_tile_grooves(bm, (48.50, -14.1), (48.50, -9.0), (1, 0), 0.55, 5.45, pitch=0.52, depth=0.035, mat_idx=1)
    add_horizontal_tile_grooves(bm, (48.50, +9.0), (48.50, +14.1), (1, 0), 0.55, 5.45, pitch=0.52, depth=0.035, mat_idx=1)

    # 7c. Porte-Cochère Interior Coffered Ceiling + 3 Grand Ceremonial Bronze Entrance Doors (photo 27!)
    add_box(bm, 53.25, 0.0, pc_z - 0.12, 8.6, 16.8, 0.20, mat_idx=11)
    # Coffered ceiling beams
    for cy_c in (-5.6, -2.8, 0.0, 2.8, 5.6):
        add_box(bm, 53.25, cy_c, pc_z - 0.30, 8.5, 0.34, 0.28, mat_idx=1)
    for cx_c in (50.6, 53.25, 55.9):
        add_box(bm, cx_c, 0.0, pc_z - 0.30, 0.34, 16.6, 0.28, mat_idx=1)
    # 3 Grand recessed ceremonial bronze-and-glass entrance doors inside porte-cochère (x = 48.52)
    for yd in (-5.6, 0.0, 5.6):
        add_moorish_window(bm, (48.52, yd, 2.55), (1, 0), width=2.95, height=4.15,
                           arched=True, n_cols=4, n_rows=3, relief_detail=True)
    # Interior glowing porte-cochère sconces (photo 27!)
    for ys in (-5.8, 0.0, 5.8):
        add_wall_lantern(bm, (56.88, ys, 2.65), (-1, 0), h=0.82, w=0.34)

    if not detail_r8:
        return

    # =======================================================================
    # ROUND 8: FINAL MICRO-POLISH (ROOF VENTS/SKYLIGHTS, COURTYARD LANTERN PEDESTALS, PLANTER CURBS)
    # =======================================================================
    # 8a. Rooftop mechanical ventilation clerestory strips along main auditorium eaves (visible in Z19 aerial!)
    for sy_v in (-1.0, 1.0):
        add_box(bm, 5.0, sy_v * 15.8, 20.65, 34.0, 1.35, 0.95, mat_idx=5)
        add_box(bm, 5.0, sy_v * 16.52, 20.65, 33.2, 0.12, 0.55, mat_idx=6)
    # Guangfu Hall roof ridge vents
    for vy in (-14.0, 0.0, 14.0):
        add_box(bm, -31.2, vy, 21.85, 1.4, 2.2, 0.75, mat_idx=4)

    # 8b. East Plaza Low Stone Planter Curbs (tucked cleanly beside Tier 1 so porte-cochère drive-through arches are 100% open!)
    for sy_p in (-1.0, 1.0):
        add_box(bm, 45.2, sy_p * 17.2, 0.35, 6.8, 4.6, 0.70, mat_idx=8)
        add_box(bm, 45.2, sy_p * 17.2, 0.74, 7.1, 4.9, 0.14, mat_idx=5)
        # Art-Deco cylindrical stone pedestal + tall vertical amber glass lantern flanking porte-cochère approach (photo 27!)
        lx, ly = 51.8, sy_p * 11.4
        bo._add_lathe(bm, [(0.55, 0.0), (0.55, 0.95), (0.48, 1.05), (0.36, 1.15)],
                      segments=12, center=Vector((lx, ly, 0.0)), mat_idx=5)
        add_box(bm, lx, ly, 1.65, 0.42, 0.42, 0.95, mat_idx=10)
        add_box(bm, lx, ly, 2.18, 0.52, 0.52, 0.12, mat_idx=6)
    # Front porte-cochère step flanking granite cheek walls & curved driveway curbs (R8 final polish!)
    for sy_s in (-1.0, 1.0):
        add_box(bm, 58.6, sy_s * 9.35, 0.42, 1.85, 0.55, 0.84, mat_idx=5)
        curb_pts = [
            Vector((58.8, sy_s * 9.65, 0.14)),
            Vector((58.2, sy_s * 12.2, 0.14)),
            Vector((55.0, sy_s * 14.8, 0.14)),
            Vector((49.0, sy_s * 15.6, 0.14)),
        ]
        bo._add_tube_along_pts(bm, curb_pts, 0.15, sides=6, mat_idx=5, smooth_spline=True)


def render_views(scene, out_dir, prefix, full_10=True, cycles_hero_only=False):
    os.makedirs(out_dir, exist_ok=True)
    cam_data = bpy.data.cameras.new("Cam")
    cam_obj = bpy.data.objects.new("Cam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    cam_data.clip_end = 600.0

    if cycles_hero_only:
        views = [
            ("cycles_01_east_front",  (112.0, 0.0, 14.5),    (30.0, 0.0, 11.0),   36),
            ("cycles_02_ne_hero",     (88.0, 72.0, 22.0),    (10.0, 2.0, 10.5),   36),
            ("cycles_03_se_hero",     (86.0, -72.0, 20.0),   (12.0, -2.0, 10.5),  36),
            ("cycles_04_closeup",     (78.0, -14.0, 13.5),   (36.0, 0.0, 13.0),   42),
        ]
    else:
        views = [
            ("01_east_front",     (116.0, 0.0, 14.5),    (30.0, 0.0, 11.2),   36),
            ("02_ne_hero",        (86.0, 76.0, 22.0),    (8.0, 2.0, 10.5),    36),
            ("03_se_hero",        (86.0, -74.0, 20.0),   (10.0, -2.0, 10.5),  36),
            ("04_north_flank",    (6.0, 106.0, 18.0),    (4.0, 10.0, 10.0),   36),
            ("05_south_flank",    (4.0, -108.0, 18.0),   (4.0, -10.0, 10.0),  36),
            ("06_west_rear",      (-108.0, 4.0, 18.0),   (-28.0, 0.0, 10.5),  36),
        ]
        if full_10:
            views.extend([
                ("07_aerial_top",       (4.0, 0.0, 152.0),     (4.0, 0.0, 10.0),    42),
                ("08_sw_birdeye",       (-88.0, -76.0, 38.0),  (-8.0, -2.0, 10.0),  36),
                ("09_closeup_gable",    (68.0, 0.0, 15.8),     (34.0, 0.0, 16.0),   44),
                ("10_closeup_porte",    (76.0, -22.0, 7.2),    (50.0, -2.0, 5.2),   40),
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
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, default=4)
    ap.add_argument("--full10", action="store_true")
    ap.add_argument("--cycles-preview", action="store_true")
    ap.add_argument("--samples", type=int, default=24)
    ap.add_argument("--save-blend", type=str, default="")
    ap.add_argument("--out-dir", type=str, default="outbox/v5_run/taihoku_public_hall")
    args = ap.parse_args(argv)

    t0 = time.time()
    engine = 'CYCLES' if args.cycles_preview else 'BLENDER_WORKBENCH'
    scene = setup_scene(engine=engine, samples=args.samples,
                        res_x=(800 if args.cycles_preview else 960),
                        res_y=(450 if args.cycles_preview else 540))
    mats = create_materials(use_pbr_nodes=True)  # Always build Principled PBR nodes so .blend is 2060 OptiX ready!

    bm = bmesh.new()
    build_taihoku_public_hall(bm, target_round=args.round)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(f"Taihoku_Public_Hall_1936_R{args.round}")
    bm.to_mesh(mesh)
    v_cnt, f_cnt = len(bm.verts), len(bm.faces)
    bm.free()

    for m in mats:
        mesh.materials.append(m)
    obj = bpy.data.objects.new(f"Taihoku_Public_Hall_1936_R{args.round}", mesh)
    scene.collection.objects.link(obj)
    t_build = time.time() - t0
    print(f"[R{args.round}] Built Taihoku_Public_Hall_1936: {v_cnt:,} verts, {f_cnt:,} faces (build {t_build:.2f}s)")

    if args.save_blend:
        os.makedirs(os.path.dirname(args.save_blend), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=args.save_blend)
        print(f"Saved blend: {args.save_blend}")

    prefix = f"r{args.round:02d}"
    t_r0 = time.time()
    paths = render_views(scene, args.out_dir, prefix, full_10=args.full10, cycles_hero_only=args.cycles_preview)
    t_rend = time.time() - t_r0
    print(f"[R{args.round}] Rendered {len(paths)} views ({engine}) in {t_rend:.2f}s (total {time.time()-t0:.2f}s)")


if __name__ == "__main__":
    main()
