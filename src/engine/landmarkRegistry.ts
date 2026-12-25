import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { resolveAssetUrl } from './assetUrl';
import { LANDMARKS } from './spatialData';
import type { EraId, LandmarkRecord, LodTier } from './types';

export interface TierSManifestEntry {
  landmarkId: string;
  targetChildName?: string;
  slug: string;
  file: string;
  enabled?: boolean;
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

/**
 * Scalable 2.0 Landmark Module Registry (支援 30–50+ 棟高精度地標擴充架構!).
 * Every landmark can run as:
 *   1. Built-in procedural Three.js module ('procedural'), OR
 *   2. Drop-in external Blender .glb override ('glb') via `glbUrl`, cached lazily
 *      by GLTFLoader so high-detail assets only load when requested/visible.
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

export class LandmarkRegistry {
  private specs = new Map<string, LandmarkModuleSpec>();
  private sceneObjects = new Map<string, THREE.Object3D>();
  private glbCache = new Map<string, THREE.Group>();
  private loadedGlbIds = new Set<string>();
  private loader = new GLTFLoader();

  constructor(records: LandmarkRecord[] = LANDMARKS) {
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

  public registerSpec(spec: LandmarkModuleSpec): void {
    this.specs.set(spec.id, spec);
  }

  public bindSceneObject(id: string, obj: THREE.Object3D): void {
    this.sceneObjects.set(id, obj);
  }

  public indexSceneGraph(root: THREE.Object3D): number {
    let bound = 0;
    root.traverse((obj) => {
      const id = obj.userData?.landmarkId as string | undefined;
      if (id && obj.type === 'Group') {
        this.sceneObjects.set(id, obj);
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

  /**
   * Loads all enabled Tier S Blender-exported `.glb` overrides listed in
   * `public/models/tier_s/manifest.json`. Silently preserves procedural
   * fallbacks for any unlisted or unreachable models (zero 404 console spam).
   */
  public async loadTierSOverrides(options: { enableShadows?: boolean } = {}): Promise<string[]> {
    if (typeof window === 'undefined' || typeof fetch === 'undefined') {
      return [];
    }
    const manifestUrl = resolveAssetUrl('models/tier_s/manifest.json');
    let manifest: TierSManifest;
    try {
      const resp = await fetch(manifestUrl, { cache: 'no-cache' });
      if (!resp.ok) return [];
      manifest = (await resp.json()) as TierSManifest;
    } catch {
      return [];
    }

    const entries = Array.isArray(manifest?.models) ? manifest.models : [];
    const loaded: string[] = [];
    for (const entry of entries) {
      if (entry.enabled === false) continue;
      if (!entry.landmarkId || !entry.file) continue;
      const glbUrl = resolveAssetUrl(`models/tier_s/${entry.file.replace(/^\/+/, '')}`);
      try {
        const group = await this.loadGlbOverride(entry.landmarkId, glbUrl, {
          enableShadows: options.enableShadows ?? true,
          targetChildName: entry.targetChildName,
          offset: entry.offset,
          rotationY: entry.rotationY,
          scale: entry.scale,
        });
        if (group) {
          loaded.push(entry.landmarkId);
        }
      } catch (err) {
        console.warn(`[LandmarkRegistry] Tier S GLB fallback to procedural for ${entry.landmarkId}:`, err);
      }
    }
    return loaded;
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
    const spec = this.specs.get(id);
    const rootTarget = this.sceneObjects.get(id);
    if (!spec || !rootTarget) return null;
    const target = options.targetChildName
      ? (rootTarget.getObjectByName(options.targetChildName) ?? rootTarget)
      : rootTarget;

    let model = this.glbCache.get(glbUrl);
    if (!model) {
      const gltf = await this.loader.loadAsync(glbUrl);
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
            // 1. Ensure sRGB diffuse maps stay in sRGB colorSpace (prevent double-gamma washout)
            if (std.map && std.map.colorSpace !== THREE.SRGBColorSpace) {
              std.map.colorSpace = THREE.SRGBColorSpace;
              std.map.needsUpdate = true;
            }
            // 2. Clamp out-of-spec Blender Math-node roughness (> 1.0) into [0.04, 0.98]
            if (typeof std.roughness === 'number') {
              std.roughness = Math.max(0.04, Math.min(0.98, std.roughness));
            }
            // 3. Harmonize IBL reflection intensity with procedural Taihoku architecture
            //    (matte masonry uses gentler PMREM fill so ACES tone-mapping never washes out red brick/olive tile;
            //    reflective glass & bronze keep crisp specular highlights)
            std.envMapIntensity = std.roughness < 0.35 || std.metalness > 0.4 ? 1.05 : 0.72;
          }
        }
      }
    });

    // Preserve invisible raycast proxy (mesh with visible === false material)
    // and remove any prior GLB override if reloading.
    for (const child of [...target.children]) {
      if (child.name === overrideName) {
        target.remove(child);
        continue;
      }
      const isProxy =
        (child as THREE.Mesh).isMesh &&
        !Array.isArray((child as THREE.Mesh).material) &&
        ((child as THREE.Mesh).material as THREE.Material).visible === false;
      if (!isProxy) child.visible = false;
    }
    target.add(clone);
    this.loadedGlbIds.add(id);
    this.specs.set(id, { ...spec, sourceKind: 'glb', glbUrl });
    return clone;
  }

  /**
   * Lightweight distance-tiered detail culling hook (safe to invoke at ~1 Hz).
   * Toggles only non-anchor fine ornament sub-groups if registered as `userData.isFineDetail`.
   */
  public updateDistanceCulling(cameraPos: THREE.Vector3): void {
    for (const [id, spec] of this.specs.entries()) {
      const obj = this.sceneObjects.get(id);
      if (!obj) continue;
      const dist = cameraPos.distanceTo(
        new THREE.Vector3(spec.position[0], 0, spec.position[2])
      );
      const showFine = dist <= spec.lodDetailMaxDistM;
      obj.traverse((ch) => {
        if (ch.userData?.isFineDetail) {
          ch.visible = showFine;
        }
      });
    }
  }
}
