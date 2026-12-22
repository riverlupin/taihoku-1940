#!/usr/bin/env python3
"""
Stage 1 Sculptor — Building #1: Osaka Shosen Taipei (1937)
大阪商船株式會社臺北支店 (國家攝影文化中心臺北館)

True real-world orientation:
  +Y = North (Zhongxiao W. Rd, main long facade)
  -X = West  (Huaining St, short wing facade)
  NW (-X, +Y) = 45-degree chamfer + balcony + gable + setback Koa-shiki tower
  SE (+X, -Y) = Inner courtyard inside L-shape
  Z = 0       = Ground / sidewalk plane

Usage:
  /home/riverlupin/.local/bin/blender --background --threads 2 \
      --python scripts/sculpt_v5_osaka_shosen.py -- --round 3
"""

import argparse
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

# ---------------------------------------------------------------------------
# Global Architectural Constants (meters, true real-world orientation)
# ---------------------------------------------------------------------------
X_WEST = -20.0
X_EAST = 20.0       # Total E-W = 40.0 m
Y_NORTH = 13.0
Y_SOUTH = -13.0     # Total N-S = 26.0 m
CHAMFER = 4.8       # 45-deg chamfer leg -> diagonal = 6.788 m; flat North = 35.2 m

WING_DEPTH = 13.5   # L-wing depth
Y_COURTYARD = Y_NORTH - WING_DEPTH   # -0.5
X_COURTYARD = X_WEST + WING_DEPTH    # -6.5

ARCADE_DEPTH = 3.6
Y_ARCADE_IN = Y_NORTH - ARCADE_DEPTH  # 9.4
X_ARCADE_IN = X_WEST + ARCADE_DEPTH   # -16.4

# Vertical levels
Z_GROUND = 0.0
Z_ARCADE_CLEAR = 3.85
Z_ENTAB_TOP = 5.30
Z_2F_SILL = 5.85
Z_2F_HEAD = 8.40
Z_3F_SILL = 9.35
Z_3F_HEAD = 11.85
Z_FRIEZE_BOT = 12.20
Z_FRIEZE_TOP = 12.95
Z_EAVE = 13.20
Z_ROOF_DECK = 13.65

# Tower center (45-deg rotated parallel to NW chamfer gable, on exact chamfer centerline!)
TOWER_CX = -13.4
TOWER_CY = 6.4
TOWER_ROT_Z = math.radians(45.0)
TOWER_PED_W = 7.6
TOWER_BELV_W = 6.0
TOWER_EAVE_W = 8.2

Z_PED_TOP = 16.80
Z_BELV_TOP = 19.35
Z_ROOF_PEAK = 22.25
Z_FINIAL_TOP = 24.55

WALL_T = 0.45

# NW Chamfer basis vectors
CHAMFER_P_N = Vector((X_WEST + CHAMFER, Y_NORTH, 0.0))      # (-15.2, 13.0, 0)
CHAMFER_P_W = Vector((X_WEST, Y_NORTH - CHAMFER, 0.0))      # (-20.0, 8.2, 0)
CHAMFER_MID = (CHAMFER_P_N + CHAMFER_P_W) * 0.5             # (-17.6, 10.6, 0)
CHAMFER_LEN = (CHAMFER_P_N - CHAMFER_P_W).length            # 6.7882 m
CHAMFER_TANGENT = (CHAMFER_P_N - CHAMFER_P_W).normalized()  # (+0.7071, +0.7071, 0) (W->N)
CHAMFER_NORMAL = Vector((-1.0, 1.0, 0.0)).normalized()      # (-0.7071, +0.7071, 0) (outward NW)

# North & West bay centers (shared between windows and frieze medallions)
NORTH_BAYS = [
    (-11.30, 3.85, 3),  # Bay 6 (Westmost wide)
    ( -5.40, 3.85, 3),  # Bay 5
    ( +0.50, 3.85, 3),  # Bay 4
    ( +6.40, 3.85, 3),  # Bay 3
    (+12.30, 3.85, 3),  # Bay 2
    (+17.45, 2.55, 2),  # Bay 1 (Eastmost narrow 2-unit)
]


# ---------------------------------------------------------------------------
# Scene & Mesh Helpers
# ---------------------------------------------------------------------------
def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_or_create_collection(name):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def link_obj(obj, col_name="OsakaShosen"):
    col = get_or_create_collection(col_name)
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj


def assign_mat(obj, mat):
    if mat is None:
        return
    if len(obj.data.materials) == 0:
        obj.data.materials.append(mat)
    else:
        obj.data.materials[0] = mat


def make_workbench_mat(name, color_rgba, roughness=0.7, metallic=0.0):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.diffuse_color = color_rgba
    mat.roughness = roughness
    mat.metallic = metallic
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color_rgba
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return mat


def create_box(name, center, size, mat=None, rot_z=0.0, col="OsakaShosen"):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(center)
    obj.rotation_euler = (0.0, 0.0, rot_z)
    link_obj(obj, col)
    assign_mat(obj, mat)
    return obj


def create_extruded_poly(name, pts_2d, z0, z1, mat=None, col="OsakaShosen"):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bot_verts = [bm.verts.new((x, y, z0)) for (x, y) in pts_2d]
    top_verts = [bm.verts.new((x, y, z1)) for (x, y) in pts_2d]
    bm.verts.ensure_lookup_table()
    bm.faces.new(list(reversed(bot_verts)))
    bm.faces.new(top_verts)
    n = len(pts_2d)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([bot_verts[i], bot_verts[j], top_verts[j], top_verts[i]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, col)
    assign_mat(obj, mat)
    return obj


def finalize_bmesh(bm, name, mat, col="OsakaShosen"):
    if len(bm.verts) == 0:
        bm.free()
        return None
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, col)
    assign_mat(obj, mat)
    return obj


def add_box_to_bm(bm, center, size, rot_z=0.0):
    """Append an oriented box to an existing bmesh for fast batched geometry."""
    ret = bmesh.ops.create_cube(bm, size=1.0)
    verts = ret["verts"]
    bmesh.ops.scale(bm, vec=Vector(size), verts=verts)
    if abs(rot_z) > 1e-6:
        bmesh.ops.rotate(bm, cent=Vector((0, 0, 0)), matrix=Matrix.Rotation(rot_z, 3, "Z"), verts=verts)
    bmesh.ops.translate(bm, vec=Vector(center), verts=verts)
    return verts


def add_cylinder_segment_to_bm(bm, p0, p1, radius, segments=6, cap_ends=True):
    """Append a 3D cylinder/tube between p0 and p1 into an existing bmesh."""
    p0 = Vector(p0)
    p1 = Vector(p1)
    axis = p1 - p0
    length = axis.length
    if length < 1e-5:
        return
    z_dir = axis / length
    up = Vector((0, 0, 1)) if abs(z_dir.z) < 0.95 else Vector((1, 0, 0))
    x_dir = up.cross(z_dir).normalized()
    y_dir = z_dir.cross(x_dir).normalized()

    ring0 = []
    ring1 = []
    for k in range(segments):
        ang = 2.0 * math.pi * k / segments
        offset = (x_dir * math.cos(ang) + y_dir * math.sin(ang)) * radius
        ring0.append(bm.verts.new(p0 + offset))
        ring1.append(bm.verts.new(p1 + offset))
    for k in range(segments):
        kn = (k + 1) % segments
        bm.faces.new([ring0[k], ring0[kn], ring1[kn], ring1[k]])
    if cap_ends:
        bm.faces.new(list(reversed(ring0)))
        bm.faces.new(ring1)


def add_extruded_profile_to_bm(bm, pts_2d, depth, origin, axis_u, axis_v, axis_w):
    """
    Extrude a closed 2D polygon `pts_2d` (in u, w coordinates) symmetrically along
    `axis_v` by `[-depth/2, +depth/2]` centered at `origin`.
    """
    if len(pts_2d) < 3:
        return
    hd = depth * 0.5
    front = [bm.verts.new(origin + axis_u * u + axis_v * (+hd) + axis_w * w) for (u, w) in pts_2d]
    back = [bm.verts.new(origin + axis_u * u + axis_v * (-hd) + axis_w * w) for (u, w) in pts_2d]
    bm.faces.new(front)
    bm.faces.new(list(reversed(back)))
    n = len(pts_2d)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([front[i], front[j], back[j], back[i]])


def add_sculpted_onigawara_to_bm(bm, base_pos, out_dir_xy, up_scale=1.0):
    """
    Build a curved upturned onigawara (鬼瓦) ridge terminal with flared plaque shield
    and sweeping upturned crest horn.
    """
    out = Vector((out_dir_xy.x, out_dir_xy.y, 0.0)).normalized()
    up = Vector((0.0, 0.0, 1.0))
    side = up.cross(out).normalized()
    # Curved 3-segment swept spine curving upward
    s = up_scale
    p0 = base_pos
    p1 = base_pos + out * (0.08 * s) + up * (0.14 * s)
    p2 = base_pos + out * (0.13 * s) + up * (0.30 * s)
    p3 = base_pos + out * (0.11 * s) + up * (0.44 * s)
    add_cylinder_segment_to_bm(bm, p0, p1, radius=0.11 * s, segments=8)
    add_cylinder_segment_to_bm(bm, p1, p2, radius=0.09 * s, segments=8)
    add_cylinder_segment_to_bm(bm, p2, p3, radius=0.055 * s, segments=8)
    # Flared shield plaque (onimen) perpendicular to ridge direction
    shield_pts = [
        (-0.14 * s, 0.00), (-0.17 * s, 0.14 * s), (-0.13 * s, 0.28 * s),
        (-0.06 * s, 0.36 * s), (0.00, 0.42 * s), (0.06 * s, 0.36 * s),
        (0.13 * s, 0.28 * s), (0.17 * s, 0.14 * s), (0.14 * s, 0.00),
    ]
    add_extruded_profile_to_bm(bm, shield_pts, 0.10 * s, base_pos + out * (0.05 * s), side, out, up)


def chamfer_point(u, v, z):
    p = CHAMFER_MID + CHAMFER_TANGENT * u + CHAMFER_NORMAL * v
    return Vector((p.x, p.y, z))


def create_chamfer_box(name, u_center, v_center, z_center, width_u, depth_v, height_z, mat=None, col="OsakaShosen"):
    center = chamfer_point(u_center, v_center, z_center)
    return create_box(
        name,
        center=center,
        size=(width_u, depth_v, height_z),
        mat=mat,
        rot_z=math.radians(45.0),
        col=col,
    )


# ---------------------------------------------------------------------------
# Parametric Punched Wall & Recessed Window Builder
# ---------------------------------------------------------------------------
def build_punched_wall_and_windows(
    name_prefix,
    origin_2d,
    tangent_2d,
    normal_2d,
    wall_len,
    z0,
    z1,
    wall_thick,
    openings,
    mats,
    col="02_UpperBody",
    wall_mat=None,
    recess_v=-0.22,
):
    orig = Vector((origin_2d[0], origin_2d[1], 0.0))
    tang = Vector((tangent_2d[0], tangent_2d[1], 0.0)).normalized()
    norm = Vector((normal_2d[0], normal_2d[1], 0.0)).normalized()

    def wall_pt(u, v, z):
        p = orig + tang * u + norm * v
        return Vector((p.x, p.y, z))

    def add_wall_strip(bm, u0, u1, zb, zt, v_out=0.0, v_in=-wall_thick):
        if (u1 - u0) < 1e-4 or (zt - zb) < 1e-4:
            return
        pts = [
            wall_pt(u0, v_out, zb), wall_pt(u1, v_out, zb),
            wall_pt(u1, v_out, zt), wall_pt(u0, v_out, zt),
            wall_pt(u0, v_in, zb),  wall_pt(u1, v_in, zb),
            wall_pt(u1, v_in, zt),  wall_pt(u0, v_in, zt),
        ]
        vs = [bm.verts.new(p) for p in pts]
        bm.faces.new([vs[0], vs[1], vs[2], vs[3]])
        bm.faces.new([vs[5], vs[4], vs[7], vs[6]])
        bm.faces.new([vs[4], vs[0], vs[3], vs[7]])
        bm.faces.new([vs[1], vs[5], vs[6], vs[2]])
        bm.faces.new([vs[3], vs[2], vs[6], vs[7]])
        bm.faces.new([vs[4], vs[5], vs[1], vs[0]])

    u_cuts = {0.0, wall_len}
    z_cuts = {z0, z1}
    for op in openings:
        u_cuts.add(max(0.0, op["u"] - op["w"] * 0.5))
        u_cuts.add(min(wall_len, op["u"] + op["w"] * 0.5))
        z_cuts.add(max(z0, op["z_bot"]))
        z_cuts.add(min(z1, op["z_top"]))
    u_sorted = sorted(u_cuts)
    z_sorted = sorted(z_cuts)

    wall_bm = bmesh.new()
    for iz in range(len(z_sorted) - 1):
        za, zb = z_sorted[iz], z_sorted[iz + 1]
        zc = (za + zb) * 0.5
        for iu in range(len(u_sorted) - 1):
            ua, ub = u_sorted[iu], u_sorted[iu + 1]
            uc = (ua + ub) * 0.5
            in_op = False
            for op in openings:
                if (op["u"] - op["w"] * 0.5) < uc < (op["u"] + op["w"] * 0.5) and op["z_bot"] < zc < op["z_top"]:
                    in_op = True
                    break
            if not in_op:
                add_wall_strip(wall_bm, ua, ub, za, zb)

    finalize_bmesh(wall_bm, f"{name_prefix}_Masonry", wall_mat or mats["tile"], col)

    teak_bm = bmesh.new()
    glass_bm = bmesh.new()
    back_bm = bmesh.new()
    sill_bm = bmesh.new()

    def add_local_box(bm, uc, vc, zc, wu, dv, hz):
        hw, hd, hh = wu * 0.5, dv * 0.5, hz * 0.5
        pts = [
            wall_pt(uc - hw, vc + hd, zc - hh), wall_pt(uc + hw, vc + hd, zc - hh),
            wall_pt(uc + hw, vc + hd, zc + hh), wall_pt(uc - hw, vc + hd, zc + hh),
            wall_pt(uc - hw, vc - hd, zc - hh), wall_pt(uc + hw, vc - hd, zc - hh),
            wall_pt(uc + hw, vc - hd, zc + hh), wall_pt(uc - hw, vc - hd, zc + hh),
        ]
        vs = [bm.verts.new(p) for p in pts]
        bm.faces.new([vs[0], vs[1], vs[2], vs[3]])
        bm.faces.new([vs[5], vs[4], vs[7], vs[6]])
        bm.faces.new([vs[4], vs[0], vs[3], vs[7]])
        bm.faces.new([vs[1], vs[5], vs[6], vs[2]])
        bm.faces.new([vs[3], vs[2], vs[6], vs[7]])
        bm.faces.new([vs[4], vs[5], vs[1], vs[0]])

    for op in openings:
        uc = op["u"]
        w = op["w"]
        zb = op["z_bot"]
        zt = op["z_top"]
        h = zt - zb
        zc = (zb + zt) * 0.5
        if op.get("skip_window", False):
            continue
        units = op.get("units", 1)
        px = op.get("panes_x", 2)
        pz = op.get("panes_z", 4)

        ft = 0.082
        fd = 0.14
        add_local_box(teak_bm, uc, recess_v, zt - ft * 0.5, w, fd, ft)
        add_local_box(teak_bm, uc, recess_v, zb + ft * 0.5, w, fd, ft)
        add_local_box(teak_bm, uc - w * 0.5 + ft * 0.5, recess_v, zc, ft, fd, h)
        add_local_box(teak_bm, uc + w * 0.5 - ft * 0.5, recess_v, zc, ft, fd, h)

        inner_w = w - 2.0 * ft
        inner_h = h - 2.0 * ft
        unit_w = inner_w / units
        for u_idx in range(1, units):
            mu = (uc - inner_w * 0.5) + u_idx * unit_w
            add_local_box(teak_bm, mu, recess_v + 0.015, zc, 0.092, fd + 0.025, inner_h)

        munt_t = 0.038
        munt_d = 0.065
        for u_idx in range(units):
            u_left = (uc - inner_w * 0.5) + u_idx * unit_w
            u_mid = u_left + unit_w * 0.5
            for ix in range(1, px):
                mx = u_left + (ix / px) * unit_w
                add_local_box(teak_bm, mx, recess_v - 0.01, zc, munt_t, munt_d, inner_h)
            for iz in range(1, pz):
                mz = (zb + ft) + (iz / pz) * inner_h
                bar_h = 0.062 if (pz == 4 and iz == 2) else munt_t
                add_local_box(teak_bm, u_mid, recess_v - 0.01, mz, unit_w - 0.04, munt_d, bar_h)

        add_local_box(glass_bm, uc, recess_v - 0.045, zc, inner_w + 0.02, 0.02, inner_h + 0.02)
        add_local_box(back_bm, uc, -wall_thick + 0.04, zc, w + 0.04, 0.04, h + 0.04)

        if op.get("sill_stone", False):
            # Cast-stone sill + subtle projecting drip lip underside
            add_local_box(sill_bm, uc, 0.04, zb - 0.055, w + 0.16, 0.26, 0.11)
            add_local_box(sill_bm, uc, 0.07, zb - 0.12, w + 0.14, 0.16, 0.035)

    finalize_bmesh(teak_bm, f"{name_prefix}_WinFrames", mats["teak"], col)
    finalize_bmesh(glass_bm, f"{name_prefix}_WinGlass", mats["glass"], col)
    finalize_bmesh(back_bm, f"{name_prefix}_WinBacking", mats["dark_int"], col)
    finalize_bmesh(sill_bm, f"{name_prefix}_WinSills", mats["stone"], col)


