import * as THREE from 'three';
import type { MaterialLibrary } from './materials';
import type { DedicatedArchiveTextures } from './photoTextureStitcher';
import { LANDMARKS, RAIL_TILT_RAD, TAIHOKU_OBLIQUE_RAD } from './spatialData';
import { createGabledRoofGeo } from './archGeometry';
import {
  buildMitsuiWarehouseDetailed,
  buildRearStationIndustrialComplexes,
  buildRearStationWoodenDistrict,
  buildStation2ndGen1938,
} from './districts/phase2NorthGateRail';
import {
  buildFireStationWatchtower1938,
  buildOsakaShosenDetailed,
  buildTaiwanRailwayHotel20,
} from './districts/phase3ZhongxiaoPortal';
import { buildMitsuiBussan1920Detailed } from './districts/phase4CivicSouth';
import {
  buildAkashiGradedDormitories,
  buildPrefecturalHallDetailed,
} from './districts/phase5EastAndFabric';

export interface CoreLandmarksResult {
  group: THREE.Group;
  interactables: THREE.Object3D[];
  station3rdGen: THREE.Group;
  station2ndGen: THREE.Group;
  cityHallScaffold: THREE.Group;
  roundhouseTurntable: THREE.Group;
  railwayHotel: THREE.Group;
  dispose: () => void;
}

