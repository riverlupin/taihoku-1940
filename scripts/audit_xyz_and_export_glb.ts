/**
 * Headless 3D Scene XYZ Calibration Audit & GLB Exporter for Taihoku 1940.
 * Runs completely in Node.js (no browser GPU required), builds the real Three.js
 * scene modules, audits road/rail/building XYZ alignment & Z-fighting, and
 * exports a standards-compliant .glb prototype for Headless Blender & Colab GPU.
 */
import fs from 'node:fs';
import path from 'node:path';
import * as THREE from 'three';

// ---------------------------------------------------------------------------
// Minimal headless DOM polyfill so CanvasTexture / TextureLoader / GLTFExporter
// work cleanly inside Node.js without Chromium.
// ---------------------------------------------------------------------------
function installHeadlessDomPolyfill() {
  const g = globalThis as Record<string, unknown>;
  if (typeof g.window === 'undefined') g.window = g;
  if (typeof g.self === 'undefined') g.self = g;

  const makeMockCtx = () => ({
    fillStyle: '#000',
    strokeStyle: '#000',
    lineWidth: 1,
    font: '12px sans-serif',
    textAlign: 'center',
    textBaseline: 'middle',
    fillRect() {},
    strokeRect() {},
    clearRect() {},
    beginPath() {},
    moveTo() {},
    lineTo() {},
    quadraticCurveTo() {},
    bezierCurveTo() {},
    arc() {},
    ellipse() {},
    closePath() {},
    fill() {},
    stroke() {},
    fillText() {},
    save() {},
    restore() {},
    translate() {},
    rotate() {},
    scale() {},
    drawImage() {},
    createImageData(w: number, h: number) {
      return { width: w, height: h, data: new Uint8ClampedArray(w * h * 4) };
    },
    getImageData(_x: number, _y: number, w: number, h: number) {
      return { width: w, height: h, data: new Uint8ClampedArray(w * h * 4) };
    },
    putImageData() {},
    createLinearGradient() {
      return { addColorStop() {} };
    },
  });

  if (typeof g.document === 'undefined') {
    g.document = {
      createElement(tag: string) {
        if (tag === 'canvas') {
          return {
            width: 64,
            height: 64,
            getContext: () => makeMockCtx(),
            toDataURL: () => 'data:image/png;base64,',
          };
        }
        if (tag === 'img') {
          return {
            src: '',
            crossOrigin: '',
            width: 256,
            height: 256,
            addEventListener() {},
            removeEventListener() {},
          };
        }
        return { style: {}, setAttribute() {}, addEventListener() {}, removeEventListener() {} };
      },
      createElementNS(_ns: string, tag: string) {
        return (g.document as { createElement: (t: string) => unknown }).createElement(tag);
      },
    };
  }

  if (typeof g.Image === 'undefined') {
    g.Image = class MockImage {
      src = '';
      crossOrigin = '';
      width = 256;
      height = 256;
      onload: (() => void) | null = null;
      onerror: (() => void) | null = null;
      addEventListener() {}
      removeEventListener() {}
    };
  }

  if (typeof g.FileReader === 'undefined') {
    g.FileReader = class NodeFileReader {
      result: ArrayBuffer | string | null = null;
      onloadend: (() => void) | null = null;
      onload: (() => void) | null = null;
      onerror: ((err: unknown) => void) | null = null;
      readAsArrayBuffer(blob: Blob) {
        blob
          .arrayBuffer()
          .then((buf) => {
            this.result = buf;
            this.onload?.();
            this.onloadend?.();
          })
          .catch((e) => this.onerror?.(e));
      }
      readAsDataURL(blob: Blob) {
        blob
          .arrayBuffer()
          .then((buf) => {
            const b64 = Buffer.from(buf).toString('base64');
            this.result = `data:${blob.type || 'application/octet-stream'};base64,${b64}`;
            this.onload?.();
            this.onloadend?.();
          })
          .catch((e) => this.onerror?.(e));
      }
    };
  }
}

