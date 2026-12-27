import React, { useEffect, useState } from 'react';
import {
  Camera,
  ChevronDown,
  ChevronUp,
  Layers,
  MapPin,
  Moon,
  Sun,
  Sunset,
} from 'lucide-react';
import {
  CAMERA_BOOKMARKS,
  ERA_CONFIGS,
  LANDMARKS,
  PHOTO_PORTALS,
} from '../engine/spatialData';
import type {
  EraId,
  LandmarkRecord,
  LightingMode,
  OverlayState,
  PhotoPortal,
} from '../engine/types';

interface MuseumHUDProps {
  era: EraId;
  lighting: LightingMode;
  activeBookmark: string;
  overlays: OverlayState;
  activePortal: PhotoPortal | null;
  selectedLandmark: LandmarkRecord | null;
  onEraChange: (era: EraId) => void;
  onLightingChange: (mode: LightingMode) => void;
  onBookmarkSelect: (id: string) => void;
  onOverlaysChange: (next: OverlayState) => void;
  onOpenPortal: (portal: PhotoPortal) => void;
  onSelectLandmarkFromDirectory: (landmark: LandmarkRecord) => void;
}

export const MuseumHUD: React.FC<MuseumHUDProps> = React.memo(({
  era,
  lighting,
  activeBookmark,
  overlays,
  activePortal,
  onEraChange,
  onLightingChange,
  onBookmarkSelect,
  onOverlaysChange,
  onOpenPortal,
  onSelectLandmarkFromDirectory,
}) => {
  const [dockCollapsed, setDockCollapsed] = useState(
    () => typeof window !== 'undefined' && window.innerWidth < 768
  );
  const [directoryOpen, setDirectoryOpen] = useState(false);

  // Auto-collapse bottom control dock while comparing historical photos
  useEffect(() => {
    if (activePortal) {
      setDockCollapsed(true);
      setDirectoryOpen(false);
    }
  }, [activePortal?.id]);

  // Keyboard shortcut H to toggle Cinema / Zen Mode
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      if (e.key === 'h' || e.key === 'H') {
        setDockCollapsed((prev) => !prev);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const eraList: EraId[] = ['1938', '1940', '1945'];

  return (
    <>
      {/* Minimal Top-Left Exhibition Title Header (hidden on mobile while comparing photos so zero overlap!) */}
      <header
        className={`fixed top-3 left-3 right-3 md:top-5 md:left-5 md:right-auto z-20 pointer-events-none select-none ${
          activePortal ? 'hidden md:block' : ''
        }`}
      >
        <div className="bg-[#141618]/88 border border-[#ede9df]/14 rounded-lg px-3 py-2 md:px-4 md:py-2.5 pointer-events-auto max-w-full">
          <h1 className="font-serif-editorial text-sm sm:text-base md:text-lg font-bold tracking-wide text-[#f3efe6] leading-tight truncate md:whitespace-nowrap">
            臺北 1940 · 臺北驛一公里圈
          </h1>
          <div className="flex items-center gap-1.5 md:gap-2 text-[10px] md:text-[11px] text-[#b4ab9c] mt-0.5 whitespace-nowrap overflow-hidden">
            <span>{ERA_CONFIGS[era].yearTag}</span>
            <span aria-hidden="true">·</span>
            <span>{LANDMARKS.length} 處考證地標</span>
            <span aria-hidden="true" className="hidden sm:inline">·</span>
            <span className="hidden sm:inline">左側通行街景</span>
          </div>
        </div>
      </header>

      {/* Top-Right Compact Museum Action Bar (stacks cleanly below header on narrow <768px phones) */}
      {!activePortal && (
        <div className="fixed top-[66px] left-3 right-3 md:top-5 md:left-auto md:right-5 z-20 flex items-center gap-2 pointer-events-auto">
          <button
            type="button"
            onClick={() => setDirectoryOpen((v) => !v)}
            aria-expanded={directoryOpen}
            className="flex-1 md:flex-none inline-flex items-center justify-center gap-1.5 px-3 md:px-3.5 py-2 text-xs font-medium bg-[#141618]/90 hover:bg-[#1f2226] text-[#ede9df] border border-[#ede9df]/16 rounded-lg transition-colors whitespace-nowrap shrink-0"
          >
            <MapPin className="w-3.5 h-3.5 text-[#c9b998]" />
            地標名錄 ({LANDMARKS.length})
          </button>
          <button
            type="button"
            onClick={() => {
              setDirectoryOpen(false);
              onOpenPortal(PHOTO_PORTALS[0]);
            }}
            className="flex-1 md:flex-none inline-flex items-center justify-center gap-1.5 px-3 md:px-3.5 py-2 text-xs font-medium bg-[#d5cfc4] hover:bg-[#ebe6dc] text-[#141618] rounded-lg transition-colors whitespace-nowrap shrink-0"
          >
            <Camera className="w-3.5 h-3.5" />
            老照片對照 ({PHOTO_PORTALS.length})
          </button>
        </div>
      )}

      {/* Optional Landmark Index Dropdown (only visible when explicitly opened) */}
      {directoryOpen && !activePortal && (
        <nav
          aria-label="歷史地標目錄"
          className="fixed top-[112px] left-3 right-3 md:top-16 md:left-auto md:right-5 z-30 md:w-[300px] max-h-[58vh] md:max-h-[62vh] overflow-y-auto bg-[#161719]/96 border border-[#ede9df]/16 rounded-lg p-2.5 shadow-2xl pointer-events-auto"
        >
          <div className="px-2 py-1 text-[11px] text-[#a9a194] border-b border-[#ede9df]/10 mb-1.5">
            點擊任一地標即飛往該建築並檢視考證銘牌
          </div>
          <ul className="space-y-0.5">
            {LANDMARKS.map((lm) => (
              <li key={lm.id}>
                <button
                  type="button"
                  onClick={() => {
                    onSelectLandmarkFromDirectory(lm);
                    setDirectoryOpen(false);
                  }}
                  className="w-full text-left px-2.5 py-1.5 rounded hover:bg-[#25282c] transition-colors flex items-center justify-between gap-2"
                >
                  <span className="text-xs text-[#ede9df] truncate">{lm.name1940}</span>
                  <span className="text-[10px] text-[#9b9387] font-mono-tabular shrink-0">
                    {lm.lod} · {Math.round(lm.distanceM)}m
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </nav>
      )}

      {/* Unified Collapsible Bottom Control Dock (hidden completely on mobile during PhotoPortal comparison!) */}
      <div
        className={`fixed left-1/2 -translate-x-1/2 z-20 transition-transform duration-300 ease-out pointer-events-none ${
          activePortal ? 'hidden md:block' : ''
        } ${dockCollapsed ? 'bottom-0 translate-y-[calc(100%-34px)]' : 'bottom-4 translate-y-0'}`}
        style={{ width: 'min(960px, 95vw)' }}
      >
        <div className="flex justify-center pointer-events-auto">
          <button
            type="button"
            onClick={() => setDockCollapsed((c) => !c)}
            aria-label={dockCollapsed ? '展開控制列' : '收合控制列'}
            className="inline-flex items-center gap-1.5 px-3.5 py-1 text-[11px] text-[#cfc8bb] hover:text-[#f3efe6] bg-[#161719]/92 border border-b-0 border-[#ede9df]/15 rounded-t-md transition-colors whitespace-nowrap"
          >
            {dockCollapsed ? (
              <>
                <ChevronUp className="w-3.5 h-3.5" />
                展開導覽控制列 (H)
              </>
            ) : (
              <>
                <ChevronDown className="w-3.5 h-3.5" />
                收合控制列 (H)
              </>
            )}
          </button>
        </div>

        <section
          aria-label="1940 臺北場景控制列"
          className="bg-[#161719]/94 border border-[#ede9df]/15 rounded-lg px-3 py-2.5 md:px-3.5 shadow-2xl pointer-events-auto max-h-[45vh] overflow-y-auto md:max-h-none md:overflow-visible"
        >
          {/* Row 1: Camera Bookmarks & Era Timeline Switcher */}
          <div className="flex flex-wrap items-center justify-between gap-2.5 pb-2 border-b border-[#ede9df]/10">
            {/* 5 Curated Camera Bookmarks */}
            <div className="flex items-center gap-1 flex-wrap" role="group" aria-label="相機導覽視角">
              {CAMERA_BOOKMARKS.map((bm) => {
                const active = activeBookmark === bm.id && !activePortal;
                return (
                  <button
                    key={bm.id}
                    type="button"
                    onClick={() => onBookmarkSelect(bm.id)}
                    title={bm.subtitle}
                    className={`px-2.5 py-1.5 text-xs rounded transition-colors whitespace-nowrap shrink-0 ${
                      active
                        ? 'bg-[#d5cfc4] text-[#141618] font-medium'
                        : 'text-[#d3ccc0] hover:bg-[#25282c]'
                    }`}
                  >
                    {bm.label}
                  </button>
                );
              })}
            </div>

            {/* 3-Era Historical Timeline Switcher */}
            <div
              className="flex items-center gap-1 bg-[#1e2024] p-0.5 rounded-md border border-[#ede9df]/10"
              role="group"
              aria-label="歷史時期時間軸"
            >
              {eraList.map((id) => {
                const active = era === id;
                return (
                  <button
                    key={id}
                    type="button"
                    onClick={() => onEraChange(id)}
                    className={`px-2.5 py-1 text-[11px] rounded transition-colors whitespace-nowrap shrink-0 ${
                      active
                        ? 'bg-[#8a3e32] text-[#f5f1ea] font-medium'
                        : 'text-[#b9b1a4] hover:text-[#ede9df]'
                    }`}
                  >
                    {ERA_CONFIGS[id].label}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Row 2: Atmosphere Lighting + Overlay Toggles */}
          <div className="flex flex-wrap items-center justify-between gap-2 pt-2">
            {/* Day / Dusk / Night Physical Atmosphere */}
            <div className="flex items-center gap-1" role="group" aria-label="日夜大氣光影">
              {(
                [
                  { id: 'day', label: '午後日景', Icon: Sun },
                  { id: 'dusk', label: '黃昏斜陽', Icon: Sunset },
                  { id: 'night', label: '榮町夜景', Icon: Moon },
                ] as const
              ).map(({ id, label, Icon }) => {
                const active = lighting === id;
                return (
                  <button
                    key={id}
                    type="button"
                    onClick={() => onLightingChange(id)}
                    className={`inline-flex items-center gap-1.5 px-2.5 py-1 text-xs rounded transition-colors whitespace-nowrap shrink-0 ${
                      active
                        ? 'bg-[#2e3338] text-[#f3efe6] border border-[#ede9df]/25'
                        : 'text-[#b4ab9c] hover:text-[#ede9df] border border-transparent'
                    }`}
                  >
                    <Icon className="w-3.5 h-3.5" />
                    {label}
                  </button>
                );
              })}
            </div>

            {/* Spatial Overlay Toggles */}
            <div className="flex items-center gap-1.5" role="group" aria-label="圖層標註開關">
              <Layers className="w-3.5 h-3.5 text-[#8f887d] mr-0.5 shrink-0" aria-hidden="true" />
              <button
                type="button"
                aria-pressed={overlays.showCho1940}
                onClick={() =>
                  onOverlaysChange({ ...overlays, showCho1940: !overlays.showCho1940 })
                }
                className={`px-2.5 py-1 text-[11px] rounded border transition-colors whitespace-nowrap shrink-0 ${
                  overlays.showCho1940
                    ? 'bg-[#2a2e2c] border-[#8db0a6]/45 text-[#dce8e4]'
                    : 'border-[#ede9df]/12 text-[#a9a194] hover:text-[#ede9df]'
                }`}
              >
                1940 町名
              </button>
              <button
                type="button"
                aria-pressed={overlays.showModernRoads}
                onClick={() =>
                  onOverlaysChange({
                    ...overlays,
                    showModernRoads: !overlays.showModernRoads,
                  })
                }
                className={`px-2.5 py-1 text-[11px] rounded border transition-colors whitespace-nowrap shrink-0 ${
                  overlays.showModernRoads
                    ? 'bg-[#2a2e2c] border-[#8db0a6]/45 text-[#dce8e4]'
                    : 'border-[#ede9df]/12 text-[#a9a194] hover:text-[#ede9df]'
                }`}
              >
                現代路名對照
              </button>
              <button
                type="button"
                aria-pressed={overlays.showLodRings}
                onClick={() =>
                  onOverlaysChange({ ...overlays, showLodRings: !overlays.showLodRings })
                }
                className={`px-2.5 py-1 text-[11px] rounded border transition-colors whitespace-nowrap shrink-0 ${
                  overlays.showLodRings
                    ? 'bg-[#2d2922] border-[#d6b472]/50 text-[#f0dec0]'
                    : 'border-[#ede9df]/12 text-[#a9a194] hover:text-[#ede9df]'
                }`}
              >
                500m / 1km 網格
              </button>
            </div>
          </div>
        </section>
      </div>
    </>
  );
});
