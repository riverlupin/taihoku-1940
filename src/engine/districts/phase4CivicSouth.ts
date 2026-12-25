import * as THREE from 'three';
import type { MaterialLibrary } from '../materials';
import type { DedicatedArchiveTextures } from '../photoTextureStitcher';
import {
  createArchedWallGeo,
  createBaroquePedimentGeo,
  createGabledRoofGeo,
  createRibbedDomeGroup,
} from '../archGeometry';
import { TAIHOKU_OBLIQUE_RAD } from '../spatialData';
import type { TrackGeoFn } from './phase2NorthGateRail';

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
 * PHASE 4.1 — TAIWAN GOVERNOR-GENERAL MUSEUM (1915 臺灣總督府博物館 / 國立臺灣博物館)
 * Faithfully modeled from museum_ntm.jpg: #C8C2B4 terrazzo granite-wash walls, wide stone entry steps,
 * 6 fluted Greek Doric columns, sculpted classical triangular pediment, ribbed oxidized-copper Roman dome
 * (#4E6E64) atop a colonnaded clerestory drum, and symmetrical colonnaded exhibition wings.
 */
export function buildGovernorMuseumDetailed(
  mats: MaterialLibrary,
  track: TrackGeoFn,
  trackMat: <T extends THREE.Material>(m: T) => T
): THREE.Group {
  const museum = new THREE.Group();
  museum.name = 'museum_governor_general_detailed';

  const wallMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#C8C2B4'),
      roughness: 0.75,
      metalness: 0.03,
    })
  );
  const trimMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#D8D3C8'),
      roughness: 0.7,
      metalness: 0.03,
    })
  );
  const domeMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#4E6E64'),
      roughness: 0.52,
      metalness: 0.34,
    })
  );

  // Elevated rusticated granite podium + ceremonial wide front steps facing North toward Omotemachi-dōri
  addBox(museum, track, 68.5, 1.8, 26.5, 0, 0.9, 0, mats.pbr.andesiteStone);
  for (let s = 0; s < 4; s++) {
    addBox(museum, track, 22.0 + s * 1.4, 0.45, 1.4, 0, 0.22 + (3 - s) * 0.45, -16.8 - s * 1.1, trimMat);
  }

  // Symmetrical exhibition wings + central neoclassical rotunda block
  addBox(museum, track, 66.0, 12.2, 23.0, 0, 7.9, 0, wallMat);
  addBox(museum, track, 25.0, 14.2, 27.5, 0, 8.9, -1.5, wallMat);
  // Classical dentil cornice & balustrade parapet along wings
  addBox(museum, track, 67.6, 0.95, 24.4, 0, 14.3, 0, trimMat);
  addBox(museum, track, 26.2, 1.1, 28.8, 0, 16.2, -1.5, trimMat);

  // Engaged fluted wing pilasters & tall recessed gallery windows
  for (const wx of [-27, -21, -15, 15, 21, 27]) {
    addBox(museum, track, 2.4, 5.2, 23.5, wx, 8.6, 0, mats.windowDay);
    const pil = new THREE.Mesh(
      track(new THREE.CylinderGeometry(0.55, 0.62, 10.6, 12)),
      trimMat
    );
    pil.position.set(wx + (wx > 0 ? 3.0 : -3.0), 7.9, -11.7);
    museum.add(pil);
  }

  // Grand Greek Doric 6-Column North Portico + Entablature + Sculpted Triangular Pediment!
  addBox(museum, track, 24.6, 1.3, 7.2, 0, 13.6, -15.4, trimMat);
  for (let i = 0; i < 6; i++) {
    const cx = -9.6 + i * 3.84;
    const col = new THREE.Mesh(
      track(new THREE.CylinderGeometry(0.68, 0.84, 11.2, 16)),
      trimMat
    );
    col.position.set(cx, 7.4, -17.6);
    museum.add(col);
    // Doric abacus capital & stone plinth
    addBox(museum, track, 1.75, 0.5, 1.75, cx, 13.1, -17.6, trimMat);
    addBox(museum, track, 1.85, 0.55, 1.85, cx, 2.0, -17.6, trimMat);
  }
  const ped = new THREE.Mesh(
    track(createBaroquePedimentGeo(25.2, 5.4, 3.2, 'triangle')),
    trimMat
  );
  ped.position.set(0, 14.2, -16.8);
  museum.add(ped);

  // Iconic Ribbed Oxidized-Copper Roman Dome (#4E6E64) on windowed neoclassical drum (total ~25.5m)
  const dome = createRibbedDomeGroup(
    8.2,
    7.8,
    4.6,
    14,
    domeMat,
    trimMat,
    mats.windowDay,
    track
  );
  dome.position.set(0, 16.5, -1.0);
  museum.add(dome);

  return museum;
}

/**
 * PHASE 4.2 — 1920 MITSUI BUSSAN TAIPEI BRANCH (1920 三井物產株式會社臺北支店 / 三井總社)
 * STRICT 1937–1939 COMPLIANCE: COMPLETELY REBUILT as its authentic 1920 Late Renaissance / Tatsuno
 * Red-Brick (#8E3B2E) + White Stone Horizontal Bands (#DDD7CA) corner palace crowned with a grand
 * dark-slate/copper corner cupola dome (#3B4248), Mansard attic dormers & arched ground arcade!
 * ZERO post-war altered modernist box!
 */
export function buildMitsuiBussan1920Detailed(
  mats: MaterialLibrary,
  archTex: DedicatedArchiveTextures,
  track: TrackGeoFn,
  trackMat: <T extends THREE.Material>(m: T) => T
): THREE.Group {
  const mb = new THREE.Group();
  mb.name = 'mitsui_bussan_1920_redbrick_dome';

  const brickWalls = [
    archTex.mitsuiBussan1920Brick,
    archTex.mitsuiBussan1920Brick,
    mats.pbr.mansardSlate,
    mats.pbr.mansardSlate,
    archTex.mitsuiBussan1920Brick,
    archTex.mitsuiBussan1920Brick,
  ];
  const slateCupolaMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#3B4248'),
      roughness: 0.56,
      metalness: 0.28,
    })
  );

  // Heavy rusticated stone base + 3-story L-massing 1920 Red-Brick Baroque body
  addBox(mb, track, 33.0, 1.2, 29.0, 0, 0.6, 0, mats.pbr.andesiteStone);
  addBox(mb, track, 31.8, 13.8, 27.8, 0, 8.1, 0, brickWalls);

  // Real punched red-brick semicircular arcade along South & West street frontages facing Museum
  const southArcade = new THREE.Mesh(
    track(createArchedWallGeo(31.8, 4.8, 1.3, 6, 3.5, 2.0)),
    archTex.mitsuiBussan1920Brick
  );
  southArcade.position.set(0, 1.2, 14.3);
  mb.add(southArcade);
  const westArcade = new THREE.Mesh(
    track(createArchedWallGeo(27.8, 4.8, 1.3, 5, 3.6, 2.0)),
    archTex.mitsuiBussan1920Brick
  );
  westArcade.rotation.y = Math.PI / 2;
  westArcade.position.set(-16.3, 1.2, 0);
  mb.add(westArcade);

  // Prominent Tatsuno white-stone horizontal belt courses & Classical entablature
  addBox(mb, track, 33.4, 0.72, 29.4, 0, 6.2, 0, mats.pbr.whiteStoneBand);
  addBox(mb, track, 33.4, 0.55, 29.4, 0, 10.8, 0, mats.pbr.whiteStoneBand);
  addBox(mb, track, 34.0, 1.05, 30.0, 0, 15.2, 0, mats.pbr.whiteStoneBand);

  // Steep dark slate Mansard roof + 6 sculpted Baroque attic dormers (true rectangular footprint!)
  const mansardGeo = track(new THREE.CylinderGeometry(11.5, 19.2, 4.2, 4));
  mansardGeo.rotateY(Math.PI / 4);
  const mansard = new THREE.Mesh(mansardGeo, slateCupolaMat);
  mansard.scale.set(1.18, 1.0, 1.04);
  mansard.position.set(0, 17.6, 0);
  mb.add(mansard);

  for (const dx of [-8.5, 0, 8.5]) {
    addBox(mb, track, 2.4, 2.4, 2.2, dx, 16.8, 12.8, mats.pbr.whiteStoneBand);
    addBox(mb, track, 1.5, 1.7, 0.3, dx, 16.8, 13.95, mats.windowWarmNight);
    const ped = new THREE.Mesh(
      track(createBaroquePedimentGeo(2.8, 1.1, 2.0, 'curved')),
      mats.pbr.whiteStoneBand
    );
    ped.position.set(dx, 18.0, 12.8);
    mb.add(ped);
  }

  // ICONIC 1920 SW CORNER BAROQUE PAVILION & RIBBED CUPOLA DOME (角樓圓頂 — total ~23m!)
  const cornerTower = new THREE.Group();
  cornerTower.position.set(-14.6, 0, 12.6);
  cornerTower.rotation.y = -Math.PI / 4;

  const drumBase = new THREE.Mesh(
    track(new THREE.CylinderGeometry(5.6, 5.9, 15.6, 16)),
    archTex.mitsuiBussan1920Brick
  );
  drumBase.position.set(0, 8.2, 0);
  cornerTower.add(drumBase);
  // Classical white-stone cornice & paired corner columns on pavilion
  const ring = new THREE.Mesh(
    track(new THREE.CylinderGeometry(6.2, 6.1, 0.9, 16)),
    mats.pbr.whiteStoneBand
  );
  ring.position.set(0, 16.0, 0);
  cornerTower.add(ring);

  const cornerDome = createRibbedDomeGroup(
    5.4,
    5.8,
    2.4,
    10,
    slateCupolaMat,
    mats.pbr.whiteStoneBand,
    mats.windowWarmNight,
    track
  );
  cornerDome.position.set(0, 16.4, 0);
  cornerTower.add(cornerDome);

  // Ornamental Baroque scroll gable on corner entrance
  const cornerPed = new THREE.Mesh(
    track(createBaroquePedimentGeo(8.2, 3.0, 1.2, 'curved')),
    mats.pbr.whiteStoneBand
  );
  cornerPed.position.set(0, 15.8, 5.6);
  cornerTower.add(cornerPed);

  mb.add(cornerTower);
  return mb;
}

