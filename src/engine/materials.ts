import * as THREE from 'three';
import { PBR_PALETTE } from './spatialData';
import type { MaterialId } from './types';
import { synthesizeMaterialBuffers, type WorkerTexturePayload } from './pbrWorker';
import { resolveAssetUrl } from './assetUrl';
import { applyJapaneseAgingShader } from './weatheringShader';

/** Verified photo-referenced AI-generated architectural & urban PBR texture assets */
export const GENERATED_TEXTURE_PATHS = {
  stationFacade: '/src/assets/images/taihoku_station_facade_1796344340178.jpg',
  tatsunoFacade: '/src/assets/images/tatsuno_baroque_facade_1796344346218.jpg',
  shophouseRow: '/src/assets/images/sakaemachi_shophouse_row_1796344344388.jpg',
  kawaraRoof: '/src/assets/images/japanese_dorm_roof_tile_1796344344739.jpg',
  roadAsphalt: '/src/assets/images/taihoku_road_asphalt_1796344345619.jpg',
  hinokiWall: '/src/assets/images/taihoku_hinoki_wall_1796344345772.jpg',
} as const;

export interface PhotoTextureMaterials {
  stationFacade: THREE.MeshStandardMaterial;
  cityHallFacade: THREE.MeshStandardMaterial;
  tatsunoFacade: THREE.MeshStandardMaterial;
  shophouseBrick: THREE.MeshStandardMaterial;
  shophouseOchre: THREE.MeshStandardMaterial;
  shophouseTerrazzo: THREE.MeshStandardMaterial;
  kawaraRoof: THREE.MeshStandardMaterial;
  roadBoulevard: THREE.MeshStandardMaterial;
  roadAvenue: THREE.MeshStandardMaterial;
  roadAlley: THREE.MeshStandardMaterial;
  hinokiDormWall: THREE.MeshStandardMaterial;
}

export interface MaterialLibrary {
  pbr: Record<MaterialId, THREE.MeshStandardMaterial>;
  photo: PhotoTextureMaterials;
  windowDay: THREE.MeshStandardMaterial;
  windowWarmNight: THREE.MeshStandardMaterial;
  darkIron: THREE.MeshStandardMaterial;
  railSteel: THREE.MeshStandardMaterial;
  woodSleeper: THREE.MeshStandardMaterial;
  parkGrass: THREE.MeshStandardMaterial;
  palmTrunk: THREE.MeshStandardMaterial;
  palmFrond: THREE.MeshStandardMaterial;
  foliageCanopy: THREE.MeshStandardMaterial;
  busCream: THREE.MeshStandardMaterial;
  lampPole: THREE.MeshStandardMaterial;
  lampBulb: THREE.MeshStandardMaterial;
  lod2Horizon: THREE.MeshStandardMaterial;
  sidewalkStone: THREE.MeshStandardMaterial;
  applyWartimeTint: (amount: number) => void;
  setNightIllumination: (nightFactor: number, blackoutFactor: number) => void;
  bootWorkerTextures: (
    renderer: THREE.WebGLRenderer,
    isSoftwareGl: boolean,
    onReady: () => void,
    overrideTexSize?: 128 | 256
  ) => () => void;
  dispose: () => void;
}

const BASE_HEX_CACHE = new Map<MaterialId, THREE.Color>();
const WARTIME_TINT_COLOR = new THREE.Color('#5a6050');

