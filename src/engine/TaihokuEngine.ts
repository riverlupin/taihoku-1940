import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { createMaterialLibrary, type MaterialLibrary } from './materials';
import {
  createDedicatedArchiveTextures,
  type DedicatedArchiveTextures,
} from './photoTextureStitcher';
import { buildUrbanBase } from './urbanBase';
import { buildCoreLandmarks } from './landmarksCore';
import { buildOuterLandmarksAndUrbanFabric } from './landmarksOuter';
import { buildTrafficSystem } from './trafficSystem';
import { LandmarkRegistry } from './landmarkRegistry';
import {
  probeBrowserDeviceProfile,
  type DeviceQualityProfile,
} from './deviceProfile';
import {
  CAMERA_BOOKMARKS,
  DISTRICT_LABELS,
  LANDMARKS,
  computeHermiteEase,
  getEraConfig,
} from './spatialData';
import {
  DEFAULT_FOV_DEG,
  MAX_FOV_DEG,
  MIN_FOV_DEG,
  fovToZoomFactor,
  type VirtualNavInput,
} from './explorerControls';
import { applyJapaneseAgingToSubtree, setGlobalWeatheringStrength } from './weatheringShader';
import type {
  EngineStats,
  EraId,
  LandmarkRecord,
  LightingMode,
  OverlayState,
  PhotoPortal,
  ProjectedLabel,
} from './types';

function probeSoftwareWebGL(): boolean {
  try {
    const gl = document.createElement('canvas').getContext('webgl2');
    if (!gl) return true;
    const ext = gl.getExtension('WEBGL_debug_renderer_info');
    const param = ext ? ext.UNMASKED_RENDERER_WEBGL : gl.RENDERER;
    const gpu = String(gl.getParameter(param));
    gl.getExtension('WEBGL_lose_context')?.loseContext();
    return /SwiftShader|llvmpipe|softpipe|Software|Basic Render/i.test(gpu);
  } catch {
    return true;
  }
}

interface FlightState {
  active: boolean;
  curve: THREE.CatmullRomCurve3;
  startTarget: THREE.Vector3;
  endTarget: THREE.Vector3;
  startFov: number;
  endFov: number;
  startTimeMs: number;
  durationMs: number;
}

export interface EngineCallbacks {
  onSelectLandmark: (landmark: LandmarkRecord | null) => void;
  onPortalDragRelease: () => void;
  onLabelsUpdate: (labels: ProjectedLabel[]) => void;
  onStatsReady: (stats: EngineStats) => void;
  onZoomChange?: (zoomFactor: number) => void;
}

export class TaihokuEngine {
  private container: HTMLElement;
  private callbacks: EngineCallbacks;
  private renderer: THREE.WebGLRenderer;
  private scene: THREE.Scene;
  private camera: THREE.PerspectiveCamera;
  private controls: OrbitControls;
  private isSoftwareGl: boolean;
  private deviceProfile: DeviceQualityProfile;
  private skyDomeGeo: THREE.BufferGeometry;
  private sceneEnvRT: THREE.WebGLRenderTarget;
  private attachedNightLightCount = 0;
  private lastLabelsSignature = '';

  private mats: MaterialLibrary;
  private archTex: DedicatedArchiveTextures;
  private sunLight: THREE.DirectionalLight;
  private hemiLight: THREE.HemisphereLight;
  private fillLight: THREE.DirectionalLight;
  private nightAccentLights: THREE.PointLight[] = [];

  private urbanBase: ReturnType<typeof buildUrbanBase>;
  private coreLandmarks: ReturnType<typeof buildCoreLandmarks>;
  private outerLandmarks: ReturnType<typeof buildOuterLandmarksAndUrbanFabric>;
  private traffic: ReturnType<typeof buildTrafficSystem>;
  private landmarkRegistry: LandmarkRegistry;
  private interactables: THREE.Object3D[] = [];
  private landmarkMap = new Map<string, LandmarkRecord>(LANDMARKS.map((l) => [l.id, l]));

  private currentEra: EraId = '1940';
  private currentLighting: LightingMode = 'day';
  private skyDomeMat: THREE.ShaderMaterial;
  private overlays: OverlayState = {
    showCho1940: false,
    showModernRoads: false,
    showLodRings: false,
  };
  private portalLocked = false;
  private isDisposed = false;
  private frameId = 0;
  private lastTime = 0;
  private elapsedTotal = 0;
  private labelThrottleAccum = 0;
  private cullingThrottleAccum = 0;
  private cancelWorker: (() => void) | null = null;

  private flight: FlightState | null = null;
  private raycaster = new THREE.Raycaster();
  private pointerDownPos = { x: 0, y: 0 };
  private isPointerDown = false;
  private keysDown = new Set<string>();
  private virtualNav: VirtualNavInput = {
    forward: 0,
    vertical: 0,
    yaw: 0,
    pitch: 0,
    zoomRate: 0,
    zoomActive: false,
  };
  private lastReportedZoom = 1.0;
  private readonly _walkFwd = new THREE.Vector3();
  private readonly _walkMove = new THREE.Vector3();
  private readonly _lookDir = new THREE.Vector3();

  // Scratch vectors (zero GC allocations inside render loop)
  private readonly _ndc = new THREE.Vector2();
  private readonly _proj = new THREE.Vector3();
  private readonly _posTmp = new THREE.Vector3();
  private readonly _targetTmp = new THREE.Vector3();
  private readonly _skyDay = new THREE.Color('#CFDCE5');
  private readonly _skyDusk = new THREE.Color('#C49573');
  private readonly _skyNight = new THREE.Color('#0B111E');
  private readonly _sunDir = new THREE.Vector3(-420, 260, 250).normalize();

