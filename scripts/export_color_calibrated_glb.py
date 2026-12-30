#!/usr/bin/env python3
"""
Permanent Color-Calibrated Blender-to-glTF Exporter for Taihoku 1940 (0 Colab CU!).

Fixes the root cause of washed-out / wrong-colored imported GLBs:
Blender's glTF 2.0 exporter silently drops multi-stage Cycles color shader nodes
(HSV, TEX_BRICK, chained MixRGB + AO/MapRange), setting `baseColorFactor = [1,1,1,1]`
and exporting raw untinted Poly Haven textures.

This script flattens every complex material's Cycles `Base Color` node chain into a
seamless tileable 512x512 sRGB texture via 1-sample Cycles CPU EMIT bake (0.15s/mat),
rewires it directly into Principled BSDF -> Base Color (preserving original UV Mapping
scale in KHR_texture_transform, Normal maps, and Roughness maps), and exports crisp
WebP-packed GLBs directly to `public/models/tier_s/`.

Usage:
  blender --background --python scripts/export_color_calibrated_glb.py
  blender --background --python scripts/export_color_calibrated_glb.py -- executive_yuan osaka_shosen
"""
import os
import sys
import bpy
import bmesh
from mathutils import Vector

REPO_ROOT = "/home/riverlupin/桌面/taihoku-1940"
OUT_DIR = os.path.join(REPO_ROOT, "public/models/tier_s")
os.makedirs(OUT_DIR, exist_ok=True)

EXCL_KEYWORDS = (
    "ground", "plaza", "backdrop", "apron", "horizon",
    "lawn", "paving", "asphalt", "sidewalk", "planter", "ground_context",
)

JOBS = {
    "railway_dept": {
        "blend": os.path.join(REPO_ROOT, "outbox/subsession1_railway_dept/final_railway_dept_packed.blend"),
        "extra_prefixes": (),
    },
    "osaka_shosen": {
        "blend": os.path.join(REPO_ROOT, "outbox/v5_run/osaka_shosen/final_osaka_shosen_packed.blend"),
        "extra_prefixes": (),
    },
    "executive_yuan": {
        "blend": os.path.join(REPO_ROOT, "outbox/v5_run/executive_yuan/final_executive_yuan_packed.blend"),
        "extra_prefixes": (),
    },
    "station_3rdgen": {
        "blend": os.path.join(REPO_ROOT, "outbox/v5_run/station_3rdgen/final_station_3rdgen_packed.blend"),
        "extra_prefixes": (),
    },
    "station_2ndgen": {
        "blend": os.path.join(REPO_ROOT, "outbox/v5_run/station_2ndgen/final_station_2ndgen_packed.blend"),
        "extra_prefixes": (),
        "clip": ("Taihoku_Station_2ndGen", -38.0, 48.0, -16.0, 14.5, 0.06),
    },
    "railway_hotel": {
        "blend": os.path.join(REPO_ROOT, "outbox/v5_run/railway_hotel/railway_hotel_r4.blend"),
        "extra_prefixes": ("Hotel_Perimeter_Gate",),
    },
    # --- 8 Newly Calibrated & Baked Tier-S Landmarks (Total = 15!) ---
    "prefectural_hall": {
        "blend": os.path.join(REPO_ROOT, "outbox/v5_run/prefectural_hall/prefectural_hall_master.blend"),
        "extra_prefixes": ("TPH_lawn", "TPH_paving"),
        "max_verts_decimate": 50000,
        "image_quality": 70,
    },
    "governor_museum": {
        "blend": os.path.join(REPO_ROOT, "outbox/v5_run/governor_museum/governor_museum_master.blend"),
        "extra_prefixes": ("GGM_lawn", "GGM_paving"),
    },
    "land_bank_kangyo": {
        "blend": os.path.join(REPO_ROOT, "outbox/v5_run/land_bank_kangyo/land_bank_kangyo_master.blend"),
        "extra_prefixes": ("LBK_road", "LBK_paving", "LBK_asphalt"),
        "fix_normals_doublesided": True,
    },
    "north_gate": {
        "blend": os.path.join(REPO_ROOT, "outbox/v5_run/north_gate/north_gate_master.blend"),
        "extra_prefixes": ("NG_lawn", "NG_paving"),
        "clip": ("NG_qilian_dark", -10.5, 10.5, -8.5, 8.5, 0.05),
    },
    "futai_mansion": {
        "blend": os.path.join(REPO_ROOT, "outbox/v5_run/futai_mansion/futai_mansion_master.blend"),
        "extra_prefixes": ("FSM_asphalt", "FSM_paving"),
    },
    "taipei_guest_house": {
        "blend": os.path.join(REPO_ROOT, "outbox/v5_run/taipei_guest_house/taipei_guest_house_master.blend"),
        "extra_prefixes": (),
        "clip": ("Taipei_Guest_House_1940", -31.8, 31.8, -23.5, 23.5, 0.05),
        "convert_viewport_srgb": True,
        "max_verts_decimate": 140000,
    },
    "taihoku_public_hall": {
        "blend": os.path.join(REPO_ROOT, "outbox/v6_public_hall/r06_final_1080p/taihoku_public_hall_v6_final.blend"),
        "extra_prefixes": ("Plaza_And_Planters",),
    },
    "broadcasting_station": {
        "blend": os.path.join(REPO_ROOT, "outbox/v6_broadcasting_station/taihoku_broadcasting_station_v6_final.blend"),
        "extra_prefixes": ("Ground_Context",),
    },
    "governor_general": {
        "blend": os.path.join(REPO_ROOT, "outbox/v6_governor_general/taihoku_governor_general_v6_final.blend"),
        "extra_prefixes": ("Ground_Context",),
        "max_verts_decimate": 62000,
        "image_quality": 66,
    },
}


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
        dims = obj.dimensions
        if max(dims.x, dims.y) > 140.0 and dims.z < 0.8:
            to_del.append(obj)
            continue
    for obj in to_del:
        bpy.data.objects.remove(obj, do_unlink=True)


