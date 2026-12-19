import {
  getEastSansendoX,
  getMainRailZ,
  getNorthSansendoZ,
} from './spatialData';

export type RoadTier =
  | 'north_boulevard'
  | 'east_boulevard'
  | 'west_boulevard'
  | 'ketagalan'
  | 'ns_avenue'
  | 'ew_street'
  | 'backstation'
  | 'alley'
  | 'rail';

export interface CanonicalRoadSegment {
  id: string;
  name: string;
  tier: RoadTier;
  x1: number;
  z1: number;
  x2: number;
  z2: number;
  width: number;
  sidewalkExtra: number; // extra meters on EACH side when withSidewalks = true
  withSidewalks: boolean;
  /** Distinct Y surface height (m) so crossing tiers never Z-fight */
  roadSurfaceY: number;
  /** Distinct sidewalk top Y (m), strictly below roadSurfaceY */
  sidewalkTopY: number;
}

/**
 * Single Source of Truth for 1940 Taihoku road & rail corridors (Right-Handed Y-Up, 1 unit = 1m).
 * Shared by urbanBase.ts (rendering), landmarksOuter.ts (flush curb snapping & OBB clearance),
 * and trafficSystem.ts (bus/vehicle lane alignment) so roads and buildings never drift apart.
 */
export const CANONICAL_ROADS: CanonicalRoadSegment[] = [
  // 1. Primary San-sen-dō Boulevards (tiered Y: 0.084 / 0.092 / 0.100m — zero Z-fighting!)
  {
    id: 'north_sansendo',
    name: '北三線道(忠孝西/東路)',
    tier: 'north_boulevard',
    x1: -700,
    z1: getNorthSansendoZ(-700),
    x2: 980,
    z2: getNorthSansendoZ(980),
    width: 40,
    sidewalkExtra: 3.2,
    withSidewalks: true,
    roadSurfaceY: 0.100,
    sidewalkTopY: 0.048,
  },
  {
    id: 'east_sansendo_south',
    name: '東三線道南段(中山南路)',
    tier: 'east_boulevard',
    x1: getEastSansendoX(960),
    z1: 960,
    x2: getEastSansendoX(221),
    z2: 221,
    width: 40,
    sidewalkExtra: 3.2,
    withSidewalks: true,
    roadSurfaceY: 0.092,
    sidewalkTopY: 0.046,
  },
  {
    id: 'east_sansendo_mid',
    name: '東三線道中段(中山北路一段)',
    tier: 'east_boulevard',
    x1: getEastSansendoX(221),
    z1: 221,
    x2: getEastSansendoX(-535),
    z2: -535,
    width: 40,
    sidewalkExtra: 3.2,
    withSidewalks: true,
    roadSurfaceY: 0.092,
    sidewalkTopY: 0.046,
  },
  {
    id: 'east_sansendo_north',
    name: '東三線道北段(御成町北段)',
    tier: 'east_boulevard',
    x1: getEastSansendoX(-535),
    z1: -535,
    x2: getEastSansendoX(-980),
    z2: -980,
    width: 40,
    sidewalkExtra: 3.2,
    withSidewalks: true,
    roadSurfaceY: 0.092,
    sidewalkTopY: 0.046,
  },
  {
    id: 'west_sansendo',
    name: '西三線道(中華路一段)',
    tier: 'west_boulevard',
    x1: -740,
    z1: 120,
    x2: -830,
    z2: 920,
    width: 32,
    sidewalkExtra: 3.2,
    withSidewalks: true,
    roadSurfaceY: 0.084,
    sidewalkTopY: 0.044,
  },

  // 2. Primary N-S Avenues inside Chengnei (tiered Y: 0.076m, tightened 1.8m curb-to-arcade margin!)
  {
    id: 'omotemachi',
    name: '表町通(館前路)',
    tier: 'ns_avenue',
    x1: -198,
    z1: getNorthSansendoZ(-198),
    x2: -202,
    z2: 512,
    width: 18,
    sidewalkExtra: 1.8,
    withSidewalks: true,
    roadSurfaceY: 0.076,
    sidewalkTopY: 0.040,
  },
  {
    id: 'honmachi',
    name: '本町通(重慶南路)',
    tier: 'ns_avenue',
    x1: -376,
    z1: getNorthSansendoZ(-376),
    x2: -386,
    z2: 880,
    width: 18,
    sidewalkExtra: 1.8,
    withSidewalks: true,
    roadSurfaceY: 0.076,
    sidewalkTopY: 0.040,
  },
  {
    id: 'kyomachi',
    name: '京町通(博愛路)',
    tier: 'ns_avenue',
    x1: -535,
    z1: getNorthSansendoZ(-535),
    x2: -548,
    z2: 840,
    width: 16,
    sidewalkExtra: 1.8,
    withSidewalks: true,
    roadSurfaceY: 0.076,
    sidewalkTopY: 0.040,
  },
  {
    id: 'yamatocho',
    name: '大和町通(延平南路)',
    tier: 'ns_avenue',
    x1: -645,
    z1: getNorthSansendoZ(-645) + 18,
    x2: -658,
    z2: 780,
    width: 15,
    sidewalkExtra: 1.8,
    withSidewalks: true,
    roadSurfaceY: 0.076,
    sidewalkTopY: 0.040,
  },
  {
    id: 'huaining',
    name: '懷寧街',
    tier: 'ns_avenue',
    x1: -292,
    z1: getNorthSansendoZ(-292),
    x2: -298,
    z2: 820,
    width: 13,
    sidewalkExtra: 1.8,
    withSidewalks: true,
    roadSurfaceY: 0.074,
    sidewalkTopY: 0.039,
  },
  {
    id: 'gongyuan',
    name: '公園路',
    tier: 'ns_avenue',
    x1: 48,
    z1: getNorthSansendoZ(48),
    x2: 22,
    z2: 840,
    width: 16,
    sidewalkExtra: 1.8,
    withSidewalks: true,
    roadSurfaceY: 0.076,
    sidewalkTopY: 0.040,
  },

  // 3. E-W Commercial Cross-Streets inside Chengnei (tiered Y: 0.066–0.080m, tightened 1.8m sidewalks!)
  {
    id: 'xuchang',
    name: '許昌街/青島西路',
    tier: 'ew_street',
    x1: -620,
    z1: 202,
    x2: 235,
    z2: 224,
    width: 13,
    sidewalkExtra: 1.8,
    withSidewalks: true,
    roadSurfaceY: 0.066,
    sidewalkTopY: 0.036,
  },
  {
    id: 'hankou',
    name: '漢口街一段',
    tier: 'ew_street',
    x1: -660,
    z1: 326,
    x2: 205,
    z2: 344,
    width: 13,
    sidewalkExtra: 1.8,
    withSidewalks: true,
    roadSurfaceY: 0.066,
    sidewalkTopY: 0.036,
  },
  {
    id: 'xiangyang',
    name: '襄陽路',
    tier: 'ew_street',
    x1: -720,
    z1: 494,
    x2: 210,
    z2: 502,
    width: 18,
    sidewalkExtra: 1.8,
    withSidewalks: true,
    roadSurfaceY: 0.068,
    sidewalkTopY: 0.037,
  },
  {
    id: 'sakaemachi',
    name: '榮町通(衡陽路)',
    tier: 'ew_street',
    x1: -760,
    z1: 608,
    x2: -210,
    z2: 612,
    width: 18,
    sidewalkExtra: 1.8,
    withSidewalks: true,
    roadSurfaceY: 0.068,
    sidewalkTopY: 0.037,
  },
  // Historically calibrated Ketagalan Blvd: terminates cleanly at Chongqing S. Rd (-386) in front of Presidential Office!
  {
    id: 'ketagalan',
    name: '凱達格蘭大道(總督府前廣場軸線)',
    tier: 'ketagalan',
    x1: -386,
    z1: 858,
    x2: 420,
    z2: 862,
    width: 22,
    sidewalkExtra: 3.2,
    withSidewalks: true,
    roadSurfaceY: 0.080,
    sidewalkTopY: 0.042,
  },
  // Baoqing Rd (西段北側道路，繞行總督府與台電總部北緣連接中華路，不再穿過總督府本體!)
  {
    id: 'baoqing_west',
    name: '寶慶路(西段)',
    tier: 'ew_street',
    x1: -760,
    z1: 766,
    x2: -384,
    z2: 769,
    width: 16,
    sidewalkExtra: 1.8,
    withSidewalks: true,
    roadSurfaceY: 0.068,
    sidewalkTopY: 0.037,
  },

  // 4. Back-Station Roads (建成町 / 下奎府町 — tightened 1.8m sidewalks)
  {
    id: 'huayin',
    name: '華陰街/鄭州路',
    tier: 'backstation',
    x1: -520,
    z1: -134,
    x2: -46,
    z2: -130,
    width: 13,
    sidewalkExtra: 1.8,
    withSidewalks: true,
    roadSurfaceY: 0.066,
    sidewalkTopY: 0.036,
  },
  {
    id: 'changan_w',
    name: '長安西路',
    tier: 'backstation',
    x1: -520,
    z1: -246,
    x2: 250,
    z2: -242,
    width: 13,
    sidewalkExtra: 1.8,
    withSidewalks: true,
    roadSurfaceY: 0.066,
    sidewalkTopY: 0.036,
  },
  {
    id: 'nanjing_w',
    name: '南京西路南側',
    tier: 'backstation',
    x1: -520,
    z1: -338,
    x2: 265,
    z2: -334,
    width: 15,
    sidewalkExtra: 1.8,
    withSidewalks: true,
    roadSurfaceY: 0.066,
    sidewalkTopY: 0.036,
  },
  {
    id: 'chongqing_n',
    name: '重慶北路',
    tier: 'backstation',
    x1: -380,
    z1: -134,
    x2: -390,
    z2: -440,
    width: 13,
    sidewalkExtra: 1.8,
    withSidewalks: true,
    roadSurfaceY: 0.074,
    sidewalkTopY: 0.039,
  },
  {
    id: 'taiyuan',
    name: '太原路',
    tier: 'backstation',
    x1: -248,
    z1: -134,
    x2: -248,
    z2: -440,
    width: 13,
    sidewalkExtra: 1.8,
    withSidewalks: true,
    roadSurfaceY: 0.074,
    sidewalkTopY: 0.039,
  },
  {
    id: 'chengde',
    name: '承德路',
    tier: 'backstation',
    x1: -46,
    z1: -130,
    x2: -46,
    z2: -440,
    width: 13,
    sidewalkExtra: 1.8,
    withSidewalks: true,
    roadSurfaceY: 0.074,
    sidewalkTopY: 0.039,
  },
];

