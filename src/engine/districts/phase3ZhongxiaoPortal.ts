import * as THREE from 'three';
import type { MaterialLibrary } from '../materials';
import type { DedicatedArchiveTextures } from '../photoTextureStitcher';
import {
  createArchedWallGeo,
  createBaroquePedimentGeo,
  createConcavePyramidalRoofGeo,
  createGabledRoofGeo,
  createRoofCrestingGroup,
  createTruncatedMansardGeo,
} from '../archGeometry';
import { getMasterLandmarkWorld } from '../chengnei1938Bridge';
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
 * PHASE 3.1 — TAIPEI FIRE STATION & 36M ALARM WATCHTOWER (1917 臺北消防組詰所暨 120 尺火見櫓)
 * Critical vertical skyline landmark at Zhongxiao W. Rd & Chongqing S. Rd SE corner:
 * jsonToWorld({ x_east: -171, y_north: 399 }) = (-372.7, 154.9).
 * 2-story red-brick 3-bay firehouse + 36m tapered steel lattice watchtower, observation balcony & alarm bell pavilion.
 */
export function buildFireStationWatchtower1938(
  mats: MaterialLibrary,
  archTex: DedicatedArchiveTextures,
  track: TrackGeoFn,
  trackMat: <T extends THREE.Material>(m: T) => T
): THREE.Group {
  const group = new THREE.Group();
  group.name = 'taipei_fire_station_watchtower_1938';

  const anchor = getMasterLandmarkWorld('taipei_fire_station_watchtower');
  const wx = anchor ? anchor.world.x : -372.7;
  const wz = anchor ? anchor.world.z : 154.9;
  group.position.set(wx, 0, wz);
  group.rotation.y = -TAIHOKU_OBLIQUE_RAD;

  const towerSteelMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#4A4E52'),
      roughness: 0.65,
      metalness: 0.42,
    })
  );
  const bellBronzeMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#8e7442'),
      roughness: 0.42,
      metalness: 0.72,
    })
  );

  // 1. Two-story red-brick & grey terrazzo Fire Brigade Stationhouse (消防組詰所) with 3 arched engine bays!
  const brickWalls = [
    archTex.station2ndBrick,
    archTex.station2ndBrick,
    mats.photo.kawaraRoof,
    mats.photo.kawaraRoof,
    archTex.station2ndBrick,
    archTex.station2ndBrick,
  ];
  addBox(group, track, 22.0, 9.2, 13.5, 0, 4.6, 1.5, brickWalls);
  // Real punched 3-bay engine-house arches facing North toward Zhongxiao W. Rd
  const engineArch = new THREE.Mesh(
    track(createArchedWallGeo(22.0, 4.8, 1.2, 3, 4.6, 2.0)),
    archTex.station2ndBrick
  );
  engineArch.position.set(0, 0, -5.8);
  group.add(engineArch);
  // Dark interior recesses for fire-engine bays
  for (const bx of [-6.8, 0, 6.8]) {
    addBox(group, track, 4.2, 3.8, 0.5, bx, 1.9, -4.8, mats.darkIron);
    addBox(group, track, 2.2, 2.4, 0.35, bx, 7.2, -5.4, mats.windowWarmNight);
  }
  addBox(group, track, 22.8, 0.6, 15.2, 0, 5.0, 1.0, mats.pbr.whiteStoneBand);
  addBox(group, track, 22.8, 0.7, 15.2, 0, 9.4, 1.0, mats.pbr.whiteStoneBand);
  const roof = new THREE.Mesh(
    track(createGabledRoofGeo(15.2, 3.2, 22.8)),
    mats.photo.kawaraRoof
  );
  roof.rotation.y = Math.PI / 2;
  roof.position.set(0, 9.6, 1.0);
  group.add(roof);

  // 2. Towering 36m Tapered Lattice Watchtower (120 尺火見櫓) rising cleanly at the NW corner of the firehouse!
  const tower = new THREE.Group();
  tower.position.set(-7.5, 0, -2.5);

  // Heavy masonry octagonal/square stone-and-brick base plinth (0 -> 8.5m)
  addBox(tower, track, 5.4, 8.5, 5.4, 0, 4.25, 0, mats.pbr.andesiteStone);
  addBox(tower, track, 5.9, 0.65, 5.9, 0, 8.6, 0, mats.pbr.whiteStoneBand);

  // 4 Tapered corner steel lattice legs (8.5m -> 31.0m) + 6 horizontal cross-tiers + X diagonal struts!
  const bottomHalf = 2.15;
  const topHalf = 1.05;
  const yStart = 8.6;
  const yEnd = 31.0;
  const hSpan = yEnd - yStart;
  const legLen = Math.hypot(hSpan, Math.hypot(bottomHalf - topHalf, bottomHalf - topHalf));

  for (const sx of [-1, 1]) {
    for (const sz of [-1, 1]) {
      const p0 = new THREE.Vector3(sx * bottomHalf, yStart, sz * bottomHalf);
      const p1 = new THREE.Vector3(sx * topHalf, yEnd, sz * topHalf);
      const mid = p0.clone().add(p1).multiplyScalar(0.5);
      const dir = p1.clone().sub(p0).normalize();
      const leg = new THREE.Mesh(
        track(new THREE.CylinderGeometry(0.14, 0.22, legLen, 6)),
        towerSteelMat
      );
      leg.position.copy(mid);
      leg.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir);
      tower.add(leg);
    }
  }

  // Horizontal steel girder rings & central vertical iron ladder core
  const tiers = 6;
  for (let t = 0; t <= tiers; t++) {
    const frac = t / tiers;
    const ty = yStart + frac * hSpan;
    const hw = THREE.MathUtils.lerp(bottomHalf, topHalf, frac);
    const span = hw * 2;
    addBox(tower, track, span, 0.22, 0.22, 0, ty, -hw, towerSteelMat);
    addBox(tower, track, span, 0.22, 0.22, 0, ty, hw, towerSteelMat);
    addBox(tower, track, 0.22, 0.22, span, -hw, ty, 0, towerSteelMat);
    addBox(tower, track, 0.22, 0.22, span, hw, ty, 0, towerSteelMat);

    // Cross-bracing X-struts between adjacent tiers
    if (t < tiers) {
      const nextY = yStart + ((t + 1) / tiers) * hSpan;
      const nextHw = THREE.MathUtils.lerp(bottomHalf, topHalf, (t + 1) / tiers);
      const midY = (ty + nextY) * 0.5;
      const midHw = (hw + nextHw) * 0.5;
      const braceLen = Math.hypot(nextY - ty, midHw * 2);
      const braceAngle = Math.atan2(midHw * 2, nextY - ty);
      for (const side of [-1, 1]) {
        const b1 = new THREE.Mesh(track(new THREE.BoxGeometry(0.1, braceLen, 0.1)), towerSteelMat);
        b1.position.set(0, midY, side * midHw);
        b1.rotation.z = braceAngle;
        tower.add(b1);
        const b2 = new THREE.Mesh(track(new THREE.BoxGeometry(0.1, braceLen, 0.1)), towerSteelMat);
        b2.position.set(side * midHw, midY, 0);
        b2.rotation.x = braceAngle;
        tower.add(b2);
      }
    }
  }

  // Central spiral stair/ladder shaft
  const stairShaft = new THREE.Mesh(
    track(new THREE.CylinderGeometry(0.32, 0.42, hSpan, 8)),
    towerSteelMat
  );
  stairShaft.position.set(0, yStart + hSpan * 0.5, 0);
  tower.add(stairShaft);

  // Cantilevered Octagonal Observation Deck & Safety Railing (31.0m)
  const deck = new THREE.Mesh(
    track(new THREE.CylinderGeometry(2.75, 2.35, 0.5, 8)),
    towerSteelMat
  );
  deck.position.set(0, 31.1, 0);
  tower.add(deck);
  const rail = new THREE.Mesh(
    track(new THREE.TorusGeometry(2.62, 0.09, 6, 16)),
    towerSteelMat
  );
  rail.rotation.x = Math.PI / 2;
  rail.position.set(0, 32.15, 0);
  tower.add(rail);

  // Open Alarm Bell Pavilion (警鐘亭) with 4 corner posts, Hanging Bronze Fire Bell, Roof & Lightning Finial (36.2m!)
  for (const sx of [-1.15, 1.15]) {
    for (const sz of [-1.15, 1.15]) {
      addBox(tower, track, 0.18, 2.8, 0.18, sx, 32.6, sz, towerSteelMat);
    }
  }
  const alarmBell = new THREE.Mesh(
    track(new THREE.CylinderGeometry(0.28, 0.62, 0.95, 12)),
    bellBronzeMat
  );
  alarmBell.position.set(0, 32.85, 0);
  tower.add(alarmBell);

  const pavilionRoof = new THREE.Mesh(
    track(new THREE.ConeGeometry(2.55, 1.85, 8)),
    mats.pbr.mansardSlate
  );
  pavilionRoof.position.set(0, 34.85, 0);
  tower.add(pavilionRoof);

  const spire = new THREE.Mesh(
    track(new THREE.CylinderGeometry(0.04, 0.12, 2.1, 6)),
    towerSteelMat
  );
  spire.position.set(0, 36.4, 0);
  tower.add(spire);

  group.add(tower);
  return group;
}

/**
 * PHASE 3.2 (v2.0) — OSAKA SHOSEN TAIPEI BRANCH (1937 大阪商船臺北支店 / 國家攝影文化中心)
 * Completely rebuilt from osaka_shosen.jpg:
 * - Located SW of Zhongxiao W. Rd (North) x Huaining St (East), so its 45° chamfered corner,
 *   cantilevered stone balcony, Koa-shiki gable, and pagoda tower face NE (+X, -Z)!
 * - Eliminated blurry stretched photo crop & old NW round cylinder.
 * - Crisp 512px procedural Beitou sand-ochre 13-groove tile (#C9A66E) + cream-stone 1F colonnade
 *   (#E3DDD0) + multi-pane tripartite casement windows + thin horizontal sill bands.
 * - Square rooftop Koa-shiki pagoda tower with 5-ring concave dark blue-green glazed tile roof.
 */
