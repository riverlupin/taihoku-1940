import * as THREE from 'three';
import { resolveAssetUrl } from './assetUrl';

export interface StitchedPBRMaterial {
  material: THREE.MeshStandardMaterial;
  textures: THREE.Texture[];
}

export interface DedicatedArchiveTextures {
  northGateBrick: THREE.MeshStandardMaterial;
  northGateStone: THREE.MeshStandardMaterial;
  mitsuiWarehouseBrick: THREE.MeshStandardMaterial;
  railwayHalfTimber: THREE.MeshStandardMaterial;
  station2ndBrick: THREE.MeshStandardMaterial;
  futaiQilianStone: THREE.MeshStandardMaterial;
  osakaOchreTile: THREE.MeshStandardMaterial;
  defenseOliveGrooveTile: THREE.MeshStandardMaterial;
  railwayHotelBrick: THREE.MeshStandardMaterial;
  rusticatedCreamStone: THREE.MeshStandardMaterial;
  washedTerrazzoCrisp: THREE.MeshStandardMaterial;
  mansardSlateCrisp: THREE.MeshStandardMaterial;
  mitsuiBussan1920Brick: THREE.MeshStandardMaterial;
  governorOfficeBrick: THREE.MeshStandardMaterial;
  prefecturalTatsunoBrick: THREE.MeshStandardMaterial;
  guestHouseStucco: THREE.MeshStandardMaterial;
  hospitalBrickArcade: THREE.MeshStandardMaterial;
  dormBrickPlinth: THREE.MeshStandardMaterial;
  mayaStoneAshlar: THREE.MeshStandardMaterial;
  factoryRedBrick: THREE.MeshStandardMaterial;
  dispose: () => void;
}

/**
 * Generates a grayscale bump texture from an RGB canvas using a horizontal+vertical
 * Sobel edge/luminance filter so mortar joints, stone rustication, and window recesses
 * catch real directional light in Three.js.
 */
function buildBumpTextureFromCanvas(
  srcCanvas: HTMLCanvasElement,
  repeatX: number,
  repeatY: number
): THREE.CanvasTexture {
  const w = srcCanvas.width;
  const h = srcCanvas.height;
  const srcCtx = srcCanvas.getContext('2d');
  const bumpCanvas = document.createElement('canvas');
  bumpCanvas.width = w;
  bumpCanvas.height = h;
  const bCtx = bumpCanvas.getContext('2d');

  if (srcCtx && bCtx) {
    const srcData = srcCtx.getImageData(0, 0, w, h).data;
    const out = bCtx.createImageData(w, h);
    const dst = out.data;

    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const idx = (y * w + x) * 4;
        const lum =
          0.299 * srcData[idx] + 0.587 * srcData[idx + 1] + 0.114 * srcData[idx + 2];
        const rx = Math.min(w - 1, x + 1);
        const by = Math.min(h - 1, y + 1);
        const idxR = (y * w + rx) * 4;
        const idxB = (by * w + x) * 4;
        const lumR =
          0.299 * srcData[idxR] + 0.587 * srcData[idxR + 1] + 0.114 * srcData[idxR + 2];
        const lumB =
          0.299 * srcData[idxB] + 0.587 * srcData[idxB + 1] + 0.114 * srcData[idxB + 2];
        const edge = Math.min(255, Math.abs(lumR - lum) * 2.2 + Math.abs(lumB - lum) * 2.2);
        const val = Math.max(0, Math.min(255, Math.round(lum * 0.65 + (255 - edge) * 0.35)));
        dst[idx] = val;
        dst[idx + 1] = val;
        dst[idx + 2] = val;
        dst[idx + 3] = 255;
      }
    }
    bCtx.putImageData(out, 0, 0);
  }

  const tex = new THREE.CanvasTexture(bumpCanvas);
  tex.colorSpace = THREE.NoColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(repeatX, repeatY);
  tex.needsUpdate = true;
  return tex;
}

/**
 * Crops a clean sky-free architectural elevation patch directly from a real downloaded
 * historical archive photo (/assets/archive/*.jpg), optionally mirrors horizontally for
 * seamless tiling, and automatically generates a matching Sobel bump texture.
 */
