import type { DeviceTier } from './types';

export interface VirtualNavInput {
  /** Forward (+) / Backward (-) in [-1, 1] */
  forward: number;
  /** Ascend (+) / Descend (-) in [-1, 1] */
  vertical: number;
  /** Turn Left (+) / Turn Right (-) in [-1, 1] (right-handed +Y yaw) */
  yaw: number;
  /** Look Up (+) / Look Down (-) in [-1, 1] */
  pitch: number;
  /** Zoom In (+) / Zoom Out (-) rate in [-1, 1] */
  zoomRate: number;
  /** True when actively zooming with both circles spreading/pinching */
  zoomActive: boolean;
}

export interface DualStickRawState {
  leftActive: boolean;
  /** Normalized [-1, 1]: -1 = left, +1 = right */
  leftX: number;
  /** Normalized [-1, 1]: +1 = up, -1 = down */
  leftY: number;
  rightActive: boolean;
  /** Normalized [-1, 1]: -1 = left, +1 = right */
  rightX: number;
  /** Normalized [-1, 1]: +1 = up, -1 = down */
  rightY: number;
}

export interface JoystickZoneLayout {
  formFactor: 'phone' | 'tablet';
  radiusPx: number;
  knobRadiusPx: number;
  leftCenter: { x: number; y: number };
  rightCenter: { x: number; y: number };
}

export const DEFAULT_FOV_DEG = 45;
export const MIN_FOV_DEG = 18;
export const MAX_FOV_DEG = 72;

export function fovToZoomFactor(fovDeg: number): number {
  const clamped = Math.min(MAX_FOV_DEG, Math.max(MIN_FOV_DEG, fovDeg));
  return Number((DEFAULT_FOV_DEG / clamped).toFixed(2));
}

function applyDeadzoneCurve(value: number, deadzone = 0.12): number {
  const abs = Math.abs(value);
  if (abs <= deadzone) return 0;
  const scaled = Math.min(1, (abs - deadzone) / (1 - deadzone));
  return Math.sign(value) * Math.pow(scaled, 1.35);
}

/**
 * Computes exploration camera intent from the left and right translucent virtual joysticks:
 * - Left circle:  UP = forward, DOWN = backward, LEFT = ascend (往上), RIGHT = descend (往下)
 * - Right circle: UP = look up (抬頭), DOWN = look down (低頭), LEFT = turn left (左轉), RIGHT = turn right (右轉)
 * - Both circles spreading outward (leftX < 0 & rightX > 0) = Zoom In (放大)
 * - Both circles pinching inward (leftX > 0 & rightX < 0) = Zoom Out (縮小)
 */
export function computeDualStickIntent(raw: DualStickRawState): VirtualNavInput {
  const lx = raw.leftActive ? applyDeadzoneCurve(raw.leftX) : 0;
  const ly = raw.leftActive ? applyDeadzoneCurve(raw.leftY) : 0;
  const rx = raw.rightActive ? applyDeadzoneCurve(raw.rightX) : 0;
  const ry = raw.rightActive ? applyDeadzoneCurve(raw.rightY) : 0;

  // Dual-circle symmetric horizontal spread (張開 = 放大) / pinch (合攏 = 縮小)
  if (raw.leftActive && raw.rightActive) {
    const opposingHoriz = raw.leftX * raw.rightX < 0;
    const bothPastThreshold = Math.abs(raw.leftX) >= 0.22 && Math.abs(raw.rightX) >= 0.22;
    const horizDominates =
      Math.abs(raw.leftX) >= Math.abs(raw.leftY) * 0.85 &&
      Math.abs(raw.rightX) >= Math.abs(raw.rightY) * 0.85;

    if (opposingHoriz && bothPastThreshold && horizDominates) {
      // Spread apart: leftX < 0 and rightX > 0 => (rightX - leftX) > 0 => Zoom In (+)
      // Pinch inward: leftX > 0 and rightX < 0 => (rightX - leftX) < 0 => Zoom Out (-)
      const strength = Math.min(Math.abs(lx), Math.abs(rx));
      const sign = raw.rightX > 0 ? 1 : -1;
      return {
        forward: 0,
        vertical: 0,
        yaw: 0,
        pitch: 0,
        zoomRate: sign * strength,
        zoomActive: true,
      };
    }
  }

  return {
    forward: ly || 0,
    vertical: lx === 0 ? 0 : -lx, // 往左 (leftX < 0) = 往上 (+vertical); 往右 (leftX > 0) = 往下 (-vertical)
    yaw: rx === 0 ? 0 : -rx, // 往左 (rightX < 0) = 左轉 (+yaw); 往右 (rightX > 0) = 右轉 (-yaw)
    pitch: ry || 0, // 往上 (rightY > 0) = 抬頭 (+pitch); 往下 (rightY < 0) = 低頭 (-pitch)
    zoomRate: 0,
    zoomActive: false,
  };
}

/**
 * Ergonomic resting positions for landscape phones vs tablets:
 * - Phone: comfortable mid-inset thumb pockets (~16% from left/right edges)
 * - Tablet: hugging the left and right frames (靠左框和右框, ~78–96px from edges)
 */
export function computeJoystickZoneLayout(
  viewportWidth: number,
  viewportHeight: number,
  deviceTier?: DeviceTier
): JoystickZoneLayout {
  const vw = Math.max(320, viewportWidth);
  const vh = Math.max(240, viewportHeight);

  const isTabletOrWide =
    deviceTier === 'tablet' ||
    (deviceTier !== 'mobile' && vw >= 920 && vh >= 520);

  if (isTabletOrWide) {
    const radiusPx = 58;
    const edgeInset = Math.round(Math.max(76, Math.min(96, vw * 0.072)));
    const bottomInset = Math.round(Math.max(92, Math.min(136, vh * 0.22)));
    return {
      formFactor: 'tablet',
      radiusPx,
      knobRadiusPx: 22,
      leftCenter: { x: edgeInset, y: vh - bottomInset },
      rightCenter: { x: vw - edgeInset, y: vh - bottomInset },
    };
  }

  const radiusPx = 50;
  const edgeInset = Math.round(Math.max(82, Math.min(138, vw * 0.165)));
  const bottomInset = Math.round(Math.max(72, Math.min(112, vh * 0.27)));
  return {
    formFactor: 'phone',
    radiusPx,
    knobRadiusPx: 19,
    leftCenter: { x: edgeInset, y: vh - bottomInset },
    rightCenter: { x: vw - edgeInset, y: vh - bottomInset },
  };
}