installHeadlessDomPolyfill();

// Dynamic imports after polyfill installation
const { GLTFExporter } = await import('three/addons/exporters/GLTFExporter.js');
const { createMaterialLibrary } = await import('../src/engine/materials.ts');
const { createDedicatedArchiveTextures } = await import('../src/engine/photoTextureStitcher.ts');
const { buildUrbanBase } = await import('../src/engine/urbanBase.ts');
const { buildCoreLandmarks } = await import('../src/engine/landmarksCore.ts');
const { buildOuterLandmarksAndUrbanFabric } = await import('../src/engine/landmarksOuter.ts');
const { buildTrafficSystem } = await import('../src/engine/trafficSystem.ts');
const {
  LANDMARKS,
} = await import('../src/engine/spatialData.ts');
const {
  ALL_CLEARANCE_CORRIDORS,
  snapPointToRoadNetwork,
} = await import('../src/engine/roadNetwork.ts');
const { getMasterBusRoutesWorld } = await import('../src/engine/chengnei1938Bridge.ts');

// ---------------------------------------------------------------------------
// 1. Canonical Road & Rail Corridor Table (from src/engine/roadNetwork.ts)
// ---------------------------------------------------------------------------
const CORRIDORS = ALL_CLEARANCE_CORRIDORS.map((r) => ({
  name: r.name,
  kind: r.tier === 'rail' ? 'rail' : 'road',
  x1: r.x1,
  z1: r.z1,
  x2: r.x2,
  z2: r.z2,
  roadWidth: r.width,
  sidewalkHalfExtra: r.sidewalkExtra,
  yRoad: r.roadSurfaceY,
}));

function pointToSegmentDist(
  px: number,
  pz: number,
  s: { x1: number; z1: number; x2: number; z2: number }
): { dist: number; t: number } {
  const dx = s.x2 - s.x1;
  const dz = s.z2 - s.z1;
  const lenSq = dx * dx + dz * dz;
  if (lenSq < 1e-6) return { dist: Math.hypot(px - s.x1, pz - s.z1), t: 0 };
  const t = Math.max(0, Math.min(1, ((px - s.x1) * dx + (pz - s.z1) * dz) / lenSq));
  const projX = s.x1 + t * dx;
  const projZ = s.z1 + t * dz;
  return { dist: Math.hypot(px - projX, pz - projZ), t };
}

function obbCornersXZ(mat: THREE.Matrix4, localHalfX = 0.5, localHalfZ = 0.5): Array<[number, number]> {
  const pts: Array<[number, number]> = [];
  const v = new THREE.Vector3();
  for (const sx of [-localHalfX, localHalfX]) {
    for (const sz of [-localHalfZ, localHalfZ]) {
      v.set(sx, 0, sz).applyMatrix4(mat);
      pts.push([v.x, v.z]);
    }
  }
  return pts;
}

// ---------------------------------------------------------------------------
// 2. Build Real Scene & Collect Mesh / Geometry / XYZ Collision Metrics
// ---------------------------------------------------------------------------
const mats = createMaterialLibrary();
const archTex = createDedicatedArchiveTextures();
const urbanBase = buildUrbanBase(mats);
const coreLandmarks = buildCoreLandmarks(mats, archTex);
const outerLandmarks = buildOuterLandmarksAndUrbanFabric(mats, archTex);
const traffic = buildTrafficSystem(mats);

const rootScene = new THREE.Scene();
rootScene.name = 'Taihoku_1940_Scene';
rootScene.add(urbanBase.group, coreLandmarks.group, outerLandmarks.group);
rootScene.updateMatrixWorld(true);

// Strip invisible raycaster hitboxes from stats & GLB export
const hiddenHitboxes: THREE.Object3D[] = [];
rootScene.traverse((obj) => {
  if ((obj as THREE.Mesh).isMesh) {
    const m = obj as THREE.Mesh;
    const mat = m.material;
    if (!Array.isArray(mat) && mat && mat.visible === false) {
      hiddenHitboxes.push(obj);
    }
  }
});

