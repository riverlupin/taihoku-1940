import * as THREE from 'three';

/**
 * Real punched-out semicircular arched facade wall via Shape + ExtrudeGeometry.
 * Eliminates Lego-block look on porticos, Mitsui Warehouse, North Gate, and Post Office.
 */
export function createArchedWallGeo(
  width: number,
  height: number,
  depth: number,
  archCount: number,
  archWidth: number,
  archSpringY: number
): THREE.ExtrudeGeometry {
  const shape = new THREE.Shape();
  const hw = width / 2;
  shape.moveTo(-hw, 0);
  shape.lineTo(hw, 0);
  shape.lineTo(hw, height);
  shape.lineTo(-hw, height);
  shape.closePath();

  const bayW = width / Math.max(1, archCount);
  const archRadius = Math.min(archWidth * 0.5, bayW * 0.39);

  for (let i = 0; i < archCount; i++) {
    const cx = -hw + (i + 0.5) * bayW;
    const hole = new THREE.Path();
    hole.moveTo(cx - archRadius, 0.05);
    hole.lineTo(cx - archRadius, archSpringY);
    hole.absarc(cx, archSpringY, archRadius, Math.PI, 0, true);
    hole.lineTo(cx + archRadius, 0.05);
    hole.closePath();
    shape.holes.push(hole);
  }

  const geo = new THREE.ExtrudeGeometry(shape, {
    depth,
    bevelEnabled: true,
    bevelThickness: 0.08,
    bevelSize: 0.06,
    bevelSegments: 2,
    curveSegments: 12,
  });
  geo.translate(0, 0.06, -depth / 2);
  // Normalize UVs in world meters so brick/stone courses never stretch across extruded walls
  const pos = geo.attributes.position;
  const nor = geo.attributes.normal;
  const uv = geo.attributes.uv;
  for (let i = 0; i < pos.count; i++) {
    const u = (Math.abs(nor.getX(i)) > 0.5 ? pos.getZ(i) : pos.getX(i)) * 0.14;
    const v = pos.getY(i) * 0.18;
    uv.setXY(i, u, v);
  }
  uv.needsUpdate = true;
  return geo;
}

/**
 * Sculpted 3D Baroque / Renaissance rooftop gable pediment (triangular, curved Swan-neck, or stepped).
 */
export function createBaroquePedimentGeo(
  width: number,
  height: number,
  depth: number,
  variant: 'triangle' | 'curved' | 'stepped' = 'curved'
): THREE.ExtrudeGeometry {
  const shape = new THREE.Shape();
  const hw = width / 2;
  shape.moveTo(-hw, 0);
  shape.lineTo(hw, 0);

  if (variant === 'triangle') {
    shape.lineTo(hw, height * 0.25);
    shape.lineTo(0, height);
    shape.lineTo(-hw, height * 0.25);
  } else if (variant === 'curved') {
    shape.lineTo(hw, height * 0.3);
    shape.lineTo(hw * 0.62, height * 0.38);
    shape.absarc(0, height * 0.38, hw * 0.62, 0, Math.PI, false);
    shape.lineTo(-hw, height * 0.3);
  } else {
    shape.lineTo(hw, height * 0.42);
    shape.lineTo(hw * 0.68, height * 0.42);
    shape.lineTo(hw * 0.68, height * 0.72);
    shape.lineTo(hw * 0.36, height * 0.72);
    shape.lineTo(hw * 0.36, height);
    shape.lineTo(-hw * 0.36, height);
    shape.lineTo(-hw * 0.36, height * 0.72);
    shape.lineTo(-hw * 0.68, height * 0.72);
    shape.lineTo(-hw * 0.68, height * 0.42);
    shape.lineTo(-hw, height * 0.42);
  }
  shape.closePath();

  const geo = new THREE.ExtrudeGeometry(shape, {
    depth,
    bevelEnabled: true,
    bevelThickness: 0.06,
    bevelSize: 0.05,
    bevelSegments: 2,
    curveSegments: 10,
  });
  geo.translate(0, 0.05, -depth / 2);
  return geo;
}

