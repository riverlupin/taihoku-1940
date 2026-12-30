import * as THREE from 'three';
import { GLTFLoader, type GLTFParser } from 'three/addons/loaders/GLTFLoader.js';
import { resolveAssetUrl } from './assetUrl';
import { fingerprintBytes } from './deviceProfile';
import { applyJapaneseAgingShader } from './weatheringShader';
import { LANDMARKS } from './spatialData';
import type { EraId, LandmarkRecord, LodTier } from './types';

export interface TierSManifestEntry {
  landmarkId: string;
  targetChildName?: string;
  slug: string;
  file: string;
  enabled?: boolean;
  eras?: EraId[];
  offset?: [number, number, number];
  rotationY?: number;
  scale?: number;
  version?: string;
}

export interface TierSManifest {
  version: number;
  models: TierSManifestEntry[];
}

export interface GlbOverrideOptions {
  enableShadows?: boolean;
  targetChildName?: string;
  offset?: [number, number, number];
  rotationY?: number;
  scale?: number;
}

export interface TierSStreamingConfig {
  enableShadows: boolean;
  maxConcurrentGlbs: number;
  streamRadiusM: number;
}

/**
 * Scalable 2.0 Landmark Module Registry (支援 30–50+ 棟高精度地標擴充架構!).
 * Every landmark runs as:
 *   1. Built-in procedural Three.js module ('procedural'), OR
 *   2. Drop-in external Blender .glb override ('glb') via `glbUrl`, backed by:
 *      - Zero-loss Cross-GLB Shared Texture Pool (deduplicates identical 2K
 *        Poly Haven Normal/Roughness maps across all GLBs with 0 pixel loss!),
 *      - Era-aware lazy loading (e.g. 1938 2nd-gen 臺北驛 only loads in 1938),
 *      - Distance-based LRU streaming on tablet/mobile (unlimited on desktop),
 *      - Complete GPU `.dispose()` cleanup on unmount.
 */
export interface LandmarkModuleSpec {
  id: string;
  name1940: string;
  lod: LodTier;
  position: [number, number, number];
  distanceFromOriginM: number;
  sourceKind: 'procedural' | 'glb';
  glbUrl?: string;
  lodDetailMaxDistM: number;
  eraVisibility: EraId[];
  boundsHint?: [number, number, number];
}

interface ActiveGlbMount {
  entryKey: string;
  landmarkId: string;
  target: THREE.Object3D;
  overrideGroup: THREE.Group;
  glbUrl: string;
}

const SHARED_POOL_KEY_PROP = '__taihokuSharedPoolKey';
const TEXTURE_SLOTS = [
  'map',
  'normalMap',
  'roughnessMap',
  'metalnessMap',
  'bumpMap',
  'aoMap',
  'emissiveMap',
  'alphaMap',
] as const;

type GltfJsonShape = {
  textures?: Array<{
    source?: number;
    sampler?: number;
    extensions?: Record<string, { source?: number }>;
  }>;
  images?: Array<{
    bufferView?: number;
    mimeType?: string;
    uri?: string;
  }>;
  samplers?: Array<{
    magFilter?: number;
    minFilter?: number;
    wrapS?: number;
    wrapT?: number;
  }>;
};

type GltfParserInternals = GLTFParser & {
  json: GltfJsonShape;
  textureLoader: THREE.TextureLoader;
  loadTextureImage: (
    textureIndex: number,
    sourceIndex: number,
    loader: THREE.Loader
  ) => Promise<THREE.Texture>;
};

function disposeObjectTree(root: THREE.Object3D, skipSharedTextures: boolean): void {
  const seenGeo = new Set<THREE.BufferGeometry>();
  const seenMat = new Set<THREE.Material>();
  const seenTex = new Set<THREE.Texture>();

  root.traverse((obj) => {
    const mesh = obj as THREE.Mesh;
    if (!mesh.isMesh) return;
    if (mesh.geometry) seenGeo.add(mesh.geometry);
    const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
    for (const m of mats) {
      if (!m) continue;
      seenMat.add(m);
      const rec = m as unknown as Record<string, unknown>;
      for (const slot of TEXTURE_SLOTS) {
        const tex = rec[slot];
        if (tex && (tex as THREE.Texture).isTexture) {
          seenTex.add(tex as THREE.Texture);
        }
      }
    }
  });

  for (const tex of seenTex) {
    if (skipSharedTextures && tex.userData?.[SHARED_POOL_KEY_PROP]) continue;
    tex.dispose();
  }
  for (const mat of seenMat) mat.dispose();
  for (const geo of seenGeo) geo.dispose();
}

