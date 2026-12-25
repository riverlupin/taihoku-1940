import test from 'node:test';
import assert from 'node:assert/strict';
import {
  ARCADE_WIDTH_M,
  LANDMARKS,
  PBR_PALETTE,
  PHOTO_PORTALS,
  classifyLOD,
  computeDistanceFromOrigin,
  computeHermiteEase,
  computeLeftHandLaneOffset,
  getEraConfig,
} from './spatialData';
import {
  MUSEUM_ORIGIN_WORLD,
  getAllMasterLandmarksWorld,
  getMasterBusRoutesWorld,
  getMasterLandmarkWorld,
  jsonToWorld,
  worldToJson,
} from './chengnei1938Bridge';

test('contains all 36 historical landmarks with accurate LOD classification & road clearances', () => {
  assert.equal(LANDMARKS.length, 36);

  const lod0 = LANDMARKS.filter((l) => l.lod === 'LOD0');
  const lod1 = LANDMARKS.filter((l) => l.lod === 'LOD1');
  const lod2 = LANDMARKS.filter((l) => l.lod === 'LOD2');

  assert.equal(lod0.length, 13);
  assert.equal(lod1.length, 19);
  assert.equal(lod2.length, 4);
  assert.ok(PHOTO_PORTALS.length >= 24);
  const kabayama = LANDMARKS.find((l) => l.id === 'Kabayama_Freight_Yard');
  assert.ok(kabayama && kabayama.z < 150);

  for (const lm of LANDMARKS) {
    const computed = computeDistanceFromOrigin(lm.x, lm.z);
    assert.ok(
      Math.abs(computed - lm.distanceM) <= 1.0,
      `Distance mismatch for ${lm.id}: expected ~${lm.distanceM}, got ${computed}`
    );
    assert.equal(classifyLOD(computed), lm.lod, `LOD tier mismatch for ${lm.id}`);
  }
});

test('enforces 3.64m statutory arcade width and 16 desaturated PBR materials', () => {
  assert.equal(ARCADE_WIDTH_M, 3.64);
  assert.equal(Object.keys(PBR_PALETTE).length, 16);
  assert.equal(PBR_PALETTE.tatsunoBrick.hex, '#8A3E32');
  assert.equal(PBR_PALETTE.defenseOliveTile.hex, '#666C5B');
  assert.equal(PBR_PALETTE.oxidizedCopper.hex, '#4F7568');
});

test('computes Left-Hand Traffic (左側通行) lateral vectors accurately', () => {
  // Heading East (+X = 1, Z = 0): Left-hand side is North (-Z)
  const [eastLeftX, eastLeftZ] = computeLeftHandLaneOffset(1, 0, 5);
  assert.equal(eastLeftX, 0);
  assert.equal(eastLeftZ, -5);

  // Heading West (-X = -1, Z = 0): Left-hand side is South (+Z)
  const [westLeftX, westLeftZ] = computeLeftHandLaneOffset(-1, 0, 5);
  assert.equal(westLeftX, 0);
  assert.equal(westLeftZ, 5);

  // Heading South (X = 0, +Z = 1): Left-hand side is East (+X)
  const [southLeftX, southLeftZ] = computeLeftHandLaneOffset(0, 1, 5);
  assert.equal(southLeftX, 5);
  assert.equal(southLeftZ, 0);
});

