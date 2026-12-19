import type { MaterialId } from './types';

export interface WorkerTextureRequest {
  size: number;
  specs: Array<{
    id: MaterialId;
    rgb: [number, number, number];
  }>;
}

export interface WorkerTexturePayload {
  id: MaterialId;
  size: number;
  albedoBuffer: ArrayBuffer;
  bumpBuffer: ArrayBuffer;
}

function hash2d(x: number, y: number, seed: number): number {
  let n = (x * 374761393 + y * 668265263 + seed * 1442695041) | 0;
  n = (n ^ (n >>> 13)) * 1274126177;
  return ((n ^ (n >>> 16)) >>> 0) / 4294967295;
}

function clampByte(v: number): number {
  return v < 0 ? 0 : v > 255 ? 255 : v | 0;
}

export function synthesizeMaterialBuffers(
  id: MaterialId,
  rgb: [number, number, number],
  size: number
): WorkerTexturePayload {
  const albedo = new Uint8Array(size * size * 4);
  const bump = new Uint8Array(size * size * 4);
  const [br, bg, bb] = rgb;

  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const idx = (y * size + x) * 4;
      const n1 = hash2d(x, y, 17);
      const n2 = hash2d(x >> 2, y >> 2, 53);
      const n3 = hash2d(x >> 3, y >> 3, 97);
      const streak = hash2d(x >> 2, y >> 5, 131);

      let r = br;
      let g = bg;
      let b = bb;
      let h = 128;

      if (id === 'tatsunoBrick') {
        // Staggered red brick courses + mortar #ABA498 + Taipei humid vertical weathering
        const rowH = Math.max(8, size >> 4);
        const colW = rowH * 2;
        const row = Math.floor(y / rowH);
        const shift = (row % 2) * (colW >> 1);
        const bx = (x + shift) % colW;
        const by = y % rowH;
        const isMortar = by < 2 || bx < 2;
        if (isMortar) {
          r = 171 + (n1 - 0.5) * 14;
          g = 164 + (n1 - 0.5) * 14;
          b = 152 + (n1 - 0.5) * 14;
          h = 72;
        } else {
          const brickTone = (hash2d(Math.floor((x + shift) / colW), row, 211) - 0.5) * 26;
          const damp = streak * 22;
          r = br + brickTone - damp + (n1 - 0.5) * 10;
          g = bg + brickTone * 0.5 - damp * 0.8 + (n1 - 0.5) * 8;
          b = bb + brickTone * 0.4 - damp * 0.7 + (n1 - 0.5) * 8;
          h = 155 + (n1 - 0.5) * 35;
        }
      } else if (id === 'ochreTile13' || id === 'defenseOliveTile') {
        // Beitou kiln unglazed 13-groove vertical corrugated scratch tiles
        const tileW = Math.max(16, size >> 3);
        const tileH = Math.max(8, size >> 4);
        const tx = x % tileW;
        const ty = y % tileH;
        const colIdx = Math.floor(x / tileW);
        const rowIdx = Math.floor(y / tileH);
        const isJoint = ty < 1 || tx < 1;
        if (isJoint) {
          r = br * 0.68;
          g = bg * 0.68;
          b = bb * 0.68;
          h = 56;
        } else {
          const groovePhase = ((tx / tileW) * 13) % 1;
          const ridge = Math.sin(groovePhase * Math.PI * 2);
          const kilnVar = (hash2d(colIdx, rowIdx, 307) - 0.5) * 18;
          const shade = ridge * 14 + kilnVar + (n1 - 0.5) * 8;
          r = br + shade;
          g = bg + shade * 0.95;
          b = bb + shade * 0.9;
          h = 140 + ridge * 68;
        }
      } else if (id === 'washedTerrazzo') {
        // Washed stone aggregate: white calcite + dark Yilan stone flecks + expansion joints
        const isJoint = x % (size >> 1) === 0 || y % (size >> 1) === 0;
        if (isJoint) {
          r = br * 0.78;
          g = bg * 0.78;
          b = bb * 0.78;
          h = 78;
        } else {
          const fleck = n1 > 0.84 ? 26 : n1 < 0.16 ? -32 : (n2 - 0.5) * 14;
          r = br + fleck;
          g = bg + fleck;
          b = bb + fleck;
          h = 128 + fleck * 1.4;
        }
      } else if (id === 'whiteStoneBand' || id === 'classicalStucco') {
        // Ashlar cut stone blocks with subtle limestone mineral variation
        const blockH = size >> 2;
        const blockW = size >> 1;
        const row = Math.floor(y / blockH);
        const shift = (row % 2) * (blockW >> 1);
        const bx = (x + shift) % blockW;
        const by = y % blockH;
        const seam = bx < 2 || by < 2;
        const grain = (n1 - 0.5) * 12 + (n3 - 0.5) * 10 - streak * 8;
        r = (seam ? br * 0.84 : br) + grain;
        g = (seam ? bg * 0.84 : bg) + grain;
        b = (seam ? bb * 0.84 : bb) + grain;
        h = seam ? 80 : 140 + (n1 - 0.5) * 20;
      } else if (id === 'oxidizedCopper') {
        // Standing-seam copper dome panels with 25-year verdigris patina streaks
        const ribW = Math.max(12, size >> 4);
        const rx = x % ribW;
        const isRib = rx < 2;
        const patina = (n2 - 0.5) * 22 - streak * 16;
        r = (isRib ? br * 0.82 : br) + patina * 0.7;
        g = (isRib ? bg * 0.92 : bg) + patina;
        b = (isRib ? bb * 0.88 : bb) + patina * 0.9;
        h = isRib ? 215 : 122 + (n1 - 0.5) * 16;
      } else if (id === 'mansardSlate') {
        // Overlapping diamond/fish-scale dark grey-blue slate shingles
        const rowH = Math.max(10, size >> 4);
        const colW = rowH;
        const row = Math.floor(y / rowH);
        const shift = (row % 2) * (colW >> 1);
        const sx = (x + shift) % colW;
        const sy = y % rowH;
        const edge = sy < 2 || sx < 1;
        const slateVar = (hash2d(Math.floor((x + shift) / colW), row, 401) - 0.5) * 18;
        r = (edge ? br * 0.65 : br) + slateVar + (n1 - 0.5) * 7;
        g = (edge ? bg * 0.65 : bg) + slateVar + (n1 - 0.5) * 7;
        b = (edge ? bb * 0.7 : bb) + slateVar + (n1 - 0.5) * 9;
        h = edge ? 68 : 138 + (sy / rowH) * 45;
      } else if (id === 'japaneseBlackTile') {
        // Corrugated Japanese smoked ceramic kawara tiles (wavy vertical channels + horizontal overlap)
        const waveW = Math.max(10, size >> 4);
        const rowH = Math.max(14, size >> 3);
        const phase = (x % waveW) / waveW;
        const wave = Math.sin(phase * Math.PI * 2);
        const isLap = y % rowH < 2;
        const shade = wave * 18 + (isLap ? -16 : 0) + (n1 - 0.5) * 7;
        r = br + shade;
        g = bg + shade;
        b = bb + shade * 1.05;
        h = 135 + wave * 82 - (isLap ? 40 : 0);
      } else if (id === 'hinokiTimber') {
        // Horizontal overlapping tar-stained hinoki clapboard (下見板張)
        const plankH = Math.max(12, size >> 4);
        const py = y % plankH;
        const plankIdx = Math.floor(y / plankH);
        const grain = Math.sin((x * 0.08 + plankIdx * 3.1) + n2 * 2) * 7;
        const shadow = py < 2 ? -24 : (py / plankH) * 10;
        const pVar = (hash2d(0, plankIdx, 509) - 0.5) * 14;
        r = br + shadow + grain + pVar;
        g = bg + shadow * 0.9 + grain * 0.8 + pVar * 0.85;
        b = bb + shadow * 0.8 + grain * 0.7 + pVar * 0.75;
        h = py < 2 ? 50 : 120 + (py / plankH) * 75 + grain * 2;
      } else if (id === 'andesiteStone') {
        // Rough Qili'an / Guanyinshan andesite stone fortress blocks (North Gate)
        const rowH = size >> 3;
        const colW = size >> 2;
        const row = Math.floor(y / rowH);
        const shift = (row % 2) * (colW >> 1);
        const bx = (x + shift) % colW;
        const by = y % rowH;
        const seam = bx < 2 || by < 2;
        const blockVar = (hash2d(Math.floor((x + shift) / colW), row, 613) - 0.5) * 28;
        const rough = (n1 - 0.5) * 18 + (n2 - 0.5) * 16;
        r = (seam ? br * 0.65 : br) + blockVar + rough;
        g = (seam ? bg * 0.65 : bg) + blockVar + rough;
        b = (seam ? bb * 0.65 : bb) + blockVar + rough;
        h = seam ? 55 : 145 + rough * 1.8;
      } else if (id === 'northGateVermilion') {
        // Aged Minnan dark vermilion plaster with subtle weathering
        const patch = (n3 - 0.5) * 24 - streak * 18;
        r = br + patch + (n1 - 0.5) * 10;
        g = bg + patch * 0.55 + (n1 - 0.5) * 8;
        b = bb + patch * 0.5 + (n1 - 0.5) * 8;
        h = 128 + (n1 - 0.5) * 26 + (n2 - 0.5) * 18;
      } else if (id === 'asphalt1940') {
        // Coarse 1940s tar & gravel road, no modern thermoplastic markings
        const grit = (n1 - 0.5) * 24 + (n2 - 0.5) * 14;
        r = br + grit;
        g = bg + grit;
        b = bb + grit;
        h = 128 + grit * 2.2;
      } else if (id === 'arcadeConcrete') {
        // Concrete sidewalk & 3.64m arcade square slab grid
        const slab = size >> 2;
        const seam = x % slab < 2 || y % slab < 2;
        const grit = (n1 - 0.5) * 12 + (n3 - 0.5) * 10;
        r = (seam ? br * 0.78 : br) + grit;
        g = (seam ? bg * 0.78 : bg) + grit;
        b = (seam ? bb * 0.78 : bb) + grit;
        h = seam ? 75 : 135 + grit * 1.3;
      } else if (id === 'railBallast') {
        // Coarse crushed granite/andesite track ballast gravel
        const stone = (n1 - 0.5) * 44 + (n2 - 0.5) * 26;
        r = br + stone;
        g = bg + stone * 0.96;
        b = bb + stone * 0.92;
        h = 128 + stone * 2.4;
      } else {
        // busGreen painted metal body with subtle sheen variation
        const subtle = (n1 - 0.5) * 6;
        r = br + subtle;
        g = bg + subtle;
        b = bb + subtle;
        h = 128 + subtle;
      }

      albedo[idx] = clampByte(r);
      albedo[idx + 1] = clampByte(g);
      albedo[idx + 2] = clampByte(b);
      albedo[idx + 3] = 255;

      const hb = clampByte(h);
      bump[idx] = hb;
      bump[idx + 1] = hb;
      bump[idx + 2] = hb;
      bump[idx + 3] = 255;
    }
  }

  return {
    id,
    size,
    albedoBuffer: albedo.buffer,
    bumpBuffer: bump.buffer,
  };
}

// Execute only when running inside a Web Worker context
if (typeof self !== 'undefined' && typeof (self as unknown as Worker).postMessage === 'function' && typeof window === 'undefined') {
  self.onmessage = (event: MessageEvent<WorkerTextureRequest>) => {
    const { size, specs } = event.data;
    const payloads: WorkerTexturePayload[] = [];
    const transferables: Transferable[] = [];
    for (const spec of specs) {
      const result = synthesizeMaterialBuffers(spec.id, spec.rgb, size);
      payloads.push(result);
      transferables.push(result.albedoBuffer, result.bumpBuffer);
    }
    (self as unknown as Worker).postMessage({ payloads }, transferables);
  };
}
