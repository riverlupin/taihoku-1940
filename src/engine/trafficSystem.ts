import * as THREE from 'three';
import type { MaterialLibrary } from './materials';
import {
  PREFECTURAL_ROUNDABOUT,
  STATION_PLAZA_CENTER,
  computeLeftHandLaneOffset,
  getEastSansendoX,
  getMainRailZ,
  getNorthSansendoZ,
} from './spatialData';
import { getMasterBusRoutesWorld } from './chengnei1938Bridge';
import { snapPointToRoadNetwork } from './roadNetwork';

export interface TrafficSystemResult {
  group: THREE.Group;
  update: (dt: number, elapsed: number) => void;
  setNightHeadlights: (intensity: number) => void;
  dispose: () => void;
}

/** Exact 1937–1939 Master JSON street vehicle & pedestrian attire proportions */
export const TRAFFIC_MIX_SPEC = {
  bicycles: 50,        // 50%
  rickshawsCarts: 25,  // 25%
  municipalBuses: 10,  // 10% across all 6 Taipei Municipal Bus routes (10, 1, 2, 3, 4, 8)
  sedansTrucks: 15,    // 15%
  pedestrians: {
    total: 220,
    japaneseKimono: 55,    // 25%
    westernStudent: 99,    // 45%
    taiwaneseTunic: 66,    // 30%
  },
  busStopDwellRangeSec: [10, 15] as const,
} as const;

/**
 * Pure deterministic kinematics for municipal buses cruising between stops and dwelling
 * 10–15 seconds at each stop along a closed or ping-pong route spline.
 */
export function computeBusRouteProgress(
  elapsedSec: number,
  phaseOffsetSec: number,
  stopCount: number,
  segmentTravelSec: number,
  dwellSec: number
): { normalizedT: number; isDwelling: boolean; activeStopIndex: number } {
  const segCount = Math.max(1, stopCount);
  const legDuration = Math.max(1, segmentTravelSec + dwellSec);
  const cycleDuration = legDuration * segCount;
  const tCycle = (((elapsedSec + phaseOffsetSec) % cycleDuration) + cycleDuration) % cycleDuration;
  const legIdx = Math.floor(tCycle / legDuration);
  const inLeg = tCycle - legIdx * legDuration;

  if (inLeg < dwellSec) {
    return {
      normalizedT: legIdx / segCount,
      isDwelling: true,
      activeStopIndex: legIdx,
    };
  }
  const moveFrac = (inLeg - dwellSec) / Math.max(0.01, segmentTravelSec);
  // Smooth ease-in-out acceleration departing and braking into each bus stop
  const smoothMove = moveFrac * moveFrac * (3 - 2 * moveFrac);
  return {
    normalizedT: ((legIdx + smoothMove) / segCount) % 1,
    isDwelling: false,
    activeStopIndex: legIdx,
  };
}

interface LinearMover {
  mesh: THREE.Object3D;
  x1: number;
  z1: number;
  x2: number;
  z2: number;
  speed: number;
  phase: number;
  laneOffset: number;
}

interface RouteBusAgent {
  mesh: THREE.Object3D;
  curve: THREE.CatmullRomCurve3;
  stopCount: number;
  segmentTravelSec: number;
  dwellSec: number;
  phaseOffsetSec: number;
  laneOffset: number;
}

interface CurvedTrainMover {
  cars: THREE.Object3D[];
  curve: THREE.CatmullRomCurve3;
  speed: number;
  phase: number;
  carSpacingT: number;
  drivingWheels: THREE.Object3D[];
  stopTs?: number[];        // Optional normalized curve stops (e.g., Taihoku Station & Wanhua Station)
  dwellSec?: number;        // Station dwell duration in seconds
  dwellTimer?: number;
  lastStopIdx?: number;
  shuttleMode?: boolean;    // Ping-pong shuttle (for Roundhouse lead track locomotive!)
  shuttleDir?: number;
}

interface PedestrianAgent {
  x1: number;
  z1: number;
  x2: number;
  z2: number;
  speed: number;
  phase: number;
  strideFreq: number;
  hasHat: boolean;
  attireGroup: 'kimono' | 'western' | 'taiwanese';
}

