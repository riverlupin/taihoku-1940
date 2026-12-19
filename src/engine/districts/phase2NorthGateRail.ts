import * as THREE from 'three';
import type { MaterialLibrary } from '../materials';
import type { DedicatedArchiveTextures } from '../photoTextureStitcher';
import {
  createArchedWallGeo,
  createBaroquePedimentGeo,
  createGabledRoofGeo,
} from '../archGeometry';
import { getMasterLandmarkWorld } from '../chengnei1938Bridge';
import { RAIL_TILT_RAD } from '../spatialData';

export type TrackGeoFn = <T extends THREE.BufferGeometry>(g: T) => T;

function addBox(
  parent: THREE.Object3D,
  track: TrackGeoFn,
  w: number,
  h: number,
  d: number,
  x: number,
  y: number,
  z: number,
  mat: THREE.Material | THREE.Material[]
) {
  const m = new THREE.Mesh(track(new THREE.BoxGeometry(w, h, d)), mat);
  m.position.set(x, y, z);
  parent.add(m);
  return m;
}

/**
 * PHASE 2.1 — SECOND-GEN TAIPEI STATION (1901–1939 第二代臺北驛)
 * Faithful #963E30 red brick + #E2DDD2 white horizontal stone bands + 3 steep slate Mansard roofs
 * with dormers, arched porte-cochère entry gable, and lightning-rod spires.
 */
export function buildStation2ndGen1938(
  mats: MaterialLibrary,
  archTex: DedicatedArchiveTextures,
  track: TrackGeoFn
): THREE.Group {
  const st2 = new THREE.Group();
  st2.name = 'taipei_station_2nd_1938';

  const brickWalls = [
    archTex.station2ndBrick,
    archTex.station2ndBrick,
    mats.pbr.mansardSlate,
    mats.pbr.mansardSlate,
    archTex.station2ndBrick,
    archTex.station2ndBrick,
  ];

  // Elevated stone plinth
  addBox(st2, track, 68, 0.9, 24, 0, 0.45, 0, mats.pbr.whiteStoneBand);

  // Central grand 2-story red-brick Renaissance pavilion + twin symmetrical wings
  addBox(st2, track, 24, 10.6, 20.5, 0, 6.2, 0, brickWalls);
  addBox(st2, track, 22, 8.2, 16.8, -22, 5.0, 0.4, brickWalls);
  addBox(st2, track, 22, 8.2, 16.8, 22, 5.0, 0.4, brickWalls);

  // Crisp white stone entablatures, cornices & corner quoins
  addBox(st2, track, 25.2, 0.85, 21.6, 0, 11.4, 0, mats.pbr.whiteStoneBand);
  addBox(st2, track, 67.2, 0.72, 17.6, 0, 9.2, 0.4, mats.pbr.whiteStoneBand);
  addBox(st2, track, 67.0, 0.55, 17.4, 0, 5.2, 0.4, mats.pbr.whiteStoneBand);

  // Recessed arched windows across both wings & central pavilion
  for (const wx of [-29, -24.5, -20, -15.5, 15.5, 20, 24.5, 29]) {
    addBox(st2, track, 1.9, 2.8, 17.2, wx, 2.9, 0.4, mats.windowWarmNight);
    addBox(st2, track, 1.9, 2.5, 17.2, wx, 7.1, 0.4, mats.windowDay);
    // White stone keystone lintels above each window
    addBox(st2, track, 2.3, 0.35, 17.45, wx, 4.45, 0.4, mats.pbr.whiteStoneBand);
    addBox(st2, track, 2.3, 0.35, 17.45, wx, 8.5, 0.4, mats.pbr.whiteStoneBand);
  }
  for (const cx of [-6.4, -2.2, 2.2, 6.4]) {
    addBox(st2, track, 2.2, 3.2, 21.0, cx, 7.8, 0, mats.windowWarmNight);
    addBox(st2, track, 2.6, 0.4, 21.2, cx, 9.55, 0, mats.pbr.whiteStoneBand);
  }

  // Projecting South arched porte-cochère entrance (3 semicircular arches + curved Baroque pediment!)
  const frontArcade = new THREE.Mesh(
    track(createArchedWallGeo(16.0, 5.4, 1.4, 3, 3.6, 2.2)),
    archTex.station2ndBrick
  );
  frontArcade.position.set(0, 0.9, 13.6);
  st2.add(frontArcade);
  addBox(st2, track, 16.4, 0.7, 5.8, 0, 6.5, 11.4, mats.pbr.whiteStoneBand);
  // Central entrance clock gable pediment
  const entryPed = new THREE.Mesh(
    track(createBaroquePedimentGeo(10.8, 3.4, 1.1, 'curved')),
    mats.pbr.whiteStoneBand
  );
  entryPed.position.set(0, 11.6, 10.6);
  st2.add(entryPed);
  const clockDial = new THREE.Mesh(
    track(new THREE.CylinderGeometry(1.15, 1.15, 0.35, 16)),
    mats.busCream
  );
  clockDial.rotation.x = Math.PI / 2;
  clockDial.position.set(0, 13.0, 11.2);
  st2.add(clockDial);

  // Steep French Mansard Slate Roofs (#343A40) — Central Grand Mansard + Twin Wing Mansards (true rectangular geometry!)
  const centerMansardGeo = track(new THREE.CylinderGeometry(7.2, 13.6, 6.2, 4));
  centerMansardGeo.rotateY(Math.PI / 4);
  const centerMansard = new THREE.Mesh(centerMansardGeo, mats.pbr.mansardSlate);
  centerMansard.scale.set(1.32, 1.0, 1.06);
  centerMansard.position.set(0, 14.6, 0);
  st2.add(centerMansard);

  // Iron roof cresting & twin lightning-rod finials atop central Mansard
  addBox(st2, track, 12.6, 0.9, 0.24, 0, 18.1, 0, mats.darkIron);
  for (const fx of [-6.0, 6.0]) {
    const finial = new THREE.Mesh(
      track(new THREE.CylinderGeometry(0.05, 0.18, 3.4, 6)),
      mats.darkIron
    );
    finial.position.set(fx, 19.4, 0);
    st2.add(finial);
  }

  for (const wx of [-22, 22]) {
    const wingMansardGeo = track(new THREE.CylinderGeometry(6.8, 12.2, 4.4, 4));
    wingMansardGeo.rotateY(Math.PI / 4);
    const wingMansard = new THREE.Mesh(wingMansardGeo, mats.pbr.mansardSlate);
    wingMansard.scale.set(1.36, 1.0, 1.0);
    wingMansard.position.set(wx, 11.4, 0.4);
    st2.add(wingMansard);
    addBox(st2, track, 11.8, 0.65, 0.2, wx, 13.9, 0.4, mats.darkIron);
  }

  // Sculpted Dormer Windows along front Mansard slopes
  const dormPedGeo = track(createBaroquePedimentGeo(2.2, 1.1, 1.8, 'triangle'));
  for (const dx of [-26, -18, -5.5, 5.5, 18, 26]) {
    const isCenter = Math.abs(dx) < 10;
    const dy = isCenter ? 13.5 : 10.8;
    const dz = isCenter ? 9.6 : 7.8;
    addBox(st2, track, 2.0, 2.0, 2.0, dx, dy, dz, mats.pbr.whiteStoneBand);
    addBox(st2, track, 1.3, 1.5, 0.25, dx, dy, dz + 1.02, mats.windowWarmNight);
    const dp = new THREE.Mesh(dormPedGeo, mats.pbr.whiteStoneBand);
    dp.position.set(dx, dy + 1.0, dz + 0.1);
    st2.add(dp);
  }

  return st2;
}

