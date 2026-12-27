import * as THREE from 'three';
import type { MaterialLibrary } from '../materials';
import type { DedicatedArchiveTextures } from '../photoTextureStitcher';
import {
  createArchedWallGeo,
  createBaroquePedimentGeo,
  createGabledRoofGeo,
  createRibbedDomeGroup,
  createTruncatedMansardGeo,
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
 * PHASE 5.1 (v2.0) — TAIHOKU PREFECTURAL HALL (1915 臺北州廳 / 監察院)
 * Proportionally recalibrated directly from prefectural_hall_1915.jpg:
 * - Total dome apex ~25.2m (~2.2x wing cornice 11.4m), fixing v1.0's oversized 36.7m distortion.
 * - Broad saucer/hemispherical oxidized-copper dome ringed by 12 oval stone-framed oculi.
 * - Flat-roofed 1F classical portico with paired Tuscan/Doric columns + balustrade terrace.
 * - Removed oversized triangular pediment blocking drum; authentic Baroque scroll buttress dormers.
 * - Twin compact red-brick/white-band domed flanking turrets (~17.5m) + outer South wing turret.
 * - Deeply recessed 2F colonnaded L-wings with true truncated slate Mansard roofs & end pavilions.
 */
export function buildPrefecturalHallDetailed(
  mats: MaterialLibrary,
  archTex: DedicatedArchiveTextures,
  track: TrackGeoFn,
  trackMat: <T extends THREE.Material>(m: T) => T
): THREE.Group {
  const prefHall = new THREE.Group();
  prefHall.name = 'taipei_prefecture_hall_detailed';
  prefHall.rotation.y = -TAIHOKU_OBLIQUE_RAD;

  const brickWalls = [
    archTex.prefecturalTatsunoBrick,
    archTex.prefecturalTatsunoBrick,
    archTex.mansardSlateCrisp,
    archTex.mansardSlateCrisp,
    archTex.prefecturalTatsunoBrick,
    archTex.prefecturalTatsunoBrick,
  ];
  const creamStone = archTex.rusticatedCreamStone;
  const smoothStone = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#E3DDD0'),
      roughness: 0.72,
      metalness: 0.03,
    })
  );
  const copperMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#4B6A5F'),
      roughness: 0.46,
      metalness: 0.38,
    })
  );

  // Helper: rhythmic arched 1F brick arcade + recessed 2F paired-column veranda along a wing
  const addWingDetails = (
    parent: THREE.Group,
    length: number,
    bays: number,
    isEastWing: boolean
  ) => {
    const start = -length * 0.5 + 3.0;
    const step = (length - 6.0) / Math.max(1, bays - 1);
    const colGeo = track(new THREE.CylinderGeometry(0.24, 0.28, 4.7, 10));
    const capGeo = track(new THREE.BoxGeometry(0.68, 0.3, 0.68));
    for (let i = 0; i < bays; i++) {
      const p = start + i * step;
      // 1F window glazing + white keystone trim
      if (isEastWing) {
        addBox(parent, track, 2.0, 2.7, 0.35, p, 2.7, -8.35, mats.windowDay);
        addBox(parent, track, 2.35, 0.3, 0.45, p, 4.15, -8.4, smoothStone);
        // 2F deeply recessed gallery window & balustrade railing
        addBox(parent, track, 2.3, 3.8, 0.35, p, 8.2, -6.2, mats.windowDay);
        addBox(parent, track, step * 0.78, 0.85, 0.32, p, 6.25, -8.1, smoothStone);
        // Paired white columns framing each colonnade bay
        for (const off of [-step * 0.46, step * 0.46]) {
          const cx = p + off;
          if (Math.abs(cx) > length * 0.5 - 0.5) continue;
          const col = new THREE.Mesh(colGeo, smoothStone);
          col.position.set(cx, 8.35, -8.05);
          parent.add(col);
          const cap = new THREE.Mesh(capGeo, smoothStone);
          cap.position.set(cx, 10.72, -8.05);
          parent.add(cap);
        }
        // Stepped parapet dormer block above cornice every other bay
        if (i % 2 === 1) {
          addBox(parent, track, 3.0, 1.45, 0.85, p, 12.15, -8.1, smoothStone);
        }
      } else {
        addBox(parent, track, 0.35, 2.7, 2.0, -8.35, 2.7, p, mats.windowDay);
        addBox(parent, track, 0.45, 0.3, 2.35, -8.4, 4.15, p, smoothStone);
        addBox(parent, track, 0.35, 3.8, 2.3, -6.2, 8.2, p, mats.windowDay);
        addBox(parent, track, 0.32, 0.85, step * 0.78, -8.1, 6.25, p, smoothStone);
        for (const off of [-step * 0.46, step * 0.46]) {
          const cz = p + off;
          if (Math.abs(cz) > length * 0.5 - 0.5) continue;
          const col = new THREE.Mesh(colGeo, smoothStone);
          col.position.set(-8.05, 8.35, cz);
          parent.add(col);
          const cap = new THREE.Mesh(capGeo, smoothStone);
          cap.position.set(-8.05, 10.72, cz);
          parent.add(cap);
        }
        if (i % 2 === 1) {
          addBox(parent, track, 0.85, 1.45, 3.0, -8.1, 12.15, p, smoothStone);
        }
      }
    }
  };

  // 1. East Wing (along Zhongxiao E. Rd, x = +8..+60, cornice 11.4m)
  const eastWing = new THREE.Group();
  eastWing.position.set(34, 0, -14);
  addBox(eastWing, track, 52, 1.15, 16.6, 0, 0.58, 0, mats.pbr.andesiteStone);
  addBox(eastWing, track, 52, 4.5, 16.0, 0, 3.4, 0, brickWalls);
  // Recessed 2F inner wall creating authentic deep dark colonnade shadow
  addBox(eastWing, track, 52, 5.4, 12.2, 0, 8.4, 1.9, brickWalls);
  addBox(eastWing, track, 53.0, 0.55, 17.0, 0, 5.65, 0, creamStone);
  addBox(eastWing, track, 53.4, 0.78, 17.4, 0, 11.2, 0, creamStone);
  const eastArcade = new THREE.Mesh(
    track(createArchedWallGeo(48, 5.2, 0.9, 8, 3.1, 2.0)),
    archTex.prefecturalTatsunoBrick
  );
  eastArcade.position.set(0, 0.4, -7.9);
  eastWing.add(eastArcade);
  addWingDetails(eastWing, 48, 8, true);
  const eastMansard = new THREE.Mesh(
    track(createTruncatedMansardGeo(52.8, 16.8, 46.5, 10.6, 3.0)),
    archTex.mansardSlateCrisp
  );
  eastMansard.position.set(0, 11.55, 0);
  eastWing.add(eastMansard);
  prefHall.add(eastWing);

  // East Terminal Mansard End Pavilion (cornice 12.4m, Mansard apex 16.0m)
  addBox(prefHall, track, 13.5, 1.2, 18.6, 61, 0.6, -14, mats.pbr.andesiteStone);
  addBox(prefHall, track, 13.2, 11.2, 18.0, 61, 6.8, -14, brickWalls);
  addBox(prefHall, track, 14.2, 0.85, 19.0, 61, 12.45, -14, creamStone);
  addBox(prefHall, track, 5.4, 4.6, 2.4, 61, 2.3, -23.6, creamStone);
  addBox(prefHall, track, 3.0, 3.2, 2.6, 61, 1.8, -23.7, mats.windowDay);
  const eastEndCap = new THREE.Mesh(
    track(createTruncatedMansardGeo(13.8, 18.6, 8.2, 12.8, 3.2)),
    archTex.mansardSlateCrisp
  );
  eastEndCap.position.set(61, 12.85, -14);
  prefHall.add(eastEndCap);
  const eastEndFinial = new THREE.Mesh(track(new THREE.CylinderGeometry(0.06, 0.14, 1.4, 6)), mats.darkIron);
  eastEndFinial.position.set(61, 16.6, -14);
  prefHall.add(eastEndFinial);

  // 2. South Wing (along Zhongshan S. Rd, z = +8..+60, cornice 11.4m)
  const southWing = new THREE.Group();
  southWing.position.set(-14, 0, 34);
  addBox(southWing, track, 16.6, 1.15, 52, 0, 0.58, 0, mats.pbr.andesiteStone);
  addBox(southWing, track, 16.0, 4.5, 52, 0, 3.4, 0, brickWalls);
  addBox(southWing, track, 12.2, 5.4, 52, 1.9, 8.4, 0, brickWalls);
  addBox(southWing, track, 17.0, 0.55, 53.0, 0, 5.65, 0, creamStone);
  addBox(southWing, track, 17.4, 0.78, 53.4, 0, 11.2, 0, creamStone);
  const southArcade = new THREE.Mesh(
    track(createArchedWallGeo(48, 5.2, 0.9, 8, 3.1, 2.0)),
    archTex.prefecturalTatsunoBrick
  );
  southArcade.rotation.y = Math.PI / 2;
  southArcade.position.set(-7.9, 0.4, 0);
  southWing.add(southArcade);
  addWingDetails(southWing, 48, 8, false);
  const southMansard = new THREE.Mesh(
    track(createTruncatedMansardGeo(16.8, 52.8, 10.6, 46.5, 3.0)),
    archTex.mansardSlateCrisp
  );
  southMansard.position.set(0, 11.55, 0);
  southWing.add(southMansard);
  prefHall.add(southWing);

  // South Terminal Mansard End Pavilion (cornice 12.4m, apex 16.0m)
  addBox(prefHall, track, 18.6, 1.2, 13.5, -14, 0.6, 61, mats.pbr.andesiteStone);
  addBox(prefHall, track, 18.0, 11.2, 13.2, -14, 6.8, 61, brickWalls);
  addBox(prefHall, track, 19.0, 0.85, 14.2, -14, 12.45, 61, creamStone);
  addBox(prefHall, track, 2.4, 4.6, 5.4, -23.6, 2.3, 61, creamStone);
  addBox(prefHall, track, 2.6, 3.2, 3.0, -23.7, 1.8, 61, mats.windowDay);
  const southEndCap = new THREE.Mesh(
    track(createTruncatedMansardGeo(18.6, 13.8, 12.8, 8.2, 3.2)),
    archTex.mansardSlateCrisp
  );
  southEndCap.position.set(-14, 12.85, 61);
  prefHall.add(southEndCap);

  // Outer South-Wing Corner Domed Turret (visible at far right of prefectural_hall_1915.jpg!)
  const addBrickTurret = (parent: THREE.Group, tx: number, tz: number, r: number, totalApexH: number) => {
    const shaft = new THREE.Mesh(
      track(new THREE.CylinderGeometry(r, r * 1.04, 11.2, 16)),
      archTex.prefecturalTatsunoBrick
    );
    shaft.position.set(tx, 5.6, tz);
    parent.add(shaft);
    const belt1 = new THREE.Mesh(track(new THREE.CylinderGeometry(r * 1.08, r * 1.08, 0.45, 16)), smoothStone);
    belt1.position.set(tx, 5.5, tz);
    parent.add(belt1);
    const belvedere = new THREE.Mesh(
      track(new THREE.CylinderGeometry(r * 0.96, r * 0.98, 2.9, 16)),
      creamStone
    );
    belvedere.position.set(tx, 12.65, tz);
    parent.add(belvedere);
    for (let wi = 0; wi < 6; wi++) {
      const a = (wi / 6) * Math.PI * 2;
      const win = new THREE.Mesh(track(new THREE.BoxGeometry(r * 0.34, 1.45, 0.26)), mats.windowDay);
      win.position.set(tx + Math.cos(a) * (r * 0.96), 12.6, tz + Math.sin(a) * (r * 0.96));
      win.rotation.y = -a + Math.PI / 2;
      parent.add(win);
    }
    const cornice = new THREE.Mesh(track(new THREE.CylinderGeometry(r * 1.12, r * 1.02, 0.55, 16)), smoothStone);
    cornice.position.set(tx, 14.3, tz);
    parent.add(cornice);
    const domeH = Math.max(2.1, totalApexH - 14.6);
    const domePts: THREE.Vector2[] = [];
    for (let i = 0; i <= 10; i++) {
      const ang = (i / 10) * (Math.PI * 0.5);
      domePts.push(new THREE.Vector2(Math.max(0.08, Math.cos(ang) * r * 0.98), Math.sin(ang) * domeH));
    }
    const dome = new THREE.Mesh(track(new THREE.LatheGeometry(domePts, 20)), copperMat);
    dome.position.set(tx, 14.55, tz);
    parent.add(dome);
    const fin = new THREE.Mesh(track(new THREE.SphereGeometry(0.24, 8, 8)), smoothStone);
    fin.position.set(tx, 14.55 + domeH + 0.2, tz);
    parent.add(fin);
  };
  addBrickTurret(prefHall, -21.2, 65.5, 3.3, 16.9);

  // 3. 45° NW BAROQUE CREAM-STONE ROTUNDA PAVILION (exact prefectural_hall_1915.jpg, apex 25.2m!)
  const cornerPav = new THREE.Group();
  cornerPav.position.set(-9.5, 0, -9.5);
  cornerPav.rotation.y = Math.PI / 4;

  // Rusticated base & 2F cream-stone Palladian main body
  addBox(cornerPav, track, 22.0, 1.15, 18.0, 0, 0.58, 0, mats.pbr.andesiteStone);
  addBox(cornerPav, track, 21.6, 11.45, 17.4, 0, 6.88, 0, creamStone);
  addBox(cornerPav, track, 22.6, 0.72, 18.4, 0, 12.9, 0, smoothStone);

  // 1F Flat-Roofed Classical Portico (z = -12.2, balustrade terrace at y = 5.45..6.35)
  addBox(cornerPav, track, 18.6, 0.65, 6.8, 0, 0.32, -12.0, mats.pbr.andesiteStone);
  addBox(cornerPav, track, 18.4, 0.72, 6.6, 0, 5.15, -12.0, smoothStone);
  addBox(cornerPav, track, 18.4, 0.85, 0.42, 0, 5.92, -15.05, smoothStone);
  for (const sx of [-8.8, 8.8]) {
    addBox(cornerPav, track, 0.42, 0.85, 6.2, sx, 5.92, -12.0, smoothStone);
    // Outer square rusticated portico piers
    addBox(cornerPav, track, 1.35, 4.4, 1.35, sx * 0.92, 2.7, -14.5, creamStone);
  }
  // 3 Pairs of Tuscan/Doric stone columns supporting the flat portico entablature
  const lowerColGeo = track(new THREE.CylinderGeometry(0.36, 0.44, 4.3, 14));
  for (const cx of [-6.0, -4.6, -1.6, 1.6, 4.6, 6.0]) {
    const col = new THREE.Mesh(lowerColGeo, smoothStone);
    col.position.set(cx, 2.75, -14.5);
    cornerPav.add(col);
  }
  // Recessed grand entrance doors behind portico
  addBox(cornerPav, track, 4.2, 4.0, 0.5, 0, 2.6, -8.75, mats.darkIron);
  for (const ex of [-5.2, 5.2]) {
    addBox(cornerPav, track, 2.4, 3.6, 0.45, ex, 2.6, -8.75, mats.windowDay);
  }

  // 2F Arched Palladian Windows & Paired Corinthian Columns (NO oversized triangular pediment!)
  const upperColGeo = track(new THREE.CylinderGeometry(0.32, 0.38, 6.2, 12));
  for (const wx of [-4.2, 0, 4.2]) {
    addBox(cornerPav, track, 2.35, 4.4, 0.4, wx, 8.9, -8.72, mats.windowWarmNight);
    const archTop = new THREE.Mesh(track(new THREE.CylinderGeometry(1.18, 1.18, 0.44, 16)), smoothStone);
    archTop.rotation.x = Math.PI / 2;
    archTop.position.set(wx, 11.1, -8.72);
    cornerPav.add(archTop);
  }
  for (const cx of [-7.4, -6.2, -2.5, 2.5, 6.2, 7.4]) {
    const col = new THREE.Mesh(upperColGeo, smoothStone);
    col.position.set(cx, 9.5, -9.1);
    cornerPav.add(col);
  }
  // Side wing balustrade connector walls between central rotunda and turrets
  for (const sx of [-9.4, 9.4]) {
    addBox(cornerPav, track, 4.6, 0.85, 0.45, sx, 13.7, -8.7, smoothStone);
  }

  // 3F Attic Stone Drum (r = 8.3m, y = 13.25..16.9m) with 8 windows & 4 Baroque scroll buttress dormers
  const drum = new THREE.Mesh(
    track(new THREE.CylinderGeometry(8.2, 8.45, 3.65, 24)),
    creamStone
  );
  drum.position.set(0, 15.08, -0.5);
  cornerPav.add(drum);
  const drumCornice = new THREE.Mesh(
    track(new THREE.CylinderGeometry(8.75, 8.35, 0.55, 24)),
    smoothStone
  );
  drumCornice.position.set(0, 17.15, -0.5);
  cornerPav.add(drumCornice);
  for (let i = 0; i < 8; i++) {
    const a = (i / 8) * Math.PI * 2;
    const w = new THREE.Mesh(track(new THREE.BoxGeometry(1.75, 2.0, 0.35)), mats.windowDay);
    w.position.set(Math.cos(a) * 8.28, 15.1, -0.5 + Math.sin(a) * 8.28);
    w.rotation.y = -a + Math.PI / 2;
    cornerPav.add(w);
  }
  // 4 Baroque curved-arch scroll buttress accents on diagonal drum corners
  const scrollGeo = track(createBaroquePedimentGeo(3.2, 1.5, 1.2, 'curved'));
  for (let i = 0; i < 4; i++) {
    const a = (i / 4) * Math.PI * 2 + Math.PI / 4;
    const dArch = new THREE.Mesh(scrollGeo, smoothStone);
    dArch.position.set(Math.cos(a) * 8.25, 16.4, -0.5 + Math.sin(a) * 8.25);
    dArch.rotation.y = -a + Math.PI / 2;
    cornerPav.add(dArch);
  }

  // Broad Saucer/Hemispherical Oxidized-Copper Dome (r = 8.0m, domeH = 5.1m => y = 17.4..22.5m)
  const saucerPts: THREE.Vector2[] = [];
  const domeR = 8.0;
  const domeH = 5.1;
  for (let i = 0; i <= 14; i++) {
    const t = i / 14;
    const ang = t * (Math.PI * 0.5);
    const rr = Math.max(0.12, Math.cos(ang) * domeR * (1 + Math.sin(ang * 2) * 0.03));
    const yy = Math.pow(Math.sin(ang), 0.92) * domeH;
    saucerPts.push(new THREE.Vector2(rr, yy));
  }
  const mainDome = new THREE.Mesh(track(new THREE.LatheGeometry(saucerPts, 32)), copperMat);
  mainDome.position.set(0, 17.4, -0.5);
  cornerPav.add(mainDome);

  // 12 subtle raised copper ribs along the broad dome
  const ribPts: THREE.Vector3[] = [];
  for (let i = 0; i <= 8; i++) {
    const ang = (i / 8) * (Math.PI * 0.48);
    ribPts.push(new THREE.Vector3(Math.cos(ang) * (domeR + 0.08), Math.pow(Math.sin(ang), 0.92) * domeH + 0.05, 0));
  }
  const ribGeo = track(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(ribPts), 8, 0.09, 5, false));
  for (let i = 0; i < 12; i++) {
    const rib = new THREE.Mesh(ribGeo, copperMat);
    rib.position.set(0, 17.4, -0.5);
    rib.rotation.y = (i / 12) * Math.PI * 2;
    cornerPav.add(rib);
  }

  // 12 Iconic Oval Cream-Stone Bull's-Eye Oculi (橢圓牛眼窗) ringing the lower dome skirt!
  const oculusFrameGeo = track(new THREE.CylinderGeometry(0.68, 0.72, 0.36, 12));
  oculusFrameGeo.rotateX(Math.PI / 2);
  const oculusGlassGeo = track(new THREE.CylinderGeometry(0.45, 0.45, 0.4, 12));
  oculusGlassGeo.rotateX(Math.PI / 2);
  for (let i = 0; i < 12; i++) {
    const a = (i / 12) * Math.PI * 2;
    const ox = Math.cos(a) * 7.82;
    const oz = -0.5 + Math.sin(a) * 7.82;
    const frame = new THREE.Mesh(oculusFrameGeo, smoothStone);
    frame.scale.set(1.22, 0.84, 1);
    frame.position.set(ox, 18.25, oz);
    frame.rotation.y = -a + Math.PI / 2;
    cornerPav.add(frame);
    const glass = new THREE.Mesh(oculusGlassGeo, mats.windowDay);
    glass.scale.set(1.18, 0.78, 1);
    glass.position.set(ox, 18.25, oz);
    glass.rotation.y = -a + Math.PI / 2;
    cornerPav.add(glass);
  }

  // Delicate small open cupola lantern & lightning finial (apex ~25.2m!)
  const lantern = new THREE.Mesh(track(new THREE.CylinderGeometry(0.95, 1.05, 1.15, 8)), smoothStone);
  lantern.position.set(0, 23.0, -0.5);
  cornerPav.add(lantern);
  const lanternCap = new THREE.Mesh(track(new THREE.SphereGeometry(1.0, 12, 8, 0, Math.PI * 2, 0, Math.PI * 0.5)), copperMat);
  lanternCap.position.set(0, 23.5, -0.5);
  cornerPav.add(lanternCap);
  const spire = new THREE.Mesh(track(new THREE.CylinderGeometry(0.03, 0.07, 1.2, 6)), mats.darkIron);
  spire.position.set(0, 24.8, -0.5);
  cornerPav.add(spire);

  // Twin Flanking Red-Brick & White-Band Domed Corner Turrets (tightly flanking rotunda, apex 17.5m!)
  addBrickTurret(cornerPav, -12.6, -4.0, 3.65, 17.5);
  addBrickTurret(cornerPav, 12.6, -4.0, 3.65, 17.5);

  prefHall.add(cornerPav);
  // Keep unused import warning zero if createRibbedDomeGroup isn't called directly here
  void createRibbedDomeGroup;
  return prefHall;
}