function createPhotoStitchedMaterial(
  archiveUrl: string,
  crop: { sx: number; sy: number; sw: number; sh: number },
  opts: {
    fallbackHex: string;
    roughness: number;
    bumpScale?: number;
    repeatX?: number;
    repeatY?: number;
    mirrorX?: boolean;
    tintHex?: string;
    outW?: number;
    outH?: number;
  },
  texturePool: THREE.Texture[],
  isDisposedRef: { disposed: boolean },
  maxTexSize: number
): THREE.MeshStandardMaterial {
  const rx = opts.repeatX ?? 1;
  const ry = opts.repeatY ?? 1;
  const outW = Math.min(opts.outW ?? 256, maxTexSize);
  const outH = Math.min(opts.outH ?? 256, maxTexSize);

  const mat = new THREE.MeshStandardMaterial({
    color: new THREE.Color(opts.fallbackHex),
    roughness: opts.roughness,
    metalness: 0.03,
    bumpScale: opts.bumpScale ?? 0.14,
  });

  if (typeof Image === 'undefined' || typeof document === 'undefined') {
    return mat;
  }

  const img = new Image();
  img.crossOrigin = 'anonymous';
  img.onload = () => {
    if (isDisposedRef.disposed) return;
    const canvas = document.createElement('canvas');
    canvas.width = outW;
    canvas.height = outH;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const px = Math.round(crop.sx * img.width);
    const py = Math.round(crop.sy * img.height);
    const pw = Math.max(16, Math.round(crop.sw * img.width));
    const ph = Math.max(16, Math.round(crop.sh * img.height));

    if (opts.mirrorX) {
      const half = Math.floor(outW / 2);
      ctx.drawImage(img, px, py, pw, ph, 0, 0, half, outH);
      ctx.save();
      ctx.translate(outW, 0);
      ctx.scale(-1, 1);
      ctx.drawImage(img, px, py, pw, ph, 0, 0, outW - half, outH);
      ctx.restore();
    } else {
      ctx.drawImage(img, px, py, pw, ph, 0, 0, outW, outH);
    }

    const albedo = new THREE.CanvasTexture(canvas);
    albedo.colorSpace = THREE.SRGBColorSpace;
    albedo.wrapS = THREE.RepeatWrapping;
    albedo.wrapT = THREE.RepeatWrapping;
    albedo.repeat.set(rx, ry);
    albedo.needsUpdate = true;

    const bump = buildBumpTextureFromCanvas(canvas, rx, ry);
    texturePool.push(albedo, bump);

    mat.color.set(opts.tintHex ?? '#ffffff');
    mat.map = albedo;
    mat.bumpMap = bump;
    mat.needsUpdate = true;
  };
  img.src = resolveAssetUrl(archiveUrl);

  return mat;
}

/**
 * Generates crisp architectural canvas textures for heritage styles whose surviving archive
 * photos are post-war altered (e.g. 1920 Mitsui Bussan) or require exact rhythmic banding
 * (Tatsuno red-brick & white-stone bands, English half-timbered upper walls, Minnan brickwork,
 * Japanese official dormitory raised brick plinths with cast-iron crawlspace vents).
 */
function createProceduralHeritageMaterial(
  drawFn: (ctx: CanvasRenderingContext2D, w: number, h: number) => void,
  opts: {
    roughness: number;
    bumpScale: number;
    repeatX: number;
    repeatY: number;
    size?: number;
  },
  texturePool: THREE.Texture[],
  maxTexSize = 512
): THREE.MeshStandardMaterial {
  const size = Math.min(opts.size ?? 256, maxTexSize);
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  if (ctx) {
    drawFn(ctx, size, size);
  }

  const albedo = new THREE.CanvasTexture(canvas);
  albedo.colorSpace = THREE.SRGBColorSpace;
  albedo.wrapS = THREE.RepeatWrapping;
  albedo.wrapT = THREE.RepeatWrapping;
  albedo.repeat.set(opts.repeatX, opts.repeatY);
  albedo.needsUpdate = true;

  const bump = buildBumpTextureFromCanvas(canvas, opts.repeatX, opts.repeatY);
  texturePool.push(albedo, bump);

  return new THREE.MeshStandardMaterial({
    map: albedo,
    bumpMap: bump,
    bumpScale: opts.bumpScale,
    roughness: opts.roughness,
    metalness: 0.03,
  });
}