/**
 * PHASE 2.2 — TAIPEI REAR STATION WOODEN OPERATIONS & SHOPHOUSE QUARTER (臺北後驛木造建築群)
 * Large-scale 1910–1939 Japanese timber rear-station sheds, baggage halls, and dark rain-clapboard
 * (#5C4332) wooden commercial rows with steep smoked-black kawara gabled roofs (#2F3134).
 */
export function buildRearStationWoodenDistrict(
  mats: MaterialLibrary,
  archTex: DedicatedArchiveTextures,
  track: TrackGeoFn
): THREE.Group {
  const group = new THREE.Group();
  group.name = 'taipei_rear_station_wooden_district';

  // Directly north of Taipei Station's tilted platforms, aligned strictly to 1945 map (-216, -104)!
  group.position.set(-216, 0, -104);
  group.rotation.y = -RAIL_TILT_RAD;

  const woodWalls = [
    mats.photo.hinokiDormWall,
    mats.photo.hinokiDormWall,
    mats.pbr.hinokiTimber,
    mats.pbr.hinokiTimber,
    mats.photo.hinokiDormWall,
    mats.photo.hinokiDormWall,
  ];

  // A. Iconic Taipei Rear Station Wooden Main Building (臺北後驛木造站房 — grand Tamsui Line timber station with central gable portico!)
  const mainStation = new THREE.Group();
  addBox(mainStation, track, 54, 0.9, 17.5, 0, 0.45, 0, archTex.dormBrickPlinth);
  addBox(mainStation, track, 52, 5.8, 16.0, 0, 3.8, 0, woodWalls);
  // Wide recessed clerestory windows along both faces
  for (let wx = -20; wx <= 20; wx += 5.0) {
    addBox(mainStation, track, 2.8, 2.4, 16.4, wx, 4.1, 0, mats.windowWarmNight);
  }
  const mainRoof = new THREE.Mesh(
    track(createGabledRoofGeo(19.6, 4.6, 56.5)),
    mats.photo.kawaraRoof
  );
  mainRoof.rotation.y = Math.PI / 2;
  mainRoof.position.set(0, 6.7, 0);
  mainStation.add(mainRoof);
  addBox(mainStation, track, 56.6, 0.42, 0.5, 0, 11.35, 0, mats.pbr.whiteStoneBand);
  // Prominent North-facing triangular wooden entrance gable facing Huayin St / Rear Plaza
  const entryGable = new THREE.Mesh(
    track(createBaroquePedimentGeo(13.5, 4.2, 5.6, 'triangle')),
    mats.photo.kawaraRoof
  );
  entryGable.position.set(0, 6.7, -8.8);
  mainStation.add(entryGable);
  addBox(mainStation, track, 12.2, 4.8, 4.2, 0, 3.3, -9.2, woodWalls);
  // Long platform canopy on trackside (South) + sheltered passenger entrance canopy (North)
  addBox(mainStation, track, 54, 0.3, 4.2, 0, 3.9, 10.0, mats.photo.kawaraRoof);
  for (let px = -24; px <= 24; px += 6) {
    addBox(mainStation, track, 0.3, 3.8, 0.3, px, 1.9, 11.6, mats.pbr.hinokiTimber);
  }
  group.add(mainStation);

  // B. Flanking Wooden Parcel Sheds, Railway Telegraph Offices & 2-Story Huayin St Commercial Timber Rows
  // Strictly positioned between Taiyuan Rd (x=-248), Chengde Rd (x=-46), Huayin St (z=-134), and Ice Plant (-146,-177)!
  const halls: Array<{ x: number; z: number; w: number; h: number; d: number }> = [
    { x: -102, z: 2, w: 58, h: 5.0, d: 14 },    // West wooden freight & parcel shed (鐵道行李房, between Chongqing N. & Taiyuan)
    { x: 76, z: 2, w: 66, h: 5.2, d: 14 },      // East wooden Tamsui-line operations depot (between Rear Station & Chengde Rd)
    { x: -102, z: -48, w: 58, h: 6.2, d: 13.5 },// 2-story wooden merchant & inn row north of Huayin St (West block)
    { x: -12, z: -48, w: 36, h: 6.4, d: 13.5 }, // 2-story wooden Rear-Station shophouse row (between Taiyuan & Ice Plant)
  ];

  for (const h of halls) {
    addBox(group, track, h.w + 0.6, 0.85, h.d + 0.6, h.x, 0.42, h.z, archTex.dormBrickPlinth);
    addBox(group, track, h.w, h.h, h.d, h.x, 0.85 + h.h / 2, h.z, woodWalls);
    const roof = new THREE.Mesh(
      track(createGabledRoofGeo(h.d + 3.0, 3.6, h.w + 2.8)),
      mats.photo.kawaraRoof
    );
    roof.rotation.y = Math.PI / 2;
    roof.position.set(h.x, 0.85 + h.h, h.z);
    group.add(roof);
    addBox(group, track, h.w + 2.9, 0.36, 0.44, h.x, 0.85 + h.h + 3.65, h.z, mats.pbr.whiteStoneBand);
    addBox(group, track, h.w, 0.28, 3.2, h.x, 3.5, h.z + h.d / 2 + 1.5, mats.photo.kawaraRoof);
    for (let px = -h.w / 2 + 3; px <= h.w / 2 - 3; px += 8) {
      addBox(group, track, 0.26, 3.5, 0.26, h.x + px, 1.75, h.z + h.d / 2 + 2.8, mats.pbr.hinokiTimber);
    }
  }

  return group;
}