/**
 * PHASE 5.2 — GRADED JAPANESE OFFICIAL DORMITORIES (高等官舍 & 判任官舍)
 * Upgrades the Akashi-chō Senior Official Residence Compound (明石町高等官舍群) with authentic
 * 1930s Japanese colonial residential architecture:
 * - Raised red-brick foundation plinth with cast-iron crawlspace ventilation grilles (抬高紅磚基座＋鑄鐵通氣孔)
 * - Dark brown hinoki rain-clapboard siding (防腐焦油下見板) & timber verandas (縁側)
 * - Hipped Yosemune (寄棟) smoked-black kawara roofs with white plaster ridge caps & Onigawara end-caps (鬼瓦)
 * - Flanking duplex/4-unit Pannin-kan (判任官舍) gabled row quarters + perimeter brick/hinoki garden walls!
 */
export function buildAkashiGradedDormitories(
  mats: MaterialLibrary,
  archTex: DedicatedArchiveTextures,
  track: TrackGeoFn
): THREE.Group {
  const akashi = new THREE.Group();
  akashi.name = 'akashi_graded_official_dormitories';
  akashi.rotation.y = -TAIHOKU_OBLIQUE_RAD;

  const hinokiWalls = [
    mats.photo.hinokiDormWall,
    mats.photo.hinokiDormWall,
    mats.pbr.hinokiTimber,
    mats.pbr.hinokiTimber,
    mats.photo.hinokiDormWall,
    mats.photo.hinokiDormWall,
  ];

  // Compound lush garden ground + perimeter brick estate walls (84m x 68m clears both 青島西路 & 漢口街!)
  addBox(akashi, track, 84, 0.25, 68, 0, 0.12, 0, mats.parkGrass);
  addBox(akashi, track, 84, 1.9, 0.65, 0, 0.95, -34, mats.pbr.tatsunoBrick);
  addBox(akashi, track, 84, 1.9, 0.65, 0, 0.95, 34, mats.pbr.tatsunoBrick);
  addBox(akashi, track, 0.65, 1.9, 68, -42, 0.95, 0, mats.pbr.tatsunoBrick);
  addBox(akashi, track, 0.65, 1.9, 68, 42, 0.95, 0, mats.pbr.tatsunoBrick);

  // A. 2 Senior Official Detached Villas (高等官舍 — Yosemune hipped kawara roofs, raised brick plinth + vents, timber Engawa veranda & porte-cochère)
  const kotoVillas: Array<[number, number, number, number]> = [
    [-21, -15, 24, 15],
    [21, -12, 22, 14],
  ];
  for (const [vx, vz, vw, vd] of kotoVillas) {
    // Raised brick plinth with cast-iron ventilation grilles (抬高紅磚基礎與鑄鐵通氣孔!)
    addBox(akashi, track, vw + 0.5, 0.95, vd + 0.5, vx, 0.48, vz, archTex.dormBrickPlinth);
    // Main hinoki clapboard residence body
    addBox(akashi, track, vw, 3.85, vd, vx, 0.95 + 1.92, vz, hinokiWalls);
    // Shaded wooden Engawa veranda & shoji glow facing south garden
    addBox(akashi, track, vw * 0.72, 2.2, 0.28, vx, 2.2, vz + vd / 2 + 0.12, mats.windowWarmNight);
    addBox(akashi, track, vw * 0.76, 0.22, 1.8, vx, 0.98, vz + vd / 2 + 0.85, mats.pbr.hinokiTimber);

    // Hipped Yosemune (寄棟) black kawara roof (geometry rotated before non-uniform scale!)
    const hipRoofGeo = track(new THREE.CylinderGeometry(vw * 0.28, Math.max(vw, vd) * 0.74, 3.4, 4));
    hipRoofGeo.rotateY(Math.PI / 4);
    const hipRoof = new THREE.Mesh(hipRoofGeo, mats.photo.kawaraRoof);
    hipRoof.scale.set((vw / Math.max(vw, vd)) * 1.12, 1.0, (vd / Math.max(vw, vd)) * 1.15);
    hipRoof.position.set(vx, 4.8 + 1.65, vz);
    akashi.add(hipRoof);
    addBox(akashi, track, vw * 0.56, 0.36, 0.44, vx, 8.15, vz, mats.pbr.whiteStoneBand);
    for (const ox of [-vw * 0.28, vw * 0.28]) {
      addBox(akashi, track, 0.45, 0.75, 0.55, vx + ox, 8.35, vz, mats.photo.kawaraRoof); // 鬼瓦
    }

    // Timber porte-cochère entrance (車寄玄關)
    addBox(akashi, track, 5.4, 0.38, 4.5, vx, 3.7, vz + vd / 2 + 2.1, mats.photo.kawaraRoof);
    for (const px of [-2.1, 2.1]) {
      addBox(akashi, track, 0.36, 3.6, 0.36, vx + px, 1.85, vz + vd / 2 + 3.9, mats.pbr.hinokiTimber);
    }
  }

  // B. 2 Pannin-kan Duplex / Row Official Dormitories (判任官舍 — Gabled Kirizuma rows with raised brick plinth vents & wooden fences)
  const panninRows: Array<[number, number, number, number]> = [
    [-19, 17, 30, 12.5],
    [22, 18, 26, 12.0],
  ];
  for (const [rx, rz, rw, rd] of panninRows) {
    // Raised brick plinth with cast-iron vents
    addBox(akashi, track, rw + 0.4, 0.8, rd + 0.4, rx, 0.4, rz, archTex.dormBrickPlinth);
    addBox(akashi, track, rw, 3.55, rd, rx, 0.8 + 1.78, rz, hinokiWalls);
    const gableRoof = new THREE.Mesh(
      track(createGabledRoofGeo(rd + 2.4, 2.8, rw + 2.2)),
      mats.photo.kawaraRoof
    );
    gableRoof.rotation.y = Math.PI / 2;
    gableRoof.position.set(rx, 4.35, rz);
    akashi.add(gableRoof);
    addBox(akashi, track, rw + 2.3, 0.32, 0.4, rx, 7.2, rz, mats.pbr.whiteStoneBand);
    // Low wooden partition fence separating duplex front yards
    addBox(akashi, track, rw, 1.25, 0.18, rx, 0.65, rz + rd / 2 + 4.2, mats.pbr.hinokiTimber);
  }

  // Lush Japanese Garden Trees (Camphor / Banyan / Pines)
  const gardenTrees: Array<[number, number, number]> = [
    [-38, -28, 6.2], [0, -29, 5.8], [38, -25, 6.5],
    [-36, 2, 5.4], [1, 4, 5.2], [38, 28, 6.8], [-36, 28, 6.0],
  ];
  for (const [tx, tz, r] of gardenTrees) {
    const trunk = new THREE.Mesh(track(new THREE.CylinderGeometry(0.34, 0.52, 4.5, 7)), mats.palmTrunk);
    trunk.position.set(tx, 2.25, tz);
    akashi.add(trunk);
    const crown = new THREE.Mesh(track(new THREE.DodecahedronGeometry(r, 1)), mats.foliageCanopy);
    crown.scale.set(1.18, 0.72, 1.18);
    crown.position.set(tx, 5.6, tz);
    akashi.add(crown);
  }

  return akashi;
}

