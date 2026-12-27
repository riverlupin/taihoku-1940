import * as THREE from 'three';
import type { MaterialLibrary } from './materials';
import {
  LOD0_RADIUS_M,
  LOD1_RADIUS_M,
  PREFECTURAL_ROUNDABOUT,
  RAIL_TILT_RAD,
  STATION_PLAZA_CENTER,
  TAIHOKU_OBLIQUE_RAD,
  getEastSansendoAngle,
  getEastSansendoX,
  getMainRailZ,
  getNorthSansendoZ,
} from './spatialData';
import { CANONICAL_ROADS, type CanonicalRoadSegment } from './roadNetwork';

export interface UrbanBaseResult {
  group: THREE.Group;
  lodRingsGroup: THREE.Group;
  dispose: () => void;
}

export function buildUrbanBase(mats: MaterialLibrary): UrbanBaseResult {
  const group = new THREE.Group();
  group.name = 'UrbanBase';

  const disposables: THREE.BufferGeometry[] = [];
  const localMaterials: THREE.Material[] = [];
  const localTextures: THREE.Texture[] = [];

  const trackGeo = <T extends THREE.BufferGeometry>(g: T): T => {
    disposables.push(g);
    return g;
  };

  // 1. Extended Taipei Basin Ground Plane + Rolling Yangmingshan / Datun Mountain Rim
  const basinGeo = trackGeo(new THREE.CircleGeometry(2800, 64));
  basinGeo.rotateX(-Math.PI / 2);
  const basinMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#535d4e'),
    roughness: 0.96,
    metalness: 0.0,
  });
  localMaterials.push(basinMat);
  const basinMesh = new THREE.Mesh(basinGeo, basinMat);
  basinMesh.position.y = -0.16;
  basinMesh.receiveShadow = true;
  basinMesh.matrixAutoUpdate = false;
  basinMesh.updateMatrix();
  group.add(basinMesh);

  // Procedural Multi-Octave Taipei Basin Mountain Rim (陽明山／大屯火山群、觀音山、五指山、南港山系)
  // Replaces smooth hemisphere blobs with genuine layered volcanic ridges, foothills, and elevation mist colors
  const rimSegsR = 96;
  const rimSegsRad = 14;
  const innerRimR = 1320;
  const outerRimR = 2760;
  const rimGeo = trackGeo(new THREE.BufferGeometry());
  const rimPositions: number[] = [];
  const rimColors: number[] = [];
  const rimUvs: number[] = [];
  const rimIndices: number[] = [];

  // Realistic Taipei Basin azimuth peaks (theta = atan2(z, x), where -PI/2 is North = Yangmingshan!)
  const rangePeaks = [
    { angle: -Math.PI * 0.72, spread: 0.26, amp: 245 }, // 觀音山 (Guanyinshan NW)
    { angle: -Math.PI * 0.52, spread: 0.34, amp: 390 }, // 大屯山・七星山 (Yangmingshan North)
    { angle: -Math.PI * 0.28, spread: 0.28, amp: 295 }, // 五指山系 (Wuzhishan NE)
    { angle: 0.08, spread: 0.32, amp: 235 },            // 南港山・四獸山 (Nangang East)
    { angle: Math.PI * 0.44, spread: 0.36, amp: 270 },  // 仙跡岩・新店山系 (South)
    { angle: Math.PI * 0.82, spread: 0.30, amp: 145 },  // 林口台地遠稜 (West)
  ];

  const colLow = new THREE.Color('#4d5a4b');
  const colMid = new THREE.Color('#586a5e');
  const colHigh = new THREE.Color('#778a88');
  const colTmp = new THREE.Color();

  for (let ir = 0; ir <= rimSegsRad; ir++) {
    const fr = ir / rimSegsRad; // 0 = basin edge, 1 = outer horizon
    const r = innerRimR + fr * (outerRimR - innerRimR);
    // Foothill rise bell-curve tapering to 0 at inner edge and gently dropping at far rim
    const radialEnvelope = Math.sin(Math.pow(fr, 0.75) * Math.PI);

    for (let ia = 0; ia <= rimSegsR; ia++) {
      const a = (ia / rimSegsR) * Math.PI * 2 - Math.PI;
      let macro = 48;
      for (const pk of rangePeaks) {
        let da = a - pk.angle;
        while (da > Math.PI) da -= Math.PI * 2;
        while (da < -Math.PI) da += Math.PI * 2;
        macro += pk.amp * Math.exp(-(da * da) / (2 * pk.spread * pk.spread));
      }
      // Multi-octave ridged noise for crisp mountain ridges & erosion gullies
      const n1 = 1 - Math.abs(Math.sin(a * 9 + fr * 4.5));
      const n2 = 1 - Math.abs(Math.cos(a * 19 - fr * 8.2));
      const n3 = Math.sin(a * 31 + fr * 13.0) * 0.5 + 0.5;
      const ridgeFactor = 0.56 + 0.28 * n1 + 0.12 * n2 + 0.04 * n3;
      const y = Math.max(-4, macro * radialEnvelope * ridgeFactor - 6);

      rimPositions.push(Math.cos(a) * r, y, Math.sin(a) * r);
      rimUvs.push(ia / rimSegsR, fr);

      const hNorm = Math.min(1, Math.max(0, y / 290));
      if (hNorm < 0.45) {
        colTmp.lerpColors(colLow, colMid, hNorm / 0.45);
      } else {
        colTmp.lerpColors(colMid, colHigh, (hNorm - 0.45) / 0.55);
      }
      rimColors.push(colTmp.r, colTmp.g, colTmp.b);
    }
  }

  const stride = rimSegsR + 1;
  for (let ir = 0; ir < rimSegsRad; ir++) {
    for (let ia = 0; ia < rimSegsR; ia++) {
      const a = ir * stride + ia;
      const b = a + 1;
      const c = (ir + 1) * stride + ia;
      const d = c + 1;
      rimIndices.push(a, c, b, b, c, d);
    }
  }
  rimGeo.setAttribute('position', new THREE.Float32BufferAttribute(rimPositions, 3));
  rimGeo.setAttribute('color', new THREE.Float32BufferAttribute(rimColors, 3));
  rimGeo.setAttribute('uv', new THREE.Float32BufferAttribute(rimUvs, 2));
  rimGeo.setIndex(rimIndices);
  rimGeo.computeVertexNormals();

  const createProceduralCanvasTex = (
    size: number,
    drawFn: (ctx: CanvasRenderingContext2D, s: number) => void,
    repeatX: number,
    repeatY: number,
    isColor: boolean
  ): THREE.CanvasTexture | null => {
    if (typeof document === 'undefined') return null;
    const canvas = document.createElement('canvas');
    canvas.width = size;
    canvas.height = size;
    const ctx = canvas.getContext('2d');
    if (!ctx) return null;
    drawFn(ctx, size);
    const tex = new THREE.CanvasTexture(canvas);
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(repeatX, repeatY);
    tex.anisotropy = 4;
    if (isColor) {
      tex.colorSpace = THREE.SRGBColorSpace;
    }
    tex.needsUpdate = true;
    localTextures.push(tex);
    return tex;
  };

  // Deterministic pseudo-random helper for repeatable terrain detail
  const hash2 = (x: number, y: number) => {
    const h = Math.sin(x * 127.1 + y * 311.7) * 43758.5453123;
    return h - Math.floor(h);
  };

  const mtnColorTex = createProceduralCanvasTex(
    512,
    (ctx, s) => {
      ctx.fillStyle = '#c8cec4';
      ctx.fillRect(0, 0, s, s);
      // Layered foliage & volcanic ridge variation (multiplied gently by vertexColors)
      for (let i = 0; i < 6500; i++) {
        const rx = hash2(i, 1.3) * s;
        const ry = hash2(i, 2.7) * s;
        const rad = 1.5 + hash2(i, 4.1) * 7.5;
        const tone = hash2(i, 5.9);
        if (tone < 0.42) {
          ctx.fillStyle = `rgba(58, 76, 54, ${(0.08 + tone * 0.16).toFixed(3)})`;
        } else if (tone < 0.78) {
          ctx.fillStyle = `rgba(116, 130, 102, ${(0.06 + (tone - 0.42) * 0.18).toFixed(3)})`;
        } else {
          ctx.fillStyle = `rgba(148, 144, 132, ${(0.07 + (tone - 0.78) * 0.22).toFixed(3)})`;
        }
        ctx.beginPath();
        ctx.arc(rx, ry, rad, 0, Math.PI * 2);
        ctx.fill();
      }
      // Subtle diagonal rock strata / erosion gullies
      ctx.strokeStyle = 'rgba(42, 52, 40, 0.08)';
      ctx.lineWidth = 1.5;
      for (let i = 0; i < 180; i++) {
        const x0 = hash2(i, 9.1) * s;
        const y0 = hash2(i, 11.4) * s;
        const len = 18 + hash2(i, 13.7) * 52;
        const ang = 0.55 + (hash2(i, 15.2) - 0.5) * 0.5;
        ctx.beginPath();
        ctx.moveTo(x0, y0);
        ctx.lineTo(x0 + Math.cos(ang) * len, y0 + Math.sin(ang) * len);
        ctx.stroke();
      }
    },
    10,
    4,
    true
  );

  const mtnBumpTex = createProceduralCanvasTex(
    512,
    (ctx, s) => {
      ctx.fillStyle = '#808080';
      ctx.fillRect(0, 0, s, s);
      for (let i = 0; i < 5000; i++) {
        const rx = hash2(i, 21.1) * s;
        const ry = hash2(i, 23.7) * s;
        const rad = 1.5 + hash2(i, 27.3) * 8;
        const v = Math.floor(85 + hash2(i, 29.9) * 110);
        ctx.fillStyle = `rgba(${v},${v},${v},0.22)`;
        ctx.beginPath();
        ctx.arc(rx, ry, rad, 0, Math.PI * 2);
        ctx.fill();
      }
    },
    10,
    4,
    false
  );

  const groundTex = createProceduralCanvasTex(
    256,
    (ctx, s) => {
      ctx.fillStyle = '#756f64';
      ctx.fillRect(0, 0, s, s);
      // Fine gravel, packed earth & faint stone slab seams
      for (let i = 0; i < 3200; i++) {
        const rx = hash2(i, 31.3) * s;
        const ry = hash2(i, 33.7) * s;
        const w = 1 + hash2(i, 35.1) * 3.5;
        const tone = hash2(i, 37.9);
        const lum = Math.floor(92 + tone * 52);
        ctx.fillStyle = `rgba(${lum}, ${lum - 4}, ${lum - 11}, 0.22)`;
        ctx.fillRect(rx, ry, w, w);
      }
      ctx.strokeStyle = 'rgba(54, 49, 43, 0.14)';
      ctx.lineWidth = 1;
      for (let g = 0; g <= s; g += 64) {
        ctx.beginPath();
        ctx.moveTo(g, 0);
        ctx.lineTo(g, s);
        ctx.stroke();
        ctx.beginPath();
        ctx.moveTo(0, g);
        ctx.lineTo(s, g);
        ctx.stroke();
      }
    },
    36,
    36,
    true
  );

  const rimMat = new THREE.MeshStandardMaterial({
    vertexColors: true,
    map: mtnColorTex ?? undefined,
    bumpMap: mtnBumpTex ?? undefined,
    bumpScale: 3.5,
    roughness: 0.94,
    metalness: 0.0,
    fog: true,
  });
  localMaterials.push(rimMat);
  const rimMesh = new THREE.Mesh(rimGeo, rimMat);
  rimMesh.matrixAutoUpdate = false;
  rimMesh.updateMatrix();
  group.add(rimMesh);

  // Inner 1.2km Urban Earth-Stone Base
  const cityDiskGeo = trackGeo(new THREE.CircleGeometry(1220, 64));
  cityDiskGeo.rotateX(-Math.PI / 2);
  const urbanGroundMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color(groundTex ? '#c8c3b9' : '#6a655b'),
    map: groundTex ?? undefined,
    roughness: 0.93,
    metalness: 0.0,
  });
  localMaterials.push(urbanGroundMat);
  const cityDisk = new THREE.Mesh(cityDiskGeo, urbanGroundMat);
  cityDisk.position.y = 0.0;
  cityDisk.receiveShadow = true;
  cityDisk.matrixAutoUpdate = false;
  cityDisk.updateMatrix();
  group.add(cityDisk);

  const curbGraniteMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#7f7a71'),
    roughness: 0.85,
    metalness: 0.04,
  });
  const shrubHedgeMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#344b2e'),
    roughness: 0.92,
    metalness: 0.0,
  });
  const warningRedMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#b5332a'),
    emissive: new THREE.Color('#d93829'),
    emissiveIntensity: 0.35,
    roughness: 0.35,
  });
  const crosswalkStoneMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#cbc4b6'),
    roughness: 0.9,
    metalness: 0.0,
  });
  localMaterials.push(curbGraniteMat, shrubHedgeMat, warningRedMat, crosswalkStoneMat);

  /**
   * Places a photo-textured road strip between two (x, z) points with raised stone sidewalks on both edges!
   * Uses explicit roadSurfaceY and sidewalkTopY tiers from roadNetwork.ts to prevent Z-fighting at intersections.
   */
  function addTexturedRoadSegment(
    x1: number,
    z1: number,
    x2: number,
    z2: number,
    width: number,
    roadSurfaceY = 0.076,
    mat: THREE.Material = mats.photo.roadAvenue,
    withSidewalks = true,
    sidewalkExtra = 3.2,
    sidewalkTopY = 0.040
  ) {
    const dx = x2 - x1;
    const dz = z2 - z1;
    const len = Math.hypot(dx, dz);
    if (len < 1) return;
    const cx = (x1 + x2) / 2;
    const cz = (z1 + z2) / 2;
    const rotY = Math.atan2(dx, dz);

    // Raised sidewalk apron beneath road edges (creates crisp stone curb shoulders, strictly below asphalt)
    if (withSidewalks) {
      const swH = Math.max(0.02, sidewalkTopY);
      const swGeo = trackGeo(new THREE.BoxGeometry(width + sidewalkExtra * 2, swH, len));
      const sw = new THREE.Mesh(swGeo, mats.sidewalkStone);
      sw.position.set(cx, swH * 0.5, cz);
      sw.rotation.y = rotY;
      sw.receiveShadow = true;
      sw.matrixAutoUpdate = false;
      sw.updateMatrix();
      group.add(sw);

      // Shared City Infrastructure v5.3: Beveled granite curb strips framing both road edges
      // Strictly flush at road edge without clipping into asphalt center or crossing Z-order!
      const curbW = 0.28;
      const curbH = 0.11;
      const curbGeo = trackGeo(new THREE.BoxGeometry(curbW, curbH, Math.max(1, len - 8)));
      const cosR2 = Math.cos(rotY);
      const sinR2 = Math.sin(rotY);
      for (const side of [-1, 1]) {
        const lat = side * (width * 0.5 + curbW * 0.52);
        const curb = new THREE.Mesh(curbGeo, curbGraniteMat);
        curb.position.set(cx + cosR2 * lat, sidewalkTopY + curbH * 0.45, cz - sinR2 * lat);
        curb.rotation.y = rotY;
        curb.receiveShadow = true;
        curb.matrixAutoUpdate = false;
        curb.updateMatrix();
        group.add(curb);
      }
    }

    const roadGeo = trackGeo(new THREE.PlaneGeometry(width, len));
    roadGeo.rotateX(-Math.PI / 2);
    const mesh = new THREE.Mesh(roadGeo, mat);
    mesh.position.set(cx, roadSurfaceY, cz);
    mesh.rotation.y = rotY;
    mesh.receiveShadow = true;
    mesh.matrixAutoUpdate = false;
    mesh.updateMatrix();
    group.add(mesh);
  }

  function addFlatBox(
    x: number,
    z: number,
    w: number,
    h: number,
    d: number,
    y: number,
    mat: THREE.Material,
    rotY = 0
  ) {
    const m = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(w, h, d)), mat);
    m.position.set(x, y, z);
    m.rotation.y = rotY;
    m.receiveShadow = true;
    m.matrixAutoUpdate = false;
    m.updateMatrix();
    group.add(m);
  }

  // =========================================================================
  // 2. SINGLE-SOURCE-OF-TRUTH CANONICAL ROAD NETWORK (1945 US ARMY MAP CALIBRATED)
  // =========================================================================
  const cosO = Math.cos(TAIHOKU_OBLIQUE_RAD);
  const sinO = Math.sin(TAIHOKU_OBLIQUE_RAD);

  const pickRoadMaterial = (seg: CanonicalRoadSegment): THREE.Material => {
    if (
      seg.tier === 'north_boulevard' ||
      seg.tier === 'east_boulevard' ||
      seg.tier === 'west_boulevard' ||
      seg.tier === 'ketagalan'
    ) {
      return mats.photo.roadBoulevard;
    }
    if (seg.tier === 'alley') return mats.photo.roadAlley;
    return mats.photo.roadAvenue;
  };

  for (const seg of CANONICAL_ROADS) {
    addTexturedRoadSegment(
      seg.x1,
      seg.z1,
      seg.x2,
      seg.z2,
      seg.width,
      seg.roadSurfaceY,
      pickRoadMaterial(seg),
      seg.withSidewalks,
      seg.sidewalkExtra,
      seg.sidewalkTopY
    );
  }

  // Shared City Infrastructure v5.3: Instanced Cast-Iron Stormwater Drain Grates (水溝格柵) & Street Manholes
  const drainSlots: Array<[number, number, number, number]> = [];
  const manholeSlots: Array<[number, number, number]> = [];
  for (const seg of CANONICAL_ROADS) {
    if (!seg.withSidewalks || seg.tier === 'alley' || seg.tier === 'backstation') continue;
    const dx = seg.x2 - seg.x1;
    const dz = seg.z2 - seg.z1;
    const len = Math.hypot(dx, dz);
    if (len < 60) continue;
    const rotY = Math.atan2(dx, dz);
    const cosA = Math.cos(rotY);
    const sinA = Math.sin(rotY);
    const step = seg.id === 'sakaemachi' ? 20 : 34;
    for (let d = 18; d < len - 18; d += step) {
      const t = d / len;
      const px = seg.x1 + dx * t;
      const pz = seg.z1 + dz * t;
      const lat = seg.width * 0.5 - 0.38;
      drainSlots.push([px + cosA * lat, seg.roadSurfaceY + 0.015, pz - sinA * lat, rotY]);
      drainSlots.push([px - cosA * lat, seg.roadSurfaceY + 0.015, pz + sinA * lat, rotY]);
      if (Math.floor(d / step) % 3 === 0) {
        manholeSlots.push([px + cosA * 1.8, seg.roadSurfaceY + 0.014, pz - sinA * 1.8]);
      }
    }
  }
  const drainDummy = new THREE.Object3D();
  if (drainSlots.length > 0) {
    const drainGeo = trackGeo(new THREE.BoxGeometry(0.46, 0.03, 0.72));
    const drainInst = new THREE.InstancedMesh(drainGeo, mats.darkIron, drainSlots.length);
    drainSlots.forEach(([x, y, z, r], i) => {
      drainDummy.position.set(x, y, z);
      drainDummy.rotation.set(0, r, 0);
      drainDummy.scale.set(1, 1, 1);
      drainDummy.updateMatrix();
      drainInst.setMatrixAt(i, drainDummy.matrix);
    });
    drainInst.instanceMatrix.needsUpdate = true;
    drainInst.computeBoundingSphere();
    drainInst.matrixAutoUpdate = false;
    drainInst.updateMatrix();
    group.add(drainInst);
  }
  if (manholeSlots.length > 0) {
    const mhGeo = trackGeo(new THREE.CylinderGeometry(0.38, 0.38, 0.025, 10));
    const mhInst = new THREE.InstancedMesh(mhGeo, mats.railSteel, manholeSlots.length);
    manholeSlots.forEach(([x, y, z], i) => {
      drainDummy.position.set(x, y, z);
      drainDummy.rotation.set(0, 0, 0);
      drainDummy.scale.set(1, 1, 1);
      drainDummy.updateMatrix();
      mhInst.setMatrixAt(i, drainDummy.matrix);
    });
    mhInst.instanceMatrix.needsUpdate = true;
    mhInst.computeBoundingSphere();
    mhInst.matrixAutoUpdate = false;
    mhInst.updateMatrix();
    group.add(mhInst);
  }

  // Subtle Period Stone Crosswalk Marking Bands at Major Downtown Intersections (榮町×本町, 榮町×京町, 表町×襄陽)
  const crosswalkCenters: Array<[number, number, number, number]> = [
    [-392.8, 610.7, 0.088, 0],
    [-372.4, 610.8, 0.088, 0],
    [-382.6, 599.8, 0.088, Math.PI / 2],
    [-382.6, 621.6, 0.088, Math.PI / 2],
    [-553.5, 609.5, 0.088, 0],
    [-535.0, 609.6, 0.088, 0],
    [-544.2, 599.2, 0.088, Math.PI / 2],
    [-544.2, 620.2, 0.088, Math.PI / 2],
    [-296.3, 601.5, 0.088, Math.PI / 2],
    [-200.5, 488.0, 0.088, Math.PI / 2],
  ];
  const cwBarGeo = trackGeo(new THREE.BoxGeometry(2.2, 0.016, 0.52));
  for (const [cx, cz, cy, rot] of crosswalkCenters) {
    const cg = new THREE.Group();
    cg.position.set(cx, cy, cz);
    cg.rotation.y = rot;
    for (let s = -6.0; s <= 6.0; s += 1.5) {
      const bar = new THREE.Mesh(cwBarGeo, crosswalkStoneMat);
      bar.position.set(0, 0, s);
      cg.add(bar);
    }
    cg.matrixAutoUpdate = false;
    cg.updateMatrix();
    group.add(cg);
  }

  // Twin 3.5m landscaped medians with stone curbing along North San-sen-dō
  // Keep Station Front Plaza (-265..-110) and Prefectural Roundabout (200..296) completely open!
  const northMedianSpans: Array<[number, number]> = [
    [-535, -270],
    [-105, 198],
    [298, 940],
  ];
  for (const [xa, xb] of northMedianSpans) {
    const za = getNorthSansendoZ(xa);
    const zb = getNorthSansendoZ(xb);
    const len = Math.hypot(xb - xa, zb - za);
    const mx = (xa + xb) / 2;
    const mz = (za + zb) / 2;
    for (const lateral of [-10.2, 10.2]) {
      const lx = mx - sinO * lateral;
      const lz = mz + cosO * lateral;
      addFlatBox(lx, lz, len, 0.22, 4.1, 0.14, mats.sidewalkStone, -TAIHOKU_OBLIQUE_RAD);
      addFlatBox(lx, lz, len - 0.8, 0.28, 3.3, 0.18, mats.parkGrass, -TAIHOKU_OBLIQUE_RAD);
    }
  }

  // Smooth circular intersection patch at the Changan/Nanjing bend (-535) so the two road segments join seamlessly
  const bendDisk = new THREE.Mesh(
    trackGeo(new THREE.CylinderGeometry(21.5, 21.5, 0.02, 28)),
    mats.pbr.asphalt1940
  );
  bendDisk.position.set(getEastSansendoX(-535), 0.086, -535);
  bendDisk.receiveShadow = true;
  bendDisk.matrixAutoUpdate = false;
  bendDisk.updateMatrix();
  group.add(bendDisk);

  // Twin landscaped medians along ALL 3 segments of 中山南路 / 中山北路 (kept open across railway level crossing z=-47 & roundabout!)
  const eastMedianSpans: Array<[number, number]> = [
    [-950, -555],
    [-515, -92],
    [-2, 174],
    [270, 920],
  ];
  for (const [za, zb] of eastMedianSpans) {
    const xa = getEastSansendoX(za);
    const xb = getEastSansendoX(zb);
    const len = Math.hypot(xb - xa, zb - za);
    const mx = (xa + xb) / 2;
    const mz = (za + zb) / 2;
    const ang = getEastSansendoAngle((za + zb) * 0.5);
    const cA = Math.cos(ang);
    const sA = Math.sin(ang);
    for (const lateral of [-10.2, 10.2]) {
      const lx = mx + cA * lateral;
      const lz = mz - sA * lateral;
      addFlatBox(lx, lz, 4.1, 0.22, len, 0.14, mats.sidewalkStone, ang);
      addFlatBox(lx, lz, 3.3, 0.28, len - 0.8, 0.18, mats.parkGrass, ang);
    }
  }

  // Grand Taipei Station Front Plaza (臺北驛前廣場 at exact 1945 map location (-188, 56) directly north of 館前路!)
  addFlatBox(
    STATION_PLAZA_CENTER.x,
    STATION_PLAZA_CENTER.z,
    158,
    0.08,
    78,
    0.04,
    mats.sidewalkStone,
    -TAIHOKU_OBLIQUE_RAD * 0.45
  );
  // Central circular landscaped rotary island in Station Plaza (verified in 1930s station photos & 1945 map)
  // Upgraded v5.3: two-tier granite curbing, inner flowering shrub ring, stone bollards & central cast-iron rotary lamp column!
  const addRotaryMonumentColumn = (rx: number, rz: number, scale = 1.0) => {
    const mg = new THREE.Group();
    mg.position.set(rx, 0.28, rz);
    const ped1 = new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(1.4 * scale, 1.75 * scale, 0.65, 8)), curbGraniteMat);
    ped1.position.y = 0.32;
    mg.add(ped1);
    const ped2 = new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(0.9 * scale, 1.18 * scale, 1.15, 8)), mats.pbr.whiteStoneBand);
    ped2.position.y = 1.22;
    mg.add(ped2);
    const col = new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(0.16 * scale, 0.24 * scale, 4.4 * scale, 10)), mats.lampPole);
    col.position.y = 1.8 + 2.2 * scale;
    mg.add(col);
    // 4-way cast-iron bracket arms + warm milk-glass globes crowning rotary island
    const crownY = 1.8 + 4.35 * scale;
    const centerGlobe = new THREE.Mesh(trackGeo(new THREE.SphereGeometry(0.38 * scale, 10, 8)), mats.lampBulb);
    centerGlobe.position.y = crownY + 0.45 * scale;
    mg.add(centerGlobe);
    for (let k = 0; k < 4; k++) {
      const a = (k / 4) * Math.PI * 2;
      const arm = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.1, 0.1, 0.95 * scale)), mats.lampPole);
      arm.position.set(Math.sin(a) * 0.48 * scale, crownY, Math.cos(a) * 0.48 * scale);
      arm.rotation.y = a;
      mg.add(arm);
      const gl = new THREE.Mesh(trackGeo(new THREE.SphereGeometry(0.26 * scale, 8, 8)), mats.lampBulb);
      gl.position.set(Math.sin(a) * 0.92 * scale, crownY + 0.22 * scale, Math.cos(a) * 0.92 * scale);
      mg.add(gl);
    }
    mg.matrixAutoUpdate = false;
    mg.updateMatrix();
    group.add(mg);
  };

  const plazaCurb = new THREE.Mesh(
    trackGeo(new THREE.CylinderGeometry(12.4, 12.6, 0.26, 36)),
    curbGraniteMat
  );
  plazaCurb.position.set(STATION_PLAZA_CENTER.x, 0.15, STATION_PLAZA_CENTER.z);
  plazaCurb.receiveShadow = true;
  plazaCurb.matrixAutoUpdate = false;
  plazaCurb.updateMatrix();
  group.add(plazaCurb);
  const plazaInnerCurb = new THREE.Mesh(
    trackGeo(new THREE.CylinderGeometry(11.4, 11.6, 0.3, 36)),
    mats.sidewalkStone
  );
  plazaInnerCurb.position.set(STATION_PLAZA_CENTER.x, 0.17, STATION_PLAZA_CENTER.z);
  plazaInnerCurb.receiveShadow = true;
  plazaInnerCurb.matrixAutoUpdate = false;
  plazaInnerCurb.updateMatrix();
  group.add(plazaInnerCurb);
  const plazaLawn = new THREE.Mesh(
    trackGeo(new THREE.CylinderGeometry(10.8, 10.8, 0.34, 36)),
    mats.parkGrass
  );
  plazaLawn.position.set(STATION_PLAZA_CENTER.x, 0.2, STATION_PLAZA_CENTER.z);
  plazaLawn.receiveShadow = true;
  plazaLawn.matrixAutoUpdate = false;
  plazaLawn.updateMatrix();
  group.add(plazaLawn);
  const plazaHedge = new THREE.Mesh(
    trackGeo(new THREE.TorusGeometry(6.8, 0.52, 6, 28)),
    shrubHedgeMat
  );
  plazaHedge.rotation.x = Math.PI / 2;
  plazaHedge.position.set(STATION_PLAZA_CENTER.x, 0.56, STATION_PLAZA_CENTER.z);
  plazaHedge.matrixAutoUpdate = false;
  plazaHedge.updateMatrix();
  group.add(plazaHedge);
  addRotaryMonumentColumn(STATION_PLAZA_CENTER.x, STATION_PLAZA_CENTER.z, 1.0);
  // Flanking landscaped plaza traffic islands with granite curb border
  addFlatBox(STATION_PLAZA_CENTER.x - 42, STATION_PLAZA_CENTER.z + 12, 23.0, 0.22, 6.8, 0.13, curbGraniteMat, -TAIHOKU_OBLIQUE_RAD);
  addFlatBox(STATION_PLAZA_CENTER.x - 42, STATION_PLAZA_CENTER.z + 12, 21.8, 0.28, 5.8, 0.17, mats.parkGrass, -TAIHOKU_OBLIQUE_RAD);
  addFlatBox(STATION_PLAZA_CENTER.x + 42, STATION_PLAZA_CENTER.z + 22, 23.0, 0.22, 6.8, 0.13, curbGraniteMat, -TAIHOKU_OBLIQUE_RAD);
  addFlatBox(STATION_PLAZA_CENTER.x + 42, STATION_PLAZA_CENTER.z + 22, 21.8, 0.28, 5.8, 0.17, mats.parkGrass, -TAIHOKU_OBLIQUE_RAD);

  // 3. Roundabouts (北門圓環 & 臺北州廳／市役所東三線道圓環 — top asphalt at 0.108m, cleanly above 0.100m North San-sen-dō!)
  function addRoundabout(cx: number, cz: number, outerR: number, greenR: number, withCenterColumn = false) {
    const asphaltRing = trackGeo(new THREE.CylinderGeometry(outerR, outerR, 0.04, 40));
    const aMesh = new THREE.Mesh(asphaltRing, mats.pbr.asphalt1940);
    aMesh.position.set(cx, 0.088, cz);
    aMesh.receiveShadow = true;
    aMesh.matrixAutoUpdate = false;
    aMesh.updateMatrix();
    group.add(aMesh);

    const curbGeo = trackGeo(new THREE.CylinderGeometry(greenR + 1.35, greenR + 1.55, 0.24, 36));
    const curbMesh = new THREE.Mesh(curbGeo, curbGraniteMat);
    curbMesh.position.set(cx, 0.14, cz);
    curbMesh.receiveShadow = true;
    curbMesh.matrixAutoUpdate = false;
    curbMesh.updateMatrix();
    group.add(curbMesh);

    const walkRingGeo = trackGeo(new THREE.CylinderGeometry(greenR + 0.5, greenR + 0.65, 0.28, 36));
    const walkRing = new THREE.Mesh(walkRingGeo, mats.sidewalkStone);
    walkRing.position.set(cx, 0.16, cz);
    walkRing.receiveShadow = true;
    walkRing.matrixAutoUpdate = false;
    walkRing.updateMatrix();
    group.add(walkRing);

    const greenGeo = trackGeo(new THREE.CylinderGeometry(greenR, greenR, 0.32, 36));
    const gMesh = new THREE.Mesh(greenGeo, mats.parkGrass);
    gMesh.position.set(cx, 0.19, cz);
    gMesh.receiveShadow = true;
    gMesh.matrixAutoUpdate = false;
    gMesh.updateMatrix();
    group.add(gMesh);

    // Manicured concentric shrub ring + radial granite perimeter bollards
    const hedgeRing = new THREE.Mesh(
      trackGeo(new THREE.TorusGeometry(greenR * 0.72, 0.58, 6, 32)),
      shrubHedgeMat
    );
    hedgeRing.rotation.x = Math.PI / 2;
    hedgeRing.position.set(cx, 0.56, cz);
    hedgeRing.matrixAutoUpdate = false;
    hedgeRing.updateMatrix();
    group.add(hedgeRing);

    const bollardGeo = trackGeo(new THREE.CylinderGeometry(0.14, 0.18, 0.78, 6));
    const bollardCount = 12;
    for (let b = 0; b < bollardCount; b++) {
      const a = (b / bollardCount) * Math.PI * 2;
      const bol = new THREE.Mesh(bollardGeo, mats.pbr.whiteStoneBand);
      bol.position.set(cx + Math.cos(a) * (greenR + 0.9), 0.55, cz + Math.sin(a) * (greenR + 0.9));
      bol.matrixAutoUpdate = false;
      bol.updateMatrix();
      group.add(bol);
    }

    if (withCenterColumn) {
      addRotaryMonumentColumn(cx, cz, 1.15);
    }
  }
  addRoundabout(-584.9, 22.2, 42, 23, false); // North Gate itself sits at center!
  addRoundabout(PREFECTURAL_ROUNDABOUT.x, PREFECTURAL_ROUNDABOUT.z, 40, 20, true);

  // =========================================================================
  // 4. NARROW URBAN ALLEYWAYS (巷弄 — strictly on Y = 0.056m tier, below cross-streets & avenues!)
  // =========================================================================
  for (const ax of [-86, -62, -38, -14, 10, 34, 58]) {
    addTexturedRoadSegment(ax, getMainRailZ(ax) + 34, ax - 8, getNorthSansendoZ(ax) - 24, 4.8, 0.056, mats.photo.roadAlley, false);
  }
  addTexturedRoadSegment(-98, 44, 72, 74, 5.0, 0.058, mats.photo.roadAlley, false);
  addTexturedRoadSegment(-98, 82, 72, 114, 5.0, 0.058, mats.photo.roadAlley, false);

  // Inner city commercial narrow alleys (榮町／本町／表町暗巷)
  addTexturedRoadSegment(-525, 266, -215, 274, 5.5, 0.056, mats.photo.roadAlley, false);
  addTexturedRoadSegment(-525, 412, -215, 418, 5.5, 0.056, mats.photo.roadAlley, false);
  addTexturedRoadSegment(-635, 672, -320, 676, 5.5, 0.056, mats.photo.roadAlley, false);
  addTexturedRoadSegment(-635, 738, -320, 742, 5.5, 0.056, mats.photo.roadAlley, false);

  // =========================================================================
  // 5. GROUND-LEVEL MULTI-TRACK RAILWAY + TAMSUI LINE + NORTH GATE CURVE
  // Exact 1945 US Army Map alignment: z_rail(x) = -52 + 0.015 * x (crossing Zhongshan N. Rd at 323, -47)!
  // =========================================================================
  const cosR = Math.cos(RAIL_TILT_RAD);
  const sinR = Math.sin(RAIL_TILT_RAD);

  // Main E-W ballast bed (top at y = 0.116m, cleanly above 0.100m boulevards!)
  const mainBallastLen = 1420;
  addFlatBox(130, getMainRailZ(130), mainBallastLen, 0.116, 60, 0.058, mats.pbr.railBallast, -RAIL_TILT_RAD);
  // Roundhouse yard ballast apron connecting main tracks (z ≈ -27) to turntable at (140, 67)
  addFlatBox(140, 20, 98, 0.108, 104, 0.054, mats.pbr.railBallast, -RAIL_TILT_RAD);
  // Kabayama Freight Yard ballast apron at (860, 108) branching south of east main line
  addFlatBox(860, 108, 178, 0.112, 88, 0.056, mats.pbr.railBallast, -RAIL_TILT_RAD * 0.5);

  // 7 parallel tilted main steel track pairs + instanced wooden sleepers!
  // Lateral perpendicular offsets relative to getMainRailZ(x): span ±22.5m (matches Station platforms at -190, -14!)
  const trackLateralOffsets = [22.5, 15.0, 7.5, 0.0, -7.5, -15.0, -22.5];
  const sleeperGeo = trackGeo(new THREE.BoxGeometry(0.32, 0.14, 2.2));
  const sleeperSpacing = 2.8;
  const xStart = -540;
  const xEnd = 820;
  const trackSpanX = xEnd - xStart;
  const trackLen = trackSpanX / cosR;
  const sleepersPerTrack = Math.floor(trackLen / sleeperSpacing);
  const totalSleepers = trackLateralOffsets.length * sleepersPerTrack;
  const sleeperInst = new THREE.InstancedMesh(sleeperGeo, mats.woodSleeper, totalSleepers);
  sleeperInst.receiveShadow = true;

  const dummy = new THREE.Object3D();
  let sIdx = 0;
  const railGeo = trackGeo(new THREE.BoxGeometry(trackLen, 0.16, 0.12));
  const midX = (xStart + xEnd) / 2;
  const midZ = getMainRailZ(midX);

  for (const lat of trackLateralOffsets) {
    // Perpendicular offset from tilted corridor (+lat goes South-Southwest, -lat goes North-Northeast)
    const cx = midX - sinR * lat;
    const cz = midZ + cosR * lat;

    for (const gaugeOff of [-0.54, 0.54]) {
      const rail = new THREE.Mesh(railGeo, mats.railSteel);
      rail.position.set(cx - sinR * gaugeOff, 0.18, cz + cosR * gaugeOff);
      rail.rotation.y = -RAIL_TILT_RAD;
      rail.matrixAutoUpdate = false;
      rail.updateMatrix();
      group.add(rail);
    }

    const startPx = xStart - sinR * lat;
    const startPz = getMainRailZ(xStart) + cosR * lat;
    for (let i = 0; i < sleepersPerTrack; i++) {
      const dist = i * sleeperSpacing;
      dummy.position.set(startPx + cosR * dist, 0.11, startPz + sinR * dist);
      dummy.rotation.set(0, -RAIL_TILT_RAD, 0);
      dummy.scale.set(1, 1, 1);
      dummy.updateMatrix();
      sleeperInst.setMatrixAt(sIdx++, dummy.matrix);
    }
  }
  sleeperInst.instanceMatrix.needsUpdate = true;
  sleeperInst.computeBoundingSphere();
  sleeperInst.matrixAutoUpdate = false;
  sleeperInst.updateMatrix();
  group.add(sleeperInst);

  // Helper to build a curved ballast + twin 1067 mm Cape-gauge rail line + instanced creosote wooden sleepers!
  function addCurvedRailLine(pts: THREE.Vector3[], ballastW: number, segments = 56, addSleepers = true) {
    const curve = new THREE.CatmullRomCurve3(pts);
    if (ballastW > 0) {
      const bGeo = trackGeo(new THREE.TubeGeometry(curve, segments, ballastW, 6, false));
      bGeo.scale(1, 0.02, 1);
      const bMesh = new THREE.Mesh(bGeo, mats.pbr.railBallast);
      bMesh.position.y = 0.08;
      bMesh.matrixAutoUpdate = false;
      bMesh.updateMatrix();
      group.add(bMesh);
    }

    if (addSleepers) {
      const curveLen = curve.getLength();
      const count = Math.max(8, Math.floor(curveLen / 1.9));
      const cSleepers = new THREE.InstancedMesh(sleeperGeo, mats.woodSleeper, count);
      cSleepers.receiveShadow = true;
      const pTmp = new THREE.Vector3();
      const tTmp = new THREE.Vector3();
      for (let i = 0; i < count; i++) {
        const u = i / Math.max(1, count - 1);
        curve.getPointAt(u, pTmp);
        curve.getTangentAt(u, tTmp);
        dummy.position.set(pTmp.x, 0.11, pTmp.z);
        dummy.rotation.set(0, Math.atan2(tTmp.z, -tTmp.x), 0);
        dummy.scale.set(1, 1, 1);
        dummy.updateMatrix();
        cSleepers.setMatrixAt(i, dummy.matrix);
      }
      cSleepers.instanceMatrix.needsUpdate = true;
      cSleepers.computeBoundingSphere();
      cSleepers.matrixAutoUpdate = false;
      cSleepers.updateMatrix();
      group.add(cSleepers);
    }

    for (const offset of [-0.54, 0.54]) {
      const shifted = pts.map((p, idx) => {
        const next = pts[Math.min(pts.length - 1, idx + 1)];
        const prev = pts[Math.max(0, idx - 1)];
        const tx = next.x - prev.x;
        const tz = next.z - prev.z;
        const l = Math.hypot(tx, tz) || 1;
        return new THREE.Vector3(p.x - (tz / l) * offset, 0.18, p.z + (tx / l) * offset);
      });
      const rCurve = new THREE.CatmullRomCurve3(shifted);
      const rGeo = trackGeo(new THREE.TubeGeometry(rCurve, segments, 0.12, 4, false));
      const rMesh = new THREE.Mesh(rGeo, mats.railSteel);
      rMesh.matrixAutoUpdate = false;
      rMesh.updateMatrix();
      group.add(rMesh);
    }
  }

  // DOUBLE-TRACK WEST MAIN LINE curving continuously SW from Taihoku Station past North Gate down 中華路一段 ALL THE WAY TO WANHUA STATION (萬華驛, z = 1175)!
  const zhonghuaSouthPts = [
    new THREE.Vector3(-535, 0.18, getMainRailZ(-535) + 22.5),
    new THREE.Vector3(-636, 0.18, -24),
    new THREE.Vector3(-698, 0.18, 48),
    new THREE.Vector3(-730, 0.18, 175),
    new THREE.Vector3(-758, 0.18, 380),
    new THREE.Vector3(-784, 0.18, 620),
    new THREE.Vector3(-810, 0.18, 860),
    new THREE.Vector3(-828, 0.18, 1040),
    new THREE.Vector3(-842, 0.18, 1175),
  ];
  const zhonghuaNorthPts = [
    new THREE.Vector3(-535, 0.18, getMainRailZ(-535) + 15.0),
    new THREE.Vector3(-646, 0.18, -32),
    new THREE.Vector3(-707, 0.18, 42),
    new THREE.Vector3(-739, 0.18, 175),
    new THREE.Vector3(-767, 0.18, 380),
    new THREE.Vector3(-793, 0.18, 620),
    new THREE.Vector3(-819, 0.18, 860),
    new THREE.Vector3(-837, 0.18, 1040),
    new THREE.Vector3(-851, 0.18, 1175),
  ];
  addCurvedRailLine(zhonghuaSouthPts, 12.5, 84, true);
  addCurvedRailLine(zhonghuaNorthPts, 0, 84, true);

  // 1940 Japanese-era Grade Crossings (北門平交道 & 西門平交道) + Semaphore Arm Signals (臂木式號誌機)
  const addGradeCrossing = (cx: number, cz: number, rotY: number) => {
    const cg = new THREE.Group();
    cg.position.set(cx, 0, cz);
    cg.rotation.y = rotY;
    const deck = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(16, 0.22, 10.5)), mats.woodSleeper);
    deck.position.y = 0.11;
    cg.add(deck);
    // Watchman hut + yellow/black striped counterweighted crossing barriers (遮斷機)
    const hut = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(2.6, 2.8, 2.4)), mats.pbr.hinokiTimber);
    hut.position.set(10.2, 1.4, -4.5);
    cg.add(hut);
    const hutRoof = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(3.1, 0.35, 2.9)), mats.photo.kawaraRoof);
    hutRoof.position.set(10.2, 2.95, -4.5);
    cg.add(hutRoof);
    for (const bx of [-9.4, 9.4]) {
      const post = new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(0.14, 0.16, 1.6, 6)), mats.darkIron);
      post.position.set(bx, 0.8, 4.8);
      cg.add(post);
      const arm = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.16, 5.2, 0.16)), mats.pbr.ochreTile13);
      arm.position.set(bx, 3.1, 4.8);
      arm.rotation.z = bx > 0 ? 0.32 : -0.32;
      cg.add(arm);
    }
    group.add(cg);
  };
  addGradeCrossing(-641, -28, 0.55);   // 北門平交道 (North Gate Grade Crossing)
  addGradeCrossing(-762, 380, -0.11);  // 西門平交道 (Ximen / Hengyang Grade Crossing)

  const addSemaphoreSignal = (sx: number, sz: number, rotY: number) => {
    const sg = new THREE.Group();
    sg.position.set(sx, 0, sz);
    sg.rotation.y = rotY;
    const mastLow = new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(0.11, 0.14, 2.8, 6)), mats.darkIron);
    mastLow.position.y = 1.4;
    sg.add(mastLow);
    const mastHi = new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(0.09, 0.11, 3.2, 6)), mats.pbr.whiteStoneBand);
    mastHi.position.y = 4.4;
    sg.add(mastHi);
    const blade = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(1.15, 0.24, 0.08)), mats.pbr.tatsunoBrick);
    blade.position.set(0.55, 5.35, 0);
    blade.rotation.z = -0.55; // Lowered -32 deg CLEAR aspect
    sg.add(blade);
    const blade2 = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.95, 0.22, 0.08)), mats.pbr.tatsunoBrick);
    blade2.position.set(0.45, 4.35, 0);
    sg.add(blade2);
    group.add(sg);
  };
  addSemaphoreSignal(60, getMainRailZ(60) + 28, 0);      // Roundhouse yard throat
  addSemaphoreSignal(-520, getMainRailZ(-520) + 28, 0);  // Taihoku West departure
  addSemaphoreSignal(-708, 95, -0.14);                   // Zhonghua Rd Southbound home
  addSemaphoreSignal(-822, 1020, -0.11);                 // Wanhua Station approach

  // 1918–1986 2nd-Gen WANHUA STATION (萬華驛 / 艋舺驛) at the southern Zhonghua Rd double-track terminus!
  // Verified via colorized postcard (26_slot4_wanhua_station_bangkah_postcard.jpg):
  //   1F red brick + 2F half-timbered white plaster/dark wood + steep hip-and-gable tile roof + iconic 唐破風 (Karahafu) canopy!
  const wanhuaSta = new THREE.Group();
  wanhuaSta.position.set(-814, 0, 1110);
  wanhuaSta.rotation.y = -0.11; // Parallel to Zhonghua Rd mainline tracks
  // Brick-edged covered platform directly flanking Southbound track (-835, 1110)
  const whPlat = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(6.8, 0.85, 76)), mats.pbr.tatsunoBrick);
  whPlat.position.set(-14.5, 0.42, 0);
  wanhuaSta.add(whPlat);
  const whPlatTop = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(6.5, 0.14, 75.5)), mats.sidewalkStone);
  whPlatTop.position.set(-14.5, 0.9, 0);
  wanhuaSta.add(whPlatTop);
  const whPlatCanopy = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(5.6, 0.28, 56)), mats.photo.kawaraRoof);
  whPlatCanopy.position.set(-14.0, 4.35, 0);
  wanhuaSta.add(whPlatCanopy);
  for (let pz = -24; pz <= 24; pz += 6) {
    const col = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.26, 3.6, 0.26)), mats.pbr.hinokiTimber);
    col.position.set(-13.8, 2.6, pz);
    wanhuaSta.add(col);
  }
  // 2-story Wanhua Station Headhouse (1F red brick + 2F half-timbered upper story + steep 入母屋 kawara roof + 唐破風 porch)
  const wh1F = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(11.5, 4.1, 30)), mats.pbr.tatsunoBrick);
  wh1F.position.set(-4.5, 2.05, 0);
  wanhuaSta.add(wh1F);
  const wh2F = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(10.6, 3.3, 19.5)), mats.pbr.washedTerrazzo);
  wh2F.position.set(-4.5, 5.75, 0);
  wanhuaSta.add(wh2F);
  // Half-timbered vertical & diagonal dark wood framing on 2F
  for (let tz = -8.5; tz <= 8.5; tz += 3.4) {
    const post = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(10.85, 3.3, 0.28)), mats.pbr.hinokiTimber);
    post.position.set(-4.5, 5.75, tz);
    wanhuaSta.add(post);
  }
  const wh2FWin = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(10.8, 1.35, 14.0)), mats.windowWarmNight);
  wh2FWin.position.set(-4.5, 5.85, 0);
  wanhuaSta.add(wh2FWin);
  // Steep hip-and-gable smoked kawara tile roof (lower wing roofs + upper central gable roof)
  const whLowerRoof = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(13.2, 1.3, 32.5)), mats.photo.kawaraRoof);
  whLowerRoof.position.set(-4.5, 4.65, 0);
  wanhuaSta.add(whLowerRoof);
  const whUpperRoof = new THREE.Mesh(trackGeo(new THREE.ConeGeometry(13.5, 4.2, 4)), mats.photo.kawaraRoof);
  whUpperRoof.rotation.y = Math.PI / 4;
  whUpperRoof.scale.set(0.85, 1.0, 1.45);
  whUpperRoof.position.set(-4.5, 9.45, 0);
  wanhuaSta.add(whUpperRoof);
  // Iconic Japanese Karahafu (唐破風) curved entrance canopy facing East street plaza (+X)
  const whPorchRoof = new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(3.4, 3.8, 5.2, 12, 1, false, 0, Math.PI)), mats.photo.kawaraRoof);
  whPorchRoof.rotation.z = Math.PI / 2;
  whPorchRoof.rotation.y = Math.PI / 2;
  whPorchRoof.scale.set(1.0, 0.52, 1.0);
  whPorchRoof.position.set(3.2, 4.15, 0);
  wanhuaSta.add(whPorchRoof);
  for (const pz of [-2.4, 2.4]) {
    const pCol = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.32, 3.8, 0.32)), mats.pbr.hinokiTimber);
    pCol.position.set(5.1, 1.9, pz);
    wanhuaSta.add(pCol);
  }
  group.add(wanhuaSta);

  // RESTORED: Iconic Northbound Tamsui Line (淡水線) calibrated strictly to 1945 US Army Map!
  // Peels off northmost main track, curves gracefully around Tobacco Factory (62, -162) & runs north at x=264..290!
  addCurvedRailLine(
    [
      new THREE.Vector3(-140, 0.18, getMainRailZ(-140) - 22.5),
      new THREE.Vector3(-48, 0.18, getMainRailZ(-48) - 22.5),
      new THREE.Vector3(137, 0.18, -101),
      new THREE.Vector3(231, 0.18, -199),
      new THREE.Vector3(264, 0.18, -335),
      new THREE.Vector3(277, 0.18, -573),
      new THREE.Vector3(286, 0.18, -872),
      new THREE.Vector3(290, 0.18, -965),
    ],
    7.5,
    64
  );
  // Tamsui Line passing track near Rear Station & Tobacco Factory
  addCurvedRailLine(
    [
      new THREE.Vector3(-230, 0.18, getMainRailZ(-230) - 22.5),
      new THREE.Vector3(-48, 0.18, getMainRailZ(-48) - 28.0),
      new THREE.Vector3(142, 0.18, -108),
      new THREE.Vector3(237, 0.18, -206),
      new THREE.Vector3(270, 0.18, -342),
    ],
    0,
    44
  );

  // Roundhouse Twin Lead Tracks fanning smoothly from main line (z ≈ -28) into Turntable at (140, 67)!
  addCurvedRailLine(
    [
      new THREE.Vector3(42, 0.18, getMainRailZ(42) + 22.5),
      new THREE.Vector3(88, 0.18, -8),
      new THREE.Vector3(118, 0.18, 24),
      new THREE.Vector3(134, 0.18, 57),
    ],
    7.5,
    32
  );
  addCurvedRailLine(
    [
      new THREE.Vector3(68, 0.18, getMainRailZ(68) + 15.0),
      new THREE.Vector3(106, 0.18, -10),
      new THREE.Vector3(128, 0.18, 24),
      new THREE.Vector3(139, 0.18, 55),
    ],
    0,
    32
  );

  // Kabayama Freight Yard (華山貨運站) 4 Real Steel Freight Siding Tracks branching smoothly from East Main Line into (860, 108)!
  const kabayamaOffsets = [-22, -8, 6, 20];
  for (const ko of kabayamaOffsets) {
    addCurvedRailLine(
      [
        new THREE.Vector3(480, 0.18, getMainRailZ(480) + 15.0),
        new THREE.Vector3(620, 0.18, getMainRailZ(620) + 42 + ko * 0.45),
        new THREE.Vector3(750, 0.18, 84 + ko * 0.85),
        new THREE.Vector3(845, 0.18, 108 + ko),
        new THREE.Vector3(945, 0.18, 108 + ko),
      ],
      0,
      44
    );
  }

  // Explicit Railway Turnout / Switch Crossovers (道岔與轉轍器) along tilted main corridor
  const switchSpecs: Array<[number, number, number, number]> = [
    [-330, 22.5, -295, 15.0],
    [-310, 7.5, -275, 0.0],
    [-290, -7.5, -255, -15.0],
    [-40, 15.0, -5, 7.5],
    [15, 0.0, 50, -7.5],
    [70, -15.0, 105, -22.5],
    [-420, 15.0, -385, 7.5],
    [410, 22.5, 445, 15.0],
  ];
  const leverPostGeo = trackGeo(new THREE.CylinderGeometry(0.08, 0.1, 1.35, 6));
  const leverLampGeo = trackGeo(new THREE.BoxGeometry(0.28, 0.28, 0.28));
  for (const [x1, l1, x2, l2] of switchSpecs) {
    const sx1 = x1 - sinR * l1;
    const sz1 = getMainRailZ(x1) + cosR * l1;
    const sx2 = x2 - sinR * l2;
    const sz2 = getMainRailZ(x2) + cosR * l2;
    const dx = sx2 - sx1;
    const dz = sz2 - sz1;
    const len = Math.hypot(dx, dz);
    const angle = Math.atan2(dx, dz);
    const mx = (sx1 + sx2) / 2;
    const mz = (sz1 + sz2) / 2;
    for (const off of [-0.54, 0.54]) {
      const swRail = new THREE.Mesh(
        trackGeo(new THREE.BoxGeometry(0.12, 0.16, len)),
        mats.railSteel
      );
      swRail.position.set(mx + Math.cos(angle) * off, 0.18, mz - Math.sin(angle) * off);
      swRail.rotation.y = angle;
      swRail.matrixAutoUpdate = false;
      swRail.updateMatrix();
      group.add(swRail);
    }
    const stand = new THREE.Mesh(leverPostGeo, mats.darkIron);
    stand.position.set(sx1, 0.68, sz1 + 1.8);
    stand.matrixAutoUpdate = false;
    stand.updateMatrix();
    group.add(stand);
    const target = new THREE.Mesh(leverLampGeo, mats.pbr.whiteStoneBand);
    target.position.set(sx1, 1.4, sz1 + 1.8);
    target.matrixAutoUpdate = false;
    target.updateMatrix();
    group.add(target);
  }

  // Pre-Underground Level Crossings (平交道木柵欄與警鈴柱: 中山北路 (323, -47)、承德路 (-46, -53)、北門、中華路!)
  const gateBarMat = new THREE.MeshStandardMaterial({ color: '#c8a33a', roughness: 0.6 });
  localMaterials.push(gateBarMat);
  const crossingSites: Array<[number, number, number]> = [
    [getEastSansendoX(-47.2), -47.2, getEastSansendoAngle(-47.2)], // 中山北路 (御成町通) 平交道 at (323, -47)!
    [-46, getMainRailZ(-46), 0],                                   // 承德路平交道
    [-702, 46, Math.PI / 2],                                       // 北門圓環西側平交道
    [-786, 610, Math.PI / 2],                                      // 中華路 × 榮町通 (衡陽路) 平交道
    [-812, 858, Math.PI / 2],                                      // 中華路 × 寶慶路平交道
  ];
  for (const [cx, cz, rot] of crossingSites) {
    const cg = new THREE.Group();
    cg.position.set(cx, 0, cz);
    cg.rotation.y = rot;
    const deck = new THREE.Mesh(
      trackGeo(new THREE.BoxGeometry(18, 0.14, rot === 0 ? 62 : 24)),
      mats.woodSleeper
    );
    deck.position.y = 0.14;
    cg.add(deck);
    const halfSpan = rot === 0 ? 36 : 15;
    for (const sideZ of [-halfSpan, halfSpan]) {
      for (const sideX of [-9.5, 9.5]) {
        const post = new THREE.Mesh(
          trackGeo(new THREE.CylinderGeometry(0.14, 0.18, 3.2, 6)),
          mats.darkIron
        );
        post.position.set(sideX, 1.6, sideZ);
        cg.add(post);
        const arm = new THREE.Mesh(
          trackGeo(new THREE.BoxGeometry(0.14, 5.2, 0.14)),
          gateBarMat
        );
        arm.position.set(sideX * 0.72, 3.1, sideZ);
        arm.rotation.z = sideX < 0 ? -0.35 : 0.35;
        cg.add(arm);
        // Shared Rail Signal Upgrade v5.3: X-crossbuck warning sign + red warning lamp atop crossing post!
        for (const rAng of [0.72, -0.72]) {
          const xb = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.95, 0.14, 0.06)), mats.pbr.whiteStoneBand);
          xb.position.set(sideX, 2.85, sideZ + 0.18);
          xb.rotation.z = rAng;
          cg.add(xb);
        }
        const bellLamp = new THREE.Mesh(trackGeo(new THREE.SphereGeometry(0.14, 8, 6)), warningRedMat);
        bellLamp.position.set(sideX, 3.35, sideZ);
        cg.add(bellLamp);
      }
    }
    cg.matrixAutoUpdate = false;
    cg.updateMatrix();
    group.add(cg);
  }

  // 6. Toggleable LOD 500m & 1,000m Metric Reference Rings
  const lodRingsGroup = new THREE.Group();
  lodRingsGroup.name = 'LodReferenceRings';

  function makeRing(radius: number, colorHex: string, opacity: number) {
    const ringGeo = trackGeo(new THREE.RingGeometry(radius - 1.5, radius + 1.5, 96));
    ringGeo.rotateX(-Math.PI / 2);
    const mat = new THREE.MeshBasicMaterial({
      color: new THREE.Color(colorHex),
      transparent: true,
      opacity,
      side: THREE.DoubleSide,
      depthWrite: false,
      polygonOffset: true,
      polygonOffsetFactor: -2,
    });
    localMaterials.push(mat);
    const mesh = new THREE.Mesh(ringGeo, mat);
    mesh.position.y = 0.55;
    lodRingsGroup.add(mesh);
  }
  makeRing(LOD0_RADIUS_M, '#d6b472', 0.65);
  makeRing(LOD1_RADIUS_M, '#8db0a6', 0.55);

  const axisMat = new THREE.LineBasicMaterial({
    color: new THREE.Color('#c8bfb0'),
    transparent: true,
    opacity: 0.32,
  });
  localMaterials.push(axisMat);
  const nsGeo = trackGeo(
    new THREE.BufferGeometry().setFromPoints([
      new THREE.Vector3(0, 0.55, -1000),
      new THREE.Vector3(0, 0.55, 1000),
    ])
  );
  const ewGeo = trackGeo(
    new THREE.BufferGeometry().setFromPoints([
      new THREE.Vector3(-1000, 0.55, 0),
      new THREE.Vector3(1000, 0.55, 0),
    ])
  );
  lodRingsGroup.add(new THREE.Line(nsGeo, axisMat));
  lodRingsGroup.add(new THREE.Line(ewGeo, axisMat));
  lodRingsGroup.visible = false;
  group.add(lodRingsGroup);

  return {
    group,
    lodRingsGroup,
    dispose: () => {
      for (const t of localTextures) t.dispose();
      for (const g of disposables) g.dispose();
      for (const m of localMaterials) m.dispose();
    },
  };
}