/**
 * PHASE 2.2B — MASSIVE REAR-STATION INDUSTRIAL COMPLEXES (map_1945_taihoku.jpg VERIFIED!)
 * 1. 大日本製冰株式會社臺北工場 (Taihoku Ice Plant) at (55, -185) — multi-bay industrial cooling plant + 28m brick smokestack.
 * 2. 臺灣總督府專賣局臺北煙草工場 (Monopoly Bureau Tobacco Factory) at (168, -175) inside the Tamsui Line curve —
 *    massive Meiji/Taisho red-brick multi-hall complex + clerestory sawtooth/monitor roofs + towering 38m brick chimney!
 */
export function buildRearStationIndustrialComplexes(
  mats: MaterialLibrary,
  archTex: DedicatedArchiveTextures,
  track: TrackGeoFn
): THREE.Group {
  const complexes = new THREE.Group();
  complexes.name = 'rear_station_ice_and_tobacco_factories';

  const factoryWallSet = [
    archTex.factoryRedBrick,
    archTex.factoryRedBrick,
    mats.pbr.mansardSlate,
    mats.pbr.mansardSlate,
    archTex.factoryRedBrick,
    archTex.factoryRedBrick,
  ];
  const stuccoFactorySet = [
    mats.pbr.washedTerrazzo,
    mats.pbr.washedTerrazzo,
    mats.pbr.mansardSlate,
    mats.pbr.mansardSlate,
    mats.pbr.washedTerrazzo,
    mats.pbr.washedTerrazzo,
  ];

  // -------------------------------------------------------------------------
  // 1. 大日本製冰株式會社臺北工場 (Ice Plant — 1945 US Army Map exact x: -146, z: -177)
  // -------------------------------------------------------------------------
  const icePlant = new THREE.Group();
  icePlant.position.set(-146, 0, -177);
  // Concrete industrial yard pad & perimeter wall
  addBox(icePlant, track, 74, 0.22, 56, 0, 0.11, 0, mats.sidewalkStone);
  addBox(icePlant, track, 74, 1.8, 0.6, 0, 0.9, 28, archTex.factoryRedBrick);
  // Main 2-story brick & reinforced concrete ice-making hall + ammonia condenser tower
  addBox(icePlant, track, 44, 11.2, 20, -6, 5.6, -4, factoryWallSet);
  const iceMainRoof = new THREE.Mesh(
    track(createGabledRoofGeo(21.4, 4.4, 45.2)),
    mats.pbr.mansardSlate
  );
  iceMainRoof.rotation.y = Math.PI / 2;
  iceMainRoof.position.set(-6, 11.2, -4);
  icePlant.add(iceMainRoof);
  // Monitor clerestory vent along roof ridge
  addBox(icePlant, track, 32, 2.2, 4.8, -6, 15.6, -4, mats.windowDay);
  addBox(icePlant, track, 33, 0.4, 5.4, -6, 16.8, -4, mats.pbr.mansardSlate);
  // Cold storage block + elevated condenser cooling louvre tower
  addBox(icePlant, track, 22, 13.5, 18, 22, 6.75, -6, stuccoFactorySet);
  addBox(icePlant, track, 14, 5.5, 12, 22, 16.2, -6, mats.pbr.hinokiTimber);
  // Ice loading bay facing south toward Rear Station road
  addBox(icePlant, track, 52, 6.2, 12, -2, 3.1, 14, factoryWallSet);
  const iceFrontRoof = new THREE.Mesh(
    track(createGabledRoofGeo(13.2, 2.8, 53.2)),
    mats.photo.kawaraRoof
  );
  iceFrontRoof.rotation.y = Math.PI / 2;
  iceFrontRoof.position.set(-2, 6.2, 14);
  icePlant.add(iceFrontRoof);
  // Tall 29m tapered brick boiler smokestack (冰廠高聳煙囪)
  addBox(icePlant, track, 4.6, 5.5, 4.6, -30, 2.75, -16, archTex.factoryRedBrick);
  const iceChimney = new THREE.Mesh(
    track(new THREE.CylinderGeometry(0.92, 1.85, 24.5, 14)),
    archTex.factoryRedBrick
  );
  iceChimney.position.set(-30, 17.5, -16);
  icePlant.add(iceChimney);
  const iceChimneyCrown = new THREE.Mesh(
    track(new THREE.CylinderGeometry(1.22, 0.96, 0.85, 14)),
    mats.darkIron
  );
  iceChimneyCrown.position.set(-30, 29.8, -16);
  icePlant.add(iceChimneyCrown);
  complexes.add(icePlant);

  // -------------------------------------------------------------------------
  // 2. 臺灣總督府專賣局臺北煙草工場 (Tobacco Factory — 1945 US Army Map exact x: 62, z: -162 inside Tamsui Line curve!)
  // -------------------------------------------------------------------------
  const tobacco = new THREE.Group();
  tobacco.position.set(62, 0, -162);
  // Massive walled brick industrial compound (108m x 78m)
  addBox(tobacco, track, 108, 0.24, 78, 0, 0.12, 0, mats.sidewalkStone);
  addBox(tobacco, track, 108, 2.2, 0.7, 0, 1.1, 39, archTex.factoryRedBrick);
  addBox(tobacco, track, 108, 2.2, 0.7, 0, 1.1, -39, archTex.factoryRedBrick);
  addBox(tobacco, track, 0.7, 2.2, 78, -54, 1.1, 0, archTex.factoryRedBrick);

  // 3 Parallel Monumental Red-Brick Cigarette Rolling & Curing Halls with Clerestory Monitor Roofs
  const tobaccoHalls: Array<{ x: number; z: number; w: number; h: number; d: number }> = [
    { x: -12, z: -20, w: 72, h: 12.2, d: 18 },
    { x: -12, z: 4, w: 72, h: 12.2, d: 18 },
    { x: -14, z: 26, w: 66, h: 9.2, d: 15 },
  ];
  for (const th of tobaccoHalls) {
    addBox(tobacco, track, th.w, th.h, th.d, th.x, th.h / 2, th.z, factoryWallSet);
    addBox(tobacco, track, th.w + 0.8, 0.65, th.d + 0.8, th.x, th.h + 0.2, th.z, mats.pbr.whiteStoneBand);
    const roof = new THREE.Mesh(
      track(createGabledRoofGeo(th.d + 1.8, 4.2, th.w + 1.6)),
      mats.pbr.mansardSlate
    );
    roof.rotation.y = Math.PI / 2;
    roof.position.set(th.x, th.h + 0.4, th.z);
    tobacco.add(roof);
    // Raised industrial clerestory skylight monitor
    addBox(tobacco, track, th.w * 0.74, 2.0, 4.2, th.x, th.h + 4.5, th.z, mats.windowWarmNight);
    addBox(tobacco, track, th.w * 0.76, 0.45, 4.8, th.x, th.h + 5.65, th.z, mats.pbr.mansardSlate);
  }
  // Cross-connecting East red-brick administrative & boiler house wing
  addBox(tobacco, track, 18, 13.6, 62, 34, 6.8, 0, factoryWallSet);
  const adminRoof = new THREE.Mesh(
    track(createGabledRoofGeo(19.2, 4.2, 63.5)),
    mats.pbr.mansardSlate
  );
  adminRoof.position.set(34, 13.6, 0);
  tobacco.add(adminRoof);

  // Towering 39m Monumental Red-Brick Boiler Smokestack (專賣局菸廠高聳入天紅磚大煙囪!)
  addBox(tobacco, track, 5.6, 6.8, 5.6, 44, 3.4, -22, archTex.factoryRedBrick);
  addBox(tobacco, track, 6.0, 0.55, 6.0, 44, 6.9, -22, mats.pbr.whiteStoneBand);
  const tobChimney = new THREE.Mesh(
    track(new THREE.CylinderGeometry(1.08, 2.35, 32.0, 16)),
    archTex.factoryRedBrick
  );
  tobChimney.position.set(44, 22.8, -22);
  tobacco.add(tobChimney);
  const tobCrown = new THREE.Mesh(
    track(new THREE.CylinderGeometry(1.52, 1.15, 1.1, 16)),
    mats.pbr.whiteStoneBand
  );
  tobCrown.position.set(44, 39.0, -22);
  tobacco.add(tobCrown);
  complexes.add(tobacco);

  return complexes;
}