  constructor(container: HTMLElement, callbacks: EngineCallbacks) {
    this.container = container;
    this.callbacks = callbacks;
    this.isSoftwareGl = probeSoftwareWebGL();
    this.deviceProfile = probeBrowserDeviceProfile(this.isSoftwareGl);

    // 1. Renderer setup (ACESFilmicToneMapping + SRGBColorSpace + millisecond-1 auto device tier guard)
    this.renderer = new THREE.WebGLRenderer({
      antialias: this.deviceProfile.antialias,
      powerPreference: 'high-performance',
    });
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.08;
    this.renderer.setPixelRatio(
      Math.min(window.devicePixelRatio || 1, this.deviceProfile.maxPixelRatio)
    );
    this.renderer.shadowMap.enabled = this.deviceProfile.enableShadows;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.setSize(container.clientWidth || window.innerWidth, container.clientHeight || window.innerHeight);

    const canvas = this.renderer.domElement;
    canvas.style.display = 'block';
    canvas.style.width = '100%';
    canvas.style.height = '100%';
    canvas.setAttribute('data-testid', 'taihoku-webgl-canvas');
    container.appendChild(canvas);

    // 2. Scene, Studio RoomEnvironment PMREM, Atmospheric Sky Dome & Fog
    this.scene = new THREE.Scene();
    this.scene.background = this._skyDay.clone();
    this.scene.fog = new THREE.FogExp2('#DCE3E8', 0.00042);

    // Physical Rayleigh/Mie Atmospheric Sky Dome with procedural soft cumulus clouds
    this.skyDomeMat = new THREE.ShaderMaterial({
      side: THREE.BackSide,
      depthWrite: false,
      fog: false,
      uniforms: {
        uTopColor: { value: new THREE.Color('#5a8bbd') },
        uHorizonColor: { value: new THREE.Color('#dbe5ec') },
        uGroundColor: { value: new THREE.Color('#9ea59d') },
        uSunDir: { value: this._sunDir.clone() },
        uSunColor: { value: new THREE.Color('#fff2d2') },
        uCloudStrength: { value: 0.55 },
        uTime: { value: 0.0 },
      },
      vertexShader: `
        varying vec3 vWorldPos;
        void main() {
          vec4 wp = modelMatrix * vec4(position, 1.0);
          vWorldPos = wp.xyz;
          gl_Position = projectionMatrix * viewMatrix * wp;
        }
      `,
      fragmentShader: `
        uniform vec3 uTopColor;
        uniform vec3 uHorizonColor;
        uniform vec3 uGroundColor;
        uniform vec3 uSunDir;
        uniform vec3 uSunColor;
        uniform float uCloudStrength;
        uniform float uTime;
        varying vec3 vWorldPos;

        float hash21(vec2 p) {
          p = fract(p * vec2(123.34, 456.21));
          p += dot(p, p + 45.32);
          return fract(p.x * p.y);
        }

        float noise2(vec2 p) {
          vec2 i = floor(p);
          vec2 f = fract(p);
          f = f * f * (3.0 - 2.0 * f);
          float a = hash21(i);
          float b = hash21(i + vec2(1.0, 0.0));
          float c = hash21(i + vec2(0.0, 1.0));
          float d = hash21(i + vec2(1.0, 1.0));
          return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
        }

        float fbm(vec2 p) {
          float v = 0.0;
          float amp = 0.5;
          for (int i = 0; i < 3; i++) {
            v += amp * noise2(p);
            p *= 2.07;
            amp *= 0.5;
          }
          return v;
        }

        void main() {
          vec3 dir = normalize(vWorldPos);
          float h = dir.y;
          vec3 col = h >= 0.0
            ? mix(uHorizonColor, uTopColor, pow(clamp(h, 0.0, 1.0), 0.52))
            : mix(uHorizonColor, uGroundColor, clamp(-h * 4.0, 0.0, 1.0));

          if (h > 0.0) {
            // Soft Mie sun glow + subtle sun disc
            float sunDot = max(dot(dir, normalize(uSunDir)), 0.0);
            col += uSunColor * pow(sunDot, 12.0) * 0.24 * uCloudStrength;
            col += uSunColor * smoothstep(0.9985, 0.9996, sunDot) * 0.85 * uCloudStrength;

            // Drifting 3-octave FBM cumulus cloud layer
            vec2 uv = dir.xz / max(h + 0.22, 0.22) * 1.45 + vec2(uTime * 0.008, uTime * 0.004);
            float n = fbm(uv);
            float cloudMask = smoothstep(0.50, 0.78, n) * smoothstep(0.02, 0.24, h);
            vec3 cloudCol = mix(uHorizonColor * 1.04, vec3(0.97, 0.97, 0.96), 0.65);
            col = mix(col, cloudCol, cloudMask * uCloudStrength * 0.62);
          }

          gl_FragColor = vec4(col, 1.0);
        }
      `,
    });
    this.skyDomeGeo = new THREE.SphereGeometry(3300, 24, 16);
    const skyDome = new THREE.Mesh(this.skyDomeGeo, this.skyDomeMat);
    skyDome.renderOrder = -1;
    skyDome.matrixAutoUpdate = false;
    skyDome.updateMatrix();
    this.scene.add(skyDome);

    const pmrem = new THREE.PMREMGenerator(this.renderer);
    const roomEnv = new RoomEnvironment();
    this.sceneEnvRT = pmrem.fromScene(roomEnv, 0.04);
    this.scene.environment = this.sceneEnvRT.texture;
    this.scene.environmentIntensity = 0.42;
    roomEnv.dispose();
    pmrem.dispose();

    // 3. Camera & OrbitControls (v5.3: supports 1.6m pedestrian & arcade eye-level exploration without near clipping!)
    const aspect = (container.clientWidth || window.innerWidth) / Math.max(1, container.clientHeight || window.innerHeight);
    this.camera = new THREE.PerspectiveCamera(45, aspect, 0.45, 4200);
    const initialBm = CAMERA_BOOKMARKS[0];
    this.camera.position.set(...initialBm.position);

    this.controls = new OrbitControls(this.camera, canvas);
    this.controls.target.set(...initialBm.target);
    this.controls.enableDamping = false;
    this.controls.maxPolarAngle = Math.PI * 0.92;
    this.controls.minDistance = 4.0;
    this.controls.maxDistance = 1480;
    // DualStickExplorer owns touch/pointer exploration controls without OrbitControls gesture conflict
    this.controls.enabled = false;
    this.camera.lookAt(this.controls.target);

    // Cancel scripted camera flight immediately when user begins manual orbit
    this.controls.addEventListener('start', () => {
      if (this.flight) this.flight.active = false;
    });

    // 4. Physical Three-Point + Taipei Basin Atmospheric Lighting (tight camera-following shadows!)
    this.hemiLight = new THREE.HemisphereLight('#dce7f2', '#6a6156', 0.72);
    this.scene.add(this.hemiLight);

    this.sunLight = new THREE.DirectionalLight('#FFF2DC', 2.25);
    this.sunLight.position.set(-340, 390, 290);
    if (this.deviceProfile.enableShadows && this.deviceProfile.shadowMapSize > 0) {
      this.sunLight.castShadow = true;
      this.sunLight.shadow.mapSize.set(
        this.deviceProfile.shadowMapSize,
        this.deviceProfile.shadowMapSize
      );
      this.sunLight.shadow.radius = 2.0;
      this.sunLight.shadow.camera.left = -220;
      this.sunLight.shadow.camera.right = 220;
      this.sunLight.shadow.camera.top = 220;
      this.sunLight.shadow.camera.bottom = -220;
      this.sunLight.shadow.camera.near = 20;
      this.sunLight.shadow.camera.far = 1100;
      this.sunLight.shadow.bias = -0.00035;
      this.sunLight.shadow.normalBias = 0.04;
    }
    this.scene.add(this.sunLight);
    this.scene.add(this.sunLight.target);

    this.fillLight = new THREE.DirectionalLight('#b9cde0', 0.55);
    this.fillLight.position.set(360, 180, -260);
    this.scene.add(this.fillLight);

    // 6 unshadowed warm night accent pools (臺北驛站前、表町通、榮町三段、臺北州廳前圓環)
    // Kept DETACHED from scene during daytime so PBR shaders skip 6 dead PointLight loops per pixel!
    const nightPools: Array<[number, number, number]> = [
      [-188, 28, 56],
      [-200, 26, 220],
      [-388, 16, 610],
      [-462, 18, 610],
      [-546, 20, 608],
      [235.4, 32, 221.0],
    ];
    for (const [nx, ny, nz] of nightPools) {
      const pl = new THREE.PointLight('#ffbe6b', 0, 340, 1.4);
      pl.position.set(nx, ny, nz);
      this.nightAccentLights.push(pl);
    }

    // 5. Materials + Dedicated Photo-Stitched Archive Textures + Modular 3D World Builders
    this.mats = createMaterialLibrary();
    this.archTex = createDedicatedArchiveTextures(this.deviceProfile.archiveTextureMaxSize);
    this.urbanBase = buildUrbanBase(this.mats);
    this.coreLandmarks = buildCoreLandmarks(this.mats, this.archTex);
    this.outerLandmarks = buildOuterLandmarksAndUrbanFabric(this.mats, this.archTex, {
      smokePuffScale: this.deviceProfile.smokePuffScale,
    });
    this.traffic = buildTrafficSystem(this.mats);
    this.landmarkRegistry = new LandmarkRegistry(LANDMARKS);
    this.landmarkRegistry.indexSceneGraph(this.coreLandmarks.group);
    this.landmarkRegistry.indexSceneGraph(this.outerLandmarks.group);

    // Apply unified World-Space Pre-War Japanese Masonry Aging to all procedural landmarks & shophouses
    applyJapaneseAgingToSubtree(this.coreLandmarks.group);
    applyJapaneseAgingToSubtree(this.outerLandmarks.group);

    this.scene.add(
      this.urbanBase.group,
      this.coreLandmarks.group,
      this.outerLandmarks.group,
      this.traffic.group
    );
    this.interactables = [
      ...this.coreLandmarks.interactables,
      ...this.outerLandmarks.interactables,
    ];

    // Enable architectural shadows only when device profile permits real-time shadows
    if (this.deviceProfile.enableShadows) {
      const enableShadows = (root: THREE.Object3D) => {
        root.traverse((obj) => {
          if (obj instanceof THREE.Mesh && obj.visible && !obj.userData?.landmarkId) {
            obj.castShadow = true;
            obj.receiveShadow = true;
          }
        });
      };
      enableShadows(this.coreLandmarks.group);
      enableShadows(this.outerLandmarks.group);
    }

    // Pre-warm shaders on desktop hardware GPUs (skip on mobile/software WebGL to avoid boot stall)
    if (!this.isSoftwareGl && this.deviceProfile.tier === 'desktop') {
      this.renderer.compile(this.scene, this.camera);
    }

    // Boot Zero-Copy Web Worker PBR Texture Synthesizer asynchronously
    this.cancelWorker = this.mats.bootWorkerTextures(
      this.renderer,
      this.isSoftwareGl,
      () => {
        if (this.isDisposed) return;
        this.applyEra(this.currentEra);
        this.callbacks.onStatsReady({
          isSoftwareGl: this.isSoftwareGl,
          deviceTier: this.deviceProfile.tier,
          workerReady: true,
          landmarkCount: LANDMARKS.length,
        });
      },
      this.deviceProfile.pbrTextureSize
    );

    this.callbacks.onStatsReady({
      isSoftwareGl: this.isSoftwareGl,
      deviceTier: this.deviceProfile.tier,
      workerReady: false,
      landmarkCount: LANDMARKS.length,
    });

    // Bind events
    window.addEventListener('resize', this.handleResize);
    window.addEventListener('keydown', this.handleKeyDown);
    window.addEventListener('keyup', this.handleKeyUp);
    canvas.addEventListener('pointerdown', this.handlePointerDown);
    canvas.addEventListener('pointermove', this.handlePointerMove);
    canvas.addEventListener('pointerup', this.handlePointerUp);
    canvas.addEventListener('webglcontextlost', this.handleContextLost);

    // Apply 1940–41 baseline era default & start paced render loop
    this.applyEra('1940');
    this.applyLighting('day');
    this.lastTime = performance.now();
    this.scheduleNextFrame();

    // Load active-era Blender Tier S `.glb` overrides with zero-loss texture dedup & device concurrency caps
    void this.landmarkRegistry.loadTierSOverrides({
      enableShadows: this.deviceProfile.enableShadows,
      maxConcurrentGlbs: this.deviceProfile.maxConcurrentGlbs,
      streamRadiusM: this.deviceProfile.glbStreamRadiusM,
      era: this.currentEra,
      cameraPos: this.camera.position,
    });

    // Expose non-visual deterministic hook for automated verification
    (window as unknown as Record<string, unknown>).__taihokuEngine = this;
  }