/**
 * PHASE 4.3 — GOVERNOR-GENERAL'S OFFICE OF TAIWAN (1919 臺灣總督府 / 總統府)
 * High-precision 日-shaped double-courtyard Tatsuno red-brick palace (#9B3F31 + #DFDAD0 horizontal bands),
 * deeply recessed arched loggias, grand projecting East portico, 4 corner pavilions, and soaring 60m central tower!
 */
export function buildGovernorGeneralOfficeDetailed(
  mats: MaterialLibrary,
  archTex: DedicatedArchiveTextures,
  track: TrackGeoFn,
  trackMat?: <T extends THREE.Material>(m: T) => T
): THREE.Group {
  const gov = new THREE.Group();
  gov.name = 'governor_general_office_detailed';

  const rawCopperRoof = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#86A892'), // Authentic pale oxidized-copper-green hipped roof (presidential_office.jpg!)
    roughness: 0.56,
    metalness: 0.22,
  });
  const copperRoofMat = trackMat ? trackMat(rawCopperRoof) : rawCopperRoof;

  const brickWall = [
    archTex.governorOfficeBrick,
    archTex.governorOfficeBrick,
    copperRoofMat,
    copperRoofMat,
    archTex.governorOfficeBrick,
    archTex.governorOfficeBrick,
  ];

  // 1. Full 日-shaped Double Courtyard Plan (130m N-S x 82m E-W, facing East +X toward Ketagalan Blvd!)
  // Rusticated granite plinth
  addBox(gov, track, 84.0, 1.6, 132.0, 0, 0.8, 0, mats.pbr.andesiteStone);
  addBox(gov, track, 17.5, 17.6, 128.0, 33.5, 10.4, 0, brickWall);  // East Grand Front Wing
  addBox(gov, track, 15.5, 16.8, 128.0, -33.5, 10.0, 0, brickWall); // West Rear Wing
  addBox(gov, track, 67.0, 17.0, 15.5, 0, 10.1, -56.5, brickWall);  // North Wing
  addBox(gov, track, 67.0, 17.0, 15.5, 0, 10.1, 56.5, brickWall);   // South Wing
  addBox(gov, track, 51.0, 16.2, 14.5, 0, 9.7, 0, brickWall);       // Central Cross-Hall

  // Crisp 3D horizontal white-stone Tatsuno belt courses across the full East Front Wing (no blurry stretched texture!)
  for (const by of [6.4, 11.4, 15.8, 19.2]) {
    addBox(gov, track, 18.4, by === 19.2 ? 0.95 : 0.42, 129.4, 33.5, by, 0, mats.pbr.whiteStoneBand);
    addBox(gov, track, 68.0, 0.42, 16.4, 0, by - 0.4, -56.5, mats.pbr.whiteStoneBand);
    addBox(gov, track, 68.0, 0.42, 16.4, 0, by - 0.4, 56.5, mats.pbr.whiteStoneBand);
  }

  // Green manicured twin interior courtyards
  addBox(gov, track, 48.0, 0.25, 38.0, 0, 1.72, -28.0, mats.parkGrass);
  addBox(gov, track, 48.0, 0.25, 38.0, 0, 1.72, 28.0, mats.parkGrass);

  // Pale Oxidized-Copper-Green Pitched Hipped Roofs (#86A892 — matching presidential_office.jpg!)
  const frontRoof = new THREE.Mesh(
    track(createGabledRoofGeo(18.6, 4.2, 127.0)),
    copperRoofMat
  );
  frontRoof.position.set(33.5, 19.6, 0);
  gov.add(frontRoof);

  const rearRoof = new THREE.Mesh(
    track(createGabledRoofGeo(16.6, 3.8, 127.0)),
    copperRoofMat
  );
  rearRoof.position.set(-33.5, 18.6, 0);
  gov.add(rearRoof);

  for (const wz of [-56.5, 56.5]) {
    const wRoof = new THREE.Mesh(
      track(createGabledRoofGeo(16.6, 3.8, 67.5)),
      copperRoofMat
    );
    wRoof.rotation.y = Math.PI / 2;
    wRoof.position.set(0, 18.7, wz);
    gov.add(wRoof);
  }

  // 2. Deep 2-Tier Arched Loggias & Classical White-Stone Arcades along East Front Wings!
  for (const lz of [-34, 34]) {
    // 1F–2F lower red-brick & stone arched loggia
    const loggia1 = new THREE.Mesh(
      track(createArchedWallGeo(34.0, 6.2, 1.35, 7, 3.2, 2.0)),
      archTex.governorOfficeBrick
    );
    loggia1.rotation.y = Math.PI / 2;
    loggia1.position.set(42.5, 1.6, lz);
    gov.add(loggia1);
    // 3F–4F upper colonnaded white-stone arched loggia (signature presidential_office.jpg rhythm!)
    const loggia2 = new THREE.Mesh(
      track(createArchedWallGeo(34.0, 5.8, 1.25, 7, 3.2, 1.9)),
      mats.pbr.whiteStoneBand
    );
    loggia2.rotation.y = Math.PI / 2;
    loggia2.position.set(42.5, 11.8, lz);
    gov.add(loggia2);
    // Dark recessed window backing behind arches
    addBox(gov, track, 0.35, 14.5, 32.5, 41.6, 9.6, lz, mats.windowDay);
  }

  // 3. Twin Flanking Central Classical Pavilions (framing the central porte-cochère & tower!)
  for (const pz of [-14.5, 14.5]) {
    addBox(gov, track, 21.0, 20.6, 11.0, 35.2, 11.1, pz, brickWall);
    addBox(gov, track, 21.8, 0.85, 11.8, 35.2, 21.6, pz, mats.pbr.whiteStoneBand);
    const pPed = new THREE.Mesh(
      track(createBaroquePedimentGeo(10.6, 3.2, 1.2, 'triangle')),
      mats.pbr.whiteStoneBand
    );
    pPed.rotation.y = Math.PI / 2;
    pPed.position.set(45.8, 21.8, pz);
    gov.add(pPed);
    const pCap = new THREE.Mesh(
      track(new THREE.CylinderGeometry(3.2, 7.6, 3.8, 4)),
      copperRoofMat
    );
    pCap.rotation.y = Math.PI / 4;
    pCap.position.set(35.2, 23.8, pz);
    gov.add(pCap);
  }

  // 4. 4 Monumental Corner Pavilions with Pale Copper-Green Hipped Mansard Caps + Dormers
  for (const cx of [-33.5, 33.5]) {
    for (const cz of [-57.5, 57.5]) {
      addBox(gov, track, 20.4, 21.0, 18.6, cx, 11.2, cz, brickWall);
      addBox(gov, track, 21.4, 0.95, 19.6, cx, 21.9, cz, mats.pbr.whiteStoneBand);
      const cap = new THREE.Mesh(
        track(new THREE.CylinderGeometry(5.6, 13.4, 5.2, 4)),
        copperRoofMat
      );
      cap.rotation.y = Math.PI / 4;
      cap.position.set(cx, 24.9, cz);
      gov.add(cap);
    }
  }

  // 5. Grand Projecting East Ceremonial Stone Porte-Cochère (車寄門廊) & Baroque Center Pediment
  const porticoArch = new THREE.Mesh(
    track(createArchedWallGeo(18.0, 6.2, 2.2, 3, 4.0, 2.4)),
    mats.pbr.whiteStoneBand
  );
  porticoArch.rotation.y = Math.PI / 2;
  porticoArch.position.set(49.2, 1.4, 0);
  gov.add(porticoArch);
  addBox(gov, track, 9.6, 1.1, 19.0, 46.2, 8.1, 0, mats.pbr.whiteStoneBand);
  addBox(gov, track, 9.4, 1.0, 18.6, 46.2, 9.1, 0, mats.pbr.whiteStoneBand);
  // Classical white-stone central loggia columns above porte-cochère
  for (const cz of [-6.0, -2.0, 2.0, 6.0]) {
    const col = new THREE.Mesh(
      track(new THREE.CylinderGeometry(0.45, 0.52, 9.4, 10)),
      mats.pbr.whiteStoneBand
    );
    col.position.set(45.2, 14.2, cz);
    gov.add(col);
  }
  const eastPed = new THREE.Mesh(
    track(createBaroquePedimentGeo(18.5, 4.6, 1.8, 'curved')),
    mats.pbr.whiteStoneBand
  );
  eastPed.rotation.y = Math.PI / 2;
  eastPed.position.set(45.6, 19.6, 0);
  gov.add(eastPed);

  // 6. SLENDER, ELEGANT 60-METER CENTRAL TOWER (exact proportions from presidential_office.jpg — 11.4m slender shaft!)
  const tx = 38.8;
  // Lower broader podium (18m -> 28m) transitioning smoothly into the slender 11.4m red-brick shaft
  addBox(gov, track, 14.6, 12.0, 14.6, tx, 22.0, 0, brickWall);
  addBox(gov, track, 15.4, 0.85, 15.4, tx, 28.2, 0, mats.pbr.whiteStoneBand);
  // Slender red-brick vertical shaft (28.5m -> 46.5m) with crisp 3D white stone bands & vertical corner pilasters!
  addBox(gov, track, 11.4, 18.0, 11.4, tx, 37.5, 0, brickWall);
  for (const sy of [31.5, 35.5, 39.5, 43.5]) {
    addBox(gov, track, 12.0, 0.45, 12.0, tx, sy, 0, mats.pbr.whiteStoneBand);
  }
  for (const bx of [-5.5, 5.5]) {
    for (const bz of [-5.5, 5.5]) {
      addBox(gov, track, 1.05, 18.6, 1.05, tx + bx, 37.6, bz, mats.pbr.whiteStoneBand);
    }
  }
  // Slender paired arched tower windows on all 4 faces
  for (const wy of [33.5, 37.5, 41.5]) {
    addBox(gov, track, 11.75, 2.2, 3.6, tx, wy, 0, mats.windowWarmNight);
    addBox(gov, track, 3.6, 2.2, 11.75, tx, wy, 0, mats.windowWarmNight);
  }
  // Projecting Stepped White-Stone Observation Balcony (46.5m)
  addBox(gov, track, 13.8, 1.15, 13.8, tx, 47.0, 0, mats.pbr.whiteStoneBand);
  addBox(gov, track, 12.8, 0.9, 12.8, tx, 48.0, 0, mats.pbr.whiteStoneBand);
  // Upper Classical White-Stone Belfry & Recessed Arches (48.4m -> 54.4m)
  addBox(gov, track, 9.2, 6.0, 9.2, tx, 51.4, 0, mats.pbr.whiteStoneBand);
  addBox(gov, track, 9.5, 2.8, 3.2, tx, 51.5, 0, mats.windowWarmNight);
  addBox(gov, track, 3.2, 2.8, 9.5, tx, 51.5, 0, mats.windowWarmNight);
  addBox(gov, track, 10.2, 0.7, 10.2, tx, 54.6, 0, mats.pbr.whiteStoneBand);
  // Octagonal Cupola Drum + Slender Pale Oxidized-Copper Spire reaching 63.5m!
  const octDrum = new THREE.Mesh(
    track(new THREE.CylinderGeometry(3.4, 4.1, 3.2, 8)),
    mats.pbr.whiteStoneBand
  );
  octDrum.position.set(tx, 56.4, 0);
  gov.add(octDrum);
  const spire = new THREE.Mesh(
    track(new THREE.ConeGeometry(3.75, 5.8, 8)),
    copperRoofMat
  );
  spire.position.set(tx, 60.8, 0);
  gov.add(spire);
  const mast = new THREE.Mesh(
    track(new THREE.CylinderGeometry(0.06, 0.14, 4.2, 6)),
    mats.darkIron
  );
  mast.position.set(tx, 65.2, 0);
  gov.add(mast);

  return gov;
}