/**
 * True pitched gabled roof (切妻屋頂) with overhanging eaves, normalized UVs for kawara tile textures.
 */
export function createGabledRoofGeo(
  width: number,
  height: number,
  depth: number
): THREE.ExtrudeGeometry {
  const shape = new THREE.Shape();
  const hw = width / 2;
  shape.moveTo(-hw, 0);
  shape.lineTo(hw, 0);
  shape.lineTo(0, height);
  shape.closePath();

  const geo = new THREE.ExtrudeGeometry(shape, {
    depth,
    bevelEnabled: false,
  });
  geo.translate(0, 0, -depth / 2);
  // Normalize UVs so seamless roof tile texture tiles crisply across slope instead of stretching in world meters
  const uv = geo.attributes.uv;
  for (let i = 0; i < uv.count; i++) {
    uv.setXY(i, uv.getX(i) * 0.14, uv.getY(i) * 0.14);
  }
  uv.needsUpdate = true;
  return geo;
}

/**
 * Classical Baroque/Renaissance ribbed copper dome (Taipei Prefectural Hall / National Taiwan Museum)
 * built with smooth LatheGeometry + raised meridian ribs + oculus drum + crowning cupola lantern.
 */
export function createRibbedDomeGroup(
  radius: number,
  domeHeight: number,
  drumHeight: number,
  ribCount: number,
  domeMat: THREE.Material,
  drumMat: THREE.Material,
  darkMat: THREE.Material,
  track: <T extends THREE.BufferGeometry>(g: T) => T
): THREE.Group {
  const g = new THREE.Group();

  // Drum with recessed oculus windows
  const drum = new THREE.Mesh(
    track(new THREE.CylinderGeometry(radius * 0.98, radius * 1.03, drumHeight, 24)),
    drumMat
  );
  drum.position.y = drumHeight / 2;
  g.add(drum);

  // Drum cornice ring
  const cornice = new THREE.Mesh(
    track(new THREE.CylinderGeometry(radius * 1.07, radius * 1.03, 0.45, 24)),
    drumMat
  );
  cornice.position.y = drumHeight + 0.2;
  g.add(cornice);

  // Oculus drum windows
  const winCount = Math.min(12, Math.max(6, ribCount));
  const winGeo = track(new THREE.BoxGeometry(radius * 0.22, drumHeight * 0.56, 0.35));
  for (let i = 0; i < winCount; i++) {
    const a = (i / winCount) * Math.PI * 2;
    const w = new THREE.Mesh(winGeo, darkMat);
    w.position.set(Math.cos(a) * (radius * 0.99), drumHeight * 0.52, Math.sin(a) * (radius * 0.99));
    w.rotation.y = -a + Math.PI / 2;
    g.add(w);
  }

  // Smooth classical slightly-ogival dome profile via LatheGeometry
  const pts: THREE.Vector2[] = [];
  const segs = 12;
  for (let i = 0; i <= segs; i++) {
    const t = i / segs;
    const angle = t * (Math.PI * 0.5);
    const r = Math.max(0.15, Math.cos(angle) * radius * (1 + Math.sin(angle * 2) * 0.04));
    const y = drumHeight + 0.35 + Math.sin(angle) * domeHeight;
    pts.push(new THREE.Vector2(r, y));
  }
  const domeGeo = track(new THREE.LatheGeometry(pts, 24));
  const domeMesh = new THREE.Mesh(domeGeo, domeMat);
  g.add(domeMesh);

  // Raised 3D structural ribs arching along dome meridians
  const ribCurvePts: THREE.Vector3[] = [];
  for (let i = 0; i <= 8; i++) {
    const t = i / 8;
    const angle = t * (Math.PI * 0.48);
    const r = Math.cos(angle) * (radius + 0.14);
    const y = drumHeight + 0.35 + Math.sin(angle) * (domeHeight + 0.12);
    ribCurvePts.push(new THREE.Vector3(r, y, 0));
  }
  const ribCurve = new THREE.CatmullRomCurve3(ribCurvePts);
  const ribGeo = track(new THREE.TubeGeometry(ribCurve, 10, Math.max(0.1, radius * 0.028), 5, false));
  for (let i = 0; i < ribCount; i++) {
    const rib = new THREE.Mesh(ribGeo, drumMat);
    rib.rotation.y = (i / ribCount) * Math.PI * 2;
    g.add(rib);
  }

  // Crowning cupola lantern + spire finial
  const lanternY = drumHeight + domeHeight + 0.3;
  const lantern = new THREE.Mesh(
    track(new THREE.CylinderGeometry(radius * 0.2, radius * 0.24, radius * 0.32, 12)),
    drumMat
  );
  lantern.position.y = lanternY + radius * 0.14;
  g.add(lantern);

  const lanternCap = new THREE.Mesh(
    track(new THREE.ConeGeometry(radius * 0.24, radius * 0.26, 12)),
    domeMat
  );
  lanternCap.position.y = lanternY + radius * 0.42;
  g.add(lanternCap);

  const finial = new THREE.Mesh(
    track(new THREE.CylinderGeometry(0.05, 0.1, radius * 0.36, 6)),
    darkMat
  );
  finial.position.y = lanternY + radius * 0.68;
  g.add(finial);

  return g;
}