  public getLoadedTierSModels(): string[] {
    return this.landmarkRegistry.getLoadedGlbIds();
  }

  public setWeatheringStrength(strength: number): void {
    setGlobalWeatheringStrength(strength);
  }

  public setVirtualNavInput(input: VirtualNavInput) {
    this.virtualNav = input;
    const active =
      Math.abs(input.forward) > 0.001 ||
      Math.abs(input.vertical) > 0.001 ||
      Math.abs(input.yaw) > 0.001 ||
      Math.abs(input.pitch) > 0.001 ||
      Math.abs(input.zoomRate) > 0.001;
    if (active && this.flight) {
      this.flight.active = false;
    }
  }

  public adjustZoomByFovDelta(fovDelta: number) {
    if (this.flight) this.flight.active = false;
    const nextFov = THREE.MathUtils.clamp(this.camera.fov + fovDelta, MIN_FOV_DEG, MAX_FOV_DEG);
    if (Math.abs(nextFov - this.camera.fov) > 0.01) {
      this.camera.fov = nextFov;
      this.camera.updateProjectionMatrix();
      this.emitZoomIfChanged();
    }
  }

  public resetZoom() {
    this.camera.fov = DEFAULT_FOV_DEG;
    this.camera.updateProjectionMatrix();
    this.emitZoomIfChanged();
  }