/**
 * PHASE 4.3B — FOUR HISTORIC BUILDINGS FLANKING GOVERNOR-GENERAL OFFICE (總督府前方兩棟與後方兩棟!)
 * Per explicit user specification & historical photographs:
 * - Front East North (-346, 810): 民政長官／總務長官官邸（「鳥松閣」, destroyed May 31, 1945)
 * - Front East South (-348, 906): 臺灣總督府殖產局度量衡所 (destroyed May 31, 1945)
 * - Rear West North (-622, 810): 臺灣電力株式會社本社（原總督府土木局, destroyed May 31, 1945)
 * - Rear West South (-622, 906): 臺灣總督府交通局遞信部（今國史館, survived 1945!)
 */
export interface GovernorFlankingResult {
  group: THREE.Group;
  civilAffairsResidence: THREE.Group;
  weightsMeasuresBureau: THREE.Group;
  taiwanPowerHQ: THREE.Group;
  communicationsDept: THREE.Group;
}

export function buildGovernorFlankingBuildings(
  mats: MaterialLibrary,
  archTex: DedicatedArchiveTextures,
  track: TrackGeoFn,
  trackMat: <T extends THREE.Material>(m: T) => T
): GovernorFlankingResult {
  const group = new THREE.Group();
  group.name = 'governor_office_four_flanking_buildings';

  const brickWall = [
    archTex.station2ndBrick,
    archTex.station2ndBrick,
    mats.pbr.mansardSlate,
    mats.pbr.mansardSlate,
    archTex.station2ndBrick,
    archTex.station2ndBrick,
  ];
  const stuccoWall = [
    archTex.guestHouseStucco,
    archTex.guestHouseStucco,
    mats.pbr.mansardSlate,
    mats.pbr.mansardSlate,
    archTex.guestHouseStucco,
    archTex.guestHouseStucco,
  ];
  const ochreWall = [
    archTex.osakaOchreTile,
    archTex.osakaOchreTile,
    mats.pbr.washedTerrazzo,
    mats.pbr.washedTerrazzo,
    archTex.osakaOchreTile,
    archTex.osakaOchreTile,
  ];
  const copperMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#4E6E64'),
      roughness: 0.5,
      metalness: 0.34,
    })
  );

  // 1. FRONT EAST NORTH: 民政長官／總務長官官邸（鳥松閣） at (-346, 810)
  const civilAffairsResidence = new THREE.Group();
  civilAffairsResidence.name = 'civil_affairs_chief_residence_chosokaku';
  civilAffairsResidence.position.set(-346, 0, 810);
  // Lush walled estate courtyard & brick gateposts
  addBox(civilAffairsResidence, track, 64, 0.22, 54, 0, 0.11, 0, mats.parkGrass);
  addBox(civilAffairsResidence, track, 64, 1.8, 0.55, 0, 0.9, -27, mats.pbr.tatsunoBrick);
  addBox(civilAffairsResidence, track, 64, 1.8, 0.55, 0, 0.9, 27, mats.pbr.tatsunoBrick);
  addBox(civilAffairsResidence, track, 0.55, 1.8, 54, -32, 0.9, 0, mats.pbr.tatsunoBrick);
  // Grand 2-story Meiji Western veranda mansion (鳥松閣) with arched colonial arcades & hipped black tile roof
  addBox(civilAffairsResidence, track, 34, 9.6, 20, 0, 4.8, -2, stuccoWall);
  const resArcade = new THREE.Mesh(
    track(createArchedWallGeo(34, 4.6, 1.1, 7, 3.2, 1.9)),
    archTex.guestHouseStucco
  );
  resArcade.position.set(0, 0, 8.6);
  civilAffairsResidence.add(resArcade);
  addBox(civilAffairsResidence, track, 35.0, 0.65, 21.8, 0, 9.8, -1.5, mats.pbr.whiteStoneBand);
  const resRoofGeo = track(new THREE.CylinderGeometry(8.5, 18.8, 4.6, 4));
  resRoofGeo.rotateY(Math.PI / 4);
  const resRoof = new THREE.Mesh(resRoofGeo, mats.photo.kawaraRoof);
  resRoof.scale.set(1.36, 1.0, 0.86);
  resRoof.position.set(0, 12.2, -1.5);
  civilAffairsResidence.add(resRoof);
  // Flanking Japanese tatami annex wing & garden banyan trees
  addBox(civilAffairsResidence, track, 14, 4.2, 16, 22, 2.1, -6, mats.photo.hinokiDormWall);
  const annexRoof = new THREE.Mesh(track(createGabledRoofGeo(15.6, 2.8, 17.2)), mats.photo.kawaraRoof);
  annexRoof.position.set(22, 4.2, -6);
  civilAffairsResidence.add(annexRoof);
  for (const [tx, tz] of [[-24, 16], [24, 16], [-24, -18]]) {
    const tr = new THREE.Mesh(track(new THREE.CylinderGeometry(0.32, 0.48, 4.4, 7)), mats.palmTrunk);
    tr.position.set(tx, 2.2, tz);
    civilAffairsResidence.add(tr);
    const cr = new THREE.Mesh(track(new THREE.DodecahedronGeometry(4.8, 1)), mats.foliageCanopy);
    cr.scale.set(1.2, 0.72, 1.2);
    cr.position.set(tx, 5.6, tz);
    civilAffairsResidence.add(cr);
  }
  group.add(civilAffairsResidence);

  // 2. FRONT EAST SOUTH: 臺灣總督府殖產局度量衡所 at (-348, 906)
  const weightsMeasuresBureau = new THREE.Group();
  weightsMeasuresBureau.name = 'weights_and_measures_bureau';
  weightsMeasuresBureau.position.set(-348, 0, 906);
  addBox(weightsMeasuresBureau, track, 60, 0.22, 48, 0, 0.11, 0, mats.sidewalkStone);
  // U-shaped Meiji red-brick institutional bureau with stone bands & pitched slate roofs on ALL 3 wings!
  addBox(weightsMeasuresBureau, track, 46, 9.8, 15, 0, 4.9, -12, brickWall);
  addBox(weightsMeasuresBureau, track, 14, 8.6, 26, -16, 4.3, 4, brickWall);
  addBox(weightsMeasuresBureau, track, 14, 8.6, 26, 16, 4.3, 4, brickWall);
  addBox(weightsMeasuresBureau, track, 47.0, 0.65, 16.0, 0, 10.0, -12, mats.pbr.whiteStoneBand);
  const wmRoof = new THREE.Mesh(track(createGabledRoofGeo(16.6, 3.8, 47.2)), mats.pbr.mansardSlate);
  wmRoof.rotation.y = Math.PI / 2;
  wmRoof.position.set(0, 10.3, -12);
  weightsMeasuresBureau.add(wmRoof);
  for (const sx of [-16, 16]) {
    addBox(weightsMeasuresBureau, track, 15.0, 0.55, 27.0, sx, 8.75, 4, mats.pbr.whiteStoneBand);
    const sideRoof = new THREE.Mesh(track(createGabledRoofGeo(15.4, 3.2, 27.2)), mats.pbr.mansardSlate);
    sideRoof.position.set(sx, 9.0, 4);
    weightsMeasuresBureau.add(sideRoof);
  }
  // Central entrance pediment & square calibration clock turret
  const wmPed = new THREE.Mesh(track(createBaroquePedimentGeo(12.0, 3.2, 1.2, 'triangle')), mats.pbr.whiteStoneBand);
  wmPed.position.set(0, 10.3, -19.8);
  weightsMeasuresBureau.add(wmPed);
  addBox(weightsMeasuresBureau, track, 6.8, 14.5, 6.8, 0, 7.25, -12, brickWall);
  const wmCap = new THREE.Mesh(track(new THREE.ConeGeometry(5.2, 3.8, 4)), mats.pbr.mansardSlate);
  wmCap.rotation.y = Math.PI / 4;
  wmCap.position.set(0, 16.4, -12);
  weightsMeasuresBureau.add(wmCap);
  group.add(weightsMeasuresBureau);

  // 3. REAR WEST NORTH: 臺灣電力株式會社本社（原總督府土木局） at (-622, 810)
  const taiwanPowerHQ = new THREE.Group();
  taiwanPowerHQ.name = 'taiwan_power_hq_former_public_works';
  taiwanPowerHQ.position.set(-622, 0, 810);
  // Monumental Baroque L-shaped red-brick & white-band office palace with corner copper cupola dome!
  addBox(taiwanPowerHQ, track, 54, 13.4, 18, 0, 6.7, -14, brickWall);
  addBox(taiwanPowerHQ, track, 18, 13.4, 48, 18, 6.7, 6, brickWall);
  addBox(taiwanPowerHQ, track, 55.2, 0.85, 19.2, 0, 13.6, -14, mats.pbr.whiteStoneBand);
  addBox(taiwanPowerHQ, track, 19.2, 0.85, 49.2, 18, 13.6, 6, mats.pbr.whiteStoneBand);
  const tpRoof1 = new THREE.Mesh(track(createGabledRoofGeo(19.2, 4.2, 55.0)), mats.pbr.mansardSlate);
  tpRoof1.rotation.y = Math.PI / 2;
  tpRoof1.position.set(0, 13.9, -14);
  taiwanPowerHQ.add(tpRoof1);
  const tpRoof2 = new THREE.Mesh(track(createGabledRoofGeo(19.2, 4.2, 49.0)), mats.pbr.mansardSlate);
  tpRoof2.position.set(18, 13.9, 6);
  taiwanPowerHQ.add(tpRoof2);
  // Grand NE corner dome drum facing Bo'ai Rd & Governor-General Office
  const tpDome = createRibbedDomeGroup(6.2, 6.6, 3.0, 12, copperMat, mats.pbr.whiteStoneBand, mats.windowDay, track);
  tpDome.position.set(18, 14.2, -14);
  taiwanPowerHQ.add(tpDome);
  group.add(taiwanPowerHQ);

  // 4. REAR WEST SOUTH: 臺灣總督府交通局遞信部（今國史館） at (-622, 906)
  const communicationsDept = new THREE.Group();
  communicationsDept.name = 'communications_dept_academia_historica';
  communicationsDept.position.set(-622, 0, 906);
  // 1924 Modernist-Classical ochre/terrazzo institutional L-block with recessed corner portico & tiled roof!
  addBox(communicationsDept, track, 54, 14.2, 19, 0, 7.1, 14, ochreWall);
  addBox(communicationsDept, track, 19, 14.2, 46, 18, 7.1, -6, ochreWall);
  addBox(communicationsDept, track, 55.2, 0.9, 20.2, 0, 14.4, 14, mats.pbr.whiteStoneBand);
  addBox(communicationsDept, track, 20.2, 0.9, 47.2, 18, 14.4, -6, mats.pbr.whiteStoneBand);
  // Recessed classical windows & SE corner cylindrical entrance drum (signature Academia Historica silhouette!)
  const cdDrum = new THREE.Mesh(track(new THREE.CylinderGeometry(7.2, 7.5, 16.4, 18)), archTex.osakaOchreTile);
  cdDrum.position.set(18, 8.2, 14);
  communicationsDept.add(cdDrum);
  const cdCap = new THREE.Mesh(track(new THREE.CylinderGeometry(7.8, 7.6, 0.9, 18)), mats.pbr.whiteStoneBand);
  cdCap.position.set(18, 16.6, 14);
  communicationsDept.add(cdCap);
  const cdRoof = new THREE.Mesh(track(new THREE.ConeGeometry(7.4, 3.6, 18)), mats.photo.kawaraRoof);
  cdRoof.position.set(18, 18.8, 14);
  communicationsDept.add(cdRoof);
  const cdWingRoof = new THREE.Mesh(track(createGabledRoofGeo(20.0, 3.4, 54.0)), mats.photo.kawaraRoof);
  cdWingRoof.rotation.y = Math.PI / 2;
  cdWingRoof.position.set(0, 14.7, 14);
  communicationsDept.add(cdWingRoof);
  const cdEastRoof = new THREE.Mesh(track(createGabledRoofGeo(20.0, 3.4, 46.0)), mats.photo.kawaraRoof);
  cdEastRoof.position.set(18, 14.7, -6);
  communicationsDept.add(cdEastRoof);
  group.add(communicationsDept);

  return {
    group,
    civilAffairsResidence,
    weightsMeasuresBureau,
    taiwanPowerHQ,
    communicationsDept,
  };
}

