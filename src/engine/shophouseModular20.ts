import * as THREE from 'three';
import type { MaterialLibrary } from './materials';
import type { DedicatedArchiveTextures } from './photoTextureStitcher';
import { LANDMARKS, getNorthSansendoZ } from './spatialData';
import {
  getRoadById,
  getRoadCenterXAtZ,
  getRoadCenterZAtX,
  getRoadHeadingRad,
  isOBBClearOfCorridors,
} from './roadNetwork';
import {
  createArchedWallGeo,
  createBaroquePedimentGeo,
  createGabledRoofGeo,
  createShophouseSignboardKit,
  createTruncatedMansardGeo,
} from './archGeometry';

/**
 * 5 Distinct 1940 Taihoku District Shophouse Archetypes (打破複製貼上!).
 * Narrow historic plots (6.8–8.2m frontage, 17.5–20.5m depth), rear courtyard wings (後落),
 * district-matched materials, roofs, arcades, vertical hanging signs & horizontal fascia plaques.
 */
export type ShophouseArchetypeId =
  | 'sakaemachi_ginza'
  | 'honmachi_tatsuno'
  | 'omotemachi_modern'
  | 'kyomachi_early'
  | 'kenseicho_wholesale';

export interface ShophouseArchetypeSpec {
  id: ShophouseArchetypeId;
  labelZh: string;
  bayWidthRange: [number, number];
  lotDepthRange: [number, number];
  floors: [number, number];
  arcadeDepthM: number;
  arcadeStyle: 'square_pier' | 'arched_brick';
  roofOptions: Array<'artdeco' | 'mansard' | 'curved' | 'triangle' | 'stepped' | 'kawara'>;
}

export const SHOPHOUSE_ARCHETYPES: Record<ShophouseArchetypeId, ShophouseArchetypeSpec> = {
  sakaemachi_ginza: {
    id: 'sakaemachi_ginza',
    labelZh: '榮町銀座裝飾藝術／馬薩商廈',
    bayWidthRange: [7.2, 8.2],
    lotDepthRange: [18.0, 20.5],
    floors: [3, 3],
    arcadeDepthM: 3.64,
    arcadeStyle: 'square_pier',
    roofOptions: ['artdeco', 'mansard', 'stepped'],
  },
  honmachi_tatsuno: {
    id: 'honmachi_tatsuno',
    labelZh: '本町辰野紅磚古典拱廊書局街屋',
    bayWidthRange: [6.8, 7.8],
    lotDepthRange: [17.5, 20.0],
    floors: [2, 3],
    arcadeDepthM: 3.64,
    arcadeStyle: 'arched_brick',
    roofOptions: ['curved', 'triangle', 'mansard'],
  },
  omotemachi_modern: {
    id: 'omotemachi_modern',
    labelZh: '表町昭和現代主義洗石子／溝面磚商社',
    bayWidthRange: [7.4, 8.2],
    lotDepthRange: [18.0, 20.2],
    floors: [3, 3],
    arcadeDepthM: 3.64,
    arcadeStyle: 'square_pier',
    roofOptions: ['artdeco', 'stepped'],
  },
  kyomachi_early: {
    id: 'kyomachi_early',
    labelZh: '京町／大和町明治大正市區改正牌樓街屋',
    bayWidthRange: [6.8, 7.6],
    lotDepthRange: [17.5, 19.5],
    floors: [2, 2],
    arcadeDepthM: 3.5,
    arcadeStyle: 'arched_brick',
    roofOptions: ['triangle', 'curved', 'stepped'],
  },
  kenseicho_wholesale: {
    id: 'kenseicho_wholesale',
    labelZh: '建成町後驛磚木混合批發店屋',
    bayWidthRange: [6.8, 7.8],
    lotDepthRange: [16.5, 18.8],
    floors: [2, 2],
    arcadeDepthM: 3.1,
    arcadeStyle: 'square_pier',
    roofOptions: ['kawara', 'triangle'],
  },
};

export interface ModularShophouseResult {
  group: THREE.Group;
  totalPlots: number;
  totalRearUnits: number;
  archetypeCounts: Record<ShophouseArchetypeId, number>;
  dispose: () => void;
}

interface PlotPlacement {
  x: number;
  z: number;
  w: number;
  h: number;
  d: number;
  rotY: number;
  archetype: ShophouseArchetypeId;
  wallVariant: number; // 0..4
  roofType: 'artdeco' | 'mansard' | 'curved' | 'triangle' | 'stepped' | 'kawara';
  arcadeDepth: number;
  hasVerticalSign: boolean;
  hasHorizontalSign: boolean;
  signIdx: number;
}

interface RearUnitPlacement {
  x: number;
  z: number;
  w: number;
  h: number;
  d: number;
  rotY: number;
  style: number; // 0 = brick, 1 = hinoki, 2 = terrazzo
}

interface RoadBoundBlock {
  westRoad?: string;
  eastRoad?: string;
  northRoad?: string;
  southRoad?: string;
  xMinFallback: number;
  xMaxFallback: number;
  zMinFallback: number;
  zMaxFallback: number;
  defaultArchetype: ShophouseArchetypeId;
}

function archetypeForRoad(roadId: string | undefined, fallback: ShophouseArchetypeId): ShophouseArchetypeId {
  if (!roadId) return fallback;
  if (roadId === 'sakaemachi' || roadId === 'xiangyang') return 'sakaemachi_ginza';
  if (roadId === 'honmachi' || roadId === 'huaining') return 'honmachi_tatsuno';
  if (roadId === 'omotemachi' || roadId === 'xuchang' || roadId === 'hankou') return 'omotemachi_modern';
  if (roadId === 'kyomachi' || roadId === 'yamatocho' || roadId === 'baoqing_west') return 'kyomachi_early';
  if (roadId === 'huayin' || roadId === 'changan_w' || roadId === 'nanjing_w' || roadId === 'chongqing_n' || roadId === 'taiyuan' || roadId === 'chengde') {
    return 'kenseicho_wholesale';
  }
  return fallback;
}