// Compute exact geometry stats across all visible meshes (expanding InstancedMesh counts!)
let meshCount = 0;
let instancedMeshCount = 0;
let totalInstances = 0;
let totalTriangles = 0;
let totalVertices = 0;
let meshesMissingUV = 0;
const yPlanesMap = new Map<string, number>();

rootScene.traverse((obj) => {
  if (hiddenHitboxes.includes(obj) || !obj.visible) return;
  if ((obj as THREE.InstancedMesh).isInstancedMesh) {
    const im = obj as THREE.InstancedMesh;
    instancedMeshCount++;
    totalInstances += im.count;
    const geo = im.geometry;
    const triPer = geo.index ? geo.index.count / 3 : geo.attributes.position.count / 3;
    totalTriangles += Math.round(triPer * im.count);
    totalVertices += geo.attributes.position.count * im.count;
    if (!geo.attributes.uv) meshesMissingUV++;
  } else if ((obj as THREE.Mesh).isMesh) {
    const m = obj as THREE.Mesh;
    meshCount++;
    const geo = m.geometry;
    const tri = geo.index ? geo.index.count / 3 : geo.attributes.position.count / 3;
    totalTriangles += Math.round(tri);
    totalVertices += geo.attributes.position.count;
    if (!geo.attributes.uv) meshesMissingUV++;
  }
});

// Check Z-fighting planes inside UrbanBase (roads & sidewalks)
urbanBase.group.traverse((obj) => {
  if ((obj as THREE.Mesh).isMesh && !(obj as THREE.InstancedMesh).isInstancedMesh) {
    const m = obj as THREE.Mesh;
    const box = new THREE.Box3().setFromObject(m);
    if (box.max.y < 0.35 && box.max.y > 0.01) {
      const key = box.max.y.toFixed(3);
      yPlanesMap.set(key, (yPlanesMap.get(key) ?? 0) + 1);
    }
  }
});

// ---------------------------------------------------------------------------
// 3. Audit InstancedMesh Shophouses & Dormitories vs Road Corridors
// ---------------------------------------------------------------------------
const instancedAudit: Array<{
  idx: number;
  count: number;
  asphaltCollisions: number;
  sidewalkCollisions: number;
  maxAsphaltPenetrationM: number;
  maxSidewalkPenetrationM: number;
  worstSamples: Array<{ x: number; z: number; road: string; penetrationM: number }>;
}> = [];

let imIdx = 0;
const mat4 = new THREE.Matrix4();
const pos3 = new THREE.Vector3();
const scale3 = new THREE.Vector3();
const quat = new THREE.Quaternion();

