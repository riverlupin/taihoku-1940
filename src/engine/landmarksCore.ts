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
  // 2. TAIPEI ROUNDHOUSE (REPOSITIONED SOUTH OF TRACKS AT (192, 14), OPENING WNW/NNW!)
  // =========================================================================
  const roundhouse = new THREE.Group();
  const pitRadius = 15.5;
  const pitRimGeo = track(new THREE.RingGeometry(pitRadius - 0.8, pitRadius + 1.5, 36));
  pitRimGeo.rotateX(-Math.PI / 2);
  const pitRim = new THREE.Mesh(pitRimGeo, mats.sidewalkStone);
  pitRim.position.y = 0.25;
  roundhouse.add(pitRim);

  const pitFloor = new THREE.Mesh(
    track(new THREE.CylinderGeometry(pitRadius - 0.4, pitRadius - 0.4, 0.16, 32)),
    mats.pbr.asphalt1940
  );
  pitFloor.position.y = 0.08;
  roundhouse.add(pitFloor);

  // Rotating Turntable Bridge + Green Operator Cabin
  const roundhouseTurntable = new THREE.Group();
  roundhouseTurntable.position.y = 0.46;
  addBox(roundhouseTurntable, pitRadius * 1.92, 0.65, 2.8, 0, 0.2, 0, mats.darkIron);
  addBox(roundhouseTurntable, pitRadius * 1.9, 0.9, 0.22, 0, 0.75, 1.45, mats.railSteel);
  addBox(roundhouseTurntable, pitRadius * 1.9, 0.9, 0.22, 0, 0.75, -1.45, mats.railSteel);
  addBox(roundhouseTurntable, 3.5, 2.9, 2.5, -pitRadius * 0.78, 1.95, 1.8, mats.pbr.busGreen);
  addBox(roundhouseTurntable, 3.9, 0.45, 2.9, -pitRadius * 0.78, 3.5, 1.8, mats.photo.kawaraRoof);
  roundhouse.add(roundhouseTurntable);

  // 13 Radial Locomotive Bays wrapping around SE/S/SW arc (+Z), OPEN WNW/NNW toward the twin lead tracks!
  // Verified against map_1945_taihoku.jpg & roundhouse_model.jpg!
  const bayCount = 13;
  const startAngle = Math.PI * 0.02;
  const endAngle = Math.PI * 0.90;
  const innerR = 26.0;
  const bayDepth = 23.0;
  const outerR = innerR + bayDepth;
  const smokeGeo = track(new THREE.CylinderGeometry(0.5, 0.64, 4.6, 10));
  const smokeCapGeo = track(new THREE.ConeGeometry(0.96, 0.65, 10));
  const railSpurGeo = track(new THREE.BoxGeometry(bayDepth + 12, 0.16, 0.14));

  for (let i = 0; i < bayCount; i++) {
    const a = startAngle + ((i + 0.5) / bayCount) * (endAngle - startAngle);
    const bayGroup = new THREE.Group();
    bayGroup.rotation.y = -a; // Maps local +X to (cos a, 0, sin a) => sin(a) > 0 => SOUTH arc!

    const midR = (innerR + outerR) / 2;
    // Stepped clerestory bay roof with kawara tile texture
    addBox(bayGroup, bayDepth, 0.75, 7.6, midR, 7.6, 0, mats.photo.kawaraRoof);
    addBox(bayGroup, bayDepth * 0.55, 1.35, 6.2, midR - 1.5, 8.5, 0, mats.pbr.washedTerrazzo);
    addBox(bayGroup, 0.35, 1.5, 6.2, innerR + 0.3, 6.4, 0, mats.windowWarmNight);
    // Outer masonry back wall (photo-textured brick/concrete)
    addBox(bayGroup, 1.1, 7.8, 8.9, outerR, 3.9, 0, mats.photo.stationFacade);
    // Partition brick piers
    addBox(bayGroup, 1.5, 7.4, 0.75, innerR + 0.75, 3.7, -3.75, mats.pbr.tatsunoBrick);

    // Tall metallic smoke-jack exhaust stack on roof
    const stack = new THREE.Mesh(smokeGeo, mats.pbr.arcadeConcrete);
    stack.position.set(innerR + 7.5, 10.2, 0);
    bayGroup.add(stack);
    const cap = new THREE.Mesh(smokeCapGeo, mats.darkIron);
    cap.position.set(innerR + 7.5, 12.75, 0);
    bayGroup.add(cap);

    // Radial twin tracks from pit into bay
    const r1 = new THREE.Mesh(railSpurGeo, mats.railSteel);
    r1.position.set(pitRadius + bayDepth * 0.45, 0.22, -0.54);
    bayGroup.add(r1);
    const r2 = new THREE.Mesh(railSpurGeo, mats.railSteel);
    r2.position.set(pitRadius + bayDepth * 0.45, 0.22, 0.54);
    bayGroup.add(r2);

    roundhouse.add(bayGroup);
  }

  // Iconic tall cylindrical brick Railway Water Tower (給水塔 — clearly visible in 1930 aerial photo!)
  const waterTowerBase = new THREE.Mesh(
    track(new THREE.CylinderGeometry(4.2, 4.8, 12.0, 16)),
    mats.pbr.tatsunoBrick
  );
  waterTowerBase.position.set(-28, 6.0, 26);
  roundhouse.add(waterTowerBase);
  const waterTowerTank = new THREE.Mesh(
    track(new THREE.CylinderGeometry(4.8, 4.6, 5.2, 16)),
    mats.pbr.washedTerrazzo
  );
  waterTowerTank.position.set(-28, 14.6, 26);
  roundhouse.add(waterTowerTank);
  const waterTowerRoof = new THREE.Mesh(
    track(new THREE.ConeGeometry(5.2, 2.8, 16)),
    mats.photo.kawaraRoof
  );
  waterTowerRoof.position.set(-28, 18.6, 26);
  roundhouse.add(waterTowerRoof);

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
