---
name: taihoku-3d-xyz-calibration
description: >-
  Use this skill when auditing, calibrating, or exporting 3D coordinates (X/Y/Z),
  fixing road-vs-building overlaps or Z-fighting, converting Three.js Y-Up scenes
  to Blender Z-Up (.glb/.blend), or enforcing single-source-of-truth urban grid
  alignment in the Taihoku 1940 project.
---

# Taihoku 1940 3D Modeling Automation & XYZ Calibration Skill

## Trigger Commands / Phrases
- 「校正 XYZ」「檢查道路建築偏移」「重新對齊街廓」「匯出 GLB 給 Blender」「修復路面 Z-fighting」

## Upstream Open-Source References
- Three.js ↔ Blender WebGL Pipeline patterns adapted from `freshtechbro/claudedesignskills` (`blender-web-pipeline/SKILL.md`).
- Project Single Source of Truth: [roadNetwork.ts](../../../src/engine/roadNetwork.ts) & [spatialData.ts](../../../src/engine/spatialData.ts).

## Coordinate System Contract (Mandatory)
| System | East (+E) | North (+N) | Up (+U) | Scale |
| :--- | :---: | :---: | :---: | :---: |
| **Three.js / glTF 2.0 (WebGL)** | `+X` | `-Z` | `+Y` | `1.0 unit = 1.0 m` |
| **Blender 4.x (`bpy`)** | `+X` | `+Y` (`-Z_three`) | `+Z` (`+Y_three`) | `1.0 unit = 1.0 m` |

- **NEVER** swap axes manually after `bpy.ops.import_scene.gltf()`; Blender's glTF 2.0 importer performs exact `(x, y, z)_three -> (x, -z, y)_blend` conversion automatically.
- **NEVER** hardcode flat `cityBlocks` coordinates; every street frontage MUST query `getRoadCenterXAtZ()`, `getRoadCenterZAtX()`, `getRoadHeadingRad()`, and pass `isOBBClearOfCorridors(x, z, w, d, rotY, true, 0.3)` from `src/engine/roadNetwork.ts`.

## Vertical Y-Axis Tiering (Anti-Z-Fighting Rules)
- Basin floor: `-0.160 m` | Urban disk: `0.000 m`
- Sidewalks: `0.036 – 0.048 m` (strictly below asphalt)
- Alleys: `0.056 – 0.058 m` | E-W Cross Streets & Back-Station: `0.066 – 0.068 m`
- N-S Avenues: `0.074 – 0.076 m` | Ketagalan Blvd: `0.080 m`
- West / East / North San-sen-dō: `0.084 / 0.092 / 0.100 m`
- Roundabouts: `0.108 m` | Railway Ballast: `0.116 m` | Sleepers: `0.140 m` | Steel Rails: `0.210 m`
- All architectural geometry bases MUST sit at `minY >= 0.000 m` (compensate `ExtrudeGeometry` `bevelSize` via `geo.translate(0, bevelSize, ...)`).

## Execution & Verification SOP
1. Run unit tests & TypeScript check:
   ```bash
   npx tsx --test src/engine/spatialData.test.ts && npm run lint
   ```
2. Run headless XYZ offset audit & export calibrated GLB:
   ```bash
   npx tsx scripts/audit_xyz_and_export_glb.ts \
     --report-json assets_3d/xyz_audit_after.json \
     --export-glb assets_3d/taihoku_1940_calibrated.glb
   ```
3. Verify zero collisions (`asphaltCollisions === 0`, `sidewalkCollisions === 0`, `busWaypointOffRoadAudit.length === 0`) and inspect inside Headless Blender:
   ```bash
   blender --background --python scripts/blender_inspect_scene.py -- \
     --input assets_3d/taihoku_1940_calibrated.glb \
     --save-blend assets_3d/taihoku_1940_calibrated.blend \
     --report assets_3d/blender_audit.json
   ```