  private emitZoomIfChanged() {
    const z = fovToZoomFactor(this.camera.fov);
    if (Math.abs(z - this.lastReportedZoom) >= 0.02) {
      this.lastReportedZoom = z;
      this.callbacks.onZoomChange?.(z);
    }
  }

  public pickLandmarkAtClientPoint(clientX: number, clientY: number) {
    const rect = this.renderer.domElement.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return;
    this._ndc.set(
      ((clientX - rect.left) / rect.width) * 2 - 1,
      -((clientY - rect.top) / rect.height) * 2 + 1
    );
    this.raycaster.setFromCamera(this._ndc, this.camera);
    const hits = this.raycaster.intersectObjects(this.interactables, false);
    if (hits.length > 0) {
      const lmId = hits[0].object.userData?.landmarkId as string | undefined;
      if (lmId) {
        const rec = this.landmarkMap.get(lmId) || null;
        this.callbacks.onSelectLandmark(rec);
        return;
      }
    }
    this.callbacks.onSelectLandmark(null);
  }

  public setEra(era: EraId) {
    this.currentEra = era;
    this.applyEra(era);
  }

  private applyEra(era: EraId) {
    const cfg = getEraConfig(era);
    this.coreLandmarks.station3rdGen.visible = !cfg.useSecondGenStation;
    this.coreLandmarks.station2ndGen.visible = cfg.useSecondGenStation;
    this.coreLandmarks.cityHallScaffold.visible = !cfg.cityHallCompleted;
    this.mats.applyWartimeTint(cfg.wartimeDefenseTint);

    // Toggle May 31, 1945 Great Taipei Air Raid Aftermath (1945 大空襲慘況!)
    const isPostRaid = cfg.postAirRaidDamage;
    this.outerLandmarks.airRaid1945Group.visible = isPostRaid;
    this.coreLandmarks.railwayHotel.visible = !isPostRaid;
    for (const ref of this.outerLandmarks.airRaidDestroyedRefs) {
      ref.visible = !isPostRaid;
    }

    this.applyLighting(this.currentLighting);
    void this.landmarkRegistry.syncEraAndDistanceStreaming(era, this.camera.position);
  }

  public setLighting(mode: LightingMode) {
    this.currentLighting = mode;
    this.applyLighting(mode);
  }

