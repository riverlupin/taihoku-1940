---
name: taihoku-1940-art-research
description: >-
  Use this skill when verifying 1938-1945 Taihoku architectural history,
  cross-checking local archive photos or the 1945 US Army A.M.S. L991 map,
  preparing seamless texture generation prompts, or enforcing historical accuracy
  and honesty gates for Taihoku 1940 landmarks.
---

# Taihoku 1940 Historical & Art Research Skill

## Trigger Commands / Phrases
- 「考證建築外觀」「對照 1945 美軍地圖」「老照片考證」「生成歷史貼圖參考」「確認時代規範」

## Local Ground-Truth Archives (Read First — Never Hallucinate!)
1. **Master Technical Spec**: [TAIHOKU_1940_FULL_TECHNICAL_SPEC.md](../../../TAIHOKU_1940_FULL_TECHNICAL_SPEC.md)
2. **26 Historical Archive Photos & Map**: `public/assets/archive/*.jpg`
   - Map authority: `public/assets/archive/map_1945_taihoku.jpg` (1920×1200, 1945 US Army A.M.S. L991).
   - Map overlay similarity transform (`camera.up = (0, 0, -1)`):
     `a = 1.75453, b = -0.05522, c = 0.05522, d = 1.75453, tx = -1702.75, ty = -1652.06`.
3. **6 Generated Seamless Textures**: `src/assets/images/*.jpg`
4. **1937–1939 Chengnei Spec JSON**: `src/data/taipei_1937_1939.json`

## Mandatory Historical Constraints (Non-Negotiable)
1. **Era Differentiation**:
   - `1938`: 2nd-gen red-brick Mansard Taipei Station (1901) + Taipei City Hall under timber scaffolding.
   - `1940–41`: 3rd-gen SRC Modernist Taipei Station + completed Defense-Olive (`#666C5B`) Taipei City Hall.
   - `1945`: Post-May 31 Great Taipei Air Raid aftermath (destroyed Railway Hotel, Chosokaku, Weights & Measures Bureau, Taiwan Power HQ, burned Governor-General south wing, blackout lighting).
2. **Anti-Anachronism Rules**:
   - **Mitsui Bussan (`三井物產舊廈`)**: MUST retain its 1920 red-brick Tatsuno Baroque corner dome — NEVER depict the post-war modernist boxy renovation!
   - **Taipei Post Office (`臺北郵局`)**: MUST include its pre-war 5-arch projecting porte-cochère (demolished post-war).
   - **Traffic & Road Markings**: Left-hand traffic (`左側通行`), weathered 1940s asphalt with stone drainage gutters — NO modern yellow/white lane paint or zebra crosswalks.
   - **Arcades (`亭仔腳`)**: Statutory `3.64 m` (2 ken / 12 Taiwanese chi) arcade width, facing outward flush to road curb, pitched roofs parallel to street (`前後落水`), open inner courtyards per 黃郁萱 thesis.

## Visual Reference & Seamless Texture Generation Prompt Formula
When generating reference or seamless PBR textures via external MCP/API (Comfy Cloud / Fal.ai / Replicate):
- Always specify: `orthographic flat elevation view, zero perspective distortion, even overcast diffuse lighting (no baked hard shadows), tileable seamless texture, 1940s subtropical weathered patina, desaturated historical palette`.
- Always present generated reference textures and pilot renders for human visual sign-off before running full batch bakes.