test('era timeline switcher cleanly distinguishes 1938, 1940, and 1945 states', () => {
  assert.equal(getEraConfig('1938').useSecondGenStation, true);
  assert.equal(getEraConfig('1938').cityHallCompleted, false);

  assert.equal(getEraConfig('1940').useSecondGenStation, false);
  assert.equal(getEraConfig('1940').cityHallCompleted, true);
  assert.equal(getEraConfig('1940').wartimeDefenseTint, 0);

  assert.equal(getEraConfig('1945').useSecondGenStation, false);
  assert.ok(getEraConfig('1945').wartimeDefenseTint > 0.5);
  assert.equal(getEraConfig('1945').postAirRaidDamage, true);
  assert.equal(getEraConfig('1945').label, '1945 大空襲慘況');

  // Verify 表町通 (x = -200) is strictly unobstructed by Railway Hotel & Mitsui Bussan,
  // and Kikumoto sits at historically verified NW corner of 榮町 × 京町 (OSM + 1942 Lee Huo-tseng photo + 2024 model)!
  const hotel = LANDMARKS.find((l) => l.id === 'Taiwan_Railway_Hotel');
  const mitsui = LANDMARKS.find((l) => l.id === 'Mitsui_Bussan_Building');
  const kikumoto = LANDMARKS.find((l) => l.id === 'Kikumoto_Dept_Store');
  assert.ok(hotel && hotel.x > -170, 'Taiwan Railway Hotel must sit strictly east of 表町通 (x = -200)');
  assert.ok(mitsui && mitsui.x > -180, 'Mitsui Bussan must sit strictly east of 表町通 at Guanqian × Xiangyang NE corner');
  assert.ok(
    kikumoto && kikumoto.x < -550 && kikumoto.z < 605,
    'Kikumoto Dept Store must sit at verified NW corner of 榮町 × 京町 (x < -550, z < 605)'
  );
});

test('Hermite camera easing stays smooth and bounded [0, 1]', () => {
  assert.equal(computeHermiteEase(-0.5), 0);
  assert.equal(computeHermiteEase(0), 0);
  assert.equal(computeHermiteEase(0.5), 0.5);
  assert.equal(computeHermiteEase(1), 1);
  assert.equal(computeHermiteEase(1.8), 1);
});

test('all photo portals reference valid landmarks and local archive assets', () => {
  const landmarkIds = new Set(LANDMARKS.map((l) => l.id));
  assert.ok(PHOTO_PORTALS.length >= 6);
  for (const portal of PHOTO_PORTALS) {
    assert.ok(landmarkIds.has(portal.landmarkId), `Unknown landmarkId in ${portal.id}`);
    assert.ok(portal.imagePath.startsWith('/assets/archive/'), `Invalid path ${portal.imagePath}`);
  }
});

test('1937-1939 Master JSON bridge converts Museum-origin coordinates accurately to world meters', () => {
  const all = getAllMasterLandmarksWorld();
  assert.equal(all.length, 16);

  // Origin museum lands exactly on MUSEUM_ORIGIN_WORLD
  const museum = getMasterLandmarkWorld('museum_governor_general');
  assert.ok(museum);
  assert.equal(museum.world.x, MUSEUM_ORIGIN_WORLD.x);
  assert.equal(museum.world.z, MUSEUM_ORIGIN_WORLD.z);

  // Round-trip conversion stays lossless
  const sample = { x_east: -383, y_north: 532 };
  const w = jsonToWorld(sample);
  const back = worldToJson(w.x, w.z);
  assert.equal(back.x_east, sample.x_east);
  assert.equal(back.y_north, sample.y_north);

  // North Gate aligns within 1m of existing world coordinates (-584.9, 22.2)
  const northGate = getMasterLandmarkWorld('north_gate_chengen');
  assert.ok(northGate);
  assert.ok(Math.abs(northGate.world.x - -584.9) < 1.0);
  assert.ok(Math.abs(northGate.world.z - 22.2) < 1.0);

  // Railway Dept is strictly NW of North Gate (-X West, -Z North)
  const railDept = getMasterLandmarkWorld('railway_department');
  assert.ok(railDept);
  assert.ok(railDept.world.x < northGate.world.x);
  assert.ok(railDept.world.z < northGate.world.z);

  // 6 Municipal Bus routes are parsed with valid world waypoints
  const busRoutes = getMasterBusRoutesWorld();
  assert.equal(busRoutes.length, 6);
  assert.deepEqual(
    busRoutes.map((r) => r.route_no),
    ['10', '1', '2', '3', '4', '8']
  );

  // Critical new Phase 2-3 landmarks map accurately inside Chengnei bounds
  const fireTower = getMasterLandmarkWorld('taipei_fire_station_watchtower');
  const rearWooden = getMasterLandmarkWorld('taipei_rear_station_wooden_district');
  assert.ok(fireTower && Math.abs(fireTower.world.x - -372.7) < 0.5 && Math.abs(fireTower.world.z - 154.9) < 0.5);
  assert.ok(rearWooden && rearWooden.world.z < -100);
});

