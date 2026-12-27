export type EraId = '1938' | '1940' | '1945';

export type LightingMode = 'day' | 'dusk' | 'night';

export type DeviceTier = 'desktop' | 'tablet' | 'mobile';

export type LodTier = 'LOD0' | 'LOD1' | 'LOD2';

export type MaterialId =
  | 'tatsunoBrick'
  | 'whiteStoneBand'
  | 'ochreTile13'
  | 'defenseOliveTile'
  | 'washedTerrazzo'
  | 'classicalStucco'
  | 'oxidizedCopper'
  | 'mansardSlate'
  | 'japaneseBlackTile'
  | 'hinokiTimber'
  | 'andesiteStone'
  | 'northGateVermilion'
  | 'asphalt1940'
  | 'arcadeConcrete'
  | 'railBallast'
  | 'busGreen';

export interface MaterialSpec {
  id: MaterialId;
  labelZh: string;
  hex: string;
  rgb: [number, number, number];
  roughness: number;
  metalness: number;
  repeat: [number, number];
  bumpScale: number;
}

export interface LandmarkRecord {
  id: string;
  name1940: string;
  nameModern: string;
  choName: string;
  choRomaji: string;
  x: number;
  z: number;
  distanceM: number;
  lod: LodTier;
  category: string;
  builtYear: string;
  architect: string;
  structureStyle: string;
  verifiedSpecs: string;
  description: string;
  verificationSource: string;
  archivePhoto?: string;
  archiveCaption?: string;
  cameraOffset: [number, number, number];
  lookAtHeight: number;
}

export interface CameraBookmark {
  id: string;
  label: string;
  subtitle: string;
  position: [number, number, number];
  target: [number, number, number];
}

export interface PhotoPortal {
  id: string;
  title: string;
  year: string;
  location: string;
  imagePath: string;
  sourceLabel: string;
  description: string;
  landmarkId: string;
  cameraPos: [number, number, number];
  cameraTarget: [number, number, number];
  fov: number;
  isMapOverlay?: boolean;
}

export interface DistrictLabel {
  id: string;
  cho1940: string;
  romaji: string;
  modernRoad: string;
  x: number;
  z: number;
  isMajor: boolean;
}

export interface ProjectedLabel {
  id: string;
  text: string;
  subtext: string;
  x: number;
  y: number;
  visible: boolean;
  kind: 'district' | 'landmark';
  landmarkId?: string;
}

export interface OverlayState {
  showCho1940: boolean;
  showModernRoads: boolean;
  showLodRings: boolean;
}

export interface EngineStats {
  isSoftwareGl: boolean;
  deviceTier: DeviceTier;
  workerReady: boolean;
  landmarkCount: number;
}
