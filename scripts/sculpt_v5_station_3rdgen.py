#!/usr/bin/env python3
"""
Stage 1 Sculptor — Building #3: Third-Generation Taipei Station (1941–1989)
第三代臺北車站 (Taihoku_Station_3rdGen, 1941 宇敷赳夫)

True real-world orientation:
  -Y = South (Grand Station Front Plaza / Porte-cochere)
  +Y = North (Railway Tracks / Rear Platform 1 Side)
  -X = West  (West 2F Wing + 1F Luggage/Express Wing)
  +X = East  (East 2F Shoulder + Long Extended East Wing + Boiler Smokestack)
  Z = 0      = Ground / Plaza plane

Usage:
  /home/riverlupin/.local/bin/blender --background --threads 2 \
      --python scripts/sculpt_v5_station_3rdgen.py -- --round 1
"""

import argparse
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

# ---------------------------------------------------------------------------
# Architectural Constants (meters, true real-world orientation)
# ---------------------------------------------------------------------------
REPO_ROOT = "/home/riverlupin/桌面/taihoku-1940"
PBR_DIR = os.path.join(REPO_ROOT, "assets_pbr", "polyhaven")

# Central Concourse Hall (29.0 m wide x 28.0 m deep)
CH_X0, CH_X1 = -14.5, +14.5
CH_Y0, CH_Y1 = -13.5, +14.5   # -13.5 South front, +14.5 North rear
CH_Z_ROOF = 15.20
CH_Z_PARAPET = 16.10
CH_Z_COPING = 16.42

# South Porte-cochere Canopy (33.6 m wide x 9.0 m projection — wide cantilever per 1941 SW photo)
CAN_X0, CAN_X1 = -16.8, +16.8
CAN_Y0, CAN_Y1 = -22.5, -13.5
CAN_Z_SOFFIT = 5.45
CAN_Z_TOP = 6.18
CAN_Z_COPING = 6.42

# West Wing (Asymmetric per 1938 blueprint & 1941/1980 photos)
W2_X0, W2_X1 = -33.5, -14.5   # 19.0 m 2F West Wing
W2_Y0, W2_Y1 = -11.8, +13.2   # 25.0 m deep
W2_Z_ROOF = 10.10
W2_Z_PARAPET = 10.82
W2_Z_COPING = 11.08

W1_X0, W1_X1 = -47.5, -33.5   # 14.0 m 1F West End Wing
W1_Y0, W1_Y1 = -10.8, +12.2   # 23.0 m deep
W1_Z_ROOF = 6.55
W1_Z_PARAPET = 7.18
W1_Z_COPING = 7.42

# East Wing (Longer asymmetric wing per 1938 blueprint & 1947/1980 photos)
E2_X0, E2_X1 = +14.5, +29.5   # 15.0 m 2F East shoulder
E2_Y0, E2_Y1 = -11.8, +13.2   # 25.0 m deep
E2_Z_ROOF = 10.10
E2_Z_PARAPET = 10.82
E2_Z_COPING = 11.08

E1_X0, E1_X1 = +29.5, +61.5   # 32.0 m extended 7-bay East wing
E1_Y0, E1_Y1 = -11.0, +12.5   # 23.5 m deep
E1_Z_ROOF = 8.15
E1_Z_PARAPET = 8.78
E1_Z_COPING = 9.02

# North Rear Platform 1 & 1941 Canopy
PLAT_X0, PLAT_X1 = -49.5, +63.5
PLAT_Y0, PLAT_Y1 = +12.2, +21.8
PLAT_Z = 0.95
PCAN_X0, PCAN_X1 = -48.0, +62.0
PCAN_Y0, PCAN_Y1 = +12.5, +22.0
PCAN_Z_S = 5.45
PCAN_Z_N = 4.95

WALL_T = 0.48
PLINTH_H = 0.85


# ---------------------------------------------------------------------------
# Scene & Mesh Utilities
# ---------------------------------------------------------------------------
def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_or_create_collection(name):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def link_obj(obj, col_name="Station3rdGen"):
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


def generate_box_uvs(mesh, scale=0.25):
    """Assign clean metric tri-planar box UVs to every face loop (in meters * scale)."""
    bm = bmesh.new()
    bm.from_mesh(mesh)
    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * scale, co.y * scale
            elif ax >= ay and ax >= az:
                u, v = co.y * scale, co.z * scale
            else:
                u, v = co.x * scale, co.z * scale
            loop[uv_layer].uv = (u, v)
    bm.to_mesh(mesh)
    bm.free()


def finalize_bmesh(bm, name, mat, col="Station3rdGen", uv_scale=0.25):
    if len(bm.verts) == 0:
        bm.free()
        return None
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    generate_box_uvs(mesh, scale=uv_scale)
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, col)
    assign_mat(obj, mat)
    return obj


def add_box_to_bm(bm, center, size, rot_z=0.0):
    ret = bmesh.ops.create_cube(bm, size=1.0)
    verts = ret["verts"]
    bmesh.ops.scale(bm, vec=Vector(size), verts=verts)
    if abs(rot_z) > 1e-6:
        bmesh.ops.rotate(bm, cent=Vector((0, 0, 0)), matrix=Matrix.Rotation(rot_z, 3, "Z"), verts=verts)
    bmesh.ops.translate(bm, vec=Vector(center), verts=verts)
    return verts


def add_box_bounds(bm, x0, x1, y0, y1, z0, z1):
    cx = 0.5 * (x0 + x1)
    cy = 0.5 * (y0 + y1)
    cz = 0.5 * (z0 + z1)
    sx = max(1e-4, x1 - x0)
    sy = max(1e-4, y1 - y0)
    sz = max(1e-4, z1 - z0)
    return add_box_to_bm(bm, (cx, cy, cz), (sx, sy, sz))


def add_rounded_front_slab(bm, x0, x1, y0, y1, z0, z1, r_front=1.65, segs=10):
    """Create a horizontal slab with Streamline Moderne rounded SW & SE front corners (at y0)."""
    r = min(r_front, 0.45 * (x1 - x0), 0.45 * (y1 - y0))
    pts = []
    # SW rounded corner: center (x0 + r, y0 + r), angle pi -> 1.5*pi
    for k in range(segs + 1):
        ang = math.pi + (0.5 * math.pi) * (k / segs)
        pts.append((x0 + r + r * math.cos(ang), y0 + r + r * math.sin(ang)))
    # SE rounded corner: center (x1 - r, y0 + r), angle 1.5*pi -> 2*pi
    for k in range(segs + 1):
        ang = 1.5 * math.pi + (0.5 * math.pi) * (k / segs)
        pts.append((x1 - r + r * math.cos(ang), y0 + r + r * math.sin(ang)))
    # Rear NE and NW square corners
    pts.append((x1, y1))
    pts.append((x0, y1))

    v_bot = [bm.verts.new((px, py, z0)) for (px, py) in pts]
    v_top = [bm.verts.new((px, py, z1)) for (px, py) in pts]
    n = len(pts)
    bm.faces.new(list(reversed(v_bot)))
    bm.faces.new(v_top)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([v_bot[i], v_bot[j], v_top[j], v_top[i]])


def add_rounded_front_ring(bm, x0, x1, y0, y1, z0, z1, thickness=0.38, r_front=1.65, segs=10):
    """Create a hollow U-shaped parapet/coping/fascia rim around SW, South, and SE edges with rounded front corners."""
    r_out = min(r_front, 0.45 * (x1 - x0), 0.45 * (y1 - y0))
    r_in = max(0.15, r_out - thickness)
    outer, inner = [], []
    # NW rear to SW corner, across South, SE corner to NE rear
    outer.append((x0, y1))
    inner.append((x0 + thickness, y1))
    for k in range(segs + 1):
        ang = math.pi + (0.5 * math.pi) * (k / segs)
        outer.append((x0 + r_out + r_out * math.cos(ang), y0 + r_out + r_out * math.sin(ang)))
        inner.append((x0 + thickness + r_in + r_in * math.cos(ang), y0 + thickness + r_in + r_in * math.sin(ang)))
    for k in range(segs + 1):
        ang = 1.5 * math.pi + (0.5 * math.pi) * (k / segs)
        outer.append((x1 - r_out + r_out * math.cos(ang), y0 + r_out + r_out * math.sin(ang)))
        inner.append((x1 - thickness - r_in + r_in * math.cos(ang), y0 + thickness + r_in + r_in * math.sin(ang)))
    outer.append((x1, y1))
    inner.append((x1 - thickness, y1))

    n = len(outer)
    ob = [bm.verts.new((p[0], p[1], z0)) for p in outer]
    ot = [bm.verts.new((p[0], p[1], z1)) for p in outer]
    ib = [bm.verts.new((p[0], p[1], z0)) for p in inner]
    it = [bm.verts.new((p[0], p[1], z1)) for p in inner]
    for i in range(n - 1):
        bm.faces.new([ob[i], ob[i + 1], ot[i + 1], ot[i]])      # outer wall
        bm.faces.new([ib[i + 1], ib[i], it[i], it[i + 1]])      # inner wall
        bm.faces.new([ot[i], ot[i + 1], it[i + 1], it[i]])      # top cap
        bm.faces.new([ib[i], ib[i + 1], ob[i + 1], ob[i]])      # bottom cap
    # End caps at rear y1
    bm.faces.new([ib[0], ob[0], ot[0], it[0]])
    bm.faces.new([ob[-1], ib[-1], it[-1], ot[-1]])


def add_cylinder_to_bm(bm, p0, p1, r0, r1=None, segments=16, cap_ends=True):
    if r1 is None:
        r1 = r0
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
    ring0, ring1 = [], []
    for k in range(segments):
        ang = 2.0 * math.pi * k / segments
        d = x_dir * math.cos(ang) + y_dir * math.sin(ang)
        ring0.append(bm.verts.new(p0 + d * r0))
        ring1.append(bm.verts.new(p1 + d * r1))
    for k in range(segments):
        kn = (k + 1) % segments
        bm.faces.new([ring0[k], ring0[kn], ring1[kn], ring1[k]])
    if cap_ends:
        bm.faces.new(list(reversed(ring0)))
        bm.faces.new(ring1)


def add_punched_wall_y(bm_wall, bm_frame, bm_glass, x0, x1, y_face, z0, z1, normal_y,
                       openings, wall_t=WALL_T, recess=0.22, add_mullions=True):
    """
    Build a true punched vertical wall parallel to X-Z plane at `y_face`, extending
    inward by `-normal_y * wall_t`.
    `openings`: list of (ox0, ox1, oz0, oz1, cols, rows, is_door)
    """
    y_in = y_face - normal_y * wall_t
    ya, yb = min(y_face, y_in), max(y_face, y_in)

    if not openings:
        add_box_bounds(bm_wall, x0, x1, ya, yb, z0, z1)
        return

    # Collect unique sorted X and Z cuts
    xs = sorted(set([x0, x1] + [v for op in openings for v in (op[0], op[1]) if x0 < v < x1]))
    zs = sorted(set([z0, z1] + [v for op in openings for v in (op[2], op[3]) if z0 < v < z1]))

    def is_open(cx, cz):
        for (ox0, ox1, oz0, oz1, *_rest) in openings:
            if ox0 <= cx <= ox1 and oz0 <= cz <= oz1:
                return True
        return False

    # Build solid wall cells
    for ix in range(len(xs) - 1):
        xa, xb = xs[ix], xs[ix + 1]
        if xb - xa < 1e-4:
            continue
        cx = 0.5 * (xa + xb)
        for iz in range(len(zs) - 1):
            za, zb = zs[iz], zs[iz + 1]
            if zb - za < 1e-4:
                continue
            cz = 0.5 * (za + zb)
            if not is_open(cx, cz):
                add_box_bounds(bm_wall, xa, xb, ya, yb, za, zb)

    # Build recessed glass + mullions/frames inside each opening
    for (ox0, ox1, oz0, oz1, cols, rows, is_door) in openings:
        y_glass = y_face - normal_y * recess
        gy0, gy1 = min(y_glass - 0.025, y_glass + 0.025), max(y_glass - 0.025, y_glass + 0.025)
        # Backing glass pane
        add_box_bounds(bm_glass, ox0 + 0.04, ox1 - 0.04, gy0, gy1, oz0 + 0.04, oz1 - 0.04)

        if add_mullions:
            ft = 0.08
            fy0 = y_glass - normal_y * 0.04
            fy1 = y_glass + normal_y * 0.07
            fya, fyb = min(fy0, fy1), max(fy0, fy1)
            # Outer perimeter frame
            add_box_bounds(bm_frame, ox0, ox1, fya, fyb, oz0, oz0 + ft)
            add_box_bounds(bm_frame, ox0, ox1, fya, fyb, oz1 - ft, oz1)
            add_box_bounds(bm_frame, ox0, ox0 + ft, fya, fyb, oz0, oz1)
            add_box_bounds(bm_frame, ox1 - ft, ox1, fya, fyb, oz0, oz1)
            # Vertical mullions
            if cols > 1:
                for c in range(1, cols):
                    mx = ox0 + (ox1 - ox0) * (c / cols)
                    mw = 0.055 if not is_door else 0.07
                    add_box_bounds(bm_frame, mx - mw * 0.5, mx + mw * 0.5, fya, fyb, oz0, oz1)
            # Horizontal transoms
            if rows > 1:
                for r in range(1, rows):
                    mz = oz0 + (oz1 - oz0) * (r / rows)
                    mh = 0.06 if (is_door and r == rows - 1) else 0.045
                    add_box_bounds(bm_frame, ox0, ox1, fya, fyb, mz - mh * 0.5, mz + mh * 0.5)
            if is_door:
                # Solid kick-plate at bottom of doors
                add_box_bounds(bm_frame, ox0 + 0.05, ox1 - 0.05, fya, fyb, oz0 + 0.04, oz0 + 0.45)