export class LandmarkRegistry {
  private specs = new Map<string, LandmarkModuleSpec>();
  private sceneObjects = new Map<string, THREE.Object3D>();
  private fineDetailNodes = new Map<string, THREE.Object3D[]>();
  private glbCache = new Map<string, THREE.Group>();
  private activeMounts = new Map<string, ActiveGlbMount>();
  private inflightLoads = new Set<string>();
  private loadedGlbIds = new Set<string>();

  // Zero-loss Cross-GLB Shared Texture Pool (key = raw byte fingerprint + sampler)
  private sharedTexturePromises = new Map<string, Promise<THREE.Texture>>();
  private sharedTextureInstances = new Map<string, THREE.Texture>();
  private deduplicatedTextureHits = 0;

  private manifestEntries: TierSManifestEntry[] = [];
  private manifestFetched = false;
  private streamingConfig: TierSStreamingConfig = {
    enableShadows: true,
    maxConcurrentGlbs: Number.POSITIVE_INFINITY,
    streamRadiusM: Number.POSITIVE_INFINITY,
  };
  private currentEra: EraId = '1940';
  private isDisposed = false;
  private readonly _scratchPos = new THREE.Vector3();

  private loader: GLTFLoader;

  constructor(records: LandmarkRecord[] = LANDMARKS) {
    this.loader = new GLTFLoader();
    this.installSharedTextureDedupPlugins();

    for (const rec of records) {
      this.registerSpec({
        id: rec.id,
        name1940: rec.name1940,
        lod: rec.lod,
        position: [rec.x, 0, rec.z],
        distanceFromOriginM: rec.distanceM,
        sourceKind: 'procedural',
        lodDetailMaxDistM: rec.lod === 'LOD0' ? 950 : rec.lod === 'LOD1' ? 1450 : 2800,
        eraVisibility:
          rec.id === 'Taiwan_Railway_Hotel'
            ? ['1938', '1940']
            : ['1938', '1940', '1945'],
      });
    }
  }

  /**
   * Registers zero-loss embedded-image deduplication plugins on GLTFLoader.
   * Identical 2K Poly Haven Normal/Roughness WebP/PNG blobs across multiple GLBs
   * resolve to the exact same THREE.Texture instance without re-decoding or
   * re-uploading duplicate GPU VRAM.
   */
  private installSharedTextureDedupPlugins(): void {
    const loadDedupedTexture = (
      parser: GLTFParser,
      textureIndex: number,
      webpOnly: boolean
    ): Promise<THREE.Texture> | null => {
      const p = parser as GltfParserInternals;
      const json = p.json;
      const textureDef = json.textures?.[textureIndex];
      if (!textureDef) return null;

      const webpExt = textureDef.extensions?.EXT_texture_webp;
      if (webpOnly && !webpExt) return null;
      const sourceIndex = webpExt?.source ?? textureDef.source;
      if (typeof sourceIndex !== 'number') return null;

      const sourceDef = json.images?.[sourceIndex];
      if (!sourceDef || typeof sourceDef.bufferView !== 'number') {
        // External URI texture: fall back to standard GLTFLoader handling
        return webpExt ? p.loadTextureImage(textureIndex, sourceIndex, p.textureLoader) : null;
      }

      const samplerDef =
        typeof textureDef.sampler === 'number' ? json.samplers?.[textureDef.sampler] : undefined;
      const samplerSig = samplerDef
        ? `${samplerDef.magFilter ?? 0}_${samplerDef.minFilter ?? 0}_${samplerDef.wrapS ?? 0}_${samplerDef.wrapT ?? 0}`
        : 'default';

      return p
        .getDependency('bufferView', sourceDef.bufferView)
        .then((buffer: ArrayBuffer): Promise<THREE.Texture> => {
          if (this.isDisposed) {
            return Promise.reject(new Error('LandmarkRegistry disposed'));
          }
          const hash = fingerprintBytes(new Uint8Array(buffer));
          const poolKey = `${sourceDef.mimeType ?? 'bin'}|${samplerSig}|${hash}`;

          const existing = this.sharedTexturePromises.get(poolKey);
          if (existing) {
            this.deduplicatedTextureHits++;
            return existing;
          }

          const createdPromise = p
            .loadTextureImage(textureIndex, sourceIndex, p.textureLoader)
            .then((tex) => {
              if (!tex) return tex;
              if (this.isDisposed) {
                tex.dispose();
                return tex;
              }
              tex.userData[SHARED_POOL_KEY_PROP] = poolKey;
              this.sharedTextureInstances.set(poolKey, tex);
              return tex;
            });

          this.sharedTexturePromises.set(poolKey, createdPromise);
          return createdPromise;
        });
    };

    // Replaces built-in EXT_texture_webp handler (same plugin name overwrites in GLTFLoader.parse)
    this.loader.register((parser) => ({
      name: 'EXT_texture_webp',
      loadTexture: (textureIndex: number) => loadDedupedTexture(parser, textureIndex, true),
    }));

    // Handles standard PNG/JPEG embedded bufferView textures too
    this.loader.register((parser) => ({
      name: 'TAIHOKU_SHARED_TEXTURE_DEDUP',
      loadTexture: (textureIndex: number) => loadDedupedTexture(parser, textureIndex, false),
    }));
  }