/**
 * True rectangular truncated hipped Mansard roof (centered XZ, base y=0, flat deck y=height).
 * Uses world-meter normalized UVs (~0.18 * meters) so slate shingle textures stay razor sharp
 * with zero cone pinching or stretching.
 */
export function createTruncatedMansardGeo(
  botW: number,
  botD: number,
  topW: number,
  topD: number,
  height: number
): THREE.BufferGeometry {
  const bw = botW * 0.5;
  const bd = botD * 0.5;
  const tw = topW * 0.5;
  const td = topD * 0.5;
  const uvScale = 0.18;

  const positions: number[] = [];
  const uvs: number[] = [];

  const pushQuad = (
    p0: [number, number, number],
    p1: [number, number, number],
    p2: [number, number, number],
    p3: [number, number, number],
    uLen: number,
    vLen: number
  ) => {
    // Two CCW triangles facing outward: (p0,p1,p2) and (p0,p2,p3)
    positions.push(...p0, ...p1, ...p2, ...p0, ...p2, ...p3);
    const uMax = uLen * uvScale;
    const vMax = vLen * uvScale;
    uvs.push(0, 0, uMax, 0, uMax, vMax, 0, 0, uMax, vMax, 0, vMax);
  };

  const slopeFrontBack = Math.hypot(height, bd - td);
  const slopeLeftRight = Math.hypot(height, bw - tw);

  // Front (+Z)
  pushQuad([-bw, 0, bd], [bw, 0, bd], [tw, height, td], [-tw, height, td], botW, slopeFrontBack);
  // Back (-Z)
  pushQuad([bw, 0, -bd], [-bw, 0, -bd], [-tw, height, -td], [tw, height, -td], botW, slopeFrontBack);
  // Right (+X)
  pushQuad([bw, 0, bd], [bw, 0, -bd], [tw, height, -td], [tw, height, td], botD, slopeLeftRight);
  // Left (-X)
  pushQuad([-bw, 0, -bd], [-bw, 0, bd], [-tw, height, td], [-tw, height, -td], botD, slopeLeftRight);
  // Flat Top Deck (+Y)
  pushQuad([-tw, height, td], [tw, height, td], [tw, height, -td], [-tw, height, -td], topW, topD);

  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  geo.computeVertexNormals();
  return geo;
}

/**
 * Victorian / Meiji wrought-iron Mansard roof cresting (鐵藝屋脊欄杆) around deckW x deckD perimeter.
 */