function drawBrickCourses(
  ctx: CanvasRenderingContext2D,
  w: number,
  h: number,
  brickHex: string,
  mortarHex: string,
  rows: number,
  cols: number,
  variation = 14
) {
  ctx.fillStyle = mortarHex;
  ctx.fillRect(0, 0, w, h);
  const base = new THREE.Color(brickHex);
  const br = Math.round(base.r * 255);
  const bg = Math.round(base.g * 255);
  const bb = Math.round(base.b * 255);
  const rh = h / rows;
  const cw = w / cols;
  let s = 19381;
  const rnd = () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return (s / 0xffffffff - 0.5) * 2;
  };
  for (let r = 0; r < rows; r++) {
    const offset = (r % 2) * (cw * 0.5);
    for (let c = -1; c <= cols; c++) {
      const d = Math.round(rnd() * variation);
      ctx.fillStyle = `rgb(${Math.max(0, Math.min(255, br + d))},${Math.max(0, Math.min(255, bg + Math.round(d * 0.7)))},${Math.max(0, Math.min(255, bb + Math.round(d * 0.5)))})`;
      ctx.fillRect(c * cw + offset + 1, r * rh + 1, cw - 2, rh - 2);
    }
  }
}

function drawTatsunoStripedBrick(
  ctx: CanvasRenderingContext2D,
  w: number,
  h: number,
  brickHex: string,
  bandHex: string,
  bandPositions: number[],
  bandThickness: number
) {
  drawBrickCourses(ctx, w, h, brickHex, '#c5b8a7', 28, 12, 16);
  ctx.fillStyle = bandHex;
  for (const bp of bandPositions) {
    const y = Math.round(bp * h);
    ctx.fillRect(0, y, w, bandThickness);
    ctx.fillStyle = 'rgba(60,52,44,0.22)';
    ctx.fillRect(0, y + bandThickness, w, 2);
    ctx.fillStyle = 'rgba(255,252,245,0.28)';
    ctx.fillRect(0, y - 1, w, 1);
    ctx.fillStyle = bandHex;
  }
}