def add_punched_wall_x(bm_wall, bm_frame, bm_glass, x_face, y0, y1, z0, z1, normal_x,
                       openings, wall_t=WALL_T, recess=0.22, add_mullions=True,
                       inset_y_ends=True):
    """
    Build a true punched vertical wall parallel to Y-Z plane at `x_face`, extending
    inward by `-normal_x * wall_t`.
    When `inset_y_ends=True` (default), Y-extents are inset by `wall_t` at both ends
    so X-walls butt-joint cleanly against Y-walls with zero 90-degree corner overlap.
    `openings`: list of (oy0, oy1, oz0, oz1, cols, rows, is_door)
    """
    x_in = x_face - normal_x * wall_t
    xa, xb = min(x_face, x_in), max(x_face, x_in)
    ya_wall = y0 + wall_t if inset_y_ends else y0
    yb_wall = y1 - wall_t if inset_y_ends else y1

    if not openings:
        add_box_bounds(bm_wall, xa, xb, ya_wall, yb_wall, z0, z1)
        return

    ys = sorted(set([ya_wall, yb_wall] + [v for op in openings for v in (op[0], op[1]) if ya_wall < v < yb_wall]))
    zs = sorted(set([z0, z1] + [v for op in openings for v in (op[2], op[3]) if z0 < v < z1]))

    def is_open(cy, cz):
        for (oy0, oy1, oz0, oz1, *_rest) in openings:
            if oy0 <= cy <= oy1 and oz0 <= cz <= oz1:
                return True
        return False

    for iy in range(len(ys) - 1):
        ya, yb = ys[iy], ys[iy + 1]
        if yb - ya < 1e-4:
            continue
        cy = 0.5 * (ya + yb)
        for iz in range(len(zs) - 1):
            za, zb = zs[iz], zs[iz + 1]
            if zb - za < 1e-4:
                continue
            cz = 0.5 * (za + zb)
            if not is_open(cy, cz):
                add_box_bounds(bm_wall, xa, xb, ya, yb, za, zb)

    for (oy0, oy1, oz0, oz1, cols, rows, is_door) in openings:
        x_glass = x_face - normal_x * recess
        gx0, gx1 = x_glass - 0.025, x_glass + 0.025
        add_box_bounds(bm_glass, gx0, gx1, oy0 + 0.04, oy1 - 0.04, oz0 + 0.04, oz1 - 0.04)

        if add_mullions:
            ft = 0.08
            fx0 = x_glass - normal_x * 0.04
            fx1 = x_glass + normal_x * 0.07
            fxa, fxb = min(fx0, fx1), max(fx0, fx1)
            add_box_bounds(bm_frame, fxa, fxb, oy0, oy1, oz0, oz0 + ft)
            add_box_bounds(bm_frame, fxa, fxb, oy0, oy1, oz1 - ft, oz1)
            add_box_bounds(bm_frame, fxa, fxb, oy0, oy0 + ft, oz0, oz1)
            add_box_bounds(bm_frame, fxa, fxb, oy1 - ft, oy1, oz0, oz1)
            if cols > 1:
                for c in range(1, cols):
                    my = oy0 + (oy1 - oy0) * (c / cols)
                    add_box_bounds(bm_frame, fxa, fxb, my - 0.028, my + 0.028, oz0, oz1)
            if rows > 1:
                for r in range(1, rows):
                    mz = oz0 + (oz1 - oz0) * (r / rows)
                    add_box_bounds(bm_frame, fxa, fxb, oy0, oy1, mz - 0.023, mz + 0.023)


# ---------------------------------------------------------------------------
# Materials (Workbench for Rounds 1-3, Poly Haven 2K PBR for Round 4+)
# ---------------------------------------------------------------------------
def make_workbench_mat(name, rgba, roughness=0.7, metallic=0.0):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.diffuse_color = rgba
    mat.roughness = roughness
    mat.metallic = metallic
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return mat


def load_image_cached(path, colorspace="sRGB"):
    abs_p = os.path.abspath(path)
    for img in bpy.data.images:
        if os.path.abspath(img.filepath) == abs_p:
            return img
    img = bpy.data.images.load(abs_p)
    img.colorspace_settings.name = colorspace
    return img


