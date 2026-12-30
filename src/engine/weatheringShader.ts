import * as THREE from 'three';

/**
 * Global shared uniform controlling pre-war Japanese civic masonry aging
 * across all 16+ Tier-S GLBs and procedural historic streetscapes (zero extra VRAM!).
 *
 * v5 — Calibrated one notch deeper per user feedback ("再深一些"), strictly matching
 * maintained Meiji/Taisho/Showa Japanese heritage stations (Tokyo Station Marunouchi,
 * JR Kobe Station, Mojiko Station):
 *   - Material-aware masonry patina:
 *       * Meiji red brick -> rich kiln-fired terracotta / deep iron-oxide clinker shifts
 *       * Cut granite / white stone / stucco -> warm weathered mineral tone + ashlar coursing
 *       * Copper / slate roofs -> sun-and-rain oxidized matte patina (no glossy glare spots!)
 *   - Strictly ZERO green moss or neglected ruin grunge!
 *   - Clearer vertical rainwater-washed mineral patina, deeper eave/soffit grounding,
 *     and 0..4.6m street plinth settling
 *   - Smooth procedural screen-space normal & roughness breakup
 */
export const GLOBAL_WEATHERING_UNIFORM = { value: 1.0 };

export function setGlobalWeatheringStrength(strength: number): void {
  GLOBAL_WEATHERING_UNIFORM.value = THREE.MathUtils.clamp(strength, 0.0, 1.5);
}

const SKIP_NAME_RE =
  /glass|window|lamp|globe|glow|bulb|water|sky|palm|foliage|grass|lawn|sign|flag|clock|bus|tree|leaf|road|asphalt|rail|terrain|ground/i;

export function shouldApplyMasonryAging(mat: THREE.MeshStandardMaterial): boolean {
  if (!mat || !mat.isMeshStandardMaterial) return false;
  if (mat.transparent || mat.opacity < 0.95) return false;
  if (mat.userData?.__taihokuAgingApplied) return false;
  // Three.js MeshStandardMaterial defaults emissiveIntensity to 1.0 even when emissive is #000000
  const emissiveLuma = mat.emissive ? mat.emissive.r + mat.emissive.g + mat.emissive.b : 0;
  if (emissiveLuma > 0.08 && (mat.emissiveIntensity ?? 1.0) > 0.15) return false;
  if (typeof mat.roughness === 'number' && mat.roughness < 0.25) return false;
  if (typeof mat.metalness === 'number' && mat.metalness > 0.72) return false;
  // Skip near-black untextured window opening backing meshes
  if (!mat.map && mat.color && mat.color.r + mat.color.g + mat.color.b < 0.16) return false;
  if (mat.name && SKIP_NAME_RE.test(mat.name)) return false;
  return true;
}

const VERT_HEADER = /* glsl */ `
varying vec3 vAgeWorldPos;
varying vec3 vAgeWorldNormal;
`;

const VERT_BODY = /* glsl */ `
#include <worldpos_vertex>
{
  vec4 ageWp = vec4( transformed, 1.0 );
  #ifdef USE_BATCHING
    ageWp = batchingMatrix * ageWp;
  #endif
  #ifdef USE_INSTANCING
    ageWp = instanceMatrix * ageWp;
  #endif
  ageWp = modelMatrix * ageWp;
  vAgeWorldPos = ageWp.xyz;

  vec3 ageWn = objectNormal;
  #ifdef USE_BATCHING
    ageWn = mat3( batchingMatrix ) * ageWn;
  #endif
  #ifdef USE_INSTANCING
    ageWn = mat3( instanceMatrix ) * ageWn;
  #endif
  vAgeWorldNormal = normalize( mat3( modelMatrix ) * ageWn );
}
`;