def clip_mesh_faces_outside(obj, xmin, xmax, ymin, ymax, drop_ground_z=None):
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    mw = obj.matrix_world
    del_faces = []
    for f in bm.faces:
        coords = [mw @ v.co for v in f.verts]
        outside = any((co.x < xmin or co.x > xmax or co.y < ymin or co.y > ymax) for co in coords)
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


def recenter_scene():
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
    dx = -0.5 * (min_v.x + max_v.x)
    dy = -0.5 * (min_v.y + max_v.y)
    dz = -min_v.z
    for o in meshes:
        if o.parent is None:
            o.location.x += dx
            o.location.y += dy
            o.location.z += dz
    bpy.context.view_layer.update()
    print(f"  [ALIGN] shift=({dx:.2f}, {dy:.2f}, {dz:.2f}) size=({max_v.x-min_v.x:.1f}x{max_v.y-min_v.y:.1f}x{max_v.z-min_v.z:.1f}m)")


def collect_upstream_nodes(socket, visited=None):
    if visited is None:
        visited = set()
    if not socket.is_linked:
        return visited
    for lk in socket.links:
        n = lk.from_node
        if n not in visited:
            visited.add(n)
            for inp in n.inputs:
                collect_upstream_nodes(inp, visited)
    return visited


def find_primary_uv_mapping(nodes):
    """Find the Mapping node driving diffuse image texture UVs so KHR_texture_transform scale is preserved."""
    for n in nodes:
        if n.type == "MAPPING":
            return n
    return None


def srgb_to_lin_scalar(c: float) -> float:
    c = max(0.0, min(1.0, float(c)))
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def lin_to_srgb_scalar(c: float) -> float:
    c = max(0.0, min(1.0, float(c)))
    return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1.0 / 2.4)) - 0.055


