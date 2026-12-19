---
name: pbr-material-normal-baking
description: >-
  Use this skill when building Cycles Principled BSDF procedural weathering
  shader graphs, baking Albedo/Roughness/Normal/AO texture maps in Blender GPU,
  normalizing seamless textures, or wiring baked PBR maps back into glTF/Three.js
  for the Taihoku 1940 project.
---

# PBR Material, Weathering Shader & Normal/AO Baking Skill

## Trigger Commands / Phrases
- 「烘焙 PBR 貼圖」「法線貼圖烘焙」「生成 AO 貼圖」「建立磨損髒漬節點」「製作無縫材質」

## Upstream Open-Source References
- Procedural shader & Principled BSDF baking workflows adapted from `RobLe3/cc-blender-skill` (`blender-materials/SKILL.md`) and `TMHSDigital/Blender-Developer-Tools`.

## Taihoku 1940 Historical Color & Roughness Palette (堀込憲二考證)
Never use oversaturated pure colors; preserve desaturated 1940s subtropical humidity patina:
- **辰野紅磚 (`tatsunoBrick`)**: `#8A3E32`, Roughness `0.84–0.92`, subtle white efflorescence & rainwater streaks under cornices.
- **北投窯黃褐十三溝面磚 (`ochreTile13`)**: `#8E7A56`, Roughness `0.72–0.80`, vertical 13-groove micro-normal relief.
- **1940 國防色青灰綠面磚 (`defenseOliveTile`)**: `#666C5B`, Roughness `0.75–0.82` (臺北市役所 / 公會堂).
- **洗石子 (`washedTerrazzo`)**: `#9E9B93`, Roughness `0.82–0.88`, fine mineral speckle + dark lower-wall dampness gradient.
- **氧化銅綠圓頂 (`oxidizedCopper`)**: `#4F7568`, Metallic `0.35–0.45`, Roughness `0.50–0.62`, edge-wear patina mask via `ShaderNodeNewGeometry` (`Pointiness`) + `ShaderNodeAmbientOcclusion`.
- **燻黑日本瓦 (`japaneseBlackTile`)**: `#33363A`, Roughness `0.72–0.82`, subtle moss/soot crevices.

## Cycles GPU PBR Baking Specification (Google Colab L4 / T4 / A100)
1. **Engine & Device**: `scene.render.engine = 'CYCLES'`, enable `OPTIX` (fallback `CUDA` -> `CPU`), `use_denoising = True`.
2. **Required 4-Channel Bake Set** (per landmark atlas or hero building, `2048x2048` for LOD0, `1024x1024` for LOD1):
   - **Albedo (`DIFFUSE`)**: `pass_filter = {'COLOR'}` (disable Direct & Indirect light!), Color Space = `sRGB`, save PNG/WebP.
   - **Roughness (`ROUGHNESS`)**: Color Space = `Non-Color`, save grayscale PNG.
   - **Normal Map (`NORMAL`)**: `normal_space = 'TANGENT'`, swizzle `(+X, +Y, +Z)` (OpenGL convention required by Three.js!), Color Space = `Non-Color`, 16-bit PNG recommended.
   - **Ambient Occlusion (`AO`)**: `samples = 64–128`, Color Space = `Non-Color`, margin `8–16 px` (`margin_type = 'EXTEND'`).
3. **UV Packing Prerequisite**: Every target bake mesh MUST have non-overlapping UV islands inside `[0, 1]` (`uv_layer = 'UVMap_Bake'`, island margin `>= 0.008`) before calling `bpy.ops.object.bake()`.
4. **glTF 2.0 Channel Packing for Three.js**:
   - Pack `R = AO`, `G = Roughness`, `B = Metallic` into a single `ORM` texture (`THREE.MeshStandardMaterial` supports `aoMap`, `roughnessMap`, `metalnessMap` sharing one GPU texture slot!).

## Pre-Bake Gate (0 GPU Waste Rule)
- Always run a single-landmark **Pilot Bake** (e.g., `North_Gate_ChengEn` or `Taihoku_Station_3rdGen` at `1024x1024`, 32 samples) and inspect output maps visually before launching a full 37-landmark batch bake on Colab.