  private applyLighting(mode: LightingMode) {
    const isPostRaid = getEraConfig(this.currentEra).postAirRaidDamage;
    if (mode === 'day') {
      if (isPostRaid) {
        // Post-air-raid smoky ash sky & warm dusty haze (1945 大空襲慘況日景!)
        this.scene.background = new THREE.Color('#7B746B');
        this.scene.fog = new THREE.FogExp2('#6E675F', 0.00062);
        this.skyDomeMat.uniforms.uTopColor.value.set('#4D4A47');
        this.skyDomeMat.uniforms.uHorizonColor.value.set('#8E7E6C');
        this.skyDomeMat.uniforms.uGroundColor.value.set('#4B433C');
        this.skyDomeMat.uniforms.uCloudStrength.value = 0.25;
        this.scene.environmentIntensity = 0.2;
        this.sunLight.color.set('#E2B488');
        this.sunLight.intensity = 1.65;
        this._sunDir.set(-420, 220, 250).normalize();
        this.skyDomeMat.uniforms.uSunDir.value.copy(this._sunDir);
        this.skyDomeMat.uniforms.uSunColor.value.set('#E2B488');
        this.sunLight.position.copy(this._sunDir).multiplyScalar(420);
        this.hemiLight.color.set('#968B7E');
        this.hemiLight.groundColor.set('#362F2A');
        this.hemiLight.intensity = 0.38;
        this.fillLight.color.set('#80766B');
        this.fillLight.intensity = 0.25;
        this.renderer.toneMappingExposure = 0.92;
      } else {
        this.scene.background = this._skyDay.clone();
        this.scene.fog = new THREE.FogExp2('#CFDCE5', 0.00034);
        this.skyDomeMat.uniforms.uTopColor.value.set('#5a8bbd');
        this.skyDomeMat.uniforms.uHorizonColor.value.set('#dbe5ec');
        this.skyDomeMat.uniforms.uGroundColor.value.set('#8f948c');
        this.skyDomeMat.uniforms.uCloudStrength.value = 0.65;
        this.scene.environmentIntensity = 0.42;
        this.sunLight.color.set('#FFF2DC');
        this.sunLight.intensity = 2.35;
        this._sunDir.set(-420, 275, 250).normalize();
        this.skyDomeMat.uniforms.uSunDir.value.copy(this._sunDir);
        this.skyDomeMat.uniforms.uSunColor.value.set('#FFF2D2');
        this.sunLight.position.copy(this._sunDir).multiplyScalar(420);
        this.hemiLight.color.set('#c9dbee');
        this.hemiLight.groundColor.set('#534b42');
        this.hemiLight.intensity = 0.44;
        this.fillLight.color.set('#9fb8d4');
        this.fillLight.intensity = 0.34;
        this.renderer.toneMappingExposure = 0.96;
      }
    } else if (mode === 'dusk') {
      this.scene.background = this._skyDusk.clone();
      this.scene.fog = new THREE.FogExp2(isPostRaid ? '#6C4B3B' : '#C49573', isPostRaid ? 0.00066 : 0.00048);
      this.skyDomeMat.uniforms.uTopColor.value.set(isPostRaid ? '#352C2D' : '#4c5c7a');
      this.skyDomeMat.uniforms.uHorizonColor.value.set(isPostRaid ? '#A65B3A' : '#df9f6c');
      this.skyDomeMat.uniforms.uGroundColor.value.set('#4d3930');
      this.skyDomeMat.uniforms.uCloudStrength.value = 0.55;
      this.scene.environmentIntensity = 0.24;
      this.sunLight.color.set('#FFA65E');
      this.sunLight.intensity = isPostRaid ? 1.85 : 2.35;
      this._sunDir.set(-560, 125, 190).normalize();
      this.skyDomeMat.uniforms.uSunDir.value.copy(this._sunDir);
      this.skyDomeMat.uniforms.uSunColor.value.set('#FFA65E');
      this.sunLight.position.copy(this._sunDir).multiplyScalar(420);
      this.hemiLight.color.set('#d29a7c');
      this.hemiLight.groundColor.set('#372d28');
      this.hemiLight.intensity = 0.36;
      this.fillLight.color.set('#7584a8');
      this.fillLight.intensity = 0.24;
      this.renderer.toneMappingExposure = 0.96;
    } else {
      this.scene.background = this._skyNight.clone();
      this.scene.fog = new THREE.FogExp2('#0B111E', 0.00056);
      this.skyDomeMat.uniforms.uTopColor.value.set('#070b14');
      this.skyDomeMat.uniforms.uHorizonColor.value.set('#162138');
      this.skyDomeMat.uniforms.uGroundColor.value.set('#0a0d14');
      this.skyDomeMat.uniforms.uCloudStrength.value = 0.1;
      this.scene.environmentIntensity = 0.08;
      this.sunLight.color.set('#6b8fc2');
      this.sunLight.intensity = 0.24;
      this._sunDir.set(220, 320, -180).normalize();
      this.skyDomeMat.uniforms.uSunDir.value.copy(this._sunDir);
      this.skyDomeMat.uniforms.uSunColor.value.set('#9ec0ee');
      this.sunLight.position.copy(this._sunDir).multiplyScalar(420);
      this.hemiLight.color.set('#1e2d48');
      this.hemiLight.groundColor.set('#0b0e14');
      this.hemiLight.intensity = 0.16;
      this.fillLight.color.set('#3b527a');
      this.fillLight.intensity = 0.08;
      this.renderer.toneMappingExposure = 1.04;
    }
    this.updateNightLights();
  }

  private updateNightLights() {
    const nightFactor = this.currentLighting === 'night' ? 1.0 : this.currentLighting === 'dusk' ? 0.45 : 0.0;
    const blackout = getEraConfig(this.currentEra).wartimeDefenseTint;
    this.mats.setNightIllumination(nightFactor, blackout);
    this.outerLandmarks.setNightIllumination(nightFactor, blackout);
    this.traffic.setNightHeadlights(nightFactor);
    const dim = 1 - blackout * 0.65;
    const desiredLightCount =
      nightFactor > 0.01
        ? Math.min(this.deviceProfile.maxNightPointLights, this.nightAccentLights.length)
        : 0;
    if (desiredLightCount !== this.attachedNightLightCount) {
      for (let i = 0; i < this.nightAccentLights.length; i++) {
        const pl = this.nightAccentLights[i];
        const shouldAttach = i < desiredLightCount;
        if (shouldAttach && pl.parent !== this.scene) {
          this.scene.add(pl);
        } else if (!shouldAttach && pl.parent === this.scene) {
          this.scene.remove(pl);
        }
      }
      this.attachedNightLightCount = desiredLightCount;
    }
    for (let i = 0; i < desiredLightCount; i++) {
      this.nightAccentLights[i].intensity = nightFactor * 720 * dim;
    }
  }

  public setOverlays(next: OverlayState) {
    this.overlays = next;
    this.urbanBase.lodRingsGroup.visible = next.showLodRings;
    this.emitProjectedLabels();
  }

  public flyToBookmark(bookmarkId: string) {
    const bm = CAMERA_BOOKMARKS.find((b) => b.id === bookmarkId);
    if (!bm) return;
    this.portalLocked = false;
    this.startCurvedFlight(
      new THREE.Vector3(...bm.position),
      new THREE.Vector3(...bm.target),
      45,
      1.35
    );
  }