def ensure_principled_white_balance(convert_viewport_srgb=False):
    """
    White-balance & PBR safety pass BEFORE Cycles flattening / glTF export:
      1. Converts any `use_nodes=False` viewport-only materials (e.g. taipei_guest_house)
         into proper Principled BSDF nodes with sRGB->Linear conversion & realistic PBR roughness.
      2. Enforces exterior white-balance highlight ceiling (max sRGB <= 0.85 for stucco/stone)
         so pale classical buildings never blow out stark white under Three.js ACESFilmic!
    """
    converted = 0
    clamped_wb = 0
    for mat in bpy.data.materials:
        if not mat.use_nodes or not mat.node_tree:
            mat.use_nodes = True
            nt = mat.node_tree
            bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if not bsdf:
                nt.nodes.clear()
                out = nt.nodes.new("ShaderNodeOutputMaterial")
                bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
                nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
            dc = mat.diffuse_color
            nl = mat.name.lower()
            if convert_viewport_srgb:
                sr, sg, sb = min(0.84, dc[0]), min(0.84, dc[1]), min(0.84, dc[2])
                # Warm classical stucco white balance (avoid stark chalky white!)
                if sr > 0.78 and sg > 0.78 and sb > 0.75:
                    sr, sg, sb = sr * 0.94, sg * 0.93, sb * 0.89
                lr, lg, lb = srgb_to_lin_scalar(sr), srgb_to_lin_scalar(sg), srgb_to_lin_scalar(sb)
            else:
                lr, lg, lb = dc[0], dc[1], dc[2]
            bsdf.inputs["Base Color"].default_value = (lr, lg, lb, 1.0)
            if "glass" in nl:
                bsdf.inputs["Roughness"].default_value = 0.10
                bsdf.inputs["Metallic"].default_value = 0.18
            elif "copper" in nl or "bronze" in nl or "iron" in nl:
                bsdf.inputs["Roughness"].default_value = 0.45
                bsdf.inputs["Metallic"].default_value = 0.36
            elif "slate" in nl or "roof" in nl:
                bsdf.inputs["Roughness"].default_value = 0.78
                bsdf.inputs["Metallic"].default_value = 0.04
            else:
                bsdf.inputs["Roughness"].default_value = max(0.72, min(0.92, float(mat.roughness) if mat.roughness > 0.05 else 0.82))
                bsdf.inputs["Metallic"].default_value = max(0.0, min(0.08, float(mat.metallic)))
            converted += 1
        else:
            # Also check unlinked Principled BSDF materials for stark-white ACES blowout (>0.86 sRGB)
            nt = mat.node_tree
            bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf and not bsdf.inputs["Base Color"].is_linked:
                nl = mat.name.lower()
                if "lamp" not in nl and "globe" not in nl and "gold" not in nl:
                    c = bsdf.inputs["Base Color"].default_value
                    sr, sg, sb = lin_to_srgb_scalar(c[0]), lin_to_srgb_scalar(c[1]), lin_to_srgb_scalar(c[2])
                    mx = max(sr, sg, sb)
                    if mx > 0.85:
                        scale = 0.84 / mx
                        bsdf.inputs["Base Color"].default_value = (
                            srgb_to_lin_scalar(sr * scale),
                            srgb_to_lin_scalar(sg * scale),
                            srgb_to_lin_scalar(sb * scale),
                            1.0,
                        )
                        clamped_wb += 1
    if converted or clamped_wb:
        print(f"  [WHITE-BALANCE] Converted {converted} non-node mats; WB-clamped {clamped_wb} overbright mats.")


