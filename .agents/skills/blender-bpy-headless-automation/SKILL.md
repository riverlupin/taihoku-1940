---
name: blender-bpy-headless-automation
description: >-
  Use this skill when writing, debugging, or executing Headless Blender Python
  (bpy) scripts for architectural hard-surface refinement, bevel/weighted-normal
  modifiers, bmesh detailing, UV unwrapping, or batch CLI rendering via
  blender --background --python.
---

# Headless Blender Python (`bpy`) Automation Skill

## Trigger Commands / Phrases
- 「寫 bpy 腳本」「無頭 Blender 自動化」「模型倒角補強」「批次展開 UV」「Blender 背景算圖」

## Upstream Open-Source References
- Blender 4.x `bpy` correctness & modifier rules informed by `TMHSDigital/Blender-Developer-Tools`, `ProfRino/Blender-MCP-Assembly-Skill`, and `AuroraRyan0301/Blender-Visualization-Skill`.

## Blender 4.x Headless Safety Rules (Critical!)
1. **CLI Argument Parsing**: Always separate Blender flags from script arguments using `--`:
   ```bash
   blender --background assets_3d/taihoku_1940_calibrated.blend \
     --python scripts/<script_name>.py -- --arg value
   ```
2. **No Viewport Context Assumptions**: Never call `bpy.ops.view3d.*` or assume `bpy.context.area` exists in `--background` mode. Prefer data API (`bpy.data.objects`, `bmesh.new()`, `mesh.modifiers.new()`) over `bpy.ops.*` whenever possible; when `bpy.ops` is unavoidable (e.g., `bpy.ops.uv.smart_project`), explicitly select/activate the object and switch `mode_set(mode='EDIT')` safely with `obj.hide_viewport = False`.
3. **Blender 4.0+ API Breaking Changes Guard**:
   - `mesh.use_auto_smooth` was removed in Blender 4.1+ (still present in 4.0.2 on Ubuntu 24.04); use `hasattr(me, 'use_auto_smooth')` or add a `WeightedNormal` modifier / `Smooth by Angle` node group for cross-version safety (local Ubuntu 4.0.2 ↔ Colab 4.2 LTS).
   - `Principled BSDF` inputs in Blender 4.x use `"Specular IOR Level"`, `"Subsurface Weight"`, `"Coat Weight"`, `"Emission Color"`, and `"Emission Strength"` (NOT legacy 3.x `"Specular"`, `"Subsurface"`, `"Clearcoat"`).
4. **Apply Scale Before Bevel & UV Unwrap**:
   - Objects with non-uniform scale (`sx != sy != sz`, e.g., scaled instanced boxes or Mansard roofs) cause skewed bevels and stretched UVs. Always run `bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)` on unique meshes (after `make_single_user` if shared) before adding `BEVEL` modifiers or running Smart UV Project.
5. **Hard-Surface Architectural Refinement Recipe (`bpy`)**:
   - Add `BEVEL` modifier (`limit_method='ANGLE'`, `angle_limit=math.radians(30)`, `width=0.04`–`0.08`, `segments=2`, `clamp_overlap=True`, `harden_normals=False`).
   - Follow with `WEIGHTED_NORMAL` modifier (`keep_sharp=True`) so low-poly facades catch crisp sunlight highlights along masonry edges without bloating triangle counts.

## Validation Checklist
- Script exits with code `0` under `blender --background --python ...`
- Outputs JSON summary with `before_tris`, `after_tris`, `uv_coverage_pct`, and `saved_blend` path.
- Never claim a GPU render succeeded unless actually executed on a CUDA/OptiX host (local sandbox is CPU-only).