export function buildOsakaShosenDetailed(
  mats: MaterialLibrary,
  archTex: DedicatedArchiveTextures,
  track: TrackGeoFn,
  trackMat: <T extends THREE.Material>(m: T) => T
): THREE.Group {
  const osaka = new THREE.Group();
  osaka.name = 'osaka_shosen_taipei_detailed';
  osaka.rotation.y = -TAIHOKU_OBLIQUE_RAD;

  const ochreTile = archTex.osakaOchreTile;
  const creamStone = archTex.rusticatedCreamStone;
  const darkTeakMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#3F2D20'),
      roughness: 0.78,
      metalness: 0.06,
    })
  );
  const koaGlazeMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#213331'),
      roughness: 0.58,
      metalness: 0.1,
    })
  );
  const reliefFriezeMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#D9C08B'),
      roughness: 0.72,
      metalness: 0.04,
    })
  );
  const whiteOrnamentMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#ECE6DA'),
      roughness: 0.7,
      metalness: 0.03,
    })
  );
  const bronzeFinialMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#4B4335'),
      roughness: 0.45,
      metalness: 0.65,
    })
  );

  // Footprint: W = 30.0m (x: -15..+15), D = 21.6m (z: -10.8..+10.8), 45° NE chamfer cut 5.4m x 5.4m
  const hw = 15.0;
  const hd = 10.8;
  const cut = 5.4;

  // Extrude 2F-3F sharp-edged chamfered polygon vertically (y = 4.6..14.4m => h = 9.8m)
  // Shape in XY, rotated -PI/2 around X maps (x, y) -> (x, 0, -y), extrusion depth -> +Y!
  const bodyShape = new THREE.Shape();
  bodyShape.moveTo(-hw, -hd);         // SW (-15, +10.8)
  bodyShape.lineTo(hw, -hd);          // SE (+15, +10.8)
  bodyShape.lineTo(hw, hd - cut);     // East edge before chamfer (+15, -5.4)
  bodyShape.lineTo(hw - cut, hd);     // North edge after chamfer (+9.6, -10.8)
  bodyShape.lineTo(-hw, hd);          // NW (-15, -10.8)
  bodyShape.closePath();

  const upperGeo = track(
    new THREE.ExtrudeGeometry(bodyShape, {
      depth: 9.8,
      bevelEnabled: false,
    })
  );
  upperGeo.rotateX(-Math.PI / 2);
  // Normalize UVs in world meters so ochre scratch-tile runs strictly horizontally on ALL faces including 45° chamfer
  const uPos = upperGeo.attributes.position;
  const uNor = upperGeo.attributes.normal;
  const uUv = upperGeo.attributes.uv;
  for (let i = 0; i < uPos.count; i++) {
    const px = uPos.getX(i);
    const py = uPos.getY(i);
    const pz = uPos.getZ(i);
    const nx = Math.abs(uNor.getX(i));
    const nz = Math.abs(uNor.getZ(i));
    const uCoord = nx > 0.5 && nz > 0.5 ? (px - pz) * 0.08 : nx > nz ? pz * 0.11 : px * 0.11;
    uUv.setXY(i, uCoord, py * 0.11);
  }
  uUv.needsUpdate = true;
  const upperMesh = new THREE.Mesh(upperGeo, ochreTile);
  upperMesh.position.y = 4.6;
  osaka.add(upperMesh);

  // Dark roof slab recessed slightly inside parapet eaves
  const roofCapGeo = track(new THREE.ExtrudeGeometry(bodyShape, { depth: 0.35, bevelEnabled: false }));
  roofCapGeo.rotateX(-Math.PI / 2);
  const roofCap = new THREE.Mesh(roofCapGeo, koaGlazeMat);
  roofCap.position.y = 14.35;
  osaka.add(roofCap);

  // 1F Recessed ochre-brick core behind 3.5m cream-stone colonnade (North & East edges)
  const coreShape = new THREE.Shape();
  coreShape.moveTo(-hw, -hd);
  coreShape.lineTo(hw - 3.3, -hd);
  coreShape.lineTo(hw - 3.3, hd - cut - 1.2);
  coreShape.lineTo(hw - cut - 1.2, hd - 3.3);
  coreShape.lineTo(-hw, hd - 3.3);
  coreShape.closePath();
  const coreGeo = track(new THREE.ExtrudeGeometry(coreShape, { depth: 4.6, bevelEnabled: false }));
  coreGeo.rotateX(-Math.PI / 2);
  const cPos = coreGeo.attributes.position;
  const cUv = coreGeo.attributes.uv;
  for (let i = 0; i < cPos.count; i++) {
    cUv.setXY(i, (cPos.getX(i) + cPos.getZ(i)) * 0.1, cPos.getY(i) * 0.14);
  }
  cUv.needsUpdate = true;
  osaka.add(new THREE.Mesh(coreGeo, ochreTile));

  // Continuous 1F cream-stone entablature belt wrapping full chamfered perimeter (y = 3.8..4.65m)
  const beltShape = new THREE.Shape();
  beltShape.moveTo(-hw - 0.12, -hd - 0.12);
  beltShape.lineTo(hw + 0.12, -hd - 0.12);
  beltShape.lineTo(hw + 0.12, hd - cut + 0.08);
  beltShape.lineTo(hw - cut + 0.08, hd + 0.12);
  beltShape.lineTo(-hw - 0.12, hd + 0.12);
  beltShape.closePath();
  const beltGeo = track(new THREE.ExtrudeGeometry(beltShape, { depth: 0.85, bevelEnabled: false }));
  beltGeo.rotateX(-Math.PI / 2);
  const belt = new THREE.Mesh(beltGeo, creamStone);
  belt.position.y = 3.8;
  osaka.add(belt);

  // 1F Cream-Stone Square Colonnade Piers: 7 along North (z = -10.2), 5 along East (x = +14.4)
  for (let i = 0; i < 7; i++) {
    const px = -14.3 + i * 3.9;
    addBox(osaka, track, 0.92, 3.85, 0.92, px, 1.92, -10.25, creamStone);
  }
  for (let i = 0; i < 5; i++) {
    const pz = -5.0 + i * 3.8;
    addBox(osaka, track, 0.92, 3.85, 0.92, 14.45, 1.92, pz, creamStone);
  }
  // 1F dark recessed window frames inside arcade
  for (const wx of [-10.5, -5.0, 0.5, 6.0]) {
    addBox(osaka, track, 2.8, 2.2, 0.25, wx, 2.1, -7.45, darkTeakMat);
    addBox(osaka, track, 2.4, 1.85, 0.3, wx, 2.1, -7.42, mats.windowWarmNight);
  }

  // Thin continuous cream-stone window-sill bands at y = 5.85m (2F) and y = 10.15m (3F)
  for (const sy of [5.85, 10.15]) {
    addBox(osaka, track, 24.9, 0.18, 0.22, -2.7, sy, -10.86, creamStone); // North
    addBox(osaka, track, 0.22, 0.18, 16.5, 15.06, sy, 2.7, creamStone);   // East
  }

  // Helper: recessed multi-pane casement window bay with timber frame + vertical mullions + muntin bar
  const addCasementBay = (
    parent: THREE.Object3D,
    w: number,
    h: number,
    panes: number,
    x: number,
    y: number,
    z: number,
    rotY = 0
  ) => {
    const bay = new THREE.Group();
    bay.position.set(x, y, z);
    bay.rotation.y = rotY;
    addBox(bay, track, w + 0.18, h + 0.16, 0.16, 0, 0, 0.02, darkTeakMat);
    addBox(bay, track, w, h, 0.14, 0, 0, 0.08, mats.windowDay);
    // Horizontal muntin rails
    addBox(bay, track, w, 0.08, 0.18, 0, h * 0.16, 0.11, darkTeakMat);
    addBox(bay, track, w, 0.08, 0.18, 0, -h * 0.18, 0.11, darkTeakMat);
    // Vertical mullions dividing panes
    for (let p = 1; p < panes; p++) {
      const mx = -w * 0.5 + (p / panes) * w;
      addBox(bay, track, 0.09, h, 0.2, mx, 0, 0.12, darkTeakMat);
    }
    parent.add(bay);
  };

  // North Facade (facing Zhongxiao W. Rd -Z): 5 tripartite casement bays + 1 western single bay on 2F & 3F
  for (const fy of [7.25, 11.55]) {
    addCasementBay(osaka, 1.5, 2.45, 2, -13.1, fy, -10.82, Math.PI);
    for (const bx of [-8.8, -4.4, 0.0, 4.4, 7.6]) {
      if (bx === 7.6) {
        addCasementBay(osaka, 2.4, 2.45, 2, bx, fy, -10.82, Math.PI);
      } else {
        addCasementBay(osaka, 3.25, 2.45, 3, bx, fy, -10.82, Math.PI);
      }
    }
  }
  // East Facade (facing Huaining St +X): 4 wide casement bays on 2F & 3F
  for (const fy of [7.25, 11.55]) {
    for (const bz of [-2.4, 1.6, 5.4, 8.8]) {
      addCasementBay(osaka, 2.75, 2.45, 3, 15.02, fy, bz, Math.PI / 2);
    }
  }

  // Moulded relief frieze panels beneath dark blue-green glazed projecting eave cornice
  addBox(osaka, track, 24.4, 0.68, 0.18, -2.8, 13.75, -10.85, reliefFriezeMat);
  addBox(osaka, track, 0.18, 0.68, 16.0, 15.05, 13.75, 2.6, reliefFriezeMat);
  addBox(osaka, track, 25.4, 0.34, 0.85, -2.6, 14.38, -11.05, koaGlazeMat);
  addBox(osaka, track, 0.85, 0.34, 16.8, 15.25, 14.38, 2.5, koaGlazeMat);

  // 45° NE Chamfer Feature Group (facing intersection (+X, -Z)!)
  const chamferCx = hw - cut * 0.5;   // +12.3
  const chamferCz = -hd + cut * 0.5;  // -8.1
  const chamfer = new THREE.Group();
  chamfer.position.set(chamferCx, 0, chamferCz);
  chamfer.rotation.y = Math.PI * 0.75; // Local +Z points NE (+X, -Z)

  // Signature cantilevered cream-stone corner balcony box + 3 sculpted corbel brackets
  addBox(chamfer, track, 5.4, 1.15, 1.15, 0, 4.35, 0.58, creamStone);
  for (const bx of [-1.7, 0, 1.7]) {
    addBox(chamfer, track, 0.42, 0.55, 0.85, bx, 3.55, 0.38, whiteOrnamentMat);
  }
  // Vertical Art Deco cream-stone frame surrounding paired 2F & 3F windows on chamfer
  addBox(chamfer, track, 4.3, 8.2, 0.28, 0, 9.2, 0.1, creamStone);
  addBox(chamfer, track, 0.52, 8.0, 0.42, 0, 9.2, 0.2, whiteOrnamentMat);
  for (const fy of [7.1, 11.4]) {
    addCasementBay(chamfer, 1.25, 2.75, 2, -1.1, fy, 0.26, 0);
    addCasementBay(chamfer, 1.25, 2.75, 2, 1.1, fy, 0.26, 0);
  }
  // Recessed NE entrance door behind balcony
  addBox(chamfer, track, 3.0, 3.2, 0.35, 0, 1.6, -2.5, darkTeakMat);

  // Pitched Koa-shiki (興亞式) gable crowning the chamfered NE corner (y = 14.4..16.8m)
  const gableWall = new THREE.Mesh(
    track(createGabledRoofGeo(7.6, 2.2, 0.7)),
    ochreTile
  );
  gableWall.position.set(0, 14.4, -0.38);
  chamfer.add(gableWall);
  const gableRoof = new THREE.Mesh(
    track(createGabledRoofGeo(8.6, 2.35, 1.55)),
    koaGlazeMat
  );
  gableRoof.position.set(0, 14.48, -0.12);
  chamfer.add(gableRoof);
  // White 懸魚 ridge ornaments on gable face
  addBox(chamfer, track, 0.42, 0.72, 0.25, 0, 16.55, 0.8, whiteOrnamentMat);
  for (const sx of [-3.2, 3.2]) {
    addBox(chamfer, track, 0.36, 0.42, 0.24, sx, 14.8, 0.82, whiteOrnamentMat);
  }
  osaka.add(chamfer);

  // Rooftop Square Koa-shiki Pagoda Tower rising cleanly behind the NE chamfer (+9.0, -5.2)
  const tx = 8.6;
  const tz = -5.0;
  // Lower pedestal (y = 14.4..16.8m)
  addBox(osaka, track, 8.6, 2.4, 8.6, tx, 15.6, tz, ochreTile);
  addBox(osaka, track, 9.1, 0.28, 9.1, tx, 16.85, tz, creamStone);
  // Upper belvedere (7.4x7.4m, y = 16.9..19.5m) with 3 small square windows on every face
  addBox(osaka, track, 7.4, 2.6, 7.4, tx, 18.2, tz, ochreTile);
  for (const wx of [-1.8, 0, 1.8]) {
    addBox(osaka, track, 0.85, 0.85, 7.65, tx + wx, 18.3, tz, mats.windowDay);
    addBox(osaka, track, 7.65, 0.85, 0.85, tx, 18.3, tz + wx, mats.windowDay);
  }
  // Overhanging timber rafter eave ring
  addBox(osaka, track, 9.2, 0.32, 9.2, tx, 19.45, tz, darkTeakMat);
  // 5-Ring Concave-Flared Pyramidal Dark Blue-Green Glazed Roof (寶形造, y = 19.5..22.5m)
  const pagodaRoof = new THREE.Mesh(
    track(createConcavePyramidalRoofGeo(10.0, 10.0, 3.0, 0.22)),
    koaGlazeMat
  );
  pagodaRoof.position.set(tx, 19.5, tz);
  osaka.add(pagodaRoof);
  // Bronze lotus base & finial spire (total height 24.7m!)
  const lotus = new THREE.Mesh(track(new THREE.CylinderGeometry(0.32, 0.56, 0.45, 10)), bronzeFinialMat);
  lotus.position.set(tx, 22.65, tz);
  osaka.add(lotus);
  const spire = new THREE.Mesh(track(new THREE.CylinderGeometry(0.05, 0.14, 1.9, 8)), bronzeFinialMat);
  spire.position.set(tx, 23.75, tz);
  osaka.add(spire);

  return osaka;
}