outerLandmarks.group.traverse((obj) => {
  if ((obj as THREE.InstancedMesh).isInstancedMesh) {
    const im = obj as THREE.InstancedMesh;
    // Detect building volumes (BoxGeometry unit boxes with height > 2.5m, excluding trees/lamp poles)
    const geoType = im.geometry.type;
    if (geoType === 'BoxGeometry' && im.count > 10) {
      let avgH = 0;
      let avgW = 0;
      const sampleN = Math.min(im.count, 10);
      for (let i = 0; i < sampleN; i++) {
        im.getMatrixAt(i, mat4);
        mat4.decompose(pos3, quat, scale3);
        avgH += scale3.y;
        avgW += Math.max(scale3.x, scale3.z);
      }
      avgH /= sampleN;
      avgW /= sampleN;

      // Filter only main building shells (dorm walls, shophouse 1F/upper walls — width >= 6m, height >= 2.5m)
      if (avgW >= 6 && avgH >= 2.5) {
        let asphaltCollisions = 0;
        let sidewalkCollisions = 0;
        let maxAsphaltPen = 0;
        let maxSidewalkPen = 0;
        const worstSamples: Array<{ x: number; z: number; road: string; penetrationM: number }> = [];

        for (let i = 0; i < im.count; i++) {
          im.getMatrixAt(i, mat4);
          mat4.decompose(pos3, quat, scale3);
          const corners = obbCornersXZ(mat4, 0.5, 0.5);
          corners.push([pos3.x, pos3.z]); // also test center

          let worstAsphalt = 0;
          let worstSidewalk = 0;
          let worstRoad = '';

          for (const seg of CORRIDORS) {
            const halfRoad = seg.roadWidth / 2;
            const halfTotal = halfRoad + seg.sidewalkHalfExtra;
            for (const [cx, cz] of corners) {
              const { dist } = pointToSegmentDist(cx, cz, seg);
              const penAsphalt = halfRoad - dist;
              const penSidewalk = halfTotal - dist;
              if (penAsphalt > worstAsphalt) {
                worstAsphalt = penAsphalt;
                worstRoad = seg.name;
              }
              if (penSidewalk > worstSidewalk) {
                worstSidewalk = penSidewalk;
                if (!worstRoad) worstRoad = seg.name;
              }
            }
          }

          if (worstAsphalt > 0.25) {
            asphaltCollisions++;
            if (worstAsphalt > maxAsphaltPen) maxAsphaltPen = worstAsphalt;
            if (worstSamples.length < 8) {
              worstSamples.push({
                x: Number(pos3.x.toFixed(1)),
                z: Number(pos3.z.toFixed(1)),
                road: worstRoad,
                penetrationM: Number(worstAsphalt.toFixed(2)),
              });
            }
          }
          if (worstSidewalk > 0.25) {
            sidewalkCollisions++;
            if (worstSidewalk > maxSidewalkPen) maxSidewalkPen = worstSidewalk;
          }
        }

        instancedAudit.push({
          idx: imIdx,
          count: im.count,
          asphaltCollisions,
          sidewalkCollisions,
          maxAsphaltPenetrationM: Number(maxAsphaltPen.toFixed(2)),
          maxSidewalkPenetrationM: Number(maxSidewalkPen.toFixed(2)),
          worstSamples,
        });
      }
    }
    imIdx++;
  }
});

// ---------------------------------------------------------------------------
// 4. Audit All 37 Registered Landmarks (World Bounding Box vs Road Corridors)
// ---------------------------------------------------------------------------
interface LandmarkAuditEntry {
  id: string;
  name1940: string;
  x: number;
  z: number;
  minY: number;
  maxY: number;
  widthX: number;
  depthZ: number;
  nearestRoad: string;
  asphaltPenetrationM: number;
  sidewalkPenetrationM: number;
}
const landmarkAudit: LandmarkAuditEntry[] = [];
const landmarkGroups = new Map<string, THREE.Object3D>();
rootScene.traverse((obj) => {
  if (obj.userData?.landmarkId && obj.type === 'Group') {
    landmarkGroups.set(obj.userData.landmarkId, obj);
  }
});

