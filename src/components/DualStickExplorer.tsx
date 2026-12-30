import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  computeDualStickIntent,
  computeJoystickZoneLayout,
  type JoystickZoneLayout,
  type VirtualNavInput,
} from '../engine/explorerControls';
import type { DeviceTier } from '../engine/types';

interface DualStickExplorerProps {
  deviceTier?: DeviceTier;
  zoomFactor: number;
  onNavInput: (input: VirtualNavInput) => void;
  onPinchZoomDelta: (fovDelta: number) => void;
  onTapCanvas: (clientX: number, clientY: number) => void;
}

interface StickVisualState {
  visible: boolean;
  centerX: number;
  centerY: number;
  knobX: number;
  knobY: number;
}

interface ActivePointer {
  id: number;
  side: 'left' | 'right';
  startX: number;
  startY: number;
  curX: number;
  curY: number;
  downTime: number;
  movedMax: number;
}

const ZERO_NAV: VirtualNavInput = {
  forward: 0,
  vertical: 0,
  yaw: 0,
  pitch: 0,
  zoomRate: 0,
  zoomActive: false,
};

function clampCenter(x: number, y: number, r: number, vw: number, vh: number) {
  const pad = r + 14;
  return {
    x: Math.max(pad, Math.min(vw - pad, x)),
    y: Math.max(pad, Math.min(vh - pad, y)),
  };
}