/**
 * PHASE 3.2B (v2.0) — TAIWAN RAILWAY HOTEL (1908 臺灣鐵道飯店 — Ground-Up Rebuild!)
 * Faithfully reconstructed from /public/assets/archive/railway_hotel.jpg (Matsuzaki Mancho, 1908):
 * - Strictly contained inside x ∈ [-28.8, +21.5], z ∈ [-19.4, +19.0] at (-140, 182.5) (0.00m road encroachment).
 * - 4 iconic red-and-white banded front gateposts (inner pair w/ 3-globe iron lamps, outer pair w/ stone spheres),
 *   double wrought-iron gates, banded brick wing walls & semicircular carriage turnaround driveway.
 * - 3-pavilion Victorian/German Eclectic West elevation: projecting central 3F pavilion, flanking 2F recessed
 *   arcaded loggias with white balustrades, N/S corner pavilions, 3D alternating white stone corner quoins!
 * - True rectangular truncated dark-slate Mansard roofs (NO cone stretch!), Victorian iron cresting rails,
 *   central 2-window Baroque dormer + bull's-eye oculi, cupola lantern, N-flank 2F veranda & striped chimneys.
 */
export function buildTaiwanRailwayHotel20(
  mats: MaterialLibrary,
  archTex: DedicatedArchiveTextures,
  track: TrackGeoFn,
  trackMat: <T extends THREE.Material>(m: T) => T
): THREE.Group {
  const hotel = new THREE.Group();
  hotel.name = 'Taiwan_Railway_Hotel_Intact';

  const brick = archTex.railwayHotelBrick;
  const stone = archTex.rusticatedCreamStone;
  const slate = archTex.mansardSlateCrisp;
  const whiteTrim = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#EAE4D7'),
      roughness: 0.72,
      metalness: 0.03,
    })
  );
  const gravelMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#CFC7B6'),
      roughness: 0.94,
      metalness: 0.0,
    })
  );
  const darkSlateTrim = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#2E333A'),
      roughness: 0.68,
      metalness: 0.14,
    })
  );

  // Helper: explicit 3D alternating white stone corner quoins (隅石)
  const addCornerQuoins = (
    cx: number,
    cz: number,
    yStart: number,
    yEnd: number,
    count: number
  ) => {
    const step = (yEnd - yStart) / count;
    for (let i = 0; i < count; i++) {
      const long = i % 2 === 0;
      const qw = long ? 0.95 : 0.62;
      const qd = long ? 0.62 : 0.95;
      addBox(hotel, track, qw, step * 0.62, qd, cx, yStart + (i + 0.5) * step, cz, whiteTrim);
    }
  };

  // Helper: sculpted dark-slate Mansard dormer facing a cardinal direction
  const addMansardDormer = (
    x: number,
    y: number,
    z: number,
    rotY: number,
    isDouble = false
  ) => {
    const d = new THREE.Group();
    d.position.set(x, y, z);
    d.rotation.y = rotY;
    const dw = isDouble ? 3.8 : 1.7;
    const dh = isDouble ? 2.55 : 1.95;
    addBox(d, track, dw, dh, 1.9, 0, 0, 0, darkSlateTrim);
    addBox(d, track, dw + 0.35, 0.25, 2.2, 0, dh * 0.5 + 0.08, 0.05, whiteTrim);
    if (isDouble) {
      for (const wx of [-0.9, 0.9]) {
        addBox(d, track, 1.05, 1.65, 0.25, wx, -0.05, 0.95, mats.windowWarmNight);
      }
      // Flanking Baroque scroll volutes & curved pediment hood
      const hood = new THREE.Mesh(track(createBaroquePedimentGeo(dw + 0.5, 1.45, 2.1, 'curved')), darkSlateTrim);
      hood.position.set(0, dh * 0.5 + 0.12, 0);
      d.add(hood);
      for (const sx of [-dw * 0.58, dw * 0.58]) {
        addBox(d, track, 0.42, dh * 0.72, 0.55, sx, -0.15, 0.7, darkSlateTrim);
      }
    } else {
      addBox(d, track, 0.92, 1.25, 0.25, 0, -0.08, 0.95, mats.windowWarmNight);
      const ped = new THREE.Mesh(track(createBaroquePedimentGeo(dw + 0.36, 0.92, 2.0, 'triangle')), darkSlateTrim);
      ped.position.set(0, dh * 0.5 + 0.12, 0);
      d.add(ped);
    }
    hotel.add(d);
  };

  // Helper: tall Victorian red-brick chimney with 3 white stone bands
  const addStripedChimney = (x: number, yBase: number, z: number, h: number) => {
    addBox(hotel, track, 1.15, h, 1.15, x, yBase + h * 0.5, z, brick);
    for (const frac of [0.35, 0.58, 0.8]) {
      addBox(hotel, track, 1.32, 0.36, 1.32, x, yBase + h * frac, z, whiteTrim);
    }
    addBox(hotel, track, 1.48, 0.34, 1.48, x, yBase + h + 0.15, z, whiteTrim);
    addBox(hotel, track, 0.82, 0.5, 0.82, x, yBase + h + 0.55, z, mats.darkIron);
  };

  // 1. Estate Turf Pad, Semicircular Carriage Turnaround & Perimeter Wall (55m x 38.5m)
  addBox(hotel, track, 54.6, 0.18, 38.2, -1.6, 0.09, -0.2, mats.parkGrass);
  const driveGeo = track(new THREE.CylinderGeometry(11.6, 11.6, 0.22, 28, 1, false, Math.PI * 0.5, Math.PI));
  const drive = new THREE.Mesh(driveGeo, gravelMat);
  drive.scale.set(1.05, 1.0, 0.88);
  drive.position.set(-16.2, 0.12, 0);
  hotel.add(drive);
  addBox(hotel, track, 11.5, 0.22, 8.8, -22.2, 0.12, 0, gravelMat);

  // North & South brick-and-stone low perimeter walls + iron fence bays
  for (const bz of [-19.2, 18.8]) {
    addBox(hotel, track, 54.4, 0.95, 0.52, -1.6, 0.48, bz, brick);
    addBox(hotel, track, 54.6, 0.16, 0.64, -1.6, 0.98, bz, whiteTrim);
    for (let px = -28.0; px <= 24.0; px += 8.5) {
      addBox(hotel, track, 0.9, 2.0, 0.9, px, 1.0, bz, brick);
      addBox(hotel, track, 1.08, 0.22, 1.08, px, 2.05, bz, whiteTrim);
    }
  }
  // West frontage wing walls & iron grille bays (x = -28.0, leaving center z ∈ [-7.6, +7.6] for 4 gateposts)
  for (const side of [-1, 1]) {
    // Bold red-white banded wing wall immediately flanking outer gatepost
    addBox(hotel, track, 0.72, 2.25, 4.8, -28.0, 1.12, side * 10.0, brick);
    for (const wy of [0.75, 1.55]) {
      addBox(hotel, track, 0.82, 0.28, 4.9, -28.0, wy, side * 10.0, whiteTrim);
    }
    addBox(hotel, track, 0.88, 0.2, 5.0, -28.0, 2.32, side * 10.0, whiteTrim);
    // Low brick plinth + wrought-iron fence extending to corner
    addBox(hotel, track, 0.56, 0.95, 6.8, -28.0, 0.48, side * 15.6, brick);
    for (let fz = 12.8; fz <= 18.4; fz += 0.65) {
      addBox(hotel, track, 0.08, 1.25, 0.08, -28.0, 1.6, side * fz, mats.darkIron);
    }
    addBox(hotel, track, 0.1, 0.1, 6.4, -28.0, 2.1, side * 15.6, mats.darkIron);
  }

  // 4 Iconic Red-and-White Banded Front Gateposts (inner pair w/ 3-globe iron lamps, outer pair w/ stone spheres!)
  const addGatePier = (gz: number, inner: boolean) => {
    const h = inner ? 4.5 : 3.9;
    const w = inner ? 1.35 : 1.22;
    const bands = inner ? 5 : 4;
    addBox(hotel, track, w, h, w, -28.0, h * 0.5, gz, brick);
    for (let b = 0; b < bands; b++) {
      addBox(hotel, track, w + 0.14, 0.28, w + 0.14, -28.0, 0.68 + b * 0.72, gz, whiteTrim);
    }
    addBox(hotel, track, w + 0.4, 0.34, w + 0.4, -28.0, h + 0.12, gz, whiteTrim);
    if (inner) {
      // 3-globe wrought-iron gate lamp cluster
      addBox(hotel, track, 0.16, 0.78, 0.16, -28.0, h + 0.65, gz, mats.darkIron);
      addBox(hotel, track, 0.1, 0.1, 0.95, -28.0, h + 0.95, gz, mats.darkIron);
      const globeGeo = track(new THREE.SphereGeometry(0.24, 10, 10));
      for (const [oy, oz] of [[1.28, 0], [1.06, -0.44], [1.06, 0.44]]) {
        const g = new THREE.Mesh(globeGeo, mats.lampBulb);
        g.position.set(-28.0, h + oy, gz + oz);
        hotel.add(g);
      }
    } else {
      const sph = new THREE.Mesh(track(new THREE.SphereGeometry(0.46, 12, 10)), whiteTrim);
      sph.position.set(-28.0, h + 0.68, gz);
      hotel.add(sph);
    }
  };
  addGatePier(-3.6, true);
  addGatePier(3.6, true);
  addGatePier(-7.6, false);
  addGatePier(7.6, false);
  // Ornate wrought-iron pedestrian gates between inner & outer piers
  for (const side of [-1, 1]) {
    for (let gz = 4.4; gz <= 6.8; gz += 0.4) {
      addBox(hotel, track, 0.08, 2.75, 0.08, -28.0, 1.45, side * gz, mats.darkIron);
    }
    addBox(hotel, track, 0.1, 0.14, 2.9, -28.0, 2.65, side * 5.6, mats.darkIron);
    addBox(hotel, track, 0.1, 0.14, 2.9, -28.0, 1.45, side * 5.6, mats.darkIron);
  }

  // Subtle corner palms & low manicured shrubs framing the carriage drive (leaving main facade fully visible!)
  const shrubGeo = track(new THREE.DodecahedronGeometry(1.4, 1));
  for (const [sx, sz, sc] of [
    [-24.2, -14.8, 1.1],
    [-24.2, 14.5, 1.15],
    [-20.8, -16.8, 1.3],
    [-20.5, 16.5, 1.25],
    [-19.2, 11.4, 0.85],
    [-19.2, -11.4, 0.85],
  ]) {
    const sh = new THREE.Mesh(shrubGeo, mats.foliageCanopy);
    sh.scale.set(sc * 1.1, sc * 0.72, sc * 1.1);
    sh.position.set(sx, 1.08 * sc, sz);
    hotel.add(sh);
  }

  // 2. Central Grand 3-Story Projecting Pavilion (x = -8.4, z = 0, w = 10.8m, d = 11.4m, y = 0..12.6m)
  addBox(hotel, track, 11.2, 1.35, 11.8, -8.4, 0.68, 0, stone);
  addBox(hotel, track, 10.8, 11.3, 11.4, -8.4, 7.0, 0, brick);
  addBox(hotel, track, 11.3, 0.42, 11.9, -8.4, 5.4, 0, whiteTrim);
  addBox(hotel, track, 11.3, 0.36, 11.9, -8.4, 9.0, 0, whiteTrim);
  addBox(hotel, track, 11.8, 0.68, 12.4, -8.4, 12.45, 0, whiteTrim);
  addCornerQuoins(-13.7, -5.6, 1.4, 12.1, 10);
  addCornerQuoins(-13.7, 5.6, 1.4, 12.1, 10);

  // 1F Grand entrance steps & keystoned arched doorway
  addBox(hotel, track, 2.2, 0.55, 5.4, -14.7, 0.28, 0, stone);
  addBox(hotel, track, 0.45, 3.6, 3.4, -13.85, 2.35, 0, mats.darkIron);
  addBox(hotel, track, 0.55, 0.45, 4.0, -13.9, 4.25, 0, whiteTrim);
  // 2F Projecting white-stone balustrade balcony + Baroque paired central window & flanking keystoned windows
  addBox(hotel, track, 1.75, 0.38, 6.2, -14.55, 5.45, 0, whiteTrim);
  addBox(hotel, track, 0.32, 0.92, 6.2, -15.32, 6.1, 0, whiteTrim);
  for (const sz of [-3.0, 3.0]) {
    addBox(hotel, track, 1.65, 0.92, 0.32, -14.55, 6.1, sz, whiteTrim);
  }
  addBox(hotel, track, 0.38, 3.1, 2.9, -13.85, 7.6, 0, mats.windowWarmNight);
  const centralHood = new THREE.Mesh(track(createBaroquePedimentGeo(3.6, 1.15, 0.55, 'curved')), whiteTrim);
  centralHood.rotation.y = -Math.PI / 2;
  centralHood.position.set(-14.0, 9.15, 0);
  hotel.add(centralHood);
  for (const wz of [-3.6, 3.6]) {
    addBox(hotel, track, 0.38, 2.55, 1.55, -13.85, 7.5, wz, mats.windowDay);
    addBox(hotel, track, 0.46, 0.32, 1.95, -13.9, 8.85, wz, whiteTrim);
    addBox(hotel, track, 0.46, 0.24, 1.85, -13.9, 6.15, wz, whiteTrim);
  }
  // Central truncated Mansard slate roof + Victorian iron cresting + 2-window Baroque dormer + 2 bull's-eye oculi
  const cMansard = new THREE.Mesh(
    track(createTruncatedMansardGeo(11.6, 12.2, 7.2, 7.8, 5.2)),
    slate
  );
  cMansard.position.set(-8.4, 12.75, 0);
  hotel.add(cMansard);
  const cCrest = createRoofCrestingGroup(7.2, 7.8, 1.05, mats.darkIron, track);
  cCrest.position.set(-8.4, 17.95, 0);
  hotel.add(cCrest);
  addMansardDormer(-12.7, 15.1, 0, -Math.PI / 2, true);
  // 2 circular bull's-eye oculi flanking the central dormer on West Mansard slope
  const oculusGeo = track(new THREE.CylinderGeometry(0.62, 0.62, 0.32, 14));
  oculusGeo.rotateZ(Math.PI / 2);
  const oculusWinGeo = track(new THREE.CylinderGeometry(0.4, 0.4, 0.38, 14));
  oculusWinGeo.rotateZ(Math.PI / 2);
  for (const oz of [-3.5, 3.5]) {
    const oRing = new THREE.Mesh(oculusGeo, darkSlateTrim);
    oRing.position.set(-12.85, 15.35, oz);
    oRing.rotation.z = -0.36;
    hotel.add(oRing);
    const oWin = new THREE.Mesh(oculusWinGeo, mats.windowWarmNight);
    oWin.position.set(-12.92, 15.35, oz);
    oWin.rotation.z = -0.36;
    hotel.add(oWin);
    for (const ky of [-0.52, 0.52]) {
      addBox(hotel, track, 0.28, 0.22, 0.22, -12.95, 15.35 + ky, oz, whiteTrim);
    }
  }

  // 3. North & South Recessed 2-Story Arcaded Connecting Wings (x = -6.2, z = ±9.0, w = 9.4m, d = 6.8m, y = 0..10.8m)
  for (const side of [-1, 1]) {
    const wz = side * 9.0;
    addBox(hotel, track, 9.6, 1.15, 7.2, -6.2, 0.58, wz, stone);
    // Recessed inner gallery wall creating shadowed open 2-story loggia
    addBox(hotel, track, 7.8, 9.7, 6.8, -5.2, 5.95, wz, brick);
    addBox(hotel, track, 0.3, 2.4, 4.8, -9.15, 3.0, wz, mats.windowWarmNight);
    addBox(hotel, track, 0.3, 2.6, 4.8, -9.15, 7.8, wz, mats.windowDay);
    // 1F & 2F Punched 2-bay semicircular red-brick arcaded loggias facing West (-X)
    const arch1 = new THREE.Mesh(track(createArchedWallGeo(6.8, 4.4, 0.65, 2, 2.35, 2.2)), brick);
    arch1.rotation.y = -Math.PI / 2;
    arch1.position.set(-10.75, 0.9, wz);
    hotel.add(arch1);
    const arch2 = new THREE.Mesh(track(createArchedWallGeo(6.8, 4.6, 0.65, 2, 2.35, 2.35)), brick);
    arch2.rotation.y = -Math.PI / 2;
    arch2.position.set(-10.75, 5.55, wz);
    hotel.add(arch2);
    // White stone keystones accentuating the 2 punched semicircular arches on both floors
    for (const kz of [-1.7, 1.7]) {
      addBox(hotel, track, 0.85, 0.42, 0.4, -10.85, 4.35, wz + kz, whiteTrim);
      addBox(hotel, track, 0.85, 0.42, 0.4, -10.85, 9.15, wz + kz, whiteTrim);
    }
    // 2F White stone belt, balustrade inside arcade & roof parapet balustrade
    addBox(hotel, track, 9.8, 0.42, 7.2, -6.2, 5.38, wz, whiteTrim);
    addBox(hotel, track, 0.28, 0.85, 6.4, -10.85, 6.02, wz, whiteTrim);
    addBox(hotel, track, 10.0, 0.56, 7.2, -6.2, 10.55, wz, whiteTrim);
    addBox(hotel, track, 0.3, 0.72, 6.8, -10.85, 11.18, wz, whiteTrim);

    // Lower Mansard slate roof + cresting + 3 pedimented dormers
    const wMansard = new THREE.Mesh(track(createTruncatedMansardGeo(9.9, 7.2, 6.0, 6.8, 4.0)), slate);
    wMansard.position.set(-6.2, 10.8, wz);
    hotel.add(wMansard);
    const wCrest = createRoofCrestingGroup(6.0, 6.8, 0.82, mats.darkIron, track);
    wCrest.position.set(-6.2, 14.8, wz);
    hotel.add(wCrest);
    for (const dz of [-2.1, 0, 2.1]) {
      addMansardDormer(-9.75, 12.6, wz + dz, -Math.PI / 2, false);
    }
  }
  // Central square louvered cupola lantern straddling the North-Center ridge (railway_hotel.jpg!)
  addBox(hotel, track, 2.4, 1.5, 2.4, -6.2, 15.5, -8.8, darkSlateTrim);
  addBox(hotel, track, 2.6, 0.22, 2.6, -6.2, 16.3, -8.8, whiteTrim);
  const cupolaCap = new THREE.Mesh(track(createTruncatedMansardGeo(2.5, 2.5, 0.4, 0.4, 1.05)), slate);
  cupolaCap.position.set(-6.2, 16.35, -8.8);
  hotel.add(cupolaCap);

  // 4. North & South Projecting Corner Pavilions (x = -7.6, z = ±15.0, w = 10.0m, d = 5.8m, y = 0..11.3m)
  for (const side of [-1, 1]) {
    const pz = side * 15.0;
    addBox(hotel, track, 10.4, 1.25, 6.2, -7.6, 0.62, pz, stone);
    addBox(hotel, track, 10.0, 10.1, 5.8, -7.6, 6.3, pz, brick);
    addBox(hotel, track, 10.5, 0.38, 6.3, -7.6, 5.38, pz, whiteTrim);
    addBox(hotel, track, 10.8, 0.62, 6.6, -7.6, 11.15, pz, whiteTrim);
    addCornerQuoins(-12.55, pz + side * 2.85, 1.3, 10.85, 9);
    addCornerQuoins(-12.55, pz - side * 2.85, 1.3, 10.85, 9);
    // 2F tripartite arched window with white stone Baroque keystone hood
    addBox(hotel, track, 0.38, 2.55, 2.8, -12.65, 7.65, pz, mats.windowWarmNight);
    const pHood = new THREE.Mesh(track(createBaroquePedimentGeo(3.2, 0.95, 0.48, 'curved')), whiteTrim);
    pHood.rotation.y = -Math.PI / 2;
    pHood.position.set(-12.75, 8.95, pz);
    hotel.add(pHood);
    // Corner pavilion Mansard roof + iron cresting + ornate dormer
    const pMansard = new THREE.Mesh(track(createTruncatedMansardGeo(10.6, 6.4, 6.6, 3.2, 4.3)), slate);
    pMansard.position.set(-7.6, 11.45, pz);
    hotel.add(pMansard);
    const pCrest = createRoofCrestingGroup(6.6, 3.2, 0.85, mats.darkIron, track);
    pCrest.position.set(-7.6, 15.75, pz);
    hotel.add(pCrest);
    addMansardDormer(-11.2, 13.45, pz, -Math.PI / 2, false);
  }

  // 5. North & South Courtyard Return Wings + East Rear Wing + 2F North Flank Veranda!
  for (const side of [-1, 1]) {
    const rz = side * 13.9;
    addBox(hotel, track, 21.0, 1.15, 8.6, 6.0, 0.58, rz, stone);
    addBox(hotel, track, 21.0, 9.7, 8.2, 6.0, 5.95, rz, brick);
    addBox(hotel, track, 21.4, 0.38, 8.6, 6.0, 5.38, rz, whiteTrim);
    addBox(hotel, track, 21.6, 0.58, 8.8, 6.0, 10.6, rz, whiteTrim);
    const rMansard = new THREE.Mesh(track(createTruncatedMansardGeo(21.6, 9.0, 17.6, 5.2, 4.0)), slate);
    rMansard.position.set(6.0, 10.9, rz);
    hotel.add(rMansard);
    const rCrest = createRoofCrestingGroup(17.6, 5.2, 0.8, mats.darkIron, track);
    rCrest.position.set(6.0, 14.9, rz);
    hotel.add(rCrest);
    for (let dx = -2.0; dx <= 14.0; dx += 4.0) {
      addMansardDormer(dx, 12.75, rz + side * 3.7, side === -1 ? Math.PI : 0, false);
    }
  }
  // North Flank 2-Story Slender Colonnaded Veranda (visible on left of railway_hotel.jpg!)
  addBox(hotel, track, 18.0, 0.25, 1.5, 5.8, 5.35, -18.55, whiteTrim);
  addBox(hotel, track, 18.4, 0.22, 1.75, 5.8, 9.6, -18.6, darkSlateTrim);
  for (let vx = -2.0; vx <= 14.0; vx += 2.65) {
    const post = new THREE.Mesh(track(new THREE.CylinderGeometry(0.11, 0.14, 9.4, 8)), whiteTrim);
    post.position.set(vx, 4.75, -19.15);
    hotel.add(post);
  }
  addBox(hotel, track, 18.0, 0.72, 0.16, 5.8, 5.85, -19.15, whiteTrim);

  // East Rear Courtyard Closing Wing
  addBox(hotel, track, 7.6, 10.8, 22.0, 15.8, 5.4, 0, brick);
  addBox(hotel, track, 8.2, 0.56, 22.6, 15.8, 10.65, 0, whiteTrim);
  const eMansard = new THREE.Mesh(track(createTruncatedMansardGeo(8.2, 22.6, 4.6, 18.8, 3.8)), slate);
  eMansard.position.set(15.8, 10.9, 0);
  hotel.add(eMansard);

  // 2 Tall Victorian Red-White Striped Brick Chimneys
  addStripedChimney(-11.0, 11.2, -12.0, 6.4);
  addStripedChimney(-11.0, 11.2, 12.0, 6.4);

  return hotel;
}

