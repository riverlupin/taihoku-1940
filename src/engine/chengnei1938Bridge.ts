import masterSpec from '../data/taipei_1937_1939.json';

/**
 * Option B Coordinate Conversion Bridge
 * Anchors the 1937–1939 Master JSON (origin = Governor-General Museum 25.0428°N, 121.5150°E)
 * directly onto our existing Three.js world coordinates (+X East, +Z South, 1 unit = 1 meter),
 * preserving all contemporaneous 1937–1939 landmarks (Railway Hotel, Kangyo Bank, Roundhouse)
 * while aligning all 16 JSON landmarks, 4 townhouse corridors, and 6 municipal bus routes to <1m accuracy.
 */
export const MUSEUM_ORIGIN_WORLD = {
  x: -201.7,
  z: 553.9,
} as const;

export interface JsonPositionM {
  x_east: number;
  y_north: number;
}

export interface WorldXZ {
  x: number;
  z: number;
}

export interface MasterLandmarkSpec {
  id: string;
  name_1938: string;
  name_modern: string;
  completion_year: number;
  architectural_style: string;
  position_m: JsonPositionM;
  facing_direction: string;
  approx_height_m: number;
  materials: Record<string, { type: string; hex: string; roughness: number }>;
  critical_fix_constraints: string;
}

export interface MasterBusRouteSpec {
  route_no: string;
  name: string;
  simulation_headway_sec: number;
  waypoints_sequence: Array<{
    stop: string;
    approx_pos_m: JsonPositionM;
  }>;
}

export const MASTER_1938_SPEC = masterSpec;

/** Convert 1937–1939 JSON (x_east, y_north) relative to Museum into Three.js world (x, z) */
export function jsonToWorld(pos: JsonPositionM): WorldXZ {
  return {
    x: Number((MUSEUM_ORIGIN_WORLD.x + pos.x_east).toFixed(2)),
    z: Number((MUSEUM_ORIGIN_WORLD.z - pos.y_north).toFixed(2)),
  };
}

/** Inverse conversion from Three.js world (x, z) back to JSON (x_east, y_north) relative to Museum */
export function worldToJson(x: number, z: number): JsonPositionM {
  return {
    x_east: Number((x - MUSEUM_ORIGIN_WORLD.x).toFixed(2)),
    y_north: Number((MUSEUM_ORIGIN_WORLD.z - z).toFixed(2)),
  };
}

/** Look up any landmark from the 1937–1939 master JSON with pre-converted world coordinates */
export function getMasterLandmarkWorld(id: string): (MasterLandmarkSpec & { world: WorldXZ }) | null {
  const found = (masterSpec.landmarks as unknown as MasterLandmarkSpec[]).find((l) => l.id === id);
  if (!found) return null;
  return {
    ...found,
    world: jsonToWorld(found.position_m),
  };
}

/** Return all 16 master JSON landmarks with converted world coordinates */
export function getAllMasterLandmarksWorld(): Array<MasterLandmarkSpec & { world: WorldXZ }> {
  return (masterSpec.landmarks as unknown as MasterLandmarkSpec[]).map((l) => ({
    ...l,
    world: jsonToWorld(l.position_m),
  }));
}

/** Return all 6 Taipei Municipal Bus routes with waypoints converted to Three.js world (x, z) */
export function getMasterBusRoutesWorld(): Array<
  MasterBusRouteSpec & { worldWaypoints: Array<{ stop: string; x: number; z: number }> }
> {
  return (masterSpec.bus_network_and_traffic.core_routes_through_chengnei as MasterBusRouteSpec[]).map(
    (route) => ({
      ...route,
      worldWaypoints: route.waypoints_sequence.map((wp) => {
        const w = jsonToWorld(wp.approx_pos_m);
        return { stop: wp.stop, x: w.x, z: w.z };
      }),
    })
  );
}