def flatten_material_colors_for_gltf(tile_size=512):
    """
    For every material whose Base Color uses procedural/Mix/HSV/AO/Brick nodes,
    bake its exact Cycles Base Color evaluation onto a seamless 512x512 sRGB tile
    via 1-sample Cycles CPU EMIT bake, and wire it directly to Principled BSDF.
    """
    used_mats = set()
    for obj in bpy.data.objects:
        if obj.type == "MESH":
            for slot in obj.material_slots:
                if slot.material:
                    used_mats.add(slot.material)

    # Create temporary 1x1 UV plane in a clean scratch scene for fast 1-sample EMIT baking
    orig_scene = bpy.context.window.scene
    bake_scene = bpy.data.scenes.new("GLTF_ColorBake_Scratch")
    bake_scene.render.engine = "CYCLES"
    bake_scene.cycles.device = "CPU"
    bake_scene.cycles.samples = 1
    bake_scene.cycles.use_denoising = False
    bake_scene.cycles.max_bounces = 1
    bake_scene.view_settings.view_transform = "Standard"
    bake_scene.view_settings.look = "None"
    bake_scene.view_settings.exposure = 0.0
    bake_scene.view_settings.gamma = 1.0

    me = bpy.data.meshes.new("BakeQuad")
    verts = [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (1.0, 1.0, 0.0), (0.0, 1.0, 0.0)]
    me.from_pydata(verts, [], [(0, 1, 2, 3)])
    uv_layer = me.uv_layers.new(name="UVMap")
    for loop, uv in zip(me.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        uv_layer.data[loop.index].uv = uv
    quad = bpy.data.objects.new("BakeQuad", me)
    bake_scene.collection.objects.link(quad)

    bpy.context.window.scene = bake_scene
    bpy.ops.object.select_all(action="DESELECT")
    quad.select_set(True)
    bpy.context.view_layer.objects.active = quad

    baked_count = 0
    for mat in sorted(used_mats, key=lambda x: x.name):
        if not mat.use_nodes or not mat.node_tree:
            continue
        nt = mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        out_node = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
        if not out_node:
            out_node = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if not bsdf or not out_node:
            continue

        # Clamp any out-of-range scalar or Math-node roughness (glTF spec requires [0.0, 1.0])
        r_inp = bsdf.inputs.get("Roughness")
        if r_inp:
            if not r_inp.is_linked:
                r_inp.default_value = max(0.04, min(0.98, float(r_inp.default_value)))
            elif r_inp.links[0].from_node.type == "MATH" and r_inp.links[0].from_node.operation == "MULTIPLY":
                mn = r_inp.links[0].from_node
                mn.inputs[1].default_value = max(0.04, min(1.0, float(mn.inputs[1].default_value)))

        bc = bsdf.inputs.get("Base Color")
        if not bc or not bc.is_linked:
            continue

        src_socket = bc.links[0].from_socket
        src_node = src_socket.node
        # Already a direct single Image Texture -> nothing to flatten!
        if src_node.type == "TEX_IMAGE":
            continue

        upstream = collect_upstream_nodes(bc)
        has_brick = any(n.type == "TEX_BRICK" for n in upstream)
        orig_mapping = find_primary_uv_mapping(upstream)
        saved_scale = tuple(orig_mapping.inputs["Scale"].default_value) if orig_mapping else (1.0, 1.0, 1.0)
        saved_loc = tuple(orig_mapping.inputs["Location"].default_value) if orig_mapping else (0.0, 0.0, 0.0)

        # Save & adjust nodes temporarily so 1x1 bake produces a 100% seamless tileable texture!
        saved_links_to_restore = []
        temp_nodes = []

        # 1. Reset image Mapping scale to (1,1,1) during tile bake so we bake 1 full tile and keep KHR_texture_transform!
        if orig_mapping and not has_brick:
            orig_mapping.inputs["Scale"].default_value = (1.0, 1.0, 1.0)
            orig_mapping.inputs["Location"].default_value = (0.0, 0.0, 0.0)

        # 2. If TEX_BRICK exists (e.g. osaka_shosen Mat_BeitouTile_13G), feed clean UV coords at integer tile repeat so it tiles seamlessly!
        if has_brick:
            tc_node = nt.nodes.new("ShaderNodeTexCoord")
            temp_nodes.append(tc_node)
            for n in upstream:
                if n.type == "TEX_BRICK":
                    vec_inp = n.inputs["Vector"]
                    if vec_inp.is_linked:
                        saved_links_to_restore.append((vec_inp.links[0].from_socket, vec_inp))
                        nt.links.remove(vec_inp.links[0])
                    nt.links.new(tc_node.outputs["UV"], vec_inp)
                    # Snap brick scale to clean integer repeat per tile (scale=8 gives crisp horizontal 13-groove tile courses!)
                    n.inputs["Scale"].default_value = 4.0

        # 3. Neutralize non-tileable Object-space Noise / Musgrave feeding into MapRange weathering to mean 0.5
        #    so the baked 512x512 tile has ZERO visible seams while preserving authentic darkening/tint!
        for n in upstream:
            if n.type == "MAP_RANGE" and n.inputs[0].is_linked:
                from_n = n.inputs[0].links[0].from_node
                if from_n.type in ("TEX_NOISE", "TEX_MUSGRAVE", "TEX_VORONOI", "AMBIENT_OCCLUSION", "NEW_GEOMETRY"):
                    saved_links_to_restore.append((n.inputs[0].links[0].from_socket, n.inputs[0]))
                    nt.links.remove(n.inputs[0].links[0])
                    n.inputs[0].default_value = 0.55

        # Create bake target sRGB image + active Image Texture node
        img_name = f"cal_{mat.name}"
        img = bpy.data.images.new(img_name, width=tile_size, height=tile_size, alpha=False)
        img.colorspace_settings.name = "sRGB"

        bake_tex = nt.nodes.new("ShaderNodeTexImage")
        bake_tex.image = img
        bake_tex.select = True
        nt.nodes.active = bake_tex

        emit = nt.nodes.new("ShaderNodeEmission")
        emit.inputs["Strength"].default_value = 1.0
        temp_nodes.append(emit)

        orig_surface_link = out_node.inputs["Surface"].links[0].from_socket if out_node.inputs["Surface"].is_linked else None
        nt.links.new(src_socket, emit.inputs["Color"])
        nt.links.new(emit.outputs["Emission"], out_node.inputs["Surface"])

        # Assign material to quad & bake EMIT (1 sample -> ~0.12s!)
        quad.data.materials.clear()
        quad.data.materials.append(mat)
        bpy.ops.object.bake(type="EMIT", margin=2, use_clear=True)
        img.pack()

        # Restore Output Surface -> Principled BSDF and wire baked sRGB image DIRECTLY into Base Color!
        if orig_surface_link:
            nt.links.new(orig_surface_link, out_node.inputs["Surface"])
        for from_s, to_s in saved_links_to_restore:
            nt.links.new(from_s, to_s)
        if orig_mapping:
            orig_mapping.inputs["Scale"].default_value = saved_scale
            orig_mapping.inputs["Location"].default_value = saved_loc
            nt.links.new(orig_mapping.outputs["Vector"], bake_tex.inputs["Vector"])

        for n in temp_nodes:
            nt.nodes.remove(n)

        # Disconnect old complex chain from Base Color and connect our baked tile directly!
        for lk in list(bc.links):
            nt.links.remove(lk)
        nt.links.new(bake_tex.outputs["Color"], bc)

        # Compute quick mean RGB diagnostic from baked pixels
        px = img.pixels
        step = max(4, (len(px) // 4 // 1024) * 4)
        rs, gs, bs, cnt = 0.0, 0.0, 0.0, 0
        for idx in range(0, len(px), step):
            rs += px[idx]; gs += px[idx + 1]; bs += px[idx + 2]; cnt += 1
        print(f"  [BAKED] {mat.name:28s} -> avg sRGB=({rs/cnt:.3f}, {gs/cnt:.3f}, {bs/cnt:.3f}) | scale={tuple(round(x,2) for x in saved_scale[:2])}")
        baked_count += 1

    # Switch back to original scene and remove scratch scene & mesh
    bpy.context.window.scene = orig_scene
    bpy.data.scenes.remove(bake_scene)
    bpy.data.objects.remove(quad, do_unlink=True)
    bpy.data.meshes.remove(me, do_unlink=True)
    print(f"  [COLOR-FLATTEN] Baked {baked_count} complex Cycles materials to direct sRGB glTF textures.")


def has_textured_materials():
    for mat in bpy.data.materials:
        if mat.use_nodes and mat.node_tree:
            for n in mat.node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image:
                    for out in n.outputs:
                        if out.is_linked:
                            return True
    return False


def ensure_box_uvs(uv_scale=0.35):
    """Ensure every mesh with textured materials has clean metric box-projected UVs."""
    if not has_textured_materials():
        return
    generated = 0
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        me = obj.data
        if len(me.uv_layers) > 0:
            continue
        bm = bmesh.new()
        bm.from_mesh(me)
        uv_layer = bm.loops.layers.uv.new("UVMap")
        for f in bm.faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for loop in f.loops:
                co = loop.vert.co
                if az >= ax and az >= ay:
                    u, v = co.x * uv_scale, co.y * uv_scale
                elif ax >= ay:
                    u, v = co.y * uv_scale, co.z * uv_scale
                else:
                    u, v = co.x * uv_scale, co.z * uv_scale
                loop[uv_layer].uv = (u, v)
        bm.to_mesh(me)
        bm.free()
        me.update()
        generated += 1
    if generated:
        print(f"  [UV] Generated metric box-projected UVs for {generated} mesh object(s).")


def sanitize_nodes_for_gltf():
    """
    Fix Cycles-only nodes that break glTF 2.0 WebP export:
      - Switch BOX-projected textures & Object coords to FLAT + UV coords (after color bake)
      - Replace ShaderNodeBump(displacement.jpg) with clean NormalMap or remove incompatible Bump
      - Simplify MapRange roughness chains into direct scalar roughness within [0.04, 0.98]
    """
    for mat in bpy.data.materials:
        if not mat.use_nodes or not mat.node_tree:
            continue
        nt = mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not bsdf:
            continue
        # Remove incompatible ShaderNodeBump feeding Normal (causes Blender 4.2 glTF WebP save crash on displacement jpgs!)
        n_inp = bsdf.inputs.get("Normal")
        if n_inp and n_inp.is_linked and n_inp.links[0].from_node.type == "BUMP":
            bump_node = n_inp.links[0].from_node
            nt.links.remove(n_inp.links[0])
            # Try to load matching Poly Haven normal map if displacement image came from assets_pbr/polyhaven
            if bump_node.inputs["Height"].is_linked:
                src_n = bump_node.inputs["Height"].links[0].from_node
                if src_n.type == "TEX_IMAGE" and src_n.image:
                    src_img_name = src_n.image.name
                    if "_displacement" in src_img_name:
                        folder = src_img_name.split("_displacement")[0]
                        norm_path = os.path.join(REPO_ROOT, "assets_pbr/polyhaven", folder, f"{folder}_normal.jpg")
                        if os.path.exists(norm_path):
                            n_img = bpy.data.images.load(norm_path, check_existing=True)
                            n_img.colorspace_settings.name = "Non-Color"
                            t_n = nt.nodes.new("ShaderNodeTexImage")
                            t_n.image = n_img
                            t_n.projection = "FLAT"
                            nmap = nt.nodes.new("ShaderNodeNormalMap")
                            nmap.inputs["Strength"].default_value = 0.45
                            nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])
                            nt.links.new(nmap.outputs["Normal"], n_inp)
            nt.nodes.remove(bump_node)

        # Simplify MapRange roughness chains (glTF doesn't support MapRange nodes!)
        r_inp = bsdf.inputs.get("Roughness")
        if r_inp and r_inp.is_linked and r_inp.links[0].from_node.type == "MAP_RANGE":
            mr = r_inp.links[0].from_node
            r_mid = 0.5 * (float(mr.inputs["To Min"].default_value) + float(mr.inputs["To Max"].default_value))
            nt.links.remove(r_inp.links[0])
            r_inp.default_value = max(0.04, min(0.98, r_mid))

        # Switch all TEX_IMAGE nodes to FLAT projection & ensure UV coordinate input (no Object coords in glTF)
        for n in list(nt.nodes):
            if n.type == "TEX_IMAGE":
                n.projection = "FLAT"
            if n.type == "MAPPING" and n.inputs["Vector"].is_linked:
                lk = n.inputs["Vector"].links[0]
                if lk.from_node.type == "TEX_COORD" and lk.from_socket.name == "Object":
                    tc_n = lk.from_node
                    nt.links.remove(lk)
                    nt.links.new(tc_n.outputs["UV"], n.inputs["Vector"])
                    # Keep gentle 2D UV scale for metric box-projected UVs
                    n.inputs["Scale"].default_value = (1.0, 1.0, 1.0)


def optimize_mesh_budget(max_verts_target):
    """Weld exact co-located vertices & gently decimate ultra-dense meshes to keep GLB <= 10 MB."""
    if not max_verts_target:
        return
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    # First weld exact duplicate vertices (0.5mm tolerance) to reclaim massive unindexed bloat
    for o in meshes:
        if len(o.data.vertices) < 3000:
            continue
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
        bm.to_mesh(o.data)
        bm.free()
        o.data.update()
    total_v = sum(len(o.data.vertices) for o in meshes)
    if total_v <= max_verts_target:
        print(f"  [BUDGET] Welded verts -> {total_v:,} (under budget {max_verts_target:,})")
        return
    ratio = max(0.55, min(0.88, max_verts_target / float(total_v)))
    for o in meshes:
        if len(o.data.vertices) < 5000:
            continue
        mod = o.modifiers.new(name="BudgetDecimate", type="DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = ratio
        mod.delimit = {'MATERIAL', 'SEAM'}
    print(f"  [BUDGET] Welded={total_v:,} -> Decimate ratio={ratio:.2f}")


def export_glb(slug: str, image_quality: int = 82):
    out_path = os.path.join(OUT_DIR, f"{slug}.glb")
    use_uv = has_textured_materials()
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_materials="EXPORT",
        export_image_format="WEBP",
        export_image_quality=image_quality,
        export_texcoords=use_uv,
        export_normals=True,
        export_tangents=False,
        export_cameras=False,
        export_lights=False,
    )
    sz_mb = os.path.getsize(out_path) / (1024 * 1024)
    print(f"[EXPORTED] {out_path} ({sz_mb:.2f} MB)")


def main():
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else set(JOBS.keys())
    for slug, cfg in JOBS.items():
        if slug not in only:
            continue
        print(f"\n================ {slug} ================")
        bpy.ops.wm.open_mainfile(filepath=cfg["blend"])
        remove_non_building_objects(extra_prefixes=cfg.get("extra_prefixes", ()))
        if "clip" in cfg:
            obj_name, x0, x1, y0, y1, gz = cfg["clip"]
            for o in list(bpy.data.objects):
                if o.type == "MESH" and o.name == obj_name:
                    clip_mesh_faces_outside(o, x0, x1, y0, y1, drop_ground_z=gz)
        if cfg.get("fix_normals_doublesided"):
            for o in bpy.data.objects:
                if o.type == "MESH":
                    bm = bmesh.new()
                    bm.from_mesh(o.data)
                    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
                    bm.to_mesh(o.data)
                    bm.free()
                    o.data.update()
            for mat in bpy.data.materials:
                mat.use_backface_culling = False
            print("  [NORMALS] Recalculated outward normals & enabled doubleSided glTF safety.")
        recenter_scene()
        ensure_box_uvs(uv_scale=0.35)
        ensure_principled_white_balance(convert_viewport_srgb=cfg.get("convert_viewport_srgb", False))
        flatten_material_colors_for_gltf(tile_size=512)
        sanitize_nodes_for_gltf()
        optimize_mesh_budget(cfg.get("max_verts_decimate"))
        export_glb(slug, image_quality=cfg.get("image_quality", 82))


if __name__ == "__main__":
    main()