test('Phase 6 traffic enforces 50/25/10/15 vehicle mix, 25/45/30 attire ratios, and 10-15s bus stop dwells', async () => {
  const { TRAFFIC_MIX_SPEC, computeBusRouteProgress } = await import('./trafficSystem');

  const totalVehicles =
    TRAFFIC_MIX_SPEC.bicycles +
    TRAFFIC_MIX_SPEC.rickshawsCarts +
    TRAFFIC_MIX_SPEC.municipalBuses +
    TRAFFIC_MIX_SPEC.sedansTrucks;
  assert.equal(totalVehicles, 100);
  assert.equal(TRAFFIC_MIX_SPEC.bicycles / totalVehicles, 0.5);
  assert.equal(TRAFFIC_MIX_SPEC.rickshawsCarts / totalVehicles, 0.25);
  assert.equal(TRAFFIC_MIX_SPEC.municipalBuses / totalVehicles, 0.1);
  assert.equal(TRAFFIC_MIX_SPEC.sedansTrucks / totalVehicles, 0.15);

  const peds = TRAFFIC_MIX_SPEC.pedestrians;
  assert.equal(peds.japaneseKimono + peds.westernStudent + peds.taiwaneseTunic, peds.total);
  assert.equal(peds.japaneseKimono / peds.total, 0.25);
  assert.equal(peds.westernStudent / peds.total, 0.45);
  assert.equal(peds.taiwaneseTunic / peds.total, 0.3);

  // Bus dwells during [0, 12s) and advances smoothly during [12s, 32s)
  const dwellStart = computeBusRouteProgress(0, 0, 4, 20, 12);
  const dwellMid = computeBusRouteProgress(11.5, 0, 4, 20, 12);
  const cruising = computeBusRouteProgress(22, 0, 4, 20, 12);
  assert.equal(dwellStart.isDwelling, true);
  assert.equal(dwellMid.isDwelling, true);
  assert.equal(dwellStart.normalizedT, dwellMid.normalizedT);
  assert.equal(cruising.isDwelling, false);
  assert.ok(cruising.normalizedT > dwellMid.normalizedT && cruising.normalizedT < 0.25);
});

test('1945 US Army Map lock: Taipei Station, Rear Factories, Zhongshan N. Rd, and Main Railway Crossing', async () => {
  const { getEastSansendoX, getMainRailZ, getNorthSansendoZ } = await import('./spatialData');

  const station = LANDMARKS.find((l) => l.id === 'Taihoku_Station_3rdGen');
  const rearStation = LANDMARKS.find((l) => l.id === 'Rear_Station_Wooden_Hall');
  const icePlant = LANDMARKS.find((l) => l.id === 'Taihoku_Ice_Plant');
  const tobaccoFactory = LANDMARKS.find((l) => l.id === 'Taihoku_Tobacco_Factory');
  const roundhouse = LANDMARKS.find((l) => l.id === 'Taihoku_Roundhouse');
  assert.ok(station && rearStation && icePlant && tobaccoFactory && roundhouse);

  // Station sits cleanly between North San-sen-dō and Main Railway Corridor
  assert.ok(station.z > getMainRailZ(station.x) + 30 && station.z < getNorthSansendoZ(station.x) - 80);
  // Rear Station & both factories sit strictly north of the Main Railway Corridor
  assert.ok(rearStation.z < getMainRailZ(rearStation.x) - 35);
  assert.ok(icePlant.z < getMainRailZ(icePlant.x) - 100);
  assert.ok(tobaccoFactory.z < getMainRailZ(tobaccoFactory.x) - 100);
  // Main Railway crosses 3-segment Zhongshan N. Rd at exact 1945 map crossing ~(323, -47)
  const crossX = getEastSansendoX(-47.2);
  const crossZ = getMainRailZ(crossX);
  assert.ok(Math.abs(crossX - 323) < 2.0, `Expected crossing X ~323, got ${crossX}`);
  assert.ok(Math.abs(crossZ - -47.2) < 1.0, `Expected crossing Z ~-47.2, got ${crossZ}`);
  // Roundhouse sits south of main tracks & west of Zhongshan N. Rd
  assert.ok(roundhouse.z > getMainRailZ(roundhouse.x) + 90);
  assert.ok(roundhouse.x < getEastSansendoX(roundhouse.z) - 100);
});