/**
 * PHASE 3.3 — TAIPEI POST OFFICE (1930 臺北郵便局 — Pre-War 5-Arch Portico + Beitou 13-Groove Tile!)
 * Exact 1933–1939 configuration: Beitou kiln ochre 13-groove tile (#A89378), twin rounded corner drums,
 * extruded 5-arch projecting porte-cochère portico, 4 pairs of fluted Corinthian columns, and clock gable.
 */
export function buildPostOfficeDetailed(
  mats: MaterialLibrary,
  _archTex: DedicatedArchiveTextures,
  track: TrackGeoFn
): THREE.Group {
  const po = new THREE.Group();
  po.name = 'taipei_post_office_detailed';
  // Calibrated angle so the 5-arch North facade faces North Gate Roundabout cleanly while East flank parallels Bo'ai Rd (京町通)
  po.rotation.y = -TAIHOKU_OBLIQUE_RAD * 0.55;

  const tileWalls = [
    mats.pbr.ochreTile13,
    mats.pbr.ochreTile13,
    mats.pbr.washedTerrazzo,
    mats.pbr.washedTerrazzo,
    mats.pbr.ochreTile13,
    mats.pbr.ochreTile13,
  ];

  // Heavy granite rusticated base + 3-story Beitou ochre grooved-tile block
  addBox(po, track, 47.0, 1.6, 35.0, 0, 0.8, 0, mats.pbr.andesiteStone);
  addBox(po, track, 46.2, 16.4, 34.2, 0, 9.8, 0, tileWalls);
  addBox(po, track, 47.6, 1.25, 35.6, 0, 18.4, 0, mats.pbr.whiteStoneBand);
  addBox(po, track, 46.8, 0.7, 34.8, 0, 6.4, 0, mats.pbr.whiteStoneBand);
  addBox(po, track, 46.8, 0.55, 34.8, 0, 12.6, 0, mats.pbr.whiteStoneBand);

  // Rhythmic deeply-recessed tall classical windows with stone lintels
  for (let wx = -16; wx <= 16; wx += 4.0) {
    addBox(po, track, 2.0, 3.6, 34.6, wx, 9.5, 0, mats.windowDay);
    addBox(po, track, 2.0, 3.4, 34.6, wx, 15.1, 0, mats.windowDay);
    addBox(po, track, 2.4, 0.3, 34.8, wx, 11.45, 0, mats.pbr.whiteStoneBand);
  }
  for (let wz = -11; wz <= 11; wz += 4.4) {
    addBox(po, track, 46.6, 3.6, 2.0, 0, 9.5, wz, mats.windowDay);
    addBox(po, track, 46.6, 3.4, 2.0, 0, 15.1, wz, mats.windowDay);
  }

  // Twin rounded neoclassical corner drums flanking the North-West front elevation
  for (const cx of [-22.4, 22.4]) {
    const drum = new THREE.Mesh(
      track(new THREE.CylinderGeometry(4.6, 4.8, 18.4, 18)),
      mats.pbr.ochreTile13
    );
    drum.position.set(cx, 9.2, -15.4);
    po.add(drum);
    const drumCap = new THREE.Mesh(
      track(new THREE.CylinderGeometry(5.0, 4.9, 0.9, 18)),
      mats.pbr.whiteStoneBand
    );
    drumCap.position.set(cx, 18.6, -15.4);
    po.add(drumCap);
  }

  // Authentic Pre-War Extruded 5-Arch Projecting Porte-Cochère Portico (五連圓拱車寄門廊)
  const fiveArch = new THREE.Mesh(
    track(createArchedWallGeo(30.6, 6.4, 2.2, 5, 4.1, 2.5)),
    mats.pbr.classicalStucco
  );
  fiveArch.position.set(0, 0, -22.4);
  po.add(fiveArch);
  // Side return arches enclosing the carriage driveway
  for (const sx of [-14.4, 14.4]) {
    addBox(po, track, 1.8, 6.4, 6.2, sx, 3.2, -19.5, mats.pbr.classicalStucco);
  }
  addBox(po, track, 31.2, 0.95, 7.8, 0, 6.6, -19.5, mats.pbr.whiteStoneBand);
  // Stone balcony balustrade above the 5-arch portico
  addBox(po, track, 30.8, 1.0, 0.45, 0, 7.55, -23.1, mats.pbr.whiteStoneBand);

  // 4 Pairs of Tall Classical Corinthian Columns rising behind the portico balcony
  for (const cx of [-12.0, -10.3, -4.4, -2.7, 2.7, 4.4, 10.3, 12.0]) {
    const col = new THREE.Mesh(
      track(new THREE.CylinderGeometry(0.42, 0.5, 10.8, 12)),
      mats.pbr.whiteStoneBand
    );
    col.position.set(cx, 12.4, -17.3);
    po.add(col);
    addBox(po, track, 1.15, 0.55, 1.15, cx, 17.95, -17.3, mats.pbr.whiteStoneBand);
  }

  // Sculpted Central Clock Pediment crowning the main entrance
  const ped = new THREE.Mesh(
    track(createBaroquePedimentGeo(14.2, 4.2, 1.4, 'triangle')),
    mats.pbr.whiteStoneBand
  );
  ped.position.set(0, 18.6, -17.2);
  po.add(ped);
  const clock = new THREE.Mesh(
    track(new THREE.CylinderGeometry(1.1, 1.1, 0.35, 16)),
    mats.busCream
  );
  clock.rotation.x = Math.PI / 2;
  clock.position.set(0, 19.9, -17.95);
  po.add(clock);

  return po;
}