export function buildCoreLandmarks(
  mats: MaterialLibrary,
  archTex: DedicatedArchiveTextures
): CoreLandmarksResult {
  const group = new THREE.Group();
  group.name = 'LOD0_CoreLandmarks';
  const interactables: THREE.Object3D[] = [];
  const geometries: THREE.BufferGeometry[] = [];
  const localMaterials: THREE.Material[] = [];

  const track = <T extends THREE.BufferGeometry>(g: T): T => {
    geometries.push(g);
    return g;
  };
  const trackMat = <T extends THREE.Material>(m: T): T => {
    localMaterials.push(m);
    return m;
  };

  const lmById = new Map(LANDMARKS.map((l) => [l.id, l]));

  function registerLandmark(
    id: string,
    obj: THREE.Group,
    proxyW: number,
    proxyH: number,
    proxyD: number
  ) {
    const rec = lmById.get(id);
    if (!rec) return;
    obj.position.set(rec.x, 0, rec.z);
    obj.userData = {
      landmarkId: rec.id,
      verificationSource: rec.verificationSource,
    };

    const proxyGeo = track(new THREE.BoxGeometry(proxyW, proxyH, proxyD));
    const proxyMat = new THREE.MeshBasicMaterial({ visible: false });
    localMaterials.push(proxyMat);
    const proxy = new THREE.Mesh(proxyGeo, proxyMat);
    proxy.position.set(0, proxyH / 2, 0);
    proxy.userData = { landmarkId: rec.id, verificationSource: rec.verificationSource };
    obj.add(proxy);
    interactables.push(proxy);

    obj.traverse((child) => {
      if ((child as THREE.Mesh).isMesh && child !== proxy) {
        child.castShadow = true;
        child.receiveShadow = true;
      }
    });
    group.add(obj);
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

  // Facade-mapped box helper (applies photo facade on vertical walls, clean roof/plaster on top)
  const makeWallTopMats = (wallMat: THREE.Material, topMat: THREE.Material): THREE.Material[] => [
    wallMat,
    wallMat,
    topMat,
    topMat,
    wallMat,
    wallMat,
  ];

  const stationWallSet = makeWallTopMats(mats.photo.stationFacade, mats.pbr.washedTerrazzo);
  const cityHallWallSet = makeWallTopMats(archTex.defenseOliveGrooveTile, archTex.washedTerrazzoCrisp);
  const tatsunoWallSet = makeWallTopMats(archTex.factoryRedBrick, mats.pbr.tatsunoBrick);
  const hinokiWallSet = makeWallTopMats(mats.photo.hinokiDormWall, mats.pbr.hinokiTimber);

  // =========================================================================
  // 1A. THIRD-GENERATION TAIPEI STATION (1940–41 SRC Modernist — Photo-Textured + Sculpted!)
  // =========================================================================
  const stationRoot = new THREE.Group();
  stationRoot.rotation.y = -RAIL_TILT_RAD;
  const station3rdGen = new THREE.Group();
  station3rdGen.name = 'Taihoku_Station_3rdGen_1940';

  // Rusticated granite plinth
  addBox(station3rdGen, 102, 1.4, 34, 2, 0.7, -4, mats.pbr.andesiteStone);
  // Central tall modernist concourse hall mapped with photo-referenced 5-bay station facade!
  addBox(station3rdGen, 28.5, 16.0, 30, 0, 8.8, -4, stationWallSet);
  // Stepped horizontal cornice & Art Deco coping cap
  addBox(station3rdGen, 29.8, 0.9, 31.2, 0, 17.0, -4, mats.pbr.whiteStoneBand);
  addBox(station3rdGen, 27.6, 0.7, 29.0, 0, 17.7, -4, mats.pbr.washedTerrazzo);

  // Sculpted 3D projecting vertical stone fins & deeply recessed glowing window panes on central hall
  for (let i = -2; i <= 2; i++) {
    addBox(station3rdGen, 1.55, 7.6, 0.45, i * 3.1, 11.4, 11.15, mats.windowWarmNight);
    addBox(station3rdGen, 0.55, 8.2, 0.85, i * 3.1 + 1.55, 11.4, 11.2, mats.pbr.whiteStoneBand);
  }
  addBox(station3rdGen, 0.55, 8.2, 0.85, -2 * 3.1 - 1.55, 11.4, 11.2, mats.pbr.whiteStoneBand);

  // Iconic central circular station clock with bronze bezel, white dial & clock hands
  const clockBezel = new THREE.Mesh(
    track(new THREE.TorusGeometry(1.38, 0.18, 10, 24)),
    mats.darkIron
  );
  clockBezel.position.set(0, 15.8, 11.35);
  station3rdGen.add(clockBezel);
  const clockDial = new THREE.Mesh(
    track(new THREE.CylinderGeometry(1.26, 1.26, 0.25, 24)),
    mats.pbr.whiteStoneBand
  );
  clockDial.rotation.x = Math.PI / 2;
  clockDial.position.set(0, 15.8, 11.22);
  station3rdGen.add(clockDial);
  addBox(station3rdGen, 0.12, 0.85, 0.1, 0, 16.05, 11.4, mats.darkIron);
  addBox(station3rdGen, 0.65, 0.12, 0.1, 0.26, 15.8, 11.4, mats.darkIron);

  const flagPole = new THREE.Mesh(track(new THREE.CylinderGeometry(0.09, 0.15, 8.2, 8)), mats.darkIron);
  flagPole.position.set(0, 21.8, 10.2);
  station3rdGen.add(flagPole);

  // Projecting cantilevered flat porte-cochère canopy (車寄雨庇) on 4 rusticated stone piers with capitals
  addBox(station3rdGen, 32, 1.05, 9.4, 0, 6.4, 15.4, mats.pbr.washedTerrazzo);
  addBox(station3rdGen, 32.8, 0.36, 9.8, 0, 7.0, 15.4, mats.pbr.whiteStoneBand);
  for (const px of [-12.6, -4.4, 4.4, 12.6]) {
    addBox(station3rdGen, 2.5, 1.2, 2.5, px, 0.6, 18.0, mats.pbr.andesiteStone);
    addBox(station3rdGen, 2.1, 4.4, 2.1, px, 3.4, 18.0, mats.pbr.whiteStoneBand);
    addBox(station3rdGen, 2.6, 0.45, 2.6, px, 5.75, 18.0, mats.pbr.whiteStoneBand);
  }

  // West stepped modernist wing
  addBox(station3rdGen, 28, 10.4, 26, -28.2, 5.9, -4, stationWallSet);
  addBox(station3rdGen, 28.8, 0.55, 26.8, -28.2, 11.3, -4, mats.pbr.whiteStoneBand);
  addBox(station3rdGen, 11, 7.4, 22, -46, 4.4, -4, stationWallSet);
  for (let i = 0; i < 3; i++) {
    addBox(station3rdGen, 4.0, 4.0, 0.4, -19.5 - i * 7.2, 3.3, 9.15, mats.windowWarmNight);
  }

  // East extended wing + 7 rhythmic portal bays + slender brick boiler smokestack (exact 1948 blueprint!)
  addBox(station3rdGen, 14, 10.0, 26, 21.2, 5.7, -4, stationWallSet);
  addBox(station3rdGen, 35, 7.6, 24, 38.5, 4.5, -4, stationWallSet);
  addBox(station3rdGen, 35.8, 0.48, 24.8, 38.5, 8.45, -4, mats.pbr.whiteStoneBand);
  for (let i = 0; i < 7; i++) {
    addBox(station3rdGen, 3.0, 3.8, 0.4, 19.8 + i * 5.1, 3.2, 8.15, mats.windowWarmNight);
  }
  const chimney = new THREE.Mesh(track(new THREE.CylinderGeometry(0.62, 1.0, 18.2, 12)), mats.pbr.tatsunoBrick);
  chimney.position.set(54.5, 9.1, -8);
  station3rdGen.add(chimney);
  const chimneyCap = new THREE.Mesh(track(new THREE.CylinderGeometry(0.88, 0.65, 0.6, 12)), mats.darkIron);
  chimneyCap.position.set(54.5, 18.3, -8);
  station3rdGen.add(chimneyCap);

  stationRoot.add(station3rdGen);

  // =========================================================================
  // 1B. SECOND-GENERATION TAIPEI STATION (1901–1939 Red-Brick Mansard + Dormers — Phase 2.1!)
  // =========================================================================
  const station2ndGen = buildStation2ndGen1938(mats, archTex, track);
  station2ndGen.name = 'Taihoku_Station_2ndGen_1938';
  station2ndGen.visible = false;
  stationRoot.add(station2ndGen);

  // =========================================================================
  // 1C. COVERED ISLAND PLATFORMS & PEDESTRIAN OVERPASS NORTH OF STATION
  // Station root is at (-190, -14) tilted -RAIL_TILT_RAD; 7 main tracks sit at local z = -18.35..-63.35.
  // =========================================================================
  const platformZs = [-22.1, -37.1, -52.1, -67.1];
  for (const pz of platformZs) {
    addBox(stationRoot, 188, 1.15, 5.0, 0, 0.58, pz, mats.sidewalkStone);
    const canopyGeo = track(createGabledRoofGeo(6.4, 1.25, 168));
    canopyGeo.rotateY(Math.PI / 2);
    const canopy = new THREE.Mesh(canopyGeo, mats.photo.kawaraRoof);
    canopy.position.set(0, 5.2, pz);
    stationRoot.add(canopy);
    for (let px = -76; px <= 76; px += 14) {
      addBox(stationRoot, 0.34, 4.5, 0.34, px, 3.0, pz, mats.darkIron);
    }
  }
  addBox(stationRoot, 7.6, 3.8, 56, -14, 7.6, -44.6, stationWallSet);
  addBox(stationRoot, 8.0, 1.3, 54, -14, 7.8, -44.6, mats.windowWarmNight);

  // 1D. STATION FRONT PLAZA 1938 MUNICIPAL BUS TERMINAL SHELTERS (站前市營巴士乘車候車亭 — flanking Station Rotary!)
  for (const [bx, bz] of [[-46, 54], [44, 54]]) {
    const shelter = new THREE.Group();
    shelter.position.set(bx, 0, bz);
    // Raised terrazzo boarding curb platform
    addBox(shelter, 24.0, 0.32, 4.4, 0, 0.16, 0, mats.sidewalkStone);
    // Cantilevered steel-and-tile modernist bus shelter roof
    addBox(shelter, 21.5, 0.28, 3.8, 0, 3.45, 0, mats.pbr.busGreen);
    addBox(shelter, 22.0, 0.16, 4.1, 0, 3.66, 0, mats.pbr.whiteStoneBand);
    for (const px of [-9.2, -3.1, 3.1, 9.2]) {
      addBox(shelter, 0.24, 3.4, 0.24, px, 1.7, -0.5, mats.darkIron);
    }
    // Wooden waiting benches & route timetable display board
    addBox(shelter, 15.0, 0.48, 0.65, 0, 0.56, -0.3, mats.pbr.hinokiTimber);
    addBox(shelter, 2.2, 1.65, 0.18, -10.8, 1.85, 0, mats.pbr.whiteStoneBand);
    addBox(shelter, 1.9, 1.25, 0.22, -10.8, 1.85, 0, mats.pbr.busGreen);
    stationRoot.add(shelter);
  }

  registerLandmark('Taihoku_Station_3rdGen', stationRoot, 110, 19, 44);

  // =========================================================================
  // 2. TAIPEI ROUNDHOUSE (1940 臺北機關庫扇形車庫 — 19 STALLS, 38 CHIMNEYS, 20.8m PIT!)
  // =========================================================================
  const roundhouse = new THREE.Group();
  const pitRadius = 10.4; // Verified 1940 20.4–21.0 m pit for 20.0 m girder turntable bridge
  const pitRimGeo = track(new THREE.RingGeometry(pitRadius - 0.65, pitRadius + 1.3, 44));
  pitRimGeo.rotateX(-Math.PI / 2);
  const pitRim = new THREE.Mesh(pitRimGeo, mats.sidewalkStone);
  pitRim.position.y = 0.24;
  roundhouse.add(pitRim);

  const pitFloor = new THREE.Mesh(
    track(new THREE.CylinderGeometry(pitRadius - 0.35, pitRadius - 0.35, 0.16, 36)),
    mats.pbr.asphalt1940
  );
  pitFloor.position.y = 0.08;
  roundhouse.add(pitFloor);

  // Circular steel pit ring rail + central pivot drum
  const pitRingRailGeo = track(new THREE.TorusGeometry(pitRadius - 1.0, 0.12, 6, 44));
  pitRingRailGeo.rotateX(Math.PI / 2);
  const pitRingRail = new THREE.Mesh(pitRingRailGeo, mats.railSteel);
  pitRingRail.position.y = 0.22;
  roundhouse.add(pitRingRail);
  const pitPivot = new THREE.Mesh(
    track(new THREE.CylinderGeometry(1.55, 1.85, 0.42, 16)),
    mats.pbr.arcadeConcrete
  );
  pitPivot.position.y = 0.26;
  roundhouse.add(pitPivot);

  // Compact helper to build a detailed 1940 Japanese-era black steam locomotive (C55 / D51)
  const buildRoundhouseSteamLoco = (isD51 = false): THREE.Group => {
    const loco = new THREE.Group();
    const boiler = new THREE.Mesh(
      track(new THREE.CylinderGeometry(0.78, 0.78, 8.2, 12)),
      mats.darkIron
    );
    boiler.rotation.z = Math.PI / 2;
    boiler.position.set(1.6, 2.35, 0);
    loco.add(boiler);
    // Front smokebox + brass headlamp + smokestack + steam dome
    const stack = new THREE.Mesh(
      track(new THREE.CylinderGeometry(0.24, 0.22, 1.05, 8)),
      mats.darkIron
    );
    stack.position.set(4.75, 3.35, 0);
    loco.add(stack);
    const dome = new THREE.Mesh(
      track(new THREE.CylinderGeometry(0.38, 0.44, isD51 ? 0.85 : 0.72, 10)),
      mats.darkIron
    );
    dome.position.set(isD51 ? 2.4 : 2.1, 3.3, 0);
    loco.add(dome);
    if (isD51) {
      addBox(loco, 2.8, 0.65, 0.82, 3.1, 3.25, 0, mats.darkIron); // D51 slug casing
    }
    const headlamp = new THREE.Mesh(
      track(new THREE.CylinderGeometry(0.2, 0.2, 0.34, 8)),
      mats.pbr.ochreTile13
    );
    headlamp.rotation.z = Math.PI / 2;
    headlamp.position.set(5.82, 3.18, 0);
    loco.add(headlamp);
    // Rectangular smoke deflectors (除煙板) with white trim
    for (const sz of [-1.12, 1.12]) {
      addBox(loco, 2.1, 1.55, 0.08, 4.45, 2.38, sz, mats.darkIron);
      addBox(loco, 2.16, 0.08, 0.1, 4.45, 3.16, sz, mats.pbr.whiteStoneBand);
    }
    // Chassis + pilot cowcatcher + enclosed steel cab + coal tender
    addBox(loco, 10.6, 0.55, 2.2, 0.6, 1.25, 0, mats.darkIron);
    addBox(loco, 0.9, 0.72, 2.25, 6.05, 0.82, 0, mats.darkIron);
    addBox(loco, 2.65, 2.45, 2.55, -3.45, 2.52, 0, mats.darkIron);
    addBox(loco, 2.85, 0.28, 2.7, -3.45, 3.82, 0, mats.darkIron);
    addBox(loco, 5.2, 1.95, 2.4, -7.55, 2.0, 0, mats.darkIron);
    // Driving wheels (1.75 m C55 / 1.40 m D51) + steel side rods
    const wheelR = isD51 ? 0.68 : 0.84;
    const wheelGeo = track(new THREE.CylinderGeometry(wheelR, wheelR, 0.14, 14));
    wheelGeo.rotateX(Math.PI / 2);
    const wheelXs = isD51 ? [-0.4, 1.15, 2.7, 4.2] : [0.0, 1.85, 3.7];
    for (const wx of wheelXs) {
      for (const wz of [-0.62, 0.62]) {
        const w = new THREE.Mesh(wheelGeo, mats.railSteel);
        w.position.set(wx, wheelR + 0.18, wz);
        loco.add(w);
      }
    }
    for (const wz of [-0.72, 0.72]) {
      addBox(loco, 4.2, 0.14, 0.08, 1.85, wheelR + 0.18, wz, mats.pbr.tatsunoBrick);
    }
    return loco;
  };

  // Rotating 20.0 m Steel Plate-Girder Turntable Bridge + Dark-Green Operator Cabin + Hero C551
  const roundhouseTurntable = new THREE.Group();
  roundhouseTurntable.position.y = 0.42;
  addBox(roundhouseTurntable, pitRadius * 1.92, 0.58, 2.5, 0, 0.16, 0, mats.darkIron);
  addBox(roundhouseTurntable, pitRadius * 1.9, 0.86, 0.2, 0, 0.68, 1.34, mats.railSteel);
  addBox(roundhouseTurntable, pitRadius * 1.9, 0.86, 0.2, 0, 0.68, -1.34, mats.railSteel);
  // Twin 1067 mm rails on bridge deck
  addBox(roundhouseTurntable, pitRadius * 1.92, 0.14, 0.12, 0, 0.52, -0.54, mats.railSteel);
  addBox(roundhouseTurntable, pitRadius * 1.92, 0.14, 0.12, 0, 0.52, 0.54, mats.railSteel);
  // Dark-green timber Operator Cabin (操作室) with white-framed windows & pitched roof
  addBox(roundhouseTurntable, 3.1, 2.6, 2.2, -pitRadius * 0.74, 1.75, 1.75, mats.pbr.busGreen);
  addBox(roundhouseTurntable, 2.7, 0.85, 2.28, -pitRadius * 0.74, 2.15, 1.75, mats.windowWarmNight);
  addBox(roundhouseTurntable, 3.5, 0.42, 2.6, -pitRadius * 0.74, 3.18, 1.75, mats.photo.kawaraRoof);
  // Hero C551 Steam Locomotive turning on the 20.0 m turntable bridge!
  const heroTurntableLoco = buildRoundhouseSteamLoco(false);
  heroTurntableLoco.position.set(1.2, 0.36, 0);
  roundhouseTurntable.add(heroTurntableLoco);
  roundhouse.add(roundhouseTurntable);

  // 19 Radial Locomotive Stalls wrapping 190° around SE/S/SW arc (+Z), OPEN WNW/NNW toward twin lead tracks!
  // Verified against 1930 aerial (02_slot1_aerial_1930_roundhouse_tight.jpg) & 1945 USAAF map:
  //   Stalls 0..2 (West, Stalls 1–3): Taller 9.2 m flat-roofed concrete lifting bay (R_inner = 20.5 m)
  //   Stalls 3..14 (Center, Stalls 4–15): 12 curved reinforced-concrete clerestory bays (R_inner = 23.0 m)
  //   Stalls 15..18 (East, Stalls 16–19): 4 wide gabled workshop bays (R_outer = 49.0 m, ridge = 8.6 m)
  const bayCount = 19;
  const startAngle = -Math.PI * 0.03; // East end (Stall 19)
  const endAngle = Math.PI * 1.03;    // West end (Stall 1) => 190.8 deg arc (~10.0 deg / stall)
  const smokeShaftGeo = track(new THREE.CylinderGeometry(0.36, 0.46, 2.9, 10));
  const smokeCapGeo = track(new THREE.ConeGeometry(0.78, 0.55, 10));
  const sleeperSpurGeo = track(new THREE.BoxGeometry(0.28, 0.12, 2.1));

  for (let i = 0; i < bayCount; i++) {
    // i = 0..3 => East Gabled Hall (Stalls 19..16); i = 4..15 => Curved Clerestory; i = 16..18 => West Lifting Bay (Stalls 3..1)
    const isEastGable = i <= 3;
    const isWestLift = i >= 16;
    const a = startAngle + ((i + 0.5) / bayCount) * (endAngle - startAngle);
    const bayGroup = new THREE.Group();
    bayGroup.rotation.y = -a; // Local +X maps to (cos a, 0, sin a) => sin(a) > 0 => SOUTH arc!

    const innerR = isWestLift ? 20.5 : 23.0;
    const outerR = isEastGable ? 49.0 : 46.0;
    const bayDepth = outerR - innerR;
    const midR = (innerR + outerR) * 0.5;
    const eaveH = isWestLift ? 9.2 : isEastGable ? 6.4 : 6.0;
    const innerSpan = Math.max(4.1, innerR * ((endAngle - startAngle) / bayCount) + 0.35);
    const outerSpan = Math.max(7.6, outerR * ((endAngle - startAngle) / bayCount) + 0.45);

    // Roof & Clerestory Volume per 1940 Structural Zone
    if (isWestLift) {
      addBox(bayGroup, bayDepth, 0.65, outerSpan * 0.92, midR, eaveH, 0, mats.pbr.arcadeConcrete);
      addBox(bayGroup, 0.35, 3.2, innerSpan * 0.86, innerR + 0.25, 7.1, 0, mats.windowWarmNight);
      addBox(bayGroup, 0.45, 0.35, innerSpan, innerR + 0.2, 5.4, 0, mats.pbr.arcadeConcrete);
    } else if (isEastGable) {
      addBox(bayGroup, bayDepth, 0.65, outerSpan * 0.96, midR, eaveH, 0, mats.photo.kawaraRoof);
      addBox(bayGroup, bayDepth * 0.7, 1.85, outerSpan * 0.62, midR, eaveH + 1.15, 0, mats.photo.kawaraRoof);
      addBox(bayGroup, 0.35, 1.15, innerSpan * 0.86, innerR + 0.25, 5.55, 0, mats.windowWarmNight);
    } else {
      addBox(bayGroup, bayDepth, 0.55, outerSpan * 0.92, midR, eaveH, 0, mats.pbr.arcadeConcrete);
      // Continuous stepped curved clerestory monitor (R = 29..39 m, Z = 6.0..7.8 m)
      addBox(bayGroup, 10.5, 1.75, outerSpan * 0.78, 34.0, 6.95, 0, mats.pbr.washedTerrazzo);
      addBox(bayGroup, 0.32, 1.1, outerSpan * 0.72, 28.7, 6.85, 0, mats.windowWarmNight);
      addBox(bayGroup, 0.32, 1.1, innerSpan * 0.86, innerR + 0.25, 5.45, 0, mats.windowWarmNight);
    }

    // Outer reinforced-concrete arc wall + industrial multi-pane windows + portal piers
    addBox(bayGroup, 0.95, eaveH, outerSpan, outerR, eaveH * 0.5, 0, mats.pbr.arcadeConcrete);
    addBox(bayGroup, 1.08, eaveH * 0.52, outerSpan * 0.72, outerR, eaveH * 0.56, 0, mats.windowWarmNight);
    addBox(bayGroup, 1.25, eaveH, 0.48, innerR + 0.6, eaveH * 0.5, -innerSpan * 0.48, mats.pbr.arcadeConcrete);
    if (i === bayCount - 1) {
      addBox(bayGroup, bayDepth, eaveH, 0.65, midR, eaveH * 0.5, outerSpan * 0.46, mats.pbr.arcadeConcrete);
      addBox(bayGroup, bayDepth * 0.84, eaveH * 0.68, 0.78, midR, eaveH * 0.54, outerSpan * 0.46, mats.windowWarmNight);
    }
    if (i === 0) {
      addBox(bayGroup, bayDepth, eaveH + 1.2, 0.65, midR, (eaveH + 1.2) * 0.5, -outerSpan * 0.46, mats.pbr.arcadeConcrete);
      addBox(bayGroup, bayDepth * 0.76, eaveH * 0.48, 0.78, midR, eaveH * 0.48, -outerSpan * 0.46, mats.windowWarmNight);
    }

    // Twin mushroom-capped cylindrical chimneys per stall (19 × 2 = 38 chimneys!)
    const roofTopY = isWestLift ? 9.55 : isEastGable ? 8.15 : 7.85;
    for (const rStack of [27.5, 39.5]) {
      const stack = new THREE.Mesh(smokeShaftGeo, mats.pbr.washedTerrazzo);
      stack.position.set(rStack, roofTopY + 1.35, 0);
      bayGroup.add(stack);
      const cap = new THREE.Mesh(smokeCapGeo, mats.darkIron);
      cap.position.set(rStack, roofTopY + 3.05, 0);
      bayGroup.add(cap);
    }

    // Radial 1067 mm twin tracks + wooden sleepers from pit rim into stall
    const trackLen = outerR - pitRadius - 1.5;
    const railSpurGeo = track(new THREE.BoxGeometry(trackLen, 0.14, 0.12));
    const trackMidR = pitRadius + 0.5 + trackLen * 0.5;
    for (const gz of [-0.54, 0.54]) {
      const rMesh = new THREE.Mesh(railSpurGeo, mats.railSteel);
      rMesh.position.set(trackMidR, 0.22, gz);
      bayGroup.add(rMesh);
    }
    for (let sr = pitRadius + 1.4; sr < innerR - 0.5; sr += 1.65) {
      const sl = new THREE.Mesh(sleeperSpurGeo, mats.woodSleeper);
      sl.position.set(sr, 0.14, 0);
      bayGroup.add(sl);
    }

    // Park 4 black 1940 steam locomotives peeking nose-out of Stalls 2, 6, 11, 17 (0 diesels!)
    if (i === 2 || i === 7 || i === 12 || i === 17) {
      const parked = buildRoundhouseSteamLoco(i === 2 || i === 12);
      parked.rotation.y = Math.PI; // Nose facing turntable (-local X)
      parked.position.set(innerR + 7.5, 0.18, 0);
      bayGroup.add(parked);
    }

    roundhouse.add(bayGroup);
  }

  // All-concrete cylindrical Railway Water Tower (給水塔, 5.5 m dia × 16.5 m H) behind Stalls 1–2!
  const waterTowerBody = new THREE.Mesh(
    track(new THREE.CylinderGeometry(2.75, 2.9, 16.5, 18)),
    mats.pbr.arcadeConcrete
  );
  waterTowerBody.position.set(-46, 8.25, 18);
  roundhouse.add(waterTowerBody);
  const waterTowerCap = new THREE.Mesh(
    track(new THREE.ConeGeometry(3.1, 1.85, 18)),
    mats.darkIron
  );
  waterTowerCap.position.set(-46, 17.4, 18);
  roundhouse.add(waterTowerCap);

  // Crew / Sand Servicing Shed + Coal Stage on front apron (verified in 1930 aerial & NTM 1/80 model)
  addBox(roundhouse, 13.5, 3.6, 5.8, 22, 1.8, -22, mats.pbr.arcadeConcrete);
  addBox(roundhouse, 14.2, 0.5, 6.4, 22, 3.85, -22, mats.photo.kawaraRoof);
  addBox(roundhouse, 6.5, 1.8, 4.5, 10, 0.9, -24, mats.darkIron); // Coal stage

  registerLandmark('Taihoku_Roundhouse', roundhouse, 108, 20, 96);

  // =========================================================================
  // 3. AZUMA RYOKAN (吾妻旅館 — Layered Japanese Wooden Inn with Kawara Eaves)
  // =========================================================================
  const azuma = new THREE.Group();
  addBox(azuma, 28, 4.2, 22, 0, 2.1, 0, hinokiWallSet);
  const azumaEave1 = new THREE.Mesh(track(createGabledRoofGeo(25.2, 2.0, 31.0)), mats.photo.kawaraRoof);
  azumaEave1.rotation.y = Math.PI / 2;
  azumaEave1.position.set(0, 4.2, 0);
  azuma.add(azumaEave1);
  addBox(azuma, 23, 3.8, 18, 0, 6.2, 0, hinokiWallSet);
  addBox(azuma, 23.6, 1.4, 18.4, 0, 6.4, 0, mats.windowWarmNight);
  const azumaRoofTop = new THREE.Mesh(track(createGabledRoofGeo(21.4, 3.8, 26.8)), mats.photo.kawaraRoof);
  azumaRoofTop.rotation.y = Math.PI / 2;
  azumaRoofTop.position.set(0, 8.1, 0);
  azuma.add(azumaRoofTop);
  registerLandmark('Azuma_Ryokan', azuma, 32, 13, 26);

  // =========================================================================
  // 4. TAIWAN RAILWAY HOTEL (v2.0 Ground-Up Victorian/German Eclectic Rebuild!)
  // Center is (-140, 182.5), strict parcel clearance x ∈ [-28.8, +21.5], z ∈ [-19.4, +19.0]!
  // =========================================================================
  const hotel = buildTaiwanRailwayHotel20(mats, archTex, track, trackMat);
  registerLandmark('Taiwan_Railway_Hotel', hotel, 56, 19, 40);

  // =========================================================================
  // 5. AKASHICHO GRADED OFFICIAL DORMITORIES (明石町高等官舍＋判任官舍群 — Phase 5.2!)
  // =========================================================================
  const akashi = buildAkashiGradedDormitories(mats, archTex, track);
  registerLandmark('Akashicho_Governor_Residence_Cluster', akashi, 98, 12, 88);

  // =========================================================================
  // 6. OSAKA SHOSEN TAIPEI (v2.0 — 1937 大阪商船臺北支店 NE 45° Corner + Koa-shiki Pagoda Tower!)
  // =========================================================================
  const osaka = buildOsakaShosenDetailed(mats, archTex, track, trackMat);
  registerLandmark('Osaka_Shosen_Taipei', osaka, 32, 26, 24);

  // =========================================================================
  // 7. TAIPEI CITY HALL (臺北市役所 / Executive Yuan — 1940 Defense Olive + Fluted Giant Columns!)
  // =========================================================================
  const cityHall = new THREE.Group();
  cityHall.rotation.y = -TAIHOKU_OBLIQUE_RAD;
  const plinthMat = archTex.washedTerrazzoCrisp;
  const whiteColMat = archTex.rusticatedCreamStone;

  // Rusticated washed-terrazzo 1F plinth wrapping hollow-courtyard U/O complex
  addBox(cityHall, 78, 3.8, 16, 0, 1.9, 22, plinthMat);
  addBox(cityHall, 78, 3.8, 16, 0, 1.9, -22, plinthMat);
  addBox(cityHall, 16, 3.8, 46, -31, 1.9, 0, plinthMat);
  addBox(cityHall, 16, 3.8, 46, 31, 1.9, 0, plinthMat);

  // 2F–3F defense-olive 13-groove scratch-tile recessed wings with open colonnaded verandas (executive_yuan.jpg!)
  addBox(cityHall, 78, 10.0, 12.2, 0, 8.8, 20.1, cityHallWallSet);
  addBox(cityHall, 78, 10.0, 16, 0, 8.8, -22, cityHallWallSet);
  addBox(cityHall, 16, 10.0, 46, -31, 8.8, 0, cityHallWallSet);
  addBox(cityHall, 16, 10.0, 46, 31, 8.8, 0, cityHallWallSet);
  addBox(cityHall, 79.4, 0.85, 17.2, 0, 14.1, 22, whiteColMat);
  addBox(cityHall, 65.2, 0.52, 16.8, 0, 8.6, 22, whiteColMat);

  // Open 2F & 3F cream-columned verandas flanking central entrance block on South facade (+Z)
  for (const side of [-1, 1]) {
    for (let i = 0; i < 4; i++) {
      const cx = side * (14.5 + i * 5.6);
      // 2F & 3F recessed veranda glazing
      addBox(cityHall, 3.6, 3.2, 0.35, cx, 6.2, 26.35, mats.windowDay);
      addBox(cityHall, 3.6, 3.2, 0.35, cx, 11.2, 26.35, mats.windowDay);
      // Outer veranda columns
      const col2 = new THREE.Mesh(track(new THREE.CylinderGeometry(0.32, 0.36, 4.4, 12)), whiteColMat);
      col2.position.set(cx, 6.1, 29.2);
      cityHall.add(col2);
      const col3 = new THREE.Mesh(track(new THREE.CylinderGeometry(0.3, 0.34, 4.4, 12)), whiteColMat);
      col3.position.set(cx, 11.1, 29.2);
      cityHall.add(col3);
    }
    // Veranda stone parapet slabs (aligned flush across all 4 veranda columns)
    addBox(cityHall, 21.6, 0.82, 0.35, side * 21.8, 4.3, 29.3, whiteColMat);
    addBox(cityHall, 21.6, 0.82, 0.35, side * 21.8, 9.3, 29.3, whiteColMat);
  }

  // 4-Story Central Entrance Block (w = 22m, y = 0..17.6m) with Twin Horizontally-Banded Giant Columns!
  addBox(cityHall, 22, 17.6, 9.4, 0, 8.8, 30.2, cityHallWallSet);
  addBox(cityHall, 22.8, 0.85, 10.2, 0, 17.8, 30.2, whiteColMat);
  // 4-Pier rusticated flat porte-cochère (車寄) projecting South
  addBox(cityHall, 18.6, 0.95, 7.2, 0, 5.15, 37.8, plinthMat);
  addBox(cityHall, 19.0, 0.36, 7.6, 0, 5.75, 37.8, whiteColMat);
  for (const px of [-7.6, -2.5, 2.5, 7.6]) {
    addBox(cityHall, 1.38, 4.9, 1.38, px, 2.45, 40.6, plinthMat);
  }
  // Twin horizontally-banded giant fluted columns (雙橫紋巨柱) framing recessed 2F-3F central hall window
  addBox(cityHall, 10.4, 7.2, 0.45, 0, 9.4, 34.95, mats.windowWarmNight);
  for (const gx of [-3.4, 3.4]) {
    addBox(cityHall, 1.48, 6.8, 1.48, gx, 9.0, 35.4, cityHallWallSet);
    // Horizontal fluted grooves (stack of white/olive ribs across giant columns)
    for (let gy = 5.9; gy <= 12.1; gy += 0.55) {
      addBox(cityHall, 1.62, 0.2, 1.62, gx, gy, 35.4, mats.darkIron);
    }
    addBox(cityHall, 1.85, 0.55, 1.85, gx, 12.55, 35.4, whiteColMat);
  }
  // Fluted horizontal entablature beam above giant columns + 3 recessed 4F windows
  addBox(cityHall, 12.4, 1.05, 1.4, 0, 13.25, 35.3, whiteColMat);
  for (const wx of [-3.6, 0, 3.6]) {
    addBox(cityHall, 2.2, 2.2, 0.35, wx, 15.6, 34.98, mats.windowDay);
  }

  // 1938 Era Timber Construction Scaffolding
  const cityHallScaffold = new THREE.Group();
  for (let sx = -36; sx <= 36; sx += 9) {
    addBox(cityHallScaffold, 0.35, 16.5, 0.35, sx, 8.25, 35.6, mats.pbr.hinokiTimber);
    addBox(cityHallScaffold, 0.35, 16.5, 0.35, sx, 8.25, -31.8, mats.pbr.hinokiTimber);
  }
  for (let sy = 3.5; sy <= 14; sy += 3.5) {
    addBox(cityHallScaffold, 76, 0.25, 0.25, 0, sy, 35.6, mats.pbr.hinokiTimber);
  }
  cityHallScaffold.visible = false;
  cityHall.add(cityHallScaffold);

  registerLandmark('Taihoku_City_Hall_1940', cityHall, 82, 19, 78);

  // =========================================================================
  // 8. TAIPEI PREFECTURAL HALL (v2.0 — 1915 臺北州廳 / 監察院 Calibrated Proportions ~25.2m Apex!)
  // =========================================================================
  const prefHall = buildPrefecturalHallDetailed(mats, archTex, track, trackMat);
  registerLandmark('Taihoku_Prefectural_Hall', prefHall, 86, 26, 86);

  // =========================================================================
  // 9. KABAYAMA STATION WAREHOUSE (樺山車站貨物倉庫群)
  // =========================================================================
  const kabayamaWh = new THREE.Group();
  for (let i = 0; i < 3; i++) {
    addBox(kabayamaWh, 42, 6.2, 14, i * 10 - 10, 3.1, i * 19 - 19, tatsunoWallSet);
    const r = new THREE.Mesh(track(createGabledRoofGeo(15.2, 3.4, 43)), mats.photo.kawaraRoof);
    r.rotation.y = Math.PI / 2;
    r.position.set(i * 10 - 10, 6.2, i * 19 - 19);
    kabayamaWh.add(r);
  }
  registerLandmark('Back_Station_District', kabayamaWh, 72, 11, 58);

  // =========================================================================
  // 10. 1920 MITSUI BUSSAN TAIPEI BRANCH (1920 三井總社 — Red-Brick Baroque + Corner Dome!)
  // =========================================================================
  const mitsuiBussan = buildMitsuiBussan1920Detailed(mats, archTex, track, trackMat);
  registerLandmark('Mitsui_Bussan_Building', mitsuiBussan, 36, 24, 32);

  // =========================================================================
  // 11. MITSUI NORTH GATE WAREHOUSE (1914 三井倉庫 — Photo-Stitched Brick + Diamond Emblem!)
  // =========================================================================
  const mitsuiWh = buildMitsuiWarehouseDetailed(mats, archTex, track);
  mitsuiWh.rotation.y = -TAIHOKU_OBLIQUE_RAD;
  registerLandmark('Mitsui_Warehouse', mitsuiWh, 29, 15, 22);

  // =========================================================================
  // 11B. SUPPLEMENTAL 1937–1939 CRITICAL LANDMARKS (Rear Station Wooden Quarter, Ice & Tobacco Factories, 36m Fire Watchtower!)
  // =========================================================================
  const rearStationWooden = buildRearStationWoodenDistrict(mats, archTex, track);
  const rearFactories = buildRearStationIndustrialComplexes(mats, archTex, track);
  const fireWatchtower = buildFireStationWatchtower1938(mats, archTex, track, trackMat);
  for (const extra of [rearStationWooden, rearFactories, fireWatchtower]) {
    extra.traverse((child) => {
      if ((child as THREE.Mesh).isMesh) {
        child.castShadow = true;
        child.receiveShadow = true;
      }
    });
    group.add(extra);
  }

  return {
    group,
    interactables,
    station3rdGen,
    station2ndGen,
    cityHallScaffold,
    roundhouseTurntable,
    railwayHotel: hotel,
    dispose: () => {
      for (const g of geometries) g.dispose();
      for (const m of localMaterials) m.dispose();
    },
  };
}
