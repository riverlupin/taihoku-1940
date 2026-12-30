/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import { TaihokuEngine } from './engine/TaihokuEngine';
import { CAMERA_BOOKMARKS } from './engine/spatialData';
import type { VirtualNavInput } from './engine/explorerControls';
import type {
  EngineStats,
  EraId,
  LandmarkRecord,
  LightingMode,
  OverlayState,
  ProjectedLabel,
} from './engine/types';
import { DualStickExplorer } from './components/DualStickExplorer';
import { MinimalLeftRail } from './components/MinimalLeftRail';
import { LandmarkPlacard } from './components/LandmarkPlacard';

export default function App() {
  const canvasMountRef = useRef<HTMLDivElement | null>(null);
  const engineRef = useRef<TaihokuEngine | null>(null);

  const [era, setEra] = useState<EraId>('1940');
  const [lighting, setLighting] = useState<LightingMode>('day');
  const [activeBookmark, setActiveBookmark] = useState<string>(CAMERA_BOOKMARKS[0].id);
  const [overlays, setOverlays] = useState<OverlayState>({
    showCho1940: false,
    showModernRoads: false,
    showLodRings: false,
  });
  const [selectedLandmark, setSelectedLandmark] = useState<LandmarkRecord | null>(null);
  const [labels, setLabels] = useState<ProjectedLabel[]>([]);
  const [stats, setStats] = useState<EngineStats | null>(null);
  const [zoomFactor, setZoomFactor] = useState<number>(1.0);

  // Mount Three.js engine once in isolated container (React state updates never tear down WebGL)
  useEffect(() => {
    const mount = canvasMountRef.current;
    if (!mount) return;

    const engine = new TaihokuEngine(mount, {
      onSelectLandmark: (landmark) => {
        setSelectedLandmark(landmark);
      },
      onPortalDragRelease: () => {
        // Legacy callback kept no-op for engine interface compatibility
      },
      onLabelsUpdate: (nextLabels) => {
        setLabels(nextLabels);
      },
      onStatsReady: (nextStats) => {
        setStats(nextStats);
      },
      onZoomChange: (nextZoom) => {
        setZoomFactor(nextZoom);
      },
    });
    engineRef.current = engine;

    return () => {
      engine.dispose();
      engineRef.current = null;
    };
  }, []);

  const handleEraChange = useCallback((nextEra: EraId) => {
    setEra(nextEra);
    engineRef.current?.setEra(nextEra);
  }, []);

  const handleLightingChange = useCallback((nextMode: LightingMode) => {
    setLighting(nextMode);
    engineRef.current?.setLighting(nextMode);
  }, []);

  const handleBookmarkSelect = useCallback((id: string) => {
    setActiveBookmark(id);
    setSelectedLandmark(null);
    engineRef.current?.flyToBookmark(id);
  }, []);

  const handleOverlaysChange = useCallback((next: OverlayState) => {
    const pure1940: OverlayState = {
      showCho1940: next.showCho1940,
      showModernRoads: false,
      showLodRings: false,
    };
    setOverlays(pure1940);
    engineRef.current?.setOverlays(pure1940);
  }, []);

  const handleSelectLandmarkFromDirectory = useCallback((lm: LandmarkRecord) => {
    setSelectedLandmark(lm);
    engineRef.current?.flyToLandmark(lm.id);
  }, []);

  const handleFocusLandmark = useCallback((id: string) => {
    engineRef.current?.flyToLandmark(id);
  }, []);

  const handleNavInput = useCallback((input: VirtualNavInput) => {
    engineRef.current?.setVirtualNavInput(input);
  }, []);

  const handlePinchZoomDelta = useCallback((fovDelta: number) => {
    engineRef.current?.adjustZoomByFovDelta(fovDelta);
  }, []);

  const handleTapCanvas = useCallback((clientX: number, clientY: number) => {
    engineRef.current?.pickLandmarkAtClientPoint(clientX, clientY);
  }, []);

  const handleResetZoom = useCallback(() => {
    engineRef.current?.resetZoom();
  }, []);

  return (
    <main
      className="relative w-full h-full overflow-hidden bg-[#121314]"
      data-era={era}
      data-lighting={lighting}
      data-worker-ready={stats?.workerReady ? 'true' : 'false'}
    >
      {/* Isolated WebGL Viewport Container */}
      <div ref={canvasMountRef} className="w-full h-full" />

      {/* Optional 1940 町名 Projected Labels (only when toggled on inside left menu) */}
      {labels.length > 0 && (
        <div className="fixed inset-0 z-[5] pointer-events-none overflow-hidden">
          {labels.map((lb) => (
            <div
              key={lb.id}
              className="absolute -translate-x-1/2 -translate-y-1/2 text-center"
              style={{ left: `${lb.x}px`, top: `${lb.y}px` }}
            >
              <div className="px-2 py-0.5 bg-[#141618]/75 border border-[#ede9df]/18 rounded text-[11px] font-medium text-[#f3efe6] whitespace-nowrap shadow">
                {lb.text}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Dual Translucent Floating Virtual Joysticks + Spread/Pinch Zoom (auto-vanishes on release) */}
      <DualStickExplorer
        deviceTier={stats?.deviceTier}
        zoomFactor={zoomFactor}
        onNavInput={handleNavInput}
        onPinchZoomDelta={handlePinchZoomDelta}
        onTapCanvas={handleTapCanvas}
      />

      {/* Minimal Clicked Landmark Card (no modern comparison UI) */}
      {selectedLandmark && (
        <LandmarkPlacard
          landmark={selectedLandmark}
          onFocusLandmark={handleFocusLandmark}
          onClose={() => setSelectedLandmark(null)}
        />
      )}

      {/* Tiny Collapsed Left Rail Menu (expands only when tapped) */}
      <MinimalLeftRail
        era={era}
        lighting={lighting}
        activeBookmark={activeBookmark}
        overlays={overlays}
        zoomFactor={zoomFactor}
        onEraChange={handleEraChange}
        onLightingChange={handleLightingChange}
        onBookmarkSelect={handleBookmarkSelect}
        onOverlaysChange={handleOverlaysChange}
        onSelectLandmarkFromDirectory={handleSelectLandmarkFromDirectory}
        onResetZoom={handleResetZoom}
      />

      {/* Future UI Slot Reserved: Narration Audio Playback Button & Story Text Bar */}
    </main>
  );
}