def make_pbr_mat(name, folder, prefix, tint_rgba=(1.0, 1.0, 1.0, 1.0), tint_fac=0.35,
                 uv_scale=1.0, roughness_bias=0.0, normal_strength=0.65,
                 metallic=0.0, coat=0.0):
    """Build a Cycles Principled BSDF wired to local Poly Haven 2K PBR maps."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.diffuse_color = tint_rgba
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = metallic
    if coat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_coord = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (uv_scale, uv_scale, uv_scale)
    links.new(tex_coord.outputs["UV"], mapping.inputs["Vector"])

    base_dir = os.path.join(PBR_DIR, folder)
    albedo_p = os.path.join(base_dir, f"{prefix}_albedo.jpg")
    rough_p = os.path.join(base_dir, f"{prefix}_roughness.jpg")
    norm_p = os.path.join(base_dir, f"{prefix}_normal.jpg")
    ao_p = os.path.join(base_dir, f"{prefix}_ao.jpg")

    # Albedo + AO + Tint
    if os.path.isfile(albedo_p):
        tex_col = nodes.new("ShaderNodeTexImage")
        tex_col.image = load_image_cached(albedo_p, "sRGB")
        links.new(mapping.outputs["Vector"], tex_col.inputs["Vector"])
        col_out = tex_col.outputs["Color"]

        if os.path.isfile(ao_p):
            tex_ao = nodes.new("ShaderNodeTexImage")
            tex_ao.image = load_image_cached(ao_p, "Non-Color")
            links.new(mapping.outputs["Vector"], tex_ao.inputs["Vector"])
            mix_ao = nodes.new("ShaderNodeMix")
            mix_ao.data_type = "RGBA"
            mix_ao.blend_type = "MULTIPLY"
            mix_ao.inputs["Factor"].default_value = 0.55
            links.new(col_out, mix_ao.inputs[6])
            links.new(tex_ao.outputs["Color"], mix_ao.inputs[7])
            col_out = mix_ao.outputs[2]

        mix_tint = nodes.new("ShaderNodeMix")
        mix_tint.data_type = "RGBA"
        mix_tint.blend_type = "MIX"
        mix_tint.inputs["Factor"].default_value = tint_fac
        mix_tint.inputs[7].default_value = tint_rgba
        links.new(col_out, mix_tint.inputs[6])
        links.new(mix_tint.outputs[2], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = tint_rgba

    # Roughness
    if os.path.isfile(rough_p):
        tex_r = nodes.new("ShaderNodeTexImage")
        tex_r.image = load_image_cached(rough_p, "Non-Color")
        links.new(mapping.outputs["Vector"], tex_r.inputs["Vector"])
        math_r = nodes.new("ShaderNodeMath")
        math_r.operation = "ADD"
        math_r.use_clamp = True
        math_r.inputs[1].default_value = roughness_bias
        links.new(tex_r.outputs["Color"], math_r.inputs[0])
        links.new(math_r.outputs["Value"], bsdf.inputs["Roughness"])
    else:
        bsdf.inputs["Roughness"].default_value = max(0.05, min(1.0, 0.7 + roughness_bias))

    # Normal
    if os.path.isfile(norm_p):
        tex_n = nodes.new("ShaderNodeTexImage")
        tex_n.image = load_image_cached(norm_p, "Non-Color")
        links.new(mapping.outputs["Vector"], tex_n.inputs["Vector"])
        nrm = nodes.new("ShaderNodeNormalMap")
        nrm.inputs["Strength"].default_value = normal_strength
        links.new(tex_n.outputs["Color"], nrm.inputs["Color"])
        links.new(nrm.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def make_glass_mat(name, is_cycles=False):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.diffuse_color = (0.14, 0.22, 0.28, 1.0)
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        if is_cycles:
            bsdf.inputs["Base Color"].default_value = (0.04, 0.08, 0.11, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.07
            bsdf.inputs["Metallic"].default_value = 0.15
            if "IOR" in bsdf.inputs:
                bsdf.inputs["IOR"].default_value = 1.52
            if "Coat Weight" in bsdf.inputs:
                bsdf.inputs["Coat Weight"].default_value = 0.85
            if "Coat Roughness" in bsdf.inputs:
                bsdf.inputs["Coat Roughness"].default_value = 0.04
        else:
            bsdf.inputs["Base Color"].default_value = (0.14, 0.22, 0.28, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.15
    return mat


def build_materials(round_num=1):
    is_cycles = round_num in (4, 8, 9)
    if not is_cycles:
        return {
            "wall_buff":   make_workbench_mat("Wall_Buff_1941",    (0.76, 0.69, 0.56, 1.0), 0.78),
            "stone_trim":  make_workbench_mat("Stone_Trim_Light",  (0.84, 0.81, 0.75, 1.0), 0.68),
            "granite":     make_workbench_mat("Granite_Plinth",    (0.52, 0.51, 0.49, 1.0), 0.75),
            "roof_dark":   make_workbench_mat("Roof_Bitumen_Dark", (0.26, 0.25, 0.24, 1.0), 0.88),
            "canopy_roof": make_workbench_mat("Canopy_Corrugated", (0.34, 0.35, 0.36, 1.0), 0.65),
            "mullion":     make_workbench_mat("Mullion_DarkSteel", (0.16, 0.14, 0.13, 1.0), 0.45, 0.3),
            "bronze":      make_workbench_mat("Bronze_Trim",       (0.24, 0.20, 0.15, 1.0), 0.35, 0.75),
            "glass":       make_glass_mat("Window_Glass", False),
            "brick":       make_workbench_mat("Chimney_Brick",     (0.56, 0.29, 0.22, 1.0), 0.82),
            "plaza":       make_workbench_mat("Ground_Plaza",      (0.46, 0.45, 0.43, 1.0), 0.90),
            "ballast":     make_workbench_mat("Track_Ballast",     (0.32, 0.30, 0.28, 1.0), 0.95),
            "rail_steel":  make_workbench_mat("Rail_Steel",        (0.38, 0.36, 0.35, 1.0), 0.35, 0.85),
            "sleeper":     make_workbench_mat("Wood_Sleeper",      (0.24, 0.18, 0.13, 1.0), 0.88),
            "clock_face":  make_workbench_mat("Clock_Dial_White",  (0.92, 0.90, 0.84, 1.0), 0.50),
        }

    # Round 4+: Full Poly Haven 2K PBR calibrated to 1968/1980 Kodachrome + 1941 authentic finish
    if round_num >= 9:
        return {
            "wall_buff": make_pbr_mat(
                "Wall_Buff_1941_PBR", "washed_stucco", "washed_stucco",
                tint_rgba=(0.24, 0.195, 0.128, 1.0), tint_fac=0.82,
                uv_scale=0.70, roughness_bias=0.10, normal_strength=0.75
            ),
            "stone_trim": make_pbr_mat(
                "Stone_Trim_Terrazzo_PBR", "washed_stucco", "washed_stucco",
                tint_rgba=(0.66, 0.635, 0.58, 1.0), tint_fac=0.78,
                uv_scale=0.65, roughness_bias=-0.04, normal_strength=0.35
            ),
            "granite": make_pbr_mat(
                "Granite_Plinth_PBR", "gray_granite", "gray_granite",
                tint_rgba=(0.30, 0.295, 0.28, 1.0), tint_fac=0.62,
                uv_scale=0.65, roughness_bias=0.06, normal_strength=0.62
            ),
            "roof_dark": make_pbr_mat(
                "Roof_Bitumen_Dark_PBR", "gray_granite", "gray_granite",
                tint_rgba=(0.065, 0.062, 0.060, 1.0), tint_fac=0.84,
                uv_scale=0.40, roughness_bias=0.22, normal_strength=0.60
            ),
            "canopy_roof": make_pbr_mat(
                "Canopy_Corrugated_PBR", "black_slate", "black_slate",
                tint_rgba=(0.15, 0.16, 0.17, 1.0), tint_fac=0.70,
                uv_scale=0.45, roughness_bias=0.10, normal_strength=0.75, metallic=0.14
            ),
            "mullion": make_pbr_mat(
                "Mullion_DarkSteel_PBR", "dark_wood", "dark_wood",
                tint_rgba=(0.048, 0.045, 0.042, 1.0), tint_fac=0.85,
                uv_scale=1.2, roughness_bias=-0.25, normal_strength=0.25, metallic=0.38
            ),
            "bronze": make_pbr_mat(
                "Bronze_Trim_PBR", "oxidized_copper", "oxidized_copper",
                tint_rgba=(0.048, 0.036, 0.025, 1.0), tint_fac=0.88,
                uv_scale=1.0, roughness_bias=-0.32, normal_strength=0.30, metallic=0.84
            ),
            "glass": make_glass_mat("Window_Glass_PBR", True),
            "brick": make_pbr_mat(
                "Chimney_Brick_PBR", "red_brick", "red_brick",
                tint_rgba=(0.26, 0.095, 0.062, 1.0), tint_fac=0.58,
                uv_scale=0.85, roughness_bias=0.10, normal_strength=0.80
            ),
            "plaza": make_pbr_mat(
                "Ground_Plaza_PBR", "washed_stucco", "washed_stucco",
                tint_rgba=(0.19, 0.185, 0.175, 1.0), tint_fac=0.82,
                uv_scale=0.32, roughness_bias=0.22, normal_strength=0.35
            ),
            "ballast": make_pbr_mat(
                "Track_Ballast_PBR", "gray_granite", "gray_granite",
                tint_rgba=(0.12, 0.11, 0.098, 1.0), tint_fac=0.78,
                uv_scale=0.55, roughness_bias=0.25, normal_strength=0.85
            ),
            "rail_steel": make_workbench_mat("Rail_Steel_PBR", (0.24, 0.22, 0.20, 1.0), 0.28, 0.88),
            "sleeper": make_pbr_mat(
                "Wood_Sleeper_PBR", "dark_wood", "dark_wood",
                tint_rgba=(0.11, 0.075, 0.052, 1.0), tint_fac=0.65,
                uv_scale=1.0, roughness_bias=0.12, normal_strength=0.68
            ),
            "clock_face": make_workbench_mat("Clock_Dial_White_PBR", (0.86, 0.82, 0.74, 1.0), 0.42, 0.0),
        }

    if round_num >= 8:
        return {
            "wall_buff": make_pbr_mat(
                "Wall_Buff_1941_PBR", "washed_stucco", "washed_stucco",
                tint_rgba=(0.33, 0.27, 0.185, 1.0), tint_fac=0.70,
                uv_scale=0.65, roughness_bias=0.08, normal_strength=0.70
            ),
            "stone_trim": make_pbr_mat(
                "Stone_Trim_Terrazzo_PBR", "washed_stucco", "washed_stucco",
                tint_rgba=(0.68, 0.65, 0.59, 1.0), tint_fac=0.72,
                uv_scale=0.65, roughness_bias=-0.04, normal_strength=0.35
            ),
            "granite": make_pbr_mat(
                "Granite_Plinth_PBR", "gray_granite", "gray_granite",
                tint_rgba=(0.36, 0.35, 0.33, 1.0), tint_fac=0.52,
                uv_scale=0.60, roughness_bias=0.06, normal_strength=0.62
            ),
            "roof_dark": make_pbr_mat(
                "Roof_Bitumen_Dark_PBR", "gray_granite", "gray_granite",
                tint_rgba=(0.10, 0.095, 0.09, 1.0), tint_fac=0.72,
                uv_scale=0.35, roughness_bias=0.20, normal_strength=0.60
            ),
            "canopy_roof": make_pbr_mat(
                "Canopy_Corrugated_PBR", "black_slate", "black_slate",
                tint_rgba=(0.18, 0.19, 0.20, 1.0), tint_fac=0.62,
                uv_scale=0.45, roughness_bias=0.10, normal_strength=0.75, metallic=0.14
            ),
            "mullion": make_pbr_mat(
                "Mullion_DarkSteel_PBR", "dark_wood", "dark_wood",
                tint_rgba=(0.055, 0.052, 0.048, 1.0), tint_fac=0.82,
                uv_scale=1.2, roughness_bias=-0.25, normal_strength=0.25, metallic=0.38
            ),
            "bronze": make_pbr_mat(
                "Bronze_Trim_PBR", "oxidized_copper", "oxidized_copper",
                tint_rgba=(0.055, 0.042, 0.030, 1.0), tint_fac=0.85,
                uv_scale=1.0, roughness_bias=-0.32, normal_strength=0.30, metallic=0.82
            ),
            "glass": make_glass_mat("Window_Glass_PBR", True),
            "brick": make_pbr_mat(
                "Chimney_Brick_PBR", "red_brick", "red_brick",
                tint_rgba=(0.34, 0.14, 0.095, 1.0), tint_fac=0.48,
                uv_scale=0.80, roughness_bias=0.10, normal_strength=0.78
            ),
            "plaza": make_pbr_mat(
                "Ground_Plaza_PBR", "gray_granite", "gray_granite",
                tint_rgba=(0.25, 0.24, 0.225, 1.0), tint_fac=0.62,
                uv_scale=0.20, roughness_bias=0.18, normal_strength=0.42
            ),
            "ballast": make_pbr_mat(
                "Track_Ballast_PBR", "gray_granite", "gray_granite",
                tint_rgba=(0.14, 0.13, 0.115, 1.0), tint_fac=0.72,
                uv_scale=0.50, roughness_bias=0.25, normal_strength=0.85
            ),
            "rail_steel": make_workbench_mat("Rail_Steel_PBR", (0.24, 0.22, 0.20, 1.0), 0.28, 0.88),
            "sleeper": make_pbr_mat(
                "Wood_Sleeper_PBR", "dark_wood", "dark_wood",
                tint_rgba=(0.12, 0.085, 0.06, 1.0), tint_fac=0.60,
                uv_scale=1.0, roughness_bias=0.12, normal_strength=0.68
            ),
            "clock_face": make_workbench_mat("Clock_Dial_White_PBR", (0.84, 0.80, 0.72, 1.0), 0.42, 0.0),
        }

    return {
        "wall_buff": make_pbr_mat(
            "Wall_Buff_1941_PBR", "washed_stucco", "washed_stucco",
            tint_rgba=(0.56, 0.45, 0.31, 1.0), tint_fac=0.58,
            uv_scale=0.55, roughness_bias=0.06, normal_strength=0.55
        ),
        "stone_trim": make_pbr_mat(
            "Stone_Trim_Terrazzo_PBR", "washed_stucco", "washed_stucco",
            tint_rgba=(0.72, 0.68, 0.60, 1.0), tint_fac=0.65,
            uv_scale=0.65, roughness_bias=-0.04, normal_strength=0.35
        ),
        "granite": make_pbr_mat(
            "Granite_Plinth_PBR", "gray_granite", "gray_granite",
            tint_rgba=(0.42, 0.41, 0.39, 1.0), tint_fac=0.45,
            uv_scale=0.60, roughness_bias=0.05, normal_strength=0.60
        ),
        "roof_dark": make_pbr_mat(
            "Roof_Bitumen_Dark_PBR", "gray_granite", "gray_granite",
            tint_rgba=(0.19, 0.175, 0.16, 1.0), tint_fac=0.58,
            uv_scale=0.35, roughness_bias=0.16, normal_strength=0.55
        ),
        "canopy_roof": make_pbr_mat(
            "Canopy_Corrugated_PBR", "black_slate", "black_slate",
            tint_rgba=(0.24, 0.25, 0.26, 1.0), tint_fac=0.55,
            uv_scale=0.45, roughness_bias=0.08, normal_strength=0.70, metallic=0.12
        ),
        "mullion": make_pbr_mat(
            "Mullion_DarkSteel_PBR", "dark_wood", "dark_wood",
            tint_rgba=(0.07, 0.065, 0.06, 1.0), tint_fac=0.78,
            uv_scale=1.2, roughness_bias=-0.25, normal_strength=0.25, metallic=0.35
        ),
        "bronze": make_pbr_mat(
            "Bronze_Trim_PBR", "oxidized_copper", "oxidized_copper",
            tint_rgba=(0.14, 0.11, 0.08, 1.0), tint_fac=0.78,
            uv_scale=1.0, roughness_bias=-0.30, normal_strength=0.30, metallic=0.78
        ),
        "glass": make_glass_mat("Window_Glass_PBR", True),
        "brick": make_pbr_mat(
            "Chimney_Brick_PBR", "red_brick", "red_brick",
            tint_rgba=(0.40, 0.18, 0.12, 1.0), tint_fac=0.42,
            uv_scale=0.80, roughness_bias=0.08, normal_strength=0.75
        ),
        "plaza": make_pbr_mat(
            "Ground_Plaza_PBR", "gray_granite", "gray_granite",
            tint_rgba=(0.30, 0.29, 0.27, 1.0), tint_fac=0.55,
            uv_scale=0.20, roughness_bias=0.15, normal_strength=0.40
        ),
        "ballast": make_pbr_mat(
            "Track_Ballast_PBR", "gray_granite", "gray_granite",
            tint_rgba=(0.18, 0.16, 0.14, 1.0), tint_fac=0.68,
            uv_scale=0.50, roughness_bias=0.25, normal_strength=0.85
        ),
        "rail_steel": make_workbench_mat("Rail_Steel_PBR", (0.28, 0.26, 0.24, 1.0), 0.30, 0.88),
        "sleeper": make_pbr_mat(
            "Wood_Sleeper_PBR", "dark_wood", "dark_wood",
            tint_rgba=(0.14, 0.10, 0.07, 1.0), tint_fac=0.55,
            uv_scale=1.0, roughness_bias=0.10, normal_strength=0.65
        ),
        "clock_face": make_workbench_mat("Clock_Dial_White_PBR", (0.86, 0.83, 0.76, 1.0), 0.42, 0.0),
    }


# ---------------------------------------------------------------------------
# Builders
# ---------------------------------------------------------------------------
def build_ground_and_tracks(mats, round_num):
    col = "Site_Ground"
    bm_plaza = bmesh.new()
    # South station plaza + surrounding ground apron (extended in R7+ so horizon edge never shows!)
    if round_num >= 7:
        add_box_bounds(bm_plaza, -165.0, 175.0, -185.0, 75.0, -0.40, 0.0)
    else:
        add_box_bounds(bm_plaza, -95.0, 105.0, -75.0, 48.0, -0.40, 0.0)
    finalize_bmesh(bm_plaza, "Ground_StationPlaza", mats["plaza"], col, uv_scale=0.15)

    if round_num >= 7:
        # Authentic 1941 front pedestrian apron & porte-cochere driveway granite curbs
        bm_curb = bmesh.new()
        # Raised front sidewalk apron hugging the station facade & wings
        add_box_bounds(bm_curb, -49.0, +63.0, -14.2, -10.6, 0.0, 0.08)
        # Porte-cochere drive-through granite drop-off island curb (outer edge at Y=-23.2)
        add_rounded_front_slab(bm_curb, CAN_X0 - 1.2, CAN_X1 + 1.2, CAN_Y0 - 0.9, CAN_Y1, 0.0, 0.06, r_front=2.1, segs=12)
        finalize_bmesh(bm_curb, "Ground_Plaza_ApronCurb", mats["granite"], col, uv_scale=0.25)

    # North Platform 1 Concrete Deck (raised 0.95 m above tracks)
    bm_plat = bmesh.new()
    add_box_bounds(bm_plat, PLAT_X0, PLAT_X1, PLAT_Y0, PLAT_Y1, 0.0, PLAT_Z)
    finalize_bmesh(bm_plat, "North_Platform1_Deck", mats["granite"], col, uv_scale=0.25)

    # Platform 1 Coping Edge (light stone trim along North edge)
    bm_cope = bmesh.new()
    add_box_bounds(bm_cope, PLAT_X0, PLAT_X1, PLAT_Y1 - 0.55, PLAT_Y1 + 0.08, PLAT_Z - 0.12, PLAT_Z + 0.03)
    finalize_bmesh(bm_cope, "North_Platform1_Coping", mats["stone_trim"], col, uv_scale=0.5)

    # Crushed-stone ballast strip North of Platform 1
    bm_bal = bmesh.new()
    if round_num >= 7:
        # Wide ballast bed + raised track ballast shoulders for twin 1067 mm Cape-gauge tracks
        add_box_bounds(bm_bal, -95.0, 105.0, PLAT_Y1, PLAT_Y1 + 12.0, 0.0, 0.12)
        for ty in (PLAT_Y1 + 2.25, PLAT_Y1 + 6.45):
            add_box_bounds(bm_bal, -95.0, 105.0, ty - 1.45, ty + 1.45, 0.12, 0.20)
    else:
        add_box_bounds(bm_bal, -75.0, 85.0, PLAT_Y1, PLAT_Y1 + 10.5, 0.0, 0.16)
    finalize_bmesh(bm_bal, "North_Track_Ballast", mats["ballast"], col, uv_scale=0.35)

    if round_num >= 3:
        # 2 authentic 1067 mm Cape-gauge railway tracks + wooden sleepers
        bm_slp = bmesh.new()
        bm_rail = bmesh.new()
        track_ys = [PLAT_Y1 + 2.25, PLAT_Y1 + 6.45]
        x_start = -92.0 if round_num >= 7 else -70.0
        x_end = 102.0 if round_num >= 7 else 82.0
        pitch = 0.72 if round_num >= 7 else 1.0
        z_slp0 = 0.18 if round_num >= 7 else 0.14
        z_slp1 = 0.28 if round_num >= 7 else 0.24
        for ty in track_ys:
            sx = x_start
            while sx <= x_end:
                add_box_bounds(bm_slp, sx - 0.10, sx + 0.10, ty - 1.05, ty + 1.05, z_slp0, z_slp1)
                sx += pitch
            for off in (-0.5335, +0.5335):
                # Rail foot + rail head
                if round_num >= 7:
                    add_box_bounds(bm_rail, x_start - 2.0, x_end + 2.0, ty + off - 0.055, ty + off + 0.055, z_slp1, z_slp1 + 0.03)
                    add_box_bounds(bm_rail, x_start - 2.0, x_end + 2.0, ty + off - 0.032, ty + off + 0.032, z_slp1 + 0.03, z_slp1 + 0.13)
                else:
                    add_box_bounds(bm_rail, -72.0, 82.0, ty + off - 0.035, ty + off + 0.035, 0.24, 0.36)
        finalize_bmesh(bm_slp, "North_Track_Sleepers", mats["sleeper"], col, uv_scale=0.8)
        finalize_bmesh(bm_rail, "North_Track_Rails", mats["rail_steel"], col, uv_scale=1.0)


def build_block_roof_and_parapet(bm_wall, bm_trim, bm_roof, x0, x1, y0, y1, z_roof, z_para, z_cope,
                                 round_num=1, pt=0.45, skip_west=False, skip_east=False):
    """Build recessed flat bitumen roof deck + raised perimeter parapet walls + coping."""
    # Recessed flat roof deck (strictly inside WALL_T so zero z-fighting with perimeter walls!)
    inset = max(pt, WALL_T) + 0.02
    add_box_bounds(bm_roof, x0 + inset, x1 - inset, y0 + inset, y1 - inset, z_roof - 0.28, z_roof - 0.02)
    # 4 perimeter parapet walls starting flush at z_roof (zero coplanar overlap with walls below!)
    add_box_bounds(bm_wall, x0, x1, y0, y0 + pt, z_roof, z_para)
    add_box_bounds(bm_wall, x0, x1, y1 - pt, y1, z_roof, z_para)
    if not skip_west:
        add_box_bounds(bm_wall, x0, x0 + pt, y0 + pt, y1 - pt, z_roof, z_para)
    if not skip_east:
        add_box_bounds(bm_wall, x1 - pt, x1, y0 + pt, y1 - pt, z_roof, z_para)
    # Stone parapet coping cap (slightly overhanging exterior sides only, trimmed at abutting junctions)
    ov = 0.12 if round_num >= 3 else 0.06
    ov_w = 0.0 if skip_west else ov
    ov_e = 0.0 if skip_east else ov
    add_box_bounds(bm_trim, x0 - ov_w, x1 + ov_e, y0 - ov, y0 + pt + ov * 0.6, z_para, z_cope)
    add_box_bounds(bm_trim, x0 - ov_w, x1 + ov_e, y1 - pt - ov * 0.6, y1 + ov, z_para, z_cope)
    if not skip_west:
        add_box_bounds(bm_trim, x0 - ov, x0 + pt + ov * 0.6, y0 + pt + ov * 0.6, y1 - pt - ov * 0.6, z_para, z_cope)
    if not skip_east:
        add_box_bounds(bm_trim, x1 - pt - ov * 0.6, x1 + ov, y0 + pt + ov * 0.6, y1 - pt - ov * 0.6, z_para, z_cope)
    if round_num >= 3:
        # Crisp projecting modernist cornice molding band (hollow perimeter strips, trimmed at abutting junctions!)
        cm = 0.24
        cm_w = 0.0 if skip_west else cm
        cm_e = 0.0 if skip_east else cm
        add_box_bounds(bm_trim, x0 - cm_w, x1 + cm_e, y0 - cm, y0 - 0.005, z_para - 0.24, z_para)
        add_box_bounds(bm_trim, x0 - cm_w, x1 + cm_e, y1 + 0.005, y1 + cm, z_para - 0.24, z_para)
        if not skip_west:
            add_box_bounds(bm_trim, x0 - cm, x0 - 0.005, y0 - 0.005, y1 + 0.005, z_para - 0.24, z_para)
        if not skip_east:
            add_box_bounds(bm_trim, x1 + 0.005, x1 + cm, y0 - 0.005, y1 + 0.005, z_para - 0.24, z_para)


def build_art_deco_diamond_panel(bm_trim, bm_dark, cx, y_face, z_bot, z_top, round_num):
    """
    Build the iconic 1941 Third-Gen Taipei Station stepped-diamond / chevron vertical
    decorative lattice relief panel flanking the central 5-bay window bank
    (clearly visible in 01_blueprint, 02_1948, 04_1941_sw_oblique, 12_1980_zoom).
    """
    w_outer = 2.20
    h_tot = z_top - z_bot
    # Deep recessed dark backing cavity (rich oblique shadows)
    add_box_bounds(bm_dark, cx - w_outer * 0.46, cx + w_outer * 0.46,
                   y_face - 0.04, y_face + 0.16, z_bot + 0.10, z_top - 0.10)
    if round_num >= 6:
        # Subtle recessed stone frame surround + fine dark horizontal ventilation louver slats
        ft = 0.12
        add_box_bounds(bm_trim, cx - w_outer * 0.52, cx - w_outer * 0.46, y_face - 0.16, y_face + 0.04, z_bot, z_top)
        add_box_bounds(bm_trim, cx + w_outer * 0.46, cx + w_outer * 0.52, y_face - 0.16, y_face + 0.04, z_bot, z_top)
        add_box_bounds(bm_trim, cx - w_outer * 0.52, cx + w_outer * 0.52, y_face - 0.16, y_face + 0.04, z_bot, z_bot + ft)
        add_box_bounds(bm_trim, cx - w_outer * 0.52, cx + w_outer * 0.52, y_face - 0.16, y_face + 0.04, z_top - ft, z_top)
        n_louvers = 16
        for k in range(1, n_louvers):
            lz = z_bot + 0.12 + (h_tot - 0.24) * (k / n_louvers)
            add_box_bounds(bm_dark, cx - w_outer * 0.44, cx + w_outer * 0.44,
                           y_face - 0.10, y_face - 0.02, lz - 0.025, lz + 0.025)

    # Stepped outer stone surround (3 nested chevron/diamond tiers)
    n_diamonds = 3
    dh = (h_tot - 0.36) / n_diamonds
    proj = 0.26 if round_num >= 6 else 0.20
    for i in range(n_diamonds):
        dz_mid = z_bot + 0.18 + (i + 0.5) * dh
        steps = [
            (0.00, 0.92, 0.24),
            (0.24, 0.70, 0.22),
            (0.46, 0.44, 0.20),
            (0.66, 0.22, 0.16),
        ]
        for off_frac, width_frac, bar_h in steps:
            for sgn in (-1, +1) if off_frac > 0 else (0,):
                z_bar = dz_mid + sgn * off_frac * (dh * 0.48)
                bw = w_outer * width_frac
                add_box_bounds(bm_trim, cx - bw * 0.5, cx + bw * 0.5,
                               y_face - proj, y_face + 0.04,
                               z_bar - bar_h * 0.42, z_bar + bar_h * 0.42)
        if round_num >= 3:
            # Central vertical spine & inner diamond relief accent
            add_box_bounds(bm_trim, cx - 0.11, cx + 0.11, y_face - (proj + 0.04), y_face + 0.02,
                           dz_mid - dh * 0.42, dz_mid + dh * 0.42)


def build_central_concourse(mats, round_num):
    col = "Central_Concourse"
    bm_wall = bmesh.new()
    bm_trim = bmesh.new()
    bm_gran = bmesh.new()
    bm_roof = bmesh.new()
    bm_frm = bmesh.new()
    bm_gls = bmesh.new()
    bm_brz = bmesh.new()
    bm_clk = bmesh.new()

    if round_num == 1:
        # Clean Round 1 massing block + parapet + skylight monitor + 6 vertical fin indicators
        add_box_bounds(bm_gran, CH_X0 - 0.12, CH_X1 + 0.12, CH_Y0 - 0.12, CH_Y1 + 0.12, 0.0, PLINTH_H)
        add_box_bounds(bm_wall, CH_X0, CH_X1, CH_Y0, CH_Y1, PLINTH_H, CH_Z_ROOF)
        build_block_roof_and_parapet(bm_wall, bm_trim, bm_roof, CH_X0, CH_X1, CH_Y0, CH_Y1,
                                     CH_Z_ROOF, CH_Z_PARAPET, CH_Z_COPING, round_num=1)
        # Central skylight monitor massing on flat roof
        add_box_bounds(bm_wall, -8.2, +8.2, -6.5, +7.5, CH_Z_ROOF, CH_Z_ROOF + 1.15)
        add_box_bounds(bm_roof, -8.4, +8.4, -6.7, +7.7, CH_Z_ROOF + 1.15, CH_Z_ROOF + 1.35)
        # 6 iconic central vertical fin massing ribs
        for i in range(6):
            fx = -7.5 + i * 3.0
            add_box_bounds(bm_trim, fx - 0.24, fx + 0.24, CH_Y0 - 0.55, CH_Y0 + 0.05, 6.80, 13.50)
        # Flanking diamond relief placeholder zones
        for sx in (-10.8, +10.8):
            add_box_bounds(bm_trim, sx - 1.0, sx + 1.0, CH_Y0 - 0.18, CH_Y0 + 0.02, 7.60, 12.90)
    else:
        # Round 2+: True punched walls on ALL 4 sides of Central Concourse
        # Granite plinth on South (flanking piers only, NOT blocking entrance doors!) & North
        add_box_bounds(bm_gran, CH_X0 - 0.12, -10.0, CH_Y0 - 0.14, CH_Y0 - 0.005, 0.0, PLINTH_H)
        add_box_bounds(bm_gran, +10.0, CH_X1 + 0.12, CH_Y0 - 0.14, CH_Y0 - 0.005, 0.0, PLINTH_H)
        for i in range(6):
            px = -10.0 + i * 4.0
            add_box_bounds(bm_gran, px - 0.34, px + 0.34, CH_Y0 - 0.14, CH_Y0 - 0.005, 0.0, PLINTH_H)
        add_box_bounds(bm_gran, CH_X0 - 0.12, -10.5, CH_Y1 + 0.005, CH_Y1 + 0.14, 0.0, PLAT_Z + 0.35)
        add_box_bounds(bm_gran, +10.5, CH_X1 + 0.12, CH_Y1 + 0.005, CH_Y1 + 0.14, 0.0, PLAT_Z + 0.35)

        # Interior dark backing box (prevents any light leak through open windows)
        add_box_bounds(bm_frm, CH_X0 + 1.2, CH_X1 - 1.2, CH_Y0 + 1.2, CH_Y1 - 1.2, 0.2, CH_Z_ROOF - 0.3)

        # --- SOUTH FRONT WALL (Y = CH_Y0 = -13.5, normal = -Y) ---
        south_ops = []
        # 5 grand tall vertical clerestory windows above porte-cochere
        for i in range(5):
            wx0 = -7.5 + i * 3.0 + 0.26
            wx1 = -7.5 + (i + 1) * 3.0 - 0.26
            south_ops.append((wx0, wx1, 7.00, 13.30, 2, 5, False))
        # 5 grand entrance portal bays under porte-cochere
        for i in range(5):
            dx0 = -10.0 + i * 4.0 + 0.35
            dx1 = -10.0 + (i + 1) * 4.0 - 0.35
            south_ops.append((dx0, dx1, 0.25, 4.75, 3, 2, True))
        add_punched_wall_y(bm_wall, bm_frm, bm_gls, CH_X0, CH_X1, CH_Y0, 0.0, CH_Z_ROOF,
                           normal_y=-1.0, openings=south_ops, recess=0.28, add_mullions=True)

        # 6 bold projecting vertical stone/terrazzo fins framing the 5-bay window bank
        for i in range(6):
            fx = -7.5 + i * 3.0
            add_box_bounds(bm_trim, fx - 0.26, fx + 0.26, CH_Y0 - 0.66, CH_Y0 - 0.005, 6.80, 13.55)
            if round_num >= 6:
                # Stepped Art Deco center flute rib + subtle capital/corbel blocks
                add_box_bounds(bm_trim, fx - 0.13, fx + 0.13, CH_Y0 - 0.80, CH_Y0 - 0.66, 7.05, 13.30)
                add_box_bounds(bm_trim, fx - 0.30, fx + 0.30, CH_Y0 - 0.74, CH_Y0 - 0.005, 13.32, 13.68)
                add_box_bounds(bm_trim, fx - 0.30, fx + 0.30, CH_Y0 - 0.74, CH_Y0 - 0.005, 6.72, 7.04)
        # Continuous lintel & sill framing the 5-bay window bank
        add_box_bounds(bm_trim, -7.88, +7.88, CH_Y0 - 0.58, CH_Y0 - 0.005, 13.32, 13.74)
        add_box_bounds(bm_trim, -7.88, +7.88, CH_Y0 - 0.58, CH_Y0 - 0.005, 6.66, 7.02)

        # Flanking Art Deco stepped-diamond decorative lattice panels (left & right of 5-bay bank)
        build_art_deco_diamond_panel(bm_trim, bm_frm, -10.9, CH_Y0, 7.55, 13.05, round_num)
        build_art_deco_diamond_panel(bm_trim, bm_frm, +10.9, CH_Y0, 7.55, 13.05, round_num)

        # --- NORTH REAR WALL (Y = CH_Y1 = +14.5, normal = +Y) ---
        north_ops = []
        # 5 tall upper concourse clerestory windows
        for i in range(5):
            wx0 = -7.5 + i * 3.0 + 0.28
            wx1 = -7.5 + (i + 1) * 3.0 - 0.28
            north_ops.append((wx0, wx1, 7.40, 13.20, 2, 4, False))
        # 5 wide ground-level ticket-gate / platform exit portals opening onto Platform 1
        for i in range(5):
            dx0 = -10.5 + i * 4.2 + 0.35
            dx1 = -10.5 + (i + 1) * 4.2 - 0.35
            north_ops.append((dx0, dx1, PLAT_Z, 4.65, 3, 2, True))
        add_punched_wall_y(bm_wall, bm_frm, bm_gls, CH_X0, CH_X1, CH_Y1, 0.0, CH_Z_ROOF,
                           normal_y=+1.0, openings=north_ops, recess=0.26, add_mullions=True)
        # Rear vertical fins (subtler than South front)
        for i in range(6):
            fx = -7.5 + i * 3.0
            add_box_bounds(bm_trim, fx - 0.20, fx + 0.20, CH_Y1 - 0.05, CH_Y1 + 0.35, 7.25, 13.38)

        # --- EAST & WEST UPPER SIDEWALLS OF CENTRAL HALL (above 2F wings) ---
        # Clearly visible in 04_1941_sw_oblique & 12_1980_zoom: 4 tall clerestory windows per side
        side_ops = []
        for wy in (-8.4, -2.8, +2.8, +8.4):
            side_ops.append((wy - 1.55, wy + 1.55, 11.15, 14.15, 2, 3, False))
        add_punched_wall_x(bm_wall, bm_frm, bm_gls, CH_X0, CH_Y0, CH_Y1, 0.0, CH_Z_ROOF,
                           normal_x=-1.0, openings=side_ops, recess=0.24, add_mullions=True)
        add_punched_wall_x(bm_wall, bm_frm, bm_gls, CH_X1, CH_Y0, CH_Y1, 0.0, CH_Z_ROOF,
                           normal_x=+1.0, openings=side_ops, recess=0.24, add_mullions=True)

        # Roof deck & parapet
        build_block_roof_and_parapet(bm_wall, bm_trim, bm_roof, CH_X0, CH_X1, CH_Y0, CH_Y1,
                                     CH_Z_ROOF, CH_Z_PARAPET, CH_Z_COPING, round_num=round_num)

        # Central Concourse Roof Monitor / Glazed Skylight (low-profile modernist with coping trim)
        mx0, mx1, my0, my1 = -8.4, +8.4, -6.2, +7.2
        mz0, mz1 = CH_Z_ROOF - 0.02, CH_Z_ROOF + 1.32
        add_box_bounds(bm_wall, mx0, mx1, my0, my1, mz0, mz0 + 0.38)
        add_box_bounds(bm_gls, mx0 + 0.14, mx1 - 0.14, my0 + 0.14, my1 - 0.14, mz0 + 0.38, mz1 - 0.18)
        if round_num >= 3:
            # Crisp pale stone monitor roof fascia/coping rim & stacked dark roof lid (zero Z-overlap)
            add_box_bounds(bm_trim, mx0 - 0.26, mx1 + 0.26, my0 - 0.26, my1 + 0.26, mz1 - 0.18, mz1 - 0.02)
            add_box_bounds(bm_roof, mx0 - 0.16, mx1 + 0.16, my0 - 0.16, my1 + 0.16, mz1 - 0.02, mz1 + 0.08)
            add_box_bounds(bm_trim, mx0 + 0.8, mx1 - 0.8, -0.35, +1.35, mz1 + 0.08, mz1 + 0.34)
        else:
            add_box_bounds(bm_roof, mx0 - 0.18, mx1 + 0.18, my0 - 0.18, my1 + 0.18, mz1 - 0.16, mz1 + 0.06)
        if round_num >= 3:
            # Monitor vertical mullion ribs
            for mx in [mx0 + (mx1 - mx0) * k / 8.0 for k in range(9)]:
                add_box_bounds(bm_frm, mx - 0.06, mx + 0.06, my0 - 0.02, my0 + 0.14, mz0 + 0.34, mz1 - 0.18)
                add_box_bounds(bm_frm, mx - 0.06, mx + 0.06, my1 - 0.14, my1 + 0.02, mz0 + 0.34, mz1 - 0.18)
            for my in [my0 + (my1 - my0) * k / 6.0 for k in range(7)]:
                add_box_bounds(bm_frm, mx0 - 0.02, mx0 + 0.14, my - 0.06, my + 0.06, mz0 + 0.34, mz1 - 0.18)
                add_box_bounds(bm_frm, mx1 - 0.14, mx1 + 0.02, my - 0.06, my + 0.06, mz0 + 0.34, mz1 - 0.18)
            if round_num >= 7:
                # Skylight ridge glazing bars & horizontal louver slats on monitor + 4 cylindrical roof vent cowls
                for gx in [mx0 + 0.9 + (mx1 - mx0 - 1.8) * k / 10.0 for k in range(11)]:
                    add_box_bounds(bm_frm, gx - 0.04, gx + 0.04, -0.40, +1.40, mz1 + 0.08, mz1 + 0.38)
                for vz in (mz0 + 0.65, mz0 + 0.92):
                    add_box_bounds(bm_frm, mx0 + 0.04, mx1 - 0.04, my0 - 0.02, my0 + 0.12, vz - 0.02, vz + 0.02)
                    add_box_bounds(bm_frm, mx0 + 0.04, mx1 - 0.04, my1 - 0.12, my1 + 0.02, vz - 0.02, vz + 0.02)
                for (vx, vy) in [(-11.2, -9.5), (+11.2, -9.5), (-11.2, +10.2), (+11.2, +10.2)]:
                    add_cylinder_to_bm(bm_frm, (vx, vy, CH_Z_ROOF - 0.02), (vx, vy, CH_Z_ROOF + 0.58), 0.26, 0.24, 12)
                    add_cylinder_to_bm(bm_trim, (vx, vy, CH_Z_ROOF + 0.55), (vx, vy, CH_Z_ROOF + 0.72), 0.44, 0.16, 12)

        if round_num >= 3:
            # Iconic 1941 Circular Station Clock Medallion (NO post-war neon signs!)
            clk_z = 14.82
            clk_y = CH_Y0 - 0.12
            if round_num >= 6:
                # High-contrast stepped circular stone backing + proud patinated bronze bezel ring
                add_cylinder_to_bm(bm_trim, (0.0, CH_Y0 - 0.005, clk_z), (0.0, clk_y - 0.06, clk_z), 1.32, 1.26, 32)
                # Hollow-feeling proud bronze bezel (outer rim projects further than recessed cream dial!)
                add_cylinder_to_bm(bm_brz, (0.0, clk_y - 0.04, clk_z), (0.0, clk_y - 0.22, clk_z), 1.20, 1.16, 32)
                # Recessed cream dial face sitting inside bronze ring + proud bronze rim collar
                add_cylinder_to_bm(bm_clk, (0.0, clk_y - 0.16, clk_z), (0.0, clk_y - 0.24, clk_z), 0.90, 0.90, 32)
                # Outer bronze bezel lip ring built from 24 segments around r=0.90..1.16 so dial is truly recessed
                n_seg = 24
                for s in range(n_seg):
                    a0 = 2.0 * math.pi * s / n_seg
                    a1 = 2.0 * math.pi * (s + 1) / n_seg
                    am = 0.5 * (a0 + a1)
                    rm = 1.03
                    add_cylinder_to_bm(
                        bm_brz,
                        (math.cos(a0) * rm, clk_y - 0.26, clk_z + math.sin(a0) * rm),
                        (math.cos(a1) * rm, clk_y - 0.26, clk_z + math.sin(a1) * rm),
                        0.13, 0.13, 8
                    )
                # Bold 12 bronze hour tick marks (stronger at 12/3/6/9)
                for h in range(12):
                    ang = math.radians(h * 30.0)
                    is_card = (h % 3 == 0)
                    r_in = 0.62 if is_card else 0.70
                    r_out = 0.84
                    p0 = (math.sin(ang) * r_in, clk_y - 0.27, clk_z + math.cos(ang) * r_in)
                    p1 = (math.sin(ang) * r_out, clk_y - 0.27, clk_z + math.cos(ang) * r_out)
                    rad = 0.052 if is_card else 0.036
                    add_cylinder_to_bm(bm_brz, p0, p1, rad, rad, 8)
                # Bold 10:10 bronze hands + center boss
                add_cylinder_to_bm(bm_brz, (0.0, clk_y - 0.28, clk_z), (-0.46, clk_y - 0.28, clk_z + 0.30), 0.068, 0.036, 8)
                add_cylinder_to_bm(bm_brz, (0.0, clk_y - 0.30, clk_z), (+0.56, clk_y - 0.30, clk_z + 0.52), 0.055, 0.028, 8)
                add_cylinder_to_bm(bm_brz, (0.0, clk_y - 0.22, clk_z), (0.0, clk_y - 0.34, clk_z), 0.11, 0.08, 12)
            else:
                add_cylinder_to_bm(bm_trim, (0.0, CH_Y0 + 0.04, clk_z), (0.0, clk_y - 0.04, clk_z), 1.24, 1.20, 28)
                add_cylinder_to_bm(bm_brz, (0.0, clk_y + 0.02, clk_z), (0.0, clk_y - 0.15, clk_z), 1.12, 1.12, 28)
                add_cylinder_to_bm(bm_clk, (0.0, clk_y - 0.04, clk_z), (0.0, clk_y - 0.17, clk_z), 0.94, 0.94, 28)
                for h in range(12):
                    ang = math.radians(h * 30.0)
                    tx = math.sin(ang) * 0.76
                    tz = clk_z + math.cos(ang) * 0.76
                    add_box_bounds(bm_brz, tx - 0.035, tx + 0.035, clk_y - 0.22, clk_y - 0.16, tz - 0.035, tz + 0.035)
                add_cylinder_to_bm(bm_brz, (0.0, clk_y - 0.20, clk_z), (-0.40, clk_y - 0.20, clk_z + 0.26), 0.045, 0.025, 8)
                add_cylinder_to_bm(bm_brz, (0.0, clk_y - 0.21, clk_z), (+0.50, clk_y - 0.21, clk_z + 0.46), 0.038, 0.020, 8)
                add_cylinder_to_bm(bm_brz, (0.0, clk_y - 0.17, clk_z), (0.0, clk_y - 0.24, clk_z), 0.09, 0.07, 12)

            # Central Flagpole on South Parapet (authentic 1938 blueprint & 1948 photo)
            add_box_bounds(bm_trim, -0.72, +0.72, CH_Y0 + 0.04, CH_Y0 + 1.24, CH_Z_COPING, CH_Z_COPING + 0.22)
            add_box_bounds(bm_trim, -0.48, +0.48, CH_Y0 + 0.16, CH_Y0 + 1.08, CH_Z_COPING + 0.22, CH_Z_COPING + 0.52)
            add_cylinder_to_bm(bm_brz, (0.0, CH_Y0 + 0.58, CH_Z_COPING + 0.50),
                               (0.0, CH_Y0 + 0.58, CH_Z_COPING + 5.60), 0.095, 0.042, 12)
            add_cylinder_to_bm(bm_brz, (0.0, CH_Y0 + 0.58, CH_Z_COPING + 5.58),
                               (0.0, CH_Y0 + 0.58, CH_Z_COPING + 5.82), 0.13, 0.03, 12)

            # Stepped granite entrance stairs apron under porte-cochere (3 clean risers + cheek curbs)
            add_box_bounds(bm_gran, -11.2, +11.2, CH_Y0 - 1.15, CH_Y0 - 0.005, 0.0, 0.28)
            add_box_bounds(bm_gran, -11.6, +11.6, CH_Y0 - 1.65, CH_Y0 - 1.15, 0.0, 0.19)
            add_box_bounds(bm_gran, -12.0, +12.0, CH_Y0 - 2.15, CH_Y0 - 1.65, 0.0, 0.10)
            if round_num >= 6:
                # Subtle granite cheek walls flanking the main entry steps
                add_box_bounds(bm_gran, -12.25, -11.65, CH_Y0 - 2.15, CH_Y0 - 0.005, 0.0, 0.42)
                add_box_bounds(bm_gran, +11.65, +12.25, CH_Y0 - 2.15, CH_Y0 - 0.005, 0.0, 0.42)

            # Continuous horizontal stone stringcourses on East & West upper concourse walls
            add_box_bounds(bm_trim, CH_X0 - 0.18, CH_X0 - 0.005, CH_Y0, CH_Y1, 10.95, 11.18)
            add_box_bounds(bm_trim, CH_X0 - 0.18, CH_X0 - 0.005, CH_Y0, CH_Y1, 14.12, 14.34)
            add_box_bounds(bm_trim, CH_X1 + 0.005, CH_X1 + 0.18, CH_Y0, CH_Y1, 10.95, 11.18)
            add_box_bounds(bm_trim, CH_X1 + 0.005, CH_X1 + 0.18, CH_Y0, CH_Y1, 14.12, 14.34)

    finalize_bmesh(bm_wall, "CentralHall_Walls", mats["wall_buff"], col)
    finalize_bmesh(bm_trim, "CentralHall_StoneTrim", mats["stone_trim"], col)
    finalize_bmesh(bm_gran, "CentralHall_GranitePlinth", mats["granite"], col)
    finalize_bmesh(bm_roof, "CentralHall_RoofDeck", mats["roof_dark"], col)
    finalize_bmesh(bm_frm, "CentralHall_Mullions", mats["mullion"], col)
    finalize_bmesh(bm_gls, "CentralHall_Glass", mats["glass"], col)
    finalize_bmesh(bm_brz, "CentralHall_BronzeClockFlag", mats["bronze"], col)
    finalize_bmesh(bm_clk, "CentralHall_ClockDial", mats["clock_face"], col)


def build_porte_cochere_canopy(mats, round_num):
    """Build the iconic wide flat cantilevered South entrance canopy (車寄大門雨庇)."""
    col = "South_Canopy"
    bm_trim = bmesh.new()
    bm_gran = bmesh.new()
    bm_roof = bmesh.new()
    bm_dark = bmesh.new()
    bm_lgt = bmesh.new()

    if round_num >= 6:
        # Streamline Moderne rounded outer corners (matching 04_1941_sw_oblique & 12_1980_zoom!)
        r_can = 1.65
        add_rounded_front_slab(bm_trim, CAN_X0, CAN_X1, CAN_Y0, CAN_Y1, CAN_Z_SOFFIT, CAN_Z_TOP, r_front=r_can, segs=12)
        # Side return extensions seamlessly meeting W2/E2 (Y = -11.8)
        add_box_bounds(bm_trim, CAN_X0, CH_X0, CAN_Y1, W2_Y0, CAN_Z_SOFFIT, CAN_Z_TOP)
        add_box_bounds(bm_trim, CH_X1, CAN_X1, CAN_Y1, E2_Y0, CAN_Z_SOFFIT, CAN_Z_TOP)
        # Recessed dark bitumen canopy roof deck on top (rounded front corners matching slab)
        add_rounded_front_slab(bm_roof, CAN_X0 + 0.36, CAN_X1 - 0.36, CAN_Y0 + 0.36, CAN_Y1 - 0.02,
                               CAN_Z_TOP, CAN_Z_TOP + 0.10, r_front=r_can - 0.34, segs=12)
        # Perimeter coping lip + crisp Streamline Moderne horizontal fascia ribs & shadow reveal groove
        ov = 0.16
        add_rounded_front_ring(bm_trim, CAN_X0 - ov, CAN_X1 + ov, CAN_Y0 - ov, W2_Y0,
                               CAN_Z_TOP, CAN_Z_COPING, thickness=0.48, r_front=r_can + ov, segs=12)
        # Upper & lower horizontal fascia ribs framing a crisp dark shadow reveal groove
        add_rounded_front_ring(bm_trim, CAN_X0 - 0.12, CAN_X1 + 0.12, CAN_Y0 - 0.12, CAN_Y1,
                               CAN_Z_SOFFIT + 0.44, CAN_Z_SOFFIT + 0.56, thickness=0.14, r_front=r_can + 0.12, segs=12)
        add_rounded_front_ring(bm_dark, CAN_X0 - 0.04, CAN_X1 + 0.04, CAN_Y0 - 0.04, CAN_Y1,
                               CAN_Z_SOFFIT + 0.33, CAN_Z_SOFFIT + 0.44, thickness=0.06, r_front=r_can + 0.04, segs=12)
        add_rounded_front_ring(bm_trim, CAN_X0 - 0.12, CAN_X1 + 0.12, CAN_Y0 - 0.12, CAN_Y1,
                               CAN_Z_SOFFIT + 0.16, CAN_Z_SOFFIT + 0.33, thickness=0.14, r_front=r_can + 0.12, segs=12)
    else:
        # Main horizontal canopy slab + side return extensions seamlessly meeting W2/E2 (Y = -11.8)
        add_box_bounds(bm_trim, CAN_X0, CAN_X1, CAN_Y0, CAN_Y1, CAN_Z_SOFFIT, CAN_Z_TOP)
        add_box_bounds(bm_trim, CAN_X0, CH_X0, CAN_Y1, W2_Y0, CAN_Z_SOFFIT, CAN_Z_TOP)
        add_box_bounds(bm_trim, CH_X1, CAN_X1, CAN_Y1, E2_Y0, CAN_Z_SOFFIT, CAN_Z_TOP)
        # Recessed dark bitumen canopy roof deck on top (strictly above CAN_Z_TOP, zero coplanar overlap)
        add_box_bounds(bm_roof, CAN_X0 + 0.36, CAN_X1 - 0.36, CAN_Y0 + 0.36, CAN_Y1 - 0.02, CAN_Z_TOP, CAN_Z_TOP + 0.10)
        # Perimeter coping lip around canopy roof edge
        ov = 0.16 if round_num >= 3 else 0.08
        add_box_bounds(bm_trim, CAN_X0 - ov, CAN_X1 + ov, CAN_Y0 - ov, CAN_Y0 + 0.36, CAN_Z_TOP, CAN_Z_COPING)
        add_box_bounds(bm_trim, CAN_X0 - ov, CAN_X0 + 0.36, CAN_Y0 + 0.36, W2_Y0, CAN_Z_TOP, CAN_Z_COPING)
        add_box_bounds(bm_trim, CAN_X1 - 0.36, CAN_X1 + ov, CAN_Y0 + 0.36, E2_Y0, CAN_Z_TOP, CAN_Z_COPING)

    # 4 Main front piers set back ~2.4m from front edge for authentic 1941 cantilever + 2 flanking side piers
    pier_positions = [
        (-13.8, -20.1), (-4.8, -20.1), (+4.8, -20.1), (+13.8, -20.1),
        (-13.8, -16.6), (+13.8, -16.6),
    ]
    for (px, py) in pier_positions:
        # Granite base plinth
        add_box_bounds(bm_gran, px - 0.72, px + 0.72, py - 0.72, py + 0.72, 0.0, 1.05)
        # Tapered/clean modernist stone pier shaft
        add_box_bounds(bm_trim, px - 0.56, px + 0.56, py - 0.56, py + 0.56, 1.05, CAN_Z_SOFFIT - 0.25)
        # Modernist stepped capital collar
        add_box_bounds(bm_trim, px - 0.72, px + 0.72, py - 0.72, py + 0.72, CAN_Z_SOFFIT - 0.28, CAN_Z_SOFFIT)

    if round_num >= 3:
        if round_num < 6:
            # Stepped horizontal fascia molding band around canopy outer edge
            add_box_bounds(bm_trim, CAN_X0 - 0.12, CAN_X1 + 0.12, CAN_Y0 - 0.12, CAN_Y0 + 0.10, CAN_Z_SOFFIT + 0.18, CAN_Z_SOFFIT + 0.36)
            add_box_bounds(bm_trim, CAN_X0 - 0.12, CAN_X0 + 0.10, CAN_Y0, CAN_Y1, CAN_Z_SOFFIT + 0.18, CAN_Z_SOFFIT + 0.36)
            add_box_bounds(bm_trim, CAN_X1 - 0.10, CAN_X1 + 0.12, CAN_Y0, CAN_Y1, CAN_Z_SOFFIT + 0.18, CAN_Z_SOFFIT + 0.36)
        # Coffered soffit structural beams underneath canopy (aligned to pier grid)
        for bx in (-13.8, -4.8, +4.8, +13.8):
            add_box_bounds(bm_trim, bx - 0.28, bx + 0.28, CAN_Y0 + 1.0, CAN_Y1, CAN_Z_SOFFIT - 0.26, CAN_Z_SOFFIT)
        for by in (-20.1, -16.6):
            add_box_bounds(bm_trim, CAN_X0 + 1.0, CAN_X1 - 1.0, by - 0.28, by + 0.28, CAN_Z_SOFFIT - 0.26, CAN_Z_SOFFIT)
        if round_num >= 6:
            # Circular recessed modernist soffit light fixtures centered in each coffer bay!
            coffer_xs = (-9.3, 0.0, +9.3)
            coffer_ys = (-18.35, -15.05)
            for lx in coffer_xs:
                for ly in coffer_ys:
                    add_cylinder_to_bm(bm_dark, (lx, ly, CAN_Z_SOFFIT - 0.06), (lx, ly, CAN_Z_SOFFIT), 0.56, 0.56, 16)
                    add_cylinder_to_bm(bm_lgt, (lx, ly, CAN_Z_SOFFIT - 0.10), (lx, ly, CAN_Z_SOFFIT - 0.04), 0.44, 0.44, 16)
        else:
            # Subtle recessed soffit ceiling panels (below CAN_Z_SOFFIT, zero coplanar overlap)
            add_box_bounds(bm_dark, CAN_X0 + 1.2, CAN_X1 - 1.2, CAN_Y0 + 1.0, CAN_Y1 - 0.5, CAN_Z_SOFFIT - 0.04, CAN_Z_SOFFIT - 0.005)

    finalize_bmesh(bm_trim, "Canopy_SlabAndPiers", mats["stone_trim"], col)
    finalize_bmesh(bm_gran, "Canopy_PierPlinths", mats["granite"], col)
    finalize_bmesh(bm_roof, "Canopy_RoofDeck", mats["roof_dark"], col)
    finalize_bmesh(bm_dark, "Canopy_SoffitAccent", mats["mullion"], col)
    finalize_bmesh(bm_lgt, "Canopy_SoffitLights", mats["clock_face"], col)


def build_wings(mats, round_num):
    """Build asymmetric West (2F + 1F end) and East (2F shoulder + long extended wing) wings."""
    col = "Station_Wings"
    bm_wall = bmesh.new()
    bm_trim = bmesh.new()
    bm_gran = bmesh.new()
    bm_roof = bmesh.new()
    bm_frm = bmesh.new()
    bm_gls = bmesh.new()
    bm_brk = bmesh.new()

    wing_specs = [
        # (name, x0, x1, y0, y1, z_roof, z_para, z_cope, has_2f, n_bays_x, has_west_end, has_east_end)
        ("W2", W2_X0, W2_X1, W2_Y0, W2_Y1, W2_Z_ROOF, W2_Z_PARAPET, W2_Z_COPING, True,  4, True,  False),
        ("W1", W1_X0, W1_X1, W1_Y0, W1_Y1, W1_Z_ROOF, W1_Z_PARAPET, W1_Z_COPING, False, 3, True,  False),
        ("E2", E2_X0, E2_X1, E2_Y0, E2_Y1, E2_Z_ROOF, E2_Z_PARAPET, E2_Z_COPING, True,  3, False, True),
        ("E1", E1_X0, E1_X1, E1_Y0, E1_Y1, E1_Z_ROOF, E1_Z_PARAPET, E1_Z_COPING, True,  7, False, True),
    ]

    for (wname, x0, x1, y0, y1, zr, zp, zc, has_2f, n_bays, has_w, has_e) in wing_specs:
        skip_w = not has_w
        skip_e = not has_e
        # Roof & parapet on every wing (trimmed cleanly at abutting junctions!)
        build_block_roof_and_parapet(bm_wall, bm_trim, bm_roof, x0, x1, y0, y1, zr, zp, zc,
                                     round_num=round_num, skip_west=skip_w, skip_east=skip_e)

        if round_num == 1:
            add_box_bounds(bm_gran, x0 - 0.10, x1 + 0.10, y0 - 0.10, y1 + 0.10, 0.0, PLINTH_H)
            add_box_bounds(bm_wall, x0, x1, y0, y1, PLINTH_H, zr)
            continue

        # Round 2+: True punched walls
        # Granite plinth (butt-jointed exterior strips, trimmed at abutting junctions)
        px0 = x0 if skip_w else x0 - 0.12
        px1 = x1 if skip_e else x1 + 0.12
        if round_num >= 6 and wname == "E1":
            add_box_bounds(bm_gran, px0, 39.0, y0 - 0.12, y0 - 0.005, 0.0, PLINTH_H)
            add_box_bounds(bm_gran, 52.0, px1, y0 - 0.12, y0 - 0.005, 0.0, PLINTH_H)
        else:
            add_box_bounds(bm_gran, px0, px1, y0 - 0.12, y0 - 0.005, 0.0, PLINTH_H)
        add_box_bounds(bm_gran, px0, px1, y1 + 0.005, y1 + 0.12, 0.0, PLAT_Z + 0.25)
        if has_w:
            add_box_bounds(bm_gran, x0 - 0.12, x0 - 0.005, y0 - 0.005, y1 + 0.005, 0.0, PLINTH_H)
        if has_e:
            add_box_bounds(bm_gran, x1 + 0.005, x1 + 0.12, y0 - 0.005, y1 + 0.005, 0.0, PLINTH_H)

        # Interior dark core backing
        add_box_bounds(bm_frm, x0 + 0.9, x1 - 0.9, y0 + 0.9, y1 - 0.9, 0.2, zr - 0.25)

        # Compute rhythmic South & North openings
        span = x1 - x0
        margin = 1.45
        bay_w = (span - 2.0 * margin) / n_bays
        s_ops, n_ops = [], []
        for i in range(n_bays):
            bx0 = x0 + margin + i * bay_w + 0.55
            bx1 = x0 + margin + (i + 1) * bay_w - 0.55
            # 1F wide modernist window/portal bay
            if wname == "E1":
                # Iconic East wing rhythmic ground-floor tall portals; bays 2-4 form the secondary East entrance!
                if round_num >= 6 and i in (2, 3, 4):
                    s_ops.append((bx0 - 0.12, bx1 + 0.12, 0.28, 4.25, 3, 2, True))
                else:
                    s_ops.append((bx0, bx1, 0.85, 4.15, 3, 2, True))
                n_ops.append((bx0, bx1, PLAT_Z + 0.30, 4.15, 3, 2, False))
            else:
                s_ops.append((bx0, bx1, 1.15, 4.10, 3, 2, False))
                n_ops.append((bx0, bx1, PLAT_Z + 0.45, 4.10, 3, 2, False))
            # 2F horizontal modernist window bay
            if has_2f:
                if wname == "E1":
                    # Slightly lower upper-clerestory / 2F horizontal strip windows on E1
                    s_ops.append((bx0, bx1, 5.45, 7.10, 3, 2, False))
                    n_ops.append((bx0, bx1, 5.45, 7.10, 3, 2, False))
                else:
                    s_ops.append((bx0, bx1, 5.95, 8.55, 3, 2, False))
                    n_ops.append((bx0, bx1, 5.95, 8.55, 3, 2, False))

        add_punched_wall_y(bm_wall, bm_frm, bm_gls, x0, x1, y0, 0.0, zr,
                           normal_y=-1.0, openings=s_ops, recess=0.22, add_mullions=True)
        add_punched_wall_y(bm_wall, bm_frm, bm_gls, x0, x1, y1, 0.0, zr,
                           normal_y=+1.0, openings=n_ops, recess=0.22, add_mullions=True)

        # End walls (West face of W2/W1, East face of E2/E1)
        def make_end_ops(y_a, y_b, z_r, is_2f, low_2f=False):
            ops = []
            ny = 4
            ym = 2.0
            bw = (y_b - y_a - 2.0 * ym) / ny
            for k in range(ny):
                oy0 = y_a + ym + k * bw + 0.65
                oy1 = y_a + ym + (k + 1) * bw - 0.65
                ops.append((oy0, oy1, 1.25, 4.05, 2, 2, False))
                if is_2f:
                    if low_2f:
                        ops.append((oy0, oy1, 5.45, 7.05, 2, 2, False))
                    else:
                        ops.append((oy0, oy1, 5.95, 8.50, 2, 2, False))
            return ops

        if has_w:
            if wname == "W2":
                # Upper clerestory windows above W1 roof (Z = 7.75..9.45)
                w2_end_ops = []
                for wy in (-7.2, -2.4, +2.4, +7.2):
                    w2_end_ops.append((wy - 1.45, wy + 1.45, 7.75, 9.40, 2, 2, False))
                add_punched_wall_x(bm_wall, bm_frm, bm_gls, x0, y0, y1, 0.0, zr,
                                   normal_x=-1.0, openings=w2_end_ops, recess=0.22, add_mullions=True)
            else:
                e_ops = make_end_ops(y0, y1, zr, False)
                add_punched_wall_x(bm_wall, bm_frm, bm_gls, x0, y0, y1, 0.0, zr,
                                   normal_x=-1.0, openings=e_ops, recess=0.22, add_mullions=True)
        if has_e:
            if wname == "E2":
                add_punched_wall_x(bm_wall, bm_frm, bm_gls, x1, y0, y1, 0.0, zr,
                                   normal_x=+1.0, openings=[], recess=0.22)
            else:
                e_ops = make_end_ops(y0, y1, zr, True, low_2f=True)
                add_punched_wall_x(bm_wall, bm_frm, bm_gls, x1, y0, y1, 0.0, zr,
                                   normal_x=+1.0, openings=e_ops, recess=0.22, add_mullions=True)

        if round_num >= 3:
            # Round 3+: Continuous horizontal stringcourses, drip sills & authentic cantilevered 1F side-wing canopies
            tx0 = x0 if skip_w else x0 - 0.12
            tx1 = x1 if skip_e else x1 + 0.12
            visor_depth = 2.15 if wname in ("W2", "E2", "E1") else 1.65
            if round_num >= 6 and wname == "W1":
                # Streamline Moderne luggage/express canopy with rounded SW outer corner & fascia rib
                add_rounded_front_slab(bm_trim, tx0, tx1, y0 - visor_depth, y0 - 0.005, 4.42, 4.82, r_front=0.95, segs=8)
                add_rounded_front_slab(bm_roof, tx0 + 0.22, tx1 - 0.18, y0 - visor_depth + 0.22, y0 - 0.04,
                                       4.82, 4.90, r_front=0.72, segs=8)
                # Subtle granite loading curb apron along West luggage wing
                add_box_bounds(bm_gran, x0 + 0.8, x1 - 0.6, y0 - 1.35, y0 - 0.005, 0.0, 0.18)
            else:
                add_box_bounds(bm_trim, tx0, tx1, y0 - visor_depth, y0 - 0.005, 4.46, 4.82)
                # Subtle roof membrane on top of cantilevered side-wing canopy
                add_box_bounds(bm_roof, tx0 + 0.18, tx1 - 0.18, y0 - visor_depth + 0.20, y0 - 0.04, 4.82, 4.90)

            if round_num >= 6 and wname == "E1":
                # Secondary East Wing projecting entrance canopy (bays 2-4, X = +39.0 .. +52.0) per 1938 blueprint & 1947/1980 photos!
                ex0, ex1 = 39.0, 52.0
                ey0 = y0 - 3.95
                add_rounded_front_slab(bm_trim, ex0, ex1, ey0, y0 - visor_depth + 0.02, 4.42, 4.90, r_front=0.90, segs=8)
                add_rounded_front_slab(bm_roof, ex0 + 0.24, ex1 - 0.24, ey0 + 0.24, y0 - visor_depth + 0.02,
                                       4.90, 4.98, r_front=0.68, segs=8)
                # Two slender modernist piers supporting the secondary East canopy
                for epx in (ex0 + 1.4, ex1 - 1.4):
                    add_box_bounds(bm_gran, epx - 0.42, epx + 0.42, ey0 + 0.85, ey0 + 1.65, 0.0, 0.85)
                    add_box_bounds(bm_trim, epx - 0.34, epx + 0.34, ey0 + 0.93, ey0 + 1.57, 0.85, 4.42)
                # Stepped granite entry stairs for East secondary entrance (and break granite plinth across doorway zone)
                add_box_bounds(bm_gran, ex0 + 0.6, ex1 - 0.6, y0 - 1.05, y0 - 0.005, 0.0, 0.24)
                add_box_bounds(bm_gran, ex0 + 0.3, ex1 - 0.3, y0 - 1.55, y0 - 1.05, 0.0, 0.12)

            # Continuous 1F sill band (split around E1 secondary entrance doors in R6+)
            if round_num >= 6 and wname == "E1":
                add_box_bounds(bm_trim, tx0, 39.0, y0 - 0.16, y0 - 0.005, 0.95, 1.16)
                add_box_bounds(bm_trim, 52.0, tx1, y0 - 0.16, y0 - 0.005, 0.95, 1.16)
            else:
                add_box_bounds(bm_trim, tx0, tx1, y0 - 0.16, y0 - 0.005, 0.95, 1.16)
            if has_2f:
                sill_z = 5.26 if wname == "E1" else 5.76
                head_z = 7.10 if wname == "E1" else 8.55
                add_box_bounds(bm_trim, tx0, tx1, y0 - 0.20, y0 - 0.005, sill_z, sill_z + 0.20)
                add_box_bounds(bm_trim, tx0, tx1, y0 - 0.18, y0 - 0.005, head_z, head_z + 0.20)
                # North rear stringcourses
                add_box_bounds(bm_trim, tx0, tx1, y1 + 0.005, y1 + 0.16, sill_z, sill_z + 0.18)
                add_box_bounds(bm_trim, tx0, tx1, y1 + 0.005, y1 + 0.16, head_z, head_z + 0.18)

            # Subtle rooftop stairwell / vent bulkheads (1941 authentic, NO 1980s neon billboards)
            if wname == "W2":
                add_box_bounds(bm_wall, -31.5, -26.5, +4.0, +8.2, zr, zr + 1.85)
                add_box_bounds(bm_roof, -31.7, -26.3, +3.8, +8.4, zr + 1.85, zr + 2.02)
                if round_num >= 7:
                    for (vx, vy) in [(-29.0, -5.5), (-20.0, -5.5), (-20.0, +6.5)]:
                        add_cylinder_to_bm(bm_frm, (vx, vy, zr - 0.02), (vx, vy, zr + 0.52), 0.22, 0.20, 10)
                        add_cylinder_to_bm(bm_trim, (vx, vy, zr + 0.48), (vx, vy, zr + 0.64), 0.38, 0.14, 10)
            elif wname == "E2":
                add_box_bounds(bm_wall, +20.0, +24.8, +4.0, +8.2, zr, zr + 1.85)
                add_box_bounds(bm_roof, +19.8, +25.0, +3.8, +8.4, zr + 1.85, zr + 2.02)
                if round_num >= 7:
                    for (vx, vy) in [(+18.5, -5.5), (+25.5, -5.5), (+25.5, +6.5)]:
                        add_cylinder_to_bm(bm_frm, (vx, vy, zr - 0.02), (vx, vy, zr + 0.52), 0.22, 0.20, 10)
                        add_cylinder_to_bm(bm_trim, (vx, vy, zr + 0.48), (vx, vy, zr + 0.64), 0.38, 0.14, 10)
            elif wname == "E1" and round_num >= 7:
                # Authentic low-profile 1941 rooftop cylindrical vent cowls along East wing
                for vx in (35.0, 43.0, 51.0):
                    for vy in (-4.5, +5.5):
                        add_cylinder_to_bm(bm_frm, (vx, vy, zr - 0.02), (vx, vy, zr + 0.48), 0.20, 0.18, 10)
                        add_cylinder_to_bm(bm_trim, (vx, vy, zr + 0.44), (vx, vy, zr + 0.60), 0.34, 0.12, 10)

    # Authentic East Rear Boiler Smokestack (per 1938 South Elevation Blueprint far right!)
    cx_ch, cy_ch = 58.6, 10.6
    add_box_bounds(bm_gran, cx_ch - 1.35, cx_ch + 1.35, cy_ch - 1.35, cy_ch + 1.35, 0.0, E1_Z_ROOF + 0.35)
    add_cylinder_to_bm(bm_brk, (cx_ch, cy_ch, E1_Z_ROOF), (cx_ch, cy_ch, 18.6), 0.90, 0.56, 18)
    if round_num >= 3:
        # Concrete roof flashing collar around chimney base
        add_box_bounds(bm_trim, cx_ch - 1.50, cx_ch + 1.50, cy_ch - 1.50, cy_ch + 1.50, E1_Z_ROOF + 0.25, E1_Z_ROOF + 0.48)
        if round_num >= 7:
            # Stepped octagonal/cylindrical base pedestal + iron tension hoops + corbelled crown cap
            add_cylinder_to_bm(bm_trim, (cx_ch, cy_ch, E1_Z_ROOF + 0.48), (cx_ch, cy_ch, E1_Z_ROOF + 1.25), 1.06, 0.94, 18)
            for hz in (10.8, 13.0, 15.2, 17.2):
                frac = (hz - E1_Z_ROOF) / (18.6 - E1_Z_ROOF)
                hr = 0.90 + (0.56 - 0.90) * frac + 0.035
                add_cylinder_to_bm(bm_frm, (cx_ch, cy_ch, hz - 0.06), (cx_ch, cy_ch, hz + 0.06), hr, hr, 18)
            # Corbelled brick/stone crown bands
            add_cylinder_to_bm(bm_trim, (cx_ch, cy_ch, 17.85), (cx_ch, cy_ch, 18.18), 0.62, 0.72, 18)
            add_cylinder_to_bm(bm_trim, (cx_ch, cy_ch, 18.18), (cx_ch, cy_ch, 18.68), 0.72, 0.76, 18)
            add_cylinder_to_bm(bm_frm, (cx_ch, cy_ch, 18.68), (cx_ch, cy_ch, 19.05), 0.64, 0.58, 18)
        else:
            add_cylinder_to_bm(bm_trim, (cx_ch, cy_ch, 18.15), (cx_ch, cy_ch, 18.65), 0.68, 0.72, 18)
            add_cylinder_to_bm(bm_frm, (cx_ch, cy_ch, 18.65), (cx_ch, cy_ch, 18.95), 0.62, 0.58, 18)

    finalize_bmesh(bm_wall, "Wings_Walls", mats["wall_buff"], col)
    finalize_bmesh(bm_trim, "Wings_StoneTrim", mats["stone_trim"], col)
    finalize_bmesh(bm_gran, "Wings_GranitePlinth", mats["granite"], col)
    finalize_bmesh(bm_roof, "Wings_RoofDecks", mats["roof_dark"], col)
    finalize_bmesh(bm_frm, "Wings_Mullions", mats["mullion"], col)
    finalize_bmesh(bm_gls, "Wings_Glass", mats["glass"], col)
    finalize_bmesh(bm_brk, "East_BoilerChimney", mats["brick"], col)


def build_north_platform_canopy(mats, round_num):
    """
    Build authentic 1941 North Platform 1 Canopy (per 08_1946_roof_looking_west &
    09_1979_platform1_and_2_canopies — flared-capital reinforced-concrete columns +
    sloped corrugated roof + steel truss framing).
    """
    col = "North_Platform_Canopy"
    bm_roof = bmesh.new()
    bm_conc = bmesh.new()
    bm_steel = bmesh.new()

    # Sloped canopy roof deck split into 5 clean abutting segments matching each block's exact North wall Y1
    # so the canopy NEVER clips inside W2/E2/Central Hall rear walls!
    t = 0.22
    segments = [
        (PCAN_X0, W1_X1, W1_Y1 - 0.02),
        (W2_X0,   W2_X1, W2_Y1 - 0.02),
        (CH_X0,   CH_X1, CH_Y1 - 0.02),
        (E2_X0,   E2_X1, E2_Y1 - 0.02),
        (E1_X0,   PCAN_X1, E1_Y1 - 0.02),
    ]
    for sx0, sx1, sy0 in segments:
        z_start = PCAN_Z_S + (PCAN_Z_N - PCAN_Z_S) * ((sy0 - PCAN_Y0) / (PCAN_Y1 - PCAN_Y0))
        v_bot = [
            bm_roof.verts.new((sx0, sy0, z_start - t)),
            bm_roof.verts.new((sx1, sy0, z_start - t)),
            bm_roof.verts.new((sx1, PCAN_Y1, PCAN_Z_N - t)),
            bm_roof.verts.new((sx0, PCAN_Y1, PCAN_Z_N - t)),
        ]
        v_top = [
            bm_roof.verts.new((sx0, sy0, z_start)),
            bm_roof.verts.new((sx1, sy0, z_start)),
            bm_roof.verts.new((sx1, PCAN_Y1, PCAN_Z_N)),
            bm_roof.verts.new((sx0, PCAN_Y1, PCAN_Z_N)),
        ]
        bm_roof.faces.new(list(reversed(v_bot)))
        bm_roof.faces.new(v_top)
        for i in range(4):
            j = (i + 1) % 4
            bm_roof.faces.new([v_bot[i], v_bot[j], v_top[j], v_top[i]])

    # 11 authentic flared-capital reinforced-concrete platform columns (per 09_1979 photo!)
    col_y = 18.2
    z_col_top = PCAN_Z_S + (PCAN_Z_N - PCAN_Z_S) * ((col_y - PCAN_Y0) / (PCAN_Y1 - PCAN_Y0)) - t
    n_cols = 11
    col_xs = [PCAN_X0 + 4.5 + i * ((PCAN_X1 - PCAN_X0 - 9.0) / (n_cols - 1)) for i in range(n_cols)]
    for cx in col_xs:
        # Stepped concrete base plinth
        add_box_bounds(bm_conc, cx - 0.36, cx + 0.36, col_y - 0.36, col_y + 0.36, PLAT_Z, PLAT_Z + 0.42)
        add_cylinder_to_bm(bm_conc, (cx, col_y, PLAT_Z + 0.42), (cx, col_y, PLAT_Z + 0.62), 0.34, 0.27, 12)
        add_cylinder_to_bm(bm_conc, (cx, col_y, PLAT_Z + 0.62), (cx, col_y, z_col_top - 0.95), 0.27, 0.29, 12)
        # Two-stage iconic flared mushroom / bracketed capital supporting the canopy beam!
        if round_num >= 7:
            add_cylinder_to_bm(bm_conc, (cx, col_y, z_col_top - 0.95), (cx, col_y, z_col_top - 0.45), 0.29, 0.48, 12)
            add_cylinder_to_bm(bm_conc, (cx, col_y, z_col_top - 0.45), (cx, col_y, z_col_top + 0.02), 0.48, 0.82, 12)
            # Transverse flared bracket wing under canopy rafters
            add_box_bounds(bm_conc, cx - 0.24, cx + 0.24, col_y - 1.05, col_y + 1.05, z_col_top - 0.34, z_col_top + 0.02)
        else:
            add_cylinder_to_bm(bm_conc, (cx, col_y, z_col_top - 0.85), (cx, col_y, z_col_top + 0.04), 0.28, 0.72, 12)

    bm_wood = bmesh.new()
    bm_sign = bmesh.new()
    if round_num >= 7:
        # Subtle corrugated seam ribs across Platform 1 canopy top (visible in aerial & rear 3/4)
        for rx_rib in range(int(PCAN_X0) + 2, int(PCAN_X1), 3):
            sy0 = (CH_Y1 - 0.02) if (CH_X0 <= rx_rib <= CH_X1) else (
                  (W2_Y1 - 0.02) if ((W2_X0 <= rx_rib < CH_X0) or (CH_X1 < rx_rib <= E2_X1)) else (
                  (E1_Y1 - 0.02) if rx_rib > E2_X1 else (W1_Y1 - 0.02)))
            z_s = PCAN_Z_S + (PCAN_Z_N - PCAN_Z_S) * ((sy0 - PCAN_Y0) / (PCAN_Y1 - PCAN_Y0)) + 0.02
            add_cylinder_to_bm(bm_steel, (rx_rib, sy0, z_s), (rx_rib, PCAN_Y1, PCAN_Z_N + 0.02), 0.035, 0.035, 6)

        # Authentic 1941 wooden platform waiting benches + hanging enamel station signboards
        for i in range(n_cols - 1):
            bx = 0.5 * (col_xs[i] + col_xs[i + 1])
            if i % 2 == 1:
                # Double-sided wooden waiting bench along column line
                add_box_bounds(bm_wood, bx - 1.35, bx + 1.35, col_y - 0.42, col_y + 0.42, PLAT_Z + 0.42, PLAT_Z + 0.48)
                add_box_bounds(bm_wood, bx - 1.35, bx + 1.35, col_y - 0.04, col_y + 0.04, PLAT_Z + 0.48, PLAT_Z + 0.96)
                for lx in (bx - 1.1, bx, bx + 1.1):
                    add_box_bounds(bm_steel, lx - 0.04, lx + 0.04, col_y - 0.36, col_y + 0.36, PLAT_Z, PLAT_Z + 0.42)
            if i in (2, 5, 7):
                # Pre-war suspended platform signboard frame (clean dark steel frame + cream enamel panel)
                add_cylinder_to_bm(bm_steel, (bx - 0.85, col_y, z_col_top - 0.95), (bx - 0.85, col_y, z_col_top - 0.10), 0.025, 0.025, 6)
                add_cylinder_to_bm(bm_steel, (bx + 0.85, col_y, z_col_top - 0.95), (bx + 0.85, col_y, z_col_top - 0.10), 0.025, 0.025, 6)
                add_box_bounds(bm_steel, bx - 1.05, bx + 1.05, col_y - 0.05, col_y + 0.05, z_col_top - 1.50, z_col_top - 0.92)
                add_box_bounds(bm_sign, bx - 0.98, bx + 0.98, col_y - 0.065, col_y + 0.065, z_col_top - 1.44, z_col_top - 0.98)

        # Low steel ticket-gate barrier rails outside Central Hall rear portals
        for gx in (-9.6, -5.4, -1.2, +3.0, +7.2, +10.2):
            add_box_bounds(bm_steel, gx - 0.05, gx + 0.05, CH_Y1 + 0.3, CH_Y1 + 1.9, PLAT_Z, PLAT_Z + 0.95)

    if round_num >= 3:
        # Longitudinal concrete/steel spine girder along column line
        add_box_bounds(bm_conc, PCAN_X0 + 1.0, PCAN_X1 - 1.0, col_y - 0.22, col_y + 0.22, z_col_top - 0.32, z_col_top + 0.04)
        # Exposed steel transverse roof trusses / rafters every ~5.1 m (respecting each block's North wall Y1!)
        def rear_wall_y(rx):
            if CH_X0 <= rx <= CH_X1:
                return CH_Y1 + 0.05
            elif (W2_X0 <= rx < CH_X0) or (CH_X1 < rx <= E2_X1):
                return W2_Y1 + 0.05
            elif rx > E2_X1:
                return E1_Y1 + 0.05
            return W1_Y1 + 0.05

        n_rafters = 21
        for i in range(n_rafters):
            rx = PCAN_X0 + 2.0 + i * ((PCAN_X1 - PCAN_X0 - 4.0) / (n_rafters - 1))
            sy0 = rear_wall_y(rx)
            z0 = PCAN_Z_S + (PCAN_Z_N - PCAN_Z_S) * ((sy0 - PCAN_Y0) / (PCAN_Y1 - PCAN_Y0)) - t - 0.14
            p0 = Vector((rx, sy0, z0))
            p1 = Vector((rx, PCAN_Y1 - 0.2, PCAN_Z_N - t - 0.14))
            add_cylinder_to_bm(bm_steel, p0, p1, 0.09, 0.09, 6)
            # Diagonal knee brace from column to rafter on every second rafter
            if i % 2 == 0:
                add_cylinder_to_bm(bm_steel, (rx, col_y, z_col_top - 0.95),
                                   (rx, col_y - 1.6, PCAN_Z_S - t - 0.22), 0.065, 0.065, 6)
                add_cylinder_to_bm(bm_steel, (rx, col_y, z_col_top - 0.95),
                                   (rx, col_y + 1.6, PCAN_Z_N - t - 0.18), 0.065, 0.065, 6)
        # Longitudinal steel purlins & North fascia drip gutter (placed North of CH_Y1 so zero interior clip)
        for frac in (0.35, 0.62, 0.86):
            py = PCAN_Y0 + frac * (PCAN_Y1 - PCAN_Y0)
            pz = PCAN_Z_S + frac * (PCAN_Z_N - PCAN_Z_S) - t - 0.08
            add_box_bounds(bm_steel, PCAN_X0 + 0.5, PCAN_X1 - 0.5, py - 0.06, py + 0.06, pz - 0.08, pz + 0.06)
        # North overhang fascia valance & gutter
        add_box_bounds(bm_steel, PCAN_X0, PCAN_X1, PCAN_Y1 - 0.05, PCAN_Y1 + 0.14, PCAN_Z_N - 0.38, PCAN_Z_N + 0.05)

    finalize_bmesh(bm_roof, "Platform1_Canopy_Roof", mats["canopy_roof"], col, uv_scale=0.35)
    finalize_bmesh(bm_conc, "Platform1_Canopy_Columns", mats["stone_trim"], col, uv_scale=0.5)
    finalize_bmesh(bm_steel, "Platform1_Canopy_SteelTrusses", mats["mullion"], col, uv_scale=0.8)
    finalize_bmesh(bm_wood, "Platform1_WoodenBenches", mats["sleeper"], col, uv_scale=0.8)
    finalize_bmesh(bm_sign, "Platform1_EnamelSigns", mats["clock_face"], col, uv_scale=0.8)


# ---------------------------------------------------------------------------
# Cameras & Rendering
# ---------------------------------------------------------------------------
def create_camera(name, loc, target, lens=35.0):
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens
    cam_data.clip_end = 800.0
    cam_obj = bpy.data.objects.new(name, cam_data)
    cam_obj.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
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
    shading.shadow_intensity = 0.58
    shading.show_cavity = True
    shading.cavity_type = "BOTH"
    shading.cavity_ridge_factor = 1.25
    shading.cavity_valley_factor = 1.25
    shading.curvature_ridge_factor = 1.0
    shading.curvature_valley_factor = 1.0

    scene.display.light_direction = Vector((-0.65, -0.55, 0.78)).normalized()

    if scene.world is None:
        scene.world = bpy.data.worlds.new("World")
    scene.world.color = (0.74, 0.80, 0.88)


def setup_cycles_render(scene, res_x=960, res_y=540, samples=16, exposure=-3.10):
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
    scene.view_settings.exposure = exposure

    # Physical Nishita Sky (SW afternoon sun at 222 deg illuminating South front & West wing!)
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
    sky.sun_elevation = math.radians(32.0)
    sky.sun_rotation = math.radians(222.0)
    sky.air_density = 1.2
    sky.dust_density = 1.1
    links.new(sky.outputs["Color"], bg.inputs["Color"])
    links.new(bg.outputs["Background"], out.inputs["Surface"])


def render_4_angles(out_dir, prefix="r01"):
    scene = bpy.context.scene
    os.makedirs(out_dir, exist_ok=True)
    cameras = [
        # 1. Classic 1941 Architectural Journal SW oblique hero view
        ("01_front_3q_sw",          (-68.0, -84.0, 17.5), (  5.5,  -4.0,  7.2), 32.0),
        # 2. Straight-on South Elevation (matching 1938 Blueprint & 1948 Plaza photo)
        ("02_front_south",          (  7.0, -142.0, 11.5), (  7.0,  -8.0,  7.5), 38.0),
        # 3. Rear North Platform 1 & Canopy NE/NW oblique view
        ("03_rear_north_platforms", ( 66.0,  78.0, 18.5), (  5.0,  10.0,  5.8), 32.0),
        # 4. Top-Down Roof Aerial (cross-check against 1945 USAAF footprint & 1980 aerial)
        ("04_roof_topdown_aerial",  (  7.0, -20.0, 138.0), (  7.0,   2.0,  6.0), 36.0),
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
    parser.add_argument("--round", type=int, default=1)
    parser.add_argument("--pack-final", action="store_true",
                        help="Pack all external textures and export final_station_3rdgen_packed.blend + station_3rdgen_final.glb")
    parser.add_argument("--out-dir", type=str,
                        default=os.path.join(REPO_ROOT, "outbox", "v5_run", "station_3rdgen"))
    args = parser.parse_args(argv)

    clear_scene()
    mats = build_materials(round_num=args.round)
    build_ground_and_tracks(mats, args.round)
    build_central_concourse(mats, args.round)
    build_porte_cochere_canopy(mats, args.round)
    build_wings(mats, args.round)
    build_north_platform_canopy(mats, args.round)

    prefix = f"r0{args.round}"
    if args.round in (4, 8, 9):
        exp = -2.55 if args.round == 4 else (-3.10 if args.round == 8 else -3.18)
        setup_cycles_render(bpy.context.scene, res_x=960, res_y=540, samples=16, exposure=exp)
        render_4_angles(args.out_dir, prefix=prefix)
        blend_path = os.path.join(args.out_dir, f"{prefix}_station_3rdgen.blend")
        bpy.ops.wm.save_as_mainfile(filepath=blend_path)
        print(f"[BLEND_SAVED] {blend_path}")
        if args.pack_final:
            bpy.ops.file.pack_all()
            packed_path = os.path.join(args.out_dir, "final_station_3rdgen_packed.blend")
            bpy.ops.wm.save_as_mainfile(filepath=packed_path)
            print(f"[PACKED_BLEND_SAVED] {packed_path}")
            glb_path = os.path.join(args.out_dir, "station_3rdgen_final.glb")
            bpy.ops.export_scene.gltf(
                filepath=glb_path,
                export_format="GLB",
                export_cameras=False,
                export_lights=False,
            )
            print(f"[GLB_SAVED] {glb_path}")
    else:
        setup_workbench_render(bpy.context.scene, res_x=960, res_y=540)
        render_4_angles(args.out_dir, prefix=prefix)
    print(f"[ROUND {args.round} COMPLETE]")


if __name__ == "__main__":
    main()