export function buildModularShophouseSystem20(
  mats: MaterialLibrary,
  archTex: DedicatedArchiveTextures,
  track: <T extends THREE.BufferGeometry>(g: T) => T
): ModularShophouseResult {
  const group = new THREE.Group();
  group.name = 'Modular_Shophouses_v20';
  const localMaterials: THREE.Material[] = [];
  const localTextures: THREE.Texture[] = [];

  let seed = 19402026;
  const rand = () => {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    return seed / 4294967296;
  };

  const toWorldXZ = (x: number, z: number, rotY: number, lx: number, lz: number): [number, number] => {
    const c = Math.cos(rotY);
    const s = Math.sin(rotY);
    return [x + lx * c + lz * s, z - lx * s + lz * c];
  };

  function isClearForShophouse(x: number, z: number, w: number, d: number, rotY: number): boolean {
    // Do NOT generate unverified speculative arcades along Zhonghua Rd (West San-sen-dō rail corridor)
    if (x < -640) return false;
    const nsZ = getNorthSansendoZ(x);
    if (z < nsZ && z > -134 && x > -280 && x < 245) return false;
    if (!isOBBClearOfCorridors(x, z, w, d, rotY, true, 0.35)) return false;

    // Exclude hero heritage rows & major campus footprints
    if (x > -528 && x < -496 && z > 66 && z < 170) return false; // 京町改正古蹟街屋
    if (x > -750 && x < -300 && z > 570 && z < 648) return false; // v5.3 榮町通整街區資料驅動實景群（懷寧街→西三線道全段）
    if (Math.hypot(x + 372.7, z - 154.9) < 30) return false; // 消防組詰所暨火見櫓
    if (Math.hypot(x - 308, z - 436) < 66) return false; // 北二女／立法院
    if (Math.hypot(x - 282, z - 588) < 36) return false; // 幸町教會／濟南教會
    if (Math.hypot(x + 332, z - 988) < 70) return false; // 北一女／光復樓
    if (Math.hypot(x + 346, z - 810) < 44 || Math.hypot(x + 348, z - 906) < 42) return false;
    if (Math.hypot(x + 622, z - 810) < 44 || Math.hypot(x + 622, z - 906) < 44) return false;
    if (Math.hypot(x + 146, z + 177) < 58) return false; // 後站冰廠
    if (Math.hypot(x - 62, z + 162) < 78) return false; // 後站菸廠
    if (Math.hypot(x + 216, z + 104) < 52) return false; // 後驛木造站房

    for (const lm of LANDMARKS) {
      const r =
        lm.id === 'Taihoku_New_Park'
          ? 128
          : lm.id === 'Taiwan_Railway_Hotel'
            ? 42
            : lm.id === 'Akashicho_Governor_Residence_Cluster'
              ? 64
              : lm.id === 'Taihoku_City_Hall_1940' || lm.id === 'Taihoku_Prefectural_Hall'
                ? 58
                : lm.id === 'Taihoku_Roundhouse'
                  ? 65
                  : lm.id === 'NTU_Hospital_Old'
                    ? 86
                    : lm.id === 'Taihoku_Public_Hall'
                      ? 44
                      : lm.id === 'Land_Bank_Kangyo' || lm.id === 'Mitsui_Bussan_Building'
                        ? 24
                        : 38;
      if (Math.hypot(x - lm.x, z - lm.z) < r) return false;
    }
    return true;
  }

  const cityBlocks: RoadBoundBlock[] = [
    // 表町通 ↔ 懷寧街
    { westRoad: 'huaining', eastRoad: 'omotemachi', northRoad: 'north_sansendo', southRoad: 'xuchang', xMinFallback: -285, xMaxFallback: -210, zMinFallback: 120, zMaxFallback: 205, defaultArchetype: 'omotemachi_modern' },
    { westRoad: 'huaining', eastRoad: 'omotemachi', northRoad: 'xuchang', southRoad: 'hankou', xMinFallback: -285, xMaxFallback: -210, zMinFallback: 215, zMaxFallback: 330, defaultArchetype: 'omotemachi_modern' },
    { westRoad: 'huaining', eastRoad: 'omotemachi', northRoad: 'hankou', southRoad: 'xiangyang', xMinFallback: -285, xMaxFallback: -210, zMinFallback: 338, zMaxFallback: 488, defaultArchetype: 'omotemachi_modern' },
    // 懷寧街 ↔ 本町通
    { westRoad: 'honmachi', eastRoad: 'huaining', northRoad: 'north_sansendo', southRoad: 'xuchang', xMinFallback: -368, xMaxFallback: -305, zMinFallback: 105, zMaxFallback: 203, defaultArchetype: 'honmachi_tatsuno' },
    { westRoad: 'honmachi', eastRoad: 'huaining', northRoad: 'xuchang', southRoad: 'hankou', xMinFallback: -368, xMaxFallback: -305, zMinFallback: 215, zMaxFallback: 326, defaultArchetype: 'honmachi_tatsuno' },
    { westRoad: 'honmachi', eastRoad: 'huaining', northRoad: 'hankou', southRoad: 'xiangyang', xMinFallback: -368, xMaxFallback: -305, zMinFallback: 338, zMaxFallback: 486, defaultArchetype: 'honmachi_tatsuno' },
    { westRoad: 'honmachi', eastRoad: 'huaining', northRoad: 'xiangyang', southRoad: 'sakaemachi', xMinFallback: -368, xMaxFallback: -305, zMinFallback: 508, zMaxFallback: 598, defaultArchetype: 'sakaemachi_ginza' },
    { westRoad: 'honmachi', eastRoad: 'huaining', northRoad: 'sakaemachi', xMinFallback: -368, xMaxFallback: -305, zMinFallback: 622, zMaxFallback: 760, defaultArchetype: 'sakaemachi_ginza' },
    // 本町通 ↔ 京町通
    { westRoad: 'kyomachi', eastRoad: 'honmachi', northRoad: 'north_sansendo', southRoad: 'xuchang', xMinFallback: -528, xMaxFallback: -394, zMinFallback: 82, zMaxFallback: 202, defaultArchetype: 'honmachi_tatsuno' },
    { westRoad: 'kyomachi', eastRoad: 'honmachi', northRoad: 'xuchang', southRoad: 'hankou', xMinFallback: -528, xMaxFallback: -394, zMinFallback: 214, zMaxFallback: 326, defaultArchetype: 'honmachi_tatsuno' },
    { westRoad: 'kyomachi', eastRoad: 'honmachi', northRoad: 'hankou', southRoad: 'xiangyang', xMinFallback: -528, xMaxFallback: -394, zMinFallback: 338, zMaxFallback: 486, defaultArchetype: 'honmachi_tatsuno' },
    { westRoad: 'kyomachi', eastRoad: 'honmachi', northRoad: 'xiangyang', southRoad: 'sakaemachi', xMinFallback: -528, xMaxFallback: -394, zMinFallback: 508, zMaxFallback: 598, defaultArchetype: 'sakaemachi_ginza' },
    { westRoad: 'kyomachi', eastRoad: 'honmachi', northRoad: 'sakaemachi', southRoad: 'baoqing_west', xMinFallback: -528, xMaxFallback: -394, zMinFallback: 622, zMaxFallback: 755, defaultArchetype: 'sakaemachi_ginza' },
    // 京町通 ↔ 大和町
    { westRoad: 'yamatocho', eastRoad: 'kyomachi', northRoad: 'north_sansendo', southRoad: 'xuchang', xMinFallback: -638, xMaxFallback: -552, zMinFallback: 120, zMaxFallback: 200, defaultArchetype: 'kyomachi_early' },
    { westRoad: 'yamatocho', eastRoad: 'kyomachi', northRoad: 'xuchang', southRoad: 'hankou', xMinFallback: -638, xMaxFallback: -552, zMinFallback: 212, zMaxFallback: 324, defaultArchetype: 'kyomachi_early' },
    { westRoad: 'yamatocho', eastRoad: 'kyomachi', northRoad: 'hankou', southRoad: 'xiangyang', xMinFallback: -638, xMaxFallback: -552, zMinFallback: 336, zMaxFallback: 484, defaultArchetype: 'kyomachi_early' },
    { westRoad: 'yamatocho', eastRoad: 'kyomachi', northRoad: 'xiangyang', southRoad: 'sakaemachi', xMinFallback: -638, xMaxFallback: -552, zMinFallback: 506, zMaxFallback: 596, defaultArchetype: 'sakaemachi_ginza' },
    { westRoad: 'yamatocho', eastRoad: 'kyomachi', northRoad: 'sakaemachi', southRoad: 'baoqing_west', xMinFallback: -638, xMaxFallback: -552, zMinFallback: 620, zMaxFallback: 755, defaultArchetype: 'kyomachi_early' },
    // 表町通東側 ↔ 公園路
    { westRoad: 'omotemachi', eastRoad: 'gongyuan', northRoad: 'xuchang', southRoad: 'hankou', xMinFallback: -188, xMaxFallback: 30, zMinFallback: 222, zMaxFallback: 334, defaultArchetype: 'omotemachi_modern' },
    { westRoad: 'omotemachi', eastRoad: 'gongyuan', northRoad: 'hankou', southRoad: 'xiangyang', xMinFallback: -188, xMaxFallback: 24, zMinFallback: 344, zMaxFallback: 488, defaultArchetype: 'omotemachi_modern' },
    // 公園路東側 ↔ 中山南路
    { westRoad: 'gongyuan', eastRoad: 'east_sansendo_south', northRoad: 'xuchang', southRoad: 'hankou', xMinFallback: 55, xMaxFallback: 195, zMinFallback: 232, zMaxFallback: 338, defaultArchetype: 'omotemachi_modern' },
    { westRoad: 'gongyuan', eastRoad: 'east_sansendo_south', northRoad: 'hankou', southRoad: 'xiangyang', xMinFallback: 50, xMaxFallback: 190, zMinFallback: 348, zMaxFallback: 490, defaultArchetype: 'omotemachi_modern' },
    // 中山南路東側 樺山町商業街廓
    { xMinFallback: 418, xMaxFallback: 558, zMinFallback: 316, zMaxFallback: 404, defaultArchetype: 'kenseicho_wholesale' },
    { xMinFallback: 418, xMaxFallback: 558, zMinFallback: 424, zMaxFallback: 548, defaultArchetype: 'kenseicho_wholesale' },
    // 後車站 建成町 / 華陰街 / 太原路批發商業街廓 (2.0 新增!)
    { westRoad: 'chongqing_n', eastRoad: 'taiyuan', northRoad: 'changan_w', southRoad: 'huayin', xMinFallback: -372, xMaxFallback: -256, zMinFallback: -236, zMaxFallback: -144, defaultArchetype: 'kenseicho_wholesale' },
    { westRoad: 'taiyuan', eastRoad: 'chengde', northRoad: 'changan_w', southRoad: 'huayin', xMinFallback: -240, xMaxFallback: -54, zMinFallback: -236, zMaxFallback: -144, defaultArchetype: 'kenseicho_wholesale' },
    { westRoad: 'chongqing_n', eastRoad: 'taiyuan', northRoad: 'nanjing_w', southRoad: 'changan_w', xMinFallback: -372, xMaxFallback: -256, zMinFallback: -328, zMaxFallback: -256, defaultArchetype: 'kenseicho_wholesale' },
    { westRoad: 'taiyuan', eastRoad: 'chengde', northRoad: 'nanjing_w', southRoad: 'changan_w', xMinFallback: -240, xMaxFallback: -54, zMinFallback: -328, zMaxFallback: -256, defaultArchetype: 'kenseicho_wholesale' },
  ];

  const curbGap = 0.45;
  const plots: PlotPlacement[] = [];
  const rearUnits: RearUnitPlacement[] = [];
  const courtyardPads: Array<[number, number, number, number]> = [];
  const archetypeCounts: Record<ShophouseArchetypeId, number> = {
    sakaemachi_ginza: 0,
    honmachi_tatsuno: 0,
    omotemachi_modern: 0,
    kyomachi_early: 0,
    kenseicho_wholesale: 0,
  };

  const getWestCurbX = (blk: RoadBoundBlock, z: number) => {
    if (!blk.westRoad) return { x: blk.xMinFallback, rotY: -Math.PI / 2 };
    const r = getRoadById(blk.westRoad);
    const h = getRoadHeadingRad(blk.westRoad);
    const edgeOff = (r.width * 0.5 + r.sidewalkExtra + curbGap) / Math.max(0.5, Math.abs(Math.cos(h)));
    return { x: getRoadCenterXAtZ(blk.westRoad, z) + edgeOff, rotY: -Math.PI / 2 + h };
  };
  const getEastCurbX = (blk: RoadBoundBlock, z: number) => {
    if (!blk.eastRoad) return { x: blk.xMaxFallback, rotY: Math.PI / 2 };
    const r = getRoadById(blk.eastRoad);
    const h = getRoadHeadingRad(blk.eastRoad);
    const edgeOff = (r.width * 0.5 + r.sidewalkExtra + curbGap) / Math.max(0.5, Math.abs(Math.cos(h)));
    return { x: getRoadCenterXAtZ(blk.eastRoad, z) - edgeOff, rotY: Math.PI / 2 + h };
  };
  const getNorthCurbZ = (blk: RoadBoundBlock, x: number) => {
    if (!blk.northRoad) return { z: blk.zMinFallback, rotY: Math.PI };
    const r = getRoadById(blk.northRoad);
    const theta = Math.atan2(r.z2 - r.z1, r.x2 - r.x1);
    const edgeOff = (r.width * 0.5 + r.sidewalkExtra + curbGap) / Math.max(0.5, Math.abs(Math.cos(theta)));
    return { z: getRoadCenterZAtX(blk.northRoad, x) + edgeOff, rotY: Math.PI - theta };
  };
  const getSouthCurbZ = (blk: RoadBoundBlock, x: number) => {
    if (!blk.southRoad) return { z: blk.zMaxFallback, rotY: 0 };
    const r = getRoadById(blk.southRoad);
    const theta = Math.atan2(r.z2 - r.z1, r.x2 - r.x1);
    const edgeOff = (r.width * 0.5 + r.sidewalkExtra + curbGap) / Math.max(0.5, Math.abs(Math.cos(theta)));
    return { z: getRoadCenterZAtX(blk.southRoad, x) - edgeOff, rotY: -theta };
  };

  let plotCounter = 0;

  const pickWallVariant = (arch: ShophouseArchetypeId, idx: number): number => {
    // 0: station2ndBrick, 1: osakaOchreTile, 2: washedTerrazzoCrisp, 3: defenseOliveGrooveTile, 4: northGateBrick/hinoki
    if (arch === 'sakaemachi_ginza') return [1, 2, 0, 1, 2][idx % 5];
    if (arch === 'honmachi_tatsuno') return [0, 0, 4, 1, 0][idx % 5];
    if (arch === 'omotemachi_modern') return [2, 3, 2, 1, 2][idx % 5];
    if (arch === 'kyomachi_early') return [4, 0, 1, 4, 2][idx % 5];
    return [4, 0, 4, 2, 4][idx % 5];
  };

  const pushPlot = (
    x: number,
    z: number,
    w: number,
    d: number,
    rotY: number,
    arch: ShophouseArchetypeId
  ) => {
    if (!isClearForShophouse(x, z, w, d, rotY)) return false;
    const spec = SHOPHOUSE_ARCHETYPES[arch];
    // Controlled organic floor-height modulation (±1 floor every 3–4 plots)
    const minF = spec.floors[0];
    const maxF = spec.floors[1];
    let fl = minF === maxF ? minF : (plotCounter % 3 === 0 ? maxF : minF);
    if (plotCounter % 7 === 0 && maxF < 3 && arch !== 'kenseicho_wholesale') fl = maxF + 1;
    const h = 3.7 + (fl - 1) * 3.45 + (rand() - 0.5) * 0.35;
    const roofType = spec.roofOptions[Math.floor(rand() * spec.roofOptions.length)];

    plots.push({
      x,
      z,
      w: w - 0.08,
      h,
      d,
      rotY,
      archetype: arch,
      wallVariant: pickWallVariant(arch, plotCounter),
      roofType,
      arcadeDepth: spec.arcadeDepthM,
      hasVerticalSign:
        arch === 'sakaemachi_ginza'
          ? plotCounter % 2 === 0
          : arch === 'kenseicho_wholesale'
            ? plotCounter % 4 === 0
            : plotCounter % 3 === 0,
      hasHorizontalSign: plotCounter % 2 === 0 || arch === 'sakaemachi_ginza',
      signIdx: plotCounter,
    });
    archetypeCounts[arch]++;
    plotCounter++;
    return true;
  };

  for (const blk of cityBlocks) {
    const midX = (blk.xMinFallback + blk.xMaxFallback) * 0.5;
    const midZ = (blk.zMinFallback + blk.zMaxFallback) * 0.5;
    const x1Mid = getWestCurbX(blk, midZ).x;
    const x2Mid = getEastCurbX(blk, midZ).x;
    const z1Mid = getNorthCurbZ(blk, midX).z;
    const z2Mid = getSouthCurbZ(blk, midX).z;
    const spanX = x2Mid - x1Mid;
    const spanZ = z2Mid - z1Mid;

    const archWest = archetypeForRoad(blk.westRoad, blk.defaultArchetype);
    const archEast = archetypeForRoad(blk.eastRoad, blk.defaultArchetype);
    const archNorth = archetypeForRoad(blk.northRoad, blk.defaultArchetype);
    const archSouth = archetypeForRoad(blk.southRoad, blk.defaultArchetype);

    const avgDepth = 18.2;

    // 1. N-S Frontages (narrow 6.8–8.2m plot rhythm!)
    const zStart = Math.min(blk.zMinFallback, z1Mid);
    const zEnd = Math.max(blk.zMaxFallback, z2Mid);
    let zw = zStart + 3.6;
    while (zw <= zEnd - 3.0) {
      const spW = SHOPHOUSE_ARCHETYPES[archWest];
      const pw = spW.bayWidthRange[0] + rand() * (spW.bayWidthRange[1] - spW.bayWidthRange[0]);
      const pd = spW.lotDepthRange[0] + rand() * (spW.lotDepthRange[1] - spW.lotDepthRange[0]);
      const wCurb = getWestCurbX(blk, zw);
      pushPlot(wCurb.x + pd * 0.5, zw, pw, pd, wCurb.rotY, archWest);
      zw += pw;
    }

    if (spanX >= avgDepth * 2 + 2) {
      let ze = zStart + 3.6;
      while (ze <= zEnd - 3.0) {
        const spE = SHOPHOUSE_ARCHETYPES[archEast];
        const pw = spE.bayWidthRange[0] + rand() * (spE.bayWidthRange[1] - spE.bayWidthRange[0]);
        const pd = spE.lotDepthRange[0] + rand() * (spE.lotDepthRange[1] - spE.lotDepthRange[0]);
        const eCurb = getEastCurbX(blk, ze);
        pushPlot(eCurb.x - pd * 0.5, ze, pw, pd, eCurb.rotY, archEast);
        ze += pw;
      }
    }

    // 2. E-W Cross-Street Frontages (narrow plot rhythm!)
    const innerX1 = x1Mid + avgDepth + 0.6;
    const innerX2 = x2Mid - avgDepth - 0.6;
    let xn = innerX1 + 3.4;
    while (xn <= innerX2 - 3.0) {
      const spN = SHOPHOUSE_ARCHETYPES[archNorth];
      const pw = spN.bayWidthRange[0] + rand() * (spN.bayWidthRange[1] - spN.bayWidthRange[0]);
      const pd = spN.lotDepthRange[0] + rand() * (spN.lotDepthRange[1] - spN.lotDepthRange[0]);
      const nCurb = getNorthCurbZ(blk, xn);
      pushPlot(xn, nCurb.z + pd * 0.5, pw, pd, nCurb.rotY, archNorth);
      xn += pw;
    }

    if (spanZ >= avgDepth * 2 + 2) {
      let xs = innerX1 + 3.4;
      while (xs <= innerX2 - 3.0) {
        const spS = SHOPHOUSE_ARCHETYPES[archSouth];
        const pw = spS.bayWidthRange[0] + rand() * (spS.bayWidthRange[1] - spS.bayWidthRange[0]);
        const pd = spS.lotDepthRange[0] + rand() * (spS.lotDepthRange[1] - spS.lotDepthRange[0]);
        const sCurb = getSouthCurbZ(blk, xs);
        pushPlot(xs, sCurb.z - pd * 0.5, pw, pd, sCurb.rotY, archSouth);
        xs += pw;
      }
    }

    // 3. Eliminate Oversized Empty Block Centers: gravel courtyard pad + Rear Wings (後落) + internal lane rows!
    const courtMinX = x1Mid + avgDepth + 1.5;
    const courtMaxX = x2Mid - avgDepth - 1.5;
    const courtMinZ = z1Mid + avgDepth + 1.5;
    const courtMaxZ = z2Mid - avgDepth - 1.5;
    const cw = courtMaxX - courtMinX;
    const cd = courtMaxZ - courtMinZ;

    if (cw > 8 && cd > 8) {
      const cx = (courtMinX + courtMaxX) * 0.5;
      const cz = (courtMinZ + courtMaxZ) * 0.5;
      if (isOBBClearOfCorridors(cx, cz, cw, cd, 0, true, 0.5)) {
        courtyardPads.push([cx, cz, cw, cd]);
      }

      // Pack 1–2 story rear courtyard workshops/annexes (後落) separated by 4.8m lightwells (天井)
      const lightwellGap = 4.6;
      const rx1 = courtMinX + lightwellGap;
      const rx2 = courtMaxX - lightwellGap;
      const rz1 = courtMinZ + lightwellGap;
      const rz2 = courtMaxZ - lightwellGap;
      const unitW = 10.6;
      const unitD = 9.4;

      if (rx2 - rx1 >= unitD && rz2 - rz1 >= unitW) {
        // West & East inner courtyard rows (back-to-back or facing an inner 5.4m lane!)
        const laneStepX = cw > 92 ? unitD + 5.6 : unitD + 4.8;
        for (let x = rx1 + unitD * 0.5; x <= rx2 - unitD * 0.5 + 0.5; x += laneStepX) {
          for (let z = rz1 + unitW * 0.5; z <= rz2 - unitW * 0.5 + 0.5; z += unitW + 1.2) {
            if (isClearForShophouse(x, z, unitW, unitD, Math.PI / 2)) {
              const fl2 = rand() < 0.55;
              rearUnits.push({
                x,
                z,
                w: unitW - 0.3,
                h: fl2 ? 6.6 + rand() * 0.9 : 4.2 + rand() * 0.6,
                d: unitD - 0.4,
                rotY: Math.PI / 2,
                style: Math.floor(rand() * 3),
              });
            }
          }
        }
      }
    }
  }

  // Subtle weathered gravel/stone inner-block courtyard ground pad (replaces giant empty green lawns!)
  const unitBox = track(new THREE.BoxGeometry(1, 1, 1));
  const dummy = new THREE.Object3D();
  if (courtyardPads.length > 0) {
    const courtMat = new THREE.MeshStandardMaterial({
      color: new THREE.Color('#7B766C'),
      roughness: 0.94,
      metalness: 0.0,
    });
    localMaterials.push(courtMat);
    const yardInst = new THREE.InstancedMesh(unitBox, courtMat, courtyardPads.length);
    courtyardPads.forEach(([cx, cz, cw, cd], idx) => {
      dummy.position.set(cx, 0.11, cz);
      dummy.rotation.set(0, 0, 0);
      dummy.scale.set(cw, 0.14, cd);
      dummy.updateMatrix();
      yardInst.setMatrixAt(idx, dummy.matrix);
    });
    yardInst.receiveShadow = true;
    yardInst.instanceMatrix.needsUpdate = true;
    yardInst.computeBoundingSphere();
    yardInst.matrixAutoUpdate = false;
    yardInst.updateMatrix();
    group.add(yardInst);
  }

  // Wall material buckets (5 crisp procedural/calibrated materials — zero blurry photo crops!)
  const makeWallTop = (wMat: THREE.Material, topMat: THREE.Material): THREE.Material[] => [
    wMat,
    wMat,
    topMat,
    topMat,
    wMat,
    wMat,
  ];
  const darkRoofSlab = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#54514B'),
    roughness: 0.9,
    metalness: 0.02,
  });
  localMaterials.push(darkRoofSlab);
  const placeholderA = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#BEB6A8'),
    roughness: 0.9,
    metalness: 0.02,
  });
  const placeholderB = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#ADA497'),
    roughness: 0.92,
    metalness: 0.02,
  });
  const placeholderC = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#A09285'),
    roughness: 0.92,
    metalness: 0.02,
  });
  const placeholderD = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#958C80'),
    roughness: 0.92,
    metalness: 0.02,
  });
  const placeholderE = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#8E7E73'),
    roughness: 0.92,
    metalness: 0.02,
  });
  localMaterials.push(placeholderA, placeholderB, placeholderC, placeholderD, placeholderE);
  const wallMatSets: THREE.Material[][] = [
    makeWallTop(placeholderA, darkRoofSlab),
    makeWallTop(placeholderB, darkRoofSlab),
    makeWallTop(placeholderC, darkRoofSlab),
    makeWallTop(placeholderD, darkRoofSlab),
    makeWallTop(placeholderE, darkRoofSlab),
  ];

  // Shared geometries for instancing (keeps draw calls low < 80 across 1,000+ plots!)
  const unitGableRoof = track(createGabledRoofGeo(1.06, 0.5, 1.06));
  const unitMansard = track(createTruncatedMansardGeo(1.0, 1.0, 0.62, 0.62, 1.0));
  const gableCurveGeo = track(createBaroquePedimentGeo(1, 1, 1, 'curved'));
  const gableTriGeo = track(createBaroquePedimentGeo(1, 1, 1, 'triangle'));
  const gableStepGeo = track(createBaroquePedimentGeo(1, 1, 1, 'stepped'));
  const archArcadeGeo = track(createArchedWallGeo(7.2, 3.75, 0.52, 2, 2.4, 1.75));

  const totalPlots = plots.length;
  const shop1FInst = new THREE.InstancedMesh(unitBox, mats.pbr.hinokiTimber, totalPlots);
  const shopWinGlowInst = new THREE.InstancedMesh(unitBox, mats.windowWarmNight, totalPlots);
  const upperWinInst = new THREE.InstancedMesh(unitBox, mats.windowDay, totalPlots * 4);
  const sillBeltInst = new THREE.InstancedMesh(unitBox, archTex.rusticatedCreamStone, totalPlots * 2);
  const pierInst = new THREE.InstancedMesh(unitBox, archTex.rusticatedCreamStone, totalPlots * 3);
  const archBrickInst = new THREE.InstancedMesh(archArcadeGeo, archTex.station2ndBrick, totalPlots);

  const kawaraRoofInst = new THREE.InstancedMesh(unitGableRoof, mats.photo.kawaraRoof, totalPlots);
  const mansardRoofInst = new THREE.InstancedMesh(unitMansard, archTex.mansardSlateCrisp, totalPlots);
  const dormerInst = new THREE.InstancedMesh(unitBox, archTex.rusticatedCreamStone, totalPlots);
  const gableCurveInst = new THREE.InstancedMesh(gableCurveGeo, archTex.rusticatedCreamStone, totalPlots);
  const gableTriInst = new THREE.InstancedMesh(gableTriGeo, archTex.factoryRedBrick, totalPlots);
  const gableStepInst = new THREE.InstancedMesh(gableStepGeo, archTex.rusticatedCreamStone, totalPlots);
  const artDecoCrownInst = new THREE.InstancedMesh(unitBox, archTex.rusticatedCreamStone, totalPlots * 2);

  // Wall buckets
  const buckets: PlotPlacement[][] = [[], [], [], [], []];
  for (const p of plots) buckets[p.wallVariant].push(p);

  // Signboards attached directly in shophouse coordinates (16 vertical + 12 horizontal!)
  const signKit = createShophouseSignboardKit();
  localMaterials.push(...signKit.verticalMaterials, ...signKit.horizontalMaterials);
  localTextures.push(...signKit.textures);
  const vSignGeo = track(new THREE.BoxGeometry(0.14, 3.6, 0.92));
  const hSignGeo = track(new THREE.BoxGeometry(4.4, 0.85, 0.14));
  const vSignBuckets: Array<Array<[number, number, number, number]>> = signKit.verticalMaterials.map(() => []);
  const hSignBuckets: Array<Array<[number, number, number, number]>> = signKit.horizontalMaterials.map(() => []);

  let pIdx = 0;
  let winIdx = 0;
  let sillIdx = 0;
  let pierIdx = 0;
  let archIdx = 0;
  let kawaraIdx = 0;
  let manIdx = 0;
  let dormIdx = 0;
  let gcIdx = 0;
  let gtIdx = 0;
  let gsIdx = 0;
  let adIdx = 0;

  for (let b = 0; b < 5; b++) {
    const list = buckets[b];
    if (!list.length) continue;
    const upperInst = new THREE.InstancedMesh(unitBox, wallMatSets[b], list.length);
    upperInst.castShadow = true;
    upperInst.receiveShadow = true;

    list.forEach((p, i) => {
      const upperH = Math.max(3.4, p.h - 3.7);
      // 2F–3F main masonry body overhanging arcade
      dummy.position.set(p.x, 3.7 + upperH * 0.5, p.z);
      dummy.rotation.set(0, p.rotY, 0);
      dummy.scale.set(p.w, upperH, p.d);
      dummy.updateMatrix();
      upperInst.setMatrixAt(i, dummy.matrix);

      // Recessed 1F shopfront behind arcade
      const recD = Math.max(4.5, p.d - p.arcadeDepth);
      const [f1x, f1z] = toWorldXZ(p.x, p.z, p.rotY, 0, -p.arcadeDepth * 0.5);
      dummy.position.set(f1x, 1.85, f1z);
      dummy.rotation.set(0, p.rotY, 0);
      dummy.scale.set(p.w - 0.25, 3.7, recD);
      dummy.updateMatrix();
      shop1FInst.setMatrixAt(pIdx, dummy.matrix);

      // Warm glowing 1F display window inside arcade
      const [gx, gz] = toWorldXZ(p.x, p.z, p.rotY, 0, p.d * 0.5 - p.arcadeDepth + 0.14);
      dummy.position.set(gx, 2.05, gz);
      dummy.rotation.set(0, p.rotY, 0);
      dummy.scale.set(p.w * 0.72, 2.15, 0.16);
      dummy.updateMatrix();
      shopWinGlowInst.setMatrixAt(pIdx, dummy.matrix);

      // Continuous cornice & 2F window-sill belt
      const [bx, bz] = toWorldXZ(p.x, p.z, p.rotY, 0, 0.05);
      dummy.position.set(bx, 3.78, bz);
      dummy.rotation.set(0, p.rotY, 0);
      dummy.scale.set(p.w + 0.08, 0.3, p.d + 0.25);
      dummy.updateMatrix();
      sillBeltInst.setMatrixAt(sillIdx++, dummy.matrix);
      const [cxTop, czTop] = toWorldXZ(p.x, p.z, p.rotY, 0, p.d * 0.5 - 0.16);
      dummy.position.set(cxTop, p.h + 0.06, czTop);
      dummy.scale.set(p.w + 0.14, 0.36, 0.72);
      dummy.updateMatrix();
      sillBeltInst.setMatrixAt(sillIdx++, dummy.matrix);

      // Upper facade sculpted windows (2 per floor on narrow 7m front!)
      const has3F = p.h >= 10.0;
      const floorsY = has3F ? [5.65, 8.95] : [5.75];
      for (const fy of floorsY) {
        for (const ox of [-p.w * 0.23, p.w * 0.23]) {
          const [wx, wz] = toWorldXZ(p.x, p.z, p.rotY, ox, p.d * 0.5 + 0.08);
          dummy.position.set(wx, fy, wz);
          dummy.rotation.set(0, p.rotY, 0);
          dummy.scale.set(p.w * 0.24, 1.95, 0.2);
          dummy.updateMatrix();
          upperWinInst.setMatrixAt(winIdx++, dummy.matrix);
        }
      }

      // 1F Arcade Style: 2-arch semicircular brick arcade vs crisp square stone piers
      const spec = SHOPHOUSE_ARCHETYPES[p.archetype];
      if (spec.arcadeStyle === 'arched_brick') {
        const [ax, az] = toWorldXZ(p.x, p.z, p.rotY, 0, p.d * 0.5 - 0.35);
        dummy.position.set(ax, 0, az);
        dummy.rotation.set(0, p.rotY, 0);
        dummy.scale.set(p.w / 7.2, 1.0, 1.0);
        dummy.updateMatrix();
        archBrickInst.setMatrixAt(archIdx++, dummy.matrix);
      } else {
        for (const frac of [-0.44, 0, 0.44]) {
          const [cx, cz] = toWorldXZ(p.x, p.z, p.rotY, p.w * frac, p.d * 0.5 - 0.36);
          dummy.position.set(cx, 1.85, cz);
          dummy.rotation.set(0, p.rotY, 0);
          dummy.scale.set(0.54, 3.7, 0.54);
          dummy.updateMatrix();
          pierInst.setMatrixAt(pierIdx++, dummy.matrix);
        }
      }

      // Distinct Roof / Parapet Profile
      if (p.roofType === 'mansard') {
        dummy.position.set(p.x, p.h + 0.12, p.z);
        dummy.rotation.set(0, p.rotY, 0);
        dummy.scale.set(p.w * 0.98, 2.55, p.d * 0.94);
        dummy.updateMatrix();
        mansardRoofInst.setMatrixAt(manIdx++, dummy.matrix);

        const [dx, dz] = toWorldXZ(p.x, p.z, p.rotY, 0, p.d * 0.38);
        dummy.position.set(dx, p.h + 1.15, dz);
        dummy.rotation.set(0, p.rotY, 0);
        dummy.scale.set(1.6, 1.45, 1.35);
        dummy.updateMatrix();
        dormerInst.setMatrixAt(dormIdx++, dummy.matrix);
      } else if (p.roofType === 'artdeco') {
        const [rx, rz] = toWorldXZ(p.x, p.z, p.rotY, 0, p.d * 0.47);
        dummy.position.set(rx, p.h + 0.72, rz);
        dummy.rotation.set(0, p.rotY, 0);
        dummy.scale.set(p.w * 0.72, 1.3, 0.58);
        dummy.updateMatrix();
        artDecoCrownInst.setMatrixAt(adIdx++, dummy.matrix);
        dummy.position.set(rx, p.h + 1.65, rz);
        dummy.scale.set(p.w * 0.4, 0.85, 0.62);
        dummy.updateMatrix();
        artDecoCrownInst.setMatrixAt(adIdx++, dummy.matrix);
      } else {
        // Pitched kawara tile roof behind pediment parapet
        const roofH = p.roofType === 'kawara' ? 2.15 : 1.75;
        const [rx, rz] = toWorldXZ(p.x, p.z, p.rotY, 0, p.roofType === 'kawara' ? 0.15 : -0.25);
        dummy.position.set(rx, p.h - 0.04, rz);
        dummy.rotation.set(0, p.rotY + Math.PI / 2, 0);
        dummy.scale.set(p.d * (p.roofType === 'kawara' ? 0.96 : 0.94), roofH * 2.0, p.w * 0.96);
        dummy.updateMatrix();
        kawaraRoofInst.setMatrixAt(kawaraIdx++, dummy.matrix);

        if (p.roofType !== 'kawara') {
          const [px, pz] = toWorldXZ(p.x, p.z, p.rotY, 0, p.d * 0.47);
          dummy.position.set(px, p.h - 0.02, pz);
          dummy.rotation.set(0, p.rotY, 0);
          dummy.scale.set(p.w * 0.72, 1.65, 0.45);
          dummy.updateMatrix();
          if (p.roofType === 'curved') gableCurveInst.setMatrixAt(gcIdx++, dummy.matrix);
          else if (p.roofType === 'triangle') gableTriInst.setMatrixAt(gtIdx++, dummy.matrix);
          else gableStepInst.setMatrixAt(gsIdx++, dummy.matrix);
        }
      }

      // Signboards anchored directly inside facade curb margin (zero floating over asphalt!)
      if (p.hasVerticalSign) {
        const [sx, sz] = toWorldXZ(p.x, p.z, p.rotY, p.w * 0.36, p.d * 0.5 + 0.52);
        vSignBuckets[p.signIdx % vSignBuckets.length].push([sx, Math.min(6.4, p.h - 2.1), sz, p.rotY]);
      }
      if (p.hasHorizontalSign) {
        const [hx, hz] = toWorldXZ(p.x, p.z, p.rotY, 0, p.d * 0.5 + 0.14);
        hSignBuckets[p.signIdx % hSignBuckets.length].push([hx, 3.85, hz, p.rotY]);
      }
      pIdx++;
    });

    upperInst.instanceMatrix.needsUpdate = true;
    upperInst.computeBoundingSphere();
    upperInst.matrixAutoUpdate = false;
    upperInst.updateMatrix();
    group.add(upperInst);
  }

  // Finalize instanced counts & matrices
  upperWinInst.count = winIdx;
  sillBeltInst.count = sillIdx;
  pierInst.count = pierIdx;
  archBrickInst.count = archIdx;
  kawaraRoofInst.count = kawaraIdx;
  mansardRoofInst.count = manIdx;
  dormerInst.count = 0;
  gableCurveInst.count = 0;
  gableTriInst.count = 0;
  gableStepInst.count = 0;
  artDecoCrownInst.count = adIdx;

  // Placeholder massing rule: keep clean muted block silhouettes & windows; omit speculative signboards/ornaments on undocumented blocks
  for (const inst of [
    shop1FInst,
    shopWinGlowInst,
    upperWinInst,
    sillBeltInst,
    pierInst,
    archBrickInst,
    kawaraRoofInst,
    mansardRoofInst,
    artDecoCrownInst,
  ]) {
    if (inst.count === 0) continue;
    inst.castShadow = inst !== shopWinGlowInst && inst !== upperWinInst;
    inst.receiveShadow = true;
    inst.instanceMatrix.needsUpdate = true;
    inst.computeBoundingSphere();
    inst.matrixAutoUpdate = false;
    inst.updateMatrix();
    group.add(inst);
  }
  // Suppress unused variable warnings for intentionally disabled unverified signboards
  void vSignGeo;
  void hSignGeo;
  void vSignBuckets;
  void hSignBuckets;

  // Rear Courtyard Service/Residential Wings (後落) eliminating empty lawns inside city blocks!
  if (rearUnits.length > 0) {
    const rearWallSets: THREE.Material[][] = [
      makeWallTop(archTex.factoryRedBrick, mats.pbr.tatsunoBrick),
      makeWallTop(mats.photo.hinokiDormWall, mats.pbr.hinokiTimber),
      makeWallTop(archTex.washedTerrazzoCrisp, mats.pbr.washedTerrazzo),
    ];
    const rearBuckets: RearUnitPlacement[][] = [[], [], []];
    for (const r of rearUnits) rearBuckets[r.style].push(r);
    const rearRoofInst = new THREE.InstancedMesh(unitGableRoof, mats.photo.kawaraRoof, rearUnits.length);
    let rIdx = 0;

    for (let s = 0; s < 3; s++) {
      const list = rearBuckets[s];
      if (!list.length) continue;
      const bodyInst = new THREE.InstancedMesh(unitBox, rearWallSets[s], list.length);
      list.forEach((u, i) => {
        dummy.position.set(u.x, u.h * 0.5, u.z);
        dummy.rotation.set(0, u.rotY, 0);
        dummy.scale.set(u.w, u.h, u.d);
        dummy.updateMatrix();
        bodyInst.setMatrixAt(i, dummy.matrix);

        dummy.position.set(u.x, u.h - 0.04, u.z);
        dummy.rotation.set(0, u.rotY + Math.PI / 2, 0);
        dummy.scale.set(u.d * 0.98, 2.8, u.w * 0.98);
        dummy.updateMatrix();
        rearRoofInst.setMatrixAt(rIdx++, dummy.matrix);
      });
      bodyInst.castShadow = true;
      bodyInst.receiveShadow = true;
      bodyInst.instanceMatrix.needsUpdate = true;
      bodyInst.computeBoundingSphere();
      bodyInst.matrixAutoUpdate = false;
      bodyInst.updateMatrix();
      group.add(bodyInst);
    }
    rearRoofInst.count = rIdx;
    rearRoofInst.castShadow = true;
    rearRoofInst.receiveShadow = true;
    rearRoofInst.instanceMatrix.needsUpdate = true;
    rearRoofInst.computeBoundingSphere();
    rearRoofInst.matrixAutoUpdate = false;
    rearRoofInst.updateMatrix();
    group.add(rearRoofInst);
  }

  return {
    group,
    totalPlots,
    totalRearUnits: rearUnits.length,
    archetypeCounts,
    dispose: () => {
      for (const t of localTextures) t.dispose();
      for (const m of localMaterials) m.dispose();
    },
  };
}
