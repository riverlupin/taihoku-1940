import * as THREE from 'three';
import type { MaterialLibrary } from './materials';
import type { DedicatedArchiveTextures } from './photoTextureStitcher';
import {
  LANDMARKS,
  PREFECTURAL_ROUNDABOUT,
  TAIHOKU_OBLIQUE_RAD,
  getEastSansendoX,
  getMainRailZ,
  getNorthSansendoZ,
} from './spatialData';
import {
  getRoadCenterXAtZ,
  getRoadCenterZAtX,
  isOBBClearOfCorridors,
} from './roadNetwork';
import {
  createArchedWallGeo,
  createGabledRoofGeo,
} from './archGeometry';
import { buildModularShophouseSystem20 } from './shophouseModular20';
import { buildBotanicalStreetTrees } from './botanicalTrees';
import {
  buildNorthGateDetailed,
  buildRailwayDeptDetailed,
} from './districts/phase2NorthGateRail';
import {
  buildFutaiMansionDetailed,
  buildKangyoBankMayaDetailed,
  buildKikumotoDeptStoreDetailed,
  buildKyomachiRenewalShophouses,
  buildPostOfficeDetailed,
} from './districts/phase3ZhongxiaoPortal';
import { buildStreetDistrict } from './streetDistrictGenerator';
import { SAKAEMACHI_MANIFEST } from './districts/sakaemachiManifest';
import {
  buildGovernorFlankingBuildings,
  buildGovernorGeneralOfficeDetailed,
  buildGovernorMuseumDetailed,
  buildGuestHouseAndGardensDetailed,
  buildTaipeiHospitalDetailed,
  buildTaipeiNewParkDetailed,
} from './districts/phase4CivicSouth';
import {
  buildAirRaid1945Aftermath,
  buildKabayamaFreightStationDetailed,
  buildThreeHeritageCampuses,
  type AirRaidAftermathResult,
} from './districts/phase5EastAndFabric';

export interface OuterLandmarksResult {
  group: THREE.Group;
  interactables: THREE.Object3D[];
  airRaid1945Group: THREE.Group;
  airRaidSmokePlumes: AirRaidAftermathResult['smokePlumes'];
  airRaidDestroyedRefs: THREE.Object3D[];
  setNightIllumination: (nightFactor: number, blackoutFactor: number) => void;
  dispose: () => void;
}