/**
 * PHASE 5.3 — THREE NEW HERITAGE CAMPUSES & CHURCHES (北二女／立法院、幸町教會／濟南教會、北一女／光復樓!)
 */
export function buildThreeHeritageCampuses(
  mats: MaterialLibrary,
  archTex: DedicatedArchiveTextures,
  track: TrackGeoFn,
  trackMat: <T extends THREE.Material>(m: T) => T
): THREE.Group {
  const group = new THREE.Group();
  group.name = 'three_heritage_campuses_and_church';

  const redSchoolWall = [
    archTex.factoryRedBrick,
    archTex.factoryRedBrick,
    mats.photo.kawaraRoof,
    mats.photo.kawaraRoof,
    archTex.factoryRedBrick,
    archTex.factoryRedBrick,
  ];
  const oliveSchoolMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#8A8F7A'), // Authentic 1933 Beiyinu Guangfu Building pale olive/terrazzo tile
      roughness: 0.72,
      metalness: 0.04,
    })
  );

  // -------------------------------------------------------------------------
  // 1. 臺北州立第二高等女學校（北二女／今立法院） at (308, 436)
  // -------------------------------------------------------------------------
  const beiEr = new THREE.Group();
  beiEr.name = 'taipei_2nd_girls_high_legislative_yuan';
  beiEr.position.set(308, 0, 436);
  beiEr.rotation.y = -0.108;
  addBox(beiEr, track, 104, 0.2, 82, 0, 0.1, 0, mats.parkGrass);
  // Main 2-story U-shaped red-brick classroom wings with white stone arches & black tile roofs
  addBox(beiEr, track, 78, 9.6, 14, 0, 4.8, -26, redSchoolWall);
  addBox(beiEr, track, 14, 9.2, 54, -32, 4.6, 2, redSchoolWall);
  addBox(beiEr, track, 14, 9.2, 54, 32, 4.6, 2, redSchoolWall);
  const beiErArcade = new THREE.Mesh(
    track(createArchedWallGeo(74, 4.6, 1.0, 12, 3.6, 2.0)),
    archTex.factoryRedBrick
  );
  beiErArcade.position.set(0, 0, -18.6);
  beiEr.add(beiErArcade);
  const beiErRoof = new THREE.Mesh(track(createGabledRoofGeo(15.6, 3.4, 80)), mats.photo.kawaraRoof);
  beiErRoof.rotation.y = Math.PI / 2;
  beiErRoof.position.set(0, 9.6, -26);
  beiEr.add(beiErRoof);
  for (const wx of [-32, 32]) {
    const wr = new THREE.Mesh(track(createGabledRoofGeo(15.4, 3.2, 55)), mats.photo.kawaraRoof);
    wr.position.set(wx, 9.2, 2);
    beiEr.add(wr);
  }
  // Central entrance pediment facing West onto Zhongshan S. Rd
  const beiErPed = new THREE.Mesh(track(createBaroquePedimentGeo(13.0, 3.6, 1.2, 'triangle')), mats.pbr.whiteStoneBand);
  beiErPed.rotation.y = -Math.PI / 2;
  beiErPed.position.set(-39.6, 9.2, 2);
  beiEr.add(beiErPed);
  group.add(beiEr);

  // -------------------------------------------------------------------------
  // 2. 臺北幸町教會（今濟南基督長老教會 — 1916 English Gothic Red-Brick Church + Bell Spire!) at (282, 588)
  // -------------------------------------------------------------------------
  const church = new THREE.Group();
  church.name = 'saiwaicho_church_jinan_presbyterian';
  church.position.set(282, 0, 588);
  church.rotation.y = -0.108;
  // Church lawn & stone boundary plinth
  addBox(church, track, 46, 0.22, 34, 0, 0.11, 0, mats.parkGrass);
  addBox(church, track, 28, 1.1, 15.5, 2, 0.55, 0, archTex.northGateStone);
  // Gothic Red-Brick Nave + Steep Slate Pitched Roof + Stone Buttresses & Pointed Lancet Windows
  addBox(church, track, 26, 9.4, 14.0, 2, 5.8, 0, redSchoolWall);
  const naveRoof = new THREE.Mesh(track(createGabledRoofGeo(16.2, 6.4, 27.6)), mats.pbr.mansardSlate);
  naveRoof.rotation.y = Math.PI / 2;
  naveRoof.position.set(2, 10.5, 0);
  church.add(naveRoof);
  // Rhythmic stone Gothic buttresses & stained lancet windows along nave flanks
  for (let bx = -8; bx <= 12; bx += 5.0) {
    for (const sz of [-7.3, 7.3]) {
      addBox(church, track, 0.85, 9.2, 1.15, bx, 5.4, sz, archTex.northGateStone);
    }
    addBox(church, track, 1.8, 4.8, 14.3, bx + 2.5, 6.2, 0, mats.windowWarmNight);
  }
  // West Rose Window Gable facing Zhongshan S. Rd
  const roseWin = new THREE.Mesh(track(new THREE.CylinderGeometry(2.1, 2.1, 0.5, 16)), mats.windowWarmNight);
  roseWin.rotation.z = Math.PI / 2;
  roseWin.position.set(-11.2, 11.4, 0);
  church.add(roseWin);
  // Iconic NW Crenellated English Gothic Bell Tower & Steep Slate Spire (27m!)
  addBox(church, track, 6.2, 18.8, 6.2, -10.5, 9.4, -7.8, redSchoolWall);
  addBox(church, track, 6.7, 1.2, 6.7, -10.5, 19.0, -7.8, archTex.northGateStone);
  const bellSpire = new THREE.Mesh(track(new THREE.ConeGeometry(4.2, 7.8, 4)), mats.pbr.mansardSlate);
  bellSpire.rotation.y = Math.PI / 4;
  bellSpire.position.set(-10.5, 23.4, -7.8);
  church.add(bellSpire);
  // Cross finial atop church spire
  addBox(church, track, 0.16, 2.4, 0.16, -10.5, 28.0, -7.8, mats.darkIron);
  addBox(church, track, 0.16, 0.16, 1.2, -10.5, 28.4, -7.8, mats.darkIron);
  group.add(church);

  // -------------------------------------------------------------------------
  // 3. 臺北州立第一高等女學校（北一女／光復樓 — 1933 Modernist Olive-Terrazzo Campus!) at (-332, 988)
  // -------------------------------------------------------------------------
  const beiYi = new THREE.Group();
  beiYi.name = 'taipei_1st_girls_high_guangfu_hall';
  beiYi.position.set(-332, 0, 988);
  // Campus athletic field & perimeter hedge
  addBox(beiYi, track, 116, 0.2, 86, 0, 0.1, 0, mats.parkGrass);
  // Main 3-story 1933 Modernist U-shaped Guangfu Hall (光復樓 — pale olive grooved tile + curved entrance bay!)
  addBox(beiYi, track, 84, 12.6, 14.5, 0, 6.3, -24, oliveSchoolMat);
  addBox(beiYi, track, 14.5, 12.2, 48, -35, 6.1, 2, oliveSchoolMat);
  addBox(beiYi, track, 14.5, 12.2, 48, 35, 6.1, 2, oliveSchoolMat);
  addBox(beiYi, track, 85.4, 0.85, 15.6, 0, 12.8, -24, mats.pbr.whiteStoneBand);
  // Horizontal classroom ribbon windows across 3 stories
  for (const fy of [3.2, 6.8, 10.4]) {
    addBox(beiYi, track, 78, 1.85, 14.8, 0, fy, -24, mats.windowDay);
    addBox(beiYi, track, 14.8, 1.85, 42, -35, fy, 2, mats.windowDay);
    addBox(beiYi, track, 14.8, 1.85, 42, 35, fy, 2, mats.windowDay);
  }
  // Iconic projecting rounded central Art Deco entrance bay & tall staircase window facing North toward Ketagalan Blvd!
  const centerCyl = new THREE.Mesh(track(new THREE.CylinderGeometry(6.8, 7.0, 15.0, 18)), oliveSchoolMat);
  centerCyl.position.set(0, 7.5, -31.2);
  beiYi.add(centerCyl);
  addBox(beiYi, track, 4.8, 10.2, 2.2, 0, 8.2, -37.2, mats.windowWarmNight);
  const entryCap = new THREE.Mesh(track(new THREE.CylinderGeometry(7.4, 7.2, 0.8, 18)), mats.pbr.whiteStoneBand);
  entryCap.position.set(0, 15.2, -31.2);
  beiYi.add(entryCap);
  group.add(beiYi);

  return group;
}