export function createRoofCrestingGroup(
  deckW: number,
  deckD: number,
  height: number,
  ironMat: THREE.Material,
  track: <T extends THREE.BufferGeometry>(g: T) => T
): THREE.Group {
  const g = new THREE.Group();
  const hw = deckW * 0.5;
  const hd = deckD * 0.5;
  const railThick = 0.08;

  const railEW = track(new THREE.BoxGeometry(deckW, railThick, railThick));
  const railNS = track(new THREE.BoxGeometry(railThick, railThick, deckD));
  for (const ry of [0.16, height * 0.72]) {
    for (const sz of [-hd, hd]) {
      const m = new THREE.Mesh(railEW, ironMat);
      m.position.set(0, ry, sz);
      g.add(m);
    }
    for (const sx of [-hw, hw]) {
      const m = new THREE.Mesh(railNS, ironMat);
      m.position.set(sx, ry, 0);
      g.add(m);
    }
  }

  const pikeGeo = track(new THREE.CylinderGeometry(0.02, 0.045, height, 5));
  const finialGeo = track(new THREE.ConeGeometry(0.065, 0.2, 5));
  const countX = Math.max(2, Math.round(deckW / 1.1));
  const countZ = Math.max(2, Math.round(deckD / 1.1));

  const addPike = (px: number, pz: number) => {
    const p = new THREE.Mesh(pikeGeo, ironMat);
    p.position.set(px, height * 0.5, pz);
    g.add(p);
    const f = new THREE.Mesh(finialGeo, ironMat);
    f.position.set(px, height + 0.06, pz);
    g.add(f);
  };

  for (let i = 0; i <= countX; i++) {
    const px = -hw + (i / countX) * deckW;
    addPike(px, -hd);
    addPike(px, hd);
  }
  for (let i = 1; i < countZ; i++) {
    const pz = -hd + (i / countZ) * deckD;
    addPike(-hw, pz);
    addPike(hw, pz);
  }
  return g;
}

/**
 * 5-ring concave-flared pyramidal Oriental Koa-shiki / Hōgyō-zukuri (興亞式寶形造) roof
 * with normalized tile UVs and underside eave soffit.
 */
export function createConcavePyramidalRoofGeo(
  baseW: number,
  baseD: number,
  height: number,
  flare = 0.22
): THREE.BufferGeometry {
  const rings = 5;
  const positions: number[] = [];
  const uvs: number[] = [];
  const uvScale = 0.22;

  const ringPts = (t: number): Array<[number, number, number]> => {
    const factor = Math.max(0.015, (1 - t) * (1 - flare * Math.sin(t * Math.PI)));
    const hx = baseW * 0.5 * factor;
    const hz = baseD * 0.5 * factor;
    const y = t * height;
    return [
      [-hx, y, hz],
      [hx, y, hz],
      [hx, y, -hz],
      [-hx, y, -hz],
    ];
  };

  const pushTri = (
    a: [number, number, number],
    b: [number, number, number],
    c: [number, number, number],
    ua: [number, number],
    ub: [number, number],
    uc: [number, number]
  ) => {
    positions.push(...a, ...b, ...c);
    uvs.push(...ua, ...ub, ...uc);
  };

  for (let r = 0; r < rings; r++) {
    const t0 = r / rings;
    const t1 = (r + 1) / rings;
    const p0 = ringPts(t0);
    const p1 = ringPts(t1);
    const v0 = t0 * height * 1.45 * uvScale;
    const v1 = t1 * height * 1.45 * uvScale;
    for (let s = 0; s < 4; s++) {
      const sn = (s + 1) % 4;
      const sideLen = s % 2 === 0 ? baseW : baseD;
      const uMax = sideLen * uvScale;
      pushTri(p0[s], p0[sn], p1[sn], [0, v0], [uMax, v0], [uMax, v1]);
      pushTri(p0[s], p1[sn], p1[s], [0, v0], [uMax, v1], [0, v1]);
    }
  }

  // Underside eave soffit (facing down -Y)
  const b = ringPts(0);
  pushTri(b[0], b[2], b[1], [0, 0], [1, 1], [1, 0]);
  pushTri(b[0], b[3], b[2], [0, 0], [0, 1], [1, 1]);

  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  geo.computeVertexNormals();
  return geo;
}

/**
 * Generates authentic 1940s Taihoku vertical wooden & enamel signboard textures
 * directly inspired by the Sakaemachi historical street photograph.
 */