  public registerSpec(spec: LandmarkModuleSpec): void {
    this.specs.set(spec.id, spec);
  }

  public bindSceneObject(id: string, obj: THREE.Object3D): void {
    this.sceneObjects.set(id, obj);
    this.cacheFineDetailNodes(id, obj);
  }

  private cacheFineDetailNodes(id: string, obj: THREE.Object3D): void {
    const nodes: THREE.Object3D[] = [];
    obj.traverse((ch) => {
      if (ch.userData?.isFineDetail) {
        nodes.push(ch);
      }
    });
    if (nodes.length > 0) {
      this.fineDetailNodes.set(id, nodes);
    } else {
      this.fineDetailNodes.delete(id);
    }
  }

  public indexSceneGraph(root: THREE.Object3D): number {
    let bound = 0;
    root.traverse((obj) => {
      const id = obj.userData?.landmarkId as string | undefined;
      if (id && obj.type === 'Group') {
        this.sceneObjects.set(id, obj);
        this.cacheFineDetailNodes(id, obj);
        bound++;
      }
    });
    return bound;
  }

  public getAllSpecs(): LandmarkModuleSpec[] {
    return [...this.specs.values()];
  }

  public getSpec(id: string): LandmarkModuleSpec | undefined {
    return this.specs.get(id);
  }

  public getCount(): number {
    return this.specs.size;
  }

  public getLoadedGlbIds(): string[] {
    return [...this.loadedGlbIds];
  }

  public getTextureDedupStats(): { uniquePooled: number; dedupHits: number } {
    return {
      uniquePooled: this.sharedTextureInstances.size,
      dedupHits: this.deduplicatedTextureHits,
    };
  }

  private getEntryKey(entry: TierSManifestEntry): string {
    return `${entry.landmarkId}::${entry.targetChildName ?? entry.landmarkId}`;
  }

  private isEntryActiveForEra(entry: TierSManifestEntry, era: EraId): boolean {
    if (entry.enabled === false) return false;
    if (!entry.eras || entry.eras.length === 0) return true;
    return entry.eras.includes(era);
  }

  /**
   * Fetches `public/models/tier_s/manifest.json` once and starts streaming
   * active-era Tier-S GLBs respecting the detected device profile's concurrency
   * cap (desktop: all active-era GLBs; tablet: nearest 4; mobile: nearest 2).
   */
  public async loadTierSOverrides(
    options: Partial<TierSStreamingConfig> & { era?: EraId; cameraPos?: THREE.Vector3 } = {}
  ): Promise<string[]> {
    if (this.isDisposed || typeof window === 'undefined' || typeof fetch === 'undefined') {
      return [];
    }
    this.streamingConfig = {
      enableShadows: options.enableShadows ?? true,
      maxConcurrentGlbs: options.maxConcurrentGlbs ?? Number.POSITIVE_INFINITY,
      streamRadiusM: options.streamRadiusM ?? Number.POSITIVE_INFINITY,
    };
    if (options.era) this.currentEra = options.era;

    if (!this.manifestFetched) {
      const manifestUrl = resolveAssetUrl('models/tier_s/manifest.json');
      try {
        const resp = await fetch(manifestUrl, { cache: 'no-cache' });
        if (!resp.ok) return [];
        const manifest = (await resp.json()) as TierSManifest;
        this.manifestEntries = Array.isArray(manifest?.models) ? manifest.models : [];
        this.manifestFetched = true;
      } catch {
        return [];
      }
    }

    await this.syncEraAndDistanceStreaming(
      this.currentEra,
      options.cameraPos ?? this._scratchPos.set(0, 0, 0)
    );
    return this.getLoadedGlbIds();
  }