const FRAG_HEADER = /* glsl */ `
uniform float uAgeStrength;
varying vec3 vAgeWorldPos;
varying vec3 vAgeWorldNormal;

float ageHash(vec3 p) {
  p = fract(p * 0.1031);
  p += dot(p, p.yzx + 33.33);
  return fract((p.x + p.y) * p.z);
}

float ageNoise3(vec3 p) {
  vec3 i = floor(p);
  vec3 f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  float n000 = ageHash(i + vec3(0.0, 0.0, 0.0));
  float n100 = ageHash(i + vec3(1.0, 0.0, 0.0));
  float n010 = ageHash(i + vec3(0.0, 1.0, 0.0));
  float n110 = ageHash(i + vec3(1.0, 1.0, 0.0));
  float n001 = ageHash(i + vec3(0.0, 0.0, 1.0));
  float n101 = ageHash(i + vec3(1.0, 0.0, 1.0));
  float n011 = ageHash(i + vec3(0.0, 1.0, 1.0));
  float n111 = ageHash(i + vec3(1.0, 1.0, 1.0));
  float nx00 = mix(n000, n100, f.x);
  float nx10 = mix(n010, n110, f.x);
  float nx01 = mix(n001, n101, f.x);
  float nx11 = mix(n011, n111, f.x);
  return mix(mix(nx00, nx10, f.y), mix(nx01, nx11, f.y), f.z);
}

float ageFbm(vec3 p) {
  float v = 0.54 * ageNoise3(p);
  v += 0.30 * ageNoise3(p * 2.17 + vec3(11.7, 5.3, 19.1));
  v += 0.16 * ageNoise3(p * 4.61 + vec3(27.4, 13.9, 7.8));
  return v;
}

float ageSmoothGrain(vec3 wp) {
  return ageNoise3(wp * 1.45) * 0.45
       + ageNoise3(wp * 3.30 + vec3(5.2, 2.1, 8.7)) * 0.35
       + ageNoise3(wp * 7.10 + vec3(14.3, 9.6, 3.4)) * 0.20;
}
`;