/**
 * PHASE 5.4 — KABAYAMA FREIGHT STATION (1937 樺山貨物驛本屋與月台倉庫群)
 * Aligned precisely with the 4 steel siding tracks & ballast apron built in urbanBase.ts at (907.7, 254.8)!
 */
export function buildKabayamaFreightStationDetailed(
  mats: MaterialLibrary,
  archTex: DedicatedArchiveTextures,
  track: TrackGeoFn
): THREE.Group {
  const yard = new THREE.Group();
  yard.name = 'kabayama_freight_station_detailed';

  const brickWall = [
    archTex.factoryRedBrick,
    archTex.factoryRedBrick,
    mats.photo.kawaraRoof,
    mats.photo.kawaraRoof,
    archTex.factoryRedBrick,
    archTex.factoryRedBrick,
  ];
  const officeWall = [
    mats.pbr.washedTerrazzo,
    mats.pbr.washedTerrazzo,
    mats.pbr.mansardSlate,
    mats.pbr.mansardSlate,
    mats.pbr.washedTerrazzo,
    mats.pbr.washedTerrazzo,
  ];

  // 1. 1937 Modernist Kabayama Freight Station Main Office Building (樺山貨物驛站房 — west end of siding yard)
  addBox(yard, track, 22, 9.4, 15, -42, 4.7, -22, officeWall);
  addBox(yard, track, 23, 0.65, 16, -42, 9.6, -22, mats.pbr.whiteStoneBand);
  addBox(yard, track, 18, 2.2, 15.4, -42, 6.4, -22, mats.windowWarmNight);
  addBox(yard, track, 16, 0.45, 5.2, -42, 4.2, -13, mats.pbr.whiteStoneBand); // Cantilevered entry canopy

  // 2. Three Long Freight Sheds + Raised Concrete Loading Docks + Covered Railside Canopies along the 4 tracks!
  const shedZs = [-28, -4, 20];
  for (const sz of shedZs) {
    // Raised concrete freight loading platform
    addBox(yard, track, 64, 1.15, 16.4, 8, 0.58, sz, mats.sidewalkStone);
    // Brick & timber freight warehouse body
    addBox(yard, track, 56, 6.2, 12.2, 8, 4.25, sz, brickWall);
    const roof = new THREE.Mesh(track(createGabledRoofGeo(14.8, 3.2, 58)), mats.photo.kawaraRoof);
    roof.rotation.y = Math.PI / 2;
    roof.position.set(8, 7.35, sz);
    yard.add(roof);
    // Trackside overhanging steel-truss rain canopy
    addBox(yard, track, 56, 0.25, 3.6, 8, 5.2, sz + 7.6, mats.pbr.mansardSlate);
  }
  return yard;
}

