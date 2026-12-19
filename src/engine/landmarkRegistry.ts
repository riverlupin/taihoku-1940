import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { LANDMARKS } from './spatialData';
import type { EraId, LandmarkRecord, LodTier } from './types';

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

  /**
   * Optional runtime hook for future Blender-exported `.glb` landmark overrides.
   * Swaps the procedural child group in-place without disturbing raycasting proxies or camera portals.
   */
  public async loadGlbOverride(id: string, glbUrl: string): Promise<THREE.Group | null> {
    const spec = this.specs.get(id);
    const target = this.sceneObjects.get(id);
    if (!spec || !target) return null;

    let model = this.glbCache.get(glbUrl);
    if (!model) {
      const gltf = await this.loader.loadAsync(glbUrl);
      model = gltf.scene;
      this.glbCache.set(glbUrl, model);
    }

    const clone = model.clone(true);
    clone.name = `${id}_GLB_Override`;
    clone.traverse((ch) => {
      if ((ch as THREE.Mesh).isMesh) {
        ch.castShadow = true;
        ch.receiveShadow = true;
      }
    });

    // Preserve invisible raycast proxy (mesh with visible === false material)
    for (const child of [...target.children]) {
      const isProxy =
        (child as THREE.Mesh).isMesh &&
        !Array.isArray((child as THREE.Mesh).material) &&
        ((child as THREE.Mesh).material as THREE.Material).visible === false;
      if (!isProxy) child.visible = false;
    }
    target.add(clone);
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