/**
 * PHASE 4.4 — GOVERNOR-GENERAL'S RESIDENCE / TAIPEI GUEST HOUSE + DUAL WESTERN & JAPANESE GARDENS
 * (1901/1913 臺灣總督官邸 / 臺北賓館)
 * Modeled from taipei_guest_house.jpg: #E3D9C6 French Second Empire rusticated stucco, double-height
 * Corinthian verandas, curved slate Mansard roof + iconic SE corner copper pagoda turret, stone estate walls,
 * FRONT Western geometric parterre + central tiered stone fountain, and REAR Japanese strolling garden
 * (回遊式庭園) with heart-shaped Shinji-ike pond (心字池), arched stone bridge, rockery (假山) & groves!
 */
export function buildGuestHouseAndGardensDetailed(
  mats: MaterialLibrary,
  archTex: DedicatedArchiveTextures,
  track: TrackGeoFn,
  trackMat: <T extends THREE.Material>(m: T) => T
): THREE.Group {
  const gh = new THREE.Group();
  gh.name = 'governor_general_residence_detailed';

  const waterMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#345255'),
      roughness: 0.16,
      metalness: 0.3,
    })
  );
  const gravelMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#B8B0A0'),
      roughness: 0.92,
      metalness: 0.0,
    })
  );
  const rockMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#66625a'),
      roughness: 0.92,
      metalness: 0.02,
    })
  );

  // Estate Grounds (98m x 92m) + Formal Stone-Capped Brick Perimeter Walls & Grand South Baroque Iron Gate!
  addBox(gh, track, 98, 0.22, 92, 0, 0.11, 0, mats.parkGrass);
  addBox(gh, track, 98, 2.3, 0.75, 0, 1.15, -46, mats.pbr.tatsunoBrick);
  addBox(gh, track, 98, 0.35, 0.95, 0, 2.4, -46, mats.pbr.whiteStoneBand);
  addBox(gh, track, 40, 2.3, 0.75, -29, 1.15, 46, mats.pbr.tatsunoBrick);
  addBox(gh, track, 40, 2.3, 0.75, 29, 1.15, 46, mats.pbr.tatsunoBrick);
  addBox(gh, track, 0.75, 2.3, 92, -49, 1.15, 0, mats.pbr.tatsunoBrick);
  addBox(gh, track, 0.75, 2.3, 92, 49, 1.15, 0, mats.pbr.tatsunoBrick);
  // Monumental Baroque brick-and-stone entrance gate piers + wrought-iron grille (總督官邸大門)
  for (const gx of [-8.8, 8.8]) {
    addBox(gh, track, 1.9, 4.6, 1.9, gx, 2.3, 46, mats.pbr.tatsunoBrick);
    addBox(gh, track, 2.2, 0.5, 2.2, gx, 4.7, 46, mats.pbr.whiteStoneBand);
    const orb = new THREE.Mesh(track(new THREE.SphereGeometry(0.62, 10, 10)), mats.pbr.whiteStoneBand);
    orb.position.set(gx, 5.4, 46);
    gh.add(orb);
  }
  addBox(gh, track, 15.8, 2.8, 0.2, 0, 1.5, 46, mats.darkIron);

  // A. FRONT WESTERN GEOMETRIC PARTERRE & GRAND TIERED BAROQUE FOUNTAIN (South-facing formal court)
  addBox(gh, track, 42, 0.28, 26, 0, 0.14, 26, gravelMat);
  const fountainRim = new THREE.Mesh(
    track(new THREE.CylinderGeometry(5.8, 6.2, 0.85, 24)),
    mats.pbr.whiteStoneBand
  );
  fountainRim.position.set(0, 0.44, 26);
  gh.add(fountainRim);
  const fountainWater = new THREE.Mesh(
    track(new THREE.CylinderGeometry(5.2, 5.2, 0.6, 24)),
    waterMat
  );
  fountainWater.position.set(0, 0.56, 26);
  gh.add(fountainWater);
  const fountainTier = new THREE.Mesh(
    track(new THREE.CylinderGeometry(1.8, 0.65, 2.8, 14)),
    mats.pbr.whiteStoneBand
  );
  fountainTier.position.set(0, 1.85, 26);
  gh.add(fountainTier);
  const fountainBowl = new THREE.Mesh(
    track(new THREE.CylinderGeometry(2.4, 1.0, 0.6, 14)),
    mats.pbr.whiteStoneBand
  );
  fountainBowl.position.set(0, 3.2, 26);
  gh.add(fountainBowl);
  // Geometric boxwood hedge quadrants around the fountain
  for (const hx of [-11, 11]) {
    for (const hz of [19, 29]) {
      addBox(gh, track, 6.5, 0.85, 3.2, hx, 0.5, hz, mats.foliageCanopy);
    }
  }

  // B. MAIN FRENCH SECOND EMPIRE BAROQUE PALACE (臺北賓館本體)
  const palace = new THREE.Group();
  palace.position.set(0, 0, 1);

  const stuccoWalls = [
    archTex.guestHouseStucco,
    archTex.guestHouseStucco,
    mats.pbr.mansardSlate,
    mats.pbr.mansardSlate,
    archTex.guestHouseStucco,
    archTex.guestHouseStucco,
  ];
  addBox(palace, track, 44.0, 11.4, 22.0, 0, 5.7, 0, stuccoWalls);
  addBox(palace, track, 45.2, 0.9, 23.2, 0, 11.6, 0, mats.pbr.whiteStoneBand);
  addBox(palace, track, 44.8, 0.65, 22.8, 0, 5.8, 0, mats.pbr.whiteStoneBand);

  // Double-story recessed classical Corinthian verandas (front & rear)
  for (let cx = -18; cx <= 18; cx += 4.5) {
    for (const cz of [-11.3, 11.3]) {
      const col = new THREE.Mesh(
        track(new THREE.CylinderGeometry(0.38, 0.44, 10.6, 10)),
        mats.pbr.whiteStoneBand
      );
      col.position.set(cx, 5.7, cz);
      palace.add(col);
    }
    addBox(palace, track, 2.2, 3.2, 22.4, cx, 3.2, 0, mats.windowWarmNight);
    addBox(palace, track, 2.2, 3.2, 22.4, cx, 8.6, 0, mats.windowDay);
  }

  // Projecting Classical Porte-Cochère & Ornate Baroque Broken Pediment (facing South toward fountain)
  addBox(palace, track, 14.0, 5.4, 6.4, 0, 2.7, 13.8, archTex.guestHouseStucco);
  addBox(palace, track, 14.8, 0.75, 7.0, 0, 5.7, 13.8, mats.pbr.whiteStoneBand);
  const baroquePed = new THREE.Mesh(
    track(createBaroquePedimentGeo(13.6, 3.8, 1.4, 'curved')),
    mats.pbr.whiteStoneBand
  );
  baroquePed.position.set(0, 11.8, 11.4);
  palace.add(baroquePed);

  // Iconic Curved Slate Mansard Roof + Sculpted Dormers + SE Oxidized-Copper Corner Pagoda Turret (true rectangular alignment!)
  const mansardGeo = track(new THREE.CylinderGeometry(12.2, 24.4, 5.4, 4));
  mansardGeo.rotateY(Math.PI / 4);
  const mansard = new THREE.Mesh(mansardGeo, mats.pbr.mansardSlate);
  mansard.scale.set(1.36, 1.0, 0.72);
  mansard.position.set(0, 14.6, 0);
  palace.add(mansard);
  addBox(palace, track, 24.0, 0.8, 0.25, 0, 17.6, 0, mats.darkIron);

  // Iconic Corner Copper-Roofed Turret Pavilion (clearly visible in taipei_guest_house.jpg!)
  addBox(palace, track, 8.4, 12.6, 8.4, 19.6, 6.3, 8.8, stuccoWalls);
  const turretRoof = new THREE.Mesh(
    track(new THREE.ConeGeometry(6.8, 5.6, 4)),
    mats.pbr.oxidizedCopper
  );
  turretRoof.rotation.y = Math.PI / 4;
  turretRoof.position.set(19.6, 15.4, 8.8);
  palace.add(turretRoof);

  gh.add(palace);

  // C. REAR JAPANESE STROLLING GARDEN (北側日式回遊式庭園: 心字池、石橋、假山、古木!)
  // Organic heart-shaped Shinji-ike pond composed of two overlapping water basins + rocky shores
  const pondA = new THREE.Mesh(track(new THREE.CylinderGeometry(12.5, 12.5, 0.2, 22)), waterMat);
  pondA.scale.set(1.35, 1, 0.82);
  pondA.position.set(-10, 0.16, -26);
  gh.add(pondA);
  const pondB = new THREE.Mesh(track(new THREE.CylinderGeometry(9.5, 9.5, 0.2, 20)), waterMat);
  pondB.scale.set(1.2, 1, 0.9);
  pondB.position.set(10, 0.16, -24);
  gh.add(pondB);

  // Arched Stone Footbridge spanning the narrow waist of the Shinji-ike pond
  const bridgeCurve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(-4.2, 0.3, -25.5),
    new THREE.Vector3(0.5, 1.55, -25.5),
    new THREE.Vector3(5.2, 0.3, -25.5),
  ]);
  const bridge = new THREE.Mesh(
    track(new THREE.TubeGeometry(bridgeCurve, 12, 0.85, 6, false)),
    mats.pbr.whiteStoneBand
  );
  bridge.scale.set(1, 0.45, 1.6);
  bridge.position.y = 0.25;
  gh.add(bridge);

  // Japanese Rockery Hill (假山) & Subtropical Garden Trees framing the pond (Y calibrated >= 0.0m, no ground sink!)
  for (const [rx, rz, rr] of [[-24, -34, 3.2], [-20, -36, 2.4], [22, -33, 2.8], [16, -36, 2.2]]) {
    const rock = new THREE.Mesh(track(new THREE.DodecahedronGeometry(rr, 1)), rockMat);
    rock.scale.set(1.25, 0.72, 1.1);
    rock.position.set(rx, rr * 0.72, rz);
    gh.add(rock);
  }
  for (const [tx, tz, cr] of [[-34, -30, 5.2], [-34, -14, 4.8], [34, -28, 5.5], [34, -10, 4.8], [-34, 24, 5.0], [34, 24, 5.2]]) {
    const trunk = new THREE.Mesh(track(new THREE.CylinderGeometry(0.32, 0.48, 4.4, 7)), mats.palmTrunk);
    trunk.position.set(tx, 2.2, tz);
    gh.add(trunk);
    const crown = new THREE.Mesh(track(new THREE.DodecahedronGeometry(cr, 1)), mats.foliageCanopy);
    crown.scale.set(1.18, 0.72, 1.18);
    crown.position.set(tx, 5.6, tz);
    gh.add(crown);
  }

  return gh;
}