  public flyToLandmark(landmarkId: string) {
    const lm = this.landmarkMap.get(landmarkId);
    if (!lm) return;
    this.portalLocked = false;
    const destPos = new THREE.Vector3(
      lm.x + lm.cameraOffset[0],
      lm.cameraOffset[1],
      lm.z + lm.cameraOffset[2]
    );
    const destTarget = new THREE.Vector3(lm.x, lm.lookAtHeight, lm.z);
    this.startCurvedFlight(destPos, destTarget, 45, 1.25);
  }

  public alignToPhotoPortal(portal: PhotoPortal) {
    this.portalLocked = true;
    this.startCurvedFlight(
      new THREE.Vector3(...portal.cameraPos),
      new THREE.Vector3(...portal.cameraTarget),
      portal.fov,
      1.15
    );
  }

  public releasePhotoPortal() {
    this.portalLocked = false;
    if (this.camera.fov !== 45) {
      this.camera.fov = 45;
      this.camera.updateProjectionMatrix();
    }
  }

  /** CatmullRomCurve3 3D arc choreography with Hermite C1 velocity continuity */
  private startCurvedFlight(
    endPos: THREE.Vector3,
    endTarget: THREE.Vector3,
    endFov: number,
    durationSec: number
  ) {
    const startPos = this.camera.position.clone();
    const mid = startPos.clone().lerp(endPos, 0.5);
    const dist = startPos.distanceTo(endPos);
    // Gentle elevated spiral arc so camera sweeps cleanly above rooftops
    mid.y = Math.max(mid.y, Math.max(startPos.y, endPos.y) + Math.min(85, dist * 0.14));

    const curve = new THREE.CatmullRomCurve3([startPos, mid, endPos]);
    this.flight = {
      active: true,
      curve,
      startTarget: this.controls.target.clone(),
      endTarget: endTarget.clone(),
      startFov: this.camera.fov,
      endFov,
      startTimeMs: performance.now(),
      durationMs: (this.isSoftwareGl ? Math.min(0.24, durationSec) : durationSec) * 1000,
    };
  }

  private handleKeyDown = (e: KeyboardEvent) => {
    const tag = (e.target as HTMLElement | null)?.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
    const k = e.key.toLowerCase();
    if (
      [
        'w',
        'a',
        's',
        'd',
        'q',
        'e',
        'c',
        ' ',
        'arrowup',
        'arrowdown',
        'arrowleft',
        'arrowright',
        'shift',
        '=',
        '+',
        '-',
        '_',
      ].includes(k)
    ) {
      this.keysDown.add(k);
      if (this.flight) this.flight.active = false;
    } else if (k === '0') {
      this.resetZoom();
    }
  };

  private handleKeyUp = (e: KeyboardEvent) => {
    this.keysDown.delete(e.key.toLowerCase());
  };

  private handleResize = () => {
    if (this.isDisposed) return;
    const w = this.container.clientWidth || window.innerWidth;
    const h = Math.max(1, this.container.clientHeight || window.innerHeight);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(w, h);
    this.emitProjectedLabels();
  };

  private handleContextLost = (e: Event) => {
    e.preventDefault();
    cancelAnimationFrame(this.frameId);
    clearTimeout(this.frameId);
  };

  private handlePointerDown = (e: PointerEvent) => {
    this.isPointerDown = true;
    this.pointerDownPos.x = e.clientX;
    this.pointerDownPos.y = e.clientY;
  };

  private handlePointerMove = (e: PointerEvent) => {
    if (!this.isPointerDown || !this.portalLocked) return;
    // Eiffel Tower 3D optical rig pattern: >6px drag smoothly releases photo portal into free 3D orbit
    const moved = Math.hypot(
      e.clientX - this.pointerDownPos.x,
      e.clientY - this.pointerDownPos.y
    );
    if (moved > 6) {
      this.portalLocked = false;
      this.callbacks.onPortalDragRelease();
    }
  };

  private handlePointerUp = (e: PointerEvent) => {
    if (!this.isPointerDown) return;
    this.isPointerDown = false;
    const moved = Math.hypot(
      e.clientX - this.pointerDownPos.x,
      e.clientY - this.pointerDownPos.y
    );
    if (moved > 6) return; // Dragged camera, not a landmark click

    const rect = this.renderer.domElement.getBoundingClientRect();
    this._ndc.set(
      ((e.clientX - rect.left) / rect.width) * 2 - 1,
      -((e.clientY - rect.top) / rect.height) * 2 + 1
    );
    this.raycaster.setFromCamera(this._ndc, this.camera);
    const hits = this.raycaster.intersectObjects(this.interactables, false);
    if (hits.length > 0) {
      const lmId = hits[0].object.userData?.landmarkId as string | undefined;
      if (lmId) {
        const rec = this.landmarkMap.get(lmId) || null;
        this.callbacks.onSelectLandmark(rec);
      }
    }
  };

  private emitProjectedLabels(force = false) {
    if (!this.overlays.showCho1940 && !this.overlays.showModernRoads) {
      if (force || this.lastLabelsSignature !== 'EMPTY') {
        this.lastLabelsSignature = 'EMPTY';
        this.callbacks.onLabelsUpdate([]);
      }
      return;
    }
    const w = this.container.clientWidth || window.innerWidth;
    const h = this.container.clientHeight || window.innerHeight;
    const out: ProjectedLabel[] = [];
    let sig = '';

    for (const d of DISTRICT_LABELS) {
      this._proj.set(d.x, 20, d.z).project(this.camera);
      const visible =
        this._proj.z >= -1 &&
        this._proj.z <= 1 &&
        this._proj.x >= -0.92 &&
        this._proj.x <= 0.92 &&
        this._proj.y >= -0.82 &&
        this._proj.y <= 0.85;
      if (!visible) continue;
      const sx = Math.round((this._proj.x * 0.5 + 0.5) * w);
      const sy = Math.round((-this._proj.y * 0.5 + 0.5) * h);

      const text = this.overlays.showCho1940 ? d.cho1940 : d.modernRoad;
      const subtext =
        this.overlays.showCho1940 && this.overlays.showModernRoads
          ? d.modernRoad
          : this.overlays.showCho1940
            ? d.romaji
            : '';

      sig += `${d.id}:${sx},${sy},${text}|`;
      out.push({
        id: d.id,
        text,
        subtext,
        x: sx,
        y: sy,
        visible: true,
        kind: 'district',
      });
    }
    if (!force && sig === this.lastLabelsSignature) {
      return;
    }
    this.lastLabelsSignature = sig;
    this.callbacks.onLabelsUpdate(out);
  }