export const MAIN_RAIL_CORRIDOR: CanonicalRoadSegment = {
  id: 'main_rail',
  name: '縱貫線主鐵道廊道(7股道)',
  tier: 'rail',
  x1: -560,
  z1: getMainRailZ(-560),
  x2: 820,
  z2: getMainRailZ(820),
  width: 60,
  sidewalkExtra: 0,
  withSidewalks: false,
  roadSurfaceY: 0.116,
  sidewalkTopY: 0.05,
};

export const ALL_CLEARANCE_CORRIDORS: CanonicalRoadSegment[] = [
  ...CANONICAL_ROADS,
  MAIN_RAIL_CORRIDOR,
];

const ROAD_BY_ID = new Map(CANONICAL_ROADS.map((r) => [r.id, r]));

export function getRoadById(id: string): CanonicalRoadSegment {
  const seg = ROAD_BY_ID.get(id);
  if (!seg) throw new Error(`Unknown canonical road id: ${id}`);
  return seg;
}

/** Exact centerline X along a N-S road segment at given world Z */
export function getRoadCenterXAtZ(id: string, z: number): number {
  const r = getRoadById(id);
  const dz = r.z2 - r.z1;
  if (Math.abs(dz) < 1e-6) return (r.x1 + r.x2) * 0.5;
  const t = (z - r.z1) / dz;
  return r.x1 + t * (r.x2 - r.x1);
}