/**
 * PHASE 3.4 — FUTAI STREET MANSION (1910 撫臺街洋樓 / 高石組商館)
 * Faithfully modeled from futai_mansion.jpg using real photo-stitched Qilian stone masonry,
 * extruded 3-arch stone arcade with carved keystones, 2F timber veranda with 6 windows & wooden railings,
 * steep dark slate Mansard roof, 1 tall central scroll-pediment arched dormer & 2 flanking eyebrow dormers!
 */
export function buildFutaiMansionDetailed(
  mats: MaterialLibrary,
  archTex: DedicatedArchiveTextures,
  track: TrackGeoFn
): THREE.Group {
  const futai = new THREE.Group();
  futai.name = 'takaishi_gumi_futai_detailed';

  // 1F Qilian Stone Rusticated Block + Extruded 3-Arch Front Stone Arcade (facing East toward Yanping S. Rd)
  addBox(futai, track, 13.6, 4.8, 15.2, -1.6, 2.4, 0, archTex.futaiQilianStone);
  const frontArcade = new THREE.Mesh(
    track(createArchedWallGeo(15.6, 4.8, 1.35, 3, 3.6, 2.1)),
    archTex.futaiQilianStone
  );
  frontArcade.rotation.y = Math.PI / 2;
  frontArcade.position.set(6.2, 0, 0);
  futai.add(frontArcade);
  // Side stone return arches
  for (const sz of [-7.2, 7.2]) {
    addBox(futai, track, 2.8, 4.8, 1.1, 4.9, 2.4, sz, archTex.futaiQilianStone);
  }
  // Stone stringcourse cornice separating 1F stone arcade & 2F wooden story
  addBox(futai, track, 16.4, 0.55, 16.2, 0, 4.95, 0, mats.pbr.whiteStoneBand);

  // 2F Timber-Framed Story with 6 rhythmic recessed casement windows & dark timber balcony railings
  const timberWalls = [
    mats.photo.hinokiDormWall,
    mats.photo.hinokiDormWall,
    mats.pbr.mansardSlate,
    mats.pbr.mansardSlate,
    mats.photo.hinokiDormWall,
    mats.photo.hinokiDormWall,
  ];
  addBox(futai, track, 15.4, 3.9, 15.4, -0.2, 7.15, 0, timberWalls);
  for (const wz of [-5.2, -2.6, 0, 2.6, 5.2]) {
    addBox(futai, track, 0.35, 2.2, 1.55, 7.55, 7.2, wz, mats.windowWarmNight);
    addBox(futai, track, 0.42, 0.2, 1.75, 7.6, 6.0, wz, mats.pbr.whiteStoneBand);
  }
  // Overhanging timber eaves molding
  addBox(futai, track, 16.6, 0.45, 16.6, -0.2, 9.25, 0, mats.pbr.hinokiTimber);

  // Steep Dark-Grey Slate Mansard Roof (#2E3236)
  const mansard = new THREE.Mesh(
    track(new THREE.CylinderGeometry(4.2, 11.4, 4.8, 4)),
    mats.pbr.mansardSlate
  );
  mansard.rotation.y = Math.PI / 4;
  mansard.scale.set(1.0, 1.0, 1.02);
  mansard.position.set(-0.2, 11.8, 0);
  futai.add(mansard);
  addBox(futai, track, 0.28, 0.6, 6.2, -0.2, 14.45, 0, mats.darkIron);

  // Signature 3 Dormer Windows on the East Mansard Slope (1 grand central arched scroll dormer + 2 flanking semicircular dormers!)
  // Central tall arched dormer
  addBox(futai, track, 2.6, 3.2, 2.6, 5.4, 11.2, 0, mats.pbr.classicalStucco);
  addBox(futai, track, 0.3, 2.1, 1.55, 6.75, 11.1, 0, mats.windowWarmNight);
  const centerDormPed = new THREE.Mesh(
    track(createBaroquePedimentGeo(3.2, 1.5, 2.6, 'curved')),
    mats.pbr.whiteStoneBand
  );
  centerDormPed.rotation.y = Math.PI / 2;
  centerDormPed.position.set(5.4, 12.8, 0);
  futai.add(centerDormPed);

  // Twin flanking semicircular eyebrow dormers
  for (const dz of [-4.4, 4.4]) {
    addBox(futai, track, 2.2, 2.0, 2.0, 5.5, 10.6, dz, mats.pbr.classicalStucco);
    addBox(futai, track, 0.3, 1.35, 1.25, 6.65, 10.55, dz, mats.windowDay);
    const sidePed = new THREE.Mesh(
      track(createBaroquePedimentGeo(2.3, 1.0, 2.2, 'curved')),
      mats.pbr.mansardSlate
    );
    sidePed.rotation.y = Math.PI / 2;
    sidePed.position.set(5.5, 11.6, dz);
    futai.add(sidePed);
  }

  return futai;
}