  /**
   * Switches active era and streams in/out Tier-S GLBs based on era visibility
   * and camera proximity (keeps desktop at full quality while protecting
   * tablet/mobile browsers from exceeding VRAM limits).
   */
  public async syncEraAndDistanceStreaming(
    era: EraId,
    cameraPos: THREE.Vector3
  ): Promise<void> {
    if (this.isDisposed || !this.manifestFetched) return;
    this.currentEra = era;

    const candidates: Array<{ entry: TierSManifestEntry; key: string; dist: number }> = [];
    for (const entry of this.manifestEntries) {
      if (!entry.landmarkId || !entry.file) continue;
      if (!this.isEntryActiveForEra(entry, era)) continue;
      const spec = this.specs.get(entry.landmarkId);
      if (!spec) continue;
      const dx = cameraPos.x - spec.position[0];
      const dz = cameraPos.z - spec.position[2];
      const dist = Math.hypot(dx, dz);
      if (dist <= this.streamingConfig.streamRadiusM) {
        candidates.push({ entry, key: this.getEntryKey(entry), dist });
      }
    }

    candidates.sort((a, b) => a.dist - b.dist);
    const limit = this.streamingConfig.maxConcurrentGlbs;
    const desired = Number.isFinite(limit) ? candidates.slice(0, Math.max(0, limit)) : candidates;
    const desiredKeys = new Set(desired.map((c) => c.key));

    // Unmount out-of-budget or inactive-era GLBs on constrained devices (tablet/mobile)
    if (Number.isFinite(limit)) {
      for (const [key] of [...this.activeMounts.entries()]) {
        if (!desiredKeys.has(key)) {
          this.unmountGlbOverride(key);
        }
      }
    }

    // Load desired entries sequentially (gentle on low-RAM hosts & mobile decoders)
    for (const { entry, key } of desired) {
      if (this.isDisposed) return;
      if (this.activeMounts.has(key) || this.inflightLoads.has(key)) continue;
      this.inflightLoads.add(key);
      const glbUrl = resolveAssetUrl(`models/tier_s/${entry.file.replace(/^\/+/, '')}`);
      try {
        await this.loadGlbOverride(entry.landmarkId, glbUrl, {
          enableShadows: this.streamingConfig.enableShadows,
          targetChildName: entry.targetChildName,
          offset: entry.offset,
          rotationY: entry.rotationY,
          scale: entry.scale,
        });
      } catch (err) {
        console.warn(`[LandmarkRegistry] Tier S GLB fallback to procedural for ${entry.landmarkId}:`, err);
      } finally {
        this.inflightLoads.delete(key);
      }
    }
  }

  private unmountGlbOverride(entryKey: string): void {
    const mount = this.activeMounts.get(entryKey);
    if (!mount) return;
    mount.target.remove(mount.overrideGroup);
    disposeObjectTree(mount.overrideGroup, true);
    // Restore procedural fallback children cleanly
    for (const child of mount.target.children) {
      child.visible = true;
    }
    this.activeMounts.delete(entryKey);

    // Release cached template geometry on memory-constrained devices
    if (Number.isFinite(this.streamingConfig.maxConcurrentGlbs)) {
      const cached = this.glbCache.get(mount.glbUrl);
      if (cached) {
        disposeObjectTree(cached, true);
        this.glbCache.delete(mount.glbUrl);
      }
    }

    const stillMountedForId = [...this.activeMounts.values()].some(
      (m) => m.landmarkId === mount.landmarkId
    );
    if (!stillMountedForId) {
      this.loadedGlbIds.delete(mount.landmarkId);
    }
  }