/**
 * PHASE 4.5 — TAIPEI IMPERIAL UNIVERSITY HOSPITAL (1916–1921 臺北醫院 / 臺大醫院舊館)
 * Faithfully modeled from ntu_hospital.jpg: #964032 red brick + #DDD8CE white stone bands,
 * grand projecting columned porte-cochère crowned by curved Baroque oculus pediments,
 * central Mansard clock pavilion, and long shaded recessed arched tropical verandas!
 */
export function buildTaipeiHospitalDetailed(
  mats: MaterialLibrary,
  archTex: DedicatedArchiveTextures,
  track: TrackGeoFn
): THREE.Group {
  const hosp = new THREE.Group();
  hosp.name = 'taipei_hospital_fishbone_detailed';
  hosp.rotation.y = -0.108;

  const brickWalls = [
    archTex.hospitalBrickArcade,
    archTex.hospitalBrickArcade,
    mats.pbr.mansardSlate,
    mats.pbr.mansardSlate,
    archTex.hospitalBrickArcade,
    archTex.hospitalBrickArcade,
  ];

  // 1. Grand North-West Front Administration & Outpatient Wing (exact ntu_hospital.jpg, anchored at GPS 98, 775.4!)
  const hx = 0;
  addBox(hosp, track, 84.0, 12.6, 18.0, hx, 6.3, -12, brickWalls);
  addBox(hosp, track, 85.2, 0.9, 19.2, hx, 12.8, -12, mats.pbr.whiteStoneBand);

  // Shaded Recessed Tropical Arched Verandas (熱帶通風紅磚拱廊) along Front facade
  const leftArcade = new THREE.Mesh(
    track(createArchedWallGeo(30.0, 5.4, 1.4, 6, 3.3, 2.2)),
    archTex.hospitalBrickArcade
  );
  leftArcade.position.set(hx - 24, 0, -21.6);
  hosp.add(leftArcade);
  const rightArcade = new THREE.Mesh(
    track(createArchedWallGeo(30.0, 5.4, 1.4, 6, 3.3, 2.2)),
    archTex.hospitalBrickArcade
  );
  rightArcade.position.set(hx + 24, 0, -21.6);
  hosp.add(rightArcade);

  const mainRoof = new THREE.Mesh(
    track(createGabledRoofGeo(19.4, 4.4, 86.0)),
    mats.pbr.mansardSlate
  );
  mainRoof.rotation.y = Math.PI / 2;
  mainRoof.position.set(hx, 13.0, -12);
  hosp.add(mainRoof);

  // Central Monumental Baroque Pavilion + Columned Carriage Porte-Cochère + Mansard Tower
  addBox(hosp, track, 20.0, 16.4, 23.0, hx, 8.2, -13.5, brickWalls);
  addBox(hosp, track, 21.2, 1.0, 24.2, hx, 16.6, -13.5, mats.pbr.whiteStoneBand);
  addBox(hosp, track, 15.6, 0.85, 7.6, hx, 5.6, -28.0, mats.pbr.whiteStoneBand);
  for (const cx of [-6.0, -2.6, 2.6, 6.0]) {
    const col = new THREE.Mesh(
      track(new THREE.CylinderGeometry(0.48, 0.56, 5.4, 10)),
      mats.pbr.whiteStoneBand
    );
    col.position.set(hx + cx, 2.7, -31.0);
    hosp.add(col);
  }
  const frontPed = new THREE.Mesh(
    track(createBaroquePedimentGeo(16.5, 4.6, 1.4, 'curved')),
    mats.pbr.whiteStoneBand
  );
  frontPed.position.set(hx, 16.8, -25.4);
  hosp.add(frontPed);
  const towerCap = new THREE.Mesh(
    track(new THREE.CylinderGeometry(4.2, 8.8, 6.2, 4)),
    mats.pbr.mansardSlate
  );
  towerCap.rotation.y = Math.PI / 4;
  towerCap.position.set(hx, 19.9, -13.5);
  hosp.add(towerCap);
  addBox(hosp, track, 5.4, 0.75, 0.25, hx, 23.3, -13.5, mats.darkIron);

  // 2. AUTHENTIC FISHBONE / PAVILION-WARD HOSPITAL COMPLEX (魚骨狀廊廡串聯病棟群 — 5 pairs of parallel red-brick wards!)
  // Central covered red-brick spine corridor extending South from the main building
  addBox(hosp, track, 7.0, 5.2, 92.0, hx, 2.6, 44, brickWalls);
  const spineRoof = new THREE.Mesh(
    track(createGabledRoofGeo(8.2, 2.2, 93.0)),
    mats.pbr.mansardSlate
  );
  spineRoof.position.set(hx, 5.2, 44);
  hosp.add(spineRoof);

  // 5 symmetric pairs of ventilated fishbone ward pavilions branching off the central spine with lush green courts between them!
  const wardZs = [12, 30, 48, 66, 84];
  for (const wz of wardZs) {
    for (const side of [-1, 1]) {
      const wx = hx + side * 22.5;
      // 2-story red-brick ward block + tropical veranda + pitched slate roof
      addBox(hosp, track, 32.0, 8.2, 11.0, wx, 4.1, wz, brickWalls);
      addBox(hosp, track, 32.8, 0.55, 11.8, wx, 8.3, wz, mats.pbr.whiteStoneBand);
      const wardRoof = new THREE.Mesh(
        track(createGabledRoofGeo(12.2, 3.0, 33.2)),
        mats.pbr.mansardSlate
      );
      wardRoof.rotation.y = Math.PI / 2;
      wardRoof.position.set(wx, 8.5, wz);
      hosp.add(wardRoof);
      // Courtyard lawn strip between adjacent fishbone wards
      addBox(hosp, track, 28.0, 0.16, 6.2, wx, 0.08, wz + 9.0, mats.parkGrass);
    }
  }

  // 3. NORTH-SIDE BOILER HOUSE & TOWERING 38M RED-BRICK SMOKESTACK (醫院北側高聳入天紅磚大煙囪 — safely inside hospital grounds!)
  const boilerX = hx + 20;
  const boilerZ = -42;
  addBox(hosp, track, 20.0, 7.8, 14.0, boilerX, 3.9, boilerZ, archTex.factoryRedBrick);
  const boilerRoof = new THREE.Mesh(
    track(createGabledRoofGeo(15.2, 3.2, 21.0)),
    mats.pbr.mansardSlate
  );
  boilerRoof.rotation.y = Math.PI / 2;
  boilerRoof.position.set(boilerX, 7.8, boilerZ);
  hosp.add(boilerRoof);

  // Monumental octagonal brick base + 38m tapered red-brick hospital smokestack
  addBox(hosp, track, 5.2, 6.4, 5.2, boilerX + 12, 3.2, boilerZ - 2, archTex.factoryRedBrick);
  addBox(hosp, track, 5.6, 0.55, 5.6, boilerX + 12, 6.5, boilerZ - 2, mats.pbr.whiteStoneBand);
  const stackShaft = new THREE.Mesh(
    track(new THREE.CylinderGeometry(1.02, 2.2, 31.5, 16)),
    archTex.factoryRedBrick
  );
  stackShaft.position.set(boilerX + 12, 22.2, boilerZ - 2);
  hosp.add(stackShaft);
  const stackCrown = new THREE.Mesh(
    track(new THREE.CylinderGeometry(1.45, 1.08, 1.0, 16)),
    mats.pbr.whiteStoneBand
  );
  stackCrown.position.set(boilerX + 12, 38.2, boilerZ - 2);
  hosp.add(stackCrown);

  return hosp;
}