export function createVintageSignboardMaterials(): {
  materials: THREE.MeshStandardMaterial[];
  textures: THREE.CanvasTexture[];
} {
  const entries: Array<{ text: string; bg: string; fg: string; border: string }> = [
    { text: '菊元百貨店', bg: '#26211d', fg: '#e5d4a6', border: '#9c8354' },
    { text: 'アサヒ洋服', bg: '#ede6d6', fg: '#1e2022', border: '#5c554c' },
    { text: '和泉園茶行', bg: '#2a332a', fg: '#e8dfc9', border: '#7b8c78' },
    { text: '大正堂藥局', bg: '#682c24', fg: '#f2e8d4', border: '#c4a678' },
    { text: '榮町桐田商', bg: '#1e2226', fg: '#ece5d6', border: '#8c8376' },
    { text: '臺北驛旅館', bg: '#3b2e24', fg: '#eedfb8', border: '#b39562' },
  ];

  const materials: THREE.MeshStandardMaterial[] = [];
  const textures: THREE.CanvasTexture[] = [];

  for (const e of entries) {
    const canvas = document.createElement('canvas');
    canvas.width = 96;
    canvas.height = 384;
    const ctx = canvas.getContext('2d');
    if (ctx) {
      ctx.fillStyle = e.bg;
      ctx.fillRect(0, 0, 96, 384);
      ctx.strokeStyle = e.border;
      ctx.lineWidth = 5;
      ctx.strokeRect(5, 5, 86, 374);
      ctx.fillStyle = e.fg;
      ctx.font = 'bold 52px "Noto Serif TC", serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      const chars = Array.from(e.text);
      const step = 340 / Math.max(1, chars.length);
      chars.forEach((ch, idx) => {
        ctx.fillText(ch, 48, 36 + idx * step + step * 0.35);
      });
    }
    const tex = new THREE.CanvasTexture(canvas);
    tex.colorSpace = THREE.SRGBColorSpace;
    textures.push(tex);
    materials.push(
      new THREE.MeshStandardMaterial({
        map: tex,
        roughness: 0.72,
        metalness: 0.08,
      })
    );
  }

  return { materials, textures };
}

/**
 * 2.0 Extended Shophouse Signboard Kit: 16 authentic vertical projecting enamel/wood hanging signs
 * plus 12 horizontal 1F lintel fascia plaques for district-varied Taihoku commercial streets.
 */