  /**
   * Runtime hook for Blender-exported `.glb` landmark overrides.
   * Swaps the procedural child meshes in-place without disturbing raycasting proxies,
   * world XYZ coordinates, oblique street rotation, or camera portals.
   */
  public async loadGlbOverride(
    id: string,
    glbUrl: string,
    options: GlbOverrideOptions = {}
  ): Promise<THREE.Group | null> {
    if (this.isDisposed) return null;
    const spec = this.specs.get(id);
    const rootTarget = this.sceneObjects.get(id);
    if (!spec || !rootTarget) return null;
    const target = options.targetChildName
      ? (rootTarget.getObjectByName(options.targetChildName) ?? rootTarget)
      : rootTarget;

    let model = this.glbCache.get(glbUrl);
    if (!model) {
      const gltf = await this.loader.loadAsync(glbUrl);
      if (this.isDisposed) {
        disposeObjectTree(gltf.scene, true);
        return null;
      }
      model = gltf.scene;
      this.glbCache.set(glbUrl, model);
    }

    const clone = model.clone(true);
    const overrideName = `${options.targetChildName ?? id}_GLB_Override`;
    clone.name = overrideName;
    if (options.offset) {
      clone.position.set(options.offset[0], options.offset[1], options.offset[2]);
    }
    if (typeof options.rotationY === 'number') {
      clone.rotation.y = options.rotationY;
    }
    if (typeof options.scale === 'number' && options.scale !== 1) {
      clone.scale.setScalar(options.scale);
    }

    const castShadows = options.enableShadows ?? true;
    clone.traverse((ch) => {
      if ((ch as THREE.Mesh).isMesh) {
        const mesh = ch as THREE.Mesh;
        mesh.castShadow = castShadows;
        mesh.receiveShadow = castShadows;
        const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
        for (const m of mats) {
          if (m && (m as THREE.MeshStandardMaterial).isMeshStandardMaterial) {
            const std = m as THREE.MeshStandardMaterial;
            // Permanent GLB Color & PBR Calibration Guard:
            if (std.map && std.map.colorSpace !== THREE.SRGBColorSpace) {
              std.map.colorSpace = THREE.SRGBColorSpace;
              std.map.needsUpdate = true;
            }
            if (typeof std.roughness === 'number') {
              std.roughness = Math.max(0.04, Math.min(0.98, std.roughness));
            }
            std.envMapIntensity = std.roughness < 0.35 || std.metalness > 0.4 ? 1.05 : 0.72;
            // Apply lightweight World-Space Pre-War Japanese Masonry Aging shader (0 extra VRAM)
            applyJapaneseAgingShader(std);
          }
        }
      }
    });

    // Preserve invisible raycast proxy (mesh with visible === false material)
    // and remove any prior GLB override if reloading.
    for (const child of [...target.children]) {
      if (child.name === overrideName) {
        target.remove(child);
        disposeObjectTree(child, true);
        continue;
      }
      const isProxy =
        (child as THREE.Mesh).isMesh &&
        !Array.isArray((child as THREE.Mesh).material) &&
        ((child as THREE.Mesh).material as THREE.Material).visible === false;
      if (!isProxy) child.visible = false;
    }
    target.add(clone);
    const entryKey = `${id}::${options.targetChildName ?? id}`;
    this.activeMounts.set(entryKey, {
      entryKey,
      landmarkId: id,
      target,
      overrideGroup: clone,
      glbUrl,
    });
    this.loadedGlbIds.add(id);
    this.specs.set(id, { ...spec, sourceKind: 'glb', glbUrl });
    return clone;
  }

  /**
   * Zero-GC distance-tiered detail culling + constrained-device GLB proximity streaming (~1 Hz).
   */
  public updateDistanceCulling(cameraPos: THREE.Vector3): void {
    if (this.isDisposed) return;

    // 1. Toggle only cached fine-detail nodes (zero Vector3 allocation, zero full-tree traverse!)
    for (const [id, nodes] of this.fineDetailNodes.entries()) {
      const spec = this.specs.get(id);
      if (!spec) continue;
      const dx = cameraPos.x - spec.position[0];
      const dz = cameraPos.z - spec.position[2];
      const showFine = dx * dx + dz * dz <= spec.lodDetailMaxDistM * spec.lodDetailMaxDistM;
      for (let i = 0; i < nodes.length; i++) {
        nodes[i].visible = showFine;
      }
    }

    // 2. On tablet/mobile, keep nearest Tier-S GLBs streamed in and far ones unloaded
    if (this.manifestFetched && Number.isFinite(this.streamingConfig.maxConcurrentGlbs)) {
      void this.syncEraAndDistanceStreaming(this.currentEra, cameraPos);
    }
  }

  /** Complete GPU cleanup for all loaded GLBs, clones, and shared deduplicated textures. */
  public dispose(): void {
    this.isDisposed = true;
    for (const mount of this.activeMounts.values()) {
      mount.target.remove(mount.overrideGroup);
      disposeObjectTree(mount.overrideGroup, true);
    }
    this.activeMounts.clear();
    for (const cached of this.glbCache.values()) {
      disposeObjectTree(cached, true);
    }
    this.glbCache.clear();
    for (const tex of this.sharedTextureInstances.values()) {
      tex.dispose();
    }
    this.sharedTextureInstances.clear();
    this.sharedTexturePromises.clear();
    this.loadedGlbIds.clear();
    this.fineDetailNodes.clear();
    this.sceneObjects.clear();
  }
}