export function createMaterialLibrary(): MaterialLibrary {
  const textures: THREE.Texture[] = [];
  const pbr = {} as Record<MaterialId, THREE.MeshStandardMaterial>;

  (Object.keys(PBR_PALETTE) as MaterialId[]).forEach((id) => {
    const spec = PBR_PALETTE[id];
    const baseColor = new THREE.Color(spec.hex);
    BASE_HEX_CACHE.set(id, baseColor.clone());
    pbr[id] = new THREE.MeshStandardMaterial({
      color: baseColor,
      roughness: spec.roughness,
      metalness: spec.metalness,
      bumpScale: spec.bumpScale,
    });
    pbr[id].name = `PBR_${id}`;
    if (id !== 'busGreen' && id !== 'asphalt1940' && id !== 'railBallast') {
      applyJapaneseAgingShader(pbr[id]);
    }
  });

  // Load 6 photo-referenced architectural & urban textures via single-fetch image cache
  // (clones share the underlying Texture.source image so each file is fetched & decoded once!)
  const loader = new THREE.TextureLoader();
  const baseTexByUrl = new Map<string, THREE.Texture>();

  const loadTex = (
    url: string,
    repeatX: number,
    repeatY: number,
    offsetX = 0,
    offsetY = 0,
    rotateRad = 0
  ): THREE.Texture => {
    const resolved = resolveAssetUrl(url);
    let base = baseTexByUrl.get(resolved);
    let tex: THREE.Texture;
    if (!base) {
      base = loader.load(resolved);
      baseTexByUrl.set(resolved, base);
      tex = base;
    } else {
      tex = base.clone();
      tex.source = base.source;
      tex.needsUpdate = true;
    }
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(repeatX, repeatY);
    tex.offset.set(offsetX, offsetY);
    if (rotateRad !== 0) {
      tex.center.set(0.5, 0.5);
      tex.rotation = rotateRad;
    }
    textures.push(tex);
    return tex;
  };

  // 1. Third-Gen Taipei Station & Defense-Olive Taipei City Hall (photo-referenced modernist terrazzo & 13-groove tile)
  const stationTex = loadTex(GENERATED_TEXTURE_PATHS.stationFacade, 1, 1);
  const cityHallTex = loadTex(GENERATED_TEXTURE_PATHS.stationFacade, 3, 1);

  // 2. Tatsuno Red-Brick Baroque Facade (cropped strictly to u: 0..0.44 pure arched brick elevation strip!)
  const tatsunoTex = loadTex(GENERATED_TEXTURE_PATHS.tatsunoFacade, 0.43, 0.96, 0.0, 0.02);

  // 3. Sakaemachi / Omotemachi 1940 Continuous Shophouse Facades (3 horizontal slices, v: 0..0.88 below sky)
  const shopBrickTex = loadTex(GENERATED_TEXTURE_PATHS.shophouseRow, 0.21, 0.87, 0.0, 0.0);
  const shopOchreTex = loadTex(GENERATED_TEXTURE_PATHS.shophouseRow, 0.38, 0.87, 0.21, 0.0);
  const shopTerrazzoTex = loadTex(GENERATED_TEXTURE_PATHS.shophouseRow, 0.4, 0.87, 0.59, 0.0);

  // 4. Seamless Japanese Smoked Black Kawara Clay Roof Tiles
  const kawaraTex = loadTex(GENERATED_TEXTURE_PATHS.kawaraRoof, 3, 2);

  // 5. Seamless 1940s Weathered Asphalt Roads with Tire Wear & Stone Drainage Gutters
  const roadBoulevardTex = loadTex(GENERATED_TEXTURE_PATHS.roadAsphalt, 1, 36);
  const roadAvenueTex = loadTex(GENERATED_TEXTURE_PATHS.roadAsphalt, 1, 24);
  const roadAlleyTex = loadTex(GENERATED_TEXTURE_PATHS.roadAsphalt, 1, 10);

  // 6. Seamless Japanese Hinoki Rain-Clapboard & Sliding Lattice Windows (1 story slice: v repeat 0.5)
  const hinokiTex = loadTex(GENERATED_TEXTURE_PATHS.hinokiWall, 2, 0.48, 0, 0.02);

  const photo: PhotoTextureMaterials = {
    stationFacade: new THREE.MeshStandardMaterial({
      map: stationTex,
      color: new THREE.Color('#eae5da'),
      roughness: 0.84,
      metalness: 0.03,
    }),
    cityHallFacade: new THREE.MeshStandardMaterial({
      map: cityHallTex,
      color: new THREE.Color('#8e957c'), // 1940 Defense Olive 13-groove tile tint!
      roughness: 0.82,
      metalness: 0.04,
    }),
    tatsunoFacade: new THREE.MeshStandardMaterial({
      map: tatsunoTex,
      color: new THREE.Color('#f4ede4'),
      roughness: 0.86,
      metalness: 0.03,
    }),
    shophouseBrick: new THREE.MeshStandardMaterial({
      map: shopBrickTex,
      color: new THREE.Color('#f0e8df'),
      roughness: 0.87,
      metalness: 0.03,
    }),
    shophouseOchre: new THREE.MeshStandardMaterial({
      map: shopOchreTex,
      color: new THREE.Color('#f2ebde'),
      roughness: 0.85,
      metalness: 0.03,
    }),
    shophouseTerrazzo: new THREE.MeshStandardMaterial({
      map: shopTerrazzoTex,
      color: new THREE.Color('#ebe7df'),
      roughness: 0.86,
      metalness: 0.03,
    }),
    kawaraRoof: new THREE.MeshStandardMaterial({
      map: kawaraTex,
      color: new THREE.Color('#dadce0'),
      roughness: 0.78,
      metalness: 0.08,
    }),
    roadBoulevard: new THREE.MeshStandardMaterial({
      map: roadBoulevardTex,
      color: new THREE.Color('#d2cfc8'),
      roughness: 0.92,
      metalness: 0.02,
    }),
    roadAvenue: new THREE.MeshStandardMaterial({
      map: roadAvenueTex,
      color: new THREE.Color('#cec9c0'),
      roughness: 0.93,
      metalness: 0.02,
    }),
    roadAlley: new THREE.MeshStandardMaterial({
      map: roadAlleyTex,
      color: new THREE.Color('#b9b2a4'),
      roughness: 0.95,
      metalness: 0.0,
    }),
    hinokiDormWall: new THREE.MeshStandardMaterial({
      map: hinokiTex,
      color: new THREE.Color('#e8dfd4'),
      roughness: 0.88,
      metalness: 0.02,
    }),
  };

  // Apply subtle World-Space Japanese Masonry Aging across shophouses & historic street facades
  for (const key of [
    'stationFacade',
    'cityHallFacade',
    'tatsunoFacade',
    'shophouseBrick',
    'shophouseOchre',
    'shophouseTerrazzo',
    'kawaraRoof',
    'hinokiDormWall',
  ] as const) {
    photo[key].name = `Photo_${key}`;
    applyJapaneseAgingShader(photo[key]);
  }

  const windowDay = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#1A242D'),
    roughness: 0.14,
    metalness: 0.28,
    envMapIntensity: 1.5,
    emissive: new THREE.Color('#d89c4a'),
    emissiveIntensity: 0.0,
  });

  const windowWarmNight = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#303940'),
    roughness: 0.28,
    metalness: 0.25,
    emissive: new THREE.Color('#efb660'),
    emissiveIntensity: 0.0,
  });

  const darkIron = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#2b2d30'),
    roughness: 0.52,
    metalness: 0.65,
  });

  const railSteel = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#5b5854'),
    roughness: 0.42,
    metalness: 0.72,
  });

  const woodSleeper = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#3e3127'),
    roughness: 0.92,
    metalness: 0.0,
  });

  const parkGrass = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#475c3f'),
    roughness: 0.94,
    metalness: 0.0,
  });

  const palmTrunk = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#787064'),
    roughness: 0.9,
    metalness: 0.0,
  });

  const palmFrond = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#395333'),
    roughness: 0.82,
    metalness: 0.0,
    side: THREE.DoubleSide,
  });

  const foliageCanopy = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#385032'),
    roughness: 0.88,
    metalness: 0.0,
  });

  const busCream = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#D9D2C0'),
    roughness: 0.48,
    metalness: 0.16,
  });

  const lampPole = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#2a2e2d'),
    roughness: 0.55,
    metalness: 0.55,
  });

  const lampBulb = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#efe2c2'),
    roughness: 0.2,
    metalness: 0.0,
    emissive: new THREE.Color('#ffcf7c'),
    emissiveIntensity: 0.05,
  });

  const lod2Horizon = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#8e8c87'),
    roughness: 0.92,
    metalness: 0.02,
  });

  const sidewalkStone = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#979084'),
    roughness: 0.91,
    metalness: 0.02,
  });

  const allMaterials: THREE.Material[] = [
    ...Object.values(pbr),
    ...Object.values(photo),
    windowDay,
    windowWarmNight,
    darkIron,
    railSteel,
    woodSleeper,
    parkGrass,
    palmTrunk,
    palmFrond,
    foliageCanopy,
    busCream,
    lampPole,
    lampBulb,
    lod2Horizon,
    sidewalkStone,
  ];

  function injectPayloads(payloads: WorkerTexturePayload[], maxAniso: number) {
    // Also upgrade anisotropy on all loaded photo textures
    for (const tex of textures) {
      tex.anisotropy = maxAniso;
    }

    for (const p of payloads) {
      const mat = pbr[p.id];
      const spec = PBR_PALETTE[p.id];
      if (!mat || !spec) continue;

      const albedoTex = new THREE.DataTexture(
        new Uint8Array(p.albedoBuffer),
        p.size,
        p.size,
        THREE.RGBAFormat
      );
      albedoTex.colorSpace = THREE.SRGBColorSpace;
      albedoTex.wrapS = THREE.RepeatWrapping;
      albedoTex.wrapT = THREE.RepeatWrapping;
      albedoTex.repeat.set(spec.repeat[0], spec.repeat[1]);
      albedoTex.anisotropy = maxAniso;
      albedoTex.generateMipmaps = true;
      albedoTex.minFilter = THREE.LinearMipmapLinearFilter;
      albedoTex.magFilter = THREE.LinearFilter;
      albedoTex.needsUpdate = true;

      const bumpTex = new THREE.DataTexture(
        new Uint8Array(p.bumpBuffer),
        p.size,
        p.size,
        THREE.RGBAFormat
      );
      bumpTex.colorSpace = THREE.NoColorSpace;
      bumpTex.wrapS = THREE.RepeatWrapping;
      bumpTex.wrapT = THREE.RepeatWrapping;
      bumpTex.repeat.set(spec.repeat[0], spec.repeat[1]);
      bumpTex.anisotropy = maxAniso;
      bumpTex.generateMipmaps = true;
      bumpTex.minFilter = THREE.LinearMipmapLinearFilter;
      bumpTex.magFilter = THREE.LinearFilter;
      bumpTex.needsUpdate = true;

      textures.push(albedoTex, bumpTex);

      mat.color.setHex(0xffffff);
      mat.map = albedoTex;
      mat.bumpMap = bumpTex;
      mat.needsUpdate = true;
    }
  }

  let hasInjectedMaps = false;

  function bootWorkerTextures(
    renderer: THREE.WebGLRenderer,
    isSoftwareGl: boolean,
    onReady: () => void,
    overrideTexSize?: 128 | 256
  ): () => void {
    let cancelled = false;
    const maxAniso = isSoftwareGl ? 1 : Math.min(8, renderer.capabilities.getMaxAnisotropy());
    const texSize = overrideTexSize ?? (isSoftwareGl ? 128 : 256);
    const specs = (Object.keys(PBR_PALETTE) as MaterialId[]).map((id) => ({
      id,
      rgb: PBR_PALETTE[id].rgb,
    }));

    let worker: Worker | null = null;
    try {
      worker = new Worker(new URL('./pbrWorker.ts', import.meta.url), {
        type: 'module',
      });
      worker.onmessage = (ev: MessageEvent<{ payloads: WorkerTexturePayload[] }>) => {
        if (cancelled) return;
        injectPayloads(ev.data.payloads, maxAniso);
        hasInjectedMaps = true;
        onReady();
        worker?.terminate();
        worker = null;
      };
      worker.onerror = () => {
        if (cancelled) return;
        const payloads = specs.map((s) => synthesizeMaterialBuffers(s.id, s.rgb, 128));
        injectPayloads(payloads, maxAniso);
        hasInjectedMaps = true;
        onReady();
        worker?.terminate();
        worker = null;
      };
      worker.postMessage({ size: texSize, specs });
    } catch {
      const payloads = specs.map((s) => synthesizeMaterialBuffers(s.id, s.rgb, 128));
      injectPayloads(payloads, maxAniso);
      hasInjectedMaps = true;
      onReady();
    }

    return () => {
      cancelled = true;
      worker?.terminate();
      worker = null;
    };
  }

  function applyWartimeTint(amount: number) {
    const clamped = Math.max(0, Math.min(1, amount));
    const affected: MaterialId[] = [
      'washedTerrazzo',
      'classicalStucco',
      'whiteStoneBand',
      'ochreTile13',
      'tatsunoBrick',
    ];
    for (const id of affected) {
      const mat = pbr[id];
      if (!mat) continue;
      if (hasInjectedMaps) {
        mat.color.setHex(0xffffff).lerp(new THREE.Color('#c8ccb8'), clamped * 0.52);
      } else {
        const base = BASE_HEX_CACHE.get(id);
        if (base) mat.color.copy(base).lerp(WARTIME_TINT_COLOR, clamped * 0.35);
      }
    }
    photo.stationFacade.color.set('#eae5da').lerp(new THREE.Color('#9fa48e'), clamped * 0.45);
    photo.tatsunoFacade.color.set('#f4ede4').lerp(new THREE.Color('#aeb29e'), clamped * 0.42);
    photo.shophouseBrick.color.set('#f0e8df').lerp(new THREE.Color('#aaa998'), clamped * 0.4);
    photo.shophouseOchre.color.set('#f2ebde').lerp(new THREE.Color('#a6ab96'), clamped * 0.4);
    photo.shophouseTerrazzo.color.set('#ebe7df').lerp(new THREE.Color('#9ea592'), clamped * 0.45);
  }

  function setNightIllumination(nightFactor: number, blackoutFactor: number) {
    const dim = 1 - blackoutFactor * 0.65;
    windowDay.emissiveIntensity = nightFactor * 0.72 * dim;
    windowWarmNight.emissiveIntensity = nightFactor * 1.55 * dim;
    lampBulb.emissiveIntensity = (0.05 + nightFactor * 2.2) * dim;
  }

  function dispose() {
    for (const tex of textures) tex.dispose();
    for (const mat of allMaterials) mat.dispose();
  }

  return {
    pbr,
    photo,
    windowDay,
    windowWarmNight,
    darkIron,
    railSteel,
    woodSleeper,
    parkGrass,
    palmTrunk,
    palmFrond,
    foliageCanopy,
    busCream,
    lampPole,
    lampBulb,
    lod2Horizon,
    sidewalkStone,
    applyWartimeTint,
    setNightIllumination,
    bootWorkerTextures,
    dispose,
  };
}
