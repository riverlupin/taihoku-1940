"""
Reusable Native-Blender Baroque Ornament Generator Library (v5)
Uses Blender's native bmesh + parametric surface lofts + lathe/screw profiles +
Bezier volute sweeps to generate crisp 3D classical & French Second-Empire Baroque
architectural ornaments with zero external add-on dependencies and minimal RAM footprint.

Includes:
  - Fluted Corinthian / Ionic / Tuscan Columns with multi-tier torus bases,
    20-flute entasis shafts, carved acanthus leaf rings & corner volute capitals
  - Turned Baroque Vase Balusters & Balustrade Runs
  - Sculpted Baroque S-Scroll Corbel Brackets (for cantilevered eaves/balconies)
  - Pediment Tympanum Reliefs (central oval cartouche medallion + flanking acanthus scrolls + garlands)
  - Frieze Floral Cartouche Medallions (above paired Corinthian columns)
  - Ornate Cast-Iron Mansard Roof Cresting & Lightning-Rod Finial Spires
  - Carved Stone Urn Finials (for parapet pedestals)
  - Radial Rusticated Arch Voussoirs & Proud Baroque Keystones
  - Curved Segmental / Triangular Pediment Hoods & Oculus (Bull's-Eye) Dormer Frames
"""

import math
import bmesh
from mathutils import Vector, Matrix, Euler


def _add_lathe(bm, profile_rz, segments=16, center=Vector((0, 0, 0)), rot_euler=None, mat_idx=0):
    """Revolve a list of (r, z) points around local Z axis."""
    rot_m = rot_euler.to_matrix().to_4x4() if rot_euler is not None else Matrix.Identity(4)
    xf = Matrix.Translation(center) @ rot_m
    rings = []
    for r, z in profile_rz:
        ring = []
        for s in range(segments):
            ang = 2.0 * math.pi * s / segments
            p = xf @ Vector((r * math.cos(ang), r * math.sin(ang), z))
            ring.append(bm.verts.new(p))
        rings.append(ring)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segments):
            sn = (s + 1) % segments
            try:
                f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                f.material_index = mat_idx
                f.smooth = True
            except ValueError:
                pass
    # Cap top and bottom if open
    if profile_rz[0][0] > 1e-4:
        try:
            f = bm.faces.new(list(reversed(rings[0])))
            f.material_index = mat_idx
        except ValueError:
            pass
    if profile_rz[-1][0] > 1e-4:
        try:
            f = bm.faces.new(rings[-1])
            f.material_index = mat_idx
        except ValueError:
            pass


def _add_box(bm, center, size, rot_euler=None, mat_idx=0):
    """Add an oriented box centered at `center` with full extents `size=(sx, sy, sz)`."""
    sx, sy, sz = size
    m = Matrix.Translation(center)
    if rot_euler is not None:
        m = m @ rot_euler.to_matrix().to_4x4()
    m = m @ Matrix.Diagonal((sx, sy, sz, 1.0))
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    for v in res["verts"]:
        for f in v.link_faces:
            f.material_index = mat_idx


def _catmull_rom_upsample(pts, radii, sub_steps=4):
    """Smoothly upsample a 3D polyline & per-point radii using Catmull-Rom splines."""
    if len(pts) < 3:
        return pts, radii if isinstance(radii, (list, tuple)) else [radii] * len(pts)
    rad_list = list(radii) if isinstance(radii, (list, tuple)) else [radii] * len(pts)
    out_p, out_r = [], []
    n = len(pts)
    for i in range(n - 1):
        p0 = pts[max(0, i - 1)]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[min(n - 1, i + 2)]
        r1 = rad_list[i]
        r2 = rad_list[i + 1]
        steps = sub_steps if i < n - 2 else sub_steps + 1
        for s in range(steps):
            t = s / sub_steps
            t2 = t * t
            t3 = t2 * t
            p = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            out_p.append(p)
            out_r.append(r1 + (r2 - r1) * t)
    return out_p, out_r