for (const lm of LANDMARKS) {
  const grp = landmarkGroups.get(lm.id);
  const box = new THREE.Box3();
  if (grp) {
    grp.traverse((ch) => {
      if ((ch as THREE.Mesh).isMesh && !hiddenHitboxes.includes(ch) && ch.visible) {
        box.expandByObject(ch);
      }
    });
  }
  const hasBox = !box.isEmpty();
  const minX = hasBox ? box.min.x : lm.x - 10;
  const maxX = hasBox ? box.max.x : lm.x + 10;
  const minZ = hasBox ? box.min.z : lm.z - 10;
  const maxZ = hasBox ? box.max.z : lm.z + 10;
  const minY = hasBox ? box.min.y : 0;
  const maxY = hasBox ? box.max.y : 10;

  const testPts: Array<[number, number]> = [
    [lm.x, lm.z],
    [minX, minZ],
    [maxX, minZ],
    [minX, maxZ],
    [maxX, maxZ],
    [(minX + maxX) / 2, minZ],
    [(minX + maxX) / 2, maxZ],
    [minX, (minZ + maxZ) / 2],
    [maxX, (minZ + maxZ) / 2],
  ];

  let worstAsphalt = -999;
  let worstSidewalk = -999;
  let worstRoad = '';
  // Skip intentional intersections/plazas (North Gate inside roundabout, Station platforms span tracks, New Park)
  const skipSet = new Set(['North_Gate_ChengEn', 'Taihoku_Station_3rdGen', 'Taihoku_New_Park']);
  for (const seg of CORRIDORS) {
    if (lm.id === 'Taihoku_Station_3rdGen' && seg.kind === 'rail') continue;
    const halfRoad = seg.roadWidth / 2;
    const halfTotal = halfRoad + seg.sidewalkHalfExtra;
    for (const [px, pz] of testPts) {
      const { dist } = pointToSegmentDist(px, pz, seg);
      if (halfRoad - dist > worstAsphalt) {
        worstAsphalt = halfRoad - dist;
        worstRoad = seg.name;
      }
      if (halfTotal - dist > worstSidewalk) {
        worstSidewalk = halfTotal - dist;
      }
    }
  }
  if (!skipSet.has(lm.id) && (worstAsphalt > 0.5 || worstSidewalk > 1.0 || Math.abs(minY) > 0.2)) {
    landmarkAudit.push({
      id: lm.id,
      name1940: lm.name1940,
      x: lm.x,
      z: lm.z,
      minY: Number(minY.toFixed(3)),
      maxY: Number(maxY.toFixed(2)),
      widthX: Number((maxX - minX).toFixed(1)),
      depthZ: Number((maxZ - minZ).toFixed(1)),
      nearestRoad: worstRoad,
      asphaltPenetrationM: Number(worstAsphalt.toFixed(2)),
      sidewalkPenetrationM: Number(worstSidewalk.toFixed(2)),
    });
  }
}

// ---------------------------------------------------------------------------
// 5. Audit 6 Municipal Bus Route Waypoints (runtime road-snapped coordinates)
// ---------------------------------------------------------------------------
const busAudit: Array<{ route: string; stop: string; x: number; z: number; nearestRoad: string; distToCenterM: number }> = [];
for (const route of getMasterBusRoutesWorld()) {
  for (const wp of route.worldWaypoints) {
    const cx = THREE.MathUtils.clamp(wp.x, -760, 740);
    const cz = THREE.MathUtils.clamp(wp.z, -240, 890);
    const snapped = snapPointToRoadNetwork(cx, cz);
    let bestDist = Infinity;
    let bestRoad = '';
    for (const seg of CORRIDORS) {
      if (seg.kind === 'rail') continue;
      const { dist } = pointToSegmentDist(snapped.x, snapped.z, seg);
      if (dist < bestDist) {
        bestDist = dist;
        bestRoad = seg.name;
      }
    }
    if (bestDist > 2.0) {
      busAudit.push({
        route: route.route_no,
        stop: wp.stop,
        x: snapped.x,
        z: snapped.z,
        nearestRoad: bestRoad,
        distToCenterM: Number(bestDist.toFixed(1)),
      });
    }
  }
}

// ---------------------------------------------------------------------------
// 6. Export Real Three.js Scene to GLB (if --export-glb <path> provided)
// ---------------------------------------------------------------------------
const args = process.argv.slice(2);
const exportIdx = args.indexOf('--export-glb');
const reportIdx = args.indexOf('--report-json');
const glbOutPath = exportIdx >= 0 ? args[exportIdx + 1] : null;
const reportOutPath = reportIdx >= 0 ? args[reportIdx + 1] : null;

const summary = {
  generatedAt: new Date().toISOString(),
  sceneStats: {
    standardMeshes: meshCount,
    instancedMeshes: instancedMeshCount,
    totalInstances,
    totalTriangles,
    totalVertices,
    meshesMissingUV,
    hiddenHitboxCount: hiddenHitboxes.length,
  },
  yPlaneZFightingCheck: Object.fromEntries(
    [...yPlanesMap.entries()].sort((a, b) => parseFloat(a[0]) - parseFloat(b[0]))
  ),
  instancedBuildingRoadAudit: instancedAudit,
  landmarkRoadAudit: landmarkAudit,
  busWaypointOffRoadAudit: busAudit,
};

