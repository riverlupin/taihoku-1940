/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import { TaihokuEngine } from './engine/TaihokuEngine';
import { CAMERA_BOOKMARKS, PHOTO_PORTALS } from './engine/spatialData';
import type {
  EngineStats,
  EraId,
  LandmarkRecord,
  LightingMode,
  OverlayState,
  PhotoPortal,
  ProjectedLabel,
} from './engine/types';
import { MuseumHUD } from './components/MuseumHUD';
import { PhotoPortalOverlay } from './components/PhotoPortalOverlay';
import { LandmarkPlacard } from './components/LandmarkPlacard';

export default function App() {
  const canvasMountRef = useRef<HTMLDivElement | null>(null);
  const engineRef = useRef<TaihokuEngine | null>(null);

  const [era, setEra] = useState<EraId>('1940');
  const [lighting, setLighting] = useState<LightingMode>('day');
  const [activeBookmark, setActiveBookmark] = useState<string>(CAMERA_BOOKMARKS[0].id);
  const [overlays, setOverlays] = useState<OverlayState>({
    showCho1940: true,
    showModernRoads: false,
    showLodRings: false,
  });
  const [activePortal, setActivePortal] = useState<PhotoPortal | null>(null);
  const [portalCameraUnlocked, setPortalCameraUnlocked] = useState(false);
  const [selectedLandmark, setSelectedLandmark] = useState<LandmarkRecord | null>(null);
  const [labels, setLabels] = useState<ProjectedLabel[]>([]);
  const [stats, setStats] = useState<EngineStats | null>(null);

  // Mount Three.js engine once in isolated container (React state updates never tear down WebGL)
  useEffect(() => {
    const mount = canvasMountRef.current;
    if (!mount) return;

    const engine = new TaihokuEngine(mount, {
      onSelectLandmark: (landmark) => {
        setSelectedLandmark(landmark);
      },
      onPortalDragRelease: () => {
        // Never close the photo overlay on drag — let the user freely orbit/fine-tune while comparing!
        setPortalCameraUnlocked(true);
      },
      onLabelsUpdate: (nextLabels) => {
        setLabels(nextLabels);
      },
      onStatsReady: (nextStats) => {
        setStats(nextStats);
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
    setActivePortal(null);
    setActiveBookmark(id);
    engineRef.current?.releasePhotoPortal();
    engineRef.current?.flyToBookmark(id);
  }, []);

  const handleOverlaysChange = useCallback((next: OverlayState) => {
    setOverlays(next);
    engineRef.current?.setOverlays(next);
  }, []);

  const handleOpenPortal = useCallback(
    (portal: PhotoPortal) => {
      if (portal.id === 'portal_bus_1935') {
        setEra('1938');
        engineRef.current?.setEra('1938');
      } else if (
        era === '1945' ||
        (era === '1938' &&
          (portal.id === 'portal_station_1948' || portal.id === 'portal_executive_yuan'))
      ) {
        setEra('1940');
        engineRef.current?.setEra('1940');
      }
      setSelectedLandmark(null);
      setPortalCameraUnlocked(false);
      setActivePortal(portal);
      engineRef.current?.alignToPhotoPortal(portal);
    },
    [era]
  );

  const handleRealignPortal = useCallback((portal: PhotoPortal) => {
    setPortalCameraUnlocked(false);
    engineRef.current?.alignToPhotoPortal(portal);
  }, []);

  const handleClosePortal = useCallback(() => {
    setActivePortal(null);
    setPortalCameraUnlocked(false);
    engineRef.current?.releasePhotoPortal();
  }, []);

  const handleSelectLandmarkFromDirectory = useCallback((lm: LandmarkRecord) => {
    setActivePortal(null);
    setSelectedLandmark(lm);
    engineRef.current?.releasePhotoPortal();
    engineRef.current?.flyToLandmark(lm.id);
  }, []);

  const handleFocusLandmark = useCallback((id: string) => {
    setActivePortal(null);
    engineRef.current?.releasePhotoPortal();
    engineRef.current?.flyToLandmark(id);
  }, []);

  return (
    <main
      className="relative w-full h-full overflow-hidden bg-[#121314]"
      data-era={era}
      data-lighting={lighting}
      data-worker-ready={stats?.workerReady ? 'true' : 'false'}
    >
      {/* Isolated WebGL Viewport Container */}
      <div ref={canvasMountRef} className="w-full h-full cursor-grab active:cursor-grabbing" />

      {/* Projected 1940 町名 / Modern Road Labels Layer */}
      {!activePortal && labels.length > 0 && (
        <div className="fixed inset-0 z-10 pointer-events-none overflow-hidden">
          {labels.map((lb) => (
            <div
              key={lb.id}
              className="absolute -translate-x-1/2 -translate-y-1/2 text-center"
              style={{ left: `${lb.x}px`, top: `${lb.y}px` }}
            >
              <div className="px-2 py-0.5 bg-[#141618]/82 border border-[#ede9df]/18 rounded text-[11px] font-medium text-[#f3efe6] whitespace-nowrap shadow">
                {lb.text}
              </div>
              {lb.subtext && (
                <div className="text-[10px] text-[#e6dfd2] drop-shadow-[0_1px_2px_rgba(0,0,0,0.95)] mt-0.5 whitespace-nowrap">
                  {lb.subtext}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Optical Historical Photo Portal Comparison Overlay */}
      {activePortal && (
        <PhotoPortalOverlay
          portals={PHOTO_PORTALS}
          activePortal={activePortal}
          cameraUnlocked={portalCameraUnlocked}
          onSelectPortal={handleOpenPortal}
          onRealignCamera={handleRealignPortal}
          onClose={handleClosePortal}
        />
      )}

      {/* Clicked Landmark Archival Placard */}
      {selectedLandmark && !activePortal && (
        <LandmarkPlacard
          landmark={selectedLandmark}
          onFocusLandmark={handleFocusLandmark}
          onCompareOldPhoto={handleOpenPortal}
          onClose={() => setSelectedLandmark(null)}
        />
      )}

      {/* Museum Exhibition HUD & Collapsible Bottom Dock */}
      <MuseumHUD
        era={era}
        lighting={lighting}
        activeBookmark={activeBookmark}
        overlays={overlays}
        activePortal={activePortal}
        selectedLandmark={selectedLandmark}
        onEraChange={handleEraChange}
        onLightingChange={handleLightingChange}
        onBookmarkSelect={handleBookmarkSelect}
        onOverlaysChange={handleOverlaysChange}
        onOpenPortal={handleOpenPortal}
        onSelectLandmarkFromDirectory={handleSelectLandmarkFromDirectory}
      />
    </main>
  );
}