/**
 * PHASE 2.3 — NORTH GATE CHENG-EN (1884 臺北府城北門承恩門)
 * High-detail Qing Minnan closed fortress gate: Qilian stone base with vaulted stone tunnel arch,
 * carved "承恩門" stone tablet, weathered Minnan red-brick upper fortress (#9E4638) with 1 round &
 * 2 square loopholes, molded eaves cornice, and curved single-eave Xieshan roof with 4 swallowtail ridges!
 */
export function buildNorthGateDetailed(
  mats: MaterialLibrary,
  archTex: DedicatedArchiveTextures,
  track: TrackGeoFn,
  trackMat?: <T extends THREE.Material>(m: T) => T
): THREE.Group {
  const gate = new THREE.Group();
  gate.name = 'north_gate_chengen_detailed';

  // 1. Qilian Stone Base (唭哩岸石城座) with deep punched semicircular stone archway
  const stoneBase = new THREE.Mesh(
    track(createArchedWallGeo(19.2, 7.2, 15.0, 1, 5.4, 2.5)),
    archTex.northGateStone
  );
  gate.add(stoneBase);

  // Molded stone cornice belt separating lower stone base & upper Minnan brick fortress
  addBox(gate, track, 19.9, 0.55, 15.7, 0, 7.25, 0, mats.pbr.whiteStoneBand);

  // Carved stone plaque ("承恩門") set above North & South arch keystones
  for (const sz of [-7.58, 7.58]) {
    addBox(gate, track, 3.8, 1.15, 0.28, 0, 6.2, sz, mats.pbr.whiteStoneBand);
    addBox(gate, track, 3.2, 0.78, 0.34, 0, 6.2, sz, mats.pbr.andesiteStone);
  }

  // 2. Minnan Red-Brick Closed Fortress Upper Story (#9E4638)
  addBox(gate, track, 18.2, 4.9, 14.2, 0, 9.95, 0, archTex.northGateBrick);
  // Subtle brick parapet molding beneath eaves
  addBox(gate, track, 18.8, 0.42, 14.8, 0, 12.45, 0, archTex.northGateBrick);

  // Authentic 1 central round loophole + 2 flanking square loopholes with recessed stone frames
  const roundLoop = new THREE.Mesh(
    track(new THREE.CylinderGeometry(0.95, 0.95, 14.6, 18)),
    mats.darkIron
  );
  roundLoop.rotation.x = Math.PI / 2;
  roundLoop.position.set(0, 10.1, 0);
  gate.add(roundLoop);
  const roundRim = new THREE.Mesh(
    track(new THREE.TorusGeometry(0.98, 0.14, 8, 18)),
    mats.pbr.whiteStoneBand
  );
  for (const rz of [-7.12, 7.12]) {
    const rim = roundRim.clone();
    rim.position.set(0, 10.1, rz);
    gate.add(rim);
  }
  for (const lx of [-5.2, 5.2]) {
    addBox(gate, track, 1.42, 1.55, 14.55, lx, 10.0, 0, mats.darkIron);
    for (const rz of [-7.12, 7.12]) {
      addBox(gate, track, 1.72, 0.22, 0.2, lx, 10.82, rz, mats.pbr.whiteStoneBand);
      addBox(gate, track, 1.72, 0.22, 0.2, lx, 9.18, rz, mats.pbr.whiteStoneBand);
    }
  }

  // 3. Single-Eave Xieshan (單簷歇山式) Minnan Curved Roof with 4 Upturned Swallowtail Ridges (燕尾脊)
  const rawRoofMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#6E3F35'),
    roughness: 0.8,
    metalness: 0.04,
  });
  const minnanRoofMat = trackMat ? trackMat(rawRoofMat) : rawRoofMat;
  // Lower wide hipped eave skirt (geometry-rotated before non-uniform scale!)
  const lowerEavesGeo = track(new THREE.CylinderGeometry(8.2, 13.6, 2.0, 4));
  lowerEavesGeo.rotateY(Math.PI / 4);
  const lowerEaves = new THREE.Mesh(lowerEavesGeo, minnanRoofMat);
  lowerEaves.scale.set(1.22, 1.0, 1.0);
  lowerEaves.position.set(0, 13.5, 0);
  gate.add(lowerEaves);

  // Upper gabled Xieshan ridge
  const upperGable = new THREE.Mesh(
    track(createGabledRoofGeo(11.6, 2.6, 15.8)),
    minnanRoofMat
  );
  upperGable.rotation.y = Math.PI / 2;
  upperGable.position.set(0, 14.3, 0);
  gate.add(upperGable);

  // Concave curved main ridge + dramatic upturned swallowtail tips at West & East ends (燕尾脊!)
  const ridgeCurve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(-9.4, 18.2, 0),
    new THREE.Vector3(-6.2, 17.0, 0),
    new THREE.Vector3(0, 16.75, 0),
    new THREE.Vector3(6.2, 17.0, 0),
    new THREE.Vector3(9.4, 18.2, 0),
  ]);
  const mainRidge = new THREE.Mesh(
    track(new THREE.TubeGeometry(ridgeCurve, 20, 0.34, 8, false)),
    mats.pbr.whiteStoneBand
  );
  gate.add(mainRidge);

  // 4 upturned corner eaves swallowtail horns (四角翹脊)
  for (const sx of [-1, 1]) {
    for (const sz of [-1, 1]) {
      const hornCurve = new THREE.CatmullRomCurve3([
        new THREE.Vector3(sx * 7.2, 14.2, sz * 5.6),
        new THREE.Vector3(sx * 10.6, 13.2, sz * 8.4),
        new THREE.Vector3(sx * 12.2, 14.3, sz * 9.5),
      ]);
      const horn = new THREE.Mesh(
        track(new THREE.TubeGeometry(hornCurve, 10, 0.2, 6, false)),
        mats.pbr.whiteStoneBand
      );
      gate.add(horn);
    }
  }

  return gate;
}