/** Exact centerline Z along an E-W road segment at given world X */
export function getRoadCenterZAtX(id: string, x: number): number {
  const r = getRoadById(id);
  const dx = r.x2 - r.x1;
  if (Math.abs(dx) < 1e-6) return (r.z1 + r.z2) * 0.5;
  const t = (x - r.x1) / dx;
  return r.z1 + t * (r.z2 - r.z1);
}

/** Heading angle (radians around Y) matching Three.js box/plane orientation along a segment */
export function getRoadHeadingRad(id: string): number {
  const r = getRoadById(id);
  return Math.atan2(r.x2 - r.x1, r.z2 - r.z1);
}

/** Perpendicular distance from point (px, pz) to finite segment s */
export function pointToCorridorDist(
  px: number,
  pz: number,
  s: CanonicalRoadSegment
): { dist: number; projX: number; projZ: number; t: number } {
  const dx = s.x2 - s.x1;
  const dz = s.z2 - s.z1;
  const lenSq = dx * dx + dz * dz;
  if (lenSq < 1e-6) {
    return { dist: Math.hypot(px - s.x1, pz - s.z1), projX: s.x1, projZ: s.z1, t: 0 };
  }
  const t = Math.max(0, Math.min(1, ((px - s.x1) * dx + (pz - s.z1) * dz) / lenSq));
  const projX = s.x1 + t * dx;
  const projZ = s.z1 + t * dz;
  return { dist: Math.hypot(px - projX, pz - projZ), projX, projZ, t };
}