/**
 * PHASE 3.5 — NORTH GATE KYOMACHI RENEWAL HERITAGE SHOPHOUSES (北門前京町改正古蹟街屋：博愛路 4、6、8 號等)
 * Iconic 1911–1925 Street-Renewal brick & washed-terrazzo shophouses lining the East side of Bo'ai Rd (京町通)
 * right across from Taipei Post Office, with West-facing 3.64m arched 亭仔腳 arcades & Baroque gables!
 */
export function buildKyomachiRenewalShophouses(
  mats: MaterialLibrary,
  archTex: DedicatedArchiveTextures,
  track: TrackGeoFn
): THREE.Group {
  const row = new THREE.Group();
  row.name = 'kyomachi_renewal_heritage_shophouses';
  // East side of Bo'ai Rd (x = -535..-548), calibrated flush outside Bo'ai Rd east sidewalk!
  row.position.set(-514, 0, 118);

  const brickWall = [
    archTex.station2ndBrick,
    archTex.station2ndBrick,
    mats.photo.kawaraRoof,
    mats.photo.kawaraRoof,
    archTex.station2ndBrick,
    archTex.station2ndBrick,
  ];
  const ochreWall = [
    archTex.osakaOchreTile,
    archTex.osakaOchreTile,
    mats.photo.kawaraRoof,
    mats.photo.kawaraRoof,
    archTex.osakaOchreTile,
    archTex.osakaOchreTile,
  ];
  const stuccoWall = [
    mats.pbr.washedTerrazzo,
    mats.pbr.washedTerrazzo,
    mats.photo.kawaraRoof,
    mats.photo.kawaraRoof,
    mats.pbr.washedTerrazzo,
    mats.pbr.washedTerrazzo,
  ];

  // 7 distinct historic Kyomachi town-renewal shophouses (including Bo'ai Rd No. 4, 6, 8 red-brick trio)
  const units: Array<{ z: number; len: number; h: number; mat: THREE.Material[]; ped: 'curved' | 'triangle' }> = [
    { z: -36, len: 12.2, h: 11.4, mat: brickWall, ped: 'curved' },
    { z: -23.6, len: 12.2, h: 11.4, mat: brickWall, ped: 'curved' },
    { z: -11.2, len: 12.2, h: 11.8, mat: brickWall, ped: 'triangle' },
    { z: 1.2, len: 12.0, h: 10.6, mat: ochreWall, ped: 'curved' },
    { z: 13.4, len: 12.0, h: 12.4, mat: stuccoWall, ped: 'triangle' },
    { z: 25.6, len: 12.0, h: 10.8, mat: brickWall, ped: 'curved' },
    { z: 37.8, len: 12.0, h: 11.2, mat: ochreWall, ped: 'triangle' },
  ];

  for (const u of units) {
    const uGroup = new THREE.Group();
    uGroup.position.set(0, 0, u.z);
    // Recessed 1F ground shop behind 3.64m arcade (facing West -X)
    addBox(uGroup, track, 12.4, 4.0, u.len - 0.3, 1.8, 2.0, 0, mats.pbr.hinokiTimber);
    addBox(uGroup, track, 0.3, 2.4, u.len * 0.72, -4.45, 2.1, 0, mats.windowWarmNight);
    // Extruded arched brick arcade along West Bo'ai Rd street edge (x = -7.6)
    const archWall = new THREE.Mesh(
      track(createArchedWallGeo(u.len, 4.2, 0.9, 2, 3.8, 1.8)),
      u.mat[0]
    );
    archWall.rotation.y = -Math.PI / 2;
    archWall.position.set(-7.6, 0, 0);
    uGroup.add(archWall);
    // Upper 2F–3F ornate masonry body overhanging the arcade
    const upperH = u.h - 4.0;
    addBox(uGroup, track, 16.0, upperH, u.len - 0.12, 0, 4.0 + upperH / 2, 0, u.mat);
    // White stone stringcourse & top cornice
    addBox(uGroup, track, 16.5, 0.45, u.len, 0, 4.15, 0, mats.pbr.whiteStoneBand);
    addBox(uGroup, track, 16.6, 0.55, u.len, 0, u.h + 0.1, 0, mats.pbr.whiteStoneBand);
    // Recessed upper facade windows facing West
    for (const wz of [-u.len * 0.28, 0, u.len * 0.28]) {
      addBox(uGroup, track, 0.35, 2.3, 1.6, -8.08, 6.8, wz, mats.windowDay);
      if (u.h > 11.0) {
        addBox(uGroup, track, 0.35, 2.0, 1.5, -8.08, 9.8, wz, mats.windowDay);
      }
    }
    // Sculpted Baroque parapet gable facing Bo'ai Rd
    const ped = new THREE.Mesh(
      track(createBaroquePedimentGeo(u.len * 0.74, 2.4, 0.65, u.ped)),
      mats.pbr.whiteStoneBand
    );
    ped.rotation.y = -Math.PI / 2;
    ped.position.set(-7.9, u.h + 0.2, 0);
    uGroup.add(ped);
    // Pitched kawara roof tucked behind parapet
    const roof = new THREE.Mesh(
      track(createGabledRoofGeo(14.0, 2.6, u.len - 0.3)),
      mats.photo.kawaraRoof
    );
    roof.position.set(0.6, u.h + 0.1, 0);
    uGroup.add(roof);
    row.add(uGroup);
  }

  return row;
}

/**
 * PHASE 3.6 — NIPPON KANGYO BANK TAIPEI BRANCH (1933 日本勸業銀行臺北支店 / 土地銀行總行)
 * Faithfully modeled from kangyo_bank.jpg: sculpted Maya/Aztec washed-granite stonework (archTex.mayaStoneAshlar),
 * grand chamfered SW corner with carved hexagonal medallion & stepped Mayan portal, 8 fluted monumental granite
 * columns along Xiangyang Rd (South) + 5 along Huaining St (West), stepped Maya geometric entablature & rosettes!
 */
export function buildKangyoBankMayaDetailed(
  mats: MaterialLibrary,
  archTex: DedicatedArchiveTextures,
  track: TrackGeoFn,
  trackMat: <T extends THREE.Material>(m: T) => T
): THREE.Group {
  const bank = new THREE.Group();
  bank.name = 'land_bank_kangyo_maya_detailed';

  const stoneMat = archTex.mayaStoneAshlar;
  const trimStone = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#BDB8AC'),
      roughness: 0.76,
      metalness: 0.03,
    })
  );
  const darkBronze = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#2B2A26'),
      roughness: 0.45,
      metalness: 0.45,
    })
  );

  // 1. Stepped heavy granite plinth (36m E-W x 28m N-S)
  addBox(bank, track, 37.2, 1.3, 29.2, 0, 0.65, 0, mats.pbr.andesiteStone);
  // 2. Main recessed Mayan stone banking hall core (leaving deep shadow arcade behind outer colonnade!)
  addBox(bank, track, 30.8, 13.8, 22.8, 1.8, 8.2, -1.8, stoneMat);

  // Dark bronze-framed tall vertical banking windows recessed behind the columns
  for (let wx = -11; wx <= 15; wx += 4.2) {
    addBox(bank, track, 2.2, 9.6, 0.4, wx, 7.6, 9.7, darkBronze);
    addBox(bank, track, 1.8, 9.0, 0.45, wx, 7.6, 9.75, mats.windowWarmNight);
  }
  for (let wz = -11; wz <= 7; wz += 4.2) {
    addBox(bank, track, 0.4, 9.6, 2.2, -13.7, 7.6, wz, darkBronze);
    addBox(bank, track, 0.45, 9.0, 1.8, -13.75, 7.6, wz, mats.windowWarmNight);
  }

  // 3. Monumental Stepped Maya/Aztec Entablature & Carved Zigzag Geometric Parapet Cornice
  addBox(bank, track, 36.8, 1.6, 28.8, 0, 14.9, 0, stoneMat);
  addBox(bank, track, 37.8, 0.85, 29.8, 0, 16.05, 0, trimStone);
  addBox(bank, track, 36.4, 1.8, 28.4, 0, 17.3, 0, stoneMat);
  addBox(bank, track, 37.4, 0.55, 29.4, 0, 18.4, 0, trimStone);

  // Carved Mayan stone lion-head / rosette medallions along the upper frieze (exact kangyo_bank.jpg motif!)
  const rosetteGeo = track(new THREE.CylinderGeometry(0.68, 0.78, 0.45, 8));
  rosetteGeo.rotateX(Math.PI / 2);
  for (let rx = -14; rx <= 14; rx += 4.0) {
    const r = new THREE.Mesh(rosetteGeo, trimStone);
    r.position.set(rx, 17.3, 14.35);
    bank.add(r);
  }
  const rosetteSideGeo = track(new THREE.CylinderGeometry(0.68, 0.78, 0.45, 8));
  rosetteSideGeo.rotateZ(Math.PI / 2);
  for (let rz = -10; rz <= 10; rz += 4.0) {
    const r = new THREE.Mesh(rosetteSideGeo, trimStone);
    r.position.set(-18.35, 17.3, rz);
    bank.add(r);
  }

  // 4. 8 Giant Monumental Fluted Maya Columns on South Elevation (Xiangyang Rd) + 5 on West Elevation (Huaining St)!
  const colGeo = track(new THREE.CylinderGeometry(0.92, 1.12, 12.2, 14));
  const capGeo = track(new THREE.BoxGeometry(2.45, 0.95, 2.45));
  const baseGeo = track(new THREE.BoxGeometry(2.5, 1.1, 2.5));
  const addMayaColumn = (cx: number, cz: number) => {
    const b = new THREE.Mesh(baseGeo, mats.pbr.andesiteStone);
    b.position.set(cx, 1.85, cz);
    bank.add(b);
    const c = new THREE.Mesh(colGeo, stoneMat);
    c.position.set(cx, 8.2, cz);
    bank.add(c);
    const cap = new THREE.Mesh(capGeo, trimStone);
    cap.position.set(cx, 13.9, cz);
    bank.add(cap);
  };
  for (let i = 0; i < 8; i++) {
    addMayaColumn(-11.2 + i * 4.0, 13.1);
  }
  for (let i = 0; i < 5; i++) {
    addMayaColumn(-17.1, -11.2 + i * 4.4);
  }
  // Heavy solid Mayan corner piers at SE and NW ends
  addBox(bank, track, 3.6, 13.8, 3.6, 16.8, 8.2, 12.8, stoneMat);
  addBox(bank, track, 3.6, 13.8, 3.6, -16.8, 8.2, -12.8, stoneMat);

  // 5. Iconic Chamfered SW Corner Portal (facing Xiangyang Rd × Huaining St intersection — exact kangyo_bank.jpg!)
  const cornerGroup = new THREE.Group();
  cornerGroup.position.set(-15.8, 0, 11.8);
  cornerGroup.rotation.y = -Math.PI / 4;
  addBox(cornerGroup, track, 8.8, 17.4, 3.2, 0, 9.4, 0, stoneMat);
  // Stepped Mayan bronze-and-stone entrance portal
  addBox(cornerGroup, track, 4.6, 6.4, 0.7, 0, 4.5, 1.5, darkBronze);
  addBox(cornerGroup, track, 5.4, 0.9, 1.1, 0, 8.1, 1.6, trimStone);
  // Iconic Carved Hexagonal Mayan Sunburst Medallion above the corner portal!
  const hexMedallion = new THREE.Mesh(
    track(new THREE.CylinderGeometry(2.1, 2.1, 0.55, 6)),
    trimStone
  );
  hexMedallion.rotation.x = Math.PI / 2;
  hexMedallion.position.set(0, 11.8, 1.75);
  cornerGroup.add(hexMedallion);
  const hexInner = new THREE.Mesh(
    track(new THREE.CylinderGeometry(1.35, 1.35, 0.65, 6)),
    darkBronze
  );
  hexInner.rotation.x = Math.PI / 2;
  hexInner.position.set(0, 11.8, 1.82);
  cornerGroup.add(hexInner);
  // Stepped Mayan Attic Crown atop the corner bay
  addBox(cornerGroup, track, 7.6, 2.2, 3.4, 0, 19.2, 0, trimStone);
  bank.add(cornerGroup);

  return bank;
}

