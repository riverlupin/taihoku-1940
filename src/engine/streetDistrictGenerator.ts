import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import type { MaterialLibrary } from './materials';
import type { DedicatedArchiveTextures } from './photoTextureStitcher';
import {
  createArchedWallGeo,
  createBaroquePedimentGeo,
  createGabledRoofGeo,
  createRibbedDomeGroup,
  createTruncatedMansardGeo,
} from './archGeometry';

/**
 * Reusable Data-Driven 1940 Street District Generator (v5.3 Cross-District Architecture).
 *
 * Designed from Paris Atlas & Afterlight case lessons:
 * - Parcel Bounds Clamp: every window, balcony, pier, and signboard clamps inside plot width/depth.
 * - Strict A / B / C evidence hierarchy:
 *     A-tier: verified bespoke hero facades, signage, and roof profiles
 *     B-tier: verified location/height conservative period arcades, ZERO invented signage
 *     C-tier: clean matte neutral stone/terrazzo massing w/ 3.64m arcade setback, ZERO fake ornament/signage
 * - Dynamic 3-time-of-day (day/dusk/night) responsiveness via setNightIllumination() — zero baked single-sun shadows.
 * - Cross-district reusable: Kanmae-dōri (R2) and Kyomachi (R3) can instantiate this exact engine
 *   by passing a different StreetDistrictManifest without rewriting generator logic.
 */

export type EvidenceTier = 'A' | 'B' | 'C';

export type FacadePrototypeId =
  | 'hero_tsujiri_mansard'
  | 'hero_okura_dome'
  | 'hero_nishio_baroque'
  | 'hero_seishin_modernist'
  | 'hero_credit_coop_87'
  | 'hero_izumi_clock_58'
  | 'hero_domed_corner_1'
  | 'sakaemachi_2f_arch_gable'
  | 'sakaemachi_3f_tatsuno_arcade'
  | 'sakaemachi_3f_modern_terrazzo'
  | 'b_tier_period_arcade'
  | 'c_tier_neutral_placeholder';

export type WallFinish = 'red_brick' | 'ochre_tile' | 'washed_terrazzo' | 'warm_stucco' | 'neutral_stone';

export interface StreetParcelSpec {
  id: string;
  segmentId: string;
  name1940: string;
  tier: EvidenceTier;
  prototype: FacadePrototypeId;
  /** World X center of parcel */
  x: number;
  /** World Z center of parcel (outer arcade line sits at z + facingZ * (depth / 2)) */
  z: number;
  /** +1 = North side facing South (+Z onto street); -1 = South side facing North (-Z onto street) */
  facingZ: 1 | -1;
  /** Optional street tilt alignment (radians) */
  rotYOffset?: number;
  width: number;
  depth: number;
  height: number;
  arcadeDepth?: number; // default 3.64m statutory 亭仔腳
  finish: WallFinish;
  roofVariant?: 'curved' | 'stepped' | 'triangle' | 'mansard' | 'flat';
  /** Verified right-to-left horizontal fascia sign (A-tier ONLY!) */
  horizontalSign?: string;
  /** Verified vertical hanging signboard (A-tier ONLY!) */
  verticalSign?: string;
  signTheme?: 'gold_black' | 'white_navy' | 'red_cream' | 'black_wood';
  /** Optional corner chamfer side in local coordinates ('left' = -X, 'right' = +X) */
  chamferSide?: 'left' | 'right';
  /** Mount curved wall-bracket triple-globe streetlamp on outer pier(s) */
  hasWallTripleLamp?: boolean;
}

export interface StreetPropSpec {
  kind:
    | 'left_keep_lantern_pillar'
    | 'chui_hex_signal_pillar'
    | 'cylindrical_postbox'
    | 'park_gate_twin_pillars'
    | 'night_festival_banner';
  x: number;
  z: number;
  rotY?: number;
  text?: string;
  spanWidth?: number;
}

export interface StreetUtilityLineSpec {
  points: Array<[number, number]>;
  crossarms?: number; // 2 or 3 wooden crossarms per pole
}

export interface StreetDistrictManifest {
  districtId: string;
  name1940: string;
  parcels: StreetParcelSpec[];
  props: StreetPropSpec[];
  utilityLines: StreetUtilityLineSpec[];
}

export interface StreetDistrictBuildResult {
  group: THREE.Group;
  setNightIllumination: (nightFactor: number, blackoutFactor: number) => void;
  parcelCount: number;
  tierCounts: Record<EvidenceTier, number>;
  dispose: () => void;
}

/**
 * Parcel Bounds Clamp (Paris Atlas lesson):
 * Clamps any facade attachment (window, bay, balcony, sign) strictly within [-(parcelW/2 - margin), +(parcelW/2 - margin)]
 * so neighbor parcels never clip or bleed across party walls.
 */
export function clampToParcelBounds(
  localOffset: number,
  itemWidth: number,
  parcelWidth: number,
  margin = 0.22
): number {
  const maxCenter = Math.max(0, parcelWidth * 0.5 - itemWidth * 0.5 - margin);
  return Math.max(-maxCenter, Math.min(maxCenter, localOffset));
}