/**
 * PHASE 5.5 — MAY 31, 1945 GREAT TAIPEI AIR RAID AFTERMATH (1945 大空襲慘況!)
 * Visible ONLY when era === '1945'!
 * Renders historically documented bombed-out charred ruins of:
 *   1. Taiwan Railway Hotel (-146, 166) — completely gutted & burned out
 *   2. Governor-General Office South Wing & Tower (-482, 858) — direct-hit roof breach & heavy fire smoke
 *   3. Civil Affairs Chief Residence / 鳥松閣 (-346, 810) — collapsed rubble
 *   4. Weights & Measures Bureau / 度量衡所 (-348, 906) — shattered brick walls
 *   5. Taiwan Power HQ / 台電總部 (-622, 810) — ruined Baroque brick shell
 * Plus street bomb craters, scattered rubble piles, and rising animated black/grey smoke plumes!
 */
export interface AirRaidAftermathResult {
  group: THREE.Group;
  smokePlumes: Array<{ mesh: THREE.Mesh; basePos: THREE.Vector3; phase: number; maxRise: number }>;
}

export function buildAirRaid1945Aftermath(
  mats: MaterialLibrary,
  track: TrackGeoFn,
  trackMat: <T extends THREE.Material>(m: T) => T,
  smokePuffScale = 1.0
): AirRaidAftermathResult {
  const group = new THREE.Group();
  group.name = 'air_raid_1945_great_taipei_aftermath';
  group.visible = false;

  const charredBrickMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#2E221E'),
      roughness: 0.96,
      metalness: 0.04,
    })
  );
  const rubbleMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#47423D'),
      roughness: 0.95,
      metalness: 0.02,
    })
  );
  const emberMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#B8421B'),
      emissive: new THREE.Color('#FF5A1F'),
      emissiveIntensity: 1.4,
      roughness: 0.85,
    })
  );
  const craterMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: new THREE.Color('#1B1917'),
      roughness: 0.98,
    })
  );
  // Lightweight Lambert smoke/fire materials eliminate expensive PBR BRDF + PMREM + PointLight
  // per-pixel cost across overlapping transparent air-raid smoke plumes!
  const smokeMat = trackMat(
    new THREE.MeshLambertMaterial({
      color: new THREE.Color('#423B36'),
      transparent: true,
      opacity: 0.7,
      depthWrite: false,
    })
  );
  const fireSmokeMat = trackMat(
    new THREE.MeshLambertMaterial({
      color: new THREE.Color('#D8541A'),
      emissive: new THREE.Color('#FF5A16'),
      emissiveIntensity: 1.15,
      transparent: true,
      opacity: 0.76,
      depthWrite: false,
    })
  );

  const smokePlumes: AirRaidAftermathResult['smokePlumes'] = [];
  const smokeGeo = track(new THREE.DodecahedronGeometry(8.4, 1));
  const flameCoreGeo = track(new THREE.DodecahedronGeometry(5.6, 1));
  const rubbleGeo = track(new THREE.DodecahedronGeometry(2.8, 0));

  function addSmokeColumn(x: number, y: number, z: number, puffs: number, maxRise: number) {
    const scaledPuffs = Math.max(3, Math.round(puffs * smokePuffScale));
    // Low glowing fire core at column base
    const flameCore = new THREE.Mesh(flameCoreGeo, fireSmokeMat);
    flameCore.position.set(x, y + 1.5, z);
    group.add(flameCore);
    for (let i = 0; i < scaledPuffs; i++) {
      const m = new THREE.Mesh(smokeGeo, smokeMat);
      m.position.set(x, y + (i / scaledPuffs) * maxRise * 0.85, z);
      group.add(m);
      smokePlumes.push({
        mesh: m,
        basePos: new THREE.Vector3(x, y, z),
        phase: i / scaledPuffs,
        maxRise,
      });
    }
  }

  function addRuinedShell(x: number, z: number, w: number, d: number, maxH: number) {
    const ruin = new THREE.Group();
    ruin.position.set(x, 0, z);
    // Scorched ground pad
    addBox(ruin, track, w + 8, 0.28, d + 8, 0, 0.14, 0, craterMat);
    // Jagged broken perimeter brick walls of uneven height (hollow roofless bombed shell!)
    addBox(ruin, track, w, maxH * 0.65, 1.4, 0, maxH * 0.32, -d / 2, charredBrickMat);
    addBox(ruin, track, w * 0.65, maxH * 0.45, 1.4, -w * 0.16, maxH * 0.22, d / 2, charredBrickMat);
    addBox(ruin, track, 1.4, maxH * 0.82, d * 0.72, -w / 2, maxH * 0.41, -d * 0.1, charredBrickMat);
    addBox(ruin, track, 1.4, maxH * 0.5, d * 0.6, w / 2, maxH * 0.25, d * 0.14, charredBrickMat);
    // Collapsed charcoal rafters & glowing smoldering rubble mounds inside the gutted building
    for (let i = 0; i < 9; i++) {
      const rx = ((i % 3) - 1) * (w * 0.26);
      const rz = (Math.floor(i / 3) - 1) * (d * 0.26);
      const mound = new THREE.Mesh(rubbleGeo, i % 4 === 0 ? emberMat : rubbleMat);
      mound.scale.set(2.2 + (i % 2), 0.7 + (i % 3) * 0.35, 1.8);
      mound.position.set(rx, 1.4, rz);
      ruin.add(mound);
    }
    // Fallen angled charred beam
    const beam = new THREE.Mesh(track(new THREE.BoxGeometry(w * 0.6, 0.55, 0.55)), mats.darkIron);
    beam.position.set(0, 3.2, 0);
    beam.rotation.set(0.25, 0.4, -0.32);
    ruin.add(beam);
    group.add(ruin);
  }

  // 1. Gutted Taiwan Railway Hotel (-140, 182.5) — Direct incendiary & HE hits on May 31, 1945!
  addRuinedShell(-140, 182.5, 50, 36, 11.5);
  addSmokeColumn(-140, 8, 182.5, 8, 72);

  // 2. Destroyed Civil Affairs Chief Residence / 鳥松閣 (-346, 810)
  addRuinedShell(-346, 810, 42, 26, 8.2);
  addSmokeColumn(-346, 6, 810, 6, 62);

  // 3. Destroyed Weights & Measures Bureau / 度量衡所 (-348, 906)
  addRuinedShell(-348, 906, 44, 28, 8.6);
  addSmokeColumn(-348, 6, 906, 6, 56);

  // 4. Destroyed Taiwan Power HQ / 台電總部 (-622, 810)
  addRuinedShell(-622, 810, 50, 42, 12.2);
  addSmokeColumn(-622, 9, 810, 8, 68);

  // 5. Direct-Hit Fire & Roof Breach Overlay on Governor-General Office South Wing & Central Tower (-482, 858)!
  addBox(group, track, 28, 18, 48, -468, 11.5, 886, charredBrickMat);
  addBox(group, track, 16, 6.2, 24, -464, 21.2, 886, emberMat);
  addSmokeColumn(-464, 24, 886, 9, 86);
  addSmokeColumn(-454, 44, 858, 7, 64);

  // 6. Street Bomb Craters & Scattered Debris across Ketagalan Blvd, Omotemachi & Station Plaza!
  const craters: Array<[number, number, number]> = [
    [-392, 856, 6.2],
    [-255, 854, 5.4],
    [-198, 212, 5.2],
    [-380, 560, 4.8],
    [-40, 62, 5.6],
    [-538, 610, 4.6],
    [-460, 760, 5.2],
  ];
  for (const [cx, cz, cr] of craters) {
    const rim = new THREE.Mesh(track(new THREE.TorusGeometry(cr, cr * 0.24, 6, 14)), rubbleMat);
    rim.rotation.x = Math.PI / 2;
    rim.position.set(cx, 0.4, cz);
    group.add(rim);
    const pit = new THREE.Mesh(track(new THREE.CylinderGeometry(cr * 0.85, cr * 0.65, 0.35, 14)), craterMat);
    pit.position.set(cx, 0.2, cz);
    group.add(pit);
  }

  return { group, smokePlumes };
}