/**
 * PHASE 2.4 — MITSUI NORTH GATE WAREHOUSE (1914 三井物產北門倉庫)
 * Faithfully modeled from mitsui_warehouse.jpg: red-brick 3-arch arcade, 3 shuttered 2F windows,
 * semicircular central Baroque gable with raised stone Mitsui diamond-3-bar emblem (三井菱形商標),
 * and grey-black hipped kawara tile roof.
 */
export function buildMitsuiWarehouseDetailed(
  mats: MaterialLibrary,
  archTex: DedicatedArchiveTextures,
  track: TrackGeoFn
): THREE.Group {
  const wh = new THREE.Group();
  wh.name = 'mitsui_north_gate_warehouse_detailed';

  const brickMat = archTex.mitsuiWarehouseBrick;

  // Main rear 2-story brick warehouse block behind the 3-arch arcade
  addBox(wh, track, 23.0, 9.6, 14.6, 0, 4.8, -1.8, brickMat);
  // Real extruded 3-arch red-brick front arcade facing South toward Zhongxiao W. Rd!
  const frontArcade = new THREE.Mesh(
    track(createArchedWallGeo(23.0, 5.2, 1.4, 3, 5.2, 2.4)),
    brickMat
  );
  frontArcade.position.set(0, 0, 7.6);
  wh.add(frontArcade);
  // Side brick piers enclosing arcade depth
  for (const sx of [-10.9, 10.9]) {
    addBox(wh, track, 1.2, 5.2, 3.6, sx, 2.6, 6.2, brickMat);
  }
  // Upper second-floor brick facade above the 3 arches
  addBox(wh, track, 23.0, 4.4, 2.4, 0, 7.4, 6.9, brickMat);
  // Crisp brick stringcourse belt separating 1F arcade & 2F wall
  addBox(wh, track, 23.6, 0.45, 16.4, 0, 5.25, 0.1, brickMat);
  addBox(wh, track, 23.8, 0.48, 16.6, 0, 9.7, 0.1, brickMat);

  // 3 second-floor recessed windows with dark wooden louvered shutters & grey stone eyebrow lintels
  for (const wx of [-6.8, 0, 6.8]) {
    addBox(wh, track, 1.75, 2.35, 0.4, wx, 7.4, 8.05, mats.windowDay);
    addBox(wh, track, 2.15, 0.28, 0.45, wx, 6.18, 8.12, mats.pbr.whiteStoneBand); // Sill
    addBox(wh, track, 2.3, 0.34, 0.48, wx, 8.68, 8.15, mats.pbr.whiteStoneBand); // Eyebrow lintel
    // Twin dark wooden shutters flanking each window
    addBox(wh, track, 0.55, 2.25, 0.16, wx - 1.15, 7.4, 8.22, mats.pbr.hinokiTimber);
    addBox(wh, track, 0.55, 2.25, 0.16, wx + 1.15, 7.4, 8.22, mats.pbr.hinokiTimber);
  }

  // Iconic Semicircular Central Brick Gable (半圓形中央山牆) + Mitsui Diamond Emblem (三井菱形商標)!
  const gableShape = new THREE.Shape();
  gableShape.moveTo(-4.4, 0);
  gableShape.absarc(0, 0.2, 4.4, Math.PI, 0, true);
  gableShape.lineTo(4.4, 0);
  gableShape.closePath();
  const gableGeo = track(
    new THREE.ExtrudeGeometry(gableShape, { depth: 0.9, bevelEnabled: true, bevelThickness: 0.08, bevelSize: 0.08, bevelSegments: 2 })
  );
  gableGeo.translate(0, 0, -0.45);
  const gable = new THREE.Mesh(gableGeo, brickMat);
  gable.position.set(0, 9.6, 7.6);
  wh.add(gable);
  // Crown stone keystone atop semicircular gable
  addBox(wh, track, 0.95, 0.85, 1.15, 0, 14.3, 7.6, mats.pbr.whiteStoneBand);

  // Raised grey stone Mitsui Diamond ("三井") Emblem right in the center of the gable!
  const diamondFrame = new THREE.Group();
  diamondFrame.position.set(0, 11.8, 8.15);
  const barGeo = track(new THREE.BoxGeometry(2.6, 0.24, 0.22));
  const d1 = new THREE.Mesh(barGeo, mats.pbr.whiteStoneBand);
  d1.rotation.z = Math.PI / 4;
  d1.position.set(-0.6, 0.6, 0);
  const d2 = new THREE.Mesh(barGeo, mats.pbr.whiteStoneBand);
  d2.rotation.z = -Math.PI / 4;
  d2.position.set(0.6, 0.6, 0);
  const d3 = new THREE.Mesh(barGeo, mats.pbr.whiteStoneBand);
  d3.rotation.z = -Math.PI / 4;
  d3.position.set(-0.6, -0.6, 0);
  const d4 = new THREE.Mesh(barGeo, mats.pbr.whiteStoneBand);
  d4.rotation.z = Math.PI / 4;
  d4.position.set(0.6, -0.6, 0);
  diamondFrame.add(d1, d2, d3, d4);
  // Three horizontal "三" bars inside the Mitsui diamond
  for (const by of [-0.42, 0, 0.42]) {
    addBox(diamondFrame, track, 1.15, 0.2, 0.22, 0, by, 0.04, mats.pbr.whiteStoneBand);
  }
  wh.add(diamondFrame);

  // Hipped grey-black Japanese clay roof behind the gable (geometry-rotated before non-uniform scale!)
  const hipRoofGeo = track(new THREE.CylinderGeometry(5.5, 13.8, 3.6, 4));
  hipRoofGeo.rotateY(Math.PI / 4);
  const hipRoof = new THREE.Mesh(hipRoofGeo, mats.photo.kawaraRoof);
  hipRoof.scale.set(1.24, 1.0, 0.86);
  hipRoof.position.set(0, 11.5, -0.5);
  wh.add(hipRoof);

  return wh;
}