export function buildTrafficSystem(mats: MaterialLibrary): TrafficSystemResult {
  const group = new THREE.Group();
  group.name = 'LivingCrowd_And_LeftHandTraffic_1938';

  const geometries: THREE.BufferGeometry[] = [];
  const localMaterials: THREE.Material[] = [];
  const localTextures: THREE.Texture[] = [];
  const track = <T extends THREE.BufferGeometry>(g: T): T => {
    geometries.push(g);
    return g;
  };

  let seed = 19381025;
  const rand = () => {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    return seed / 4294967296;
  };

  const headlightMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#fff4d0'),
    emissive: new THREE.Color('#ffda82'),
    emissiveIntensity: 0.0,
    roughness: 0.2,
  });
  const sedanBlackMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#22252a'),
    roughness: 0.35,
    metalness: 0.55,
  });
  const truckOliveMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#4a5042'),
    roughness: 0.65,
    metalness: 0.18,
  });
  const steamMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#e2e5e8'),
    roughness: 0.96,
    transparent: true,
    opacity: 0.65,
  });
  const skinMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#d2b093'),
    roughness: 0.85,
  });
  const hatMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#b89f72'),
    roughness: 0.9,
  });
  const clothMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#ffffff'),
    roughness: 0.88,
  });
  const legMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#2d3036'),
    roughness: 0.9,
  });
  const woodCartMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#6b5038'),
    roughness: 0.88,
  });
  const busStopRedMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#9a332a'),
    roughness: 0.55,
    metalness: 0.2,
  });
  localMaterials.push(
    headlightMat,
    sedanBlackMat,
    truckOliveMat,
    steamMat,
    skinMat,
    hatMat,
    clothMat,
    legMat,
    woodCartMat,
    busStopRedMat
  );

  // Route plaque textures for all 6 Taipei Municipal Bus routes (10, 1, 2, 3, 4, 8)
  function createRoutePlaqueMaterial(routeNo: string): THREE.MeshStandardMaterial {
    const canvas = document.createElement('canvas');
    canvas.width = 128;
    canvas.height = 64;
    const ctx = canvas.getContext('2d');
    if (ctx) {
      ctx.fillStyle = '#1f2b26';
      ctx.fillRect(0, 0, 128, 64);
      ctx.strokeStyle = '#e6dec8';
      ctx.lineWidth = 4;
      ctx.strokeRect(4, 4, 120, 56);
      ctx.fillStyle = '#f5eedc';
      ctx.font = 'bold 34px "Noto Serif TC", sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(`市營 ${routeNo}`, 64, 34);
    }
    const tex = new THREE.CanvasTexture(canvas);
    tex.colorSpace = THREE.SRGBColorSpace;
    localTextures.push(tex);
    const mat = new THREE.MeshStandardMaterial({ map: tex, roughness: 0.5 });
    localMaterials.push(mat);
    return mat;
  }

  // Helper: Refined 1935 Round-Nose Taipei Municipal Bus (市營巴士 — Curved Roof, Rounded Bonnet, Crisp Front & Side Route Plaques)
  function createMunicipalBus(routeNo: string): THREE.Group {
    const bus = new THREE.Group();
    // Dark olive-green lower body + mid-body cream beltline trim + flared wheel fenders + front chrome bumper
    const chassis = new THREE.Mesh(track(new THREE.BoxGeometry(2.42, 1.22, 7.6)), mats.pbr.busGreen);
    chassis.position.set(0, 1.04, -0.5);
    bus.add(chassis);
    // Authentic 1935 Municipal Bus cream waist beltline stripe (matches wm_hommachi_itchome_1920s.jpg!)
    const beltStripe = new THREE.Mesh(track(new THREE.BoxGeometry(2.48, 0.14, 7.65)), mats.busCream);
    beltStripe.position.set(0, 1.62, -0.5);
    bus.add(beltStripe);
    const frontBumper = new THREE.Mesh(track(new THREE.BoxGeometry(2.38, 0.18, 0.24)), mats.railSteel);
    frontBumper.position.set(0, 0.56, 4.9);
    bus.add(frontBumper);
    // Cream upper passenger cabin + recessed continuous window band + individual window mullions!
    const cabin = new THREE.Mesh(track(new THREE.BoxGeometry(2.34, 1.18, 6.9)), mats.busCream);
    cabin.position.set(0, 2.24, -0.75);
    bus.add(cabin);
    // Period curved/rounded crown roof + 3 roof ventilator cowls
    const roofBase = new THREE.Mesh(track(new THREE.BoxGeometry(2.32, 0.2, 6.95)), mats.pbr.arcadeConcrete);
    roofBase.position.set(0, 2.9, -0.75);
    bus.add(roofBase);
    const roofCrown = new THREE.Mesh(track(new THREE.CylinderGeometry(1.06, 1.15, 6.85, 10)), mats.pbr.arcadeConcrete);
    roofCrown.rotation.x = Math.PI / 2;
    roofCrown.scale.set(1.0, 1.0, 0.28);
    roofCrown.position.set(0, 2.96, -0.75);
    bus.add(roofCrown);
    for (const vz of [-2.6, -0.6, 1.2]) {
      const vent = new THREE.Mesh(track(new THREE.CylinderGeometry(0.18, 0.22, 0.16, 8)), mats.darkIron);
      vent.position.set(0, 3.22, vz);
      bus.add(vent);
    }
    // Rounded 1930s engine nose/bonnet + curved front wheel mudguards + vertical radiator grille
    const hood = new THREE.Mesh(track(new THREE.BoxGeometry(1.66, 0.98, 1.85)), mats.pbr.busGreen);
    hood.position.set(0, 0.98, 3.85);
    bus.add(hood);
    const hoodTop = new THREE.Mesh(track(new THREE.CylinderGeometry(0.82, 0.84, 1.82, 10)), mats.pbr.busGreen);
    hoodTop.rotation.x = Math.PI / 2;
    hoodTop.scale.set(1.0, 1.0, 0.35);
    hoodTop.position.set(0, 1.46, 3.84);
    bus.add(hoodTop);
    for (const fx of [-1.05, 1.05]) {
      const fender = new THREE.Mesh(track(new THREE.CylinderGeometry(0.56, 0.56, 0.42, 10, 1, false, 0, Math.PI)), mats.darkIron);
      fender.rotation.z = Math.PI / 2;
      fender.position.set(fx, 0.56, 3.25);
      bus.add(fender);
    }
    const radiator = new THREE.Mesh(track(new THREE.BoxGeometry(1.15, 0.86, 0.14)), mats.railSteel);
    radiator.position.set(0, 1.0, 4.78);
    bus.add(radiator);
    const winSide = new THREE.Mesh(track(new THREE.BoxGeometry(2.38, 0.68, 6.2)), mats.windowWarmNight);
    winSide.position.set(0, 2.26, -0.75);
    bus.add(winSide);
    for (let mz = -3.4; mz <= 2.0; mz += 1.08) {
      const mull = new THREE.Mesh(track(new THREE.BoxGeometry(2.42, 0.72, 0.1)), mats.busCream);
      mull.position.set(0, 2.26, mz);
      bus.add(mull);
    }
    const windshield = new THREE.Mesh(track(new THREE.BoxGeometry(2.05, 0.68, 0.14)), mats.windowDay);
    windshield.position.set(0, 2.26, 2.72);
    bus.add(windshield);
    const wsCenter = new THREE.Mesh(track(new THREE.BoxGeometry(0.08, 0.72, 0.18)), mats.busCream);
    wsCenter.position.set(0, 2.26, 2.73);
    bus.add(wsCenter);

    // Crisp Front & Side destination route number plaques (市營 10, 1, 2, 3, 4, 8)
    const plaqueMat = createRoutePlaqueMaterial(routeNo);
    const frontSign = new THREE.Mesh(track(new THREE.BoxGeometry(1.36, 0.44, 0.14)), plaqueMat);
    frontSign.position.set(0, 2.78, 2.74);
    bus.add(frontSign);
    for (const sx of [-1.2, 1.2]) {
      const sideSign = new THREE.Mesh(track(new THREE.BoxGeometry(0.08, 0.42, 1.28)), plaqueMat);
      sideSign.position.set(sx, 1.38, 0.8);
      bus.add(sideSign);
    }

    const wheelGeo = track(new THREE.CylinderGeometry(0.45, 0.45, 0.36, 10));
    wheelGeo.rotateZ(Math.PI / 2);
    for (const [wx, wz] of [[-1.18, 2.8], [1.18, 2.8], [-1.18, -2.5], [1.18, -2.5]]) {
      const w = new THREE.Mesh(wheelGeo, mats.darkIron);
      w.position.set(wx, 0.45, wz);
      bus.add(w);
    }
    for (const hx of [-0.68, 0.68]) {
      const hl = new THREE.Mesh(track(new THREE.SphereGeometry(0.16, 6, 6)), headlightMat);
      hl.position.set(hx, 0.96, 4.82);
      bus.add(hl);
    }
    return bus;
  }

  // Helper: Refined 1930s Vintage Sedan / Cargo Truck (curved fenders, fastback cabin, chrome grille, timber truck bed!)
  function createVintageVehicle(isTruck: boolean): THREE.Group {
    const v = new THREE.Group();
    const mat = isTruck ? truckOliveMat : sedanBlackMat;
    const body = new THREE.Mesh(
      track(new THREE.BoxGeometry(1.76, 0.82, isTruck ? 5.2 : 4.35)),
      mat
    );
    body.position.set(0, 0.84, 0);
    v.add(body);
    // Rounded hood crown + front radiator grille & bumper
    const bonnetTop = new THREE.Mesh(track(new THREE.CylinderGeometry(0.68, 0.72, 1.65, 8)), mat);
    bonnetTop.rotation.x = Math.PI / 2;
    bonnetTop.scale.set(1.0, 1.0, 0.35);
    bonnetTop.position.set(0, 1.24, isTruck ? 1.75 : 1.32);
    v.add(bonnetTop);
    const grille = new THREE.Mesh(track(new THREE.BoxGeometry(0.95, 0.68, 0.12)), mats.railSteel);
    grille.position.set(0, 0.86, isTruck ? 2.62 : 2.2);
    v.add(grille);
    const bumper = new THREE.Mesh(track(new THREE.BoxGeometry(1.88, 0.14, 0.16)), mats.railSteel);
    bumper.position.set(0, 0.48, isTruck ? 2.68 : 2.28);
    v.add(bumper);
    // Passenger cab w/ recessed glass & curved roof crown
    const cab = new THREE.Mesh(
      track(new THREE.BoxGeometry(1.62, 0.8, isTruck ? 1.72 : 2.15)),
      mat
    );
    cab.position.set(0, 1.56, isTruck ? 0.88 : -0.35);
    v.add(cab);
    const cabRoof = new THREE.Mesh(
      track(new THREE.CylinderGeometry(0.76, 0.82, isTruck ? 1.72 : 2.15, 8)),
      mat
    );
    cabRoof.rotation.x = Math.PI / 2;
    cabRoof.scale.set(1.0, 1.0, 0.28);
    cabRoof.position.set(0, 1.96, isTruck ? 0.88 : -0.35);
    v.add(cabRoof);
    const cabWin = new THREE.Mesh(
      track(new THREE.BoxGeometry(1.66, 0.48, isTruck ? 1.25 : 1.68)),
      mats.windowDay
    );
    cabWin.position.set(0, 1.58, isTruck ? 0.88 : -0.35);
    v.add(cabWin);
    if (isTruck) {
      const bed = new THREE.Mesh(track(new THREE.BoxGeometry(1.94, 1.12, 2.85)), woodCartMat);
      bed.position.set(0, 1.56, -1.22);
      v.add(bed);
    } else {
      // Rear spare tire mounted on sedan tail
      const spare = new THREE.Mesh(track(new THREE.CylinderGeometry(0.32, 0.32, 0.16, 10)), mats.darkIron);
      spare.rotation.x = Math.PI / 2;
      spare.position.set(0, 0.96, -2.24);
      v.add(spare);
    }
    // Curved wheel arches & tires
    const wGeo = track(new THREE.CylinderGeometry(0.37, 0.37, 0.25, 10));
    wGeo.rotateZ(Math.PI / 2);
    const hubGeo = track(new THREE.CylinderGeometry(0.18, 0.18, 0.28, 8));
    hubGeo.rotateZ(Math.PI / 2);
    for (const [wx, wz] of [[-0.9, 1.38], [0.9, 1.38], [-0.9, -1.38], [0.9, -1.38]]) {
      const w = new THREE.Mesh(wGeo, mats.darkIron);
      w.position.set(wx, 0.37, wz);
      v.add(w);
      const hub = new THREE.Mesh(hubGeo, mats.railSteel);
      hub.position.set(wx, 0.37, wz);
      v.add(hub);
    }
    for (const hx of [-0.58, 0.58]) {
      const hl = new THREE.Mesh(track(new THREE.SphereGeometry(0.12, 6, 6)), headlightMat);
      hl.position.set(hx, 0.88, isTruck ? 2.62 : 2.2);
      v.add(hl);
    }
    return v;
  }

  // Helper: Refined 1940 Rickshaw (人力車 — Curved Folding Black Canvas Hood, Thin Spoked Wheels, Curved Seat & Puller!) or Handcart
  function createRickshawOrCart(isHandcart: boolean): THREE.Group {
    const g = new THREE.Group();
    if (isHandcart) {
      // Wooden two-wheel handcart w/ slatted side rails
      const deck = new THREE.Mesh(track(new THREE.BoxGeometry(1.12, 0.16, 1.88)), woodCartMat);
      deck.position.set(0, 0.58, -0.35);
      g.add(deck);
      for (const sx of [-0.52, 0.52]) {
        const rail = new THREE.Mesh(track(new THREE.BoxGeometry(0.08, 0.48, 1.82)), woodCartMat);
        rail.position.set(sx, 0.88, -0.35);
        g.add(rail);
      }
      const cargo = new THREE.Mesh(track(new THREE.BoxGeometry(0.88, 0.45, 1.25)), hatMat);
      cargo.position.set(0, 0.86, -0.45);
      g.add(cargo);
    } else {
      // Authentic 1940 Taihoku Rickshaw carriage: footwell + curved seat + folding arched black canvas hood!
      const carriage = new THREE.Mesh(track(new THREE.BoxGeometry(0.96, 0.58, 1.12)), mats.darkIron);
      carriage.position.set(0, 0.78, -0.32);
      g.add(carriage);
      const footRest = new THREE.Mesh(track(new THREE.BoxGeometry(0.86, 0.12, 0.52)), mats.darkIron);
      footRest.position.set(0, 0.48, 0.36);
      g.add(footRest);
      // Curved folding canvas hood (quarter-cylinder arch — replaces old wooden box!)
      const hoodArch = new THREE.Mesh(
        track(new THREE.CylinderGeometry(0.62, 0.62, 1.04, 10, 1, false, -Math.PI * 0.15, Math.PI * 0.78)),
        mats.darkIron
      );
      hoodArch.rotation.z = Math.PI / 2;
      hoodArch.position.set(0, 1.28, -0.52);
      g.add(hoodArch);
      // Curved rear fender mudguards
      for (const fx of [-0.56, 0.56]) {
        const mud = new THREE.Mesh(track(new THREE.TorusGeometry(0.56, 0.04, 5, 10, Math.PI * 0.65)), mats.darkIron);
        mud.rotation.y = Math.PI / 2;
        mud.rotation.z = Math.PI * 0.18;
        mud.position.set(fx, 0.54, -0.35);
        g.add(mud);
      }
    }
    // Thin large spoked rickshaw wheels (spokes + tire rim + axle)
    const wheelGeo = track(new THREE.TorusGeometry(0.52, 0.036, 6, 14));
    wheelGeo.rotateY(Math.PI / 2);
    const spokeGeo = track(new THREE.BoxGeometry(0.025, 0.98, 0.025));
    for (const wx of [-0.62, 0.62]) {
      const w = new THREE.Mesh(wheelGeo, mats.darkIron);
      w.position.set(wx, 0.54, -0.35);
      g.add(w);
      for (let sp = 0; sp < 3; sp++) {
        const s = new THREE.Mesh(spokeGeo, mats.railSteel);
        s.position.set(wx, 0.54, -0.35);
        s.rotation.x = (sp / 3) * Math.PI;
        g.add(s);
      }
    }
    for (const sx of [-0.36, 0.36]) {
      const shaft = new THREE.Mesh(track(new THREE.CylinderGeometry(0.028, 0.035, 1.65, 6)), woodCartMat);
      shaft.rotation.x = Math.PI / 2;
      shaft.position.set(sx, 0.86, 0.88);
      g.add(shaft);
    }
    const puller = new THREE.Mesh(track(new THREE.CylinderGeometry(0.17, 0.21, 1.24, 6)), legMat);
    puller.position.set(0, 0.72, 1.42);
    g.add(puller);
    const pHead = new THREE.Mesh(track(new THREE.SphereGeometry(0.13, 6, 6)), skinMat);
    pHead.position.set(0, 1.48, 1.42);
    g.add(pHead);
    const pHat = new THREE.Mesh(track(new THREE.ConeGeometry(0.38, 0.15, 8)), hatMat);
    pHat.position.set(0, 1.62, 1.42);
    g.add(pHat);
    return g;
  }

  // Helper: Authentic 1940 Taiwan Railway Steam Locomotive (C55 / D51) + 葡萄色2號 Passenger Coaches + Rotating Drivers
  const steamPuffs: Array<{ mesh: THREE.Mesh; baseOffset: THREE.Vector3; phase: number }> = [];
  const straightTrainWheels: THREE.Object3D[] = [];
  const coachMaroonMat = new THREE.MeshStandardMaterial({
    color: 0x3d2a24, // Pre-war 葡萄色2號 (dark maroon-brown, NOT post-war TRA blue)
    roughness: 0.52,
    metalness: 0.14,
  });
  localMaterials.push(coachMaroonMat);
  const rodCrimsonMat = new THREE.MeshStandardMaterial({
    color: 0x8a2622, // Fluted crimson connecting rod paint
    roughness: 0.35,
    metalness: 0.55,
  });
  localMaterials.push(rodCrimsonMat);
  const brassGoldMat = new THREE.MeshStandardMaterial({
    color: 0xc7a24a, // Cast brass boiler bands, number plates & class stripe
    roughness: 0.32,
    metalness: 0.85,
  });
  localMaterials.push(brassGoldMat);

  const buildDetailed1940Loco = (
    wheelBucket: THREE.Object3D[],
    isD51 = false,
    includeTender = true
  ): THREE.Group => {
    const loco = new THREE.Group();
    // Cylindrical black boiler (facing +Z) + brass boiler bands
    const boiler = new THREE.Mesh(track(new THREE.CylinderGeometry(0.84, 0.84, 8.2, 12)), mats.darkIron);
    boiler.rotation.x = Math.PI / 2;
    boiler.position.set(0, 2.35, 1.4);
    loco.add(boiler);
    for (const bz of [-1.2, 0.8, 2.8, 4.4]) {
      const band = new THREE.Mesh(track(new THREE.CylinderGeometry(0.87, 0.87, 0.12, 12)), brassGoldMat);
      band.rotation.x = Math.PI / 2;
      band.position.set(0, 2.35, bz);
      loco.add(band);
    }
    // Smokestack + top dome (or D51 continuous slug dome) + glowing warm brass headlamp
    const stack = new THREE.Mesh(track(new THREE.CylinderGeometry(0.25, 0.23, 1.15, 8)), mats.darkIron);
    stack.position.set(0, 3.4, 4.65);
    loco.add(stack);
    const dome = new THREE.Mesh(track(new THREE.CylinderGeometry(0.42, 0.46, 0.85, 10)), mats.darkIron);
    dome.position.set(0, 3.32, isD51 ? 2.1 : 1.7);
    loco.add(dome);
    if (isD51) {
      const slug = new THREE.Mesh(track(new THREE.BoxGeometry(0.88, 0.68, 2.8)), mats.darkIron);
      slug.position.set(0, 3.26, 2.85);
      loco.add(slug);
    }
    const headlamp = new THREE.Mesh(track(new THREE.CylinderGeometry(0.22, 0.22, 0.38, 8)), mats.windowWarmNight);
    headlamp.rotation.x = Math.PI / 2;
    headlamp.position.set(0, 3.24, 5.65);
    loco.add(headlamp);
    // Rectangular smoke deflectors (除煙板) with white edge trim
    for (const sx of [-1.14, 1.14]) {
      const defl = new THREE.Mesh(track(new THREE.BoxGeometry(0.08, 1.62, 2.2)), mats.darkIron);
      defl.position.set(sx, 2.38, 4.35);
      loco.add(defl);
      const trim = new THREE.Mesh(track(new THREE.BoxGeometry(0.1, 0.09, 2.24)), mats.pbr.whiteStoneBand);
      trim.position.set(sx, 3.2, 4.35);
      loco.add(trim);
    }
    // Underframe + front cowcatcher + enclosed steel cab + brass number plates
    const frame = new THREE.Mesh(track(new THREE.BoxGeometry(2.2, 0.56, 10.6)), mats.darkIron);
    frame.position.set(0, 1.25, 0.4);
    loco.add(frame);
    const cow = new THREE.Mesh(track(new THREE.BoxGeometry(2.3, 0.72, 0.95)), mats.darkIron);
    cow.position.set(0, 0.82, 5.95);
    loco.add(cow);
    const cab = new THREE.Mesh(track(new THREE.BoxGeometry(2.58, 2.52, 2.75)), mats.darkIron);
    cab.position.set(0, 2.55, -3.55);
    loco.add(cab);
    const cabWin = new THREE.Mesh(track(new THREE.BoxGeometry(2.64, 0.85, 1.55)), mats.windowWarmNight);
    cabWin.position.set(0, 2.88, -3.55);
    loco.add(cabWin);
    const cabRoof = new THREE.Mesh(track(new THREE.BoxGeometry(2.76, 0.28, 3.05)), mats.darkIron);
    cabRoof.position.set(0, 3.88, -3.55);
    loco.add(cabRoof);
    const plate = new THREE.Mesh(track(new THREE.BoxGeometry(2.64, 0.24, 0.78)), brassGoldMat);
    plate.position.set(0, 2.1, -3.55);
    loco.add(plate);

    // Spoked Driving Wheels (1.75 m C55 / 1.40 m D51) + Crimson-Fluted Side Connecting Rods
    const wheelR = isD51 ? 0.68 : 0.85;
    const wheelGeo = track(new THREE.CylinderGeometry(wheelR, wheelR, 0.16, 12));
    wheelGeo.rotateZ(Math.PI / 2);
    const wheelZs = isD51 ? [-0.6, 1.0, 2.6, 4.15] : [-0.2, 1.75, 3.65];
    for (const wz of wheelZs) {
      const axle = new THREE.Group();
      axle.position.set(0, wheelR + 0.14, wz);
      for (const wx of [-0.62, 0.62]) {
        const w = new THREE.Mesh(wheelGeo, mats.railSteel);
        w.position.x = wx;
        axle.add(w);
      }
      loco.add(axle);
      wheelBucket.push(axle);
    }
    for (const wx of [-0.74, 0.74]) {
      const rod = new THREE.Mesh(track(new THREE.BoxGeometry(0.08, 0.15, 4.35)), rodCrimsonMat);
      rod.position.set(wx, wheelR + 0.14, 1.72);
      loco.add(rod);
    }
    if (includeTender) {
      const tender = new THREE.Mesh(track(new THREE.BoxGeometry(2.45, 2.05, 5.4)), mats.darkIron);
      tender.position.set(0, 1.98, -7.7);
      loco.add(tender);
      const coal = new THREE.Mesh(track(new THREE.BoxGeometry(2.05, 0.55, 4.2)), mats.pbr.asphalt1940);
      coal.position.set(0, 3.15, -7.5);
      loco.add(coal);
    }
    for (let p = 0; p < 4; p++) {
      const puff = new THREE.Mesh(track(new THREE.DodecahedronGeometry(0.82, 1)), steamMat);
      puff.position.set(0, 4.1, 4.65);
      loco.add(puff);
      steamPuffs.push({ mesh: puff, baseOffset: new THREE.Vector3(0, 4.1, 4.65), phase: p * 0.25 });
    }
    return loco;
  };

  const build1938Coach = (lengthM = 14.8): THREE.Group => {
    const coach = new THREE.Group();
    const body = new THREE.Mesh(track(new THREE.BoxGeometry(2.62, 2.45, lengthM)), coachMaroonMat);
    body.position.y = 2.05;
    coach.add(body);
    // Gold/cream waist stripe + recessed warm multi-window ribbon + arched dark roof + torpedo roof vents
    const stripe = new THREE.Mesh(track(new THREE.BoxGeometry(2.67, 0.12, lengthM - 0.8)), brassGoldMat);
    stripe.position.y = 1.62;
    coach.add(stripe);
    const winRibbon = new THREE.Mesh(track(new THREE.BoxGeometry(2.68, 0.82, lengthM - 2.2)), mats.windowWarmNight);
    winRibbon.position.y = 2.38;
    coach.add(winRibbon);
    // Window mullions separating vertical sash panes
    for (let mz = -(lengthM * 0.5 - 1.4); mz <= lengthM * 0.5 - 1.4; mz += 1.35) {
      const mull = new THREE.Mesh(track(new THREE.BoxGeometry(2.71, 0.88, 0.16)), coachMaroonMat);
      mull.position.set(0, 2.38, mz);
      coach.add(mull);
    }
    const roof = new THREE.Mesh(track(new THREE.BoxGeometry(2.74, 0.38, lengthM + 0.3)), mats.pbr.mansardSlate);
    roof.position.y = 3.44;
    coach.add(roof);
    const clerestory = new THREE.Mesh(track(new THREE.BoxGeometry(1.45, 0.26, lengthM - 1.8)), mats.darkIron);
    clerestory.position.y = 3.72;
    coach.add(clerestory);
    // Twin 2-axle bogies + dark underframe
    const under = new THREE.Mesh(track(new THREE.BoxGeometry(2.3, 0.48, lengthM - 0.6)), mats.darkIron);
    under.position.y = 0.72;
    coach.add(under);
    return coach;
  };

  function createSteamTrain(coachCount: number, isD51 = false): THREE.Group {
    const train = new THREE.Group();
    const loco = buildDetailed1940Loco(straightTrainWheels, isD51, true);
    train.add(loco);
    for (let c = 0; c < coachCount; c++) {
      const coach = build1938Coach(13.8);
      coach.position.set(0, 0, -17.8 - c * 14.8);
      train.add(coach);
    }
    return train;
  }

  // =========================================================================
  // 1. 10 TAIPEI MUNICIPAL BUSES (10% MIX) OPERATING ALL 6 MASTER JSON ROUTES WITH 10–15s STOP DWELL!
  // =========================================================================
  const masterBusRoutes = getMasterBusRoutesWorld();
  const routeBuses: RouteBusAgent[] = [];
  const busStopPositions = new Map<string, [number, number]>();

  // Assign 2 buses to the 4 busiest core routes (10, 1, 2, 3) and 1 bus each to routes 4 & 8 => 10 buses total
  const busesPerRoute: Record<string, number> = {
    '10': 2,
    '1': 2,
    '2': 2,
    '3': 2,
    '4': 1,
    '8': 1,
  };

  masterBusRoutes.forEach((route, rIdx) => {
    const pts = route.worldWaypoints.map((wp) => {
      // Snap route waypoints strictly onto canonical road centerlines (eliminates 27–274m off-road drift!)
      const clampedX = THREE.MathUtils.clamp(wp.x, -760, 740);
      const clampedZ = THREE.MathUtils.clamp(wp.z, -240, 890);
      const snapped = snapPointToRoadNetwork(clampedX, clampedZ);
      if (!busStopPositions.has(wp.stop)) {
        busStopPositions.set(wp.stop, [snapped.curbX, snapped.curbZ]);
      }
      return new THREE.Vector3(snapped.x, 0, snapped.z);
    });

    // Ensure at least 3 distinct points for a closed smooth loop; for non-circular routes, append return leg
    const isCircular = route.route_no === '10';
    const loopPts = isCircular
      ? pts.slice(0, Math.max(3, pts.length - 1))
      : [...pts, ...pts.slice(1, -1).reverse()];
    if (loopPts.length < 3) {
      loopPts.push(new THREE.Vector3(pts[0].x + 25, 0, pts[0].z + 25));
    }
    const curve = new THREE.CatmullRomCurve3(loopPts, true, 'catmullrom', 0.25);
    const totalLen = Math.max(120, curve.getLength());
    const stopCount = loopPts.length;
    const avgBusSpeedMps = 10.5; // ~38 km/h urban cruising speed
    const segmentTravelSec = Math.max(12, totalLen / stopCount / avgBusSpeedMps);
    // Strict 10–15 second dwell pause at every municipal bus stop!
    const dwellSec = 10 + (rIdx % 6);
    const count = busesPerRoute[route.route_no] ?? 1;

    for (let b = 0; b < count; b++) {
      const mesh = createMunicipalBus(route.route_no);
      group.add(mesh);
      const cycleSec = stopCount * (segmentTravelSec + dwellSec);
      routeBuses.push({
        mesh,
        curve,
        stopCount,
        segmentTravelSec,
        dwellSec,
        phaseOffsetSec: (b / count) * cycleSec + rIdx * 11.3,
        laneOffset: 4.6,
      });
    }
  });

  // Period 1930s Municipal Bus Stop Signs (市營巴士站牌) placed cleanly on road curb edges!
  const stopPoleGeo = track(new THREE.CylinderGeometry(0.06, 0.08, 2.8, 6));
  const stopDiscGeo = track(new THREE.CylinderGeometry(0.32, 0.32, 0.08, 12));
  stopDiscGeo.rotateX(Math.PI / 2);
  for (const [, [sx, sz]] of busStopPositions) {
    const sg = new THREE.Group();
    sg.position.set(sx, 0, sz);
    const pole = new THREE.Mesh(stopPoleGeo, mats.darkIron);
    pole.position.y = 1.4;
    sg.add(pole);
    const disc = new THREE.Mesh(stopDiscGeo, busStopRedMat);
    disc.position.y = 2.65;
    sg.add(disc);
    sg.matrixAutoUpdate = false;
    sg.updateMatrix();
    group.add(sg);
  }

  // =========================================================================
  // 2. 15 MOTORIZED 1930s SEDANS & CARGO TRUCKS (15% MIX — 9 SEDANS + 6 TRUCKS)
  // =========================================================================
  const movers: LinearMover[] = [];
  const motorSpecs: Array<{
    kind: 'sedan' | 'truck';
    x1: number;
    z1: number;
    x2: number;
    z2: number;
    speed: number;
    phase: number;
    lane: number;
  }> = [
    // Oblique North San-sen-dō (忠孝西路 — Left-Hand Traffic)
    { kind: 'sedan', x1: -540, z1: getNorthSansendoZ(-540), x2: 660, z2: getNorthSansendoZ(660), speed: 14.5, phase: 0.14, lane: 4.2 },
    { kind: 'sedan', x1: 660, z1: getNorthSansendoZ(660), x2: -540, z2: getNorthSansendoZ(-540), speed: 14.0, phase: 0.48, lane: 4.2 },
    { kind: 'sedan', x1: -520, z1: getNorthSansendoZ(-520), x2: 640, z2: getNorthSansendoZ(640), speed: 13.8, phase: 0.76, lane: 4.2 },
    { kind: 'truck', x1: -520, z1: getNorthSansendoZ(-520), x2: 680, z2: getNorthSansendoZ(680), speed: 10.2, phase: 0.32, lane: 13.8 },
    { kind: 'truck', x1: 680, z1: getNorthSansendoZ(680), x2: -520, z2: getNorthSansendoZ(-520), speed: 9.8, phase: 0.85, lane: 13.8 },
    // Piecewise East San-sen-dō (中山南路 South segment & 中山北路一段 North segment respecting the 221 roundabout!)
    { kind: 'sedan', x1: getEastSansendoX(820), z1: 820, x2: getEastSansendoX(255), z2: 255, speed: 14.2, phase: 0.25, lane: 4.2 },
    { kind: 'sedan', x1: getEastSansendoX(255), z1: 255, x2: getEastSansendoX(820), z2: 820, speed: 13.6, phase: 0.68, lane: 4.2 },
    { kind: 'truck', x1: getEastSansendoX(185), z1: 185, x2: getEastSansendoX(-520), z2: -520, speed: 10.5, phase: 0.52, lane: 13.8 },
    // 表町通 (Guanqian Rd)
    { kind: 'sedan', x1: -198, z1: getNorthSansendoZ(-198) + 12, x2: -202, z2: 492, speed: 11.4, phase: 0.22, lane: 4.0 },
    { kind: 'sedan', x1: -202, z1: 492, x2: -198, z2: getNorthSansendoZ(-198) + 12, speed: 11.0, phase: 0.72, lane: 4.0 },
    // 本町通 (Chongqing S. Rd) & 榮町通 (Sakaemachi)
    { kind: 'truck', x1: -376, z1: getNorthSansendoZ(-376) + 15, x2: -386, z2: 820, speed: 9.6, phase: 0.18, lane: 4.0 },
    { kind: 'sedan', x1: -386, z1: 820, x2: -376, z2: getNorthSansendoZ(-376) + 15, speed: 12.2, phase: 0.64, lane: 4.0 },
    { kind: 'sedan', x1: -720, z1: 608, x2: -230, z2: 612, speed: 10.6, phase: 0.4, lane: 4.0 },
    { kind: 'truck', x1: -230, z1: 612, x2: -720, z2: 608, speed: 9.2, phase: 0.82, lane: 4.0 },
    { kind: 'truck', x1: -480, z1: -134, x2: -56, z2: -130, speed: 9.4, phase: 0.35, lane: 3.8 },
  ];

  for (const ms of motorSpecs) {
    const mesh = createVintageVehicle(ms.kind === 'truck');
    group.add(mesh);
    movers.push({
      mesh,
      x1: ms.x1,
      z1: ms.z1,
      x2: ms.x2,
      z2: ms.z2,
      speed: ms.speed,
      phase: ms.phase,
      laneOffset: ms.lane,
    });
  }

  // =========================================================================
  // 3. 25 ANIMATED RICKSHAWS & WOODEN HANDCARTS (25% MIX — 15 RICKSHAWS + 10 HANDCARTS)
  // =========================================================================
  const cartRoutes: Array<[number, number, number, number, number, boolean]> = [
    [-520, getNorthSansendoZ(-520), 250, getNorthSansendoZ(250), 14.2, false],
    [250, getNorthSansendoZ(250), -520, getNorthSansendoZ(-520), 14.2, true],
    [-460, getNorthSansendoZ(-460), 540, getNorthSansendoZ(540), 14.2, true],
    [540, getNorthSansendoZ(540), -460, getNorthSansendoZ(-460), 14.2, false],
    [-198, 108, -202, 488, 5.8, false],
    [-202, 488, -198, 108, 5.8, true],
    [-198, 140, -202, 470, 5.8, false],
    [-376, 82, -384, 760, 5.8, false],
    [-384, 760, -376, 82, 5.8, true],
    [-376, 160, -384, 720, 5.8, false],
    [-535, 65, -546, 740, 5.2, false],
    [-546, 740, -535, 65, 5.2, true],
    [-700, 608, -230, 612, 5.6, false],
    [-230, 612, -700, 608, 5.6, true],
    [-660, 608, -260, 612, 5.6, false],
    [-680, 494, 180, 502, 5.6, false],
    [180, 502, -680, 494, 5.6, true],
    [-580, 204, 210, 222, 4.4, true],
    [210, 222, -580, 204, 4.4, false],
    [getEastSansendoX(760), 760, getEastSansendoX(255), 255, 14.2, false],
    [getEastSansendoX(185), 185, getEastSansendoX(-460), -460, 14.2, true],
    [STATION_PLAZA_CENTER.x - 75, 58, STATION_PLAZA_CENTER.x + 75, 76, 2.5, false],
    [STATION_PLAZA_CENTER.x + 75, 76, STATION_PLAZA_CENTER.x - 75, 58, 2.5, false],
    [-440, -134, -56, -130, 4.4, true],
    [-384, 858, 160, 860, 5.8, false],
  ];
  cartRoutes.forEach(([x1, z1, x2, z2, lane, isHandcart], idx) => {
    const mesh = createRickshawOrCart(isHandcart);
    group.add(mesh);
    movers.push({
      mesh,
      x1,
      z1,
      x2,
      z2,
      speed: isHandcart ? 2.6 + (idx % 3) * 0.4 : 3.6 + (idx % 3) * 0.5,
      phase: (idx * 0.13) % 1,
      laneOffset: lane,
    });
  });

  // =========================================================================
  // 3B. STATION FRONT PLAZA RICKSHAW WAITING RANK (臺北驛前人力車排班區) & WAITING BUS COMMUTERS!
  // Relocated in lockstep with STATION_PLAZA_CENTER (-188, 56)!
  // =========================================================================
  const stX = STATION_PLAZA_CENTER.x;
  const stZ = STATION_PLAZA_CENTER.z;
  // 8 parked rickshaws lined neatly along the Station porte-cochère curb facing south toward arriving passengers
  for (let r = 0; r < 8; r++) {
    const rx = stX + (r < 4 ? -32 + r * 4.2 : 16 + (r - 4) * 4.2);
    const parked = createRickshawOrCart(false);
    parked.position.set(rx, 0, stZ - 32.0);
    parked.rotation.y = 0.08 * (r % 2 === 0 ? 1 : -1);
    parked.matrixAutoUpdate = false;
    parked.updateMatrix();
    group.add(parked);
  }
  // 28 waiting passengers clustered at the Station Front Plaza Bus Terminal Shelters
  const waiterTorsoGeo = track(new THREE.CylinderGeometry(0.18, 0.24, 0.84, 6));
  const waiterHeadGeo = track(new THREE.SphereGeometry(0.14, 6, 6));
  const waiterSpots: Array<[number, number, number]> = [];
  for (let i = 0; i < 14; i++) {
    waiterSpots.push([stX - 54 + i * 1.35 + (i % 2) * 0.3, stZ - 14.0 + (i % 3) * 0.7, i]);
    waiterSpots.push([stX + 35 + i * 1.35 + (i % 2) * 0.3, stZ - 14.0 + (i % 3) * 0.7, i + 14]);
  }
  for (const [wx, wz, idx] of waiterSpots) {
    const wt = new THREE.Mesh(waiterTorsoGeo, idx % 3 === 0 ? mats.pbr.busGreen : legMat);
    wt.position.set(wx, 1.0, wz);
    wt.matrixAutoUpdate = false;
    wt.updateMatrix();
    group.add(wt);
    const wh = new THREE.Mesh(waiterHeadGeo, skinMat);
    wh.position.set(wx, 1.56, wz);
    wh.matrixAutoUpdate = false;
    wh.updateMatrix();
    group.add(wh);
  }

  // =========================================================================
  // 4. BUSY 1938 MULTI-DIRECTION STEAM TRAINS (East–West Main Line, North/South Tamsui Line, & South Zhonghua Rd Main Line!)
  // =========================================================================
  // A. Eastbound & Westbound Main Line Express + Kabayama Freight Train (strictly on tilted getMainRailZ tracks!)
  const train1 = createSteamTrain(4);
  group.add(train1);
  movers.push({ mesh: train1, x1: -500, z1: getMainRailZ(-500) + 22.5, x2: 820, z2: getMainRailZ(820) + 22.5, speed: 17.5, phase: 0.22, laneOffset: 0 });

  const train2 = createSteamTrain(4);
  group.add(train2);
  movers.push({ mesh: train2, x1: 820, z1: getMainRailZ(820) + 7.5, x2: -500, z2: getMainRailZ(-500) + 7.5, speed: 16.0, phase: 0.64, laneOffset: 0 });

  const trainFreight = createSteamTrain(5);
  group.add(trainFreight);
  movers.push({ mesh: trainFreight, x1: -480, z1: getMainRailZ(-480) - 22.5, x2: 820, z2: getMainRailZ(820) - 22.5, speed: 12.2, phase: 0.45, laneOffset: 0 });

  // Helper to create multi-car curved 1940 steam train movers along any spline track!
  function buildCurvedSteamTrain(
    curve: THREE.CatmullRomCurve3,
    coachCount: number,
    speed: number,
    phase: number,
    carSpacingT: number,
    opts: { isD51?: boolean; stopTs?: number[]; dwellSec?: number; shuttleMode?: boolean } = {}
  ): CurvedTrainMover {
    const cars: THREE.Object3D[] = [];
    const drivingWheels: THREE.Object3D[] = [];
    const loco = buildDetailed1940Loco(drivingWheels, Boolean(opts.isD51), true);
    group.add(loco);
    cars.push(loco);
    for (let c = 0; c < coachCount; c++) {
      const car = build1938Coach(13.6);
      group.add(car);
      cars.push(car);
    }
    return {
      cars,
      curve,
      speed,
      phase,
      carSpacingT,
      drivingWheels,
      stopTs: opts.stopTs,
      dwellSec: opts.dwellSec ?? 0,
      dwellTimer: 0,
      lastStopIdx: -1,
      shuttleMode: opts.shuttleMode ?? false,
      shuttleDir: 1,
    };
  }

  const curvedTrains: CurvedTrainMover[] = [];

  // B. TAMSUI LINE (淡水線 — Exact 1945 US Army Map curve wrapping Tobacco Factory (62,-162) up to Onaricho x=277..290!)
  const tamsuiNorthPts = [
    new THREE.Vector3(-140, 0.2, getMainRailZ(-140) - 22.5),
    new THREE.Vector3(-48, 0.2, getMainRailZ(-48) - 22.5),
    new THREE.Vector3(137, 0.2, -101),
    new THREE.Vector3(231, 0.2, -199),
    new THREE.Vector3(264, 0.2, -335),
    new THREE.Vector3(277, 0.2, -573),
    new THREE.Vector3(286, 0.2, -872),
    new THREE.Vector3(290, 0.2, -965),
  ];
  const tamsuiNorthCurve = new THREE.CatmullRomCurve3(tamsuiNorthPts);
  const tamsuiSouthCurve = new THREE.CatmullRomCurve3([...tamsuiNorthPts].reverse().map((v) => new THREE.Vector3(v.x - 4.4, v.y, v.z - 2.2)));
  curvedTrains.push(buildCurvedSteamTrain(tamsuiNorthCurve, 3, 0.017, 0.14, 0.0145));
  curvedTrains.push(buildCurvedSteamTrain(tamsuiSouthCurve, 3, 0.016, 0.62, 0.0145));

  // C. WEST MAIN LINE SOUTHBOUND & NORTHBOUND DOWN ZHONGHUA RD TO WANHUA STATION (縱貫線臺北驛 → 北門平交道 → 中華路 → 萬華車站!)
  // Locked 100% onto exact twin steel rails from urbanBase.ts (0 derailment!) with real station dwells at Taihoku & Wanhua!
  const zhonghuaSouthPts = [
    new THREE.Vector3(160, 0.18, getMainRailZ(160) + 22.5),
    new THREE.Vector3(-180, 0.18, getMainRailZ(-180) + 22.5), // Taihoku Station Platform
    new THREE.Vector3(-535, 0.18, getMainRailZ(-535) + 22.5),
    new THREE.Vector3(-636, 0.18, -24),                       // North Gate Grade Crossing (北門平交道)
    new THREE.Vector3(-698, 0.18, 48),
    new THREE.Vector3(-730, 0.18, 175),
    new THREE.Vector3(-758, 0.18, 380),                       // Ximen Grade Crossing (西門平交道)
    new THREE.Vector3(-784, 0.18, 620),
    new THREE.Vector3(-810, 0.18, 860),
    new THREE.Vector3(-828, 0.18, 1040),
    new THREE.Vector3(-842, 0.18, 1175),                      // Wanhua Station Platform (萬華驛!)
  ];
  const zhonghuaNorthPts = [
    new THREE.Vector3(-851, 0.18, 1175),                      // Depart Wanhua Station Northbound
    new THREE.Vector3(-837, 0.18, 1040),
    new THREE.Vector3(-819, 0.18, 860),
    new THREE.Vector3(-793, 0.18, 620),
    new THREE.Vector3(-767, 0.18, 380),
    new THREE.Vector3(-739, 0.18, 175),
    new THREE.Vector3(-707, 0.18, 42),
    new THREE.Vector3(-646, 0.18, -32),
    new THREE.Vector3(-535, 0.18, getMainRailZ(-535) + 15.0),
    new THREE.Vector3(-180, 0.18, getMainRailZ(-180) + 15.0), // Arrive Taihoku Station Platform
    new THREE.Vector3(160, 0.18, getMainRailZ(160) + 15.0),
  ];
  const zhonghuaSouthCurve = new THREE.CatmullRomCurve3(zhonghuaSouthPts);
  const zhonghuaNorthCurve = new THREE.CatmullRomCurve3(zhonghuaNorthPts);
  // C55 Express Southbound (Taihoku -> Wanhua) & Northbound (Wanhua -> Taihoku), dwelling 5.5s at Taihoku & Wanhua!
  curvedTrains.push(
    buildCurvedSteamTrain(zhonghuaSouthCurve, 4, 0.0135, 0.24, 0.0095, {
      isD51: false,
      stopTs: [0.17, 0.93],
      dwellSec: 5.5,
    })
  );
  curvedTrains.push(
    buildCurvedSteamTrain(zhonghuaNorthCurve, 4, 0.013, 0.66, 0.0095, {
      isD51: false,
      stopTs: [0.06, 0.82],
      dwellSec: 5.5,
    })
  );

  // D. LIVE ROUNDHOUSE DISPATCH STEAM LOCOMOTIVE (D51/800) shuttling between Roundhouse Turntable Lead & Mainline Yard!
  const roundhouseLeadCurve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(134, 0.18, 57),
    new THREE.Vector3(118, 0.18, 24),
    new THREE.Vector3(88, 0.18, -8),
    new THREE.Vector3(42, 0.18, getMainRailZ(42) + 22.5),
    new THREE.Vector3(-40, 0.18, getMainRailZ(-40) + 22.5),
  ]);
  curvedTrains.push(
    buildCurvedSteamTrain(roundhouseLeadCurve, 0, 0.032, 0.15, 0.01, {
      isD51: true,
      shuttleMode: true,
      dwellSec: 4.0,
    })
  );

  // =========================================================================
  // 5. 50 ANIMATED BICYCLES (50% MIX) IN LEFT-HAND OUTER LANES!
  // =========================================================================
  interface BikeAgent {
    x1: number;
    z1: number;
    x2: number;
    z2: number;
    speed: number;
    phase: number;
    lane: number;
  }
  const bikeAgents: BikeAgent[] = [];
  const bikeCorridors: Array<[number, number, number, number, number]> = [
    [-530, getNorthSansendoZ(-530), 620, getNorthSansendoZ(620), 15.2],
    [620, getNorthSansendoZ(620), -530, getNorthSansendoZ(-530), 15.2],
    [getEastSansendoX(820), 820, getEastSansendoX(255), 255, 15.2],
    [getEastSansendoX(185), 185, getEastSansendoX(-520), -520, 15.2],
    [-198, 95, -202, 490, 6.8],
    [-202, 490, -198, 95, 6.8],
    [-376, 80, -384, 780, 6.8],
    [-384, 780, -376, 80, 6.8],
    [-720, 608, -220, 612, 6.8],
    [-220, 612, -720, 608, 6.8],
    [-640, 496, 180, 502, 6.4],
    [-540, 60, -548, 720, 6.2],
  ];
  for (let i = 0; i < TRAFFIC_MIX_SPEC.bicycles; i++) {
    const [x1, z1, x2, z2, lane] = bikeCorridors[i % bikeCorridors.length];
    bikeAgents.push({
      x1,
      z1,
      x2,
      z2,
      speed: 4.8 + rand() * 2.2,
      phase: rand(),
      lane,
    });
  }
  // Slim period bicycle geometry (sleeker frame & wheels replacing old chunky solid box — zero extra draw calls!)
  const bikeFrameGeo = track(new THREE.BoxGeometry(0.11, 0.64, 1.62));
  const bikeRiderGeo = track(new THREE.CylinderGeometry(0.16, 0.2, 1.02, 6));
  const bikeHeadGeo = track(new THREE.SphereGeometry(0.13, 6, 6));
  const bikeFrames = new THREE.InstancedMesh(bikeFrameGeo, mats.darkIron, bikeAgents.length);
  const bikeRiders = new THREE.InstancedMesh(bikeRiderGeo, clothMat, bikeAgents.length);
  const bikeHeads = new THREE.InstancedMesh(bikeHeadGeo, skinMat, bikeAgents.length);

  // sRGB-to-linear converted 1938 period attire palettes (avoids washed-out instanced colors!)
  const makeLinColor = (hex: string) => new THREE.Color(hex).convertSRGBToLinear();
  const westernPalette = [
    makeLinColor('#2b3442'), // Navy student uniform (中學生制服)
    makeLinColor('#d5cdbc'), // Cream summer linen suit (西裝白衫)
    makeLinColor('#595046'), // Brown tweed jacket
    makeLinColor('#6a7482'), // Slate grey Western dress/suit
  ];
  const kimonoPalette = [
    makeLinColor('#5e4260'), // Deep plum kimono (和服)
    makeLinColor('#3d5a6d'), // Indigo cotton yukata (浴衣)
    makeLinColor('#8c534c'), // Muted crimson kimono
    makeLinColor('#677359'), // Olive-moss kimono
  ];
  const taiwanesePalette = [
    makeLinColor('#33475b'), // Indigo Taiwanese tunic (大襟衫／衫仔褲)
    makeLinColor('#8b7e6b'), // Natural hemp shirt
    makeLinColor('#474640'), // Dark cotton work tunic
    makeLinColor('#76624d'), // Warm earth-tone tunic
  ];

  bikeAgents.forEach((_, i) => {
    const col =
      i % 2 === 0
        ? westernPalette[i % westernPalette.length]
        : taiwanesePalette[i % taiwanesePalette.length];
    bikeRiders.setColorAt(i, col);
  });
  if (bikeRiders.instanceColor) bikeRiders.instanceColor.needsUpdate = true;
  group.add(bikeFrames, bikeRiders, bikeHeads);

  // =========================================================================
  // 6. 220 ANIMATED 1938 PEDESTRIANS (25% KIMONO / 45% WESTERN-STUDENT / 30% TAIWANESE TUNIC)
  // Highest density weighted along 榮町通, 本町通, 表町通 & 臺北驛前廣場!
  // =========================================================================
  const pedCorridors: Array<[number, number, number, number]> = [
    // 臺北驛前廣場 (Relocated Station Front Plaza at (-188, 56) — double weighted!)
    [stX - 68, stZ - 14, stX + 68, stZ - 2],
    [stX - 56, stZ + 6, stX + 56, stZ + 18],
    [stX - 42, stZ - 28, stX - 16, stZ + 32],
    [stX + 14, stZ - 28, stX + 42, stZ + 32],
    [stX - 20, stZ - 28, stX + 18, stZ + 32],
    // 榮町通 ("Taihoku Ginza" — triple weighted high commercial density!)
    [-660, 598, -225, 601],
    [-660, 620, -225, 623],
    [-620, 599, -260, 602],
    [-620, 619, -260, 622],
    // 本町通 (Chongqing S. Rd — double weighted!)
    [-388, 72, -396, 720],
    [-368, 72, -376, 720],
    [-386, 180, -392, 620],
    [-370, 180, -374, 620],
    // 表町通 (Guanqian Rd — double weighted!)
    [-210, 125, -212, 495],
    [-190, 125, -192, 495],
    [-209, 170, -211, 460],
    // Oblique North & Piecewise East San-sen-dō Promenade Sidewalks
    [-520, getNorthSansendoZ(-520) - 21.5, 480, getNorthSansendoZ(480) - 21.5],
    [-520, getNorthSansendoZ(-520) + 21.5, 480, getNorthSansendoZ(480) + 21.5],
    [getEastSansendoX(760) - 21.5, 760, getEastSansendoX(265) - 21.5, 265],
    [getEastSansendoX(175) + 21.5, 175, getEastSansendoX(-440) + 21.5, -440],
    // 京町通, 臺北新公園 & North Gate Plaza
    [-550, 52, -558, 620],
    [-530, 52, -538, 620],
    [-245, 720, -135, 720],
    // Japanese Dormitory Alleys & Back-Station 建成町
    [-86, 20, -86, 110],
    [-38, 20, -38, 120],
    [-82, 54, 54, 72],
    [-420, -130, -56, -126],
  ];

  const pedCount = TRAFFIC_MIX_SPEC.pedestrians.total;
  const kimonoCutoff = TRAFFIC_MIX_SPEC.pedestrians.japaneseKimono; // 55 (25%)
  const westernCutoff = kimonoCutoff + TRAFFIC_MIX_SPEC.pedestrians.westernStudent; // 154 (25%+45%)

  const peds: PedestrianAgent[] = [];
  for (let i = 0; i < pedCount; i++) {
    const [cx1, cz1, cx2, cz2] = pedCorridors[i % pedCorridors.length];
    const reverse = i % 2 === 1;
    const jitter = (rand() - 0.5) * 2.2;
    const attireGroup: PedestrianAgent['attireGroup'] =
      i < kimonoCutoff ? 'kimono' : i < westernCutoff ? 'western' : 'taiwanese';
    peds.push({
      x1: (reverse ? cx2 : cx1) + jitter,
      z1: (reverse ? cz2 : cz1) + jitter,
      x2: (reverse ? cx1 : cx2) + jitter,
      z2: (reverse ? cz1 : cz2) + jitter,
      speed: attireGroup === 'kimono' ? 1.15 + rand() * 0.45 : 1.38 + rand() * 0.72,
      phase: rand(),
      strideFreq: 6.2 + rand() * 2.4,
      hasHat: attireGroup === 'taiwanese' ? rand() > 0.42 : attireGroup === 'western' ? rand() > 0.72 : false,
      attireGroup,
    });
  }

  const pedTorsoGeo = track(new THREE.CylinderGeometry(0.18, 0.24, 0.82, 6));
  const pedHeadGeo = track(new THREE.SphereGeometry(0.14, 6, 6));
  const pedLegGeo = track(new THREE.BoxGeometry(0.12, 0.68, 0.14));
  const pedHatGeo = track(new THREE.ConeGeometry(0.32, 0.13, 8));

  const pedTorsos = new THREE.InstancedMesh(pedTorsoGeo, clothMat, pedCount);
  const pedHeads = new THREE.InstancedMesh(pedHeadGeo, skinMat, pedCount);
  const pedLegL = new THREE.InstancedMesh(pedLegGeo, legMat, pedCount);
  const pedLegR = new THREE.InstancedMesh(pedLegGeo, legMat, pedCount);
  const hatIndices = peds.map((p, i) => (p.hasHat ? i : -1)).filter((i) => i >= 0);
  const pedHats = new THREE.InstancedMesh(pedHatGeo, hatMat, Math.max(1, hatIndices.length));

  peds.forEach((p, i) => {
    const col =
      p.attireGroup === 'kimono'
        ? kimonoPalette[i % kimonoPalette.length]
        : p.attireGroup === 'western'
          ? westernPalette[i % westernPalette.length]
          : taiwanesePalette[i % taiwanesePalette.length];
    pedTorsos.setColorAt(i, col);
  });
  if (pedTorsos.instanceColor) pedTorsos.instanceColor.needsUpdate = true;

  for (const inst of [pedTorsos, pedHeads, pedLegL, pedLegR, pedHats]) {
    inst.frustumCulled = false;
    group.add(inst);
  }
  for (const inst of [bikeFrames, bikeRiders, bikeHeads]) {
    inst.frustumCulled = false;
  }

  // Zero-GC scratch objects for update loop
  const dummy = new THREE.Object3D();
  const _pt = new THREE.Vector3();
  const _tan = new THREE.Vector3();

  const roundabouts: Array<[number, number, number]> = [
    [-584.9, 22.2, 29.5],
    [PREFECTURAL_ROUNDABOUT.x, PREFECTURAL_ROUNDABOUT.z, 28.5],
    [STATION_PLAZA_CENTER.x, STATION_PLAZA_CENTER.z, 15.0], // Relocated Station Front 1938 Roundabout Island
  ];

  function deflectAroundRoundabouts(
    px: number,
    pz: number,
    heading: number
  ): [number, number, number] {
    let outX = px;
    let outZ = pz;
    let outH = heading;
    for (const [rx, rz, minR] of roundabouts) {
      const ox = outX - rx;
      const oz = outZ - rz;
      const dR = Math.hypot(ox, oz);
      if (dR < minR) {
        const ang = Math.atan2(oz, ox);
        outX = rx + Math.cos(ang) * minR;
        outZ = rz + Math.sin(ang) * minR;
        outH = Math.atan2(-Math.sin(ang), Math.cos(ang));
      }
    }
    return [outX, outZ, outH];
  }

  function update(dt: number, elapsed: number) {
    // 1. Update 10 Municipal Buses across all 6 Taipei Municipal Routes with 10–15s Bus Stop Dwells!
    for (const rb of routeBuses) {
      const state = computeBusRouteProgress(
        elapsed,
        rb.phaseOffsetSec,
        rb.stopCount,
        rb.segmentTravelSec,
        rb.dwellSec
      );
      rb.curve.getPointAt(state.normalizedT, _pt);
      rb.curve.getTangentAt(state.normalizedT, _tan);
      const [lx, lz] = computeLeftHandLaneOffset(_tan.x, _tan.z, rb.laneOffset);
      const [bx, bz, bh] = deflectAroundRoundabouts(
        _pt.x + lx,
        _pt.z + lz,
        Math.atan2(_tan.x, _tan.z)
      );
      rb.mesh.position.set(bx, 0, bz);
      rb.mesh.rotation.y = bh;
    }

    // 2. Update 15 sedans/trucks, 25 rickshaws/handcarts & 3 main-line steam trains
    for (const m of movers) {
      const dx = m.x2 - m.x1;
      const dz = m.z2 - m.z1;
      const dist = Math.hypot(dx, dz) || 1;
      m.phase = (m.phase + (m.speed * dt) / dist) % 1;
      const [lx, lz] = computeLeftHandLaneOffset(dx, dz, m.laneOffset);
      let px = m.x1 + dx * m.phase + lx;
      let pz = m.z1 + dz * m.phase + lz;
      let heading = Math.atan2(dx, dz);

      if (m.laneOffset > 0) {
        [px, pz, heading] = deflectAroundRoundabouts(px, pz, heading);
      }

      m.mesh.position.set(px, 0, pz);
      m.mesh.rotation.y = heading;
    }

    // 3. Update all curved steam trains (Tamsui Line, Zhonghua Rd -> Wanhua Station Express w/ dwells, & Roundhouse Shuttle!)
    for (const w of straightTrainWheels) {
      w.rotation.x += dt * 4.5;
    }
    for (const ct of curvedTrains) {
      let movingFactor = 1.0;
      if (ct.shuttleMode) {
        if ((ct.dwellTimer ?? 0) > 0) {
          ct.dwellTimer = Math.max(0, (ct.dwellTimer ?? 0) - dt);
          movingFactor = 0.0;
        } else {
          const dir = ct.shuttleDir ?? 1;
          ct.phase += ct.speed * dt * dir;
          if (ct.phase >= 0.94) {
            ct.phase = 0.94;
            ct.shuttleDir = -1;
            ct.dwellTimer = ct.dwellSec ?? 4.0;
          } else if (ct.phase <= 0.08) {
            ct.phase = 0.08;
            ct.shuttleDir = 1;
            ct.dwellTimer = ct.dwellSec ?? 4.0;
          }
        }
      } else {
        if ((ct.dwellTimer ?? 0) > 0) {
          ct.dwellTimer = Math.max(0, (ct.dwellTimer ?? 0) - dt);
          movingFactor = 0.0;
        } else {
          const prevPhase = ct.phase;
          // Smooth approach slowdown near Taihoku & Wanhua stations
          if (ct.stopTs) {
            for (const st of ct.stopTs) {
              const distToStop = Math.abs(ct.phase - st);
              if (distToStop < 0.035) {
                movingFactor = Math.min(movingFactor, Math.max(0.28, distToStop / 0.035));
              }
            }
          }
          ct.phase = (ct.phase + ct.speed * movingFactor * dt) % 1;
          if (ct.stopTs && (ct.dwellSec ?? 0) > 0) {
            ct.stopTs.forEach((st, idx) => {
              const crossed = prevPhase < st && ct.phase >= st;
              if (crossed && ct.lastStopIdx !== idx) {
                ct.phase = st;
                ct.dwellTimer = ct.dwellSec ?? 5.0;
                ct.lastStopIdx = idx;
                movingFactor = 0.0;
              }
            });
            if (ct.phase < prevPhase) ct.lastStopIdx = -1;
          }
        }
      }
      for (const w of ct.drivingWheels) {
        w.rotation.x += dt * 4.8 * movingFactor * (ct.shuttleDir ?? 1);
      }
      ct.cars.forEach((car, idx) => {
        const rawT = ct.shuttleMode
          ? Math.max(0.02, Math.min(0.98, ct.phase - idx * ct.carSpacingT))
          : (ct.phase - idx * ct.carSpacingT + 1) % 1;
        ct.curve.getPointAt(rawT, _pt);
        ct.curve.getTangentAt(rawT, _tan);
        car.position.set(_pt.x, 0.18, _pt.z);
        car.rotation.y = Math.atan2(_tan.x, _tan.z);
      });
    }

    // 4. Drifting white steam puffs from locomotives
    for (const sp of steamPuffs) {
      const t = (elapsed * 0.55 + sp.phase) % 1;
      sp.mesh.position.set(
        sp.baseOffset.x + Math.sin(elapsed * 2 + sp.phase * 9) * 0.35,
        sp.baseOffset.y + t * 5.2,
        sp.baseOffset.z - t * 6.5
      );
      const sc = 0.55 + t * 1.45;
      sp.mesh.scale.setScalar(sc);
    }

    // 5. Update 50 bicycles in left-hand outer lanes
    for (let i = 0; i < bikeAgents.length; i++) {
      const b = bikeAgents[i];
      const dx = b.x2 - b.x1;
      const dz = b.z2 - b.z1;
      const dist = Math.hypot(dx, dz) || 1;
      b.phase = (b.phase + (b.speed * dt) / dist) % 1;
      const [lx, lz] = computeLeftHandLaneOffset(dx, dz, b.lane);
      const x = b.x1 + dx * b.phase + lx;
      const z = b.z1 + dz * b.phase + lz;
      const ry = Math.atan2(dx, dz);

      dummy.position.set(x, 0.45, z);
      dummy.rotation.set(0, ry, 0);
      dummy.scale.set(1, 1, 1);
      dummy.updateMatrix();
      bikeFrames.setMatrixAt(i, dummy.matrix);

      dummy.position.set(x, 1.18, z);
      dummy.rotation.set(0.18, ry, 0);
      dummy.updateMatrix();
      bikeRiders.setMatrixAt(i, dummy.matrix);

      dummy.position.set(x, 1.78, z);
      dummy.rotation.set(0, ry, 0);
      dummy.updateMatrix();
      bikeHeads.setMatrixAt(i, dummy.matrix);
    }
    bikeFrames.instanceMatrix.needsUpdate = true;
    bikeRiders.instanceMatrix.needsUpdate = true;
    bikeHeads.instanceMatrix.needsUpdate = true;

    // 6. Update 220 animated pedestrians with stride bobbing & leg swing
    let hatIdx = 0;
    for (let i = 0; i < pedCount; i++) {
      const p = peds[i];
      const dx = p.x2 - p.x1;
      const dz = p.z2 - p.z1;
      const dist = Math.hypot(dx, dz) || 1;
      p.phase = (p.phase + (p.speed * dt) / dist) % 1;
      const x = p.x1 + dx * p.phase;
      const z = p.z1 + dz * p.phase;
      const ry = Math.atan2(dx, dz);
      const swing = Math.sin(elapsed * p.strideFreq + i * 1.3);
      const bob = Math.abs(swing) * 0.06;

      // Slightly elongated robe silhouette for Japanese kimono walkers
      const torsoScaleY = p.attireGroup === 'kimono' ? 1.18 : 1.0;
      dummy.position.set(x, 1.0 + bob, z);
      dummy.rotation.set(0, ry, 0);
      dummy.scale.set(1, torsoScaleY, 1);
      dummy.updateMatrix();
      pedTorsos.setMatrixAt(i, dummy.matrix);

      dummy.position.set(x, 1.54 + bob, z);
      dummy.scale.set(1, 1, 1);
      dummy.updateMatrix();
      pedHeads.setMatrixAt(i, dummy.matrix);

      if (p.hasHat) {
        dummy.position.set(x, 1.68 + bob, z);
        dummy.updateMatrix();
        pedHats.setMatrixAt(hatIdx++, dummy.matrix);
      }

      const sideX = Math.cos(ry) * 0.09;
      const sideZ = -Math.sin(ry) * 0.09;
      dummy.position.set(x + sideX, 0.36, z + sideZ);
      dummy.rotation.set(swing * 0.45, ry, 0);
      dummy.updateMatrix();
      pedLegL.setMatrixAt(i, dummy.matrix);

      dummy.position.set(x - sideX, 0.36, z - sideZ);
      dummy.rotation.set(-swing * 0.45, ry, 0);
      dummy.updateMatrix();
      pedLegR.setMatrixAt(i, dummy.matrix);
    }
    pedTorsos.instanceMatrix.needsUpdate = true;
    pedHeads.instanceMatrix.needsUpdate = true;
    pedLegL.instanceMatrix.needsUpdate = true;
    pedLegR.instanceMatrix.needsUpdate = true;
    pedHats.instanceMatrix.needsUpdate = true;
  }

  update(0, 0);

  function setNightHeadlights(intensity: number) {
    headlightMat.emissiveIntensity = intensity * 1.9;
  }

  return {
    group,
    update,
    setNightHeadlights,
    dispose: () => {
      for (const t of localTextures) t.dispose();
      for (const g of geometries) g.dispose();
      for (const m of localMaterials) m.dispose();
    },
  };
}