const FRAG_COLOR_PATCH = /* glsl */ `
#include <map_fragment>
if (uAgeStrength > 0.001) {
  vec3 wp = vAgeWorldPos;
  vec3 wn = normalize(vAgeWorldNormal);
  float absNy    = abs(wn.y);
  float wallMask = smoothstep(0.75, 0.22, absNy);
  float upMask   = smoothstep(0.38, 0.85, wn.y);
  float downMask = smoothstep(-0.15, -0.70, wn.y);

  // Material classification from linear albedo
  vec3  baseRgb      = diffuseColor.rgb;
  float baseLuma     = dot(baseRgb, vec3(0.2126, 0.7152, 0.0722));
  float maxC         = max(baseRgb.r, max(baseRgb.g, baseRgb.b));
  float minC         = min(baseRgb.r, min(baseRgb.g, baseRgb.b));
  float chroma       = maxC - minC;
  float isRedBrick   = smoothstep(0.04, 0.14, baseRgb.r - max(baseRgb.g, baseRgb.b) * 1.15);
  float isLightStone = smoothstep(0.20, 0.48, baseLuma) * (1.0 - smoothstep(0.08, 0.22, chroma));

  // 1. Multi-scale Japanese heritage masonry patina (deeper Meiji/Taisho stone & brick tone)
  float macroPatina = ageFbm(wp * 0.068);
  float midPatina   = ageFbm(wp * 0.22 + vec3(4.2, 1.7, 8.9));
  float fineGrain   = ageSmoothGrain(wp);

  // 2. Cut-stone ashlar & masonry course tone variation (visibly tactile, zero cartoon grid)
  float rowIdx    = floor(wp.y * 1.65);
  float horizPos  = (abs(wn.x) > abs(wn.z)) ? wp.z : wp.x;
  float blockId   = ageHash(vec3(floor(horizPos * 0.66 + mod(rowIdx, 2.0) * 0.5), rowIdx, floor((wp.x + wp.z) * 0.08)));
  float hSeam     = smoothstep(0.02, 0.12, abs(fract(wp.y * 1.65) - 0.5) * 2.0);
  float vSeam     = smoothstep(0.015, 0.09, abs(fract(horizPos * 0.66 + mod(rowIdx, 2.0) * 0.5) - 0.5) * 2.0);
  float seamDepth = mix(0.82, 1.0, min(hSeam, mix(1.0, vSeam, isLightStone * 0.80)));
  float blockTone = mix(1.0, (0.88 + 0.19 * blockId) * seamDepth, wallMask * (0.62 + 0.34 * isLightStone));

  // 3. Deeper vertical rainwater-washed mineral patina (warm stone-taupe, ZERO green moss!)
  float rainWash  = ageFbm(vec3(wp.x * 0.36, wp.y * 0.062, wp.z * 0.36));
  float rainFine  = ageNoise3(vec3(wp.x * 1.20, wp.y * 0.16, wp.z * 1.20));
  float washComb  = rainWash * 0.70 + rainFine * 0.30;
  float softWash  = mix(1.0, 0.70 + 0.32 * washComb, wallMask);

  // 4. Street-level grounded plinth settling (0..4.6m warm granite-dust anchoring)
  float plinthZone = 1.0 - smoothstep(0.0, 4.6, max(0.0, wp.y));
  float plinthTone = mix(1.0, 0.58 + 0.18 * midPatina, plinthZone * wallMask);
  vec3  plinthWarm = mix(vec3(1.0), vec3(0.93, 0.895, 0.84), plinthZone * wallMask * 0.88);

  // 5. Cornice soffit / arch underside ambient-occlusion grounding
  float soffitTone = mix(1.0, 0.68 + 0.12 * midPatina, downMask);

  // 6. Material-specific mineral color temperature shift (maintained heritage stone & kiln brick)
  // Light stone/stucco: richer warm-taupe aged granite/limestone tone (JR Kobe / Tokyo Station)
  vec3 stoneTint = mix(vec3(0.81, 0.78, 0.735), vec3(0.98, 0.955, 0.915), macroPatina);
  // Red brick: Meiji kiln-fired burnt-sienna <-> deep iron-oxide claret shift
  vec3 brickTint = mix(vec3(0.76, 0.70, 0.66), vec3(1.06, 0.98, 0.90), macroPatina * 0.65 + midPatina * 0.35);
  // Roofs & upward stone ledges: sun/rain oxidized matte weathering (capped <= 0.96 so ZERO glare!)
  float roofPatina = ageFbm(wp * 0.11 + vec3(3.1, 0.0, 6.4));
  float roofPanels = ageNoise3(vec3(wp.x * 0.55, wp.y * 0.2, wp.z * 0.55));
  float roofMod    = clamp(0.72 + 0.26 * (roofPatina * 0.7 + roofPanels * 0.3), 0.68, 0.96);
  vec3  roofTint   = vec3(0.87, 0.86, 0.835) * roofMod;

  vec3 matTint = mix(
    mix(vec3(0.86, 0.835, 0.80), vec3(1.02, 0.995, 0.955), macroPatina),
    stoneTint,
    isLightStone * 0.88
  );
  matTint = mix(matTint, brickTint, isRedBrick * 0.88);
  matTint = mix(matTint, roofTint, upMask * 0.82);

  float grainMod  = 0.85 + 0.26 * fineGrain;
  float macroMod  = (0.76 + 0.32 * macroPatina) * (0.85 + 0.24 * midPatina);
  float wallAging = softWash * plinthTone * blockTone;
  float lumaMod   = mix(macroMod * wallAging * grainMod, grainMod * 0.95, upMask * 0.72) * soffitTone;

  vec3 agedRgb = baseRgb * matTint * plinthWarm * lumaMod;
  diffuseColor.rgb = mix(baseRgb, agedRgb, clamp(uAgeStrength, 0.0, 1.35));
}
`;

