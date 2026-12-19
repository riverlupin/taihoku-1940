"""
Headless Blender 4.x Scene Inspector & XYZ Axis Verifier for Taihoku 1940.
Usage:
  blender --background --python scripts/blender_inspect_scene.py -- \
    --input assets_3d/taihoku_1940_prototype.glb \
    --save-blend assets_3d/taihoku_1940_prototype.blend \
    --report assets_3d/blender_audit.json
"""
import argparse
import json
import os
import sys
import bpy
from mathutils import Vector


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    parser = argparse.ArgumentParser(description="Inspect GLB/Blend scene in Headless Blender")
    parser.add_argument("--input", required=True, help="Input .glb / .fbx / .blend path")
    parser.add_argument("--save-blend", default="", help="Optional output .blend file path")
    parser.add_argument("--report", default="", help="Optional JSON audit report path")
    return parser.parse_args(argv)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_asset(filepath: str):
    ext = os.path.splitext(filepath)[1].lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=filepath)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=filepath)
    elif ext == ".blend":
        bpy.ops.wm.open_mainfile(filepath=filepath)
    else:
        raise ValueError(f"Unsupported input format: {ext}")


def inspect_scene():
    mesh_objects = [o for o in bpy.data.objects if o.type == "MESH"]
    total_verts = 0
    total_edges = 0
    total_polys = 0
    total_tris = 0
    uv_present = 0
    uv_missing = 0
    uv_zero_area_meshes = 0
    non_uniform_scale_count = 0

    world_min = Vector((float("inf"), float("inf"), float("inf")))
    world_max = Vector((float("-inf"), float("-inf"), float("-inf")))

    for obj in mesh_objects:
        me = obj.data
        total_verts += len(me.vertices)
        total_edges += len(me.edges)
        total_polys += len(me.polygons)
        me.calc_loop_triangles()
        total_tris += len(me.loop_triangles)

        if len(me.uv_layers) > 0:
            uv_present += 1
            uv_data = me.uv_layers.active.data
            if len(uv_data) > 0:
                us = [d.uv.x for d in uv_data[:64]]
                vs = [d.uv.y for d in uv_data[:64]]
                if (max(us) - min(us) < 1e-6) and (max(vs) - min(vs) < 1e-6):
                    uv_zero_area_meshes += 1
        else:
            uv_missing += 1

        sx, sy, sz = obj.scale
        if abs(sx - sy) > 1e-3 or abs(sy - sz) > 1e-3:
            non_uniform_scale_count += 1

        for corner in obj.bound_box:
            wc = obj.matrix_world @ Vector(corner)
            world_min.x = min(world_min.x, wc.x)
            world_min.y = min(world_min.y, wc.y)
            world_min.z = min(world_min.z, wc.z)
            world_max.x = max(world_max.x, wc.x)
            world_max.y = max(world_max.y, wc.y)
            world_max.z = max(world_max.z, wc.z)

    # Material & PBR Texture Slot Audit
    mat_audit = {
        "total_materials": len(bpy.data.materials),
        "with_base_color_tex": 0,
        "with_roughness_tex": 0,
        "with_metallic_tex": 0,
        "with_normal_or_bump_tex": 0,
        "with_ao_tex": 0,
        "missing_all_image_textures": 0,
        "material_names_sample": [m.name for m in list(bpy.data.materials)[:25]],
    }

    for mat in bpy.data.materials:
        if not mat.use_nodes or not mat.node_tree:
            mat_audit["missing_all_image_textures"] += 1
            continue
        bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        img_nodes = [n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE"]
        if not img_nodes:
            mat_audit["missing_all_image_textures"] += 1
        if bsdf:
            if bsdf.inputs["Base Color"].is_linked:
                mat_audit["with_base_color_tex"] += 1
            if bsdf.inputs["Roughness"].is_linked:
                mat_audit["with_roughness_tex"] += 1
            if bsdf.inputs["Metallic"].is_linked:
                mat_audit["with_metallic_tex"] += 1
            if bsdf.inputs["Normal"].is_linked:
                mat_audit["with_normal_or_bump_tex"] += 1

    # Verify Blender Z-Up vs Three.js Y-Up orientation
    span_x = world_max.x - world_min.x if mesh_objects else 0.0
    span_y = world_max.y - world_min.y if mesh_objects else 0.0
    span_z = world_max.z - world_min.z if mesh_objects else 0.0

    return {
        "blender_version": bpy.app.version_string,
        "object_counts": {
            "total_objects": len(bpy.data.objects),
            "mesh_objects": len(mesh_objects),
            "empty_groups": len([o for o in bpy.data.objects if o.type == "EMPTY"]),
            "unique_mesh_datablocks": len(bpy.data.meshes),
        },
        "geometry_stats": {
            "total_vertices": total_verts,
            "total_edges": total_edges,
            "total_polygons": total_polys,
            "total_triangles": total_tris,
            "non_uniform_scale_objects": non_uniform_scale_count,
        },
        "uv_status": {
            "meshes_with_uv": uv_present,
            "meshes_missing_uv": uv_missing,
            "meshes_with_collapsed_uv": uv_zero_area_meshes,
        },
        "material_pbr_audit": mat_audit,
        "world_bounds_blender_z_up_m": {
            "min": [round(world_min.x, 2), round(world_min.y, 2), round(world_min.z, 2)],
            "max": [round(world_max.x, 2), round(world_max.y, 2), round(world_max.z, 2)],
            "span_xyz_m": [round(span_x, 2), round(span_y, 2), round(span_z, 2)],
            "axis_note": "glTF/Three.js (X=East, Y=Up, Z=South) auto-converts to Blender (X=East, Y=North=-Z_three, Z=Up=Y_three).",
        },
    }


def main():
    args = parse_args()
    clear_scene()
    import_asset(args.input)
    report = inspect_scene()

    if args.save_blend:
        os.makedirs(os.path.dirname(os.path.abspath(args.save_blend)), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.save_blend))
        report["saved_blend"] = os.path.abspath(args.save_blend)

    if args.report:
        os.makedirs(os.path.dirname(os.path.abspath(args.report)), exist_ok=True)
        with open(args.report, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)

    print("BLENDER_AUDIT_JSON_START")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print("BLENDER_AUDIT_JSON_END")


if __name__ == "__main__":
    main()