/**
 * PHASE 3.7 — KIKUMOTO DEPARTMENT STORE (1932 菊元百貨「七重天」)
 * Historically corrected to NORTHWEST corner of 榮町通 (Hengyang Rd) × 京町通 (Bo'ai Rd) = (-567.0, 586.5),
 * verified across 4 primary sources (OSM 25.042456/121.511312, 2024 1:50 restoration model compass, 1942 Lee Huo-tseng photo).
 * Chamfered SE corner grand entrance facing the intersection (+X, +Z):
 * - 1F rectangular dark stone/terrazzo arcade piers along South (Hengyang) & East (Bo'ai), ceramic tile arcade floor & `行商元菊` lintel
 * - 2F–5F warm ochre grooved tile + recessed vertical multi-pane window bays + crisp horizontal stringcourses + projecting 5F cornice
 * - 6F recessed glazed sky dining gallery (`菊元食堂`) wrapping around
 * - 7F stepped Art Deco penthouse crown (`七重天`) with circular golden-bronze `榮` emblem facing SE + central flagpole!
 */
export function buildKikumotoDeptStoreDetailed(
  mats: MaterialLibrary,
  archTex: DedicatedArchiveTextures,
  track: TrackGeoFn,
  trackMat: <T extends THREE.Material>(m: T) => T,
  trackTex?: <T extends THREE.Texture>(t: T) => T
): THREE.Group {
  const kiku = new THREE.Group();
  kiku.name = 'kikumoto_dept_store_1932_detailed';

  const ochreWalls = [
    archTex.osakaOchreTile,
    archTex.osakaOchreTile,
    mats.pbr.washedTerrazzo,
    mats.pbr.washedTerrazzo,
    archTex.osakaOchreTile,
    archTex.osakaOchreTile,
  ];
  const baseDarkMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#4c4842'),
      roughness: 0.72,
      metalness: 0.08,
    })
  );
  const bronzeEmblemMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#b89248'),
      roughness: 0.36,
      metalness: 0.68,
    })
  );
  const frameDarkMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#2c2a28'),
      roughness: 0.65,
      metalness: 0.18,
    })
  );

  // CanvasTexture for `行商元菊` lintel & circular `榮` rooftop medallion
  let lintelMat: THREE.Material = baseDarkMat;
  let crestMat: THREE.Material = bronzeEmblemMat;
  if (typeof document !== 'undefined') {
    const lc = document.createElement('canvas');
    lc.width = 256;
    lc.height = 64;
    const lctx = lc.getContext('2d');
    if (lctx) {
      lctx.fillStyle = '#24221e';
      lctx.fillRect(0, 0, 256, 64);
      lctx.strokeStyle = '#d4b464';
      lctx.lineWidth = 4;
      lctx.strokeRect(4, 4, 248, 56);
      lctx.fillStyle = '#f2d98d';
      lctx.font = 'bold 34px "Noto Serif TC", serif';
      lctx.textAlign = 'center';
      lctx.textBaseline = 'middle';
      lctx.fillText('行 商 元 菊', 128, 34);
    }
    const lTex = new THREE.CanvasTexture(lc);
    lTex.colorSpace = THREE.SRGBColorSpace;
    trackTex?.(lTex);
    lintelMat = trackMat(new THREE.MeshStandardMaterial({ map: lTex, roughness: 0.5 }));

    const cc = document.createElement('canvas');
    cc.width = 128;
    cc.height = 128;
    const cctx = cc.getContext('2d');
    if (cctx) {
      cctx.fillStyle = '#332b20';
      cctx.beginPath();
      cctx.arc(64, 64, 60, 0, Math.PI * 2);
      cctx.fill();
      cctx.strokeStyle = '#d8b25c';
      cctx.lineWidth = 7;
      cctx.stroke();
      cctx.fillStyle = '#f0cf7b';
      cctx.font = 'bold 62px "Noto Serif TC", serif';
      cctx.textAlign = 'center';
      cctx.textBaseline = 'middle';
      cctx.fillText('榮', 64, 68);
    }
    const cTex = new THREE.CanvasTexture(cc);
    cTex.colorSpace = THREE.SRGBColorSpace;
    trackTex?.(cTex);
    crestMat = trackMat(
      new THREE.MeshStandardMaterial({
        map: cTex,
        emissive: new THREE.Color('#ffd37a'),
        emissiveMap: cTex,
        emissiveIntensity: 0.25,
        roughness: 0.4,
      })
    );
  }

  // 1F Recessed Department Store Arcade + Ceramic Tile Slab + Showcase Display Windows
  // Located on NW corner: public street arcades face SOUTH (+Z, Hengyang Rd) & EAST (+X, Bo'ai Rd)!
  addBox(kiku, track, 24.4, 0.14, 22.4, 0, 0.07, 0, mats.sidewalkStone);
  addBox(kiku, track, 19.6, 4.5, 17.8, -1.6, 2.25, -1.5, baseDarkMat);
  addBox(kiku, track, 19.9, 3.0, 14.8, -1.4, 1.9, -1.3, mats.windowWarmNight);
  addBox(kiku, track, 16.4, 3.0, 18.1, -1.4, 1.9, -1.3, mats.windowWarmNight);
  // Rectangular 1F RC arcade piers along SOUTH (+Z = +10.75) & EAST (+X = +11.75) (matches 1942 photo — square RC piers!)
  for (let x = -11.4; x <= 7.8; x += 3.84) {
    addBox(kiku, track, 0.88, 4.6, 0.92, x, 2.3, 10.75, mats.pbr.washedTerrazzo);
    addBox(kiku, track, 0.98, 0.72, 1.02, x, 0.36, 10.75, baseDarkMat);
  }
  for (let z = -10.4; z <= 6.8; z += 3.44) {
    addBox(kiku, track, 0.92, 4.6, 0.88, 11.75, 2.3, z, mats.pbr.washedTerrazzo);
    addBox(kiku, track, 1.02, 0.72, 0.98, 11.75, 0.36, z, baseDarkMat);
  }

  // 2F–5F Main 20.5m Commercial Volume (warm Beitou ochre tile + horizontal cream stone stringcourses)
  addBox(kiku, track, 24.4, 16.4, 22.4, 0, 12.7, 0, ochreWalls);
  for (let f = 0; f < 4; f++) {
    const fy = 6.4 + f * 3.8;
    // Crisp projecting Art Deco cream stone lintel/spandrel stringcourse
    addBox(kiku, track, 25.0, 0.34, 23.0, 0, fy - 1.2, 0, mats.pbr.whiteStoneBand);
    // Individual recessed multi-pane window bays along South (+Z) and North (-Z)
    for (let bx = -9.6; bx <= 6.4; bx += 3.2) {
      addBox(kiku, track, 2.05, 2.15, 0.2, bx, fy, 11.22, frameDarkMat);
      addBox(kiku, track, 1.82, 1.92, 0.24, bx, fy, 11.24, mats.windowWarmNight);
      addBox(kiku, track, 0.08, 1.96, 0.28, bx, fy, 11.26, frameDarkMat);
      addBox(kiku, track, 1.9, 1.9, 0.22, bx, fy, -11.22, mats.windowDay);
    }
    // Individual recessed multi-pane window bays along East (+X, Bo'ai Rd) and West (-X)
    for (let bz = -8.8; bz <= 5.2; bz += 3.5) {
      addBox(kiku, track, 0.2, 2.15, 2.15, 12.22, fy, bz, frameDarkMat);
      addBox(kiku, track, 0.24, 1.92, 1.92, 12.24, fy, bz, mats.windowWarmNight);
      addBox(kiku, track, 0.28, 1.96, 0.08, 12.26, fy, bz, frameDarkMat);
      addBox(kiku, track, 0.22, 1.9, 1.9, -12.22, fy, bz, mats.windowDay);
    }
  }
  // Vertical corner & bay pilasters giving authentic 1932 rhythm
  for (const px of [-11.8, -8.0, -4.8, -1.6, 1.6, 4.8, 8.0]) {
    addBox(kiku, track, 0.52, 16.6, 0.35, px, 12.8, 11.24, mats.pbr.washedTerrazzo);
  }
  for (const pz of [-10.6, -7.0, -3.5, 0.0, 3.5, 7.0]) {
    addBox(kiku, track, 0.35, 16.6, 0.52, 12.24, 12.8, pz, mats.pbr.washedTerrazzo);
  }
  // 5F Cantilevered Art Deco Cornice & Terrace Parapet
  addBox(kiku, track, 25.8, 0.95, 23.8, 0, 21.2, 0, mats.pbr.whiteStoneBand);
  addBox(kiku, track, 24.8, 0.72, 22.8, 0, 22.0, 0, mats.pbr.washedTerrazzo);

  // CHAMFERED SOUTHEAST CORNER GRAND ENTRANCE SHAFT (facing Bo'ai × Hengyang intersection = +X, +Z!)
  const cornerBay = new THREE.Group();
  cornerBay.position.set(10.85, 0, 9.95);
  cornerBay.rotation.y = Math.PI / 4; // Local +Z points directly SE (+X, +Z)!
  addBox(cornerBay, track, 7.2, 22.4, 4.6, 0, 11.2, 0, mats.pbr.washedTerrazzo);
  // 1F Grand Entrance opening + `行商元菊` gold-on-black lintel plaque!
  addBox(cornerBay, track, 4.6, 3.2, 0.32, 0, 1.75, 2.28, mats.windowWarmNight);
  addBox(cornerBay, track, 5.2, 0.85, 0.2, 0, 3.85, 2.36, lintelMat);
  // 2F–5F triple-band chamfer windows
  for (let f = 0; f < 4; f++) {
    const fy = 6.4 + f * 3.8;
    addBox(cornerBay, track, 4.4, 2.15, 0.25, 0, fy, 2.28, frameDarkMat);
    addBox(cornerBay, track, 4.1, 1.9, 0.3, 0, fy, 2.3, mats.windowWarmNight);
    addBox(cornerBay, track, 0.14, 1.95, 0.34, -1.35, fy, 2.32, frameDarkMat);
    addBox(cornerBay, track, 0.14, 1.95, 0.34, 1.35, fy, 2.32, frameDarkMat);
    addBox(cornerBay, track, 7.5, 0.34, 4.85, 0, fy - 1.2, 0, mats.pbr.whiteStoneBand);
  }
  // Stepped corner parapet crown
  addBox(cornerBay, track, 7.8, 0.85, 5.0, 0, 21.3, 0, mats.pbr.whiteStoneBand);
  kiku.add(cornerBay);

  // 6F Setback Glazed Sky Dining Gallery (菊元食堂 — continuous wraparound glazing!)
  addBox(kiku, track, 18.4, 3.8, 16.4, -0.8, 23.9, -0.8, ochreWalls);
  addBox(kiku, track, 18.9, 2.05, 13.8, -0.8, 24.0, -0.8, mats.windowWarmNight);
  addBox(kiku, track, 15.8, 2.05, 16.9, -0.8, 24.0, -0.8, mats.windowWarmNight);
  addBox(kiku, track, 19.2, 0.65, 17.2, -0.8, 26.0, -0.8, mats.pbr.whiteStoneBand);

  // 7F Iconic Crown Penthouse (`七重天`) + Circular `榮` Crest Medallion Facing SE + Flagpole (reaching 34m!)
  const crown = new THREE.Group();
  crown.position.set(2.4, 26.3, 2.0);
  addBox(crown, track, 10.6, 4.2, 10.6, 0, 2.1, 0, mats.pbr.washedTerrazzo);
  addBox(crown, track, 11.0, 2.1, 8.0, 0, 2.2, 0, mats.windowWarmNight);
  addBox(crown, track, 8.0, 2.1, 11.0, 0, 2.2, 0, mats.windowWarmNight);
  addBox(crown, track, 11.4, 0.6, 11.4, 0, 4.4, 0, mats.pbr.whiteStoneBand);
  // Circular golden-bronze `榮` medallion proudly mounted atop SE corner of 7F crown (verified in 1942 photo & 2024 model!)
  const crestHolder = new THREE.Group();
  crestHolder.position.set(5.1, 5.8, 5.1);
  crestHolder.rotation.y = Math.PI / 4;
  const crestPed = addBox(crestHolder, track, 2.6, 1.2, 0.8, 0, -1.2, -0.1, mats.pbr.washedTerrazzo);
  void crestPed;
  const crestRing = new THREE.Mesh(track(new THREE.CylinderGeometry(1.95, 1.95, 0.36, 20)), bronzeEmblemMat);
  crestRing.rotation.x = Math.PI / 2;
  crestHolder.add(crestRing);
  const crestDisc = new THREE.Mesh(track(new THREE.CylinderGeometry(1.62, 1.62, 0.42, 20)), crestMat);
  crestDisc.rotation.x = Math.PI / 2;
  crestHolder.add(crestDisc);
  crown.add(crestHolder);
  const mast = new THREE.Mesh(track(new THREE.CylinderGeometry(0.08, 0.16, 5.4, 8)), mats.darkIron);
  mast.position.set(0, 7.2, 0);
  crown.add(mast);
  kiku.add(crown);

  return kiku;
}