const FRAG_ROUGHNESS_PATCH = /* glsl */ `
#include <roughnessmap_fragment>
if (uAgeStrength > 0.001) {
  float upMaskR = smoothstep(0.38, 0.85, normalize(vAgeWorldNormal).y);
  float rMacro  = ageFbm(vAgeWorldPos * 0.15 + vec3(17.3, 3.1, 9.4));
  float rFine   = ageNoise3(vAgeWorldPos * 2.60 + vec3(2.9, 11.2, 5.7));
  float rDelta  = ((rMacro - 0.45) * 0.28 + (rFine - 0.5) * 0.12) * clamp(uAgeStrength, 0.0, 1.35);
  // Keep weathered slate/copper roofs matte enough to avoid bright specular glare patches
  float rFloor  = mix(0.28, 0.62, upMaskR);
  roughnessFactor = clamp(roughnessFactor + rDelta + upMaskR * 0.08 * clamp(uAgeStrength, 0.0, 1.0), rFloor, 0.98);
}
`;

const FRAG_NORMAL_PATCH = /* glsl */ `
#include <normal_fragment_maps>
if (uAgeStrength > 0.001) {
  float hAge   = ageSmoothGrain(vAgeWorldPos);
  vec3  dPosX  = dFdx(vViewPosition);
  vec3  dPosY  = dFdy(vViewPosition);
  float dHx    = dFdx(hAge);
  float dHy    = dFdy(hAge);
  vec3  cX     = cross(dPosY, normal);
  vec3  cY     = cross(normal, dPosX);
  float cXLen  = length(cX);
  float cYLen  = length(cY);
  if (cXLen > 1e-6 && cYLen > 1e-6) {
    vec3 surfGrad = (cX / cXLen) * dHx + (cY / cYLen) * dHy;
    float gradLen = length(surfGrad);
    if (gradLen > 0.0001 && gradLen < 12.0) {
      normal = normalize(normal - surfGrad * (0.068 * clamp(uAgeStrength, 0.0, 1.35)));
    }
  }
}
`;

/**
 * Injects the lightweight World-Space Japanese Masonry Aging shader via `onBeforeCompile`.
 * Safe to call repeatedly (idempotent via userData guard + shared cache key).
 */
export function applyJapaneseAgingShader(mat: THREE.MeshStandardMaterial): boolean {
  if (!shouldApplyMasonryAging(mat)) return false;

  const prevCompile = mat.onBeforeCompile;
  const prevKey = mat.customProgramCacheKey?.bind(mat);

  mat.userData.__taihokuAgingApplied = true;
  mat.customProgramCacheKey = () =>
    `${prevKey ? prevKey() : ''}|taihoku-jp-aging-v5`;

  mat.onBeforeCompile = (shader, renderer) => {
    if (prevCompile) {
      prevCompile.call(mat, shader, renderer);
    }
    shader.uniforms.uAgeStrength = GLOBAL_WEATHERING_UNIFORM;

    if (!shader.vertexShader.includes('vAgeWorldPos')) {
      shader.vertexShader =
        VERT_HEADER +
        shader.vertexShader.replace('#include <worldpos_vertex>', VERT_BODY);
    }
    if (!shader.fragmentShader.includes('uAgeStrength')) {
      shader.fragmentShader =
        FRAG_HEADER +
        shader.fragmentShader
          .replace('#include <map_fragment>', FRAG_COLOR_PATCH)
          .replace('#include <roughnessmap_fragment>', FRAG_ROUGHNESS_PATCH)
          .replace('#include <normal_fragment_maps>', FRAG_NORMAL_PATCH);
    }
  };
  mat.needsUpdate = true;
  return true;
}

/**
 * Traverses an architectural scene subtree (landmarks & shophouses, skipping foliage/roads/glass)
 * and applies the unified World-Space Japanese Masonry Aging shader to all eligible materials.
 */
export function applyJapaneseAgingToSubtree(root: THREE.Object3D): number {
  let count = 0;
  root.traverse((obj) => {
    if (obj.name && SKIP_NAME_RE.test(obj.name)) return;
    const mesh = obj as THREE.Mesh;
    if (!mesh.isMesh) return;
    const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
    for (const m of mats) {
      if (m && (m as THREE.MeshStandardMaterial).isMeshStandardMaterial) {
        if (applyJapaneseAgingShader(m as THREE.MeshStandardMaterial)) {
          count++;
        }
      }
    }
  });
  return count;
}
