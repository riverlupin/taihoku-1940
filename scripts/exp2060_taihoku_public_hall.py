"""
Taihoku Public Hall / 臺北公會堂 (中山堂, 1936 Ide Kaoru / 井手薰)
FAIR RTX 2060 Controlled Experiment (Arm A: R1–R4 vs Arm B: R5–R8)
- ZERO artificial withholding! ALL 1936 architectural details + Linear-calibrated
  packed 2K Poly Haven CC0 PBR textures (Albedo + Normal + Roughness) enabled from R1!
- Every single round is built cleanly, packed into its own versioned .blend,
  sent to GimoCenter RTX 2060 6GB OptiX via submit_2060.py (--view active),
  and visually inspected before editing the script for the next genuine defect-fix round!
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
import sculpt_v5_taihoku_public_hall as base_ph

PBR_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "assets_pbr", "polyhaven"))


def srgb_to_lin(rgb):
    """Convert sRGB (0..1) triple to Linear RGB for Blender Principled BSDF (fixes washed-out AgX!)."""
    def f(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (f(rgb[0]), f(rgb[1]), f(rgb[2]), 1.0)


def load_img(rel_path, colorspace='sRGB'):
    full = os.path.join(PBR_ROOT, rel_path)
    if not os.path.exists(full):
        return None
    img = bpy.data.images.load(full, check_existing=True)
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    return img


def build_pbr_materials():
    """
    Create 12 Linear-calibrated, 2K Poly Haven CC0 PBR materials with Box-Projected
    Object-Space mapping so bricks, wash-stone, granite, copper & wood render crisp
    on GimoCenter RTX 2060 OptiX AgX with ZERO stretched UVs and ZERO washed-out highlights!
    """
    # (name, sRGB_tint, rough, metal, pbr_folder, scale, mix_fac, bump_str, coat)
    # REAL-PHOTO VERIFIED PALETTE (cross-checked across photos 11, 12, 13, 14, 18, 31 & 38!)
    # Unified warm-olive Beitou defense-color scratch tiles (#9B9379) + pale cream-olive wash-stone (#CBC6A8)!
    specs = [
        ("Beitou_DefenseTile",  (0.55, 0.53, 0.42), 0.78, 0.00, "red_brick",       0.65, 0.85, 0.82, 0.0),  # 0: 北投淺綠卡其國防色十三溝面磚 (exact photo 12/31/38!)
        ("WashStone_Podium",    (0.79, 0.78, 0.66), 0.76, 0.00, "washed_stucco",   0.35, 0.75, 0.38, 0.0),  # 1: 1F 淺灰黃米白方塊洗石子 (exact photo 12/38!)
        ("Terracotta_Relief",   (0.64, 0.27, 0.16), 0.68, 0.00, "red_brick",       0.75, 0.82, 0.52, 0.0),  # 2: 橘紅筒瓦壓頂／菱形方勝／花磚腰帶
        ("Glazed_GreenTile",    (0.06, 0.34, 0.17), 0.14, 0.05, "black_slate",     0.80, 0.90, 0.32, 0.90), # 3: 亮面深翠綠中式琉璃瓦雨庇 (photo 18!)
        ("Roof_SageMetal",      (0.24, 0.42, 0.30), 0.44, 0.32, "oxidized_copper", 0.18, 0.78, 0.34, 0.0),  # 4: 青灰綠站縫金屬大屋頂
        ("Concrete_Trim",       (0.66, 0.64, 0.54), 0.78, 0.00, "washed_stucco",   0.50, 0.78, 0.32, 0.0),  # 5: 淺米灰斬石子窗框／淺浮雕鳳梨紋
        ("Bronze_SteelFrame",   (0.16, 0.18, 0.16), 0.42, 0.55, None,              1.00, 1.00, 0.00, 0.0),  # 6: 深灰綠鋼窗框與 2F 雨庇邊緣 (photo 38!)
        ("Glass_Dark",          (0.04, 0.08, 0.12), 0.05, 0.15, None,              1.00, 1.00, 0.00, 0.90), # 7: 深色反光玻璃
        ("Granite_Plaza",       (0.45, 0.46, 0.44), 0.82, 0.00, "gray_granite",    0.25, 0.70, 0.38, 0.0),  # 8: 廣場花崗石地坪
        ("Recess_Shadow",       (0.02, 0.02, 0.03), 0.96, 0.00, None,              1.00, 1.00, 0.00, 0.0),  # 9: 深陰影內凹
        ("Lantern_AmberGlass",  (0.68, 0.74, 0.78), 0.35, 0.00, None,              1.00, 1.00, 0.00, 0.0),  # 10: 車寄四柱淺藍灰霧面格紋壁燈 (photo 38!)
        ("Stucco_Ceiling",      (0.78, 0.78, 0.73), 0.84, 0.00, "washed_stucco",   0.40, 0.78, 0.22, 0.0),  # 11: 車寄拱頂天花板
        ("Beitou_2F_DarkBrown", (0.55, 0.53, 0.42), 0.78, 0.00, "red_brick",       0.65, 0.85, 0.82, 0.0),  # 12: 統一為北投面磚
    ]

    mats = []
    for name, srgb_col, rough, metal, folder, scale, mix_fac, bump_str, coat in specs:
        m = bpy.data.materials.new(name)
        lin_col = srgb_to_lin(srgb_col)
        m.diffuse_color = lin_col
        m.roughness = rough
        m.metallic = metal
        m.use_nodes = True
        nt = m.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = lin_col
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
        if coat > 0.0 and "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = coat
            bsdf.inputs["Coat Roughness"].default_value = 0.08
        if name == "Lantern_AmberGlass" and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = 0.0  # Daytime frosted blue-grey lattice sconce (photo 38!)

        if folder:
            tc = nt.nodes.new("ShaderNodeTexCoord")
            mp = nt.nodes.new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = (scale, scale, scale)
            nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

            # Albedo texture tinted cleanly to our historically verified linear color
            img_alb = load_img(f"{folder}/{folder}_albedo.jpg", 'sRGB')
            if img_alb:
                t_alb = nt.nodes.new("ShaderNodeTexImage")
                t_alb.image = img_alb
                t_alb.projection = 'BOX'
                t_alb.projection_blend = 0.20
                nt.links.new(mp.outputs["Vector"], t_alb.inputs["Vector"])

                # Desaturate source brick to pure luminance texture & MULTIPLY with calibrated historical hue!
                # This preserves crisp brick-to-brick & mortar variation WITHOUT warm red-brick bleed!
                hsv = nt.nodes.new("ShaderNodeHueSaturation")
                hsv.inputs["Saturation"].default_value = 0.05 if name in ("Beitou_DefenseTile", "Beitou_2F_DarkBrown") else 0.35
                hsv.inputs["Value"].default_value = 1.45 if name in ("Beitou_DefenseTile", "Beitou_2F_DarkBrown") else 1.25
                nt.links.new(t_alb.outputs["Color"], hsv.inputs["Color"])

                mix = nt.nodes.new("ShaderNodeMix")
                mix.data_type = 'RGBA'
                mix.blend_type = 'MULTIPLY'
                mix.inputs["Factor"].default_value = 0.92
                nt.links.new(hsv.outputs["Color"], mix.inputs["A"])
                mix.inputs["B"].default_value = lin_col
                nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])

            # Roughness map modulated
            img_rgh = load_img(f"{folder}/{folder}_roughness.jpg", 'Non-Color')
            if img_rgh:
                t_rgh = nt.nodes.new("ShaderNodeTexImage")
                t_rgh.image = img_rgh
                t_rgh.projection = 'BOX'
                t_rgh.projection_blend = 0.20
                nt.links.new(mp.outputs["Vector"], t_rgh.inputs["Vector"])
                mr = nt.nodes.new("ShaderNodeMapRange")
                mr.inputs["To Min"].default_value = max(0.08, rough - 0.14)
                mr.inputs["To Max"].default_value = min(0.96, rough + 0.14)
                nt.links.new(t_rgh.outputs["Color"], mr.inputs["Value"])
                nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

            # Normal / Bump from real scanned Poly Haven displacement/normal!
            img_disp = load_img(f"{folder}/{folder}_displacement.jpg", 'Non-Color')
            if img_disp and bump_str > 0.0:
                t_d = nt.nodes.new("ShaderNodeTexImage")
                t_d.image = img_disp
                t_d.projection = 'BOX'
                t_d.projection_blend = 0.20
                nt.links.new(mp.outputs["Vector"], t_d.inputs["Vector"])
                bump = nt.nodes.new("ShaderNodeBump")
                bump.inputs["Strength"].default_value = bump_str
                bump.inputs["Distance"].default_value = 0.04
                nt.links.new(t_d.outputs["Color"], bump.inputs["Height"])
                nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

        mats.append(m)
    return mats


def setup_locked_camera(scene, view_preset="se_hero_locked"):
    cam_d = bpy.data.cameras.new("LockedHeroCam")
    cam_o = bpy.data.objects.new("LockedHeroCam", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o
    cam_d.clip_end = 800.0

    presets = {
        # Locked SE 3/4 Hero framing East Triple-Arch Porte-Cochère + 6 Moorish Arches + South Flank + Roof!
        "se_hero_locked":  ((96.0, -56.0, 21.0), (14.0, -2.0, 10.2), 36),
        "east_front":      ((110.0, 0.0, 13.5),  (32.0, 0.0, 11.2),  38),
        "ne_hero":         ((92.0, 62.0, 22.0),  (10.0, 2.0, 10.2),  36),
        "closeup_gable":   ((66.0, -10.0, 15.2), (34.0, 0.0, 15.4),  44),
        "sw_west_rear":    ((-88.0, -68.0, 30.0),(-14.0, -2.0, 10.0),36),
    }
    loc, tgt, lens = presets[view_preset]
    cam_d.lens = lens
    cam_o.location = Vector(loc)
    cam_o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return cam_o


def apply_round_refinements(bm, round_num):
    """
    GENUINE visual-critique refinements added ONLY after inspecting each round's actual
    RTX 2060 OptiX render! Round 1 starts ALL-OUT (no artificial handicap).
    Subsequent rounds (R2..R8) will append real defect fixes discovered from 2060 PNGs.
    """
    # Base ALL-OUT full-detail build (Tier-2 blocking bug already fixed, ALL ornaments active from R1!)
    base_ph.build_taihoku_public_hall(bm, target_round=8)


def configure_cycles_nishita(scene, samples=28, res_x=1280, res_y=720):
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.025
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        pass
    scene.view_settings.exposure = -3.1  # Crisp neutral midday Taipei daylight (zero warm washout!)
    if not scene.world:
        scene.world = bpy.data.worlds.new("TaihokuSky")
    scene.world.use_nodes = True
    nt = scene.world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.85
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = 'NISHITA'
    sky.sun_disc = True
    sky.sun_elevation = math.radians(52.0)  # Clean midday blue sky matching photo 11!
    sky.sun_rotation = math.radians(135.0)
    sky.air_density = 1.00
    sky.dust_density = 0.85
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, default=1)
    ap.add_argument("--camera", type=str, default="se_hero_locked")
    ap.add_argument("--out-blend", type=str, required=True)
    ap.add_argument("--render-png", type=str, default="")
    ap.add_argument("--size", choices=["720p", "1080p"], default="720p")
    ap.add_argument("--samples", type=int, default=28)
    args = ap.parse_args(argv)

    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    rx, ry = (1280, 720) if args.size == "720p" else (1920, 1080)
    configure_cycles_nishita(scene, samples=args.samples, res_x=rx, res_y=ry)

    mats = build_pbr_materials()

    bm = bmesh.new()
    apply_round_refinements(bm, args.round)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(f"Taihoku_Public_Hall_Exp2060_R{args.round}")
    bm.to_mesh(mesh)
    v_cnt, f_cnt = len(bm.verts), len(bm.faces)
    bm.free()

    for m in mats:
        mesh.materials.append(m)
    obj = bpy.data.objects.new(f"Taihoku_Public_Hall_Exp2060_R{args.round}", mesh)
    scene.collection.objects.link(obj)

    setup_locked_camera(scene, args.camera)

    # Pack ALL 2K Poly Haven PBR textures directly into the .blend for GimoCenter RTX 2060!
    bpy.ops.file.pack_all()
    os.makedirs(os.path.dirname(os.path.abspath(args.out_blend)), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=args.out_blend)
    t_build = time.time() - t0
    sz_mb = os.path.getsize(args.out_blend) / (1024 * 1024)
    print(f"[EXP-R{args.round}] Built {v_cnt:,} verts, {f_cnt:,} faces | Packed .blend={sz_mb:.2f} MB in {t_build:.2f}s -> {args.out_blend}")

    if args.render_png:
        tr0 = time.time()
        os.makedirs(os.path.dirname(os.path.abspath(args.render_png)), exist_ok=True)
        scene.render.filepath = args.render_png
        bpy.ops.render.render(write_still=True)
        print(f"[EXP-R{args.round}] Rendered {args.size} ({args.samples} spp) in {time.time()-tr0:.2f}s -> {args.render_png}")


if __name__ == "__main__":
    main()