export function createShophouseSignboardKit(): {
  verticalMaterials: THREE.MeshStandardMaterial[];
  horizontalMaterials: THREE.MeshStandardMaterial[];
  textures: THREE.CanvasTexture[];
} {
  const verticalEntries: Array<{ text: string; bg: string; fg: string; border: string }> = [
    { text: '新高堂書店', bg: '#20242b', fg: '#f0dfaf', border: '#a88f59' },
    { text: '辻利茶舗', bg: '#263829', fg: '#efe5ce', border: '#879f7d' },
    { text: '盛進商行', bg: '#6a2c24', fg: '#f3e9d6', border: '#c5a573' },
    { text: '資生堂藥粧', bg: '#ece4d3', fg: '#231f1c', border: '#8a392e' },
    { text: '榮町時計店', bg: '#1b2029', fg: '#f2e8d4', border: '#a59268' },
    { text: '大倉本店', bg: '#322921', fg: '#eddcb0', border: '#b39562' },
    { text: '菊元榮町通', bg: '#281f1b', fg: '#f2dfa8', border: '#be9852' },
    { text: '山水亭料理', bg: '#5a2923', fg: '#f0e7d5', border: '#9d7f55' },
    { text: '文明堂文具', bg: '#243241', fg: '#eef0ec', border: '#88a1b5' },
    { text: '大正堂藥局', bg: '#682c24', fg: '#f2e8d4', border: '#c4a678' },
    { text: 'アサヒ洋服', bg: '#ede6d6', fg: '#1e2022', border: '#5c554c' },
    { text: '和泉園茶行', bg: '#2a332a', fg: '#e8dfc9', border: '#7b8c78' },
    { text: '臺灣書籍社', bg: '#2d261f', fg: '#ede0be', border: '#9e8960' },
    { text: '高砂寫真館', bg: '#1f2326', fg: '#eae5da', border: '#918778' },
    { text: '蓬萊旅社', bg: '#3b2e24', fg: '#eedfb8', border: '#b39562' },
    { text: '建成批發商', bg: '#453528', fg: '#eee4d0', border: '#967c5c' },
  ];

  const horizontalEntries: Array<{ text: string; bg: string; fg: string; border: string }> = [
    { text: '株式會社盛進商行', bg: '#26211d', fg: '#f0dfa8', border: '#a68b58' },
    { text: '新高堂書籍雜誌', bg: '#1e2736', fg: '#f2e8d4', border: '#9ba8b8' },
    { text: '辻利宇治茶舗', bg: '#253628', fg: '#efe5cd', border: '#879f7d' },
    { text: '臺北洋品百貨商', bg: '#5e2922', fg: '#f4ebda', border: '#c2a475' },
    { text: '大倉時計眼鏡店', bg: '#1d1f23', fg: '#f1e4be', border: '#ad9462' },
    { text: '榮町寫真器材行', bg: '#ebe3d3', fg: '#212224', border: '#5f594f' },
    { text: '本町太陽堂書局', bg: '#2c221d', fg: '#eeddb2', border: '#9f8659' },
    { text: '表町南國商事社', bg: '#22313c', fg: '#eef0ea', border: '#859dad' },
    { text: '京町和洋雜貨舗', bg: '#633329', fg: '#f3ebd8', border: '#bfa174' },
    { text: '大和町茶葉商行', bg: '#323828', fg: '#eee4cb', border: '#8e967a' },
    { text: '建成南北貨批發', bg: '#3f2f23', fg: '#efe3ca', border: '#a38762' },
    { text: '蓬萊驛前旅社', bg: '#2b241e', fg: '#f2e2b8', border: '#b0915a' },
  ];

  const textures: THREE.CanvasTexture[] = [];
  const verticalMaterials: THREE.MeshStandardMaterial[] = [];
  const horizontalMaterials: THREE.MeshStandardMaterial[] = [];

  for (const e of verticalEntries) {
    const canvas = document.createElement('canvas');
    canvas.width = 96;
    canvas.height = 384;
    const ctx = canvas.getContext('2d');
    if (ctx) {
      ctx.fillStyle = e.bg;
      ctx.fillRect(0, 0, 96, 384);
      ctx.strokeStyle = e.border;
      ctx.lineWidth = 5;
      ctx.strokeRect(5, 5, 86, 374);
      ctx.fillStyle = e.fg;
      ctx.font = 'bold 50px "Noto Serif TC", serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      const chars = Array.from(e.text);
      const step = 338 / Math.max(1, chars.length);
      chars.forEach((ch, idx) => {
        ctx.fillText(ch, 48, 34 + idx * step + step * 0.38);
      });
    }
    const tex = new THREE.CanvasTexture(canvas);
    tex.colorSpace = THREE.SRGBColorSpace;
    textures.push(tex);
    verticalMaterials.push(new THREE.MeshStandardMaterial({ map: tex, roughness: 0.68, metalness: 0.1 }));
  }

  for (const e of horizontalEntries) {
    const canvas = document.createElement('canvas');
    canvas.width = 256;
    canvas.height = 64;
    const ctx = canvas.getContext('2d');
    if (ctx) {
      ctx.fillStyle = e.bg;
      ctx.fillRect(0, 0, 256, 64);
      ctx.strokeStyle = e.border;
      ctx.lineWidth = 4;
      ctx.strokeRect(4, 4, 248, 56);
      ctx.fillStyle = e.fg;
      ctx.font = 'bold 28px "Noto Serif TC", serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(e.text, 128, 34);
    }
    const tex = new THREE.CanvasTexture(canvas);
    tex.colorSpace = THREE.SRGBColorSpace;
    textures.push(tex);
    horizontalMaterials.push(new THREE.MeshStandardMaterial({ map: tex, roughness: 0.72, metalness: 0.06 }));
  }

  return { verticalMaterials, horizontalMaterials, textures };
}