export const DualStickExplorer: React.FC<DualStickExplorerProps> = React.memo(({
  deviceTier,
  zoomFactor,
  onNavInput,
  onPinchZoomDelta,
  onTapCanvas,
}) => {
  const [layout, setLayout] = useState<JoystickZoneLayout>(() =>
    computeJoystickZoneLayout(
      typeof window !== 'undefined' ? window.innerWidth : 960,
      typeof window !== 'undefined' ? window.innerHeight : 540,
      deviceTier
    )
  );

  // Brief ultra-faint ghost preview on initial load so new users see the ergonomic positions, then vanishes completely
  const [showIntroGhost, setShowIntroGhost] = useState(true);
  const [showZoomBadge, setShowZoomBadge] = useState(false);
  const zoomBadgeTimerRef = useRef<number | null>(null);

  const [leftVis, setLeftVis] = useState<StickVisualState>(() => ({
    visible: false,
    centerX: layout.leftCenter.x,
    centerY: layout.leftCenter.y,
    knobX: 0,
    knobY: 0,
  }));

  const [rightVis, setRightVis] = useState<StickVisualState>(() => ({
    visible: false,
    centerX: layout.rightCenter.x,
    centerY: layout.rightCenter.y,
    knobX: 0,
    knobY: 0,
  }));

  const pointersRef = useRef<Map<number, ActivePointer>>(new Map());
  const pinchDistRef = useRef<number | null>(null);
  const layoutRef = useRef(layout);
  layoutRef.current = layout;

  useEffect(() => {
    const update = () => {
      const next = computeJoystickZoneLayout(window.innerWidth, window.innerHeight, deviceTier);
      setLayout(next);
    };
    update();
    window.addEventListener('resize', update);
    window.addEventListener('orientationchange', update);
    return () => {
      window.removeEventListener('resize', update);
      window.removeEventListener('orientationchange', update);
    };
  }, [deviceTier]);

  useEffect(() => {
    const t = window.setTimeout(() => setShowIntroGhost(false), 2600);
    return () => window.clearTimeout(t);
  }, []);

  const flashZoomBadge = useCallback(() => {
    setShowZoomBadge(true);
    if (zoomBadgeTimerRef.current !== null) {
      window.clearTimeout(zoomBadgeTimerRef.current);
    }
    zoomBadgeTimerRef.current = window.setTimeout(() => {
      setShowZoomBadge(false);
    }, 750);
  }, []);

  useEffect(() => {
    return () => {
      if (zoomBadgeTimerRef.current !== null) {
        window.clearTimeout(zoomBadgeTimerRef.current);
      }
      onNavInput(ZERO_NAV);
    };
  }, [onNavInput]);

  const syncFromPointers = useCallback(() => {
    const map = pointersRef.current;
    const r = layoutRef.current.radiusPx;

    let leftPtr: ActivePointer | null = null;
    let rightPtr: ActivePointer | null = null;
    const allPtrs: ActivePointer[] = [];

    for (const p of map.values()) {
      allPtrs.push(p);
      if (p.side === 'left' && !leftPtr) leftPtr = p;
      else if (p.side === 'right' && !rightPtr) rightPtr = p;
    }

    // Same-side 2-finger direct pinch-to-zoom fallback (e.g., two fingers anywhere on one side)
    if (allPtrs.length === 2 && (!leftPtr || !rightPtr)) {
      const d = Math.hypot(
        allPtrs[0].curX - allPtrs[1].curX,
        allPtrs[0].curY - allPtrs[1].curY
      );
      if (pinchDistRef.current !== null) {
        const delta = d - pinchDistRef.current;
        if (Math.abs(delta) > 0.6) {
          onPinchZoomDelta(-delta * 0.14);
          flashZoomBadge();
        }
      }
      pinchDistRef.current = d;
      onNavInput(ZERO_NAV);
      return;
    }
    pinchDistRef.current = null;

    let lx = 0;
    let ly = 0;
    if (leftPtr) {
      const dx = leftPtr.curX - leftPtr.startX;
      const dy = leftPtr.curY - leftPtr.startY;
      const dist = Math.hypot(dx, dy);
      const clamped = Math.min(dist, r);
      const scale = dist > 1e-4 ? clamped / dist : 0;
      const kx = dx * scale;
      const ky = dy * scale;
      lx = kx / r;
      ly = -ky / r; // screen up => +1
      setLeftVis({
        visible: true,
        centerX: leftPtr.startX,
        centerY: leftPtr.startY,
        knobX: kx,
        knobY: ky,
      });
    } else {
      setLeftVis((prev) => (prev.visible ? { ...prev, visible: false, knobX: 0, knobY: 0 } : prev));
    }

    let rx = 0;
    let ry = 0;
    if (rightPtr) {
      const dx = rightPtr.curX - rightPtr.startX;
      const dy = rightPtr.curY - rightPtr.startY;
      const dist = Math.hypot(dx, dy);
      const clamped = Math.min(dist, r);
      const scale = dist > 1e-4 ? clamped / dist : 0;
      const kx = dx * scale;
      const ky = dy * scale;
      rx = kx / r;
      ry = -ky / r; // screen up => +1
      setRightVis({
        visible: true,
        centerX: rightPtr.startX,
        centerY: rightPtr.startY,
        knobX: kx,
        knobY: ky,
      });
    } else {
      setRightVis((prev) => (prev.visible ? { ...prev, visible: false, knobX: 0, knobY: 0 } : prev));
    }

    const intent = computeDualStickIntent({
      leftActive: Boolean(leftPtr),
      leftX: lx,
      leftY: ly,
      rightActive: Boolean(rightPtr),
      rightX: rx,
      rightY: ry,
    });
    if (intent.zoomActive) {
      flashZoomBadge();
    }
    onNavInput(intent);
  }, [flashZoomBadge, onNavInput, onPinchZoomDelta]);

  const handlePointerDown = useCallback(
    (e: React.PointerEvent<HTMLDivElement>) => {
      if (e.pointerType === 'mouse' && e.button !== 0) return;
      setShowIntroGhost(false);

      const vw = window.innerWidth;
      const vh = window.innerHeight;
      const r = layoutRef.current.radiusPx;
      const side: 'left' | 'right' = e.clientX < vw * 0.5 ? 'left' : 'right';
      const clamped = clampCenter(e.clientX, e.clientY, r, vw, vh);

      try {
        e.currentTarget.setPointerCapture(e.pointerId);
      } catch {
        // Ignore if capture is unsupported on synthetic pointer
      }

      pointersRef.current.set(e.pointerId, {
        id: e.pointerId,
        side,
        startX: clamped.x,
        startY: clamped.y,
        curX: clamped.x,
        curY: clamped.y,
        downTime: performance.now(),
        movedMax: 0,
      });

      syncFromPointers();
    },
    [syncFromPointers]
  );

  const handlePointerMove = useCallback(
    (e: React.PointerEvent<HTMLDivElement>) => {
      const ptr = pointersRef.current.get(e.pointerId);
      if (!ptr) return;
      ptr.curX = e.clientX;
      ptr.curY = e.clientY;
      const moved = Math.hypot(ptr.curX - ptr.startX, ptr.curY - ptr.startY);
      if (moved > ptr.movedMax) ptr.movedMax = moved;
      syncFromPointers();
    },
    [syncFromPointers]
  );

  const releasePointer = useCallback(
    (e: React.PointerEvent<HTMLDivElement>, allowTap: boolean) => {
      const ptr = pointersRef.current.get(e.pointerId);
      if (!ptr) return;
      const wasSingle = pointersRef.current.size === 1;
      pointersRef.current.delete(e.pointerId);
      syncFromPointers();

      if (allowTap && wasSingle && ptr.movedMax < 8 && performance.now() - ptr.downTime < 280) {
        onTapCanvas(e.clientX, e.clientY);
      }
    },
    [onTapCanvas, syncFromPointers]
  );

  const handleWheel = useCallback(
    (e: React.WheelEvent<HTMLDivElement>) => {
      if (Math.abs(e.deltaY) < 0.5) return;
      // Scroll up = zoom in (decrease FOV), scroll down = zoom out (increase FOV)
      onPinchZoomDelta(Math.sign(e.deltaY) * Math.min(4.2, Math.abs(e.deltaY) * 0.04));
      flashZoomBadge();
    },
    [flashZoomBadge, onPinchZoomDelta]
  );

  const r = layout.radiusPx;
  const kr = layout.knobRadiusPx;

  const leftActiveOrGhost = leftVis.visible || showIntroGhost;
  const rightActiveOrGhost = rightVis.visible || showIntroGhost;

  const leftPos = leftVis.visible
    ? { x: leftVis.centerX, y: leftVis.centerY }
    : showIntroGhost
      ? layout.leftCenter
      : { x: leftVis.centerX, y: leftVis.centerY };

  const rightPos = rightVis.visible
    ? { x: rightVis.centerX, y: rightVis.centerY }
    : showIntroGhost
      ? layout.rightCenter
      : { x: rightVis.centerX, y: rightVis.centerY };

  return (
    <div
      data-testid="dual-stick-explorer"
      data-form-factor={layout.formFactor}
      onPointerDown={handlePointerDown}
      onPointerMove={handlePointerMove}
      onPointerUp={(e) => releasePointer(e, true)}
      onPointerCancel={(e) => releasePointer(e, false)}
      onWheel={handleWheel}
      onContextMenu={(e) => e.preventDefault()}
      className="fixed inset-0 z-10 select-none touch-none"
      style={{ touchAction: 'none' }}
    >
      {/* Left Translucent Virtual Joystick (↑前 ↓後 ←上 →下) — Auto-vanishes immediately on release */}
      <div
        aria-hidden="true"
        data-testid="joystick-left"
        data-active={leftVis.visible ? 'true' : 'false'}
        className={`pointer-events-none fixed rounded-full border transition-opacity duration-150 ease-out ${
          leftVis.visible
            ? 'opacity-100 border-white/25 bg-white/[0.045]'
            : showIntroGhost
              ? 'opacity-25 border-white/25 bg-white/[0.03]'
              : 'opacity-0 invisible border-white/0 bg-transparent'
        }`}
        style={{
          width: `${r * 2}px`,
          height: `${r * 2}px`,
          left: `${leftPos.x - r}px`,
          top: `${leftPos.y - r}px`,
          backdropFilter: leftActiveOrGhost ? 'blur(1px)' : undefined,
        }}
      >
        <span className="absolute top-1.5 left-1/2 -translate-x-1/2 text-[9px] font-medium tracking-wider text-white/45">
          前
        </span>
        <span className="absolute bottom-1.5 left-1/2 -translate-x-1/2 text-[9px] font-medium tracking-wider text-white/45">
          後
        </span>
        <span className="absolute left-1.5 top-1/2 -translate-y-1/2 text-[9px] font-medium text-white/45">
          上
        </span>
        <span className="absolute right-1.5 top-1/2 -translate-y-1/2 text-[9px] font-medium text-white/45">
          下
        </span>
        <div
          className="absolute rounded-full border border-white/35 bg-white/[0.20] transition-transform duration-75 ease-out"
          style={{
            width: `${kr * 2}px`,
            height: `${kr * 2}px`,
            left: `${r - kr}px`,
            top: `${r - kr}px`,
            transform: `translate3d(${leftVis.visible ? leftVis.knobX : 0}px, ${leftVis.visible ? leftVis.knobY : 0}px, 0)`,
          }}
        />
      </div>

      {/* Right Translucent Virtual Joystick (↑抬頭 ↓低頭 ←左轉 →右轉) — Auto-vanishes immediately on release */}
      <div
        aria-hidden="true"
        data-testid="joystick-right"
        data-active={rightVis.visible ? 'true' : 'false'}
        className={`pointer-events-none fixed rounded-full border transition-opacity duration-150 ease-out ${
          rightVis.visible
            ? 'opacity-100 border-white/25 bg-white/[0.045]'
            : showIntroGhost
              ? 'opacity-25 border-white/25 bg-white/[0.03]'
              : 'opacity-0 invisible border-white/0 bg-transparent'
        }`}
        style={{
          width: `${r * 2}px`,
          height: `${r * 2}px`,
          left: `${rightPos.x - r}px`,
          top: `${rightPos.y - r}px`,
          backdropFilter: rightActiveOrGhost ? 'blur(1px)' : undefined,
        }}
      >
        <span className="absolute top-1.5 left-1/2 -translate-x-1/2 text-[9px] font-medium tracking-wider text-white/45">
          抬
        </span>
        <span className="absolute bottom-1.5 left-1/2 -translate-x-1/2 text-[9px] font-medium tracking-wider text-white/45">
          低
        </span>
        <span className="absolute left-1.5 top-1/2 -translate-y-1/2 text-[9px] font-medium text-white/45">
          左
        </span>
        <span className="absolute right-1.5 top-1/2 -translate-y-1/2 text-[9px] font-medium text-white/45">
          右
        </span>
        <div
          className="absolute rounded-full border border-white/35 bg-white/[0.20] transition-transform duration-75 ease-out"
          style={{
            width: `${kr * 2}px`,
            height: `${kr * 2}px`,
            left: `${r - kr}px`,
            top: `${r - kr}px`,
            transform: `translate3d(${rightVis.visible ? rightVis.knobX : 0}px, ${rightVis.visible ? rightVis.knobY : 0}px, 0)`,
          }}
        />
      </div>

      {/* Transient Ultra-Light Zoom Readout (only visible briefly while zooming) */}
      <div
        aria-live="polite"
        className={`pointer-events-none fixed top-3 left-1/2 -translate-x-1/2 px-2.5 py-0.5 rounded-full bg-[#141618]/55 border border-white/20 text-[11px] font-mono-tabular text-white/90 backdrop-blur-sm transition-opacity duration-150 ${
          showZoomBadge ? 'opacity-100' : 'opacity-0 invisible'
        }`}
      >
        {zoomFactor.toFixed(1)}×
      </div>
    </div>
  );
});