console.log(JSON.stringify(summary, null, 2));

if (reportOutPath) {
  fs.mkdirSync(path.dirname(reportOutPath), { recursive: true });
  fs.writeFileSync(reportOutPath, JSON.stringify(summary, null, 2), 'utf8');
}

if (glbOutPath) {
  // Remove invisible hitboxes and uninitialized browser-only texture refs before GLB serialization
  for (const hb of hiddenHitboxes) {
    hb.parent?.remove(hb);
  }
  // Convert InstancedMeshes into explicit grouped child meshes? No: keep clean static meshes or check GLTFExporter
  // Strip browser-only Texture objects that have no loaded image in Node so GLTFExporter doesn't error on empty canvas images
  rootScene.traverse((obj) => {
    if ((obj as THREE.Mesh).isMesh) {
      const m = obj as THREE.Mesh;
      const matList = Array.isArray(m.material) ? m.material : [m.material];
      for (const mat of matList) {
        const std = mat as THREE.MeshStandardMaterial;
        if (std && std.map) {
          std.map = null;
        }
        if (std && std.bumpMap) {
          std.bumpMap = null;
        }
      }
    }
  });

  // Bake each InstancedMesh into ONE merged BufferGeometry so Blender 4.x imports all 700k+ triangles in seconds!
  const { mergeGeometries } = await import('three/addons/utils/BufferGeometryUtils.js');
  const instancedToReplace: THREE.InstancedMesh[] = [];
  rootScene.traverse((obj) => {
    if ((obj as THREE.InstancedMesh).isInstancedMesh) {
      instancedToReplace.push(obj as THREE.InstancedMesh);
    }
  });
  for (const im of instancedToReplace) {
    const parent = im.parent;
    if (!parent || im.count <= 0) continue;
    const bakedParts: THREE.BufferGeometry[] = [];
    const tmpM = new THREE.Matrix4();
    const baseNonIdx = im.geometry.index ? im.geometry.toNonIndexed() : im.geometry.clone();
    // Keep only position, normal, uv for clean merging
    for (const attr of Object.keys(baseNonIdx.attributes)) {
      if (attr !== 'position' && attr !== 'normal' && attr !== 'uv') {
        baseNonIdx.deleteAttribute(attr);
      }
    }
    for (let i = 0; i < im.count; i++) {
      im.getMatrixAt(i, tmpM);
      const clone = baseNonIdx.clone();
      clone.applyMatrix4(tmpM);
      bakedParts.push(clone);
    }
    const merged = mergeGeometries(bakedParts, false);
    for (const p of bakedParts) p.dispose();
    baseNonIdx.dispose();
    if (merged) {
      const bakedMesh = new THREE.Mesh(merged, im.material);
      bakedMesh.name = im.name || `BakedInstanced_${im.count}`;
      bakedMesh.position.copy(im.position);
      bakedMesh.rotation.copy(im.rotation);
      bakedMesh.scale.copy(im.scale);
      parent.remove(im);
      parent.add(bakedMesh);
    }
  }

  fs.mkdirSync(path.dirname(glbOutPath), { recursive: true });
  const exporter = new GLTFExporter();
  const glbBuffer: ArrayBuffer = await new Promise((resolve, reject) => {
    exporter.parse(
      rootScene,
      (res) => resolve(res as ArrayBuffer),
      (err) => reject(err),
      { binary: true, onlyVisible: true }
    );
  });
  fs.writeFileSync(glbOutPath, Buffer.from(glbBuffer));
  console.error(`Exported GLB to ${glbOutPath} (${(glbBuffer.byteLength / 1024 / 1024).toFixed(2)} MB)`);
}

traffic.dispose();
outerLandmarks.dispose();
coreLandmarks.dispose();
urbanBase.dispose();
archTex.dispose();
mats.dispose();