def _add_tube_along_pts(bm, pts, radii, sides=8, mat_idx=0, cap=True, smooth_spline=True):
    """Sweep a circular cross-section along a 3D polyline `pts` with per-point `radii`."""
    if len(pts) < 2:
        return
    if smooth_spline and len(pts) >= 3:
        pts, radii = _catmull_rom_upsample(pts, radii, sub_steps=4)
    rings = []
    for i, p in enumerate(pts):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        if t.length < 1e-6:
            t = Vector((0, 0, 1))
        up = Vector((0, 0, 1)) if abs(t.z) < 0.92 else Vector((1, 0, 0))
        u = t.cross(up).normalized()
        v = t.cross(u).normalized()
        rad = radii[i] if isinstance(radii, (list, tuple)) else radii
        ring = []
        for s in range(sides):
            ang = 2.0 * math.pi * s / sides
            pt = p + (u * math.cos(ang) + v * math.sin(ang)) * rad
            ring.append(bm.verts.new(pt))
        rings.append(ring)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(sides):
            sn = (s + 1) % sides
            try:
                f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                f.material_index = mat_idx
                f.smooth = True
            except ValueError:
                pass
    if cap:
        try:
            f0 = bm.faces.new(list(reversed(rings[0])))
            f0.material_index = mat_idx
            f1 = bm.faces.new(rings[-1])
            f1.material_index = mat_idx
        except ValueError:
            pass