export function buildOuterLandmarksAndUrbanFabric(
  mats: MaterialLibrary,
  archTex: DedicatedArchiveTextures,
  options: { smokePuffScale?: number } = {}
): OuterLandmarksResult {
  const group = new THREE.Group();
  group.name = 'LOD1_LOD2_And_UrbanFabric';
  const interactables: THREE.Object3D[] = [];
  const geometries: THREE.BufferGeometry[] = [];
  const localMaterials: THREE.Material[] = [];
  const localTextures: THREE.Texture[] = [];

  const track = <T extends THREE.BufferGeometry>(g: T): T => {
    geometries.push(g);
    return g;
  };
  const trackMat = <T extends THREE.Material>(m: T): T => {
    localMaterials.push(m);
    return m;
  };
  const trackTex = <T extends THREE.Texture>(t: T): T => {
    localTextures.push(t);
    return t;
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
    obj.userData = { landmarkId: rec.id, verificationSource: rec.verificationSource };

    const proxyMat = new THREE.MeshBasicMaterial({ visible: false });
    localMaterials.push(proxyMat);
    const proxy = new THREE.Mesh(track(new THREE.BoxGeometry(proxyW, proxyH, proxyD)), proxyMat);
    proxy.position.set(0, proxyH / 2, 0);
    proxy.userData = { landmarkId: rec.id, verificationSource: rec.verificationSource };
    obj.add(proxy);
    interactables.push(proxy);

    obj.traverse((child) => {
      if ((child as THREE.Mesh).isMesh && child !== proxy) {
        child.castShadow = rec.lod !== 'LOD2';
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
  ) {
    const m = new THREE.Mesh(track(new THREE.BoxGeometry(w, h, d)), mat);
    m.position.set(x, y, z);
    parent.add(m);
    return m;
  }

  const makeWallTopMats = (wallMat: THREE.Material, topMat: THREE.Material): THREE.Material[] => [
    wallMat,
    wallMat,
    topMat,
    topMat,
    wallMat,
    wallMat,
  ];

  const tatsunoWallSet = makeWallTopMats(mats.photo.tatsunoFacade, mats.pbr.tatsunoBrick);
  const stationWallSet = makeWallTopMats(mats.photo.stationFacade, mats.pbr.washedTerrazzo);
  const hinokiWallSet = makeWallTopMats(mats.photo.hinokiDormWall, mats.pbr.hinokiTimber);

  // =========================================================================
  // LOD1 LANDMARKS (13 Mid-Range Sculpted Heritage Landmarks, 500–1,000 m)
  // =========================================================================

  // 12. Land Bank / Kangyo Bank (1933 日本勸業銀行臺北支店 — Sculpted Maya/Aztec Granite Colonnade matching kangyo_bank.jpg!)
  const kangyo = buildKangyoBankMayaDetailed(mats, archTex, track, trackMat);
  registerLandmark('Land_Bank_Kangyo', kangyo, 38, 20, 30);

  // 13. Taipei Post Office (1930 臺北郵便局 — Pre-War 5-Arch Portico + Beitou 13-Groove Tile!)
  const postOffice = buildPostOfficeDetailed(mats, archTex, track);
  registerLandmark('Taihoku_Post_Office', postOffice, 52, 23, 46);

  // 14. North Gate Cheng-En (1884 臺北府城北門承恩門 — Qilian Stone Arch + Minnan Brick + Swallowtail Xieshan Roof!)
  const northGate = buildNorthGateDetailed(mats, archTex, track, trackMat);
  registerLandmark('North_Gate_ChengEn', northGate, 22, 18, 18);

  // 15. Governor-General Museum (1915 臺灣總督府博物館 — 6 Doric Columns + Pediment + Copper Roman Dome!)
  const museum = buildGovernorMuseumDetailed(mats, track, trackMat);
  registerLandmark('Governor_General_Museum', museum, 68, 28, 36);

  // 16. Railway Dept HQ (1920 臺灣總督府交通局鐵道部廳舍 — Corrected ~102° L-Wings NW of North Gate!)
  const railHQ = buildRailwayDeptDetailed(mats, archTex, track);
  registerLandmark('Railway_Dept_HQ', railHQ, 66, 18, 62);

  // 17. Futai Street Mansion (1910 撫臺街洋樓 — Photo-Stitched Qilian Stone 3-Arch Arcade + 3 Mansard Dormers!)
  const futai = buildFutaiMansionDetailed(mats, archTex, track);
  registerLandmark('Futai_Street_Mansion', futai, 18, 15, 18);

  // 18. Taipei New Park (1908 臺北新公園 — Dense Groves, Archways/Torii, Kodama Statue, Lotus Pond & Amphitheater Bandstand!)
  const newPark = buildTaipeiNewParkDetailed(mats, track, trackMat);
  registerLandmark('Taihoku_New_Park', newPark, 225, 12, 220);

  // 19. NTU Hospital Old Building (1916 臺北醫院 / 臺大醫院舊館 — Fishbone 5-Pair Ward Complex + 38m North Smokestack!)
  const ntuHosp = buildTaipeiHospitalDetailed(mats, archTex, track);
  registerLandmark('NTU_Hospital_Old', ntuHosp, 110, 38, 145);

  // 20. Kikumoto Department Store (1932 菊元百貨店「七重天」 — 榮町通 × 京町通西北角)
  const kikumoto = buildKikumotoDeptStoreDetailed(mats, archTex, track, trackMat, trackTex);
  registerLandmark('Kikumoto_Dept_Store', kikumoto, 26, 35, 24);

  // 21. Taipei Broadcasting Bureau (1931 臺北放送局 — Classical 2-Story Ochre/Stucco Hall + Twin 44m Latticed Radio Towers!)
  const broadcast = new THREE.Group();
  addBox(broadcast, 28, 9.2, 18, 0, 4.6, 0, makeWallTopMats(archTex.osakaOchreTile, mats.photo.kawaraRoof));
  addBox(broadcast, 28.8, 0.75, 18.8, 0, 9.4, 0, mats.pbr.whiteStoneBand);
  addBox(broadcast, 11, 5.2, 4.8, 0, 2.6, 10.6, mats.pbr.whiteStoneBand);
  for (let wx = -10; wx <= 10; wx += 4.0) {
    addBox(broadcast, 2.0, 2.6, 18.4, wx, 6.4, 0, mats.windowWarmNight);
  }
  const bRoof = new THREE.Mesh(track(createGabledRoofGeo(19.6, 3.4, 29.2)), mats.photo.kawaraRoof);
  bRoof.rotation.y = Math.PI / 2;
  bRoof.position.set(0, 9.7, 0);
  broadcast.add(bRoof);
  for (const mx of [-17, 17]) {
    const mast = new THREE.Mesh(track(new THREE.CylinderGeometry(0.18, 0.85, 44, 6)), mats.darkIron);
    mast.position.set(mx, 22, -13);
    broadcast.add(mast);
    for (const ty of [14, 26, 38]) {
      addBox(broadcast, 2.4 - ty * 0.03, 0.2, 2.4 - ty * 0.03, mx, ty, -13, mats.darkIron);
    }
  }
  registerLandmark('Taihoku_Broadcasting_Station', broadcast, 38, 44, 28);

  // 22. Taipei Public Hall (臺北公會堂 / Zhongshan Hall — 1936 Ide Kaoru Rebuild, NO post-war signage!)
  const pubHall = new THREE.Group();
  const pubOlive = archTex.defenseOliveGrooveTile;
  const pubCream = archTex.rusticatedCreamStone;
  const pubTerraMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#9A4A36'),
      roughness: 0.78,
      metalness: 0.04,
    })
  );
  // Main 4-story auditorium mass (50m N-S x 36m E-W, facing East +X onto Yanping S. Rd)
  addBox(pubHall, 36, 1.1, 50, 0, 0.55, 0, mats.pbr.andesiteStone);
  addBox(pubHall, 36, 15.4, 50, 0, 8.8, 0, makeWallTopMats(pubOlive, mats.pbr.defenseOliveTile));
  // Subtle horizontal stone stringcourses & dual-tone upper ribs
  for (const by of [6.0, 9.6, 13.6]) {
    addBox(pubHall, 36.4, 0.24, 50.4, 0, by, 0, pubCream);
  }
  // Stepped low-pitched gable parapet crown on East elevation (apex y = 18.8m)
  addBox(pubHall, 36.6, 1.4, 34, 0, 17.0, 0, makeWallTopMats(pubOlive, pubTerraMat));
  const gableCap = new THREE.Mesh(track(createGabledRoofGeo(34.6, 2.2, 36.6)), pubOlive);
  gableCap.rotation.y = Math.PI / 2;
  gableCap.position.set(0, 16.6, 0);
  pubHall.add(gableCap);
  // Hollow projecting 3-arch cream-stone porte-cochère facing East (+X) — all 3 arches open into shaded porch!
  addBox(pubHall, 7.8, 0.85, 24.8, 21.8, 5.35, 0, pubCream);
  addBox(pubHall, 7.2, 5.0, 1.1, 21.5, 2.5, -11.65, pubCream);
  addBox(pubHall, 7.2, 5.0, 1.1, 21.5, 2.5, 11.65, pubCream);
  addBox(pubHall, 0.4, 4.6, 20.0, 18.25, 2.3, 0, mats.darkIron);
  const pubPorticoArch = new THREE.Mesh(
    track(createArchedWallGeo(24.4, 5.6, 1.4, 3, 5.2, 2.4)),
    pubCream
  );
  pubPorticoArch.rotation.y = Math.PI / 2;
  pubPorticoArch.position.set(25.0, 0, 0);
  pubHall.add(pubPorticoArch);
  for (const pz of [-7.0, 0, 7.0]) {
    addBox(pubHall, 0.35, 3.6, 3.6, 18.42, 1.9, pz, mats.windowDay);
  }
  addBox(pubHall, 8.2, 0.45, 25.2, 21.8, 5.85, 0, pubCream);
  // Recessed 2F/3F terrace loggia + terracotta tile coping above porte-cochère
  addBox(pubHall, 2.8, 3.4, 21.5, 19.2, 7.6, 0, makeWallTopMats(pubOlive, pubTerraMat));
  addBox(pubHall, 3.2, 0.28, 22.0, 19.2, 9.45, 0, pubTerraMat);
  for (const lz of [-7.6, -2.5, 2.5, 7.6]) {
    addBox(pubHall, 0.35, 2.8, 1.8, 20.65, 7.6, lz, mats.windowDay);
  }
  // 6 Tall Arched Moorish Vertical Windows + 6 Circular Bull's-Eye Oculi above them!
  const oculusRimGeo = track(new THREE.CylinderGeometry(0.9, 0.9, 0.35, 14));
  oculusRimGeo.rotateZ(Math.PI / 2);
  const oculusPaneGeo = track(new THREE.CylinderGeometry(0.62, 0.62, 0.42, 14));
  oculusPaneGeo.rotateZ(Math.PI / 2);
  for (let i = 0; i < 6; i++) {
    const wz = -8.75 + i * 3.5;
    addBox(pubHall, 0.38, 3.7, 1.75, 18.12, 11.4, wz, mats.windowWarmNight);
    addBox(pubHall, 0.44, 0.55, 2.0, 18.14, 13.4, wz, pubCream);
    const oRim = new THREE.Mesh(oculusRimGeo, pubCream);
    oRim.position.set(18.1, 14.8, wz);
    pubHall.add(oRim);
    const oPane = new THREE.Mesh(oculusPaneGeo, mats.windowDay);
    oPane.position.set(18.12, 14.8, wz);
    pubHall.add(oPane);
  }
  // 2 Diamond Lattice Medallions (菱形花磚窗) flanking the 6 tall windows
  for (const dz of [-14.2, 14.2]) {
    const dia = new THREE.Mesh(track(new THREE.BoxGeometry(0.42, 2.6, 2.6)), pubCream);
    dia.rotation.x = Math.PI / 4;
    dia.position.set(18.1, 12.1, dz);
    pubHall.add(dia);
    const diaIn = new THREE.Mesh(track(new THREE.BoxGeometry(0.48, 1.8, 1.8)), mats.darkIron);
    diaIn.rotation.x = Math.PI / 4;
    diaIn.position.set(18.12, 12.1, dz);
    pubHall.add(diaIn);
  }
  // Central flagpole atop gable apex
  const pubMast = new THREE.Mesh(track(new THREE.CylinderGeometry(0.08, 0.14, 5.2, 6)), mats.darkIron);
  pubMast.position.set(16.8, 21.4, 0);
  pubHall.add(pubMast);
  registerLandmark('Taihoku_Public_Hall', pubHall, 52, 24, 52);

  // 23. Taipei Guest House (臺灣總督官邸 / 臺北賓館 — French Baroque + Grand Gate + Fountain + Rear Japanese Pond!)
  const guestHouse = buildGuestHouseAndGardensDetailed(mats, archTex, track, trackMat);
  registerLandmark('Taipei_Guest_House', guestHouse, 98, 20, 92);

  // 24. Kabayama Freight Yard (1937 樺山貨物驛本屋與貨物月台倉庫群)
  const freightYard = buildKabayamaFreightStationDetailed(mats, archTex, track);
  registerLandmark('Kabayama_Freight_Yard', freightYard, 96, 12, 76);

  // =========================================================================
  // LOD2 LANDMARKS (2 Horizon Rim Anchors >1,000 m)
  // =========================================================================
  // 25. Governor-General Office (1919 臺灣總督府 — High-Precision Slender 60m Tower + Pale Copper Roofs!)
  const govOffice = buildGovernorGeneralOfficeDetailed(mats, archTex, track, trackMat);
  registerLandmark('Governor_General_Office_Tower', govOffice, 136, 68, 134);

  // =========================================================================
  // SUPPLEMENTAL HERITAGE DISTRICTS, CAMPUSES, FLANKING BUILDINGS & 1945 AFTERMATH
  // =========================================================================
  const kyomachiHeritage = buildKyomachiRenewalShophouses(mats, archTex, track);
  const sakaemachiDistrict = buildStreetDistrict(SAKAEMACHI_MANIFEST, mats, archTex, track, trackMat);
  const govFlanking = buildGovernorFlankingBuildings(mats, archTex, track, trackMat);
  const threeCampuses = buildThreeHeritageCampuses(mats, archTex, track, trackMat);
  const airRaid1945 = buildAirRaid1945Aftermath(
    mats,
    track,
    trackMat,
    options.smokePuffScale ?? 1.0
  );

  for (const extra of [kyomachiHeritage, sakaemachiDistrict.group, govFlanking.group, threeCampuses]) {
    extra.traverse((child) => {
      if ((child as THREE.Mesh).isMesh) {
        child.castShadow = true;
        child.receiveShadow = true;
      }
    });
    group.add(extra);
  }
  group.add(airRaid1945.group);

  const airRaidDestroyedRefs: THREE.Object3D[] = [
    govFlanking.civilAffairsResidence,
    govFlanking.weightsMeasuresBureau,
    govFlanking.taiwanPowerHQ,
  ];

  // Register clickable 3D bounding hitboxes for all 11 newly constructed heritage buildings so clicking any of them opens its placard & photo comparison!
  const landmarkMap = new Map(LANDMARKS.map((l) => [l.id, l]));
  const invisibleHitMat = trackMat(new THREE.MeshBasicMaterial({ visible: false }));
  const extraClickTargets: Array<[string, number, number, number]> = [
    ['Rear_Station_Wooden_Hall', 60, 12, 26],
    ['Taihoku_Ice_Plant', 74, 30, 44],
    ['Taihoku_Tobacco_Factory', 92, 40, 66],
    ['Kyomachi_Renewal_Shophouses', 20, 14, 84],
    ['Civil_Affairs_Chosokaku', 58, 15, 48],
    ['Weights_Measures_Bureau', 54, 18, 44],
    ['Taiwan_Power_HQ', 58, 22, 56],
    ['Communications_Dept_HQ', 58, 21, 56],
    ['Taipei_2nd_Girls_High', 94, 14, 72],
    ['Saiwaicho_Church', 40, 22, 28],
    ['Taipei_1st_Girls_High', 102, 16, 76],
  ];
  for (const [id, bw, bh, bd] of extraClickTargets) {
    const rec = landmarkMap.get(id);
    if (!rec) continue;
    const hitBox = new THREE.Mesh(track(new THREE.BoxGeometry(bw, bh, bd)), invisibleHitMat);
    hitBox.position.set(rec.x, bh / 2, rec.z);
    hitBox.userData = { landmarkId: id };
    group.add(hitBox);
    interactables.push(hitBox);
  }

  // =========================================================================
  // PROCEDURAL 1940 URBAN FABRIC (PHOTO-TEXTURED, ZERO-GAP, NON-LEGO!)
  // =========================================================================
  let seed = 19400815;
  const rand = () => {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    return seed / 4294967296;
  };
  const dummy = new THREE.Object3D();

  // A. GRADED JAPANESE OFFICIAL DORMITORIES (高等官舍寄棟多層次屋頂＋庭院 vs 判任官舍切妻連棟!)
  interface DormSpec {
    x: number;
    z: number;
    w: number;
    d: number;
    rotY: number;
    isKoto: boolean; // true = 高等官舍 (senior detached multi-tier hipped roof + walled garden)
  }
  const dorms: DormSpec[] = [];
  // North Gate Railway Staff Dormitories (北門鐵道官舍群, strictly between Taipei Station x=-190 and Roundhouse x=140!)
  const dormCols = [-98, -74, -50, -26, -2, 22, 46, 70];
  for (const cx of dormCols) {
    const northLimit = getMainRailZ(cx) + 34;
    const southLimit = getNorthSansendoZ(cx) - 27;
    for (let z = Math.ceil(northLimit); z <= southLimit; z += 13.5) {
      if ((z > 40 && z < 56) || (z > 80 && z < 96)) continue;
      if (Math.hypot(cx - 140, z - 67) < 62) continue; // Clear of Roundhouse (140, 67)
      dorms.push({
        x: cx,
        z,
        w: 14.5 + (rand() - 0.5) * 1.4,
        d: 8.6 + (rand() - 0.5) * 0.8,
        rotY: -TAIHOKU_OBLIQUE_RAD * 0.65,
        isKoto: cx >= -50 && cx <= 0 && z < 44,
      });
    }
  }
  // Back-station Kensei-chō residential rows (strictly clear of Rear Station -216,-104 + Ice Plant -146,-177 + Tobacco Factory 62,-162 + Tamsui Line!)
  for (let x = -445; x <= 210; x += 21) {
    for (let z = -420; z <= -205; z += 16) {
      if (Math.abs(z + 246) < 13 || Math.abs(z + 338) < 14) continue; // 長安西路 & 南京西路
      if (Math.abs(x + 380) < 13 || Math.abs(x + 248) < 13 || Math.abs(x + 46) < 13) continue; // 重慶北路 / 太原路 / 承德路
      if (Math.hypot(x + 146, z + 177) < 56) continue; // Clear of Ice Plant (-146, -177)
      if (Math.hypot(x - 62, z + 162) < 76) continue;  // Clear of Tobacco Factory (62, -162)
      dorms.push({
        x,
        z,
        w: 16.5 + rand() * 2.0,
        d: 10.5 + rand() * 1.6,
        rotY: 0,
        isKoto: false,
      });
    }
  }
  // Onarichō (御成町) Japanese residential grid strictly between Tamsui Line (x=277) and Zhongshan N. Rd!
  for (let z = -620; z <= -215; z += 22) {
    const eastLimit = getEastSansendoX(z) - 34;
    if (Math.abs(z + 246) < 13 || Math.abs(z + 338) < 14) continue;
    for (let x = 304; x <= eastLimit; x += 22) {
      dorms.push({
        x,
        z,
        w: 15.8 + rand() * 1.8,
        d: 10.2 + rand() * 1.4,
        rotY: 0,
        isKoto: (Math.abs(x) + Math.abs(z)) % 4 === 0,
      });
    }
  }
  // Taishō-chō (大正町) & Kabayama-chō (樺山町) graded official dormitory grid strictly EAST of Zhongshan N. Rd!
  for (let z = -480; z <= 220; z += 19) {
    const minX = Math.max(330, getEastSansendoX(z) + 34);
    for (let x = Math.ceil(minX / 24) * 24; x <= 700; x += 24) {
      if (Math.abs(z - getMainRailZ(x)) < 38) continue; // Clear of tilted main railway corridor
      if (Math.abs(z - getNorthSansendoZ(x)) < 34) continue;
      if (Math.hypot(x - 356.0, z - 162.0) < 64) continue; // Clear of Taipei City Hall
      if (Math.hypot(x - 330.0, z - 312.0) < 64) continue; // Clear of Prefectural Hall
      const isKoto = (Math.abs(x) + Math.abs(z)) % 3 === 0 || x > 540;
      dorms.push({
        x,
        z,
        w: isKoto ? 17.2 + rand() * 1.8 : 15.4 + rand() * 1.8,
        d: isKoto ? 11.4 + rand() * 1.2 : 9.4 + rand() * 1.2,
        rotY: -TAIHOKU_OBLIQUE_RAD,
        isKoto,
      });
    }
  }

  // Strict 4-corner OBB road & rail clearance filter across all 4 dormitory quarters (0 rail/road encroachments!)
  const calibratedDorms = dorms.filter((dm) =>
    isOBBClearOfCorridors(dm.x, dm.z, dm.w + 0.5, dm.d + 0.5, dm.rotY, true, 0.45)
  );
  dorms.length = 0;
  dorms.push(...calibratedDorms);

  const unitBox = track(new THREE.BoxGeometry(1, 1, 1));
  const unitGableRoof = track(createGabledRoofGeo(1.06, 0.5, 1.06));
  const unitHipRoof = track(new THREE.CylinderGeometry(0.32, 0.78, 1.0, 4));
  unitHipRoof.rotateY(Math.PI / 4);

  const kotoDorms = dorms.filter((d) => d.isKoto);
  const panninDorms = dorms.filter((d) => !d.isKoto);

  const dormPlinthInst = new THREE.InstancedMesh(unitBox, archTex.dormBrickPlinth, dorms.length);
  const dormWallInst = new THREE.InstancedMesh(unitBox, hinokiWallSet, dorms.length);
  const dormYardInst = new THREE.InstancedMesh(unitBox, mats.parkGrass, Math.max(1, kotoDorms.length));
  const dormHipRoofInst = new THREE.InstancedMesh(unitHipRoof, mats.photo.kawaraRoof, Math.max(1, kotoDorms.length));
  const dormUpperRoofInst = new THREE.InstancedMesh(unitHipRoof, mats.photo.kawaraRoof, Math.max(1, kotoDorms.length));
  const dormGableRoofInst = new THREE.InstancedMesh(unitGableRoof, mats.photo.kawaraRoof, Math.max(1, panninDorms.length));
  const dormRidgeInst = new THREE.InstancedMesh(unitBox, mats.pbr.whiteStoneBand, dorms.length);

  let kIdx = 0;
  let pIdx = 0;
  dorms.forEach((dm, i) => {
    const plinthH = dm.isKoto ? 0.92 : 0.72;
    const h = dm.isKoto ? 3.95 : 3.55;
    dummy.position.set(dm.x, plinthH / 2, dm.z);
    dummy.rotation.set(0, dm.rotY, 0);
    dummy.scale.set(dm.w + 0.35, plinthH, dm.d + 0.35);
    dummy.updateMatrix();
    dormPlinthInst.setMatrixAt(i, dummy.matrix);

    dummy.position.set(dm.x, plinthH + h / 2, dm.z);
    dummy.rotation.set(0, dm.rotY, 0);
    dummy.scale.set(dm.w, h, dm.d);
    dummy.updateMatrix();
    dormWallInst.setMatrixAt(i, dummy.matrix);

    if (dm.isKoto) {
      // Garden courtyard pad + 2-tier layered Yosemune hipped kawara roof for 高等官舍
      dummy.position.set(dm.x, 0.1, dm.z);
      dummy.rotation.set(0, dm.rotY, 0);
      dummy.scale.set(dm.w + 4.8, 0.18, dm.d + 5.2);
      dummy.updateMatrix();
      dormYardInst.setMatrixAt(kIdx, dummy.matrix);

      dummy.position.set(dm.x, plinthH + h + 1.45, dm.z);
      dummy.rotation.set(0, dm.rotY, 0);
      dummy.scale.set(dm.w * 1.15, 2.9, dm.d * 1.18);
      dummy.updateMatrix();
      dormHipRoofInst.setMatrixAt(kIdx, dummy.matrix);

      // Secondary layered upper dormer/parlor hip roof
      dummy.position.set(dm.x, plinthH + h + 3.2, dm.z);
      dummy.rotation.set(0, dm.rotY, 0);
      dummy.scale.set(dm.w * 0.56, 1.5, dm.d * 0.58);
      dummy.updateMatrix();
      dormUpperRoofInst.setMatrixAt(kIdx, dummy.matrix);
      kIdx++;

      dummy.position.set(dm.x, plinthH + h + 3.95, dm.z);
      dummy.rotation.set(0, dm.rotY, 0);
      dummy.scale.set(dm.w * 0.35, 0.24, 0.34);
      dummy.updateMatrix();
      dormRidgeInst.setMatrixAt(i, dummy.matrix);
    } else {
      const roofH = 2.6 + (i % 3) * 0.22;
      dummy.position.set(dm.x, plinthH + h, dm.z);
      dummy.rotation.set(0, dm.rotY + Math.PI / 2, 0);
      dummy.scale.set(dm.d, roofH * 2.0, dm.w);
      dummy.updateMatrix();
      dormGableRoofInst.setMatrixAt(pIdx++, dummy.matrix);

      dummy.position.set(dm.x, plinthH + h + roofH + 0.05, dm.z);
      dummy.rotation.set(0, dm.rotY, 0);
      dummy.scale.set(dm.w * 1.05, 0.24, 0.34);
      dummy.updateMatrix();
      dormRidgeInst.setMatrixAt(i, dummy.matrix);
    }
  });
  dormYardInst.count = kIdx;
  dormHipRoofInst.count = kIdx;
  dormUpperRoofInst.count = kIdx;
  dormGableRoofInst.count = pIdx;

  for (const inst of [
    dormPlinthInst,
    dormWallInst,
    dormYardInst,
    dormHipRoofInst,
    dormUpperRoofInst,
    dormGableRoofInst,
    dormRidgeInst,
  ]) {
    inst.instanceMatrix.needsUpdate = true;
    inst.computeBoundingSphere();
    inst.matrixAutoUpdate = false;
    inst.updateMatrix();
    group.add(inst);
  }

  // B. MODULAR SHOPHOUSE SYSTEM 2.0 (5 district archetypes, narrow plots, signboards, 後落 courtyard infill!)
  const modularShops = buildModularShophouseSystem20(mats, archTex, track);
  group.add(modularShops.group);

  // D. 1937–1939 BOTANICAL SUBTROPICAL STREET TREES (大王椰子, 樟樹, 茄苳, 鳳凰木 at 12m San-sen-dō spacing)
  const cosO = Math.cos(TAIHOKU_OBLIQUE_RAD);
  const sinO = Math.sin(TAIHOKU_OBLIQUE_RAD);
  const botanicalTrees = buildBotanicalStreetTrees();
  group.add(botanicalTrees.group);

  // E. SHARED CITY-WIDE SCULPTED CAST-IRON BOULEVARD STREETLAMPS (San-sen-dō, Ketagalan, Omotemachi & Honmachi)
  // NOTE: Sakaemachi standalone poles REMOVED per R1 photo audit — Sakaemachi uses wall-mounted triple-globe bracket lamps!
  const lampCoords: Array<[number, number, number]> = [];
  for (let x = -530; x <= 620; x += 44) {
    const cz = getNorthSansendoZ(x);
    lampCoords.push([x - sinO * -21.2, cz + cosO * -21.2, -TAIHOKU_OBLIQUE_RAD]);
    lampCoords.push([x - sinO * 21.2, cz + cosO * 21.2, -TAIHOKU_OBLIQUE_RAD]);
  }
  for (let z = -380; z <= 820; z += 56) {
    if (z > 175 && z < 268) continue; // Keep Prefectural Roundabout clear
    if (z > -88 && z < -5) continue;  // Keep railway crossing clear
    const cx = getEastSansendoX(z);
    lampCoords.push([cx - 21.2, z, Math.PI / 2]);
    lampCoords.push([cx + 21.2, z, Math.PI / 2]);
  }
  for (let x = -360; x <= 320; x += 48) {
    lampCoords.push([x, 846.8, 0]);
    lampCoords.push([x, 872.2, 0]);
  }
  for (let z = 135; z <= 495; z += 42) {
    lampCoords.push([getRoadCenterXAtZ('omotemachi', z) - 9.9, z, Math.PI / 2]);
    lampCoords.push([getRoadCenterXAtZ('omotemachi', z + 20) + 9.9, z + 20, Math.PI / 2]);
  }
  for (let z = 140; z <= 560; z += 48) {
    lampCoords.push([getRoadCenterXAtZ('honmachi', z) - 10.0, z, Math.PI / 2]);
    lampCoords.push([getRoadCenterXAtZ('honmachi', z + 24) + 10.0, z + 24, Math.PI / 2]);
  }

  // Sculpted cast-iron boulevard lamp: stepped octagonal pedestal + tapered fluted shaft + curved crossbar + 3 milk-glass globes!
  const pedestalGeo = track(new THREE.CylinderGeometry(0.24, 0.34, 1.05, 8));
  const collarGeo = track(new THREE.CylinderGeometry(0.16, 0.22, 0.36, 8));
  const poleGeo = track(new THREE.CylinderGeometry(0.08, 0.14, 5.7, 8));
  const crossbarGeo = track(new THREE.BoxGeometry(1.18, 0.08, 0.08));
  const globeGeo = track(new THREE.SphereGeometry(0.28, 8, 8));

  const lampPedestals = new THREE.InstancedMesh(pedestalGeo, mats.lampPole, lampCoords.length);
  const lampCollars = new THREE.InstancedMesh(collarGeo, mats.lampPole, lampCoords.length);
  const lampPoles = new THREE.InstancedMesh(poleGeo, mats.lampPole, lampCoords.length);
  const lampArms = new THREE.InstancedMesh(crossbarGeo, mats.lampPole, lampCoords.length);
  const lampGlobes = new THREE.InstancedMesh(globeGeo, mats.lampBulb, lampCoords.length * 3);

  let gIdx = 0;
  lampCoords.forEach(([lx, lz, rotY], i) => {
    dummy.position.set(lx, 0.525, lz);
    dummy.rotation.set(0, rotY, 0);
    dummy.scale.set(1, 1, 1);
    dummy.updateMatrix();
    lampPedestals.setMatrixAt(i, dummy.matrix);

    dummy.position.set(lx, 1.2, lz);
    dummy.updateMatrix();
    lampCollars.setMatrixAt(i, dummy.matrix);

    dummy.position.set(lx, 3.9, lz);
    dummy.updateMatrix();
    lampPoles.setMatrixAt(i, dummy.matrix);

    dummy.position.set(lx, 6.62, lz);
    dummy.updateMatrix();
    lampArms.setMatrixAt(i, dummy.matrix);

    const cR = Math.cos(rotY);
    const sR = Math.sin(rotY);
    const offsets: Array<[number, number]> = [
      [0, 7.05],
      [-0.52, 6.84],
      [0.52, 6.84],
    ];
    for (const [ox, oy] of offsets) {
      dummy.position.set(lx + ox * cR, oy, lz - ox * sR);
      dummy.rotation.set(0, 0, 0);
      dummy.updateMatrix();
      lampGlobes.setMatrixAt(gIdx++, dummy.matrix);
    }
  });
  for (const inst of [lampPedestals, lampCollars, lampPoles, lampArms, lampGlobes]) {
    inst.instanceMatrix.needsUpdate = true;
    inst.computeBoundingSphere();
    inst.matrixAutoUpdate = false;
    inst.updateMatrix();
    group.add(inst);
  }

  // Wooden utility poles & draped overhead telegraph/power wires along Omotemachi curb
  // (Sakaemachi South-side 3-crossarm utility line is now generated accurately inside sakaemachiDistrict!)
  const wireMat = new THREE.LineBasicMaterial({ color: 0x26282b, transparent: true, opacity: 0.65 });
  localMaterials.push(wireMat);
  const utilPoleGeo = track(new THREE.CylinderGeometry(0.12, 0.2, 9.6, 6));
  const utilCrossGeo = track(new THREE.BoxGeometry(1.8, 0.16, 0.16));

  function addPoleLine(points: Array<[number, number]>) {
    for (let i = 0; i < points.length; i++) {
      const [px, pz] = points[i];
      const pole = new THREE.Mesh(utilPoleGeo, mats.pbr.hinokiTimber);
      pole.position.set(px, 4.8, pz);
      pole.matrixAutoUpdate = false;
      pole.updateMatrix();
      group.add(pole);

      const arm = new THREE.Mesh(utilCrossGeo, mats.pbr.hinokiTimber);
      arm.position.set(px, 8.8, pz);
      arm.matrixAutoUpdate = false;
      arm.updateMatrix();
      group.add(arm);

      if (i < points.length - 1) {
        const [nx, nz] = points[i + 1];
        for (const side of [-0.6, 0.6]) {
          const midX = (px + nx) / 2;
          const midZ = (pz + nz) / 2;
          const curve = new THREE.QuadraticBezierCurve3(
            new THREE.Vector3(px + side, 8.8, pz),
            new THREE.Vector3(midX + side, 7.85, midZ),
            new THREE.Vector3(nx + side, 8.8, nz)
          );
          const lGeo = track(new THREE.BufferGeometry().setFromPoints(curve.getPoints(8)));
          group.add(new THREE.Line(lGeo, wireMat));
        }
      }
    }
  }
  addPoleLine([140, 200, 278, 358, 438].map((z) => [getRoadCenterXAtZ('omotemachi', z) - 10.1, z]));

  // Left-Hand Traffic ("左側通行") Street Signs at major junctions
  const signCanvas = document.createElement('canvas');
  signCanvas.width = 64;
  signCanvas.height = 192;
  const sCtx = signCanvas.getContext('2d');
  if (sCtx) {
    sCtx.fillStyle = '#d5cfc4';
    sCtx.fillRect(0, 0, 64, 192);
    sCtx.strokeStyle = '#24272a';
    sCtx.lineWidth = 4;
    sCtx.strokeRect(4, 4, 56, 184);
    sCtx.fillStyle = '#1e2124';
    sCtx.font = 'bold 34px "Noto Serif TC", serif';
    sCtx.textAlign = 'center';
    sCtx.textBaseline = 'middle';
    ['左', '側', '通', '行'].forEach((ch, idx) => {
      sCtx.fillText(ch, 32, 34 + idx * 42);
    });
  }
  const signTex = new THREE.CanvasTexture(signCanvas);
  signTex.colorSpace = THREE.SRGBColorSpace;
  localTextures.push(signTex);
  const signMat = new THREE.MeshStandardMaterial({ map: signTex, roughness: 0.7 });
  localMaterials.push(signMat);

  const signJunctions: Array<[number, number, number]> = [
    [-246, getNorthSansendoZ(-246) - 22, -TAIHOKU_OBLIQUE_RAD],
    [-188, getNorthSansendoZ(-188) + 22, Math.PI / 2],
    [-555, 42, Math.PI / 4],
    [PREFECTURAL_ROUNDABOUT.x - 26, PREFECTURAL_ROUNDABOUT.z - 26, -Math.PI / 4],
    [-515, 600, 0],
  ];
  const signBoardGeo = track(new THREE.BoxGeometry(0.68, 1.95, 0.1));
  const signPostGeo = track(new THREE.CylinderGeometry(0.06, 0.08, 3.5, 6));
  for (const [sx, sz, ry] of signJunctions) {
    const sg = new THREE.Group();
    sg.position.set(sx, 0, sz);
    sg.rotation.y = ry;
    const sp = new THREE.Mesh(signPostGeo, mats.darkIron);
    sp.position.y = 1.75;
    sg.add(sp);
    const sb = new THREE.Mesh(signBoardGeo, signMat);
    sb.position.y = 2.8;
    sg.add(sb);
    sg.matrixAutoUpdate = false;
    sg.updateMatrix();
    group.add(sg);
  }

  return {
    group,
    interactables,
    airRaid1945Group: airRaid1945.group,
    airRaidSmokePlumes: airRaid1945.smokePlumes,
    airRaidDestroyedRefs,
    setNightIllumination: (nightFactor: number, blackoutFactor: number) => {
      sakaemachiDistrict.setNightIllumination(nightFactor, blackoutFactor);
    },
    dispose: () => {
      sakaemachiDistrict.dispose();
      modularShops.dispose();
      botanicalTrees.dispose();
      for (const t of localTextures) t.dispose();
      for (const g of geometries) g.dispose();
      for (const m of localMaterials) m.dispose();
    },
  };
}
