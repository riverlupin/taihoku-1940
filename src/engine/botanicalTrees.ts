import * as THREE from 'three';
import {
  TAIHOKU_OBLIQUE_RAD,
  getEastSansendoX,
  getNorthSansendoZ,
} from './spatialData';

export interface BotanicalTreesResult {
  group: THREE.Group;
  totalTreeCount: number;
  dispose: () => void;
}

/** Deterministic PRNG for organic botanical crown & tilt variation */
function createTreeRng(seed = 193804) {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 0xffffffff;
  };
}

/** Procedural alpha-cutout feathered palm frond CanvasTexture (Roystonea regia pinnae) */
function createPalmFrondTexture(): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 128;
  c.height = 256;
  const ctx = c.getContext('2d');
  if (ctx) {
    ctx.clearRect(0, 0, 128, 256);
    // Central pale rachis spine
    ctx.strokeStyle = '#6f854d';
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.moveTo(64, 254);
    ctx.lineTo(64, 14);
    ctx.stroke();

    // Fine feather leaflets radiating left & right along rachis
    for (let y = 24; y < 246; y += 5) {
      const t = (y - 24) / 222;
      const spread = Math.sin(Math.pow(t, 0.72) * Math.PI) * 58;
      const shade = Math.round(78 + Math.sin(y * 0.4) * 14);
      ctx.strokeStyle = `rgb(${Math.round(shade * 0.62)}, ${shade + 22}, ${Math.round(shade * 0.5)})`;
      ctx.lineWidth = 2.6;

      ctx.beginPath();
      ctx.moveTo(64, y);
      ctx.quadraticCurveTo(64 - spread * 0.55, y - 5, 64 - spread, y + 6);
      ctx.stroke();

      ctx.beginPath();
      ctx.moveTo(64, y);
      ctx.quadraticCurveTo(64 + spread * 0.55, y - 5, 64 + spread, y + 6);
      ctx.stroke();
    }
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

/** Procedural organic leaf-cluster CanvasTexture for broadleaf subtropical canopies */
function createBroadleafTexture(isPoinciana = false): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 128;
  c.height = 128;
  const ctx = c.getContext('2d');
  const rng = createTreeRng(isPoinciana ? 88421 : 55213);
  if (ctx) {
    ctx.clearRect(0, 0, 128, 128);
    // 70 overlapping leaf dabs forming an irregular organic foliage sprig
    for (let i = 0; i < 72; i++) {
      const a = rng() * Math.PI * 2;
      const r = Math.sqrt(rng()) * 46;
      const lx = 64 + Math.cos(a) * r;
      const ly = 64 + Math.sin(a) * r;
      const rx = isPoinciana ? 5 + rng() * 5 : 7 + rng() * 8;
      const ry = isPoinciana ? 2.8 + rng() * 2.5 : 5 + rng() * 6;
      const rot = rng() * Math.PI;

      if (isPoinciana && rng() > 0.8) {
        // Subtle 1938 summer Royal Poinciana flame-red blossom clusters
        ctx.fillStyle = `rgb(${182 + Math.round(rng() * 32)}, ${62 + Math.round(rng() * 24)}, ${40 + Math.round(rng() * 14)})`;
      } else {
        const g = isPoinciana ? 102 + Math.round(rng() * 34) : 80 + Math.round(rng() * 34);
        ctx.fillStyle = `rgb(${Math.round(g * 0.62)}, ${g}, ${Math.round(g * 0.52)})`;
      }
      ctx.save();
      ctx.translate(lx, ly);
      ctx.rotate(rot);
      ctx.beginPath();
      ctx.ellipse(0, 0, rx, ry, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    }
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

/** Build an arched curved frond blade geometry anchored at stem (0,0,0) */
function createArchedFrondGeometry(length = 4.2, width = 1.65): THREE.BufferGeometry {
  const geo = new THREE.PlaneGeometry(width, length, 2, 8);
  const pos = geo.attributes.position;
  for (let i = 0; i < pos.count; i++) {
    const px = pos.getX(i);
    const py = pos.getY(i);
    // Shift so base starts at z = 0 and extends along +Z, arching gracefully upward then drooping
    const t = (py + length / 2) / length; // 0 at stem, 1 at tip
    const zOut = t * length;
    const yArch = Math.sin(t * Math.PI * 0.78) * 1.15 - t * t * 1.45;
    // Slight V-fold along frond width for natural leaf ridge
    const yFold = -Math.abs(px) * 0.16 * (0.4 + 0.6 * t);
    pos.setXYZ(i, px * (1 - t * 0.28), yArch + yFold, zOut);
  }
  geo.computeVertexNormals();
  return geo;
}

/** Build a Royal Palm (大王椰子) smooth concrete-grey swollen trunk via LatheGeometry */
function createRoyalPalmTrunkGeometry(): THREE.BufferGeometry {
  const pts = [
    new THREE.Vector2(0.42, 0.0),
    new THREE.Vector2(0.36, 1.4),
    new THREE.Vector2(0.45, 3.8), // Classic subtle Roystonea belly swell
    new THREE.Vector2(0.38, 6.8),
    new THREE.Vector2(0.28, 9.6),
    new THREE.Vector2(0.24, 10.6),
  ];
  return new THREE.LatheGeometry(pts, 10);
}

/** Build a composite broadleaf tree crown (crossed organic cards + inner shaded mass) */
function createCanopyClusterGeometry(radius: number, flatRatio = 0.72): THREE.BufferGeometry {
  // Use a slightly perturbed low-poly icosahedron merged conceptually via layered instancing
  const geo = new THREE.IcosahedronGeometry(radius, 1);
  const pos = geo.attributes.position;
  for (let i = 0; i < pos.count; i++) {
    const vx = pos.getX(i);
    const vy = pos.getY(i);
    const vz = pos.getZ(i);
    const wave = 1 + 0.16 * Math.sin(vx * 1.8 + vz * 1.4) + 0.1 * Math.cos(vy * 2.2);
    pos.setXYZ(i, vx * wave, vy * flatRatio * wave, vz * wave);
  }
  geo.computeVertexNormals();
  return geo;
}

interface TreePlacement {
  x: number;
  z: number;
  scale: number;
  rotY: number;
}

/**
 * Phase 1 Botanical Street Tree System
 * Strictly follows `street_trees_config` from taipei_1937_1939.json:
 * - 12.0m symmetrical spacing along San-sen-dō boulevards (medians & sidewalks)
 * - 4 historical Taipei subtropical species:
 *   1. 大王椰子 (Roystonea regia) — San-sen-dō central medians & ceremonial park avenues
 *   2. 樟樹 (Cinnamomum camphora) — Boulevard sidewalks & North Gate / Museum perimeter
 *   3. 茄苳 (Bischofia javanica) — East San-sen-dō & Akashi-chō / New Park shade corridors
 *   4. 鳳凰木 (Delonix regia) — South / West San-sen-dō &Ketagalan / New Park warm canopies
 */
export function buildBotanicalStreetTrees(): BotanicalTreesResult {
  const group = new THREE.Group();
  group.name = 'Taipei1938BotanicalTrees';

  const rand = createTreeRng(193807);
  const disposables: THREE.BufferGeometry[] = [];
  const materials: THREE.Material[] = [];
  const textures: THREE.Texture[] = [];

  const trackGeo = <T extends THREE.BufferGeometry>(g: T): T => {
    disposables.push(g);
    return g;
  };
  const trackMat = <T extends THREE.Material>(m: T): T => {
    materials.push(m);
    return m;
  };

  const cosO = Math.cos(TAIHOKU_OBLIQUE_RAD);
  const sinO = Math.sin(TAIHOKU_OBLIQUE_RAD);

  const royalPalms: TreePlacement[] = [];
  const camphors: TreePlacement[] = [];
  const bischofias: TreePlacement[] = [];
  const poincianas: TreePlacement[] = [];

  const spacing = 12.0; // Strictly 12.0m spacing per taipei_1937_1939.json!

  // 1. North San-sen-dō (忠孝西路 / 忠孝東路一段) — Medians: Royal Palms (12m), Sidewalks: Camphor (24m alternating)
  const northSpans: Array<[number, number]> = [
    [-528, -268],
    [-108, 200],
    [296, 860],
  ];
  for (const [xa, xb] of northSpans) {
    let idx = 0;
    for (let x = xa; x <= xb; x += spacing) {
      const cz = getNorthSansendoZ(x);
      // Twin medians: iconic Royal Palms (大王椰子)
      for (const lat of [-10.2, 10.2]) {
        royalPalms.push({
          x: x - sinO * lat,
          z: cz + cosO * lat,
          scale: 0.92 + rand() * 0.22,
          rotY: rand() * Math.PI * 2,
        });
      }
      // Outer sidewalk rhythm every 24m: Camphor (樟樹) alternating with Bischofia (茄苳)
      if (idx % 2 === 0 && x > -510 && x < 780) {
        const list = idx % 4 === 0 ? camphors : bischofias;
        for (const lat of [-22.4, 22.4]) {
          // Keep relocated Station Plaza forecourt (-188, 56) open
          const tx = x - sinO * lat;
          const tz = cz + cosO * lat;
          if (tx > -275 && tx < -100 && tz < 118) continue;
          list.push({
            x: tx,
            z: tz,
            scale: 0.88 + rand() * 0.24,
            rotY: rand() * Math.PI * 2,
          });
        }
      }
      idx++;
    }
  }

  // 2. East San-sen-dō (中山北路三段式折線 / 中山南路) — Medians: Royal Palms (12m), Sidewalks: Camphor & Poinciana
  const eastSpans: Array<[number, number]> = [
    [-940, -560],
    [-510, -96],
    [2, 172],
    [272, 880],
  ];
  for (const [za, zb] of eastSpans) {
    let idx = 0;
    for (let z = za; z <= zb; z += spacing) {
      const cx = getEastSansendoX(z);
      // Exact local perpendicular unit normal for the 3-segment piecewise Zhongshan N./S. Rd!
      const slope = (getEastSansendoX(z + 2) - getEastSansendoX(z - 2)) / 4;
      const invLen = 1 / Math.hypot(1, slope);
      const nx = invLen;
      const nz = -slope * invLen;
      for (const lat of [-10.2, 10.2]) {
        royalPalms.push({
          x: cx + nx * lat,
          z: z + nz * lat,
          scale: 0.94 + rand() * 0.22,
          rotY: rand() * Math.PI * 2,
        });
      }
      if (idx % 2 === 0) {
        const list = z > 420 && idx % 4 === 0 ? poincianas : camphors;
        for (const lat of [-22.4, 22.4]) {
          list.push({
            x: cx + nx * lat,
            z: z + nz * lat,
            scale: 0.9 + rand() * 0.22,
            rotY: rand() * Math.PI * 2,
          });
        }
      }
      idx++;
    }
  }

  // 3. West San-sen-dō (中華路一段 — Railside Camphor + Poinciana Windbreak Corridor)
  for (let z = 140; z <= 860; z += 16) {
    const x = -740 - ((z - 120) / 800) * 90;
    (Math.floor(z / 16) % 2 === 0 ? camphors : poincianas).push({
      x: x + 18,
      z,
      scale: 0.94 + rand() * 0.22,
      rotY: rand() * Math.PI * 2,
    });
  }

  // 4. South Ceremonial Boulevard (凱達格蘭大道) & Governor-General Forecourt Framing
  // Strictly keeps central axial corridor (z = 858, width ±13m) 100% open to showcase the 60m Governor-General Tower!
  for (let x = -380; x <= 360; x += 15) {
    const z = 859.5;
    for (const side of [-14.2, 14.2]) {
      royalPalms.push({
        x,
        z: z + side,
        scale: 0.98 + rand() * 0.16,
        rotY: rand() * Math.PI * 2,
      });
    }
    if (Math.abs(Math.floor(x / 15)) % 2 === 0 && x > -340) {
      for (const side of [-18.5, 18.5]) {
        (x % 30 === 0 ? camphors : bischofias).push({
          x,
          z: z + side,
          scale: 0.92 + rand() * 0.22,
          rotY: rand() * Math.PI * 2,
        });
      }
    }
  }
  // Framing specimen groves flanking the Governor-General Forecourt wings (never blocking the East portico!)
  const govForecourtGroves: Array<[number, number, 'camphor' | 'bischofia' | 'palm']> = [
    [-425, 796, 'bischofia'],
    [-405, 804, 'camphor'],
    [-425, 922, 'bischofia'],
    [-405, 914, 'camphor'],
    [-448, 792, 'palm'],
    [-448, 926, 'palm'],
  ];
  for (const [gx, gz, sp] of govForecourtGroves) {
    const item = { x: gx, z: gz, scale: 1.05 + rand() * 0.18, rotY: rand() * Math.PI * 2 };
    if (sp === 'palm') royalPalms.push(item);
    else if (sp === 'camphor') camphors.push(item);
    else bischofias.push(item);
  }

  // 5. Taipei New Park (臺北新公園 — Rich Multi-Layer Subtropical Grove Framing Museum, Bandstand, Lotus Pond & Sakaemachi West Gate!)
  const parkRing: Array<[number, number, 'palm' | 'bischofia' | 'poinciana' | 'camphor']> = [
    // Museum Forecourt Royal Palm Avenue
    [-258, 594, 'palm'],
    [-236, 594, 'palm'],
    [-214, 594, 'palm'],
    [-186, 594, 'palm'],
    [-164, 594, 'palm'],
    [-142, 594, 'palm'],
    // West Perimeter facing Huaining St & Sakaemachi West Gate (visible directly from East Sakaemachi!)
    [-276, 598, 'bischofia'],
    [-276, 624, 'camphor'],
    [-276, 646, 'bischofia'],
    [-276, 676, 'poinciana'],
    [-276, 706, 'camphor'],
    [-276, 738, 'bischofia'],
    [-276, 768, 'poinciana'],
    [-276, 796, 'camphor'],
    // East Perimeter facing Gongyuan Rd
    [-108, 608, 'camphor'],
    [-108, 642, 'bischofia'],
    [-108, 676, 'poinciana'],
    [-108, 708, 'camphor'],
    [-108, 742, 'bischofia'],
    [-108, 774, 'poinciana'],
    // South Perimeter bordering Ketagalan Blvd / Broadcasting Bureau
    [-250, 814, 'bischofia'],
    [-220, 814, 'camphor'],
    [-188, 814, 'poinciana'],
    [-156, 814, 'bischofia'],
    // Inner Park Groves (clear of Museum, Kodama Statue, Lotus Pond & Amphitheater Stage!)
    [-246, 632, 'bischofia'],
    [-226, 650, 'camphor'],
    [-254, 686, 'poinciana'],
    [-242, 748, 'camphor'],
    [-222, 776, 'bischofia'],
    [-168, 628, 'camphor'],
    [-146, 652, 'bischofia'],
    [-132, 684, 'poinciana'],
    [-156, 718, 'bischofia'],
    [-140, 754, 'camphor'],
    [-176, 766, 'poinciana'],
    [-204, 788, 'bischofia'],
    [-212, 620, 'palm'],
    [-182, 620, 'palm'],
    // Civic Plaza Specimen Accents (Taihoku Public Hall forecourt & Taipei Post Office corner — keeping Sakaemachi arcades tree-free!)
    [-695, 514, 'bischofia'],
    [-695, 554, 'camphor'],
    [-556, 64, 'camphor'],
    [-604, 62, 'bischofia'],
  ];
  for (const [px, pz, sp] of parkRing) {
    const item = { x: px, z: pz, scale: 1.05 + rand() * 0.25, rotY: rand() * Math.PI * 2 };
    if (sp === 'palm') royalPalms.push(item);
    else if (sp === 'camphor') camphors.push(item);
    else if (sp === 'bischofia') bischofias.push(item);
    else poincianas.push(item);
  }

  // =========================================================================
  // INSTANCED COMPOSITE GEOMETRIES FOR ALL 4 BOTANICAL SPECIES
  // =========================================================================
  const dummy = new THREE.Object3D();
  const color = new THREE.Color();

  // --- SPECIES 1: 大王椰子 (Roystonea regia — Tapered concrete-grey trunk + green crownshaft + 8 arched feather fronds) ---
  if (royalPalms.length > 0) {
    const frondTex = createPalmFrondTexture();
    textures.push(frondTex);

    const trunkGeo = trackGeo(createRoyalPalmTrunkGeometry());
    const shaftGeo = trackGeo(new THREE.CylinderGeometry(0.24, 0.28, 2.2, 8));
    const frondGeo = trackGeo(createArchedFrondGeometry(4.3, 1.7));

    const trunkMat = trackMat(
      new THREE.MeshStandardMaterial({ color: '#9c968b', roughness: 0.9, metalness: 0.0 })
    );
    const shaftMat = trackMat(
      new THREE.MeshStandardMaterial({ color: '#4f6d42', roughness: 0.62, metalness: 0.02 })
    );
    const frondMat = trackMat(
      new THREE.MeshStandardMaterial({
        map: frondTex,
        alphaTest: 0.35,
        side: THREE.DoubleSide,
        roughness: 0.72,
        metalness: 0.0,
      })
    );

    const frondsPerPalm = 10;
    const trunkInst = new THREE.InstancedMesh(trunkGeo, trunkMat, royalPalms.length);
    const shaftInst = new THREE.InstancedMesh(shaftGeo, shaftMat, royalPalms.length);
    const frondInst = new THREE.InstancedMesh(frondGeo, frondMat, royalPalms.length * frondsPerPalm);
    // Shared Infrastructure v5.3: Granite curb tree-pit collars grounding every Royal Palm trunk
    const pitGeo = trackGeo(new THREE.BoxGeometry(1.55, 0.16, 1.55));
    const pitMat = trackMat(new THREE.MeshStandardMaterial({ color: '#7a756b', roughness: 0.88 }));
    const pitInst = new THREE.InstancedMesh(pitGeo, pitMat, royalPalms.length);
    trunkInst.castShadow = true;
    trunkInst.receiveShadow = true;
    frondInst.castShadow = true;

    let fIdx = 0;
    royalPalms.forEach((t, i) => {
      dummy.position.set(t.x, 0.08, t.z);
      dummy.rotation.set(0, 0, 0);
      dummy.scale.set(1, 1, 1);
      dummy.updateMatrix();
      pitInst.setMatrixAt(i, dummy.matrix);

      dummy.position.set(t.x, 0, t.z);
      dummy.rotation.set(0, t.rotY, 0);
      dummy.scale.set(t.scale, t.scale, t.scale);
      dummy.updateMatrix();
      trunkInst.setMatrixAt(i, dummy.matrix);

      dummy.position.set(t.x, 11.4 * t.scale, t.z);
      dummy.rotation.set(0, t.rotY, 0);
      dummy.scale.set(t.scale, t.scale, t.scale);
      dummy.updateMatrix();
      shaftInst.setMatrixAt(i, dummy.matrix);

      const crownY = 12.25 * t.scale;
      for (let f = 0; f < frondsPerPalm; f++) {
        const tier = f % 3 === 0 ? 0.22 : f % 3 === 1 ? -0.04 : -0.28;
        const yaw = t.rotY + (f / frondsPerPalm) * Math.PI * 2 + (f % 2) * 0.18;
        dummy.position.set(t.x, crownY, t.z);
        dummy.rotation.set(tier, yaw, 0);
        dummy.scale.set(t.scale, t.scale, t.scale * (0.9 + (f % 3) * 0.09));
        dummy.updateMatrix();
        frondInst.setMatrixAt(fIdx, dummy.matrix);

        color.setHSL(0.28 + (rand() - 0.5) * 0.03, 0.25, 0.88 + (rand() - 0.5) * 0.14);
        frondInst.setColorAt(fIdx, color);
        fIdx++;
      }
    });

    for (const inst of [pitInst, trunkInst, shaftInst, frondInst]) {
      inst.instanceMatrix.needsUpdate = true;
      if (inst.instanceColor) inst.instanceColor.needsUpdate = true;
      inst.computeBoundingSphere();
      inst.matrixAutoUpdate = false;
      inst.updateMatrix();
      group.add(inst);
    }
  }

  // --- HELPER FOR BROADLEAF SUBTROPICAL TREES (Camphor / Bischofia / Poinciana) ---
  function buildBroadleafSpecies(
    placements: TreePlacement[],
    opts: {
      trunkH: number;
      trunkR: number;
      canopyR: number;
      flatRatio: number;
      clusterCount: number;
      barkHex: string;
      hueBase: number;
      satBase: number;
      lightBase: number;
      isPoinciana?: boolean;
    }
  ) {
    if (placements.length === 0) return;

    const leafTex = createBroadleafTexture(Boolean(opts.isPoinciana));
    textures.push(leafTex);

    const trunkGeo = trackGeo(
      new THREE.CylinderGeometry(opts.trunkR * 0.62, opts.trunkR * 1.15, opts.trunkH, 7)
    );
    const branchGeo = trackGeo(
      new THREE.CylinderGeometry(opts.trunkR * 0.25, opts.trunkR * 0.48, opts.trunkH * 0.58, 5)
    );
    const canopyGeo = trackGeo(createCanopyClusterGeometry(opts.canopyR, opts.flatRatio));
    const cardGeo = trackGeo(new THREE.PlaneGeometry(opts.canopyR * 2.1, opts.canopyR * 1.65));

    const barkMat = trackMat(
      new THREE.MeshStandardMaterial({ color: opts.barkHex, roughness: 0.92, metalness: 0.0 })
    );
    const canopyMat = trackMat(
      new THREE.MeshStandardMaterial({
        color: '#ffffff',
        roughness: 0.86,
        metalness: 0.0,
      })
    );
    const cardMat = trackMat(
      new THREE.MeshStandardMaterial({
        map: leafTex,
        alphaTest: 0.35,
        side: THREE.DoubleSide,
        roughness: 0.8,
        metalness: 0.0,
      })
    );

    const trunks = new THREE.InstancedMesh(trunkGeo, barkMat, placements.length);
    const branches = new THREE.InstancedMesh(branchGeo, barkMat, placements.length * 3);
    const canopies = new THREE.InstancedMesh(
      canopyGeo,
      canopyMat,
      placements.length * opts.clusterCount
    );
    const leafCards = new THREE.InstancedMesh(cardGeo, cardMat, placements.length * 4);
    const treePitGeo = trackGeo(new THREE.BoxGeometry(1.75, 0.14, 1.75));
    const treePitMat = trackMat(new THREE.MeshStandardMaterial({ color: '#645f57', roughness: 0.9 }));
    const treePits = new THREE.InstancedMesh(treePitGeo, treePitMat, placements.length);

    trunks.castShadow = true;
    canopies.castShadow = true;
    canopies.receiveShadow = true;

    let bIdx = 0;
    let cIdx = 0;
    let lIdx = 0;

    placements.forEach((t, i) => {
      dummy.position.set(t.x, 0.07, t.z);
      dummy.rotation.set(0, 0, 0);
      dummy.scale.set(1, 1, 1);
      dummy.updateMatrix();
      treePits.setMatrixAt(i, dummy.matrix);

      const h = opts.trunkH * t.scale;
      dummy.position.set(t.x, h / 2, t.z);
      dummy.rotation.set(0, t.rotY, 0);
      dummy.scale.set(t.scale, t.scale, t.scale);
      dummy.updateMatrix();
      trunks.setMatrixAt(i, dummy.matrix);

      // 3 spreading primary boughs for realistic subtropical silhouette
      for (let b = 0; b < 3; b++) {
        const ba = t.rotY + (b / 3) * Math.PI * 2;
        dummy.position.set(
          t.x + Math.cos(ba) * opts.canopyR * 0.28 * t.scale,
          h * 0.92,
          t.z + Math.sin(ba) * opts.canopyR * 0.28 * t.scale
        );
        dummy.rotation.set(0.48, ba, 0);
        dummy.scale.set(t.scale, t.scale, t.scale);
        dummy.updateMatrix();
        branches.setMatrixAt(bIdx++, dummy.matrix);
      }

      // Multi-lobe organic foliage clusters (never a single sphere!)
      for (let c = 0; c < opts.clusterCount; c++) {
        const ca = t.rotY + (c / opts.clusterCount) * Math.PI * 2;
        const radial = c === 0 ? 0 : opts.canopyR * (opts.isPoinciana ? 0.72 : 0.56) * t.scale;
        const yOff = c === 0 ? opts.canopyR * 0.35 * t.scale : (c % 2 === 0 ? 0.12 : -0.15) * opts.canopyR * t.scale;
        const sc = (c === 0 ? 1.0 : 0.72 + (c % 2) * 0.14) * t.scale;
        dummy.position.set(
          t.x + Math.cos(ca) * radial,
          h + opts.canopyR * 0.45 * t.scale + yOff,
          t.z + Math.sin(ca) * radial
        );
        dummy.rotation.set(rand() * 0.3, ca, rand() * 0.3);
        dummy.scale.set(sc, sc, sc);
        dummy.updateMatrix();
        canopies.setMatrixAt(cIdx, dummy.matrix);

        color.setHSL(
          opts.hueBase + (rand() - 0.5) * 0.025,
          opts.satBase + (rand() - 0.5) * 0.06,
          opts.lightBase + (c === 0 ? 0.03 : (rand() - 0.5) * 0.04)
        );
        color.convertSRGBToLinear();
        canopies.setColorAt(cIdx, color);
        cIdx++;
      }

      // Crossed alpha-cutout leaf cards around outer rim for feathery canopy breakup (4 cards per crown!)
      for (let l = 0; l < 4; l++) {
        const la = t.rotY + (l / 4) * Math.PI;
        dummy.position.set(t.x, h + opts.canopyR * (0.48 + (l % 2) * 0.14) * t.scale, t.z);
        dummy.rotation.set(0, la, 0);
        dummy.scale.set(t.scale * 1.32, t.scale * 1.08, t.scale * 1.32);
        dummy.updateMatrix();
        leafCards.setMatrixAt(lIdx++, dummy.matrix);
      }
    });

    for (const inst of [treePits, trunks, branches, canopies, leafCards]) {
      inst.instanceMatrix.needsUpdate = true;
      if (inst.instanceColor) inst.instanceColor.needsUpdate = true;
      inst.computeBoundingSphere();
      inst.matrixAutoUpdate = false;
      inst.updateMatrix();
      group.add(inst);
    }
  }

  // SPECIES 2: 樟樹 (Cinnamomum camphora — rich evergreen dense rounded multi-cluster crown)
  buildBroadleafSpecies(camphors, {
    trunkH: 4.4,
    trunkR: 0.36,
    canopyR: 2.9,
    flatRatio: 0.78,
    clusterCount: 5,
    barkHex: '#524438',
    hueBase: 0.31,
    satBase: 0.34,
    lightBase: 0.25,
  });

  // SPECIES 3: 茄苳 (Bischofia javanica — deep spreading dark subtropical shade canopy)
  buildBroadleafSpecies(bischofias, {
    trunkH: 4.0,
    trunkR: 0.4,
    canopyR: 3.3,
    flatRatio: 0.72,
    clusterCount: 5,
    barkHex: '#483e35',
    hueBase: 0.34,
    satBase: 0.32,
    lightBase: 0.21,
  });

  // SPECIES 4: 鳳凰木 (Delonix regia — wide flat umbrella canopy + summer coral blossoms)
  buildBroadleafSpecies(poincianas, {
    trunkH: 4.6,
    trunkR: 0.34,
    canopyR: 3.6,
    flatRatio: 0.44,
    clusterCount: 6,
    barkHex: '#63594f',
    hueBase: 0.28,
    satBase: 0.38,
    lightBase: 0.3,
    isPoinciana: true,
  });

  const totalTreeCount =
    royalPalms.length + camphors.length + bischofias.length + poincianas.length;

  return {
    group,
    totalTreeCount,
    dispose: () => {
      for (const g of disposables) g.dispose();
      for (const m of materials) m.dispose();
      for (const t of textures) t.dispose();
    },
  };
}