function makeCanvasTex(
  w: number,
  h: number,
  draw: (ctx: CanvasRenderingContext2D, w: number, h: number) => void,
  repeatX = 1,
  repeatY = 1,
  isColor = true
): THREE.CanvasTexture | null {
  if (typeof document === 'undefined') return null;
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  const ctx = c.getContext('2d');
  if (!ctx) return null;
  draw(ctx, w, h);
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = repeatX > 1 || repeatY > 1 ? THREE.RepeatWrapping : THREE.ClampToEdgeWrapping;
  tex.wrapT = repeatX > 1 || repeatY > 1 ? THREE.RepeatWrapping : THREE.ClampToEdgeWrapping;
  tex.repeat.set(repeatX, repeatY);
  tex.anisotropy = 4;
  if (isColor) tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

export function buildStreetDistrict(
  manifest: StreetDistrictManifest,
  mats: MaterialLibrary,
  archTex: DedicatedArchiveTextures,
  track: <T extends THREE.BufferGeometry>(g: T) => T,
  trackMat: <T extends THREE.Material>(m: T) => T
): StreetDistrictBuildResult {
  const group = new THREE.Group();
  group.name = `StreetDistrict_${manifest.districtId}`;

  const localTextures: THREE.Texture[] = [];
  const registerTex = <T extends THREE.Texture | null>(t: T): T => {
    if (t) localTextures.push(t);
    return t;
  };

  // =========================================================================
  // 1. SHARED 1940 PEDESTRIAN-SCALE MATERIALS (Ceramic Arcade Tiles, Glazing, Night Glow)
  // =========================================================================

  // Authentic small square light-grey mosaic floor tiles (小方格騎樓地磚 from wm_lee_1942_kigensetsu_tsujiri.jpg!)
  const tileTex = registerTex(
    makeCanvasTex(
      256,
      256,
      (ctx, s) => {
        ctx.fillStyle = '#a8a296';
        ctx.fillRect(0, 0, s, s);
        const step = 16;
        for (let y = 0; y < s; y += step) {
          for (let x = 0; x < s; x += step) {
            const v = ((x * 7 + y * 13) % 19) - 9;
            const c = 164 + v;
            ctx.fillStyle = `rgb(${c}, ${c - 3}, ${c - 9})`;
            ctx.fillRect(x + 1, y + 1, step - 2, step - 2);
          }
        }
        ctx.strokeStyle = 'rgba(62, 58, 52, 0.45)';
        ctx.lineWidth = 1.2;
        for (let i = 0; i <= s; i += step) {
          ctx.beginPath();
          ctx.moveTo(i, 0);
          ctx.lineTo(i, s);
          ctx.stroke();
          ctx.beginPath();
          ctx.moveTo(0, i);
          ctx.lineTo(s, i);
          ctx.stroke();
        }
      },
      4,
      2,
      true
    )
  );

  const arcadeFloorMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: '#d4cec2',
      map: tileTex ?? undefined,
      roughness: 0.84,
      metalness: 0.02,
    })
  );

  const arcadeCeilingMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: '#bfb8aa',
      roughness: 0.92,
      metalness: 0.0,
    })
  );

  const granitePlinthMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: '#635f59',
      roughness: 0.82,
      metalness: 0.04,
    })
  );

  const rusticatedGraniteMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: '#b4afa4',
      roughness: 0.86,
      metalness: 0.03,
    })
  );

  const cTierNeutralMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: '#aba599',
      roughness: 0.92,
      metalness: 0.0,
    })
  );

  const cTierRoofMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: '#78746c',
      roughness: 0.94,
      metalness: 0.0,
    })
  );

  const darkTimberFrameMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: '#3a2c22',
      roughness: 0.78,
      metalness: 0.05,
    })
  );

  const norenClothMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: '#253244',
      roughness: 0.9,
      metalness: 0.0,
    })
  );

  const terracottaRoofMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: '#8f4734',
      roughness: 0.8,
      metalness: 0.04,
    })
  );

  const postboxRedMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: '#9c2d24',
      roughness: 0.44,
      metalness: 0.25,
    })
  );

  // Night-responsive dedicated emissive materials (day = subtle glass/milk-glass, night = warm 1940 tungsten!)
  const shopShowcaseMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: '#2d3740',
      roughness: 0.16,
      metalness: 0.24,
      envMapIntensity: 1.4,
      emissive: new THREE.Color('#f4ba64'),
      emissiveIntensity: 0.08,
    })
  );

  const upperWindowGlassMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: '#202b36',
      roughness: 0.14,
      metalness: 0.28,
      envMapIntensity: 1.45,
      emissive: new THREE.Color('#ebb15a'),
      emissiveIntensity: 0.0,
    })
  );

  const wallGlobeMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: '#f5ebd3',
      roughness: 0.22,
      metalness: 0.0,
      emissive: new THREE.Color('#ffd382'),
      emissiveIntensity: 0.12,
    })
  );

  const stringBulbMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: '#fff2cf',
      roughness: 0.2,
      metalness: 0.0,
      emissive: new THREE.Color('#ffcb6b'),
      emissiveIntensity: 0.05,
    })
  );

  const lanternSignMats: THREE.MeshStandardMaterial[] = [];
  const nightOnlyGroups: THREE.Object3D[] = [];

  // Authentic Roman-numeral watchmaker clock face for #58 Izumi Clock Tower (和泉時計店)
  const clockTex = registerTex(
    makeCanvasTex(
      256,
      256,
      (ctx, s) => {
        ctx.fillStyle = '#f2ead4';
        ctx.beginPath();
        ctx.arc(s / 2, s / 2, s * 0.48, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = '#2a2622';
        ctx.lineWidth = 8;
        ctx.stroke();
        ctx.strokeStyle = '#2a2622';
        for (let i = 0; i < 12; i++) {
          const a = (i / 12) * Math.PI * 2 - Math.PI / 2;
          const rIn = i % 3 === 0 ? s * 0.32 : s * 0.37;
          const rOut = s * 0.43;
          ctx.lineWidth = i % 3 === 0 ? 7 : 4;
          ctx.beginPath();
          ctx.moveTo(s / 2 + Math.cos(a) * rIn, s / 2 + Math.sin(a) * rIn);
          ctx.lineTo(s / 2 + Math.cos(a) * rOut, s / 2 + Math.sin(a) * rOut);
          ctx.stroke();
        }
        // Classic 10:10 watchmaker hands
        ctx.lineCap = 'round';
        ctx.lineWidth = 9;
        ctx.beginPath();
        ctx.moveTo(s / 2, s / 2);
        ctx.lineTo(s / 2 - s * 0.2, s / 2 - s * 0.14);
        ctx.stroke();
        ctx.lineWidth = 6;
        ctx.beginPath();
        ctx.moveTo(s / 2, s / 2);
        ctx.lineTo(s / 2 + s * 0.28, s / 2 - s * 0.18);
        ctx.stroke();
        ctx.fillStyle = '#2a2622';
        ctx.beginPath();
        ctx.arc(s / 2, s / 2, 10, 0, Math.PI * 2);
        ctx.fill();
      },
      1,
      1,
      true
    )
  );
  const izumiClockDialMat = trackMat(
    new THREE.MeshStandardMaterial({
      map: clockTex ?? undefined,
      emissive: new THREE.Color('#ffda8c'),
      emissiveMap: clockTex ?? undefined,
      emissiveIntensity: 0.08,
      roughness: 0.35,
    })
  );
  lanternSignMats.push(izumiClockDialMat);

  // Shared wall finish material resolver (returns side wall + roof cap + trim)
  function getFinishMat(finish: WallFinish): THREE.Material {
    switch (finish) {
      case 'red_brick':
        return archTex.station2ndBrick;
      case 'ochre_tile':
        return archTex.osakaOchreTile;
      case 'washed_terrazzo':
        return mats.pbr.washedTerrazzo;
      case 'warm_stucco':
        return archTex.guestHouseStucco;
      case 'neutral_stone':
      default:
        return cTierNeutralMat;
    }
  }

  function makeBoxMatArray(side: THREE.Material, top: THREE.Material): THREE.Material[] {
    return [side, side, top, top, side, side];
  }

  function addBox(
    parent: THREE.Object3D,
    w: number,
    h: number,
    d: number,
    x: number,
    y: number,
    z: number,
    mat: THREE.Material | THREE.Material[]
  ): THREE.Mesh {
    const m = new THREE.Mesh(track(new THREE.BoxGeometry(w, h, d)), mat);
    m.position.set(x, y, z);
    parent.add(m);
    return m;
  }

  // Reusable recessed multi-pane window unit (stone sill + outer frame + dark reflective glass + wood mullions!)
  function addFramedWindow(
    parent: THREE.Object3D,
    x: number,
    y: number,
    z: number,
    w: number,
    h: number,
    rotY = 0,
    useWarmGlass = true,
    isArchedTop = false
  ) {
    const wg = new THREE.Group();
    wg.position.set(x, y, z);
    wg.rotation.y = rotY;
    // Outer stone casing / lintel & projecting sill
    addBox(wg, w + 0.24, 0.16, 0.28, 0, -h * 0.5 - 0.06, 0.08, mats.pbr.whiteStoneBand);
    addBox(wg, w + 0.22, 0.18, 0.22, 0, h * 0.5 + 0.08, 0.05, mats.pbr.whiteStoneBand);
    // Dark recessed frame box + glazing
    addBox(wg, w, h, 0.14, 0, 0, 0.0, darkTimberFrameMat);
    addBox(wg, w - 0.14, h - 0.14, 0.06, 0, 0, 0.04, useWarmGlass ? upperWindowGlassMat : mats.windowDay);
    // Crisp wooden sash mullions (center vertical + horizontal transom!)
    addBox(wg, 0.07, h - 0.08, 0.09, 0, 0, 0.06, darkTimberFrameMat);
    addBox(wg, w - 0.08, 0.07, 0.09, 0, h * 0.14, 0.06, darkTimberFrameMat);
    addBox(wg, w - 0.08, 0.06, 0.09, 0, -h * 0.16, 0.06, darkTimberFrameMat);
    if (isArchedTop) {
      const archCap = new THREE.Mesh(
        track(new THREE.CylinderGeometry(w * 0.5, w * 0.5, 0.14, 12, 1, false, 0, Math.PI)),
        mats.pbr.whiteStoneBand
      );
      archCap.rotation.z = Math.PI / 2;
      archCap.rotation.y = Math.PI / 2;
      archCap.position.set(0, h * 0.5, 0.06);
      wg.add(archCap);
    }
    parent.add(wg);
  }

  // Authentic Sakaemachi Wall/Pier-Mounted Triple-Globe Upturned Milk-Glass Streetlamp (三球壁掛街燈!)
  function addWallTripleGlobeLamp(parent: THREE.Object3D, x: number, y: number, z: number, rotY = 0) {
    const lg = new THREE.Group();
    lg.position.set(x, y, z);
    lg.rotation.y = rotY;
    // Cast-iron wall mounting rosette + outward arm + diagonal scroll brace
    addBox(lg, 0.18, 0.42, 0.08, 0, 0, 0.04, mats.lampPole);
    addBox(lg, 0.08, 0.08, 0.85, 0, 0.04, 0.45, mats.lampPole);
    const brace = new THREE.Mesh(track(new THREE.BoxGeometry(0.06, 0.06, 0.72)), mats.lampPole);
    brace.position.set(0, -0.18, 0.32);
    brace.rotation.x = -0.58;
    lg.add(brace);
    // Curved crossbar carrying 3 upturned milk-glass globes (matching sheet_02 & sheet_03!)
    addBox(lg, 0.88, 0.07, 0.07, 0, 0.08, 0.82, mats.lampPole);
    const globeGeo = track(new THREE.SphereGeometry(0.18, 8, 8));
    for (const [gx, gy] of [
      [-0.36, 0.24],
      [0.0, 0.34],
      [0.36, 0.24],
    ] as Array<[number, number]>) {
      const neck = new THREE.Mesh(track(new THREE.CylinderGeometry(0.04, 0.06, 0.14, 6)), mats.lampPole);
      neck.position.set(gx, gy - 0.15, 0.82);
      lg.add(neck);
      const globe = new THREE.Mesh(globeGeo, wallGlobeMat);
      globe.position.set(gx, gy, 0.82);
      lg.add(globe);
    }
    parent.add(lg);
  }

  // Verified right-to-left horizontal fascia signboard (A-tier ONLY!)
  const signPalette = {
    gold_black: { bg: '#1d1e20', border: '#c5a255', fg: '#f0d88b' },
    white_navy: { bg: '#202d3d', border: '#d8d4c8', fg: '#f5f2e8' },
    red_cream: { bg: '#dfd6c2', border: '#6e2820', fg: '#5a1e18' },
    black_wood: { bg: '#c8b694', border: '#382a1e', fg: '#1d1814' },
  } as const;

  function createHorizontalSignMat(
    text: string,
    theme: StreetParcelSpec['signTheme'] = 'gold_black'
  ): THREE.MeshStandardMaterial {
    const p = signPalette[theme];
    const tex = registerTex(
      makeCanvasTex(
        512,
        128,
        (ctx, w, h) => {
          ctx.fillStyle = p.bg;
          ctx.fillRect(0, 0, w, h);
          ctx.strokeStyle = p.border;
          ctx.lineWidth = 6;
          ctx.strokeRect(5, 5, w - 10, h - 10);
          ctx.fillStyle = p.fg;
          const fontSize = Math.min(62, Math.floor((w - 50) / Math.max(2, text.length)));
          ctx.font = `bold ${fontSize}px "Noto Serif TC", "Songti TC", serif`;
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.fillText(text, w / 2, h / 2 + 2);
        },
        1,
        1,
        true
      )
    );
    const mat = trackMat(
      new THREE.MeshStandardMaterial({
        map: tex ?? undefined,
        roughness: 0.56,
        metalness: 0.08,
        emissive: new THREE.Color('#ffd08a'),
        emissiveMap: tex ?? undefined,
        emissiveIntensity: 0.0,
      })
    );
    lanternSignMats.push(mat);
    return mat;
  }

  function createVerticalSignMat(
    text: string,
    theme: StreetParcelSpec['signTheme'] = 'white_navy'
  ): THREE.MeshStandardMaterial {
    const p = signPalette[theme];
    const chars = Array.from(text);
    const tex = registerTex(
      makeCanvasTex(
        128,
        512,
        (ctx, w, h) => {
          ctx.fillStyle = p.bg;
          ctx.fillRect(0, 0, w, h);
          ctx.strokeStyle = p.border;
          ctx.lineWidth = 5;
          ctx.strokeRect(4, 4, w - 8, h - 8);
          ctx.fillStyle = p.fg;
          const step = (h - 36) / Math.max(1, chars.length);
          const fontSize = Math.min(64, Math.floor(step * 0.82));
          ctx.font = `bold ${fontSize}px "Noto Serif TC", "Songti TC", serif`;
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          chars.forEach((ch, idx) => {
            ctx.fillText(ch, w / 2, 22 + step * (idx + 0.5));
          });
        },
        1,
        1,
        true
      )
    );
    const mat = trackMat(
      new THREE.MeshStandardMaterial({
        map: tex ?? undefined,
        roughness: 0.54,
        metalness: 0.08,
        emissive: new THREE.Color('#ffd38c'),
        emissiveMap: tex ?? undefined,
        emissiveIntensity: 0.0,
      })
    );
    lanternSignMats.push(mat);
    return mat;
  }

  // Reusable 1F 3.64m statutory 亭仔腳 arcade builder (small ceramic floor tiles, ceiling coffers, deep glass shopfront, granite pier bases!)
  function buildArcadeGroundFloor(
    sg: THREE.Group,
    p: StreetParcelSpec,
    wallMat: THREE.Material,
    arcadeStyle: 'arched' | 'square_pier' | 'neutral_pier',
    archCount = 2
  ) {
    const w = p.width;
    const d = p.depth;
    const ad = p.arcadeDepth ?? 3.64;
    const f1H = 4.1;
    const frontZ = d * 0.5;
    const shopFrontZ = frontZ - ad;

    // 1. Small square mosaic ceramic floor tile slab across entire 3.64m 亭仔腳 (y = 0.05..0.11)
    addBox(sg, w - 0.04, 0.12, ad + 0.25, 0, 0.06, frontZ - ad * 0.5, arcadeFloorMat);
    // Coffered plastered arcade ceiling soffit
    addBox(sg, w - 0.06, 0.14, ad, 0, f1H - 0.08, frontZ - ad * 0.5, arcadeCeilingMat);

    // 2. Recessed 1F interior masonry backing behind the 3.64m arcade
    const rearD = Math.max(3.0, d - ad);
    addBox(sg, w - 0.1, f1H, rearD, 0, f1H * 0.5, -ad * 0.5, p.tier === 'C' ? cTierNeutralMat : darkTimberFrameMat);

    // 3. Recessed glass showcase + entrance doorway + subtle cloth noren (A/B tiers only; C-tier stays quiet matte)
    if (p.tier !== 'C') {
      const showW = Math.max(1.8, w - 1.3);
      addBox(sg, showW, 2.75, 0.18, 0, 1.72, shopFrontZ + 0.06, shopShowcaseMat);
      // Shopfront timber mullions + stallriser plinth below glass
      addBox(sg, showW + 0.2, 0.52, 0.26, 0, 0.34, shopFrontZ + 0.12, granitePlinthMat);
      const mullCount = Math.max(2, Math.floor(showW / 2.2));
      for (let i = 0; i <= mullCount; i++) {
        const mx = -showW * 0.5 + (i / mullCount) * showW;
        addBox(sg, 0.12, 2.9, 0.24, mx, 1.8, shopFrontZ + 0.12, darkTimberFrameMat);
      }
      // Subtle traditional entrance transom & noren curtain over center doorway on A-tier shops
      if (p.tier === 'A') {
        addBox(sg, Math.min(2.4, showW * 0.42), 0.58, 0.08, 0, 2.85, shopFrontZ + 0.24, norenClothMat);
      }
    } else {
      // C-tier: quiet neutral recessed doorway shadow only
      addBox(sg, w * 0.62, 2.5, 0.12, 0, 1.55, shopFrontZ + 0.04, granitePlinthMat);
    }

    // 4. Outer Street-Facing Arcade Piers or Semicircular Arches
    if (arcadeStyle === 'arched') {
      const archWall = new THREE.Mesh(
        track(createArchedWallGeo(w - 0.06, f1H + 0.1, 0.78, archCount, (w / archCount) * 0.68, 2.05)),
        wallMat
      );
      archWall.position.set(0, 0, frontZ - 0.42);
      sg.add(archWall);
      // Beveled granite pier plinths at ground level (matching sheet_02 tsujiri close-up!)
      const bayW = (w - 0.06) / archCount;
      for (let i = 0; i <= archCount; i++) {
        const px = clampToParcelBounds(-w * 0.5 + i * bayW, 0.72, w, 0.06);
        addBox(sg, 0.76, 0.72, 0.92, px, 0.36, frontZ - 0.42, granitePlinthMat);
        // White stone impost capitals at arch springing line
        addBox(sg, 0.82, 0.18, 0.94, px, 2.12, frontZ - 0.42, mats.pbr.whiteStoneBand);
      }
    } else {
      const pierCount = Math.max(2, Math.round(w / 4.2));
      const pierMat = arcadeStyle === 'neutral_pier' ? cTierNeutralMat : mats.pbr.washedTerrazzo;
      for (let i = 0; i <= pierCount; i++) {
        const px = clampToParcelBounds(-w * 0.5 + 0.4 + (i / pierCount) * (w - 0.8), 0.72, w, 0.06);
        addBox(sg, 0.72, f1H, 0.76, px, f1H * 0.5, frontZ - 0.42, pierMat);
        addBox(sg, 0.82, 0.76, 0.86, px, 0.38, frontZ - 0.42, granitePlinthMat);
        if (arcadeStyle !== 'neutral_pier') {
          addBox(sg, 0.84, 0.22, 0.88, px, f1H - 0.22, frontZ - 0.42, mats.pbr.whiteStoneBand);
        }
      }
      // Arcade continuous lintel beam
      addBox(sg, w - 0.04, 0.56, 0.84, 0, f1H - 0.22, frontZ - 0.42, pierMat);
    }

    // 5. Wall/Pier-Mounted Triple-Globe Streetlamp (Sakaemachi evidence-verified!)
    if (p.hasWallTripleLamp) {
      const lx = clampToParcelBounds(w * 0.42, 0.9, w, 0.15);
      addWallTripleGlobeLamp(sg, lx, 3.85, frontZ + 0.02, 0);
    }
  }

  // Attach verified A-tier horizontal fascia & vertical projecting signboards (strictly clamped to parcel bounds!)
  function attachVerifiedSignage(sg: THREE.Group, p: StreetParcelSpec) {
    if (p.tier !== 'A') return;
    const frontZ = p.depth * 0.5;
    if (p.horizontalSign) {
      const signW = Math.min(p.width * 0.72, Math.max(3.6, p.horizontalSign.length * 0.95));
      const sm = createHorizontalSignMat(p.horizontalSign, p.signTheme ?? 'gold_black');
      addBox(sg, signW, 0.88, 0.14, 0, 3.88, frontZ + 0.12, sm);
    }
    if (p.verticalSign) {
      const signH = Math.min(p.height - 4.4, Math.max(3.4, p.verticalSign.length * 0.68));
      const vm = createVerticalSignMat(p.verticalSign, p.signTheme ?? 'white_navy');
      const vx = clampToParcelBounds(-p.width * 0.42, 0.65, p.width, 0.18);
      const board = new THREE.Mesh(track(new THREE.BoxGeometry(0.14, signH, 0.96)), vm);
      board.position.set(vx, 4.4 + signH * 0.5, frontZ + 0.72);
      sg.add(board);
      // Iron mounting brackets holding vertical signboard out from facade
      addBox(sg, 0.08, 0.08, 0.75, vx, 4.4 + signH * 0.82, frontZ + 0.35, mats.darkIron);
      addBox(sg, 0.08, 0.08, 0.75, vx, 4.4 + signH * 0.18, frontZ + 0.35, mats.darkIron);
    }
  }

  // =========================================================================
  // 2. BUILD ALL PARCELS IN MANIFEST (12 PROTOTYPES, A/B/C STRICTLY SEPARATED)
  // =========================================================================
  const tierCounts: Record<EvidenceTier, number> = { A: 0, B: 0, C: 0 };

  for (const p of manifest.parcels) {
    tierCounts[p.tier]++;
    const sg = new THREE.Group();
    sg.name = `parcel_${p.id}`;
    sg.position.set(p.x, 0, p.z);
    sg.rotation.y = (p.facingZ === -1 ? Math.PI : 0) + (p.rotYOffset ?? 0);

    const w = p.width;
    const d = p.depth;
    const h = p.height;
    const frontZ = d * 0.5;
    const wallSideMat = getFinishMat(p.finish);
    const roofCapMat = p.tier === 'C' ? cTierRoofMat : mats.photo.kawaraRoof;
    const wallArr = makeBoxMatArray(wallSideMat, roofCapMat);

    // --- BESPOKE A-TIER HERO #1: TSUJIRI TEA SHOP (辻利茶舖 — 2F Red Brick + Steep 3-Window Mansard, NO 1956 3F!) ---
    if (p.prototype === 'hero_tsujiri_mansard') {
      buildArcadeGroundFloor(sg, p, archTex.station2ndBrick, 'arched', 3);
      // 2F authentic red-brick body (total wall height 8.6m — strictly 2F before Mansard!)
      addBox(sg, w - 0.1, 4.4, d - 0.1, 0, 6.3, 0, makeBoxMatArray(archTex.station2ndBrick, mats.pbr.mansardSlate));
      // Stone belt courses + corner white-stone quoins
      addBox(sg, w + 0.18, 0.36, d + 0.22, 0, 4.22, 0, mats.pbr.whiteStoneBand);
      addBox(sg, w + 0.32, 0.44, d + 0.34, 0, 8.62, 0, mats.pbr.whiteStoneBand);
      // Prominent chamfered SE corner bay (facing Chongqing × Hengyang intersection!)
      const chamfX = p.chamferSide === 'right' ? w * 0.42 : -w * 0.42;
      const chamf = new THREE.Group();
      chamf.position.set(chamfX, 0, frontZ - 0.9);
      chamf.rotation.y = p.chamferSide === 'right' ? Math.PI / 4 : -Math.PI / 4;
      addBox(chamf, 4.8, 8.6, 2.2, 0, 4.3, 0, archTex.station2ndBrick);
      // Chamfer 1F dark opening + horizontal `舗茶利辻` signboard right above arch!
      addBox(chamf, 3.6, 2.9, 0.3, 0, 1.65, 1.05, shopShowcaseMat);
      addBox(chamf, 3.2, 0.58, 0.1, 0, 2.85, 1.18, norenClothMat);
      const tsujiriSign = createHorizontalSignMat('舗茶利辻', 'gold_black');
      addBox(chamf, 4.4, 0.78, 0.16, 0, 3.65, 1.18, tsujiriSign);
      // 2F Tripartite window + small stone balustrade on chamfer (exact match to sheet_02!)
      addFramedWindow(chamf, 0, 6.25, 1.12, 2.6, 2.35, 0, true, false);
      addBox(chamf, 3.1, 0.24, 0.55, 0, 4.95, 1.28, mats.pbr.whiteStoneBand);
      // Flanking wall-mounted triple-globe lamps on both sides of Tsujiri chamfer (exact match to sheet_03 night photo!)
      addWallTripleGlobeLamp(chamf, -2.1, 3.8, 1.12, 0);
      addWallTripleGlobeLamp(chamf, 2.1, 3.8, 1.12, 0);
      sg.add(chamf);
      // Side 2F windows along Hengyang & Chongqing faces + Chongqing-side 1F 2-bay brick arcade (eliminates blank brown side wall!)
      const eastArch = new THREE.Mesh(
        track(createArchedWallGeo(d - 0.12, 4.15, 0.72, 2, (d * 0.5) * 0.66, 2.05)),
        archTex.station2ndBrick
      );
      eastArch.rotation.y = Math.PI / 2;
      eastArch.position.set(w * 0.5 - 0.38, 0, 0);
      sg.add(eastArch);
      for (const wx of [-w * 0.3, 0]) {
        addFramedWindow(sg, wx, 6.3, frontZ + 0.02, 1.8, 2.2, 0, true, false);
      }
      for (const wz of [-d * 0.26, d * 0.08]) {
        addFramedWindow(sg, w * 0.5 + 0.02, 6.3, wz, 1.75, 2.2, Math.PI / 2, true, false);
      }
      // Steep Authentic 1940 Slate Mansard Roof + Front Stepped Attic Wall with 3 Narrow Square Windows (sheet_02!)
      const mansard = new THREE.Mesh(
        track(createTruncatedMansardGeo(w + 0.2, d + 0.2, w * 0.62, d * 0.58, 3.2)),
        mats.pbr.mansardSlate
      );
      mansard.position.set(0, 8.82, 0);
      sg.add(mansard);
      // Stepped red-brick attic dormer parapet facing intersection with 3 recessed small square windows!
      const atticWall = new THREE.Group();
      atticWall.position.set(chamfX * 0.82, 8.8, frontZ - 1.1);
      atticWall.rotation.y = p.chamferSide === 'right' ? Math.PI / 4 : -Math.PI / 4;
      addBox(atticWall, 5.4, 2.7, 1.6, 0, 1.35, 0, archTex.station2ndBrick);
      addBox(atticWall, 5.7, 0.34, 1.8, 0, 2.78, 0, mats.pbr.whiteStoneBand);
      for (const awx of [-1.45, 0, 1.45]) {
        addFramedWindow(atticWall, awx, 1.45, 0.82, 0.78, 0.95, 0, true, false);
      }
      sg.add(atticWall);
      if (p.verticalSign) {
        const vm = createVerticalSignMat(p.verticalSign, 'white_navy');
        addBox(sg, 0.14, 3.8, 0.82, w * 0.5 + 0.52, 6.4, frontZ - 2.6, vm);
      }
    }

    // --- BESPOKE A-TIER HERO #2: OKURA HONTEN (大倉本店 — 2F Tatsuno Corner + Byzantine Oculus Dome + Night String Lights!) ---
    else if (p.prototype === 'hero_okura_dome') {
      buildArcadeGroundFloor(sg, p, archTex.station2ndBrick, 'arched', 3);
      addBox(sg, w - 0.1, 5.2, d - 0.1, 0, 6.7, 0, makeBoxMatArray(archTex.station2ndBrick, mats.pbr.mansardSlate));
      // Crisp Tatsuno white stone bands & cornice
      for (const by of [4.25, 6.8, 9.35]) {
        addBox(sg, w + 0.24, by === 9.35 ? 0.5 : 0.28, d + 0.24, 0, by, 0, mats.pbr.whiteStoneBand);
      }
      for (const wx of [-w * 0.3, 0, w * 0.3]) {
        addFramedWindow(sg, wx, 6.75, frontZ + 0.02, 1.85, 2.55, 0, true, true);
      }
      // East (Chongqing S. Rd) 1F 2-bay brick arcade (local -X since facingZ=-1 rotates 180deg!)
      const okuraEastArch = new THREE.Mesh(
        track(createArchedWallGeo(d - 0.12, 4.15, 0.72, 2, (d * 0.5) * 0.66, 2.05)),
        archTex.station2ndBrick
      );
      okuraEastArch.rotation.y = -Math.PI / 2;
      okuraEastArch.position.set(-w * 0.5 + 0.38, 0, 0);
      sg.add(okuraEastArch);
      for (const wz of [-d * 0.25, d * 0.15]) {
        addFramedWindow(sg, -w * 0.5 - 0.02, 6.75, wz, 1.85, 2.55, -Math.PI / 2, true, true);
      }
      // Corner Byzantine Octagonal Drum + Ribbed Copper-Slate Dome at NE corner (local -X, +Z since facingZ=-1 rotates 180deg!)
      const domeX = p.chamferSide === 'left' ? -w * 0.32 : w * 0.32;
      const domeZ = frontZ - 2.6;
      const domeGroup = createRibbedDomeGroup(
        3.6,
        4.4,
        2.4,
        8,
        mats.pbr.oxidizedCopper,
        mats.pbr.whiteStoneBand,
        upperWindowGlassMat,
        track
      );
      domeGroup.position.set(domeX, 9.5, domeZ);
      sg.add(domeGroup);

      // Authentic Nighttime String-Light Bulbs tracing Okura Dome ribs & eaves cornice (exact match to sheet_03 night photo!)
      const bulbGeo = track(new THREE.SphereGeometry(0.11, 6, 6));
      for (let i = 0; i < 8; i++) {
        const a = (i / 8) * Math.PI * 2;
        for (let step = 0; step <= 4; step++) {
          const t = step / 4;
          const phi = t * Math.PI * 0.46;
          const rr = Math.cos(phi) * 3.82;
          const yy = 9.5 + 2.6 + Math.sin(phi) * 4.45;
          const b = new THREE.Mesh(bulbGeo, stringBulbMat);
          b.position.set(domeX + Math.cos(a) * rr, yy, domeZ + Math.sin(a) * rr);
          sg.add(b);
        }
      }
      // Eave perimeter string bulbs along the corner facade
      for (let bx = -w * 0.46; bx <= w * 0.46; bx += 1.4) {
        const b = new THREE.Mesh(bulbGeo, stringBulbMat);
        b.position.set(bx, 9.52, frontZ + 0.22);
        sg.add(b);
      }
      attachVerifiedSignage(sg, p);
    }

    // --- BESPOKE A-TIER HERO #3: NISHIO SHOTEN (西尾商店 — NE CQ×HY 2F Red Brick + White Bands + Curved Baroque Pediment) ---
    else if (p.prototype === 'hero_nishio_baroque') {
      buildArcadeGroundFloor(sg, p, archTex.station2ndBrick, 'arched', 3);
      addBox(sg, w - 0.1, 4.8, d - 0.1, 0, 6.5, 0, wallArr);
      for (const by of [4.25, 6.6, 8.95]) {
        addBox(sg, w + 0.22, by === 8.95 ? 0.46 : 0.26, d + 0.22, 0, by, 0, mats.pbr.whiteStoneBand);
      }
      for (const wx of [-w * 0.3, 0, w * 0.3]) {
        addFramedWindow(sg, wx, 6.55, frontZ + 0.02, 1.8, 2.3, 0, true, false);
      }
      // Chamfered SW corner pediment facing CQ×HY intersection
      const ped = new THREE.Mesh(
        track(createBaroquePedimentGeo(6.8, 2.4, 0.72, 'curved')),
        mats.pbr.whiteStoneBand
      );
      ped.position.set(-w * 0.32, 9.1, frontZ - 0.6);
      ped.rotation.y = -Math.PI / 4;
      sg.add(ped);
      const roof = new THREE.Mesh(track(createGabledRoofGeo(d - 1.4, 2.2, w - 0.4)), mats.photo.kawaraRoof);
      roof.rotation.y = Math.PI / 2;
      roof.position.set(0, 9.0, -0.4);
      sg.add(roof);
      attachVerifiedSignage(sg, p);
    }

    // --- BESPOKE A-TIER HERO #4: SEISHIN SHOKO (盛進商行茶鋪 — NE Bo'ai×HY 1930s 3F Modernist Tan Tile + Grand Entrance Arch) ---
    else if (p.prototype === 'hero_seishin_modernist') {
      buildArcadeGroundFloor(sg, p, archTex.osakaOchreTile, 'arched', 2);
      const upperH = h - 4.1;
      addBox(sg, w - 0.1, upperH, d - 0.1, 0, 4.1 + upperH * 0.5, 0, makeBoxMatArray(archTex.osakaOchreTile, mats.pbr.washedTerrazzo));
      // Clean 1930s modernist horizontal banding + stepped roof parapet
      addBox(sg, w + 0.16, 0.34, d + 0.2, 0, 4.22, 0, mats.pbr.whiteStoneBand);
      addBox(sg, w + 0.22, 0.42, d + 0.26, 0, h + 0.08, 0, mats.pbr.whiteStoneBand);
      addBox(sg, w * 0.85, 0.9, 0.55, 0, h + 0.65, frontZ - 0.25, mats.pbr.washedTerrazzo);
      // Tall modernist steel-casement grid windows on 2F & 3F (sheet_03 Seishin photo!)
      for (const wy of [6.3, 9.9]) {
        for (const wx of [-w * 0.32, 0, w * 0.32]) {
          addFramedWindow(sg, wx, wy, frontZ + 0.02, 2.2, 2.45, 0, true, false);
        }
      }
      // West Bo'ai side windows
      for (const wy of [6.3, 9.9]) {
        for (const wz of [-d * 0.24, d * 0.18]) {
          addFramedWindow(sg, -w * 0.5 - 0.02, wy, wz, 2.0, 2.45, -Math.PI / 2, true, false);
        }
      }
      attachVerifiedSignage(sg, p);
    }

    // --- BESPOKE A-TIER HERO #5: TAIHOKU CREDIT COOP #87 (原臺北信用組合 — 1933 Kaoru Ide Romanesque Bank!) ---
    else if (p.prototype === 'hero_credit_coop_87') {
      // 1F Rusticated light-grey granite podium w/ central double-height twin-column grand portal + flanking side arches (sheet_04 & sheet_05!)
      addBox(sg, w - 0.04, 0.12, 3.64, 0, 0.06, frontZ - 1.82, arcadeFloorMat);
      // Rear main 1F bank hall
      addBox(sg, w - 0.1, 4.6, d - 3.64, 0, 2.3, -1.82, rusticatedGraniteMat);
      addBox(sg, w * 0.55, 3.2, 0.18, 0, 1.9, frontZ - 3.55, shopShowcaseMat);
      // Left & right projecting rusticated granite end pavilions with arched openings
      const sidePavW = w * 0.26;
      for (const sx of [-(w * 0.5 - sidePavW * 0.5), w * 0.5 - sidePavW * 0.5]) {
        const sideArch = new THREE.Mesh(
          track(createArchedWallGeo(sidePavW, 4.6, 0.95, 1, sidePavW * 0.56, 2.1)),
          rusticatedGraniteMat
        );
        sideArch.position.set(sx, 0, frontZ - 0.48);
        sg.add(sideArch);
      }
      // Central grand square-headed portal framed by twin classical stone columns!
      for (const cx of [-w * 0.16, w * 0.16]) {
        const col = new THREE.Mesh(track(new THREE.CylinderGeometry(0.32, 0.38, 4.4, 12)), mats.pbr.whiteStoneBand);
        col.position.set(cx, 2.2, frontZ - 0.46);
        sg.add(col);
        addBox(sg, 0.9, 0.45, 0.9, cx, 0.22, frontZ - 0.46, granitePlinthMat);
        addBox(sg, 0.9, 0.32, 0.9, cx, 4.45, frontZ - 0.46, mats.pbr.whiteStoneBand);
      }
      addBox(sg, w + 0.2, 0.55, d + 0.25, 0, 4.72, 0, rusticatedGraniteMat);

      // 2F–3F Warm Terracotta-Brown Brick Upper Body + Projecting End Pavilions (matching wm_taipei_credit_coop_2025.jpg!)
      addBox(sg, w - 0.1, 8.2, d - 0.1, 0, 9.1, 0, makeBoxMatArray(archTex.station2ndBrick, terracottaRoofMat));
      for (const sx of [-(w * 0.5 - sidePavW * 0.5), w * 0.5 - sidePavW * 0.5]) {
        addBox(sg, sidePavW + 0.15, 8.6, 0.5, sx, 9.2, frontZ - 0.1, archTex.station2ndBrick);
        // Paired tall narrow arched windows on 3F + rectangular windows on 2F of end pavilions
        addFramedWindow(sg, sx - 0.85, 6.7, frontZ + 0.18, 1.1, 2.1, 0, true, false);
        addFramedWindow(sg, sx + 0.85, 6.7, frontZ + 0.18, 1.1, 2.1, 0, true, false);
        addFramedWindow(sg, sx - 0.85, 10.35, frontZ + 0.18, 1.05, 2.45, 0, true, true);
        addFramedWindow(sg, sx + 0.85, 10.35, frontZ + 0.18, 1.05, 2.45, 0, true, true);
      }
      // 3 Central Tall Round-Arched 3F Windows w/ White Stone Surrounds & Semicircular Iron Balconies!
      for (const cwx of [-2.4, 0, 2.4]) {
        addFramedWindow(sg, cwx, 10.35, frontZ + 0.04, 1.7, 2.55, 0, true, true);
        // Semicircular white iron balcony Juliet railing
        const balc = new THREE.Mesh(
          track(new THREE.CylinderGeometry(0.95, 0.95, 0.65, 10, 1, true, 0, Math.PI)),
          mats.pbr.whiteStoneBand
        );
        balc.rotation.y = Math.PI / 2;
        balc.position.set(cwx, 9.25, frontZ + 0.15);
        sg.add(balc);
      }
      // Decorative corbelled stone cornice + terracotta hipped roof
      addBox(sg, w + 0.35, 0.52, d + 0.4, 0, 13.35, 0, rusticatedGraniteMat);
      const bankRoof = new THREE.Mesh(
        track(createTruncatedMansardGeo(w + 0.5, d + 0.5, w * 0.52, d * 0.45, 2.4)),
        terracottaRoofMat
      );
      bankRoof.position.set(0, 13.6, 0);
      sg.add(bankRoof);
      if (p.hasWallTripleLamp) {
        addWallTripleGlobeLamp(sg, -w * 0.24, 3.85, frontZ + 0.04, 0);
        addWallTripleGlobeLamp(sg, w * 0.24, 3.85, frontZ + 0.04, 0);
      }
    }

    // --- BESPOKE A-TIER HERO #6: IZUMI CLOCK SHOP #58 (和泉時計店 — 4F Slender Baroque Clock Tower, sheet_05!) ---
    else if (p.prototype === 'hero_izumi_clock_58') {
      buildArcadeGroundFloor(sg, p, mats.pbr.washedTerrazzo, 'arched', 1);
      // 2F–3F crisp washed-terrazzo vertical pilaster facade
      addBox(sg, w - 0.08, 7.6, d - 0.1, 0, 7.9, 0, makeBoxMatArray(mats.pbr.washedTerrazzo, mats.pbr.mansardSlate));
      for (const by of [4.22, 8.0, 11.7]) {
        addBox(sg, w + 0.2, 0.34, d + 0.22, 0, by, 0, mats.pbr.whiteStoneBand);
      }
      for (const wy of [6.15, 9.85]) {
        addFramedWindow(sg, -w * 0.22, wy, frontZ + 0.02, 1.45, 2.2, 0, true, false);
        addFramedWindow(sg, w * 0.22, wy, frontZ + 0.02, 1.45, 2.2, 0, true, false);
      }
      // Iconic 4F Projecting Clock Tower Crown w/ Circular Recessed Clock Medallion (wm_extant_hengyang_54_60_2024.jpg!)
      addBox(sg, w * 0.72, 3.4, 4.2, 0, 13.4, frontZ - 2.1, mats.pbr.washedTerrazzo);
      addBox(sg, w * 0.78, 0.36, 4.5, 0, 15.18, frontZ - 2.1, mats.pbr.whiteStoneBand);
      const clockRim = new THREE.Mesh(track(new THREE.CylinderGeometry(1.15, 1.15, 0.35, 16)), mats.pbr.whiteStoneBand);
      clockRim.rotation.x = Math.PI / 2;
      clockRim.position.set(0, 13.65, frontZ + 0.08);
      sg.add(clockRim);
      const clockFace = new THREE.Mesh(track(new THREE.CircleGeometry(0.92, 20)), izumiClockDialMat);
      clockFace.position.set(0, 13.65, frontZ + 0.27);
      sg.add(clockFace);
      const clockPed = new THREE.Mesh(
        track(createBaroquePedimentGeo(w * 0.74, 1.5, 0.55, 'curved')),
        mats.pbr.whiteStoneBand
      );
      clockPed.position.set(0, 15.32, frontZ - 0.15);
      sg.add(clockPed);
      attachVerifiedSignage(sg, p);
    }

    // --- BESPOKE A-TIER HERO #7: #1 DOMED CORNER TOWER (三葉商會 — 3F Tatsuno + Corner Dome Facing New Park West Gate!) ---
    else if (p.prototype === 'hero_domed_corner_1') {
      buildArcadeGroundFloor(sg, p, archTex.station2ndBrick, 'arched', 3);
      const upperH = h - 4.1;
      addBox(sg, w - 0.1, upperH, d - 0.1, 0, 4.1 + upperH * 0.5, 0, wallArr);
      for (const by of [4.22, 8.0, h]) {
        addBox(sg, w + 0.24, by === h ? 0.48 : 0.28, d + 0.24, 0, by, 0, mats.pbr.whiteStoneBand);
      }
      for (const wy of [6.1, 9.75]) {
        for (const wx of [-w * 0.3, 0, w * 0.3]) {
          addFramedWindow(sg, wx, wy, frontZ + 0.02, 1.75, 2.2, 0, true, wy > 8);
        }
      }
      // Corner octagonal domed turret facing New Park West Gate (SE corner = +X, +Z)
      const turret = createRibbedDomeGroup(
        2.85,
        3.4,
        2.1,
        8,
        mats.pbr.mansardSlate,
        mats.pbr.whiteStoneBand,
        upperWindowGlassMat,
        track
      );
      turret.position.set(w * 0.32, h + 0.1, frontZ - 2.4);
      sg.add(turret);
      attachVerifiedSignage(sg, p);
    }

    // --- PROTOTYPE 8: SAKAEMACHI 2F ARCHED GABLE SHOPHOUSE (Authentic Central North Row Rhythm, sheet_02 & sheet_03!) ---
    else if (p.prototype === 'sakaemachi_2f_arch_gable') {
      const archCnt = w >= 12.0 ? 3 : 2;
      buildArcadeGroundFloor(sg, p, wallSideMat, 'arched', archCnt);
      const upperH = Math.max(4.1, h - 4.1);
      addBox(sg, w - 0.08, upperH, d - 0.1, 0, 4.1 + upperH * 0.5, 0, wallArr);
      // Continuous horizontal stone belt course & molded upper cornice
      addBox(sg, w + 0.14, 0.32, d + 0.18, 0, 4.2, 0, mats.pbr.whiteStoneBand);
      addBox(sg, w + 0.22, 0.42, d + 0.24, 0, 4.1 + upperH + 0.08, 0, mats.pbr.whiteStoneBand);
      // Clamped framed mullion windows along 2F (2–3 bays based on parcel width!)
      const winCount = w >= 11.5 ? 3 : 2;
      for (let i = 0; i < winCount; i++) {
        const rawX = -w * 0.5 + ((i + 0.5) / winCount) * w;
        const wx = clampToParcelBounds(rawX, 1.85, w, 0.45);
        addFramedWindow(sg, wx, 4.1 + upperH * 0.52, frontZ + 0.02, 1.68, 2.25, 0, true, p.roofVariant === 'curved');
      }
      // Subtle vertical pilasters framing the 2F bays
      for (const px of [-w * 0.47, w * 0.47]) {
        addBox(sg, 0.34, upperH + 0.2, 0.24, px, 4.1 + upperH * 0.5, frontZ + 0.04, mats.pbr.whiteStoneBand);
      }
      // Alternating authentic Baroque curved gable vs stepped trapezoidal parapet (exact sheet_02 rhythm!)
      const pedVariant = p.roofVariant === 'stepped' ? 'stepped' : p.roofVariant === 'triangle' ? 'triangle' : 'curved';
      const pedW = Math.min(w - 0.5, w * 0.78);
      const ped = new THREE.Mesh(
        track(createBaroquePedimentGeo(pedW, pedVariant === 'curved' ? 2.15 : 1.75, 0.52, pedVariant)),
        mats.pbr.whiteStoneBand
      );
      ped.position.set(0, 4.1 + upperH + 0.22, frontZ - 0.2);
      sg.add(ped);
      // Pitched smoked kawara clay tile roof behind parapet
      const roof = new THREE.Mesh(track(createGabledRoofGeo(d - 1.4, 2.3, w - 0.2)), mats.photo.kawaraRoof);
      roof.rotation.y = Math.PI / 2;
      roof.position.set(0, 4.1 + upperH + 0.08, -0.4);
      sg.add(roof);
      attachVerifiedSignage(sg, p);
    }

    // --- PROTOTYPE 9: 3F TATSUNO RED-BRICK ARCADE (East North Row / #54 / #60) ---
    else if (p.prototype === 'sakaemachi_3f_tatsuno_arcade') {
      const archCnt = w >= 12.0 ? 3 : 2;
      buildArcadeGroundFloor(sg, p, wallSideMat, 'arched', archCnt);
      const upperH = Math.max(7.2, h - 4.1);
      addBox(sg, w - 0.08, upperH, d - 0.1, 0, 4.1 + upperH * 0.5, 0, wallArr);
      for (const by of [4.2, 4.1 + upperH * 0.5, 4.1 + upperH + 0.08]) {
        addBox(sg, w + 0.18, by > 4.1 + upperH ? 0.44 : 0.28, d + 0.22, 0, by, 0, mats.pbr.whiteStoneBand);
      }
      const winCount = w >= 12.0 ? 3 : 2;
      for (const wy of [4.1 + upperH * 0.27, 4.1 + upperH * 0.75]) {
        for (let i = 0; i < winCount; i++) {
          const wx = clampToParcelBounds(-w * 0.5 + ((i + 0.5) / winCount) * w, 1.75, w, 0.42);
          addFramedWindow(sg, wx, wy, frontZ + 0.02, 1.55, 2.05, 0, wy < 8.5, false);
        }
      }
      const ped = new THREE.Mesh(
        track(createBaroquePedimentGeo(w * 0.72, 1.9, 0.54, p.roofVariant === 'stepped' ? 'stepped' : 'curved')),
        mats.pbr.whiteStoneBand
      );
      ped.position.set(0, 4.1 + upperH + 0.22, frontZ - 0.2);
      sg.add(ped);
      const roof = new THREE.Mesh(track(createGabledRoofGeo(d - 1.4, 2.3, w - 0.2)), mats.photo.kawaraRoof);
      roof.rotation.y = Math.PI / 2;
      roof.position.set(0, 4.1 + upperH + 0.08, -0.4);
      sg.add(roof);
      attachVerifiedSignage(sg, p);
    }

    // --- PROTOTYPE 10: 1930s 3F MODERNIST TERRAZZO / OCHRE SQUARE-PIER HOUSE (#35, 西段北側秋本/山葉/岩田/藤井, #56) ---
    else if (p.prototype === 'sakaemachi_3f_modern_terrazzo') {
      buildArcadeGroundFloor(sg, p, wallSideMat, 'square_pier', 2);
      const upperH = Math.max(7.0, h - 4.1);
      addBox(sg, w - 0.08, upperH, d - 0.1, 0, 4.1 + upperH * 0.5, 0, makeBoxMatArray(wallSideMat, mats.pbr.washedTerrazzo));
      addBox(sg, w + 0.14, 0.3, d + 0.16, 0, 4.2, 0, mats.pbr.whiteStoneBand);
      addBox(sg, w + 0.2, 0.38, d + 0.22, 0, 4.1 + upperH + 0.08, 0, mats.pbr.whiteStoneBand);
      const winCount = w >= 12.0 ? 3 : 2;
      for (const wy of [4.1 + upperH * 0.27, 4.1 + upperH * 0.75]) {
        for (let i = 0; i < winCount; i++) {
          const wx = clampToParcelBounds(-w * 0.5 + ((i + 0.5) / winCount) * w, 1.9, w, 0.42);
          addFramedWindow(sg, wx, wy, frontZ + 0.02, 1.72, 2.15, 0, wy < 8.5, false);
        }
      }
      // Clean stepped 1930s parapet crown
      addBox(sg, w * 0.86, 0.85, 0.55, 0, 4.1 + upperH + 0.58, frontZ - 0.24, mats.pbr.whiteStoneBand);
      if (p.roofVariant === 'stepped') {
        addBox(sg, w * 0.44, 0.75, 0.58, 0, 4.1 + upperH + 1.32, frontZ - 0.24, mats.pbr.whiteStoneBand);
      }
      attachVerifiedSignage(sg, p);
    }

    // --- PROTOTYPE 11: B-TIER PERIOD ARCADE (Verified Location/Height, Conservative Low-Saturation, ZERO Invented Signage!) ---
    else if (p.prototype === 'b_tier_period_arcade') {
      const archCnt = w >= 12.0 ? 3 : 2;
      buildArcadeGroundFloor(sg, p, wallSideMat, p.finish === 'red_brick' ? 'arched' : 'square_pier', archCnt);
      const upperH = Math.max(4.4, h - 4.1);
      addBox(sg, w - 0.08, upperH, d - 0.1, 0, 4.1 + upperH * 0.5, 0, wallArr);
      addBox(sg, w + 0.12, 0.28, d + 0.16, 0, 4.18, 0, mats.pbr.whiteStoneBand);
      addBox(sg, w + 0.16, 0.36, d + 0.2, 0, 4.1 + upperH + 0.06, 0, mats.pbr.whiteStoneBand);
      const floorsUpper = upperH >= 6.8 ? 2 : 1;
      const winCount = w >= 12.0 ? 3 : 2;
      for (let f = 0; f < floorsUpper; f++) {
        const wy = 4.1 + ((f + 0.52) / floorsUpper) * upperH;
        for (let i = 0; i < winCount; i++) {
          const wx = clampToParcelBounds(-w * 0.5 + ((i + 0.5) / winCount) * w, 1.65, w, 0.45);
          addFramedWindow(sg, wx, wy, frontZ + 0.02, 1.5, 1.95, 0, f === 0, false);
        }
      }
      const roof = new THREE.Mesh(track(createGabledRoofGeo(d - 1.5, 2.0, w - 0.2)), mats.photo.kawaraRoof);
      roof.rotation.y = Math.PI / 2;
      roof.position.set(0, 4.1 + upperH + 0.06, -0.4);
      sg.add(roof);
      // STRICT B-TIER DISCIPLINE: zero fabricated signage!
    }

    // --- PROTOTYPE 12: STRICT C-TIER NEUTRAL PLACEHOLDER (SEG-W-S & Far-West Unverified Zones — ZERO Gables, ZERO Signage!) ---
    else {
      buildArcadeGroundFloor(sg, p, cTierNeutralMat, 'neutral_pier', 2);
      const upperH = Math.max(4.6, h - 4.1);
      addBox(sg, w - 0.08, upperH, d - 0.1, 0, 4.1 + upperH * 0.5, 0, makeBoxMatArray(cTierNeutralMat, cTierRoofMat));
      // Quiet minimal horizontal coping & restrained dark-matte window rhythm only
      addBox(sg, w + 0.08, 0.24, d + 0.1, 0, 4.1 + upperH + 0.1, 0, rusticatedGraniteMat);
      const floorsUpper = upperH >= 6.8 ? 2 : 1;
      const winCount = w >= 12.0 ? 3 : 2;
      for (let f = 0; f < floorsUpper; f++) {
        const wy = 4.1 + ((f + 0.52) / floorsUpper) * upperH;
        for (let i = 0; i < winCount; i++) {
          const wx = clampToParcelBounds(-w * 0.5 + ((i + 0.5) / winCount) * w, 1.5, w, 0.55);
          addBox(sg, 1.4, 1.75, 0.1, wx, wy, frontZ + 0.02, granitePlinthMat);
        }
      }
    }

    group.add(sg);
  }

  // =========================================================================
  // 3. EVIDENCE-VERIFIED STREET PROPS (左側通行燈柱 / チウイ六角柱 / 郵筒 / 新公園西門石柱 / 夜間賣出拱牌)
  // =========================================================================
  for (const prop of manifest.props) {
    const pg = new THREE.Group();
    pg.position.set(prop.x, 0, prop.z);
    pg.rotation.y = prop.rotY ?? 0;

    if (prop.kind === 'left_keep_lantern_pillar') {
      // Exact match to wm_lee_sakaemachi_intersection.jpg & wm_students_tsujiri_night_tcmb_check.jpg!
      // White tapered octagonal/cylindrical stone pillar + glowing 4-sided square lantern reading「左側通行」
      const base = new THREE.Mesh(track(new THREE.CylinderGeometry(0.42, 0.56, 0.65, 8)), mats.pbr.whiteStoneBand);
      base.position.y = 0.325;
      pg.add(base);
      const shaft = new THREE.Mesh(track(new THREE.CylinderGeometry(0.18, 0.26, 3.1, 10)), mats.pbr.whiteStoneBand);
      shaft.position.y = 2.15;
      pg.add(shaft);
      const cap = new THREE.Mesh(track(new THREE.BoxGeometry(0.95, 0.14, 0.95)), mats.darkIron);
      cap.position.y = 3.74;
      pg.add(cap);
      const tex = registerTex(
        makeCanvasTex(
          128,
          128,
          (ctx, s) => {
            ctx.fillStyle = '#f4eedf';
            ctx.fillRect(0, 0, s, s);
            ctx.strokeStyle = '#25282c';
            ctx.lineWidth = 6;
            ctx.strokeRect(4, 4, s - 8, s - 8);
            ctx.fillStyle = '#181a1d';
            ctx.font = 'bold 42px "Noto Serif TC", serif';
            ctx.textAlign = 'center';
            ctx.textBaseline = 'middle';
            ctx.fillText('通', 36, 38);
            ctx.fillText('行', 36, 90);
            ctx.fillText('左', 92, 38);
            ctx.fillText('側', 92, 90);
          },
          1,
          1,
          true
        )
      );
      const lMat = trackMat(
        new THREE.MeshStandardMaterial({
          map: tex ?? undefined,
          emissive: new THREE.Color('#ffda8f'),
          emissiveMap: tex ?? undefined,
          emissiveIntensity: 0.25,
          roughness: 0.35,
        })
      );
      lanternSignMats.push(lMat);
      addBox(pg, 0.88, 0.88, 0.88, 0, 4.22, 0, lMat);
      const finialCap = new THREE.Mesh(track(new THREE.ConeGeometry(0.66, 0.38, 4)), mats.darkIron);
      finialCap.rotation.y = Math.PI / 4;
      finialCap.position.y = 4.82;
      pg.add(finialCap);
    } else if (prop.kind === 'chui_hex_signal_pillar') {
      // Exact match to wm_lee_1942_kikumoto_kigensetsu.jpg — hexagonal dark stone plinth + `チウイ` glowing traffic signal pillar!
      const plinth = new THREE.Mesh(track(new THREE.CylinderGeometry(0.65, 0.72, 1.05, 6)), granitePlinthMat);
      plinth.position.y = 0.525;
      pg.add(plinth);
      const shaft = new THREE.Mesh(track(new THREE.CylinderGeometry(0.18, 0.22, 2.35, 6)), mats.lampPole);
      shaft.position.y = 2.2;
      pg.add(shaft);
      const tex = registerTex(
        makeCanvasTex(
          128,
          128,
          (ctx, s) => {
            ctx.fillStyle = '#f2e8cc';
            ctx.fillRect(0, 0, s, s);
            ctx.strokeStyle = '#1e2022';
            ctx.lineWidth = 6;
            ctx.strokeRect(4, 4, s - 8, s - 8);
            ctx.fillStyle = '#16181a';
            ctx.font = 'bold 34px sans-serif';
            ctx.textAlign = 'center';
            ctx.textBaseline = 'middle';
            ctx.fillText('チ', 64, 28);
            ctx.fillText('ウ', 64, 64);
            ctx.fillText('イ', 64, 100);
          },
          1,
          1,
          true
        )
      );
      const cMat = trackMat(
        new THREE.MeshStandardMaterial({
          map: tex ?? undefined,
          emissive: new THREE.Color('#ffcf75'),
          emissiveMap: tex ?? undefined,
          emissiveIntensity: 0.25,
          roughness: 0.35,
        })
      );
      lanternSignMats.push(cMat);
      const hexBox = new THREE.Mesh(track(new THREE.CylinderGeometry(0.55, 0.55, 0.92, 6)), cMat);
      hexBox.position.y = 3.78;
      pg.add(hexBox);
      const hexRoof = new THREE.Mesh(track(new THREE.ConeGeometry(0.64, 0.42, 6)), mats.darkIron);
      hexRoof.position.y = 4.42;
      pg.add(hexRoof);
    } else if (prop.kind === 'cylindrical_postbox') {
      // 1930s Japanese red cylindrical cast-iron postbox (matching wm_lee_1942_sakaemachi_seishin.jpg!)
      const pBase = new THREE.Mesh(track(new THREE.CylinderGeometry(0.32, 0.36, 0.32, 12)), granitePlinthMat);
      pBase.position.y = 0.16;
      pg.add(pBase);
      const pBody = new THREE.Mesh(track(new THREE.CylinderGeometry(0.24, 0.26, 1.15, 12)), postboxRedMat);
      pBody.position.y = 0.88;
      pg.add(pBody);
      const pCap = new THREE.Mesh(track(new THREE.SphereGeometry(0.27, 10, 8, 0, Math.PI * 2, 0, Math.PI * 0.5)), postboxRedMat);
      pCap.position.y = 1.44;
      pg.add(pCap);
    } else if (prop.kind === 'park_gate_twin_pillars') {
      // Taipei New Park West Gate Granite Pillars w/ Twin Globes (matching wm_sakaemachi_dori_postcard.jpg!)
      for (const pz of [-5.2, 5.2]) {
        addBox(pg, 1.65, 0.85, 1.65, 0, 0.42, pz, granitePlinthMat);
        addBox(pg, 1.28, 3.25, 1.28, 0, 2.45, pz, rusticatedGraniteMat);
        addBox(pg, 1.55, 0.36, 1.55, 0, 4.18, pz, mats.pbr.whiteStoneBand);
        // Wrought-iron twin-globe finial atop each granite gate pillar
        const stem = new THREE.Mesh(track(new THREE.CylinderGeometry(0.06, 0.08, 0.72, 6)), mats.lampPole);
        stem.position.set(0, 4.68, pz);
        pg.add(stem);
        addBox(pg, 0.08, 0.08, 0.86, 0, 4.92, pz, mats.lampPole);
        for (const go of [-0.36, 0.36]) {
          const g = new THREE.Mesh(track(new THREE.SphereGeometry(0.22, 8, 8)), wallGlobeMat);
          g.position.set(0, 5.18, pz + go);
          pg.add(g);
        }
      }
    } else if (prop.kind === 'night_festival_banner') {
      // Illuminated overhead banner「榮町聯合大賣出」(exact match to wm_lee_school_boys_night.jpg — visible at Dusk & Night only!)
      const span = prop.spanWidth ?? 18.6;
      addBox(pg, 0.14, 0.14, span, 0, 5.65, 0, mats.darkIron);
      addBox(pg, 0.1, 0.1, span, 0, 4.65, 0, mats.darkIron);
      const bMat = createHorizontalSignMat(prop.text ?? '出賣大合聯町榮', 'red_cream');
      const panel = new THREE.Mesh(track(new THREE.BoxGeometry(0.18, 1.15, 7.6)), bMat);
      panel.position.set(0, 5.18, 0);
      pg.add(panel);
      pg.visible = false; // Daytime keeps clean unobstructed vista matching wm_lee_sakaemachi_intersection.jpg!
      nightOnlyGroups.push(pg);
    }

    group.add(pg);
  }

  // =========================================================================
  // 4. SOUTH-SIDE MULTI-CROSSARM WOODEN UTILITY POLES + OVERHEAD WIRES (Verified in sheet_01 & sheet_02!)
  // =========================================================================
  const wireMat = trackMat(new THREE.LineBasicMaterial({ color: 0x242629, transparent: true, opacity: 0.58 }));
  const uPoleGeo = track(new THREE.CylinderGeometry(0.11, 0.19, 10.6, 7));
  const uArmGeo = track(new THREE.BoxGeometry(0.14, 0.14, 1.95));

  for (const line of manifest.utilityLines) {
    const arms = line.crossarms ?? 3;
    const pts = line.points;
    for (let i = 0; i < pts.length; i++) {
      const [px, pz] = pts[i];
      const pole = new THREE.Mesh(uPoleGeo, mats.pbr.hinokiTimber);
      pole.position.set(px, 5.3, pz);
      group.add(pole);
      for (let a = 0; a < arms; a++) {
        const ay = 8.4 + a * 0.72;
        const arm = new THREE.Mesh(uArmGeo, mats.pbr.hinokiTimber);
        arm.position.set(px, ay, pz);
        group.add(arm);
        if (i < pts.length - 1) {
          const [nx, nz] = pts[i + 1];
          for (const side of [-0.72, 0.72]) {
            const curve = new THREE.QuadraticBezierCurve3(
              new THREE.Vector3(px, ay, pz + side),
              new THREE.Vector3((px + nx) * 0.5, ay - 0.75, (pz + nz) * 0.5 + side),
              new THREE.Vector3(nx, ay, nz + side)
            );
            group.add(new THREE.Line(track(new THREE.BufferGeometry().setFromPoints(curve.getPoints(8))), wireMat));
          }
        }
      }
    }
  }

  // =========================================================================
  // 5. STATIC GEOMETRY DRAW-CALL BATCHING BY MATERIAL (3,000+ meshes -> ~45 batched draw calls!)
  // Dramatically boosts 1080p desktop & mobile WebGL FPS while preserving every dynamic material & texture!
  // =========================================================================
  group.updateMatrixWorld(true);
  const nightSet = new Set<THREE.Object3D>(nightOnlyGroups);
  const isInsideNightOnly = (obj: THREE.Object3D): boolean => {
    let cur: THREE.Object3D | null = obj;
    while (cur) {
      if (nightSet.has(cur)) return true;
      cur = cur.parent;
    }
    return false;
  };

  const buckets = new Map<THREE.Material, THREE.BufferGeometry[]>();
  const toRemove: THREE.Mesh[] = [];

  group.traverse((obj) => {
    if (!(obj instanceof THREE.Mesh)) return;
    if (isInsideNightOnly(obj)) return;
    if (Array.isArray(obj.material)) return; // Preserve multi-material wall+roof boxes intact (only ~38 total)
    const mat = obj.material as THREE.Material;
    const rawGeo = obj.geometry;
    if (!rawGeo || !rawGeo.attributes.position) return;

    const g = rawGeo.index ? rawGeo.toNonIndexed() : rawGeo.clone();
    // Strip any extraneous attributes so mergeGeometries receives identical attribute schemas (position + normal + uv)
    for (const key of Object.keys(g.attributes)) {
      if (key !== 'position' && key !== 'normal' && key !== 'uv') {
        g.deleteAttribute(key);
      }
    }
    if (!g.attributes.normal) g.computeVertexNormals();
    if (!g.attributes.uv) {
      const count = g.attributes.position.count;
      g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(count * 2), 2));
    }
    g.applyMatrix4(obj.matrixWorld);

    let list = buckets.get(mat);
    if (!list) {
      list = [];
      buckets.set(mat, list);
    }
    list.push(g);
    toRemove.push(obj);
  });

  const mergedGroup = new THREE.Group();
  mergedGroup.name = `MergedStatic_${manifest.districtId}`;
  for (const [mat, geos] of buckets) {
    if (geos.length === 0) continue;
    const merged = mergeGeometries(geos, false);
    for (const g of geos) g.dispose();
    if (merged) {
      track(merged);
      const m = new THREE.Mesh(merged, mat);
      m.castShadow = true;
      m.receiveShadow = true;
      m.matrixAutoUpdate = false;
      m.updateMatrix();
      mergedGroup.add(m);
    }
  }
  for (const mesh of toRemove) {
    mesh.parent?.remove(mesh);
  }
  group.add(mergedGroup);

  function setNightIllumination(nightFactor: number, blackoutFactor: number) {
    const dim = 1 - blackoutFactor * 0.65;
    shopShowcaseMat.emissiveIntensity = (0.06 + nightFactor * 1.45) * dim;
    upperWindowGlassMat.emissiveIntensity = nightFactor * 1.15 * dim;
    wallGlobeMat.emissiveIntensity = (0.12 + nightFactor * 2.4) * dim;
    stringBulbMat.emissiveIntensity = (0.04 + nightFactor * 2.8) * dim;
    for (const sm of lanternSignMats) {
      sm.emissiveIntensity = (0.04 + nightFactor * 1.15) * dim;
    }
    for (const ng of nightOnlyGroups) {
      ng.visible = nightFactor > 0.25;
    }
  }

  return {
    group,
    setNightIllumination,
    parcelCount: manifest.parcels.length,
    tierCounts,
    dispose: () => {
      for (const t of localTextures) t.dispose();
    },
  };
}