/**
 * Exact 4-corner + edge-midpoint OBB clearance check in XZ plane against ALL road & rail corridors.
 * Guarantees buildings, arcades, and dormitories NEVER intrude onto asphalt or sidewalks.
 */
export function isOBBClearOfCorridors(
  cx: number,
  cz: number,
  width: number,
  depth: number,
  rotY: number,
  includeSidewalk = true,
  extraMarginM = 0.35
): boolean {
  const c = Math.cos(rotY);
  const s = Math.sin(rotY);
  const hw = width * 0.5;
  const hd = depth * 0.5;

  // Test center + 4 corners + 4 edge midpoints (9 points)
  const localPts: Array<[number, number]> = [
    [0, 0],
    [-hw, -hd],
    [hw, -hd],
    [-hw, hd],
    [hw, hd],
    [0, -hd],
    [0, hd],
    [-hw, 0],
    [hw, 0],
  ];

  for (const seg of ALL_CLEARANCE_CORRIDORS) {
    const reqDist = seg.width * 0.5 + (includeSidewalk ? seg.sidewalkExtra : 0) + extraMarginM;
    for (const [lx, lz] of localPts) {
      const wx = cx + lx * c + lz * s;
      const wz = cz - lx * s + lz * c;
      const { dist } = pointToCorridorDist(wx, wz, seg);
      if (dist < reqDist) return false;
    }
  }
  return true;
}

/**
 * Snaps an approximate (x, z) bus waypoint onto the nearest canonical drivable road centerline,
 * also returning the sidewalk curb position (offset perpendicular to road) for bus stop signs.
 */
export function snapPointToRoadNetwork(
  x: number,
  z: number
): {
  x: number;
  z: number;
  curbX: number;
  curbZ: number;
  roadId: string;
  distBeforeSnap: number;
} {
  let bestSeg = CANONICAL_ROADS[0];
  let best = pointToCorridorDist(x, z, bestSeg);
  for (let i = 1; i < CANONICAL_ROADS.length; i++) {
    const seg = CANONICAL_ROADS[i];
    const res = pointToCorridorDist(x, z, seg);
    if (res.dist < best.dist) {
      best = res;
      bestSeg = seg;
    }
  }
  const dx = bestSeg.x2 - bestSeg.x1;
  const dz = bestSeg.z2 - bestSeg.z1;
  const len = Math.hypot(dx, dz) || 1;
  // Left-side perpendicular normal for curb placement
  const nx = dz / len;
  const nz = -dx / len;
  const curbOff = bestSeg.width * 0.5 + 1.4;
  return {
    x: Number(best.projX.toFixed(2)),
    z: Number(best.projZ.toFixed(2)),
    curbX: Number((best.projX + nx * curbOff).toFixed(2)),
    curbZ: Number((best.projZ + nz * curbOff).toFixed(2)),
    roadId: bestSeg.id,
    distBeforeSnap: Number(best.dist.toFixed(2)),
  };
}