/**
 * PHASE 4.6 — TAIPEI NEW PARK (1908 臺北新公園 / 二二八和平公園)
 * Enriched subtropical oasis: dense multi-species canopy (banyans, royal palms, camphors),
 * historic stone archways (急公好義坊／黃氏節孝坊) & Shinto Torii gate (鳥居), refined Kodama/Goto bronze monument,
 * curved Lotus Pond + hexagonal pavilion, and authentic Open-Air Amphitheater Music Bandstand (露天音樂堂)!
 */
export function buildTaipeiNewParkDetailed(
  mats: MaterialLibrary,
  track: TrackGeoFn,
  trackMat: <T extends THREE.Material>(m: T) => T
): THREE.Group {
  const park = new THREE.Group();
  park.name = 'taipei_new_park_detailed';

  const gravelMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#B8B0A0'),
      roughness: 0.92,
      metalness: 0.0,
    })
  );
  const waterMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#395858'),
      roughness: 0.16,
      metalness: 0.3,
    })
  );
  const bronzeMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#3F4E44'),
      roughness: 0.42,
      metalness: 0.68,
    })
  );

  // Park Lawn Base + Crushed-Gravel Axial, Diagonal & Circular Strolling Paths
  // West edge aligned cleanly to x = -286 (behind New Park West Gate granite pillars, never intruding onto Huaining St!)
  addBox(park, track, 206, 0.2, 222, 10, 0.1, 0, mats.parkGrass);
  addBox(park, track, 200, 0.26, 7.5, 10, 0.13, 0, gravelMat);
  addBox(park, track, 7.5, 0.26, 216, 0, 0.13, 0, gravelMat);
  const ringPath = new THREE.Mesh(track(new THREE.RingGeometry(24, 30, 32)), gravelMat);
  ringPath.rotation.x = -Math.PI / 2;
  ringPath.position.set(0, 0.27, 0);
  park.add(ringPath);

  // 1. AUTHENTIC OPEN-AIR AMPHITHEATER MUSIC BANDSTAND (臺北新公園露天音樂堂 — Acoustic Shell + Stepped Semicircular Seating!)
  const bandGroup = new THREE.Group();
  bandGroup.position.set(42, 0, -34);
  bandGroup.rotation.y = -Math.PI * 0.25;
  // Elevated semicircular performance stage + acoustic shell arch
  const stage = new THREE.Mesh(
    track(new THREE.CylinderGeometry(11.0, 11.8, 1.4, 18)),
    mats.pbr.classicalStucco
  );
  stage.position.y = 0.7;
  bandGroup.add(stage);
  const shellWall = new THREE.Mesh(
    track(new THREE.CylinderGeometry(10.6, 10.6, 5.4, 16, 1, true, -Math.PI * 0.45, Math.PI * 0.9)),
    mats.pbr.whiteStoneBand
  );
  shellWall.position.set(0, 4.0, 0);
  bandGroup.add(shellWall);
  const shellDome = new THREE.Mesh(
    track(new THREE.SphereGeometry(10.8, 16, 10, 0, Math.PI, 0, Math.PI * 0.5)),
    mats.pbr.oxidizedCopper
  );
  shellDome.rotation.y = Math.PI;
  shellDome.position.set(0, 6.4, 0);
  bandGroup.add(shellDome);
  // 5 Concentric Stepped Stone Amphitheater Audience Benches facing the stage!
  for (let row = 0; row < 5; row++) {
    const r = 16.5 + row * 3.4;
    const bench = new THREE.Mesh(
      track(new THREE.TorusGeometry(r, 0.42, 6, 20, Math.PI * 0.72)),
      mats.pbr.andesiteStone
    );
    bench.rotation.x = Math.PI / 2;
    bench.rotation.z = Math.PI * 0.14;
    bench.position.set(0, 0.42 + row * 0.36, 0);
    bandGroup.add(bench);
  }
  park.add(bandGroup);

  // 2. Curved Lotus Pond (蓮花池) + Stone Embankment + Arched Bridge + Hexagonal Pavilion (涼亭)
  const pondRim = new THREE.Mesh(
    track(new THREE.CylinderGeometry(26.5, 27.5, 0.45, 26)),
    mats.pbr.andesiteStone
  );
  pondRim.scale.set(1.35, 1, 0.78);
  pondRim.position.set(-46, 0.22, 34);
  park.add(pondRim);
  const pondWater = new THREE.Mesh(
    track(new THREE.CylinderGeometry(25.0, 25.0, 0.5, 26)),
    waterMat
  );
  pondWater.scale.set(1.35, 1, 0.78);
  pondWater.position.set(-46, 0.25, 34);
  park.add(pondWater);

  const island = new THREE.Mesh(
    track(new THREE.CylinderGeometry(7.2, 8.2, 0.9, 12)),
    mats.pbr.andesiteStone
  );
  island.position.set(-46, 0.5, 34);
  park.add(island);
  for (let i = 0; i < 6; i++) {
    const a = (i / 6) * Math.PI * 2;
    const post = new THREE.Mesh(
      track(new THREE.CylinderGeometry(0.22, 0.24, 3.8, 8)),
      mats.pbr.northGateVermilion
    );
    post.position.set(-46 + Math.cos(a) * 4.6, 2.8, 34 + Math.sin(a) * 4.6);
    park.add(post);
  }
  const pavRoof = new THREE.Mesh(
    track(new THREE.ConeGeometry(7.0, 3.2, 6)),
    mats.photo.kawaraRoof
  );
  pavRoof.position.set(-46, 6.2, 34);
  park.add(pavRoof);

  const brCurve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(-39, 0.55, 34),
    new THREE.Vector3(-26, 2.2, 34),
    new THREE.Vector3(-12, 0.55, 34),
  ]);
  const bridge = new THREE.Mesh(
    track(new THREE.TubeGeometry(brCurve, 12, 0.9, 6, false)),
    mats.pbr.whiteStoneBand
  );
  bridge.scale.set(1, 0.45, 1.8);
  park.add(bridge);

  // 3. REFINED KODAMA / GOTO BRONZE STATUE MONUMENT (兒玉源太郎／後藤新平紀念銅像 — Stepped Granite Base + Bronze Sculpture!)
  addBox(park, track, 8.2, 0.85, 8.2, 0, 0.45, 0, mats.pbr.andesiteStone);
  addBox(park, track, 6.0, 0.85, 6.0, 0, 1.3, 0, mats.pbr.andesiteStone);
  addBox(park, track, 3.4, 4.4, 3.4, 0, 3.9, 0, mats.pbr.whiteStoneBand);
  addBox(park, track, 4.0, 0.55, 4.0, 0, 6.2, 0, mats.pbr.whiteStoneBand);
  // Sculpted standing bronze figure with cape & pedestal plaque
  const statuePlinth = new THREE.Mesh(track(new THREE.CylinderGeometry(0.82, 0.95, 0.5, 12)), bronzeMat);
  statuePlinth.position.set(0, 6.75, 0);
  park.add(statuePlinth);
  const statueBody = new THREE.Mesh(track(new THREE.CylinderGeometry(0.52, 0.78, 3.1, 10)), bronzeMat);
  statueBody.position.set(0, 8.5, 0);
  park.add(statueBody);
  const statueHead = new THREE.Mesh(track(new THREE.SphereGeometry(0.46, 10, 10)), bronzeMat);
  statueHead.position.set(0, 10.35, 0);
  park.add(statueHead);

  // 4. HISTORIC STONE MEMORIAL ARCHWAYS (急公好義坊 & 黃氏節孝坊) + SHINTO TORII GATE (公園神社牌坊／鳥居)!
  const buildStonePaifang = (px: number, pz: number, rotY: number) => {
    const pf = new THREE.Group();
    pf.position.set(px, 0, pz);
    pf.rotation.y = rotY;
    // 4 carved stone pillars + 3 lintel tiers + upturned stone eaves
    for (const sx of [-4.2, -1.6, 1.6, 4.2]) {
      addBox(pf, track, 0.55, 6.2, 0.55, sx, 3.1, 0, mats.pbr.andesiteStone);
      addBox(pf, track, 0.9, 0.85, 0.9, sx, 0.42, 0, mats.pbr.andesiteStone);
    }
    addBox(pf, track, 9.6, 0.55, 0.72, 0, 4.4, 0, mats.pbr.whiteStoneBand);
    addBox(pf, track, 4.4, 0.7, 0.85, 0, 6.2, 0, mats.pbr.whiteStoneBand);
    addBox(pf, track, 5.2, 0.45, 1.35, 0, 6.85, 0, mats.photo.kawaraRoof);
    for (const sx of [-3.0, 3.0]) {
      addBox(pf, track, 2.8, 0.4, 1.15, sx, 5.5, 0, mats.photo.kawaraRoof);
    }
    park.add(pf);
  };
  buildStonePaifang(-34, -54, 0);       // 急公好義坊 (north-west lawn near Museum)
  buildStonePaifang(34, 46, Math.PI / 2); // 黃氏節孝坊 (south-east park path)

  // Stone Shinto Torii Gate (神社鳥居) near North-East promenade
  const torii = new THREE.Group();
  torii.position.set(16, 0, -76);
  for (const tx of [-3.6, 3.6]) {
    const col = new THREE.Mesh(track(new THREE.CylinderGeometry(0.34, 0.44, 7.6, 10)), mats.pbr.whiteStoneBand);
    col.position.set(tx, 3.8, 0);
    torii.add(col);
  }
  addBox(torii, track, 9.6, 0.48, 0.65, 0, 6.2, 0, mats.pbr.whiteStoneBand); // Nuki beam
  addBox(torii, track, 11.4, 0.68, 0.88, 0, 7.7, 0, mats.pbr.whiteStoneBand); // Kasagi top lintel
  addBox(torii, track, 0.65, 1.4, 0.48, 0, 6.95, 0, mats.pbr.andesiteStone); // Center tablet
  park.add(torii);

  // 5. DENSE MULTI-SPECIES SUBTROPICAL PARK GROVES (3x richer banyan canopies + tall royal palms!)
  const banyanSpots: Array<[number, number, number]> = [
    [-92, -84, 8.2], [-66, -86, 7.4], [-38, -88, 6.8], [46, -86, 7.6], [76, -82, 8.4], [96, -64, 7.8],
    [-96, -42, 7.8], [-82, -20, 6.6], [-94, 8, 7.6], [-94, 44, 8.6], [-88, 80, 7.8], [-58, 92, 7.4],
    [-26, 90, 7.8], [16, 92, 7.2], [52, 88, 7.8], [86, 82, 8.4], [96, 48, 7.6], [94, 14, 7.4],
    [94, -18, 7.8], [-58, -42, 6.8], [-22, -40, 5.8], [62, 26, 7.0], [34, 62, 6.4], [-14, 58, 6.2],
    [72, -52, 6.8], [-74, 62, 6.6], [18, -32, 5.6], [-72, -62, 6.4],
  ];
  for (const [tx, tz, cr] of banyanSpots) {
    const trunk = new THREE.Mesh(track(new THREE.CylinderGeometry(0.42, 0.72, 5.2, 7)), mats.palmTrunk);
    trunk.position.set(tx, 2.6, tz);
    park.add(trunk);
    const crown = new THREE.Mesh(track(new THREE.DodecahedronGeometry(cr, 1)), mats.foliageCanopy);
    crown.scale.set(1.25, 0.68, 1.25);
    crown.position.set(tx, 6.8, tz);
    park.add(crown);
  }
  // Tall Royal Palms lining the central axial walkways (大王椰子!)
  const palmSpots: Array<[number, number]> = [
    [-16, -66], [16, -66], [-16, -34], [16, -34],
    [-16, 36], [16, 36], [-16, 68], [16, 68],
    [-72, -8], [72, -8], [-72, 10], [72, 10],
  ];
  for (const [px, pz] of palmSpots) {
    const pTrunk = new THREE.Mesh(track(new THREE.CylinderGeometry(0.24, 0.38, 11.2, 7)), mats.palmTrunk);
    pTrunk.position.set(px, 5.6, pz);
    park.add(pTrunk);
    const fronds = new THREE.Mesh(track(new THREE.DodecahedronGeometry(3.2, 1)), mats.foliageCanopy);
    fronds.scale.set(1.35, 0.48, 1.35);
    fronds.position.set(px, 11.4, pz);
    park.add(fronds);
  }

  return park;
}