  private afterDraw(cb: () => void) {
    const gl = this.renderer.getContext() as WebGL2RenderingContext;
    if (typeof gl.fenceSync === 'function') {
      const sync = gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0);
      gl.flush();
      const poll = () => {
        if (this.isDisposed) {
          if (sync) gl.deleteSync(sync);
          return;
        }
        const state = sync && gl.getSyncParameter(sync, gl.SYNC_STATUS);
        if (state === gl.UNSIGNALED) {
          this.frameId = window.setTimeout(poll, 8);
        } else {
          if (sync) gl.deleteSync(sync);
          this.frameId = window.setTimeout(cb, 85);
        }
      };
      this.frameId = window.setTimeout(poll, 8);
    } else {
      this.frameId = window.setTimeout(cb, 90);
    }
  }

  private scheduleNextFrame() {
    if (this.isDisposed) return;
    if (this.isSoftwareGl) {
      this.afterDraw(this.tick);
    } else {
      this.frameId = requestAnimationFrame(this.tick);
    }
  }

  private tick = () => {
    if (this.isDisposed) return;
    const now = performance.now();
    const dt = Math.min(0.1, Math.max(0.001, (now - this.lastTime) / 1000));
    this.lastTime = now;
    this.elapsedTotal += dt;

    // 1. Advance curved optical camera flight using real wall-clock time (consistent on GPU & Software WebGL)
    if (this.flight && this.flight.active) {
      const rawT = Math.min(
        1,
        Math.max(0, (now - this.flight.startTimeMs) / Math.max(1, this.flight.durationMs))
      );
      const eased = computeHermiteEase(rawT);
      this.flight.curve.getPoint(eased, this._posTmp);
      this.camera.position.copy(this._posTmp);
      this._targetTmp.lerpVectors(this.flight.startTarget, this.flight.endTarget, eased);
      this.controls.target.copy(this._targetTmp);

      const nextFov = THREE.MathUtils.lerp(this.flight.startFov, this.flight.endFov, eased);
      if (Math.abs(nextFov - this.camera.fov) > 0.05) {
        this.camera.fov = nextFov;
        this.camera.updateProjectionMatrix();
        this.emitZoomIfChanged();
      }
      if (rawT >= 1) {
        this.flight.active = false;
      }
    }

    // 1B. Unified Dual-Joystick + Keyboard First-Person Exploration Navigation
    // Left stick: ↑前 ↓後 ←上(升) →下(降); Right stick: ↑抬頭 ↓低頭 ←左轉 →右轉; Dual spread/pinch: 放大/縮小
    const nav = this.virtualNav;
    const keyFwd = (this.keysDown.has('w') ? 1 : 0) - (this.keysDown.has('s') ? 1 : 0);
    const keyVert =
      (this.keysDown.has('q') || this.keysDown.has(' ') ? 1 : 0) -
      (this.keysDown.has('e') || this.keysDown.has('c') ? 1 : 0);
    const keyYaw =
      (this.keysDown.has('a') || this.keysDown.has('arrowleft') ? 1 : 0) -
      (this.keysDown.has('d') || this.keysDown.has('arrowright') ? 1 : 0);
    const keyPitch =
      (this.keysDown.has('arrowup') ? 1 : 0) - (this.keysDown.has('arrowdown') ? 1 : 0);
    const keyZoom =
      (this.keysDown.has('=') || this.keysDown.has('+') ? 1 : 0) -
      (this.keysDown.has('-') || this.keysDown.has('_') ? 1 : 0);

    const fwdAmt = THREE.MathUtils.clamp(nav.forward + keyFwd, -1, 1);
    const vertAmt = THREE.MathUtils.clamp(nav.vertical + keyVert, -1, 1);
    const yawAmt = THREE.MathUtils.clamp(nav.yaw + keyYaw, -1, 1);
    const pitchAmt = THREE.MathUtils.clamp(nav.pitch + keyPitch, -1, 1);
    const zoomAmt = THREE.MathUtils.clamp(nav.zoomRate + keyZoom, -1, 1);

    const hasExplorerInput =
      Math.abs(fwdAmt) > 0.001 ||
      Math.abs(vertAmt) > 0.001 ||
      Math.abs(yawAmt) > 0.001 ||
      Math.abs(pitchAmt) > 0.001 ||
      Math.abs(zoomAmt) > 0.001;

    if (hasExplorerInput && (!this.flight || !this.flight.active)) {
      this._lookDir.subVectors(this.controls.target, this.camera.position);
      const lookDist = THREE.MathUtils.clamp(this._lookDir.length(), 12, 160);
      if (this._lookDir.lengthSq() > 1e-6) {
        this._lookDir.normalize();
      } else {
        this._lookDir.set(0, 0, -1);
      }

      let yaw = Math.atan2(this._lookDir.x, this._lookDir.z);
      let pitch = Math.asin(THREE.MathUtils.clamp(this._lookDir.y, -0.999, 0.999));

      // Smooth angular rates (slightly slower when zoomed into telephoto)
      const zoomScale = this.camera.fov / DEFAULT_FOV_DEG;
      const yawSpeed = 1.38 * zoomScale;
      const pitchSpeed = 1.02 * zoomScale;
      yaw += yawAmt * yawSpeed * dt;
      pitch = THREE.MathUtils.clamp(pitch + pitchAmt * pitchSpeed * dt, -1.36, 1.24);

      const cosP = Math.cos(pitch);
      this._lookDir.set(Math.sin(yaw) * cosP, Math.sin(pitch), Math.cos(yaw) * cosP);

      // Altitude-adaptive translation speed: comfortable walking at street level, fluid drone flight up high
      const boost = this.keysDown.has('shift') ? 2.1 : 1.0;
      const alt = Math.max(1.7, this.camera.position.y);
      const moveSpeed = THREE.MathUtils.clamp(13.0 + alt * 0.42, 13.0, 92.0) * boost;
      const vertSpeed = THREE.MathUtils.clamp(10.0 + alt * 0.30, 10.0, 60.0) * boost;

      // Horizontal forward/backward never degrades even when pitched sharply up/down
      this._walkFwd.set(Math.sin(yaw), 0, Math.cos(yaw));
      this._walkMove.copy(this._walkFwd).multiplyScalar(fwdAmt * moveSpeed * dt);
      this.camera.position.x = THREE.MathUtils.clamp(this.camera.position.x + this._walkMove.x, -1250, 1250);
      this.camera.position.z = THREE.MathUtils.clamp(this.camera.position.z + this._walkMove.z, -1250, 1250);
      this.camera.position.y = THREE.MathUtils.clamp(this.camera.position.y + vertAmt * vertSpeed * dt, 1.7, 420);

      this.controls.target.copy(this.camera.position).addScaledVector(this._lookDir, lookDist);

      if (Math.abs(zoomAmt) > 0.001) {
        const nextFov = THREE.MathUtils.clamp(
          this.camera.fov - zoomAmt * 28.0 * dt,
          MIN_FOV_DEG,
          MAX_FOV_DEG
        );
        if (Math.abs(nextFov - this.camera.fov) > 0.01) {
          this.camera.fov = nextFov;
          this.camera.updateProjectionMatrix();
          this.emitZoomIfChanged();
        }
      }
    }

    this.camera.lookAt(this.controls.target);

    // 2. Gentle Roundhouse Turntable rotation, 1940s Left-Hand Traffic & 1945 Air Raid Smoke Plumes
    this.coreLandmarks.roundhouseTurntable.rotation.y = Math.sin(this.elapsedTotal * 0.14) * 0.55;
    this.traffic.update(dt, this.elapsedTotal);

    if (this.outerLandmarks.airRaid1945Group.visible) {
      for (const sp of this.outerLandmarks.airRaidSmokePlumes) {
        const t = (this.elapsedTotal * 0.12 + sp.phase) % 1;
        sp.mesh.position.set(
          sp.basePos.x + t * 18.0 + Math.sin(this.elapsedTotal * 0.8 + sp.phase * 12) * 2.2,
          sp.basePos.y + t * sp.maxRise,
          sp.basePos.z - t * 10.0
        );
        const sc = 0.65 + t * 2.3;
        sp.mesh.scale.set(sc * 1.1, sc * 0.85, sc * 1.1);
      }
    }

    if (this.controls.enabled) {
      this.controls.update();
    }

    // Animate drifting FBM clouds & keep sun shadow frustum tightly fitted around focus target (texel-snapped)
    if (this.skyDomeMat.uniforms?.uTime) {
      this.skyDomeMat.uniforms.uTime.value = this.elapsedTotal;
    }
    const focusTarget = this.controls.target;
    const camDist = this.camera.position.distanceTo(focusTarget);
    const half = THREE.MathUtils.clamp(camDist * 0.65, 95, 360);
    const sc = this.sunLight.shadow.camera;
    if (Math.abs(sc.right - half) > 1.0) {
      sc.left = -half;
      sc.right = half;
      sc.top = half;
      sc.bottom = -half;
      sc.updateProjectionMatrix();
    }
    const shadowMapSize = this.sunLight.shadow.mapSize.x || 2048;
    const texelWorld = (half * 2) / shadowMapSize;
    const tx = Math.round(focusTarget.x / texelWorld) * texelWorld;
    const tz = Math.round(focusTarget.z / texelWorld) * texelWorld;
    this.sunLight.target.position.set(tx, 0, tz);
    this.sunLight.position.set(tx, 0, tz).addScaledVector(this._sunDir, 420);
    this.sunLight.target.updateMatrixWorld();

    this.renderer.render(this.scene, this.camera);

    // 3. Throttled DOM projection for 1940 町名 / Modern road labels (<= 8 Hz)
    this.labelThrottleAccum += dt;
    if (this.labelThrottleAccum >= 0.14) {
      this.labelThrottleAccum = 0;
      this.emitProjectedLabels();
    }

    // 4. Scalable 1 Hz distance-tiered fine-detail culling for 30–50+ landmarks
    this.cullingThrottleAccum += dt;
    if (this.cullingThrottleAccum >= 1.0) {
      this.cullingThrottleAccum = 0;
      this.landmarkRegistry.updateDistanceCulling(this.camera.position);
    }

    this.scheduleNextFrame();
  };

  public dispose() {
    this.isDisposed = true;
    cancelAnimationFrame(this.frameId);
    clearTimeout(this.frameId);
    this.cancelWorker?.();

    window.removeEventListener('resize', this.handleResize);
    window.removeEventListener('keydown', this.handleKeyDown);
    window.removeEventListener('keyup', this.handleKeyUp);
    const canvas = this.renderer.domElement;
    canvas.removeEventListener('pointerdown', this.handlePointerDown);
    canvas.removeEventListener('pointermove', this.handlePointerMove);
    canvas.removeEventListener('pointerup', this.handlePointerUp);
    canvas.removeEventListener('webglcontextlost', this.handleContextLost);

    this.controls.dispose();
    this.landmarkRegistry.dispose();
    this.urbanBase.dispose();
    this.coreLandmarks.dispose();
    this.outerLandmarks.dispose();
    this.traffic.dispose();
    this.skyDomeGeo.dispose();
    this.skyDomeMat.dispose();
    this.scene.environment = null;
    this.sceneEnvRT.dispose();
    this.archTex.dispose();
    this.mats.dispose();
    this.renderer.dispose();

    if (canvas.parentElement === this.container) {
      this.container.removeChild(canvas);
    }
  }
}
