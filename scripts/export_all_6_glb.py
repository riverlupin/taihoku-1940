#!/usr/bin/env python3
"""
Cleanly export all 6 sculpted Taihoku 1940 packed .blend masterpieces to
standardized, ground-stripped, pivot-aligned GLB files for Three.js GLTFLoader.
"""
import os
import sys
import bpy
import bmesh
from mathutils import Vector

OUT_DIR = "/home/riverlupin/桌面/taihoku-1940/public/models/tier_s/raw"
os.makedirs(OUT_DIR, exist_ok=True)

EXCL_KEYWORDS = (
    "ground", "plaza", "backdrop", "apron", "horizon", "camera", "light", "sun",
)


def remove_non_building_objects(extra_prefixes=()):
    to_del = []
    for obj in list(bpy.data.objects):
        if obj.type != "MESH":
            to_del.append(obj)
            continue
        nl = obj.name.lower()
        if any(k in nl for k in EXCL_KEYWORDS):
            to_del.append(obj)
            continue
        if any(nl.startswith(p.lower()) for p in extra_prefixes):
            to_del.append(obj)
            continue
        # Remove huge flat planes (>140m wide and <0.6m tall)
        dims = obj.dimensions
        if max(dims.x, dims.y) > 140.0 and dims.z < 0.8:
            to_del.append(obj)
            continue
    for obj in to_del:
        bpy.data.objects.remove(obj, do_unlink=True)


def clip_mesh_faces_outside(obj, xmin, xmax, ymin, ymax, drop_ground_z=None):
    """Delete faces outside footprint or belonging to flat outer ground plane."""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    mw = obj.matrix_world
    del_faces = []
    for f in bm.faces:
        coords = [mw @ v.co for v in f.verts]
        outside = any(
            (co.x < xmin or co.x > xmax or co.y < ymin or co.y > ymax)
            for co in coords
        )
        is_flat_ground = False
        if drop_ground_z is not None:
            zs = [co.z for co in coords]
            xs = [co.x for co in coords]
            ys = [co.y for co in coords]
            if max(zs) <= drop_ground_z and (max(xs) - min(xs) > 12.0 or max(ys) - min(ys) > 12.0):
                is_flat_ground = True
        if outside or is_flat_ground:
            del_faces.append(f)
    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context="FACES")
        loose_verts = [v for v in bm.verts if not v.link_faces]
        if loose_verts:
            bmesh.ops.delete(bm, geom=loose_verts, context="VERTS")
        bm.to_mesh(me)
        me.update()
    bm.free()
    bpy.context.view_layer.update()
    print(f"  [CLIP] {obj.name}: removed {len(del_faces)} faces, remaining={len(me.polygons)}")


def recenter_scene(center_xy=True, align_z_zero=True, keep_origin=False):
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    if not meshes:
        return
    min_v = Vector((1e9, 1e9, 1e9))
    max_v = Vector((-1e9, -1e9, -1e9))
    for o in meshes:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            min_v.x = min(min_v.x, w.x); min_v.y = min(min_v.y, w.y); min_v.z = min(min_v.z, w.z)
            max_v.x = max(max_v.x, w.x); max_v.y = max(max_v.y, w.y); max_v.z = max(max_v.z, w.z)

    dx = -0.5 * (min_v.x + max_v.x) if (center_xy and not keep_origin) else 0.0
    dy = -0.5 * (min_v.y + max_v.y) if (center_xy and not keep_origin) else 0.0
    dz = -min_v.z if align_z_zero else 0.0

    for o in meshes:
        if o.parent is None:
            o.location.x += dx
            o.location.y += dy
            o.location.z += dz
    bpy.context.view_layer.update()
    print(
        f"  [ALIGN] shift=({dx:.2f}, {dy:.2f}, {dz:.2f}) -> "
        f"size=({max_v.x-min_v.x:.1f} x {max_v.y-min_v.y:.1f} x {max_v.z-min_v.z:.1f}m)"
    )


def export_glb(slug: str):
    out_path = os.path.join(OUT_DIR, f"{slug}.glb")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_materials="EXPORT",
        export_image_format="WEBP",
        export_image_quality=78,
        export_texcoords=True,
        export_normals=True,
        export_tangents=False,
        export_cameras=False,
        export_lights=False,
    )
    sz_mb = os.path.getsize(out_path) / (1024 * 1024)
    print(f"[EXPORTED] {out_path} ({sz_mb:.2f} MB)")


JOBS = [
    ("railway_dept", "/home/riverlupin/桌面/taihoku-1940/outbox/subsession1_railway_dept/final_railway_dept_packed.blend"),
    ("osaka_shosen", "/home/riverlupin/桌面/taihoku-1940/outbox/v5_run/osaka_shosen/final_osaka_shosen_packed.blend"),
    ("executive_yuan", "/home/riverlupin/桌面/taihoku-1940/outbox/v5_run/executive_yuan/final_executive_yuan_packed.blend"),
    ("station_3rdgen", "/home/riverlupin/桌面/taihoku-1940/outbox/v5_run/station_3rdgen/final_station_3rdgen_packed.blend"),
    ("station_2ndgen", "/home/riverlupin/桌面/taihoku-1940/outbox/v5_run/station_2ndgen/final_station_2ndgen_packed.blend"),
    ("roundhouse_1940", "/home/riverlupin/桌面/taihoku-1940/outbox/v5_run/roundhouse_rail/final_roundhouse_1940_packed.blend"),
]

ONLY = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else None
for slug, blend_path in JOBS:
    if ONLY and slug not in ONLY:
        continue
    print(f"\n=== Processing {slug} ===")
    bpy.ops.wm.open_mainfile(filepath=blend_path)
    if slug == "roundhouse_1940":
        # Strip Yard_Ground_Apron & foreground mainline consist (live trains already run on Three.js rails!)
        remove_non_building_objects(extra_prefixes=("consist_",))
        for o in list(bpy.data.objects):
            if o.type == "MESH" and "track" in o.name.lower():
                clip_mesh_faces_outside(o, -52.0, 52.0, -34.0, 48.0, drop_ground_z=None)
        # Keep turntable center at (0,0,0), slightly raise pit rim cleanly above ground
        recenter_scene(center_xy=False, align_z_zero=False, keep_origin=True)
    elif slug == "station_2ndgen":
        remove_non_building_objects()
        for o in list(bpy.data.objects):
            if o.type == "MESH" and o.name == "Taihoku_Station_2ndGen":
                clip_mesh_faces_outside(o, -38.0, 48.0, -16.0, 14.5, drop_ground_z=0.06)
        recenter_scene(center_xy=True, align_z_zero=True)
    else:
        remove_non_building_objects()
        recenter_scene(center_xy=True, align_z_zero=True)

    export_glb(slug)

print("\nALL 6 GLBS EXPORTED SUCCESSFULLY!")