/**
 * PHASE 2.5 — TAIWAN RAILWAY DEPARTMENT HQ (1920 臺灣總督府交通局鐵道部廳舍)
 * Strictly anchored NW of North Gate at jsonToWorld({x_east: -454, y_north: 598})!
 * Modeled faithfully from railway_dept_hq.jpg: red-brick arched lower story, English Half-Timbered
 * (半木結構) upper story, SE corner arched entrance pavilion with bay window, twin flanking turrets,
 * and slate dormer roofs.
 */
export function buildRailwayDeptDetailed(
  mats: MaterialLibrary,
  archTex: DedicatedArchiveTextures,
  track: TrackGeoFn
): THREE.Group {
  const rd = new THREE.Group();
  rd.name = 'railway_department_detailed';

  const brickLower = archTex.mitsuiWarehouseBrick;
  const halfTimberUpper = [
    archTex.railwayHalfTimber,
    archTex.railwayHalfTimber,
    mats.pbr.mansardSlate,
    mats.pbr.mansardSlate,
    archTex.railwayHalfTimber,
    archTex.railwayHalfTimber,
  ];

  // Rotate whole L-wing complex so the grand SE corner pavilion faces directly SE toward North Gate (承恩門),
  // with the East wing aligned along Zhongxiao W. Rd (北門街) and the North wing along Yanping N. Rd (塔城街/延平北路)!
  const wrapper = new THREE.Group();
  wrapper.rotation.y = Math.PI * 0.23;

  // East & North L-shaped 2-story wings (~102° corner matching map_1945_taihoku.jpg & railway_dept_hq.jpg!)
  const buildWing = (len: number, offsetX: number, offsetZ: number, rotY: number) => {
    const wing = new THREE.Group();
    wing.position.set(offsetX, 0, offsetZ);
    wing.rotation.y = rotY;

    // Lower 1F red brick + punched ground arcade
    addBox(wing, track, len, 5.2, 13.0, 0, 2.6, -1.5, brickLower);
    const arcade = new THREE.Mesh(
      track(createArchedWallGeo(len, 5.2, 1.2, Math.max(4, Math.floor(len / 5.5)), 3.2, 2.2)),
      brickLower
    );
    arcade.position.set(0, 0, 5.6);
    wing.add(arcade);

    // Stone balustrade & cornice belt
    addBox(wing, track, len + 0.6, 0.75, 14.4, 0, 5.45, -0.5, mats.pbr.whiteStoneBand);

    // Upper 2F English Half-Timbered body + recessed classical white veranda columns
    addBox(wing, track, len, 5.0, 12.6, 0, 8.2, -1.4, halfTimberUpper);
    for (let cx = -len / 2 + 2.6; cx <= len / 2 - 2.6; cx += 5.2) {
      const col = new THREE.Mesh(
        track(new THREE.CylinderGeometry(0.24, 0.28, 4.4, 8)),
        mats.pbr.whiteStoneBand
      );
      col.position.set(cx, 8.0, 5.6);
      wing.add(col);
    }

    // Steep slate pitched roof + row of attic dormers
    const roof = new THREE.Mesh(
      track(createGabledRoofGeo(15.2, 4.4, len + 1.4)),
      mats.pbr.mansardSlate
    );
    roof.rotation.y = Math.PI / 2;
    roof.position.set(0, 10.7, -0.4);
    wing.add(roof);

    for (let dx = -len / 2 + 7; dx <= len / 2 - 7; dx += 11) {
      addBox(wing, track, 2.6, 1.9, 2.4, dx, 12.0, 4.2, archTex.railwayHalfTimber);
      addBox(wing, track, 2.9, 0.35, 2.7, dx, 13.0, 4.2, mats.pbr.mansardSlate);
    }
    return wing;
  };

  // True ~102° L-corner wings: East wing (+X/-Z along Yanping N. Rd) & South-West wing (-X/-Z along Zhongxiao W. Rd)
  wrapper.add(buildWing(46, 22, -21, -0.68));
  wrapper.add(buildWing(48, -23, -21, 0.68));

  // Grand Central SE Entrance Pavilion (exact match to railway_dept_hq.jpg!)
  const centerPav = new THREE.Group();
  // Projecting red-brick entrance porch with grand semicircular arch + carved stone keystone
  const mainArch = new THREE.Mesh(
    track(createArchedWallGeo(16.4, 6.2, 5.2, 1, 5.2, 2.2)),
    brickLower
  );
  mainArch.position.set(0, 0, 5.2);
  centerPav.add(mainArch);
  // Carved grey stone keystone & parapet balustrade above entry arch
  addBox(centerPav, track, 2.8, 0.9, 0.6, 0, 5.2, 7.9, mats.pbr.whiteStoneBand);
  addBox(centerPav, track, 16.8, 0.85, 5.6, 0, 6.4, 5.2, mats.pbr.whiteStoneBand);
  // Central green-framed bay window & grand English Half-Timbered triangular gable!
  addBox(centerPav, track, 15.6, 6.4, 12.0, 0, 9.6, -1.6, halfTimberUpper);
  addBox(centerPav, track, 6.4, 3.8, 2.8, 0, 8.8, 4.8, archTex.railwayHalfTimber);
  addBox(centerPav, track, 5.6, 2.8, 3.0, 0, 8.8, 4.85, mats.windowDay);
  const centerGable = new THREE.Mesh(
    track(createBaroquePedimentGeo(16.6, 4.8, 1.4, 'triangle')),
    archTex.railwayHalfTimber
  );
  centerGable.position.set(0, 12.8, 4.2);
  centerPav.add(centerGable);
  const centerRoof = new THREE.Mesh(
    track(createGabledRoofGeo(16.8, 4.8, 15.6)),
    mats.pbr.mansardSlate
  );
  centerRoof.position.set(0, 12.8, -3.2);
  centerPav.add(centerRoof);

  // Twin iconic red-brick + half-timber flanking corner turrets with pyramidal slate roofs!
  for (const tx of [-10.2, 10.2]) {
    addBox(centerPav, track, 5.4, 9.4, 5.4, tx, 4.7, 3.2, brickLower);
    addBox(centerPav, track, 5.4, 5.4, 5.4, tx, 12.1, 3.2, halfTimberUpper);
    addBox(centerPav, track, 2.2, 4.2, 5.6, tx, 8.6, 3.2, mats.windowDay);
    const tCap = new THREE.Mesh(
      track(new THREE.ConeGeometry(4.4, 3.4, 4)),
      mats.pbr.mansardSlate
    );
    tCap.rotation.y = Math.PI / 4;
    tCap.position.set(tx, 16.5, 3.2);
    centerPav.add(tCap);
  }

  wrapper.add(centerPav);
  rd.add(wrapper);
  return rd;
}