test('XYZ Calibration Lock: canonical road tiers separate Y elevations, clear Presidential Office, and snap buses onto roads', async () => {
  const { CANONICAL_ROADS, getRoadById, snapPointToRoadNetwork } = await import('./roadNetwork');

  // Crossing road tiers must sit on strictly distinct Y heights to avoid Z-fighting
  const northY = getRoadById('north_sansendo').roadSurfaceY;
  const eastY = getRoadById('east_sansendo_south').roadSurfaceY;
  const nsAveY = getRoadById('omotemachi').roadSurfaceY;
  const ewStrY = getRoadById('xuchang').roadSurfaceY;
  assert.ok(northY > eastY && eastY > nsAveY && nsAveY > ewStrY);

  // Ketagalan Blvd terminates at Chongqing S. Rd (x >= -386) instead of cutting through Governor-General Office (-514.3, 864)
  const ketagalan = getRoadById('ketagalan');
  assert.ok(ketagalan.x1 >= -390, `Ketagalan Blvd must stop east of Presidential Office, got x1=${ketagalan.x1}`);

  // All canonical sidewalks must stay strictly below their own asphalt surface
  for (const seg of CANONICAL_ROADS) {
    assert.ok(seg.sidewalkTopY < seg.roadSurfaceY, `Sidewalk taller than asphalt on ${seg.id}`);
  }

  // Bus waypoints snap to <0.1m of a canonical road centerline
  const snapped = snapPointToRoadNetwork(302.3, 398.9);
  assert.ok(snapped.distBeforeSnap > 50);
  const recheck = snapPointToRoadNetwork(snapped.x, snapped.z);
  assert.ok(recheck.distBeforeSnap < 0.1, `Snapped bus point still off-road by ${recheck.distBeforeSnap}m`);
});

test('v2.0 Upgrade: 5 modular shophouse archetypes, tightened secondary sidewalks, and 36-entry LandmarkRegistry', async () => {
  const { SHOPHOUSE_ARCHETYPES } = await import('./shophouseModular20');
  const { getRoadById } = await import('./roadNetwork');
  const { LandmarkRegistry } = await import('./landmarkRegistry');

  const archetypes = Object.keys(SHOPHOUSE_ARCHETYPES);
  assert.equal(archetypes.length, 5, 'Must define exactly 5 district shophouse archetypes');
  for (const key of archetypes) {
    const spec = SHOPHOUSE_ARCHETYPES[key as keyof typeof SHOPHOUSE_ARCHETYPES];
    assert.ok(spec.bayWidthRange[0] >= 6.0 && spec.bayWidthRange[1] <= 9.0, `Realistic bay width for ${key}`);
    assert.ok(spec.lotDepthRange[0] >= 16.0 && spec.lotDepthRange[1] <= 22.0, `Deep lot depth for ${key}`);
    assert.ok(spec.roofOptions.length >= 2, `Multiple roof profiles for ${key}`);
  }

  // Tightened inner commercial sidewalks vs preserved primary boulevard sidewalks
  assert.equal(getRoadById('omotemachi').sidewalkExtra, 1.8);
  assert.equal(getRoadById('sakaemachi').sidewalkExtra, 1.8);
  assert.equal(getRoadById('huayin').sidewalkExtra, 1.8);
  assert.equal(getRoadById('north_sansendo').sidewalkExtra, 3.2);
  assert.equal(getRoadById('ketagalan').sidewalkExtra, 3.2);

  // Registry indexes all 36 historical landmarks cleanly
  const reg = new LandmarkRegistry(LANDMARKS);
  assert.equal(reg.getCount(), 36);
  assert.equal(reg.getSpec('Taiwan_Railway_Hotel')?.eraVisibility.includes('1945'), false);
  assert.equal(reg.getSpec('Osaka_Shosen_Taipei')?.sourceKind, 'procedural');

  // Calibrated portals point accurately to v2.0 rebuilt corners
  const hotelPortal = PHOTO_PORTALS.find((p) => p.id === 'portal_railway_hotel');
  const osakaPortal = PHOTO_PORTALS.find((p) => p.id === 'portal_osaka_shosen');
  const prefPortal = PHOTO_PORTALS.find((p) => p.id === 'portal_prefectural_hall');
  assert.ok(hotelPortal && osakaPortal && prefPortal);
  assert.ok(osakaPortal.cameraPos[0] > -332 && osakaPortal.cameraPos[2] < 134, 'Osaka Shosen portal must view NE chamfered corner');
});