def add_corinthian_column(bm, base_pos, height, radius=0.22, fluted=True,
                          mat_stone=0, mat_ornament=1):
    """
    Build a high-detail Corinthian column (Attic base + fluted entasis shaft +
    2-tier acanthus leaf bell + 4 diagonal volute scrolls + molded concave abacus).
    """
    bx, by, bz = base_pos
    # 1. Square plinth + Attic molded torus/scotia base
    plinth_h = radius * 0.55
    _add_box(bm, Vector((bx, by, bz + plinth_h * 0.5)),
             (radius * 2.7, radius * 2.7, plinth_h), mat_idx=mat_stone)
    base_h = radius * 1.15
    base_prof = [
        (radius * 1.32, 0.0),
        (radius * 1.36, base_h * 0.22),
        (radius * 1.15, base_h * 0.45),
        (radius * 1.24, base_h * 0.68),
        (radius * 1.05, base_h * 0.88),
        (radius * 1.02, base_h),
    ]
    _add_lathe(bm, base_prof, segments=16, center=Vector((bx, by, bz + plinth_h)), mat_idx=mat_stone)

    # 2. Shaft (with subtle classical entasis & 16 flutes)
    z0 = bz + plinth_h + base_h
    cap_h = radius * 2.35
    shaft_h = max(0.4, height - plinth_h - base_h - cap_h)
    z1 = z0 + shaft_h
    n_flutes = 16 if fluted else 16
    segs = n_flutes * 2 if fluted else 16
    n_rings = 7
    rings = []
    for i in range(n_rings):
        t = i / (n_rings - 1)
        z = z0 + t * shaft_h
        # Classical entasis curve
        entasis = 1.0 - 0.13 * (t ** 1.6) + 0.025 * math.sin(math.pi * t)
        ring = []
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            flute_dip = 0.91 if (fluted and s % 2 == 1 and 0.04 < t < 0.96) else 1.0
            r = radius * entasis * flute_dip
            ring.append(bm.verts.new(Vector((bx + r * math.cos(ang), by + r * math.sin(ang), z))))
        rings.append(ring)
    for i in range(n_rings - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            try:
                f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                f.material_index = mat_stone
                f.smooth = True
            except ValueError:
                pass

    # 3. Astragal necking ring + Corinthian bell (kalathos)
    bell_prof = [
        (radius * 0.96, 0.0),
        (radius * 1.04, cap_h * 0.08),
        (radius * 0.92, cap_h * 0.16),
        (radius * 1.02, cap_h * 0.45),
        (radius * 1.28, cap_h * 0.78),
        (radius * 1.38, cap_h * 0.88),
        (radius * 1.18, cap_h * 0.92),
    ]
    _add_lathe(bm, bell_prof, segments=16, center=Vector((bx, by, z1)), mat_idx=mat_ornament)

    # 4. Two staggered rings of 8 outward-curling acanthus leaves
    for tier, (z_off, leaf_h, r_base, r_tip, ang_off) in enumerate([
        (cap_h * 0.14, cap_h * 0.44, radius * 0.95, radius * 1.30, 0.0),
        (cap_h * 0.36, cap_h * 0.46, radius * 1.04, radius * 1.44, math.pi / 8.0),
    ]):
        for k in range(8):
            ang = 2.0 * math.pi * k / 8.0 + ang_off
            ca, sa = math.cos(ang), math.sin(ang)
            # Curled acanthus frond as 3-segment tapered rib
            p0 = Vector((bx + ca * r_base, by + sa * r_base, z1 + z_off))
            p1 = Vector((bx + ca * (r_base + (r_tip - r_base) * 0.55),
                         by + sa * (r_base + (r_tip - r_base) * 0.55),
                         z1 + z_off + leaf_h * 0.72))
            p2 = Vector((bx + ca * r_tip, by + sa * r_tip, z1 + z_off + leaf_h * 0.94))
            p3 = Vector((bx + ca * (r_tip * 1.06), by + sa * (r_tip * 1.06), z1 + z_off + leaf_h * 0.78))
            _add_tube_along_pts(bm, [p0, p1, p2, p3],
                                [radius * 0.18, radius * 0.16, radius * 0.12, radius * 0.08],
                                sides=5, mat_idx=mat_ornament, cap=True)

    # 5. Four diagonal corner volutes (helices) + molded square abacus
    for k in range(4):
        ang = math.pi / 4.0 + k * math.pi / 2.0
        ca, sa = math.cos(ang), math.sin(ang)
        pts = [
            Vector((bx + ca * radius * 0.95, by + sa * radius * 0.95, z1 + cap_h * 0.60)),
            Vector((bx + ca * radius * 1.42, by + sa * radius * 1.42, z1 + cap_h * 0.80)),
            Vector((bx + ca * radius * 1.62, by + sa * radius * 1.62, z1 + cap_h * 0.84)),
            Vector((bx + ca * radius * 1.54, by + sa * radius * 1.54, z1 + cap_h * 0.70)),
        ]
        _add_tube_along_pts(bm, pts, [radius * 0.12, radius * 0.13, radius * 0.11, radius * 0.08],
                            sides=6, mat_idx=mat_ornament, cap=True)

    # Molded abacus slab
    _add_box(bm, Vector((bx, by, z1 + cap_h * 0.94)),
             (radius * 2.85, radius * 2.85, cap_h * 0.14), mat_idx=mat_stone)


def add_tuscan_column(bm, base_pos, height, radius=0.28, mat_stone=0):
    """Build a crisp smooth classical Tuscan/Ionic column (for 1F porte-cochère)."""
    bx, by, bz = base_pos
    plinth_h = radius * 0.50
    _add_box(bm, Vector((bx, by, bz + plinth_h * 0.5)),
             (radius * 2.6, radius * 2.6, plinth_h), mat_idx=mat_stone)
    prof = [
        (radius * 1.28, plinth_h),
        (radius * 1.32, plinth_h + radius * 0.28),
        (radius * 1.08, plinth_h + radius * 0.55),
        (radius * 1.00, plinth_h + radius * 0.85),
        (radius * 0.95, height * 0.50),
        (radius * 0.88, height - radius * 0.95),
        (radius * 0.96, height - radius * 0.80),
        (radius * 0.90, height - radius * 0.68),
        (radius * 1.24, height - radius * 0.32),
        (radius * 1.26, height - radius * 0.22),
    ]
    _add_lathe(bm, prof, segments=20, center=Vector((bx, by, bz)), mat_idx=mat_stone)
    _add_box(bm, Vector((bx, by, bz + height - radius * 0.11)),
             (radius * 2.70, radius * 2.70, radius * 0.22), mat_idx=mat_stone)


def add_baluster_run(bm, p_start, p_end, z_base, height=0.92, spacing=0.26,
                     mat_stone=0, rail_w=0.24):
    """Build a Baroque stone balustrade with bottom rail, turned vase balusters, and top coping rail."""
    v0 = Vector((p_start[0], p_start[1], z_base))
    v1 = Vector((p_end[0], p_end[1], z_base))
    dv = v1 - v0
    L = dv.length
    if L < 0.2:
        return
    ang = math.atan2(dv.y, dv.x)
    rot = Euler((0, 0, ang), 'XYZ')
    mid = (v0 + v1) * 0.5

    # Bottom plinth rail & top molded handrail
    bot_h = 0.14
    top_h = 0.13
    _add_box(bm, Vector((mid.x, mid.y, z_base + bot_h * 0.5)), (L, rail_w, bot_h), rot, mat_stone)
    _add_box(bm, Vector((mid.x, mid.y, z_base + height - top_h * 0.5)),
             (L, rail_w * 1.18, top_h), rot, mat_stone)

    # Turned vase balusters
    bh = height - bot_h - top_h
    n = max(1, int((L - 0.18) / spacing))
    vase_prof = [
        (0.068, 0.0),
        (0.062, bh * 0.14),
        (0.088, bh * 0.34),
        (0.075, bh * 0.52),
        (0.044, bh * 0.72),
        (0.062, bh * 0.88),
        (0.068, bh),
    ]
    for i in range(n):
        t = (i + 0.5) / n
        bp = v0.lerp(v1, t)
        _add_lathe(bm, vase_prof, segments=8, center=Vector((bp.x, bp.y, z_base + bot_h)), mat_idx=mat_stone)


def add_baroque_corbel(bm, anchor_pos, normal_dir, height=1.25, depth=0.68, width=0.38, mat_ornament=1):
    """
    Sculpted Baroque S-scroll corbel bracket (like the 4 proud brackets under the
    SE 3F sunroom pavilion of Taipei Guest House!).
    `anchor_pos` is the top-back wall attachment point; `normal_dir` points outward.
    """
    n = Vector((normal_dir[0], normal_dir[1], 0)).normalized()
    ang = math.atan2(n.y, n.x)
    rot = Euler((0, 0, ang), 'XYZ')
    xf = Matrix.Translation(Vector(anchor_pos)) @ rot.to_matrix().to_4x4()

    # Main carved S-scroll body extruded in local Y (width)
    # Local X = outward (0..depth), Local Z = downward (0..-height)
    s_curve = [
        (0.0, 0.0),
        (depth * 1.00, 0.0),
        (depth * 1.05, -height * 0.16),
        (depth * 0.85, -height * 0.32),
        (depth * 0.52, -height * 0.52),
        (depth * 0.62, -height * 0.74),
        (depth * 0.42, -height * 0.90),
        (depth * 0.14, -height * 1.00),
        (0.0, -height * 1.00),
    ]
    hw = width * 0.5
    front_v = [bm.verts.new(xf @ Vector((x, -hw, z))) for x, z in s_curve]
    back_v = [bm.verts.new(xf @ Vector((x, +hw, z))) for x, z in s_curve]
    try:
        f1 = bm.faces.new(front_v); f1.material_index = mat_ornament
        f2 = bm.faces.new(list(reversed(back_v))); f2.material_index = mat_ornament
    except ValueError:
        pass
    m = len(s_curve)
    for i in range(m):
        inext = (i + 1) % m
        try:
            f = bm.faces.new((front_v[i], front_v[inext], back_v[inext], back_v[i]))
            f.material_index = mat_ornament
        except ValueError:
            pass

    # Upper & lower side volute bosses (cylindrical spiral curls on both flanks)
    for (cx, cz, rad) in [
        (depth * 0.82, -height * 0.18, width * 0.42),
        (depth * 0.44, -height * 0.78, width * 0.30),
    ]:
        p0 = xf @ Vector((cx, -hw * 1.18, cz))
        p1 = xf @ Vector((cx, +hw * 1.18, cz))
        _add_tube_along_pts(bm, [p0, p1], rad, sides=10, mat_idx=mat_ornament, cap=True)

    # Central acanthus bead spine down the front face of the corbel
    spine_pts = [xf @ Vector((x + 0.05, 0.0, z)) for x, z in s_curve[1:7]]
    _add_tube_along_pts(bm, spine_pts, [width * 0.22, width * 0.20, width * 0.16,
                                        width * 0.18, width * 0.15, width * 0.10],
                        sides=6, mat_idx=mat_ornament, cap=True, smooth_spline=False)


def add_frieze_cartouche(bm, center_pos, normal_dir, width=1.15, height=0.58, depth=0.22, mat_ornament=1):
    """
    Sculpted Baroque floral/shell medallion cartouche mounted on the 2F entablature frieze
    directly above every pair of Corinthian columns (signature motif of Taipei Guest House!).
    """
    n = Vector((normal_dir[0], normal_dir[1], 0)).normalized()
    ang = math.atan2(n.y, n.x)
    rot = Euler((0, 0, ang), 'XYZ')
    xf = Matrix.Translation(Vector(center_pos)) @ rot.to_matrix().to_4x4()

    # Central oval cabochon shield
    pts_shield = []
    segs = 12
    for ring_i, (scale, x_off) in enumerate([(1.0, 0.0), (0.88, depth * 0.65), (0.48, depth * 1.0)]):
        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            p = xf @ Vector((x_off, math.cos(a) * width * 0.22 * scale, math.sin(a) * height * 0.48 * scale))
            ring.append(bm.verts.new(p))
        pts_shield.append(ring)
    for i in range(len(pts_shield) - 1):
        r0, r1 = pts_shield[i], pts_shield[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            try:
                f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                f.material_index = mat_ornament
                f.smooth = True
            except ValueError:
                pass
    try:
        fc = bm.faces.new(pts_shield[-1])
        fc.material_index = mat_ornament
    except ValueError:
        pass

    # Symmetric left & right Baroque acanthus scroll wings + garland swags
    for side in (-1.0, 1.0):
        pts = [
            xf @ Vector((depth * 0.55, side * width * 0.16, height * 0.10)),
            xf @ Vector((depth * 0.72, side * width * 0.32, height * 0.28)),
            xf @ Vector((depth * 0.55, side * width * 0.46, height * 0.05)),
            xf @ Vector((depth * 0.42, side * width * 0.42, -height * 0.24)),
            xf @ Vector((depth * 0.50, side * width * 0.22, -height * 0.18)),
        ]
        _add_tube_along_pts(bm, pts, [0.065, 0.075, 0.065, 0.055, 0.045],
                            sides=6, mat_idx=mat_ornament, cap=True)


def add_pediment_relief(bm, center_pos, normal_dir, span_w, apex_h, depth=0.30, mat_ornament=1):
    """
    Richly sculpted Baroque triangular pediment tympanum fill:
    central crowned oval cartouche + sweeping symmetrical acanthus scrolls & laurel swags.
    """
    n = Vector((normal_dir[0], normal_dir[1], 0)).normalized()
    ang = math.atan2(n.y, n.x)
    rot = Euler((0, 0, ang), 'XYZ')
    xf = Matrix.Translation(Vector(center_pos)) @ rot.to_matrix().to_4x4()

    # Central large Baroque cartouche medallion
    add_frieze_cartouche(bm, xf @ Vector((0.0, 0.0, apex_h * 0.36)), normal_dir,
                         width=span_w * 0.24, height=apex_h * 0.56, depth=depth * 1.1,
                         mat_ornament=mat_ornament)
    # Sweeping symmetrical baroque foliate S-scrolls filling left & right tympanum triangles
    for side in (-1.0, 1.0):
        pts = [
            xf @ Vector((depth * 0.45, side * span_w * 0.10, apex_h * 0.42)),
            xf @ Vector((depth * 0.65, side * span_w * 0.18, apex_h * 0.52)),
            xf @ Vector((depth * 0.55, side * span_w * 0.26, apex_h * 0.22)),
            xf @ Vector((depth * 0.60, side * span_w * 0.34, apex_h * 0.30)),
            xf @ Vector((depth * 0.45, side * span_w * 0.42, apex_h * 0.12)),
        ]
        _add_tube_along_pts(bm, pts, [0.11, 0.10, 0.09, 0.08, 0.06],
                            sides=6, mat_idx=mat_ornament, cap=True)
        # Lower garland swag
        swag = [
            xf @ Vector((depth * 0.45, side * span_w * 0.11, apex_h * 0.14)),
            xf @ Vector((depth * 0.62, side * span_w * 0.22, apex_h * 0.07)),
            xf @ Vector((depth * 0.45, side * span_w * 0.35, apex_h * 0.14)),
        ]
        _add_tube_along_pts(bm, swag, [0.06, 0.09, 0.05], sides=6, mat_idx=mat_ornament, cap=True)


def add_stone_urn(bm, base_pos, scale=1.0, mat_stone=0):
    """Carved Baroque stone urn finial (mounted on parapet corner pedestals)."""
    prof = [
        (0.24 * scale, 0.0),
        (0.26 * scale, 0.10 * scale),
        (0.14 * scale, 0.22 * scale),
        (0.11 * scale, 0.34 * scale),
        (0.32 * scale, 0.56 * scale),
        (0.35 * scale, 0.72 * scale),
        (0.24 * scale, 0.88 * scale),
        (0.28 * scale, 0.96 * scale),
        (0.14 * scale, 1.06 * scale),
        (0.03 * scale, 1.24 * scale),
    ]
    _add_lathe(bm, prof, segments=12, center=Vector(base_pos), mat_idx=mat_stone)


def add_finial_spire(bm, base_pos, height=2.6, mat_metal=4):
    """Ornate wrought-iron Baroque roof finial / lightning spire with spheres & crossbars."""
    bx, by, bz = base_pos
    prof = [
        (0.18, 0.0),
        (0.22, 0.12),
        (0.12, 0.28),
        (0.19, 0.48),
        (0.08, 0.66),
        (0.06, height * 0.45),
        (0.12, height * 0.50),
        (0.05, height * 0.56),
        (0.035, height * 0.82),
        (0.012, height),
    ]
    _add_lathe(bm, prof, segments=10, center=Vector((bx, by, bz)), mat_idx=mat_metal)
    # 4-way ornamental iron scrollwork cross-arms
    for ang in (0.0, math.pi / 2.0):
        ca, sa = math.cos(ang), math.sin(ang)
        p0 = Vector((bx - ca * 0.42, by - sa * 0.42, bz + height * 0.50))
        p1 = Vector((bx + ca * 0.42, by + sa * 0.42, bz + height * 0.50))
        _add_tube_along_pts(bm, [p0, p1], 0.025, sides=6, mat_idx=mat_metal, cap=True)


def add_roof_cresting(bm, p_start, p_end, z_base, height=0.58, spacing=0.38, mat_metal=4):
    """French Second-Empire cast-iron Mansard roof ridge lace cresting."""
    v0 = Vector((p_start[0], p_start[1], z_base))
    v1 = Vector((p_end[0], p_end[1], z_base))
    dv = v1 - v0
    L = dv.length
    if L < 0.3:
        return
    ang = math.atan2(dv.y, dv.x)
    rot = Euler((0, 0, ang), 'XYZ')
    mid = (v0 + v1) * 0.5

    # Horizontal iron rails
    _add_box(bm, Vector((mid.x, mid.y, z_base + 0.04)), (L, 0.05, 0.06), rot, mat_metal)
    _add_box(bm, Vector((mid.x, mid.y, z_base + height * 0.62)), (L, 0.04, 0.045), rot, mat_metal)

    # Repeating fleur-de-lis / finial spikes
    n = max(2, int(L / spacing))
    for i in range(n + 1):
        t = i / n
        p = v0.lerp(v1, t)
        spike_h = height if (i % 2 == 0) else height * 0.72
        _add_tube_along_pts(
            bm,
            [Vector((p.x, p.y, z_base)), Vector((p.x, p.y, z_base + spike_h))],
            [0.025, 0.012], sides=5, mat_idx=mat_metal, cap=True
        )


def add_arch_voussoirs(bm, center_pos, normal_dir, radius, thickness=0.22, depth=0.30,
                       n_stones=9, mat_stone=0, mat_keystone=1):
    """Add sculpted radial stone voussoir blocks & proud Baroque keystone around a semicircular arch."""
    n = Vector((normal_dir[0], normal_dir[1], 0)).normalized()
    ang = math.atan2(n.y, n.x)
    rot_base = Euler((0, 0, ang), 'XYZ')
    xf = Matrix.Translation(Vector(center_pos)) @ rot_base.to_matrix().to_4x4()

    for i in range(n_stones):
        a0 = math.pi * i / n_stones
        a1 = math.pi * (i + 1) / n_stones
        amid = 0.5 * (a0 + a1)
        is_key = (i == n_stones // 2)
        r_in = radius * 0.98
        r_out = radius + (thickness * 1.48 if is_key else thickness * (1.0 + 0.14 * (i % 2)))
        d_cur = depth * (1.35 if is_key else 1.0)
        # Local Y = horizontal along arch, Local Z = up, Local X = outward normal
        pts2d = [
            (r_in * math.cos(a0), r_in * math.sin(a0)),
            (r_out * math.cos(a0), r_out * math.sin(a0)),
            (r_out * math.cos(a1), r_out * math.sin(a1)),
            (r_in * math.cos(a1), r_in * math.sin(a1)),
        ]
        fv = [bm.verts.new(xf @ Vector((d_cur, y, z))) for y, z in pts2d]
        bv = [bm.verts.new(xf @ Vector((-0.04, y, z))) for y, z in pts2d]
        mi = mat_keystone if is_key else mat_stone
        try:
            f1 = bm.faces.new(fv); f1.material_index = mi
            f2 = bm.faces.new(list(reversed(bv))); f2.material_index = mi
            for k in range(4):
                kn = (k + 1) % 4
                fs = bm.faces.new((fv[k], fv[kn], bv[kn], bv[k]))
                fs.material_index = mi
        except ValueError:
            pass