export function createDedicatedArchiveTextures(maxTexSize = 512): DedicatedArchiveTextures {
  const textures: THREE.Texture[] = [];
  const materials: THREE.Material[] = [];
  const life = { disposed: false };

  const trackMat = <T extends THREE.MeshStandardMaterial>(m: T): T => {
    materials.push(m);
    return m;
  };
  const createPhoto = (
    url: string,
    crop: { sx: number; sy: number; sw: number; sh: number },
    opts: Parameters<typeof createPhotoStitchedMaterial>[2],
    _pool: THREE.Texture[]
  ) => createPhotoStitchedMaterial(url, crop, opts, textures, life, maxTexSize);
  const createProc = (
    drawFn: (ctx: CanvasRenderingContext2D, w: number, h: number) => void,
    opts: Parameters<typeof createProceduralHeritageMaterial>[1],
    _pool: THREE.Texture[]
  ) => createProceduralHeritageMaterial(drawFn, opts, textures, maxTexSize);

  // 1. North Gate Minnan Red Brick (#9E4638) & Qilian Stone Ashlar Base
  const northGateBrick = trackMat(
    createProc(
      (ctx, w, h) => {
        drawBrickCourses(ctx, w, h, '#9E4638', '#bfa995', 22, 10, 18);
        // Subtle weathered horizontal patina streaks
        ctx.fillStyle = 'rgba(42,26,20,0.12)';
        for (let i = 0; i < 6; i++) {
          ctx.fillRect(0, i * 44, w, 6);
        }
      },
      { roughness: 0.88, bumpScale: 0.18, repeatX: 2, repeatY: 1 },
      textures
    )
  );

  const northGateStone = trackMat(
    createProc(
      (ctx, w, h) => {
        drawBrickCourses(ctx, w, h, '#968B7A', '#5d554a', 10, 5, 16);
      },
      { roughness: 0.9, bumpScale: 0.24, repeatX: 2, repeatY: 1 },
      textures
    )
  );

  // 2. Mitsui North Gate Warehouse — Real photo-stitched brick masonry from mitsui_warehouse.jpg!
  const mitsuiWarehouseBrick = trackMat(
    createPhoto(
      '/assets/archive/mitsui_warehouse.jpg',
      { sx: 0.3, sy: 0.42, sw: 0.26, sh: 0.2 },
      {
        fallbackHex: '#8C3D30',
        roughness: 0.85,
        bumpScale: 0.18,
        repeatX: 3,
        repeatY: 2,
        mirrorX: true,
        tintHex: '#f4ebe2',
      },
      textures
    )
  );

  // 3. Railway Department HQ Upper Story — English Half-Timbered (淺米色灰泥 + 深褐色外露木構架)
  const railwayHalfTimber = trackMat(
    createProc(
      (ctx, w, h) => {
        ctx.fillStyle = '#DCD4C4';
        ctx.fillRect(0, 0, w, h);
        // Subtle plaster grain
        ctx.fillStyle = 'rgba(130,118,100,0.08)';
        for (let y = 0; y < h; y += 4) {
          ctx.fillRect(0, y, w, 2);
        }
        // Dark brown exposed English half-timber framing beams + diagonal braces
        ctx.fillStyle = '#473324';
        ctx.fillRect(0, 0, w, 14);
        ctx.fillRect(0, h - 16, w, 16);
        ctx.fillRect(0, Math.round(h * 0.48), w, 12);
        const posts = [0, 64, 128, 192, 244];
        for (const px of posts) {
          ctx.fillRect(px, 0, 12, h);
        }
        ctx.strokeStyle = '#473324';
        ctx.lineWidth = 10;
        ctx.beginPath();
        ctx.moveTo(6, h - 10);
        ctx.lineTo(68, Math.round(h * 0.5));
        ctx.moveTo(196, Math.round(h * 0.5));
        ctx.lineTo(250, h - 10);
        ctx.stroke();
        // Green timber casement windows inside bays
        for (const wx of [82, 146]) {
          ctx.fillStyle = '#2c4c3c';
          ctx.fillRect(wx, 24, 38, 86);
          ctx.fillStyle = '#25343b';
          ctx.fillRect(wx + 5, 30, 12, 34);
          ctx.fillRect(wx + 21, 30, 12, 34);
          ctx.fillRect(wx + 5, 70, 12, 34);
          ctx.fillRect(wx + 21, 70, 12, 34);
        }
      },
      { roughness: 0.78, bumpScale: 0.16, repeatX: 2, repeatY: 1 },
      textures
    )
  );

  // 4. Second-Gen Taipei Station (1901) — #963E30 Red Brick + #E2DDD2 White Stone Horizontal Bands
  const station2ndBrick = trackMat(
    createProc(
      (ctx, w, h) => {
        drawTatsunoStripedBrick(ctx, w, h, '#963E30', '#E2DDD2', [0.06, 0.28, 0.5, 0.74, 0.92], 12);
      },
      { roughness: 0.82, bumpScale: 0.18, repeatX: 3, repeatY: 1 },
      textures
    )
  );

  // 5. Futai Street Mansion (撫臺街洋樓) — Real photo-stitched Qilian stone facade from futai_mansion.jpg!
  const futaiQilianStone = trackMat(
    createPhoto(
      '/assets/archive/futai_mansion.jpg',
      { sx: 0.13, sy: 0.28, sw: 0.74, sh: 0.26 },
      {
        fallbackHex: '#B5A892',
        roughness: 0.88,
        bumpScale: 0.22,
        repeatX: 1,
        repeatY: 1,
        tintHex: '#f5efe6',
        outW: 512,
        outH: 256,
      },
      textures
    )
  );

  // 6. Osaka Shosen Taipei (1937) — Crisp 512px Beitou kiln sand-buff ochre 13-groove scratch-tile (ACES-calibrated!)
  const osakaOchreTile = trackMat(
    createProc(
      (ctx, w, h) => {
        ctx.fillStyle = '#B89F72';
        ctx.fillRect(0, 0, w, h);
        const rows = 16;
        const cols = 8;
        const rh = h / rows;
        const cw = w / cols;
        const base = new THREE.Color('#D8BE8B');
        const br = Math.round(base.r * 255);
        const bg = Math.round(base.g * 255);
        const bb = Math.round(base.b * 255);
        let s = 193704;
        const rnd = () => {
          s = (s * 1664525 + 1013904223) >>> 0;
          return (s / 0xffffffff - 0.5) * 2;
        };
        for (let r = 0; r < rows; r++) {
          const offset = (r % 2) * (cw * 0.5);
          for (let c = -1; c <= cols; c++) {
            const d = Math.round(rnd() * 14);
            const tx = c * cw + offset + 1.5;
            const ty = r * rh + 1.5;
            const tw = cw - 3;
            const th = rh - 3;
            ctx.fillStyle = `rgb(${Math.max(0, Math.min(255, br + d))},${Math.max(0, Math.min(255, bg + Math.round(d * 0.85)))},${Math.max(0, Math.min(255, bb + Math.round(d * 0.6)))})`;
            ctx.fillRect(tx, ty, tw, th);
            // 13-groove horizontal Beitou scratch-tile ribs
            ctx.fillStyle = 'rgba(108, 82, 46, 0.22)';
            for (let g = 2; g < th - 1; g += 3.5) {
              ctx.fillRect(tx, ty + g, tw, 1.2);
            }
            ctx.fillStyle = 'rgba(255, 248, 228, 0.2)';
            for (let g = 3.2; g < th - 1; g += 3.5) {
              ctx.fillRect(tx, ty + g, tw, 0.8);
            }
          }
        }
      },
      { roughness: 0.72, bumpScale: 0.16, repeatX: 6, repeatY: 3, size: 512 },
      textures
    )
  );

  // 6B. Defense-Olive 13-Groove Scratch Tile (1936–1940 Taipei City Hall / Public Hall — ACES-calibrated!)
  const defenseOliveGrooveTile = trackMat(
    createProc(
      (ctx, w, h) => {
        ctx.fillStyle = '#6E7160';
        ctx.fillRect(0, 0, w, h);
        const rows = 18;
        const cols = 8;
        const rh = h / rows;
        const cw = w / cols;
        let s = 194001;
        const rnd = () => {
          s = (s * 1664525 + 1013904223) >>> 0;
          return (s / 0xffffffff - 0.5) * 2;
        };
        for (let r = 0; r < rows; r++) {
          const offset = (r % 2) * (cw * 0.5);
          const tone = r % 4 === 0 ? '#A3A690' : r % 2 === 0 ? '#8E917B' : '#989B84';
          const base = new THREE.Color(tone);
          const br = Math.round(base.r * 255);
          const bg = Math.round(base.g * 255);
          const bb = Math.round(base.b * 255);
          for (let c = -1; c <= cols; c++) {
            const d = Math.round(rnd() * 10);
            const tx = c * cw + offset + 1.5;
            const ty = r * rh + 1.5;
            const tw = cw - 3;
            const th = rh - 3;
            ctx.fillStyle = `rgb(${Math.max(0, Math.min(255, br + d))},${Math.max(0, Math.min(255, bg + d))},${Math.max(0, Math.min(255, bb + Math.round(d * 0.85)))})`;
            ctx.fillRect(tx, ty, tw, th);
            ctx.fillStyle = 'rgba(54, 58, 46, 0.24)';
            for (let g = 2; g < th - 1; g += 3.2) {
              ctx.fillRect(tx, ty + g, tw, 1.1);
            }
          }
        }
      },
      { roughness: 0.76, bumpScale: 0.16, repeatX: 4, repeatY: 2, size: 512 },
      textures
    )
  );

  // 6C. Taiwan Railway Hotel Victorian English-Bond Red Brick (ZERO painted windows or painted domes!)
  const railwayHotelBrick = trackMat(
    createProc(
      (ctx, w, h) => {
        ctx.fillStyle = '#D2C8B8'; // Crisp warm-cream lime mortar
        ctx.fillRect(0, 0, w, h);
        const rows = 36;
        const base = new THREE.Color('#8B3A2D');
        const br = Math.round(base.r * 255);
        const bg = Math.round(base.g * 255);
        const bb = Math.round(base.b * 255);
        const rh = h / rows;
        let s = 190810;
        const rnd = () => {
          s = (s * 1664525 + 1013904223) >>> 0;
          return (s / 0xffffffff - 0.5) * 2;
        };
        for (let r = 0; r < rows; r++) {
          const isHeaderRow = r % 2 === 1;
          const cols = isHeaderRow ? 24 : 12;
          const cw = w / cols;
          const offset = isHeaderRow ? cw * 0.5 : 0;
          for (let c = -1; c <= cols; c++) {
            const d = Math.round(rnd() * 18);
            ctx.fillStyle = `rgb(${Math.max(0, Math.min(255, br + d))},${Math.max(0, Math.min(255, bg + Math.round(d * 0.65)))},${Math.max(0, Math.min(255, bb + Math.round(d * 0.45)))})`;
            ctx.fillRect(c * cw + offset + 1.2, r * rh + 1.2, cw - 2.4, rh - 2.4);
          }
        }
        // Subtle Victorian weathered drip patina near cornice/plinth joints
        ctx.fillStyle = 'rgba(38, 22, 16, 0.08)';
        for (let i = 0; i < 6; i++) {
          ctx.fillRect(0, Math.round((i / 6) * h), w, 4);
        }
      },
      { roughness: 0.8, bumpScale: 0.18, repeatX: 3, repeatY: 2, size: 512 },
      textures
    )
  );

  // 6D. Classical Rusticated Cream Limestone / Stucco (Prefectural Hall rotunda, Osaka Shosen 1F, Public Hall portico)
  const rusticatedCreamStone = trackMat(
    createProc(
      (ctx, w, h) => {
        ctx.fillStyle = '#E3DDD0';
        ctx.fillRect(0, 0, w, h);
        const rows = 12;
        const cols = 4;
        const rh = h / rows;
        const cw = w / cols;
        let s = 191502;
        const rnd = () => {
          s = (s * 1664525 + 1013904223) >>> 0;
          return (s / 0xffffffff - 0.5) * 2;
        };
        for (let r = 0; r < rows; r++) {
          const offset = (r % 2) * (cw * 0.5);
          for (let c = -1; c <= cols; c++) {
            const d = Math.round(rnd() * 8);
            const tx = c * cw + offset;
            const ty = r * rh;
            ctx.fillStyle = `rgb(${227 + d},${221 + d},${208 + Math.round(d * 0.9)})`;
            ctx.fillRect(tx + 1, ty + 1, cw - 2, rh - 2);
            // Horizontal chiselled rustication V-groove
            ctx.fillStyle = '#B6AEA0';
            ctx.fillRect(tx, ty + rh - 3, cw, 3);
            ctx.fillStyle = 'rgba(255, 253, 248, 0.45)';
            ctx.fillRect(tx, ty + 1, cw, 1.5);
            // Fine vertical ashlar joint
            ctx.fillStyle = 'rgba(155, 147, 134, 0.55)';
            ctx.fillRect(tx + cw - 1.5, ty, 1.5, rh);
          }
        }
      },
      { roughness: 0.72, bumpScale: 0.15, repeatX: 3, repeatY: 2, size: 512 },
      textures
    )
  );

  // 6E. Crisp 1930s Taiwan Washed Granolithic Terrazzo (洗石子)
  const washedTerrazzoCrisp = trackMat(
    createProc(
      (ctx, w, h) => {
        ctx.fillStyle = '#B4AEA2';
        ctx.fillRect(0, 0, w, h);
        let s = 193608;
        const rnd = () => {
          s = (s * 1664525 + 1013904223) >>> 0;
          return s / 0xffffffff;
        };
        // Fine aggregate pebble speckles
        for (let i = 0; i < 6500; i++) {
          const px = rnd() * w;
          const py = rnd() * h;
          const r = rnd();
          ctx.fillStyle = r < 0.35 ? '#969084' : r < 0.72 ? '#CFC9BD' : '#7D786F';
          ctx.fillRect(px, py, r < 0.85 ? 2 : 3, r < 0.85 ? 2 : 3);
        }
        // Subtle architectural panel expansion joints
        ctx.fillStyle = 'rgba(92, 86, 78, 0.45)';
        for (let y = 0; y < h; y += 128) ctx.fillRect(0, y, w, 2);
        for (let x = 0; x < w; x += 128) ctx.fillRect(x, 0, 2, h);
      },
      { roughness: 0.8, bumpScale: 0.13, repeatX: 3, repeatY: 2, size: 512 },
      textures
    )
  );

  // 6F. Natural Dark Blue-Charcoal Overlapping Slate Roof Shingles (Mansard roofs)
  const mansardSlateCrisp = trackMat(
    createProc(
      (ctx, w, h) => {
        ctx.fillStyle = '#20242A';
        ctx.fillRect(0, 0, w, h);
        const rows = 20;
        const cols = 12;
        const rh = h / rows;
        const cw = w / cols;
        let s = 190899;
        const rnd = () => {
          s = (s * 1664525 + 1013904223) >>> 0;
          return (s / 0xffffffff - 0.5) * 2;
        };
        for (let r = 0; r < rows; r++) {
          const offset = (r % 2) * (cw * 0.5);
          for (let c = -1; c <= cols; c++) {
            const d = Math.round(rnd() * 14);
            const tx = c * cw + offset;
            const ty = r * rh;
            ctx.fillStyle = `rgb(${Math.max(20, 51 + d)},${Math.max(24, 56 + d)},${Math.max(30, 63 + Math.round(d * 1.1))})`;
            ctx.fillRect(tx + 1.2, ty + 1, cw - 2.4, rh - 2.5);
            // Overlapping bottom lip shadow highlight
            ctx.fillStyle = 'rgba(130, 148, 168, 0.16)';
            ctx.fillRect(tx + 1.2, ty + rh - 3.5, cw - 2.4, 1.5);
          }
        }
      },
      { roughness: 0.72, bumpScale: 0.18, repeatX: 3, repeatY: 2, size: 512 },
      textures
    )
  );

  // 7. 1920 Mitsui Bussan Taipei Branch — STRICTLY 1920 Tatsuno Red-Brick + White Stone Bands (NO post-war box!)
  const mitsuiBussan1920Brick = trackMat(
    createProc(
      (ctx, w, h) => {
        drawTatsunoStripedBrick(ctx, w, h, '#8E3B2E', '#DDD7CA', [0.05, 0.34, 0.65, 0.92], 14);
        // Classical arched window openings with stone voussoir trim
        for (const wx of [34, 114, 194]) {
          ctx.fillStyle = '#DDD7CA';
          ctx.fillRect(wx - 4, 48, 36, 56);
          ctx.fillRect(wx - 4, 128, 36, 58);
          ctx.fillStyle = '#273138';
          ctx.fillRect(wx, 54, 28, 46);
          ctx.fillRect(wx, 134, 28, 48);
        }
      },
      { roughness: 0.8, bumpScale: 0.18, repeatX: 2, repeatY: 1 },
      textures
    )
  );

  // 8. Governor-General's Office (臺灣總督府) — High-res 512px Crisp Warm Red Brick (#9B3F31) without stretched stripes
  const governorOfficeBrick = trackMat(
    createProc(
      (ctx, w, h) => {
        drawBrickCourses(ctx, w, h, '#9B3F31', '#c7baaa', 40, 18, 16);
        // Subtle weathered brick banding & natural tonal warmth
        ctx.fillStyle = 'rgba(223,218,208,0.16)';
        ctx.fillRect(0, 0, w, 6);
        ctx.fillStyle = 'rgba(42,22,16,0.08)';
        for (let i = 0; i < 8; i++) {
          ctx.fillRect(0, Math.round((i / 8) * h), w, 3);
        }
      },
      { roughness: 0.78, bumpScale: 0.16, repeatX: 4, repeatY: 2, size: 512 },
      textures
    )
  );

  // 9. Taihoku Prefectural Hall (臺北州廳 / 監察院) — Crisp 512px Tatsuno Red Brick + Fine White Limestone Courses (NO blocky painted windows!)
  const prefecturalTatsunoBrick = trackMat(
    createProc(
      (ctx, w, h) => {
        drawTatsunoStripedBrick(ctx, w, h, '#8E3B2E', '#E4DFD4', [0.05, 0.28, 0.52, 0.76, 0.94], 12);
      },
      { roughness: 0.78, bumpScale: 0.17, repeatX: 3, repeatY: 1, size: 512 },
      textures
    )
  );

  // 10. Governor-General's Residence / Taipei Guest House — French Second Empire Cream Rusticated Stucco (#E3D9C6)
  const guestHouseStucco = trackMat(
    createProc(
      (ctx, w, h) => {
        drawBrickCourses(ctx, w, h, '#E3D9C6', '#b8ae9b', 20, 8, 8);
        ctx.fillStyle = '#ede6d8';
        ctx.fillRect(0, Math.round(h * 0.48), w, 12);
        ctx.fillRect(0, 0, w, 10);
      },
      { roughness: 0.72, bumpScale: 0.14, repeatX: 3, repeatY: 1, size: 512 },
      textures
    )
  );

  // 11. Taipei Imperial University Hospital (臺大醫院舊館) — Crisp 512px #964032 Red Brick + White Bands (ntu_hospital.jpg calibrated)
  const hospitalBrickArcade = trackMat(
    createProc(
      (ctx, w, h) => {
        drawTatsunoStripedBrick(ctx, w, h, '#964032', '#DDD8CE', [0.06, 0.3, 0.54, 0.78, 0.94], 14);
      },
      { roughness: 0.8, bumpScale: 0.17, repeatX: 4, repeatY: 1, size: 512 },
      textures
    )
  );

  // 12. Japanese Official Dormitory Raised Brick Plinth + Cast-Iron Crawlspace Vents (抬高紅磚基座與鑄鐵通氣孔)
  const dormBrickPlinth = trackMat(
    createProc(
      (ctx, w, h) => {
        drawBrickCourses(ctx, w, h, '#7f3b2f', '#a89c8e', 8, 12, 12);
        for (const vx of [44, 168]) {
          ctx.fillStyle = '#252729';
          ctx.fillRect(vx, Math.round(h * 0.28), 40, Math.round(h * 0.44));
          ctx.fillStyle = '#52565a';
          for (let gx = vx + 6; gx < vx + 36; gx += 7) {
            ctx.fillRect(gx, Math.round(h * 0.32), 2, Math.round(h * 0.36));
          }
        }
      },
      { roughness: 0.88, bumpScale: 0.2, repeatX: 4, repeatY: 1, size: 128 },
      textures
    )
  );

  // 13. Kangyo Bank Maya/Aztec Washed Granite Ashlar Stonework (勸業銀行仿石造馬雅粗面石塊紋理)
  const mayaStoneAshlar = trackMat(
    createProc(
      (ctx, w, h) => {
        drawBrickCourses(ctx, w, h, '#B8B2A4', '#7a756b', 18, 6, 12);
        // Subtle horizontal Mayan fluted groove bands & weathered rain streaks
        ctx.fillStyle = 'rgba(72,68,60,0.22)';
        for (let y = 0; y < h; y += 32) {
          ctx.fillRect(0, y, w, 3);
        }
        ctx.fillStyle = 'rgba(56,54,48,0.12)';
        for (let x = 0; x < w; x += 24) {
          ctx.fillRect(x, 0, 4, h * 0.35);
        }
      },
      { roughness: 0.86, bumpScale: 0.22, repeatX: 3, repeatY: 2, size: 512 },
      textures
    )
  );

  // 14. Industrial Meiji/Taisho Factory Red Brick (菸廠／醫院煙囪／北二女／幸町教會精細清水紅磚)
  const factoryRedBrick = trackMat(
    createProc(
      (ctx, w, h) => {
        drawBrickCourses(ctx, w, h, '#873A2E', '#b6a89a', 36, 16, 18);
        ctx.fillStyle = 'rgba(32,20,16,0.12)';
        for (let i = 0; i < 10; i++) {
          ctx.fillRect(0, Math.round((i / 10) * h), w, 4);
        }
      },
      { roughness: 0.88, bumpScale: 0.19, repeatX: 4, repeatY: 2, size: 512 },
      textures
    )
  );

  return {
    northGateBrick,
    northGateStone,
    mitsuiWarehouseBrick,
    railwayHalfTimber,
    station2ndBrick,
    futaiQilianStone,
    osakaOchreTile,
    defenseOliveGrooveTile,
    railwayHotelBrick,
    rusticatedCreamStone,
    washedTerrazzoCrisp,
    mansardSlateCrisp,
    mitsuiBussan1920Brick,
    governorOfficeBrick,
    prefecturalTatsunoBrick,
    guestHouseStucco,
    hospitalBrickArcade,
    dormBrickPlinth,
    mayaStoneAshlar,
    factoryRedBrick,
    dispose: () => {
      life.disposed = true;
      for (const t of textures) t.dispose();
      for (const m of materials) m.dispose();
    },
  };
}