test('v5.3 Sakaemachi Data-Driven District: A/B/C tier discipline, zero B/C signage, parcel clamp & road clearances', async () => {
  const { SAKAEMACHI_MANIFEST } = await import('./districts/sakaemachiManifest');
  const { clampToParcelBounds } = await import('./streetDistrictGenerator');
  const { isOBBClearOfCorridors } = await import('./roadNetwork');

  const tierA = SAKAEMACHI_MANIFEST.parcels.filter((p) => p.tier === 'A');
  const tierB = SAKAEMACHI_MANIFEST.parcels.filter((p) => p.tier === 'B');
  const tierC = SAKAEMACHI_MANIFEST.parcels.filter((p) => p.tier === 'C');

  assert.ok(tierA.length >= 20, `Expected >=20 A-tier Sakaemachi parcels, got ${tierA.length}`);
  assert.ok(tierB.length >= 7, `Expected >=7 B-tier Sakaemachi parcels, got ${tierB.length}`);
  assert.ok(tierC.length >= 6, `Expected >=6 C-tier neutral placeholder parcels, got ${tierC.length}`);

  // Strict anti-hallucination gate: ZERO signage allowed on B-tier or C-tier parcels!
  for (const p of [...tierB, ...tierC]) {
    assert.equal(p.horizontalSign, undefined, `B/C parcel ${p.id} must NOT fabricate horizontalSign`);
    assert.equal(p.verticalSign, undefined, `B/C parcel ${p.id} must NOT fabricate verticalSign`);
  }

  // Parcel Bounds Clamp invariant
  assert.equal(clampToParcelBounds(10, 2, 10, 0.5), 3.5);
  assert.equal(clampToParcelBounds(-10, 2, 10, 0.5), -3.5);
  assert.equal(clampToParcelBounds(1.2, 2, 10, 0.5), 1.2);

  // Every Sakaemachi parcel & corrected NW Kikumoto must clear canonical roads with ZERO road intrusion!
  const kikumoto = LANDMARKS.find((l) => l.id === 'Kikumoto_Dept_Store');
  assert.ok(kikumoto);
  assert.equal(
    isOBBClearOfCorridors(kikumoto.x, kikumoto.z, 24.4, 22.4, 0, true, 0.1),
    true,
    `Corrected NW Kikumoto (${kikumoto.x}, ${kikumoto.z}) collides with road corridor`
  );
  for (const p of SAKAEMACHI_MANIFEST.parcels) {
    assert.equal(
      isOBBClearOfCorridors(p.x, p.z, p.width, p.depth, p.facingZ === -1 ? Math.PI : 0, true, 0.05),
      true,
      `Sakaemachi parcel ${p.id} (${p.x}, ${p.z}, ${p.width}x${p.depth}) collides with road corridor`
    );
  }
});