/**
 * PHASE 3.8 — SAKAEMACHI "TAIHOKU GINZA" INDIVIDUALLY CRAFTED HERITAGE ROW (榮町通精緻商號街屋群)
 * Replaces generic boxes along Hengyang Rd (z = 610, x = -496..-396 & -364..-264) with individually
 * styled 1930s Sakaemachi merchant houses (辻利茶舖、新高堂、榮町時計店、盛進商行、洋品百貨),
 * every facade facing directly onto Sakaemachi with arched/pillared 3.64m 亭仔腳 arcades & bespoke gables!
 */
export function buildSakaemachiHeritageRow(
  mats: MaterialLibrary,
  archTex: DedicatedArchiveTextures,
  track: TrackGeoFn
): THREE.Group {
  const group = new THREE.Group();
  group.name = 'sakaemachi_taihoku_ginza_heritage_row';

  const palettes: Array<THREE.Material[]> = [
    [archTex.station2ndBrick, archTex.station2ndBrick, mats.photo.kawaraRoof, mats.photo.kawaraRoof, archTex.station2ndBrick, archTex.station2ndBrick],
    [archTex.osakaOchreTile, archTex.osakaOchreTile, mats.pbr.washedTerrazzo, mats.pbr.washedTerrazzo, archTex.osakaOchreTile, archTex.osakaOchreTile],
    [mats.pbr.washedTerrazzo, mats.pbr.washedTerrazzo, mats.photo.kawaraRoof, mats.photo.kawaraRoof, mats.pbr.washedTerrazzo, mats.pbr.washedTerrazzo],
    [archTex.guestHouseStucco, archTex.guestHouseStucco, mats.pbr.mansardSlate, mats.pbr.mansardSlate, archTex.guestHouseStucco, archTex.guestHouseStucco],
  ];

  // Both North side (z = 593.5, arcade flush at z=601) and South side (z = 626.5, arcade flush at z=619) of Sakaemachi!
  const shopSpecs: Array<{
    x: number;
    z: number;
    facingZ: 1 | -1;
    w: number;
    h: number;
    style: number;
    roofType: 'curved' | 'triangle' | 'artdeco' | 'mansard';
  }> = [
    // North frontage (between Bo'ai Rd & Chongqing S. Rd)
    { x: -492, z: 593.5, facingZ: 1, w: 15.6, h: 12.8, style: 0, roofType: 'mansard' },
    { x: -476, z: 593.5, facingZ: 1, w: 15.6, h: 11.4, style: 1, roofType: 'curved' },
    { x: -460, z: 593.5, facingZ: 1, w: 15.6, h: 13.6, style: 2, roofType: 'artdeco' },
    { x: -444, z: 593.5, facingZ: 1, w: 15.6, h: 11.8, style: 0, roofType: 'triangle' },
    { x: -428, z: 593.5, facingZ: 1, w: 15.6, h: 12.2, style: 3, roofType: 'curved' },
    { x: -412, z: 593.5, facingZ: 1, w: 15.6, h: 14.0, style: 1, roofType: 'artdeco' },
    // South frontage (East of Kikumoto toward Chongqing S. Rd)
    { x: -482, z: 626.5, facingZ: -1, w: 15.6, h: 11.6, style: 2, roofType: 'curved' },
    { x: -466, z: 626.5, facingZ: -1, w: 15.6, h: 13.2, style: 0, roofType: 'mansard' },
    { x: -450, z: 626.5, facingZ: -1, w: 15.6, h: 11.2, style: 1, roofType: 'triangle' },
    { x: -434, z: 626.5, facingZ: -1, w: 15.6, h: 12.6, style: 3, roofType: 'curved' },
    { x: -418, z: 626.5, facingZ: -1, w: 15.6, h: 11.8, style: 0, roofType: 'triangle' },
    { x: -402, z: 626.5, facingZ: -1, w: 15.6, h: 13.8, style: 2, roofType: 'artdeco' },
    // East block (Chongqing S. Rd -> Huaining St)
    { x: -354, z: 593.5, facingZ: 1, w: 16.0, h: 12.6, style: 0, roofType: 'curved' },
    { x: -338, z: 593.5, facingZ: 1, w: 16.0, h: 11.4, style: 1, roofType: 'artdeco' },
    { x: -322, z: 593.5, facingZ: 1, w: 16.0, h: 13.2, style: 3, roofType: 'mansard' },
    { x: -354, z: 626.5, facingZ: -1, w: 16.0, h: 12.0, style: 1, roofType: 'triangle' },
    { x: -338, z: 626.5, facingZ: -1, w: 16.0, h: 13.4, style: 0, roofType: 'curved' },
    { x: -322, z: 626.5, facingZ: -1, w: 16.0, h: 11.8, style: 2, roofType: 'artdeco' },
  ];

  for (const s of shopSpecs) {
    const sg = new THREE.Group();
    sg.position.set(s.x, 0, s.z);
    if (s.facingZ === -1) sg.rotation.y = Math.PI; // Local +Z always faces outward onto Sakaemachi!

    const wallMat = palettes[s.style];
    const depth = 15.0;
    // Recessed 1F shopfront behind 3.64m statutory 亭仔腳 arcade
    addBox(sg, track, s.w - 0.3, 4.0, depth - 3.64, 0, 2.0, -1.82, mats.pbr.hinokiTimber);
    addBox(sg, track, s.w * 0.76, 2.5, 0.25, 0, 2.1, depth / 2 - 3.6, mats.windowWarmNight);
    // Extruded arched or pillared arcade along street curb (local z = +depth/2)
    if (s.roofType === 'artdeco') {
      for (const px of [-s.w * 0.45, -s.w * 0.15, s.w * 0.15, s.w * 0.45]) {
        addBox(sg, track, 0.72, 4.1, 0.72, px, 2.05, depth / 2 - 0.4, mats.pbr.whiteStoneBand);
      }
    } else {
      const arch = new THREE.Mesh(
        track(createArchedWallGeo(s.w, 4.1, 0.85, 3, 3.3, 1.75)),
        wallMat[0]
      );
      arch.position.set(0, 0, depth / 2 - 0.42);
      sg.add(arch);
    }

    // Upper 2F–3F main masonry body overhanging arcade
    const upperH = s.h - 4.0;
    addBox(sg, track, s.w - 0.12, upperH, depth, 0, 4.0 + upperH / 2, 0, wallMat);
    addBox(sg, track, s.w + 0.15, 0.45, depth + 0.4, 0, 4.15, 0, mats.pbr.whiteStoneBand);
    addBox(sg, track, s.w + 0.25, 0.55, depth + 0.5, 0, s.h + 0.1, 0, mats.pbr.whiteStoneBand);

    // Sculpted upper balcony/windows facing Sakaemachi
    for (const wx of [-s.w * 0.3, 0, s.w * 0.3]) {
      addBox(sg, track, 2.0, 2.4, 0.35, wx, 6.8, depth / 2 + 0.08, mats.windowWarmNight);
      addBox(sg, track, 2.3, 0.25, 0.55, wx, 5.5, depth / 2 + 0.18, mats.pbr.whiteStoneBand);
      if (s.h >= 12.2) {
        addBox(sg, track, 1.9, 2.1, 0.35, wx, 10.2, depth / 2 + 0.08, mats.windowDay);
      }
    }

    // Distinct architectural roofline per shop
    if (s.roofType === 'curved' || s.roofType === 'triangle') {
      const ped = new THREE.Mesh(
        track(createBaroquePedimentGeo(s.w * 0.72, 2.6, 0.65, s.roofType)),
        mats.pbr.whiteStoneBand
      );
      ped.position.set(0, s.h + 0.25, depth / 2 - 0.2);
      sg.add(ped);
      const roof = new THREE.Mesh(
        track(createGabledRoofGeo(depth - 1.4, 2.6, s.w - 0.3)),
        mats.photo.kawaraRoof
      );
      roof.rotation.y = Math.PI / 2;
      roof.position.set(0, s.h + 0.1, -0.4);
      sg.add(roof);
    } else if (s.roofType === 'mansard') {
      const manGeo = track(new THREE.CylinderGeometry(0.42, 0.71, 3.2, 4));
      manGeo.rotateY(Math.PI / 4);
      const man = new THREE.Mesh(manGeo, mats.pbr.mansardSlate);
      man.scale.set(s.w * 0.98, 1.0, depth * 0.96);
      man.position.set(0, s.h + 1.7, 0);
      sg.add(man);
      addBox(sg, track, 2.2, 2.0, 1.8, 0, s.h + 1.4, depth / 2 - 1.4, mats.pbr.whiteStoneBand);
      addBox(sg, track, 1.4, 1.4, 0.25, 0, s.h + 1.4, depth / 2 - 0.45, mats.windowWarmNight);
    } else {
      // Stepped 1930s Art Deco parapet crown
      addBox(sg, track, s.w * 0.68, 1.8, 0.85, 0, s.h + 1.0, depth / 2 - 0.3, mats.pbr.whiteStoneBand);
      addBox(sg, track, s.w * 0.38, 1.2, 0.9, 0, s.h + 2.2, depth / 2 - 0.3, mats.pbr.whiteStoneBand);
    }

    group.add(sg);
  }

  return group;
}