# ---------------------------------------------------------------------------
# Materials (Rounds 1-3 Workbench; Round 4 Full Local Poly Haven 2K PBR)
# ---------------------------------------------------------------------------
PBR_ROOT = "/home/riverlupin/桌面/taihoku-1940/assets_pbr/polyhaven"


def _load_img(rel_path, colorspace="sRGB"):
    full = os.path.join(PBR_ROOT, rel_path)
    img = bpy.data.images.load(full, check_existing=True)
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    return img


def _add_box_tex(nodes, links, vec_out, rel_path, colorspace="sRGB", loc=(0, 0)):
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = _load_img(rel_path, colorspace=colorspace)
    tex.projection = "BOX"
    tex.projection_blend = 0.15
    tex.location = loc
    links.new(vec_out, tex.inputs["Vector"])
    return tex


def make_pbr_mat(
    name,
    base_rgb,
    pbr_folder,
    tex_scale=0.35,
    rough_range=(0.65, 0.80),
    normal_strength=0.45,
    metallic=0.0,
    coat_weight=0.0,
    coat_rough=0.15,
    ao_dark=0.78,
    albedo_mix=0.22,
):
    """Build a Cycles PBR material using local Poly Haven 2K maps calibrated to sampled Linear RGB."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.diffuse_color = (*base_rgb, 1.0)
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (900, 0)
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (580, 0)
    bsdf.inputs["Metallic"].default_value = metallic
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat_weight
        bsdf.inputs["Coat Roughness"].default_value = coat_rough
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Object coordinates + scale (world-space box projection avoids UV stretching on procedural bmesh)
    tc = nodes.new("ShaderNodeTexCoord")
    tc.location = (-800, 0)
    mp = nodes.new("ShaderNodeMapping")
    mp.location = (-600, 0)
    mp.inputs["Scale"].default_value = (tex_scale, tex_scale, tex_scale)
    links.new(tc.outputs["Object"], mp.inputs["Vector"])

    # Albedo: blend calibrated target Linear RGB with Poly Haven albedo texture detail
    alb_tex = _add_box_tex(nodes, links, mp.outputs["Vector"], f"{pbr_folder}/{pbr_folder}_albedo.jpg", "sRGB", (-320, 260))
    # Desaturate/normalize texture variation slightly via Mix Soft Light / Overlay-like blend
    mix_col = nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.blend_type = "MULTIPLY"
    mix_col.inputs["Factor"].default_value = albedo_mix
    mix_col.inputs["A"].default_value = (*base_rgb, 1.0)
    mix_col.location = (40, 260)
    links.new(alb_tex.outputs["Color"], mix_col.inputs["B"])

    # Ambient Occlusion subtle crevice weathering
    ao = nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.45
    ao.location = (40, 440)
    ao_map = nodes.new("ShaderNodeMapRange")
    ao_map.inputs["From Min"].default_value = 0.0
    ao_map.inputs["From Max"].default_value = 1.0
    ao_map.inputs["To Min"].default_value = ao_dark
    ao_map.inputs["To Max"].default_value = 1.0
    ao_map.location = (220, 440)
    links.new(ao.outputs["AO"], ao_map.inputs["Value"])

    mix_ao = nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 1.0
    mix_ao.location = (360, 260)
    links.new(mix_col.outputs["Result"], mix_ao.inputs["A"])
    links.new(ao_map.outputs["Result"], mix_ao.inputs["B"])
    links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    # Roughness mapped into target physical range
    rgh_tex = _add_box_tex(nodes, links, mp.outputs["Vector"], f"{pbr_folder}/{pbr_folder}_roughness.jpg", "Non-Color", (-320, -20))
    rgh_map = nodes.new("ShaderNodeMapRange")
    rgh_map.inputs["From Min"].default_value = 0.0
    rgh_map.inputs["From Max"].default_value = 1.0
    rgh_map.inputs["To Min"].default_value = rough_range[0]
    rgh_map.inputs["To Max"].default_value = rough_range[1]
    rgh_map.location = (120, -20)
    links.new(rgh_tex.outputs["Color"], rgh_map.inputs["Value"])
    links.new(rgh_map.outputs["Result"], bsdf.inputs["Roughness"])

    # Normal map
    nrm_tex = _add_box_tex(nodes, links, mp.outputs["Vector"], f"{pbr_folder}/{pbr_folder}_normal.jpg", "Non-Color", (-320, -300))
    nrm_node = nodes.new("ShaderNodeNormalMap")
    nrm_node.inputs["Strength"].default_value = normal_strength
    nrm_node.location = (180, -300)
    links.new(nrm_tex.outputs["Color"], nrm_node.inputs["Color"])
    links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def make_beitou_13groove_tile_pbr():
    """
    13-Groove Beitou Ochre Tile (十三溝面磚):
    Calibrated Linear RGB (0.400, 0.295, 0.175) + running-bond tile courses +
    horizontal 13-groove micro-fluting normal/bump + washed_stucco micro-grain!
    """
    base_rgb = (0.400, 0.295, 0.175)
    mat = bpy.data.materials.new(name="Mat_BeitouTile_13G")
    mat.use_nodes = True
    mat.diffuse_color = (*base_rgb, 1.0)
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (1050, 0)
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (740, 0)
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nodes.new("ShaderNodeTexCoord")
    tc.location = (-950, 0)
    mp = nodes.new("ShaderNodeMapping")
    mp.location = (-750, 0)
    mp.inputs["Scale"].default_value = (0.45, 0.45, 0.45)
    links.new(tc.outputs["Object"], mp.inputs["Vector"])

    # Combine X+Y into horizontal U so running bond works on N, W, NW chamfer, and Rear walls!
    sep = nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-750, 320)
    links.new(tc.outputs["Object"], sep.inputs["Vector"])
    add_xy = nodes.new("ShaderNodeMath")
    add_xy.operation = "ADD"
    add_xy.location = (-560, 360)
    links.new(sep.outputs["X"], add_xy.inputs[0])
    links.new(sep.outputs["Y"], add_xy.inputs[1])
    comb_uz = nodes.new("ShaderNodeCombineXYZ")
    comb_uz.location = (-380, 340)
    links.new(add_xy.outputs["Value"], comb_uz.inputs["X"])
    links.new(sep.outputs["Z"], comb_uz.inputs["Y"])

    # Running-bond Beitou tile courses (tile ~23cm x 6.5cm)
    brick = nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.5
    brick.inputs["Scale"].default_value = 3.8
    brick.inputs["Mortar Size"].default_value = 0.015
    brick.inputs["Mortar Smooth"].default_value = 0.25
    brick.inputs["Bias"].default_value = 0.0
    brick.inputs["Brick Width"].default_value = 0.90
    brick.inputs["Row Height"].default_value = 0.26
    brick.inputs["Color1"].default_value = (0.310, 0.205, 0.098, 1.0)
    brick.inputs["Color2"].default_value = (0.255, 0.168, 0.078, 1.0)
    brick.inputs["Mortar"].default_value = (0.195, 0.145, 0.090, 1.0)
    brick.location = (-140, 340)
    links.new(comb_uz.outputs["Vector"], brick.inputs["Vector"])

    # Subtle Poly Haven washed_stucco micro-grain overlay
    stucco_alb = _add_box_tex(nodes, links, mp.outputs["Vector"], "washed_stucco/washed_stucco_albedo.jpg", "sRGB", (-360, 40))
    mix_grain = nodes.new("ShaderNodeMix")
    mix_grain.data_type = "RGBA"
    mix_grain.blend_type = "MULTIPLY"
    mix_grain.inputs["Factor"].default_value = 0.18
    mix_grain.location = (180, 260)
    links.new(brick.outputs["Color"], mix_grain.inputs["A"])
    links.new(stucco_alb.outputs["Color"], mix_grain.inputs["B"])

    # AO weathering
    ao = nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.55
    ao.location = (180, 460)
    ao_map = nodes.new("ShaderNodeMapRange")
    ao_map.inputs["To Min"].default_value = 0.68
    ao_map.inputs["To Max"].default_value = 1.0
    ao_map.location = (350, 460)
    links.new(ao.outputs["AO"], ao_map.inputs["Value"])

    mix_ao = nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 1.0
    mix_ao.location = (520, 260)
    links.new(mix_grain.outputs["Result"], mix_ao.inputs["A"])
    links.new(ao_map.outputs["Result"], mix_ao.inputs["B"])
    links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    # Roughness from washed_stucco mapped to 0.72 - 0.82
    stucco_rgh = _add_box_tex(nodes, links, mp.outputs["Vector"], "washed_stucco/washed_stucco_roughness.jpg", "Non-Color", (-360, -180))
    rgh_map = nodes.new("ShaderNodeMapRange")
    rgh_map.inputs["To Min"].default_value = 0.72
    rgh_map.inputs["To Max"].default_value = 0.82
    rgh_map.location = (180, -100)
    links.new(stucco_rgh.outputs["Color"], rgh_map.inputs["Value"])
    links.new(rgh_map.outputs["Result"], bsdf.inputs["Roughness"])

    # Horizontal 13-groove micro-fluting wave + brick mortar bump + stucco normal!
    wave = nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "Z"
    wave.wave_profile = "SIN"
    wave.inputs["Scale"].default_value = 48.0
    wave.inputs["Distortion"].default_value = 0.15
    wave.location = (-360, -420)
    links.new(tc.outputs["Object"], wave.inputs["Vector"])

    # Combine brick mortar factor + horizontal 13-groove wave into Bump
    comb_bump = nodes.new("ShaderNodeMath")
    comb_bump.operation = "MULTIPLY_ADD"
    comb_bump.inputs[1].default_value = 0.42
    comb_bump.location = (60, -340)
    links.new(wave.outputs["Fac"], comb_bump.inputs[0])
    links.new(brick.outputs["Fac"], comb_bump.inputs[2])

    stucco_nrm = _add_box_tex(nodes, links, mp.outputs["Vector"], "washed_stucco/washed_stucco_normal.jpg", "Non-Color", (-360, -640))
    nrm_node = nodes.new("ShaderNodeNormalMap")
    nrm_node.inputs["Strength"].default_value = 0.28
    nrm_node.location = (60, -560)
    links.new(stucco_nrm.outputs["Color"], nrm_node.inputs["Color"])

    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.50
    bump.inputs["Distance"].default_value = 0.015
    bump.location = (400, -360)
    links.new(comb_bump.outputs["Value"], bump.inputs["Height"])
    links.new(nrm_node.outputs["Normal"], bump.inputs["Normal"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def make_glass_pbr():
    mat = bpy.data.materials.new(name="Mat_WindowGlass")
    mat.use_nodes = True
    mat.diffuse_color = (0.02, 0.035, 0.045, 1.0)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.012, 0.018, 0.022, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.05
    bsdf.inputs["IOR"].default_value = 1.48
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.45
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.15
        bsdf.inputs["Coat Roughness"].default_value = 0.05
    return mat


def build_materials(round_num=3):
    use_pbr = (round_num == 4 or round_num >= 8)
    if not use_pbr:
        mats = {}
        mats["tile"] = make_workbench_mat("Mat_BeitouTile_13G", (0.400, 0.295, 0.175, 1.0), roughness=0.76)
        mats["stone"] = make_workbench_mat("Mat_CreamStone", (0.440, 0.390, 0.330, 1.0), roughness=0.72)
        mats["roof"] = make_workbench_mat("Mat_GlazedTealRoof", (0.024, 0.052, 0.048, 1.0), roughness=0.30)
        mats["teak"] = make_workbench_mat("Mat_DarkTeak", (0.090, 0.058, 0.038, 1.0), roughness=0.58)
        mats["stucco"] = make_workbench_mat("Mat_OchreStucco", (0.260, 0.225, 0.105, 1.0), roughness=0.80)
        mats["white_orn"] = make_workbench_mat("Mat_WhiteGegyo", (0.620, 0.590, 0.530, 1.0), roughness=0.70)
        mats["bronze"] = make_workbench_mat("Mat_AgedBronze", (0.032, 0.028, 0.025, 1.0), roughness=0.40, metallic=0.85)
        mats["rafter"] = make_workbench_mat("Mat_TimberRafter", (0.420, 0.360, 0.260, 1.0), roughness=0.65)
        mats["glass"] = make_workbench_mat("Mat_WindowGlass", (0.04, 0.07, 0.09, 1.0), roughness=0.06)
        mats["dark_int"] = make_workbench_mat("Mat_DarkInterior", (0.015, 0.016, 0.018, 1.0), roughness=0.95)
        mats["lobby_int"] = make_workbench_mat("Mat_LobbyWarmInt", (0.28, 0.22, 0.14, 1.0), roughness=0.85)
        mats["door_metal"] = make_workbench_mat("Mat_DoorFrameMetal", (0.24, 0.25, 0.27, 1.0), roughness=0.45, metallic=0.35)
        mats["roof_deck"] = make_workbench_mat("Mat_RoofDeck", (0.22, 0.21, 0.19, 1.0), roughness=0.88)
        mats["ground"] = make_workbench_mat("Mat_Sidewalk", (0.18, 0.18, 0.175, 1.0), roughness=0.90)
        return mats

    # Round 4: Full local Poly Haven 2K PBR calibrated to SPEC_AND_MATRIX.md Linear RGB!
    mats = {}
    mats["tile"] = make_beitou_13groove_tile_pbr()
    mats["stone"] = make_pbr_mat(
        "Mat_CreamStone", (0.455, 0.405, 0.340), "gray_granite",
        tex_scale=0.32, rough_range=(0.68, 0.80), normal_strength=0.38, ao_dark=0.70, albedo_mix=0.22,
    )
    mats["roof"] = make_pbr_mat(
        "Mat_GlazedTealRoof", (0.010, 0.026, 0.025), "black_slate",
        tex_scale=0.60, rough_range=(0.26, 0.38), normal_strength=0.28,
        coat_weight=0.55, coat_rough=0.16, ao_dark=0.64, albedo_mix=0.14,
    )
    mats["teak"] = make_pbr_mat(
        "Mat_DarkTeak", (0.055, 0.032, 0.020), "dark_wood",
        tex_scale=0.80, rough_range=(0.52, 0.64), normal_strength=0.30, ao_dark=0.72, albedo_mix=0.28,
    )
    mats["stucco"] = make_pbr_mat(
        "Mat_OchreStucco", (0.210, 0.175, 0.082), "washed_stucco",
        tex_scale=0.40, rough_range=(0.75, 0.85), normal_strength=0.38, ao_dark=0.68, albedo_mix=0.20,
    )
    mats["white_orn"] = make_pbr_mat(
        "Mat_WhiteGegyo", (0.620, 0.590, 0.530), "washed_stucco",
        tex_scale=0.60, rough_range=(0.65, 0.75), normal_strength=0.30, ao_dark=0.78, albedo_mix=0.12,
    )
    mats["bronze"] = make_pbr_mat(
        "Mat_AgedBronze", (0.032, 0.028, 0.025), "oxidized_copper",
        tex_scale=0.90, rough_range=(0.36, 0.46), normal_strength=0.30, metallic=0.85, ao_dark=0.72, albedo_mix=0.18,
    )
    mats["rafter"] = make_pbr_mat(
        "Mat_TimberRafter", (0.420, 0.360, 0.260), "dark_wood",
        tex_scale=0.70, rough_range=(0.60, 0.70), normal_strength=0.25, ao_dark=0.72, albedo_mix=0.16,
    )
    mats["glass"] = make_glass_pbr()
    mats["dark_int"] = make_workbench_mat("Mat_DarkInterior", (0.012, 0.013, 0.015, 1.0), roughness=0.95)
    mats["lobby_int"] = make_workbench_mat("Mat_LobbyWarmInt", (0.35, 0.24, 0.13, 1.0), roughness=0.85)
    lobby_bsdf = mats["lobby_int"].node_tree.nodes.get("Principled BSDF")
    if lobby_bsdf and "Emission Color" in lobby_bsdf.inputs:
        lobby_bsdf.inputs["Emission Color"].default_value = (0.88, 0.58, 0.28, 1.0)
        lobby_bsdf.inputs["Emission Strength"].default_value = 0.85
    mats["door_metal"] = make_pbr_mat(
        "Mat_DoorFrameMetal", (0.24, 0.25, 0.27), "gray_granite",
        tex_scale=0.80, rough_range=(0.35, 0.48), normal_strength=0.12, metallic=0.35, ao_dark=0.80, albedo_mix=0.10,
    )
    mats["roof_deck"] = make_pbr_mat(
        "Mat_RoofDeck", (0.22, 0.21, 0.19), "gray_granite",
        tex_scale=0.25, rough_range=(0.82, 0.92), normal_strength=0.35, ao_dark=0.72, albedo_mix=0.25,
    )
    mats["ground"] = make_pbr_mat(
        "Mat_Sidewalk", (0.16, 0.16, 0.155), "gray_granite",
        tex_scale=0.18, rough_range=(0.82, 0.92), normal_strength=0.25, ao_dark=0.80, albedo_mix=0.25,
    )
    return mats


def build_ground(mats):
    create_box("Ground_Plane", (0.0, 0.0, -0.10), (140.0, 140.0, 0.20), mat=mats["ground"], col="Context")


# ---------------------------------------------------------------------------
# 1F Colonnade, Ashlar Stone Joints, Recessed Arcade Coffers, Curved Wall & Doors
# ---------------------------------------------------------------------------
def build_hollow_portal_entrance(
    name_prefix, center_xy, tang_2d, norm_2d, open_w, open_h, z_base, mats, col="01_GroundFloor"
):
    """
    Build a true 3-piece hollow cream-stone portal surround (left jamb, right jamb,
    stepped lintel header + 2 threshold steps) opening into a recessed vestibule with
    detailed double glazed doors, sidelights, transom bar, and warm lobby depth.
    """
    orig = Vector((center_xy[0], center_xy[1], 0.0))
    tang = Vector((tang_2d[0], tang_2d[1], 0.0)).normalized()
    norm = Vector((norm_2d[0], norm_2d[1], 0.0)).normalized()
    rot_z = math.atan2(tang.y, tang.x)

    def pt(u, v, z):
        p = orig + tang * u + norm * v
        return Vector((p.x, p.y, z))

    stone_bm = bmesh.new()
    frame_bm = bmesh.new()
    glass_bm = bmesh.new()
    lobby_bm = bmesh.new()

    jamb_w = 0.34
    jamb_d = 0.32
    lintel_h = 0.42
    # Left & right stone jambs (ashlar-jointed look via slight reveal)
    for sgn in (-1.0, +1.0):
        u_j = sgn * (open_w * 0.5 + jamb_w * 0.5 - 0.02)
        add_box_to_bm(stone_bm, pt(u_j, 0.04, z_base + open_h * 0.5), (jamb_w, jamb_d, open_h), rot_z=rot_z)
        # Subtle inner stone reveal trim
        add_box_to_bm(stone_bm, pt(sgn * (open_w * 0.5 - 0.04), -0.10, z_base + open_h * 0.5), (0.10, 0.24, open_h), rot_z=rot_z)

    # Stepped top stone lintel header (2 tiers)
    total_w = open_w + 2.0 * jamb_w
    add_box_to_bm(stone_bm, pt(0.0, 0.04, z_base + open_h + lintel_h * 0.5), (total_w, jamb_d, lintel_h), rot_z=rot_z)
    add_box_to_bm(stone_bm, pt(0.0, 0.08, z_base + open_h + lintel_h - 0.06), (total_w + 0.12, jamb_d + 0.08, 0.12), rot_z=rot_z)

    # 2 low stone threshold steps leading into vestibule
    add_box_to_bm(stone_bm, pt(0.0, 0.16, z_base + 0.05), (open_w + 0.24, 0.34, 0.10), rot_z=rot_z)
    add_box_to_bm(stone_bm, pt(0.0, -0.16, z_base + 0.11), (open_w, 0.42, 0.14), rot_z=rot_z)

    # Recessed vestibule side cheeks & soffit + warm interior lobby wall (at v = -0.85)
    vest_d = 0.85
    add_box_to_bm(lobby_bm, pt(0.0, -vest_d, z_base + open_h * 0.5), (open_w + 0.30, 0.10, open_h + 0.20), rot_z=rot_z)
    for sgn in (-1.0, +1.0):
        add_box_to_bm(stone_bm, pt(sgn * (open_w * 0.5 + 0.04), -vest_d * 0.5, z_base + open_h * 0.5), (0.08, vest_d, open_h), rot_z=rot_z)
    add_box_to_bm(stone_bm, pt(0.0, -vest_d * 0.5, z_base + open_h + 0.04), (open_w + 0.16, vest_d, 0.08), rot_z=rot_z)

    # Recessed glazed double doors + sidelights + horizontal transom (at v = -0.24)
    v_door = -0.24
    transom_z = z_base + open_h - 0.56
    door_h = transom_z - (z_base + 0.14)
    door_zc = (z_base + 0.14 + transom_z) * 0.5

    # Outer frame & transom bar
    add_box_to_bm(frame_bm, pt(0.0, v_door, z_base + open_h - 0.04), (open_w - 0.04, 0.12, 0.08), rot_z=rot_z)
    add_box_to_bm(frame_bm, pt(0.0, v_door, transom_z), (open_w - 0.04, 0.14, 0.10), rot_z=rot_z)
    for sgn in (-1.0, +1.0):
        add_box_to_bm(frame_bm, pt(sgn * (open_w * 0.5 - 0.06), v_door, z_base + open_h * 0.5), (0.09, 0.12, open_h), rot_z=rot_z)

    # Sidelight mullions + central double-door meeting stiles
    side_u = open_w * 0.32
    for sgn in (-1.0, +1.0):
        add_box_to_bm(frame_bm, pt(sgn * side_u, v_door, z_base + open_h * 0.5), (0.08, 0.11, open_h), rot_z=rot_z)
        # Sidelight horizontal muntins (2x3)
        for hz in [z_base + 0.85, z_base + 1.65, z_base + 2.25]:
            add_box_to_bm(frame_bm, pt(sgn * (open_w * 0.41), v_door, hz), (open_w * 0.18, 0.06, 0.04), rot_z=rot_z)
    # Central meeting stiles + door kickplates + handles
    add_box_to_bm(frame_bm, pt(-0.04, v_door + 0.01, door_zc), (0.07, 0.09, door_h), rot_z=rot_z)
    add_box_to_bm(frame_bm, pt(+0.04, v_door + 0.01, door_zc), (0.07, 0.09, door_h), rot_z=rot_z)
    add_box_to_bm(frame_bm, pt(0.0, v_door, z_base + 0.28), (side_u * 2.0, 0.08, 0.26), rot_z=rot_z)
    # Vertical door pulls
    for sgn in (-1.0, +1.0):
        add_box_to_bm(frame_bm, pt(sgn * 0.11, v_door + 0.07, z_base + 1.18), (0.03, 0.05, 0.36), rot_z=rot_z)

    # Glazing panes (doors + sidelights + transom)
    add_box_to_bm(glass_bm, pt(0.0, v_door - 0.02, z_base + open_h * 0.5 + 0.06), (open_w - 0.12, 0.02, open_h - 0.18), rot_z=rot_z)

    finalize_bmesh(stone_bm, f"{name_prefix}_PortalStone", mats["stone"], col)
    finalize_bmesh(frame_bm, f"{name_prefix}_DoorFrame", mats["door_metal"], col)
    finalize_bmesh(glass_bm, f"{name_prefix}_DoorGlass", mats["glass"], col)
    finalize_bmesh(lobby_bm, f"{name_prefix}_LobbyBack", mats["lobby_int"], col)


def build_1f_arcade_and_core(mats):
    col = "01_GroundFloor"

    pier_w = 0.80
    pier_d = 0.80
    ashlar_bm = bmesh.new()
    coffer_bm = bmesh.new()

    # Helper: build ashlar-coursed pier (beveled plinth base + 6 rusticated courses)
    def add_ashlar_pier(px, py):
        # Stepped/beveled plinth base (lower block + chamfered cap)
        add_box_to_bm(ashlar_bm, (px, py, 0.15), (pier_w + 0.10, pier_d + 0.10, 0.30))
        add_box_to_bm(ashlar_bm, (px, py, 0.33), (pier_w + 0.05, pier_d + 0.05, 0.06))
        # 6 ashlar stone courses from Z = 0.36 to Z_ARCADE_CLEAR (3.85)
        n_courses = 6
        c_h = (Z_ARCADE_CLEAR - 0.36) / n_courses
        for k in range(n_courses):
            zc = 0.36 + (k + 0.5) * c_h
            # Slight horizontal mortar reveal (0.020m gap)
            add_box_to_bm(ashlar_bm, (px, py, zc), (pier_w, pier_d, c_h - 0.020))
        # Core shaft inside joints so no light leaks
        add_box_to_bm(ashlar_bm, (px, py, Z_ARCADE_CLEAR * 0.5), (pier_w - 0.04, pier_d - 0.04, Z_ARCADE_CLEAR))

    # North facade: 9 square stone piers + transverse arcade ceiling coffer beams
    n_x_start = X_WEST + CHAMFER + pier_w * 0.5   # -14.8
    n_x_end = X_EAST - pier_w * 0.5               # +19.6
    for i in range(9):
        t = i / 8.0
        px = n_x_start + t * (n_x_end - n_x_start)
        py = Y_NORTH - pier_d * 0.5
        add_ashlar_pier(px, py)
        # Recessed arcade ceiling coffer transverse beam
        add_box_to_bm(coffer_bm, (px, (Y_NORTH + Y_ARCADE_IN) * 0.5, Z_ARCADE_CLEAR - 0.14),
                      (0.36, ARCADE_DEPTH, 0.28))

    # Longitudinal arcade soffit beam along North
    add_box_to_bm(coffer_bm, ((X_WEST + CHAMFER + X_EAST) * 0.5, Y_NORTH - 0.40, Z_ARCADE_CLEAR - 0.14),
                  (X_EAST - (X_WEST + CHAMFER), 0.36, 0.28))

    # West facade: 6 square stone piers + transverse arcade ceiling coffer beams
    w_y_start = Y_NORTH - CHAMFER - pier_d * 0.5  # +7.8
    w_y_end = Y_SOUTH + pier_d * 0.5              # -12.6
    for i in range(6):
        t = i / 5.0
        py = w_y_start + t * (w_y_end - w_y_start)
        px = X_WEST + pier_w * 0.5
        add_ashlar_pier(px, py)
        add_box_to_bm(coffer_bm, ((X_WEST + X_ARCADE_IN) * 0.5, py, Z_ARCADE_CLEAR - 0.14),
                      (ARCADE_DEPTH, 0.36, 0.28))

    add_box_to_bm(coffer_bm, (X_WEST + 0.40, (w_y_start + Y_SOUTH) * 0.5, Z_ARCADE_CLEAR - 0.14),
                  (0.36, (Y_NORTH - CHAMFER) - Y_SOUTH, 0.28))

    finalize_bmesh(ashlar_bm, "Piers_1F_Ashlar", mats["stone"], col)
    finalize_bmesh(coffer_bm, "Arcade_Ceiling_Coffers", mats["stone"], col)

    # Arcade Paving Slab
    outer_poly = [
        (X_WEST + CHAMFER, Y_NORTH),
        (X_EAST, Y_NORTH),
        (X_EAST, Y_COURTYARD),
        (X_COURTYARD, Y_COURTYARD),
        (X_COURTYARD, Y_SOUTH),
        (X_WEST, Y_SOUTH),
        (X_WEST, Y_NORTH - CHAMFER),
    ]
    create_extruded_poly("Arcade_Floor_Slab", outer_poly, 0.0, 0.12, mat=mats["stone"], col=col)

    # Inset Opaque Dark Interior Core for 1F (inset 1.1m behind arcade/courtyard walls so zero light leaks)
    core_1f_dark_poly = [
        (X_EAST - 0.65, Y_COURTYARD + 0.65),
        (X_EAST - 0.65, Y_ARCADE_IN - 1.05),
        (-12.4, Y_ARCADE_IN - 1.05),
        (X_ARCADE_IN + 1.05, 5.4),
        (X_ARCADE_IN + 1.05, Y_SOUTH + 0.65),
        (X_COURTYARD - 0.65, Y_SOUTH + 0.65),
        (X_COURTYARD - 0.65, Y_COURTYARD + 0.65),
    ]
    create_extruded_poly("Core_1F_InteriorDark", core_1f_dark_poly, 0.12, Z_ARCADE_CLEAR - 0.02, mat=mats["dark_int"], col=col)

    # 1F CURVED CONCAVE Quarter-Cylinder NW Corner Wall (with punched center entrance opening + 0.90m stone wainscot!)
    p1 = Vector((-12.8, Y_ARCADE_IN))
    p2 = Vector((X_ARCADE_IN, 5.8))
    mid = (p1 + p2) * 0.5
    chord_half = (p1 - p2).length * 0.5
    sagitta = 0.90
    d_center = (chord_half * chord_half - sagitta * sagitta) / (2.0 * sagitta)
    radius = d_center + sagitta
    nw_dir = Vector((-1.0, 1.0)).normalized()
    se_dir = Vector((1.0, -1.0)).normalized()
    arc_c = mid + nw_dir * d_center
    ang1 = math.atan2(p1.y - arc_c.y, p1.x - arc_c.x)
    ang2 = math.atan2(p2.y - arc_c.y, p2.x - arc_c.x)
    n_seg = 18
    arc_outer = []
    arc_inner = []
    for k in range(n_seg + 1):
        a = ang1 + (ang2 - ang1) * (k / n_seg)
        ux, uy = math.cos(a), math.sin(a)
        arc_outer.append((arc_c.x + radius * ux, arc_c.y + radius * uy))
        arc_inner.append((arc_c.x + (radius + WALL_T) * ux, arc_c.y + (radius + WALL_T) * uy))

    # Build curved wall segments: left wing [0..5], right wing [13..18], transom header [5..13] above Z=3.35
    def build_arc_wall_strip(bm, k0, k1, zb, zt, outset=0.0):
        for k in range(k0, k1):
            a0 = ang1 + (ang2 - ang1) * (k / n_seg)
            a1 = ang1 + (ang2 - ang1) * ((k + 1) / n_seg)
            r_out = radius - outset
            r_in = radius + WALL_T
            p00 = Vector((arc_c.x + r_out * math.cos(a0), arc_c.y + r_out * math.sin(a0), zb))
            p10 = Vector((arc_c.x + r_out * math.cos(a1), arc_c.y + r_out * math.sin(a1), zb))
            p11 = Vector((arc_c.x + r_out * math.cos(a1), arc_c.y + r_out * math.sin(a1), zt))
            p01 = Vector((arc_c.x + r_out * math.cos(a0), arc_c.y + r_out * math.sin(a0), zt))
            q00 = Vector((arc_c.x + r_in * math.cos(a0), arc_c.y + r_in * math.sin(a0), zb))
            q10 = Vector((arc_c.x + r_in * math.cos(a1), arc_c.y + r_in * math.sin(a1), zb))
            q11 = Vector((arc_c.x + r_in * math.cos(a1), arc_c.y + r_in * math.sin(a1), zt))
            q01 = Vector((arc_c.x + r_in * math.cos(a0), arc_c.y + r_in * math.sin(a0), zt))
            vs = [bm.verts.new(p) for p in [p00, p10, p11, p01, q00, q10, q11, q01]]
            bm.faces.new([vs[0], vs[1], vs[2], vs[3]])
            bm.faces.new([vs[5], vs[4], vs[7], vs[6]])
            bm.faces.new([vs[4], vs[0], vs[3], vs[7]])
            bm.faces.new([vs[1], vs[5], vs[6], vs[2]])
            bm.faces.new([vs[3], vs[2], vs[6], vs[7]])
            bm.faces.new([vs[4], vs[5], vs[1], vs[0]])

    z_wain = 1.02
    arc_tile_bm = bmesh.new()
    arc_wain_bm = bmesh.new()
    # Left curved wing (k=0..5) and Right curved wing (k=13..18)
    build_arc_wall_strip(arc_wain_bm, 0, 5, 0.12, z_wain, outset=0.02)
    build_arc_wall_strip(arc_tile_bm, 0, 5, z_wain + 0.004, Z_ARCADE_CLEAR - 0.005)
    build_arc_wall_strip(arc_wain_bm, 13, 18, 0.12, z_wain, outset=0.02)
    build_arc_wall_strip(arc_tile_bm, 13, 18, z_wain + 0.004, Z_ARCADE_CLEAR - 0.005)
    # Transom header above curved entrance
    build_arc_wall_strip(arc_tile_bm, 5, 13, 3.40, Z_ARCADE_CLEAR - 0.005)
    finalize_bmesh(arc_tile_bm, "Wall_1F_CurvedNW_Tile", mats["tile"], col)
    finalize_bmesh(arc_wain_bm, "Wall_1F_CurvedNW_Wainscot", mats["stone"], col)

    # 1. TRUE HOLLOW 3-PIECE STONE PORTAL: 1F Curved Corner Entrance (contact_sheet_2 [6])
    apex = mid + se_dir * sagitta
    build_hollow_portal_entrance(
        "Entrance_1F_Chamfer", (apex.x, apex.y),
        (CHAMFER_TANGENT.x, CHAMFER_TANGENT.y), (CHAMFER_NORMAL.x, CHAMFER_NORMAL.y),
        open_w=2.20, open_h=3.15, z_base=0.12, mats=mats, col=col,
    )

    # 2. PUNCHED 1F NORTH INNER ARCADE WALL (X = -12.8 to X_EAST, Y = Y_ARCADE_IN)
    n1f_x0 = -12.8
    n1f_len = X_EAST - n1f_x0
    n1f_ops = [
        # Punched opening for North Main Entrance at X = -5.4
        {"u": -5.4 - n1f_x0, "w": 2.40, "z_bot": 0.12, "z_top": 3.35, "skip_window": True},
    ]
    for bx, bw, un in [(17.4, 2.35, 2), (12.3, 3.45, 3), (6.4, 3.45, 3), (0.5, 3.45, 3), (-10.4, 2.35, 2)]:
        n1f_ops.append({
            "u": bx - n1f_x0, "w": bw, "z_bot": z_wain + 0.04, "z_top": 3.32,
            "units": un, "panes_x": 2, "panes_z": 4, "sill_stone": True,
        })
    build_punched_wall_and_windows(
        "Wall_1F_ArcadeNorth", (n1f_x0, Y_ARCADE_IN), (1.0, 0.0), (0.0, 1.0),
        n1f_len, 0.12, Z_ARCADE_CLEAR - 0.005, WALL_T, n1f_ops, mats, col, recess_v=-0.20,
    )
    # Continuous 0.90m smooth cream-stone base wainscot along 1F North inner wall (split around entrance)
    create_box("Wainscot_1F_North_W", ((-12.8 + (-6.65)) * 0.5, Y_ARCADE_IN + 0.02, (0.12 + z_wain) * 0.5),
               ((-6.65) - (-12.8), 0.06, z_wain - 0.12), mat=mats["stone"], col=col)
    create_box("Wainscot_1F_North_E", (((-4.15) + X_EAST) * 0.5, Y_ARCADE_IN + 0.02, (0.12 + z_wain) * 0.5),
               (X_EAST - (-4.15), 0.06, z_wain - 0.12), mat=mats["stone"], col=col)

    # TRUE HOLLOW 3-PIECE STONE PORTAL: 1F North Main Entrance (contact_sheet_2 [5])
    build_hollow_portal_entrance(
        "Entrance_1F_North", (-5.4, Y_ARCADE_IN),
        (1.0, 0.0), (0.0, 1.0),
        open_w=2.40, open_h=3.20, z_base=0.12, mats=mats, col=col,
    )

    # 3. PUNCHED 1F WEST INNER ARCADE WALL (Y = 5.8 down to Y_SOUTH, X = X_ARCADE_IN)
    w1f_y0 = 5.8
    w1f_len = w1f_y0 - Y_SOUTH
    w1f_ops = [
        # Punched opening for West Side Entrance at Y = -8.5
        {"u": w1f_y0 - (-8.5), "w": 2.10, "z_bot": 0.12, "z_top": 3.30, "skip_window": True},
    ]
    for by, bw, un in [(2.5, 2.55, 2), (-1.8, 2.55, 2), (-5.2, 2.55, 2)]:
        w1f_ops.append({
            "u": w1f_y0 - by, "w": bw, "z_bot": z_wain + 0.04, "z_top": 3.30,
            "units": un, "panes_x": 2, "panes_z": 4, "sill_stone": True,
        })
    build_punched_wall_and_windows(
        "Wall_1F_ArcadeWest", (X_ARCADE_IN, w1f_y0), (0.0, -1.0), (-1.0, 0.0),
        w1f_len, 0.12, Z_ARCADE_CLEAR - 0.005, WALL_T, w1f_ops, mats, col, recess_v=-0.20,
    )
    # Continuous 0.90m smooth cream-stone base wainscot along 1F West inner wall (split around entrance)
    create_box("Wainscot_1F_West_N", (X_ARCADE_IN - 0.02, (5.8 + (-7.4)) * 0.5, (0.12 + z_wain) * 0.5),
               (0.06, 5.8 - (-7.4), z_wain - 0.12), mat=mats["stone"], col=col)
    create_box("Wainscot_1F_West_S", (X_ARCADE_IN - 0.02, ((-9.6) + Y_SOUTH) * 0.5, (0.12 + z_wain) * 0.5),
               (0.06, (-9.6) - Y_SOUTH, z_wain - 0.12), mat=mats["stone"], col=col)

    # TRUE HOLLOW 3-PIECE STONE PORTAL: 1F West Side Entrance
    build_hollow_portal_entrance(
        "Entrance_1F_West", (X_ARCADE_IN, -8.5),
        (0.0, -1.0), (-1.0, 0.0),
        open_w=2.10, open_h=3.15, z_base=0.12, mats=mats, col=col,
    )

    # 4. PUNCHED 1F COURTYARD & REAR WALLS (true recessed 2x4 windows matching 2F/3F!)
    cy1f_s_ops = []
    for k in range(6):
        u = 2.6 + k * 4.25
        cy1f_s_ops.append({"u": u, "w": 1.45, "z_bot": 1.05, "z_top": 3.30, "units": 1, "panes_x": 2, "panes_z": 4, "sill_stone": True})
    build_punched_wall_and_windows(
        "Wall_1F_CourtyardSouth", (X_COURTYARD, Y_COURTYARD), (1.0, 0.0), (0.0, -1.0),
        X_EAST - X_COURTYARD, 0.12, Z_ARCADE_CLEAR - 0.005, WALL_T, cy1f_s_ops, mats, col,
    )

    cy1f_e_ops = []
    for k in range(3):
        u = 2.4 + k * 3.85
        cy1f_e_ops.append({"u": u, "w": 1.45, "z_bot": 1.05, "z_top": 3.30, "units": 1, "panes_x": 2, "panes_z": 4, "sill_stone": True})
    build_punched_wall_and_windows(
        "Wall_1F_CourtyardEast", (X_COURTYARD, Y_COURTYARD), (0.0, -1.0), (1.0, 0.0),
        Y_COURTYARD - Y_SOUTH, 0.12, Z_ARCADE_CLEAR - 0.005, WALL_T, cy1f_e_ops, mats, col,
    )

    # Butt-jointed 1F East Party & South End walls (inset by WALL_T so ZERO corner overlap!)
    build_punched_wall_and_windows(
        "Wall_1F_EastParty", (X_EAST, Y_COURTYARD + WALL_T), (0.0, 1.0), (1.0, 0.0),
        (Y_ARCADE_IN - WALL_T) - (Y_COURTYARD + WALL_T), 0.12, Z_ARCADE_CLEAR - 0.005, WALL_T, [], mats, col,
    )
    build_punched_wall_and_windows(
        "Wall_1F_SouthEnd", (X_ARCADE_IN + WALL_T, Y_SOUTH), (1.0, 0.0), (0.0, -1.0),
        (X_COURTYARD - WALL_T) - (X_ARCADE_IN + WALL_T), 0.12, Z_ARCADE_CLEAR - 0.005, WALL_T, [], mats, col,
    )

    # Continuous 1F Cream-Stone Entablature Belt (top offset -0.005 so ZERO horizontal Z-fighting with 2F walls!)
    create_extruded_poly("Entablature_1F_Belt", outer_poly, Z_ARCADE_CLEAR, Z_ENTAB_TOP - 0.005, mat=mats["stone"], col=col)

    outer_poly_trim = [
        (X_WEST + CHAMFER - 0.04, Y_NORTH + 0.08),
        (X_EAST + 0.08, Y_NORTH + 0.08),
        (X_EAST + 0.08, Y_COURTYARD - 0.06),
        (X_COURTYARD + 0.06, Y_COURTYARD - 0.06),
        (X_COURTYARD + 0.06, Y_SOUTH - 0.08),
        (X_WEST - 0.08, Y_SOUTH - 0.08),
        (X_WEST - 0.08, Y_NORTH - CHAMFER + 0.04),
    ]
    create_extruded_poly("Entablature_Top_Molding", outer_poly_trim, Z_ENTAB_TOP - 0.16, Z_ENTAB_TOP - 0.005, mat=mats["stone"], col=col)
    create_extruded_poly("Entablature_Bot_Molding", outer_poly_trim, Z_ARCADE_CLEAR, Z_ARCADE_CLEAR + 0.10, mat=mats["stone"], col=col)

    # Incised Running-Bond Ashlar Stone Courses on 1F Entablature Belt (North, West, NW Chamfer)
    ent_ash_bm = bmesh.new()
    z_a0 = Z_ARCADE_CLEAR + 0.12
    z_a1 = Z_ENTAB_TOP - 0.18
    n_rows = 3
    row_h = (z_a1 - z_a0) / n_rows
    block_w = 1.45
    joint = 0.022

    def add_ashlar_band(p_start, tang_2d, norm_2d, length):
        orig = Vector((p_start[0], p_start[1], 0.0))
        tang = Vector((tang_2d[0], tang_2d[1], 0.0)).normalized()
        norm = Vector((norm_2d[0], norm_2d[1], 0.0)).normalized()
        rot_z = math.atan2(tang.y, tang.x)
        for r in range(n_rows):
            zc = z_a0 + (r + 0.5) * row_h
            stagger = (block_w * 0.5) if (r % 2 == 1) else 0.0
            u = 0.0
            while u < length - 0.05:
                step = (block_w - stagger) if (u == 0.0 and stagger > 0.0) else block_w
                u_end = min(length, u + step)
                bw = (u_end - u) - joint
                if bw > 0.10:
                    uc = (u + u_end) * 0.5
                    pos = orig + tang * uc + norm * 0.015
                    add_box_to_bm(ent_ash_bm, (pos.x, pos.y, zc), (bw, 0.03, row_h - joint), rot_z=rot_z)
                u = u_end

    add_ashlar_band((X_WEST + CHAMFER, Y_NORTH), (1.0, 0.0), (0.0, 1.0), X_EAST - (X_WEST + CHAMFER))
    add_ashlar_band((X_WEST, Y_NORTH - CHAMFER), (0.0, -1.0), (-1.0, 0.0), (Y_NORTH - CHAMFER) - Y_SOUTH)
    add_ashlar_band((CHAMFER_P_W.x, CHAMFER_P_W.y), (CHAMFER_TANGENT.x, CHAMFER_TANGENT.y), (CHAMFER_NORMAL.x, CHAMFER_NORMAL.y), CHAMFER_LEN)
    finalize_bmesh(ent_ash_bm, "Entablature_1F_AshlarCourses", mats["stone"], col)


# ---------------------------------------------------------------------------
# Punched Upper Facades (2F & 3F True Recessed Windows + Frieze Medallions)
# ---------------------------------------------------------------------------
def build_upper_punched_facades(mats):
    col = "02_UpperBody"
    z0 = Z_ENTAB_TOP
    z1 = Z_FRIEZE_BOT

    # 1. NORTH FACADE
    north_len = X_EAST - (X_WEST + CHAMFER)
    north_openings = []
    for xw, bw, units in NORTH_BAYS:
        u = xw - (X_WEST + CHAMFER)
        north_openings.append({"u": u, "w": bw, "z_bot": Z_2F_SILL, "z_top": Z_2F_HEAD, "units": units, "panes_x": 2, "panes_z": 4})
        north_openings.append({"u": u, "w": bw, "z_bot": Z_3F_SILL, "z_top": Z_3F_HEAD, "units": units, "panes_x": 2, "panes_z": 4})

    build_punched_wall_and_windows(
        "Wall_North", (X_WEST + CHAMFER, Y_NORTH), (1.0, 0.0), (0.0, 1.0),
        north_len, z0, z1, WALL_T, north_openings, mats, col,
    )

    # 2. WEST FACADE (2N + 3Sq + 1W + 2N)
    west_len = (Y_NORTH - CHAMFER) - Y_SOUTH
    west_y_start = Y_NORTH - CHAMFER
    west_openings = []
    for yw in [6.25, 4.45]:
        u = west_y_start - yw
        west_openings.append({"u": u, "w": 1.25, "z_bot": Z_2F_SILL, "z_top": Z_2F_HEAD, "units": 1, "panes_x": 2, "panes_z": 4})
        west_openings.append({"u": u, "w": 1.25, "z_bot": Z_3F_SILL, "z_top": Z_3F_HEAD, "units": 1, "panes_x": 2, "panes_z": 4})
    for yw in [1.70, 0.15, -1.40]:
        u = west_y_start - yw
        west_openings.append({"u": u, "w": 0.95, "z_bot": Z_2F_HEAD - 1.15, "z_top": Z_2F_HEAD, "units": 1, "panes_x": 2, "panes_z": 2, "sill_stone": True})
        west_openings.append({"u": u, "w": 0.95, "z_bot": Z_3F_HEAD - 1.15, "z_top": Z_3F_HEAD, "units": 1, "panes_x": 2, "panes_z": 2, "sill_stone": True})
    u_wide = west_y_start - (-5.15)
    west_openings.append({"u": u_wide, "w": 3.70, "z_bot": Z_2F_SILL, "z_top": Z_2F_HEAD, "units": 3, "panes_x": 2, "panes_z": 4})
    west_openings.append({"u": u_wide, "w": 3.70, "z_bot": Z_3F_SILL, "z_top": Z_3F_HEAD, "units": 3, "panes_x": 2, "panes_z": 4})
    for yw in [-9.10, -11.05]:
        u = west_y_start - yw
        west_openings.append({"u": u, "w": 1.25, "z_bot": Z_2F_SILL, "z_top": Z_2F_HEAD, "units": 1, "panes_x": 2, "panes_z": 4})
        west_openings.append({"u": u, "w": 1.25, "z_bot": Z_3F_SILL, "z_top": Z_3F_HEAD, "units": 1, "panes_x": 2, "panes_z": 4})

    build_punched_wall_and_windows(
        "Wall_West", (X_WEST, west_y_start), (0.0, -1.0), (-1.0, 0.0),
        west_len, z0, z1, WALL_T, west_openings, mats, col,
    )

    # 3. NW CHAMFER FACE
    u_mid = CHAMFER_LEN * 0.5
    chamfer_openings = []
    for du in [-0.82, +0.82]:
        chamfer_openings.append({"u": u_mid + du, "w": 1.06, "z_bot": 6.26, "z_top": 8.56, "units": 1, "panes_x": 2, "panes_z": 4})
        chamfer_openings.append({"u": u_mid + du, "w": 1.06, "z_bot": 9.48, "z_top": 11.78, "units": 1, "panes_x": 2, "panes_z": 4})

    build_punched_wall_and_windows(
        "Wall_NW_Chamfer", (CHAMFER_P_W.x, CHAMFER_P_W.y),
        (CHAMFER_TANGENT.x, CHAMFER_TANGENT.y), (CHAMFER_NORMAL.x, CHAMFER_NORMAL.y),
        CHAMFER_LEN, z0, z1, WALL_T, chamfer_openings, mats, col,
    )

    # 4. REAR & INNER COURTYARD FACADES
    cy_s_ops = []
    for k in range(6):
        u = 2.6 + k * 4.25
        cy_s_ops.append({"u": u, "w": 1.45, "z_bot": Z_2F_SILL, "z_top": Z_2F_HEAD, "units": 1, "panes_x": 2, "panes_z": 4, "sill_stone": True})
        cy_s_ops.append({"u": u, "w": 1.45, "z_bot": Z_3F_SILL, "z_top": Z_3F_HEAD, "units": 1, "panes_x": 2, "panes_z": 4, "sill_stone": True})
    build_punched_wall_and_windows(
        "Wall_Courtyard_South", (X_COURTYARD, Y_COURTYARD), (1.0, 0.0), (0.0, -1.0),
        X_EAST - X_COURTYARD, z0, z1, WALL_T, cy_s_ops, mats, col,
    )

    cy_e_ops = []
    for k in range(3):
        u = 2.4 + k * 3.85
        cy_e_ops.append({"u": u, "w": 1.45, "z_bot": Z_2F_SILL, "z_top": Z_2F_HEAD, "units": 1, "panes_x": 2, "panes_z": 4, "sill_stone": True})
        cy_e_ops.append({"u": u, "w": 1.45, "z_bot": Z_3F_SILL, "z_top": Z_3F_HEAD, "units": 1, "panes_x": 2, "panes_z": 4, "sill_stone": True})
    build_punched_wall_and_windows(
        "Wall_Courtyard_East", (X_COURTYARD, Y_COURTYARD), (0.0, -1.0), (1.0, 0.0),
        Y_COURTYARD - Y_SOUTH, z0, z1, WALL_T, cy_e_ops, mats, col,
    )

    # Butt-jointed Wall_South_End (inset by WALL_T on both West & Courtyard-East ends -> ZERO Z-fighting!)
    s_end_ops = []
    for k in range(3):
        u = 2.8 + k * 3.95 - WALL_T
        s_end_ops.append({"u": u, "w": 1.35, "z_bot": Z_2F_SILL, "z_top": Z_2F_HEAD, "units": 1, "panes_x": 2, "panes_z": 4, "sill_stone": True})
        s_end_ops.append({"u": u, "w": 1.35, "z_bot": Z_3F_SILL, "z_top": Z_3F_HEAD, "units": 1, "panes_x": 2, "panes_z": 4, "sill_stone": True})
    build_punched_wall_and_windows(
        "Wall_South_End", (X_WEST + WALL_T, Y_SOUTH), (1.0, 0.0), (0.0, -1.0),
        (X_COURTYARD - WALL_T) - (X_WEST + WALL_T), z0, z1, WALL_T, s_end_ops, mats, col,
    )

    # Butt-jointed Wall_East_Party (inset by WALL_T on both Courtyard-South & North ends -> ZERO Z-fighting!)
    e_end_ops = []
    for u_orig in [4.2, 9.0]:
        u = u_orig - WALL_T
        e_end_ops.append({"u": u, "w": 1.35, "z_bot": Z_2F_SILL, "z_top": Z_2F_HEAD, "units": 1, "panes_x": 2, "panes_z": 4, "sill_stone": True})
        e_end_ops.append({"u": u, "w": 1.35, "z_bot": Z_3F_SILL, "z_top": Z_3F_HEAD, "units": 1, "panes_x": 2, "panes_z": 4, "sill_stone": True})
    build_punched_wall_and_windows(
        "Wall_East_Party", (X_EAST, Y_COURTYARD + WALL_T), (0.0, 1.0), (1.0, 0.0),
        (Y_NORTH - WALL_T) - (Y_COURTYARD + WALL_T), z0, z1, WALL_T, e_end_ops, mats, col,
    )

    # Inset Opaque Dark Interior Core + Floor Slabs inside L-wings (zero light leaks, natural window depth)
    inset = 0.60
    core_up_poly = [
        (X_WEST + CHAMFER + inset, Y_NORTH - inset),
        (X_EAST - inset, Y_NORTH - inset),
        (X_EAST - inset, Y_COURTYARD + inset),
        (X_COURTYARD - inset, Y_COURTYARD + inset),
        (X_COURTYARD - inset, Y_SOUTH + inset),
        (X_WEST + inset, Y_SOUTH + inset),
        (X_WEST + inset, Y_NORTH - CHAMFER - inset),
    ]
    create_extruded_poly("Interior_Core_Upper", core_up_poly, z0 + 0.05, Z_ROOF_DECK - 0.10, mat=mats["dark_int"], col=col)

    # 5. Continuous Cast-Stone Sill Bands
    outer_poly = [
        (X_WEST + CHAMFER, Y_NORTH),
        (X_EAST, Y_NORTH),
        (X_EAST, Y_COURTYARD),
        (X_COURTYARD, Y_COURTYARD),
        (X_COURTYARD, Y_SOUTH),
        (X_WEST, Y_SOUTH),
        (X_WEST, Y_NORTH - CHAMFER),
    ]
    create_box("SillBand_2F_North", ((X_WEST + CHAMFER + X_EAST) * 0.5, Y_NORTH + 0.04, Z_2F_SILL - 0.07),
               (north_len + 0.08, 0.14, 0.14), mat=mats["stone"], col=col)
    create_box("SillBand_3F_North", ((X_WEST + CHAMFER + X_EAST) * 0.5, Y_NORTH + 0.04, Z_3F_SILL - 0.07),
               (north_len + 0.08, 0.14, 0.14), mat=mats["stone"], col=col)
    create_box("SillBand_2F_West", (X_WEST - 0.04, (west_y_start + Y_SOUTH) * 0.5, Z_2F_SILL - 0.07),
               (0.14, west_len + 0.08, 0.14), mat=mats["stone"], col=col)
    create_box("SillBand_3F_West", (X_WEST - 0.04, (west_y_start + Y_SOUTH) * 0.5, Z_3F_SILL - 0.07),
               (0.14, west_len + 0.08, 0.14), mat=mats["stone"], col=col)

    # 6. Upper Ochre Stucco Frieze Band + Carved Relief Medallions (offset Z slightly -> zero horizontal seam)
    create_extruded_poly("Upper_Frieze_Band", outer_poly, Z_FRIEZE_BOT + 0.004, Z_FRIEZE_TOP - 0.004, mat=mats["stucco"], col=col)
    create_extruded_poly("Upper_Eave_Base", outer_poly, Z_FRIEZE_TOP, Z_ROOF_DECK, mat=mats["roof_deck"], col=col)

    # Frieze bottom stringcourse molding
    create_box("Frieze_Trim_North", ((X_WEST + CHAMFER + X_EAST) * 0.5, Y_NORTH + 0.04, Z_FRIEZE_BOT + 0.05),
               (north_len + 0.06, 0.10, 0.10), mat=mats["stucco"], col=col)
    create_box("Frieze_Trim_West", (X_WEST - 0.04, (west_y_start + Y_SOUTH) * 0.5, Z_FRIEZE_BOT + 0.05),
               (0.10, west_len + 0.06, 0.10), mat=mats["stucco"], col=col)

    # Sculpted Ochre Carved Relief Frieze Medallions (6 on North, 4 on West) with Arched Cloud-Crest + Recessed Panel Borders!
    med_bm = bmesh.new()
    fz = (Z_FRIEZE_BOT + Z_FRIEZE_TOP) * 0.5

    def add_medallion(cx, cy, face_axis, face_sgn, scale_w=1.0):
        # Matching contact_sheet_2 [3]: recessed rectangular panel border + arched Art Deco cloud-crest relief
        if face_axis == "y":
            origin = Vector((cx, cy, fz))
            ax_u = Vector((1.0, 0.0, 0.0))
            ax_v = Vector((0.0, face_sgn, 0.0))
        else:
            origin = Vector((cx, cy, fz))
            ax_u = Vector((0.0, 1.0, 0.0))
            ax_v = Vector((face_sgn, 0.0, 0.0))
        ax_w = Vector((0.0, 0.0, 1.0))
        rot_z = 0.0 if face_axis == "y" else math.radians(90.0)

        # Recessed panel border (4 thin framing rails around the medallion bay)
        pw = 2.25 * scale_w
        ph = 0.56
        bt = 0.045
        add_box_to_bm(med_bm, origin + ax_v * 0.025 + ax_w * (ph * 0.5), (pw, 0.05, bt), rot_z=rot_z)
        add_box_to_bm(med_bm, origin + ax_v * 0.025 - ax_w * (ph * 0.5), (pw, 0.05, bt), rot_z=rot_z)
        add_box_to_bm(med_bm, origin + ax_v * 0.025 - ax_u * (pw * 0.5), (bt, 0.05, ph), rot_z=rot_z)
        add_box_to_bm(med_bm, origin + ax_v * 0.025 + ax_u * (pw * 0.5), (bt, 0.05, ph), rot_z=rot_z)

        # Sculpted arched cloud-crest silhouette (extruded curved profile!)
        arch_pts = [(-0.96 * scale_w, -0.24), (0.96 * scale_w, -0.24)]
        # Right stepped scroll wing -> curved central dome -> left stepped scroll wing
        arch_pts.extend([
            (0.96 * scale_w, -0.14),
            (0.72 * scale_w, -0.10),
            (0.64 * scale_w, -0.02),
            (0.46 * scale_w, +0.02),
        ])
        for k in range(11):
            ang = math.pi * (k / 10.0)
            arch_pts.append((0.44 * scale_w * math.cos(ang), +0.02 + 0.24 * math.sin(ang)))
        arch_pts.extend([
            (-0.46 * scale_w, +0.02),
            (-0.64 * scale_w, -0.02),
            (-0.72 * scale_w, -0.10),
            (-0.96 * scale_w, -0.14),
        ])
        add_extruded_profile_to_bm(med_bm, arch_pts, 0.09, origin + ax_v * 0.045, ax_u, ax_v, ax_w)

        # Raised inner lotus boss rib at center of arch
        boss_pts = [
            (-0.18 * scale_w, -0.18), (0.18 * scale_w, -0.18),
            (0.14 * scale_w, +0.08), (0.0, +0.20), (-0.14 * scale_w, +0.08),
        ]
        add_extruded_profile_to_bm(med_bm, boss_pts, 0.06, origin + ax_v * 0.085, ax_u, ax_v, ax_w)

    # 6 North medallions centered directly above the 6 North window bays
    for xw, bw, units in NORTH_BAYS:
        sc = 0.72 if units == 2 else 1.0
        add_medallion(xw, Y_NORTH, "y", +1.0, scale_w=sc)

    # 4 West medallions aligned with the West bay groupings
    for yw, sc in [(5.35, 0.85), (0.15, 0.90), (-5.15, 1.0), (-10.05, 0.85)]:
        add_medallion(X_WEST, yw, "x", -1.0, scale_w=sc)

    finalize_bmesh(med_bm, "Frieze_Carved_Medallions", mats["stucco"], col)


# ---------------------------------------------------------------------------
# NW 45-Degree Chamfer Balcony, 3 Corbels, Surround, Gable + White Gegyo & Ribs
# ---------------------------------------------------------------------------
def build_nw_chamfer_balcony_and_gable(mats):
    col = "03_NW_Chamfer"

    # 1. Cantilevered 2F Solid Cream-Stone Balcony
    balc_w = 4.60
    balc_d = 0.90
    balc_z0 = 5.00
    balc_z1 = 6.18
    create_chamfer_box("NW_Balcony_Box", 0.0, balc_d * 0.5, (balc_z0 + balc_z1) * 0.5, balc_w, balc_d, balc_z1 - balc_z0, mats["stone"], col)
    create_chamfer_box("NW_Balcony_TopTrim", 0.0, balc_d * 0.5 + 0.03, balc_z1 - 0.06, balc_w + 0.10, balc_d + 0.08, 0.12, mats["stone"], col)

    # EXACTLY 3 Sculpted Curved/Stepped Corbel Brackets + 3 Beveled Coping Blocks (contact_sheet_2 [8])
    corbel_bm = bmesh.new()
    coping_bm = bmesh.new()
    rot45 = math.radians(45.0)
    up_vec = Vector((0.0, 0.0, 1.0))
    # Side profile (v_out, z_rel) of sculpted winged S-curve stepped corbel
    corbel_prof = [
        (0.00,  0.00), (0.80,  0.00), (0.80, -0.14),
        (0.72, -0.18), (0.66, -0.32), (0.56, -0.44),
        (0.42, -0.56), (0.34, -0.72), (0.20, -0.82),
        (0.00, -0.86),
    ]
    cheek_prof = [
        (0.00, -0.02), (0.64, -0.02), (0.58, -0.20),
        (0.46, -0.38), (0.30, -0.56), (0.00, -0.68),
    ]
    for idx, u_pos in enumerate([-1.65, 0.0, 1.65], 1):
        c_orig = chamfer_point(u_pos, 0.0, balc_z0)
        # Main sculpted curved corbel spine
        add_extruded_profile_to_bm(corbel_bm, corbel_prof, 0.42, c_orig, CHAMFER_NORMAL, CHAMFER_TANGENT, up_vec)
        # Flanking side-wing cheek plates for stepped classical depth
        for sgn in (-1.0, +1.0):
            add_extruded_profile_to_bm(
                corbel_bm, cheek_prof, 0.09,
                chamfer_point(u_pos + sgn * 0.25, 0.0, balc_z0),
                CHAMFER_NORMAL, CHAMFER_TANGENT, up_vec,
            )
        # Top stepped capital abacus right under balcony underside
        add_box_to_bm(corbel_bm, chamfer_point(u_pos, 0.41, balc_z0 - 0.06), (0.62, 0.84, 0.12), rot_z=rot45)
        # Beveled 2-tier coping block on top of balcony parapet
        add_box_to_bm(coping_bm, chamfer_point(u_pos, balc_d - 0.12, balc_z1 + 0.05), (0.60, 0.32, 0.10), rot_z=rot45)
        add_box_to_bm(coping_bm, chamfer_point(u_pos, balc_d - 0.12, balc_z1 + 0.13), (0.50, 0.24, 0.07), rot_z=rot45)
    finalize_bmesh(corbel_bm, "NW_Balcony_3SculptedCorbels", mats["stone"], col)
    finalize_bmesh(coping_bm, "NW_Balcony_3CopingBlocks", mats["stone"], col)

    # 2. Raised 2F-3F Vertical Stone Surround Frame + Carved Spandrel Panels
    sur_w = 3.72
    sur_z0 = balc_z1
    sur_z1 = 12.15
    for pname, u_pos, pw in [("Left", -1.62, 0.48), ("Center", 0.0, 0.54), ("Right", 1.62, 0.48)]:
        create_chamfer_box(f"NW_Surround_Pilaster_{pname}", u_pos, 0.07, (sur_z0 + sur_z1) * 0.5, pw, 0.16, sur_z1 - sur_z0, mats["stone"], col)
    create_chamfer_box("NW_Surround_Head", 0.0, 0.08, sur_z1 - 0.16, sur_w + 0.08, 0.18, 0.32, mats["stone"], col)
    create_chamfer_box("NW_Surround_Spandrel", 0.0, 0.06, 9.02, sur_w, 0.14, 0.90, mats["stone"], col)
    for idx, du in enumerate([-0.82, +0.82], 1):
        create_chamfer_box(f"NW_Spandrel_PanelFrame_{idx}", du, 0.13, 9.02, 0.94, 0.06, 0.66, mats["stone"], col)
        create_chamfer_box(f"NW_Spandrel_PanelInset_{idx}", du, 0.15, 9.02, 0.66, 0.05, 0.40, mats["stucco"], col)

    # 3. NW Chamfer Triangular Gable (破風山牆) — deep gable_depth embeds seamlessly into Tower_Pedestal_Tile!
    gable_half_w = CHAMFER_LEN * 0.5  # 3.394 m
    gable_z_base = Z_EAVE - 0.10      # 13.10 m
    gable_z_peak = 15.80              # 2.70 m rise
    gable_depth = 3.90                # Embeds cleanly into 45-deg rotated Tower_Pedestal_Tile with zero rear poke-through!

    mesh = bpy.data.meshes.new("NW_Gable_Tympanum")
    bm = bmesh.new()
    f_l = bm.verts.new(chamfer_point(-gable_half_w, 0.02, gable_z_base))
    f_r = bm.verts.new(chamfer_point(+gable_half_w, 0.02, gable_z_base))
    f_t = bm.verts.new(chamfer_point(0.0, 0.02, gable_z_peak))
    b_l = bm.verts.new(chamfer_point(-gable_half_w, -gable_depth, gable_z_base))
    b_r = bm.verts.new(chamfer_point(+gable_half_w, -gable_depth, gable_z_base))
    b_t = bm.verts.new(chamfer_point(0.0, -gable_depth, gable_z_peak))
    bm.faces.new([f_l, f_r, f_t])
    bm.faces.new([b_r, b_l, b_t])
    bm.faces.new([f_l, b_l, b_r, f_r])
    bm.faces.new([f_l, f_t, b_t, b_l])
    bm.faces.new([f_t, f_r, b_r, b_t])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("NW_Gable_Tympanum", mesh)
    link_obj(obj, col)
    assign_mat(obj, mats["stucco"])

    create_chamfer_box("NW_Gable_BaseTrim", 0.0, 0.06, gable_z_base + 0.08, CHAMFER_LEN + 0.10, 0.16, 0.16, mats["stone"], col)

    # Gable raking roof slopes + bargeboards + 3D barrel-tile ribs + ridge & upturned onigawara!
    slope_angle = math.atan2(gable_z_peak - gable_z_base, gable_half_w)
    overhang_v = 0.65
    ribs_bm = bmesh.new()
    barge_bm = bmesh.new()

    for side_name, sgn in [("Left", -1.0), ("Right", +1.0)]:
        rmesh = bpy.data.meshes.new(f"NW_Gable_Roof_{side_name}")
        rbm = bmesh.new()
        u_eave = sgn * (gable_half_w + 0.50)
        z_eave = gable_z_base - 0.50 * math.tan(slope_angle)
        u_peak = 0.0
        z_peak = gable_z_peak + 0.12
        thick = 0.24
        nu = sgn * math.sin(slope_angle)
        nz = math.cos(slope_angle)

        pts_front = [
            chamfer_point(u_eave, overhang_v, z_eave),
            chamfer_point(u_peak, overhang_v, z_peak),
            chamfer_point(u_peak + nu * thick, overhang_v, z_peak + nz * thick),
            chamfer_point(u_eave + nu * thick, overhang_v, z_eave + nz * thick),
        ]
        pts_back = [
            chamfer_point(u_eave, -gable_depth, z_eave),
            chamfer_point(u_peak, -gable_depth, z_peak),
            chamfer_point(u_peak + nu * thick, -gable_depth, z_peak + nz * thick),
            chamfer_point(u_eave + nu * thick, -gable_depth, z_eave + nz * thick),
        ]
        vf = [rbm.verts.new(p) for p in pts_front]
        vb = [rbm.verts.new(p) for p in pts_back]
        rbm.faces.new(vf)
        rbm.faces.new(list(reversed(vb)))
        for i in range(4):
            j = (i + 1) % 4
            rbm.faces.new([vf[i], vf[j], vb[j], vb[i]])
        bmesh.ops.recalc_face_normals(rbm, faces=rbm.faces)
        rbm.to_mesh(rmesh)
        rbm.free()
        robj = bpy.data.objects.new(f"NW_Gable_Roof_{side_name}", rmesh)
        link_obj(robj, col)
        assign_mat(robj, mats["roof"])

        # White/cream sculpted raking bargeboard trim directly under the front overhang edge
        p_b0 = chamfer_point(u_eave * 0.98, overhang_v - 0.06, z_eave - 0.06)
        p_b1 = chamfer_point(u_peak, overhang_v - 0.06, z_peak - 0.06)
        add_cylinder_segment_to_bm(barge_bm, p_b0, p_b1, radius=0.07, segments=6)

        # 3D glazed barrel-tile ribs running along the gable slope
        n_g_ribs = 12
        for rk in range(n_g_ribs):
            v_pos = overhang_v - 0.12 - rk * ((overhang_v + gable_depth - 0.24) / (n_g_ribs - 1))
            p0 = chamfer_point(u_peak + nu * (thick + 0.04), v_pos, z_peak + nz * (thick + 0.04))
            p1 = chamfer_point(u_eave + nu * (thick + 0.04), v_pos, z_eave + nz * (thick + 0.04))
            add_cylinder_segment_to_bm(ribs_bm, p0, p1, radius=0.055, segments=6)

        # Sculpted upturned curved onigawara finial at each gable eave corner
        p_oni0 = chamfer_point(u_eave + nu * (thick + 0.02), overhang_v - 0.05, z_eave + nz * (thick + 0.02))
        eave_out_dir = (CHAMFER_TANGENT * sgn * 0.75 + CHAMFER_NORMAL * 0.65).normalized()
        add_sculpted_onigawara_to_bm(ribs_bm, p_oni0, eave_out_dir, up_scale=1.05)

    # Gable main ridge beam + sculpted upturned peak onigawara finial
    p_r0 = chamfer_point(0.0, overhang_v + 0.10, gable_z_peak + 0.42)
    p_r1 = chamfer_point(0.0, -gable_depth, gable_z_peak + 0.42)
    add_cylinder_segment_to_bm(ribs_bm, p_r0, p_r1, radius=0.13, segments=8)
    p_pk0 = chamfer_point(0.0, overhang_v + 0.04, gable_z_peak + 0.38)
    add_sculpted_onigawara_to_bm(ribs_bm, p_pk0, CHAMFER_NORMAL, up_scale=1.25)

    finalize_bmesh(ribs_bm, "NW_Gable_Roof_3DRibs_Onigawara", mats["roof"], col)
    finalize_bmesh(barge_bm, "NW_Gable_Bargeboards", mats["white_orn"], col)

    # 4. 3 WHITE SCULPTED GABLE ORNAMENTS (1 Trefoil Apex Gegyo 懸魚 + 2 Swept Eave Corner Scrolls 托木)
    orn_bm = bmesh.new()
    up_vec = Vector((0.0, 0.0, 1.0))

    # 4a. Sculpted Trefoil / Bell-Curve Apex Gegyo Pendant (contact_sheet_2 [2])
    gegyo_orig = chamfer_point(0.0, 0.28, gable_z_peak - 0.34)
    gegyo_prof = [
        ( 0.00,  0.34), ( 0.18,  0.30), ( 0.34,  0.18),
        ( 0.42,  0.04), ( 0.34, -0.06), ( 0.24, -0.04),
        ( 0.28, -0.20), ( 0.18, -0.32), ( 0.08, -0.38),
        ( 0.00, -0.46),
        (-0.08, -0.38), (-0.18, -0.32), (-0.28, -0.20),
        (-0.24, -0.04), (-0.34, -0.06), (-0.42,  0.04),
        (-0.34,  0.18), (-0.18,  0.30),
    ]
    add_extruded_profile_to_bm(orn_bm, gegyo_prof, 0.20, gegyo_orig, CHAMFER_TANGENT, CHAMFER_NORMAL, up_vec)
    # Raised inner trefoil medallion boss on front of gegyo
    gegyo_boss = [
        ( 0.00,  0.18), ( 0.16,  0.08), ( 0.14, -0.10),
        ( 0.00, -0.24), (-0.14, -0.10), (-0.16,  0.08),
    ]
    add_extruded_profile_to_bm(orn_bm, gegyo_boss, 0.10, chamfer_point(0.0, 0.38, gable_z_peak - 0.34), CHAMFER_TANGENT, CHAMFER_NORMAL, up_vec)

    # 4b. 2 Flanking Swept-Wing White Eave Corner Scrolls (托木) following gable rake angle
    for sgn in (-1.0, +1.0):
        u_brk = sgn * 2.52
        z_brk = gable_z_base + (gable_half_w - abs(u_brk)) * math.tan(slope_angle) - 0.14
        brk_orig = chamfer_point(u_brk, 0.24, z_brk)
        # Swept scroll profile (mirrored by sgn along CHAMFER_TANGENT)
        toki_prof = [
            (sgn * -0.34,  0.18), (sgn *  0.26, -0.06),
            (sgn *  0.36, -0.16), (sgn *  0.22, -0.24),
            (sgn *  0.08, -0.18), (sgn * -0.04, -0.28),
            (sgn * -0.22, -0.24), (sgn * -0.26, -0.08),
            (sgn * -0.38,  0.06),
        ]
        add_extruded_profile_to_bm(orn_bm, toki_prof, 0.20, brk_orig, CHAMFER_TANGENT, CHAMFER_NORMAL, up_vec)

    finalize_bmesh(orn_bm, "NW_Gable_White_Gegyo_Brackets", mats["white_orn"], col)


# ---------------------------------------------------------------------------
# Main Eave Skirt with 3D Ribbed Barrel-Tile Courses + Drip Tiles + Dentil Rafter Tips
# ---------------------------------------------------------------------------
def build_main_eave_skirt(mats):
    col = "04_RoofEaves"
    eave_out = 0.56
    eave_h = 0.58
    z0 = Z_EAVE - 0.05
    z1 = Z_EAVE + eave_h

    def make_sloped_skirt_with_3d_tiles(name, p_start, p_end, normal_2d):
        mesh = bpy.data.meshes.new(name)
        bm = bmesh.new()
        nx, ny = normal_2d
        prof = [
            (0.0, z1),
            (eave_out, z0),
            (eave_out, z0 - 0.12),
            (0.0, z0 - 0.12),
        ]
        v0 = [bm.verts.new((p_start[0] + nx * d, p_start[1] + ny * d, z)) for (d, z) in prof]
        v1 = [bm.verts.new((p_end[0] + nx * d, p_end[1] + ny * d, z)) for (d, z) in prof]
        bm.faces.new(v0)
        bm.faces.new(list(reversed(v1)))
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new([v0[i], v0[j], v1[j], v1[i]])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(name, mesh)
        link_obj(obj, col)
        assign_mat(obj, mats["roof"])

        # 3D Barrel-Tile Ribs + Round Drip Tiles (軒丸瓦) along the entire eave skirt!
        ribs_bm = bmesh.new()
        dentil_bm = bmesh.new()
        ps = Vector((p_start[0], p_start[1], 0.0))
        pe = Vector((p_end[0], p_end[1], 0.0))
        seg_vec = pe - ps
        seg_len = seg_vec.length
        seg_dir = seg_vec / seg_len
        rib_spacing = 0.30
        n_ribs = max(2, int(seg_len / rib_spacing))
        for k in range(n_ribs + 1):
            dist = (k / n_ribs) * seg_len
            base_xy = ps + seg_dir * dist
            p_top = Vector((base_xy.x + nx * 0.02, base_xy.y + ny * 0.02, z1 + 0.035))
            p_bot = Vector((base_xy.x + nx * (eave_out + 0.03), base_xy.y + ny * (eave_out + 0.03), z0 + 0.025))
            # Half-round barrel tile rib
            add_cylinder_segment_to_bm(ribs_bm, p_top, p_bot, radius=0.052, segments=6)
            # Round drip-tile end cap (軒丸瓦) slightly larger at eave lip
            p_cap0 = p_bot - Vector((nx * 0.03, ny * 0.03, -0.02))
            p_cap1 = p_bot + Vector((nx * 0.04, ny * 0.04, -0.02))
            add_cylinder_segment_to_bm(ribs_bm, p_cap0, p_cap1, radius=0.068, segments=8)

        # Closely spaced dentil-like eave rafter tips under the eave cornice (matching contact_sheet_2 [3])
        dent_spacing = 0.24
        n_dents = max(2, int(seg_len / dent_spacing))
        rot_z = math.atan2(seg_dir.y, seg_dir.x)
        for k in range(1, n_dents):
            dist = (k / n_dents) * seg_len
            base_xy = ps + seg_dir * dist
            dc = Vector((base_xy.x + nx * 0.16, base_xy.y + ny * 0.16, Z_FRIEZE_TOP + 0.08))
            add_box_to_bm(dentil_bm, dc, (0.09, 0.32, 0.14), rot_z=rot_z)

        finalize_bmesh(ribs_bm, f"{name}_3DTileRibs", mats["roof"], col)
        finalize_bmesh(dentil_bm, f"{name}_RafterDentils", mats["rafter"], col)

    # Extend North & West eave skirts cleanly into the NW gable eave underside (zero corner gap!)
    make_sloped_skirt_with_3d_tiles("Eave_Skirt_North", (X_WEST + CHAMFER - 0.28, Y_NORTH), (X_EAST + 0.06, Y_NORTH), (0.0, 1.0))
    make_sloped_skirt_with_3d_tiles("Eave_Skirt_West", (X_WEST, Y_SOUTH - 0.06), (X_WEST, Y_NORTH - CHAMFER + 0.28), (-1.0, 0.0))

    # Glazed eave-end ridge stops (subtle upturned onigawara terminals at far-East North & far-South West eave ends)
    eave_end_bm = bmesh.new()
    add_sculpted_onigawara_to_bm(eave_end_bm, Vector((X_EAST + 0.02, Y_NORTH + 0.12, z1 + 0.02)), Vector((0.4, 1.0, 0.0)), up_scale=0.62)
    add_sculpted_onigawara_to_bm(eave_end_bm, Vector((X_WEST - 0.12, Y_SOUTH - 0.02, z1 + 0.02)), Vector((-1.0, -0.4, 0.0)), up_scale=0.62)
    finalize_bmesh(eave_end_bm, "Eave_Skirt_EndTerminals", mats["roof"], col)

    # Rear low parapet walls (butt-jointed -> zero corner Z-fighting!) + Beveled Stone Coping Caps + Roof Access Hatch & Flashings
    p_h = 0.28
    p_t = 0.36
    p_z = Z_ROOF_DECK + p_h * 0.5 + 0.003
    create_box("Parapet_East", (X_EAST - p_t * 0.5, (Y_NORTH - 0.30 + Y_COURTYARD + p_t) * 0.5, p_z),
               (p_t, (Y_NORTH - 0.30) - (Y_COURTYARD + p_t), p_h), mat=mats["stone"], col=col)
    create_box("Parapet_South_WestWing", ((X_WEST + 0.30 + X_COURTYARD - p_t) * 0.5, Y_SOUTH + p_t * 0.5, p_z),
               ((X_COURTYARD - p_t) - (X_WEST + 0.30), p_t, p_h), mat=mats["stone"], col=col)
    create_box("Parapet_Courtyard_South", ((X_COURTYARD + X_EAST) * 0.5, Y_COURTYARD + p_t * 0.5, p_z),
               (X_EAST - X_COURTYARD, p_t, p_h), mat=mats["stone"], col=col)
    create_box("Parapet_Courtyard_East", (X_COURTYARD - p_t * 0.5, (Y_COURTYARD + Y_SOUTH) * 0.5, p_z),
               (p_t, Y_COURTYARD - Y_SOUTH, p_h), mat=mats["stone"], col=col)

    # Overhanging stone parapet coping caps (butt-jointed)
    c_h = 0.08
    c_t = p_t + 0.08
    c_z = Z_ROOF_DECK + p_h + c_h * 0.5 + 0.004
    cop_bm = bmesh.new()
    add_box_to_bm(cop_bm, (X_EAST - p_t * 0.5, (Y_NORTH - 0.30 + Y_COURTYARD + c_t) * 0.5, c_z),
                  (c_t, (Y_NORTH - 0.30) - (Y_COURTYARD + c_t), c_h))
    add_box_to_bm(cop_bm, ((X_WEST + 0.30 + X_COURTYARD - c_t) * 0.5, Y_SOUTH + p_t * 0.5, c_z),
                  ((X_COURTYARD - c_t) - (X_WEST + 0.30), c_t, c_h))
    add_box_to_bm(cop_bm, ((X_COURTYARD + X_EAST) * 0.5, Y_COURTYARD + p_t * 0.5, c_z),
                  (X_EAST - X_COURTYARD + 0.06, c_t, c_h))
    add_box_to_bm(cop_bm, (X_COURTYARD - p_t * 0.5, (Y_COURTYARD + Y_SOUTH) * 0.5, c_z),
                  (c_t, Y_COURTYARD - Y_SOUTH + 0.06, c_h))
    finalize_bmesh(cop_bm, "Roof_Parapet_Coping", mats["stone"], col)

    # Low historic flat-roof stairwell access hatch & drainage flashings (low height 0.55m near SE courtyard -> 100% invisible from street skyline!)
    hatch_x, hatch_y = 6.5, 1.8
    create_box("Roof_Access_Bulkhead", (hatch_x, hatch_y, Z_ROOF_DECK + 0.275), (3.2, 2.2, 0.55), mat=mats["stucco"], col=col)
    create_box("Roof_Access_Cap", (hatch_x, hatch_y, Z_ROOF_DECK + 0.58), (3.40, 2.40, 0.09), mat=mats["stone"], col=col)
    # Low roof drainage curbs / scuppers & copper flashing trim along inner roof perimeter
    flash_bm = bmesh.new()
    add_box_to_bm(flash_bm, ((X_COURTYARD + X_EAST) * 0.5, Y_COURTYARD + p_t + 0.06, Z_ROOF_DECK + 0.06), (X_EAST - X_COURTYARD - 0.4, 0.12, 0.12))
    add_box_to_bm(flash_bm, (X_COURTYARD - p_t - 0.06, (Y_COURTYARD + Y_SOUTH) * 0.5, Z_ROOF_DECK + 0.06), (0.12, Y_COURTYARD - Y_SOUTH - 0.4, 0.12))
    # Subtle low roof vent curbs
    for vx, vy in [(-12.5, -6.5), (14.5, 2.2)]:
        add_box_to_bm(flash_bm, (vx, vy, Z_ROOF_DECK + 0.16), (0.90, 0.90, 0.32))
    finalize_bmesh(flash_bm, "Roof_Drainage_Flashings_Vents", mats["bronze"], col)


# ---------------------------------------------------------------------------
# Koa-shiki Pagoda Tower (12 Rafters/Face + 16 3D Glazed Ribs/Face + Lotus Base)
# ---------------------------------------------------------------------------
def build_koa_shiki_tower(mats):
    col = "05_KoaShiki_Tower"
    cx, cy = TOWER_CX, TOWER_CY

    # 1. Lower Pedestal (tile base + fluted cream stucco parapet + stone cornice; offset Z -> zero horizontal seam)
    z_tile_top = 15.85
    create_box("Tower_Pedestal_Tile", (cx, cy, (Z_ROOF_DECK + 0.004 + z_tile_top - 0.004) * 0.5),
               (TOWER_PED_W, TOWER_PED_W, (z_tile_top - 0.004) - (Z_ROOF_DECK + 0.004)), mat=mats["tile"], col=col)
    create_box("Tower_Pedestal_StuccoParapet", (cx, cy, (z_tile_top + Z_PED_TOP - 0.16) * 0.5),
               (TOWER_PED_W + 0.04, TOWER_PED_W + 0.04, (Z_PED_TOP - 0.16) - z_tile_top), mat=mats["stone"], col=col)
    create_box("Tower_Pedestal_Cornice", (cx, cy, Z_PED_TOP - 0.075),
               (TOWER_PED_W + 0.36, TOWER_PED_W + 0.36, 0.155), mat=mats["stone"], col=col)

    # 9 centered vertical flutes per face (batched)
    flute_bm = bmesh.new()
    flute_z = (z_tile_top + Z_PED_TOP - 0.18) * 0.5
    flute_h = (Z_PED_TOP - 0.28) - (z_tile_top + 0.10)
    flute_positions = [(-1.2 + i * 0.30) for i in range(9)]
    half_p = TOWER_PED_W * 0.5 + 0.04
    for axis, sgn in [("y", +1), ("y", -1), ("x", +1), ("x", -1)]:
        for fp in flute_positions:
            if axis == "y":
                add_box_to_bm(flute_bm, (cx + fp, cy + sgn * half_p, flute_z), (0.12, 0.08, flute_h))
            else:
                add_box_to_bm(flute_bm, (cx + sgn * half_p, cy + fp, flute_z), (0.08, 0.12, flute_h))
    finalize_bmesh(flute_bm, "Tower_Pedestal_Flutes", mats["stone"], col)

    # 2. Inset Upper Belvedere (4 butt-jointed PUNCHED stucco walls + 3 RECESSED square 2x2 lattice windows/face!)
    belv_h = Z_BELV_TOP - Z_PED_TOP
    half_b = TOWER_BELV_W * 0.5
    b_t = 0.35
    win_z_bot = Z_PED_TOP + belv_h * 0.52 - 0.44
    win_z_top = Z_PED_TOP + belv_h * 0.52 + 0.44

    # Opaque dark core inside belvedere so zero light leaks
    create_box("Tower_Belvedere_DarkCore", (cx, cy, (Z_PED_TOP + Z_BELV_TOP) * 0.5),
               (TOWER_BELV_W - 2.0 * b_t - 0.04, TOWER_BELV_W - 2.0 * b_t - 0.04, belv_h - 0.04),
               mat=mats["dark_int"], col=col)

    def _belv_ops(w_len, u_shift=0.0):
        mid_u = w_len * 0.5 + u_shift
        return [
            {"u": mid_u + wo, "w": 0.88, "z_bot": win_z_bot, "z_top": win_z_top,
             "units": 1, "panes_x": 2, "panes_z": 2, "sill_stone": False}
            for wo in [-1.65, 0.0, 1.65]
        ]

    # North & South faces span full TOWER_BELV_W; East & West faces butt-joint between them (inset by b_t)!
    build_punched_wall_and_windows(
        "Tower_Belv_N", (cx - half_b, cy + half_b), (1.0, 0.0), (0.0, 1.0),
        TOWER_BELV_W, Z_PED_TOP + 0.004, Z_BELV_TOP, b_t, _belv_ops(TOWER_BELV_W), mats, col,
        wall_mat=mats["stucco"], recess_v=-0.16,
    )
    build_punched_wall_and_windows(
        "Tower_Belv_S", (cx + half_b, cy - half_b), (-1.0, 0.0), (0.0, -1.0),
        TOWER_BELV_W, Z_PED_TOP + 0.004, Z_BELV_TOP, b_t, _belv_ops(TOWER_BELV_W), mats, col,
        wall_mat=mats["stucco"], recess_v=-0.16,
    )
    ew_len = TOWER_BELV_W - 2.0 * b_t
    build_punched_wall_and_windows(
        "Tower_Belv_W", (cx - half_b, cy + half_b - b_t), (0.0, -1.0), (-1.0, 0.0),
        ew_len, Z_PED_TOP + 0.004, Z_BELV_TOP, b_t, _belv_ops(ew_len), mats, col,
        wall_mat=mats["stucco"], recess_v=-0.16,
    )
    build_punched_wall_and_windows(
        "Tower_Belv_E", (cx + half_b, cy - half_b + b_t), (0.0, 1.0), (1.0, 0.0),
        ew_len, Z_PED_TOP + 0.004, Z_BELV_TOP, b_t, _belv_ops(ew_len), mats, col,
        wall_mat=mats["stucco"], recess_v=-0.16,
    )

    # Subtle vertical pilaster relief ribs framing the 3 belvedere windows per face
    belv_pil_bm = bmesh.new()
    for axis, sgn in [("y", +1), ("y", -1), ("x", +1), ("x", -1)]:
        for po in [-2.45, -0.82, 0.82, 2.45]:
            if axis == "y":
                add_box_to_bm(belv_pil_bm, (cx + po, cy + sgn * (half_b + 0.02), Z_PED_TOP + belv_h * 0.5), (0.18, 0.05, belv_h - 0.16))
            else:
                add_box_to_bm(belv_pil_bm, (cx + sgn * (half_b + 0.02), cy + po, Z_PED_TOP + belv_h * 0.5), (0.05, 0.18, belv_h - 0.16))
    finalize_bmesh(belv_pil_bm, "Tower_Belv_Pilasters", mats["stucco"], col)

    # 3. Deep Overhanging Eaves + 12 EXPOSED TIMBER RAFTER TAILS PER FACE (露明垂木) + Double Fascia!
    rafter_bm = bmesh.new()
    # Upper & lower eave fascia boards
    add_box_to_bm(rafter_bm, (cx, cy, Z_BELV_TOP + 0.16), (TOWER_EAVE_W, TOWER_EAVE_W, 0.14))
    add_box_to_bm(rafter_bm, (cx, cy, Z_BELV_TOP + 0.04), (TOWER_EAVE_W - 0.24, TOWER_EAVE_W - 0.24, 0.10))

    # 12 exposed square timber rafter tails per face projecting from belvedere wall to eave edge
    n_rafters = 12
    raf_span = TOWER_EAVE_W - 0.70
    raf_len = (TOWER_EAVE_W - TOWER_BELV_W) * 0.5 + 0.25  # ~1.35 m
    raf_mid_r = TOWER_BELV_W * 0.5 + raf_len * 0.5 - 0.15
    for axis, sgn in [("y", +1), ("y", -1), ("x", +1), ("x", -1)]:
        for k in range(n_rafters):
            pos_along = -raf_span * 0.5 + (k / (n_rafters - 1)) * raf_span
            if axis == "y":
                add_box_to_bm(rafter_bm, (cx + pos_along, cy + sgn * raf_mid_r, Z_BELV_TOP - 0.04), (0.11, raf_len, 0.14))
            else:
                add_box_to_bm(rafter_bm, (cx + sgn * raf_mid_r, cy + pos_along, Z_BELV_TOP - 0.04), (raf_len, 0.11, 0.14))

    # Diagonal corner hip rafters (4 corners)
    for sx in (-1.0, +1.0):
        for sy in (-1.0, +1.0):
            p0 = Vector((cx + sx * (half_b - 0.1), cy + sy * (half_b - 0.1), Z_BELV_TOP - 0.05))
            p1 = Vector((cx + sx * (TOWER_EAVE_W * 0.5 + 0.18), cy + sy * (TOWER_EAVE_W * 0.5 + 0.18), Z_BELV_TOP + 0.26))
            add_cylinder_segment_to_bm(rafter_bm, p0, p1, radius=0.09, segments=4)

    finalize_bmesh(rafter_bm, "Tower_Exposed_TimberRafters", mats["rafter"], col)

    # 4. Sweeping Concave Upturned 4-Slope Pyramidal Roof + 16 3D Glazed Barrel-Tile Ribs/Face!
    n_rings = 14
    n_sub = 8
    half_base = TOWER_EAVE_W * 0.5 + 0.18   # 4.28 m
    half_top = 0.28
    z_base = Z_BELV_TOP + 0.22              # 19.57 m
    z_top = Z_ROOF_PEAK                     # 22.25 m
    roof_h = z_top - z_base

    def tower_roof_surface_pt(face_idx, u_param, t_param):
        """
        Evaluate exact 3D point on face `face_idx` (0=N, 1=W, 2=S, 3=E),
        u_param in [0, 1] along edge, t_param in [0, 1] from eave (0) to peak (1).
        """
        w_half = half_base * ((1.0 - t_param) ** 1.18) + half_top * (t_param ** 1.18)
        z_ring = z_base + roof_h * (t_param ** 1.65)
        corner_lift = 0.34 * ((1.0 - t_param) ** 1.8)
        corners = [(w_half, w_half), (-w_half, w_half), (-w_half, -w_half), (w_half, -w_half)]
        c0 = corners[face_idx]
        c1 = corners[(face_idx + 1) % 4]
        px = c0[0] + (c1[0] - c0[0]) * u_param
        py = c0[1] + (c1[1] - c0[1]) * u_param
        edge_c = abs(2.0 * u_param - 1.0)
        dz = corner_lift * (edge_c ** 2.4)
        return Vector((cx + px, cy + py, z_ring + dz))

    # Base smooth concave roof shell
    mesh = bpy.data.meshes.new("Tower_Concave_PyramidalRoof")
    bm = bmesh.new()
    rings = []
    for r in range(n_rings + 1):
        t = r / n_rings
        ring_verts = []
        for e in range(4):
            for s in range(n_sub):
                u = s / n_sub
                ring_verts.append(bm.verts.new(tower_roof_surface_pt(e, u, t)))
        rings.append(ring_verts)

    m_verts = len(rings[0])
    for r in range(n_rings):
        for i in range(m_verts):
            j = (i + 1) % m_verts
            bm.faces.new([rings[r][i], rings[r][j], rings[r + 1][j], rings[r + 1][i]])
    bm.faces.new(rings[-1])
    bm.faces.new(list(reversed(rings[0])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    roof_obj = bpy.data.objects.new("Tower_Concave_PyramidalRoof", mesh)
    link_obj(roof_obj, col)
    assign_mat(roof_obj, mats["roof"])

    # 16 3D Glazed Barrel-Tile Ribs per roof face + 4 Diagonal Hip Ridges + 4 Upturned Corner Onigawara!
    t_ribs_bm = bmesh.new()
    n_face_ribs = 16
    rib_segs = 8
    for face_idx in range(4):
        for rk in range(1, n_face_ribs):
            u = rk / n_face_ribs
            pts = [tower_roof_surface_pt(face_idx, u, s / rib_segs) + Vector((0, 0, 0.045)) for s in range(rib_segs + 1)]
            for s in range(rib_segs):
                add_cylinder_segment_to_bm(t_ribs_bm, pts[s], pts[s + 1], radius=0.050, segments=6, cap_ends=(s == 0 or s == rib_segs - 1))
            # Round drip-tile cap at eave edge
            p_drip_dir = (pts[0] - pts[1]).normalized()
            add_cylinder_segment_to_bm(t_ribs_bm, pts[0], pts[0] + p_drip_dir * 0.06, radius=0.068, segments=8)

        # Diagonal corner hip ridge (u = 0 on each face = 4 corners)
        hip_pts = [tower_roof_surface_pt(face_idx, 0.0, s / rib_segs) + Vector((0, 0, 0.085)) for s in range(rib_segs + 1)]
        for s in range(rib_segs):
            add_cylinder_segment_to_bm(t_ribs_bm, hip_pts[s], hip_pts[s + 1], radius=0.095, segments=8, cap_ends=(s == 0 or s == rib_segs - 1))

        # Sculpted upturned curved corner onigawara finial at the tip of each hip ridge
        p_c = hip_pts[0]
        out_dir = Vector((p_c.x - cx, p_c.y - cy, 0.0)).normalized()
        add_sculpted_onigawara_to_bm(t_ribs_bm, p_c, out_dir, up_scale=1.0)

    finalize_bmesh(t_ribs_bm, "Tower_Roof_3DRibs_Hips_Onigawara", mats["roof"], col)

    # 5. Stepped Lotus Base (露盤/覆缽) + Bronze Dome + 3-Ring Collar + Tall Slender Spire
    create_box("Tower_Finial_BaseStep1", (cx, cy, Z_ROOF_PEAK + 0.08), (0.86, 0.86, 0.16), mat=mats["bronze"], col=col)
    create_box("Tower_Finial_BaseStep2", (cx, cy, Z_ROOF_PEAK + 0.22), (0.68, 0.68, 0.14), mat=mats["bronze"], col=col)

    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=0.38,
                                         location=(cx, cy, Z_ROOF_PEAK + 0.42))
    dome = bpy.context.active_object
    dome.name = "Tower_Finial_Dome"
    dome.scale = (1.0, 1.0, 0.72)
    link_obj(dome, col)
    assign_mat(dome, mats["bronze"])

    for k, (rz, rr) in enumerate([(0.70, 0.22), (0.82, 0.17), (0.94, 0.13)]):
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=rr, depth=0.07,
                                            location=(cx, cy, Z_ROOF_PEAK + rz))
        ring = bpy.context.active_object
        ring.name = f"Tower_Finial_Ring_{k+1}"
        link_obj(ring, col)
        assign_mat(ring, mats["bronze"])

    spire_h = Z_FINIAL_TOP - (Z_ROOF_PEAK + 0.94)
    bpy.ops.mesh.primitive_cone_add(vertices=14, radius1=0.075, radius2=0.015, depth=spire_h,
                                    location=(cx, cy, Z_ROOF_PEAK + 0.94 + spire_h * 0.5))
    spire = bpy.context.active_object
    spire.name = "Tower_Finial_Spire"
    link_obj(spire, col)
    assign_mat(spire, mats["bronze"])

    # Rotate ALL tower meshes by +45 deg around (TOWER_CX, TOWER_CY, 0) so the tower's
    # front face (+Y -> NW normal) sits 100% parallel to the 45-deg NW chamfer gable!
    pivot = Vector((cx, cy, 0.0))
    rot_m = Matrix.Translation(pivot) @ Matrix.Rotation(TOWER_ROT_Z, 4, "Z") @ Matrix.Translation(-pivot)
    tower_col = bpy.data.collections.get(col)
    if tower_col:
        for obj in tower_col.objects:
            if obj.type == "MESH":
                obj.matrix_world = rot_m @ obj.matrix_world


# ---------------------------------------------------------------------------
# Cameras & Rendering
# ---------------------------------------------------------------------------
def create_camera(name, loc, target, lens=35.0):
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens
    cam_data.clip_end = 500.0
    cam_obj = bpy.data.objects.new(name, cam_data)
    cam_obj.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    rot_quat = direction.to_track_quat("-Z", "Y")
    cam_obj.rotation_euler = rot_quat.to_euler()
    link_obj(cam_obj, "Cameras")
    return cam_obj


def setup_workbench_render(scene, res_x=960, res_y=540):
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    shading = scene.display.shading
    shading.light = "STUDIO"
    shading.color_type = "MATERIAL"
    shading.show_shadows = True
    shading.shadow_intensity = 0.55
    shading.show_cavity = True
    shading.cavity_type = "BOTH"
    shading.cavity_ridge_factor = 1.2
    shading.cavity_valley_factor = 1.2
    shading.curvature_ridge_factor = 1.0
    shading.curvature_valley_factor = 1.0

    scene.display.light_direction = Vector((-0.6, 0.5, 0.8)).normalized()

    if scene.world is None:
        scene.world = bpy.data.worlds.new("World")
    scene.world.color = (0.72, 0.78, 0.85)


def setup_cycles_render(scene, res_x=960, res_y=540, samples=16):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.05
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 2
    scene.cycles.transparent_max_bounces = 2

    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    # AgX Color Management
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Base Contrast"
    except Exception:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = -2.55

    # Physical Nishita Sky lighting (warm afternoon WNW daylight illuminating hero NW, North & West!)
    if scene.world is None:
        scene.world = bpy.data.worlds.new("World")
    scene.world.use_nodes = True
    nt = scene.world.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputWorld")
    bg = nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 1.0
    sky = nodes.new("ShaderNodeTexSky")
    sky.sky_type = "NISHITA"
    sky.sun_disc = True
    sky.sun_size = math.radians(0.65)
    sky.sun_intensity = 0.85
    sky.sun_elevation = math.radians(33.0)
    # 290 deg places sun in WNW sky: warm sunlit NW/West + crisp oblique relief shadows across North facade!
    sky.sun_rotation = math.radians(290.0)
    sky.air_density = 1.2
    sky.dust_density = 1.1
    links.new(sky.outputs["Color"], bg.inputs["Color"])
    links.new(bg.outputs["Background"], out.inputs["Surface"])


def render_4_angles(out_dir, prefix="r03"):
    scene = bpy.context.scene
    os.makedirs(out_dir, exist_ok=True)
    cameras = [
        ("01_nw_hero",     (-52.0,  42.0, 12.5), (-3.0,  2.0, 10.5), 34.0),
        ("02_north_elev",  (  0.5,  68.0, 10.5), ( 0.5,  6.0, 10.5), 38.0),
        ("03_west_elev",   (-62.0,   4.0, 11.2), (-8.0, -1.0, 11.5), 32.0),
        ("04_aerial_rear", ( 38.0, -42.0, 30.0), (-2.0,  0.0,  8.5), 34.0),
    ]
    out_paths = []
    for cname, loc, tgt, lens in cameras:
        cam = create_camera(f"Cam_{cname}", loc, tgt, lens=lens)
        scene.camera = cam
        out_path = os.path.join(out_dir, f"{prefix}_{cname}.png")
        scene.render.filepath = out_path
        bpy.ops.render.render(write_still=True)
        out_paths.append(out_path)
    return out_paths


def main():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    parser = argparse.ArgumentParser()
    parser.add_argument("--round", type=int, default=5)
    parser.add_argument("--out-dir", type=str, default="/home/riverlupin/桌面/taihoku-1940/outbox/v5_run/osaka_shosen")
    parser.add_argument("--pack-final", action="store_true")
    args = parser.parse_args(argv)

    clear_scene()
    mats = build_materials(round_num=args.round)
    build_ground(mats)
    build_1f_arcade_and_core(mats)
    build_upper_punched_facades(mats)
    build_nw_chamfer_balcony_and_gable(mats)
    build_main_eave_skirt(mats)
    build_koa_shiki_tower(mats)

    prefix = f"r0{args.round}"
    use_cycles = (args.round == 4 or args.round >= 8)
    if use_cycles:
        setup_cycles_render(bpy.context.scene, res_x=960, res_y=540, samples=16)
        render_4_angles(args.out_dir, prefix=prefix)
        if args.pack_final:
            bpy.ops.file.pack_all()
            packed_path = os.path.join(args.out_dir, "final_osaka_shosen_packed.blend")
            bpy.ops.wm.save_as_mainfile(filepath=packed_path)
            print(f"[PACKED_BLEND_SAVED] {packed_path}")
            glb_path = os.path.join(args.out_dir, "osaka_shosen_final.glb")
            bpy.ops.export_scene.gltf(filepath=glb_path, export_format="GLB", export_apply=True)
            print(f"[GLB_SAVED] {glb_path}")
        else:
            blend_path = os.path.join(args.out_dir, f"r0{args.round}_osaka_shosen.blend")
            bpy.ops.wm.save_as_mainfile(filepath=blend_path)
            print(f"[BLEND_SAVED] {blend_path}")
    else:
        setup_workbench_render(bpy.context.scene, res_x=960, res_y=540)
        render_4_angles(args.out_dir, prefix=prefix)
    print(f"[ROUND {args.round} COMPLETE]")


if __name__ == "__main__":
    main()
